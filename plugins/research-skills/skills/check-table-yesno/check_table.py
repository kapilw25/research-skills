#!/usr/bin/env python3
"""check_table.py: refuse a check table that is not Check (yes/no question) | Answer (Yes or No) | Evidence (numbers).

A reviewer reads the Answer column top to bottom in seconds, then looks at the evidence only where it matters. The format breaks
quietly when someone writes "Partly clear" in the answer column, a label instead of a question, or evidence with no number.

    python3 -I check_table.py paper/sec/checks.tex --label tab:checks      # LaTeX: the tabular inside the table with this label
    python3 -I check_table.py README.md --heading "Checks"                 # Markdown: the first table under this heading
    python3 -I check_table.py FILE [--max-words 12] [--answers Yes,No] [--headers Check,Answer,Evidence]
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
        cells = [strip_tex(c) for c in re.split(r"(?<!\\)&", raw)]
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
        if len(r) != len(headers):
            probs.append(f"row {n}: {len(r)} cells, expected {len(headers)}: {r}"); continue
        q, a, e = r[0], r[1], r[2] if len(r) > 2 else ""
        if not q.rstrip().endswith("?"): probs.append(f"row {n}: check is not a question (ends without '?'): {q!r}")
        words = len(re.sub(r"\\[A-Za-z]+\{?\}?", "x", q).split())
        if words > max_words: probs.append(f"row {n}: question has {words} words (max {max_words}): {q!r}")
        if a.strip() not in answers: probs.append(f"row {n}: answer is {a!r}, must be one of {answers} (split a mixed result into two questions)")
        if len(headers) > 2 and not re.search(r"\d|\\[A-Za-z]{2,}", e): probs.append(f"row {n}: evidence has no number or number macro: {e!r}")
    return probs

def selftest():
    good = r"""\begin{table*}\begin{tabular}{p{2in}cp{4in}}
\toprule
Check & Answer & Evidence \\
\midrule
Do raters confirm the grader's passes? & Yes & passes 10/10 confirmed \\
Does a random agent score zero? & Yes & 0 steps in \rcWalks{} chains \\
\bottomrule\end{tabular}\caption{x}\label{tab:checks}\end{table*}"""
    bad = good.replace("& Yes & passes", "& Partly & passes").replace("Does a random agent score zero?", "Random-policy control")
    md = "## Checks\n\n| Check | Answer | Evidence |\n|---|---|---|\n| Does it pass? | No | 0 of 11 |\n"
    cases = [("PASS good LaTeX table", not check(latex_rows(good, "tab:checks"), ["Check", "Answer", "Evidence"], ["Yes", "No"], 12)),
             ("FAIL 'Partly' answer and a label instead of a question", len(check(latex_rows(bad, "tab:checks"), ["Check", "Answer", "Evidence"], ["Yes", "No"], 12)) == 2),
             ("PASS Markdown table under a heading", not check(md_rows(md, "Checks"), ["Check", "Answer", "Evidence"], ["Yes", "No"], 12))]
    ok = 0
    for n, g in cases: ok += bool(g); print(("ok   " if g else "FAIL ") + n)
    print(f"selftest {ok}/{len(cases)}"); return 0 if ok == len(cases) else 1

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("file", nargs="?"); ap.add_argument("--label"); ap.add_argument("--heading")
    ap.add_argument("--max-words", type=int, default=12); ap.add_argument("--answers", default="Yes,No")
    ap.add_argument("--headers", default="Check,Answer,Evidence"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: return selftest()
    if not a.file: ap.error("FILE is required")
    text = open(a.file, encoding="utf-8").read()
    rows = md_rows(text, a.heading) if a.file.endswith((".md", ".markdown")) else latex_rows(text, a.label)
    if rows is None: print(f"table not found in {a.file}"); return 2
    probs = check(rows, a.headers.split(","), a.answers.split(","), a.max_words)
    for p in probs: print("FAIL " + p)
    print(f"{'PASS' if not probs else 'REFUSED'} check-table-yesno: {len(rows) - 1} rows, {len(probs)} problems ({a.file})")
    return 0 if not probs else 1

if __name__ == "__main__": sys.exit(main())
