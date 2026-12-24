---
name: naming-prefix
description: Name similar files and folders with a shared KIND prefix so they sort together (log_hourly.md, log_12hour.md, jobs_hourly.md), and check a folder for names that break it. Use whenever creating or renaming a file or folder that has siblings of the same kind (logs, job lists, plans, trackers, audits, sheets), and on /naming-prefix.
---

# /naming-prefix: the kind first, so siblings sort together

Why: `hourly_log.md` and `12hour_log.md` sat apart in a folder listing because the kind ("log") came last. Fix: `log_hourly.md`, `log_12hour.md`.

**Project facts** (the kind words, number schemes that come first, the run-folder pattern) live in the project's profile,
`.claude/skill-profiles/naming-prefix.md`, one ```json block. Keys: `kinds`, `skip_dirs`, `number_schemes`, `run_pattern`, `run_skip`,
`run_name`, `run_hint`. Unknown keys are refused; with no profile the defaults in `check_prefix.py` apply.

## The rules

- A file or folder that has siblings of the same kind starts with that kind: `<kind>_<what>[_<date>].<ext>`. Default kinds: `log_` (time logs), `jobs_` (scheduled job lists), `plan_` or `pNN_` (plans), `audit_`, `sheet_`, `run_`, `tracker_`.
- Existing number schemes stay and come first where the project sets them: notes `vNN_`, plan folders `pNN_`, plan files `NN_`, figures `v<i>_`. The kind prefix is for files that have no such scheme.
- **Look before naming.** `ls` the siblings and copy their pattern. A new folder that breaks the pattern of every sibling (a figure folder named by topic where all others carry a day number and a renderer) is a slip: rename it and log the slip.
- **A rename moves every reference in the same change:** links in .md files, scripts, scheduled job prompts, skills, memory notes. `grep -rn "<old name>"` over the repo and the memory folder prints nothing afterwards.
- **Archives keep their old names inside `legacy/`.** They are records, not live siblings.
- **Run folders** follow the pattern the project names in `run_pattern` (for example `dayNN_<at most 5 words>_<id>`). Every script that makes a run folder builds its name through one function, and every rename is added to the project's rename record. `--runs <folder>` lists folders that do not match (`legacy/` and `episodes/` skipped).
- **One version prefix names one file.** In a notes folder a `vNN` prefix is held by a single file; siblings of one version are lettered `vNN_a_`, `vNN_b_`, in reading order (letters keep their old meaning where prose already uses them). `--notes <folder>` exits 1 on any shared prefix and counts `legacy/` too, so a new note never reuses a number.
- **Unused notes go to `notes/legacy/`** with their `vNN` name unchanged, so the version order still reads. A note that no live work reads (no current plan, task file or script uses it) moves with `git mv`, then every path that names it is fixed (links re-resolved, code paths). The live plan and its data sources stay. A stale second copy of a spec is retired to `legacy/`, never regenerated or merged.

## Check

`python3 -I check_prefix.py [--root DIR] <folder> ...` lists every file whose name holds a kind word anywhere but first (`hourly_log.md` becomes `log_hourly.md`); `legacy/` and dot folders are skipped; exit 1 on any hit. `--runs` and `--notes` as above. `--selftest` runs 5 cases.

Add every slip to the project's log (date, wrong name, the pattern it broke, the rule that stops it).

Related: research-skills:plot-standards (figure file prefixes), research-skills:tables-md (the logs this was first applied to).
