---
name: gpu-watchdog
description: Run a rented GPU box from the first minute to the last without the owner watching it. A 5-minute check says whether a new box is worth keeping; a 1-minute test per kind of job runs before the queue; the session then keeps building, running and fixing until every GPU task is done, sends the owner's phone a picture of every task each hour (gain, status, finish time, average GPU use of the last 15 minutes), alerts after 2 minutes under 25% GPU use, on a failed job, a full disk, a silent box or credit that ends before the jobs, hunts speedups every 2 hours, and at the end copies everything, checks the copy twice, then stops (and, after the owner's yes for that box, deletes) the box. Use when a GPU box is rented or a GPU job queue is running, when the owner goes away while GPU jobs run, when they say GPU utilization, idle GPU, watchdog, hourly update, ETA, throughput, speedup, auto-stop, credit or "we cannot afford low utilization", and right after launching or restructuring any GPU queue.
---

# /gpu-watchdog: an idle GPU is money burning

🧒 ELI5: a babysitter for the rented GPU. It checks the room, keeps the kid busy, texts you every hour, calls when something breaks, and
turns off the light only when every drawing is safely home.

**Owner, Sun Dec 27 2026:** "does /research-skills:gpu-watchdog SKILL ensure: keep building, running and fixing until all GPU tasks are done,
sending the picture to owner's claude code mobile app every hour, an alert after 2 minutes under 25% ..., the box then stops and deletes itself
after the twice-checked copy ... if NOT, then upgrade it so". The four extras (box check, speedup hunt, money watch, job test) are the owner's
button picks of the same day.

| ⏱️ When | 🧩 What | ⚙️ Script | 🙋 Needs Claude awake? |
|---|---|---|---|
| 🆕 box rented | keep it or replace it, in 5 minutes | [box check](box_check.py) | yes |
| 🧪 before the queue | one short test per kind of job | [job test](gpu_smoke.py) | yes |
| ▶️ during | jobs in order, as many as the memory holds | [queue](gpu_queue.sh) on the box | no |
| 🔔 during | hourly line, alert at once | [wait](gpu_wait.py) in the background | it wakes the session |
| 🖼️ every hour | the picture of every task | [picture](gpu_picture.py) | yes |
| 🚀 every 2 hours | speedup hunt | step 5 | yes |
| 💵 every hour | does the credit last? | [money](gpu_money.py) | through the wait script |
| 🏁 last job done | copy, check twice, stop, delete | [finish](gpu_finish.py) in tmux on the devbox | no |

**Project facts** live in the project's profile `.claude/skill-profiles/gpu-watchdog.md` (one ```json block) and in the tasks file it names.
Nothing project-specific is written here. Every script has `--selftest`.

## 1. New box: keep or replace (5 minutes)

```bash
python3 -I <this folder>/box_check.py --host root@<ip> --port <port> --need-disk 250 --need-vram 90
```

- It ends in `KEEP`, `KEEP WITH A DETOUR` (each slow road is printed with its way round) or `REPLACE`.
- Run it before anything else is on the card. Tell the owner the last word in one line: they pay for every minute of doubt.
- **The utilization counter can lie.** On Dec 27 2026 a new box showed 100% at 99 W with no process. Set `idle_watts` from the printed value.
- Slow PyPI (0.3 MB/s that day): download the wheels on the devbox, copy them, install with `--no-index --find-links`.
- One ssh stream was 5 MB/s and 16 streams 80 MB/s: send big files in parts, then compare sha256.
- No key goes to the box. Gated weights are copied from the devbox, the box runs with `HF_HUB_OFFLINE=1` and `WANDB_MODE=offline`.

## 2. Test every kind of job for a minute

```bash
python3 -I <this folder>/gpu_smoke.py        # the "smoke" list of the tasks file; exit 2 = do not start the queue yet
```

One entry per kind of job (training, answers, each judge, each environment), with a small limit and a scratch output folder.

## 3. Start the queue, the tasks file and the end

- Copy `gpu_queue.sh` to the box and start it as its header says. `jobs.txt` holds `name|command` lines, `job_gb.txt` the memory per job.
- Put light jobs (trainings that wait for the CPU) beside heavy ones (answers, judges), and the answers with the largest gain first.
- Write the tasks file (the profile's `tasks_file`):

```json
{"rented": "2026-12-27T03:01:00-08:00", "dollars_per_hour": 1.08, "max_jobs": 4, "card_gb": 95, "gain_title": "Acceptance boost", "after": "stops and is deleted",
 "tasks": [{"id": "G36", "question": "Does the meaning of the two rules matter?", "gain": [3, 5], "jobs": ["train_a", "eval_a"]}],
 "people": [{"id": "H4", "question": "Three people read 150 answers", "gain": [2, 4], "who": "raters", "by": "by Sat Jan 2"}],
 "hours": {"train_*": 1.45, "eval_*": 1.0}, "gb": {"train_*": [36, 25]}, "gb_default": 24, "barriers": {"wait_trained": ["train_a"]},
 "smoke": [{"name": "judge", "cmd": "cd /root/proj && python -u judge.py --limit 4", "seconds": 60}]}
```

- `hours` come from logs of the same job, per model and per step, never from a guess: on Dec 27 a guess of 2.6 hours was really 10.
- Arm the end now, not later: `gpu_finish.py --check`, then `gpu_finish.py` in a devbox tmux session (step 6).

## 4. While it runs: the session stays on duty

Start this in the background and start it again after every wake. It costs no tokens while it waits.

```bash
python3 -I <this folder>/gpu_wait.py         # ends with one line: ALERT|... or REPORT|...
```

| 📣 Line | 🤖 What the session does |
|---|---|
| `REPORT` (hourly) | the [picture](gpu_picture.py), sent with SendUserFile (status proactive), one PushNotification with its summary line, then the wait script again |
| `ALERT` failed job | push one line, read the log, fix the cause, put the job back in the queue |
| `ALERT` GPU under 25% for 2 minutes | push one line, start queued work beside the running jobs, or find the hang |
| `ALERT` disk, silent box | push one line, free old caches, or check that the box still runs |
| `ALERT` credit | push the amount and the hour it ends; only the owner adds money |

- **The work does not stop while GPU tasks are left:** building, installing, debugging, and filling results into the paper or page go on.
- The owner's phone gets a push only with Remote Control connected, and only while this session is open: say so once.
- `gpu_watch.py` is the 30-second check by hand (IDLE, LOW, FAILED, STALL, DISK). Do not put it on a 15-minute cron: that woke one owner's
  session about 150 times a day for "GPU at 100%".
- Never use `pkill -f <text>` in a command that itself contains the text: it stops its own shell.
- Kill or restart a healthy job never; a hung one, or one that crashes others, only when the owner allowed it for this run (step 7).

## 5. Speedup hunt, every 2 hours

CronCreate `7 */2 * * *` with a prompt that names the project, and end it with CronDelete when the last job is done. Each hunt:

1. Compare each job's measured time with its `hours`; correct the file.
2. Take the slowest jobs that have NOT started and look for, in this order:

| 🔍 Look for | 📉 What it saved on Dec 27 2026 |
|---|---|
| a batch of 8 left from a smaller card | 43 to 8 minutes per 1,222 answers at a batch of 48 |
| work whose result nobody reads | 17 contract texts per model down to 8 |
| an answer cache too small for the free memory (vLLM) | 6 to 14 GB |
| validation passes that choose nothing | about 25 minutes per training |
| the same judge loaded once per folder | one bulk pass at the end |
| a session or lock that blocks the queue unseen | the shell session that the provider opens itself counted as a 38 GB job |

3. Never touch what the paper reports: data, contracts, decoding, judges, seeds, frame counts.
4. List each speedup with the time it saves, in bullets, and say when an earlier estimate was wrong.

## 6. The end: copy, check twice, stop, delete

`gpu_finish.py` acts only on the profile's `after_run` block, which quotes the owner's own words for THIS box:

```json
{"money": {"provider": "vast", "instance": 68311447, "key_env": "VAST_API_KEY"},
 "after_run": {"action": "delete", "provider": "vast", "instance": 68311447, "key_env": "VAST_API_KEY", "owner_words": "...", "owner_date": "2026-12-27",
  "copy_to": "box_back_up/2026-12-27", "copy": ["/root/./proj/outputs", "/root/./proj/logs", "/root/./jobs_done.txt"], "exclude": ["/proj/outputs/tmp*"],
  "must_exist": ["proj/logs/all.done"], "fail_grace_minutes": 90}}
```

- No owner words, no action. A yes for one box is never a yes for the next: clear the block when the box is gone.
- It waits until every line of the queue has ended and no job session is left; a failed job holds it for 90 minutes, time to fix and rerun.
- Copy, then compare every file by checksum. Any difference: the box is not stopped. No failed job and every `must_exist` file: delete.
- The key goes from the env file into that one call through `keyrun`; it is never printed and never reaches the box.
- Boxes with a bucket or box-only folders: run `research-skills:infra-delete-instance` first.

## 7. Ask before the owner leaves (one picture, buttons)

Use `research-skills:ask-user-question` once per box, with only these, and only what is still open:

| ❓ Question | ✅ Recommended |
|---|---|
| May I stop and restart ONE hung job myself? | yes, the others keep running |
| When all is copied and checked twice, may I delete the box? | yes, with the disk's price per day in the picture |
| The credit ends before the jobs: will you add money? | the amount, from the money script |

A question on the screen blocks the session until it is answered, so ask while the owner is there, never after they left.

## Profile keys

- `host`, `port`, `user`: the box (needed).
- `min_util` (85): the target, green in the picture. `alert_util` (25) and `alert_minutes` (2): alert when every sample of the window is under it.
- `idle_watts` (off): under this power the card counts as 0%, whatever its counter says.
- `report_minutes` (60): time between two pictures. `disk_min_gb` (15), `stall_min` (20): low disk, silent logs.
- `log_dir`, `util_log` (`/workspace/gpu_util.log`): the logs on the box, the sampler's file.
- `queue`: `{"dir": "/root"}`, where `gpu_queue.sh` keeps its files.
- `lane_status_glob`, `lane_jobs_glob`: older lane runners, with `EXIT=<code>` status lines and one job per line.
- `tasks_file`, `money`, `after_run`: steps 3, 4 and 6.

A lane runner saves the exit code before anything else on the line: `eval "$cmd" > $log 2>&1; rc=$?`. Writing `echo "$(date) EXIT=$?"`
records the exit code of `date`, so every job reads 0.

Related: `research-skills:infra-pilot-first` (before a long job), `research-skills:infra-trackers` (inside a job),
`research-skills:infra-delete-instance` (buckets and box-only folders), `research-skills:expenditure-ledger` (what it cost).
