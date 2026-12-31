---
name: social-media-post
description: One X video a day - ONE unbroken shot of ONE project's own moving output (a robot film, a generated clip, a rollout), 15 to 59 seconds, a short hook over its first seconds and one command a viewer can run (git clone or pip install) over its last. Never a camera zooming over a chart or a still picture. A gate measures every video beside the 6 most-liked research-result videos on X and refuses a cut or a film that moves less by itself than the least moving single-shot one. Projects take turns by a rotation in the posting project's profile; at about 12:30 PM the session of the day's project picks its film and writes the facts, the posting session builds and checks the video, buzzes the owner's phone with it and a "Post it" button, and only after that tap does Claude in Chrome post it on x.com, main post without links, links in the first reply. Use on /social-media-post, when the owner asks for a daily post, an X video, a single shot, a comparison with viral videos, a call to action, or to ping the project sessions for their day's film.
---

# /social-media-post: one shot, one project, one a day

Owner, Mon Dec 21 2026: "can you move /social-media-post to /research-skills:social-media-post / also can we automate posting daily on
x.com around 1 pm / creating 59 second [highly single image animation] but of just 1 image [do NOT add lot of projects] / also end [CTA]
each video with a single command 'github clone' or python package - how and why to execute the package within 5 seconds / you can ping
daily update to claude code session of [SwiPO, Hospital-Bench, factorJEPA, upcoming new (RL envs) projects] / HARD CONSTRAINT: send
NOTIFICATION on my phone and I must manually APPROVE the video before posting / also do NOT post any URLs in main post, but add them in
the comment of the same video". Button picks the same afternoon: Chrome posts it; phone buzz + button approval; rotate 3 projects; the
project's own session picks its image.

Owner, Wed Dec 23 2026, on the third video (a camera zooming over a bar chart): "this video is the most useless BS i ever saw"; then: "can
you download these videos / and update /social-media-post SKILL / to compare each day's generated video with these 6 ones / goal: OUR
video should be just animation of just single shot / currently it seems to be just zooming in and out across various numbers". This
replaces the 59-second image format of Dec 21; the approval, the links in the reply, the one command and one project a day stay.

🧒 ELI5: every day one project shows the thing it made, moving, in one go. No flying over a chart. A big sentence says what it is, and at
the end one line says what to type to try it. The owner looks at it on the phone and taps yes before anyone sees it.

**Project facts** live in the posting project's `.claude/skill-profiles/social-media-post.md`, one ```json block (unknown keys refused):

| 🔑 Key | 🧾 Holds |
|---|---|
| `rotation` | one entry per project: `project`, `session` (its Claude Code session name), `repo_dir`, `facts_dir`, `links` (code, leaderboard, arXiv) |
| `start_date` | the day the first rotation entry posts; then one entry per day, round and round |
| `refs_dir` | optional local folder: compare.png is written there, and full-size copies of the 6 videos in it are used first |
| `post_time` | about when the post goes out, California time (default 13:00) |
| `post_route` | `chrome` (Claude in Chrome on the owner's computer) or `manual` (the owner copies) |
| `posts_log` | the posting project's log of every post (`film`: sha256, start and end; video, post link) |
| `banned_words`, `no_dollar`, `notes` | words no post may use, no dollar figures, project rules the session keeps |

## Research direction and novelty

Owner, Mon Dec 28 2026: "in next videos , for all projects [ factorJEPA, Swipo, hospital-Bench, RLenv (upcoming)] can you assure the
research direction and then highlignting out NOVELTY in the video as CONTRIBUTION ?" This is the prompt every project's session follows
before it picks a film. It names no project, so a new project needs no edit here.

```text
Before you pick a film, answer these five and write them into facts.json under "novelty":

1. step: which ONE step of the research direction does today's result belong to?
   diagnostic evaluation -> mathematical characterization -> validated dataset & benchmark -> controlled training interventions
2. contribution: in one plain sentence of at most 25 words, what does this project show or make that was not known or done before?
3. closest: which earlier work is nearest, and what is different here?
4. shown: what does the viewer SEE in the moving picture that proves it (before and after, ours beside the usual way)?
5. on_screen: the exact words in the hook or the label that tell the viewer what is new.

Then name the source: a file in the project's own repo that holds the evidence. No file, no claim.
A video that shows only a known problem fails: pick a film that shows what is new.
Never say "first" or "nobody has" unless the source file holds the search that supports it.
```

## The video (make_single_shot.py, no Claude, under a minute on a CPU)

| 🎬 Part | ⏱️ Time | 🧩 What it shows |
|---|---|---|
| 🎥 The shot | all of it | the project's own output, full frame, moving from the first frame to the last: no zoom, no cut, no card |
| 🔴 Hook | 0-4.5 s | at most 70 characters on a band at the top, naming what the eye sees; the shot runs under it |
| 🏷️ Label | all along | two lines at the bottom: what is being done; then who does it, simulator or real, the speed, "pauses removed" |
| ⚫ Command | last 6 s | why to run it, then the one command, on a band at the top; the shot keeps running under it |

1280x720, 30 fps, 15 to 59 s, no sound, under 9.5 MB (Claude in Chrome uploads at most 10 MB). No numbers fly by: a number belongs in the
post text. Which film to take, best first: the output that no chart can show (a robot finishing a chore, a generated clip, a rollout, an
agent's screen), from the ORIGINAL recording, not a re-cut copy (the first try used a 12 fps copy with 228 moving frames; the original had
909). A film that waits while a model thinks gets `drop_still`: repeated frames go, every frame shown is real, and the label says so.

## Compared with the 6 references every day (compare_refs.py, run by check_video.py)

| 🎬 Reference | ❤️ Likes | ⏱️ Seconds | ✂️ Cuts | 🌀 Moves by itself |
|---|---|---|---|---|
| 🖼️ VASA-1, one photo talks and sings | 13,689 | 22.8 | 0 | 96% |
| 🤖 Mobile ALOHA, a robot does chores | 6,773 | 157.6 | 43 | 89% |
| 🎤 EMO, one photo sings | 6,103 | 109.8 | 0 | 99% |
| 🧬 AlphaFold 3, molecules fold | 6,058 | 19.2 | 0 | 76% |
| ✋ Eureka, a simulated hand spins a pen | 5,694 | 24.0 | 0 | 93% |
| 🐱 One-minute cartoon | 5,278 | 63.1 | 11 | 71% |
| 🔴 Ours, Dec 21, 22 and 23 (zooms) | 1 | 59.0 | 2 | 13%, 18%, 13% |

"Moves by itself" is the share of the film in which something changes that no zoom or pan of the earlier picture explains. The rule: 0
cuts, and at least the lowest single-shot reference (76%). `reference_videos.json` holds the links and numbers, and
[reference videos](reference_videos/README.md) holds small copies with credit to each poster (owner pick, Wed Dec 23 2026: in this public
repo). They are other people's work: never in a post of ours, and a copy goes at once when its owner asks. `compare_refs.py --fetch
--refs <folder>` downloads the full-size ones.

## facts.json (written by the project's own session)

`<repo_dir>/<facts_dir>/<YYYY-MM-DD>/facts.json`:

```json
{"project": "HospitalBench", "date": "2026-12-24",
 "film": {"src": "src_sol_t1_s1.mp4", "source": "the original film of one run, head camera", "crop": [0, 40, 640, 360], "drop_still": true,
          "speed": 3, "start": 5.05, "end": 30.3, "label": "Task: forceps to the mat, ...\nGPT-6.1 Sol picks every move · simulator · 6x speed, pauses removed"},
 "hook": "An AI model lays out surgical tools, picking every move",
 "cta": {"command": "pip install ... && hospitalbench replay sol T1 1", "why": "Replay this exact run, move by move, on your laptop"},
 "post": "finding first, at most 280 characters, no link, no @handle, ends with a question?",
 "reply": "the links and the end command (and a lab tag if the project allows one)",
 "numbers": {"6.1": "model name GPT-6.1 Sol"},
 "novelty": {"step": "diagnostic evaluation", "contribution": "what this project shows that was not known or done before",
             "closest": "the nearest earlier work, and what differs", "shown": "what the viewer sees that proves it",
             "on_screen": "picking every move", "source": "path/in/the/project/repo/results.json"},
 "update": {"what": "what is new since the project's last posted video", "evidence": "a commit or file", "time": "2026-12-23T19:40:00-08:00"}}
```

`crop` is x, y, width, height in the film's own pixels (16:9, at least 640 wide). `start` and `end` count seconds after the still frames
are out and the speed is applied; the builder refuses a stretch with a jump in it and says where the jump is. The video shows something
new since the project's last posted video; there is no age limit (owner Thu Dec 31 2026, in place of the 24 hours of Dec 21). `update` names
what is new, its evidence and its time, and says so when the film itself is older. Every number in the hook, label, why line and post needs an entry in `numbers` with its source.

## The daily run

1. **About 12:30 PM, ask.** The posting session asks each Claude Code session in the rotation (and itself): "Any new update since your last
   posted video?", naming that video's date from the posts log, or "none posted yet". The day's project (`common.project_for`) makes the
   video when it has an update; else the next project in the rotation that has one does; with no update anywhere, no video that day. That
   session then gets one message: "Today is your X video day: read <this SKILL.md>, answer the prompt in 'Research direction and novelty', pick ONE film that shows
   that contribution, of your project's own output, one unbroken shot, of
   something new since your last posted video, never posted before, write facts.json into <facts dir>/<date>/, run make_single_shot.py and compare_refs.py on it
   until both pass, and reply with the folder. No chart, no still picture." When the day's project is the posting project itself, it picks
   the film itself.
2. **Build and check.** `python3 -I make_single_shot.py <facts.json>` then `python3 -I check_video.py <folder> --root <posting
   project>`; a REFUSED list is fixed in the facts or with another film, never by loosening a check. Open `sheet.png` (12 frames) and
   `compare.png` (ours above the 6) and look: words over the action, cut text or a dull stretch is a rebuild. Then a fresh no-context
   reader (the human-reader agent, given only frames of the video) must pass it before the owner sees it, and must say in its own words
   what is new; an answer that does not match `novelty.contribution` is a rebuild. The first single shot passed
   every script check and still failed 3 of 9 reader rows: its hook said "finishes a count" while the eye saw tools laid on a mat, and
   after the hook left, no words said what the task was.
3. **Buzz the owner.** PushNotification ("Today's X video (<project>) is ready: tap Post it or Skip"), SendUserFile of the video and the
   post and reply text with the step and the contribution on one line, then AskUserQuestion: "Post video <sha8> to X now?" with "Post it", "Skip today" and "Change it". No answer means
   no post that day.
4. **Post (after "Post it" only).** With `post_route` chrome: Claude in Chrome opens x.com, attaches the video, pastes the main post
   exactly as approved, posts, opens the new post and replies with the reply text. Screenshot both, then add the post to the log
   (date, project, sha256 of the video, the film's sha256, start and end from latest_video.json, post link). With `post_route` manual: send the owner the two texts to copy.
5. **Tell the projects.** One line to the day's project session: what was posted and its link.

## Gates (code, not advice)

| ⚙️ Script | 🛑 Refuses |
|---|---|
| [shot builder](make_single_shot.py) | facts that break a text rule, a still picture as source, a jump inside the shot, a crop enlarged over 2 times, words that do not fit |
| [daily check](check_video.py) | any cut, moving by itself less than the lowest single-shot reference, nothing moving in the first second, a still stretch over 2.5 s, wrong length, size or format, sound, any text rule, a stretch of film posted before; selftest 28/28 |
| [comparison](compare_refs.py) | (used by both) a zoom over a chart 0%, a moving thing 79%, two joined shots and a frozen picture: selftest 4/4; our 3 zoom videos refused |
| [post gate](x_post_gate.py) | (PreToolUse, Claude in Chrome tools) any click, typing, upload or page open until the owner tapped "Post it" on the question naming this video's fingerprint, within 60 minutes, or a poster session holds approved.json for that exact file (3 hours); reading a page stays allowed; active only with `post_route` chrome; selftest 13/13 |
| [approval record](approve_record.py) | writing approved.json when the chat holds no owner "Post it" tap for the video that last passed the checks |
| [text rules](common.py) | no `novelty` entry, a step that is not one of the four, a contribution over 25 words, `on_screen` words that are not in the hook or label, a source file that is not in the project's repo or was made for the video; a link or @handle in the main post, no closing question, over 280 characters, a reply without links or without the end command, a command not starting with git clone or pip install, a number without a source, a banned word, a still picture instead of a film, a speed or removed pauses the label does not tell |

The posting project wires `x_post_gate.py` as a PreToolUse hook with matcher `mcp__claude-in-chrome__.*` (the plugin's own hooks.json
does it once the plugin is installed).

## Poster on the owner's own computer (owner pick Mon Dec 21 2026: "Claude Code on your Mac")

Claude in Chrome drives Chrome only for a Claude Code session on the same computer (tested Dec 21: the extension was installed on the
owner's Mac, and the server session saw 0 Chrome tools). So a server session builds, checks and asks, and after the owner's "Post it" runs
`approve_record.py --transcript <its chat>`, which writes `<date>/approved.json` only from that real tap (refuses otherwise). A poster
session on the owner's computer (started with `claude --chrome` in a folder whose profile says `"post_route": "chrome"`) copies the
day's folder, and x_post_gate.py lets its Chrome clicks through only when approved.json names the video, the mp4 beside it has that
sha256, and the tap is at most 3 hours old (selftest 13/13, a swapped mp4 refused). It posts, then writes `posted.json` back.

## Owner-only steps (no default)

- Claude in Chrome connected to the posting session (`/chrome`, Chrome open with the extension signed in and x.com logged in) at post
  time. Login pages and CAPTCHAs stop Chrome and wait for the owner.
- The tap on "Post it". Nothing is posted without it.
