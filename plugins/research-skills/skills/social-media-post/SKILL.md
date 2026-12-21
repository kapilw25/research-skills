---
name: social-media-post
description: One 59-second X video a day, made from ONE image of ONE project (a figure animated by a camera that glides over it, one caption per beat) and ending on one command a viewer can run (git clone or pip install) and why. Projects take turns by a rotation in the posting project's profile; at about 12:30 PM the session of the day's project picks its image and writes the facts, the posting session builds and checks the video, buzzes the owner's phone with it and a "Post it" button, and only after that tap does Claude in Chrome post it on x.com, main post without links, links in the first reply. A gate refuses every Chrome action until the owner approves that exact video. Use on /social-media-post, when the owner asks for a daily post, an X video, a call to action, or to ping the project sessions for their day's image.
---

# /social-media-post: one image, one project, one minute a day

Owner, Mon Dec 21 2026: "can you move /social-media-post to /research-skills:social-media-post / also can we automate posting daily on
x.com around 1 pm / creating 59 second [highly single image animation] but of just 1 image [do NOT add lot of projects] / also end [CTA]
each video with a single command 'github clone' or python package - how and why to execute the package within 5 seconds / you can ping
daily update to claude code session of [SwiPO, Hospital-Bench, factorJEPA, upcoming new (RL envs) projects] / HARD CONSTRAINT: send
NOTIFICATION on my phone and I must manually APPROVE the video before posting / also do NOT post any URLs in main post, but add them in
the comment of the same video". Button picks the same afternoon: Chrome posts it; phone buzz + button approval; rotate 3 projects; the
project's own session picks its image.

🧒 ELI5: every day one project shows one picture. A camera flies over it and stops at the interesting parts with a big sentence each.
At the end it shows the one line you type to try it. The owner looks at it on the phone and taps yes before anyone sees it.

**Project facts** live in the posting project's `.claude/skill-profiles/social-media-post.md`, one ```json block (unknown keys refused):

| 🔑 Key | 🧾 Holds |
|---|---|
| `rotation` | one entry per project: `project`, `session` (its Claude Code session name), `repo_dir`, `facts_dir`, `links` (code, leaderboard, arXiv) |
| `start_date` | the day the first rotation entry posts; then one entry per day, round and round |
| `post_time` | about when the post goes out, California time (default 13:00) |
| `post_route` | `chrome` (Claude in Chrome on the owner's computer) or `manual` (the owner copies) |
| `posts_log` | the posting project's log of every post (image fingerprint, video, post link) |
| `banned_words`, `no_dollar`, `notes` | words no post may use, no dollar figures, project rules the session keeps |

## The video (make_image_video.py, no Claude, about 3 minutes on a CPU)

| 🎬 Scene | ⏱️ Time | 🧩 What it shows |
|---|---|---|
| 🔴 Hook | 0-5 s | the camera already pushing in on the most striking spot (`hook_box`), the hook line large on top |
| 🔵 Beats | 5-49 s | 3 to 6 regions; the camera glides to each, an orange frame marks it, the rest is dimmed, one caption below it, never over it |
| 🟢 Takeaway | 49-54 s | the `takeaway_box` region (or the whole image), one line |
| ⚫ Call to action | 54-59 s | the one command (`git clone ...` or `pip install ...`, then how to run it), why to run it, "Command and link in the reply" |

1280x720, 30 fps, no sound, under 9.5 MB (Claude in Chrome uploads at most 10 MB). A region the video would enlarge over 1.6 times is
refused: give a larger render (a PDF figure at 600 dpi). The end card says only what is true: a `pip install` from git that pulls a large
repo is not a 5-second install, so its title says what it gives ("Try it on your laptop, no GPU"), not how fast.

## facts.json (written by the project's own session)

`<repo_dir>/<facts_dir>/<YYYY-MM-DD>/facts.json` beside the one image:

```json
{"project": "HospitalBench", "date": "2026-12-21", "image": "fig1_teaser.png", "image_source": "figure 1 of the arXiv version, 600 dpi",
 "hook": "Frontier AI models failed 127 of 133 hospital robot chores", "hook_box": [0.0, 0.82, 0.36, 0.985],
 "beats": [{"box": [0.0, 0.0, 1.0, 0.49], "caption": "10 hospital chores, each 5 linked steps"}],
 "takeaway": "Chained steps are where frontier models break",
 "cta": {"title": "Try it on your laptop, no GPU", "command": "pip install ... && hospitalbench leaderboard", "why": "Replay every move of all 137 leaderboard runs"},
 "post": "finding first, at most 280 characters, no link, no @handle, ends with a question?",
 "reply": "the links and the end command (and a lab tag if the project allows one)",
 "numbers": {"127": "figure 1 panel C: 127 of 133 counted"},
 "last_24h": {"what": "what changed since yesterday", "evidence": "a commit or file", "time": "2026-12-21T09:40:00-08:00"}}
```

The image shows work done in the last 24 hours (owner Mon Dec 21 2026: "single image animation, on the work done in last 24 hours"):
`last_24h` names what changed since yesterday, its evidence and its time, and a time over 24 hours old is refused. Boxes are
`[x0, y0, x1, y1]` as fractions of the image. Every number in the hook, captions, takeaway, why line and post needs an entry in
`numbers` with its source; the image must not have been posted before (the log keeps each posted image's fingerprint).

## The daily run

1. **About 12:30 PM, ping.** The posting session reads the rotation (`common.project_for`) and sends the day's project session one
   message: "Today is your X video day: read <this SKILL.md>, pick ONE image of work done in the LAST 24 HOURS, never posted before, write it and facts.json into
   <facts dir>/<date>/, run make_image_video.py on it until its text checks pass, and reply with the folder." When the day's project is the
   posting project itself, it picks the image itself.
2. **Build and check.** `python3 -I make_image_video.py <facts.json>` then `python3 -I check_image_video.py <folder> --root <posting
   project>`; a REFUSED list is fixed in the facts or the image, never by loosening a check. Open `sheet.png` (one frame per scene) and
   look: a caption over its own region, cut text or a wrong orange frame is a rebuild. Then a fresh no-context reader (the human-reader
   agent, given only sheet.png) must pass it before the owner sees it: the first HospitalBench build passed every script check and
   still failed 7 of 10 reader rows (cut text, an unexplained label, two different totals, a caption repeating the figure).
3. **Buzz the owner.** PushNotification ("Today's X video (<project>) is ready: tap Post it or Skip"), SendUserFile of the video and the
   post and reply text, then AskUserQuestion: "Post video <sha8> to X now?" with "Post it", "Skip today" and "Change it". No answer means
   no post that day.
4. **Post (after "Post it" only).** With `post_route` chrome: Claude in Chrome opens x.com, attaches the video, pastes the main post
   exactly as approved, posts, opens the new post and replies with the reply text. Screenshot both, then add the post to the log
   (date, project, sha256 of video and image, post link). With `post_route` manual: send the owner the two texts to copy.
5. **Tell the projects.** One line to the day's project session: what was posted and its link.

## Gates (code, not advice)

| ⚙️ Script | 🛑 Refuses |
|---|---|
| `make_image_video.py` | facts that break a text rule, a region enlarged over 1.6 times, a command over 4 lines |
| `check_image_video.py` | wrong length, size or format, sound, under 30 moving frames in the first 5 s, a still stretch over 2.5 s, any text rule, an image posted before; selftest 12/12 |
| `x_post_gate.py` | (PreToolUse, Claude in Chrome tools) any click, typing, upload or page open until the owner tapped "Post it" on the question naming this video's fingerprint, within 60 minutes, or a poster session holds approved.json for that exact file (3 hours); reading a page stays allowed; active only with `post_route` chrome; selftest 13/13 |
| `approve_record.py` | writing approved.json when the chat holds no owner "Post it" tap for the video that last passed the checks |
| `common.text_findings` | a link or @handle in the main post, no closing question, over 280 characters, a reply without links or without the end command, a command not starting with git clone or pip install, a number without a source, a banned word, more than one image |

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
