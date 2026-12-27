#!/bin/bash
# gpu_queue.sh: job queue on the GPU box. Copy it to the box and start it in tmux:
#   REPO=/root/proj ACTIVATE=venv/bin/activate MAX=4 tmux new -d -s queue "bash /root/gpu_queue.sh 2>&1 | tee -a /root/queue.log"
# $Q/jobs.txt holds one "name|command" per line, started in order, each in its own tmux session. A line starts once fewer than MAX jobs run and
# enough GPU memory is free after what the running jobs may still claim: their peak minus what they hold now, so a job never takes the memory
# another one frees for a moment between two steps. $Q/job_gb.txt: optional "name-pattern start peak" in GB (peak = start when left out).
# A name starting with wait_ runs in the foreground and holds the queue (whole-card steps, or waiting for earlier results). Lines appended or
# reordered after the current position are picked up. Every job appends "EXIT <code> <name> <HH:MM UTC>" to $Q/jobs_done.txt; a failed job
# does not stop the next one.
set -uo pipefail
Q=${Q:-/root}; REPO=${REPO:?}; ACTIVATE=${ACTIVATE:-}; MAX=${MAX:-3}; DEFAULT_GB=${DEFAULT_GB:-24}; SETTLE=${SETTLE:-90}
SERVICE='^(queue|health|autostop|setup.*|prefetch|gpu_util_sampler|gpu_watchdog|ssh_tmux)$'   # sessions that hold no GPU job (vast.ai opens ssh_tmux itself)
cd "$REPO" || exit 1
touch "$Q/jobs.txt" "$Q/jobs_done.txt"
gb() {  # gb <name> <1 start | 2 peak>
    if [ -f "$Q/job_gb.txt" ]; then
        while read -r pat a b; do
            # shellcheck disable=SC2053
            if [[ "$1" == $pat ]]; then if [ "$2" = 1 ]; then echo "$a"; else echo "${b:-$a}"; fi; return; fi
        done < "$Q/job_gb.txt"
    fi
    echo "$DEFAULT_GB"
}
sessions() { tmux ls -F '#{session_name}' 2>/dev/null | grep -Ev "$SERVICE"; }
free_gb() { echo $(( $(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1) / 1024 )); }
reserve_gb() {
    local apps s root pids held peak total=0
    apps=$(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits)
    for s in $(sessions); do
        peak=$(gb "$s" 2); root=$(tmux list-panes -t "$s" -F '#{pane_pid}' | head -1)
        pids=" $(pstree -p "$root" | grep -o '([0-9]*)' | tr -d '()' | tr '\n' ' ')"
        held=$(echo "$apps" | awk -F', ' -v p="$pids" 'index(p, " " $1 " ") {m += $2} END {print int(m / 1024)}')
        if [ "$held" -lt "$peak" ]; then total=$((total + peak - held)); fi
    done
    echo "$total"
}
if [ "${1:-}" = "--gb" ]; then gb "$2" "$3"; exit; fi
i=$(cat "$Q/queue_pos" 2>/dev/null || echo 0)
while true; do
    if [ "$i" -ge "$(wc -l < "$Q/jobs.txt")" ]; then echo "$i" > "$Q/queue_pos"; sleep 60; continue; fi
    line=$(sed -n "$((i + 1))p" "$Q/jobs.txt"); name=${line%%|*}
    if [[ "$name" == wait_* ]]; then
        echo "$(date -u +%H:%M) holding queue: $name"
        bash -c "${line#*|}"
        echo "EXIT $? $name $(date -u +%H:%M)" >> "$Q/jobs_done.txt"
    else
        while [ "$(sessions | grep -c .)" -ge "$MAX" ] || [ $(( $(free_gb) - $(reserve_gb) )) -lt "$(gb "$name" 1)" ]; do
            sleep 30
            line=$(sed -n "$((i + 1))p" "$Q/jobs.txt"); name=${line%%|*}      # the list may have been reordered while this one waited
            if [[ "$name" == wait_* ]]; then continue 2; fi
        done
        tmux new -d -s "$name" "${ACTIVATE:+source $ACTIVATE && }set -o pipefail && ${line#*|}; echo \"EXIT \$? $name \$(date -u +%H:%M)\" >> $Q/jobs_done.txt"
        echo "$(date -u +%H:%M) started $name (needs $(gb "$name" 1) GB, $(free_gb) GB free, $(reserve_gb) GB reserved)"
        i=$((i + 1)); echo "$i" > "$Q/queue_pos"
        sleep "$SETTLE"      # let the job allocate before the next one is measured
        continue
    fi
    i=$((i + 1)); echo "$i" > "$Q/queue_pos"
done
