#!/usr/bin/env python3
"""audit_drafts.py: screenshot every page of every open draft, then refuse the set when any draft has a blank or near-empty
page, a figure or table caption that differs from the same caption in another draft, a figure or table the other drafts all
carry, a finished ablation missing, a failed project gate (overclaim, banned claims, ...) or robotic tone.

Nothing about a project is written here. The project's profile, `.claude/skill-profiles/audit-draft-pages.md` (one ```json
block, read from the current directory upward), names the drafts and the project's own gates:

  {"drafts": [{"name": "A", "pdf": "path/a.pdf", "tex": "path/a.tex", "build": "bash path/build.sh"}],
   "min_page_fill": 0.55,            # ink span / page height below which a page (not the last) counts as near-empty
   "caption_words": 6,               # captions whose first N words match are "the same figure" and must match in full
   "caption_allow_differ": [],       # regexes on a caption's first words: allowed to differ between drafts
   "required_captions": [],          # regexes every draft must carry in some caption
   "gates": [{"name": "overclaim", "cmd": "python3 tools/overclaim.py {pdf}"}],
   "coverage": true,                 # run the sibling audit-ablation-coverage check on all drafts
   "tone": true}                     # run the sibling audit-robotic-tone check on each draft's .tex

  python3 audit_drafts.py [--build] [--out DIR] [--profile FILE]     exit 1 on any FAIL; writes DIR/report.md and DIR/report.json
"""
import glob, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = {"drafts", "min_page_fill", "caption_words", "caption_allow_differ", "required_captions", "gates", "coverage", "tone"}
CAP_MAX = 80   # words compared per caption
CAP = re.compile(r"^\s*(Figure|Fig\.|Table|TABLE)\s+([0-9]+|[IVXL]+)\s*[.:]?\s*(.*)$")


def find_profile(start):
    d = os.path.abspath(start)
    while True:
        p = os.path.join(d, ".claude", "skill-profiles", "audit-draft-pages.md")
        if os.path.exists(p): return p, d
        if os.path.dirname(d) == d: sys.exit("audit_drafts: no .claude/skill-profiles/audit-draft-pages.md found from here upward")
        d = os.path.dirname(d)


def load_profile(path):
    m = re.search(r"```json\n(.*?)\n```", open(path, encoding="utf-8").read(), re.S)
    if not m: sys.exit(f"audit_drafts: no ```json block in {path}")
    prof = json.loads(m.group(1))
    bad = set(prof) - KEYS
    if bad: sys.exit(f"audit_drafts: unknown profile keys {sorted(bad)}")
    if not prof.get("drafts"): sys.exit("audit_drafts: the profile lists no drafts")
    return prof


def run(cmd, cwd):
    p = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def shoot(pdf, out):
    os.makedirs(out, exist_ok=True)
    for f in glob.glob(os.path.join(out, "page-*.png")): os.remove(f)
    subprocess.run(["pdftoppm", "-r", "96", "-png", pdf, os.path.join(out, "page")], capture_output=True)
    return sorted(glob.glob(os.path.join(out, "page-*.png")))


def fill(png):
    from PIL import Image
    im = Image.open(png).convert("L"); im = im.resize((max(1, im.width // 3), max(1, im.height // 3))); w, h = im.size; px = im.load()
    rows = [y for y in range(h) if any(px[x, y] < 200 for x in range(w))]
    return (rows[-1] - rows[0] + 1) / h if rows else 0.0


def captions(pdf):
    lines = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout.split("\n")
    caps, i = [], 0
    while i < len(lines):
        m = CAP.match(lines[i])
        if m:
            kind = "table" if m.group(1).lower().startswith("tab") else "figure"
            text, j = m.group(3).strip(), i + 1
            while j < len(lines) and lines[j].strip():
                text += " " + lines[j].strip(); j += 1
            if not text and j + 1 < len(lines):        # IEEE: "TABLE II" alone, caption on the next paragraph
                j += 1
                while j < len(lines) and lines[j].strip():
                    text += " " + lines[j].strip(); j += 1
            text = " ".join(re.sub(r"\s+", " ", text).split()[:CAP_MAX])   # pdftotext may run a caption into the next paragraph
            if len(text.split()) >= 4: caps.append({"kind": kind, "label": f"{m.group(1)} {m.group(2)}", "text": text})
            i = j
        else:
            i += 1
    return caps


def norm(t):
    """Caption words with case, spaces and punctuation ignored: small-caps captions (IEEE tables print 'A LL WHOLE - CHAIN')
    and hyphen breaks compare equal to the same caption set in normal type. Returns 8-letter chunks so caption_words still works."""
    t = re.sub(r"\b(table|tab|figure|fig)\.?\s*(\d+|[ivxl]+)\b", r"\1#", t.lower())   # templates number tables 1 or I
    s = re.sub(r"[^a-z0-9#]", "", t)
    return [s[i:i + 8] for i in range(0, len(s), 8)]


def main(a):
    prof_path = a[a.index("--profile") + 1] if "--profile" in a else None
    prof_path, root = (prof_path, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(prof_path))))) if prof_path else find_profile(".")
    prof = load_profile(prof_path)
    out = a[a.index("--out") + 1] if "--out" in a else tempfile.mkdtemp(prefix="audit_draft_pages_")
    os.makedirs(out, exist_ok=True)
    mn, nw = float(prof.get("min_page_fill", 0.55)), int(prof.get("caption_words", 6))
    allow = [re.compile(r, re.I) for r in prof.get("caption_allow_differ", [])]
    rows, fails, per = [], [], {}

    for d in prof["drafts"]:
        name, pdf = d["name"], os.path.join(root, d["pdf"])
        if "--build" in a and d.get("build"):
            rc, log = run(d["build"], root)
            rows.append((name, "build", "PASS" if rc == 0 else "FAIL", log.splitlines()[-1][:160] if log else ""))
            if rc: fails.append(f"{name}: build failed")
        if not os.path.exists(pdf):
            fails.append(f"{name}: no PDF at {d['pdf']}"); rows.append((name, "pdf", "FAIL", "missing")); continue
        pngs = shoot(pdf, os.path.join(out, re.sub(r"\W+", "_", name)))
        f = [round(fill(p), 2) for p in pngs]
        thin = [(i + 1, v) for i, v in enumerate(f[:-1]) if v < mn]
        rows.append((name, "blank or near-empty page", "FAIL" if thin else "PASS", f"pages {thin}" if thin else f"{len(f)} pages, fill {f}"))
        if thin: fails.append(f"{name}: near-empty page(s) {thin}")
        caps = captions(pdf); per[name] = caps
        full = re.sub(r"\s+", " ", subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout)   # long captions run past CAP_MAX
        req = [r for r in prof.get("required_captions", []) if not any(re.search(r, c["text"], re.I) for c in caps) and not re.search(r, full, re.I)]
        rows.append((name, "required figures and tables", "FAIL" if req else "PASS", f"missing {req}" if req else f"{len(caps)} captions"))
        if req: fails.append(f"{name}: missing required caption(s) {req}")
        for g in prof.get("gates", []):
            rc, log = run(g["cmd"].replace("{pdf}", pdf).replace("{tex}", os.path.join(root, d.get("tex", ""))), root)
            rows.append((name, g["name"], "PASS" if rc == 0 else "FAIL", (log.splitlines() or [""])[-1][:160]))
            if rc: fails.append(f"{name}: gate {g['name']} failed")
        if prof.get("tone") and d.get("tex"):
            tone = os.path.join(HERE, "..", "audit-robotic-tone", "check_tone.py")
            rc, log = run(f"python3 -I {tone} {os.path.join(root, d['tex'])}", root)
            rows.append((name, "robotic tone (abstract)", "PASS" if rc == 0 else "FAIL", (log.splitlines() or [""])[-1][:160]))
            if rc: fails.append(f"{name}: robotic tone")

    # the same figure or table (same first words) must read the same in every draft that carries it
    groups = {}
    for name, caps in per.items():
        for c in caps:
            groups.setdefault((c["kind"], " ".join(norm(c["text"])[:nw])), []).append((name, c))
    for (kind, key), mem in sorted(groups.items()):
        names = {n for n, _ in mem}
        if len(names) < 2 or any(r.search(key) for r in allow): continue
        flat = ["".join(norm(c["text"])) for _, c in mem]
        n = min(min(len(f) for f in flat), 400)   # the extractor cuts captions at different lengths; compare what all copies hold
        texts = {f[:n] for f in flat}
        if len(texts) > 1:
            fails.append(f"{kind} '{key}': caption differs across {sorted(names)}")
            rows.append(("all drafts", f"{kind} caption match", "FAIL", f"'{key}...' differs in {sorted(names)}"))
    # a figure or table every other draft carries is missing from one draft
    for (kind, key), mem in sorted(groups.items()):
        names = {n for n, _ in mem}
        missing = [n for n in per if n not in names]
        if len(per) >= 3 and len(missing) == 1 and len(names) == len(per) - 1 and not any(r.search(key) for r in allow):
            fails.append(f"{missing[0]}: {kind} '{key}' carried by every other draft is missing")
            rows.append((missing[0], f"{kind} missing", "FAIL", f"'{key}...' in {sorted(names)} only"))

    if prof.get("coverage"):
        cov = os.path.join(HERE, "..", "audit-ablation-coverage", "check_coverage.py")
        pdfs = " ".join(os.path.join(root, d["pdf"]) for d in prof["drafts"])
        rc, log = run(f"python3 -I {cov} {pdfs}", root)
        missed = [l for l in log.splitlines() if "MISSED" in l and l.startswith("| E")]
        rows.append(("all drafts", "finished ablations covered", "PASS" if rc == 0 else "FAIL", f"{len(missed)} MISSED cell row(s)" if rc else "none missing"))
        if rc: fails.append(f"ablation coverage: {len(missed)} experiment row(s) with a MISSED draft")

    md = ["| Draft | Check | Result | Evidence |", "|---|---|---|---|"] + [f"| {r[0]} | {r[1]} | {'✅' if r[2] == 'PASS' else '❌'} {r[2]} | {r[3].replace('|', '/')} |" for r in rows]
    open(os.path.join(out, "report.md"), "w").write("\n".join(md) + "\n")
    json.dump({"rows": rows, "fails": fails, "screenshots": out}, open(os.path.join(out, "report.json"), "w"), indent=1)
    print("\n".join(md)); print(f"\nscreenshots and report: {out}")
    print(("REFUSED by audit-draft-pages: " + "; ".join(fails)) if fails else "PASS audit-draft-pages: every check on every draft")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
