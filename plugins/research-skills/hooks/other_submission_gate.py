#!/usr/bin/env python3
"""other_submission_gate: no paper draft may mention another submission of the same work (hardcoded hook, no skill, no agent).

Owner, Wed Dec 23 2026 (FactorJEPA, after the Human-Centric footnote still said two decided venues were "under review"):
"HARDCODE with /research-skills / NEVER, i repeat NEVER, mention any other submissions ... ok?"
Why: a note naming other venues goes stale the day one of them decides (rejected, accepted, listed with author names), points
double-blind reviewers to pages that name the authors, and venues that allow concurrent or non-archival work do not ask for it.

It reuses poster_image_gate's draft detection and its three stops, in every session that has the plugin:
  --pre    PreToolUse Bash    git commit, git push and git_push.sh are refused while a draft they carry mentions another submission
  --post   PostToolUse Bash   right after a LaTeX build, the session is told when the draft it built does
  --stop   Stop               a turn that touched LaTeX cannot end while a draft it built does (at most 3 refusals in 10 minutes)
  FILE.pdf ...                check by hand (exit 1 on a mention);  --selftest

A draft = a PDF inside a git repo with a same-name .tex that has \\documentclass and an abstract (supplements, checklists, rebuttals,
author kits and other people's papers are not drafts). Only the body is read: the text before the References heading, so cited
"arXiv preprint" entries are fine. A venue's own kit footer ("Submitted to 39th Conference on ...", "Under review by the International
Conference on Machine Learning") names the venue the draft goes to and is not a mention. The only exemption is a submitted draft: a
FROZEN file in its folder (or up to 2 folders above) that is already committed.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poster_image_gate as pig  # noqa: E402  (same folder; python3 -I leaves the script folder off sys.path)

STATE = Path(os.path.expanduser("~/.claude/other-submission-gate"))
BODY_END = re.compile(r"^\s*(?:References|REFERENCES|Bibliography|BIBLIOGRAPHY)\s*$", re.M)
KIT_FOOTER = re.compile(r"submitted to (?:the )?\d+\w*\s+conference on|under review by the international conference on machine learning", re.I)
MENTIONS = [re.compile(p, re.I) for p in (
    r"\bconcurrent(?:ly)?\s+(?:under\s+review|submitted|submissions?)\b",
    r"\b(?:is|are|was|were|currently|also|concurrently|being)\s+under\s+review\b",
    r"\bunder\s+review\s+(?:at|in|for)\b",
    r"\b(?:also|previously|simultaneously|concurrently|separately)\s+(?:been\s+)?submitted\b",
    r"\bsubmitted\s+to\s+(?:the\s+)?(?:[\w-]+\s+){0,5}(?:workshop|conference|bridge|symposium|journal|track|venue)s?\b",
    r"\bnon-?\s?archival\s+(?:version|venue|workshop|paper|submission|bridge)s?\b",
    r"\b(?:earlier|previous|prior|related|preliminary|extended|shorter|short|workshop)\s+versions?\s+of\s+(?:this|the\s+present|our)\s+(?:work|paper|study)\b",
    r"\b(?:this|our|the\s+present)\s+(?:work|paper|study)\s+(?:is|was|has\s+been)\s+(?:also\s+)?(?:accepted|submitted|presented|published)\s+(?:at|to|in)\b",
    r"\b(?:our|this)\s+(?:arxiv\s+)?preprint\b",
)]


def body(pages):
    text = "\n".join(pages)
    m = BODY_END.search(text)
    text = text[:m.start()] if m else text
    return re.sub(r"\s+", " ", re.sub(r"-\n(?=[a-z])", "", text))   # join words broken at a line end


def mentions(text):
    """every phrase in the text that names another submission of the work"""
    clean = KIT_FOOTER.sub(" ", text)
    return list(dict.fromkeys(m.group(0) for p in MENTIONS for m in p.finditer(clean)))


def judge(root, pdf, data=None):
    """'' when the PDF passes or is not a draft, else what it says"""
    tex = pdf.with_suffix(".tex")
    rel = os.path.relpath(pdf, root)
    if pig.NOT_DRAFT.search(pdf.stem) or pig.KIT.search(rel) or not tex.is_file(): return ""
    src = pig.read_tex(tex)
    if "\\documentclass" not in src: return ""
    if data is None: data = pdf.read_bytes()
    try: pages = pig.pages_of(data)
    except FileNotFoundError: return "pdftotext is not installed, so the text cannot be checked: install poppler (poppler-utils)"
    except RuntimeError as e: return str(e)
    if not re.search(r"\\begin\{abstract\}|\\abstract\b", src) and not re.search(r"\bAbstract\b", pages[0], re.I): return ""
    if pig.frozen(root, pdf): return ""
    found = mentions(body(pages))
    return ("mentions another submission: " + "; ".join(f'"{f}"' for f in found[:4])) if found else ""


def message(bad, what):
    rows = "\n".join(f"  {p}: {why}" for p, why in bad)
    return (f"other_submission_gate: {what}. A paper never mentions another submission of the work: no concurrent-review footnote, "
            "no 'an earlier version appeared at', no venue that also has it (owner Wed Dec 23 2026: \"NEVER, i repeat NEVER, mention any "
            f"other submissions\").\n{rows}\nFix: delete the sentence or footnote from the source (and any macro that prints it), rebuild, "
            "and check the PDF again. There is no bypass: do not reword it into a hint, rename the PDF or add a FROZEN file; only the owner "
            "says which drafts are submitted.")


pig.judge, pig.message = judge, message   # pig.pre, pig.post and pig.built look both names up at call time
pre, post = pig.pre, pig.post


def stop(data):
    cwd, path = data.get("cwd") or os.getcwd(), data.get("transcript_path")
    if not path or not os.path.exists(path): return ""
    start, work = pig.this_turn(path)
    work = [pig.expand(w) for w in work if pig.BUILD.search(w) or re.search(r"\.tex\b", w)]
    if not start or not work: return ""
    bad = list(dict.fromkeys(b for w in dict.fromkeys(work) for b in pig.built(w, cwd, start)))
    if not bad: return ""
    state = STATE / (re.sub(r"[^A-Za-z0-9]+", "-", os.path.realpath(cwd)).strip("-") + ".json")
    try: seen = [x for x in json.loads(state.read_text()) if time.time() - x < pig.WINDOW_S]
    except (OSError, ValueError): seen = []
    if len(seen) >= pig.MAX_BLOCKS: return ""
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps(seen + [time.time()]))
    return message(bad, "this turn cannot end yet")


def selftest():
    import subprocess
    import tempfile
    c = []
    says = [
        ("the old FactorJEPA footnote", "Concurrently under review, all non-archival: the AAAI-27 Cog2Soc, Data2AgentEx, and Continual Causality bridges.", True),
        ("an earlier version note", "A preliminary version of this work was presented at a workshop.", True),
        ("accepted elsewhere", "This paper was accepted at the Continual Causality bridge.", True),
        ("also under review", "The method is also under review at another venue.", True),
        ("submitted to a bridge", "A shorter note was submitted to the AAAI-27 Data2AgentEx bridge.", True),
        ("a non-archival version", "Related non-archival versions exist.", True),
        ("our preprint", "Details are in our preprint.", True),
        ("NeurIPS kit footer", "Submitted to 39th Conference on Neural Information Processing Systems (NeurIPS 2025). Do not distribute.", False),
        ("ICML kit footer", "Preliminary work. Under review by the International Conference on Machine Learning (ICML). Do not distribute.", False),
        ("AAAI kit footer", "This is an anonymized submission for review purposes only.", False),
        ("ordinary prose", "Continual learning chains such steps; the encoder is trained concurrently with the predictor.", False),
        ("a workshop proposal's own policy", "Archival papers appear in the proceedings; no dual submission (not under review or published elsewhere).", False),
        ("a cited preprint in the references", "Results.\nReferences\nSmith, J. 2026. A study. arXiv preprint arXiv:2601.00001.", False),
    ]
    for name, text, want in says:
        c.append((name, bool(mentions(body([text]))), want))

    def pdf(lines):
        s = "BT /F1 11 Tf 13 TL 50 740 Td " + " ".join("(%s) Tj T*" % x.replace("(", "[").replace(")", "]") for x in lines) + " ET"
        objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [4 0 R] /Count 1 >>",
                "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents 5 0 R >>",
                f"<< /Length {len(s)} >>\nstream\n{s}\nendstream"]
        out, off = "%PDF-1.4\n", []
        for i, o in enumerate(objs, 1):
            off.append(len(out)); out += f"{i} 0 obj\n{o}\nendobj\n"
        x = len(out)
        return (out + f"xref\n0 {len(off) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in off)
                + f"trailer\n<< /Size {len(off) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n").encode()

    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@t"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "t"], check=True)
        (repo / "p").mkdir()
        (repo / "p/main.tex").write_text("\\documentclass{article}\\begin{document}\\begin{abstract}x\\end{abstract}\\end{document}")
        def run(cmd): return bool(pre({"cwd": str(repo), "tool_input": {"command": cmd}}))
        (repo / "p/main.pdf").write_bytes(pdf(["Abstract", "We study crowds.", "Concurrently under review at the X bridge."]))
        c.append(("commit of a draft with the footnote is refused", run("git add p && git commit -m x"), True))
        (repo / "p/main.pdf").write_bytes(pdf(["Abstract", "We study crowds.", "References", "Our preprint. arXiv preprint."]))
        c.append(("commit of a clean draft passes (references not read)", run("git add p && git commit -m x"), False))
        (repo / "s").mkdir()
        (repo / "s/supplementary.tex").write_text("\\documentclass{article}\\begin{abstract}x\\end{abstract}")
        (repo / "s/supplementary.pdf").write_bytes(pdf(["Abstract", "Concurrently under review."]))
        c.append(("a supplement is not a draft", run("git add s && git commit -m x"), False))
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
        q = Path(f).resolve(); r = judge(pig.top(q.parent) or q.parent, q); fails += bool(r)
        print(f"{'FAIL' if r else 'PASS'} {f}{': ' + r if r else ''}")
    sys.exit(1 if fails else 0)
