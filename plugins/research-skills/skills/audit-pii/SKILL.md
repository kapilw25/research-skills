---
name: audit-pii
description: Keep personal names, personal attributions and other personal data out of every project artifact (plan docs, dashboards, state JSON, commit messages, chat drafts, memory notes, skills). Decisions are stated impersonally ("is set as the default", "the v3 plan"), never as someone's call, plan or words; meetings, syncs, transcripts and direct messages are context and are never cited, linked or dated in an artifact; role labels (data teammate, platform team, owner) appear only where the role itself is the information; raw transcripts stay local and gitignored. Use before writing or committing any document that quotes a person or records a decision, and whenever a transcript, message or meeting note is turned into a plan.
---

# /audit-pii: impersonal decisions, no names, no meeting citations, transcripts stay local

Origin: plans built from meeting transcripts carried colleague names, then role labels that read as blame, then meeting citations, then organizational content lifted from the conversation. One root cause: a transcript was treated as a SOURCE of plan facts. The rules fix the habit; the scanner at the end is the last check, never the first.

**Project facts** (the names known in the workspace, the folders to scan, organizational phrases to catch, where raw transcripts live) are in the
project's profile, `.claude/skill-profiles/audit-pii.md`, one ```json block. Keys: `names`, `scan_paths`, `scan_exts`, `skip_paths`,
`allow_lines`, `org_phrases`, `transcripts_dir`. Unknown keys are refused; every key has a default. This file holds only the method.
The profile is never public: it lists real names. Never copy a name from it into this skill, a report or a commit message.

## Rule 1: decisions are stated impersonally

A decision, plan, preference or hypothesis is written as a fact about the project's current state, never as a person's possession or utterance, and never traced back to the meeting, sync, transcript, message or thread it came from. A bare decision date ("decided {date}") is the most provenance allowed.

| ❌ personal attribution | ✅ impersonal |
|---|---|
| Method + model is the lead's default | Method + model is currently set as the default |
| rebuilt to the lead's plan / the agreed plan | rebuilt to the v3 plan |
| the lead's call on {date} / decided at the {date} sync | decided {date} |
| the lead's hypothesis / his hypothesis | the hypothesis under test |
| the training the lead asked for first | the training set as the first job |
| one per data source the lead listed | one per data source |
| exactly the lead's words / as proposed | planned |
| the lead offered to post once results start | (dropped: organizational, see Rule 1b) |

The research lead is never named and never labelled in prose. The words "coach", "lead", "manager", "mentor" do not appear in artifacts at all, nor do pronouns for colleagues. Neither do "sync", "meeting", "transcript", "message", "thread" as the origin of a decision, and no artifact links into the transcripts folder.

## Rule 1b: technical content only

An artifact records WHAT is built, measured, trained, released and with which numbers. It never records organizational process from a conversation: who will post where, which channel is told, release politics, product roadmap tie-ins, opinions about infrastructure, or who confirms what. Process facts that are technical stay: priorities from a written policy, budgets, dates of decisions.

| ❌ organizational, from the conversation | ✅ technical equivalent |
|---|---|
| the {internal channel} is messaged when the first numbers land | release checklist: dataset card, model card, license |
| a model that beats production may not be releasable; dataset as the fallback | release artifacts are decided from the week-4 results |
| machine X is the best training source | trainings and evals run on machine X |
| the product's next step | (dropped: not part of the experiment) |
| no idle watchdog by owner decision | no idle watchdog (decided {date}) |

Test before writing a sentence into a plan, dashboard label or state note: could it appear in the paper's method or appendix? If not, it does not go in.

## Rule 2: role labels only where the role is the information

A role label is allowed when the reader needs to know WHO to go to, not to record who decided something: `data teammate` for "ask the data teammate for the registry link"; `platform team` or a channel handle for the cluster team; `owner` for the user in third-person notes, sparingly.

Identifiers are not prose and stay as they are: git branch names (`{user}/{project}`), the account name inside a hosted URL, git author fields, repo owner handles, author blocks inside a manuscript source. Never rewrite those.

## Rule 3: transcriptions and transcripts

- Verbatim transcription of someone else's document: replace the author line with "(name withheld)" and say so in the footer, dated. Everything else stays verbatim.
- Raw transcripts, message exports and meeting notes live under the profile's `transcripts_dir` (default `plans/transcripts/`), gitignored in every project. Any `!plans/**` negation in the project `.gitignore` must be followed by a `plans/transcripts/` line, because the later rule wins.
- Memory files and any recall index follow the same rules.

## The workflow fix, every time a conversation becomes a plan, label or note

1. Triage first, write second. Split every sentence of the source into three bins: technical decision or number (goes into the artifact, stated as project state); organizational process (stays in the local notes under the transcripts folder); attribution or quotation (dropped).
2. Write only from the first bin, with the paper test of Rule 1b on each sentence.
3. Run the scanner as the last check. A hit means the triage failed: fix the habit, not only the phrase.

## The gate: run before every commit that touches docs, dashboards or state

```
python3 -I <this folder>/pii_scan.py [--root DIR] [PATH ...]
```

It scans the profile's `scan_paths` (file types `scan_exts`, never `skip_paths`) and prints `file:line: class: text` for each hit, exit 1 on any:

| 🔎 class | 🧾 what it finds |
|---|---|
| name | a name from the profile's `names` |
| attribution | coach, mentor, lead, manager, or he, she, his, her |
| meeting | transcript, meeting, team sync, "NN-NN sync" (a technical file sync is fine: put such a line in `allow_lines`) |
| org | a regex of `org_phrases` (organizational content) |
| email, ip, key | an e-mail address, an IPv4 address, a key-like string (documentation domains are skipped) |
| ignore | the transcripts folder exists but git does not ignore it |

Zero hits is the pass condition. A hit is fixed by rephrasing impersonally, never by deleting the fact or the date. `--selftest` runs 16 cases.

## When a name, attribution or organizational sentence slipped through

1. Rephrase every occurrence in the working tree (docs, pages, state notes, memory). Keep the meaning and the date.
2. Do NOT rewrite pushed git history unless the owner explicitly orders it; note the exposure in the commit body.
3. Add the new name or phrase to the profile's `names` or `org_phrases`, and to the audit rubric.
4. Never paste transcript wording into an artifact; paraphrase the decision as project state.

Related: the audit rubric's "no personal names or attributions" check; chat drafts go to the owner's own inbox, never to a colleague.
