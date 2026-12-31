# research-skills

Claude Code skills for auditing research papers before submission. Each skill is generic: the method lives in the skill, and every
project fact (page limit, drafts, where results and TODO tables live, keywords per experiment) lives in a small profile file
inside the project that uses it.

| Skill | What it prints |
|---|---|
| [audit paper checklist discrepancy](plugins/research-skills/skills/audit-paper-checklist-discrepancy/SKILL.md) | per draft: checklist item, PASS, FAIL or N/A, page and line evidence, fix; plus a cross-draft table |
| [audit ablation coverage](plugins/research-skills/skills/audit-ablation-coverage/SKILL.md) | experiment x draft matrix (table, figure, mention, missed, placeholder, skipped, not yet), the finished results a draft misses, and unmapped inventory |
| [human rating yesno](plugins/research-skills/skills/human-rating-yesno/SKILL.md) | a private claude.ai rating page for short video clips or text answers (yes/no keys, 0.5x by default, one coloured button per rater on a shared laptop, full-screen item, rounds as tabs with a finished round kept read-only, levels, a list that opens any item, owner progress bars per rater and round; helps the rater picks: selected words read aloud, a practice round with the owner's answers, own yellow marks), then agreement: yes-rates with 95% intervals, Fleiss and Cohen kappa, practice answers dropped |
| [pdf before after](plugins/research-skills/skills/pdf-before-after/SKILL.md) | side by side BEFORE / AFTER crops of two PDF versions (files or git commits): every changed region found automatically with red / green word highlights, a figure or table by caption, named spans, all pages, or two text files |
| [venue judge kit](plugins/research-skills/skills/venue-judge-kit/SKILL.md) | for one target venue: the official call's facts, the 5 closest accepted papers (each confirmed on the proceedings site, joined into one PDF with start pages) and a three-step LLM-judge prompt with a Sources table; a check re-verifies URLs, weekdays, titles, start pages and venue labels |
| [accept reject papers](plugins/research-skills/skills/accept-reject-papers/SKILL.md) | the 5 accepted and 5 rejected papers closest to one draft at a venue with public reviews (NeurIPS Evaluations and Datasets, ICLR datasets and benchmarks), with scores, OpenReview links and one line on why each is close; a fresh paper-finder agent picks them and a second fresh agent, the relevance-auditor, tries to show each one is not relevant (random papers are mixed in as a control); its check refuses an invented id, a wrong title, a wrong side, an accepted paper the venue's own site does not list, or a list nobody audited; a third fresh agent, the lesson-writer, turns their reviews into a TODO list for our draft |
| [paper reading for 5year](plugins/research-skills/skills/paper-reading-for-5year/SKILL.md) | 🐶 one paper as a funny page: every page, marks, boxes and cartoons |
| [audit like a human](plugins/research-skills/skills/audit-like-a-human/SKILL.md) | per page section: a picture, layer-1 lint rows L1-L8 (overlap, spill, small text, text dump, repeats, bars from sentences, clocks, sideways), then fresh `human-reader` agents' one-look conclusions and H1-H10 rows; a layout digest a publish gate can compare |
| [audit robotic tone](plugins/research-skills/skills/audit-robotic-tone/SKILL.md) | per sentence of an abstract (and body with `--all`): the engineering-report signals (number load, hedges, jargon, telegraph style) and a fresh judge's YES/NO veto; manual only |
| [ask user question](plugins/research-skills/skills/ask-user-question/SKILL.md) | decisions as 2-4 options, recommended first, each opening with its estimated change in acceptance probability at the target conference (pp, up or down), then its pro and con judged by the project's goal; buttons while the owner is present, numbered text with a timer when away |
| [gpu watchdog](plugins/research-skills/skills/gpu-watchdog/SKILL.md) | a rented GPU box from its first minute to its last: keep or replace in 5 minutes, a 1-minute test per kind of job, an hourly picture of every task on the owner's phone (gain, status, finish time, average GPU use of 15 minutes), an alert after 2 minutes under 25%, on a failed job or when the credit ends before the jobs, a speedup hunt every 2 hours, and at the end a copy checked twice, then stop and, with the owner's yes, delete |
| [knowledge base](plugins/research-skills/skills/knowledge-base/SKILL.md) | every run: is the one knowledge-base folder up to date (YES, or NO and updated now), any second copy of a figure, table or number, every open draft's LaTeX log reading only from the folder, and the shipped, pushed and live site copies equal to it |
| [check table yesno](plugins/research-skills/skills/check-table-yesno/SKILL.md) | a table of checks rewritten as Check (a yes/no question) \| Answer (Yes or No only) \| Evidence (numbers with denominators), and a checker, which refuses a LaTeX or Markdown table that drifts back (labels, "Partly", evidence with no number) |
| [quiet mode](plugins/research-skills/skills/quiet-mode/SKILL.md) | nothing while on: the owner's "quiet mode on" / "quiet mode off" flips a per-project switch; while on, hooks keep every reply to up to 5 bullets of at most 15 words with emoji markers, copy-paste text in code blocks, compiled tables and no paragraphs (ADHD support), and no mid-turn status updates unless the owner asks |
| [expenditure ledger](plugins/research-skills/skills/expenditure-ledger/SKILL.md) | one private ledger for every project: each account-wide bill line (GPU boxes, API vendors) tagged with project and month from evidence, a shared box split by job times, project x month and project x vendor tables; the rebuild stops while any vendor's rows do not add up to its bill |
| [tables joined words](plugins/research-skills/skills/tables-joined-words/SKILL.md) | every table cell token that joins more than 2 words (a hyphen chain, a raw domain as a link label), with the fix; its checker exits 1 on any hit in a .md file or a chat reply draft |
| [sync official review](plugins/research-skills/skills/sync-official-review/SKILL.md) | a new official review in the project's official review folder: a tidy copy with every review word kept and PII removed (word check), one ELI5 card per reviewer point, its points merged into the review TODOs with live status dots and one picture per section, the decision recorded; a hook notices raw pastes |
| [social media post](plugins/research-skills/skills/social-media-post/SKILL.md) | one X video a day: ONE unbroken shot of ONE project's own moving output (projects take turns), measured beside the 6 most-liked research-result videos on X, one command to run over its last seconds; the day's project session picks the film, the owner approves on the phone, and only then Claude in Chrome posts it (links in the reply, never in the post) |
| [audit as target conference](plugins/research-skills/skills/audit-as-target-conference/SKILL.md) | a paper read as a harsh reviewer of the named conference would, from page pictures only: the review form, 45 checks with page and line, the missing ablations, a rating, the top 10 fixes, and 13 reasons benchmark papers get rejected |
| [audit judge pattern](plugins/research-skills/skills/audit-judge-pattern/SKILL.md) | what several AI judges repeat about one paper (contribution first, 2 to 3 findings, a close on what to do next), checked against its PDF or .tex, with each judge sentence that is still in the draft |
| [audit paper variants](plugins/research-skills/skills/audit-paper-variants/SKILL.md) | one shared source for many venue drafts: which draft holds a stale copy or a pasted paragraph, one build and one gate table for all, frozen drafts left alone |
| [paper writing](plugins/research-skills/skills/paper-writing/SKILL.md) | rules for papers that lead with the finding: abstract order, limits in one short paragraph, no build history, check tables, judge prompts, proposals that start from accepted samples |
| [research direction](plugins/research-skills/skills/research-direction/SKILL.md) | when a rival is ahead: the gap in numbers, each cause and fix with a source, and a five-step plan that becomes queue entries |
| [audit novelty](plugins/research-skills/skills/audit-novelty/SKILL.md) | per claim of newness: NEW, NARROWED, TAKEN or DECORATION, from a fresh reader who tries to refute it with 8 or more searches, with every source opened |
| [audit pii](plugins/research-skills/skills/audit-pii/SKILL.md) | names, attributions, meeting words, e-mail addresses, IPs and key-like strings in the files a project shows to others |
| [plot standards](plugins/research-skills/skills/plot-standards/SKILL.md) | 11 rules for every figure (sorted bars, one colour per item, no overlaps, a PDF twin, whiskers), and trimming text instead of shrinking figures |
| [tables md](plugins/research-skills/skills/tables-md/SKILL.md) | bare cells, paths that cannot be clicked, wide scoreboards and cells over 15 words in markdown tables, plus a click-through test for filterable HTML tables |
| [emojies](plugins/research-skills/skills/emojies/SKILL.md) | one shape and colour language for tables, diagrams and checklists, with a legend |
| [explain eli5](plugins/research-skills/skills/explain-eli5/SKILL.md) | chat replies in everyday words, one idea per sentence, one line when one line is asked |
| [naming prefix](plugins/research-skills/skills/naming-prefix/SKILL.md) | files whose names keep siblings from sorting together, and version numbers used twice |
| [infra pilot first](plugins/research-skills/skills/infra-pilot-first/SKILL.md) | a small run of the whole pipeline before any long GPU job: seven checks, and gates at 1, 10 and N items |
| [infra trackers](plugins/research-skills/skills/infra-trackers/SKILL.md) | alerts from a running training job: the model's own answers on fixed questions, repeats, parse failures, speed, memory |
| [infra delete instance](plugins/research-skills/skills/infra-delete-instance/SKILL.md) | SAFE TO STOP, or a list of what would be lost, before a rented GPU box is switched off |
| [gpu ssh desktop](plugins/research-skills/skills/gpu-ssh-desktop/SKILL.md) | ready ssh and scp commands to drive a rented GPU box from a Mac session |

Each skill runs as `/research-skills:<folder name>`, for example `/research-skills:quiet-mode`; the link opens its SKILL.md.

Hardcoded hook, no skill and no agent: [ai_signature_gate.py](plugins/research-skills/hooks/ai_signature_gate.py) runs at every
stop in every project with the plugin enabled. A copy-paste block in a reply (a fence with no language, or text, md or tex) that
holds a semicolon, `--`, an em or en dash, an ellipsis glyph, curly quotes, "!", an arrow glyph, a stock opener (Moreover,
Furthermore, Notably ...) or one of about 55 stock LLM words is refused once with the hits. The same script checks paper sources:
`python3 -I plugins/research-skills/hooks/ai_signature_gate.py <draft>/0_main.tex` (follows `\input`, exit 1 on any hit).

Hardcoded hook, no skill and no agent: [poster_image_gate.py](plugins/research-skills/hooks/poster_image_gate.py) keeps the poster
image (Figure 1, the hook) on page 1 of every paper draft (owner, Wed Dec 23 2026: "No compromise"). `git commit`, `git push` and
`git_push.sh` are refused while a draft they carry fails, the session is told right after a LaTeX build, and a turn that built such
a draft cannot end. A draft is a PDF with a same-name .tex that has an abstract; supplements, checklists and other people's papers
are not drafts. Only a submitted draft is exempt: a `FROZEN` file in its folder that is already committed. Check by hand:
`python3 -I plugins/research-skills/hooks/poster_image_gate.py <draft>/0_main.pdf`; `--selftest` runs 26 cases. It cannot see
whether the image is a good hook: that stays a person's call.

Hardcoded hook, no skill and no agent: [other_submission_gate.py](plugins/research-skills/hooks/other_submission_gate.py) keeps
every paper draft silent about other submissions of the same work (owner, Wed Dec 23 2026: "NEVER, i repeat NEVER, mention any
other submissions"): no concurrent-review footnote, no "an earlier version appeared at", no non-archival version, no venue that
also has it. It reads the body of the PDF (text before References) and uses the poster gate's draft rules and its three stops:
commit and push refused, the session told after a build, a turn that built such a draft cannot end. A venue's own kit footer
(NeurIPS "Submitted to ...", ICML "Under review by ...") is not a mention. Check by hand:
`python3 -I plugins/research-skills/hooks/other_submission_gate.py <draft>/0_main.pdf`; `--selftest` runs 16 cases. Run on the
193 tracked drafts of four local repos: 3 old FactorJEPA preview builds carry the old footnote, no false alarm.

Hardcoded hook, no skill and no agent: [no_deferral_gate.py](plugins/research-skills/hooks/no_deferral_gate.py) runs at every
stop. A line of the final reply that parks work ("needs code", "not built yet", "I build X next", "after the queue finishes",
"for after the deadline", "deferred") is refused once, unless the same line names an owner-only blocker (the owner's go,
a credential, a licence, money) or says the work runs now and the turn really started it (an Agent call, an Edit or Write
to a code or config file, or a test or SANITY run). A "building now" claim with no such call is refused too. It follows the
common Stop-hook practice: `{"decision": "block", "reason": ...}`, an early exit on `stop_hook_active`, at most 2 refusals
in 10 minutes. Selftest: `python3 -I plugins/research-skills/hooks/no_deferral_gate.py --selftest` (10 of 10, built on the
Dec 8 2026 reply that set it off).

The checklist is built from the NeurIPS 2026 paper checklist and reviewer guidelines, the AAAI-27 submission rules and
reproducibility checklist, the ICLR 2026 author guide and LLM policy, and community pre-submission lists; the sources are listed
in the skill.

## Install

```bash
# once per machine (user scope), or per project with --scope project (written to that project's .claude/settings.json)
claude plugin marketplace add kapilw25/research-skills
claude plugin install research-skills@research-skills
# inside a session the same is: /plugin marketplace add kapilw25/research-skills, then /plugin install research-skills@research-skills
claude plugin marketplace update research-skills      # pull new versions later
```

Requirements: Python 3 (standard library only) and poppler-utils (`pdftotext`, `pdfinfo`, `pdffonts`; `pdftoppm` for page pictures).
`audit-like-a-human` also needs Node with a scratch Playwright folder (`SHOTENV`, see its SKILL.md); nothing is installed into a project environment.

## Profiles

Each skill looks for `.claude/skill-profiles/<skill-name>.md` above the working directory (or takes `--profile`). The profile is a
short table for people plus one ```json block the script reads. Unknown keys are refused, so a typo fails loudly.

```text
<your project>/.claude/skill-profiles/audit-paper-checklist-discrepancy.md   page limit, review mode, baselines, identity terms, macro rule
<your project>/.claude/skill-profiles/audit-ablation-coverage.md             inventory sources, drafts, experiments with keywords
<your project>/.claude/skill-profiles/audit-like-a-human.md                  accepted findings with reasons, shooter options, pages, widths
<your project>/.claude/skill-profiles/audit-robotic-tone.md                  jargon to add or drop, names whose digits are not numbers
<your project>/.claude/skill-profiles/ask-user-question.md                   goal, target conference, constraints, timeout, presence window, never-ask list
```

`profiles/factorjepa/` holds a complete worked example of both.

## Run without Claude

```bash
python3 -I plugins/research-skills/skills/audit-paper-checklist-discrepancy/check_paper.py paper/main.tex --profile my.md
python3 -I plugins/research-skills/skills/audit-ablation-coverage/check_coverage.py paper/main.pdf --profile my.md --root .
```

## Layout

```text
.claude-plugin/marketplace.json              marketplace "research-skills"
plugins/research-skills/.claude-plugin/plugin.json
plugins/research-skills/skills/<skill>/SKILL.md + script
profiles/<project>/<skill>.md                example profiles (copy into <project>/.claude/skill-profiles/)
```
