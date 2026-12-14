#!/usr/bin/env python3
"""Word check: every word run removed or added between a raw review paste and its formatted copy.
    python3 -I check_review_words.py <raw paste> <formatted .md> [--full]
"""
import argparse
import difflib
import re


def toks(p):
    t = open(p, encoding="utf-8").read()
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)  # md links -> label
    return re.findall(r"\w+", t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("formatted")
    ap.add_argument("--full", action="store_true", help="print whole runs, not the first 160 characters")
    a = ap.parse_args()
    x, y = toks(a.raw), toks(a.formatted)
    cut = None if a.full else 160
    removed = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        removed += i2 - i1
        print(f"{op:8s} REMOVED: {' '.join(x[i1:i2])[:cut]!r}\n         ADDED:   {' '.join(y[j1:j2])[:cut]!r}")
    print(f"{removed} raw words removed in total: read every REMOVED run; only menus, names, affiliations and e-mails may go")


if __name__ == "__main__":
    main()
