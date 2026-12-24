---
name: audit-judge-pattern
description: Read every AI judge's feedback on a paper (step2.md files by Claude, ChatGPT, Gemini), extract the patterns the judges repeat (contribution first, 2-3 findings, implication close, no number list, no definitions or confessions in the abstract, judge "Before" sentences still in the paper), check the current PDF or .tex against them with judge_pattern_check.py, and FIX every finding in the same turn with wording that also passes the project's gates. Use after any judge round, before any submission, whenever a draft is rebuilt near a deadline, on /audit-judge-pattern, and when the owner says feedback, judges, pattern, engineering report, boring, robotic, tone, contribution or novelty.
---

# /audit-judge-pattern: the judges' pattern, checked and fixed

**Project facts** (where the judge files are, the run command, the build, the hard limits a rewrite must keep, the paper's own
names) live in the project's profile, `.claude/skill-profiles/audit-judge-pattern.md`, one ```json block. Keys: `work_names`,
`anon_banner`, `abstract_end`, `anchor_from_tex` (read by the script), `judge_files`, `run_from`, `build`, `decision_rows`, `hard_limits` (read by
people). Unknown keys are refused. With no profile the generic defaults run. This file holds only the method.

**Why (measured):** two abstracts kept a 25-28 number list and a term definition for 2 days while all 3 judges' top rewrite was the
abstract. Page checklists ([audit-as-target-conference](../audit-as-target-conference/SKILL.md)) and layout checks
([audit-like-a-human](../audit-like-a-human/SKILL.md)) never read the judges' files, so none of them could see a pattern that several
judges repeat. Voice and negative framing sentence by sentence stay with [audit-robotic-tone](../audit-robotic-tone/SKILL.md) (manual only).

**Legend:** ✅ pass · ❌ fail, fixed in the same turn · 📝 decision row with reason · 🔁 rebuild

## 📌 TL;DR

| # | Step |
|---|---|
| 1 | 📥 Collect every `step2.md` of the draft's judges (all rounds) and their "rewrites that matter most" / "Before / After" parts. |
| 2 | 🧪 Run the check script (below the table) on the paper and the judge files, from the folder the profile names. `--selftest` gives 5 of 5. |
| 3 | ❌ Each J1-J5 FAIL is rewritten NOW, in the venue's own theme, every number from the macro files, then 🔁 rebuild and rerun every gate. |
| 4 | 📝 Each J6 line (a judge's "Before" sentence still in the paper) is rewritten, or gets a decision row in the draft's TODO file with its reason. |
| 5 | 📸 Screenshot every changed spot and send it. Explaining without fixing is not done. |

**The command:** `python3 -I <this skill's folder>/judge_pattern_check.py <paper.pdf or 0_main.tex> <step2.md ...>`.

**Finding the abstract.** A PDF argument reads the text with `pdftotext`, drops the profile's `anon_banner`, and takes the text after
the "Abstract" heading up to the Introduction heading (or the profile's `abstract_end` regex). With `anchor_from_tex: true` it instead
anchors on the first five words of the abstract in the `.tex` next to the PDF, for layouts where other text follows the heading in
text order (pair it with `abstract_end`, for example the first blank line). A `.tex` argument reads the abstract from the source with every
`\newcommand` number filled in (also through `\input`); J6 then still reads the PDF next to it. Use the `.tex` form when a figure at
the top of page 1 puts its labels before the abstract in text order.

## 🧹 Part D sweep: every row, not only the top items

- **What went wrong once:** each judge's step2.md has a Part D tone table (# | page | quoted original | problem | rewrite). Only the
  top items and phrase-matched rows were applied. The other rows were never walked, so 21 judge-quoted sentences stayed word for word
  in two drafts.
- **The rule:** after every judge round, walk EVERY Part D row of EVERY judge. For each row whose quoted original is still in the PDF,
  apply the rewrite (in the shared folder when the project keeps one, so all drafts get it), keeping every number and fact, or write a
  decision row with its reason. Done when J6 lists only rows with a decision.
- **Pinned sentences:** if the project pins reviewer-answer sentences (a coverage ledger), a judge rewrite of one needs the owner's yes,
  and then the new wording goes into the ledger's override file so the earlier answer stays present and checked.
- J6 prefix matching ignores punctuation, so a rewrite that keeps the judge's opening words can still be listed. Read it, do not just
  reword it.

## 1️⃣ The patterns

| Code | Pattern the judges repeat | Check |
|---|---|---|
| 🚪 J1 | the work is presented in the first 3 sentences | "We present", "we introduce", or a profile `work_names` name with a verb |
| 🔢 J2 | findings, not a number list | no 3 number-sentences in a row; at most 10 numbers per 100 words |
| 📖 J3 | no definitions in the abstract | no "is one model", "means that", "is defined as" |
| 🏁 J4 | close on what a reader should do | last sentence: should, points to, suggests, guides, so that |
| 🙅 J5 | never close on a confession or a tie | last sentence: no "not tested", "unverifiable", "tie" |
| 🧾 J6 | the judges' own "Before" sentences | still word for word in the PDF = rewrite or decision row |

J2 is stricter than the judges' own rewrites, which carried 22-25 numbers. Their shared ask is the structure: why it matters,
"We present ...", two or three findings, what a reader should do next.

## 2️⃣ Rewriting so the gates pass too

- 🧭 Sentence 1 says why the problem matters, sentence 2 is "We present ...". When the project's abstract gate bans digits or names in
  sentence 1, this order satisfies the judges and the gate together. A judge wording that clashes with a gate is never dropped: write
  wording that satisfies both.
- 🎯 Pick the 2-3 findings that fit the target venue's call, not the venue the judge happened to read for.
- 🛡️ Keep the project's hard limits (profile `hard_limits`): "consistent with", never "confirming"; pinned sentences stay; page limit;
  anonymity; failure words capped.
- 🔢 Numbers only from the project's macro files. A one-number rewording is fine, a new number needs its own source.

## 3️⃣ The agent brief (fresh, read-only, when a second opinion is wanted)

> Read these judge files: <paths>. List the patterns at least 2 judges repeat about framing, tone and structure (quote each). Then
> read this paper's abstract, introduction's first paragraph and conclusion from the page pictures <paths>. For each pattern: PASS
> or FAIL with the quoted sentence, and one rewrite that keeps every number. Do not edit files.

## Related shared skills

- [audit-as-target-conference](../audit-as-target-conference/SKILL.md): the page-picture checklist and fresh reviewer; run this skill first, because it reads what the judges said.
- [audit-robotic-tone](../audit-robotic-tone/SKILL.md): sentence-level tone, manual only.
- [audit-paper-variants](../audit-paper-variants/SKILL.md): a shared fix goes into `common/` so every venue draft receives it.
- [venue-judge-kit](../venue-judge-kit/SKILL.md): builds the kit that produces the judges' files.
- [paper-writing](../paper-writing/SKILL.md): the contribution-first rules the rewrites follow.
