"""naming-prefix check: files whose name holds a kind word anywhere but first, run folders without their pattern, shared version prefixes.

    python3 check_prefix.py [--root DIR] <folder> [<folder> ...]   a kind word (log, jobs, plan ...) that is not first -> listed, exit 1
    python3 check_prefix.py [--root DIR] --runs <runs folder>      run folders that do not match the profile's run_pattern
    python3 check_prefix.py [--root DIR] --notes <notes folder>    one vNN version prefix names one file, or its siblings are lettered vNN_a_, vNN_b_
    python3 check_prefix.py --selftest

Project facts: .claude/skill-profiles/naming-prefix.md (first ```json block; root = --root, else CLAUDE_PROJECT_DIR, else the working folder).
Keys (unknown keys are refused): kinds (default log, jobs, plan, audit, sheet, run, tracker), skip_dirs (default legacy),
number_schemes (regexes of prefixes that come first, default ^(v\\d+|p\\d+|\\d+)_), run_pattern (regex every run folder must match;
without it --runs refuses), run_skip (default legacy, episodes), run_name (the prefix's name for messages, e.g. dayNN_), run_hint (where the rule is written).
Standard library only; run with python3 -I.
"""
import collections
import json
import os
import re
import sys

KEYS = {"kinds", "skip_dirs", "number_schemes", "run_pattern", "run_skip", "run_hint", "run_name"}


def load_profile(root):
    p = os.path.join(root, ".claude", "skill-profiles", "naming-prefix.md")
    if not os.path.exists(p):
        return {}
    m = re.search(r"```json\s*\n(.*?)\n```", open(p, encoding="utf-8").read(), re.S)
    if not m:
        raise SystemExit(f"profile {p}: no ```json block")
    data = json.loads(m.group(1))
    bad = set(data) - KEYS
    if bad:
        raise SystemExit(f"profile {p}: unknown keys {sorted(bad)}; allowed: {sorted(KEYS)}")
    return data


def root_dir(argv):
    if "--root" in argv and argv.index("--root") + 1 < len(argv):
        return os.path.abspath(argv[argv.index("--root") + 1])
    return os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def runs(root, prof):
    pat = prof.get("run_pattern")
    if not pat:
        print("--runs needs run_pattern in .claude/skill-profiles/naming-prefix.md"); return 2
    skip = prof.get("run_skip", ["legacy", "episodes"])
    bad = [n for n in sorted(os.listdir(root)) if os.path.isdir(os.path.join(root, n)) and n not in skip and not re.match(pat, n)]
    for n in bad:
        print(f"{os.path.join(root, n)}: run folder without {prof.get('run_name', 'its prefix')} ({prof.get('run_hint', pat)})")
    print(f"OK: every run folder starts with {prof.get('run_name', pat)}" if not bad else f"{len(bad)} run folder(s) to rename")
    return 1 if bad else 0


def notes(root, prof):
    """every vNN version prefix names one file, or its siblings carry vNN_a_, vNN_b_ ... (legacy/ counts too, so a number is never reused)"""
    groups = collections.defaultdict(list)
    leg = os.path.join(root, "legacy")
    names = os.listdir(root) + (os.listdir(leg) if os.path.isdir(leg) else [])
    for n in sorted(names):
        m = re.match(r"^(v\d+)(?:_([a-z])_|([a-z])_|_)", n)
        if m:
            groups[m.group(1)].append((n, m.group(2) or m.group(3)))
    bad = 0
    for v, items in groups.items():
        letters = [l for _, l in items]
        if len(items) > 1 and (None in letters or len(set(letters)) < len(letters)):
            bad += 1
            print(f"{v}: {len(items)} files share the prefix without unique letters: " + ", ".join(n for n, _ in items))
    print(f"{len(groups)} version prefixes checked, {bad} shared")
    return 1 if bad else 0


def kinds_first(folders, prof):
    kinds = tuple(prof.get("kinds", ("log", "jobs", "plan", "audit", "sheet", "run", "tracker")))
    skip = set(prof.get("skip_dirs", ["legacy"]))
    schemes = [re.compile(s) for s in prof.get("number_schemes", [r"^(v\d+|p\d+|\d+)_"])]
    hits = 0
    for root in folders:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in skip and not x.startswith(".")]
            for n in files + dirs:
                stem = os.path.splitext(n)[0]
                if any(s.match(stem) for s in schemes):
                    continue                              # a number scheme comes first
                parts = re.split(r"[_\-]", stem.lower())
                for k in kinds:
                    if k in parts[1:] and parts[0] != k:
                        rest = [p for p in parts if p != k]
                        print(f"{os.path.join(d, n)}: kind '{k}' not first -> {k}_{'_'.join(rest)}{os.path.splitext(n)[1]}")
                        hits += 1
                        break
    print("OK: every kind word comes first" if not hits else f"{hits} name(s) to fix")
    return 1 if hits else 0


def selftest():
    import tempfile
    n_ok = n = 0
    with tempfile.TemporaryDirectory() as d:
        for sub in ("a/legacy", "a/v1_x", "r/day01_a", "r/oops", "r/legacy", "n"):
            os.makedirs(os.path.join(d, sub))
        for f in ("a/hourly_log.md", "a/log_ok.md", "a/legacy/x_log.md", "n/v7_a_x.md", "n/v7_b_y.md", "n/v8_x.md", "n/v8_y.md"):
            open(os.path.join(d, f), "w").close()
        out = {}
        cases = [("kind not first is flagged", lambda: kinds_first([os.path.join(d, "a")], {}), 1),
                 ("legacy and number schemes skipped", lambda: kinds_first([os.path.join(d, "a", "v1_x")], {}), 0),
                 ("runs without pattern refuse", lambda: runs(os.path.join(d, "r"), {}), 2),
                 ("run folder off pattern flagged", lambda: runs(os.path.join(d, "r"), {"run_pattern": r"^day\d{2}_"}), 1),
                 ("lettered siblings pass, shared prefix fails", lambda: notes(os.path.join(d, "n"), {}), 1)]
        for name, fn, want in cases:
            import io, contextlib
            with contextlib.redirect_stdout(io.StringIO()):
                got = fn()
            n += 1; n_ok += got == want
            print(("PASS " if got == want else "FAIL ") + name)
    print(f"check_prefix selftest {n_ok} of {n}")
    return 0 if n_ok == n else 1


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        sys.exit(selftest())
    root = root_dir(argv)
    if "--root" in argv:
        i = argv.index("--root"); del argv[i:i + 2]
    prof = load_profile(root)
    if argv[:1] == ["--runs"]:
        sys.exit(runs(argv[1], prof))
    if argv[:1] == ["--notes"]:
        sys.exit(notes(argv[1], prof))
    sys.exit(kinds_first(argv or ["."], prof))


if __name__ == "__main__":
    main()
