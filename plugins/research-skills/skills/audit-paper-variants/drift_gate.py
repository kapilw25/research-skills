#!/usr/bin/env python3
"""drift_gate.py: a venue draft that pulls shared text from ../common/ may not keep its own copy of it. Refuses (exit 1):
  D1 a file in the draft folder whose path also exists in common/ (a stale copy that would shadow or drift from the shared one);
  D2 a paragraph of 40+ words in the draft's own .tex files that is identical to a paragraph in common/ (pasted instead of \\input).
Drafts that do not \\input anything from ../common/ are not migrated yet and pass with a note.
Usage: python3 -I drift_gate.py <draft folder>      python3 -I drift_gate.py --selftest"""
import os, re, sys, tempfile


def paras(path):
    t = open(path, encoding="utf-8", errors="replace").read()
    return {re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", t) if len(p.split()) >= 40}


def check(draft):
    common = os.path.join(os.path.dirname(os.path.abspath(draft)), "common")
    main = os.path.join(draft, "0_main.tex")
    if not os.path.exists(main) or "../common/" not in open(main, encoding="utf-8").read():
        return [], "not migrated to common/ (no \\input{../common/...}); nothing to check"
    out, shared = [], []
    for root, _, files in os.walk(common):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), common)
            shared.append(rel)
            if os.path.exists(os.path.join(draft, rel)):
                out.append(f"D1 stale copy: {draft}/{rel} also exists in common/")
    cp = set()
    for rel in shared:
        if rel.endswith(".tex"):
            cp |= paras(os.path.join(common, rel))
    for root, _, files in os.walk(draft):
        for f in files:
            if f.endswith(".tex") and f != "0_main.tex":
                p = os.path.join(root, f)
                for para in paras(p) & cp:
                    out.append(f"D2 pasted shared paragraph in {p}: \"{para[:80]}\"")
    return out, f"{len(shared)} shared files checked"


def selftest():
    ok = 0
    with tempfile.TemporaryDirectory() as t:
        c = os.path.join(t, "common", "sec")
        os.makedirs(c)
        d = os.path.join(t, "v9_X")
        os.makedirs(os.path.join(d, "sec"))
        para = " ".join(["word"] * 45)
        open(os.path.join(c, "2_benchmark.tex"), "w").write(para + "\n")
        open(os.path.join(d, "0_main.tex"), "w").write("\\input{../common/sec/2_benchmark}\n")
        f, _ = check(d)
        ok += f == []                                              # a clean migrated draft passes
        open(os.path.join(d, "sec", "2_benchmark.tex"), "w").write("old copy\n")
        f, _ = check(d)
        ok += any(x.startswith("D1") for x in f)                   # a stale copy is refused
        os.remove(os.path.join(d, "sec", "2_benchmark.tex"))
        open(os.path.join(d, "sec", "1_intro.tex"), "w").write(para + "\n")
        f, _ = check(d)
        ok += any(x.startswith("D2") for x in f)                   # a pasted paragraph is refused
    print(f"drift_gate selftest {ok} of 3")
    return 0 if ok == 3 else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"]:
        sys.exit(selftest())
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    f, note = check(sys.argv[1].rstrip("/"))
    for x in f:
        print("  " + x)
    print(f"drift_gate: {'FAIL' if f else 'PASS'} {sys.argv[1]} ({note})")
    sys.exit(1 if f else 0)
