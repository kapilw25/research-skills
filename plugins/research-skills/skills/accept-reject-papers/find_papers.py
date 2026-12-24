#!/usr/bin/env python3
"""find_papers.py: the accepted and rejected papers of a venue that are closest to one project's paper, with their review scores.

  sources                                  the venues it knows, how many papers are public on each side, who can see the reviews
  rank  --paper P --facet F [--facet F]    shortlist per side (accept, reject) and per source, best match first; writes shortlist.json
        [--source S ...] [--top 25] [--out DIR] [--refresh]
  check accept_reject.json                 refuses a pick that is not in the list, sits on the wrong side, is not confirmed by the venue's
                                           own site, is there twice, has no reason, or (when the file names groups) no group; writes
                                           accept_reject.md next to it, group by group, and marks the pages already saved
  --selftest
Lists are Paper Copilot's public copies of OpenReview (github.com/papercopilot/paperlists), kept in ~/.cache/accept-reject-papers for 30 days.
Accepted picks are checked against the venue's own site. OpenReview itself asks for a human check, so this script never calls it.
Standard library only; needs pdftotext when --paper is a PDF.
"""
import argparse
import collections
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = Path(os.path.expanduser("~/.cache/accept-reject-papers"))
MAX_AGE = 30 * 86400
LOADED = {}
DEFAULT = ["neurips-ed-2026", "iclr-db-2026", "iclr-other-2026"]
STOP = set("""a an the of for and or to in on with by from as is are be been was were this that these those we our it its their they them can may
 which while such than then into over under between across through using use used based via not no both each more most many much new show shows
 paper propose present introduce study work results result however also when where how what whether who has have had do does at if but only one two
 three first second i e g et al figure table section model models""".split())


def sources():
    return json.loads((HERE / "sources.json").read_text())


def fetch(url, refresh=False):
    """one cached copy per address, so two sources that read the same list share it"""
    if url in LOADED: return LOADED[url]
    f = CACHE / re.sub(r"[^A-Za-z0-9.]+", "_", url.split("//", 1)[1])
    if f.exists() and not refresh and time.time() - f.stat().st_mtime < MAX_AGE: LOADED[url] = json.loads(f.read_text()); return LOADED[url]
    CACHE.mkdir(parents=True, exist_ok=True)
    print(f"downloading {url}", file=sys.stderr)
    req = urllib.request.Request(url, headers={"User-Agent": "accept-reject-papers"})
    with urllib.request.urlopen(req, timeout=600) as r: data = r.read()
    if data.startswith(b"version https://git-lfs"): sys.exit(f"FATAL {url}: got a Git LFS pointer, not the list")
    out = json.loads(data)
    tmp = f.with_suffix(".part"); tmp.write_bytes(data); tmp.replace(f); LOADED[url] = out
    return out


def belongs(x, s):
    """a row is in a source when it holds every match value and none of the match_not values"""
    return all(x.get(k) in v for k, v in s["match"].items()) and not any(x.get(k) in v for k, v in s.get("match_not", {}).items())


def papers(sid, refresh=False):
    """{'accept': [...], 'reject': [...]} of one source"""
    s = sources()[sid]
    rows = [x for x in fetch(s["list"], refresh) if belongs(x, s)]
    out = {side: [x for x in rows if x.get("status") in s[side]] for side in ("accept", "reject")}
    if not out["accept"] or not out["reject"]: sys.exit(f"FATAL {sid}: the list has {len(out['accept'])} accepted and {len(out['reject'])} rejected papers; its format may have changed")
    return out


def words(text):
    w = [x for x in re.findall(r"[a-z][a-z0-9\-]+", (text or "").lower()) if x not in STOP and len(x) > 2]
    w = [re.sub(r"(ies)$", "y", x) if len(x) > 5 else x for x in w]
    w = [x[:-1] if len(x) > 4 and x.endswith("s") and not x.endswith("ss") else x for x in w]
    return w + [a + " " + b for a, b in zip(w, w[1:])]


def doc(x):
    return " ".join([x["title"]] * 3 + [x.get("keywords") or "", x.get("tldr") or "", x.get("abstract") or ""])


def rank(rows, queries):
    """TF-IDF cosine per query, joined by reciprocal rank, so a paper that fits several facets beats one that repeats a single word"""
    tf = [collections.Counter(words(doc(x))) for x in rows]
    df = collections.Counter(t for c in tf for t in c)
    idf = {t: math.log((1 + len(rows)) / (1 + n)) + 1 for t, n in df.items() if n > 1 or " " not in t}
    def vec(c):
        v = {t: (1 + math.log(n)) * idf[t] for t, n in c.items() if t in idf}
        z = math.sqrt(sum(a * a for a in v.values())) or 1.0
        return {t: a / z for t, a in v.items()}
    V = [vec(c) for c in tf]
    total, best = [0.0] * len(rows), [(10 ** 9, "")] * len(rows)
    for name, text in queries:
        q = vec(collections.Counter(words(text)))
        sim = [sum(a * v[t] for t, a in q.items() if t in v) for v in V]
        for r, i in enumerate(sorted(range(len(rows)), key=lambda i: -sim[i])):
            if sim[i] <= 0: break
            total[i] += 1 / (30 + r)
            if r < best[i][0]: best[i] = (r, name)
    order = sorted(range(len(rows)), key=lambda i: -total[i])
    return [(rows[i], round(total[i], 4), best[i][1], best[i][0] + 1) for i in order if total[i] > 0]


def paper_text(path):
    p = Path(path)
    if p.suffix == ".pdf":
        t = subprocess.run(["pdftotext", "-l", "2", str(p), "-"], capture_output=True, text=True, check=True).stdout
    else: t = re.sub(r"(?<!\\)%.*", "", p.read_text(errors="replace"))
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S) or re.search(r"\bAbstract\b(.*?)\n\s*(?:1\s+)?Introduction\b", t, re.S | re.I)
    head = t[:300] if p.suffix == ".pdf" else " ".join(re.findall(r"\\title\{(.*?)\}", t, re.S)[:1])
    return head + " " + (m.group(1) if m else t[:4000])


def scores(x):
    return (x.get("rating") or "").replace(";", ", ")


def link(x):
    return "https://openreview.net/forum?id=" + x["id"]


def cmd_sources(a):
    for sid, s in sources().items():
        p = papers(sid, a.refresh)
        print(f"{sid}: {s['label']}: {len(p['accept'])} accepted, {len(p['reject'])} rejected | reviews: {s['reviews']} | {s['policy_url']}")


def cmd_rank(a):
    queries = [("whole paper", paper_text(a.paper))] + [(f"facet {i}", f) for i, f in enumerate(a.facet, 1)]
    out = {"paper": a.paper, "facets": a.facet, "date": time.strftime("%Y-%m-%d"), "sources": {}}
    for sid in a.source or DEFAULT:
        p = papers(sid, a.refresh); side_of = {x["id"]: s for s in p for x in p[s]}
        ranked = rank(p["accept"] + p["reject"], queries); out["sources"][sid] = {}
        for side in ("accept", "reject"):
            top = [r for r in ranked if side_of[r[0]["id"]] == side][:a.top]
            out["sources"][sid][side] = [{"source": sid, "id": x["id"], "title": x["title"], "status": x["status"], "ratings": scores(x), "match": m,
                                         "best_facet": f, "rank_in_facet": r, "url": link(x), "abstract": x.get("abstract") or ""} for x, m, f, r in top]
            print(f"\n{sources()[sid]['label']}: {side}, top {len(top)} of {len(p[side])}")
            for n, x in enumerate(out["sources"][sid][side], 1):
                print(f"{n:3} {x['match']:.3f} {x['id']} {x['status']:9} [{x['ratings']}] {x['title'][:105]} ({x['best_facet']} #{x['rank_in_facet']})")
    d = Path(a.out); d.mkdir(parents=True, exist_ok=True)
    (d / "shortlist.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"\nwrote {d / 'shortlist.json'}: read the abstracts, then pick by hand (the order is word overlap, not judgment)")


def norm(t):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\\[a-z]+", "", (t or "").lower()))


def problems(picks, lists, official):
    """what is wrong with the picks; lists = {source: papers()}, official = {source: {openreview id: (title, decision)}}"""
    bad, seen, groups = [], set(), picks.get("groups")
    if groups is not None and (not groups or len(set(groups)) != len(groups)): bad.append("groups must be a list of different names")
    for side in ("accept", "reject"):
        if not picks.get(side): bad.append(f"no {side} picks")
        for p in picks.get(side) or []:
            tag = f"{side} {p.get('id')}"
            sid = p.get("source")
            if sid not in lists: bad.append(f"{tag}: unknown source {sid}"); continue
            hit = next((x for x in lists[sid][side] if x["id"] == p.get("id")), None)
            if not hit: bad.append(f"{tag}: not in the {side} list of {sid}"); continue
            if norm(hit["title"]) != norm(p.get("title")): bad.append(f"{tag}: title differs from the list: {hit['title']}")
            if p["id"] in seen: bad.append(f"{tag}: picked twice")
            seen.add(p["id"])
            if groups and p.get("group") not in groups: bad.append(f"{tag}: group {p.get('group')!r} is not one of the file's groups")
            if not groups and p.get("group"): bad.append(f"{tag}: has a group, but the file names no groups")
            if len((p.get("why") or "").split()) < 5: bad.append(f"{tag}: say in one line why it is close to the paper")
            there = official[sid].get(p["id"])
            if side == "accept" and not there: bad.append(f"{tag}: the venue's own site does not list it as accepted")
            if side == "accept" and there and norm(there[0]) != norm(p["title"]): print(f"note {tag}: the venue's site has the newer title: {there[0]}")
            if side == "reject" and there: bad.append(f"{tag}: the venue's own site lists it as accepted")
    return bad


def saved_pages(folder):
    """the text of every review page already saved beside the list"""
    return [norm(x.read_text(errors="replace")[:4000]) for x in sorted(folder.rglob("*.md")) if x.parent.name in ("accept", "reject", "reviews")]


def page(picks, saved):
    """the readable list: one table per side, or group by group when the file names groups; a side with no paper is said, not hidden"""
    L = []
    def state(p): return "✅ saved" if any(norm(p["title"]) in s for s in saved) else "⭐ open first" if p.get("open_first") else "⬜ to open"
    def table(rows):
        L.extend(["<!-- joined-words: off --> <!-- why: paper titles are quoted word for word -->", "| # | Paper | Venue | Scores | Why it is close | Page |", "|---|---|---|---|---|---|"])
        for n, p in rows: L.append(f"| {n} | [{p['title'].replace('|', '/')}]({link(p)}) | {sources()[p['source']]['label']}, {p['status']} | {p['ratings']} | {p['why']} | {state(p)} |")
        L.append("")
    num = {side: list(enumerate(picks[side], 1)) for side in ("accept", "reject")}
    if picks.get("groups"):
        L.extend(["| Group | Accepted | Rejected |", "|---|---|---|"])
        for g in picks["groups"]: L.append(f"| {g} | " + " | ".join(str(sum(p["group"] == g for p in picks[s])) for s in ("accept", "reject")) + " |")
        L.append("")
    for g in picks.get("groups") or [None]:
        if g: L.extend([f"## {g}", ""])
        for side, head in (("accept", "Accepted"), ("reject", "Rejected")):
            rows = [(n, p) for n, p in num[side] if g is None or p["group"] == g]
            L.extend([("### " if g else "## ") + head, ""])
            if rows: table(rows)
            else: L.extend(["None yet: a gap to fill.", ""])
    return L


def official_of(sid, refresh):
    s, out = sources()[sid], {}
    for x in fetch(s["official"], refresh)["results"]:
        m = re.search(r"openreview\.net/forum\?id=([\w\-]+)", str(x.get("paper_url") or "") + " " + json.dumps(x.get("eventmedia") or []))
        if m and s["official_match"] in str(x.get("sourceurl") or ""): out[m.group(1)] = (x.get("name"), x.get("decision"))
    if not out: sys.exit(f"FATAL {sid}: no OpenReview ids on the venue's own site, so accepted picks cannot be confirmed")
    return out


def cmd_check(a):
    f = Path(a.picks); picks = json.loads(f.read_text())
    ids = {p.get("source") for s in ("accept", "reject") for p in picks.get(s) or []} & set(sources())
    lists = {s: papers(s, a.refresh) for s in ids}; official = {s: official_of(s, a.refresh) for s in ids}
    bad = problems(picks, lists, official)
    if bad: sys.exit("FAIL\n" + "\n".join("  " + b for b in bad))
    for side in ("accept", "reject"):
        for p in picks[side]:
            x = next(x for x in lists[p["source"]][side] if x["id"] == p["id"]); p["ratings"], p["status"] = scores(x), x["status"]
    L = [f"# Accepted and rejected papers closest to {picks['paper']}", "", f"Made {time.strftime('%Y-%m-%d')} by /research-skills:accept-reject-papers.", ""]
    L += page(picks, saved_pages(f.parent))
    L += ["Accepted papers are confirmed on the venue's own site. A rejection is known from Paper Copilot's copy of OpenReview plus the paper's",
          "absence from the venue's accepted list; open its link to read the decision, the reviews and the meta-review."]
    f.with_suffix(".md").write_text("\n".join(L) + "\n"); f.write_text(json.dumps(picks, indent=1, ensure_ascii=False) + "\n")
    print(f"PASS: {len(picks['accept'])} accepted (all on the venue's own site), {len(picks['reject'])} rejected (none on it); wrote {f.with_suffix('.md')}")


def selftest():
    P = lambda i, t, a, st: {"id": i, "title": t, "abstract": a, "status": st, "rating": "4;5"}
    acc = [P("a1", "Safety Judges Under Policy Changes", "llm safety judge refusal policy system prompt", "Poster"), P("a2", "Weather Radar", "rain radar forecast", "Oral")]
    rej = [P("r1", "Instruction Hierarchy Benchmark", "system prompt conflict instruction refusal", "Reject"), P("r2", "Protein Binding", "assay affinity", "Reject")]
    lists, off = {"v": {"accept": acc, "reject": rej}}, {"v": {"a1": ("Safety Judges Under Policy Changes", "Accept (poster)")}}
    why = "same question about refusal under policies"
    ok = lambda side, i, t, w=why, s="v": {"source": s, "id": i, "title": t, "why": w}
    base = {"accept": [ok("accept", "a1", acc[0]["title"])], "reject": [ok("reject", "r1", rej[0]["title"])]}
    got = rank(acc + rej, [("q", "refusal under a system prompt policy")])
    c = [("the close papers rank above the far ones", {x[0]["id"] for x in got[:2]} == {"a1", "r1"}),
         ("good picks pass", problems(base, lists, off) == []),
         ("a rejected paper filed as accepted is refused", bool(problems({**base, "accept": [ok("accept", "r1", rej[0]["title"])]}, lists, off))),
         ("an accepted pick missing on the venue's site is refused", bool(problems({**base, "accept": [ok("accept", "a2", acc[1]["title"])]}, lists, off))),
         ("a rejected pick listed on the venue's site is refused", bool(problems(base, lists, {"v": {**off["v"], "r1": ("x", "Accept")}}))),
         ("an invented id is refused", bool(problems({**base, "reject": [ok("reject", "zz", "Made Up")]}, lists, off))),
         ("a changed title is refused", bool(problems({**base, "reject": [ok("reject", "r1", "Another Title")]}, lists, off))),
         ("a pick without a reason is refused", bool(problems({**base, "reject": [ok("reject", "r1", rej[0]["title"], "")]}, lists, off))),
         ("the same paper twice is refused", bool(problems({**base, "reject": base["reject"] * 2}, lists, off))),
         ("an empty side is refused", bool(problems({**base, "reject": []}, lists, off)))]
    g = lambda n: {**base, "groups": ["Math", "Data"], "accept": [{**base["accept"][0], "group": "Math"}], "reject": [{**base["reject"][0], "group": n}]}
    c += [("grouped picks pass", problems(g("Data"), lists, off) == []), ("a group the file does not name is refused", bool(problems(g("Other"), lists, off)))]
    shown = {**g("Data"), **{s: [{**p, "ratings": "4", "status": "x", "open_first": True, "source": "iclr-db-2026"} for p in g("Data")[s]] for s in ("accept", "reject")}}
    text = "\n".join(page(shown, [norm("Activity " + acc[0]["title"])]))
    c += [("the list shows each group, its gaps and the saved pages", text.count("None yet") == 2 and text.count("✅ saved") == 1 and text.count("⭐ open first") == 1)]
    db, other = {"match": {"area": ["data"]}}, {"match": {}, "match_not": {"area": ["data"]}}
    rows = [{"area": "data"}, {"area": "safety"}, {"area": None}]
    c.append(("two sources split one list with no paper in both and none lost", [(belongs(x, db), belongs(x, other)) for x in rows] == [(True, False), (False, True), (False, True)]))
    with tempfile.TemporaryDirectory() as d:
        t = Path(d) / "m.tex"; t.write_text("\\title{My Title}\n\\begin{abstract}We test refusal.\\end{abstract} body")
        c.append(("title and abstract are read from a .tex", "My Title" in paper_text(t) and "refusal" in paper_text(t) and "body" not in paper_text(t)))
    for n, g in c: print(f"{'ok  ' if g else 'FAIL'} {n}")
    print(f"selftest {sum(g for _, g in c)}/{len(c)}"); return all(g for _, g in c)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sources"); s.set_defaults(fn=cmd_sources)
    r = sub.add_parser("rank"); r.set_defaults(fn=cmd_rank)
    r.add_argument("--paper", required=True); r.add_argument("--facet", action="append", required=True); r.add_argument("--source", action="append", choices=list(sources()))
    r.add_argument("--top", type=int, default=25); r.add_argument("--out", default=".")
    k = sub.add_parser("check"); k.set_defaults(fn=cmd_check); k.add_argument("picks")
    for q in (s, r, k): q.add_argument("--refresh", action="store_true", help="download the lists again")
    a = ap.parse_args(); a.fn(a)
