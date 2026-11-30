#!/usr/bin/env python3
"""Build a yes/no human-rating page from a folder of short video clips.

usage:
  python3 -I build_kit.py --kit kit.json --clips <dir with *.mp4> --out <out dir>
  python3 -I build_kit.py --kit kit.json --items items.json --out <out dir>

kit.json (every key required; unknown keys are refused):
  {"kit_id": "roaduser_check", "title": "Road-user label check",
   "intro": "Each clip is 3 to 5 seconds of street video ...",
   "questions": [{"key": "real", "label": "Are red and blue two different real road users?", "hint": "Yes if ..."}],
   "legend": [{"color": "#eb2828", "label": "red box"}],      # [] for none
   "raters": ["rater1", "rater2", "rater3"], "slow_rate": 0.5, "shuffle_seed": null}
items.json: [{"id": "h001", "clip": "/abs/path/h001.mp4"}, ...]   (or --clips: one item per *.mp4, id = file stem)

Writes <out>/index.html, <out>/clips/<id>.mp4 and <out>/files.json (the `files` map for the Artifact publish).
Standard library only. Fails loudly on any missing clip, duplicate id, oversized clip or bad config."""
import argparse
import json
import random
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT_KEYS = {"kit_id", "title", "intro", "questions", "legend", "raters", "slow_rate", "shuffle_seed"}
MAX_CLIP_BYTES = 15 * 1024 * 1024   # Artifact limit per binary file
MAX_FILES_PER_PUBLISH = 250         # one publish sends at most 255 files; the page counts as one


def fail(msg):
    sys.exit(f"build_kit: {msg}")


def load_kit(p):
    kit = json.loads(Path(p).read_text())
    if set(kit) != KIT_KEYS:
        fail(f"kit.json keys must be exactly {sorted(KIT_KEYS)}; missing {sorted(KIT_KEYS - set(kit))}, unknown {sorted(set(kit) - KIT_KEYS)}")
    qs = kit["questions"]
    if not qs or len({q["key"] for q in qs}) != len(qs):
        fail("questions must be non-empty with unique keys")
    for q in qs:
        if set(q) - {"key", "label", "hint"} or not q.get("key") or not q.get("label"):
            fail(f"bad question {q}: needs key and label, optional hint")
    if not kit["raters"] or len(set(kit["raters"])) != len(kit["raters"]):
        fail("raters must be a non-empty list of unique names")
    if not (0 < float(kit["slow_rate"]) <= 1):
        fail("slow_rate must be in (0, 1]")
    return kit


def load_items(a):
    if a.items:
        items = json.loads(Path(a.items).read_text())
    else:
        clips = sorted(Path(a.clips).glob("*.mp4"))
        if not clips:
            fail(f"no *.mp4 in {a.clips}")
        items = [{"id": c.stem, "clip": str(c)} for c in clips]
    ids = [it["id"] for it in items]
    if len(set(ids)) != len(ids):
        fail("duplicate item ids")
    for it in items:
        src = Path(it["clip"])
        if not src.is_file():
            fail(f"clip missing: {src}")
        if src.stat().st_size > MAX_CLIP_BYTES:
            fail(f"clip over 15 MB (Artifact limit): {src}; re-encode shorter or smaller")
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", required=True)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--clips")
    src.add_argument("--items")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    kit, items = load_kit(a.kit), load_items(a)
    if kit["shuffle_seed"] is not None:
        random.Random(kit["shuffle_seed"]).shuffle(items)
    out = Path(a.out)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    files = {}
    for it in items:
        dst = out / "clips" / f"{it['id']}.mp4"
        shutil.copyfile(it["clip"], dst)
        files[f"clips/{it['id']}.mp4"] = str(dst)
    cfg = {"kit_id": kit["kit_id"], "title": kit["title"], "intro": kit["intro"], "questions": kit["questions"],
           "legend": kit["legend"], "raters": kit["raters"], "slow_rate": float(kit["slow_rate"]),
           "items": [{"id": it["id"], "clip": f"clips/{it['id']}.mp4"} for it in items]}
    blob = json.dumps(cfg, ensure_ascii=False).replace("<", "\\u003c")
    html = (HERE / "template.html").read_text().replace("__CONFIG__", blob).replace("__TITLE__", kit["title"].replace("<", "&lt;"))
    (out / "index.html").write_text(html)
    (out / "files.json").write_text(json.dumps(files, indent=1))
    batches = (len(files) + MAX_FILES_PER_PUBLISH - 1) // MAX_FILES_PER_PUBLISH
    print(f"built {out/'index.html'}: {len(items)} clips, {len(kit['questions'])} questions, raters {kit['raters']}")
    print(f"publish with files from {out/'files.json'}" + (f" in {batches} publishes of <= {MAX_FILES_PER_PUBLISH} files" if batches > 1 else ""))


if __name__ == "__main__":
    main()
