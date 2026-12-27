---
name: ask-user-question
description: Route every decision that is genuinely the owner's to make (target venue, scope, which of several valid designs, a trade-off, anything hard to reverse) as a short menu of options, recommended first, each opening with its estimated change in acceptance probability at the project's target conference (pp, up or down), then its pro and con judged only by the project's stated goal. Ground the options in current facts first (repo, logs, WebSearch), and send one picture built from that data so a 5-year-old could answer (issue/fix/tracker, before/after, red and green boxes, a worked example). Ask with AskUserQuestion buttons while the owner is at the screen, or as numbered text with a timer when away; on timeout run the recommended option and say so. Owner-only blockers (a credential, money, a licence) have no default. Use whenever work waits on the owner choosing, and on /ask-user-question.
argument-hint: <what you are unsure about>
---

# /ask-user-question: decisions as options, recommended first, never a guess and never a stall

**Project facts** live in the project's profile, `.claude/skill-profiles/ask-user-question.md`, one ```json block:

| Key | Holds |
|---|---|
| `goal` | the stated goal every option is judged by (one paragraph) |
| `target` | the paper and the conference every option is scored for (for example "SwiPO at ACL 2027"); missing: the next open deadline in the project's venue list, named in the question |
| `constraints` | rules that are not the goal but no option may break |
| `option_lenses` | extra one-line trade-offs every option must carry (for example a deadline or a venue) |
| `timeout_minutes` | how long a text question waits before the recommended option runs (default 5) |
| `presence_minutes` | the owner counts as at the screen if they wrote this recently (default 10) |
| `away_mode` | `"text"` (numbered text plus a timer when away, default) or `"buttons"` (always buttons) |
| `never_ask` | kinds of choice the session decides itself and reports in one line |
| `visuals` | `"always"` (default: a picture before every question, Step 2b) or `"on request"` |
| `picture_gate` | optional path of a PreToolUse hook that refuses a question with no picture sent since the last question or message |

Unknown keys are a typo: say so instead of guessing. This file holds only the method and is the same in every project.

## When it fires

| Ask | Do not ask |
|---|---|
| two or more valid paths, and the choice changes what is built next | the answer is in the repo, a config, git, a log or a doc: read it |
| target, venue, deadline, scope, a trade-off the owner set | a recorded rule or an explicit order already decides it |
| anything destructive, outward-facing or hard to reverse | a kind of choice listed in the profile's `never_ask` |
| you caught yourself about to guess | "is my plan OK?" or "proceed?" |

## Step 1: ground the options before asking

- Read the local state the options depend on (repo files, logs, git, configs) and run 1 to 3 web searches for outside facts
  (deadlines, page limits, versions, prices). Fetch the primary source when a snippet is not enough.
- Every number in an option comes from something read in this session, never from memory.
- Drop options a fact already rules out (a deadline that has passed).

## Step 2: build the options from the goal

- 2 to 4 options, mutually exclusive, each leading to a different next action. The recommended one is first and its label ends with
  "(Recommended)"; it is the option that delivers the most of the profile's `goal`, not the cheapest or the fastest.
- Each option has one pro and one con, judged only by what it does for the goal and the `constraints`. Build time, cost and
  "needs a rebuild" are not reasons unless the owner asked for them or a hard cap would break.
- Add each of the profile's `option_lenses` as a short line per option.
- Not a yes-man: when the owner proposed a strategy, still offer the strongest alternatives and say plainly which is better and why.
- Options come from the owner's goal, not from a reference tool's feature list.

## Step 2a: every option opens with its change in acceptance probability

Owner, Sat Dec 26 2026: "how each option may give always give BOOST [in pp (percentage points) of probability of acceptance] or
regressions in TARGET conference e.g - ACL for Swipo, ICWM for FactorJEPA".

| 🎓 Part | 🧾 Rule |
|---|---|
| ✍️ Form | the option's description starts `<conference>: +2 to +4 pp (estimate).`; a loss is `-1 to -3 pp`, no effect is `0 pp` |
| ⚖️ Compared with | the same thing for every option: the paper as it stands today, with this decision left undone |
| 🎯 Reason | the reviewer or chair point it moves, read from a review on disk, or a risk it adds (a missed deadline, a weaker claim) |
| ➖ Losses | counted inside the range; when an option helps one point and hurts another, name both |
| 📏 Honesty | always a range and always the word "estimate": nobody has measured it. No review or precedent behind it means `0 pp` or a range that includes 0 |
| 🥇 Order | the recommended option has the highest middle of its range; if not, one short clause says why |
| 🚫 Never | a pp figure in a paper, a results table or a log of measured numbers; a gain made up so that a favourite wins |

- Give the starting point once, in the picture or the question: the conference's last published acceptance rate, with its source.
- A question with no link to a paper (a bill, a login, a tool setting) says `0 pp` once in the question line, not on every option.
- The picture shows the ranges too: green to the right for a gain, red to the left for a loss, all options on one scale.

## Step 2b: a picture first, so a 5-year-old could answer

Owner, Thu Dec 3 2026: "update /ask-user-question SKILL to create VISUALs to help me understand like a 5 year old" (after three
questions came back "I did not understand anything"), and again the same evening: "create VISUALs [for each question asked]". Unless
the profile's `visuals` is `"on request"`, EVERY question goes out with one picture, sent just before the question (a new picture for
each new question, also inside a run of verification questions) and built from the real data it rests on:

| 🧩 The question is about | 🖼️ Picture |
|---|---|
| ✅ a finished build to verify | ISSUE / FIX / TRACKER: what was wrong, what was built, what the first real run showed |
| 📄 a change to a page, a table or a paper | BEFORE / AFTER crops, red for removed words, green for added (`/pdf-before-after`) |
| 💵 counts, money, limits | one box or bar per item, one colour per outcome (red blocked, green allowed), a legend, the totals |
| ⚖️ two rules or two measures that disagree | one worked example with real numbers, each rule's arithmetic side by side and its verdict |
| 🧪 an experiment's design | each condition as a row of steps, a mark on the steps it changes, what the first try did |

🧒 ELI5: show the toy, then ask which toy; never ask about a toy the owner cannot see.

- The question line then says "picture just sent" and stays one everyday sentence; each option keeps its pro and con.
- When the owner answers "I did not understand", ask again with a picture, never with more text.
- Checks of finished builds go one at a time: each is its own question with its own evidence picture.
- Every number in the picture comes from a log or file read in this session; a label you cannot back with data is left out.

## Step 3: ask, the right way for who is at the screen

- **Owner at the screen** (wrote within `presence_minutes`): `AskUserQuestion`, up to 4 questions per call, one decision per question,
  recommended first. Make each question stand on its own: the owner may see only the dialog.
- **Owner away** (`away_mode` "text"): post each decision as its own short numbered block, recommended option 1, with the line
  "No answer in <timeout_minutes> minutes runs option 1.", and start a background timer of that length in the same turn. Keep working
  on anything that does not depend on the answer.
- Never hide a decision inside a status reply, a table cell or a paragraph.

## Step 4: after the answer, or the timeout

- Act on the answer at once and do not re-ask it. Free text the owner typed is followed literally.
- On timeout with no owner message: run option 1 and say so in one line, with how to reverse it. A timeout is never agreement to
  anything beyond that one option; a later answer still reverses it.
- An explicit order ("start", "do not wait for me") is never re-gated: fix the concrete failures, then run.

## Owner-only blockers have no default

A credential, a login, a gated dataset, a licence, money, or a step only the owner can perform cannot be defaulted. Write one plain
line naming what is needed and where (a credential by its variable name, never its value), and ask at most one timed question about
what the session does meanwhile.

## Shape (text mode)

```
**Decision (5 min, then option 1 runs): which order for the remaining runs?**
1. Image runs first (Recommended). CVPR: +1 to +3 pp (estimate). Pro, their rows land sooner; con, the last row is unchanged.
2. Keep the current order. CVPR: 0 pp. Pro, no change; con, image rows come last.
Reply 1 or 2.
```

## Anti-patterns

- Buttons while the owner is away (they block until clicked), or a text question without its timer.
- A decision buried in prose, or a choice defaulted silently.
- Pros and cons about effort instead of the goal.
- An option without its pp range, a single exact pp number, or a pp range with no reviewer point or risk behind it.
- Asking what the repo, a log or a search could answer.
- A wall of text where a picture would do, or a picture with numbers nobody measured.
