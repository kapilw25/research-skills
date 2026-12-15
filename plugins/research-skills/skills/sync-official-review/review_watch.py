#!/usr/bin/env python3
"""UserPromptSubmit hook: tells the session once per file version when an official-review .md is a raw paste, or (profile present) has no cards.
    python3 -I review_watch.py --prompt < hook.json     # run by the plugin's hooks.json at every owner message
    python3 -I review_watch.py --selftest
"""
import glob
import hashlib
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_util import load_profile, profile_path  # noqa: E402

STATE_DIR = os.path.join(os.path.expanduser("~"), ".claude", "sync-official-review", "state")
RAW = ("Search articles, authors and reviews", "back arrowBack to", "Filter by reply type", "About OpenReview", "Notificationsunread",
       "Sort: Newest First")
SKIP = re.compile(r"^(README|TODOs.*)\.md$")


def key(cwd):
    return re.sub(r"[^A-Za-z0-9]+", "-", os.path.realpath(cwd)).strip("-") or "root"


def review_dirs(root):
    if os.path.exists(profile_path(root)):
        return [os.path.join(root, d) for d in load_profile(root)["review_dirs"]], True
    return [os.path.join(root, "overleaf", "official_review")] + glob.glob(os.path.join(root, "papers", "*", "overleaf", "official_review")), False


def findings(root):
    dirs, has_profile = review_dirs(root)
    out = []
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(d, "*.md"))):
            if SKIP.match(os.path.basename(p)):
                continue
            text = open(p, encoding="utf-8").read()
            first = next((ln.strip() for ln in text.split("\n") if ln.strip()), "")
            if any(m in text for m in RAW) or first == "OpenReview":
                out.append((p, "raw", text))
            elif has_profile and "](visuals/" not in text:
                out.append((p, "no cards", text))
    return out


def prompt_hook(data, state_dir=STATE_DIR):
    root = data.get("cwd") or os.getcwd()
    found = findings(root)
    if not found:
        return None
    os.makedirs(state_dir, exist_ok=True)
    sp = os.path.join(state_dir, key(root) + ".json")
    seen = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    new = []
    for p, why, text in found:
        h = hashlib.sha1(text.encode("utf-8")).hexdigest()
        if seen.get(p) != h:
            new.append((p, why))
            seen[p] = h
    json.dump(seen, open(sp, "w", encoding="utf-8"), indent=1)
    if not new:
        return None
    items = "; ".join(f"{os.path.relpath(p, root)} ({why})" for p, why in new)
    return ("sync-official-review: " + items + ". Run /research-skills:sync-official-review for each (owner pick Mon Dec 14 2026, "
            "AUTO-SYNC): back the raw paste up off the repo, tidy it with every review word kept and PII removed, save it as <venue>_review.md "
            "(rename the paste and move every link to it), one ELI5 card per reviewer point, merge its points into the review TODOs, record "
            "the decision. Say so in one line if the owner's message is about something else.")


def selftest():
    ok = 0
    with tempfile.TemporaryDirectory() as t:
        st = os.path.join(t, "state")
        rd = os.path.join(t, "overleaf", "official_review")
        os.makedirs(rd)
        open(os.path.join(rd, "README.md"), "w").write("OpenReview\nSearch articles, authors and reviews")
        cases = []
        cases.append(("empty folder: silent", prompt_hook({"cwd": t}, st) is None))
        open(os.path.join(rd, "Venue.md"), "w").write("OpenReview\n.net\nSearch articles, authors and reviews...\nReview text")
        r = prompt_hook({"cwd": t}, st)
        cases.append(("raw paste flagged", r is not None and "Venue.md (raw)" in r))
        cases.append(("same file again: silent", prompt_hook({"cwd": t}, st) is None))
        open(os.path.join(rd, "Venue.md"), "w").write("# 📄 Official reviews: Venue\n\n- point\n")
        cases.append(("tidied, no profile: silent", prompt_hook({"cwd": t}, st) is None))
        os.makedirs(os.path.join(t, ".claude", "skill-profiles"))
        open(os.path.join(t, ".claude", "skill-profiles", "sync-official-review.md"), "w").write('```json\n{"review_dirs": ["overleaf/official_review"]}\n```\n')
        r = prompt_hook({"cwd": t}, st)
        cases.append(("profile, no cards: flagged", r is not None and "(no cards)" in r))
        open(os.path.join(rd, "Venue.md"), "w").write("# 📄 Official reviews: Venue\n\n- point\n\n  ![ELI5: x](visuals/Venue/01_strength.png)\n")
        cases.append(("cards present: silent", prompt_hook({"cwd": t}, st) is None))
    for name, good in cases:
        ok += good
        print(f"{'ok  ' if good else 'FAIL'} {name}")
    print(f"selftest {ok}/{len(cases)}")
    return ok == len(cases)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(0 if selftest() else 1)
    if sys.argv[1:] == ["--prompt"]:
        note = prompt_hook(json.load(sys.stdin))
        if note:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
        sys.exit(0)
    sys.exit(__doc__)
