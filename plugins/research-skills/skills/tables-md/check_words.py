"""check_words: table cells in owner-read markdown stay short (default 15 words a cell).

    python3 check_words.py [--root DIR] FILE.md [...]   every table cell over the limit -> listed, exit 1
    python3 check_words.py [--root DIR] --stop          Stop hook: checks the files the profile names that were edited in the last N min
    python3 check_words.py --selftest

Link targets do not count, the link text does. A file may set `<!-- words: max=N -->`. The --stop mode reads JSON from stdin and, when a
cell is too long, prints {"decision": "block", "reason": ...} once per turn (a repeated stop_hook_active passes).
Project facts: .claude/skill-profiles/tables-md.md (first ```json block of it; root = --root, else CLAUDE_PROJECT_DIR, else the
working folder). Keys: words_max (15), words_globs (["notes/*.md", "README.md"]), words_skip_prefixes (["log_"]), words_skip_dirs
(["/legacy/"]), words_recent_minutes (20), words_block_reason (the first line of the block message). Unknown keys are refused.
Standard library only; run with python3 -I.
"""
import glob, json, os, re, sys, time

KEYS = {"path_dirs", "metric_words", "max_cols", "max_cell", "max_row", "max_score_rows", "scoreboard", "price_tags", "price_mark",
        "words_max", "words_globs", "words_skip_prefixes", "words_skip_dirs", "words_recent_minutes", "words_block_reason",
        "html_views", "audit_agent"}


def root_dir():
    a = sys.argv
    if "--root" in a and a.index("--root") + 1 < len(a):
        return os.path.abspath(a[a.index("--root") + 1])
    return os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def profile(root):
    p = os.path.join(root, ".claude", "skill-profiles", "tables-md.md")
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


ROOT = root_dir()
PROF = profile(ROOT)
MAX_WORDS = PROF.get("words_max", 15)


def cells_over(path, default=None):
    txt = open(path, encoding="utf-8").read(); m = re.search(r"<!--\s*words:\s*max=(\d+)\s*-->", txt)
    lim = int(m.group(1)) if m else (default or MAX_WORDS); bad = []
    for i, line in enumerate(txt.split("\n"), 1):
        if not line.startswith("|") or set(line) <= set("|-: "): continue
        for c in line.strip().strip("|").split("|"):
            words = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", c).split()
            if len(words) > lim: bad.append((i, len(words), lim, c.strip()[:70]))
    return bad


def recent_md(minutes=None):
    minutes = minutes or PROF.get("words_recent_minutes", 20)
    now = time.time(); out = []
    for p in PROF.get("words_globs", ["notes/*.md", "README.md"]):
        for f in glob.glob(os.path.join(ROOT, p), recursive=True):
            if now - os.path.getmtime(f) < minutes * 60: out.append(f)
    return sorted(set(out))


def stop():
    try: hook = json.load(sys.stdin)
    except Exception: hook = {}
    if hook.get("stop_hook_active"): sys.exit(0)          # one block per turn, no loop
    skip_p, skip_d = PROF.get("words_skip_prefixes", ["log_"]), PROF.get("words_skip_dirs", ["/legacy/"])
    files = [f for f in recent_md() if not os.path.basename(f).startswith(tuple(skip_p)) and not any(d in f for d in skip_d)]
    bad = {f: cells_over(f) for f in files}; bad = {f: b for f, b in bad.items() if b}
    if bad:
        lines = [f"{os.path.relpath(f, ROOT)}:{i}: {n} words (max {lim}): {c}" for f, b in bad.items() for i, n, lim, c in b[:8]]
        head = PROF.get("words_block_reason", f"Verbosity check (max {MAX_WORDS} words per table cell): shorten these cells in the files you just edited, then stop.")
        print(json.dumps({"decision": "block", "reason": head + "\n" + "\n".join(lines)}))
    sys.exit(0)


def selftest():
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "notes")); f = os.path.join(d, "notes", "a.md")
        open(f, "w").write("| a | b |\n|---|---|\n| " + "w " * 20 + "| [two words](http://x/y/z/w/v) |\n")
        short = os.path.join(d, "notes", "b.md"); open(short, "w").write("| a |\n|---|\n| few words |\n")
        me = os.path.abspath(__file__); env = dict(os.environ, CLAUDE_PROJECT_DIR=d)
        run = lambda *a, inp="{}": subprocess.run([sys.executable, "-I", me, *a], input=inp, capture_output=True, text=True, env=env)
        r1, r2, r3 = run(f), run(short), run("--stop")
        r4 = run("--stop", inp='{"stop_hook_active": true}')
        open(f, "w").write("<!-- words: max=30 -->\n" + open(f).read()); r5 = run(f)
        cases = [("long cell fails", r1.returncode == 1), ("short cell passes", r2.returncode == 0),
                 ("stop hook blocks once", '"decision": "block"' in r3.stdout and r3.returncode == 0),
                 ("stop_hook_active passes", r4.stdout == "" and r4.returncode == 0), ("page limit comment raises it", r5.returncode == 0)]
    for n, ok in cases: print(("PASS " if ok else "FAIL ") + n)
    print(f"check_words selftest {sum(ok for _, ok in cases)} of {len(cases)}")
    sys.exit(0 if all(ok for _, ok in cases) else 1)


def main():
    a = sys.argv[1:]
    if "--selftest" in a: selftest()
    if "--root" in a: i = a.index("--root"); del a[i:i + 2]
    if a[:1] == ["--stop"]: stop()
    bad = 0
    for f in a:
        for i, n, lim, c in cells_over(f):
            print(f"{f}:{i}: {n} words (max {lim}): {c}"); bad += 1
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
