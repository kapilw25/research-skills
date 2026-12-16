"""Reads the project's profile for sync-official-review: the first ```json block of .claude/skill-profiles/sync-official-review.md."""
import json
import os
import re

KEYS = {"review_dirs", "stem_strip", "raw_backup_dir", "todo", "decision_targets", "notes"}
TODO_KEYS = {"file", "sources", "row_id", "task_id", "cover", "labels", "sections", "skip_marker", "pictures_dir", "resources"}
RES_KEYS = {"header", "kinds", "sections", "markers", "priority", "compose"}
DEFAULTS = {"review_dirs": ["overleaf/official_review"], "stem_strip": "", "raw_backup_dir": "", "todo": None,
            "decision_targets": [], "notes": ""}
TODO_DEFAULTS = {"row_id": r"O\d+", "task_id": r"[A-Z]\d+[a-z]?", "cover": {}, "labels": {}, "sections": {}, "skip_marker": "🚫",
                 "pictures_dir": "visuals/TODOs", "resources": None}


def profile_path(root, path=None):
    return path or os.path.join(root, ".claude", "skill-profiles", "sync-official-review.md")


def load_profile(root, path=None):
    p = profile_path(root, path)
    prof = dict(DEFAULTS)
    if os.path.exists(p):
        m = re.search(r"```json\s*\n(.*?)\n```", open(p, encoding="utf-8").read(), re.S)
        if not m:
            raise SystemExit(f"profile {p}: no ```json block")
        data = json.loads(m.group(1))
        bad = set(data) - KEYS
        if bad:
            raise SystemExit(f"profile {p}: unknown keys {sorted(bad)} (a typo?); allowed: {sorted(KEYS)}")
        prof.update(data)
        prof["_path"] = p
    else:
        prof["_path"] = None
    if prof["todo"] is not None:
        bad = set(prof["todo"]) - TODO_KEYS
        if bad:
            raise SystemExit(f"profile {p}: unknown todo keys {sorted(bad)}; allowed: {sorted(TODO_KEYS)}")
        for k in ("file", "sources"):
            if k not in prof["todo"]:
                raise SystemExit(f"profile {p}: todo needs {k!r}")
        prof["todo"] = {**TODO_DEFAULTS, **prof["todo"]}
        r = prof["todo"]["resources"]
        if r is not None:
            bad = set(r) - RES_KEYS
            if bad or not {"header", "kinds"} <= set(r):
                raise SystemExit(f"profile {p}: todo.resources needs header and kinds, allowed keys {sorted(RES_KEYS)}; got {sorted(r)}")
            need = {"done", "untracked", "dropped"} | set(r.get("sections", {}).values()) | set(r.get("markers", {}).values())
            if need - set(r["kinds"]):
                raise SystemExit(f"profile {p}: todo.resources.kinds lacks {sorted(need - set(r['kinds']))}")
    return prof
