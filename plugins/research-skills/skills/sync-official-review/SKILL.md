---
name: sync-official-review
description: Keep a project's official peer reviews, their ELI5 pictures and their TODO rows in step whenever a new review lands. A pasted OpenReview page or e-mail in <project>/overleaf/official_review/ becomes a tidy .md (headings, sub-headings, bullets, colorful emojis; every review word kept, PII removed, proved by a word check against the raw paste), one ELI5 picture card under every reviewer point (strength, weakness, suggestion, decision, scores, with a FIX ASKED strip on each weakness), its points merged into the review TODO file (issue, fix asked, fix under the current direction), live status dots plus one picture per TODO section, and the decision recorded in the project's venue tables. A plugin hook notices a raw paste (or a review with no cards) at the owner's next message and asks the session to run this skill. Use when a review, meta-review or decision arrives, on /sync-official-review, and when the owner says official review, reviewer comments, ELI5 visuals for reviews, review TODOs or auto-sync.
---

# /sync-official-review: a new review in, everything that depends on it updated

Owner, Mon Dec 14 2026 (after the Bench2Evidence accept): "create a NEW SKILL ... so that other projects can also use it, to add colorful
emojis, headers, sub-headers for better readability without removing any official text, except PII, VISUALs in official_review/<venue>*.md
and in official_review/TODOs*.md ... to AUTO-SYNC". Owner picks the same day: the name sync-official-review; a hook notices the raw paste
and the session runs the skill (no paid API, so a person-checked session writes the card words); critiques that no task answers also get
rows in the living TODO file.

🧒 ELI5: copy the reviewers' words, tidy them without changing a word, draw one picture per point, and give every complaint a to-do line
whose dot turns green when the work is done.

**Project facts** live in `.claude/skill-profiles/sync-official-review.md`, one ```json block. Unknown keys are refused.

| 🔑 Key | 🧾 Holds | Default |
|---|---|---|
| `review_dirs` | folders holding the review .md files, each with its cards file (note 1) | the official review folder (note 1) |
| `stem_strip` | regex removed from a file name to name its card folder (note 2) | none |
| raw backup dir | where raw pastes (with names) are kept, off the repo (key name in note 3) | none: ask |
| `todo` | the review TODO file: `file`, `sources` (living TODO files with a "Status" column), `row_id`, `task_id`, `cover`, `labels`, `sections`, `skip_marker`, `pictures_dir` | no TODO step |
| `decision_targets` | files and pages where the decision is recorded | none |
| `notes` | project rules the session must keep (double-blind venues, frozen drafts) | none |

Notes: (1) default `overleaf/official_review`, cards in `visuals/cards.json`; (2) the `_review` ending is always dropped, then the regex: `AAAI_2027_Workshop_MATH4AI_review` becomes `MATH4AI`; (3) the key is `raw_backup_dir`; (4) `<venue>_submitted_frozen.pdf`; (5) the template is `rows_good_bad`.

## Step 0: the hook (automatic)

`review_watch.py --prompt` runs at every owner message in every project with the plugin. It reads the profile's review folders (without a
profile: `overleaf/official_review/` and `papers/*/overleaf/official_review/`) and tells the session, once per file version, about a .md that
still holds OpenReview page chrome (a raw paste) or, where a profile exists, a review with no cards. The session then runs Steps 1 to 6.
Selftest: `python3 -I <this skill's folder>/review_watch.py --selftest` (6 of 6).

## Step 1: back up the raw paste, then tidy it

1. Copy the raw paste to `raw_backup_dir` before touching it: it carries author names and the logged-in user, and never goes in the repo.
2. Rewrite the .md in place, in page order, the way the earlier copies in the folder look, and name it `<venue>_review.md` beside
   `<venue>_submitted_frozen.pdf` (owner, Tue Dec 15 2026: "add _review as suffix to review only *.md files"); a paste saved under another
   name is renamed with `git mv` and every link to it moves in the same change (`grep -rn "<old name>"` prints nothing afterwards):

| 🧩 Part | ✅ Rule |
|---|---|
| 🏷️ Title line | `# 📄 Official reviews: <venue>, submission <n> (decision: <decision>, <weekday date>)` |
| 🔒 Note | a blockquote: what was removed, and the submitted PDF beside it (named as in note 4, with its md5 or commit) |
| 🗂️ Sections | `## 🗂️ Submission`, `## 🏁 Paper Decision`, `## 📝 Official Review by Reviewer <id>`; inside, `### 💪 Strengths`, `### ⚠️ Weaknesses`, `### 💡 Suggestions`, `### 🌉 Relevance, rating and confidence` (use the review's own heading words) |
| 🔹 Points | one bullet per reviewer paragraph or point, so each can carry its card; field names in bold (`- **Rating:** 7: ...`) |
| ✂️ Removed | site menus, author names, affiliations, the logged-in user, e-mails (`[removed]`); nothing else |
| ➗ Math | `[math lost in copy]` where the paste dropped a symbol |

3. Word check, and read every REMOVED run (only menus, names, affiliations, e-mails may go):

```bash
python3 -I <this skill's folder>/check_review_words.py <raw paste> <formatted .md> [--full]
```

## Step 2: one ELI5 card per reviewer point

Add one row per point to `<review dir>/visuals/cards.json` (one JSON object per line), then render and insert:

```bash
python3 -I <this skill's folder>/review_cards.py --root <project>    # renders visuals/<stem>/NN_<kind>.png, inserts each image under its point
```

| 🔑 Field | Holds |
|---|---|
| `file`, `anchor`, `nth` | the .md and the start of the point's line (`nth` when the start repeats, e.g. two `- **Rating:** 7` lines) |
| `kind` | strength, weakness, ask (suggestion), fix (revision), reason, decision, scores, meta, chair_liked, chair_concern, chair_ask |
| `who`, `head`, `sub` | the reviewer; one kid-words sentence; an optional second line |
| `tpl`, `args` | the toy picture: votes, chips, meters, stars, checks, boxes, puzzle, roads, crowd, bars, range, rulers, link, arrows, twins, magnifier, blueprint, tower, pit, shortcut, knobs, fanout, sizes, scale, seeds, attack, grid, gap, good and bad rows (note 5; read an existing card for each one's args) |
| `fix` | the fix the reviewer asked for, in their words ("(implied)" when they named none): every weakness, concern and revision card has one |

Rules: reviewer points only (not submission fields, checklists or our rebuttals); every number on a card comes from the review itself (a
sketch is labelled as one); no card for a plain summary. The script refuses an unknown kind or template, an anchor that is missing or
ambiguous, and any change to a review word; a second run changes nothing. Open every new card before calling it done (clipped labels,
overlaps).

## Step 3: the review TODO file

In `todo.file`, one row per issue across all reviews: `| **O<n>** issue (who) | 🔧 fix asked by reviewer | 🧭 fix under the current direction (task ids) |`.

- A point that repeats an earlier issue is merged into that row: add the reviewer, and the new part of the ask.
- A new issue gets a new row in the section it belongs to, or a new section (add its question, toy and labels to the profile).
- A critique no planned task answers also gets a row in the living TODO file (an R row with a Status column), so a task id exists whose
  status can turn the dot green.
- `cover` in the profile marks rows where our plan meets only part of the ask (`part`, never green) or drops it (`none`, grey).

```bash
python3 -I <this skill's folder>/todo_status.py --root <project>     # dots in both fix columns + one picture per section; fails on an unknown task id
```

Dots: 🟢 done · 🟡 partly or running · 🔵 queued · 🔴 open · ⚪ skipped. A living-file Status cell is read by its first symbol: ✅ done, 🟡 or 🏃 partly or running, ⏳ or 🔒 queued, 🔴 or
⛔ open, ⚪ 🔵 or 🗑️ skipped (🏃 ⛔ 🔒 added Tue Dec 15 2026 for hospitalbench-lab's legend; before, its 8 running, blocked and locked
tasks were refused as unknown ids). Each section starts with its picture: the section's kid question, a toy
(roads, race, board, doors, grid, page, box, receipt), every issue with its reviewer dot and our dot, and two bars (reviewer asks met, our
fixes). Run it from the project's 15-minute cron so the dots and pictures follow the living TODO file.
A second list (profile `sync-official-review_<name>.md`, such as the lessons from other people's papers) runs in the same call.

Needs column (owner, Mon Dec 14 2026: "should we add 1 more column for {resources: {human-rater, GPU, non-GPU, etc}} ... keep the column as
concise as possible"; picks: filled by the script, only what is left, an emoji plus one word each, GPU and CPU must look different). With
`todo.resources` in the profile, every table of review rows gets a fourth column, for example `🖥️ GPU 👥 raters`: the kinds of work its
unfinished tasks still need. A task's kind comes from its section heading in the living TODO file (`resources.sections`, heading text
without its emoji), unless its Status cell carries a marker emoji (`resources.markers`), which then replaces it, so a partly done task
names only what is left. A row whose tasks are all done shows the `done` kind, a row with no task id `untracked` (or `dropped` when its fix
is skipped). `kinds` must name done, untracked, dropped and every kind the sections and markers use. Selftest: `todo_status.py --selftest`
(15 of 15).

One need per row (hospitalbench-lab owner, Tue Dec 15 2026: "is it possible to split the rows so that each row has only 1 Needs"; pick
"Split: one row per need"). `resources.priority` (a list of kinds) keeps only each task's first kind in that order, so a paid-model run
that also needs the GPU shows as `api` alone. Split an issue that needs several kinds into rows `O11a`, `O11b` ... (set `row_id` to
`O\\d+[a-z]?`): each row lists only the tasks of its kind. The reviewer dot on every sub-row shows the whole issue, and our dot shows that
row's tasks. `cover` and `labels` fall back to the issue's own id. Deferred work keeps its real need (owner, Tue Dec 15 2026: "mention [later(API), later(GPU)] as needed"):
`resources.compose` {"later": {"api": "later_api", "gpu": "later_gpu"}} turns a task marked both later and API into `later_api`.

```json
"resources": {"header": "🧰 Needs",
  "kinds": {"gpu": "🖥️ GPU", "raters": "👥 raters", "cpu": "✍️ CPU", "api": "💵 API", "owner": "👤 owner", "done": "✅ done",
            "untracked": "❔ untracked", "dropped": "⚪ dropped"},
  "sections": {"Human rating": "raters", "Non-GPU tasks": "cpu", "GPU tasks": "gpu"},
  "markers": {"👥": "raters", "✍️": "cpu", "🖥️": "gpu", "💵": "api", "👤": "owner"}}
```

## Step 4: record the decision

Every entry of `decision_targets` (a submissions table, a venue table, a deadlines page) gets the decision, the date, the ratings and a link
to the tidy review. Read the venue's site for what the decision means (camera-ready date, presentation format, registration) and put what
needs the owner (money, travel, a frozen draft) on buttons.

## Step 5: gates, push, show

- Tables: `/research-skills:tables-joined-words` on every file whose tables changed.
- Scan the staged diff for author names and e-mails before committing; stage files by name; push.
- Show the owner the new cards and section pictures in the chat (contact sheets, in reading order).

## Step 6: stop

Report in one line: the review, the card count, the new and merged TODO rows, and anything that needs the owner.

Scripts in this folder: `check_review_words.py`, `review_cards.py`, `todo_status.py`, `review_watch.py`, `profile_util.py`. They need Pillow
and the DejaVu fonts. A project may keep thin wrappers that call them (cita_ecliptica does, so its cron path never changes); renders are
byte-identical under one Pillow version.
