#!/usr/bin/env python3
"""doc_brevity_gate: a Markdown page the owner reads holds only short emoji bullets, tables, pictures and code blocks (hardcoded hook).

Owner, Mon Dec 28 2026, on a judge prompt and a TODO list full of paragraphs: "this mistake is getting repeated again and again FIX? to
STOP you from polluting my documents ... ONLY bullet lines with max 15 words, Tables, VISUALIzations, all with colorful emojies".
Why it kept coming back: quiet mode checks chat replies only; no check ever looked at the files.

  --pre        PreToolUse Bash: git commit (and git_push.sh) is refused while a changed .md block it carries breaks a rule
  FILE.md ...  check whole files by hand (exit 1 on a finding);  --selftest

Rules, for blocks with a changed line: plain text, a bullet, a quote or one table cell has at most 15 words; a heading and a bullet carry
an emoji. Code blocks (text to copy), HTML tags and link targets do not count. Not checked: files written for Claude or kept word for word
(CLAUDE.md, MEMORY.md, AGENTS.md, SKILL.md, anything under .claude/, skills/, legacy/, archive/, feedback/, node_modules/, *_review.md).
A page kept word for word says so in its first 5 lines: <!-- doc-brevity: off --> <!-- why: ... -->
"""
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

MAX = 15
SAVE = re.compile(r"\bgit(?:\s+-[cC]\s+\S+|\s+--\S+)*\s+commit\b|\bgit_push\.sh\b")
SKIP = re.compile(r"(^|/)(CLAUDE|MEMORY|AGENTS|SKILL)\.md$|(^|/)(\.claude|skills|legacy|archive|feedback|node_modules)/|_review\.md$", re.I)
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2300-\u23FF\u2460-\u24FF\u25A0-\u27BF\u2B00-\u2BFF\u20E3]")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def words(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"<[^>]+>|https?://\S+", " ", s)
    return sum(1 for w in s.split() if re.search(r"\w", w))


def blocks(text):
    """(first line, last line, kind, text) of every block outside code"""
    out, cur, fence = [], None, None
    lines = text.split("\n")
    i = 0
    if lines and lines[0].strip() == "---":                      # front matter
        i = next((k for k in range(1, len(lines)) if lines[k].strip() == "---"), 0) + 1
    in_comment = False
    for n in range(i, len(lines)):
        ln, st = lines[n], lines[n].strip()
        m = re.match(r"^\s*(`{3,}|~{3,})", ln)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and st == m.group(1): fence = None
            continue
        if m: fence, cur = m.group(1), None; continue
        if st.startswith("<!--"): in_comment = True
        if in_comment:
            in_comment, cur = "-->" not in st, None; continue
        if not st or re.fullmatch(r"(<[^>]+>\s*)+|[-*_]{3,}", st): cur = None; continue
        if st.startswith("#"): out.append([n + 1, n + 1, "heading", st.lstrip("# ")]); cur = None
        elif st.startswith("|"):
            cur = None
            if not re.fullmatch(r"[|\s:\-]+", st):
                out += [[n + 1, n + 1, "table cell", c] for c in re.split(r"(?<!\\)\|", st.strip("|"))]
        elif BULLET.match(ln): cur = [n + 1, n + 1, "bullet", BULLET.sub("", ln)]; out.append(cur)
        elif cur: cur[1] = n + 1; cur[3] += " " + st.lstrip("> ")
        else: cur = [n + 1, n + 1, "text", st.lstrip("> ")]; out.append(cur)
    return out


def findings(text, changed=None):
    if "<!-- doc-brevity: off -->" in "\n".join(text.split("\n")[:5]): return []
    bad = []
    for a, b, kind, s in blocks(text):
        if changed is not None and not any(a <= c <= b for c in changed): continue
        n = words(s)
        if n > MAX: bad.append(f"line {a}: {kind} of {n} words: {' '.join(s.split())[:70]}")
        elif kind in ("heading", "bullet") and n and not EMOJI.search(s): bad.append(f"line {a}: {kind} without an emoji: {s.strip()[:60]}")
    return bad


def git(root, *a):
    p = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, errors="replace")
    return p.stdout if p.returncode == 0 else ""


def changed_lines(root, rel):
    """changed line numbers against HEAD; None = a new file, check all of it"""
    if not git(root, "ls-tree", "--name-only", "HEAD", "--", rel).strip(): return None
    out = set()
    for a, n in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git(root, "diff", "HEAD", "-U0", "--no-renames", "--", rel), re.M):
        out |= set(range(int(a), int(a) + int(n or 1)))
    return out


def carried(cmd, cwd):
    """changed .md files that this commit takes: staged, or added by the same command"""
    cmd = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n\1\b", " ", cmd, flags=re.S)      # the commit message is not a command
    here, out = Path(cwd), {}
    for name, val in re.findall(r"(?:^|[\s;&|])([A-Za-z_]\w*)=([^\s;&|$`\"']+)", cmd): cmd = cmd.replace("${%s}" % name, val).replace("$" + name, val)
    for seg in re.split(r"&&|\|\||[;|\n]", cmd):
        try: w = shlex.split(seg)
        except ValueError: w = seg.split()
        if not w: continue
        if w[0] == "cd" and len(w) > 1: here = (here / os.path.expanduser(w[1])).resolve(); continue
        at = (here / w[w.index("-C") + 1]).resolve() if "-C" in w[:-1] else here
        verb = next((v for v in w[1:] if v in ("add", "commit", "mv")), "") if w[0] == "git" else ("all" if "git_push.sh" in seg else "")
        if not verb or not at.is_dir(): continue
        root = git(at, "rev-parse", "--show-toplevel").strip()
        if not root: continue
        dirty = [p for p in git(root, "status", "--porcelain", "-z", "-uall", "--no-renames").split("\0") if p[3:].endswith(".md") and "D" not in p[:2]]
        args = w[w.index(verb) + 1:] if verb in w else []
        every = verb == "all" or any(x in ("-A", "--all", ".") for x in args) or (verb == "commit" and any(re.fullmatch(r"-[b-z]*a[a-z]*", x) for x in args))
        tracked = any(x in ("-u", "--update") for x in args)
        named = [os.path.normpath(at / x) for x in args if not x.startswith("-")] if verb == "add" else []
        for p in dirty:
            full = os.path.join(root, p[3:])
            hit = any(full == x or full.startswith(x.rstrip("/") + "/") or Path(full).match(x) for x in named)
            if every or (hit and not (tracked and p[:2] == "??")) or (tracked and not named and p[:2] != "??") or (verb == "commit" and p[0] not in " ?"):
                out[full] = (root, p[3:])
    return out


def pre():
    d = json.load(sys.stdin)
    cmd = (d.get("tool_input") or {}).get("command", "")
    if not SAVE.search(cmd): return 0
    msg = []
    for full, (root, rel) in sorted(carried(cmd, d.get("cwd") or os.getcwd()).items()):
        if SKIP.search(rel): continue
        bad = findings(open(full, encoding="utf-8", errors="replace").read(), changed_lines(root, rel))
        if bad: msg.append(f"{rel}: {len(bad)} finding(s)\n   " + "\n   ".join(bad[:8]))
    if not msg: return 0
    print("doc_brevity_gate: commit refused. Owner rule (Mon Dec 28 2026): a page holds ONLY emoji bullets of at most 15 words, tables with short "
          "cells, pictures and code blocks. No paragraphs, no history of who asked what when.\n - " + "\n - ".join(msg), file=sys.stderr)
    return 2


def selftest():
    long = " ".join(["word"] * 16)
    cases = [("paragraph", long, 1), ("wrapped paragraph", "one two three four five six seven eight\nnine ten a b c d e f g", 1), ("short text", "a short line", 0),
             ("long bullet", "- 🔍 " + long, 1), ("bullet without emoji", "- short one", 1), ("good bullet", "- 🔍 **Diagnostic evaluation** →", 0),
             ("long cell", f"| a | {long} |", 1), ("good table", "| a | b |\n|---|---|\n| 1 | 2 |", 0), ("code block", f"```text\n{long}\n```", 0),
             ("heading without emoji", "## Open papers", 1), ("link target is free", "- 🔗 [paper](https://a.b/c d)", 0), ("picture", f"![{long}](a.png)", 0),
             ("switched off", f"<!-- doc-brevity: off --> <!-- why: quoted -->\n{long}", 0), ("details tag", "<details>\n<summary>📋 rows</summary>\n", 0)]
    ok = 0
    for name, s, want in cases:
        got = len(findings(s)); ok += got == want; print("ok  " if got == want else "FAIL", name, got)
    import tempfile
    t = tempfile.mkdtemp(); g = lambda *a: subprocess.run(["git", "-C", t, "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True)
    g("init", "-q"); Path(t, "old.md").write_text(long + "\n\nfine\n"); g("add", "."); g("commit", "-qm", "x")
    Path(t, "old.md").write_text(long + "\n\nfine too\n"); Path(t, "new.md").write_text(long); Path(t, "CLAUDE.md").write_text(long)
    me = os.path.abspath(__file__)
    run = lambda c: subprocess.run([sys.executable, me, "--pre"], input=json.dumps({"cwd": t, "tool_input": {"command": c}}), capture_output=True, text=True).returncode
    for name, c, want in [("old paragraph left alone", "git add old.md && git commit -m x", 0), ("new page refused", "git add new.md && git commit -F - <<'E'\nm\nE", 2),
                          ("add all refused", "git add -A; git commit -m x", 2), ("Claude's own file", "git add CLAUDE.md && git commit -m x", 0), ("no commit", "git status", 0)]:
        got = run(c); ok += got == want; print("ok  " if got == want else "FAIL", name, got)
    n = len(cases) + 5
    print(f"selftest {ok}/{n}"); return ok != n


def main():
    a = sys.argv[1:]
    if a == ["--selftest"]: return selftest()
    if a == ["--pre"]: return pre()
    if not a: print(__doc__); return 2
    bad = 0
    for f in a:
        for b in findings(open(f, encoding="utf-8").read()): print(f"{f}: {b}"); bad = 1
    return bad


if __name__ == "__main__":
    sys.exit(main())
