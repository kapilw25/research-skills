#!/usr/bin/env python3
"""gpu_watch.py: one health check of a rented GPU box over ssh, for a session that must keep the GPU busy.

Samples GPU utilization for a short window, lists the compute processes and their memory, power, free disk, the tail of each
queue-lane status file (a non-zero EXIT is a failed job), how many queued jobs each lane still holds, and how long ago any job log
was written. Prints one status line for a phone and a verdict with the actions the session must take now.

Nothing about a project is written here. The project's profile, `.claude/skill-profiles/gpu-watchdog.md` (one ```json block, read from
the current directory upward), names the box and its queue:

  {"host": "203.0.113.7", "port": 22, "user": "root",
   "sample_seconds": 30,              # utilization window (one sample every 2 s)
   "min_util": 85,                    # average utilization below this is LOW
   "lane_status_glob": "/workspace/lane*_status.txt",   # lines 'START n task name' and 'EXIT=<code> n task name'
   "lane_jobs_glob": "/workspace/lane*.txt",            # one job per line; a lane file and its status file share a stem
   "log_dir": "/workspace/project/logs",                # newest file here = last sign of life
   "stall_min": 20, "disk_min_gb": 15,
   "alert_util": 25, "alert_minutes": 15,             # phone alert only when every sample of the last 15 min is under 25%
   "util_log": "/workspace/gpu_util.log"}             # a sampler on the box appends "<epoch> <util>" every 30 s (started if missing)

  python3 -I gpu_watch.py [--profile FILE] [--json OUT]      exit 0 = OK, 2 = the session must act
  The session acts on every ACT verdict; it pushes to the owner's phone only when PHONE ALERT is YES.
"""
import glob, json, os, re, subprocess, sys

KEYS = {"host", "port", "user", "sample_seconds", "min_util", "lane_status_glob", "lane_jobs_glob", "log_dir", "stall_min", "disk_min_gb",
        "alert_util", "alert_minutes", "util_log"}


def find_profile(start):
    d = os.path.abspath(start)
    while True:
        p = os.path.join(d, ".claude", "skill-profiles", "gpu-watchdog.md")
        if os.path.exists(p): return p
        if os.path.dirname(d) == d: sys.exit("gpu_watch: no .claude/skill-profiles/gpu-watchdog.md found from here upward")
        d = os.path.dirname(d)


def load_profile(path):
    m = re.search(r"```json\n(.*?)\n```", open(path, encoding="utf-8").read(), re.S)
    if not m: sys.exit(f"gpu_watch: no ```json block in {path}")
    prof = json.loads(m.group(1))
    bad = set(prof) - KEYS
    if bad: sys.exit(f"gpu_watch: unknown profile keys {sorted(bad)}")
    for k in ("host", "port", "user"):
        if k not in prof: sys.exit(f"gpu_watch: profile needs '{k}'")
    return prof


REMOTE = r"""
tmux has-session -t gpu_util_sampler 2>/dev/null || tmux new-session -d -s gpu_util_sampler \
  "while true; do echo \$(date +%s) \$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits | head -1) >> {util_log}; sleep 30; done"
now=$(date +%s); echo "WINDOW $(awk -v t=$((now - {alert_s})) '$1 >= t {{print $2}}' {util_log} 2>/dev/null | tr "\n" " ")"
n=$(( {secs} / 2 )); u=""
for i in $(seq 1 $n); do u="$u $(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits | head -1)"; sleep 2; done
echo "UTIL$u"
echo "GPU $(nvidia-smi --query-gpu=memory.used,memory.total,power.draw,power.limit --format=csv,noheader,nounits | head -1)"
nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits | while IFS=, read pid mem; do
  echo "PROC $pid $mem $(ps -o args= -p $pid 2>/dev/null | cut -c1-160)"; done
echo "DISK $(df --output=avail -BG / | tail -1 | tr -dc 0-9)"
for f in {status_glob}; do [ -f "$f" ] || continue; echo "STATUS $f"; tail -n 4 "$f" | sed 's/^/  /'; done
for f in {jobs_glob}; do [ -f "$f" ] || continue; s="${{f%.txt}}_status.txt"; done_n=$(cat "$s" 2>/dev/null | grep -c "EXIT="); echo "LANE $f $(wc -l < "$f") $done_n"; done
for s in {status_glob}; do [ -f "$s" ] || continue; sed -n 's/.*EXIT=\([0-9]*\) .*(\(\S*\))$/\1 \2/p' "$s" | while read rc f; do
  case "$f" in /*) ;; *) f="$(dirname {log_dir})/$f";; esac
  [ -f "$f" ] || continue   # a log renamed to <name>.failed_handled is a failure already handled and requeued
  [ "$rc" != 0 ] && echo "FAILEXIT $rc $f"; grep -q Traceback "$f" && echo "TRACEBACK $f"; done; done
d="{log_dir}"; [ -d "$d" ] && echo "LOGAGE $(( ( $(date +%s) - $(stat -c %Y "$(ls -t "$d" | head -1 | sed "s|^|$d/|")") ) / 60 ))"
"""


def main(a):
    prof = load_profile(a[a.index("--profile") + 1] if "--profile" in a else find_profile(os.getcwd()))
    secs = int(prof.get("sample_seconds", 30)); low = float(prof.get("min_util", 85))
    alert_util, alert_min = float(prof.get("alert_util", 25)), int(prof.get("alert_minutes", 15))
    util_log = prof.get("util_log", "/workspace/gpu_util.log")
    cmd = REMOTE.format(secs=secs, alert_s=alert_min * 60, util_log=util_log, status_glob=prof.get("lane_status_glob", "/nonexistent"),
                        jobs_glob=prof.get("lane_jobs_glob", "/nonexistent"), log_dir=prof.get("log_dir", "/nonexistent"))
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-p", str(prof["port"]), f"{prof['user']}@{prof['host']}", cmd],
                       capture_output=True, text=True, timeout=secs + 60)
    out = r.stdout
    if r.returncode != 0 and "UTIL" not in out:
        print(f"GPU box UNREACHABLE ({prof['host']}:{prof['port']}): {r.stderr.strip()[-200:]}")
        print("VERDICT: ACT (box unreachable: check that it is running before anything else)")
        return 2
    util = [int(x) for x in re.search(r"^UTIL(.*)$", out, re.M).group(1).split()] or [0]
    g = [float(x) for x in re.search(r"^GPU (.*)$", out, re.M).group(1).split(",")]
    mem_used, mem_total, power, plimit = g
    procs = re.findall(r"^PROC (\d+)\s+(\d+)\s+(.*)$", out, re.M)
    disk = int((re.search(r"^DISK (\d+)", out, re.M) or [0, "0"])[1])
    failed = re.findall(r"^FAILEXIT (\d+) (\S+)$", out, re.M)   # non-zero exits whose log was not yet renamed to .failed_handled
    tracebacks = re.findall(r"^TRACEBACK (\S+)$", out, re.M)   # a finished job whose log holds a Traceback failed, whatever its EXIT line says
    lanes = [(f, int(n), int(d)) for f, n, d in re.findall(r"^LANE (\S+) (\d+) (\d+)$", out, re.M)]
    queued = sum(max(n - d - 1, 0) for _, n, d in lanes)   # minus the job each lane is running
    age = int((re.search(r"^LOGAGE (\d+)", out, re.M) or [0, "0"])[1])
    avg = sum(util) / len(util)
    win = [int(x) for x in (re.search(r"^WINDOW(.*)$", out, re.M) or [0, ""])[1].split()]
    full = len(win) >= 0.8 * alert_min * 2            # at least 80% of the 30-s samples of the window are on disk
    phone = full and max(win) < alert_util
    free_gb = (mem_total - mem_used) / 1024
    problems, actions = [], []
    if not procs:
        problems.append("IDLE: no compute process")
        actions.append("start the next queued job now" if queued else "the queue is empty: queue the next highest-RoI job, or tell the owner the box can stop")
    elif avg < low:
        problems.append(f"LOW: {avg:.0f}% < {low:.0f}%")
        if queued and free_gb > 20:
            actions.append(f"{free_gb:.0f} GB free: start the next queued job in a new parallel lane")
        actions.append("raise per-device batch (keep the effective batch) or add DataLoader workers for jobs not yet started; "
                       "never kill a running job without the owner's OK")
    if failed:
        problems.append(f"FAILED: {len(failed)} job(s) exited non-zero")
        actions += [f"read {log}, fix the cause, requeue the job, then rename the log to <name>.failed_handled" for _, log in failed[-3:]]
    if tracebacks:
        problems.append(f"FAILED: {len(tracebacks)} finished job log(s) hold a Traceback")
        actions += [f"read {t}, fix the cause, requeue the job, then rename the log to <name>.failed_handled" for t in tracebacks[-3:]]
    if disk < prof.get("disk_min_gb", 15):
        problems.append(f"DISK: {disk} GB free")
        actions.append("free disk (old checkpoints, caches) before jobs crash")
    if procs and age > prof.get("stall_min", 20):
        problems.append(f"STALL: no log written for {age} min")
        actions.append("check the running job's log for a hang")
    line = (f"GPU {avg:.0f}% (min {min(util)}, max {max(util)}) · {mem_used / 1024:.0f}/{mem_total / 1024:.0f} GB · {power:.0f}/{plimit:.0f} W · "
            f"{len(procs)} jobs running · {queued} queued · disk {disk} GB" + (" · " + "; ".join(problems) if problems else " · OK"))
    print(line)
    for pid, mem, args in procs:
        print(f"  pid {pid}  {int(mem) / 1024:.0f} GB  {args}")
    for f, n, d in lanes:
        print(f"  lane {os.path.basename(f)}: {d} of {n} jobs finished")
    print("VERDICT: " + ("OK" if not problems else "ACT"))
    print(f"PHONE ALERT: {'YES' if phone else 'no'} (last {alert_min} min: {len(win)} samples"
          + (f", max {max(win)}%" if win else "") + f"; alert when every sample is under {alert_util:.0f}%)")
    for x in actions:
        print("  ACTION: " + x)
    if "--json" in a:
        json.dump({"util": util, "avg": avg, "mem_used_mb": mem_used, "mem_total_mb": mem_total, "power_w": power, "procs": procs,
                   "disk_gb": disk, "failed": failed, "tracebacks": tracebacks, "lanes": lanes, "queued": queued, "log_age_min": age, "problems": problems,
                   "actions": actions, "line": line, "phone_alert": phone, "window": win}, open(a[a.index("--json") + 1], "w"), indent=1)
    return 2 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
