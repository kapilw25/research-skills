#!/usr/bin/env python3
"""approve_record.py: turn the owner's real "Post it" tap into approved.json, for a poster session on the owner's own computer.

  python3 -I approve_record.py --transcript <this chat's .jsonl> [--root <posting project>]

Why (owner pick Mon Dec 21 2026: "Claude Code on your Mac"): Claude in Chrome reaches only a Claude Code running on the same computer as
Chrome, so the session that builds and asks (on a server) cannot post, and the poster session on the owner's computer never sees the
button. This script reads the chat with the same reader as x_post_gate.py and writes <posts log dir>/<date>/approved.json only when the
owner tapped "Post it" on the question naming the video check_image_video.py last passed. It refuses (exit 1) otherwise, so the session
cannot write an approval the owner did not give. The poster's x_post_gate.py accepts the file for 3 hours, for that exact mp4 only.
"""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import x_post_gate as G  # noqa: E402


def main():
    a = sys.argv[1:]
    if "--transcript" not in a: print(__doc__); return 2
    root = a[a.index("--root") + 1] if "--root" in a else os.getcwd()
    prof = common.load_profile(root)
    latest = os.path.join(root, os.path.dirname(prof["posts_log"]), "latest_video.json")
    if not os.path.exists(latest): print("REFUSED: no video has passed check_image_video.py"); return 1
    lv = json.load(open(latest))
    taps = sorted(t for t, s in G.approvals(a[a.index("--transcript") + 1]) if s == lv["sha8"] and t)
    if not taps: print(f"REFUSED: the owner has not tapped 'Post it' on 'Post video {lv['sha8']} ...' in this chat"); return 1
    day = os.path.join(os.path.dirname(latest), lv["date"])
    rec = {"sha256": lv["sha256"], "sha8": lv["sha8"], "project": lv["project"], "date": lv["date"],
           "approved_at": taps[-1].isoformat(), "how": "owner button answer 'Post it' read from the building session's chat",
           "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    json.dump(rec, open(os.path.join(day, "approved.json"), "w"), indent=1)
    print(f"approved.json written for {lv['sha8']} (owner tap {taps[-1].astimezone(common.PST):%a %b %d %I:%M %p %Z})"); return 0


if __name__ == "__main__":
    sys.exit(main())
