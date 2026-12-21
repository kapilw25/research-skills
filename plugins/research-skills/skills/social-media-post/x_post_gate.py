#!/usr/bin/env python3
"""x_post_gate.py: PreToolUse gate. Claude in Chrome may act (click, type, upload, open a page) only after the owner approved today's
video on a button: the question names the video's first 8 sha256 characters ("Post video 6f13b98a to X now?") and the answer starts with
"Post it". The approval holds 60 minutes and only for the file check_image_video.py last passed (latest_video.json); a rebuilt video has
a new fingerprint and needs a new tap. Reading a page (tab list, page text, find, console) stays allowed.

Owner, Mon Dec 21 2026: "HARD CONStRAINT: send NOTIFICATION on my phone and I must manually APPROVE the video before posting". Active only
in a project whose social-media-post profile has "post_route": "chrome".

  hook:       stdin JSON from Claude Code; exit 2 refuses
  --check TOOL --transcript PATH [--root R] [--at ISO]    replay one tool call against a chat file
  --selftest
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

CHROME = "mcp__claude-in-chrome__"
READ_ONLY = re.compile(r"tabs_context|read_page|get_page_text|\bfind\b|_find$|read_console|read_network", re.I)
OPENINGS = ("Your questions have been answered", "The user answered")
PAIR = re.compile(r'"((?:[^"\\]|\\.)*)"="((?:[^"\\]|\\.)*)"')
WINDOW = timedelta(minutes=60)
FILE_WINDOW = timedelta(hours=3)
TAIL = 40_000_000


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def approvals(path):
    """(time, sha8) for each owner approval: a button answer 'Post it...' to 'Post video <sha8> ...', or the owner typing 'post it <sha8>'."""
    out = []
    with open(path, "rb") as f:
        size = f.seek(0, 2); f.seek(max(0, size - TAIL)); raw = f.read().decode("utf-8", "replace")
    for line in raw.splitlines():
        if '"user"' not in line: continue
        try: e = json.loads(line)
        except ValueError: continue
        if e.get("type") != "user" or e.get("isMeta") or e.get("isSidechain"): continue
        t, c = ts(e.get("timestamp")), (e.get("message") or {}).get("content")
        items = [{"type": "text", "text": c}] if isinstance(c, str) else (c or [])
        for it in items:
            if it.get("type") == "text":
                x = it.get("text", "")
                if x.startswith("<"): continue
                m = re.search(r"\bpost it\b.*?\b([0-9a-f]{8})\b", x, re.I)
                if m and not re.search(r"\b(?:don'?t|do not|never|skip)\b", x, re.I): out.append((t, m.group(1).lower()))
            elif it.get("type") == "tool_result":
                r = it.get("content"); r = r if isinstance(r, str) else " ".join(z.get("text", "") for z in r or [] if isinstance(z, dict))
                if not r.startswith(OPENINGS): continue
                for q, a in PAIR.findall(r):
                    m = re.search(r"\bpost video ([0-9a-f]{8})\b", q, re.I)
                    if m and re.match(r"\s*post it\b", a, re.I): out.append((t, m.group(1).lower()))
    return out


def file_approval(day_dir, lv, now):
    """A poster session on the owner's own computer (owner pick Mon Dec 21 2026: 'Claude Code on your Mac', because Claude in Chrome
    reaches only a Claude Code on the same computer) never sees the button. It may act on approved.json, which approve_record.py writes
    in the building session only from the owner's real 'Post it' answer in that chat. Valid when the file names this video, the video
    beside it has that exact sha256, and the tap is at most FILE_WINDOW old. Returns None when valid, else the reason ('' = no file)."""
    p = os.path.join(day_dir, "approved.json")
    if not os.path.exists(p): return ""
    ap = json.load(open(p))
    if ap.get("sha256") != lv["sha256"]: return f"approved.json names video {ap.get('sha8')}, not {lv['sha8']}."
    vids = [os.path.join(day_dir, f) for f in os.listdir(day_dir) if f.endswith(".mp4")]
    if not any(hashlib.sha256(open(v, "rb").read()).hexdigest() == lv["sha256"] for v in vids):
        return f"no mp4 in {day_dir} has the approved fingerprint {lv['sha8']}."
    t = ts(ap.get("approved_at"))
    if not t or t > now or now - t > FILE_WINDOW: return f"the owner's tap on {lv['sha8']} is older than {FILE_WINDOW} (or in the future)."
    return None


def verdict(tool, root, transcript, now):
    if not tool.startswith(CHROME) or READ_ONLY.search(tool[len(CHROME):]): return None
    prof = common.load_profile(root)
    if prof.get("post_route") != "chrome": return None
    latest = os.path.join(root, os.path.dirname(prof["posts_log"]), "latest_video.json")
    if not os.path.exists(latest):
        return "REFUSED by x_post_gate: no video has passed check_image_video.py, so nothing can be posted."
    lv = json.load(open(latest))
    ok = [t for t, s in approvals(transcript) if s == lv["sha8"] and t and t <= now and now - t <= WINDOW]
    if ok: return None
    why = file_approval(os.path.join(os.path.dirname(latest), lv["date"]), lv, now)
    if why is None: return None
    return (f"{why} " if why else "") + (f"REFUSED by x_post_gate: video {lv['sha8']} ({lv['project']}, {lv['date']}) has no owner approval in the last 60 minutes. "
            f"Send it to the owner's phone (PushNotification + SendUserFile) and ask on a button: 'Post video {lv['sha8']} to X now?' "
            f"with the option 'Post it'.")


def selftest():
    import tempfile
    root = tempfile.mkdtemp(); os.makedirs(os.path.join(root, ".claude", "skill-profiles")); os.makedirs(os.path.join(root, "log"))
    open(os.path.join(root, ".claude", "skill-profiles", "social-media-post.md"), "w").write(
        '```json\n{"post_route": "chrome", "posts_log": "log/posts_log.json"}\n```\n')
    json.dump({"sha8": "6f13b98a", "project": "Demo", "date": "2026-12-21"}, open(os.path.join(root, "log", "latest_video.json"), "w"))
    T = lambda m: datetime(2026, 12, 21, 21, m, tzinfo=timezone.utc)

    def chat(*evs):
        p = tempfile.mktemp(suffix=".jsonl", dir=root)
        with open(p, "w") as f:
            for t, kind, x in evs:
                content = x if kind == "text" else [{"type": "tool_result", "content": x}]
                f.write(json.dumps({"type": "user", "timestamp": t.isoformat(), "message": {"content": content}}) + "\n")
        return p
    old = (T(5), "tool", 'The user answered: "Post video 1234abcd to X now?"="Post it". You can now continue.')
    click = CHROME + "computer"
    day = os.path.join(root, "log", "2026-12-21"); os.makedirs(day)
    open(os.path.join(day, "x_2026-12-21_demo.mp4"), "wb").write(b"approved video bytes")
    sha = hashlib.sha256(b"approved video bytes").hexdigest()
    json.dump({"sha8": sha[:8], "sha256": sha, "project": "Demo", "date": "2026-12-21"}, open(os.path.join(root, "log", "latest_video.json"), "w"))
    def appr(at, s=sha):
        json.dump({"sha256": s, "sha8": s[:8], "approved_at": at.isoformat()}, open(os.path.join(day, "approved.json"), "w"))
        return chat()
    yes = (T(5), "tool", f'The user answered: "Post video {sha[:8]} to X now? (phone)"="Post it (Recommended)". You can now continue.')
    skip = (T(5), "tool", f'Your questions have been answered: "Post video {sha[:8]} to X now?"="Skip today". You can now continue.')
    cases = [("click with no approval", click, chat(), T(10), False), ("click after Post it", click, chat(yes), T(10), True),
             ("click after Skip", click, chat(skip), T(10), False), ("approval for another video", click, chat(old), T(10), False),
             ("approval 2 h old", click, chat(yes), T(5) + timedelta(hours=2), False), ("page read is allowed", CHROME + "get_page_text", chat(), T(10), True),
             ("owner typed post it + sha", click, chat((T(5), "text", f"ok post it {sha[:8]}")), T(10), True),
             ("owner typed do not post it", click, chat((T(5), "text", f"do not post it {sha[:8]} yet")), T(10), False),
             ("not a chrome tool", "Bash", chat(), T(10), True)]
    bad = 0
    for name, tool, path, now, want in cases:
        got = verdict(tool, root, path, now) is None
        bad += got != want; print(f"{'ok  ' if got == want else 'FAIL'} {name}: {'pass' if got else 'refused'}")
    fcases = [("poster: approved.json for this video", lambda: appr(T(5)), T(30), True),
              ("poster: approved.json 4 h old", lambda: appr(T(5)), T(5) + timedelta(hours=4), False),
              ("poster: approved.json for another video", lambda: appr(T(5), "ab" * 32), T(30), False)]
    for name, mk, now, want in fcases:
        got = verdict(click, root, mk(), now) is None
        bad += got != want; print(f"{'ok  ' if got == want else 'FAIL'} {name}: {'pass' if got else 'refused'}")
    open(os.path.join(day, "x_2026-12-21_demo.mp4"), "wb").write(b"a different video"); appr(T(5))
    got = verdict(click, root, chat(), T(30)) is None
    bad += got; print(f"{'FAIL' if got else 'ok  '} poster: the mp4 was swapped after approval: {'pass' if got else 'refused'}")
    n = len(cases) + len(fcases) + 1
    print(f"selftest {n - bad}/{n}"); return 1 if bad else 0


def main():
    a = sys.argv[1:]
    if "--selftest" in a: return selftest()
    if "--check" in a:
        root = a[a.index("--root") + 1] if "--root" in a else os.getcwd()
        now = ts(a[a.index("--at") + 1]) if "--at" in a else datetime.now(timezone.utc)
        v = verdict(a[a.index("--check") + 1], root, a[a.index("--transcript") + 1], now); print(v or "PASS"); return 2 if v else 0
    try: d = json.load(sys.stdin)
    except ValueError: return 0
    tool, path = d.get("tool_name", ""), d.get("transcript_path", "")
    root = os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd") or os.getcwd()
    if not tool.startswith(CHROME): return 0
    if not path or not os.path.exists(path):
        print("REFUSED by x_post_gate: no chat file to read the owner's approval from.", file=sys.stderr); return 2
    v = verdict(tool, root, path, datetime.now(timezone.utc))
    if v: print(v, file=sys.stderr); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
