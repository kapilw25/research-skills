---
name: audit-ablation-coverage
description: Inventory every ablation and experiment a research repo has finished, is running, has queued or plans (from the TODO tables, results folders, config registries and queue files named in the project's profile), then check each one against one or more paper PDFs (local paths or GitHub PDF URLs) and classify it per draft as COVERED in a table, a figure or a mention, MISSED (finished but absent), PENDING placeholder, SKIPPED by a documented choice, or not yet run. Prints an experiment x draft matrix, the finished results that are missing or only mentioned where a table would fit, the evidence per cell, and every inventory entry no experiment claims. Use before a submission or rebuild, after a GPU result lands, when drafts for several venues diverge, and when the owner says ablation, coverage, missing result, what is in the paper or results per draft.
argument-hint: [draft.pdf | https://github.com/<user>/<repo>/blob/<branch>/<path>.pdf ...]
---

# /audit-ablation-coverage: is every finished result in every draft that should carry it?

**Project facts** (where the inventory lives, which TODO tables and columns hold status, the per-draft plan table, results globs,
registries, the drafts, and each experiment's identifying keywords) live in the project's profile:
`.claude/skill-profiles/audit-ablation-coverage.md`, a ```json block the script reads. This file holds only the method and is the
same in every project.

## Step 1: run the matrix (script)

```bash
python3 -I ${CLAUDE_SKILL_DIR}/check_coverage.py                     # drafts from the profile, run from the project root
python3 -I ${CLAUDE_SKILL_DIR}/check_coverage.py a.pdf https://github.com/u/r/blob/main/paper.pdf --profile P --json out.json
```

GitHub blob URLs are fetched as raw files into a fresh temp directory and read as data only. Exit 1 when a finished experiment is
MISSED from a draft whose plan includes it.

How the script decides, so a surprising cell can be checked by hand:

| Step | Rule |
|---|---|
| Status | TODO rows matched by the experiment's `todo` regex; a row's leading status symbol wins over words in it (a "⏳ code done, queued" row is queued); several rows take the least advanced; a results file alone means done; a registry entry alone means registered |
| Plan | the per-draft plan table: a ✅ cell plans the result for that draft; any other cell leaves it out, with the row's note as reason |
| Found | any keyword regex (case-insensitive) in a pdftotext `-bbox-layout` block |
| Table or figure | a caption block ("Table N:", "Figure N:") claims itself and the short-line blocks of its column above it, up to the first prose paragraph (below it when nothing is above) |
| Placeholder | the hit block holds n/a, pending, TBD, ⏳ or ??? |

| Class | Meaning | Action |
|---|---|---|
| TABLE / FIGURE / MENTION | finished and shown (COVERED-table, -figure, -mention) | MENTION of a numeric result where a table row fits is listed as a gap |
| MISSED | finished, planned (or no plan row), not found | add it, or record why it is left out in the plan table |
| PLACEHOLDER | not finished, the draft holds a placeholder (PENDING-placeholder) | fill it when the result lands |
| EARLY-T / -F / -M | not finished but already shown | check the shown number is updated when the run lands |
| SKIPPED | left out by the plan, or the experiment is closed (reason printed; "stated:" quotes the paper's own reason) | none |
| NOT-YET | not finished, not shown, nothing to do yet | none |
| UNVERIFIED | only a registry entry, no status anywhere | the owner says whether it is finished and belongs in a paper |

## Step 2: read the gaps (Claude)

For each MISSED, MENTION gap, EARLY and UNVERIFIED cell: open the page the evidence names and confirm the keyword is the
experiment and not a homonym (a word in related work, a dataset name). A false hit or miss is fixed in the profile keywords, then
the script is run again; the matrix that goes to the owner is the rerun.

## Step 3: report

Paste the matrix, the gap table and the UNMAPPED table. Every UNMAPPED entry is added to an experiment in the profile or to the
table's `ignore` list; no inventory row is dropped silently.

## Step 4: stop

This skill reports. Adding a result to a draft is a paper edit and goes through the project's normal build and gates.

Related: [audit-paper-checklist-discrepancy](../audit-paper-checklist-discrepancy/SKILL.md) (row C11 points here).
