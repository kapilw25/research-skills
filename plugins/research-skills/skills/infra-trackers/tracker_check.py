#!/usr/bin/env python3
"""tracker_check.py: apply the infra-trackers alert rules to a canary log, an MFU log or a list of memory caps (standard library, no network).

  python3 -I tracker_check.py canary canary.jsonl [--profile P] [--root R]
  python3 -I tracker_check.py mfu mfu.jsonl [--profile P] [--root R]
  python3 -I tracker_check.py caps 0.40 0.30 0.20 [--profile P] [--root R]
  python3 -I tracker_check.py show [--profile P] [--root R]         the thresholds in force
  python3 -I tracker_check.py --selftest

Rows: canary {"step", "stage": "copy"|"graded", "acc", "repeat", "parse_fail", "dev_loss"} with fractions in 0..1; the first row is step 0
and the run's own baseline. mfu {"t", "job", "mfu"} with mfu as a fraction. Exit 0 = no alert, 1 = an alert, 2 = bad input or profile.
Verdicts: STOP (a graded stage with two alerts in a row), REPORT (an alert in a copy stage, or a first alert in a graded stage).
Profile: .claude/skill-profiles/infra-trackers.md (one ```json block), found above --root or the current folder; unknown keys are refused.
"""
import json, os, re, sys, tempfile

DEFAULTS = {"mfu_target": 0.50, "busy_floor": 85, "mem_ceiling": 0.95, "repeat_pct": 2.0, "parse_points": 5.0, "acc_points": 10.0,
            "low_mfu_ratio": 0.70, "mfu_first_n": 20, "mfu_window": 20, "oom_cap": 0.84, "done_where": "", "trackers": {}}


def find_profile(start):
    d = os.path.abspath(start)
    while True:
        p = os.path.join(d, ".claude", "skill-profiles", "infra-trackers.md")
        if os.path.isfile(p): return p
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)


def load_profile(path):
    cfg = dict(DEFAULTS)
    if not path: return cfg
    m = re.search(r"```json\n(.*?)```", open(path, encoding="utf-8").read(), re.S)
    if not m: raise SystemExit(f"{path}: no ```json block")
    j = json.loads(m.group(1)); bad = set(j) - set(DEFAULTS)
    if bad: raise SystemExit(f"{path}: unknown keys {sorted(bad)}")
    cfg.update(j)
    return cfg


def rows_of(path):
    out = []
    for n, ln in enumerate(open(path, encoding="utf-8"), 1):
        if ln.strip():
            try: out.append(json.loads(ln))
            except ValueError: raise SystemExit(f"{path}:{n}: not JSON")
    return out


def canary_alerts(rows, C):
    """One finding per (row, kind). Baseline = rows[0]. Returns [(step, stage, kind, text)]."""
    if not rows: return []
    b = rows[0]; out = []
    for r in rows[1:]:
        s, st = r.get("step"), r.get("stage", "graded")
        if r.get("repeat", 0) * 100 > C["repeat_pct"]: out.append((s, st, "repeat", f"repeat {r['repeat'] * 100:.1f}% > {C['repeat_pct']}%"))
        if (r.get("parse_fail", 0) - b.get("parse_fail", 0)) * 100 >= C["parse_points"] - 1e-9:
            out.append((s, st, "parse", f"parse_fail {r['parse_fail'] * 100:.1f}% is {(r['parse_fail'] - b.get('parse_fail', 0)) * 100:.1f} points above step 0"))
        if (b.get("acc", 0) - r.get("acc", 0)) * 100 >= C["acc_points"] - 1e-9:
            out.append((s, st, "acc", f"acc {r['acc'] * 100:.1f}% is {(b['acc'] - r['acc']) * 100:.1f} points below step 0"))
    return out


def canary_verdict(rows, C):
    found = canary_alerts(rows, C)
    if not found: return "OK", found
    by_step = {}
    for s, st, k, t in found: by_step.setdefault((s, st), []).append(t)
    graded = [s for (s, st) in by_step if st == "graded"]
    steps = [r.get("step") for r in rows[1:] if r.get("stage", "graded") == "graded"]
    alerted = [s in graded for s in steps]
    two = any(a and b for a, b in zip(alerted, alerted[1:]))
    return ("STOP" if two else "REPORT"), found


def mfu_verdict(rows, C):
    v = [r["mfu"] for r in rows if isinstance(r.get("mfu"), (int, float))]
    if len(v) < C["mfu_first_n"] + 1: return "OK", f"{len(v)} values, need more than {C['mfu_first_n']} to judge"
    first = sum(v[:C["mfu_first_n"]]) / C["mfu_first_n"]; w = v[-C["mfu_window"]:]; now = sum(w) / len(w)
    note = f"last {len(w)} mean {now * 100:.1f}% vs first {C['mfu_first_n']} mean {first * 100:.1f}% (target {C['mfu_target'] * 100:.0f}%)"
    return ("LOW_MFU" if now < C["low_mfu_ratio"] * first else "OK"), note


def caps_verdict(caps, C):
    t = sum(caps)
    return ("HIGH_MEM" if t > C["mem_ceiling"] + 1e-9 else "OK"), f"caps total {t * 100:.0f}% (ceiling {C['mem_ceiling'] * 100:.0f}%)"


def selftest():
    ok = fail = 0

    def check(name, cond):
        nonlocal ok, fail
        ok += bool(cond); fail += (not cond); print(("PASS " if cond else "FAIL ") + name)
    C = dict(DEFAULTS)
    base = {"step": 0, "stage": "graded", "acc": 0.60, "repeat": 0.0, "parse_fail": 0.01, "dev_loss": 0.7}
    good = [base, {**base, "step": 25, "acc": 0.62}, {**base, "step": 50, "acc": 0.63}]
    check("healthy canary: OK", canary_verdict(good, C)[0] == "OK")
    rep = good + [{**base, "step": 75, "repeat": 0.05}]
    check("repeats above 2% in a graded stage: REPORT on the first alert", canary_verdict(rep, C)[0] == "REPORT")
    rep2 = rep + [{**base, "step": 100, "repeat": 0.08}]
    check("two graded alerts in a row: STOP", canary_verdict(rep2, C)[0] == "STOP")
    gap = rep + [{**base, "step": 100}, {**base, "step": 125, "repeat": 0.08}]
    check("two alerts with a clean check between them: REPORT", canary_verdict(gap, C)[0] == "REPORT")
    cp = [base, {**base, "step": 500, "stage": "copy", "repeat": 0.09}, {**base, "step": 1000, "stage": "copy", "repeat": 0.09}]
    check("alerts in a copy stage never stop: REPORT", canary_verdict(cp, C)[0] == "REPORT")
    check("parse failures 5 points above step 0 alert", canary_verdict([base, {**base, "step": 25, "parse_fail": 0.06}], C)[0] == "REPORT")
    check("parse failures 4 points above do not", canary_verdict([base, {**base, "step": 25, "parse_fail": 0.05}], C)[0] == "OK")
    check("accuracy 10 points below step 0 alerts", canary_verdict([base, {**base, "step": 25, "acc": 0.50}], C)[0] == "REPORT")
    check("accuracy 9 points below does not", canary_verdict([base, {**base, "step": 25, "acc": 0.51}], C)[0] == "OK")
    rows = [{"t": i, "job": "a", "mfu": 0.20} for i in range(20)] + [{"t": 20 + i, "job": "a", "mfu": 0.10} for i in range(20)]
    check("MFU under 70% of its first 20 values: LOW_MFU", mfu_verdict(rows, C)[0] == "LOW_MFU")
    check("MFU steady: OK", mfu_verdict([{"mfu": 0.2}] * 45, C)[0] == "OK")
    check("too few MFU values: OK with a note", mfu_verdict([{"mfu": 0.2}] * 5, C)[0] == "OK")
    check("caps 0.40+0.30+0.25 are at the ceiling: OK", caps_verdict([0.40, 0.30, 0.25], C)[0] == "OK")
    check("caps 0.40+0.35+0.25 pass the ceiling: HIGH_MEM", caps_verdict([0.40, 0.35, 0.25], C)[0] == "HIGH_MEM")
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, ".claude", "skill-profiles"))
        p = os.path.join(d, ".claude", "skill-profiles", "infra-trackers.md")
        open(p, "w").write('```json\n{"repeat_pct": 10, "done_where": "the results page"}\n```\n')
        P = load_profile(find_profile(d))
        check("profile overrides a threshold", P["repeat_pct"] == 10 and canary_verdict(rep, P)[0] == "OK")
        open(p, "w").write('```json\n{"repeat_pcts": 10}\n```\n')
        try: load_profile(p); check("unknown key refused", False)
        except SystemExit as e: check("unknown key refused", "unknown keys" in str(e))
        jp = os.path.join(d, "c.jsonl"); open(jp, "w").write("\n".join(json.dumps(r) for r in rep) + "\n")
        check("rows_of reads json lines", len(rows_of(jp)) == 4)
    print(f"selftest {ok}/{ok + fail}")
    return 0 if not fail else 1


def main(argv):
    if "--selftest" in argv: return selftest()
    opts = {}
    for k in ("--profile", "--root"):
        if k in argv:
            i = argv.index(k); opts[k] = argv[i + 1]; del argv[i:i + 2]
    pp = opts.get("--profile") or find_profile(opts.get("--root", os.getcwd()))
    try: C = load_profile(pp)
    except SystemExit as e:
        print(e, file=sys.stderr); return 2
    cmd = argv[0] if argv else "show"
    if cmd == "show":
        print(json.dumps(C, indent=1)); return 0
    if cmd == "caps":
        v, note = caps_verdict([float(x) for x in argv[1:]], C); print(v, note); return 0 if v == "OK" else 1
    if cmd in ("canary", "mfu") and len(argv) == 2:
        try: rows = rows_of(argv[1])
        except (OSError, SystemExit) as e:
            print(e, file=sys.stderr); return 2
        if cmd == "mfu":
            v, note = mfu_verdict(rows, C); print(v, note); return 0 if v == "OK" else 1
        v, found = canary_verdict(rows, C)
        for s, st, k, t in found: print(f"step {s} ({st}): {k}: {t}")
        print(v); return 0 if v == "OK" else 1
    print(__doc__, file=sys.stderr); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
