#!/usr/bin/env python3
"""check_ai_signatures.py: find the writing habits that mark text as LLM-written, in a paper's LaTeX source and its compiled PDF.

A draft once carried 136 semicolons in main.pdf and 319 in suppl.pdf, so the rule is code: a semicolon or an em dash in prose FAILS (exit 1).

    python3 -I check_ai_signatures.py <paper folder>             # scans sec/*.tex, figures/*.tex and main.pdf / suppl.pdf in the folder
    python3 -I check_ai_signatures.py <paper folder> --list 40   # print up to 40 hits per kind with file:line
The project's profile (.claude/skill-profiles/audit-as-target-conference.md, found by walking up from the folder) may set tex_globs
(default ["sec/*.tex", "figures/*.tex"]) and pdfs (default ["main.pdf", "suppl.pdf"]); unknown keys are refused.

Kinds (FAIL = exit 1, WARN = reported only):
  FAIL semicolon     ';' joining two clauses in prose (TikZ statements, comments and macro definitions are skipped)
  FAIL emdash        '---' or a Unicode em dash in prose (number ranges '1--5' are fine)
  WARN llm_word      words whose use in papers jumped after ChatGPT (Kousha & Thelwall arXiv:2509.09596; Kobak et al. Sci. Adv. 2025;
                     Geng et al. arXiv:2502.09606) and Wikipedia "Signs of AI writing" words to watch
  WARN stock_phrase  "it is important to note", "plays a crucial role", "not only ... but also", "serves as", "in conclusion" ...
  WARN not_but       the "X, not Y" / "not X but Y" contrast reflex, counted per 1000 words
  WARN colon_dense   more than 25 colons per 1000 words of prose (label-colon lists read as generated)
  WARN paren_dense   more than 60 parentheses per 1000 words of prose (asides inside asides)
Sources: https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing , https://arxiv.org/abs/2509.09596 , https://arxiv.org/abs/2502.09606"""
import argparse, glob, json, os, re, subprocess, sys

SKILL = "audit-as-target-conference"
PROFILE_KEYS = {"conference", "contribution_type", "conferences", "paper_dir", "pdfs", "shots_dir", "tex_globs", "arxiv_skip",
                "reject_reasons", "extra_rules", "judge_files", "project_scripts"}


def profile(folder):
    """The nearest .claude/skill-profiles/<skill>.md above the folder or the working directory (a ```json block); {} without one."""
    for start in (os.path.abspath(folder), os.getcwd()):
        d = start
        while True:
            p = os.path.join(d, ".claude", "skill-profiles", SKILL + ".md")
            if os.path.exists(p):
                m = re.search(r"```json\s*\n(.*?)\n```", open(p).read(), re.S)
                if not m: sys.exit(f"FATAL: {p} has no ```json block")
                prof = json.loads(m.group(1)); bad = set(prof) - PROFILE_KEYS
                if bad: sys.exit(f"FATAL {p}: unknown keys {sorted(bad)}; allowed {sorted(PROFILE_KEYS)}")
                return prof
            if os.path.dirname(d) == d: break
            d = os.path.dirname(d)
    return {}

LLM_WORDS = r"delv(?:e|es|ed|ing)|underscor(?:e|es|ed|ing)|intricate|showcas(?:e|es|ed|ing)|realm|pivotal|crucial(?:ly)?|notabl[ey]|moreover|" \
            r"furthermore|additionally|testament|seamless(?:ly)?|leverag(?:e|es|ed|ing)|meticulous(?:ly)?|nuanced|landscape|tapestry|foster(?:s|ed|ing)?|" \
            r"holistic|paramount|commendabl[ey]|noteworthy|garner(?:s|ed)?|bolster(?:s|ed)?|elevat(?:e|es|ed)|unveil(?:s|ed)?|harness(?:es|ed|ing)|" \
            r"streamlin(?:e|es|ed)|navigat(?:e|es|ing) the|ever-evolving|cutting-edge|game-?changer|in essence|overall,"
STOCK = r"it is (?:important|worth|crucial) (?:to note|noting)|plays? an? (?:vital|crucial|pivotal|key|significant) role|not only\b[^.]{0,80}\bbut also|" \
        r"serves? as an? |stands? as an? |in conclusion|in summary|to summari[sz]e|this (?:paper|work) (?:aims|seeks) to|a (?:wide|broad) range of|" \
        r"shed(?:s)? light on|paves? the way|opens? (?:up )?new avenues|deeper understanding|rich(?:er)? (?:insights|understanding)"
NOT_BUT = r",\s*not\s+(?:a|an|the|only|just|from|in|on|by|to)?\s*\w+|\bnot\s+\w+(?:\s+\w+)?,?\s+but\s+"
TIKZ = re.compile(r"\\(?:draw|node|fill|path|coordinate|foreach|clip|shade|filldraw|pic|matrix|begin\{tikzpicture\}|end\{tikzpicture\}|"
                  r"newcommand|renewcommand|def|definecolor|tikzset|pgf|usetikzlibrary|setlength|addplot)\b|^\s*\\(?:usepackage|input|label)\b")


def prose_lines(path):
    """(line number, prose text) for a .tex file: comments cut, TikZ and macro lines skipped, environments of code skipped."""
    out, skip = [], 0
    for i, raw in enumerate(open(path, errors="ignore"), 1):
        line = re.sub(r"(?<!\\)%.*", "", raw).rstrip("\n")
        if re.search(r"\\begin\{(?:tikzpicture|axis|lstlisting|verbatim)\}", line): skip += 1
        if skip:
            if re.search(r"\\end\{(?:tikzpicture|axis|lstlisting|verbatim)\}", line): skip -= 1
            continue
        if TIKZ.search(line) or not line.strip(): continue
        out.append((i, line))
    return out


def pdf_text(pdf):
    if not os.path.exists(pdf): return ""
    t = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout   # reading order, not -layout: the review ruler shares lines
    m = re.search(r"^\s*References\s*$", t, re.M)      # the bibliography is not prose
    return t[:m.start()] if m else t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--list", type=int, default=12)
    A = ap.parse_args()
    prof = profile(A.folder)
    files = sorted(f for g in prof.get("tex_globs", ["sec/*.tex", "figures/*.tex"]) for f in glob.glob(os.path.join(A.folder, g)))
    hits = {k: [] for k in ("semicolon", "emdash", "llm_word", "stock_phrase", "not_but")}
    words = colons = parens = 0
    for f in files:
        for n, line in prose_lines(f):
            txt = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", line)          # macro names out, their {arguments} stay (they hold prose)
            words += len(re.findall(r"[A-Za-z]{2,}", txt)); colons += txt.count(":"); parens += txt.count("(")
            loc = f"{os.path.relpath(f, A.folder)}:{n}"
            esc = line.replace("\\$", "  ")                               # an escaped dollar sign is text, not a math delimiter (2026-11-11 blind spot)
            math = [(m.start(), m.end()) for m in re.finditer(r"\$[^$]*\$", esc)]
            for j, ch in enumerate(line):                                    # every ';' once, with its context
                if ch != ";" or line[j - 1:j] == "\\" or any(s <= j < e for s, e in math): continue   # \; thin space, math
                hits["semicolon"].append((loc, line[max(0, j - 45):j + 45].strip()))
            for m in re.finditer(r".{0,40}(?:---|\u2014).{0,40}", line): hits["emdash"].append((loc, m.group(0).strip()))
            for m in re.finditer(r"\b(?:%s)\b" % LLM_WORDS, line, re.I): hits["llm_word"].append((loc, m.group(0)))
            for m in re.finditer(STOCK, line, re.I): hits["stock_phrase"].append((loc, m.group(0)))
            for m in re.finditer(NOT_BUT, line, re.I): hits["not_but"].append((loc, m.group(0).strip()))
    per_k = lambda x: 1000.0 * x / max(words, 1)
    pdfs = {os.path.basename(p): pdf_text(p) for p in (os.path.join(A.folder, n) for n in prof.get("pdfs", ["main.pdf", "suppl.pdf"]))}
    print(f"prose words in source: {words}")
    fail = 0
    for name, t in pdfs.items():     # 2026-11-11: what the reader sees counts too (macro values from paper_numbers.py land in the PDF, not in sec/*.tex)
        if not t: continue
        n_sc, n_em = t.count(';'), t.count(chr(0x2014)); bad = n_sc + n_em > 0; fail |= bad
        print(f"{'FAIL' if bad else 'ok  '} PDF {name} (before References): semicolons {n_sc}, em dashes {n_em}")
        for m in list(re.finditer(r".{0,50};.{0,30}", t))[:A.list]: print(f"      {name}: {m.group(0).strip()}")
    for k in ("semicolon", "emdash", "llm_word", "stock_phrase", "not_but"):
        lvl = "FAIL" if k in ("semicolon", "emdash") and hits[k] else ("WARN" if hits[k] else "ok  ")
        fail |= lvl == "FAIL"
        extra = f" ({per_k(len(hits[k])):.1f} per 1000 words)" if k == "not_but" else ""
        print(f"{lvl} {k}: {len(hits[k])}{extra}")
        by_file = {}
        for loc, s in hits[k]: by_file[loc.split(':')[0]] = by_file.get(loc.split(':')[0], 0) + 1
        if hits[k]: print("      by file: " + ", ".join(f"{f} {c}" for f, c in sorted(by_file.items(), key=lambda x: -x[1])))
        for loc, s in hits[k][:A.list]: print(f"      {loc}: {s[:100]}")
    for k, v, lim in (("colon_dense", per_k(colons), 25), ("paren_dense", per_k(parens), 60)):
        print(f"{'WARN' if v > lim else 'ok  '} {k}: {v:.1f} per 1000 words (limit {lim})")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
