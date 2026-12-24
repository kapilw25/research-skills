---
name: infra-pilot-first
description: Pilot before anything big, at three levels. (1) Before building a NOVELTY (benchmark, metric, method, dataset), reproduce a headline result of the 5 closest competitors and have the owner annotate their PDFs. (2) Before making N items (episodes, rooms, arms), scale 0, 1, 10, N with three gates per stage. (3) Before any GPU job over 1 hour, or after a change of model, recipe, library or scorer, pilot the WHOLE pipeline on the real model with seven checks. Holds the general lessons - one test call per model API, sweep a fix on every case, start-check every cell, a frozen copy must run itself, never install into a live environment. Use before any build, batch or long job.
---

# /infra-pilot-first: the whole pipeline, small, before anything big

**Project facts** live in the project's `.claude/skill-profiles/infra-pilot-first.md`, one ```json block (unknown keys refused, defaults
below when there is no profile). Keys: `pilot_defaults` (slice size, steps, dev questions per set), `gpu_busy_floor_pct` (85), `mfu_target_pct`
(50), `memory_ceiling_pct` (95), `speedup_checklist` (path), `trackers_skill` (name), `decisions_log` (the plan file that takes the report
line), `accident_log` (path), `api_wire_check` (command that sends one test call to each model), `sweep_command` (all-cases sweep of a changed
step), `start_check_command` (checks a batch's real argv for every cell), `freeze_command` (makes a frozen copy), `competitor_count` (5),
`notes`.

A pilot of ONE stage proves that stage; a long job fails at the stage nobody ran.

## When it fires

- Before building a novelty: a new benchmark, metric, method, dataset or task design (Level 1).
- Before making N of anything: episodes, questions, rooms, arms, walks (Level 2).
- Before a queue, an arm or any single job expected to take more than 1 GPU hour (Level 3).
- After changing the base model, the recipe (any key), a library version or the scorer.
- Before the first arm of every grid, even when the code ran on a laptop: a tiny model proves plumbing, not behaviour.

## Level 1: reproduce 5 competitors before building a novelty

A rival you have run is a definition you cannot misread.

1. **Name the core mechanism** in one line (the strip test of `research-skills:audit-novelty`).
2. **Find the 5 closest competitors** that share it (papers with released code first).
3. **Reproduce one headline number from each** with its own code and protocol; log ours next to theirs with the paper's spread and every
   deviation. A rival that cannot be run is named and skipped, never guessed.
4. **One comparison table:** each rival's operational definitions (what one step is, what carries to the next, who executes, when it is
   graded) next to ours. A row where ours differs is argued, not assumed.
5. **Definition contract:** for every property the novelty claims ("long horizon", "hard", "memory"), quote its definition from at least 2
   rivals and map our design onto it row by row (their words, our design, yes or no). Any "no" stops the build until the owner decides.
6. **Owner read-back:** send the 5 PDFs, ask the owner to mark them up by hand and send them back, read every page of the marked copies and
   write back what the owner understood, where it differs from the paper, and the open questions. No build until the owner confirms.

## Level 2: scale 0, 1, 10, N with three gates at every stage

| 🪜 Stage | 🔢 Items | ✅ Gate before the next stage |
|---|---|---|
| 0 to 1 | 1 | all metrics computed and sane; cheating check; rule check; the owner sees the one item end to end |
| 1 to 10 | 10 | all metrics again, spread looks real; cheating check per item; rule check |
| 10 to N | N | the same gates, sampled; any FAIL stops the run and returns to the last good stage |

- **All metrics:** every number the claim needs, from the real pipeline, with its expected range written before the run.
- **Cheating check:** a fresh auditor with no context checks that nothing hidden decides the score, that guessing passes at most the stated
  floor, and that the grade comes from the simulator or scorer, never from text we wrote.
- **Rule check:** the standing rules and the task's own rules file pass, item by item.
- Each gate is one row in the plan file with its numbers; the next stage starts only after the row is written.
- **The owner signs one item per stage** (at 1 and at 10): every step with what goes in and what comes out, signed in chat.
- **Dependency check** for an item claimed to have several steps: change one early step to a wrong one and recompute what the later steps
  need. If nothing later changes, the steps are independent, whatever the design calls them.
- **A kill date per stage**, written in the plan; a stage whose gate has not passed by then goes back to the owner instead of running on.

🧒 ELI5: try one, check it really works and nobody cheated, then ten, check again, then all of them.

## Level 3: the GPU pipeline pilot

| stage | pilot size | real model, real GPU |
|---|---|---|
| data | a slice of the real arm (default 4,000 items) | same converter, same filters |
| copy stage (supervised) | 30 steps | the shared recipe unchanged |
| graded stage (reinforcement) | 30 to 50 steps | the shared recipe unchanged |
| scoring | 200 questions per dev set, every trained stage and the base model | the real scorer and backend, test-style prompts |

Budget: at most 5% of the full run's GPU time. Test sets never judge a pilot; dev sets only.

**Seven checks, all must pass:**

1. **Speed.** Steady step time, GPU busy percent (floor 85 while training) and MFU against the 50% target; the full run's hours and dollars
   extrapolated and written down. A speed change enters the recipe only if it passes the project's genuine-gain test (same samples and
   tokens, losses within 1%, neighbours not slowed, worst batch fits).
2. **Memory.** Peak at most 95% of the GPU with every lane that will share it running, and the arm's 64 heaviest items run 2 steps at its cap.
3. **Learning signal.** Loss falls from a sane start (a loss of 20 at step 1 was image tokens in the loss: a bug, not a hard task).
4. **Answer format at test time.** For every trained stage read 20 raw answers per dev set: they stop after one answer, repeated lines
   under 2%, parse failures no worse than the base model's.
5. **Scores.** Every stage's dev scores through the real scorer: none below chance, no set more than 10 points under the base model without
   an explanation.
6. **Resume.** Kill the pilot once mid-stage; it resumes from its checkpoint and repeats no finished work.
7. **Cleanup.** After each step the GPU memory is back to what the other lanes hold (no orphaned engine processes).

A failed check is fixed and the pilot rerun; the full run starts only after a clean pilot.

**Report:** one line in the plan's decisions log: date, what was piloted, each check's number and pass or fail, the extrapolated hours and
cost.

**No installs into a live environment.** Never install, upgrade or remove a package in the Python environment that a running job imports:
libraries test for optional packages at run time, so a job can die hours later on a package that appeared under it. Install into a copy of
the environment, or between steps with no job running. A new tracker or callback is switched on in a queue only after a 3-step real-model
run with it on passed. The same holds for a shared runner: add a new feature's import lazily inside its own code path.

**A rental is a long block.** Plan a rented box as hours times job slots, with a queue that starts the next audited job when one ends; the
pilot is the first hour of the block.

## General lessons from batches that failed late

1. **One test call per model API before a counted round.** Send one short real request to each model in the round through the same wire and
   record the reply time. A model with no reply within its limit is fixed first (provider status, tier, cap, timeout); then the round
   starts. Mid-run hangs belong to the wire's re-sends.
2. **Sweep a fix on every case before the full check.** A change to a scripted step first passes all cases at once (every position, every
   variant), not one full check per guess; five full checks each found one more case. Only a full sweep pass starts the full check. While
   a sweep is open, report the ETA as "after the sweep passes", never as a fixed time. Run only what changed (cameras off, from every saved
   state at once), re-grade saved end states first (seconds), and re-prove only the links into and out of a changed step.
3. **Start-check every cell.** A pilot of one cell tests one runner. Before any batch, run each cell's exact launch command through its
   gates with no simulator (model allowed, tier allowed, adapter present, counted gate) and launch nothing if one refuses. A start refusal
   graded as a lost run must never spend the one re-run: the re-run is guarded by the same check.
4. **A frozen copy must run itself.** A pilot passes only when its log's command line names the copy's own folder AND the copy's own
   evidence line is in the record (the changed prompt text, the new overlay file). A VALID end line alone proves nothing about the copy.
   Make a frozen copy with the project's freeze command, never by copying another copy, and make the launchers refuse to start unless
   the base-folder variable equals the copy's own folder. Copies made by hand kept the old folder, so every run in them ran the old code.

## What earlier pilots catch

| failure | found after | a full pilot finds it in |
|---|---|---|
| graded model repeats answers at test time | 11.5 GPU hours | about 20 minutes (check 4) |
| 230 s step from one slow kernel | first real step | minutes (check 1) |
| loss 20 from tokens that should not be in the loss | first real step | minutes (check 3) |
| model loaded in float32 and spilled to CPU | first real step | minutes (check 1) |
| inference engine kept 80 GB after exit | a scorer crash | one step (check 7) |
| scorer and copy stage starting in the same second | a scorer crash | the shared-lane pilot (check 2) |
| package installed into the live environment | 2 crashed runs | never: see the live environment rule |
| a canary import turned autograd off | 2 failed arms | minutes: a 3-step real-model run with the tracker on |

## Accident log

Every sunk hour, lazy shortcut or drained resource gets a row in the project's accident log (profile key `accident_log`), with the rule that
stops it, in the same turn it is spotted. Read it before any long check.

Related: `research-skills:audit-novelty` (the strip test and the rival search of Level 1), `research-skills:gpu-watchdog` (keeps the GPU
busy while the long job runs), `research-skills:ask-user-question` (a failed check that needs a recipe change is the owner's decision).
