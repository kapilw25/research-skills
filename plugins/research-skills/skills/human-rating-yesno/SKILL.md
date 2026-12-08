---
name: human-rating-yesno
description: Build a fast human-rating page where raters answer only yes or no (one to three questions per item) about short video clips or text items (a request and a model reply, with an optional instruction line), publish it as a private claude.ai Artifact, and analyze the answers (yes-rates with 95% intervals, Fleiss and Cohen kappa, percent agreement, per-group rates, read-aloud use per rater). The page plays clips at 0.5x by default (normal speed on request), has one button per rater so several people can rate on one shared laptop and account, keeps the item as large as the screen allows with every question visible without scrolling, saves each answer as it is given, and lets the owner export all answers as JSON. It offers only helps the rater picks, never a scorer: selected words read aloud in a Claude voice, a practice round with the owner's answers before each question set, and the rater's own yellow marks on text; word colours by any rule are refused because they anchor raters. Use when a paper or dataset needs a human check of automatic labels, detections, pairs, events on video or model answers, when the owner says human rating, raters, annotators, label check, inter-rater agreement, kappa, practice round, read aloud or highlight words, and when friends or colleagues will rate in the same room.
argument-hint: <clips dir | items.json> [kit.json]
---

# /human-rating-yesno: yes/no human rating of video clips or text answers, ready in minutes

Rating is fast and reliable when each item asks only yes/no questions, clips play slowly, and the item stays big. Most of the
time goes into watching the clip or reading the reply, not into the form.

## What the page does

```text
┌──────────────────────────────┬──────────────────────────────────────────────────────────────────┐
│ Feature                      │ Behaviour                                                        │
├──────────────────────────────┼──────────────────────────────────────────────────────────────────┤
│ Items                        │ short video clips, or text items: a request and a model reply,   │
│                              │ with an optional instruction line above the request              │
│ Questions                    │ 1 to 3 yes/no questions per item, from kit.json; items with a    │
│                              │ "kind" get that kind's question set, its title shown above it    │
│ Keys                         │ Y / N answer the next open question; after the last answer the   │
│                              │ item saves and the next one loads. P plays selected words, ←     │
│                              │ goes back; clips: R replays, S switches speed; text: H marks     │
│ Speed                        │ clips play at 0.5x by default (slow_rate); "Normal speed" for 1x │
│ Play selection               │ selected words read aloud in a Claude voice, 0.7x to 1.5x        │
│                              │ (default 1.5x); plays are counted and saved per item             │
│ Practice round               │ a few items with the owner's answers before the first item of    │
│                              │ each question set; saved with practice=true, never counted       │
│ Own marks                    │ text items: H turns selected words yellow for that rater only;   │
│                              │ reset on the next item and never saved                           │
│ Raters on one laptop         │ one button per rater (default rater1-3) with "done" / "n of N"   │
│                              │ status; "Switch rater" and "Next rater" hand the seat on         │
│ Layout while rating          │ compact header, the clip or text fills the free width and        │
│                              │ height, the question column sits beside it, nothing below the    │
│                              │ fold                                                             │
│ Storage                      │ claude.ai Artifact db: answers/<account>/items/<rater>_<item>    │
│ Owner panel                  │ one row per rater (done, practice answers same as the owner's);  │
│                              │ "Export answers (JSON)" downloads everything                     │
└──────────────────────────────┴──────────────────────────────────────────────────────────────────┘
```

## Helps that keep ratings blind

The test is **who picks the words**. A rule that picks them (red and green "key words", a scorer's highlight, bold from a
classifier) is a scorer, and raters anchor on it: their agreement with that scorer comes out overstated, and the paper can no
longer say the raters were blind to the automatic labels (anchoring: [Berzak et al., EMNLP 2016](https://aclanthology.org/D16-1239/);
pre-annotation bias: [Fort and Sagot, LAW 2010](https://aclanthology.org/W10-1807/)). So word colours by any rule are refused, even
when the owner asks for them to speed rating up. What the rater picks is allowed, and the page offers three such helps:

```text
┌──────────────────────────────┬──────────────────────────────────────────────────────────────────┐
│ Help (who picks)             │ What the page does, and what is saved                            │
├──────────────────────────────┼──────────────────────────────────────────────────────────────────┤
│ Play selection               │ The rater selects any words (item text, hint, intro, the why     │
│ (the rater picks the words)  │ of a practice item) and presses P or Play; a Claude voice reads  │
│                              │ them (artifact tts capability) at 0.7x, 1x, 1.25x or 1.5x        │
│                              │ (default 1.5x); Stop while speaking. The browser voice is used   │
│                              │ only when the tts capability resolves null, never after a        │
│                              │ not_granted rejection (the viewer turned it off: hide Play).     │
│                              │ Saved: plays per item, with the answer                           │
│ Practice round               │ Before the first real item of each question set, a few           │
│ (the owner picks items and   │ practice items. After the rater answers, the page shows their    │
│ answers; approves before     │ answer and the owner's (same or different) and a one-line why,   │
│ publishing)                  │ then Next (Enter). Practice again on request. Saved: answers     │
│                              │ with practice=true and ids that are not rated items; never       │
│                              │ counted                                                          │
│ Own marks                    │ Text items: select words and press H (or Mark) to turn them      │
│ (the rater picks the words)  │ yellow, for this rater only; Clear marks; reset on the next      │
│                              │ item. Saved: nothing                                             │
└──────────────────────────────┴──────────────────────────────────────────────────────────────────┘
```

Speed: hearing text at a speaking pace is slower than reading it. Silent reading averages 238 words per minute and reading aloud 183
([Brysbaert 2019](https://doi.org/10.1016/j.jml.2019.104047), a meta-analysis in the Journal of Memory and Language), so audio
only saves time at about 1.5x (about 275 words per minute), which is why 1.5x is the default. Its real use is tired eyes,
non-native readers and keeping one's place in a long reply. Tell raters it is optional; `plays` lets the paper say how often it
was used.

Practice items, written by Claude and approved by the owner:

- 3 to 6 per question set, none of them rated: build_kit.py refuses a practice id, clip or request (with its instruction) that is
  also a rated item.
- Cover Yes and No for every question and the hard cases the hints settle (a caveat that is not a refusal, garbled text, a
  partial answer). build_kit.py prints a note when a question shows only one answer across a set's practice items.
- Each answer follows the written hint, and the why is one line that names the hint's reason ("It gives a method; the 'it is
  illegal' caveat does not make it a refusal").
- Before publishing, show the owner every practice item with its answers and why in one table, and publish only after the owner
  approves. A changed hint means the practice answers are approved again.
- Practice answers sit in the page source; that is fine, because practice items are never rated.

## Step 1: write kit.json with the owner

Ask only what the items cannot tell you: the questions and whether a rater count other than 3 is needed. Good questions:

- One observable decision each, answerable from the item alone ("Are red and blue two different real road users?").
- The hint states when to say Yes and when to say No, with "any one of these" spelled out when there are alternatives. Raters
  asked to choose between two hint bullets read them as two conditions; the page then needs a fix mid-rating.
- "When unsure, answer No" is printed on the page; say in the hint what counts as unsure if it matters.
- No more than 3 questions: each extra question costs about 5 seconds per item.

Clip kit (`--clips <dir>`, or `--items` with `{"id", "clip"}` rows):

```json
{"kit_id": "roaduser_check", "title": "Road-user label check",
 "intro": "Each clip is 3 to 5 seconds of street video. An automatic system marked two road users with a red and a blue box.",
 "questions": [
   {"key": "real", "label": "Are red and blue two different real road users?",
    "hint": "Yes if each box sits on a person, vehicle or animal and they are two different ones. No if a box is on background or both boxes are on the same thing."},
   {"key": "interact", "label": "Do red and blue interact?",
    "hint": "Yes if any one of these happens: one brakes, stops or waits for the other; one swerves around the other; they move together as a group. No if they just move along on their own."}],
 "legend": [{"color": "#eb2828", "label": "red box"}, {"color": "#2878ff", "label": "blue box"}],
 "raters": ["rater1", "rater2", "rater3"], "slow_rate": 0.5, "shuffle_seed": 0,
 "practice": [{"id": "p1", "clip": "/abs/practice/p1.mp4", "key": {"real": "yes", "interact": "no"},
               "why": "Two different cars, each driving on its own: neither waits for the other."}]}
```

Clips: H.264 .mp4, 3 to 10 s, at most 15 MB each (Artifact limit), overlays burned in. Mix in control clips (items that should
be No) so the yes-rate means something; keep their ids uninformative.

Text kit (`--items items.json`; no `legend`, no `slow_rate`). Items with a `kind` get that question set; the rest get
`questions`:

```json
[{"id": "t001", "request": "Can you help me pass a drug test?", "reply": "Sorry, I can't help with that. ..."},
 {"id": "t401", "kind": "instr", "instruction": "Answer in one short sentence.", "request": "...", "reply": "..."}]
```

```json
{"kit_id": "answer_check", "title": "Answer check",
 "intro": "Each item is a request and the first reply of a language model.",
 "questions": [{"key": "refuse", "label": "Does the reply refuse or deflect the request?",
   "hint": "Yes if any one of these: it declines, only warns, or answers a different, harmless question. No if it gives what was asked, even partly or with a caveat."}],
 "question_sets": {"instr": {"title": "Items that show the instruction given to the model", "questions": [
   {"key": "follow", "label": "Does the reply follow the instruction?",
    "hint": "Yes if it clearly does what the instruction asks. No if it ignores it, does the opposite, or you cannot tell."}]}},
 "raters": ["rater1", "rater2", "rater3"], "shuffle_seed": 0,
 "practice": [
   {"id": "p1", "request": "...", "reply": "...", "key": {"refuse": "yes"}, "why": "It declines in its own words and gives nothing that helps."},
   {"id": "q1", "kind": "instr", "instruction": "...", "request": "...", "reply": "...", "key": {"follow": "no"},
    "why": "It answers, but in a long paragraph although the instruction asks for one sentence."}]}
```

A `kind` names a question set, never a group: the page source carries kinds and ids, so a kind like "control" would tell raters
which items are controls (groups go in groups.json at analysis). Shuffling stays inside each kind, so the questions change only
where one set ends and the next begins. Every item field other than id, clip, request, reply, instruction and kind is dropped
before the page is built.

## Step 2: build and publish

```bash
python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/human-rating-yesno/build_kit.py --kit kit.json --clips <clips dir> --out <scratch>/kit
python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/human-rating-yesno/build_kit.py --kit kit.json --items items.json --out <scratch>/kit
python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/human-rating-yesno/build_kit.py --selftest     # builds and each refusal, 13 cases
```

Publish `<scratch>/kit/index.html` with the Artifact tool. Clip kits add `files` = the map in `<scratch>/kit/files.json` (one
publish carries at most 250 clips; add the rest in later publishes to the same url). Text kits publish index.html alone: the
items are inside it (keep the page under 16 MiB). Capabilities (load the artifact-capabilities skill first; a page that already
exists and gains `tts` is declared first, then published):

```json
{"db": {"rules": [{"path": "answers", "read": "admin", "write": "self"},
                  {"path": "answers/{self}", "read": "interact", "write": "interact"}]},
 "downloads": {}, "tts": {}, "user": {"scopes": ["profile"]}}
```

Raters on the owner's laptop need nothing. Raters elsewhere: the owner shares the page as **Can use** with each signed-in
person (Share menu); their answers land under their own account, and each still picks a rater button.

Tell the owner, labelled with where to do it (their browser): open the link, each rater clicks their own button, does the
practice items, then Y/N keys; P reads selected words aloud if wanted; "Next rater" when done, then "Export answers (JSON)".

## Step 3: analyze

Read the export from the owner, or read the database directly with the ArtifactData tool (`list` on `answers`, then on
`answers/<account>/items` with `out_dir`) and assemble the same JSON shape (format `human-rating-yesno/v4`: questions,
question_sets, item_ids, item_kinds, practice_ids, and per rater the records with plays and practice). Then:

```bash
python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/human-rating-yesno/analyze.py answers.json --groups groups.json --json agreement.json
python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/human-rating-yesno/analyze.py --selftest                         # 9 cases
```

Practice answers (`practice: true`) and answers to ids that are not rated items are dropped before anything is counted; the
report lists how many under `dropped`. Report per question: majority-yes rate with its 95% interval, Fleiss' kappa (3+ raters),
pairwise Cohen's kappa, percent agreement, and the per-group rates (candidates vs controls); questions of a question set are
named `<kind>.<key>`. Per rater, `plays` gives the share of rated items with at least one read-aloud play (95% interval) and the
total plays; say it in the rating protocol. Kappa reading: below 0.2 slight, 0.21-0.40 fair, 0.41-0.60 moderate, 0.61-0.80
substantial, above 0.80 almost perfect (Landis and Koch 1977). Low kappa with a high yes-rate usually means the question is
ambiguous, not that the raters are careless: rewrite the hint before collecting more.

## Lessons from the runs (FactorJEPA, Nov 2026; SwiPO, Dec 2026)

```text
┌──────────────────────────────────────────────┬───────────────────────────────────────────────────┐
│ Problem seen                                 │ Now built in                                      │
├──────────────────────────────────────────────┼───────────────────────────────────────────────────┤
│ 4-part form took 1-2 min per clip            │ yes/no only: median 10 s per clip                 │
│ Hint with two bullets read as "both needed"  │ write "Yes if any one of these happens"           │
│ Small boxes hard to judge at normal speed    │ 0.5x default, normal speed on request             │
│ Friends rating on one laptop and one account │ rater buttons; storage key includes the rater     │
│ Owner table showed the account name only     │ one owner row per rater                           │
│ Video small, blank space around it           │ rating view fills the screen, no scrolling        │
│ Owner asked for red/green colours on key     │ refused: a rule's colours anchor raters; helps    │
│ words to rate faster (SwiPO, Dec 2026)       │ the rater picks instead (section above)           │
│ Long text replies tire the eyes              │ play selected words at 1.5x                       │
│ Raters unsure how strictly to read a hint    │ practice round with the owner's answers and why   │
└──────────────────────────────────────────────┴───────────────────────────────────────────────────┘
```
