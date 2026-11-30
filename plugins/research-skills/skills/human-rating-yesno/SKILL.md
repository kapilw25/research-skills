---
name: human-rating-yesno
description: Build a fast human-rating page for short video clips where raters answer only yes or no (one to three questions per clip), publish it as a private claude.ai Artifact, and analyze the answers (yes-rates with 95% intervals, Fleiss and Cohen kappa, percent agreement, per-group rates). The page plays clips at 0.5x by default (normal speed on request), has one button per rater so several people can rate on one shared laptop and account, keeps the video as large as the screen allows with every question visible without scrolling, saves each answer as it is given, and lets the owner export all answers as JSON. Use when a paper or dataset needs a human check of automatic labels, detections, pairs or events on video, when the owner says human rating, raters, annotators, label check, inter-rater agreement or kappa, and when friends or colleagues will rate in the same room.
argument-hint: <clips dir | items.json> [kit.json]
---

# /human-rating-yesno: yes/no human rating of video clips, ready in minutes

Rating is fast and reliable when each clip asks only yes/no questions, plays slowly, and keeps the video big. Most of the time
goes into watching the clip, not into the form.

## What the page does

```text
┌──────────────────────────────┬──────────────────────────────────────────────────────────────────┐
│ Feature                      │ Behaviour                                                        │
├──────────────────────────────┼──────────────────────────────────────────────────────────────────┤
│ Questions                    │ 1 to 3 yes/no questions per clip, from kit.json                  │
│ Keys                         │ Y / N answer the next open question; after the last answer the   │
│                              │ clip saves and the next one loads. R replays, ← goes back.       │
│ Speed                        │ 0.5x by default (slow_rate); a "Normal speed" button toggles 1x  │
│ Raters on one laptop         │ one button per rater (default rater1-3) with "done" / "n of N"   │
│                              │ status; "Switch rater" and "Next rater" hand the seat on         │
│ Layout while rating          │ compact header, video fills the free width and height, the       │
│                              │ question column sits beside it, nothing below the fold           │
│ Storage                      │ claude.ai Artifact db: answers/<account>/items/<rater>_<item>    │
│ Owner panel                  │ one row per rater, "Export answers (JSON)" downloads everything  │
└──────────────────────────────┴──────────────────────────────────────────────────────────────────┘
```

## Step 1: write kit.json with the owner

Ask only what the clips cannot tell you: the questions and whether a rater count other than 3 is needed. Good questions:

- One observable decision each, answerable from the clip alone ("Are red and blue two different real road users?").
- The hint states when to say Yes and when to say No, with "any one of these" spelled out when there are alternatives. Raters
  asked to choose between two hint bullets read them as two conditions; the page then needs a fix mid-rating.
- "When unsure, answer No" is printed on the page; say in the hint what counts as unsure if it matters.
- No more than 3 questions: each extra question costs about 5 seconds per clip.

```json
{"kit_id": "roaduser_check", "title": "Road-user label check",
 "intro": "Each clip is 3 to 5 seconds of street video. An automatic system marked two road users with a red and a blue box.",
 "questions": [
   {"key": "real", "label": "Are red and blue two different real road users?",
    "hint": "Yes if each box sits on a person, vehicle or animal and they are two different ones. No if a box is on background or both boxes are on the same thing."},
   {"key": "interact", "label": "Do red and blue interact?",
    "hint": "Yes if any one of these happens: one brakes, stops or waits for the other; one swerves around the other; they move together as a group. No if they just move along on their own."}],
 "legend": [{"color": "#eb2828", "label": "red box"}, {"color": "#2878ff", "label": "blue box"}],
 "raters": ["rater1", "rater2", "rater3"], "slow_rate": 0.5, "shuffle_seed": 0}
```

Clips: H.264 .mp4, 3 to 10 s, at most 15 MB each (Artifact limit), overlays burned in. Mix in control clips (items that should
be No) so the yes-rate means something; keep their ids uninformative.

## Step 2: build and publish

```bash
python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/human-rating-yesno/build_kit.py --kit kit.json --clips <clips dir> --out <scratch>/kit
```

Publish `<scratch>/kit/index.html` with the Artifact tool, `files` = the map in `<scratch>/kit/files.json`, and these
capabilities (load the artifact-capabilities skill first; one publish carries at most 250 clips, add the rest in later publishes
to the same url):

```json
{"db": {"rules": [{"path": "answers", "read": "admin", "write": "self"},
                  {"path": "answers/{self}", "read": "interact", "write": "interact"}]},
 "downloads": {}, "user": {"scopes": ["profile"]}}
```

Raters on the owner's laptop need nothing. Raters elsewhere: the owner shares the page as **Can use** with each signed-in
person (Share menu); their answers land under their own account, and each still picks a rater button.

Tell the owner, labelled with where to do it (their browser): open the link, each rater clicks their own button, Y/N keys,
"Next rater" when done, then "Export answers (JSON)".

## Step 3: analyze

Read the export from the owner, or read the database directly with the ArtifactData tool (`list` on `answers`, then on
`answers/<account>/items` with `out_dir`) and assemble the same JSON shape. Then:

```bash
python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/human-rating-yesno/analyze.py answers.json --groups groups.json --json agreement.json
```

Report per question: majority-yes rate with its 95% interval, Fleiss' kappa (3+ raters), pairwise Cohen's kappa, percent
agreement, and the per-group rates (candidates vs controls). Kappa reading: below 0.2 slight, 0.21-0.40 fair, 0.41-0.60
moderate, 0.61-0.80 substantial, above 0.80 almost perfect (Landis and Koch 1977). Low kappa with a high yes-rate usually
means the question is ambiguous, not that the raters are careless: rewrite the hint before collecting more.

## Lessons from the first run (FactorJEPA, Nov 2026)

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
└──────────────────────────────────────────────┴───────────────────────────────────────────────────┘
```
