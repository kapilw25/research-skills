---
name: audit-robotic-tone
description: Manual only, never run on your own - the owner calls /audit-robotic-tone <venue>/0_main.tex [--all] or a post .txt/.md. Lists every sentence of a paper's abstract (and body with --all) or of a social post that reads as an engineering report, or states a shortfall without crediting it to the work (negative framing), instead of a researcher excited about a finding, says why line by line, then gives a fresh judge with veto power one question. Reports only; it changes nothing unless the owner says so.
---

# /audit-robotic-tone: find the lines that read like a results log

Papers written under pressure from reviewers drift into a defensive voice: every claim gets a number, an interval and a hedge, and the
abstract becomes a number dump. No structure check measures voice. This skill counts the symptoms, then a fresh judge with veto power
answers one question: does this sound like a researcher excited about a finding?

**Project facts** (this codebase's operations jargon, words that are research words here, names whose digits are not numbers, where
`\input` paths resolve from) live in the project's profile, `.claude/skill-profiles/audit-robotic-tone.md`, one ```json block. Keys:
`engineering_add`, `engineering_drop`, `hedges_add`, `model_names_add`, `macro_roots`, `ignore_macros`; unknown keys are refused.

## Step 1: the counted symptoms (script)

```bash
python3 <this skill's folder>/check_tone.py <venue>/0_main.tex          # abstract only
python3 <this skill's folder>/check_tone.py <venue>/0_main.tex --all    # plus the body, from the built PDF next to the .tex
python3 <this skill's folder>/check_tone.py post.txt                    # a social post or note, read whole as the abstract
python3 <this skill's folder>/check_tone.py --selftest                  # 9 of 9, including the owner's real line of Mon Dec 14 2026
```

The abstract comes from the .tex with every macro number filled in; the body comes from the PDF (table rows skipped). A `NOTE:` line
lists any macro it could not fill. Exit 1 = ROBOTIC.

| Level | Signal | Fires when |
|---|---|---|
| abstract | number load | more than `--max-abstract-numbers` (default 3) numbers in the whole abstract |
| abstract | spec opener | sentence 1 holds a number or two acronyms instead of a problem a reader cares about |
| abstract | no finding | sentences 1-3 never state a finding as one (we show, we find, surprisingly, only two ...) |
| abstract | number ending | the last sentence ends on a number without saying why it matters |
| abstract | hedging | 4 or more hedges |
| abstract | shortfall ending | the last sentence states a shortfall that no word credits to the work |
| sentence | number dump | 2+ numbers (abstract) or 3+ (body) |
| sentence | interval in prose | [a, b], "95% interval", "(a to b)" |
| sentence | parenthesis stack | 2+ parentheses |
| sentence | too long | more than 35 words |
| sentence | semicolon chain | 2+ semicolons |
| sentence | hedge stack | 2+ hedges |
| sentence | engineering words | 2+ words from the engineering list (the profile adds and drops words) |
| sentence | acronym soup | 4+ acronyms |
| sentence | telegraph style | 2+ colons |
| sentence | negative framing | a shortfall (fails, collapses, only 1 of 5, refuses N% of safe requests, over-refusal, misleading ...) with no credit (we show, we find, our checks, reveals, catches ...) |

Negative framing, owner Mon Dec 14 2026: "how 'refuses 96% of safe requests.' shows that our research work is GOOD?" A shortfall
stated bare reads as "our model fails"; the same number credited to the work ("our checks show the switch is mostly over-refusal: it
turns down 96% of safe requests") reads as the contribution. The fix keeps the number and the claim and names who found it. Profile keys
`failure_add` and `credit_add` take extra regexes. In a post (.txt or .md) links, hashtag and @handle lines, the line ending in "!"
and lines under 8 words (sign-offs) are skipped.

## Step 2: the veto (a fresh judge, one question)

Spawn ONE fresh agent. Give it ONLY the abstract text copied from the PDF and this prompt, word for word. Never add your opinion, the
script output, earlier reviews or the paper's history: a judge handed a conclusion returns it.

> You are a senior reviewer at <the venue> and you have read only this abstract. Answer first, on its own line, YES or NO: does this
> sound like a researcher excited about a finding? Then quote every sentence that sounds like an engineering report, each with the
> reason in at most 12 words. Then name the at most 3 numbers you would keep, and the one sentence a reader should remember.

A NO is a veto: the abstract is not done, whatever the script says. A YES with a ROBOTIC script verdict still needs the flagged lines
fixed. With `--all`, run the judge on the introduction's first paragraph as well.

## Step 3: one table to the owner

| # | Sentence (quoted) | Script signals | Judge says | Replacement |
|---|---|---|---|---|

Rules for every replacement:
- Story order: the problem a reader cares about, then the finding in words, then why it matters. At most 3 numbers in the abstract.
- Keep every claim true. A caveat or interval the evidence needs moves to the body; it is never deleted.
- Active voice with an agent: "we show", "we find". One job per sentence.
- No new claim, and no number that the body does not already carry. Numbers stay macros where the project uses them.
- A replacement must still pass the project's own paper gates and page limit.

## Step 4: stop

Report the table and stop. Apply a replacement only when the owner says which ones. This skill cannot make a writer sound enthusiastic;
it only shows where the text does not, and the judge's NO (or the owner's) is the veto.

Sources: Mensh and Kording 2017, Ten simple rules for structuring papers,
https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005619; Nanda 2025, Highly Opinionated Advice on How to
Write ML Papers, https://www.alignmentforum.org/posts/eJGptPbbFPZGLpjsp/highly-opinionated-advice-on-how-to-write-ml-papers.
