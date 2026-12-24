---
name: audit-as-target-conference
description: Audit a paper the way a reviewer of the target conference would, from page pictures only. The conference is an argument (for example "ICML 2027") or the profile default, never fixed. After every compile render every page at 96 dpi (100% zoom), then a fresh read-only conference-reviewer agent reads only the PNGs and returns the review form, a PASS/FAIL checklist with page and line evidence, the ablations a reviewer would ask for, a rating and the top 10 fixes; a confession-auditor rewrites bare admissions constructively; a table of 13 reasons benchmark papers get rejected is printed on every call. Use on every paper compile, on /audit-as-target-conference, and when the owner says reviewer, review, pdf, compile, screenshot, desk reject or reject reasons.
---

# /audit-as-target-conference <conference>: read the paper as a harsh reviewer of that venue, from the pictures

A reviewer sees the PDF page by page at screen size. Tiny text, an unreadable figure, a claim with no number or a missing release
statement is found by the reviewer, not by the author who knows the source. The author is never the auditor: a fresh agent that sees
only the pages gives the verdict.

## The conference is an argument

- Call it as `/audit-as-target-conference ICML 2027` (name, year, optional contribution type). With no argument it uses the profile's `conference`.
- **Conference facts are never written into this skill.** The session reads them from the profile (`conferences.<name>`) or gathers them from the official call at run time (WebSearch, then WebFetch of the call, author guidelines and reviewer guidelines), and puts them in the reviewer's brief: page limit and what follows it, template, required statements, blind or open review, link and supplement rules, review form fields, rating scale and its labels, desk-reject rules, and the page where each came from. A fact the call does not state is written "not public" in the brief, never guessed. Save what was gathered to the profile with its date, and re-check it each season.
- What stays in the skill is the general checklist: legibility at 100% zoom, contribution, validity of a benchmark, experiments, release, ethics, writing ([checklist.md](checklist.md), 45 rows).

**Project facts** live in the project's profile, `.claude/skill-profiles/audit-as-target-conference.md`, one ```json block. Keys: `conference`,
`contribution_type`, `conferences` (facts per conference), `paper_dir`, `pdfs`, `shots_dir`, `tex_globs`, `arxiv_skip`, `reject_reasons`,
`extra_rules`, `judge_files`, `project_scripts`. Unknown keys are refused. With no profile the defaults run (`pdfs` main.pdf and suppl.pdf, `tex_globs` sec/*.tex and figures/*.tex).

## Judge-pattern pass first

Before the reviewer runs, run [audit-judge-pattern](../audit-judge-pattern/SKILL.md) on the paper and the judges' files. This skill checks pages against a fixed checklist and cannot see a pattern that several judges repeat (contribution first, 2 or 3 findings, an implication close). Every J1-J5 FAIL is fixed, every J6 line is rewritten or gets a decision row. Where a judge's wording clashes with a project gate, write wording that satisfies both.

## When it runs

After every compile of the paper (main PDF and supplement), and on demand. Not on a compile that failed (no new PDF), and not on a PDF older than its `.tex`.

## The procedure

1. **Render** every page at 96 dpi (a US-letter page is 816 x 1056 px):
   `S=<this skill's folder>; $S/shoot_pdf_pages.sh <paper.pdf> <shots>/main; $S/shoot_pdf_pages.sh <suppl.pdf> <shots>/suppl`. A page-count mismatch fails. Never shoot at a higher dpi: a reviewer does not zoom.
2. **Red draft marks first.** Run `grep -n -o '\\todo{[^}]*}'` on the source (and any `\color{red}` macro). List EVERY hit as its own line at the TOP of the reply: page, section, what is missing, and who can fill it. A PDF with any open mark is never called ready, and hiding the marks with a switch never counts as fixing them.
3. **Non-visual checks** the pictures cannot show (one line each in the result): `pdfinfo` (Author and Title metadata empty or anonymous when review is blind), `pdftotext | grep -i -E 'ignore (all )?previous|give this paper'` (prompt injection is a desk reject), `pdffonts | grep -c 'Type 3'` (note only), every `\url` and `\href` (no identifying or content-expanding link). **AI signatures:** `python3 -I $S/check_ai_signatures.py <paper folder>` FAILs on any semicolon or em dash in prose and warns on LLM words, stock phrases, "not" contrasts and dense colons. A FAIL is fixed in the source before the fresh review, never argued.
4. **Fresh review:** launch the `conference-reviewer` agent (this plugin ships it) with ONLY the shot folders and a brief that holds the conference facts from the section above and the profile's `extra_rules`. Never give it the conversation, the source, the notes or why anything is written as it is. It returns the review form, the checklist table, a rating, the ablations section and the top 10 fixes.
5. **Fix every FAIL** with a measured number or a stronger result in the paper, or answer it in the rebuttal or supplement. Never add a limitation sentence to the paper for a FAIL (see [paper-writing](../paper-writing/SKILL.md)). Recompile, re-shoot into a new folder, re-run the agent. Stop when no FAIL is open, or list each remaining FAIL with the measured reason it stays. A FAIL is never closed by arguing with the reviewer in chat.
6. **Reject-reason table, on every call:** `python3 -I $S/print_reject_table.py --checklist <checklist.json>` with the PASS/FAIL rows of the fresh review (or `--verdicts <file>` when the call is about a plan, a table or an ablation set, not a whole paper). Paste the table into the reply. Exit 1 means a reason has no verdict: judge it, never drop the row. The table has three plain columns (reject reason, does it apply, next step) and refuses (exit 3) a cell that carries a row code or a reason id. A verdict about run counts is read from the run logs, never copied from the paper's own sentence.
7. **Ablations and controls:** the reviewer returns "Ablations and controls a reviewer would ask for" (experiment, claim it tests with page, SHOWN / PROMISED / ABSENT, how much its absence hurts). The reply lists every reject-level row with its state today, read from the logs, not from the PDF.
8. **Tone audit in a fresh context:** beside the reviewer, launch the `confession-auditor` agent with ONLY the same shot folders. It returns every standalone confession with a constructive rewrite. Apply the rewrites in the source or its generator, re-shoot, re-run it.
9. **Result line:** `🎓 audit-as-target-conference <conference>: rating <label>, FAIL <n> of <N>, confessions <n> open, shots <folder>, top fix <one line>`.

## What a reviewer fills in

Summary (2-4 sentences from the pages), strengths (specific, evidence-based, novelty named), weaknesses (specific, never bare bullets), suggestions (how to fix each), a recommendation on the conference's scale, and confidence. The agent also gives a 1-to-10 interest rating of the first-page figure against accepted papers' first pages. The exact fields and scale come from the conference facts. A missing limitations section alone is not grounds for rejection, but unacknowledged limitations make reviewers harder, and minor fixable issues should not drive a rejection.

## The checklist and the reject list

[checklist.md](checklist.md) has 45 rows in eight groups (desk reject, legibility, contribution, benchmark validity, experiments, release, ethics, writing), each with PASS criteria and a source, plus the rating guide. [reject_reasons.json](reject_reasons.json) groups them into 13 reasons a benchmark paper is rejected, each with a plain phrase per row and a next step. A project may keep its own wording and point `reject_reasons` at it.

## Rules that each cost a draft once

- **Abstract numbers come only from runs.** An abstract pasted into a submission form holds no placeholder slot and no number without a measured source. Fabricated results are an integrity violation at many venues (check the call). Read every filled slot against its run.
- **arXiv serves the source, not only the PDF.** `python3 -I $S/check_arxiv_zip.py <zip>` must print PASS (todo 0, comments 0, submission words 0) before any upload; `--strip <folder>` removes comments on a copy; `--skip a.sty` (or the profile's `arxiv_skip`) names author-kit files shipped unchanged. Hiding `\todo` behind an empty macro hides the marks instead of closing them. Comment cleaners ([arxiv_latex_cleaner](https://opensource.googleblog.com/2019/02/arxiv-latex-cleaner.html), [latex2arxiv](https://pypi.org/project/latex2arxiv/)) run in their own environment, then this gate.
- **A claim about the paper is read from the paper AND the files behind it.** Before answering what the paper says or why a step was chosen, read the real source (clone the project), quote file and line, then check the same fact against the design and result files. A difference is reported as "the paper is out of date here", never smoothed over.
- **A fix is reported only after the lead looked at the page.** A reply that calls a figure, teaser or page gap fixed needs a rendered page picture read in that turn. The legibility rows alone cannot tell a dull first-page figure from a good one.
- **The supplement opens with the tables that answer the reject list.** Few reviewers read a supplement, so a table that backs a reject-list reason goes in its first pages, with an index page that links each concern to its proof. Keep table numbers fixed by label when moving one.
- **A rebuild kit is tested by a real rebuild.** A zip that claims "rebuild from the kit" ships only after one real rebuild prints a match, because a string scan of the zip never ran a compose script.
- **Submission files live in the paper folder.** The main PDF, the supplement PDF and the upload zip sit side by side there, never in a temp or scratch folder. Pack an archive someone opens with the standard zip tool and check its entry modes, since a Python-written zip once failed to open on a laptop.
- **Counts about the benchmark come from one facts file** the project keeps, never from memory or a paper line; the build fails while a typed number disagrees with it.

## Constructive tone: no standalone confessions

The default mode is constructive. Every weakness is written as: what was measured or done (the number) -> what it does and does not affect (which result still holds) -> scope or next step. Meta talk aimed at the reviewer ("stated as it is", "honestly") is deleted. Unverified does not mean deleted: a flaw with no number on the page is either checked (and then stated with its number) or kept as one plain line in the limitations paragraph, "Not tested: <the thing>". A verified limit keeps its number unchanged. If the agent type is not listed in the session (agent files load at session start), launch a general-purpose agent, tell it to read the agent file first and act as that agent, and give it only the shot folders.

## Related shared skills (do not repeat their checks here)

[audit-draft-pages](../audit-draft-pages/SKILL.md) (blank pages and captions that differ between drafts), [audit-paper-checklist-discrepancy](../audit-paper-checklist-discrepancy/SKILL.md) (submission checklists, mechanical checks), [audit-robotic-tone](../audit-robotic-tone/SKILL.md) (sentence-level voice, manual only), [venue-judge-kit](../venue-judge-kit/SKILL.md) (the venue's call and accepted papers), [accept-reject-papers](../accept-reject-papers/SKILL.md), [audit-novelty](../audit-novelty/SKILL.md), [audit-judge-pattern](../audit-judge-pattern/SKILL.md), [paper-writing](../paper-writing/SKILL.md), [tables-md](../tables-md/SKILL.md), [emojies](../emojies/SKILL.md).
