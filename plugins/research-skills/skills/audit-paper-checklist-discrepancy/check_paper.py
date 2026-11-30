"""Mechanical half of /audit-paper-checklist-discrepancy: one checklist table per draft, plus a cross-draft table. CPU, stdlib only.
    python3 check_paper.py <draft.pdf|draft.tex> [more drafts ...] [--profile P] [--root DIR] [--json OUT]
A draft is a PDF, or a .tex whose PDF (same stem) and .log sit next to it. Tools used: pdftotext, pdfinfo, pdffonts (poppler).
Project facts (page limit, anonymity, baseline names, identity terms, macro rule) come from the project's profile,
.claude/skill-profiles/audit-paper-checklist-discrepancy.md (a ```json block), found by walking up from each draft and from the
working directory, or given with --profile. Rows the script cannot judge are printed as REVIEW with a hint; the skill run (Claude
reading the pages) turns every REVIEW into PASS, FAIL or N/A before the table goes to the owner.
Exit code: 1 if any draft has a mechanical FAIL, else 0."""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = "audit-paper-checklist-discrepancy"
DEFAULTS = {
    "page_limit": None,                 # body pages (references excluded); null = N/A
    "page_limit_from": None,            # {"file": "venue.tex", "regex": "% pages: (\\d+)"} next to the .tex, overrides page_limit
    "references_heading": r"^(References|Bibliography)\s*$",
    "limitations_heading": r"^(\d+\s*)?(Limitations?|Scope and (Limits|Next Steps)|Limitations and .*|Broader Impact.*)\s*$",
    "anonymous": False,
    "identity_terms": [],               # strings that must not appear in an anonymous draft (names, handles, e-mails)
    "baselines": [],                    # names every draft must mention (regexes, case-insensitive)
    "max_abstract_numbers": 6,
    "model_names": [],                  # regexes for names whose digits are not numbers (ResNet-50, GPT-4o)
    "numbers_as_macros": False,         # typed decimals in .tex bodies are a FAIL (outside macro_files)
    "macro_files": [],                  # file names allowed to hold typed numbers
    "overfull_pt": 1.0,                 # overfull boxes wider than this many pt are listed
    "stock_words": ["delve", "pivotal", "seamless", "underscore", "showcase", "intricate", "tapestry", "realm",
                    "furthermore", "moreover", "notably", "leverage", "crucial", "meticulous"],
    "llm_disclosure_regex": r"(large language model|LLM|AI assistan|generative AI|ChatGPT|Claude|Gemini)",
    "ignore_line_regex": None,          # PDF lines the kit prints on every paper (review notice, copyright slug); never evidence
    "em_dash_ignore_regex": None,       # lines whose em dash the kit itself typesets (e.g. an AAAI \link line)
}
IGNORE = None
NUM = r"(?<![\w.])[+\-\u2212]?\d+(?:[.,]\d+)*%?"
REFS = r"(?:Section|Table|Figure|Fig\.|Eq\.|Appendix)~?\s*\d+[a-z]?|\((?:[^()]*et al\.[^()]*|[^()]*\b(19|20)\d\d[a-z]?)\)|\b(19|20)\d\d[a-z]?\b"


def find_profile(starts):
    for start in starts:
        for d in [start.resolve(), *start.resolve().parents]:
            p = d / ".claude" / "skill-profiles" / f"{SKILL}.md"
            if p.exists():
                return p
    return None


def load_profile(path):
    cfg = dict(DEFAULTS)
    if path is None:
        return cfg
    m = re.search(r"```json\s*\n(.*?)\n```", path.read_text(), re.DOTALL)
    if not m:
        sys.exit(f"FATAL: {path} has no ```json block")
    user = json.loads(m.group(1))
    unknown = set(user) - set(DEFAULTS) - {"drafts", "notes"}
    if unknown:
        sys.exit(f"FATAL: {path}: unknown profile keys {sorted(unknown)}")
    cfg.update(user)
    return cfg


def run(cmd):
    if not shutil.which(cmd[0]):
        sys.exit(f"FATAL: {cmd[0]} not found (install poppler-utils)")
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        sys.exit(f"FATAL: {' '.join(cmd)}: {r.stderr.strip()[:300]}")
    return r.stdout


def short(s, n=70):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 3] + "..."


def read_tex(tex, seen=None):
    """Concatenate a .tex and everything it \\input/\\include's, comments dropped; returns [(file, lineno, line)]."""
    seen = seen if seen is not None else set()
    tex = tex.resolve()
    if tex in seen or not tex.exists():
        return []
    seen.add(tex)
    out = []
    for i, raw in enumerate(tex.read_text(errors="replace").splitlines(), 1):
        line = re.sub(r"(?<!\\)%.*", "", raw)
        out.append((tex, i, line))
        for m in re.finditer(r"\\(?:input|include)\{([^}]+)\}", line):
            p = (tex.parent / m.group(1))
            p = p if p.suffix == ".tex" else p.with_suffix(".tex")
            out += read_tex(p, seen)
    return out


class Draft:
    def __init__(self, arg):
        p = Path(arg)
        if p.suffix == ".tex":
            self.tex, self.pdf = p, p.with_suffix(".pdf")
        else:
            self.pdf = p
            self.tex = p.with_suffix(".tex") if p.with_suffix(".tex").exists() else None
        if not self.pdf.exists():
            sys.exit(f"FATAL: no PDF at {self.pdf} (build the draft first)")
        self.log = self.pdf.with_suffix(".log") if self.pdf.with_suffix(".log").exists() else None
        self.blg = self.pdf.with_suffix(".blg") if self.pdf.with_suffix(".blg").exists() else None
        self.name = self.pdf.parent.name if self.pdf.stem in ("0_main", "main", "paper") else self.pdf.stem
        self.pages = run(["pdftotext", str(self.pdf), "-"]).split("\f")
        if self.pages and not self.pages[-1].strip():
            self.pages = self.pages[:-1]
        self.lines = [(pi + 1, li + 1, ln) for pi, pg in enumerate(self.pages) for li, ln in enumerate(pg.split("\n"))]
        if IGNORE:
            self.lines = [x for x in self.lines if not re.search(IGNORE, x[2])]
        self.texlines = read_tex(self.tex) if self.tex else []

    def grep(self, pattern, flags=re.I):
        return [(p, l, s) for p, l, s in self.lines if re.search(pattern, s, flags)]


def where(hit):
    return f"p{hit[0]} l{hit[1]}: '{short(hit[2], 46)}'"


def tex_where(hit, root):
    f, i, s = hit
    try:
        f = f.relative_to(root)
    except ValueError:
        f = f.name
    return f"{f}:{i} '{short(s, 40)}'"


def ref_page(d, cfg):
    for pi, pg in enumerate(d.pages):
        lines = pg.split("\n")
        for li, ln in enumerate(lines):
            if re.match(cfg["references_heading"], ln.strip()):
                before = sum(len(x) for x in lines[:li])
                return pi + 1, before
    return None, None


def page_limit(d, cfg):
    spec = cfg.get("page_limit_from")
    if spec and d.tex:
        f = d.tex.parent / spec["file"]
        if f.exists():
            m = re.search(spec["regex"], f.read_text())
            if m:
                return int(m.group(1)), f"{spec['file']}"
    return cfg.get("page_limit"), "profile"


def abstract_text(d):
    full = "\n".join(d.pages[:2])
    m = re.search(r"\bAbstract\b\s*\n(.*?)\n\s*(1\s*\n+\s*)?(1\.?\s+)?Introduction\b", full, re.S)
    return m.group(1) if m else None


def numbers(s, cfg):
    names = "|".join(cfg["model_names"]) or r"(?!x)x"
    s = re.sub(REFS, " ", re.sub(names, " ", s))
    return re.findall(NUM, s)


def checks(d, cfg, root):
    """Return rows: (id, item, status, evidence, fix)."""
    R = []
    text = "\n".join(d.pages)
    flat = re.sub(r"-\n(?=[a-z])", "", text)
    flat1 = re.sub(r"\s+", " ", flat)
    rp, before = ref_page(d, cfg)
    body_pages = (rp if before and before > 400 else rp - 1) if rp else len(d.pages)
    absx = abstract_text(d)

    # C01-C02 claims / consistency: judgment, with the abstract numbers' traceability as evidence
    R.append(("C01", "Claims match evidence", "REVIEW", "read abstract + contributions vs tables", "weaken or support each claim"))
    if absx:
        nums = numbers(absx, cfg)
        body = flat1.replace(re.sub(r"\s+", " ", absx), " ")
        untraced = [n for n in nums if n.rstrip("%") not in body]
        R.append(("C02", "Abstract numbers recur in body", "FAIL" if untraced else "PASS",
                  f"{len(nums)} numbers, untraced: {', '.join(untraced[:5]) or 'none'}",
                  "every abstract number must appear in a table or the body" if untraced else "-"))
        lim = cfg["max_abstract_numbers"]
        R.append(("C03", f"Abstract number load (<= {lim})", "FAIL" if len(nums) > lim else "PASS",
                  f"{len(nums)}: {', '.join(nums[:8])}", "keep the 2-3 numbers a reader must remember" if len(nums) > lim else "-"))
    else:
        R.append(("C02", "Abstract numbers recur in body", "REVIEW", "abstract not found by pdftotext", "check by hand"))
        R.append(("C03", "Abstract number load", "REVIEW", "abstract not found", "check by hand"))
    R.append(("C04", "Abstract, intro, conclusion agree", "REVIEW", "compare claims in the 3 places", "same claims, same numbers"))

    # C05 limitations
    lh = d.grep(cfg["limitations_heading"], 0)
    lw = d.grep(r"\blimitation", re.I)
    R.append(("C05", "Limitations stated", "PASS" if lh else ("REVIEW" if lw else "FAIL"),
              where(lh[0]) if lh else (where(lw[0]) if lw else "no limitations heading or word"),
              "-" if lh else "add a Limitations (or Scope) section"))

    # C06 numbers traceable in source: typed numbers vs macros
    if cfg["numbers_as_macros"] and d.texlines:
        allowed = set(cfg["macro_files"])
        names = "|".join(cfg["model_names"]) or r"(?!x)x"
        skip = (r"^\s*/|\\(pdfinfo|usepackage|documentclass|setlength|vspace|hspace|includegraphics|resizebox|scalebox|definecolor|"
                r"newcommand|renewcommand|def)\b|width=|\d+(pt|em|ex|cm|mm|in)\b|\\textwidth|\\linewidth")
        typed = []
        for h in d.texlines:
            if h[0].name in allowed or re.search(skip, h[2]):
                continue
            s = re.sub(names, " ", h[2])
            if re.search(r"(?<![\w\\{.])\d+\.\d+(?![\w}])", s):
                typed.append(h)
        files = sorted({h[0].name for h in typed})
        R.append(("C06", "Numbers come from macros (.tex)", "FAIL" if typed else "PASS",
                  f"{len(typed)} lines in {', '.join(files[:3])}; first {tex_where(typed[0], root)}" if typed else "no typed decimals outside macro files",
                  "move each typed number into the macro file" if typed else "-"))
    else:
        R.append(("C06", "Every number traceable to a result", "REVIEW", "no .tex or numbers_as_macros off",
                  "trace each table number to a results file"))

    # C07 seeds / variance / CIs
    v = d.grep(r"(\bseeds?\b|\bruns?\b.*\b(mean|std)|±|standard (deviation|error)|confidence interval|\bbootstrap|\b95\s?%|error bars?)")
    R.append(("C07", "Seeds, variance, CIs reported", "PASS" if v else "FAIL", where(v[0]) if v else "no seed/CI/std wording",
              "-" if v else "report seeds and an interval per headline number"))
    seeds = d.grep(r"\bseeds?\b|independent runs|training runs?\b")
    R.append(("C08", "Run-to-run variance (seeds)", "PASS" if seeds else "REVIEW",
              where(seeds[0]) if seeds else "no 'seed' in the PDF; CIs may be over test items only",
              "-" if seeds else "state the number of seeds, or that one run per config is a limit"))

    # C09 baselines named
    if cfg["baselines"]:
        miss = [b for b in cfg["baselines"] if not re.search(b, flat1, re.I)]
        R.append(("C09", "Baselines named", "FAIL" if miss else "PASS",
                  f"missing: {', '.join(miss)}" if miss else f"all {len(cfg['baselines'])} named",
                  "name every baseline the results compare" if miss else "-"))
    else:
        R.append(("C09", "Baselines named and fair", "REVIEW", "no baselines list in profile", "same data, budget, tuning"))
    R.append(("C10", "Baselines fair (data, budget, tuning)", "REVIEW", "read the protocol paragraph", "state equal budgets"))

    # C11 ablations
    ab = d.grep(r"\bablat|where the gain comes from|\bwithout\b.*\b(stage|component)")
    R.append(("C11", "Ablations present", "PASS" if ab else "REVIEW", where(ab[0]) if ab else "no ablation wording",
              "-" if ab else "run /audit-ablation-coverage"))

    # C12 dataset docs, license, ethics
    lic = d.grep(r"\blicen[cs]e|\bCC[- ]BY|\bterms of (use|service)")
    eth = d.grep(r"\bethic|\bconsent|\bprivacy|\bIRB\b|\bfaces?\b.*\b(blur|remov)|personal(ly)? identif")
    R.append(("C12", "Dataset license stated", "PASS" if lic else "FAIL", where(lic[0]) if lic else "no license wording",
              "-" if lic else "state source and release license"))
    R.append(("C13", "Ethics, consent, privacy", "PASS" if eth else "FAIL", where(eth[0]) if eth else "no ethics/privacy wording",
              "-" if eth else "add an ethics or responsible-use sentence"))

    # C14 reproducibility
    code = d.grep(r"(github|hugging ?face|zenodo|osf\.io|code (is|will be) (available|released)|release[sd]?\b.*\bcode|anonymous\.4open)")
    if not code:
        code = [(0, 0, "tex link " + m.group(0)) for h in d.texlines
                for m in [re.search(r"\\(href|url|link|pdfstartlink)\b.*?(github|huggingface|zenodo|4open)\S*", h[2])] if m]
    comp = d.grep(r"\b(GPU|A100|H100|RTX|TPU|GPU[- ]hours?|hours? on)\b", 0)
    R.append(("C14", "Code/data release", "PASS" if code else "FAIL", where(code[0]) if code else "no code or data link",
              "-" if code else "add an anonymous code/data link"))
    R.append(("C15", "Compute stated", "PASS" if comp else "FAIL", where(comp[0]) if comp else "no GPU type or hours",
              "-" if comp else "state GPU type, count and hours"))

    # C16 figures/tables referenced
    caps = sorted({(m.group(1), m.group(2)) for m in re.finditer(r"^(Table|Figure)\s+(\d+)\s*:", text, re.M)})
    unref = [f"{k} {n}" for k, n in caps
             if not re.search(rf"\b{'(Table|Tab\\.)' if k == 'Table' else '(Figure|Fig\\.)'}~?\s*{n}\b(?!\s*:)", flat1)]
    R.append(("C16", "Every figure/table referenced", "FAIL" if unref else "PASS",
              f"{len(caps)} captions, unreferenced: {', '.join(unref) or 'none'}", "cite each in the text" if unref else "-"))
    R.append(("C17", "Figures/tables legible at 100%", "REVIEW", "render pages at 96 dpi (pdftoppm -r 96)",
              "fonts >= 7 pt in figures"))

    # C18 references complete
    q = d.grep(r"\[\?\]|\(\?\)|\?\?")
    und, cite_miss = [], []
    if d.log:
        lt = d.log.read_text(errors="replace")
        und = re.findall(r"LaTeX Warning: (?:Reference|Citation) [`']([^']+)' .*?undefined", lt)
    if d.texlines:
        keys = {k.strip() for h in d.texlines for m in re.finditer(r"\\(?:no)?cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}", h[2])
                for k in m.group(1).split(",")}
        bibs = [m.group(1) for h in d.texlines for m in re.finditer(r"\\bibliography\{([^}]+)\}", h[2])]
        have = set()
        for b in ",".join(bibs).split(","):
            if b.strip():
                bp = (d.tex.parent / b.strip()).with_suffix(".bib")
                if bp.exists():
                    have |= set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", bp.read_text(errors="replace")))
        cite_miss = sorted(k for k in keys if k and k != "*" and have and k not in have)
    if d.blg:
        cite_miss += re.findall(r"didn't find a database entry for \"([^\"]+)\"", d.blg.read_text(errors="replace"))
    bad = len(q) + len(und) + len(cite_miss)
    ev = []
    if q:
        ev.append(f"{len(q)} '[?]/??' e.g. {where(q[0])}")
    if und:
        ev.append(f"log undefined: {', '.join(sorted(set(und))[:4])}")
    if cite_miss:
        ev.append(f"cite keys not in bib: {', '.join(sorted(set(cite_miss))[:4])}")
    R.append(("C18", "References resolve (no [?], ??)", "FAIL" if bad else "PASS",
              "; ".join(ev) or f"0 '[?]', 0 undefined{' (no .log)' if not d.log else ''}",
              "fix the key or add the bib entry, rebuild twice" if bad else "-"))

    # C19 URLs split across lines
    split = []
    for (p, l, s), nxt in zip(d.lines, d.lines[1:] + [(0, 0, "")]):
        m = re.search(r"(https?://\S+|www\.\S+)$", s.strip())
        if m and nxt[2].strip() and (m.group(1).endswith(("/", "-", ".", "_")) or re.match(r"^[\w\-./~%?=&#]+(\s|$)", nxt[2].strip())
                                    and "/" in nxt[2].split()[0] + m.group(1)[-1]):
            split.append((p, l, m.group(1) + " | " + nxt[2].strip().split()[0]))
    nurl = sum(len(re.findall(r"\\url\{", h[2])) for h in d.texlines)
    nhref = sum(len(re.findall(r"\\href\{", h[2])) for h in d.texlines)
    R.append(("C19", "No raw URL broken across lines", "FAIL" if split else "PASS",
              (where(split[0]) + (f" (+{len(split) - 1})" if len(split) > 1 else "")) if split else f"0 split; \\url {nurl}, \\href {nhref}",
              "short visible label + link (\\href; pdfTeX link if the kit bans hyperref)" if split else "-"))

    # C20 page limit
    lim, src = page_limit(d, cfg)
    if lim is None:
        R.append(("C20", "Page limit", "N/A", f"{len(d.pages)} pages, body {body_pages}; no limit in profile", "-"))
    else:
        R.append(("C20", f"Page limit ({lim} body, {src})", "FAIL" if body_pages > lim else "PASS",
                  f"{len(d.pages)} pages; references start p{rp if rp else '?'}; body {body_pages}",
                  "cut body text, never shrink fonts" if body_pages > lim else "-"))

    # C21 anonymity
    if cfg["anonymous"]:
        info = run(["pdfinfo", str(d.pdf)])
        author = re.search(r"^Author:\s*(.*)$", info, re.M)
        author = author.group(1).strip() if author else ""
        hits = [(t, d.grep(re.escape(t))) for t in cfg["identity_terms"]]
        hits = [(t, h) for t, h in hits if h]
        tex_ack = [h for h in d.texlines if re.search(r"\\(section\*?|paragraph)\{Acknowledg", h[2])]
        bad = bool(author and author.lower() not in ("anonymous", "anonymous submission")) or hits or tex_ack
        ev = []
        if author:
            ev.append("pdfinfo Author set")
        if hits:
            ev.append(f"{len(hits)} identity term(s) found, first at {where(hits[0][1][0])[:12]}")
        if tex_ack:
            ev.append("acknowledgements section present")
        R.append(("C21", "Anonymous (double-blind)", "FAIL" if bad else "PASS",
                  "; ".join(ev) or f"Author empty, 0 of {len(cfg['identity_terms'])} identity terms",
                  "remove names, links, acknowledgements; clear PDF metadata" if bad else "-"))
    else:
        R.append(("C21", "Anonymous (double-blind)", "N/A", "profile: not anonymous", "-"))

    # C22 AI-tell prose (light count; full pass is /audit-ai-signatures)
    em = [h for h in d.grep("\u2014") if not (cfg["em_dash_ignore_regex"] and re.search(cfg["em_dash_ignore_regex"], h[2]))]
    tex_em = [h for h in d.texlines if "---" in h[2]]
    stock = sorted({w for w in cfg["stock_words"] if re.search(rf"\b{w}\b", flat1, re.I)})
    semis = len(re.findall(r";\s", flat1.split("References")[0]))
    R.append(("C22", "AI-tell prose (em dash, stock words)", "FAIL" if em or tex_em else ("REVIEW" if stock else "PASS"),
              f"em dash PDF {len(em)}{' e.g. ' + where(em[0]) if em else ''}, tex '---' {len(tex_em)}; stock: {', '.join(stock[:4]) or 'none'}; semicolons {semis}",
              "rewrite with commas, colons or parentheses; run /audit-ai-signatures" if em or tex_em or stock else "-"))

    # C23 overfull boxes
    if d.log:
        ov = [float(x) for x in re.findall(r"Overfull \\[hv]box \(([\d.]+)pt too", d.log.read_text(errors="replace"))]
        big = [x for x in ov if x > cfg["overfull_pt"]]
        R.append(("C23", f"No overfull box > {cfg['overfull_pt']} pt", "FAIL" if big else "PASS",
                  f"{len(ov)} overfull, {len(big)} over limit{', max %.1fpt' % max(big) if big else ''}",
                  "rephrase or allow a break at the reported line" if big else "-"))
    else:
        R.append(("C23", "No overfull boxes", "N/A", "no .log next to the PDF", "-"))

    # C24 fonts
    fonts = run(["pdffonts", str(d.pdf)]) if shutil.which("pdffonts") else ""
    t3 = len(re.findall(r"\bType 3\b", fonts))
    R.append(("C24", "Embedded Type 1/TrueType fonts", "FAIL" if t3 else "PASS", f"{t3} Type 3 fonts",
              "re-export figures with fonttype 42" if t3 else "-"))

    # C25 LLM / AI use statement
    llm = d.grep(cfg["llm_disclosure_regex"], 0)
    R.append(("C25", "LLM-use statement (if venue asks)", "REVIEW", where(llm[0]) if llm else "no LLM wording in the PDF",
              "check the venue rule; add one sentence if required"))
    return R


def table(rows, header, widths):
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    out = [line, "| " + " | ".join(h.ljust(w)[:w] for h, w in zip(header, widths)) + " |", line]
    for r in rows:
        out.append("| " + " | ".join(short(str(c), w).ljust(w) for c, w in zip(r, widths)) + " |")
    out.append(line)
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("drafts", nargs="+")
    ap.add_argument("--profile")
    ap.add_argument("--root", help="project root for relative paths in the output (default: cwd)")
    ap.add_argument("--json", help="also write all rows as JSON here")
    a = ap.parse_args()
    prof = Path(a.profile) if a.profile else find_profile([Path.cwd(), *[Path(x).parent for x in a.drafts]])
    cfg = load_profile(prof)
    global IGNORE
    IGNORE = cfg["ignore_line_regex"]
    root = Path(a.root).resolve() if a.root else Path.cwd().resolve()
    print(f"profile: {prof or 'none (defaults)'}")
    results, fail = {}, False
    for arg in a.drafts:
        d = Draft(arg)
        rows = checks(d, cfg, root)
        results[d.name] = rows
        nf = sum(r[2] == "FAIL" for r in rows)
        fail |= nf > 0
        print(f"\n== {d.name}  ({d.pdf.name}, {len(d.pages)} pages; FAIL {nf}, REVIEW {sum(r[2] == 'REVIEW' for r in rows)})")
        print(table(rows, ["ID", "Checklist item", "Status", "Evidence (page/line)", "Fix"], [3, 32, 6, 62, 40]))
    if len(results) > 1:
        names = list(results)
        ids = [r[:2] for r in results[names[0]]]
        rows = []
        for i, (cid, item) in enumerate(ids):
            st = [results[n][i][2] for n in names]
            rows.append((cid, item, *st, "DIFFERS" if len(set(st)) > 1 else "same"))
        print("\n== cross-draft")
        print(table(rows, ["ID", "Checklist item", *[n[:12] for n in names], "Across"], [3, 32, *[12] * len(names), 7]))
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=1))
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
