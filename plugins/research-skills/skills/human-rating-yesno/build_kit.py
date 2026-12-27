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
              practice       [{"id": "p1", <clip or text fields>, "kind"?: "<kind>", "round"?: "<round>",
                               "key": {"<q>": "yes" | "no"}, "why": "..."}]
              rounds         [{"key": "R1", "title": "Round 1 · trial", "note"?: "done Nov 30", "questions"?: [...],
                               "locked"?: true, "already_published"?: true}, ...]
                             one tab per round, in this order, and every item then needs "round". A round's questions
                             replace the main ones for its items without a kind. locked: read-only, so a finished round stays
                             visible and nobody can change it. already_published: its clips are on the page already (the
                             item's clip is the served path, e.g. "clips/h001.mp4"; nothing is copied or checked).
              levels         split every round into this many equal parts (default 1); the page pauses at each level's end
              turn_minutes   show "Your turn: n of N min" and ask for a hand-over after N minutes (one shared laptop)
              legacy_rater   the rater that answers saved by an old page without a rater field belong to
              intro_points   ["🎬 Each clip is 3 to 5 seconds of street video.", ...] the intro as bullets (<= 15 words each)
              full_clips_dir clip kits: a folder of <item id>.mp4 copies at full size, one for every clip the page serves
                             (practice too); the page plays the small clips and its Download clip button saves these
              answers_only   true: a saved answer holds the answers and nothing counted (no seconds, no plays)
  a question may add "yes": [...] and "no": [...]: bullet lines of <= 15 words, shown as a green Yes list and a red No
  list in place of the hint text (two or more lines read "any one of these"); "hint" stays the full sentence for exports
items.json, clips: [{"id": "h001", "clip": "/abs/path/h001.mp4", "kind"?: "<kind>", "round"?: "<round>"}, ...]
                   (or --clips: one item per *.mp4)
items.json, text:  [{"id": "t001", "request": "...", "reply": "...", "instruction"?: "...", "kind"?: "<kind>", "round"?: "<round>"}]
Other item keys are ignored and never reach the page. Item ids are unique across all rounds: an answer is stored under
<rater>_<item id>, so a finished round's answers keep showing when a new round is added to the same page.

Writes <out>/index.html, <out>/clips/<id>.mp4 (clip kits, practice clips included, published rounds skipped) and
<out>/files.json (the `files` map for the Artifact publish; {} for text kits). Standard library only. Fails loudly on any
missing clip, duplicate id, oversized clip, practice item that is also rated, item outside a known round, or bad config."""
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
KIT_OPTIONAL = {"question_sets", "practice", "rounds", "levels", "turn_minutes", "legacy_rater", "intro_points",
                "full_clips_dir", "answers_only"}
ROUND_KEYS = {"key", "title", "note", "questions", "locked", "already_published"}
TEXT_FIELDS = ("instruction", "request", "reply")
MAX_CLIP_BYTES = 15 * 1024 * 1024   # Artifact limit per binary file
PACK_BYTES = 24 * 1024 * 1024       # full-size copies per pack file (an Artifact file holds at most 32 MiB)
MAX_FILES_PER_PUBLISH = 250         # one publish sends at most 255 files; the page counts as one
RECORD_V = 4                        # answers this page saves; older pages saved v 2 (flat keys) and v 3 (nested answers)
MAIN_ROUND = "main"                 # the one round of a kit without "rounds"


def fail(msg):
    sys.exit(f"build_kit: {msg}")


MAX_POINT_WORDS = 15                # owner, Thu Dec 24 2026: bullet lines of at most 15 words


def check_points(pts, where):
    """A list of short lines shown as bullets: non-empty strings of at most MAX_POINT_WORDS words each."""
    if not isinstance(pts, list) or not pts or not all(isinstance(p, str) and p.strip() for p in pts):
        fail(f"{where} must be a non-empty list of strings")
    long = [p for p in pts if len(p.split()) > MAX_POINT_WORDS]
    if long:
        fail(f"{where}: at most {MAX_POINT_WORDS} words per line; split {long[0]!r} ({len(long[0].split())} words)")


def check_questions(qs, where):
    if not isinstance(qs, list) or not qs or len({q.get("key") for q in qs}) != len(qs):
        fail(f"{where}: questions must be a non-empty list with unique keys")
    for q in qs:
        if set(q) - {"key", "label", "hint", "yes", "no"} or not q.get("key") or not q.get("label"):
            fail(f"bad question {q} in {where}: needs key and label, optional hint, yes and no")
        for side in ("yes", "no"):
            if side in q:
                check_points(q[side], f"{where} {q['key']}.{side}")
        if ("yes" in q) != ("no" in q):
            fail(f"{where} {q['key']}: give both yes and no bullet lists, or neither")


def load_kit(p):
    kit = json.loads(Path(p).read_text())
    allowed = KIT_REQUIRED | KIT_CLIP_ONLY | KIT_OPTIONAL
    if not KIT_REQUIRED <= set(kit) or set(kit) - allowed:
        fail(f"kit.json needs {sorted(KIT_REQUIRED)} and may add {sorted(KIT_CLIP_ONLY | KIT_OPTIONAL)}; "
             f"missing {sorted(KIT_REQUIRED - set(kit))}, unknown {sorted(set(kit) - allowed)}")
    check_questions(kit["questions"], "questions")
    if "intro_points" in kit:
        check_points(kit["intro_points"], "intro_points")
    sets = kit.get("question_sets", {})
    if not isinstance(sets, dict):
        fail("question_sets must map a kind name to {title, questions}")
    for kind, s in sets.items():
        if not kind or not isinstance(s, dict) or set(s) != {"title", "questions"} or not s["title"]:
            fail(f"question_sets[{kind!r}] must be exactly {{title, questions}} with a non-empty title")
        check_questions(s["questions"], f"question_sets[{kind!r}]")
    if not kit["raters"] or len(set(kit["raters"])) != len(kit["raters"]):
        fail("raters must be a non-empty list of unique names")
    if "rounds" in kit:
        rs = kit["rounds"]
        if not isinstance(rs, list) or not rs:
            fail("rounds must be a non-empty list of {key, title, ...}")
        for r in rs:
            if not isinstance(r, dict) or set(r) - ROUND_KEYS or not r.get("key") or not r.get("title"):
                fail(f"bad round {r}: needs key and title, may add {sorted(ROUND_KEYS - {'key', 'title'})}")
            if "questions" in r:
                check_questions(r["questions"], f"rounds[{r['key']!r}]")
            for b in ("locked", "already_published"):
                if b in r and not isinstance(r[b], bool):
                    fail(f"rounds[{r['key']!r}].{b} must be true or false")
        if len({r["key"] for r in rs}) != len(rs):
            fail("round keys must be unique")
        if all(r.get("locked") for r in rs):
            fail("every round is locked: nobody could rate anything")
    if "levels" in kit and (isinstance(kit["levels"], bool) or not isinstance(kit["levels"], int) or kit["levels"] < 1):
        fail("levels must be a whole number of at least 1")
    if "turn_minutes" in kit and (isinstance(kit["turn_minutes"], bool) or not isinstance(kit["turn_minutes"], (int, float))
                                  or kit["turn_minutes"] <= 0):
        fail("turn_minutes must be a positive number of minutes")
    if "answers_only" in kit and not isinstance(kit["answers_only"], bool):
        fail("answers_only must be true or false")
    if "full_clips_dir" in kit and not (isinstance(kit["full_clips_dir"], str) and Path(kit["full_clips_dir"]).is_dir()):
        fail(f"full_clips_dir must be an existing folder of <item id>.mp4 copies: {kit['full_clips_dir']!r}")
    if "legacy_rater" in kit and kit["legacy_rater"] not in kit["raters"]:
        fail(f"legacy_rater {kit['legacy_rater']!r} is not one of the raters {kit['raters']}")
    return kit


def round_spec(kit, key):
    return next((r for r in kit.get("rounds", []) if r["key"] == key), {})


def questions_of(kit, kind, rnd=None):
    if kind:
        return kit["question_sets"][kind]["questions"]
    return round_spec(kit, rnd).get("questions") or kit["questions"]


def published(kit, it):
    return bool(round_spec(kit, it.get("round")).get("already_published"))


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


def load_items(a, kit):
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
        fail("every item needs a unique, non-empty string id (unique across all rounds)")
    if all("clip" in it for it in items):
        mode = "clip"
    elif not any("clip" in it for it in items):
        mode = "text"
    else:
        fail("items must be all clips (a clip path each) or all text (request and reply each), not a mix")
    for it in items:
        if mode == "clip" and published(kit, it):
            c = it["clip"]
            if not isinstance(c, str) or c.startswith("/") or ".." in c or not c.endswith(".mp4"):
                fail(f"item {it['id']!r} is in an already_published round: its clip must be the served path, e.g. clips/{it['id']}.mp4")
        elif mode == "clip":
            check_clip(Path(it["clip"]))
        else:
            check_text(it, "item")
    return mode, items


def check_rounds(kit, items, practice):
    """Every item in a known round (none when the kit has no rounds); every round used; levels fit every round."""
    keys = [r["key"] for r in kit.get("rounds", [])]
    have = [it.get("round") for it in items]
    prounds = {p["round"] for p in practice if isinstance(p, dict) and "round" in p}
    if not keys:
        if any(h is not None for h in have) or prounds:
            fail("items or practice carry \"round\" but kit.json has no rounds")
        return
    bad = sorted({str(h) for h in have if h not in keys})
    if bad:
        fail(f"every item needs a round from {keys}; found {bad}")
    if prounds - set(keys):
        fail(f"practice uses unknown rounds {sorted(prounds - set(keys))}")
    unused = [k for k in keys if k not in have]
    if unused:
        fail(f"rounds {unused} have no items")
    for k in keys:
        if have.count(k) < kit.get("levels", 1):
            fail(f"round {k!r} has {have.count(k)} items, fewer than levels={kit['levels']}")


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
    rated_text = {(it.get("instruction", "").strip(), it["request"].strip()) for it in items} if mode == "text" else set()
    clip_sizes = {}
    if mode == "clip":
        for it in items:
            if not published(kit, it):
                clip_sizes.setdefault(Path(it["clip"]).stat().st_size, []).append(it["clip"])
    for p in practice:
        pid = p.get("id") if isinstance(p, dict) else None
        if not isinstance(pid, str) or not pid or pid in item_ids or pid in seen:
            fail(f"practice id {pid!r} must be a non-empty string, unique, and not an item id")
        seen.add(pid)
        allowed = {"id", "kind", "round", "key", "why"} | ({"clip"} if mode == "clip" else set(TEXT_FIELDS))
        if set(p) - allowed:
            fail(f"practice {pid!r}: unknown keys {sorted(set(p) - allowed)} for a {mode} kit")
        kind, rnd = p.get("kind", ""), p.get("round")
        if not any(it.get("kind", "") == kind and (rnd is None or it.get("round") == rnd) for it in items):
            fail(f"practice {pid!r}: no rated item has kind {kind!r}" + (f" in round {rnd!r}" if rnd else "") + ", so it would never be shown")
        qs = questions_of(kit, kind, rnd)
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


def shuffle_within_blocks(items, seed):
    """Shuffle inside each (round, kind) block, blocks kept in order of first appearance, so the questions change only at a
    block edge and a round's items stay together."""
    order, groups = [], {}
    for it in items:
        k = (it.get("round"), it.get("kind", ""))
        if k not in groups:
            order.append(k)
            groups[k] = []
        groups[k].append(it)
    rng = random.Random(seed)
    for k in order:
        rng.shuffle(groups[k])
    return [it for k in order for it in groups[k]]


def page_item(kit, it, mode):
    out = {"id": it["id"]}
    if mode == "clip":
        out["clip"] = it["clip"] if published(kit, it) else f"clips/{it['id']}.mp4"
    else:
        out.update({f: it[f] for f in TEXT_FIELDS if f in it})
    if it.get("kind"):
        out["kind"] = it["kind"]
    if it.get("round"):
        out["round"] = it["round"]
    return out


def practice_notes(kit, items, practice):
    for rnd, kind in sorted({(it.get("round") or "", it.get("kind", "")) for it in items}):
        ps = [p for p in practice if p.get("kind", "") == kind and p.get("round", rnd) == rnd]
        name = (f"question set {kind!r}" if kind else "the main questions") + (f" of round {rnd!r}" if rnd and rnd != MAIN_ROUND else "")
        if round_spec(kit, rnd).get("locked"):
            continue
        if not ps:
            print(f"build_kit: note: no practice items for {name}")
            continue
        for q in questions_of(kit, kind, rnd):
            vals = sorted({p["key"][q["key"]] for p in ps})
            if len(vals) < 2:
                print(f"build_kit: note: practice for {name} answers {q['key']!r} only {vals[0]!r}; add one with the other answer if you can")


def selftest():
    tmp = Path(tempfile.mkdtemp(prefix="hr_build_selftest_"))
    (tmp / "clips").mkdir()
    for i in (1, 2):
        (tmp / "clips" / f"c{i}.mp4").write_bytes(b"clip %d" % i)
    (tmp / "p1.mp4").write_bytes(b"practice clip")
    (tmp / "full").mkdir()
    (tmp / "full_part").mkdir()
    for n in ("c1", "c2", "p1"):
        (tmp / "full" / f"{n}.mp4").write_bytes(b"full-size %s" % n.encode())
    (tmp / "full_part" / "c1.mp4").write_bytes(b"full-size c1")
    q = [{"key": "a", "label": "A?", "hint": "Yes if A."}]
    clip = {"kit_id": "t", "title": "T", "intro": "i", "questions": q, "legend": [], "raters": ["rater1", "rater2"], "slow_rate": 0.5,
            "shuffle_seed": 0, "practice": [{"id": "p1", "clip": str(tmp / "p1.mp4"), "key": {"a": "no"}, "why": "w"}]}
    items = [{"id": "t1", "request": "r1", "reply": "x"}, {"id": "t2", "kind": "ax", "instruction": "be brief", "request": "r2", "reply": "y"}]
    text = {"kit_id": "t", "title": "T", "intro": "i", "questions": q, "raters": ["rater1"], "shuffle_seed": None,
            "question_sets": {"ax": {"title": "With an instruction", "questions": [{"key": "f", "label": "F?"}]}},
            "practice": [{"id": "p1", "request": "pr", "reply": "x", "key": {"a": "yes"}, "why": "w"},
                         {"id": "q1", "kind": "ax", "instruction": "be brief", "request": "pq", "reply": "x", "key": {"f": "no"}, "why": "w"}]}
    # two rounds: R1 finished and closed, its clips already on the page; R2 new, with a third question, 2 levels
    r_items = [{"id": "h1", "clip": "clips/h1.mp4", "round": "R1"}, {"id": "h2", "clip": "clips/h2.mp4", "round": "R1"},
               {"id": "c1", "clip": str(tmp / "clips" / "c1.mp4"), "round": "R2"}, {"id": "c2", "clip": str(tmp / "clips" / "c2.mp4"), "round": "R2"}]
    rounds = dict(clip, practice=[], levels=2, turn_minutes=40, legacy_rater="rater1",
                  rounds=[{"key": "R1", "title": "Round 1", "note": "done", "locked": True, "already_published": True},
                          {"key": "R2", "title": "Round 2", "questions": q + [{"key": "b", "label": "B?"}]}])

    def run(kit, items_=None, edit=None):
        kit = json.loads(json.dumps(kit))
        if edit:
            edit(kit)
        (tmp / "kit.json").write_text(json.dumps(kit))
        src = ["--clips", str(tmp / "clips")]
        if items_ is not None:
            (tmp / "items.json").write_text(json.dumps(items_))
            src = ["--items", str(tmp / "items.json")]
        if (tmp / "out").exists():
            shutil.rmtree(tmp / "out")
        r = subprocess.run([sys.executable, "-I", __file__, "--kit", str(tmp / "kit.json"), *src, "--out", str(tmp / "out")],
                           capture_output=True, text=True)
        return "built" if r.returncode == 0 else "refused" if r.stderr.startswith("build_kit:") else "crashed"

    def built_cfg():
        html = (tmp / "out" / "index.html").read_text()
        return json.loads(html.split('id="cfg">', 1)[1].split("</script>", 1)[0])

    def rounds_ok():
        c = built_cfg()
        files = json.loads((tmp / "out" / "files.json").read_text())
        return ([r["key"] for r in c["rounds"]] == ["R1", "R2"] and c["rounds"][0]["locked"] and c["levels"] == 2
                and [it["clip"] for it in c["items"][:2]] == ["clips/h1.mp4", "clips/h2.mp4"] and sorted(files) == ["clips/c1.mp4", "clips/c2.mp4"]
                and [it["round"] for it in c["items"]] == ["R1", "R1", "R2", "R2"] and c["record_v"] == RECORD_V)

    def full_ok():   # every copy cut out of its pack by [pack, offset, length] is byte for byte the source copy
        c = built_cfg()
        packs = [(tmp / "out" / p).read_bytes() for p in c["full_packs"]]
        return all(packs[p][o:o + n] == (tmp / "full" / f"{i}.mp4").read_bytes() for i, (p, o, n) in c["full"].items())

    cases = [("clip kit with practice builds", run(clip) == "built" and len(built_cfg()["practice"]) == 1
              and [r["key"] for r in built_cfg()["rounds"]] == [MAIN_ROUND] and built_cfg()["levels"] == 1),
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
             ("clip and text items mixed", run(text, items + [{"id": "c9", "clip": str(tmp / "clips" / "c1.mp4")}]) == "refused"),
             ("two rounds, closed published round 1, levels", run(rounds, r_items) == "built" and rounds_ok()),
             ("item with no round in a rounds kit", run(rounds, r_items + [{"id": "c3", "clip": str(tmp / "clips" / "c1.mp4")}]) == "refused"),
             ("item in an unknown round", run(rounds, r_items[:3] + [dict(r_items[3], round="R9")]) == "refused"),
             ("round with no items", run(rounds, r_items, lambda k: k["rounds"].append({"key": "R3", "title": "R3"})) == "refused"),
             ("more levels than items in a round", run(rounds, r_items, lambda k: k.update(levels=3)) == "refused"),
             ("every round locked", run(rounds, r_items, lambda k: k["rounds"][1].update(locked=True)) == "refused"),
             ("legacy_rater not a rater", run(rounds, r_items, lambda k: k.update(legacy_rater="rater9")) == "refused"),
             ("published clip given as a local file path", run(rounds, [dict(r_items[0], clip=str(tmp / "clips" / "c1.mp4"))] + r_items[1:]) == "refused"),
             ("round on items of a kit without rounds", run(clip, [dict(it, round="R2") for it in r_items[2:]]) == "refused"),
             ("yes and no bullets and intro points build", run(clip, edit=lambda k: k.update(
                 questions=[dict(q[0], yes=["A is there."], no=["A is missing.", "You cannot tell."])], intro_points=["Short line."]))
              == "built" and built_cfg()["questions"][0]["no"][1] == "You cannot tell." and built_cfg()["intro_points"] == ["Short line."]),
             ("a bullet over 15 words", run(clip, edit=lambda k: k.update(
                 questions=[dict(q[0], yes=[" ".join(["word"] * 16)], no=["No."])])) == "refused"),
             ("yes bullets without no bullets", run(clip, edit=lambda k: k.update(questions=[dict(q[0], yes=["Yes."])])) == "refused"),
             ("an intro point over 15 words", run(clip, edit=lambda k: k.update(intro_points=[" ".join(["w"] * 16)])) == "refused"),
             ("full-size copies and answers_only build", run(clip, edit=lambda k: k.update(full_clips_dir=str(tmp / "full"), answers_only=True))
              == "built" and sorted(built_cfg()["full"]) == ["c1", "c2", "p1"] and built_cfg()["answers_only"] is True
              and built_cfg()["full_packs"] == ["clips_full/pack01.mp4"] and full_ok()),
             ("a full-size copy missing", run(clip, edit=lambda k: k.update(full_clips_dir=str(tmp / "full_part"))) == "refused"),
             ("full_clips_dir on a text kit", run(text, items, lambda k: k.update(full_clips_dir=str(tmp / "full"))) == "refused")]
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
    mode, items = load_items(a, kit)
    if mode == "clip":
        if not KIT_CLIP_ONLY <= set(kit):
            fail(f"clip kits need {sorted(KIT_CLIP_ONLY)} in kit.json")
        if not (0 < float(kit["slow_rate"]) <= 1):
            fail("slow_rate must be in (0, 1]")
    elif (KIT_CLIP_ONLY | {"full_clips_dir"}) & set(kit):
        fail(f"text kits have no clips: drop {sorted((KIT_CLIP_ONLY | {'full_clips_dir'}) & set(kit))} from kit.json")
    check_rounds(kit, items, kit.get("practice", []))
    check_kinds(kit, items)
    practice = load_practice(kit, mode, items)
    if kit["shuffle_seed"] is not None:
        items = shuffle_within_blocks(items, kit["shuffle_seed"])
    if "rounds" in kit:   # tabs follow the kit's round order
        rank = {r["key"]: i for i, r in enumerate(kit["rounds"])}
        items = sorted(items, key=lambda it: rank[it["round"]])
        rounds = [{k: r[k] for k in ("key", "title", "note", "questions", "locked") if k in r} for r in kit["rounds"]]
    else:
        items = [dict(it, round=MAIN_ROUND) for it in items]
        rounds = [{"key": MAIN_ROUND, "title": kit["title"]}]
    out = Path(a.out)
    files = {}
    if mode == "clip":
        (out / "clips").mkdir(parents=True, exist_ok=True)
        for it in [it for it in items if not published(kit, it)] + practice:
            dst = out / "clips" / f"{it['id']}.mp4"
            shutil.copyfile(it["clip"], dst)
            files[f"clips/{it['id']}.mp4"] = str(dst.resolve())
        if "full_clips_dir" in kit:   # Download clip saves these: every clip the page serves needs its full-size copy
            # packed end to end into a few files (an Artifact version holds at most 512 files; FactorJEPA, Dec 26 2026, had
            # 420 clips already), each copy found by [pack, byte offset, length] and cut out of its pack by the page
            (out / "clips_full").mkdir(parents=True, exist_ok=True)
            need = [it for it in items if not published(kit, it)] + practice
            lack = [it["id"] for it in need if not (Path(kit["full_clips_dir"]) / f"{it['id']}.mp4").is_file()]
            if lack:
                fail(f"full_clips_dir has no copy for {len(lack)} clips, e.g. {lack[:3]}")
            packs, full_at, size, fh = [], {}, 0, None
            try:
                for it in need:
                    data = (Path(kit["full_clips_dir"]) / f"{it['id']}.mp4").read_bytes()
                    if len(data) > MAX_CLIP_BYTES:
                        fail(f"full-size copy of {it['id']} is over {MAX_CLIP_BYTES // 2**20} MiB")
                    if fh is None or size + len(data) > PACK_BYTES:
                        if fh:
                            fh.close()
                        # .mp4: the Artifact server reads a pack's first bytes (the first clip's) as video and refuses .bin
                        packs.append(f"clips_full/pack{len(packs) + 1:02d}.mp4")
                        fh, size = open(out / packs[-1], "wb"), 0
                    fh.write(data)
                    full_at[it["id"]] = [len(packs) - 1, size, len(data)]
                    size += len(data)
            finally:
                if fh:
                    fh.close()
            for p in packs:
                files[p] = str((out / p).resolve())
    else:
        out.mkdir(parents=True, exist_ok=True)
    cfg = {"kit_id": kit["kit_id"], "title": kit["title"], "intro": kit["intro"], "intro_points": kit.get("intro_points", []),
           "mode": mode, "questions": kit["questions"],
           "question_sets": kit.get("question_sets", {}), "legend": kit.get("legend", []), "raters": kit["raters"],
           "slow_rate": float(kit["slow_rate"]) if mode == "clip" else None,
           "rounds": rounds, "levels": kit.get("levels", 1), "turn_minutes": kit.get("turn_minutes"),
           "legacy_rater": kit.get("legacy_rater"), "record_v": RECORD_V,
           "full": full_at if "full_clips_dir" in kit else {}, "full_packs": packs if "full_clips_dir" in kit else [],
           "answers_only": kit.get("answers_only", False),
           "items": [page_item(kit, it, mode) for it in items],
           "practice": [dict(page_item(kit, p, mode), key=p["key"], why=p["why"]) for p in practice]}
    blob = json.dumps(cfg, ensure_ascii=False).replace("<", "\\u003c")
    # title first: item text may contain "__TITLE__", the escaped title never contains "__CONFIG__"
    html = (HERE / "template.html").read_text().replace("__TITLE__", kit["title"].replace("&", "&amp;").replace("<", "&lt;"))
    html = html.replace("__CONFIG__", blob)
    (out / "index.html").write_text(html)
    (out / "files.json").write_text(json.dumps(files, indent=1))
    n_sets = len({it.get("kind", "") for it in items})
    by_round = ", ".join(f"{r['key']} {sum(it['round'] == r['key'] for it in items)}" + (" (closed)" if r.get("locked") else "") for r in rounds)
    print(f"built {out/'index.html'}: {len(items)} {mode} items in rounds [{by_round}], {kit.get('levels', 1)} level(s) each, "
          f"{n_sets} question set(s), {len(practice)} practice item{'' if len(practice) == 1 else 's'}, raters {kit['raters']}")
    practice_notes(kit, items, practice)
    if mode == "text":
        print("publish index.html alone (text kits have no files)")
    else:
        batches = (len(files) + MAX_FILES_PER_PUBLISH - 1) // MAX_FILES_PER_PUBLISH
        print(f"publish with files from {out/'files.json'}" + (f" in {batches} publishes of <= {MAX_FILES_PER_PUBLISH} files" if batches > 1 else ""))


if __name__ == "__main__":
    main()
