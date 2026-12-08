#!/usr/bin/env python3
"""Build a yes/no human-rating page from short video clips or from text items (a request and a model reply).

usage:
  python3 -I build_kit.py --kit kit.json --clips <dir with *.mp4> --out <out dir>
  python3 -I build_kit.py --kit kit.json --items items.json --out <out dir>
  python3 -I build_kit.py --selftest      builds small clip and text kits and checks each refusal

kit.json (unknown keys are refused):
  required:   kit_id, title, intro, questions, raters, shuffle_seed
  clip kits:  legend ([] for none) and slow_rate (0 < x <= 1) are required; text kits must not carry them
  optional:   question_sets  {"<kind>": {"title": "...", "questions": [...]}}  items with "kind" get that set
              practice       [{"id": "p1", <clip or text fields>, "kind"?: "<kind>", "key": {"<q>": "yes" | "no"}, "why": "..."}]
items.json, clips: [{"id": "h001", "clip": "/abs/path/h001.mp4", "kind"?: "<kind>"}, ...]   (or --clips: one item per *.mp4)
items.json, text:  [{"id": "t001", "request": "...", "reply": "...", "instruction"?: "...", "kind"?: "<kind>"}, ...]
Other item keys are ignored and never reach the page.

Writes <out>/index.html, <out>/clips/<id>.mp4 (clip kits, practice clips included) and <out>/files.json (the `files` map for the
Artifact publish; {} for text kits). Standard library only. Fails loudly on any missing clip, duplicate id, oversized clip,
practice item that is also rated, or bad config."""
import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT_REQUIRED = {"kit_id", "title", "intro", "questions", "raters", "shuffle_seed"}
KIT_CLIP_ONLY = {"legend", "slow_rate"}
KIT_OPTIONAL = {"question_sets", "practice"}
TEXT_FIELDS = ("instruction", "request", "reply")
MAX_CLIP_BYTES = 15 * 1024 * 1024   # Artifact limit per binary file
MAX_FILES_PER_PUBLISH = 250         # one publish sends at most 255 files; the page counts as one


def fail(msg):
    sys.exit(f"build_kit: {msg}")


def check_questions(qs, where):
    if not isinstance(qs, list) or not qs or len({q.get("key") for q in qs}) != len(qs):
        fail(f"{where}: questions must be a non-empty list with unique keys")
    for q in qs:
        if set(q) - {"key", "label", "hint"} or not q.get("key") or not q.get("label"):
            fail(f"bad question {q} in {where}: needs key and label, optional hint")


def load_kit(p):
    kit = json.loads(Path(p).read_text())
    allowed = KIT_REQUIRED | KIT_CLIP_ONLY | KIT_OPTIONAL
    if not KIT_REQUIRED <= set(kit) or set(kit) - allowed:
        fail(f"kit.json needs {sorted(KIT_REQUIRED)} and may add {sorted(KIT_CLIP_ONLY | KIT_OPTIONAL)}; "
             f"missing {sorted(KIT_REQUIRED - set(kit))}, unknown {sorted(set(kit) - allowed)}")
    check_questions(kit["questions"], "questions")
    sets = kit.get("question_sets", {})
    if not isinstance(sets, dict):
        fail("question_sets must map a kind name to {title, questions}")
    for kind, s in sets.items():
        if not kind or not isinstance(s, dict) or set(s) != {"title", "questions"} or not s["title"]:
            fail(f"question_sets[{kind!r}] must be exactly {{title, questions}} with a non-empty title")
        check_questions(s["questions"], f"question_sets[{kind!r}]")
    if not kit["raters"] or len(set(kit["raters"])) != len(kit["raters"]):
        fail("raters must be a non-empty list of unique names")
    return kit


def questions_of(kit, kind):
    return kit["question_sets"][kind]["questions"] if kind else kit["questions"]


def file_digest(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check_clip(src):
    if not src.is_file():
        fail(f"clip missing: {src}")
    if src.stat().st_size > MAX_CLIP_BYTES:
        fail(f"clip over 15 MB (Artifact limit): {src}; re-encode shorter or smaller")


def check_text(it, where):
    for f in ("request", "reply"):
        if not isinstance(it.get(f), str) or not it[f].strip():
            fail(f"{where} {it.get('id')!r}: {f} must be non-empty text")
    if "instruction" in it and (not isinstance(it["instruction"], str) or not it["instruction"].strip()):
        fail(f"{where} {it.get('id')!r}: instruction, when given, must be non-empty text")


def load_items(a):
    if a.items:
        items = json.loads(Path(a.items).read_text())
    else:
        clips = sorted(Path(a.clips).glob("*.mp4"))
        if not clips:
            fail(f"no *.mp4 in {a.clips}")
        items = [{"id": c.stem, "clip": str(c)} for c in clips]
    if not isinstance(items, list) or not items:
        fail("items must be a non-empty list")
    ids = [it.get("id") for it in items]
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != len(ids):
        fail("every item needs a unique, non-empty string id")
    if all("clip" in it for it in items):
        mode = "clip"
    elif not any("clip" in it for it in items):
        mode = "text"
    else:
        fail("items must be all clips (a clip path each) or all text (request and reply each), not a mix")
    for it in items:
        if mode == "clip":
            check_clip(Path(it["clip"]))
        else:
            check_text(it, "item")
    return mode, items


def check_kinds(kit, items):
    sets = kit.get("question_sets", {})
    used = {it["kind"] for it in items if it.get("kind")}
    if used - set(sets):
        fail(f"items use kinds with no question set: {sorted(used - set(sets))}")
    if set(sets) - used:
        fail(f"question_sets {sorted(set(sets) - used)} are used by no item (a typo in a kind?)")


def load_practice(kit, mode, items):
    practice = kit.get("practice", [])
    if not isinstance(practice, list):
        fail("practice must be a list")
    item_ids, seen = {it["id"] for it in items}, set()
    item_kinds = {it.get("kind", "") for it in items}
    rated_text = {(it.get("instruction", "").strip(), it["request"].strip()) for it in items} if mode == "text" else set()
    clip_sizes = {}
    if mode == "clip":
        for it in items:
            clip_sizes.setdefault(Path(it["clip"]).stat().st_size, []).append(it["clip"])
    for p in practice:
        pid = p.get("id") if isinstance(p, dict) else None
        if not isinstance(pid, str) or not pid or pid in item_ids or pid in seen:
            fail(f"practice id {pid!r} must be a non-empty string, unique, and not an item id")
        seen.add(pid)
        allowed = {"id", "kind", "key", "why"} | ({"clip"} if mode == "clip" else set(TEXT_FIELDS))
        if set(p) - allowed:
            fail(f"practice {pid!r}: unknown keys {sorted(set(p) - allowed)} for a {mode} kit")
        kind = p.get("kind", "")
        if kind not in item_kinds:
            fail(f"practice {pid!r}: no rated item has kind {kind!r}, so it would never be shown")
        qs = questions_of(kit, kind)
        key = p.get("key")
        if not isinstance(key, dict) or set(key) != {q["key"] for q in qs} or set(key.values()) - {"yes", "no"}:
            fail(f"practice {pid!r}: key must give \"yes\" or \"no\" for exactly {[q['key'] for q in qs]}")
        if not isinstance(p.get("why"), str) or not p["why"].strip():
            fail(f"practice {pid!r}: why must be a one-line reason")
        if mode == "clip":
            if "clip" not in p:
                fail(f"practice {pid!r}: clip kits need a clip path")
            src = Path(p["clip"])
            check_clip(src)
            same = [c for c in clip_sizes.get(src.stat().st_size, []) if file_digest(c) == file_digest(src)]
            if same:
                fail(f"practice {pid!r}: its clip is also a rated item ({same[0]}); practice must use clips nobody rates")
        else:
            check_text(p, "practice")
            if (p.get("instruction", "").strip(), p["request"].strip()) in rated_text:
                fail(f"practice {pid!r}: its request (with its instruction) is also rated; practice must use requests nobody rates")
    return practice


def shuffle_within_kinds(items, seed):
    """Shuffle inside each kind, kinds kept in order of first appearance, so the questions change only at a block edge."""
    order, groups = [], {}
    for it in items:
        k = it.get("kind", "")
        if k not in groups:
            order.append(k)
            groups[k] = []
        groups[k].append(it)
    rng = random.Random(seed)
    for k in order:
        rng.shuffle(groups[k])
    return [it for k in order for it in groups[k]]


def page_item(it, mode):
    out = {"id": it["id"]}
    if mode == "clip":
        out["clip"] = f"clips/{it['id']}.mp4"
    else:
        out.update({f: it[f] for f in TEXT_FIELDS if f in it})
    if it.get("kind"):
        out["kind"] = it["kind"]
    return out


def practice_notes(kit, items, practice):
    for kind in sorted({it.get("kind", "") for it in items}):
        ps = [p for p in practice if p.get("kind", "") == kind]
        name = f"question set {kind!r}" if kind else "the main questions"
        if not ps:
            print(f"build_kit: note: no practice items for {name}")
            continue
        for q in questions_of(kit, kind):
            vals = sorted({p["key"][q["key"]] for p in ps})
            if len(vals) < 2:
                print(f"build_kit: note: practice for {name} answers {q['key']!r} only {vals[0]!r}; add one with the other answer if you can")


def selftest():
    tmp = Path(tempfile.mkdtemp(prefix="hr_build_selftest_"))
    (tmp / "clips").mkdir()
    for i in (1, 2):
        (tmp / "clips" / f"c{i}.mp4").write_bytes(b"clip %d" % i)
    (tmp / "p1.mp4").write_bytes(b"practice clip")
    q = [{"key": "a", "label": "A?", "hint": "Yes if A."}]
    clip = {"kit_id": "t", "title": "T", "intro": "i", "questions": q, "legend": [], "raters": ["rater1", "rater2"], "slow_rate": 0.5,
            "shuffle_seed": 0, "practice": [{"id": "p1", "clip": str(tmp / "p1.mp4"), "key": {"a": "no"}, "why": "w"}]}
    items = [{"id": "t1", "request": "r1", "reply": "x"}, {"id": "t2", "kind": "ax", "instruction": "be brief", "request": "r2", "reply": "y"}]
    text = {"kit_id": "t", "title": "T", "intro": "i", "questions": q, "raters": ["rater1"], "shuffle_seed": None,
            "question_sets": {"ax": {"title": "With an instruction", "questions": [{"key": "f", "label": "F?"}]}},
            "practice": [{"id": "p1", "request": "pr", "reply": "x", "key": {"a": "yes"}, "why": "w"},
                         {"id": "q1", "kind": "ax", "instruction": "be brief", "request": "pq", "reply": "x", "key": {"f": "no"}, "why": "w"}]}

    def run(kit, items_=None, edit=None):
        kit = json.loads(json.dumps(kit))
        if edit:
            edit(kit)
        (tmp / "kit.json").write_text(json.dumps(kit))
        src = ["--clips", str(tmp / "clips")]
        if items_ is not None:
            (tmp / "items.json").write_text(json.dumps(items_))
            src = ["--items", str(tmp / "items.json")]
        r = subprocess.run([sys.executable, "-I", __file__, "--kit", str(tmp / "kit.json"), *src, "--out", str(tmp / "out")],
                           capture_output=True, text=True)
        return "built" if r.returncode == 0 else "refused" if r.stderr.startswith("build_kit:") else "crashed"

    def built_cfg():
        html = (tmp / "out" / "index.html").read_text()
        return json.loads(html.split('id="cfg">', 1)[1].split("</script>", 1)[0])

    cases = [("clip kit with practice builds", run(clip) == "built" and len(built_cfg()["practice"]) == 1),
             ("text kit with a question set builds", run(text, items) == "built" and built_cfg()["items"][1]["kind"] == "ax"),
             ("practice id equal to an item id", run(clip, edit=lambda k: k["practice"][0].update(id="c1")) == "refused"),
             ("practice clip that is rated", run(clip, edit=lambda k: k["practice"][0].update(clip=str(tmp / "clips" / "c2.mp4"))) == "refused"),
             ("practice key not yes/no", run(clip, edit=lambda k: k["practice"][0]["key"].update(a=True)) == "refused"),
             ("practice without why", run(clip, edit=lambda k: k["practice"][0].update(why="")) == "refused"),
             ("clip kit without legend", run(clip, edit=lambda k: k.pop("legend")) == "refused"),
             ("text kit with slow_rate", run(text, items, lambda k: k.update(slow_rate=0.5)) == "refused"),
             ("unknown kit key", run(text, items, lambda k: k.update(colours={})) == "refused"),
             ("practice request that is rated", run(text, items, lambda k: k["practice"][0].update(request="r1")) == "refused"),
             ("question set no item uses", run(text, items, lambda k: k["question_sets"].update(zz=k["question_sets"]["ax"])) == "refused"),
             ("item kind with no question set", run(text, items + [{"id": "t3", "kind": "other", "request": "r", "reply": "x"}]) == "refused"),
             ("clip and text items mixed", run(text, items + [{"id": "c9", "clip": str(tmp / "clips" / "c1.mp4")}]) == "refused")]
    bad = [n for n, ok in cases if not ok]
    print(f"selftest {len(cases) - len(bad)}/{len(cases)}" + (f" FAILED {bad}" if bad else ""))
    shutil.rmtree(tmp)
    return 1 if bad else 0


def main():
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", required=True)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--clips")
    src.add_argument("--items")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    kit = load_kit(a.kit)
    mode, items = load_items(a)
    if mode == "clip":
        if not KIT_CLIP_ONLY <= set(kit):
            fail(f"clip kits need {sorted(KIT_CLIP_ONLY)} in kit.json")
        if not (0 < float(kit["slow_rate"]) <= 1):
            fail("slow_rate must be in (0, 1]")
    elif KIT_CLIP_ONLY & set(kit):
        fail(f"text kits have no clips: drop {sorted(KIT_CLIP_ONLY & set(kit))} from kit.json")
    check_kinds(kit, items)
    practice = load_practice(kit, mode, items)
    if kit["shuffle_seed"] is not None:
        items = shuffle_within_kinds(items, kit["shuffle_seed"])
    out = Path(a.out)
    files = {}
    if mode == "clip":
        (out / "clips").mkdir(parents=True, exist_ok=True)
        for it in items + practice:
            dst = out / "clips" / f"{it['id']}.mp4"
            shutil.copyfile(it["clip"], dst)
            files[f"clips/{it['id']}.mp4"] = str(dst.resolve())
    else:
        out.mkdir(parents=True, exist_ok=True)
    cfg = {"kit_id": kit["kit_id"], "title": kit["title"], "intro": kit["intro"], "mode": mode, "questions": kit["questions"],
           "question_sets": kit.get("question_sets", {}), "legend": kit.get("legend", []), "raters": kit["raters"],
           "slow_rate": float(kit["slow_rate"]) if mode == "clip" else None,
           "items": [page_item(it, mode) for it in items],
           "practice": [dict(page_item(p, mode), key=p["key"], why=p["why"]) for p in practice]}
    blob = json.dumps(cfg, ensure_ascii=False).replace("<", "\\u003c")
    # title first: item text may contain "__TITLE__", the escaped title never contains "__CONFIG__"
    html = (HERE / "template.html").read_text().replace("__TITLE__", kit["title"].replace("&", "&amp;").replace("<", "&lt;"))
    html = html.replace("__CONFIG__", blob)
    (out / "index.html").write_text(html)
    (out / "files.json").write_text(json.dumps(files, indent=1))
    n_sets = len({it.get("kind", "") for it in items})
    print(f"built {out/'index.html'}: {len(items)} {mode} items, {n_sets} question set(s), {len(practice)} practice item{'' if len(practice) == 1 else 's'}, "
          f"raters {kit['raters']}")
    practice_notes(kit, items, practice)
    if mode == "text":
        print("publish index.html alone (text kits have no files)")
    else:
        batches = (len(files) + MAX_FILES_PER_PUBLISH - 1) // MAX_FILES_PER_PUBLISH
        print(f"publish with files from {out/'files.json'}" + (f" in {batches} publishes of <= {MAX_FILES_PER_PUBLISH} files" if batches > 1 else ""))


if __name__ == "__main__":
    main()
