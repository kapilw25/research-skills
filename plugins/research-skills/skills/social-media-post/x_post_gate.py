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
    return (f"REFUSED by x_post_gate: video {lv['sha8']} ({lv['project']}, {lv['date']}) has no owner approval in the last 60 minutes. "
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
    yes = (T(5), "tool", 'The user answered: "Post video 6f13b98a to X now? (phone)"="Post it (Recommended)". You can now continue.')
    skip = (T(5), "tool", 'Your questions have been answered: "Post video 6f13b98a to X now?"="Skip today". You can now continue.')
    old = (T(5), "tool", 'The user answered: "Post video 1234abcd to X now?"="Post it". You can now continue.')
    click = CHROME + "computer"
    cases = [("click with no approval", click, chat(), T(10), False), ("click after Post it", click, chat(yes), T(10), True),
             ("click after Skip", click, chat(skip), T(10), False), ("approval for another video", click, chat(old), T(10), False),
             ("approval 2 h old", click, chat(yes), T(5) + timedelta(hours=2), False), ("page read is allowed", CHROME + "get_page_text", chat(), T(10), True),
             ("owner typed post it + sha", click, chat((T(5), "text", "ok post it 6f13b98a")), T(10), True),
             ("owner typed do not post it", click, chat((T(5), "text", "do not post it 6f13b98a yet")), T(10), False),
             ("not a chrome tool", "Bash", chat(), T(10), True)]
    bad = 0
    for name, tool, path, now, want in cases:
        got = verdict(tool, root, path, now) is None
        bad += got != want; print(f"{'ok  ' if got == want else 'FAIL'} {name}: {'pass' if got else 'refused'}")
    print(f"selftest {len(cases) - bad}/{len(cases)}"); return 1 if bad else 0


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
