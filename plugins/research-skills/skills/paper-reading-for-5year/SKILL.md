---
name: paper-reading-for-5year
description: Make one episode of the series "Research paper funny readings for 5 year olds", a private claude.ai page the owner reads aloud while recording a video. It keeps every page of the paper as a picture, puts yellow marks on key words and numbers and red boxes on tables, figures and key paragraphs, and sets a funny cartoon beside each box; "Start reading" opens one zoomed box and its cartoon at a time, moved with the arrow keys. For our own papers (SwiPO, FactorJEPA, Hospital-Bench, RL environments) and other teams' papers from each project's accept_reject list, taking turns, one reading at a time over all Claude Code sessions. A script refuses a cartoon number the paper does not hold, words that leave a picture, a second open episode, and another team's paper without credit and an open license. Use on /paper-reading-for-5year, and when the owner asks for a funny paper reading, a paper for 5 year olds, paper cartoons, an annotated paper page to record, or the next episode.
argument-hint: [next | paper.pdf | episode folder]
---

# /paper-reading-for-5year: one paper, read as a funny picture book

Owner, Wed Dec 30 2026: "create claude.ai artefact, covering screenshots of each page of ACL draft / add red colored boxes or yellow
colored highlighting around important numbers, text etc / IMPORTANT: create FUNNY visualizations for each table, figure, etc and put
those visualizations aside those original screenshots / goal is to create series 'Research paper FUNNY readings for 5 year OLDs', 1 paper
at a time". Then: "Every page must be kept". Then: "aiming for both OURs [SwiPO, factorJEPA, Hospital-Bench, RLenvs] and competitors,
from all claude code sessions, 1 reading session at a time".

🧒 ELI5: a dog plays the AI. We point at a scary table, then show what the dog did.

Worked example, episode 1 (SwiPO): the [page](https://claude.ai/artifact/V8bU87HR4Hrf3K7C4EjtbA) (private to the owner), its files in
the SwiPO repo under `overleaf/paper_readings/01_swipo/`. Read its `scenes.js` before drawing: 23 scenes to learn from.

## Which paper, and whose turn

```bash
S=<this skill's folder>/reading.py
python3 -I $S next                 # the open episode, whose turn it is, and every candidate of every project
```

| 🔑 Rule | ✅ How it is held |
|---|---|
| One reading at a time, over all projects and sessions | `new` refuses while any `overleaf/paper_readings/*/episode.json` in the workspace says `"status": "open"` |
| Ours and theirs take turns | `next` names the side with fewer episodes; the owner's own pick always wins |
| Ours: SwiPO, FactorJEPA, Hospital-Bench, RL environments (when its repo exists) | `our_papers` in each project's profile |
| Theirs: accepted and rejected papers near ours | each project's `overleaf/official_review/other_papers/accept_reject.json`, read by `next` |

The session of the project that owns the paper builds the episode. For another team's paper, that is the project whose list holds it. If an episode is open in another
project, say so and stop: only the owner closes or skips it.

Project profile, `.claude/skill-profiles/paper-reading-for-5year.md`, one ```json block:

```json
{"project": "SwiPO", "our_papers": [{"name": "ACL 2027 draft", "pdf": "overleaf/v7_ACL_2027/draft/0_main.pdf", "post_after": "2027-01-05"}]}
```

`post_after` is the day the paper is submitted. A page may be built earlier, but is recorded from the submitted PDF.

## Step 1: start the episode

```bash
python3 -I $S new <project>/overleaf/paper_readings/NN_<paper> --pdf <paper.pdf> --project <name> --side ours|theirs
```

It writes `episode.json` (one entry per page) and a small `scenes.js` to fill. For another team's paper, use the PDF from arXiv or one the
owner saved. OpenReview shows scripts a human check: never work around it. Read the license on the paper's own page, never guess it.

## Step 2: read the paper, then mark it

Read every page as text and as a picture (`pdftoppm -r 110 -png`; box positions are pixels of exactly that picture). In `episode.json`:

| 🔑 Key | 🧾 Holds |
|---|---|
| `title`, `intro` | the story in one line, and two or three child-size sentences ending in a question |
| `pages[].name` | the page's part in the story ("The check-ups") |
| `pages[].yellow` | exact words of that page: the finding, its number, the punch line. 3 to 8 a page. For a word that comes twice, add its neighbour |
| `pages[].red` | `{"A": [x0, y0, x1, y1]}`: every table and figure, plus the key paragraph, formula and conclusion. 1 to 4 a page |
| `real` | what is real and what is made up |
| `credit` | their paper only: title, authors, url, license |
| `pdf` | the paper, relative to the episode folder, so the page can be rebuilt |

Every page stays, references too: a funny real title there makes a good last joke.

## Step 3: draw the scenes

`scenes.js` holds `HERO` (the cast, each with a short label) and `T`, one scene per red box: `'3B':['title','what to say', svg(...)]`.

- **One cast, one metaphor for the whole paper.** Decide first what each thing is and keep it: dog = the model, note = the instruction,
  parrot = a scorer that only counts words, owl = a judge that reads, raccoon = who asks. Another paper may need other animals: draw
  them in its own `scenes.js` with the same thick outline and flat colours.
- **The joke is the finding.** A 5 year old who hears only the title and sees the picture must come away with what the box says. If the
  joke would still work with the opposite result, it is the wrong joke.
- **Real numbers only,** at most four in a drawing. Bars are drawn to scale from the paper's values. A made-up example says "joke".
- **Say what the paper says, no more:** keep "almost", "clearly", "one of five". Never give an animal a fact its real part did not have
  (people who rated blind did not see the note).
- **Title** up to 9 words. **What to say:** two short spoken sentences, no jargon, no em dash.
- **Kind.** Laugh at the idea, never at people. On another team's paper: no word about reviews, scores or a rejection, and nobody is
  called a competitor on the page.

Drawing kit ([cast.js](cast.js)); each returns an SVG string, a scene is 600 wide and 310 to 420 high:

| 🎨 Helper | 🖼️ Draws |
|---|---|
| `svg(h, colour, parts, label)`, `floor(y, h, colour)` | the picture with its screen-reader label, and the ground |
| `dog(x, y, size, mood)`, `face(mood)` | moods: ok, no, wow, side, sleepy, dizzy |
| `parrot`, `owl`, `coon` `(x, y, size)`, `man(x, y, size, colour)` | the others; x, y is where the feet stand |
| `note(x, y, w, [lines], colour, tilt, size)`, `say(x, y, w, [lines], tailX)` | a pinned note, a speech bubble |
| `bar(x, base, height, colour, label, number, w)`, `pill(x, y, text, colour, w)` | one bar with its number, a round badge |
| `house`, `bulb`, `g(x, y, size, parts)`, `t(x, y, text, size, anchor, colour)` | small things, a group, words |

## Step 4: check and look

```bash
python3 -I $S check <episode folder> --out <scratch>/site      # builds, then refuses what is listed below
python3 -I $S shots --out <scratch>/site                       # every scene as a picture, 12 to a sheet
```

| 🛑 Refused | 💡 Why |
|---|---|
| a yellow phrase that is not on its page, a box without a scene or a scene without a box | the paper changed or a typo |
| a cartoon number (decimals, percents, whole numbers from 20) that the paper does not give, also after rounding | a joke must not invent a result |
| words that leave their drawing, a page that draws no cartoon | it would show in the video |
| their paper without credit or with a license other than CC BY, CC BY-SA or CC0 | the page shows their pages |
| review words or unkind words on their page | we laugh with them |
| `--final` with TODO, TBD or ?? in the PDF | unfinished pages must not be filmed |

The number check only proves that a number is somewhere in the paper: read each scene against its box yourself. Then open every sheet: overlapping words, a cut table, a covered label. Then
give the scene pictures to a fresh human-reader agent and ask what each scene says; an answer that does not match the box is redrawn.

## Step 5: the page, private

Publish `<scratch>/site` as a claude.ai artifact (`index.html` and `pages/*.png`, title from `tab`), private to the owner. Put its link
in `artifact` in `episode.json` and republish to the same link later. Commit and push the episode folder in the project's own repo, by
name; the page pictures are rebuilt, not committed.

Tell the owner, short: the link; "Start reading", then the right arrow key; the 6 scenes that make the best short video; anything that
says WAIT TO RECORD.

## Step 6: record and close (owner)

The owner records and posts. This skill never posts, shares a page or opens a composer. Our own paper waits for `post_after`: rebuild with
`check --final` from the submitted PDF first. After the owner says it is posted or skipped:

```bash
python3 -I $S close <episode folder> --as posted|skipped       # the next episode may start
```

Requirements: poppler-utils, Pillow, and Chrome or Chromium. `python3 -I reading.py --selftest` runs 14 cases.

Related: [social-media-post](../social-media-post/SKILL.md) (the daily X film with no page or chart; a different format),
[accept-reject-papers](../accept-reject-papers/SKILL.md) (fills the list of other teams' papers),
[explain-eli5](../explain-eli5/SKILL.md) (plain words).
