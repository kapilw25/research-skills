#!/usr/bin/env python3
"""Side-by-side BEFORE / AFTER crops of two versions of a paper PDF, cut from the real PDFs.

Modes (all write PNGs plus index.md into --out):
  diff    every changed text region, found automatically by a word-level diff; deleted words get a red highlight
          (before), inserted words a green one (after); one PNG per changed region
  figure  the figure or table with a given caption label ("Figure 1", "Table 2") in both versions, caption included
  phrase  explicit regions: --spec items.json, [{"name", "title", "before": [start, end], "after": [start, end]}]
  pages   all pages of both versions as thumbnails, one row each, with the page counts
  text    two text files (e.g. a dataset card before and after) as a side-by-side changed-lines image

A PDF argument is a path or git:<commit>:<path-in-repo> (read with `git show`, read-only).

usage:
  python3 -I before_after.py diff   BEFORE AFTER --out DIR [--label-before T] [--label-after T] [--dpi 200]
  python3 -I before_after.py figure BEFORE AFTER --out DIR --caption "Figure 1"
  python3 -I before_after.py phrase BEFORE AFTER --out DIR --spec items.json
  python3 -I before_after.py pages  BEFORE AFTER --out DIR
  python3 -I before_after.py text   BEFORE.txt AFTER.txt --out DIR --name card
Needs poppler-utils (pdftotext, pdftoppm) and Pillow."""
import argparse
import difflib
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RED, GREEN, GREY = (215, 25, 25), (20, 150, 60), (120, 120, 120)
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
         "/Library/Fonts/Arial Bold.ttf"]


def font(size):
    for f in FONTS:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def resolve(arg, tmp):
    if arg.startswith("git:"):
        _, commit, path = arg.split(":", 2)
        out = Path(tmp) / f"{commit}_{Path(path).name}"
        data = subprocess.run(["git", "show", f"{commit}:{path}"], capture_output=True, check=True).stdout
        out.write_bytes(data)
        return out
    p = Path(arg)
    if not p.is_file():
        sys.exit(f"before_after: no such file {p}")
    return p


def words(pdf):
    """[(text, page, (x0, y0, x1, y1), line_id)] in reading order, hyphenated line ends joined for comparison."""
    xml = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    out, page, lid = [], 0, 0
    for part in re.split(r"(<page [^>]*>)", xml):
        if part.startswith("<page "):
            page += 1
            continue
        for ln in re.finditer(r"<line [^>]*>(.*?)</line>", part, re.S):
            lid += 1
            for w in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', ln.group(1)):
                out.append([html.unescape(w.group(5)), page, tuple(float(w.group(i)) for i in range(1, 5)), lid])
    toks = []
    i = 0
    while i < len(out):
        t, p, b, lid = out[i]
        nxt = out[i + 1] if i + 1 < len(out) else None
        if t.endswith("-") and len(t) > 1 and nxt and nxt[3] != lid:
            toks.append({"t": t[:-1] + nxt[0], "boxes": [(p, b, lid), (nxt[1], nxt[2], nxt[3])]})
            i += 2
            continue
        toks.append({"t": t, "boxes": [(p, b, lid)]})
        i += 1
    return toks


def key(tok):
    """Comparison key: hyphens dropped, so 'relative-motion' on one line equals 'relative-' + 'motion' across lines."""
    return tok["t"].replace("-", "").replace("‐", "")


def render(pdf, page, dpi, cache):
    key = (str(pdf), page)
    if key not in cache:
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-png", "-singlefile", str(pdf),
                            f"{d}/p"], check=True)
            cache[key] = Image.open(f"{d}/p.png").convert("RGB")
    return cache[key].copy()


def page_size(pdf):
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
    m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info)
    return float(m.group(1)), float(m.group(2))


def crop(pdf, boxes, marks, colour, dpi, cache, pad=38):
    """boxes: [(page, bbox)] region to show (first page only); marks: [(page, bbox)] words to highlight."""
    page = boxes[0][0]
    bs = [b for p, b in boxes if p == page]
    W, H = page_size(pdf)
    s = dpi / 72.0
    x0, x1 = min(b[0] for b in bs), max(b[2] for b in bs)
    y0, y1 = min(b[1] for b in bs), max(b[3] for b in bs)
    mid = W / 2
    if x1 <= mid + 4:
        cx0, cx1 = 36, mid + 2
    elif x0 >= mid - 4:
        cx0, cx1 = mid - 2, W - 36
    else:
        cx0, cx1 = 36, W - 36
    im = render(pdf, page, dpi, cache)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for p, b in marks:
        if p == page:
            d.rectangle([b[0] * s - 2, b[1] * s - 2, b[2] * s + 2, b[3] * s + 2], fill=colour + (70,))
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(im)
    pm = [b for p, b in marks if p == page]
    if pm:
        d.rectangle([(x0 - 5) * s, min(b[1] for b in pm) * s - 6, (x1 + 5) * s, max(b[3] for b in pm) * s + 6],
                    outline=colour, width=4)
    return im.crop((int(cx0 * s), int(max(0, y0 - pad) * s), int(cx1 * s), int(min(H, y1 + pad) * s))), page


def pair_image(title, left, right, lab_l, lab_r, note_l="", note_r=""):
    fT, fS = font(40), font(28)
    lw, rw = left.width, right.width
    h = max(left.height, right.height)
    canvas = Image.new("RGB", (lw + rw + 90, h + 150), "white")
    d = ImageDraw.Draw(canvas)
    d.text((30, 16), title[:90], font=fT, fill=(0, 0, 0))
    # shrink the side labels until each fits over its own crop (long labels used to run into each other)
    size = 28
    while size > 14 and (font(size).getlength(lab_l + note_l) > lw - 10 or font(size).getlength(lab_r + note_r) > rw - 10):
        size -= 2
    d.text((30, 78), lab_l + note_l, font=font(size), fill=RED)
    d.text((lw + 60, 78), lab_r + note_r, font=font(size), fill=GREEN)
    canvas.paste(left, (30, 125))
    canvas.paste(right, (lw + 60, 125))
    d.line([(lw + 45, 125), (lw + 45, h + 135)], fill=GREY, width=3)
    return canvas


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s)[:40].strip("_")


def mode_diff(a, bpdf, apdf):
    tb, ta = words(bpdf), words(apdf)
    sm = difflib.SequenceMatcher(None, [key(t) for t in tb], [key(t) for t in ta], autojunk=False)
    ops = [o for o in sm.get_opcodes() if o[0] != "equal"]
    groups = []
    for tag, i1, i2, j1, j2 in ops:
        # anchor a pure insert / delete on the neighbouring word so both sides have a region
        bi = list(range(i1, i2)) or [max(0, i1 - 1)]
        aj = list(range(j1, j2)) or [max(0, j1 - 1)]
        g = {"b": bi, "a": aj, "bmark": list(range(i1, i2)), "amark": list(range(j1, j2))}
        if groups:
            last = groups[-1]
            lp = ta[last["a"][-1]]["boxes"][-1]
            np_ = ta[aj[0]]["boxes"][0]
            if lp[0] == np_[0] and abs(np_[1][1] - lp[1][1]) < 40 and (np_[1][0] < 306) == (lp[1][0] < 306):
                for k in g:
                    last[k] += g[k]
                continue
        groups.append(g)
    # text that only moved (a float reflowed): the same words deleted in one place and inserted in another
    def norm(idx, toks):
        return " ".join(toks[i]["t"] for i in idx)
    dels = {norm(g["bmark"], tb) for g in groups if g["bmark"] and not g["amark"]}
    ins = {norm(g["amark"], ta) for g in groups if g["amark"] and not g["bmark"]}
    moved = dels & ins
    groups = [g for g in groups if not ((g["bmark"] and not g["amark"] and norm(g["bmark"], tb) in moved)
                                        or (g["amark"] and not g["bmark"] and norm(g["amark"], ta) in moved))]
    cache, rows = {}, []
    for n, g in enumerate(groups, 1):
        def ctx(toks, idx):
            lo, hi = max(0, min(idx) - 12), min(len(toks), max(idx) + 13)
            p0 = toks[idx[0]]["boxes"][0][0]
            return [(p, b) for t in toks[lo:hi] for (p, b, _) in t["boxes"] if p == p0]
        bmark = [(p, b) for i in g["bmark"] for (p, b, _) in tb[i]["boxes"]]
        amark = [(p, b) for j in g["amark"] for (p, b, _) in ta[j]["boxes"]]
        cb, pb = crop(bpdf, ctx(tb, g["b"]), bmark, RED, a.dpi, cache)
        ca, pa = crop(apdf, ctx(ta, g["a"]), amark, GREEN, a.dpi, cache)
        new = " ".join(ta[j]["t"] for j in g["amark"])[:80] or "(text removed)"
        old = " ".join(tb[i]["t"] for i in g["bmark"])[:80] or "(text added)"
        name = f"{n:02d}_p{pa}_{slug(new if g['amark'] else old)}.png"
        pair_image(f"Change {n}: page {pb} -> {pa}", cb, ca, a.label_before, a.label_after, f", page {pb}", f", page {pa}").save(a.out / name)
        rows.append(f"| {n} | {pb} -> {pa} | {old} | {new} | {name} |")
    (a.out / "index.md").write_text("| # | Page | Before (removed) | After (added) | Image |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n")
    print(f"{len(groups)} changed regions -> {a.out}")


def find_seq(toks, phrase, start=0):
    want = phrase.split()
    for i in range(start, len(toks) - len(want) + 1):
        if all(toks[i + k]["t"].startswith(w) if k == len(want) - 1 else toks[i + k]["t"] == w for k, w in enumerate(want)):
            return i
    return None


def caption_region(pdf, label):
    toks = words(pdf)
    num = label.split()[-1]
    # "Figure 1:" (ACL/NeurIPS style) or "Fig. 4." (IEEE style, used by RSS): the number may end in ':' or '.'
    i = next((k for k in range(len(toks) - 1) if toks[k]["t"] == label.split()[0] and toks[k + 1]["t"] in (f"{num}:", f"{num}.")), None)
    if i is None:
        sys.exit(f"before_after: caption '{label}:' not found in {pdf}")
    p, b, lid = toks[i]["boxes"][0]
    cap = []
    for t in toks[i:]:
        pp, bb, _ = t["boxes"][0]
        if pp != p or bb[1] > b[1] + 140:
            break
        if cap and bb[1] - cap[-1][3] > 14:  # blank gap ends the caption
            break
        cap.append(bb)
    W, _ = page_size(pdf)
    x0, x1 = min(c[0] for c in cap), max(c[2] for c in cap)
    span = x1 - x0
    # figure top: below the last long (body-text) line above the caption in the same horizontal span, else top margin
    above = {}
    for t in toks:
        pp, bb, l2 = t["boxes"][0]
        if pp == p and bb[3] < b[1] - 2 and bb[0] >= x0 - 20 and bb[2] <= x1 + 20:
            above.setdefault(l2, []).append(bb)
    body = [max(v[-1][2] for v in [bbs]) - min(x[0] for x in bbs) for bbs in above.values()]
    tops = [max(x[3] for x in bbs) for bbs, w in zip(above.values(), body) if w > 0.8 * min(span, W / 2 - 50)]
    top = max(tops) + 4 if tops else 50
    return p, [(p, (x0, top, x1, max(c[3] for c in cap)))]


def mode_figure(a, bpdf, apdf):
    cache = {}
    pb, rb = caption_region(bpdf, a.caption)
    pa, ra = caption_region(apdf, a.caption)
    cb, _ = crop(bpdf, rb, [], RED, a.dpi, cache, pad=6)
    ca, _ = crop(apdf, ra, [], GREEN, a.dpi, cache, pad=6)
    name = f"{slug(a.caption)}.png"
    pair_image(a.caption, cb, ca, a.label_before, a.label_after, f", page {pb}", f", page {pa}").save(a.out / name)
    print("wrote", a.out / name)


def mode_phrase(a, bpdf, apdf):
    import json
    spec = json.loads(Path(a.spec).read_text())
    tb, ta, cache = words(bpdf), words(apdf), {}
    for it in spec:
        spans = []
        for toks, pdf, (s, e) in ((tb, bpdf, it["before"]), (ta, apdf, it["after"])):
            i = find_seq(toks, s)
            j = find_seq(toks, e, i or 0) if i is not None else None
            if i is None or j is None:
                sys.exit(f"before_after: '{s}' .. '{e}' not found in {pdf}")
            spans.append(toks[i:j + len(e.split())])
        sb, sa = spans
        # highlight only the words that differ inside the two spans (whole span when nothing matches)
        sm = difflib.SequenceMatcher(None, [key(t) for t in sb], [key(t) for t in sa], autojunk=False)
        mb, ma = set(), set()
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                mb.update(range(i1, i2))
                ma.update(range(j1, j2))
        out = []
        for span, marks, pdf, col in ((sb, mb, bpdf, RED), (sa, ma, apdf, GREEN)):
            reg = [(p, b) for t in span for (p, b, _) in t["boxes"]]
            mk = [(p, b) for k in sorted(marks) for (p, b, _) in span[k]["boxes"]]
            out.append(crop(pdf, reg, mk, col, a.dpi, cache))
        (cb, pb), (ca, pa) = out
        pair_image(it["title"], cb, ca, a.label_before, a.label_after, f", page {pb}", f", page {pa}").save(a.out / f"{it['name']}.png")
        print("wrote", a.out / f"{it['name']}.png")


def mode_pages(a, bpdf, apdf):
    rows = []
    for pdf, lab, col in ((bpdf, a.label_before, RED), (apdf, a.label_after, GREEN)):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["pdftoppm", "-r", "40", "-png", str(pdf), f"{d}/p"], check=True)
            ims = [Image.open(f).convert("RGB") for f in sorted(Path(d).glob("p*.png"))]
        h = ims[0].height
        row = Image.new("RGB", (sum(i.width + 12 for i in ims) + 20, h + 70), "white")
        dr = ImageDraw.Draw(row)
        dr.text((10, 8), f"{lab}: {len(ims)} pages", font=font(30), fill=col)
        x = 10
        for k, im in enumerate(ims, 1):
            row.paste(im, (x, 55))
            dr.rectangle([x, 55, x + im.width, 55 + im.height], outline=GREY, width=1)
            x += im.width + 12
        rows.append(row)
    W = max(r.width for r in rows)
    out = Image.new("RGB", (W, sum(r.height for r in rows) + 10), "white")
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height + 10
    out.save(a.out / "pages_overview.png")
    print("wrote", a.out / "pages_overview.png")


def mode_text(a):
    b = Path(a.before).read_text().splitlines()
    t = Path(a.after).read_text().splitlines()
    sm = difflib.SequenceMatcher(None, b, t, autojunk=False)
    left, right = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        ctx = b[max(0, i1 - 2):i1]
        left += [(x, None) for x in ctx] + [(x, RED) for x in b[i1:i2]] + [("...", None)]
        right += [(x, None) for x in t[max(0, j1 - 2):j1]] + [(x, GREEN) for x in t[j1:j2]] + [("...", None)]
    f = font(22)

    def col(lines):
        wrapped = []
        for s, c in lines:
            for k in range(0, max(1, len(s)), 70):
                wrapped.append((s[k:k + 70], c))
        im = Image.new("RGB", (70 * 13 + 30, 32 * len(wrapped) + 20), "white")
        d = ImageDraw.Draw(im)
        for n, (s, c) in enumerate(wrapped):
            if c:
                d.rectangle([5, 10 + 32 * n, im.width - 5, 40 + 32 * n], fill=tuple(200 + (v - 200) // 4 for v in c))
            d.text((12, 12 + 32 * n), s, font=f, fill=c or (40, 40, 40))
        return im
    pair_image(a.name, col(left), col(right), a.label_before, a.label_after).save(a.out / f"{a.name}.png")
    print("wrote", a.out / f"{a.name}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["diff", "figure", "phrase", "pages", "text"])
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--out", required=True)
    ap.add_argument("--label-before", default="BEFORE")
    ap.add_argument("--label-after", default="AFTER")
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--caption")
    ap.add_argument("--spec")
    ap.add_argument("--name", default="text_diff")
    a = ap.parse_args()
    a.out = Path(a.out)
    a.out.mkdir(parents=True, exist_ok=True)
    if a.mode == "text":
        return mode_text(a)
    with tempfile.TemporaryDirectory() as tmp:
        bpdf, apdf = resolve(a.before, tmp), resolve(a.after, tmp)
        if a.mode == "figure" and not a.caption:
            sys.exit("before_after: figure mode needs --caption")
        if a.mode == "phrase" and not a.spec:
            sys.exit("before_after: phrase mode needs --spec")
        {"diff": mode_diff, "figure": mode_figure, "phrase": mode_phrase, "pages": mode_pages}[a.mode](a, bpdf, apdf)


if __name__ == "__main__":
    main()
