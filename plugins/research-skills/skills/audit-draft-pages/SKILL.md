---
name: audit-draft-pages
description: Screenshot every page of every open paper draft, then refuse the set before any push or share when a draft has a blank or near-empty page, a figure or table caption that differs from the same figure in another draft, a figure or table that every other draft carries, a finished ablation missing, a failed project gate (overclaim, banned claims) or robotic tone; a fresh agent then reads only the page pictures. Use before pushing or sharing any draft, after any edit that should reach several venue drafts, and when the owner says blank page, discrepancy, consistency, all drafts, screenshot every page or not optimized.
---

# /audit-draft-pages: every page of every draft, checked before anyone sees it

Several venue drafts of one paper drift: a fix lands in one draft and not the others, a float leaves a page almost empty, a result
goes missing. The owner then spends review time finding it. This skill makes the drafts prove themselves first: it builds them,
takes a picture of every page, and refuses the whole set on the first problem.

**Project facts** live in the project's profile, `.claude/skill-profiles/audit-draft-pages.md` (one ```json block): which drafts are
open (name, PDF, .tex, build command), the page-fill threshold, captions allowed to differ, captions every draft must carry, and
the project's own gate commands (`{pdf}` and `{tex}` are filled in). Nothing project-specific is written in this skill.

## Step 1: build, screenshot, check (script)

```bash
python3 -I <this skill's folder>/audit_drafts.py --build --out <dir>     # from the project root; exit 1 = refused
```

| Check | Refuses when |
|---|---|
| blank or near-empty page | a page other than the last has ink over less than `min_page_fill` of its height |
| caption match | two drafts carry a figure or table whose first `caption_words` words match but whose full captions differ |
| figure or table missing | every other draft carries a figure or table this draft lacks, or a `required_captions` pattern is absent |
| finished ablations | the sibling audit-ablation-coverage check finds a finished result MISSED from a draft |
| project gates | any profile gate (overclaim, banned claims, figure count ...) exits non-zero |
| robotic tone | the sibling audit-robotic-tone check flags the abstract (runs on every build when `tone` is true) |

## Step 2: a fresh agent reads only the pictures

Give a fresh read-only agent (the human-reader agent of audit-like-a-human) only the page PNGs in `<dir>`, never the source. It
reports, per page: anything that looks empty, cut off, overlapping, duplicated, or a figure whose text is unreadable at 100% zoom.
Each finding is a FAIL like the script's.

## Step 3: report and stop

Send the owner the report table and the screenshots of every failing page. Do not push, share or send any draft to a judge while
anything fails, and never send drafts to AI judges on your own: the owner chooses when.
