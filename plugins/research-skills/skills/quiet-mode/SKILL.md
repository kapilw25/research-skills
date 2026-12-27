---
name: quiet-mode
description: The owner's quiet-mode switch, per project, with ADHD reading rules. "quiet mode on" (also the typo "quite mode on") makes every reply up to 5 bullets of at most 15 words, the answer first, emoji markers, text to copy in fenced code blocks, comparisons in compiled markdown tables, no paragraphs ever, and no mid-turn status updates unless the owner asks; "quiet mode off" ends it. Held in code, not memory - the plugin's hooks run quiet_mode.py on every prompt (it flips the switch and reminds the session) and at every stop (it refuses a paragraph, a long bullet or too many bullets). Use when the owner says quiet mode, quite mode, too much text, pile of text, paragraphs, bullet lines, ADHD, robotic updates or "answer in 1 line", and on /quiet-mode on or /quiet-mode off.
---

# 🤫 /quiet-mode: short bullets, no paragraphs, no robotic updates

## 🗣️ What the owner asked

| 📅 When | 💬 Owner's words |
|---|---|
| Sun Dec 6 2026 | "quite mode on / do not POLLUT this chat, with your robtotic updates unless asked / answer in max1 line" |
| Sun Dec 6 2026 | "i want /quiet-mode in /research-skills so that all other research projects can use it" |
| Wed Dec 23 2026 | "Always answer in bullet lines. This is lot of paragraph is confusing for me." |
| Thu Dec 24 2026 | "Up to 5 bullets" (button pick, instead of one line) |
| Sat Dec 26 2026 | "always,... always AVOID PARAGRAPHS", "always answer in BULLET LINEs, with max15 words per bullet line", "use colorful and copy-paste, etc formatted texxt for ADHD support", "use compiled [ not ASCII table] as we are on claude code desktop app", "what else you MUST DO, to improve readability for ADHD folks" |

🧒 ELI5: the owner flips a switch; while it is on, Claude answers in a few short, colourful bullets.

## ✅ Reading rules while ON (ADHD support)

| # | 🧩 Rule | ✅ Do | ❌ Never |
|---|---|---|---|
| 1 | No paragraphs | every line is a bullet, a table row, a code block or a short heading | a sentence on its own line, a wall of text |
| 2 | Short bullets | at most 15 words each, one fact each, up to 5 bullets | two facts joined by "and", a bullet that wraps 3 lines |
| 3 | Answer first | bullet 1 is the result or the decision | a recap of what was done before the result |
| 4 | Emoji marker | start each bullet with one: ✅ done, ❌ failed, ⚠️ risk, 👉 you do, 🔗 link, ⏳ running | colour by emoji only, with no word saying the same |
| 5 | Bold the key | one key word or number per bullet in **bold** | whole sentences in bold |
| 6 | Copy-paste text | a command, prompt or message to paste goes in its own fenced code block | text to paste inside a sentence or in quotes |
| 7 | Tables | comparisons in a compiled markdown table, at most 5 short columns | ASCII box tables in the desktop app |
| 8 | Owner actions last | each starts with 👉 and says where to do it (browser, terminal, this chat) | an action hidden in the middle of a bullet |
| 9 | Steps in order | numbered bullets, one step each | steps inside one bullet |
| 10 | Plain words | dates with the weekday, times in the owner's zone, words for abbreviations | undefined short forms, two time zones |
| 11 | Short links | a 1 to 2 word label, the address hidden | a raw long address in the text |
| 12 | Flat | one level of bullets, a heading only when the reply has 2 or more groups | nested bullets, decorative headings |

Decisions still go on AskUserQuestion buttons with their picture, never in text. Mid-turn status updates are sent only when the owner
asked for them.

## 🔘 Switch it

- 👉 The owner types `quiet mode on` or `quiet mode off` (the typo `quite` works too) as the first line, or in a message of 80
  characters or less. A long message that only quotes the words does not flip it.
- `/research-skills:quiet-mode on` or `off`: run `python3 -I <this skill's folder>/quiet_mode.py --status` to read it; flip it by
  writing or removing `~/.claude/quiet-mode/state/<project folder key>.json` (the working folder with every non-alphanumeric run turned
  into "-"). One switch per project.

## ⚙️ What holds it (code, not memory)

The plugin's `hooks/hooks.json` runs both hooks in every session that has research-skills enabled; nothing to wire per project.

| ⚙️ Hook | 🧩 Does |
|---|---|
| UserPromptSubmit, [the script](quiet_mode.py) with --prompt | flips the switch from the owner's message; while on, puts the reading rules into every turn |
| Stop, [the script](quiet_mode.py) with --stop | while on, refuses a paragraph line, a bullet over 15 words, a heading over 8 words or more than 5 bullets, and names the lines at fault (at most 2 refusals in 10 minutes, so it cannot loop) |

- Fenced code blocks and compiled table rows are not counted: they hold text to copy and comparisons.
- A link's address, the bullet mark and emoji are not words; a `code span` counts as one word.
- The owner asking to "list", "explain", "show me", for a "table", "details" or "step by step" lifts only the 5-bullet cap for that
  turn. Paragraphs and long bullets stay refused.
- Skill loads and hook feedback (transcript entries marked `isMeta`) never count as the owner's message.

Selftest: `python3 -I <this skill's folder>/quiet_mode.py --selftest` (16 of 16, including the owner's real message of Sun Dec 6 2026,
which quotes "quite mode on" inside a longer request and must not flip the switch).

A project that already holds its own quiet-mode hook (dataset-bench-lab's g46_quiet_mode.py) keeps working; the two switches are
separate files.
