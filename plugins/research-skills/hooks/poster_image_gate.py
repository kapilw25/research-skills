#!/usr/bin/env python3
"""poster_image_gate: no paper draft leaves a session unless Figure 1, the poster image, is on page 1 (hardcoded hook, no skill, no agent).

Owner, Wed Dec 23 2026: "1st page [must always be started with POSTER image with serve as HOOK] -- this MISTAKE is getting repeated againa
and again", then: "they all must write the paper with the first page with poster image which should act as a hook ... build some hard coded
fix like hook ... which must force each Claude Code session to put poster image on the first page. No compromise."
Why it kept coming back: the rule lived in one project's notes, and no check looked at page 1 (19 ACL builds in a row had it on page 2).

Three stops, in every session that has the plugin (every project on the machine, new ones too):
  --pre    PreToolUse Bash    git commit, git push and git_push.sh are refused while a draft they carry fails
  --post   PostToolUse Bash   right after a LaTeX build, the session is told when the draft it built fails
  --stop   Stop               a turn that touched LaTeX cannot end while a draft it built fails (at most 3 refusals in 10 minutes, so it
                              cannot loop; the commit and push refusals have no limit)
  FILE.pdf ...                check by hand (exit 1 on a failure);  --selftest

A draft = a PDF inside a git repo with a same-name .tex that has \\documentclass and an abstract. Not a draft: supplements, appendices,
checklists, rebuttals, author kits, other people's papers (no .tex next to them).
It passes when the "Figure 1" caption is on page 1 and that figure holds an image. A script cannot see whether the image is a good hook,
so the refusal repeats the owner's rule: a real example or the system design, never a results chart.
The only exemption is a submitted draft: a FROZEN file in its folder (or up to 2 folders above) that is already committed.
"""
import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

WINDOW_S, MAX_BLOCKS, FRESH_S = 600, 3, 900
GIT_SAVE = re.compile(r"\bgit(?:\s+-[cC]\s+\S+|\s+--\S+)*\s+(commit|push)\b|\bgit_push\.sh\b")
GIT_PUSH = re.compile(r"\bgit(?:\s+-[cC]\s+\S+|\s+--\S+)*\s+push\b|\bgit_push\.sh\b")
BUILD = re.compile(r"\b(?:latexmk|pdflatex|xelatex|lualatex|tectonic|build_all|build_variant|audit_drafts)\b")
NOT_DRAFT = re.compile(r"(?:^|[_\-\d])(?:suppl?|supplement\w*|supplementary\w*|appendix|\w*checklist|rebuttal|response|cover|revision\w*)(?:[_\-.]|$)", re.I)
KIT = re.compile(r"author_?-?kit", re.I)
CAPTION = re.compile(r"^\s*(?:Figure|FIGURE|Fig\.?|FIG\.?)\s*1\s*[:.|\u2013\u2014]", re.M)
FIG_ENV = re.compile(r"\\begin\{(figure\*?|teaserfigure|wrapfigure|SCfigure\*?)\}(.*?)\\end\{\1\}", re.S)
IMAGE = re.compile(r"\\(?:includegraphics|includesvg|includestandalone|input|animategraphics)\b|\\begin\{(?:tikzpicture|overpic|pspicture|axis)\}")


def git(root, *args, raw=False):
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if p.returncode: return b"" if raw else ""
    return p.stdout if raw else p.stdout.decode(errors="replace")


def top(folder):
    t = git(folder, "rev-parse", "--show-toplevel").strip() if Path(folder).is_dir() else ""
    return Path(t) if t else None


def expand(command):
    """fill in simple NAME=value assignments of the same command, so `cd $R` and `git add $D/0_main.pdf` resolve"""
    for name, val in re.findall(r"(?:^|[\s;&|])([A-Za-z_]\w*)=(\"[^\"$`]*\"|'[^']*'|[^\s;&|$`\"']+)", command):
        val = val.strip("\"'")
        command = re.sub(r"\$\{%s\}|\$%s\b" % (name, name), lambda _: val, command)
    return command


def folders(command, cwd):
    """every folder the command works in: the session's, then each `cd X` and `git -C X`"""
    out, here = [Path(cwd)], Path(cwd)
    for kind, arg in re.findall(r"(?:^|[\s;&|(])(cd|-C|-cd)\s+(\"[^\"]+\"|'[^']+'|[^\s;&|)]+)", command):
        d = (here / os.path.expanduser(arg.strip("\"'"))).resolve()
        if d.is_file(): d = d.parent
        if d.is_dir():
            out.append(d)
            if kind == "cd": here = d
    return list(dict.fromkeys(out))


def name_status(text):
    """paths of a -z --name-status listing, without pure renames (R100) and deletions"""
    parts, out, i = text.split("\0"), [], 0
    while i < len(parts) - 1:
        st = parts[i].strip()
        if not st: i += 1; continue
        if st[0] in "RC":
            if st != "R100": out.append(parts[i + 2])
            i += 3
        else:
            if st[0] != "D": out.append(parts[i + 1])
            i += 2
    return out


def dirty(root):
    rows = git(root, "status", "--porcelain", "-z", "-uall", "--no-renames", "--", "*.pdf").split("\0")
    return [r[3:] for r in rows if len(r) > 3 and "D" not in r[:2]]


def added_by(command, root, dirs, changed):
    """changed PDFs that the command itself stages (git add X, git add -A, git commit -a, git_push.sh)"""
    if re.search(r"\bgit_push\.sh\b", command): return list(changed)
    out = []
    for seg in re.split(r"&&|\|\||[;|\n]", command):
        m = re.search(r"\bgit\b.*?\s(add|commit)\b(.*)", seg)
        if not m: continue
        verb, rest = m.groups()
        try: words = shlex.split(rest)
        except ValueError: words = rest.split()
        flags = [w for w in words if w.startswith("-")]
        if any(w in ("-A", "--all", "-u", "--update") for w in flags) or (verb == "commit" and any(re.match(r"-[a-z]*a", w) for w in flags)):
            return list(changed)
        if verb == "add" and re.search(r"[$`]", rest): return list(changed)   # a list this gate cannot read: check them all
        for w in words:
            if w.startswith("-"): continue
            for d in dirs + [root]:
                t = os.path.normpath(os.path.join(d, os.path.expanduser(w)))
                for p in changed:
                    full = str(root / p)
                    if full == t or full.startswith(t.rstrip("/") + "/") or fnmatch.fnmatch(full, t): out.append(p)
    return list(dict.fromkeys(out))


def read_tex(tex, depth=0):
    """the .tex with comments removed and \\input files filled in"""
    try: s = tex.read_text(errors="replace")
    except OSError: return ""
    s = re.sub(r"(?<!\\)%.*", "", s)
    if depth > 4: return s
    def sub(m):
        for base in (tex.parent, *tex.parents[:2]):
            for q in (base / m.group(1), base / (m.group(1) + ".tex")):
                if q.is_file(): return "\\input{}" * (q.suffix not in (".tex", "")) + read_tex(q, depth + 1)
        return m.group(0)
    return re.sub(r"\\(?:input|include)\{([^}]+)\}", sub, s)


def frozen(root, pdf):
    d = pdf.parent
    for _ in range(3):
        rel = os.path.relpath(d / "FROZEN", root)
        if (d / "FROZEN").exists() and git(root, "ls-tree", "--name-only", "HEAD", "--", rel).strip(): return True
        if d == root: break
        d = d.parent
    return False


def letters(s):
    """lower-case letters only, LaTeX commands dropped, so a PDF caption can be compared with its source"""
    return re.sub(r"[^a-z]", "", re.sub(r"\\[A-Za-z]+\*?", "", s).lower())


def pages_of(data):
    p = subprocess.run(["pdftotext", "-", "-"], input=data, capture_output=True)
    if p.returncode: raise RuntimeError("pdftotext could not read the PDF: " + p.stderr.decode(errors="replace").strip()[:120])
    return p.stdout.decode(errors="replace").split("\f")


def judge(root, pdf, data=None):
    """'' when the PDF passes or is not a draft, else what is wrong"""
    tex = pdf.with_suffix(".tex")
    rel = os.path.relpath(pdf, root)
    if NOT_DRAFT.search(pdf.stem) or KIT.search(rel) or not tex.is_file(): return ""
    src = read_tex(tex)
    if "\\documentclass" not in src: return ""
    if data is None: data = pdf.read_bytes()
    try: pages = pages_of(data)
    except FileNotFoundError: return "pdftotext is not installed, so page 1 cannot be checked: install poppler (poppler-utils)"
    except RuntimeError as e: return str(e)
    if not re.search(r"\\begin\{abstract\}|\\abstract\b", src) and not re.search(r"\bAbstract\b", pages[0], re.I): return ""
    if frozen(root, pdf): return ""
    at = next((i for i, t in enumerate(pages, 1) if CAPTION.search(t)), 0)
    if at != 1: return f"Figure 1 is on page {at}, not on page 1" if at else "the PDF has no Figure 1"
    said = letters(pages[0][CAPTION.search(pages[0]).end():][:200])[:14]   # find Figure 1 in the source by its caption, not by its place
    for m in FIG_ENV.finditer(src):
        cap = re.search(r"\\caption\*?(?:\[[^\]]*\])?\{", m.group(2))
        if cap and len(said) >= 8 and letters(m.group(2)[cap.end():][:300]).startswith(said) and not IMAGE.search(m.group(2)):
            return "Figure 1 is on page 1 but holds no image"
    return ""


def message(bad, what):
    rows = "\n".join(f"  {p}: {why}" for p, why in bad)
    return (f"poster_image_gate: {what}. Page 1 of every paper must carry the poster image, which is the hook (owner Wed Dec 23 2026: "
            f"\"No compromise\").\n{rows}\nFix: put Figure 1's input line right after \\end{{abstract}} (or above it), rebuild, and look at page 1. "
            "The image shows a real example or the system design, never a results chart. If the draft has no such image, build one first. "
            "There is no bypass: do not rename the PDF, commit another way or add a FROZEN file to pass. FROZEN marks a submitted draft, and "
            "only the owner says which drafts are submitted.")


def check(root, sources):
    """sources: {relative path: None for the file on disk, or a git object name}"""
    bad = []
    for p, obj in sources.items():
        pdf = root / p
        if obj is None and not pdf.is_file(): continue
        why = judge(root, pdf, git(root, "show", obj, raw=True) if obj else None)
        if why: bad.append((str(pdf), why))
    return bad


def pre(data):
    command = expand((data.get("tool_input") or {}).get("command") or "")
    if not GIT_SAVE.search(command): return ""
    dirs = folders(command, data.get("cwd") or os.getcwd())
    bad = []
    for root in dict.fromkeys(r for r in map(top, dirs) if r):
        src = {}
        if GIT_PUSH.search(command):
            log = git(root, "log", "HEAD", "--not", "--remotes", "-M", "-z", "--name-status", "--pretty=format:", "--", "*.pdf")
            here = set(git(root, "ls-tree", "-r", "-z", "--name-only", "HEAD").split("\0")) if log else set()
            src.update({p: "HEAD:" + p for p in name_status(log) if p in here})
        src.update({p: ":" + p for p in name_status(git(root, "diff", "--cached", "-M", "-z", "--name-status", "--", "*.pdf"))})
        src.update({p: None for p in added_by(command, root, dirs, dirty(root))})
        bad += check(root, src)
    return message(bad, "commit or push refused") if bad else ""


def built(command, cwd, since):
    """drafts changed on disk since `since`: changed files of each repo, plus PDFs (ignored ones too) in the folders the command names"""
    bad = []
    dirs = folders(command, cwd)
    for w in re.findall(r"[^\s\"';&|()]+\.tex\b", command):
        dirs += [q for q in ((d / w).resolve().parent for d in list(dirs)) if q.is_dir()]
    roots = {}
    for d in dict.fromkeys(dirs):
        r = top(d)
        if r: roots.setdefault(r, []).append(d)
    for root, ds in roots.items():
        files = {root / p for p in dirty(root)} | {q.resolve() for d in ds for q in d.glob("*.pdf")}
        rel = {os.path.relpath(f, root): None for f in files if f.is_file() and f.is_relative_to(root) and f.stat().st_mtime >= since}
        bad += check(root, dict(sorted(rel.items())))
    return list(dict.fromkeys(bad))


def post(data):
    command = expand((data.get("tool_input") or {}).get("command") or "")
    if not BUILD.search(command): return ""
    bad = built(command, data.get("cwd") or os.getcwd(), time.time() - FRESH_S)
    return message(bad, "the draft just built is not done") if bad else ""


def this_turn(path):
    """(start time, Bash commands and edited files) since the owner's last message"""
    start, work = 0.0, []
    for line in open(path, errors="replace"):
        try: e = json.loads(line)
        except ValueError: continue
        if e.get("isSidechain") or e.get("isMeta"): continue
        c = (e.get("message") or {}).get("content")
        if e.get("type") == "user" and not e.get("toolUseResult"):
            t = c if isinstance(c, str) else " ".join(b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text")
            if t.strip() and e.get("timestamp") and not t.lstrip().startswith(("<system-reminder", "<task-notification", "Stop hook feedback", "[Request")):
                start, work = datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp(), []
        elif e.get("type") == "assistant" and isinstance(c, list):
            for b in c:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    i = b.get("input") or {}
                    work.append(i.get("command") or i.get("file_path") or "")
    return start, work


def stop(data):
    cwd, path = data.get("cwd") or os.getcwd(), data.get("transcript_path")
    if not path or not os.path.exists(path): return ""
    start, work = this_turn(path)
    work = [expand(w) for w in work if BUILD.search(w) or re.search(r"\.tex\b", w)]
    if not start or not work: return ""
    bad = list(dict.fromkeys(b for w in dict.fromkeys(work) for b in built(w, cwd, start)))
    if not bad: return ""
    state = Path(os.path.expanduser("~/.claude/poster-image-gate")) / (re.sub(r"[^A-Za-z0-9]+", "-", os.path.realpath(cwd)).strip("-") + ".json")
    try: seen = [x for x in json.loads(state.read_text()) if time.time() - x < WINDOW_S]
    except (OSError, ValueError): seen = []
    if len(seen) >= MAX_BLOCKS: return ""
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps(seen + [time.time()]))
    return message(bad, "this turn cannot end yet")


def selftest():
    """real LaTeX-shaped repos: tiny hand-written PDFs, one git repo per run"""
    import tempfile
    def pdf(pages):
        objs = ["<< /Type /Catalog /Pages 2 0 R >>",
                "<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages))), len(pages)),
                "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
        for i, lines in enumerate(pages):
            s = "BT /F1 12 Tf 14 TL 50 700 Td " + " ".join(f"({x}) Tj T*" for x in lines) + " ET"
            objs += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>",
                     f"<< /Length {len(s)} >>\nstream\n{s}\nendstream"]
        out, off = b"%PDF-1.4\n", []
        for n, o in enumerate(objs, 1):
            off.append(len(out)); out += f"{n} 0 obj\n{o}\nendobj\n".encode()
        x = len(out)
        return out + (f"xref\n0 {len(off) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in off)
                      + f"trailer << /Size {len(off) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n").encode()
    good = pdf([["Abstract", "We show.", "Figure 1: The hook of it."], ["References"]])
    late = pdf([["Abstract", "We show.", "Figure 1 shows the idea."], ["Figure 1: The hook of it."]])
    none = pdf([["Abstract", "We show."], ["References"]])
    fig = "\\begin{figure}\\includegraphics{a.pdf}\\caption{The hook of it.}\\end{figure}"
    tex = "\\documentclass{article}\\begin{document}\\begin{abstract}We show.\\end{abstract}%s\\end{document}"
    tmp = Path(tempfile.mkdtemp(prefix="poster_")).resolve(); os.environ["HOME"] = str(tmp / "home")
    remote, repo = tmp / "remote.git", tmp / "repo"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True); subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for k, v in (("user.name", "t"), ("user.email", "t@t")): git(repo, "config", k, v)
    git(repo, "remote", "add", "origin", str(remote))
    def put(name, data, body=fig):
        f = repo / name; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data)
        if body is not None: f.with_suffix(".tex").write_text(tex % body)
    def run(cmd, cwd=repo, fn=pre): return bool(fn({"cwd": str(cwd), "tool_input": {"command": cmd}}))
    (repo / "README.md").write_text("x"); git(repo, "add", "README.md"); git(repo, "commit", "-qm", "init"); git(repo, "push", "-q", "origin", "HEAD")
    c = []
    put("p/0_main.pdf", late)
    c.append(("Figure 1 on page 2: git add + commit refused", run("git add p/0_main.pdf && git commit -m x"), True))
    c.append(("same, whole folder added", run("git add p && git commit -m x"), True))
    c.append(("same, git commit -am", run("git commit -am x"), True))
    c.append(("same, git_push.sh", run('bash git_push.sh "msg"'), True))
    c.append(("same, from another folder with cd", run(f"cd {repo} && git add p/0_main.pdf && git commit -m x", tmp), True))
    c.append(("same, with shell variables", run(f"R={repo}; cd $R; D=p; git add $D/0_main.pdf; git commit -m x", tmp), True))
    c.append(("same, git -C", run(f"git -C {repo} add p/0_main.pdf; git -C {repo} commit -m x", tmp), True))
    c.append(("same, a loop the gate cannot read", run("for f in p/*.pdf; do git add $f; done; git commit -m x"), True))
    c.append(("a commit that leaves the draft out passes", run("git add README.md && git commit -m x"), False))
    c.append(("a command with no commit or push passes", run("git status && ls p"), False))
    c.append(("right after a build the session is told", run("cd p && latexmk -pdf 0_main.tex", fn=post), True))
    tr = tmp / "t.jsonl"
    def turn_of(cmd):
        ts = datetime.fromtimestamp(time.time() - 60).astimezone().isoformat()
        tr.write_text(json.dumps({"type": "user", "timestamp": ts, "message": {"content": "build it"}}) + "\n" + json.dumps(
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": cmd}}]}}) + "\n")
        return bool(stop({"cwd": str(repo), "transcript_path": str(tr)}))
    c.append(("the turn cannot end with that build", turn_of("cd p && latexmk -pdf 0_main.tex"), True))
    c.append(("a turn that never touched LaTeX can end", turn_of("ls"), False))
    git(repo, "add", "p"); c.append(("already staged: commit refused", run("git commit -m x"), True))
    git(repo, "commit", "-qm", "bad"); c.append(("already committed: push refused", run("git push"), True))
    put("p/0_main.pdf", good)
    c.append(("fixed in the same command as the push: passes", run("git add p && git commit -m fix && git push"), False))
    c.append(("fixed build: nothing to say", run("cd p && latexmk -pdf 0_main.tex", fn=post), False))
    git(repo, "add", "p"); git(repo, "commit", "-qm", "good"); c.append(("fixed and committed: push passes", run("git push"), False))
    git(repo, "push", "-q", "origin", "HEAD")
    put("q/main.pdf", none, ""); c.append(("no Figure 1 at all: refused", run("git add q && git commit -m x"), True))
    put("q/main.pdf", good, "\\begin{figure}only words\\caption{The hook of it.}\\end{figure}")
    c.append(("Figure 1 without an image: refused", run("git add q && git commit -m x"), True))
    put("q/main.pdf", good, "\\begin{figure}a table\\caption{Another float.}\\end{figure}" + fig)
    c.append(("a wordy float that is not Figure 1 does not count", run("git add q && git commit -m x"), False))
    put("q/main.pdf", late); (repo / "q/FROZEN").write_text("submitted")
    c.append(("a FROZEN file made just now does not help", run("git add q && git commit -m x"), True))
    git(repo, "add", "q/FROZEN"); git(repo, "commit", "-qm", "frozen")
    c.append(("a FROZEN file already committed exempts a submitted draft", run("git add q && git commit -m x"), False))
    put("s/supplementary.pdf", late); c.append(("a supplement passes", run("git add s && git commit -m x"), False))
    put("o/other_paper.pdf", late, None); c.append(("someone else's paper (no .tex) passes", run("git add o && git commit -m x"), False))
    git(repo, "mv", "p", "p2"); c.append(("a pure folder rename passes", run("git commit -m x"), False))
    ok = sum(g == w for _, g, w in c)
    for n, g, w in c: print(f"{'ok  ' if g == w else 'FAIL'} {n}: {'refused' if g else 'passes'}")
    print(f"selftest {ok}/{len(c)}")
    return ok == len(c)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]: sys.exit(0 if selftest() else 1)
    if a and a[0] in ("--pre", "--post", "--stop"):
        msg = {"--pre": pre, "--post": post, "--stop": stop}[a[0]](json.load(sys.stdin))
        if msg: print(msg, file=sys.stderr); sys.exit(2)
        sys.exit(0)
    if not a: sys.exit(__doc__)
    fails = 0
    for f in a:
        q = Path(f).resolve(); r = judge(top(q.parent) or q.parent, q); fails += bool(r)
        print(f"{'FAIL' if r else 'PASS'} {f}{': ' + r if r else ''}")
    sys.exit(1 if fails else 0)
