"""Shared parts of /social-media-post: the project profile, the day's facts file and the text rules every post must meet.

Profile: the first ```json block of <posting project>/.claude/skill-profiles/social-media-post.md. Unknown keys are refused (a typo).
Facts: <project repo>/<facts_dir>/<YYYY-MM-DD>/facts.json, written by the project's own session on its day (see SKILL.md, "Pick").
"""
import json
import os
import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

PST = ZoneInfo("America/Los_Angeles")
KEYS = {"rotation", "start_date", "post_time", "post_route", "posts_log", "banned_words", "no_dollar", "notes", "refs_dir"}
ROT_KEYS = {"project", "session", "repo_dir", "facts_dir", "links"}
DEFAULTS = {"rotation": [], "start_date": "", "post_time": "13:00", "post_route": "manual", "posts_log": "social-media/x_daily/posts_log.json",
            "banned_words": [], "no_dollar": False, "notes": "", "refs_dir": ""}
FACT_KEYS = {"project", "date", "film", "hook", "cta", "post", "reply", "numbers", "update", "last_24h", "novelty"}   # last_24h: the name of "update" until Dec 31 2026, still read
FILM_KEYS = {"src", "source", "crop", "drop_still", "speed", "start", "end", "label"}
NOVELTY_KEYS = ("step", "contribution", "closest", "shown", "on_screen", "source")
STEPS = ("diagnostic evaluation", "mathematical characterization", "validated dataset & benchmark", "controlled training interventions")
LENGTH = (15.0, 59.5)   # the 6 reference videos: the single shots run 19 to 110 s; the owner's own upper limit is 59 s

URL = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|org|io|ai|dev|net|edu|co|me|app|xyz|github\.io)\b", re.I)
HANDLE = re.compile(r"(?<![\w.])@\w{2,}")
NUMBER = re.compile(r"(?<![A-Za-z#.])\d+(?:[.,]\d+)*%?")
CTA_START = ("git clone ", "pip install ")


def load_profile(root, path=None):
    p = path or os.path.join(root, ".claude", "skill-profiles", "social-media-post.md")
    prof = dict(DEFAULTS)
    prof["_path"] = None
    if not os.path.exists(p):
        return prof
    m = re.search(r"```json\s*\n(.*?)\n```", open(p, encoding="utf-8").read(), re.S)
    if not m:
        raise SystemExit(f"profile {p}: no ```json block")
    data = json.loads(m.group(1))
    bad = set(data) - KEYS
    if bad:
        raise SystemExit(f"profile {p}: unknown keys {sorted(bad)} (a typo?); allowed: {sorted(KEYS)}")
    for r in data.get("rotation", []):
        if set(r) - ROT_KEYS or not {"project", "session", "repo_dir", "facts_dir"} <= set(r):
            raise SystemExit(f"profile {p}: a rotation entry needs project, session, repo_dir, facts_dir (and may have links); got {sorted(r)}")
    if data.get("post_route", "manual") not in ("chrome", "manual"):
        raise SystemExit(f"profile {p}: post_route is 'chrome' or 'manual'")
    prof.update(data)
    prof["_path"] = p
    return prof


def today_pst():
    return datetime.now(PST).date()


def project_for(prof, day=None):
    """The rotation entry whose day it is: day 0 (start_date) is the first entry, then one entry per day, round and round."""
    if not prof["rotation"]:
        raise SystemExit("profile: empty rotation")
    day = day or today_pst()
    n = (day - date.fromisoformat(prof["start_date"])).days
    return prof["rotation"][n % len(prof["rotation"])]


def load_facts(path):
    f = json.load(open(path, encoding="utf-8"))
    bad = set(f) - FACT_KEYS
    if bad:
        raise SystemExit(f"{path}: unknown keys {sorted(bad)}; allowed: {sorted(FACT_KEYS)}")
    f["_dir"] = os.path.dirname(os.path.abspath(path))
    src = (f.get("film") or {}).get("src", "") if isinstance(f.get("film"), dict) else ""
    f["_film"] = os.path.join(f["_dir"], src) if src else ""   # an absolute src stays as it is
    return f


def novelty_findings(f):
    """The video names its research step and shows the project's contribution (owner Mon Dec 28 2026; the prompt is in SKILL.md)."""
    nov = f["novelty"]
    if not isinstance(nov, dict) or set(nov) != set(NOVELTY_KEYS) or not all(isinstance(v, str) and v.strip() for v in nov.values()):
        return [f"novelty: needs exactly {list(NOVELTY_KEYS)}, each filled in (SKILL.md, 'Research direction and novelty')"]
    out = []
    if nov["step"] not in STEPS:
        out.append(f"novelty.step: {nov['step']!r} is not one of {list(STEPS)}")
    n = len(nov["contribution"].split())
    if n > 25:
        out.append(f"novelty.contribution: {n} words; one plain sentence of at most 25")
    flat = lambda t: " ".join(t.split()).lower()
    if not any(flat(nov["on_screen"]) in flat(t) for t in (f["hook"], f["film"]["label"])):
        out.append(f"novelty.on_screen: {nov['on_screen']!r} is not in the hook or the label, so the viewer never reads what is new")
    here = os.path.realpath(f["_dir"])
    root = here
    while not os.path.exists(os.path.join(root, ".git")) and os.path.dirname(root) != root:
        root = os.path.dirname(root)
    root = root if os.path.exists(os.path.join(root, ".git")) else here
    src = os.path.realpath(os.path.join(root, nov["source"]))
    if not src.startswith(root + os.sep) or not os.path.isfile(src):
        out.append(f"novelty.source: {nov['source']!r} is not a file in the project's repo ({root}); no file, no claim")
    elif os.path.basename(src) in {"facts.json", "video.json", "post_and_reply.txt"} or src == os.path.realpath(f["_film"] or here):
        out.append(f"novelty.source: {nov['source']!r} was made for this video; name the result file behind the claim")
    return out


def text_findings(f, prof):
    """Every rule the words of a day must meet (owner Mon Dec 21 2026, and the earlier post rules this skill carries)."""
    out = []
    need = ["project", "date", "film", "hook", "cta", "post", "reply", "numbers", "novelty"]
    out += [f"facts: missing {k}" for k in need if k not in f]
    if out:
        return out
    w = f.get("update") or f.get("last_24h") or {}
    if not w.get("what") or not w.get("evidence") or not w.get("time"):
        out.append("facts: update needs what is new since the project's last posted video, its evidence (commit or file) and its time")
    else:
        t = datetime.fromisoformat(w["time"].replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=PST)
        # no age limit (owner Thu Dec 31 2026: "remove the 24-hour limit"); a time in the future is still a mistake
        if t > datetime.now(timezone.utc):
            out.append(f"facts: update.time {w['time']} is in the future")
    film = f["film"]
    if not isinstance(film, dict) or not {"src", "source", "label"} <= set(film) or set(film) - FILM_KEYS:
        return out + [f"facts: film must be ONE film with src, source and label (and may have {sorted(FILM_KEYS - {'src', 'source', 'label'})}); "
                      "a still picture with boxes to zoom to is no longer a video (owner Wed Dec 23 2026)"]
    if not os.path.isfile(f["_film"]):
        out.append(f"facts: film not found: {f['_film']}")
    if film.get("speed", 1) != 1 and not re.search(r"speed|x faster", film["label"], re.I):
        out.append(f"film.label: the film runs {film['speed']} times faster and the label does not say so")
    if film.get("drop_still") and "pause" not in film["label"].lower():
        out.append("film.label: still frames were taken out and the label does not say the pauses are removed")
    out += novelty_findings(f)
    if len(f["hook"]) > 70:
        out.append(f"hook: {len(f['hook'])} characters; at most 70 so it reads in the first 3 seconds")
    post, reply = f["post"], f["reply"]
    if len(post) > 280:
        out.append(f"post: {len(post)} characters, X allows 280")
    if URL.search(post):
        out.append(f"post: has a link ({URL.search(post).group(0)}); links go in the reply under the video (owner Mon Dec 21 2026)")
    if HANDLE.search(post):
        out.append("post: has an @handle; tags go in the reply")
    if not post.rstrip().endswith("?"):
        out.append("post: does not end with a question")
    if len(reply) > 280:
        out.append(f"reply: {len(reply)} characters, X allows 280")
    if not URL.search(reply):
        out.append("reply: no link; the reply carries the links")
    cmd = f["cta"].get("command", "")
    if not cmd.startswith(CTA_START):
        out.append(f"cta: the end command must start with 'git clone' or 'pip install' (owner Mon Dec 21 2026); got {cmd[:40]!r}")
    if cmd and cmd.split(" && ")[0] not in reply:
        out.append("cta: the reply must carry the end command so a viewer can copy it")
    if not f["cta"].get("why"):
        out.append("cta: no 'why' line (what running it gives the viewer)")
    words = " ".join([f["hook"], film["label"], post, f["cta"].get("why", "")])
    for w in prof.get("banned_words", []):
        if re.search(r"\b" + re.escape(w) + r"\b", words + " " + reply, re.I):
            out.append(f"words: banned word {w!r} (project profile)")
    if prof.get("no_dollar") and "$" in words:
        out.append("words: a dollar figure; cost stories use ratios (project profile)")
    known = set(f["numbers"])
    for tok in sorted(set(NUMBER.findall(words))):
        if tok not in known:
            out.append(f"numbers: {tok!r} is in the video or post but not in facts.numbers with its source")
    return out
