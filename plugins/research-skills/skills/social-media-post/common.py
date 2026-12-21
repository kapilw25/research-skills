"""Shared parts of /social-media-post: the project profile, the day's facts file and the text rules every post must meet.

Profile: the first ```json block of <posting project>/.claude/skill-profiles/social-media-post.md. Unknown keys are refused (a typo).
Facts: <project repo>/<facts_dir>/<YYYY-MM-DD>/facts.json, written by the project's own session on its day (see SKILL.md, "Pick").
"""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PST = ZoneInfo("America/Los_Angeles")
KEYS = {"rotation", "start_date", "post_time", "post_route", "posts_log", "banned_words", "no_dollar", "notes"}
ROT_KEYS = {"project", "session", "repo_dir", "facts_dir", "links"}
DEFAULTS = {"rotation": [], "start_date": "", "post_time": "13:00", "post_route": "manual", "posts_log": "social-media/x_daily/posts_log.json",
            "banned_words": [], "no_dollar": False, "notes": ""}
FACT_KEYS = {"project", "date", "image", "image_source", "hook", "hook_box", "beats", "takeaway", "takeaway_box", "cta", "post", "reply", "numbers", "last_24h"}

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
    img = f.get("image") if isinstance(f.get("image"), str) else ""
    f["_image"] = img if os.path.isabs(img) else os.path.join(f["_dir"], img) if img else ""
    return f


def text_findings(f, prof):
    """Every rule the words of a day must meet (owner Mon Dec 21 2026, and the earlier post rules this skill carries)."""
    out = []
    need = ["project", "date", "image", "image_source", "hook", "hook_box", "beats", "takeaway", "cta", "post", "reply", "numbers"]
    out += [f"facts: missing {k}" for k in need if k not in f]
    if out:
        return out
    w = f.get("last_24h") or {}
    if not w.get("what") or not w.get("evidence") or not w.get("time"):
        out.append("facts: last_24h needs what changed since yesterday, its evidence (commit or file) and its time (owner Mon Dec 21 2026: 'single image animation, on the work done in last 24 hours')")
    else:
        t = datetime.fromisoformat(w["time"].replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=PST)
        age = datetime.now(timezone.utc) - t
        if not timedelta(0) <= age <= timedelta(hours=24):
            out.append(f"facts: last_24h work is {age.total_seconds() / 3600:.0f} h old; the image must show work from the last 24 hours")
    if not isinstance(f["image"], str):
        out.append("facts: image must be ONE image path (owner: one image, one project per video)")
    if not os.path.exists(f["_image"]):
        out.append(f"facts: image not found: {f['_image']}")
    if not 3 <= len(f["beats"]) <= 6:
        out.append(f"facts: {len(f['beats'])} beats; 3 to 6 fit 59 seconds")
    extra = [{"box": f["takeaway_box"]}] if f.get("takeaway_box") else []
    for i, b in enumerate([{"box": f["hook_box"], "caption": f["hook"]}] + list(f["beats"]) + extra):
        x0, y0, x1, y1 = b.get("box", [0, 0, 0, 0])
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            out.append(f"facts: box {i} must be [x0, y0, x1, y1] as fractions of the image, x0 < x1, y0 < y1")
    if len(f["hook"]) > 70:
        out.append(f"hook: {len(f['hook'])} characters; at most 70 so it reads in the first 3 seconds")
    for i, b in enumerate(f["beats"]):
        if len(b.get("caption", "")) > 90:
            out.append(f"beat {i + 1}: caption over 90 characters")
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
    words = " ".join([f["hook"], f["takeaway"], post] + [b.get("caption", "") for b in f["beats"]] + [f["cta"].get("why", "")])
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
