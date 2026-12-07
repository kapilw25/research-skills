#!/usr/bin/env python3
"""Build and check a venue judge kit: 5 or 10 accepted papers + a three-step judge prompt with a Sources table.

  build  kit.json -> downloads each accepted paper (official PDF), checks it is a PDF whose first page carries the title,
         joins them in groups of 5 (one PDF per group, pdfunite; chat apps read about 100 pages of one PDF), computes
         each paper's start page in its group's PDF, and writes <out>/feedback/input/prompt.md
  check  kit.json -> re-verifies a built kit without rewriting it: every URL in prompt.md answers, every weekday-dated
         deadline has the right weekday, each PDF's first page carries its title, the start pages in prompt.md match
         the combined PDF, the venue label agrees with the official record (PMLR volume, ACL Anthology id), no em dashes

kit.json keys (all strings unless noted): paper, venue, reviewer_area, out_dir (the venue folder, relative to the
working directory), draft_pdf, built_note, deadline, page_limit, venue_context, compute, checked,
papers (list of {title, label, page_url, pdf_url, stem, why}), prior_reviews (list of {label, url}),
sources (list of {what, url}); optional: scope_warning, step2_question, part_a_extra, not_used,
step1_attachment and step3_attachment (markdown that replaces the default attachment lines, e.g. a private link).

The judges give no scores and no percentages: every judgment is a head-to-head comparison of the paper with each of the N
accepted papers (better, tie or worse), and the paper's rank of N+1 follows from it (owner rules, Tue Dec 1 2026: "Never an
individual score should be displayed", then "convert BOTH to pairwise RANKing out of 10 prev_acceptances, not scores").

usage: python3 -I build_kit.py build kit.json      python3 -I build_kit.py check kit.json
Requires poppler-utils (pdfinfo, pdftotext, pdfunite). Standard library only.
"""
import datetime
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (research-skills venue-judge-kit)"}
REQUIRED = {"paper", "venue", "reviewer_area", "out_dir", "draft_pdf", "built_note", "deadline", "page_limit",
            "venue_context", "compute", "checked", "papers", "prior_reviews", "sources"}
OPTIONAL = {"scope_warning", "step2_question", "part_a_extra", "not_used", "step1_attachment", "step3_attachment"}
PAPER_KEYS = {"title", "label", "page_url", "pdf_url", "stem", "why"}
# official record -> venue label it proves (extend when a new volume appears)
PMLR = {"v202": "ICML 2023", "v235": "ICML 2024", "v267": "ICML 2025"}
CALIBRATION = """Read all {n}. Then write a calibration sheet I will use to judge a new paper:
1. For each paper, 3 lines: core claim, the main evidence, and what most likely got it accepted.
2. The common bar for acceptance at this venue: framing, novelty statement, evidence level
   (models, scales, seeds, baselines, human evaluation), statistics, figures, writing tone.
3. What these papers get away with (weaknesses that did NOT block acceptance).
4. The one sentence per paper that best sells its novelty (quote it).
5. How they write about limitations and negative results.
6. How they handle evaluation evidence: repeated runs, intervals, scorer validation, ablations.
7. What a submission must show to be accepted here, and what it may leave to the appendix.

Be concrete, cite page numbers. Do not judge any other paper yet; I will send it next."""


def load(path):
    k = json.loads(Path(path).read_text())
    bad = set(k) - REQUIRED - OPTIONAL
    miss = REQUIRED - set(k)
    if bad or miss:
        sys.exit(f"FATAL kit.json: unknown keys {sorted(bad)}, missing keys {sorted(miss)}")
    if len(k["papers"]) not in (5, 10):
        sys.exit(f"FATAL kit.json: {len(k['papers'])} papers, the format needs 5 or 10")
    for p in k["papers"]:
        if set(p) != PAPER_KEYS:
            sys.exit(f"FATAL kit.json paper {p.get('stem')}: keys must be {sorted(PAPER_KEYS)}")
    return k


def fetch(url, tries=3):
    """(status, bytes); retries 429 and 5xx answers (rate limits are common on GitHub and arXiv), then raises."""
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def pdf_from(url):
    """Official PDF bytes; follows one HTML page to its first .pdf link (PMLR serves PDFs from GitHub)."""
    _, data = fetch(url)
    if data[:5] == b"%PDF-":
        return data
    links = re.findall(rb'href="([^"]+\.pdf)"', data)
    if not links:
        raise RuntimeError(f"{url} is not a PDF and links no PDF")
    _, data = fetch(links[0].decode())
    if data[:5] != b"%PDF-":
        raise RuntimeError(f"{links[0].decode()} is not a PDF either")
    return data


def pages(pdf):
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", out, re.M).group(1))


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def title_on_page1(pdf, title):
    txt = subprocess.run(["pdftotext", "-l", "1", str(pdf), "-"], capture_output=True, text=True).stdout
    head = norm(" ".join(txt.split()[:80]))
    return norm(title.split(":")[0]) in head


def label_matches_record(p):
    """None when the official URL proves nothing checkable, else (ok, why)."""
    m = re.search(r"proceedings\.mlr\.press/(v\d+)/", p["page_url"])
    if m and m.group(1) in PMLR:
        return PMLR[m.group(1)] in p["label"], f"PMLR {m.group(1)} is {PMLR[m.group(1)]}"
    m = re.search(r"aclanthology\.org/(\d{4})\.([a-z]+)-(\w+)\.", p["page_url"])
    if m:
        year, conf, track = m.groups()
        ok = year in p["label"] and conf.upper() in p["label"].upper() and track != "findings"
        return ok, f"Anthology {year}.{conf}-{track}"
    return None


def paths(k):
    base = Path(k["out_dir"]) / "feedback" / "input"
    return base / "prev_acceptances" / "pdf", base / "prompt.md"


def combined_name(k, g=0):
    """Group g's joined PDF (groups of 5 papers); group 0 keeps the original name so earlier links stay valid."""
    base = k["papers"][0]["stem"].split("_")[0].rstrip("0123456789") + "_00_combined_5main"
    return base + (f"_{g + 1}" if g else "") + ".pdf"


def groups(k):
    return [k["papers"][i:i + 5] for i in range(0, len(k["papers"]), 5)]


def render(k, starts):
    v, name = k["venue"], k["paper"]
    pdfdir, _ = paths(k)
    lines = [f"# Judge prompt: {name} for {v}", "", k["built_note"], ""]
    if k.get("scope_warning"):
        lines += [k["scope_warning"], ""]
    n, gs = len(k["papers"]), groups(k)
    files = ", ".join(f"`feedback/input/prev_acceptances/pdf/{combined_name(k, g)}`" for g in range(len(gs)))
    lines += [k.get("step1_attachment") or f"- STEP 1 attachment{'s' if len(gs) > 1 else ''}: {files} ({n} accepted papers, 5 per PDF; see Sources).\n"
              "  The PDFs are papers by other authors, so they stay local and git-ignored (public repo); fetch them from the links below.",
              "- STEP 2 attachment: none (venue context only).",
              k.get("step3_attachment") or f"- STEP 3 attachment: the {name} draft for this venue, `{k['draft_pdf']}` (not built yet).",
              f"- Save each judge's answers to `{Path(k['out_dir']).name}/feedback/outputs/by_<model>/step1.md`, `step2.md`, "
              "`step3.md` (`<model>` = chatgpt, claude, gemini).", "",
              f"## STEP 1 (attach the {len(gs)} combined PDF{'s' if len(gs) > 1 else ''} of {n} accepted papers)", "",
              "```text", f"You are a senior reviewer for {v} in {k['reviewer_area']}. The attached "
              + (f"{len(gs)} PDFs join" if len(gs) > 1 else "PDF joins") + f" {n} papers ACCEPTED at",
              "this venue's main conference, in this order:"]
    i = 0
    for g, grp in enumerate(gs):
        if len(gs) > 1:
            lines.append(f"PDF {g + 1} ({combined_name(k, g)}):")
        for p in grp:
            lines.append(f"({i + 1}) {p['title']}, {p['label']} (starts page {starts[i]}; {p['page_url']})")
            i += 1
    lines += ["", CALIBRATION.format(n=n), "```", "", "## STEP 2 (no attachment: the venue)", "", "```text",
              f"Next I will send one paper, \"{name}\", for {v}. Keep this venue context in mind; do not judge anything yet.",
              "Reply with one short paragraph on what its reviewers will look for first." + (" " + k["step2_question"] if k.get("step2_question") else ""),
              "", k["venue_context"], f"Format: {k['page_limit']}. Deadline: {k['deadline']}.", "```", "",
              "## STEP 3 (attach the draft PDF" + ("" if k.get("step3_attachment") else "; the draft is not built yet") + ")", "", "```text",
              f"Now judge the attached {name} draft for {v}. Use your Step 1 calibration sheet as the bar.", "",
              "Rules: be specific and honest. Cite page, section, table, figure or quoted sentence for every",
              "point. Do not invent results the paper does not contain. Any suggestion must be doable before",
              f"the deadline ({k['deadline']}) and fit the page limit ({k['page_limit']}); say what to cut for anything you add.",
              k["compute"], "",
              f"RANKING RULE for Parts A to C: give no scores and no percentages. Every judgment is a head-to-head comparison",
              f"of {name} with each of the {n} accepted papers from Step 1 (numbered as there): better, tie or worse, each",
              f"accepted paper judged as if it were submitted to {v} today. {name}'s rank = 1 + the number of accepted",
              f"papers judged better, out of {n + 1} (1 = best).", "",
              f"PART A. Acceptance at {v}: one table, accepted paper | would {name} be accepted ahead of it (better / tie /",
              f"worse) | one-line why, all {n} accepted papers; then {name}'s rank of {n + 1} and one paragraph on why it sits there"
              + (f"; {k['part_a_extra']}" if k.get("part_a_extra") else "") + "; the 3 things most likely to make a reviewer",
              "reject, and the 3 strongest points.", "",
              f"PART B. Ten rubrics: choose the 10 that {v} reviewers weigh most for this paper (justify each in one",
              f"line). Head-to-head table: one row per rubric, one column per accepted paper (1 to {n}), each cell better / tie /",
              f"worse for {name} against that paper, and a last column with {name}'s rank of {n + 1} on that rubric; then an",
              f"Overall row: {name}'s rank of {n + 1} when an accepted paper counts as better if it wins more rubrics than it loses.",
              f"Then a second table without ranks: rubric | why it matters here | {name} evidence (page/section) | the accepted",
              "paper that does it best and how | the one change that adds the most.", "",
              "PART C. Improvements before the deadline: up to 5, ranked by how many head-to-head results they would flip.",
              "For each: what it shows, what it needs (existing numbers, re-analysis, or a new run with model, data and",
              f"GPU hours), where it goes, which rubric it raises, which accepted papers it would move from better to tie or",
              f"worse, and how {name}'s rank of {n + 1} on that rubric would change; plus what to CUT.", "",
              "PART D. Tone audit: every line that reads as negative, self-critical, or an engineering report",
              "instead of a research paper leading with its contribution. Table: # | page/section | quoted",
              "original | problem | rewrite. Rewrites keep every fact and number true (never remove an",
              "interval, never turn a non-significant difference into a win). No em dashes. Finish with the 3",
              "rewrites that matter most and a rewritten abstract that opens with the contribution.", "",
              "PART E. Prior reviews: for each concern in the official reviews below, say whether this draft answers it",
              "(quote where) or not, and what still needs to change.", "```", "", "Prior official reviews:"]
    lines += [f"- {r['label']}: {r['url']}" for r in k["prior_reviews"]]
    lines += ["", f"## Sources (checked {k['checked']})", "", "| What | Source | Why this paper |", "|---|---|---|"]
    lines += [f"| {s['what']} | [official]({s['url']}) | venue rules |" for s in k["sources"]]
    lines += [f"| {p['title'].split(':')[0]}, {p['label']} | [record]({p['page_url']}) | {p['why']} |" for p in k["papers"]]
    if k.get("not_used"):
        lines += ["", k["not_used"]]
    text = "\n".join(lines) + "\n"
    if "—" in text:
        sys.exit("FATAL: kit.json text holds an em dash; rewrite it with a comma, colon or parentheses")
    return text


def lone_score_fails(text, k):
    """Owner rules Tue Dec 1 2026: "Never an individual score should be displayed", then "convert BOTH to pairwise RANKing
    out of 10 prev_acceptances, not scores": the prompt asks for head-to-head ranks only, never a score or a percentage."""
    n, name, fails = len(k["papers"]), k["paper"], []
    for bad, why in ((r"\(0 to 100%\)", "asks for a percentage"), (r"/10\b", "asks for a score out of 10"),
                     (r"/100\b", "asks for a score out of 100"), (r"by how much", "asks for a score gain")):
        if re.search(bad, text, re.I):
            fails.append(f"score, not rank: the prompt {why}")
    for part in ("PART A.", "PART B.", "PART C."):
        body = text.split(part, 1)[1].split("PART ", 1)[0] if part in text else ""
        if f"of {n + 1}" not in body:
            fails.append(f"score, not rank: {part} does not ask for {name}'s rank of {n + 1}")
    if "RANKING RULE" not in text or "head-to-head" not in text:
        fails.append("score, not rank: the RANKING RULE line (head-to-head, no scores) is missing")
    return fails


def build(k):
    pdfdir, prompt = paths(k)
    pdfdir.mkdir(parents=True, exist_ok=True)
    (Path(k["out_dir"]) / "feedback" / "outputs").mkdir(parents=True, exist_ok=True)
    starts = []
    for g, grp in enumerate(groups(k)):
        files, s = [], 1
        for p in grp:
            f = pdfdir / f"{p['stem']}.pdf"
            if not (f.exists() and f.read_bytes()[:5] == b"%PDF-"):
                f.write_bytes(pdf_from(p["pdf_url"]))
            if not title_on_page1(f, p["title"]):
                sys.exit(f"FATAL {f.name}: page 1 does not carry the title '{p['title']}' (wrong PDF?)")
            files.append(str(f))
            starts.append(s)
            n = pages(f)
            print(f"  {f.name}: starts page {s} of {combined_name(k, g)}, {n} pages")
            s += n
        subprocess.run(["pdfunite", *files, str(pdfdir / combined_name(k, g))], check=True)
        print(f"  {combined_name(k, g)}: {s - 1} pages")
    prompt.write_text(render(k, starts))
    print(f"wrote {prompt}")
    print(f"add to .gitignore: {pdfdir}/")


def check(k):
    pdfdir, prompt = paths(k)
    text, fails = prompt.read_text(), []
    for url in sorted(set(re.findall(r"https?://[^\s)|>\"]+", text))):
        try:
            code, _ = fetch(url.rstrip(".,;"))
        except Exception as e:  # noqa: BLE001  any network error is a FAIL row, never a silent pass
            code = f"error {e}"
        print(f"  url {code}: {url}")
        if code != 200:
            fails.append(f"URL does not answer 200: {url} ({code})")
    for m in re.finditer(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*,? (\w{3})\w* (\d{1,2}), (\d{4})", text):
        day = datetime.datetime.strptime(f"{m.group(2)} {m.group(3)} {m.group(4)}", "%b %d %Y").strftime("%a")
        if day != m.group(1):
            fails.append(f"weekday wrong: '{m.group(0)}' is a {day}")
    for i, p in enumerate(k["papers"], 1):
        if (i - 1) % 5 == 0:
            s = 1
        f = pdfdir / f"{p['stem']}.pdf"
        if not f.exists():
            fails.append(f"missing PDF {f}")
            continue
        if not title_on_page1(f, p["title"]):
            fails.append(f"{f.name}: page 1 does not carry the title")
        if f"({i}) {p['title']}" in text and f"starts page {s};" not in text.split(f"({i}) ")[1].split("\n")[0]:
            fails.append(f"paper {i}: prompt start page differs from the combined PDF (should be {s})")
        rec = label_matches_record(p)
        if rec is not None and not rec[0]:
            fails.append(f"paper {i}: label '{p['label']}' disagrees with the official record ({rec[1]})")
        s += pages(f)
    if "—" in text:
        fails.append("prompt.md holds an em dash")
    fails += lone_score_fails(text, k)
    print("\n".join(["FAIL " + x for x in fails]) if fails else "PASS: every check")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("build", "check"):
        sys.exit(__doc__)
    {"build": build, "check": check}[sys.argv[1]](load(sys.argv[2]))
