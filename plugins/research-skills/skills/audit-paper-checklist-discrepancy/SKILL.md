---
name: audit-paper-checklist-discrepancy
description: Audit one research paper (a PDF or .tex, or several drafts of the same paper) against a submission checklist built from the NeurIPS 2026 paper checklist, the AAAI-27 reproducibility checklist and author kit, the ICLR author guide and community pre-submission lists. Prints one discrepancy table per draft (checklist item, PASS/FAIL/N/A, page and line evidence, fix) plus a cross-draft table. A script runs the mechanical checks (unresolved [?] and ?? citations, raw URLs broken across lines, page count against the limit, undefined references in the .log, overfull boxes, em dashes, numbers in the abstract, typed numbers outside macro files, anonymity, fonts); Claude reads the pages for the judgment rows. Use before any submission, arXiv upload or camera-ready, after a rebuild near a deadline, and when the owner says checklist, discrepancy, desk reject, pre-submission or reproducibility.
argument-hint: <draft.pdf|draft.tex> [more drafts of the same paper ...]
---

# /audit-paper-checklist-discrepancy: what a desk check and a reviewer would flag, per draft

**Project facts** (page limit, where the limit is written, review mode, baseline names, identity terms, macro rule, kit
boilerplate) live in the project's profile: `.claude/skill-profiles/audit-paper-checklist-discrepancy.md`, a ```json block the
script reads. This file holds only the method and is the same in every project. With no profile the script runs on defaults and
marks page limit and anonymity N/A.

## Step 1: the mechanical rows (script)

```bash
python3 -I ${CLAUDE_SKILL_DIR}/check_paper.py <draft.tex|draft.pdf> [more drafts]      # from the project root
python3 -I ${CLAUDE_SKILL_DIR}/check_paper.py <drafts> --profile <file> --json out.json  # explicit profile, rows as JSON
```

A `.tex` argument means: its PDF, `.log` and `.blg` sit next to it with the same stem, and every `\input` is followed. Use the
interpreter path the project's hooks require. Exit 1 when any draft has a mechanical FAIL.

## Step 2: the judgment rows (Claude reads the PDF)

The script prints `REVIEW` where only reading can decide. Before the table goes to the owner, every REVIEW becomes PASS, FAIL or
N/A with a page and line quote. Read the PDF pages (pdftotext for the text; `pdftoppm -r 96 -png` for page pictures at 100% zoom
for legibility). Reuse the sibling audits instead of repeating them, when the project has them:

| Row | Delegate to (if present) |
|---|---|
| C17 legibility, layout, reviewer view | `/audit-cvpr-reviewer` (fresh reviewer from page pictures), `/audit-like-a-human` |
| C22 AI-tell prose (full pass) | `/audit-ai-signatures`; tone of the abstract: `/audit-robotic-tone` |
| C11 ablations | `/audit-ablation-coverage` (inventory of finished experiments vs this PDF) |
| Cross-draft drift | `/paper-variants` build gates, when the drafts share a `common/` folder |

## The checklist (every row: PASS, FAIL or N/A, with evidence)

| ID | Item | How it is checked | Source |
|---|---|---|---|
| C01 | Claims in abstract and introduction match the evidence, no overclaiming | read | N1, CL |
| C02 | Every abstract number recurs in the body or a table | script | CL, N1 |
| C03 | Abstract number load within the profile limit | script | house rule |
| C04 | Abstract, introduction and conclusion state the same claims and numbers | read | N1, CL |
| C05 | Limitations stated (section, assumptions, scope) | script + read | N1 (Q2), CL |
| C06 | Every number traceable: typed only in macro/results files | script (.tex) | CL |
| C07 | Error bars or CIs with the method stated | script + read | N1 (Q7), A2 |
| C08 | Run-to-run variance: seeds, or one run per configuration stated as a limit | script + read | N1 (Q7) |
| C09 | Baselines named | script (profile list) | CL |
| C10 | Baselines fair: same data, budget, tuning | read | N2, CL |
| C11 | Ablations of each component the claims rest on | script + read | CL, N2 |
| C12 | Dataset license and source terms | script + read | N1 (Q12, Q13), A2 |
| C13 | Ethics, consent, privacy, responsible use | script + read | N1 (Q9-Q11, Q14-Q15) |
| C14 | Code and data release (anonymous link at review) | script | N1 (Q5), A1, I1 |
| C15 | Compute: hardware, hours per run | script | N1 (Q8), A2 |
| C16 | Every figure and table referenced in the text | script | CL |
| C17 | Figures and tables legible at 100% zoom, self-contained captions | read pictures | CL |
| C18 | References complete: no [?] or ??, no undefined key in .log/.blg, every \cite in the .bib | script | CL |
| C19 | No raw URL broken across lines (short label with a link; a pdfTeX link where the kit bans hyperref) | script | house rule |
| C20 | Body pages within the limit, references after | script | A1, N3 |
| C21 | Anonymity: no names, handles, acknowledgements, PDF Author metadata | script | A1, N3 |
| C22 | AI-tell prose: em dashes, stock LLM words | script + delegate | house rule |
| C23 | No overfull box over the profile's pt | script (.log) | CL |
| C24 | Fonts embedded Type 1 or TrueType (no Type 3) | script (pdffonts) | A1 |
| C25 | LLM-use statement where the venue requires one | read venue rule | N1 (Q16), I2 |

## Step 3: report (one table per draft, then one across drafts)

```text
draft <name>
| ID | Checklist item | Status | Evidence (page/line quote) | Fix |
cross-draft
| ID | Checklist item | <draft 1> | <draft 2> | ... | Across (same / DIFFERS) |
```

A DIFFERS row across drafts of one paper is a discrepancy even when each cell passes on its own: say which draft is right.

## Step 4: fix or stop

Report and stop unless the owner asked for fixes. A FAIL is closed only by a change in the source and a rebuild, never by
argument. A fix must keep every gate of the project passing (page limit, numbers as macros, anonymity, tone).

## Sources (checked Nov 29 2026)

- N1 NeurIPS paper checklist (16 questions), https://neurips.cc/public/guides/PaperChecklist
- N2 NeurIPS 2026 reviewer guidelines, https://neurips.cc/Conferences/2026/ReviewerGuidelines
- N3 NeurIPS 2026 main track handbook, https://neurips.cc/Conferences/2026/MainTrackHandbook
- A1 AAAI-27 submission instructions (page limit, double-blind, US Letter, Type 1/TrueType fonts, checklist required),
  https://aaai.org/conference/aaai/aaai-27/submission-instructions/
- A2 AAAI-27 author kit with the reproducibility checklist, https://aaai.org/authorkit27/ (question text of the previous cycle:
  https://aaai.org/conference/aaai/aaai-26/reproducibility-checklist/)
- I1 ICLR 2026 author guide (reproducibility statement), https://www.iclr.cc/Conferences/2026/AuthorGuide
- I2 ICLR 2026 LLM policy, https://blog.iclr.cc/?p=1046
- CL community pre-submission checklists (NeurIPS, ICML, ICLR, ACL),
  https://cdn.jsdelivr.net/npm/claude-code-skills@0.5.0/data/skills/ml-paper-writing/references/checklists.md
