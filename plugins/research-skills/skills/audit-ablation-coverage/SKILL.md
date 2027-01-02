---
name: audit-ablation-coverage
description: Inventory every ablation and experiment a research repo has finished, is running, has queued or plans (from the TODO tables, results folders, config registries and queue files named in the project's profile), then check each one against the BODY of one or more paper PDFs (local paths or GitHub PDF URLs; the body ends at the first Limitations, References, Ethics or Appendix heading) and classify it per draft as COVERED in a table, a figure or a mention, APPENDIX (shown only after the page limit), MISSED (finished but absent), PENDING placeholder, SKIPPED by a documented choice, or not yet run. Also refuses body paragraphs that print more than 4 numbers or a sentence with more than 2, so results stay readable. Prints an experiment x draft matrix, the finished results that are missing or only mentioned where a table would fit, the evidence per cell, and every inventory entry no experiment claims. Use before a submission or rebuild, after a GPU result lands, when drafts for several venues diverge, and when the owner says ablation, coverage, missing result, what is in the paper, results per draft, appendix, page limit, too many numbers or hard to read.
argument-hint: [visuals | draft.pdf | https://github.com/<user>/<repo>/blob/<branch>/<path>.pdf ...]
---

# /audit-ablation-coverage: is every finished result in the body of every draft that should carry it, in readable prose?

Owner, Wed Dec 16 2026: "All results must be encapsulated under 8-pages, assuming reviewers will not read appendix (merge tables,
remove verbose explanation etc) if needed add detailed tables in Appendix, but each ablation must be covered at atleast high level
within main 8 pages ... Via merging tables, figures etc" and "AUDIT whether too many NUMBERS (from results) are not making text
paragraphs difficult to read". Limits picked the same day: at most 2 numbers per sentence, at most 4 per body paragraph.

| 🧩 Rule | ✅ Passes | ❌ Refused |
|---|---|---|
| 📄 Coverage | each finished result has a body sentence or a body table row | a result that lives only in the appendix (APPENDIX) |
| 🔢 Readability | a paragraph gives the finding in words plus at most 4 numbers | a paragraph that reads like a results log |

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
MISSED or APPENDIX-only in a draft whose plan includes it, or when an unfrozen draft has a body paragraph or sentence over its
number limit. `--selftest` checks the number counter on fixed cases.

Profile keys for this part (all optional): `appendix_counts` (true lets an appendix hit count as coverage, default false),
`max_numbers_paragraph` (4), `max_numbers_sentence` (2), `number_ignore` (extra regexes whose digits are not results),
`density_gate` (false reports without failing); per draft `body_end` (a heading regex) and `frozen` (true, or a FROZEN file next
to the PDF, skips the number check: a submitted draft is not rewritten).

How the script decides, so a surprising cell can be checked by hand:

| Step | Rule |
|---|---|
| Status | TODO rows matched by the experiment's `todo` regex; a row's leading status symbol wins over words in it (a "⏳ code done, queued" row is queued); several rows take the least advanced; a results file alone means done; a registry entry alone means registered |
| Plan | the per-draft plan table: a ✅ cell plans the result for that draft; any other cell leaves it out, with the row's note as reason |
| Body | the first short block matching Limitations, References, Bibliography, Ethics, Broader Impact, Acknowledgments, Appendix or Supplementary Material ends the body; on that page a block left of the heading's column, or above it in the same column, is still body |
| Found | any keyword regex (case-insensitive) in a pdftotext `-bbox-layout` block of the body; for a finished result, a hit after the body only makes it APPENDIX |
| Numbers | every printed number counts, interval ends included; citation years, Table, Figure, Section and Eq. numbers, digits inside names (Llama-3.1-8B, GSM8K, 5-shot), math (after =, in f(2), split subscripts) and theorem or proof paragraphs do not. A paragraph broken across a column or page is joined |
| Table or figure | a caption block ("Table N:", "Figure N:") claims itself and the short-line blocks of its column above it, up to the first prose paragraph (below it when nothing is above) |
| Placeholder | the hit block holds n/a, pending, TBD, ⏳ or ??? |

| Class | Meaning | Action |
|---|---|---|
| TABLE / FIGURE / MENTION | finished and shown (COVERED-table, -figure, -mention) | MENTION of a numeric result where a table row fits is listed as a gap |
| MISSED | finished, planned (or no plan row), not found | add it, or record why it is left out in the plan table |
| APPENDIX | finished, found only after the body | cover it in the body at least at a high level: one sentence, or a row in a merged body table |
| PLACEHOLDER | not finished, the draft holds a placeholder (PENDING-placeholder) | fill it when the result lands |
| EARLY-T / -F / -M | not finished but already shown | check the shown number is updated when the run lands |
| SKIPPED | left out by the plan, or the experiment is closed (reason printed; "stated:" quotes the paper's own reason) | none |
| NOT-YET | not finished, not shown, nothing to do yet | none |
| UNVERIFIED | only a registry entry, no status anywhere | the owner says whether it is finished and belongs in a paper |

## Step 2: make room in the body, then thin the numbers (Claude)

When a result must enter the body or a paragraph is over its number limit, in this order:

| # | Move | Example |
|---|---|---|
| 1 | merge tables or figures that share rows or columns into one | two per-model tables become one with both column groups |
| 2 | move descriptive tables (definitions, prompts, settings) and per-seed detail tables to the appendix | the list of contract texts |
| 3 | cut verbose text: restated setup, a second example, hedges the table already carries | |
| 4 | keep the finding in words with at most the one or two numbers that carry it; every other number goes into a body table or an appendix table, never deleted | "keeps a large gap in all three seeds (Table 3)" instead of six seed values |

Every number taken out of the prose must still be in a table, with its interval; the paragraph cites that table.

## Step 3: read the gaps (Claude)

For each MISSED, MENTION gap, EARLY and UNVERIFIED cell: open the page the evidence names and confirm the keyword is the
experiment and not a homonym (a word in related work, a dataset name). A false hit or miss is fixed in the profile keywords, then
the script is run again; the matrix that goes to the owner is the rerun.

## Step 4: report

Paste the matrix, the gap table, the number-density table and the UNMAPPED table. Every UNMAPPED entry is added to an experiment in the profile or to the
table's `ignore` list; no inventory row is dropped silently.

## Step 5: stop

This skill reports. Adding a result to a draft or thinning its numbers is a paper edit and goes through the project's normal build
and gates (page limit, tone, provenance of every moved number).

## Step 6: the two pictures (`/research-skills:audit-ablation-coverage visuals`)

Owner, Sat Jan 2 2027: "how /research-skills:audit-ablation-coverage skill can be called to create these 2 [updated] files". The argument
`visuals` skips Steps 1 to 5 and remakes what the profile's `visuals` list names:

| 🖼️ File | 🧩 Holds |
|---|---|
| one picture | every ablation as a row: what was tried, what was seen, where it stands in the body |
| boxed print | the body pages with a numbered red box per ablation and the reviewers' exact words below each page |

1. Update the project's own list of ablations first: a new finished run gets a row, an open run goes in the open list (it is printed in red).
2. Build the paper (while a run is open: the red draft, with its TODO and n/a).
3. `python3 -I <this skill's folder>/check_coverage.py --visuals` from the project root. It stops on a wrong quote or a passage that is not in the PDF.
4. Open every page before sending, commit and push, then `--links` prints the view and download link of each file, pinned to the commit.

Profile key: `"visuals": [{"name": "boxed print", "cmd": "venv/bin/python make_print.py", "out": ["docs/print.pdf"]}]`. The commands belong to
the project, because only it knows its ablations, its reviews and its page layout.

Sources for the number limits: European Science Editing's text-table guidance (a sentence stops being effective when more than 2
numbers are compared; use a table), https://bg.pw.edu.pl/dane/e_learning/Appendix_Text_tables.pdf; LSE Writing for Research,
report only the numbers readers need, https://blogs.lse.ac.uk/writingforresearch/2014/06/09/how-to-report-data-in-a-way-that-readers-need-to-know;
ARR author checklist (appendices do not count toward the page limit), https://aclrollingreview.org/authorchecklist.

Related: [audit-paper-checklist-discrepancy](../audit-paper-checklist-discrepancy/SKILL.md) (row C11 points here).
