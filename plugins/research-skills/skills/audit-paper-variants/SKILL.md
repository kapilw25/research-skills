---
name: audit-paper-variants
description: One source, many workshop drafts. Shared sections of a paper live once in a common/ folder that every venue draft pulls in with \input; each venue folder keeps only its venue parts (title, abstract, first paragraph, framing, venue switches). One build script rebuilds every draft and runs the page and tone gates per draft, a drift gate refuses stale copies and pasted paragraphs, then one fresh checker agent per draft reads its PDF pages for format problems. Drafts at or past their deadline are frozen and never rebuilt by a shared edit. Use in any project with several venue drafts of one paper, whenever a judge fix or a wording change should reach every draft, when creating a new venue draft, and when the owner says sync, all drafts, common parts, variants or venues.
---

# 🧬 audit-paper-variants: one source, many workshop drafts

**Why (measured):** three judge rewrites had to be typed into two drafts one copy at a time, 4 hours before their deadline, and 6 of 9
judge fixes made on a third draft had never reached those two drafts. One shared file would have carried them in one edit.

**Project facts** (the workshop folder, the venues file, the builder, the per-draft gates, the freeze marker and hours, where each
project stands) live in the project's profile, `.claude/skill-profiles/audit-paper-variants.md`. Keys: `workshop_dir`, `venues_file`,
`builder`, `gates`, `frozen_marker` (default `FROZEN`), `freeze_hours` (default 6), `common_dir` (default `common`), `page_shooter`,
`projects`. This file holds only the method; no script here reads the profile, so a project without one follows the defaults.

**Pattern sources:** one source with venue switches (CTAN [optional](https://ctan.org/pkg/optional) and [tagging](https://ctan.org/pkg/tagging)); shared snippets plus a drift check ([reusing shared content in docs](https://grafana.com/docs/writers-toolkit/write/reuse-content/reuse-shared-content/)).

**Legend:** 🟢 shared once · 🟡 venue-only · 🔒 frozen · ✅ check passes · ❌ refused

## 📌 TL;DR

| # | Rule |
|---|---|
| 1 | 🟢 Text that is the same in every draft lives ONCE in `common/` (methods, setup, tables, figures, macros, refs, limits). |
| 2 | 🟡 A venue folder holds only `0_main.tex` with the venue parts plus `venue.tex` (switches). No copy of a common file, ever. |
| 3 | 🟡 A sentence that must differ for one venue goes behind a switch in `common/` (`\ifvenueX ... \fi`), not into a second copy. |
| 4 | 🔒 A draft whose deadline is under 6 h away, or already submitted, gets a `FROZEN` file. The build skips it and keeps its PDF. |
| 5 | ✅ One command rebuilds every unfrozen draft and runs the page, number and tone gates on each. One failing draft does not stop the others, and the run ends with a table. |
| 6 | ✅ Then one fresh checker agent per draft reads only that draft's page pictures and returns PASS/FAIL per format check. A FAIL is fixed in that draft's venue parts or by a switch, then rebuilt. |

When an audit finds a problem in a draft with a deadline, fix it in the same turn and show the proof. An explanation without the fix
is not an answer. A migration may run inside the 6-hour window only when its proof is cheap (identical PDF text) and the owner asks.

## 1️⃣ Layout

```
<workshop dir>/
  venues.md                     deadlines, page limits, status per venue
  common/                       🟢 written once
    sec/2_method.tex ...        shared sections
    macros.tex  numbers.tex     shared macros; numbers come from generated files, never typed
    refs.bib  figs/             shared bibliography and figures
  v1_<Venue>_4page/             🟡 one folder per venue draft
    0_main.tex                  title, abstract, first paragraph, contribution framing, \input{../common/...}
    venue.tex                   \venueXtrue switches, venue page limit, track
    TODOs.md                    venue-only open items
    FROZEN                      🔒 optional: "submitted <date and time>" (build skips the folder)
  build_all.sh                  rebuild every unfrozen draft + gates + summary table
```

| 🧩 Part | 🟢 common/ | 🟡 venue folder |
|---|---|---|
| 📝 Title, abstract, first paragraph | ❌ | ✅ |
| 🎯 Contribution framing for the venue's call | ❌ | ✅ |
| 🔬 Method, benchmark, setup, tables, figures | ✅ | ❌ |
| 🔢 Numbers | ✅ generated macro files | ❌ never typed |
| 🧱 Limits, ethics, release, AI-use | ✅ | ❌ |
| 🔀 One sentence that differs for one venue | ✅ behind `\ifvenueX` | ❌ no copy |

A project with a knowledge-base folder ([knowledge-base](../knowledge-base/SKILL.md)) puts every figure, table and number file there
once, and the drafts read it first on `TEXINPUTS`. A frozen draft keeps its own copy and is never rebuilt.

## 2️⃣ The build (one command per project)

`build_all.sh` (or the project's existing builder) first regenerates the numbers file from the results files and fails if a number
the abstract or conclusion states is missing from the shared body (an audit that reads `.tex` source sees `\nName{}`, not its value, so
this check replaces it). Then, for every `v*_*/` folder without `FROZEN`:

1. `latexmk -pdf 0_main.tex` inside the venue folder (TEXINPUTS includes `../common`).
2. The project's per-draft gates: page limit (body pages, no spill into a column of the reference page), numbers against the generated
   files, abstract and body tone, overclaim, AI signatures. Existing shared checks: [audit-paper-checklist-discrepancy](../audit-paper-checklist-discrepancy/SKILL.md) (checklist and desk-reject rows), [audit-robotic-tone](../audit-robotic-tone/SKILL.md), [audit-draft-pages](../audit-draft-pages/SKILL.md) (blank pages, captions that differ between drafts).
3. Drift gate: `python3 -I <this skill's folder>/drift_gate.py <draft folder>` refuses (❌) a venue folder that holds a file whose name exists in `common/` (a stale copy), or a `.tex` paragraph of 40+ words identical to one in `common/` (pasted instead of `\input`). `--selftest` gives 3 of 3.
4. One summary table: draft, pages, each gate PASS/FAIL. Exit non-zero if any unfrozen draft fails.

A FROZEN draft is listed as 🔒 with its last PDF's sha256, so a shared edit can never silently change a submitted paper.

## 3️⃣ The checker agent (one per draft, fresh, read-only)

After the build, spawn one agent per rebuilt draft, in parallel, each given ONLY that draft's page pictures (render at 96 dpi with the
page shooter of [audit-as-target-conference](../audit-as-target-conference/SKILL.md)) and the venue's page rule from `venues.md`. Brief:

> Read every page picture of this draft. Report PASS/FAIL with page and position for: body within the page limit; nothing spills past the last body page; no overfull line or text off the margin; every figure and table readable at 100% zoom and referenced in the text; no orphan heading at a column bottom; anonymous (no names, no affiliations, no identifying links); references start after the body; title and abstract match the venue's theme. Do not suggest content changes. Do not edit files.

A FAIL is fixed in the venue folder (cut venue words) or with a switch in `common/` for that venue, then that draft alone is rebuilt and re-checked.

## 4️⃣ Editing rules

| ⚠️ | Rule |
|---|---|
| 🟢 Judge fix to a shared sentence | Edit `common/` once, run the build-all script, read every draft's page gate. A draft pushed over its limit is fixed in its venue parts, never by forking the shared file. |
| 🟡 Fix for one venue only | Venue folder, or a switch in `common/`. Say which in the commit message. |
| 🔒 Within 6 h of a deadline | Write `FROZEN` in that draft first. Shared edits stop reaching it. Unfreeze only by owner order. |
| 🕶️ Review mode | Each `venue.tex` records single- or double-blind as read from the venue's OpenReview submission invitation (`authors.readers` restricted to the venue means double-blind), never guessed. |
| 🔢 Numbers | Only from generated macro files. A typed number in `common/` or a venue file is a gate FAIL. |
| 🧩 LaTeX switches | A control word eats the space after it: write `\fi{}` and `\nName{}` mid-sentence. The array package does not expand a macro inside a column spec: switch the whole `\begin{tabular}{...}` through a macro. A macro may expand to `&`, so `\uses{a}{b}` can drop two columns for one venue. |
| 🧾 Gates are per draft | A gate that passes on one draft says nothing about another. Every draft runs every gate. |

## 5️⃣ Migrating a project (one time, after its nearest deadline)

1. Freeze every draft due within 6 h (`FROZEN` file) and copy its PDF aside.
2. Pick the most-judged draft as the base. Move its sections that are not venue parts into `common/`, and replace them in the base with `\input{../common/...}`.
3. For each other draft: diff its sections against `common/`. Identical text becomes an `\input`; a sentence that differs on purpose becomes a switch; an accidental difference (an old wording) takes the `common/` text, and the commit says which judge fix it brings.
4. Rebuild all, run every gate, and compare each draft's pdftotext with its pre-migration PDF: every difference must be an intended one (a judge fix arriving) and every number must be identical. Then prove the sync once: in a scratch copy, add a sentinel sentence to one `common/` file, rebuild every draft, and grep the sentinel in each PDF; plant a pasted paragraph, a stale copy and a typed number in one venue folder and confirm the gates refuse all three.
5. Checker agents on every draft. Push only when all are PASS.

Related: [audit-judge-pattern](../audit-judge-pattern/SKILL.md) (a judge fix goes into `common/` so every draft receives it).
