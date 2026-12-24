---
name: research-direction
description: What to do when OURS falls behind a rival on the results table - a fixed loop that names the gap with numbers, blames the DATA curation before the recipe, web-searches each failure cause and its fix with sources, rejects fixes that would change the shared recipe (a rival gets the same recipe), leak the test set, or drop a no-human-labels claim, and ends in one table (cause, why it bites us, fix, in plan, source) plus a five-bullet plan that becomes queue entries. Also an autoresearch mode for overnight probes, the newest-model rule for any API step, one vendor per role, a plan agreed in chat goes into the project's TODO file in the same turn, and environment work is scored by environment metrics. Use whenever a new OURS row lands below a rival, or the owner asks for the next direction.
---

# /research-direction: the next direction when OURS is behind

Three faults this loop prevents: accumulating data is not novelty; a held-out check on the TEST benchmark is leakage; a bigger model is not a
data fix when the rival won at the same size.

**Project facts** live in the project's `.claude/skill-profiles/research-direction.md`, one ```json block (unknown keys refused; defaults
below with no profile). Keys: `todo_file` (where a settled plan gets its row), `todo_tables` (their names and column count),
`transcripts_dir` (session transcripts searched for plans not yet written down), `shared_recipe` (what OURS and every rival share),
`program_file` and `log_files` (autoresearch mode), `queue_file` (where plan bullets become entries), `product` (`environment` turns on the
last section), `environment_metrics`, `judge_roles` (role to vendor), `notes`.

## The loop

1. **Name the gap in numbers.** Read the newest results table: the OURS row against the best trained rival and the target, every metric,
   plus the per-sample wins (how many of N samples on each metric) and a small qualitative strip.
2. **Blame the data first.** Every OURS arm and every rival share ONE recipe by design, so a recipe change is never a way to beat a rival:
   whatever recipe OURS gets, the rival reruns under it too. Causes must live in what OURS trains on: target quality (whose labels, at
   what ceiling), input realism, source count (how many real inputs feed the generator), selection (what the filter keeps and drops), and
   cycle dynamics (does the new batch score higher than the last under the same judge). Recipe or capacity changes belong to a separate
   technique ladder, applied to OURS and rivals alike.
3. **Web-search each cause and each fix.** At least one source per cause and one per fix (a paper, a lab blog, a textbook chapter); quote
   the mechanism, not the abstract. Keep the URLs as `[S1]` keys under the table.
4. **Reject before you recommend.** A fix is out if it (a) changes the shared recipe for OURS only, (b) uses the reported test set for
   selection, stopping or tuning (validation is a held-out slice or the dev shards; the test set is scored once for the arm chosen without
   it), (c) adds human labels or a rival's labels to OURS when the project claims none (its inputs may be used, its labels never as
   targets), or (d) is a collapse guard dressed as a method: accumulating old batches is allowed only as a guard and must be reported
   against the batch-only variant.
5. **Novelty test.** State the one number that must move for the cycle to be alive: the new batch's judge and round-trip means must exceed
   the previous batch's under the same judge. If they do not, say the loop is dead weight; do not soften it.
6. **Deliver two things.** A table `| # | failure cause | why it bites us | fix | in our plan |` with `[S]` keys, and a five-bullet plan in
   cost order where every bullet is a queue entry, a script or a measurement with its owner file named.
7. **Honesty rules.** Mark every unmeasured claim as a hypothesis; never round a rival down or OURS up; if the best available answer is
   "the data ceiling is the seed model and no cycle can pass it", write that.

## Data-side levers

| lever | what it is |
|---|---|
| target quality | labels made by the strongest model available, then a reward band with a threshold rising per cycle |
| input realism | a judge criterion on the input before a sample enters the pool |
| source count | more real inputs as cycle sources (their labels never as targets) |
| selection | band stratified by the factors that matter (size, scene type) |
| cycle dynamics | batch judge mean per cycle, batch-only vs accumulated |

## Autoresearch mode: programming the program, not the model

The public autoresearch pattern gives an agent one editable file, a fixed training budget, one metric and a keep-or-discard loop; the human
edits only the program file. This port keeps the four ideas and changes what the agent may touch, because the recipe is frozen and shared with
the rivals:

| autoresearch | this port | why |
|---|---|---|
| the one file the agent edits | the data recipe config: reward weights, keep fraction, strata bins, realism threshold, label-maker checkpoint, source pools | the levers live in the data; the training recipe never moves for OURS alone |
| a fixed wall-clock budget | a fixed update count at the shared hyperparameters on the candidate batch | updates, not minutes, so a preempted probe still compares |
| one metric | the validation means on the held-out slice, never the test set | the test set is scored once for the arm chosen without it |
| keep or discard against the incumbent | keep the batch recipe if the probe beats the incumbent probe on the chosen metrics with a paired bootstrap CI excluding zero on at least one; otherwise discard and web-search the failure before proposing the next edit | the diagnose step is what autoresearch lacks |
| the program file edited by the human | the profile's `program_file`: goal, constraints, levers, metric, budget, log format, stop rule | the owner tunes the org code, not the yaml |
| the experiment log | the profile's `log_files`, one row per probe: config diff, batch stats, probe metrics, verdict, source of the idea | the morning read |
| the proposer between runs | this session while it is awake; overnight a hosted model in the proposer role reads the program and the log and returns the next config diff as JSON | no human at 3 a.m. |

Fidelity rule: a short probe ranks batches, it does not predict the full run. Every few probes the incumbent gets one full run plus eval to
confirm the ranking; a probe verdict is a hypothesis until then. Kill rule: a probe whose batch scores below the previous batch under the
same judge (novelty test) is discarded before any GPU time. The loop never launches compute itself (it appends queue entries); a proposal may
name only an available source; the incumbent is the first probe of a night so every verdict has a baseline under the same budget.

## Who judges: one vendor per role

Each judging role (the filter that scores candidates, the evaluation judge, the proposer) uses its own vendor, so no model is graded by its
own maker and no model is trained toward its own grader. The filter judge and the evaluation judge never share a vendor; the proposer is a
third, so its choices are not steered by either judge's taste. The role-to-vendor table is the profile's `judge_roles`.

## Model choice for any API step: the newest the key can reach, cost is not a factor

Before any API call that generates, edits, judges or proposes, list the provider's models WITH THE KEY IN USE and pick the newest member of
the wanted family: the highest creation date or version number or model-id date, the dated snapshot over the bare alias, a general-availability id over
a preview when both exist.

Rules: (1) never hard-code an id from memory or a web page; (2) cost, speed tier and quota are not selection criteria, the family's most
capable variant wins over its fast one; (3) record the resolved id, its listing date and the listing time in the results row and the runbook
block; (4) web sources settle capability facts only, the id always comes from the listing; (5) re-list at the start of every batch, and a run
that spans a release keeps the id it started with and says so.

## A plan agreed in chat goes into the TODO file in the same turn

A plan, stage or task settled between the owner and Claude lived only in chat once, and a later status picture called it missing. Rule:
when a plan is settled, add its row to the profile's `todo_file` (in the right table, with the table's columns) before the turn ends, and
say so in the reply. Before any status picture or "not in the TODO file" statement, search the recent session transcripts (the profile's
`transcripts_dir`) for plans not yet written down.

## When the product is an environment (profile `product`: `environment`)

The hill climb tunes the environment, not the trainer. Environment work is scored by metrics any downstream trainer benefits from: a
standard reset, observe, act, reward interface; learning signal (the share of saved states where a reference model's 8 tries are neither
all pass nor all fail, since a group with no spread gives a gradient method nothing); tries per GPU hour; grader agreement with people; and
cheat agents earning nothing. Two limits stay: the frozen benchmark and its graders never change (only a training copy does), and one plain
training run on locked rooms proves the environment teaches. A plan that tunes training knobs for one model's score is the wrong plan.

Related: `research-skills:audit-novelty` (the claim a new direction makes), `research-skills:tables-md` (how the table is written), `research-skills:audit-pii`.
