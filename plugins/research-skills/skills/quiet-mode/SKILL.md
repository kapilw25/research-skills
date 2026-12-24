---
name: quiet-mode
description: The owner's quiet-mode switch, per project. "quiet mode on" (also the typo "quite mode on") makes every reply 1 line or up to 5 short bullets, with no mid-turn status updates unless the owner asks; "quiet mode off" ends it. Held in code, not memory - the plugin's hooks run quiet_mode.py on every prompt (it flips the switch and reminds the session) and at every stop (it refuses anything longer). Use when the owner says quiet mode, quite mode, too much text, pile of text, robotic updates or "answer in 1 line", and on /quiet-mode on or /quiet-mode off.
---

# /quiet-mode: one line or a few bullets, no robotic updates, until the owner says off

Owner, Sun Dec 6 2026 ~7:40 PM PST: "create and install SKILL for following 'quite-mode' ON or OFF toggle: quite mode on / do not POLLUT
this chat, with your robtotic updates unless asked / answer in max1 line"; ~8:00 PM: "i want /quiet-mode in /research-skills so that all
other research projects can use it". Wed Dec 23 2026: "Always answer in bullet lines. This is lot of paragraph is confusing for me.";
Thu Dec 24 2026, on buttons: "Up to 5 bullets" instead of one line.

| 🔘 State | 🗨️ What every reply does |
|---|---|
| 🤫 ON | the final reply is one line, or up to 5 bullets of at most 200 characters with one fact each and nothing around them (a link address does not count): only what changed or what the owner must decide; no mid-turn status updates unless asked; decisions go on AskUserQuestion buttons |
| 🔊 OFF | normal replies |

🧒 ELI5: the owner flips a switch; while it is on, Claude says one line or a few short bullets and stays quiet while it works.

## Switch it

- The owner types `quiet mode on` or `quiet mode off` (the typo `quite` works too) as the first line of a message, or in a message of
  80 characters or less. A long message that only quotes the words does not flip it.
- `/research-skills:quiet-mode on` or `off`: run `python3 -I <this skill's folder>/quiet_mode.py --status` to read it; flip it by writing
  or removing `~/.claude/quiet-mode/state/<project folder key>.json` (the key is the working folder with every non-alphanumeric run
  turned into "-"). One switch per project, so quiet mode in one project leaves the others as they are.

## What holds it (code, not memory)

The plugin's `hooks/hooks.json` runs both in every session that has research-skills enabled; nothing to wire per project.

| ⚙️ Hook | 🧩 Does |
|---|---|
| UserPromptSubmit: `quiet_mode.py --prompt` | flips the switch from the owner's message; while on, puts the short-reply rule into every turn |
| Stop: `quiet_mode.py --stop` | while on, refuses a final reply that is neither one line nor up to 5 short bullets (at most 2 refusals in 10 minutes, so it cannot loop); the owner asking to "list", "explain", "show me", for a "table", "details" or "step by step" lifts the limit for that turn |

Skill loads and hook feedback (transcript entries marked `isMeta`) never count as the owner's message.

Selftest: `python3 -I <this skill's folder>/quiet_mode.py --selftest` (11 of 11, including the owner's real message of Sun Dec 6 2026, which
quotes "quite mode on" inside a longer request and must not flip the switch).

A project that already holds its own quiet-mode hook (dataset-bench-lab's g46_quiet_mode.py) keeps working; the two switches are separate files.
