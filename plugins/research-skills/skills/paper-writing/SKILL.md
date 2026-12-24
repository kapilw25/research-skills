---
name: paper-writing
description: Write and rewrite research papers (any conference, journal or workshop) so they read as research that sells a contribution, never as an engineering report or a failure log. Contributions first as claims, results shown as discoveries, limits in one short paragraph, build history and harness bugs out of the paper. Also holds the rules for a paper's supplement, placeholders, check tables, judge prompts and proposals (start from accepted samples). A project can gate the tone in code. Use whenever drafting, rewriting, auditing or building any paper, workshop draft, abstract, proposal or rebuttal, and when the owner says pessimistic, negative, criticism, engineering report, puking failures, legacy, tone, novelty or contribution.
---

# /paper-writing: a paper sells what it found

**Project facts** (the tone gates and where they run, the names of the project's drafts, owner bans, venue reminders) live in the
project's profile, `.claude/skill-profiles/paper-writing.md`. Read it first. This file holds the method and works without a profile.

## Why this skill exists

- **Measured cause:** a build demanded 55 reviewer-concern sentences in the paper body, 27 of them written as limitations, and no
  check looked at body tone. One draft held 20 "Not tested" lines and about 18% of its sentences stated a limit. Its page 4 was about
  95% limits and process, and it read like an engineering report, never a research paper.
- **Default to unlearn:** answering every reviewer concern inside the paper, admitting each gap where it occurs, and keeping build
  history "for honesty". A reviewer concern is answered in the rebuttal or the supplement. The paper keeps only the limits a reader
  needs to read the results.
- **Legacy:** a design the project no longer works on does not appear in the paper.

## The rules

| 🧭 Part | ✅ Rule |
|---|---|
| 🟢 Abstract | 🔹 tells a story (below); no confession sentence |
| 🟢 Introduction | 🔹 problem, then 2-4 contribution bullets written as claims ("X reveals Y"), not descriptions ("we implement X"); say what is novel and why prior work fell short [S1][S2] |
| 🟢 Results | 🔹 lead with the finding, then the number; every figure caption states what to see and the takeaway; strongest results get a figure, not a starred table row [S1] |
| 🟡 Limitations | 🔹 one paragraph of at most 5 sentences: name the limits a reader must know, then say why they do not undermine the core claims [S1]; "Not tested" at most 3 times in the whole paper |
| 🔴 Never in the paper | 🔹 build history (earlier designs, versions tried, tuning runs), harness bugs and their fixes, release paperwork beyond one sentence, the same caveat more than twice |
| 🔴 Hedges | 🔹 drop "only", "may", "cannot", "too low to" unless the number needs them [S1] |
| 🟣 Honesty | 🔹 every kept claim keeps its measured number; a real hole that touches a headline number is fixed by measuring it (rescore, rerun), never by deleting the sentence and never by rewording it into a "Not tested" line |
| 🟣 Placeholders | 🔹 every skeleton value (a pending "n/a", "[add your ID here]", TBD) is printed red, `\textcolor{red}{...}`; a figure the owner reads has no "Unclassified" bar: split it into named causes (a new unmapped term is mapped before any figure is rebuilt) |

🧒 ELI5: say what you built and what it found first, show the best findings big, and keep the "what we did not check" list short and in one place.

## The abstract tells a story

Order, taken from accepted abstracts: why the problem matters (no number, no name) -> the gap -> "We present X" -> the headline finding
-> an insight from controls -> one more finding -> the lesson for the reader ("Our findings point to ..."). No hardware words, no
p-values, never end on "released". A check that forces one fixed first sentence and counts words only lets an abstract of hardware
details pass; check the story order too. See also [audit-judge-pattern](../audit-judge-pattern/SKILL.md) (J1-J5 on the abstract) and
[audit-robotic-tone](../audit-robotic-tone/SKILL.md) (sentence-level, manual only).

## Audit before a draft reaches the owner

1. Shoot every page at 96 dpi ([audit-as-target-conference](../audit-as-target-conference/SKILL.md), step 1).
2. A fresh agent with only the pictures lists every non-result sentence (build history, harness bug, process, paperwork, bare limit)
   with DELETE or SHORTEN, and the results that deserve more room (one such audit freed about 150 column-lines).
3. The confession auditor turns each remaining negative line into a sentence about what the benchmark reveals, keeping the number.
4. A tone rewrite from a judge is advice: refuse one that turns "consistent with" into "confirm", calls an uncorrected p value
   "significant", adds an untested claim, or drops a kappa or a "1 confirmed, 5 cannot be checked" qualifier. A project gates this
   in code (an overclaim gate).

## Every finished result goes into every open draft

When a result lands, it goes into every draft whose deadline is still open, in the same turn. A pending or running experiment that can
finish before that draft's deadline gets a skeleton table whose unfilled cells read n/a in red; one that cannot finish in time is left
out. The reply ends with the link to each open draft's PDF. After each rebuild run
[audit-ablation-coverage](../audit-ablation-coverage/SKILL.md): a finished result MISSED in an open draft is the work list. Before a
push, [audit-draft-pages](../audit-draft-pages/SKILL.md) and
[audit-paper-checklist-discrepancy](../audit-paper-checklist-discrepancy/SKILL.md) run the page and checklist checks.

## A proposal starts from accepted samples

- Before a workshop, challenge or grant proposal is written, 5 samples accepted at that venue are collected beside the draft (a
  `samples/` folder, PDF and .md). The owner picks 1 or 2 to copy, and only then does the draft start.
- Accepted proposals are often private, so the sample set mixes three sources: accepted challenge or workshop pages saved as .md with
  roles and affiliations only and no personal names; real proposal PDFs from venues that publish them (competition tracks,
  organizers' own sites); and emails asking organizers for their accepted proposals, which the owner sends, with the replies kept
  outside the repo.
- For a main-track paper the same idea is [venue-judge-kit](../venue-judge-kit/SKILL.md) (5 to 10 accepted papers) and
  [accept-reject-papers](../accept-reject-papers/SKILL.md) (5 accepted and 5 rejected with public reviews).

## Check the venue's supplement rule before the paper points to one

Before a draft cites any material outside its own pages, read the venue's call and author kit for supplements, appendices and page
counting, and quote the sentence in the venue notes. When the call does not allow a supplement or is silent, the paper stands alone:
every number on its own pages, one sentence pointing to an anonymous archive, no table ids from another document.

## Venue drafts keep their pictures; the teaser sits on page 1

Accepted venue papers open with a strong picture, so a text-only draft loses the first look. A gate refuses a draft with fewer than N
figures (default 2; main tracks 3) and one whose page 1 has no figure. In a two-column class a `figure*` can never sit on the page it
is defined on, so a teaser placed after `\maketitle` always lands on page 2. Put it in the title block instead (IEEEtran:
`\IEEEoverridecommandlockouts`, then `\IEEEaftertitletext{...}` before `\maketitle`; conference mode locks the command out without
the override). When a figure is reused from another version, ask the owner per figure (reuse, redraw, leave out), never drop them
silently.

## Check tables: Check | Answer (Yes/No) | Evidence

Every table of checks follows [check-table-yesno](../check-table-yesno/SKILL.md): each row a plain yes/no question, an answer column
with only Yes or No (a mixed result becomes two rows), and the evidence numbers from macros. Each question starts with the reviewer's
research label ("Pairwise model discrimination: ..."), and says "clearly" where a No rests on an inconclusive test (the honest
reading of p = 0.62 is "no clear gain", not "no effect"). Keep each finished check's coverage keyword in the question or the evidence.

## Judge prompts

- The prompt builder is [venue-judge-kit](../venue-judge-kit/SKILL.md). Every official review of an earlier version goes in each
  prompt's Official reviews table, and Step 3 says only "official reviews", never one venue's name.
- Part order of Step 3: official-review resolution, reviewers in the official layout, area chair, finish (new run or not), double-blind
  check, tone audit, plan. Keep the tone audit, since a model is prone to robotic tone and tone detectors fail too.
- Outside the step text blocks a prompt holds only the title, the official reviews table, a short How to run table and Sources with at
  most a one-line note. No process notes ("Updated ...", "Built ...", "kept out of git").
- Restyling an official review file adds structure only (headings, bullets, emojis). No reviewer word is changed or removed except
  personal details. Check it with a word-sequence diff against the previous copy before pushing.
- Calibration PDFs a prompt names are listed on one downloads page, and the prompt links that page and no other.

## Helper briefs carry this skill

A brief that asks a helper for paper text (paper-ready paragraphs, write-up, limitations section, rebuttal text, camera-ready) names
this skill by path. A brief that omits it cannot show the helper the contributions-first rule, and the helper writes limits first. A
project gates this in code.

## Sources (web search, Nov 2026)

| 🔗 Id | 📄 Source |
|---|---|
| 🔗 S1 | 🔹 [ML paper writing skill](https://tessl.io/registry/skills/github/Orchestra-Research/AI-Research-SKILLs/ml-paper-writing): 1-3 specific novel claims by the end of the intro; name weaknesses, then say why they do not undermine the core claims; drop hedges |
| 🔗 S2 | 🔹 [MIT CommKit, journal article introduction](https://mitcommlab.mit.edu/eecs/commkit/journal-article-introduction/): the contribution is the most important thing the introduction answers; frame the work in an accurate and positive light |
| 🔗 S3 | 🔹 a university course page on writing research papers: contributions are claims, not descriptions; every section states its main point |
| 🔗 S4 | 🔹 a conference-talk slide deck on writing a great research paper: the introduction is the problem plus a bulleted list of refutable contributions |
| 🔗 S5 | 🔹 [BetterBench](https://arxiv.org/pdf/2411.12990), quoting the NeurIPS checklist guidance: reviewers are told not to penalize honest limitations; a separate limitations section, often in the appendix |
