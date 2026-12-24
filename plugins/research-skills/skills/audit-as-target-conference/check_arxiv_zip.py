#!/usr/bin/env python3
"""Gate for an arXiv source zip.

arXiv serves the .tex source, not only the PDF. A zip once hid 34 \\todo marks behind an empty macro and kept 66 comment lines,
one naming the paper's submission. This check FAILs (exit 1) on any of:
  - a \\todo{...} use in a .tex file (the empty \\newcommand{\\todo} definition itself is not counted)
  - a comment (unescaped %) carrying text, in any .tex/.sty/.cls file other than the author-kit files named in the profile's arxiv_skip
  - submission words anywhere in .tex text: 'submission draft', 'review mode', 'Submission #', 'under review'
Usage: python3 -I check_arxiv_zip.py <zip or folder> [--skip a.sty,b.cls]    strip mode: check_arxiv_zip.py --strip <folder>  (edits a COPY in place)
The profile (.claude/skill-profiles/audit-as-target-conference.md, key arxiv_skip) lists official author-kit files shipped unchanged.
"""
import json, os, re, sys, tempfile, zipfile

COMMENT = re.compile(r"(?<!\\)%(.*)$")
TODO_USE = re.compile(r"\\todo\{")
TODO_DEF = re.compile(r"\\(?:re)?newcommand\{?\\todo\}?")
SUBMIT = re.compile(r"submission draft|review mode|Submission\s*#|under review", re.I)
SKIP = set()  # official author-kit files shipped unchanged: the profile's arxiv_skip and --skip fill it
SKILL = "audit-as-target-conference"
PROFILE_KEYS = {"conference", "contribution_type", "conferences", "paper_dir", "pdfs", "shots_dir", "tex_globs", "arxiv_skip",
                "reject_reasons", "extra_rules", "judge_files", "project_scripts"}


def profile_skip(start):
    """arxiv_skip from the nearest .claude/skill-profiles/<skill>.md above start or the working directory."""
    for s in (os.path.abspath(start), os.getcwd()):
        d = s
        while True:
            p = os.path.join(d, ".claude", "skill-profiles", SKILL + ".md")
            if os.path.exists(p):
                m = re.search(r"```json\s*\n(.*?)\n```", open(p).read(), re.S)
                if not m: sys.exit(f"FATAL: {p} has no ```json block")
                prof = json.loads(m.group(1)); bad = set(prof) - PROFILE_KEYS
                if bad: sys.exit(f"FATAL {p}: unknown keys {sorted(bad)}; allowed {sorted(PROFILE_KEYS)}")
                return set(prof.get("arxiv_skip", []))
            if os.path.dirname(d) == d: break
            d = os.path.dirname(d)
    return set()


def files(root):
    for d, _, fs in os.walk(root):
        for f in fs:
            if f.endswith((".tex", ".sty", ".cls")): yield os.path.join(d, f)


def check(root):
    todo = com = sub = 0; hits = []
    for p in files(root):
        rel = os.path.relpath(p, root)
        for i, line in enumerate(open(p, errors="replace"), 1):
            if p.endswith(".tex"):
                n = len(TODO_USE.findall(line)) - (1 if TODO_DEF.search(line) else 0)
                if n > 0: todo += n; hits.append(f"TODO    {rel}:{i}")
            if os.path.basename(p) in SKIP: continue
            m = COMMENT.search(line)
            if m and m.group(1).strip():
                com += 1
                if SUBMIT.search(m.group(1)): sub += 1; hits.append(f"SUBMIT  {rel}:{i} (comment)")
            elif p.endswith(".tex") and SUBMIT.search(line): sub += 1; hits.append(f"SUBMIT  {rel}:{i}")
    return todo, com, sub, hits


def strip(root):
    n = 0
    for p in files(root):
        if os.path.basename(p) in SKIP: continue
        out = []
        for line in open(p, errors="replace"):
            m = COMMENT.search(line)
            if not m: out.append(line); continue
            head = line[:m.start()]
            if not head.strip(): n += 1; continue          # full-line comment: drop the line
            if m.group(1).strip(): n += 1
            out.append(head + "%\n")                       # keep the % (it can suppress a space), drop the text
        open(p, "w").write("".join(out))
    return n


def main(a):
    if "--skip" in a:
        i = a.index("--skip"); SKIP.update(a[i + 1].split(",")); a = a[:i] + a[i + 2:]
    if a: SKIP.update(profile_skip(a[-1]))
    if a and a[0] == "--strip":
        print(f"stripped {strip(a[1])} comment(s) in {a[1]}"); a = a[1:]
    src = a[0]
    if src.endswith(".zip"):
        t = tempfile.mkdtemp(); zipfile.ZipFile(src).extractall(t); src = t
    todo, com, sub, hits = check(src)
    for h in hits[:60]: print(h)
    ok = todo == 0 and com == 0 and sub == 0
    print(f"{'PASS' if ok else 'FAIL'} arXiv source: todo {todo}, comments {com}, submission words {sub}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
