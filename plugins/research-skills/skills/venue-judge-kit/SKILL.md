---
name: venue-judge-kit
description: Build a judge kit for submitting a paper to a new venue (a conference main track, a workshop, a journal) - the official call's facts (deadlines with weekdays, page limit, review process, dual-submission and workshop rules), the 5 or 10 accepted papers at that venue closest to the paper (each confirmed on the official proceedings site, downloaded and joined 5 per PDF with start pages), and a three-step prompt for LLM judges (calibrate on the accepted papers, take in the venue context, then judge the draft in Parts A to E against the paper's earlier official reviews), with a Sources table. A script builds the kit from a kit.json and re-checks it for hallucinations (every URL answers, weekdays match dates, each PDF's page 1 carries its title, start pages match, venue labels agree with PMLR volumes and ACL Anthology ids, no em dashes). Use when the owner picks a new target venue, asks for "prev acceptances", "calibration papers", "judge prompt", "similar accepted papers" or "kit like the one for <other project>", and before running ChatGPT, Claude or Gemini judges on a draft.
argument-hint: <paper> <venue> [kit.json]
---

# /venue-judge-kit: 5 verified accepted papers + a judge prompt for one venue

A judge is only as good as its bar. The kit gives three LLM judges the same bar: five papers the venue really accepted that
look like ours, the venue's real rules, and our real earlier reviews. Every fact in it is checked, because a judge
calibrated on a paper the venue never accepted, or on a wrong deadline, gives confident advice that is wrong.

## Layout it builds (one folder per venue)

```text
<venue folder>/feedback/input/kit.json                     the single source (commit it)
<venue folder>/feedback/input/prompt.md                    generated from kit.json (commit it)
<venue folder>/feedback/input/prev_acceptances/pdf/*.pdf   5 papers + <prefix>_00_combined_5main.pdf (git-ignore: other authors' work)
<venue folder>/feedback/outputs/by_<model>/step{1,2,3}.md  the judges' answers, saved by hand (chatgpt, claude, gemini)
```

## Step 1: read the official call (never an aggregator)

Fetch the venue's own call page (curl, or the web-fetch agent) and copy, with the page as source:

| Fact | Why it matters |
|---|---|
| every deadline with its time zone | judges plan improvements against it; aggregators often show last cycle's dates |
| page limit and what does not count | Part C must say what to cut |
| review process (stages, desk or first-stage rejection, score fields) | Part A asks for the matching risk |
| dual-submission rule, and whether non-archival workshops and preprints are allowed | earlier versions must be disclosed correctly |
| required sections (Limitations, impact statement, checklists) | reviewers check them first |

Write dates with weekdays ("Thu Jan 14, 2027"): the check recomputes each weekday from the date.

## Step 2: find the 5 (or 10) closest accepted papers (search, then verify each)

1. Name the paper's facets: method family, data or domain, evaluation style, framing (for example "self-supervised video
   world model", "pedestrians under occlusion", "robustness diagnostics", "dataset release").
2. WebSearch each facet against the venue's last three years (`mode: "extended"` for venue lists); prefer the main track.
3. Accept a paper only with an official record: the proceedings page (PMLR, ACL Anthology, CVF, NeurIPS proceedings),
   the venue's virtual-site page, or its OpenReview decision. An arXiv "accepted at" comment, a lab blog or a survey's
   citation is not enough; a Findings or workshop paper is not a main-track paper.
4. Prefer the official proceedings PDF (the accepted version); use arXiv only when the proceedings PDF does not exist yet,
   and say so in `not_used`.
5. Record why each paper is similar (one line, shown in the Sources table) and every candidate you dropped and why.
6. If the venue has no close accepted work, say it in `scope_warning` and ask the judges to rule on scope (Step 2 of the
   prompt) instead of pretending the fit is good.

## Step 3: write kit.json and build

Keys (`build_kit.py` refuses unknown or missing keys): `paper`, `venue`, `reviewer_area`, `out_dir` (the venue folder),
`draft_pdf`, `built_note`, `deadline`, `page_limit`, `venue_context` (review process, what reviewers look for, the paper's
history: earlier versions, preprints, rejections, and any mismatch between a preprint and the current method), `compute`
(what GPU work the judges may propose, with measured hours), `checked` (date), `papers` (5 or 10, joined 5 per PDF because chat apps read only about 100 pages of one PDF:
`title`, `label` like "ICML 2025", `page_url` official record, `pdf_url`, `stem` like `icml25_02_dino_wm`, `why`),
`prior_reviews` (`label`, `url`), `sources` (`what`, `url`); optional `scope_warning`, `step2_question`, `part_a_extra`,
`not_used`.

```bash
S=/root/.claude/plugins/cache/research-skills/research-skills/<version>/skills/venue-judge-kit/build_kit.py
python3 -I $S build <venue folder>/feedback/input/kit.json    # downloads, checks titles, joins PDFs, writes prompt.md
python3 -I $S check <venue folder>/feedback/input/kit.json    # hallucination checks, exit 1 on any FAIL
```

`build` follows a proceedings HTML page to its PDF link (PMLR serves PDFs from GitHub), so `pdf_url` may be the paper's
proceedings page. It reuses PDFs already on disk.

## Every score is ranked against the accepted papers (owner rule, Tue Dec 1 2026)

The owner: "Never an individual score should be displayed. Always 10+1 = 11 graders, on each scale, on each rubric."
The prompt therefore never asks for a score of the paper alone. Part A (acceptance chance), Part B (each of the 10
rubrics and the total /100) and Part C (what an improvement moves) are tables of all N accepted papers plus the paper,
on the same scale and rubric, each accepted paper scored as if submitted today, with the paper's rank of N+1.
`step1_attachment` and `step3_attachment` (optional) replace the default attachment lines, for a private link or a
built draft.

## Step 4: hallucination audit before anything is shared

`check` must print `PASS: every check`. Then read the prompt once yourself for what a script cannot see:

- every number about the project (GPU hours, clip counts, scores) comes from a log or result file you opened this turn;
- the paper's history is exact: which versions were rejected, which are under review, what the preprint says;
- no claim says "no such paper exists"; write "our searches found no ...";
- the prior-review links open in the public repo (the check fetches them).

## Step 5: deliver

Add the PDF folder to `.gitignore`, commit `kit.json` and `prompt.md`, and give the owner: the papers with venue and
why each is similar, the dropped candidates, the venue facts with the call's link, the scope risk if any, and the
commit-pinned link of `prompt.md`. The owner pastes Steps 1 to 3 into each judge and saves the answers under
`feedback/outputs/by_<model>/`.

Requirements: Python 3 (standard library only), poppler-utils (`pdfinfo`, `pdftotext`, `pdfunite`), network access.
