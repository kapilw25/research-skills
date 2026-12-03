---
name: knowledge-base
description: Keep ONE knowledge-base folder as the only copy of every figure, table and number a project publishes, and prove on every run that it is up to date and that every open paper draft and every website uses it and nothing else. Step 1 runs the project's update commands and says whether the folder was already current (YES) or stale and now updated (NO, updated now); step 2 refuses a second copy (an old folder name that is no longer a link into the folder, or a same-name file elsewhere); step 3 rebuilds each open draft (frozen ones skipped) and reads its LaTeX log to prove every figure, table and number file came from the folder; step 4 publishes the sites and checks the pushed and live copies byte for byte. Use on a schedule (every 15 minutes), after any result lands, before any draft is sent, and when the owner says knowledge base, single source, one copy, stale figure, outdated site, drift, or "why is the website different from the paper".
---

# /knowledge-base: one folder, every figure, table and number, used everywhere

A figure redrawn by a second script, a table copied into a draft folder, a site that kept last week's picture: each copy drifts on its
own, and a reader finds the drift first. This skill makes the copies impossible to keep quietly: the project names one folder, every
consumer reads from it, and a script checks that on every run.

**Project facts** live in the project's profile, `.claude/skill-profiles/knowledge-base.md` (one ```json block): the folder, the
commands that update it, approved (pinned) items, the old names that must now be links into it, the folders to scan for second copies
(with an allow list, each entry with its reason), the drafts with their build commands and frozen marker, the publish commands, the
release manifests, and the pushed and live copies to compare. Nothing project-specific is written here.

## Step 1: run it

```bash
python3 -I <this skill's folder>/kb_sync.py                  # from the project root; exit 1 = a FAIL row
python3 -I <this skill's folder>/kb_sync.py --check-only     # no update, build or publish: read and compare only
python3 -I <this skill's folder>/kb_sync.py --rebuild        # rebuild every open draft even when nothing changed
python3 -I <this skill's folder>/kb_sync.py --selftest
```

| Step | Says | Fails when |
|---|---|---|
| 1 updated | YES, or NO, updated now (with the changed files) | an update command fails; a pinned (approved) item no longer has its recorded sha256 |
| 2 one copy | each old name is a link into the folder; no second copies | an old name became a regular file (a writer replaced the link) or a same-name file sits outside the folder |
| 3 drafts | rebuilt (when the folder changed or the PDF is older than an item), every file read is from the folder | a build fails, or the LaTeX log shows a figure, table or number file read from outside |
| 4 sites | published; every shipped picture and table comes from the folder; pushed and live copies equal the folder's | a manifest ships from outside, a pushed or live copy differs (pending for `grace_min` after a change) |

The folder's `manifest.json` lists every item with its sha256; it is rewritten only when an item changes.

## Step 2: moving a project onto it (once)

1. Rebuild every open draft first and keep its text (`pdftotext -layout`) as the baseline.
2. Move each figure, table and number file into the folder with `git mv` (history kept); delete byte-identical copies; two different
   files with one name get two names (the frozen draft's one is renamed, never the open drafts').
3. Turn each old folder or file name into a relative link into the folder, so every script that writes there now writes into the
   folder. A frozen draft's own different file stays, on the allow list with its reason.
4. Put the folder first on each open draft's search path (`TEXINPUTS`), rebuild, and require **0 changed text lines** against the
   baseline before anything else changes. Number updates come after, as their own step, so the owner sees each change.
5. Ship site pictures straight from the folder (release manifests point into it); a site's own redraw of a paper figure is retired.

## Step 3: report

One line per run in the scheduled sync ("knowledge base PASS" or the FAIL rows). On a FAIL: fix the cause in the same turn (the row
names the file), never by adding it to the allow list without a reason the owner can read. When step 1 says NO, show the owner what
changed in each open draft (before/after crops), because a stale number was in front of readers until then.

Requirements: Python 3 (standard library only); the drafts' own LaTeX toolchain for step 3.
