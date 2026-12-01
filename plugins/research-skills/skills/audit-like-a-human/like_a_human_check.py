#!/usr/bin/env python3
"""like_a_human_check.py: layer 1 verdict of /audit-like-a-human.

    python3 like_a_human_check.py <out dir> [--profile P] [--no-record]
        reads <out dir>/sections.json, prints one table, exit 1 on any open finding; on exit 0 it records <out dir>/layout_digest.json
        (the page's layout fingerprint, see layout_digest.py), which a publish gate can compare with the page being published
    python3 like_a_human_check.py --profile-shoot-args <dir>   prints the profile's shoot_args, one per line (used by shoot.sh)
    python3 like_a_human_check.py --selftest                    builds fixture pages, shoots them, and proves each lint fires

Project facts live in the project's profile, .claude/skill-profiles/audit-like-a-human.md (one ```json block), found with --profile,
else above <out dir>, else above the working directory. Keys (unknown keys are refused):
    accepted    [{"section": "t01" or "*", "rule": "L3", "kind": "small_text" (optional), "reason": "measured reason it stays"}]
    shoot_args  ["--tab", "day0", "--zones", "PST,PDT"]   default shooter options, added after the command line's own
    pages       [{"name": "posts", "path": "site/index.html", "tab": "day0"}]   the pages this project audits (for people and gates)
    widths      [1440, 1118, 400]                           the window widths a reader uses
    shots_dir   "logs/audits/like_a_human"                  where picture folders go
An accepted entry without a non-empty reason does not count. Exit 0 = no open finding, 1 = open findings, 2 = bad input.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_NAME = "audit-like-a-human.md"
PROFILE_KEYS = {"accepted", "shoot_args", "pages", "widths", "shots_dir"}


def find_profile(*starts):
    for start in starts:
        d = os.path.abspath(start or ".")
        while True:
            f = os.path.join(d, ".claude", "skill-profiles", PROFILE_NAME)
            if os.path.exists(f):
                return f
            up = os.path.dirname(d)
            if up == d:
                break
            d = up
    return None


def load_profile(path):
    """the json block of the profile; refuses unknown keys so a typo fails loudly"""
    if not path:
        return {}
    txt = open(path, encoding="utf-8").read()
    m = re.search(r"```json\s*\n(.*?)\n```", txt, re.S)
    if not m:
        sys.exit(f"FATAL {path}: no ```json block")
    d = json.loads(m.group(1))
    bad = set(d) - PROFILE_KEYS
    if bad:
        sys.exit(f"FATAL {path}: unknown keys {sorted(bad)}; allowed {sorted(PROFILE_KEYS)}")
    return d


def load_accepted(profile=None):
    rows = (profile or {}).get("accepted") or []
    return [r for r in rows if isinstance(r, dict) and str(r.get("reason", "")).strip()]


def is_accepted(sec_id, f, accepted):
    for a in accepted:
        if not str(a.get("reason", "")).strip():
            continue                                  # no reason, not accepted
        if a.get("section") not in ("*", sec_id):
            continue
        if a.get("rule") != f.get("rule"):
            continue
        if a.get("kind") and a.get("kind") != f.get("kind"):
            continue
        return True
    return False


def load(out_dir):
    p = os.path.join(out_dir, "sections.json")
    d = json.load(open(p))
    return d["sections"] if isinstance(d, dict) else d


def evaluate(secs, accepted):
    """returns list of (section row, open findings, accepted findings)"""
    out = []
    for s in secs:
        op, ac = [], []
        for f in s.get("findings", []):
            (ac if is_accepted(s.get("id"), f, accepted) else op).append(f)
        out.append((s, op, ac))
    return out


def worst(fs):
    fs = sorted(fs, key=lambda f: ORDER.index(f["rule"]) if f.get("rule") in ORDER else 99)
    return fs[0] if fs else None


def table(rows):
    lines = ["| 🧩 Section | 🔢 Findings | ⚠️ Worst finding | 🖼️ Picture |", "|---|---|---|---|"]
    for s, op, ac in rows:
        w = worst(op)
        if w:
            wt = f"{EMOJI.get(w['rule'], '❓')} {w['rule']} {w.get('kind', '').replace('_', ' ') or RULE_WORD.get(w['rule'], '')}: {w['reason']}"
        elif ac:
            wt = "✅ all findings accepted with a reason"
        else:
            wt = "✅ none"
        kinds = ", ".join(sorted({f.get("rule", "?") + " " + f.get("kind", "") for f in op}, key=lambda x: ORDER.index(x[:2]) if x[:2] in ORDER else 99))
        n = f"{'🔴' if op else '🟢'} {len(op)}" + (f": {kinds}" if kinds else "") + (f" (+{len(ac)} accepted)" if ac else "")
        lines.append(f"| 📌 {s.get('id')}: {s.get('title', '')[:40]} | {n} | {wt} | 🖼️ {s.get('png') or '(page level)'} |")
    return "\n".join(lines)


def width_of(out_dir):
    try:
        d = json.load(open(os.path.join(out_dir, "sections.json")))
        return int(d["viewport"][0]) if isinstance(d, dict) and d.get("viewport") else 1440
    except (OSError, ValueError, KeyError, TypeError):
        return 1440


def record_digest(out_dir):
    """called when the folder has no open finding: stores the layout digest of the page that was shot, so g41 can tell a numbers-only rebuild from a layout change"""
    try:
        d = json.load(open(os.path.join(out_dir, "sections.json")))
        page = os.path.join(d["site"], d.get("page") or "index.html")
        sys.path.insert(0, HERE)
        import layout_digest
        dg = layout_digest.digest(open(page, encoding="utf-8", errors="replace").read())
    except (OSError, ValueError, KeyError, TypeError, ImportError) as e:
        print(f"layout digest not recorded: {type(e).__name__}: {str(e)[:120]}")
        return None
    dg.update(page=page, width=width_of(out_dir), recorded=time.strftime("%Y-%m-%d %H:%M:%S %Z"))
    tmp = os.path.join(out_dir, "layout_digest.json.tmp")
    json.dump(dg, open(tmp, "w"), indent=1)
    os.replace(tmp, os.path.join(out_dir, "layout_digest.json"))
    return dg


def run(out_dir, record=True, profile_path=None):
    try:
        secs = load(out_dir)
    except (OSError, ValueError, KeyError) as e:
        print(f"❌ cannot read {out_dir}/sections.json: {e}")
        return 2
    prof = profile_path or find_profile(out_dir, os.getcwd())
    rows = evaluate(secs, load_accepted(load_profile(prof)))
    print(table(rows))
    n_open = sum(len(op) for _, op, _ in rows)
    n_acc = sum(len(ac) for _, _, ac in rows)
    print("\n🧒 One row per picture: red means a rule found a problem a reader would see, green means none.")
    print(f"👀 layer 1: sections {len(rows)}, findings open {n_open}, accepted {n_acc}, window {width_of(out_dir)} px wide")
    if not n_open and record:
        dg = record_digest(out_dir)
        if dg:
            print(f"🧬 layout digest {dg['sha']} recorded in {os.path.join(out_dir, 'layout_digest.json')}")
    return 1 if n_open else 0


# ---------------- selftest ----------------
CSS = "<style>body{margin:0;font:16px Arial;background:#fff;color:#111}section{padding:10px 20px}table{border-collapse:collapse}td,th{border:1px solid #888;padding:4px 8px}</style>"
FIX = {
    "clean": ("clean", "<section id='clean'><h2>Clean section</h2><p>Model A passed 3 of 5 steps on run 1.</p><table><tr><th>Item</th><th>Steps</th></tr><tr><td>C1</td><td>3</td></tr></table></section>", []),
    "overlap": ("overlap", "<section id='overlap'><h2>Overlap</h2><div style='position:relative;height:60px'><span style='position:absolute;left:20px;top:10px;font-size:20px'>Model two high passed</span><span style='position:absolute;left:60px;top:14px;font-size:20px'>start zero result</span></div></section>", ["L1"]),
    "spill3": ("spill3", "<section id='spill3'><h2>Three screens</h2><div style='height:2700px;background:#eef'>tall block</div></section>", ["L2"]),
    "small9": ("small9", "<section id='small9'><h2>Small label</h2><p style='font-size:9px'>tiny label that nobody can read</p></section>", ["L3"]),
    "dupchips": ("dupchips", "<section id='dupchips'><aside><h3>Group</h3><div><button>A</button><button>B</button><button>C3</button><button>C4</button></div><h3>Model</h3><div><button>Model two</button><button>Model three</button></div></aside><div><b>Chores</b> <button>All</button><button>A</button><button>B</button><button>C3</button> <b>Models</b> <button>Model two</button><button>Model four</button><button>Model three</button></div></section>", ["L5"]),
    "sentencebar": ("sentencebar", "<section id='sentencebar'><h2>Bars</h2><table><tr><th>Item</th><th>Status</th></tr><tr><td>C3</td><td>proven, walks queue after T10</td></tr><tr><td>C1</td><td>2/5 $0.95</td></tr></table><svg width='500' height='100' viewBox='0 0 500 100'><rect x='10' y='10' width='100' height='20'><title>T3: proven, walks queue after T10</title></rect><text x='120' y='25'>10</text><rect x='10' y='40' width='20' height='20'><title>T1: 2/5 $0.95</title></rect><text x='40' y='55'>2</text></svg></section>", ["L6"]),
    "labelbar": ("labelbar", "<section id='labelbar'><h2>Label bars</h2><table><tr><th>Model</th><th>Calls</th></tr><tr><td>Model one high</td><td>75</td></tr><tr><td>Model two</td><td>40</td></tr></table><svg width='500' height='100' viewBox='0 0 500 100'><rect x='10' y='10' width='100' height='20'><title>Model one high: 75 calls</title></rect><text x='120' y='25'>75</text></svg></section>", []),
    "labelcol": ("labelcol", "<section id='labelcol'><h2>Name in a data column</h2><table><tr><th>Model</th><th>Mean</th><th>Separate from</th></tr><tr><td>Model two</td><td>1.2</td><td>Model one high</td></tr></table><svg width='500' height='100' viewBox='0 0 500 100'><rect x='10' y='10' width='100' height='20'><title>Model one high: 0.70, bootstrap 95% 0.45 to 0.95</title></rect><text x='120' y='25'>0.7</text></svg></section>", []),
    "utc": ("utc", "<section id='utc'><h2>Clock</h2><p>Read at 2026-11-15 21:40 UTC from the logs.</p></section>", ["L7"]),
    "widetable": ("widetable", "<section id='widetable'><h2>Wide table</h2><div style='width:600px;overflow:auto'><table><tr>" + "".join(f"<th style='min-width:200px'>col {i}</th>" for i in range(8)) + "</tr><tr>" + "".join("<td>x</td>" for _ in range(8)) + "</tr></table></div></section>", ["L1"]),
    "sideways": ("sideways", "<section id='sideways'><h2>Sideways</h2><div style='width:2200px;white-space:nowrap'>this line is far too wide for a 1440 pixel screen and runs past the right edge of the window</div><span style='position:absolute;left:1500px;top:40px'>off screen</span></section>", ["L8"]),
    "box400": ("box400", "<section id='box400'><h2>Box at 400</h2><div style='width:520px;border:1px solid #888;padding:4px'>a bordered box wider than a phone</div></section>", ["L8"], 400),
    "box1440_clean": ("box1440_clean", "<section id='box1440_clean'><h2>Same box at 1440</h2><div style='width:520px;border:1px solid #888;padding:4px'>a bordered box wider than a phone</div></section>", [], 1440),
    "dump": ("dump", "<section id='dump'><h2>Dump</h2><p>" + ("word " * 300) + "</p></section>", ["L4"]),
}


def selftest():
    tmp = tempfile.mkdtemp(prefix="lah_selftest_")
    site = os.path.join(tmp, "site")
    os.makedirs(site)
    body = "".join(v[1] for v in FIX.values())
    # one page per fixture so a finding cannot leak between fixtures
    ok = 0
    total = 0
    results = []
    for name, fx in FIX.items():
        _, html, want = fx[:3]
        wid = fx[3] if len(fx) > 3 else 1440
        d = os.path.join(site, name)
        os.makedirs(d)
        open(os.path.join(d, "index.html"), "w").write(f"<!doctype html><html><head><meta charset='utf-8'>{CSS}</head><body>{html}</body></html>")
        out = os.path.join(tmp, "out_" + name)
        r = subprocess.run(["bash", os.path.join(HERE, "shoot.sh"), d, out, "--tab", "body", "--width", str(wid)], capture_output=True, text=True, timeout=170)
        total += 1
        if r.returncode != 0 or not os.path.exists(os.path.join(out, "sections.json")):
            results.append(f"❌ {name}: shoot failed rc={r.returncode} {r.stderr.strip()[-200:]}")
            continue
        secs = load(out)
        got = sorted({f["rule"] for s in secs for f in s.get("findings", [])})
        if want:
            good = all(w in got for w in want)
            results.append(("✅" if good else "❌") + f" {name}: expected {want} got {got}")
        else:
            good = not got
            results.append(("✅" if good else "❌") + f" {name}: expected clean got {got}")
        ok += 1 if good else 0
    # accepted-list logic
    total += 1
    secs = [{"id": "x", "title": "t", "png": "a.png", "findings": [{"rule": "L3", "kind": "small_text", "reason": "r"}]}]
    a1 = evaluate(secs, [{"section": "x", "rule": "L3", "reason": "measured: axis ticks of a third-party plot"}])
    a2 = evaluate(secs, [{"section": "x", "rule": "L3", "reason": ""}])
    good = (len(a1[0][1]) == 0 and len(a2[0][1]) == 1) or False
    results.append(("✅" if good else "❌") + " profile accepted list: a finding with a reason is accepted, one without a reason stays open")
    ok += 1 if good else 0
    print("\n".join(results))
    print(f"selftest {ok} of {total} pass (fixtures in {tmp})")
    return 0 if ok == total else 1


def _arg(flag):
    a = sys.argv
    return a[a.index(flag) + 1] if flag in a and a.index(flag) + 1 < len(a) else None


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--selftest":
        sys.exit(selftest())
    if len(sys.argv) >= 2 and sys.argv[1] == "--profile-shoot-args":
        prof = load_profile(find_profile(sys.argv[2] if len(sys.argv) > 2 else "."))
        print("\n".join(str(x) for x in prof.get("shoot_args") or []))
        sys.exit(0)
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(run(sys.argv[1], record="--no-record" not in sys.argv, profile_path=_arg("--profile")))
