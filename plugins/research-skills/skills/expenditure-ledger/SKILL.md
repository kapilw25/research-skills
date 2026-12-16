---
name: expenditure-ledger
description: Keep one private expenditure ledger for every project of a lab - every account-wide bill line (rented GPU boxes, OpenAI, Google, Fireworks and other API vendors) tagged with its project and month, with the evidence that names the project - and give each project its spend per month and per vendor. Drop a new bill export, rebuild, and the ledger refuses to finish while a vendor's rows do not add up to its bill or a new GPU box has no project. A box two projects shared is split by their job times from the logs. Each project's cost page reads only its own rows. Use when a new bill arrives, when the owner asks what a project cost, how much GPU or API money went where, per month or per project, and when a cost box or budget table needs real bills instead of estimates.
---

# /expenditure-ledger: every bill once, tagged with a project and a month

Bills come per account, not per project: one vast.ai invoice holds the boxes of every paper, one OpenAI invoice every run. Owner, Tue
Dec 15 2026: "can we keep a common (across all 3 and future projects) LOGs of expenditure per project [GPU, API, per month, etc]?",
after a cost box showed no GPU rental at all and the bill split by hand put a September box under the wrong paper.

**Project facts** live in each project's `.claude/skill-profiles/expenditure-ledger.md`, one ```json block: `ledger_dir` (the
private ledger checkout), `ledger_repo` (its URL), `project` (this project's key in the ledger). The ledger itself (bills, rules,
builder) is private; this skill holds only the method.

## Ledger layout (the private repo)

| 📁 Path | 🧩 Holds | 🔒 In git |
|---|---|---|
| bills/raw/ | the exports as downloaded | ❌ (card references, e-mail) |
| rules/ | GPU box to project rows with evidence, API vendor to project rows, prices, project keys | ✅ |
| ledger.csv | one row per bill line: date, month, vendor, kind, item, amount, project, rule | ✅ |
| SUMMARY.md | project x month and project x vendor tables | ✅ |
| the builder | rules + raw bills to ledger.csv and SUMMARY.md; exit 1 on any gap | ✅ |

## Step 1: a new bill arrives

The builder is `build_ledger.py` at the ledger root. Drop the export in `bills/raw/` and run `python3 <ledger_dir>/build_ledger.py`. It stops when a vendor's rows do not add up to its
bill, a GPU box has no rule, or a priced model has no price. Fix the rule, never the total.

## Step 2: tag a new GPU box (evidence, never a guess)

| 🔎 Evidence, strongest first | 🧩 Where |
|---|---|
| the box's vast label, set to the project key at rental (the ledger's label script, run by the chat that gets the SSH line) | vast.ai API |
| the vast shell prompt `root@C.<instance id>` | the project's chat transcripts |
| a repo note or script naming the instance | `git grep <id>` in each project |
| the ssh target the project used that week | ssh commands in the chat transcripts, by date |
| which paper the chat worked on that week | paper paths named in the chat that week (a repo can hold several papers) |

A box two projects used: split it by the start and end of each project's own GPU jobs (queue logs, `nvidia-smi` samples in the chats).
Halve the overlap, give idle time to the project that kept the box, and write one rule row per project saying how. A box no log
names is `unknown`, with its amount, never folded into a project.

## Step 2b: hourly, by itself

A devbox cron pulls the charges and the running boxes through the vast.ai API (the key reaches the script through keyrun, never
printed), tags each new box from its label or from the chat logs (one project must hold 80% of the chat lines naming the box while it
ran), rebuilds and pushes. A shared box or a box nothing names goes to ALERTS.md and stops the build until its rule rows exist.

## Step 3: the project's view

A project's cost page reads `ledger.csv` rows with its own `project` key, never the raw exports; the ledger is the one copy. Report
per month and per vendor from SUMMARY.md, and say when a box is still running (its bill grows until it stops).

## Rules

- Raw exports never go into git; ledger rows carry no card number, invoice id or e-mail.
- An API vendor goes to a project only with evidence (the models billed are that project's benchmark models, or that project's API
  gate refused closed-API runs); say so in the rule.
- Every correction is a rule edit plus a rebuild, with the reason in the commit message.
