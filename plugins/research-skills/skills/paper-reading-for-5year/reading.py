"""Funny paper readings for 5 year olds: pick, start, build, check and picture one episode at a time. CPU-only.
    python3 -I reading.py next|new|build|check|shots|close|--selftest   (each has --help)
"""
import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import ROUND_HALF_UP, Decimal
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
EPISODES = "overleaf/paper_readings"
OTHERS = "overleaf/official_review/other_papers/accept_reject.json"
PROFILE = ".claude/skill-profiles/paper-reading-for-5year.md"
VIEW = 110 / 72  # red boxes are in pixels of a 110 dpi page picture
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
KEYS = {"status", "side", "project", "pdf", "post_after", "tab", "title", "intro", "search", "real", "artifact", "pages", "credit"}
OPEN_LICENSES = {"CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0"}
UNKIND = re.compile(r"\b(reject\w*|competitors?|rivals?|reviewers?|loser?s?|stupid|dumb)\b", re.I)


class Refused(SystemExit):
    def __init__(self, why):
        super().__init__(f"REFUSED: {why}")


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True, **kw).stdout


def load(folder):
    ep = json.loads((folder / "episode.json").read_text(encoding="utf-8"))
    if set(ep) - KEYS:
        raise Refused(f"unknown keys in episode.json: {sorted(set(ep) - KEYS)}")
    if ep["side"] not in ("ours", "theirs"):
        raise Refused("side is ours or theirs")
    if ep["side"] == "theirs":
        credit = ep["credit"] if "credit" in ep else {}
        if set(credit) != {"title", "authors", "url", "license"} or not all(credit.values()):
            raise Refused("another team's paper needs credit: title, authors, url, license")
        if credit["license"] not in OPEN_LICENSES:
            raise Refused(f"license {credit['license']!r}: page pictures need one of {sorted(OPEN_LICENSES)}, or the owner's word")
    pdf = (folder / ep["pdf"]).resolve()
    if not pdf.exists():
        raise Refused(f"no PDF at {pdf}")
    return ep, pdf


def squash(text):
    return re.sub(r"[^0-9a-z%+.\u2212]", "", text.lower())


def find(words, phrase):
    """Rectangles (points) of one phrase; hyphens and line breaks are ignored. Every phrase must exist."""
    chars, owner = "", []
    for i, w in enumerate(words):
        s = squash(w[4])
        chars += s
        owner += [i] * len(s)
    key = squash(phrase)
    at = chars.find(key)
    if not key or at < 0:
        raise Refused(f"yellow phrase not on this page: {phrase}")
    rects = []
    for i in range(owner[at], owner[at + len(key) - 1] + 1):
        x0, y0, x1, y1, _ = words[i]
        if rects and abs(rects[-1][1] - y0) < 4 and 0 <= x0 - rects[-1][2] < 25:
            rects[-1][2], rects[-1][3] = x1, max(rects[-1][3], y1)
        else:
            rects.append([x0, y0, x1, y1])
    return rects


def pct(r, k, pw, ph):
    return [round(100 * k * v, 2) for v in (r[0] / pw, r[1] / ph, (r[2] - r[0]) / pw, (r[3] - r[1]) / ph)]


def build(folder, out, final=False):
    ep, pdf = load(folder)
    text = run(["pdftotext", pdf, "-"])
    left = sorted(set(re.findall(r"\bTODO\b|\bTBD\b|\?\?+", text)))
    if left:
        print(f"WAIT TO RECORD: the PDF still shows {', '.join(left)}")
        if final:
            raise Refused("--final needs a PDF with no TODO, TBD or ??")
    blocks = re.findall(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', run(["pdftotext", "-bbox", pdf, "-"]), re.S)
    if len(blocks) != len(ep["pages"]):
        raise Refused(f"the PDF has {len(blocks)} pages, episode.json has {len(ep['pages'])}; every page is kept")
    shutil.rmtree(out / "pages", ignore_errors=True)
    (out / "pages").mkdir(parents=True)
    run(["pdftoppm", "-r", "200", "-png", pdf, out / "pages" / "raw"])
    raws = sorted((out / "pages").glob("raw-*.png"))

    def shrink(job):
        n, src = job
        Image.open(src).convert("RGB").quantize(256).save(out / "pages" / f"p-{n:02d}.png", optimize=True)
        src.unlink()

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(shrink, enumerate(raws, 1)))
    data = []
    for (pw, ph, body), page in zip(blocks, ep["pages"]):
        pw, ph = float(pw), float(ph)
        words = [(*map(float, m[:4]), html.unescape(m[4])) for m in WORD.findall(body)]
        words = [w for w in words if 0.076 * pw < w[0] < 0.924 * pw]  # drops the line numbers of a review copy
        data.append({"marks": [pct(r, 1, pw, ph) for p in page["yellow"] for r in find(words, p)],
                     "boxes": {k: pct(b, 1 / VIEW, pw, ph) for k, b in page["red"].items()}, "ratio": round(pw / ph, 5)})
    scenes = (folder / "scenes.js").read_text(encoding="utf-8")
    want = {f"{n}{k}" for n, d in enumerate(data, 1) for k in d["boxes"]}
    have = set(re.findall(r"^'(\d+[A-Z])':\[", scenes, re.M))
    if want != have:
        raise Refused(f"red boxes and scenes differ: no scene for {sorted(want - have)}, no box for {sorted(have - want)}")
    dump = lambda v: json.dumps(v, ensure_ascii=False).replace("<", "\\u003c")
    page = (HERE / "page.html").read_text(encoding="utf-8")
    credit = ""
    if ep["side"] == "theirs":
        c = {k: html.escape(v) for k, v in ep["credit"].items()}
        credit = (f'<p>The paper: <a href="{c["url"]}">{c["title"]}</a>, by {c["authors"]}, {c["license"]}. '
                  "Yellow marks, red boxes and cartoons were added.</p>")
    for k in ("tab", "search", "title", "intro", "real"):
        page = page.replace("{{" + k + "}}", html.escape(ep[k]))
    page = page.replace("{{credit}}", credit)
    for k, v in (("/*EPISODE*/{}", dump({"names": [p["name"] for p in ep["pages"]]})), ("/*PAGES*/[]", dump(data)),
                 ("/*CAST*/", (HERE / "cast.js").read_text(encoding="utf-8")), ("/*SCENES*/", scenes)):
        page = page.replace(k, v)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"built {len(data)} pages, {sum(len(d['marks']) for d in data)} yellow marks, {len(want)} scenes -> {out}")
    return sorted(want, key=lambda s: (int(s[:-1]), s[-1]))


def chrome():
    found = sorted(Path.home().glob(".cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
    path = found[-1] if found else next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser"))), None)
    if not path:
        raise Refused("no Chrome or Chromium found, so the cartoons cannot be looked at")
    return path


def browse(out, tag, *args, size="1440,900"):
    with tempfile.TemporaryDirectory() as home:
        cmd = [chrome(), "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-prefers-reduced-motion",
               f"--user-data-dir={home}", f"--window-size={size}", "--virtual-time-budget=4000", *args, f"file://{out.resolve()}/index.html{tag}"]
        return run(cmd, timeout=60)


class Toons(HTMLParser):
    """Words of the cartoons and their captions, and the #lint list."""

    def __init__(self):
        super().__init__()
        self.depth, self.text, self.lint, self.in_lint = 0, [], "", False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "article" and "toon" in (a.get("class") or ""):
            self.depth = 1
        self.in_lint = tag == "pre" and a.get("id") == "lint"

    def handle_endtag(self, tag):
        if tag == "article":
            self.depth = 0
        if tag == "pre":
            self.in_lint = False

    def handle_data(self, data):
        if self.in_lint:
            self.lint += data
        elif self.depth and data.strip():
            self.text.append(data.strip())


def numbers_missing(shown, paper):
    """Numbers in the cartoons that no number of the paper gives, also after rounding. Whole numbers under 20 are not checked."""
    clean = lambda s: re.sub(r"(?<=\d),(?=\d{3})", "", s.replace("\u2212", "-"))
    known = {Decimal(x) for x in re.findall(r"\d*\.\d+|\d+", clean(paper))}
    known |= {x / 100 for x in known if x == int(x) and x <= 100}
    bad = []
    for piece in shown:
        for num, sign in re.findall(r"(\d*\.\d+|\d+)\s*(%?)", clean(piece)):
            n = Decimal(num)
            if "." not in num and not sign and n < 20:
                continue
            step = Decimal(1).scaleb(n.as_tuple().exponent)
            pool = known | {k * 100 for k in known} if sign else known
            if not any(k.quantize(step, ROUND_HALF_UP) == n for k in pool if k < 10**9):
                bad.append(f"{num}{sign} in {piece!r}")
    return bad


def check(folder, out, final=False):
    build(folder, out, final)
    ep, pdf = load(folder)
    page = Toons()
    page.feed(browse(out, "#lint", "--dump-dom"))
    if not page.text:
        raise Refused("the page drew no cartoon (a script error in scenes.js)")
    bad = [f"number not in the paper: {b}" for b in numbers_missing(page.text, run(["pdftotext", pdf, "-"]))]
    bad += [f"words leave the picture: {x}" for x in page.lint.splitlines() if x]
    ours = " ".join([*page.text, ep["title"], ep["intro"], ep["real"]])
    if ep["side"] == "theirs":
        bad += [f"unkind or review word about another team: {w}" for w in sorted(set(UNKIND.findall(ours)))]
    print("\n".join(bad) if bad else "OK: every number is in the paper, no words leave a picture")
    if bad:
        raise Refused(f"{len(bad)} problem(s)")


def shots(out):
    ids = re.findall(r"^'(\d+[A-Z])':\[", (out / "index.html").read_text(encoding="utf-8"), re.M)
    pics = out.parent / (out.name + "_shots")
    pics.mkdir(exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda i: browse(out, f"#shot-{i}", f"--screenshot={pics / (i + '.png')}"), ids))
    for s in range(0, len(ids), 12):
        sheet = Image.new("RGB", (1920, 1448))
        for i, name in enumerate(ids[s:s + 12]):
            sheet.paste(Image.open(pics / f"{name}.png").convert("RGB").crop((0, 0, 1440, 814)).resize((640, 362)), (i % 3 * 640, i // 3 * 362))
        sheet.save(pics / f"sheet_{s // 12 + 1}.png")
        print(pics / f"sheet_{s // 12 + 1}.png")


def projects(workspace):
    return [p for p in sorted(workspace.iterdir()) if p.is_dir() and not p.is_symlink()]


def episodes(workspace):
    return [(f.parent, json.loads(f.read_text(encoding="utf-8"))) for p in projects(workspace) for f in sorted((p / EPISODES).glob("*/episode.json"))]


def show_next(workspace):
    eps = episodes(workspace)
    for f, e in eps:
        print(f"{'OPEN ' if e['status'] == 'open' else e['status']:8} {e['side']:6} {e['project']}: {e['title']}  ({f})")
    if any(e["status"] == "open" for _, e in eps):
        print("One reading at a time: finish or close the open one first.")
    done = {e["credit"]["url"].split("id=")[-1] for _, e in eps if "credit" in e}
    side = "ours" if sum(e["side"] == "ours" for _, e in eps) <= sum(e["side"] == "theirs" for _, e in eps) else "theirs"
    print(f"\nNext turn: {side} (ours and theirs take turns)\n\nOurs:")
    for p in projects(workspace):
        if (p / PROFILE).exists():
            prof = json.loads(re.search(r"```json\n(.*?)```", (p / PROFILE).read_text(encoding="utf-8"), re.S).group(1))
            for x in prof["our_papers"]:
                print(f"  {prof['project']}: {x['name']}  ({p / x['pdf']}, post after {x['post_after']})")
    print("\nTheirs:")
    seen = set()
    for p in projects(workspace):
        if (p / OTHERS).exists():
            picks = json.loads((p / OTHERS).read_text(encoding="utf-8"))
            for x in picks["accept"] + picks["reject"]:
                if x["id"] not in seen | done:
                    seen.add(x["id"])
                    print(f"  {p.name}: {x['title']}  https://openreview.net/forum?id={x['id']}")


def new(folder, pdf, project, side, workspace):
    busy = [str(f) for f, e in episodes(workspace) if e["status"] == "open"]
    if busy:
        raise Refused(f"one reading at a time, still open: {busy[0]}")
    if (folder / "episode.json").exists():
        raise Refused(f"{folder} already holds an episode")
    n = int(re.search(r"Pages:\s+(\d+)", run(["pdfinfo", pdf])).group(1))
    ep = json.loads((HERE / "example" / "episode.json").read_text(encoding="utf-8"))
    first = ep["pages"][0]
    ep.update(project=project, side=side, pdf=str(pdf.resolve()), pages=[dict(first, yellow=[])] + [{"name": "", "yellow": [], "red": {}} for _ in range(n - 1)])
    if side == "theirs":
        ep["credit"] = {"title": "", "authors": "", "url": "", "license": ""}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "episode.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    shutil.copy(HERE / "example" / "scenes.js", folder / "scenes.js")
    print(f"started {folder} ({n} pages): fill episode.json and scenes.js")


def tiny_pdf(path, lines):
    body = "BT /F1 14 Tf 72 760 Td 20 TL " + " ".join(f"({x}) Tj T*" for x in lines) + " ET"
    objs = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
            "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            f"<</Length {len(body)}>>stream\n{body}\nendstream", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += f"{i} 0 obj{o}endobj\n"
    x = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{a:010d} 00000 n \n" for a in at)
    path.write_bytes((out + f"trailer<</Size {len(objs) + 1}/Root 1 0 R>>\nstartxref\n{x}\n%%EOF").encode())


def selftest():
    results = []

    def case(name, fn, refused=None):
        try:
            fn()
            ok = refused is None
            why = ""
        except Refused as e:
            ok, why = refused is not None and refused in str(e), str(e)
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name} {'' if ok else why}")

    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp)
        proj = ws / "projA"
        proj.mkdir()
        tiny_pdf(proj / "a.pdf", ["The dog obeys in 0.477 of tries, a good re-", "sult, and 41% of its answers repeat it."])
        tiny_pdf(proj / "b.pdf", ["The dog obeys in 0.477 of tries. TODO"])
        ep = proj / EPISODES / "01_a"
        case("start an episode", lambda: new(ep, proj / "a.pdf", "A", "ours", ws))
        case("second open episode", lambda: new(proj / EPISODES / "02_b", proj / "a.pdf", "A", "ours", ws), "one reading at a time")

        def change(**kw):
            d = json.loads((ep / "episode.json").read_text(encoding="utf-8"))
            page = kw.pop("page", None)
            d.update(kw)
            if page:
                d["pages"][0].update(page)
            (ep / "episode.json").write_text(json.dumps(d), encoding="utf-8")

        change(page={"yellow": ["a good result", "41% of its answers"]})
        case("build, phrase over a hyphen", lambda: build(ep, ws / "out"))
        case("check, all numbers in the paper", lambda: check(ep, ws / "out"))
        good = (ep / "scenes.js").read_text(encoding="utf-8")
        (ep / "scenes.js").write_text(good.replace("0.48", "0.62"), encoding="utf-8")
        case("a number the paper lacks", lambda: check(ep, ws / "out"), "problem(s)")
        (ep / "scenes.js").write_text(good.replace("t(300,40,", "t(20,40,"), encoding="utf-8")
        case("words that leave the picture", lambda: check(ep, ws / "out"), "problem(s)")
        (ep / "scenes.js").write_text(good.replace("'1A':[", "'1A':[oops,"), encoding="utf-8")
        case("a broken scene", lambda: check(ep, ws / "out"), "drew no cartoon")
        (ep / "scenes.js").write_text(good, encoding="utf-8")
        change(page={"yellow": ["not in the paper at all"]})
        case("a phrase that is not on the page", lambda: build(ep, ws / "out"), "yellow phrase")
        change(page={"yellow": [], "red": {}})
        case("a scene with no red box", lambda: build(ep, ws / "out"), "scenes differ")
        change(page={"red": {"A": [100, 90, 600, 160]}}, side="theirs")
        case("their paper with no credit", lambda: build(ep, ws / "out"), "needs credit")
        credit = {"title": "T", "authors": "A", "url": "https://x.org/?id=1", "license": "all rights reserved"}
        change(credit=credit)
        case("their paper, closed license", lambda: build(ep, ws / "out"), "license")
        change(credit=dict(credit, license="CC BY 4.0"), intro="They got rejected.")
        case("an unkind word about their paper", lambda: check(ep, ws / "out"), "problem(s)")
        change(intro="A dog.", pdf=str(proj / "b.pdf"))
        case("final build with a TODO", lambda: build(ep, ws / "out", True), "TODO")
        change(status="posted")
        case("next one after closing", lambda: new(proj / EPISODES / "02_b", proj / "a.pdf", "A", "ours", ws))
    print(f"{sum(results)} of {len(results)}")
    return 0 if all(results) else 1


def main():
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("next", "new", "build", "check", "shots", "close"):
        p = sub.add_parser(name)
        if name in ("next", "new"):
            p.add_argument("--workspace", type=Path, default=Path("/workspace"), help="folder that holds every project")
        if name in ("new", "build", "check", "close"):
            p.add_argument("folder", type=Path, help=f"<project>/{EPISODES}/NN_<name>")
        if name in ("build", "check", "shots"):
            p.add_argument("--out", type=Path, required=True, help="scratch folder for the page")
        if name in ("build", "check"):
            p.add_argument("--final", action="store_true", help="refuse a PDF that still shows TODO")
        if name == "new":
            p.add_argument("--pdf", type=Path, required=True)
            p.add_argument("--project", required=True)
            p.add_argument("--side", choices=("ours", "theirs"), required=True)
        if name == "close":
            p.add_argument("--as", dest="state", choices=("posted", "skipped"), required=True)
    a = ap.parse_args()
    if a.cmd == "next":
        show_next(a.workspace)
    elif a.cmd == "new":
        new(a.folder, a.pdf, a.project, a.side, a.workspace)
    elif a.cmd == "build":
        build(a.folder, a.out, a.final)
    elif a.cmd == "check":
        check(a.folder, a.out, a.final)
    elif a.cmd == "shots":
        shots(a.out)
    else:
        f = a.folder / "episode.json"
        s = f.read_text(encoding="utf-8")
        f.write_text(re.sub(r'("status":\s*)"\w+"', rf'\1"{a.state}"', s, count=1), encoding="utf-8")
        print(f"{a.folder.name}: {a.state}")


if __name__ == "__main__":
    main()
