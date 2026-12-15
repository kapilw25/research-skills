---
name: tables-joined-words
description: 'In ANY table (GitHub markdown, ASCII box tables in chat or in a .md, HTML tables), no visible token may join more than 2 words with - _ . / \ : or similar, because a token with no space cannot wrap, so its column takes the table''s width and the right-hand columns fall off the screen. Covers link labels (show [site](url) or [OpenReview](url), never the raw domain), file paths (a 1-2 word link label), code names and hyphen chains (data-to-agent becomes data to agent). Gated by check_joined_words.py (standard-library Python, no project paths). Use whenever you write or edit a table in any repo, in a file or in a chat reply.'
---

# /tables-joined-words: no cell token joins more than 2 words

## Why (owner, Thu Nov 26 2026)

- **The owner:** "in ANY TABLE, can you make sure not more than 2 words are joined? here "🔗 URL" column has eaten almost 50% of width and I am unable to eyeball "🎯 Why it fits"".
- **What happened:** a venue table showed raw domains as link labels (`agentic-mobility-workshop.github.io`). A token like that has no
  space, so it cannot wrap. GitHub gave the URL column about half the width and pushed the "Why it fits" column off the right edge.

## The rule

1. Split every cell into tokens at spaces. A token's words are its pieces between joiners (`-` `_` `.` `/` `\` `:` `+` `=` `@` `#` `~` and dashes) that contain a letter.
2. **At most 2 words per token.** `double-blind`, `Human-Centric`, `venues.md`, `v2_Cog2Soc` pass. `v1_Human_Centric`, `data-to-agent`, `agentic-mobility-workshop.github.io` fail.
3. Numbers are not words: dates `2026-11-26`, times `3:59`, versions, arXiv ids `2602.10757` and `AAAI-27` pass.
4. Only what the reader sees counts. In `[site](https://very-long-domain.github.io/x)` only `site` is checked.
5. It applies to every table: GitHub markdown, ASCII box tables in a chat reply or inside a code fence, HTML `<td>` cells. Prose outside tables is not checked.

## Fixes (bad, then good)

```text
[agentic-mobility-workshop.github.io](https://...)   ->  [site](https://...)  or  [call](https://...)
AAAI.org/2027/Bridge/Continual_Causality_Novel      ->  [OpenReview](https://openreview.net/group?id=...)
[v1_Human_Centric/](v1_Human_Centric/)              ->  [v1 folder](v1_Human_Centric/)
`src/m12d_future_mse.py`, `masked_predict_l1`       ->  [L1 code](src/m12d_future_mse.py), code names in a note under the table
data-to-training-signal                             ->  data to training signal
v1_Human_Centric  READY   (ASCII table in chat)     ->  v1 Human-Centric  READY
```

A long label is still allowed when it has spaces, because spaces let it wrap. Keep link labels to 1 or 2 words anyway, so link columns stay narrow.

## Gate

```bash
python3 -I <this skill's folder>/check_joined_words.py FILE.md [FILE.md ...]   # exit 1 on any hit
python3 -I <this skill's folder>/check_joined_words.py - < draft_reply.txt       # a chat reply draft
python3 -I <this skill's folder>/check_joined_words.py --selftest                # 16 built-in cases
```

Run it on every file whose tables you wrote or edited, before calling the edit done and before a push. Each hit prints the line, the
token, its word count and the fix to use.

**One deliberate exception per table:** put `<!-- joined-words: off --> <!-- why: ... -->` on the line above the table, with the reason
in the second comment. Use it only for text quoted verbatim, such as a submitted paper title (`Layout–Agent–Interaction`), a licence
name (`CC BY-NC-SA`) or a reviewer's own words. `<!-- joined-words: max=3 -->` raises the limit for that one table.

## Scope (owner pick, Thu Nov 26 2026)

- **New edits only:** every table written or edited from that day on follows the rule. Tables in older files are fixed when that
  table is next edited, not in a bulk rewrite (one project had 4,129 hits in 90 older notes, mostly code names in legacy plans).
- **Every project:** the skill lives in this plugin (moved here Mon Dec 7 2026, owner: "move this /tables-joined-words SKILL to
  /research-skills so that all 3 projects can use it"), so every project with research-skills enabled loads it. No profile file is
  needed: the rule and the checker carry no project facts.

Related: [check-table-yesno](../check-table-yesno/SKILL.md) (tables of checks), and a project's own emoji and table-width skills
when it has them.
