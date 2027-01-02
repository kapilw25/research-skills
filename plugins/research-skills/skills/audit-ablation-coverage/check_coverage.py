"""Mechanical half of /audit-ablation-coverage: inventory every experiment of a repo, then classify it per draft PDF. CPU, stdlib only.
    python3 check_coverage.py [draft.pdf | https://github.com/u/r/blob/b/x.pdf ...] [--profile P] [--root DIR] [--json OUT]
With no drafts on the command line, the profile's "drafts" list is used. GitHub blob URLs are fetched (as raw) into a fresh temp
dir. The inventory comes only from the profile (.claude/skill-profiles/audit-ablation-coverage.md, a ```json block, found by
walking up from the working directory, or --profile): TODO markdown tables with a status column, a per-draft plan table, result
file globs, config registries and queue files. Every inventory entry not claimed by a profile experiment is listed as UNMAPPED.

Classes per experiment x draft:
  TABLE / FIGURE / MENTION   finished, found in a table region, a figure region, or prose only (COVERED-table/-figure/-mention)
  MISSED                     finished, planned for this draft (or no plan), not found
  PLACEHOLDER                not finished, found next to n/a / pending / TBD (PENDING-placeholder)
  EARLY-T / -F / -M          not finished but already shown (table, figure, mention): check it is updated when it lands
  SKIPPED                    not found and the plan says this draft leaves it out, or the experiment is closed (reason shown)
  NOT-YET                    not finished, not found, nothing to do yet
  UNVERIFIED                 only registered (no status, no result file): the owner says what it is
  APPENDIX                   finished, shown only after the body (appendix, limitations): a gap, reviewers may stop at the page limit
Only body hits count as coverage: the body ends at the first Limitations / References / Ethics / Appendix heading (profile
"body_end" per draft overrides it). Number density: every body paragraph may print at most "max_numbers_paragraph" (4) numbers and
every sentence at most "max_numbers_sentence" (2); interval ends count, citation years, table/figure/section numbers and digits
inside names (Llama-3.1-8B, GSM8K, 5-shot) do not.
Exit code: 1 if any finished experiment is MISSED or APPENDIX in a draft that plans it, or a body paragraph or sentence is over its
number limit, else 0.
    python3 check_coverage.py --selftest     # the number counter on fixed cases
    python3 check_coverage.py --visuals      # remake the profile's pictures (one picture of every ablation, the boxed paper print)
    python3 check_coverage.py --links        # their GitHub links, pinned to the last commit; refuses a file that is not pushed"""
import argparse
import glob
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

SKILL = "audit-ablation-coverage"
RANK = {"planned": 0, "blocked": 1, "queued": 2, "running": 3, "done": 4}
DEFAULT_STATUS_RULES = [["⚪|not planned|closed|dropped", "closed"], ["✅|\\bdone\\b|finished", "done"],
                        ["\U0001f7e1|running|training", "running"], ["⏳|queued", "queued"], ["⛔|blocked", "blocked"],
                        ["\U0001f534|open|not started|planned|needs|todo", "planned"]]
PLACEHOLDER = r"\bn/a\b|\bpending\b|\bTBD\b|⏳|\?\?\?|\bplaceholder\b|\blands\b"
# Owner, Wed Dec 16 2026: "All results must be encapsulated under 8-pages, assuming reviewers will not read appendix ... each
# ablation must be covered at least at high level within main 8 pages", and "AUDIT whether too many NUMBERS (from results) are not
# making text paragraphs difficult to read". Picked limits: at most 2 numbers per sentence, at most 4 per body paragraph.
BODY_END = r"(?:[A-Z]?\d*\.?\s*)?(?:Limitations|References|Bibliography|Ethics Statement|Ethical Considerations|Broader Impacts?" \
           r"|Acknowledg(?:e)?ments|Appendix|Appendices|Supplementary Material)"
NUMBER = re.compile(r"(?<![\w.\-−+])[+\-−]?(?:\d+(?:[.,]\d+)*|\.\d+)%?(?![\w\-]|\.\d)")
NOT_A_RESULT = [r"\b(?:Tables?|Figs?\.|Figures?|Sections?|Sec\.|Eqs?\.|Equations?|Appendix|Propositions?|Corollary|Theorem|Lemma|Algorithm|Step)"
                r"~?\s*[A-Z]?\d+(?:\.\d+)*(?:\s*(?:and|to|,)\s*[A-Z]?\d+)*",
                r"\b(?:19|20)\d\d[a-z]?\b", r"\[\d+(?:[,\u2013-]\s*\d+)*\]",   # references, citation years, numeric citations
                r"(?<=[=<>\u2264\u2265\u2208])\s?[+\-\u2212]?\d+(?:\.\d+)?", r"(?<=[A-Za-z\u0370-\u03ff]\()[+\-\u2212]?\d+(?:\.\d+)?",
                r"(?<=\b[A-Za-z\u0370-\u03ff] )\d\b"]   # math: after =, <, in f(2), and subscripts that pdftotext splits off (I 0)
THEOREM = r"(?:Proof|Theorem|Proposition|Lemma|Corollary|Definition|Remark|Assumption)\b"


def numbers_in(text, ignore=()):
    """Numbers a reader has to parse in a sentence or paragraph (see the module docstring for what counts)."""
    t = text
    for rx in [*NOT_A_RESULT, *ignore]:
        t = re.sub(rx, " ", t)
    return NUMBER.findall(t)


def sentences(text):
    return [x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])", text) if x.strip()]


SELFTEST = [("Llama-3.1-8B and Qwen2.5-14B on GSM8K, 5-shot", 0), ("a gap of 0.27 to 0.36", 2), ("(Zhang et al., 2025) and Table 3", 0),
            ("+0.41 [0.39, 0.44]", 3), ("on 1,222 prompts, 96% refuse", 2), ("Tables 4 and 5, Section 2, Eq. 1", 0),
            ("selectivity \u22120.19 to 0.00", 2), ("top-p 0.9 and temperature 0.7", 2), ("Appendix Table 21 lists them", 0),
            ("trained only at I=1, from \u03c3(0) to \u03c3(2)", 0), ("for every I \u2260 I 0 , so", 0)]


def selftest():
    bad = [(t, n, len(numbers_in(t))) for t, n in SELFTEST if len(numbers_in(t)) != n]
    for t, n, got in bad:
        print(f"FAIL: {t!r}: expected {n}, got {got} {numbers_in(t)}")
    print(f"selftest: {len(SELFTEST) - len(bad)} of {len(SELFTEST)} pass")
    sys.exit(1 if bad else 0)


def find_profile(starts):
    for start in starts:
        for d in [start.resolve(), *start.resolve().parents]:
            p = d / ".claude" / "skill-profiles" / f"{SKILL}.md"
            if p.exists():
                return p
    return None


def load_profile(path):
    m = re.search(r"```json\s*\n(.*?)\n```", path.read_text(), re.DOTALL)
    if not m:
        sys.exit(f"FATAL: {path} has no ```json block")
    cfg = json.loads(m.group(1))
    for k in ("experiments", "inventory"):
        if k not in cfg:
            sys.exit(f"FATAL: {path}: profile needs '{k}'")
    return cfg


def clean(cell):
    return re.sub(r"\s+", " ", re.sub(r"^[^\w(\[]+", "", cell.replace("**", ""))).strip()


def md_table(path, heading):
    """Rows (list of cells) of the first pipe table after the markdown heading that contains `heading`."""
    lines = Path(path).read_text().splitlines()
    start = next((i for i, l in enumerate(lines) if l.lstrip().startswith("#") and heading.lower() in l.lower()), None)
    if start is None:
        sys.exit(f"FATAL: heading '{heading}' not found in {path}")
    rows, header, seen = [], None, False
    for l in lines[start + 1:]:
        if l.lstrip().startswith("#"):
            break
        if l.strip().startswith("|"):
            seen = True
            cells = [c.strip() for c in l.replace("\\|", "\x00").strip().strip("|").split("|")]
            cells = [c.replace("\x00", "|") for c in cells]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue
            if header is None:
                header = cells
            else:
                rows.append(cells)
        elif seen:
            break
    return header or [], rows


def status_of(cells, rules):
    """The status symbol a cell starts with wins ('⏳ code done, queued' is queued); then the first rule matching any word."""
    for c in cells:
        head = c.strip()[:3]
        for rx, st in rules:
            if re.search(rx, head, re.I) and not head[:1].isalnum():
                return st
    text = " ".join(cells)
    for rx, st in rules:
        if re.search(rx, text, re.I):
            return st
    return None


def fetch(url, tmp):
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/blob/(.+)$", url)
    raw = f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/{m.group(3)}" if m else url
    out = Path(tmp) / f"draft{len(list(Path(tmp).iterdir()))}_{Path(raw).name}"
    req = urllib.request.Request(raw, headers={"User-Agent": "research-skills-coverage/1"})
    with urllib.request.urlopen(req, timeout=60) as r, open(out, "wb") as f:
        f.write(r.read())
    if out.read_bytes()[:4] != b"%PDF":
        sys.exit(f"FATAL: {url} did not return a PDF")
    return out


def blocks_of(pdf):
    """Text blocks with page geometry (pdftotext -bbox-layout). A caption ('Table N:' / 'Figure N:') claims itself and every
    short-line block in its column above it, up to the first prose block (or below it, for captions set above the float)."""
    if not shutil.which("pdftotext"):
        sys.exit("FATAL: pdftotext not found (install poppler-utils)")
    r = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"], capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        sys.exit(f"FATAL: pdftotext {pdf}: {r.stderr[:200]}")
    box = r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"'
    out = []
    for pi, pg in enumerate(r.stdout.split("<page ")[1:], 1):
        for bm in re.finditer(r"<block " + box + r">(.*?)</block>", pg, re.S):
            lines = []
            for lm in re.finditer(r"<line " + box + r">(.*?)</line>", bm.group(5), re.S):
                words = [html.unescape(w) for w in re.findall(r"<word [^>]*>(.*?)</word>", lm.group(5), re.S)]
                lines.append((float(lm.group(3)) - float(lm.group(1)), " ".join(words)))
            if lines:
                x0, y0, x1, y1 = (float(bm.group(i)) for i in range(1, 5))
                text = re.sub(r"\s+", " ", re.sub(r"-\n(?=[a-z])", "", "\n".join(t for _, t in lines)))
                out.append({"page": pi, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "lines": lines, "text": text, "kind": "prose"})
    widths = sorted(w for b in out for w, t in b["lines"] if len(t.split()) >= 8)
    col = widths[len(widths) // 2] if widths else 240.0
    for b in out:
        toks = b["text"].split()
        numfrac = sum(bool(re.fullmatch(r"[+\-−]?\.?\d[\d.,%]*\S?", t)) for t in toks) / max(1, len(toks))
        mean_w = sum(w for w, _ in b["lines"]) / len(b["lines"])
        b["tabular"] = mean_w < 0.6 * col or numfrac >= 0.4
    # Running heads and feet (the paper title atop every ICML page) repeat on most pages; one sitting above a caption that is
    # set above its table used to be claimed as the table, so the rows below were never looked at (FactorJEPA ICML, Dec 7 2026).
    norm = lambda b: re.sub(r"[\d\s]+", " ", b["text"]).strip().lower()
    pages = {}
    for b in out:
        pages.setdefault(norm(b), set()).add(b["page"])
    n_pages = max((b["page"] for b in out), default=1)
    running = {t for t, ps in pages.items() if t and len(ps) >= max(3, n_pages // 2)}
    for c in out:
        m = re.match(r"(Table|Figure|Fig\.)\s*[A-Z]?\d+\s*[:.]", c["text"])   # also supplement labels: "Table S3:", "Figure A1."
        if not m:
            continue
        kind = "table" if m.group(1) == "Table" else "figure"
        c["kind"] = kind
        same = [b for b in out if b is not c and b["page"] == c["page"] and b["kind"] == "prose" and norm(b) not in running
                and min(b["x1"], c["x1"]) - max(b["x0"], c["x0"]) > 0.3 * (b["x1"] - b["x0"])]
        for direction in ("up", "down"):
            seq = sorted((b for b in same if (b["y1"] <= c["y0"] + 2 if direction == "up" else b["y0"] >= c["y1"] - 2)),
                         key=lambda b: -b["y1"] if direction == "up" else b["y0"])
            took = 0
            for b in seq:
                if not b["tabular"] and len(b["lines"]) > 1:
                    break
                b["kind"] = kind
                took += 1
            if took:
                break
    return out


def mark_body(blocks, end_rx=None):
    """b["body"]: the block sits before the first end heading (a short block matching BODY_END, or the profile's body_end). On the
    heading's page, a block counts as body when it lies in a column left of the heading or above it in the same column."""
    rx = re.compile(end_rx or BODY_END)
    head = next((b for b in blocks if len(b["text"].split()) <= 5 and rx.fullmatch(b["text"].strip())), None)
    for b in blocks:
        if head is None or b["page"] < head["page"]:
            b["body"] = True
        elif b["page"] > head["page"]:
            b["body"] = False
        else:
            b["body"] = b["x1"] <= head["x0"] + 5 or (b["x0"] < head["x1"] and b["y1"] <= head["y0"] + 2)
    return head


def paragraphs(blocks, ignore=()):
    """Body prose paragraphs in reading order; a block that does not end a sentence joins the next one that starts lower-case
    (a paragraph broken across a column or a page)."""
    out = []
    for b in blocks:
        if not b.get("body") or b["kind"] != "prose" or b["tabular"] or len(b["text"].split()) < 15:
            continue
        if re.match(THEOREM, b["text"]):   # a statement or proof: its digits are math, not results
            out.append({"page": b["page"], "text": b["text"], "math": True})
            continue
        if out and not out[-1].get("math") and not re.search(r"[.!?:)]\s*$", out[-1]["text"]) and re.match(r"[a-z(\[]", b["text"]):
            out[-1]["text"] += " " + b["text"]
            continue
        out.append({"page": b["page"], "text": b["text"]})
    out = [p for p in out if not p.get("math")]
    for p in out:
        p["nums"] = len(numbers_in(p["text"], ignore))
        p["worst"] = max(((len(numbers_in(s, ignore)), s) for s in sentences(p["text"])), default=(0, ""))
    return out


def find(blocks, keywords):
    hits = []
    for b in blocks:
        for k in keywords:
            m = re.search(k, b["text"], re.I)
            if m:
                s = b["text"]
                hits.append({"page": b["page"], "kind": b["kind"], "kw": k, "body": b.get("body", True),
                             "quote": s[max(0, m.start() - 25): m.end() + 35],
                             "placeholder": bool(re.search(PLACEHOLDER, s, re.I))})
                break
    return hits


def inventory(cfg, root):
    inv = cfg["inventory"]
    rules = inv.get("status_rules", DEFAULT_STATUS_RULES)
    todo, unclaimed = [], []
    for t in inv.get("todo_tables", []):
        hdr, rows = md_table(root / t["file"], t["heading"])
        for r in rows:
            name = clean(r[t.get("name_col", 0)])
            st_cells = [r[c] for c in t["status_cols"] if c < len(r)]
            todo.append({"table": t["heading"], "name": name, "status": status_of(st_cells, rules) or "planned",
                         "raw": clean(" ".join(st_cells)), "check": t.get("check_unmapped", True)
                         and not any(re.search(x, name, re.I) for x in t.get("ignore", []))})
    plan = {}
    if inv.get("plan_table"):
        p = inv["plan_table"]
        hdr, rows = md_table(root / p["file"], p["heading"])
        for r in rows:
            name = clean(r[0])
            note = clean(r[p["note_col"]]) if p.get("note_col") is not None else ""
            for dname, col_rx in p["columns"].items():
                col = next((i for i, h in enumerate(hdr) if re.search(col_rx, h, re.I)), None)
                if col is None:
                    sys.exit(f"FATAL: plan column /{col_rx}/ not in {hdr}")
                plan.setdefault(name, {})[dname] = ("yes" if re.search(p.get("yes", "✅"), r[col]) else "no", note)
    results = sorted({str(Path(f).relative_to(root)) for g in inv.get("results_globs", []) for f in glob.glob(str(root / g))})
    arms = []
    for reg in inv.get("registries", []):
        text = (root / reg["file"]).read_text().splitlines()
        inblock = reg.get("block") is None
        for l in text:
            if reg.get("block") and re.match(rf"^{re.escape(reg['block'])}:\s*$", l):
                inblock = True
                continue
            if inblock and reg.get("block") and re.match(r"^\S", l) and not l.startswith("#"):
                inblock = False
            m = re.match(reg.get("key_regex", r"^\s{2}([A-Za-z0-9_.\-]+):"), l) if inblock else None
            if m:
                arms.append(m.group(1))
    for q in inv.get("queue_files", []):
        for f in glob.glob(str(root / q["glob"])):
            for l in Path(f).read_text(errors="replace").splitlines():
                m = re.search(q["regex"], l)
                if m:
                    todo.append({"table": f"queue {Path(f).name}", "name": m.group(1), "status": q.get("status", "queued"),
                                 "raw": "queue", "check": True})
    return todo, plan, results, arms


def experiment_status(e, todo, results, arms):
    rows = [t for t in todo if e.get("todo") and re.search(e["todo"], t["name"], re.I)]
    res = [r for r in results if any(re.search(x, r) for x in e.get("results", []))]
    sts = [t["status"] for t in rows]
    if sts and all(s == "closed" for s in sts):
        st = "closed"
    elif [s for s in sts if s != "closed"]:
        st = min((s for s in sts if s != "closed"), key=RANK.get)
    else:
        st = "done" if res else ("registered" if any(a in arms for a in e.get("arms", [])) else e.get("status", "unknown"))
    if res and st in ("planned", "queued", "running") and not rows:
        st = "done"
    return st, rows, res


def classify(e, st, hits, plan_cell, draft, appendix_counts=False):
    late = [h for h in hits if not h["body"]]
    if st == "done" and not appendix_counts:
        hits = [h for h in hits if h["body"]]
    best = None
    for k in ("table", "figure", "prose"):
        if any(h["kind"] == k for h in hits):
            best = k
            hits = [h for h in hits if h["kind"] == k] + [h for h in hits if h["kind"] != k]
            break
    code = {"table": "T", "figure": "F", "prose": "M"}
    skip_reason = (e.get("skip", {}) or {}).get(draft)
    if plan_cell and plan_cell[0] == "no":
        skip_reason = skip_reason or f"plan leaves it out of this draft (row note: {plan_cell[1]})"
    if st == "done":
        if best:
            return {"table": "TABLE", "figure": "FIGURE", "prose": "MENTION"}[best], hits[0]
        if skip_reason:
            return "SKIPPED", skip_reason
        return ("APPENDIX", late[0]) if late else ("MISSED", None)
    if st == "closed":
        return ("SKIPPED", "closed: " + (e.get("reason") or "TODO row closed")) if not best else ("SKIPPED", "stated: " + hits[0]["quote"])
    if st in ("registered", "unknown"):
        return ("UNVERIFIED", hits[0] if best else "registry only, no status") if not best else ("EARLY-" + code[best], hits[0])
    if best:
        if any(h["placeholder"] for h in hits):
            return "PLACEHOLDER", next(h for h in hits if h["placeholder"])
        return "EARLY-" + code[best], hits[0]
    return ("SKIPPED", skip_reason) if skip_reason else ("NOT-YET", None)


def short(s, n):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return s if len(s) <= n else s[: n - 3] + "..."


def table(rows, header, widths):
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    out = [line, "| " + " | ".join(short(h, w).ljust(w) for h, w in zip(header, widths)) + " |", line]
    out += ["| " + " | ".join(short(c, w).ljust(w) for c, w in zip(r, widths)) + " |" for r in rows]
    return "\n".join(out + [line])


def git(root, *a):
    return subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True).stdout.strip()


def visuals(cfg, root, links):
    """Profile key "visuals": [{"name", "cmd", "out": [files]}], in order. Without links: run each cmd from the root and refuse a file it did not
    rewrite. With links: one line per file, view and download, pinned to the commit that holds it."""
    jobs = cfg.get("visuals")
    if not jobs:
        sys.exit('FATAL: the profile has no "visuals" list (SKILL.md, Step 6)')
    if links:
        repo = re.sub(r"^(?:https://(?:[^@/]*@)?github\.com/|git@github\.com:)|\.git$", "", git(root, "remote", "get-url", "origin"))
        for j in jobs:
            for o in j["out"]:
                sha = git(root, "log", "-1", "--format=%H", "--", o)
                if not sha or git(root, "status", "--porcelain", "--", o) or not git(root, "branch", "-r", "--contains", sha):
                    sys.exit(f"REFUSED: {o} is not committed and pushed yet")
                print(f"{j['name']}: {Path(o).name}\n  view      https://github.com/{repo}/blob/{sha}/{o}\n  download  https://github.com/{repo}/raw/{sha}/{o}")
        return
    for j in jobs:
        before = {o: (root / o).stat().st_mtime_ns if (root / o).exists() else 0 for o in j["out"]}
        print(f"== {j['name']}: {j['cmd']}", flush=True)
        if subprocess.run(j["cmd"], shell=True, cwd=root).returncode:
            sys.exit(f"REFUSED: {j['name']} failed")
        stale = [o for o in j["out"] if not (root / o).exists() or (root / o).stat().st_mtime_ns == before[o]]
        if stale:
            sys.exit(f"REFUSED: {j['name']} did not write {', '.join(stale)}")
    print("made: " + ", ".join(o for j in jobs for o in j["out"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("drafts", nargs="*")
    ap.add_argument("--profile")
    ap.add_argument("--root", help="project root the profile's paths are relative to (default: the folder holding .claude/)")
    ap.add_argument("--json")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--visuals", action="store_true", help="remake the profile's pictures")
    ap.add_argument("--links", action="store_true", help="GitHub links of the profile's pictures")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    prof = Path(a.profile) if a.profile else find_profile([Path.cwd()])
    if prof is None:
        sys.exit(f"FATAL: no .claude/skill-profiles/{SKILL}.md above {Path.cwd()} (or pass --profile)")
    cfg = load_profile(prof)
    root = Path(a.root).resolve() if a.root else (prof.resolve().parents[2] if prof.resolve().parent.name == "skill-profiles" else Path.cwd())
    if a.visuals or a.links:
        visuals(cfg, root, a.links)
        return
    todo, plan, results, arms = inventory(cfg, root)
    drafts = []
    tmp = None
    if a.drafts:
        for x in a.drafts:
            if x.startswith("http"):
                tmp = tmp or tempfile.mkdtemp(prefix="coverage_")
                drafts.append((Path(x).parent.name or "url", fetch(x, tmp)))
            else:
                drafts.append((Path(x).parent.name if Path(x).stem in ("0_main", "main") else Path(x).stem, Path(x)))
    else:
        drafts = [(d["name"], root / d["pdf"]) for d in cfg.get("drafts", [])]
    if not drafts:
        sys.exit("FATAL: no drafts given and none in the profile")
    blocks = {n: blocks_of(p) for n, p in drafts}
    dcfg = {d["name"]: d for d in cfg.get("drafts", [])}
    ends = {n: mark_body(blocks[n], dcfg.get(n, {}).get("body_end")) for n in blocks}
    names = [n for n, _ in drafts]
    alias = {d["name"]: d.get("plan_key", d["name"]) for d in cfg.get("drafts", [])}
    print(f"profile: {prof}\nroot: {root}\ninventory: {len(todo)} TODO rows, {len(plan)} plan rows, {len(results)} result files, "
          f"{len(arms)} registry entries")

    matrix, rows, details, failed, gaps = {}, [], [], False, []
    for e in cfg["experiments"]:
        st, trows, res = experiment_status(e, todo, results, arms)
        prow = next((v for k, v in plan.items() if e.get("plan") and re.search(e["plan"], k, re.I)), {})
        cells = []
        for n in names:
            hits = find(blocks[n], e["keywords"])
            cls, ev = classify(e, st, hits, prow.get(alias.get(n, n)), alias.get(n, n), cfg.get("appendix_counts", False))
            matrix.setdefault(e["id"], {})[n] = cls
            cells.append(cls)
            if cls in ("MISSED", "APPENDIX") and prow.get(alias.get(n, n), ("yes",))[0] == "yes":
                failed = True
            if st == "done" and cls in ("MISSED", "APPENDIX", "MENTION") and e.get("table_fit", True):
                gaps.append((e["name"], n, cls, f"p{ev['page']}: {ev['quote']}" if isinstance(ev, dict) else "not found"))
            if isinstance(ev, dict):
                details.append((e["id"], n, cls, f"p{ev['page']} [{ev['kind']}] {ev['quote']}"))
            elif ev:
                details.append((e["id"], n, cls, ev))
        rows.append((e["id"], short(e["name"], 30), st, *cells))

    w = max(10, max(len(n) for n in names) if len(names) < 5 else 11)
    print("\n== experiment x draft")
    print(table(rows, ["ID", "Experiment", "Status", *names], [14, 30, 10, *[w] * len(names)]))
    print("\n== body ends (coverage counts only what comes before)")
    print(table([(n, f"p{h['page']}: {h['text']}" if h else "no end heading found: the whole PDF counts as body") for n, h in ends.items()],
                ["Draft", "First heading after the body"], [22, 60]))
    print("\n== finished but MISSED, APPENDIX-only, or mention-only where a table would fit")
    print(table(gaps or [("-", "-", "-", "none")], ["Experiment", "Draft", "Class", "Evidence"], [30, 22, 8, 60]))
    print("\n== evidence (first hit per cell, or the skip reason)")
    print(table(details, ["ID", "Draft", "Class", "Evidence"], [14, 22, 11, 78]))

    claimed_todo = [t for t in todo if t["check"] and not any(e.get("todo") and re.search(e["todo"], t["name"], re.I) for e in cfg["experiments"])]
    claimed_res = [r for r in results if not any(re.search(x, r) for e in cfg["experiments"] for x in e.get("results", []))]
    claimed_arms = [x for x in arms if not any(x in e.get("arms", []) for e in cfg["experiments"])]
    un = [("todo", f"{t['table']}: {t['name']}", t["status"]) for t in claimed_todo] + \
         [("result", r, "file") for r in claimed_res] + [("registry", x, "entry") for x in claimed_arms]
    print("\n== UNMAPPED inventory (add to an experiment in the profile, or to its ignore list)")
    print(table(un or [("-", "none", "-")], ["Source", "Entry", "Status"], [8, 70, 8]))
    mp, ms = cfg.get("max_numbers_paragraph", 4), cfg.get("max_numbers_sentence", 2)
    dense, frozen = [], {n for n, pdf in drafts if dcfg.get(n, {}).get("frozen") or (Path(pdf).parent / "FROZEN").exists()}
    for n in names:
        if n in frozen:   # a submitted draft (FROZEN file next to its PDF, or "frozen": true) is not rewritten
            continue
        for p in paragraphs(blocks[n], cfg.get("number_ignore", [])):
            if p["nums"] > mp or p["worst"][0] > ms:
                dense.append((n, f"p{p['page']}", p["nums"], p["worst"][0], short(p["text"], 46), short(p["worst"][1], 60)))
    print(f"\n== number density: body paragraphs over {mp} numbers or with a sentence over {ms} (move the rest into a table); "
          f"frozen drafts skipped: {', '.join(sorted(frozen)) or 'none'}")
    print(table(dense or [("-", "-", "-", "-", "none", "-")], ["Draft", "Page", "Para", "Sent", "Paragraph opens", "Densest sentence"],
                [14, 4, 4, 4, 46, 60]))
    if a.json:
        Path(a.json).write_text(json.dumps({"matrix": matrix, "gaps": gaps, "unmapped": un, "number_density": dense}, indent=1))
    sys.exit(1 if failed or (dense and cfg.get("density_gate", True)) else 0)


if __name__ == "__main__":
    main()
