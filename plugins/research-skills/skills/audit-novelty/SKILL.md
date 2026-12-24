---
name: audit-novelty
description: Devil's-advocate audit of every novelty claim (a metric, benchmark design, dataset, method or "nobody does X" sentence) before it reaches the owner - strip the add-ons to the core mechanism, then a fresh no-context subagent tries to refute it with 8+ web searches phrased as the claim's negation, reads the 3 closest hits in full, checks the project's local survey and metric lists, and returns NEW, NARROWED, TAKEN or DECORATION with opened sources. Runs automatically before any novelty claim in chat, a plan, a page or a post, and on /audit-novelty.
---

# /audit-novelty: no decoration sold as novelty

Why: asked how to make a metric more novel, an answer bolted a confidence score onto an existing step score and called it new. Another
claim said "none of the 20 benchmarks" while a 21st rival had already been read. Each time the claim was checked by the model that wanted it
to be true, against the last batch it had read. The auditor must therefore never be the proposer.

**Project facts** live in the project's `.claude/skill-profiles/audit-novelty.md`, one ```json block (unknown keys refused; with no profile
the audit uses web search only). Keys: `local_lists` (read-only files the advocate checks: a survey, a metric dictionary, paper indexes),
`audit_log` (where each verdict row is logged), `min_searches` (default 8), `venues` (sites to cover, default arXiv, OpenReview, CVF open
access, ACL Anthology, NeurIPS and ICML pages), `notes`.

## When it runs

- **Automatically**, before any novelty claim leaves the session: chat, a plan, a docs page, a paper draft, a social post. A claim not yet
  audited is left out or written with the label **UNAUDITED**.
- **On demand:** `/audit-novelty <claim>`, or `/audit-novelty` alone to audit every claim in the last reply or a named file.
- A claim is: "X is new", "nobody or no benchmark does X", "first to", "unlike prior work", a novelty percentage, or a proposed fix that
  "makes X novel".

## The procedure

1. **Write the claim in one sentence**, with its scope ("among the N papers in list L, read on date D").
2. **Strip test.** Delete every add-on (a confidence score, a weight, an extra field, a new name, a bigger scale, a combination of two
   known parts) and write the **core mechanism** in one line: what is measured, against what truth, at which unit. If only add-ons remain,
   the verdict is **DECORATION**: stop, do not search.
3. **Devil's advocate, fresh.** Launch a subagent with no conversation context. Give it only the claim, the core mechanism and the brief in
   [advocate_brief.md](advocate_brief.md). It tries to refute the claim and never learns why the claim is wanted.
4. **Search on steroids** (inside the advocate): at least 8 web searches per claim, phrased as the claim's negation and with synonyms
   (for example "process-level evaluation environment state", "step-wise grading ground truth agent"), across the venues above; the 3
   closest hits read in full, not the abstract only; plus the project's `local_lists`.
5. **Verdict**, one of:

   | verdict | meaning | what may be said |
   |---|---|---|
   | 🟩 NEW | no source has the core mechanism | the claim, with its scope and the date |
   | 🟨 NARROWED | a source has part of it | the narrower claim that survives, naming the source |
   | 🟥 TAKEN | a source has the core mechanism | nothing new; cite the source |
   | ⬛ DECORATION | the difference is only add-ons | nothing new; say which add-on was tried |

6. **Report** as one table: claim, core mechanism, closest source (link, opened), what it shares, what it lacks, verdict. Every link was
   opened in this audit; anything not opened is written "not read". Log the row in the profile's `audit_log` with the date, and add any
   new rival to the survey.

## Rules

- The auditor is never the proposer: the verdict comes from the fresh subagent, not from the model that made the claim.
- A novelty number (a similarity map, a percentage) is not evidence by itself; the core mechanism is. Never raise a number by adding traits
  or fields only our side has; a new trait counts only if it is fixed first and tagged blind on every item, rivals included.
- Standard parts stay standard: final-answer accuracy, error bars and validity checks are not claimed as new.
- A rival found during the audit is reported even when it weakens our own claim; hiding it is the failure this skill exists for.
- Fixes offered for a TAKEN or DECORATION verdict go through the same audit before they are shown.
- **A claim about how a table is laid out** (its rows, columns, grouping, n/a cells) needs real published examples: at least 5 papers whose
  tables use the same layout, each link opened (an arXiv link checked against the arXiv API), listed in one line under the table. Without
  them the layout claim is written UNAUDITED.

Related: `research-skills:audit-pii` (the other audit), `research-skills:audit-robotic-tone` (the check on claim wording), `research-skills:infra-pilot-first` (Level 1 reproduces
the 5 closest rivals this audit finds), `research-skills:research-direction` (what to do when a rival is ahead).
