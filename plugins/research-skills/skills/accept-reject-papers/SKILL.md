---
name: accept-reject-papers
description: Find the 5 accepted and 5 rejected papers closest to a project's paper at a venue with public reviews (NeurIPS 2026 Evaluations and Datasets by default, plus all of ICLR 2026, orals, posters and rejects in every area, where every rejection is public), with their review scores and OpenReview links, for any project (SwiPO, Hospital Bench, FactorJEPA, an RL environment). A fresh paper-finder agent that knows nothing of the conversation ranks the public lists against the paper, reads the abstracts and picks per group; a second fresh agent, the relevance-auditor, tries to show that each pick is not relevant without seeing the finder's reasons; a script refuses an invented id, a wrong title, a pick on the wrong side, an accepted pick the venue's own site does not confirm, and a list that was not audited. The reviews and meta-reviews are then read as a lesson list for the draft. Use when the owner asks for accepted and rejected papers, meta-reviews, "why was a paper like ours rejected", NeurIPS D&B or E&D examples, or calibration with rejections, and before judging a benchmark paper.
argument-hint: <paper.pdf or .tex> [source ...]
---

# /accept-reject-papers: 5 papers that got in, 5 that did not, both close to ours

Accepted papers show the bar. Rejected papers with public meta-reviews show what falls below it. This skill finds both for one paper.
It holds only the method; a project's picks stay in that project.

## Where the files live (owner picks, Wed Dec 23 2026: beside our own reviews, folder name `other_papers`)

```text
overleaf/official_review/                      our own reviews (sync-official-review)
overleaf/official_review/other_papers/         other people's papers, one set for ALL open submissions of the project
    accept_reject.json                         the picks (Step 2, paper-finder agent)
    accept_reject_audit.json                   relevant or not, per pick (Step 3, relevance-auditor agent)
    accept_reject.md                           the readable list (written by Step 3)
    TODOs.md                                   what the reviews teach, as task rows with dots and pictures (Step 5)
    <n>_<stage>/accept/  <n>_<stage>/reject/   each paper's PDF and its reviews as .md (Step 4); plain accept/ and reject/ without groups
```

Never inside one venue's draft folder: the same picks serve every open draft. A repo with papers in sub-folders uses
`papers/<paper>/overleaf/official_review/other_papers/`. Keep the sub-folder: files placed directly in `official_review/` are taken for
our own reviews by the sync hook and the review simulator.

Owner, Wed Dec 23 2026: "build a SKILL to find 5 (accept) and 5(reject) papers from above NeurIPS [D&B] URL MOST RELEVANT, so that they
can be used for any project [SwiPO, Hospital Bench, FactorJEPA and any new one, such as RL environment.]"

## Which venues can teach us (each rule read on the venue's own page, Dec 23 2026)

| Venue | Reviews of accepted papers | Reviews of rejected papers | Source |
|---|---|---|---|
| NeurIPS 2026 E&D | public | only if the authors agree: 57 papers | [reviewer guide](https://neurips.cc/Conferences/2026/EvaluationsDatasetsReviewerGuidelines) |
| ICLR 2026 and 2027 | public | public, all of them: 8,345 in 2026 (621 in datasets and benchmarks) | [2026 guide](https://iclr.cc/Conferences/2026/AuthorGuide), [2027 call](https://iclr.cc/Conferences/2027/CallForPapers) |
| ICML 2026 | public | only if the authors agree | [2026 call](https://icml.cc/Conferences/2026/CallForPapers) |
| DMLR | public | only if the authors agree | [reviewer guide](https://data.mlr.press/reviewer-guidelines) |
| CVPR, ICCV, ECCV | never public | never public | [CVPR 2027](https://cvpr.thecvf.com/Conferences/2027/AuthorGuidelines), [ICCV 2025](https://iccv.thecvf.com/Conferences/2025/AuthorGuidelines), [ECCV 2026](https://eccv.ecva.net/Conferences/2026/SubmissionPolicies) |
| ACL ARR | not on the paper's page | not on the paper's page; some are donated to a research dataset | [ARR data](https://aclrollingreview.org/peer-review-data-collection/) |

**Reference set for every project (owner picks, Wed Dec 23 2026): NeurIPS E&D plus all of ICLR 2026**, its
[orals](https://openreview.net/group?id=ICLR.cc/2026/Conference#tab-accept-oral),
[posters](https://openreview.net/group?id=ICLR.cc/2026/Conference#tab-accept-poster) and
[rejects](https://openreview.net/group?id=ICLR.cc/2026/Conference#tab-reject). The script ranks three lists by default, and prints them apart
because they teach different things:

| Source | Accepted | Rejected | Teaches |
|---|---|---|---|
| `neurips-ed-2026` | 971 | 57 | the bar for an evaluation paper |
| `iclr-db-2026` | 439 | 621 | same paper type: datasets and benchmarks |
| `iclr-other-2026` | 4,912 | 7,724 | same question, any paper type: the other 20 ICLR areas |

Reading only the benchmarks area missed close papers: HieraSuite for SwiPO (rejected, filed under alignment and safety) and SafeAgentBench
for Hospital Bench (rejected, filed under robotics). Withdrawn and desk-rejected papers stay out: no area chair weighed their reviews.

The lists also hold the best lessons: 27 papers rejected at ICLR 2026 were later accepted at NeurIPS 2026 E&D (matched by
title and shared authors), for example TherapyGym and SENTINEL, so two public sets of reviews show what changed.

Two traps:

- The 57 public NeurIPS rejections are the ones whose authors agreed to show them, about 2% of all papers not accepted (970 accepted is 25.8% of
  the submissions). They are examples, never statistics: write "a paper like ours was rejected for X", never "X is the usual reason".
- Another venue's reviews do not know the target venue's scope. For the target's own bar use
  [venue-judge-kit](../venue-judge-kit/SKILL.md) (its accepted papers and its call) next to this skill.

## Who does what (owner, Thu Dec 24 2026: a fresh agent finds, an audit agent asks if the finds are not relevant)

| Step | Who | Sees | Never sees |
|---|---|---|---|
| 1, 2 find and pick | `paper-finder`, a new agent per project | our paper, the group names, the public lists | the chat, earlier picks, our reviews |
| 3 audit | `relevance-auditor`, a new agent per run | our paper, title and abstract of every pick, random papers mixed in | the finder's reasons, sides, scores, decisions |
| 3 check | the script | the lists, the venue's site, both files | nothing is hidden |
| 4 fetch | the session | everything | |
| 5 learn | `lesson-writer`, a new agent per project | our paper, our TODO lists, all saved reviews | the chat |

- The session names the groups and starts both agents; it never picks a paper itself. A session that has worked on the paper for days finds what it expects.
- Never fork: a fork inherits the whole chat. Start each agent by its name with only the inputs its file lists, and never add an opinion or an earlier list.
- The finder never audits its own picks, and a second audit is a new agent.

Brief for the finder (fill the brackets, add nothing):

> Paper: [path]. Groups: [name: one line], ... Script: [this skill's folder]/find_papers.py. Write the picks to [path]/accept_reject.json. Scratch folder: [path].

Brief for the auditor:

> Our paper: [path]. Input: [scratch]/audit_input.json. Write the verdicts to [path]/accept_reject_audit.json.

## Step 1: rank (the paper-finder runs it)

```bash
S=<this skill's folder>/find_papers.py
python3 -I $S sources                                   # venues, counts, who can see the reviews
python3 -I $S rank --paper <draft>/0_main.pdf --out <scratch folder> \
    --facet "<topic in 5 to 15 words>" --facet "<method>" --facet "<how it is evaluated>" --facet "<its main finding>"
```

Give 3 to 6 facets: topic, method, evaluation style, the finding, the paper type (audit, benchmark, dataset). One facet alone returns
near copies of one word. A new venue or year is one entry in `sources.json`.

## Step 2: read and pick (the paper-finder)

The rank is word overlap, not judgment. Read the abstracts in `shortlist.json` (at least the top 15 of each side) and pick 5 and 5:

1. Same question first, same evaluation type second, same field last. An audit in chemistry teaches an audit paper more than a safety
   dataset does.
2. The `iclr-other-2026` list is full of method papers. Take one only when its question is ours (rules in a system prompt, over-refusal); a new
   training loss that shares our words is not close.
3. Prefer one or two low-scored accepted papers and one or two high-scored rejected ones: the border is where the lesson is.
4. When fewer than 5 rejected papers are close, say so and fill from the two ICLR sources instead of stretching a weak match.

Write `overleaf/official_review/other_papers/accept_reject.json` (`paper` names the project and the draft it was ranked against):

```json
{"paper": "SwiPO, all open submissions (ranked against the ACL 2027 draft)",
 "accept": [{"source": "neurips-ed-2026", "id": "eDvLM8DzS1", "title": "...", "why": "one line: what it shares with our paper"}],
 "reject": [{"source": "neurips-ed-2026", "id": "V6hRUbmMdC", "title": "...", "why": "..."}]}
```

### Sort the picks by the stages of our own paper, not by "method" or "benchmark"

Owner pick, Thu Dec 24 2026, for SwiPO: groups are the stages of the draft (diagnostic evaluation, mathematical characterization, benchmark,
controlled training interventions). Name them in `groups`, in the paper's order, and give every pick one `group`:

```json
{"paper": "...", "groups": ["Diagnostic evaluation", "Mathematical characterization"],
 "accept": [{"source": "...", "id": "...", "title": "...", "why": "...", "group": "Diagnostic evaluation", "open_first": true}], "reject": []}
```

- **Why not method against benchmark:** of SwiPO's first 16 picks, 9 were audits or analyses and fit neither, 4 were both, and none was only a
  method. That split also hid that no pick covered the paper's math. A project whose paper is a plain method or a plain benchmark can still name those two groups.
- **What stays true of the split:** reviewers are told to read the same criteria differently per type
  ([NeurIPS 2026](https://neurips.cc/Conferences/2026/ReviewerGuidelines)), so compare a lesson only with picks of the same group.
- **Fill every empty side.** Rank again with facets for that stage alone, then pick. The check prints "None yet: a gap to fill" where a side is empty.
- **`open_first`:** mark one rejected paper per group, the closest, so the owner's first pages teach something about every stage.

## Step 3: audit, then check

```bash
python3 -I $S blind overleaf/official_review/other_papers/accept_reject.json --paper <draft>/0_main.pdf --out <scratch folder>
# now a fresh relevance-auditor agent reads the draft and audit_input.json, and writes accept_reject_audit.json
python3 -I $S check overleaf/official_review/other_papers/accept_reject.json --paper <draft>/0_main.pdf     # exit 1 on any wrong or irrelevant pick
```

What the check does with the audit:

| Audit says | Check |
|---|---|
| `yes` or `partly` | passes; the list shows 🟢 or 🟡 |
| `no` | refused: drop the pick, or a new finder replaces it and a new auditor judges the new list |
| the wrong group | refused until the pick (and its saved pages) moves to the group the auditor named |
| a random paper is relevant | the whole audit is void: start a new auditor |
| a quote that is not in the abstract or not in our paper | refused |
| a pick without a verdict | refused |

Leave out `--paper` on later runs when the draft has changed; the quotes from our paper were checked when the audit was made.

The list says per paper if its page is ✅ saved (its title is in a file of `accept/`, `reject/` or `reviews/`), ⭐ to open first, or ⬜ still to
open. Run the check again after new pages arrive.

Commit both files. When a new draft opens with a different question, rank again against it and add only what the list lacks.

## Step 4: get the review texts, the allowed way

OpenReview asks scripts to log in ("Log in even if your script only reads public data",
[docs](https://docs.openreview.net/getting-started/using-the-api/installing-and-instantiating-the-python-client)) and shows a human check
otherwise. Never work around that check.

- **With a login (owner pick, Thu Dec 24 2026): `get_reviews.py` saves the PDF and the word-for-word page of every pick**, the ⭐ papers first:

```bash
keyrun OPENREVIEW_USERNAME,OPENREVIEW_PASSWORD -- python3 -I <this skill's folder>/get_reviews.py overleaf/official_review/other_papers/accept_reject.json
python3 -I <this skill's folder>/get_reviews.py <list> --dry-run     # no login: what is saved, what would be fetched; --only ID,ID for some papers
```

  - The docs name no API key, only the account's user name and password. The owner writes both into the shared env file; Claude never reads
    that file and loads the two names through `keyrun`. The same password can edit submissions, and no read-only login was found, so the script
    posts nothing but the login, and the owner may delete the two lines after the run.
  - An account with a second login step needs the authenticator app method and its setup secret in `OPENREVIEW_TOTP_SECRET`
    ([docs](https://docs.openreview.net/getting-started/using-the-api/using-multi-factor-authentication-in-unattended-scripts)).
  - One request at a time; a busy answer is waited out; a human check, a wrong id, a page without reviews or a lost word stops the run.
  - First run (SwiPO, Thu Dec 24 2026): 15 papers fetched, none refused. Two papers the owner had pasted by hand were fetched again and compared: no
    review text was missing; the API gives a rating as its number, the web page adds the label ("5: Accept: ...").
    Try one paper first: `--only ID`.
  - Only what everyone may read is saved: a reply or field open to this account alone is left out, because the files may go to a public repo.
  - Before a git push, run it once more with `--shrink` (no login): PDFs over 4 MB get smaller images, and a copy that lost a page or words is not
    used. FactorJEPA's 31 papers went from 236 MB to 52 MB.
  - A saved page is never fetched or changed again. When the list names `groups`, each stage gets its own folder (owner pick, same day).
- **Without a login:** the owner opens the links in `accept_reject.md`, the ⭐ papers first, and either saves the page and the PDF into the
  folder, or pastes the page into the chat (select all, copy).
- **Before pushing to a public repo, ask the owner:** reviews are CC BY 4.0, but each PDF has its own licence (printed by the script and written in the .md).

A page pasted into the chat is saved in the same folder as `<id>.md`: decision, meta-review, then each review with its score. Reviews on OpenReview are
CC BY 4.0 ([terms](https://openreview.net/legal/terms)): keep the link with the text.

## Step 5: turn them into a lesson list

Quote, never paraphrase from memory. No review text on disk means no row.

| # | What the meta-review said (quote, paper) | Decided the outcome? | Is it true of our draft? | Fix |
|---|---|---|---|---|

Two forms: this table for a quick answer, or a `TODOs.md` in the same folder with live dots and one picture per section, made by
[sync-official-review](../sync-official-review/SKILL.md) with a second profile (rows L1 and up, `todo.file` set to this folder's TODOs.md).
The second form is the standard (SwiPO, FactorJEPA and Hospital-Bench, Thu Dec 24 2026). Start a fresh `lesson-writer` for it:

> Paper: [path]. TODO lists: [paths]. Profile: [path]. Reviews: [other_papers folder]. Example: [another project's other_papers/TODOs.md and facts file].

Start with the points that appear in two or more rejections. Then check that the accepted papers really did better on the same point; a
weakness that accepted papers share is not why the others failed. Report the table; the owner picks what to change.

## Sources and limits

- Lists: Paper Copilot's public copy of OpenReview ([paperlists](https://github.com/papercopilot/paperlists)): titles, abstracts, scores and
  decisions, no review text. The repository states no licence, so its files stay in the local cache and are never committed.
- Accepted picks are confirmed on the venue's own site (neurips.cc, iclr.cc). A rejection rests on Paper Copilot plus the paper's absence
  from that site until someone opens its OpenReview page.
- Requirements: Python 3 (standard library only), `pdftotext` for a PDF draft, network access. `--selftest` runs 25 cases, and 17 in `get_reviews.py`
  against a pretend server. The first run downloads about
  200 MB of lists.

Related: [venue-judge-kit](../venue-judge-kit/SKILL.md) (the target venue's accepted papers and judge prompt),
[sync-official-review](../sync-official-review/SKILL.md) (our own reviews).
