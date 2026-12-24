---
name: infra-trackers
description: Live checks every GPU training or scoring job should log while it runs - the model's own answers on fixed dev questions (canary accuracy, repeated answers, parse failures, answer length, dev loss), sample completions, MFU and tokens per second against a target, the memory and busy rules (all jobs together under a memory ceiling, a busy floor with MFU beside it, out-of-memory resume, a worst-batch test per arm), pre-registered alert rules checked by tracker_check.py, the diagnosing monitor for low MFU, the two-lane render-ahead rule for jobs that mix GPU rendering with model API calls, and the rule that a tracker row is done only where the owner looks. Box-level checks (utilization, disk, queue lanes) are research-skills:gpu-watchdog. Use when adding a training stage, a scoring backend or a new job type, when a job renders pictures and then asks a model about them, when a watchdog wakes on ALERT or LOW_UTIL, and when reporting progress.
---

# infra-trackers: watch the model's own answers while it trains, not only its loss

A graded stage once showed format reward 1.0 and a rising answer reward for ten hours while the model answered test-style prompts with one
line repeated until the token limit. Nothing read the model's own answers until the scorer ran, and MFU was logged nowhere. A one-time pilot
(`research-skills:infra-pilot-first`) checks a small run once; these trackers keep checking the full run, every stage, all the time.

**Project facts** (thresholds, canary sets, where each tracker lands, where a row counts as done) live in the project's profile,
`.claude/skill-profiles/infra-trackers.md`, one ```json block. Keys: `mfu_target`, `busy_floor`, `mem_ceiling`, `repeat_pct`,
`parse_points`, `acc_points`, `low_mfu_ratio`, `mfu_first_n`, `mfu_window`, `oom_cap`, `done_where`, `trackers`. Unknown keys are refused;
with no profile the defaults below apply. For the box itself (utilization every 15 minutes, queue lanes, disk, phone alert) use
`research-skills:gpu-watchdog`; this skill covers what happens inside the job.

## What is tracked

| # | Tracker | Catches | Cadence |
|---|---|---|---|
| 1 | loss, reward, KL, answer length | no learning signal, reward hacking by length | every logging step |
| 2 | training MFU and tokens per second | slow steps, a lane doing no model math | every logging step |
| 3 | scoring MFU | a slow or CPU-bound scorer | per scored set |
| 4 | GPU busy %, and an hourly GPU table | an idle GPU, lanes that do not overlap | every 30 s, hourly |
| 5 | canary (accuracy, repeats, parse failures, answer length) | broken format, repeated answers, accuracy drop | step 0, then every N steps |
| 6 | dev loss (inside the canary) | the copy stage drifting from dev answers | with the canary |
| 7 | sample completions (2 per step) | what the reward actually pays for | every graded step |
| 8 | a read-only monitor agent | why MFU is low, and the next speed test | on LOW_MFU, LOW_UTIL, at each dataset boundary |

The canary asks a fixed set of dev questions (the same each time, a few per source) with the scorer's own test-style prompts, grades them
with the scorer's own rules, and runs the gold answers teacher-forced for the dev loss. Test sets are never used, not even for a canary.
Canary rows are JSON lines: `{"step", "stage", "acc", "repeat", "parse_fail", "dev_loss"}` with fractions in 0..1 and `stage` either
`copy` or `graded`; MFU rows are `{"t", "job", "mfu"}`.

## Alert rules (pre-registered; a run's step 0 is its own baseline)

`python3 -I tracker_check.py canary <canary.jsonl>` and `... mfu <mfu.jsonl>` apply these and exit 1 on an alert. The window, the first-N count
and the ratio are the keys `mfu_window`, `mfu_first_n` and `low_mfu_ratio`.

| Alert | Threshold (profile key) | First move |
|---|---|---|
| repeated answers | canary `repeat` above 2% (`repeat_pct`) | read the samples; in a graded stage two alerts in a row stop it and the owner decides the fix |
| parse failures | 5 points above step 0 (`parse_points`) | same |
| accuracy drop | 10 points below step 0 (`acc_points`) | same |
| any alert in a copy stage | as above | read and report, never stop: the copy stage is the rival data's own effect, which the grid measures |
| idle GPU | 15-minute mean under 85% busy while a training stage runs (`busy_floor`); model loading, a stage's first 5 minutes and score-only phases do not count | write the cause down with MFU beside it, then start the next job in the idle lane |
| memory ceiling | peak memory over 95% of the card (`mem_ceiling`) | lower the newest job's cap; never start a job whose cap would take all caps past the ceiling (check with the `caps` command) |
| low MFU | the recent MFU window under 70% of the job's first 20 values, no scorer beside it | run the monitor agent |
| out of memory | a step dies with OutOfMemoryError | one automatic resume from the last checkpoint at the lower cap (`oom_cap`); a second crash waits for the session |

## GPU memory and busy rules (beyond the alert table)

- **MFU beside busy %.** Busy % counts time with any kernel running, not useful work: 100% busy at about 20% MFU is common [S7]. Every LOW_UTIL, heartbeat and progress line carries MFU.
- **Every job has its own memory cap**, and all caps together stay at or under the ceiling (a total cap in the queue); a copy stage whose cap leaves no room for a scorer trains alone.
- **Fragmentation:** copy stages run with `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (same maths; not for graded stages or engines that manage their own pools) [S8].
- **Out-of-memory resume** keeps the batch size: an automatic halving [S9] would change the shared recipe.
- **Worst batch first:** before each new arm's long stage, 2 steps on its 64 heaviest items at the planned cap.
- **Scorer headroom:** an inference-engine scorer never takes all free memory, a fixed share (0.35 beside training, 0.85 alone) [S10]; alone it gets the whole GPU (no thread cap).

## MFU target: 50% per lane

Set above what LoRA on a 4B vision-language model reaches, so every lane always has an open speed test, named in the project's speed-up
checklist. A test is kept only if it helps: same checkpoint and samples, identical tokens per step, losses within 1%, the neighbour job not
slowed, a gain above 2x baseline drift and 15%, the worst batch still fits. A change to the numerics (FP8, other batches) waits for a fresh
grid. The monitor agent (read-only) names the one likely cause with its number (CPU starvation, short inputs, an idle lane, pauses,
memory) and picks the next test.

## Render plus model calls: two lanes, render ahead

A read test that rendered an episode, asked a model about it for tens of minutes, then rendered the next left the GPU idle through every
model stretch.

- **Two lanes:** a render lane (GPU: pictures, checks, scene builds) and an ask lane (model API); never one loop that renders n, asks about n, then renders n+1.
- **Render ahead:** the render lane runs every episode back to back; the ask lane starts episode n as soon as its pictures are complete.
- **Done marker:** pictures land in `<dir>.tmp` and are renamed to `<dir>` when complete; the ask lane waits on the folder, not the batch.
- **One render server per GPU:** the render lane owns it and its pid file; another job stops it by PID only if the file holds its own PID.
- **Fill the gap:** while only the ask lane runs, queue the next GPU work for the rental's purpose; a running script is never edited, a gap in it is filled by a separate tracked job; an API stretch with no GPU work left is idle by nature, and the status line says so with the $/h.

Both lanes run as one tracked job, never a bare `nohup`. Every status update on a rented box states: rental purpose / what the GPU does now
/ gap. Work for the rental's purpose comes before local work.

## Rules

1. **Every tracker fails soft.** A tracker error prints one line and the job continues; no tracker may stop a run.
2. **Trackers cost at most 5% of the run.** The canary records its own seconds; if the checks take more, raise the interval, never drop the check.
3. **A new stage or backend gets the MFU tracker and the canary before its first real run**, and the pilot reads them.
4. **Tiny runs switch the canary and the tracking service off**, so they prove nothing about a tracker's effect: test that the canary keeps
   autograd on, and run 3 real-model steps with every tracker on before a tracker is switched on in a queue.
5. **The tracking service goes to the account set in the recipe, never the key's default team**; its project is created private and checked
   before every run (else the run logs locally only), and entity, project and run name are set before it starts. Keys stay in the env file
   and are never printed; a tool shell does not load it, so load it in the same command before reporting a key as missing.
6. **The watchdog always runs** while a queue runs, restarted after every wake-up with the same arguments.
7. **Problems a person must fix reach the owner off-screen.**

## What reaches the owner

- **Only what the owner can act on.** A model failing a walk is the measurement, not an alert; a paused job (a plan limit) is kept, never
  discarded, and alerts only when the owner must act. An alert names the action in a few words: `ALERT:` and `FIX:`, each under ten words.
- **Audit the reason a job waits, not only how many wait.** A reservation kept for a job class that has no job looks like a full card.
  List each waiting launcher's refusal reason, and flag stale reservations and anything pending a day or more.
- **A long-running service loads a code change only when it restarts**, or when it re-executes itself after its own selftest passes (and
  keeps the old code if the selftest fails). Say which, after every change to an alert filter.
- **Read only this project's own GPU box.** Never read another project's GPU utilization; checks sleep while no box is connected.

## A tracker row is done only where the owner looks

A done mark means the output is where the owner looks (a video on the results page, a PDF sent or pushed); rendered on the box is only
"in progress". Work the tracker in its numbered order, and re-check each done row against the page before re-timing the rows. A done mark
in a numbered row needs proof in the same row: a link, a file path, or a count such as 12/12. The project's gate (named in the profile's
`done_where`) blocks a reply that breaks this.

## Report

Progress replies carry one line from the trackers, for example
`03:00 PST · training MFU 14.1%, scoring MFU 6.3%, busy 97%, memory 86% · canary graded step 75: acc 0.62, repeat 0.0%, parse 1.6%, dev loss 0.71`.

## Standard practice this follows

[S1] PaLM, arxiv.org/abs/2204.02311, appendix B (MFU as model FLOPs over peak, 6 x params per trained token) · [S2] torchtitan and [S3] nanochat (MFU and tokens/s every step) · [S4] W&B fine-tuning reports (held-out loss and sample generations) · [S5] TRL GRPO docs and [S6] GRPO tricks (log completions, length, clipped ratio; watch entropy and length for reward hacking) · [S7] [NVIDIA DCGM profiling metrics](https://docs.nvidia.com/datacenter/dcgm/latest/learn/modules/profiling.html) (busy % is time, not efficiency) · [S8] [PyTorch CUDA caching allocator notes](https://docs.pytorch.org/devlogs/eager/2026-06-01-cuda-caching-allocator/) · [S9] [Accelerate troubleshooting](https://huggingface.co/docs/accelerate/basic_tutorials/troubleshooting) · [S10] [vLLM memory configuration](https://docs.vllm.ai/projects/vllm-omni/en/latest/configuration/gpu_memory_utilization/).

Related: `research-skills:gpu-watchdog` (the box every 15 minutes), `research-skills:infra-pilot-first` (the pilot before a run),
`research-skills:ask-user-question` (a stopped stage is the owner's decision).
