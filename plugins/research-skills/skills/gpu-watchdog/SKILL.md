---
name: gpu-watchdog
description: Keep a rented GPU busy. Every 15 minutes, one ssh check of the box samples GPU utilization for 30 s and reads its process list, memory, power, free disk, queue lanes (failed exits, jobs still queued) and the age of the newest log; it prints one status line for the owner's phone and a verdict. Below the target utilization (default 85%), idle, a failed job, a stall or a full disk, the session must act at once - start queued work in a parallel lane, raise batch size or loader workers for jobs not yet started, fix and requeue failures - and push the line to the owner. Use when a GPU job queue is running, when the owner says GPU utilization, idle GPU, watchdog, MFU, throughput, speedup or "we cannot afford low utilization", and right after launching or restructuring any GPU queue.
---

# /gpu-watchdog: an idle GPU is money burning

A rented GPU bills by the hour whether it computes or not. One training job with a per-device batch of 1 can leave a 96 GB card at
40% utilization and 22 GB used; the fix (more lanes, larger batches) takes minutes, but only if someone looks. This skill looks every
15 minutes and makes the session act on what it sees.

**Project facts** (host, port, user, target utilization, where the queue lanes write their status) live in the project's profile,
`.claude/skill-profiles/gpu-watchdog.md` (one ```json block). Nothing project-specific is written here.

## Step 1: schedule it (once per session)

Create a recurring session job that runs this skill every 15 minutes (pick an off minute, e.g. `4,19,34,49 * * * *`), with the prompt
`/research-skills:gpu-watchdog`. Session jobs stop when the session ends: say so to the owner, and re-create the job in a new session.

## Step 2: check (script, every firing)

```bash
python3 -I <this skill's folder>/gpu_watch.py [--json out.json]     # from the project root; exit 2 = act now
```

| Verdict | Fires when | What the session does now |
|---|---|---|
| IDLE | no compute process | start the next queued job; if the queue is empty, queue the next highest-RoI job or tell the owner the box can stop |
| LOW | average utilization under `min_util` over the window | with ≥20 GB free and jobs queued: start the next job in a new parallel lane; for jobs not yet started: larger per-device batch at the same effective batch, more DataLoader workers, SDPA or FlashAttention, batched generation |
| FAILED | a lane status line `EXIT=<non-zero>` whose log still has its name (renaming it to `<name>.failed_handled` marks it handled), or a finished job's log (named in its EXIT line) holding a Python `Traceback` | read that job's log, fix the cause, requeue it, rename the log to `<name>.failed_handled` |
| STALL | no log written for `stall_min` minutes while jobs run | read the running job's log for a hang |
| DISK | free disk under `disk_min_gb` | free old checkpoints and caches before jobs crash |
| UNREACHABLE | ssh fails | check whether the box is still running; tell the owner |

Never kill or restart a running GPU job to raise utilization without the owner's OK: add work beside it instead.

## Step 3: tell the owner (only when the GPU is really down)

The session acts on every ACT verdict, but it pushes to the owner's phone **only when the script prints `PHONE ALERT: YES`**: every
30-second sample of the last `alert_minutes` (default 15) is under `alert_util` (default 25%). A sampler on the box (tmux session
`gpu_util_sampler`, started by the script if missing) appends `<epoch> <util>` to `util_log`, so a 15-minute drop is seen even between
two checks. The push is one line under 200 characters, leading with the cause and what the session did
(`GPU under 25% for 15 min: laneC idle after a failed job, requeued; now 2 jobs`). Otherwise: one line in the chat, no push.

## Step 4: lanes (how the queue should look)

A queue is one or more lanes; each lane runs its jobs one after another and appends `START n task name` and `EXIT=<code> n task name`
to its status file, so a failure is visible and the lane moves on. Save the exit code before anything else on the next line:
`eval "$cmd" > $log 2>&1; rc=$?`, then `echo "$(date) EXIT=$rc ..."`. Writing `echo "$(date) EXIT=$?"` records the exit code of
`date`, so every job reads 0 (a crashed judge was logged EXIT=0 on Dec 2 2026; the Traceback check above caught it).

A job that needs memory waits for it through ONE shared start lock, never through its own check: two lanes that each poll
`nvidia-smi` for free memory see the same free gigabytes at the same moment, both start, and both run out of memory (two judges
on Dec 3 2026). The waiter takes `flock` on a lock file, waits until enough memory is free, and leaves the lock held a few minutes
after the go so the started job can load its model before the next waiter measures:

```bash
# wait_gpu.sh NEED_MIB: the lock is held only to check and claim, so a waiter that needs more memory lets smaller jobs pass
while true; do
    exec 9>/workspace/gpu_start.lock; flock 9
    if [ "$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1)" -gt "$1" ]; then
        nohup sleep 240 >/dev/null 2>&1 &     # inherits fd 9: the lock stays held 4 more minutes while the job loads
        exit 0
    fi
    exec 9>&-; sleep 60
done
```
Holding the lock while waiting (the first version) let one large waiter block every smaller job that would have fit. Replace a
running copy with `mv` (new inode): waiters already running keep reading the old file.

A job line then reads `task|name|/workspace/wait_gpu.sh 24000 && python -u ...`. Size the need from the job's load peak, not its
steady state (an 8B LoRA trainer settles at 22 GB but needs about 30 GB while it loads and merges its parents). Start a new lane instead of waiting whenever memory allows: three
8B LoRA trainings or evaluations fit in 96 GB and together keep the card near 100%. A job that needs another job's output waits for
that output file at the start of its line, not for the whole lane.
