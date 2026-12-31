#!/usr/bin/env python3
"""check_table.py: refuse a check table that is not Check (yes/no question) | Answer (Yes or No) | Evidence (numbers).

A reviewer reads the Answer column top to bottom in seconds, then looks at the evidence only where it matters. The format breaks
quietly when someone writes "Partly clear" in the answer column, a label instead of a question, or evidence with no number.

    python3 -I check_table.py paper/sec/checks.tex --label tab:checks      # LaTeX: the tabular inside the table with this label
    python3 -I check_table.py README.md --heading "Checks"                 # Markdown: the first table under this heading
    python3 -I check_table.py FILE [--max-words 12] [--answers Yes,No] [--headers Check,Answer,Evidence]
    python3 -I check_table.py --all paper/0_main.tex                       # every table of a draft (\\input followed): numeric
                                                                           # tables need a bold number in every row or column,
                                                                           # word tables must be Check | Answer | Evidence
    python3 -I check_table.py --selftest

Exit 0 = every row passes; exit 1 = a row breaks the format (each problem printed with its row); exit 2 = table not found.
Standard library only.
"""
import argparse, re, sys

def strip_tex(s):
    s = re.sub(r"(?<!\\)%.*", "", s)
    s = re.sub(r"\\(?:textbf|textit|emph|mbox|text)\{([^{}]*)\}", r"\1", s)
    return s.replace("\\&", "&").strip()

def latex_rows(text, label):
    i = text.find("\\label{%s}" % label) if label else text.find("\\begin{tabular")
    if i < 0: return None
    start = text.rfind("\\begin{table", 0, i) if label else i
    start = text.find("\\begin{tabular", max(start, 0))
    end = text.find("\\end{tabular}", start)
    if start < 0 or end < 0: return None
    j = start + len("\\begin{tabular}")
    if text[j:j + 1] == "[": j = text.index("]", j) + 1
    depth = 0                                   # skip the column spec: one balanced {...} group, nested braces included
    for k in range(j, end):
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        if depth == 0 and text[k] == "}": j = k + 1; break
    body = text[j:end]
    rows = []
    for raw in re.split(r"\\\\", body):
        raw = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|cmidrule\{[^}]*\})", "", raw)
        raw = re.sub(r"(?<!\\)%.*", "", raw).strip()
        if not raw or raw.startswith("\\end"): continue
        # a one-word bold cell (\textbf{Yes}) stays raw so the bold-Yes rule can see it
        cells = [c if c.strip().startswith("\\multicolumn") else c.strip() if re.fullmatch(r"\s*\\textbf\{[A-Za-z]+\}\s*", c)
                 else strip_tex(c) for c in re.split(r"(?<!\\)&", raw)]
        rows.append(cells)
    return rows

def md_rows(text, heading):
    lines = text.splitlines(); k = 0
    if heading:
        k = next((n for n, l in enumerate(lines) if l.lstrip("#").strip().lower().startswith(heading.lower()) and l.startswith("#")), -1)
        if k < 0: return None
    rows = []
    for l in lines[k:]:
        if l.strip().startswith("|"):
            if re.match(r"^\s*\|[\s:|-]+\|\s*$", l): continue
            rows.append([c.strip() for c in l.strip().strip("|").split("|")])
        elif rows: break
    return rows or None

def check(rows, headers, answers, max_words):
    probs = []
    if not rows: return ["no rows"]
    head, body = rows[0], rows[1:]
    if [h.lower() for h in head] != [h.lower() for h in headers]:
        probs.append(f"header is {head}, expected {headers}")
    for n, r in enumerate(body, 1):
        if len(r) == 1 and r[0].startswith("\\multicolumn{%d}" % len(headers)):
            continue                            # a group row spanning every column (a tier, a section of checks) is a label
        if len(r) != len(headers):
            probs.append(f"row {n}: {len(r)} cells, expected {len(headers)}: {r}"); continue
        q, a, e = r[0], r[1], r[2] if len(r) > 2 else ""
        if not q.rstrip().endswith("?"): probs.append(f"row {n}: check is not a question (ends without '?'): {q!r}")
        words = len(re.sub(r"\\[A-Za-z]+\{?\}?", "x", q).split())
        if words > max_words: probs.append(f"row {n}: question has {words} words (max {max_words}): {q!r}")
        # Owner, Tue Dec 8 2026 ~4:33 AM PST: "bold 'yes' out of ['yes/no']" for fast skimming: a Yes is \textbf{Yes} (or **Yes**
        # in Markdown), a No stays plain, so a reader sees the passed checks in one look.
        m = re.match(r"^(?:\\textbf\{(.*)\}|\*\*(.*)\*\*)$", a.strip())
        bare = (m.group(1) or m.group(2)) if m else a.strip()
        if bare not in answers: probs.append(f"row {n}: answer is {a!r}, must be one of {answers} (split a mixed result into two questions)")
        elif bare == answers[0] and not m: probs.append(f"row {n}: answer {bare!r} is not bold; write \\textbf{{{bare}}} (Markdown **{bare}**) so passed checks stand out")
        elif bare != answers[0] and m: probs.append(f"row {n}: answer {bare!r} is bold; only {answers[0]!r} is bold")
        if len(headers) > 2 and not re.search(r"\d|\\[A-Za-z]{2,}", e): probs.append(f"row {n}: evidence has no number or number macro: {e!r}")
    return probs

# a cell that starts with a number or a number macro; also an interval cell ("[0.81, 0.83]") and a wrapper macro whose first
# argument is a number or number macro (\opencell{\nMot...}{0.15}), both numeric (Tue Dec 8 2026)
NUM = re.compile(r"^\s*(?:\\textbf\{|\{\\bf\s*)?\s*(?:\\opencell\{|\\[A-Za-z]+\{(?=\\n[A-Z]|[-+$\d.]))?\s*(?:\\textbf\{)?\s*\[?\s*(?:\$-\$|\$?[-+\u2212]\$?)?\s*(?:\d|\.\d|\\n[A-Z])")
# bold: \textbf{ (or a macro the draft declares with "% bold-macro: \name") around a number, a number macro, an interval
# ("[0.81, 0.83]") or a leading-dot number ("+.0031"); Tue Dec 8 2026
BOLD_BODY = r"\{\s*\[?\s*(?:\$?[-+]|\$-\$)?\s*(?:\d|\.\d|\\n[A-Z])"
BOLD = re.compile(r"\\textbf" + BOLD_BODY + r"|\\bfseries")

def expand(path, seen=None):
    r"""The .tex text with every \input{...} pulled in (relative to the including file), comments kept for rule lines."""
    import os
    seen = seen or set()
    if path in seen or not os.path.exists(path): return ""
    seen.add(path); text = open(path, encoding="utf-8").read(); base = os.path.dirname(path)
    def sub(m):
        f = os.path.join(base, m.group(1)); f = f if f.endswith(".tex") else f + ".tex"
        return expand(f, seen)
    return re.sub(r"(?<!%)\\input\{([^}]*)\}", sub, text)

def split_rows(x):
    r"""Rows of a tabular body: "\\\\" ends a row only outside braces, so a two-line \shortstack header stays one cell (Dec 31 2026)."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(x):
        if x[i] == "\\":
            if x[i + 1:i + 2] == "\\" and depth == 0:
                out.append(x[start:i]); start = i + 2
            i += 2; continue
        depth += {"{": 1, "}": -1}.get(x[i], 0); i += 1
    return out + [x[start:]]

def split_cells(raw):
    r"""Cells of one row; a \multicolumn{n} after the first cell counts as n cells, so later columns keep their number (Dec 31 2026)."""
    out = []
    for c in (x.strip() for x in re.split(r"(?<!\\)&", raw)):
        m = re.match(r"\\multicolumn\{(\d+)\}", c)
        out += [c] + [""] * (int(m.group(1)) - 1 if m and out else 0)
    return out

def tables(text):
    """(label, caption, raw tabular body split into header rows and data rows, off-switch) for every table environment."""
    out = []
    for m in re.finditer(r"\\begin\{(table\*?)\}(.*?)\\end\{\1\}", text, re.S):
        env = m.group(2)
        lab = re.search(r"\\label\{([^}]*)\}", env); cap = re.search(r"\\caption\{", env)
        caption = env[cap.end():cap.end() + 3000] if cap else ""
        t = re.search(r"\\begin\{tabular\*?\}", env); e = env.find("\\end{tabular")
        if not t or e < 0: continue
        j = t.end(); depth = 0
        if env[j:j + 1] == "{":
            for k in range(j, e):
                depth += {"{": 1, "}": -1}.get(env[k], 0)
                if depth == 0: j = k + 1; break
        body = env[j:e]
        parts = re.split(r"\\midrule", body, maxsplit=1)
        head, data = (parts[0], parts[1]) if len(parts) == 2 else ("", body)
        def rows(x):
            rr = []
            for raw in split_rows(x):
                raw = re.sub(r"\\(?:toprule|midrule|bottomrule|hline|addlinespace(?:\[[^]]*\])?|cmidrule(?:\([^)]*\))?\{[^}]*\})", "", raw)
                raw = re.sub(r"(?<!\\)%.*", "", raw).strip()
                if raw: rr.append(split_cells(raw))
            return rr
        off = re.search(r"%\s*table-format:\s*off", env) and re.search(r"%\s*why:", env)
        nodir = re.search(r"%\s*direction:\s*none", env) and re.search(r"%\s*why:", env)
        out.append((lab.group(1) if lab else "(no label)", caption, rows(head), rows(data), bool(off), m.start(), bool(nodir)))
    return out

def scan(path):
    """Every table: a numeric table needs a bold number in every row or in every column, and a caption that says what bold
    means; a word table must be Check | Answer | Evidence. Returns (problems, per-table verdict lines)."""
    probs, lines = [], []
    text = expand(path)
    found = tables(text)
    global BOLD
    extra = re.findall(r"%\s*bold-macro:\s*\\([A-Za-z]+)", text)
    BOLD = re.compile(r"\\(?:" + "|".join(["textbf"] + extra) + r")" + BOLD_BODY + r"|\\bfseries")
    body_text = re.sub(r"\\begin\{(table\*?)\}.*?\\end\{\1\}", lambda m: " " * len(m.group(0)), text, flags=re.S)
    # rule 5 (owner, Sun Dec 13 2026): bold is plain black \textbf; no colour inside a table, no redefinition of \textbf
    for m in re.finditer(r"\\begin\{(table\*?)\}(.*?)\\end\{\1\}", text, flags=re.S):
        c = re.search(r"\\(?:textcolor|color|cellcolor|rowcolor|columncolor)\b", m.group(2))
        if c:
            lb = re.search(r"\\label\{([^}]*)\}", m.group(2))
            probs.append(f"{lb.group(1) if lb else '(no label)'}: colour inside the table ({c.group(0)}); bold is plain \\textbf in the text colour")
    if re.search(r"\\renewcommand\s*\{?\s*\\textbf\b|\\let\s*\\textbf\b|\\def\s*\\textbf\b", text):
        probs.append("the draft redefines \\textbf (for example to print it in colour); keep \\textbf plain black bold")
    order = []                                  # (label, first-column labels) of every table, for the same-order rule
    for lab, cap, head, data, off, pos, nodir in found:
        # rule 4: the text cites the table before the float starts
        ref = re.search(r"\\(?:ref|autoref|cref|Cref)\{%s\}" % re.escape(lab), body_text)
        if lab != "(no label)" and (not ref or ref.start() > pos):
            probs.append(f"{lab}: " + ("never cited in the text" if not ref else "first cited after the float; cite it in the text above"))
        if off: continue
        # rule 3: no number printed smaller than the caption (\tiny or \scriptsize around a number inside a cell)
        tiny = [c for r in data for c in r if re.search(r"\\(?:tiny|scriptsize)\b[^}]*\d", c)]
        if tiny: probs.append(f"{lab}: {len(tiny)} cell(s) print a number in \\tiny or \\scriptsize, e.g. {tiny[0][:50]!r}")
        labels = [strip_tex(r[0]) for r in data if r and r[0].strip() and not r[0].startswith("\\multicolumn")]
        order.append((lab, labels))
    for i in range(len(order)):                 # rule 2: two tables that share row labels list them in the same order
        for j in range(i + 1, len(order)):
            (la, a), (lb, b) = order[i], order[j]
            common = [x for x in a if x in b]
            if len(common) > 1 and common != [x for x in b if x in common]:
                probs.append(f"{la} and {lb}: shared rows in a different order ({', '.join(common)} vs {', '.join(x for x in b if x in common)})")
    for lab, cap, head, data, off, pos, nodir in found:
        if off: lines.append(f"SKIP {lab}: table-format off (reason in its % why: line)"); continue
        hdr = [strip_tex(c).lower() for c in (head[-1] if head else [])]
        if hdr[:3] == ["check", "answer", "evidence"]:
            p = check([head[-1]] + [[c if c.startswith("\\multicolumn") else c.strip() if re.fullmatch(r"\s*\\textbf\{[A-Za-z]+\}\s*", c)
                                     else strip_tex(c) for c in r] for r in data],
                      ["Check", "Answer", "Evidence"], ["Yes", "No"], 12)
            probs += [f"{lab}: {x}" for x in p]; lines.append(f"{'PASS' if not p else 'FAIL'} {lab}: yes/no check table"); continue
        cells = [c for r in data for c in r[1:] if not c.startswith("\\multicolumn")]
        numeric = cells and sum(bool(NUM.search(c)) for c in cells) >= 0.5 * len(cells)
        if not numeric:
            probs.append(f"{lab}: word table; write it as Check | Answer (Yes/No) | Evidence")
            lines.append(f"FAIL {lab}: word table, not Check | Answer | Evidence"); continue
        drows = [r for r in data if any(NUM.search(c) for c in r[1:])]
        row_ok = all(any(BOLD.search(c) for c in r) for r in drows)
        ncols = max(len(r) for r in drows)
        cols = [k for k in range(1, ncols) if sum(k < len(r) and bool(NUM.search(r[k])) for r in drows) * 2 >= len(drows)]
        col_ok = all(any(k < len(r) and BOLD.search(r[k]) for r in drows) for k in cols)
        cap_ok = "bold" in cap.lower()
        p = []
        arrow = re.compile(r"\\uparrow|\\downarrow|\u2191|\u2193")
        hdr_cells = head[-1] if head else []
        col_arrows = cols and all(k < len(hdr_cells) and arrow.search(hdr_cells[k]) for k in cols)
        row_arrows = all(arrow.search(r[0]) for r in drows)
        if not (col_arrows or row_arrows or nodir):
            p.append(f"{lab}: no direction arrow ($\\uparrow$ higher is better, $\\downarrow$ lower) in every numeric column header or row label"
                     " (or '% direction: none' with a '% why:' line)")
        if not (row_ok or col_ok):
            miss_r = [n + 1 for n, r in enumerate(drows) if not any(BOLD.search(c) for c in r)]
            miss_c = [k + 1 for k in cols if not any(k < len(r) and BOLD.search(r[k]) for r in drows)]
            p.append(f"{lab}: no bold number in rows {miss_r} and in columns {miss_c}; bold the best value in every row or every column")
        if not cap_ok: p.append(f"{lab}: caption does not say what bold means")
        probs += p
        lines.append(f"{'PASS' if not p else 'FAIL'} {lab}: numeric, bold in every {'row' if row_ok else 'column' if col_ok else '-'}")
    return probs, lines

def selftest():
    good = r"""\begin{table*}\begin{tabular}{p{2in}cp{4in}}
\toprule
Check & Answer & Evidence \\
\midrule
Do raters confirm the grader's passes? & \textbf{Yes} & passes 10/10 confirmed \\
Does a random agent score zero? & \textbf{Yes} & 0 steps in \rcWalks{} chains \\
\bottomrule\end{tabular}\caption{x}\label{tab:checks}\end{table*}"""
    bad = good.replace("& \\textbf{Yes} & passes", "& Partly & passes").replace("Does a random agent score zero?", "Random-policy control")
    md = "## Checks\n\n| Check | Answer | Evidence |\n|---|---|---|\n| Does it pass? | No | 0 of 11 |\n"
    cases = [("PASS good LaTeX table", not check(latex_rows(good, "tab:checks"), ["Check", "Answer", "Evidence"], ["Yes", "No"], 12)),
             ("FAIL 'Partly' answer and a label instead of a question", len(check(latex_rows(bad, "tab:checks"), ["Check", "Answer", "Evidence"], ["Yes", "No"], 12)) == 2),
             ("PASS Markdown table under a heading", not check(md_rows(md, "Checks"), ["Check", "Answer", "Evidence"], ["Yes", "No"], 12))]
    import os, tempfile
    d = tempfile.mkdtemp()
    num_ok = r"""See Table~\ref{tab:n}, Table~\ref{tab:checks} and Table~\ref{tab:w}.
\begin{table}\begin{tabular}{lcc}\toprule Model & A $\uparrow$ & B $\uparrow$ \\ \midrule
x & \textbf{0.51} & 0.10 \\ y & 0.20 & \textbf{0.30} \\ \bottomrule\end{tabular}\caption{Gaps. Bold: largest per row.}\label{tab:n}\end{table}"""
    num_bad = num_ok.replace("\\textbf{0.51}", "0.51").replace("Bold: largest per row.", "")
    word = r"""\begin{table}\begin{tabular}{lll}\toprule Tier & Failure & Decision \\ \midrule
High & it refuses safe requests & restrict \\ \bottomrule\end{tabular}\caption{Tiers.}\label{tab:w}\end{table}"""
    grp = good.replace("\\midrule\n", "\\midrule\n\\multicolumn{3}{l}{\\emph{Tier one}} \\\\\n")
    rules = r"""\begin{table}\begin{tabular}{lc}\toprule Model & A $\uparrow$ \\ \midrule
x & \textbf{0.5}{\tiny$\pm$.03} \\ y & 0.2{\tiny$\pm$.03} \\ \bottomrule\end{tabular}\caption{Bold: largest.}\label{tab:r1}\end{table}
Table~\ref{tab:r1} and Table~\ref{tab:r2}.
\begin{table}\begin{tabular}{lc}\toprule Model & A \\ \midrule
y & \textbf{0.4} \\ x & 0.1 \\ \bottomrule\end{tabular}\caption{Bold: largest.}\label{tab:r2}\end{table}"""
    stack = r"""Table~\ref{tab:s}. \begin{table}\begin{tabular}{lc}\toprule Model & \shortstack{Gap,\\ trained $\uparrow$} \\ \midrule
x & \textbf{0.5} \\ y & 0.2 \\ \bottomrule\end{tabular}\caption{Bold: largest.}\label{tab:s}\end{table}"""
    span = r"""Table~\ref{tab:sp}. \begin{table}\begin{tabular}{lccc}\toprule Model & A $\uparrow$ & B $\uparrow$ & C $\uparrow$ \\ \midrule
x & \multicolumn{2}{c}{no parent} & \textbf{0.5} \\ y & 0.2 & \textbf{0.4} & 0.1 \\ z & \textbf{0.3} & 0.1 & 0.2 \\ w & 0.1 & 0.2 & 0.3 \\ \bottomrule\end{tabular}\caption{Bold: largest.}\label{tab:sp}\end{table}"""
    colour = ("\\newcommand{\\tb}{\\let\\ob\\textbf\\renewcommand{\\textbf}[1]{\\ob{\\color{green}##1}}}\n"
              + num_ok.replace("Bold: largest per row.", "Bold: largest per row. \\textcolor{red}{x}"))
    for name, body in (("ok.tex", num_ok + "\n" + grp), ("bad.tex", num_bad + "\n" + word), ("rules.tex", rules), ("colour.tex", colour), ("stack.tex", stack), ("span.tex", span)):
        open(os.path.join(d, name), "w").write(body)
    cases += [("PASS numeric table with arrows and a bold number in every row, and a yes/no table with a group row, both cited first",
               not scan(os.path.join(d, "ok.tex"))[0]),
              ("FAIL numeric table with a row and a column without bold and no bold note, and a word table",
               len(scan(os.path.join(d, "bad.tex"))[0]) == 3),
              ("FAIL cited after its float, a number in \\tiny, a header without an arrow, shared rows in another order",
               len(scan(os.path.join(d, "rules.tex"))[0]) == 4),
              ("PASS a two-line \\shortstack header with one arrow", not scan(os.path.join(d, "stack.tex"))[0]),
              ("PASS a \\multicolumn{2} cell inside a row does not shift the columns after it", not scan(os.path.join(d, "span.tex"))[0]),
              ("FAIL coloured bold: \\textcolor inside a table and a \\textbf redefinition",
               len(scan(os.path.join(d, "colour.tex"))[0]) == 2)]
    ok = 0
    for n, g in cases: ok += bool(g); print(("ok   " if g else "FAIL ") + n)
    print(f"selftest {ok}/{len(cases)}"); return 0 if ok == len(cases) else 1

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("file", nargs="?"); ap.add_argument("--label"); ap.add_argument("--heading")
    ap.add_argument("--max-words", type=int, default=12); ap.add_argument("--answers", default="Yes,No")
    ap.add_argument("--headers", default="Check,Answer,Evidence"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--all", action="store_true", help="check every table of a .tex draft, \\input followed")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if a.all:
        if not a.file: ap.error("FILE is required")
        probs, lines = scan(a.file)
        for l in lines: print(l)
        for p in probs: print("FAIL " + p)
        print(f"{'PASS' if not probs else 'REFUSED'} check-table-yesno --all: {len(lines)} tables, {len(probs)} problems ({a.file})")
        return 0 if not probs else 1
    if not a.file: ap.error("FILE is required")
    text = open(a.file, encoding="utf-8").read()
    rows = md_rows(text, a.heading) if a.file.endswith((".md", ".markdown")) else latex_rows(text, a.label)
    if rows is None: print(f"table not found in {a.file}"); return 2
    probs = check(rows, a.headers.split(","), a.answers.split(","), a.max_words)
    for p in probs: print("FAIL " + p)
    print(f"{'PASS' if not probs else 'REFUSED'} check-table-yesno: {len(rows) - 1} rows, {len(probs)} problems ({a.file})")
    return 0 if not probs else 1

if __name__ == "__main__": sys.exit(main())
