---
name: audit-like-a-human
description: Look at every section of a web page (a dashboard, a posts page, a report tab) the way a first-time reader does, from pictures. A shooter saves one picture per table, chart and section and lints the DOM (overlapping or cut text, spill over 2 screens, text under 12 px, text dumps, the same filter or label twice, a bar drawn from a sentence, clocks in the wrong time zone, sideways scroll); then fresh read-only human-reader agents see only the pictures and say, per section, what a 5-year-old concludes in one look and which of 10 checks fail. The session fixes every FAIL in the page's generator, re-shoots and re-runs. Use before publishing a page people read, on /audit-like-a-human, and when the owner says screenshot, overlap, redundant, confusing, cluttered, 5 year old, single look, text dump, spilled or useless chart.
---

# /audit-like-a-human: look at each section like a first-time reader, then fix what a reader would trip on

The author knows the data, so every chart looks obvious to the author. Structure checks test the HTML, not whether a person can read
the picture. Two layers are needed: a linter cannot judge usefulness, and a reader cannot measure pixels.

**Project facts** (accepted findings with their reasons, default shooter options such as the tab and the allowed time zones, the pages
the project audits, reader window widths, where picture folders go) live in the project's profile,
`.claude/skill-profiles/audit-like-a-human.md`, one ```json block. Keys: `accepted`, `shoot_args`, `pages`, `widths`, `shots_dir`;
unknown keys are refused. This file holds only the method and is the same in every project.

## The procedure

1. **Freeze a copy** of the site folder (the page with its figures beside it) into a new picture folder named with a timestamp, so a
   builder that is still changing the page cannot move the pictures under you.
2. **Shoot and lint (layer 1)** as a background command (a whole page takes 2 to 3 minutes):
   `S=<this skill's folder>; bash $S/shoot.sh <site copy> <out dir> [--tab <panel id>]` then `python3 $S/like_a_human_check.py <out dir>`.
   Options: `--width N` (window width, default 1440; shoot each width in the profile's `widths`), `--only id1,id2`, `--scenes scenes.json`
   (named states of one section: reload, optional `hash`, `open` = selectors of `<details>` to open, `click` = selectors clicked in order,
   then one picture of the element `section`), `--hash '#frag'`, `--zones PST,PDT` (times must carry one of these zones),
   `--theme dark|light` with `--theme-key <localStorage key>`. The profile's `shoot_args` are added after the command line's own.
   The shooter opens the page at the width given, height 900, scale 1, picks the tab, saves ONE PNG per section and writes
   `<out dir>/sections.json`. The checker prints one table and exits 1 on any finding not in the profile's `accepted` list with a reason.
   A scratch Playwright lives in `SHOTENV` (default `${TMPDIR:-/tmp}/shotenv`); never install into a project environment.
3. **Fresh reading (layer 2).** Launch `human-reader` agents (this plugin ships one), at most 8 pictures per agent, all batches in one
   message so they run side by side. Give each ONLY picture paths, plus the time zone the page must show. Never give the page source,
   `sections.json`, the data or the conversation: an agent told what a chart means will find it clear.
4. **Merge** the rows into `<out dir>/report.md`: one table of at most 4 columns (section, one-look conclusion, FAILs, fix), the
   layer-1 table above it.
5. **Fix every FAIL** in the generator (never in the published HTML), or record the measured reason it stays (an `accepted` entry for
   layer 1, a line in report.md for layer 2). A FAIL is never closed by arguing with the reader.
6. **Re-shoot** into a new folder and run layer 1 again, then re-read only the sections that changed. Stop when no FAIL is open.
7. **Result line:** `👀 audit-like-a-human: sections <n>, layer-1 findings <n>, reader FAILs <n>, shots <folder>, top fix <one line>`.

## Layer 1: what the lint measures from the DOM (L1 to L8)

| 🔎 Rule | 📏 What it flags | 💬 Plain reason |
|---|---|---|
| 🟥 L1 overlap or cut | 🔹 two visible text boxes overlap, text cut by its container, a table wider than its box | 🔹 a word under another word cannot be read |
| 📏 L2 spill | 🔹 a section taller than 2 screens of 900 px | 🔹 a reader never sees the bottom |
| 🔬 L3 small text | 🔹 rendered text under 12 px, a picture drawn under half its native size | 🔹 unreadable at 100% zoom |
| 🧱 L4 text dump | 🔹 over 250 words of prose, a table cell over 12 words, a paragraph over 60 words | 🔹 a wall of words is not a single look |
| 🔁 L5 repeated control or label | 🔹 the same filter twice, the same legend entry twice, one label 4+ times in a chart | 🔹 the reader asks which one counts |
| 🧮 L6 number from text | 🔹 a bar or point whose tooltip holds a sentence cell | 🔹 the bar came from the first number in a sentence |
| 🕒 L7 clock | 🔹 a time in UTC or a raw timestamp, or (with `--zones`) a time without an allowed zone | 🔹 readers expect their own zone |
| ↔️ L8 sideways | 🔹 text or a box past the right edge of the window as shot, or sideways page scroll | 🔹 part of the page is out of view |

🧒 ELI5: a ruler goes over the picture and shouts when words touch, the page is too long, letters are tiny, words pile up, a switch
appears twice, a bar is drawn from a sentence, or a clock is in the wrong zone.

## Layer 2: what a human-reader agent writes (H1 to H10)

For each picture the agent looks once and writes the one-look conclusion, the one question the section answers, rows H1 to H10 and one
plain-words fix per FAIL: H1 one-look conclusion with a number or named thing, H2 no overlap, H3 fits, H4 plain words, H5 not a dump,
H6 useful, H7 nothing twice, H8 marks explained, H9 numbers complete (unit and count), H10 clock times in the zone the caller named.

🧒 ELI5: a stranger looks for one breath, says in one sentence what they learned, and ticks ten boxes.

## Rules for the fix

- Fix the generator, never the published HTML. A chart never plots a number scraped from a sentence.
- A filter lives in one place; a section taller than 2 screens is split or cut, not scrolled.
- Never weaken a rule to pass it: an `accepted` entry needs a measured reason, and one without a reason is ignored.
- A reader's "the numbers disagree" line is a data error until shown otherwise: find the cause in the generator first.
- A section that is closed or switched by clicks is shot state by state with `--scenes`. Look at the PNG first: a scene of a hidden
  tab gives an empty strip that the lint passes with 0 findings.
- Keep a picture folder under the name it was shot with (its `sections.json` records the site copy it was shot from); delete a failed
  try with `rm -r` instead of renaming it.

## A publish gate can use the layout digest

`layout_digest.py` fingerprints a page's layout (section ids and headings, control kinds, CSS text, script code; never numbers, rows,
times or JSON data). The checker records it in `<out dir>/layout_digest.json` when a folder passes. A project gate can then refuse a
publish whose layout differs from the newest passing folder, while a numbers-only rebuild still passes.

## Files

| 🗂️ File | 🧰 Job |
|---|---|
| 📸 shoot_sections.js | 🔹 pictures plus sections.json with layer-1 findings |
| 🏃 shoot.sh | 🔹 runs it with the scratch Playwright and the profile's shoot_args |
| 🧮 like_a_human_check.py | 🔹 layer-1 table, exit 1 on an open finding, `--selftest` |
| 🧬 layout_digest.py | 🔹 layout fingerprint, `--selftest` |
| 🙂 agents/human-reader.md | 🔹 layer 2, pictures only |

## Research sources

| 📚 Source | 🧪 What it gives | 🔗 Link |
|---|---|---|
| ⏱️ Five-second test | 🔹 show a screen once, then ask what the viewer understood | 🔗 [Lyssna](https://www.lyssna.com/templates/how-to-gather-quick-design-feedback/) |
| ✅ Evergreen and Emery checklist | 🔹 24 chart guidelines in 5 groups, each scored 0 to 2 | 🔗 [checklist PDF](https://stephanieevergreen.com/wp-content/uploads/2024/08/Data-Viz-Checklist-2024.pdf) |
| 🤖 Vision-model chart critique | 🔹 models find what linters miss and the reverse, so run both | 🔗 [arXiv 2602.20291](https://arxiv.org/abs/2602.20291) |
