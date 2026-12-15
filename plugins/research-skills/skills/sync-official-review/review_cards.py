#!/usr/bin/env python3
"""ELI5 cards: one picture under every reviewer point of each official-review .md, from <review dir>/visuals/cards.json.
    python3 -I review_cards.py [--root <project>] [--profile <profile.md>]   # renders visuals/<stem>/NN_<kind>.png, inserts image lines, refuses if a review word changes
"""
import argparse
import json
import math
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_util import load_profile  # noqa: E402

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
INK, GRY, LINE, SOFT = "#1d2b33", "#6f8089", "#d5dde2", "#f3f6f8"
RED, GRN, AMB, BLU, PUR, ORG = "#d23c3c", "#2e9e44", "#c98200", "#2f6fd6", "#6b3fd4", "#e8702a"
KINDS = {"strength": ("STRENGTH", GRN), "weakness": ("WEAKNESS", RED), "ask": ("SUGGESTION", AMB), "fix": ("REVISION", ORG),
         "reason": ("REASON TO PUBLISH", GRN), "decision": ("DECISION", PUR), "scores": ("SCORES", BLU),
         "chair_liked": ("CHAIRS LIKED", GRN), "chair_concern": ("CHAIRS' CONCERN", RED), "chair_ask": ("CHAIRS' ASK", AMB),
         "meta": ("META-REVIEW", PUR)}
COL = {"green": GRN, "red": RED, "amber": AMB, "blue": BLU, "grey": GRY, "purple": PUR}
W = 1000
_fonts = {}


def F(size, bold=True):
    k = (size, bold)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(BOLD if bold else REG, size)
    return _fonts[k]


def wrap(text, font, maxw):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if font.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def chip(d, x, y, text, col, filled=True, size=19, pad=14, h=38):
    w = int(F(size).getlength(text)) + 2 * pad
    d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=col if filled else "white", outline=col, width=3)
    d.text((x + pad, y + (h - size) // 2 - 2), text, font=F(size), fill="white" if filled else col)
    return w


def box(d, x, y, w, text, col, h=44, size=19, fill=SOFT, dashed=False):
    lines = wrap(text, F(size, False), w - 24) if text else []
    h = max(h, len(lines) * (size + 5) + 18)
    if dashed:
        for i in range(x, x + w, 18):
            d.line((i, y, min(i + 9, x + w), y), fill=col, width=3)
            d.line((i, y + h, min(i + 9, x + w), y + h), fill=col, width=3)
        for j in range(y, y + h, 14):
            d.line((x, j, x, min(j + 7, y + h)), fill=col, width=3)
            d.line((x + w, j, x + w, min(j + 7, y + h)), fill=col, width=3)
    else:
        d.rounded_rectangle((x, y, x + w, y + h), 10, outline=col, width=3, fill=fill)
    ty = y + (h - len(lines) * (size + 5)) // 2
    for ln in lines:
        d.text((x + 12, ty), ln, font=F(size, False), fill=INK)
        ty += size + 5
    return h


def label(d, x, y, text, col=GRY, size=17, bold=False, maxw=None, center=False):
    lines = wrap(text, F(size, bold), maxw) if maxw else [text]
    for ln in lines:
        lx = x - F(size, bold).getlength(ln) / 2 if center else x
        d.text((lx, y), ln, font=F(size, bold), fill=col)
        y += size + 5
    return y


# ---------- toy pictures: each draws inside (x0, y0, x0 + w) and returns the height it used ----------
def t_roads(d, x0, y0, w, a):
    def car(x, y):
        d.rounded_rectangle((x, y, x + 70, y + 28), 8, fill=BLU)
        d.rounded_rectangle((x + 14, y - 16, x + 52, y + 4), 6, fill=BLU)
        d.ellipse((x + 8, y + 20, x + 26, y + 38), fill=INK)
        d.ellipse((x + 44, y + 20, x + 62, y + 38), fill=INK)
    y = y0 + 30
    d.rectangle((x0, y + 40, x0 + 250, y + 52), fill="#9aa5ab")
    car(x0 + 80, y)
    d.text((x0 + 262, y + 22), "✓", font=F(40), fill=GRN)
    label(d, x0, y + 64, a["tested"], maxw=250)
    n = len(a["untested"])
    seg = (w - 330) // n
    for i, lab in enumerate(a["untested"]):
        x = x0 + 330 + i * seg
        d.rectangle((x, y + 40, x + seg - 30, y + 52), fill=LINE)
        d.text((x + (seg - 30) // 2 - 12, y - 10), "?", font=F(46), fill=RED)
        label(d, x, y + 64, lab, maxw=seg - 30)
    return 150


def t_boxes(d, x0, y0, w, a):
    lt, rt = a.get("left_title", "What we did"), a.get("right_title", "What the reviewer wants")
    lc, rc = COL[a.get("left_col", "grey")], COL[a.get("right_col", "green")]
    cw = (w - 90) // 2
    d.text((x0, y0), lt, font=F(20), fill=lc)
    d.text((x0 + cw + 90, y0), rt, font=F(20), fill=rc)
    yl = yr = y0 + 34
    for t in a["left"]:
        yl += box(d, x0, yl, cw, t, lc) + 12
    for t in a["right"]:
        yr += box(d, x0 + cw + 90, yr, cw, t, rc, dashed=a.get("right_dashed", False), fill="white") + 12
    bottom = max(yl, yr)
    mid = a.get("mid", "→")
    d.text((x0 + cw + 45 - F(40).getlength(mid) / 2, (y0 + 34 + bottom) // 2 - 28), mid, font=F(40), fill=INK)
    return bottom - y0


def t_stars(d, x0, y0, w, a):
    cx, cy, r = x0 + 60, y0 + 70, 54
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.45
        ang = -math.pi / 2 + k * math.pi / 5
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    d.polygon(pts, fill="#f2b705", outline="#c98f00")
    x, y = x0 + 150, y0 + 10
    for t in a["chips"]:
        cw = F(19).getlength(t) + 28
        if x + cw > x0 + w:
            x, y = x0 + 150, y + 50
        x += chip(d, x, y, t, GRN, filled=False) + 12
    return max(150, y - y0 + 60)


def t_checks(d, x0, y0, w, a):
    todo = a.get("todo", False)
    col = AMB if todo else GRN
    per_col = (len(a["items"]) + 1) // 2 if len(a["items"]) > 3 else len(a["items"])
    cw = (w - 20) // (2 if len(a["items"]) > 3 else 1)
    for i, t in enumerate(a["items"]):
        x = x0 + (i // per_col) * cw
        y = y0 + 6 + (i % per_col) * 50
        d.rounded_rectangle((x, y, x + 34, y + 34), 6, outline=col, width=3, fill="white")
        if not todo:
            d.text((x + 5, y - 4), "✓", font=F(30), fill=GRN)
        label(d, x + 48, y + 6, t, col=INK, size=19, maxw=cw - 60)
    return 20 + per_col * 50


def t_votes(d, x0, y0, w, a):
    y = y0
    for who, score, c in a["rows"]:
        d.ellipse((x0, y + 2, x0 + 36, y + 38), fill=LINE)
        d.ellipse((x0 + 10, y + 12, x0 + 15, y + 17), fill=INK)
        d.ellipse((x0 + 21, y + 12, x0 + 26, y + 17), fill=INK)
        d.arc((x0 + 9, y + 14, x0 + 27, y + 30), 20 if c != "red" else 200, 160 if c != "red" else 340, fill=INK, width=3)
        d.text((x0 + 50, y + 8), who, font=F(20), fill=INK)
        chip(d, x0 + 330, y + 1, score, COL[c])
        y += 50
    d.line((x0, y + 4, x0 + w - 40, y + 4), fill=LINE, width=3)
    res_c = COL[a.get("result_col", "red")]
    d.text((x0, y + 16), a["result"], font=F(26), fill=res_c)
    return y - y0 + 60


def t_chips(d, x0, y0, w, a):
    x = x0
    for name, val, c in a["rows"]:
        d.text((x, y0), name, font=F(17, False), fill=GRY)
        cw = chip(d, x, y0 + 26, val, COL[c])
        x += max(cw, F(17, False).getlength(name)) + 28
    return 80


def t_meters(d, x0, y0, w, a):
    y = y0
    for name, v, mx in a["rows"]:
        d.text((x0, y + 6), name, font=F(20), fill=INK)
        bx, bw = x0 + 170, w - 300
        d.rounded_rectangle((bx, y + 6, bx + bw, y + 32), 12, fill=LINE)
        c = GRN if v / mx >= 0.7 else AMB if v / mx >= 0.55 else RED
        d.rounded_rectangle((bx, y + 6, bx + int(bw * v / mx), y + 32), 12, fill=c)
        d.text((bx + bw + 14, y + 4), f"{v:g} of {mx}", font=F(20), fill=INK)
        y += 44
    return y - y0 + 4


def t_range(d, x0, y0, w, a):
    lo, hi, mx = a["lo"], a["hi"], a.get("max", 100)
    bx, bw = x0 + 10, w - 40
    y = y0 + 40
    d.rounded_rectangle((bx, y, bx + bw, y + 30), 14, fill=LINE)
    d.rounded_rectangle((bx + int(bw * lo / mx), y, bx + int(bw * hi / mx), y + 30), 14, fill=COL[a.get("col", "red")])
    for v in (0, mx):
        label(d, bx + int(bw * v / mx), y + 38, f"{v}{a.get('unit', '%')}", center=True)
    label(d, bx + int(bw * lo / mx), y - 30, f"{lo}{a.get('unit', '%')}", col=INK, bold=True, size=20, center=True)
    label(d, bx + int(bw * hi / mx), y - 30, f"{hi}{a.get('unit', '%')}", col=INK, bold=True, size=20, center=True)
    label(d, bx, y + 66, a["caption"], col=GRY, size=18)
    return 120


def t_bars(d, x0, y0, w, a):
    mx = max(v for _, v, _ in a["rows"])
    y = y0 + 4
    if a.get("title"):
        d.text((x0, y0), a["title"], font=F(19), fill=GRY)
        y += 34
    lw = max(120, max(int(F(20).getlength(n)) + 16 for n, _, _ in a["rows"]))   # label column fits the longest label
    for name, v, c in a["rows"]:
        d.text((x0, y + 4), name, font=F(20), fill=INK)
        bx, bw = x0 + lw, w - 140 - lw
        ln = max(6, int(bw * v / mx))
        d.rounded_rectangle((bx, y, bx + ln, y + 32), 8, fill=COL[c])
        d.text((bx + ln + 12, y + 4), a.get("fmt", "{:g}").format(v), font=F(20), fill=INK)
        y += 46
    return y - y0 + 4


def t_puzzle(d, x0, y0, w, a):
    n = len(a["have"]) + 1
    pw = min(220, (w - 20) // n - 16)
    for i, t in enumerate(a["have"]):
        x = x0 + i * (pw + 16)
        d.rounded_rectangle((x, y0 + 10, x + pw, y0 + 100), 14, fill="#cfe8d6", outline=GRN, width=3)
        label(d, x + 12, y0 + 30, t, col=INK, size=18, maxw=pw - 24)
    x = x0 + (n - 1) * (pw + 16)
    box(d, x, y0 + 10, pw, "", RED, h=90, dashed=True)
    d.text((x + pw // 2 - 12, y0 + 22), "?", font=F(40), fill=RED)
    yb = label(d, x, y0 + 108, a["missing"], col=RED, size=18, bold=True, maxw=max(pw, x0 + w - x))
    return yb - y0 + 6


def t_rulers(d, x0, y0, w, a):
    for i, (name, mark) in enumerate([(a["left"], 200), (a["right"], 70)]):
        x = x0 + i * 330
        d.rectangle((x, y0 + 20, x + 280, y0 + 56), fill="#f7e7a6", outline=AMB, width=2)
        for k in range(15):
            d.line((x + 10 + k * 18, y0 + 20, x + 10 + k * 18, y0 + (36 if k % 5 else 44)), fill=INK, width=2)
        d.polygon([(x + mark, y0 + 18), (x + mark - 10, y0 + 2), (x + mark + 10, y0 + 2)], fill=RED)
        d.text((x, y0 + 66), name, font=F(20), fill=INK)
    d.text((x0 + 660, y0 + 14), "≠", font=F(50), fill=RED)
    yb = label(d, x0 + 720, y0 + 14, a["note"], col=INK, size=19, maxw=w - 730)
    return max(110, yb - y0 + 10)


def t_blueprint(d, x0, y0, w, a):
    x = x0
    for t in a["items"]:
        bw = 260
        d.rectangle((x, y0 + 10, x + bw, y0 + 100), fill="#e3eefc", outline=BLU, width=2)
        for gx in range(x, x + bw, 20):
            d.line((gx, y0 + 10, gx, y0 + 100), fill="#c9dcf6")
        label(d, x + 14, y0 + 40, t, col=BLU, size=20, bold=True, maxw=bw - 28)
        x += bw + 30
    chip(d, x + 10, y0 + 36, a.get("stamp", "drawn, not tested"), RED, filled=False)
    return 120


def t_twins(d, x0, y0, w, a):
    box(d, x0, y0 + 10, 230, a["a"], RED, h=60)
    box(d, x0 + 280, y0 + 10, 230, a["b"], RED, h=60)
    d.line((x0 + 230, y0 + 40, x0 + 280, y0 + 40), fill=INK, width=6)
    d.text((x0 + 238, y0 + 4), "glued", font=F(14), fill=GRY)
    d.text((x0 + 540, y0 + 12), "→", font=F(40), fill=INK)
    y = y0 + 4
    for t in a["want"]:
        y += box(d, x0 + 600, y, w - 610, t, GRN, fill="white") + 10
    return max(90, y - y0)


def t_link(d, x0, y0, w, a):
    def island(x, t):
        d.ellipse((x, y0 + 20, x + 300, y0 + 110), fill="#cfe8d6", outline=GRN, width=3)
        label(d, x + 150, y0 + 52, t, col=INK, size=19, bold=True, center=True)
    island(x0, a["left"])
    island(x0 + 520, a["right"])
    if a.get("built"):
        d.line((x0 + 300, y0 + 65, x0 + 520, y0 + 65), fill=AMB, width=8)
        label(d, x0 + 410, y0 + 118, a.get("bridge", "connect them"), col=AMB, size=18, bold=True, center=True)
    else:
        d.line((x0 + 300, y0 + 65, x0 + 380, y0 + 65), fill="#9aa5ab", width=8)
        d.line((x0 + 440, y0 + 65, x0 + 520, y0 + 65), fill="#9aa5ab", width=8)
        d.text((x0 + 395, y0 + 34), "?", font=F(44), fill=RED)
    y = y0 + 124
    x = x0
    for t in a.get("questions", []):
        x += chip(d, x, y, t, RED, filled=False) + 12
    return 130 + (50 if a.get("questions") else 0) + (20 if a.get("built") else 0)


def t_rows_good_bad(d, x0, y0, w, a):
    y = y0
    for t in a["rows"]:
        box(d, x0, y, 360, t, GRY, h=42)
        chip(d, x0 + 380, y + 2, "✓ can help users", GRN, filled=False)
        chip(d, x0 + 600, y + 2, "✗ can hurt users or others", RED, filled=False)
        y += 52
    return y - y0


def t_pit(d, x0, y0, w, a):
    x, y = x0 + 10, y0 + 10
    for k in range(6):
        d.rectangle((x, y, x + 70, y + 18), fill=GRY)
        x += 70
        y += 18
    d.line((x, y, x + 60, y + 50), fill=RED, width=6)
    d.text((x + 50, y + 30), "↓ ∞", font=F(34), fill=RED)
    label(d, x0 + 560, y0 + 20, a["note"], col=INK, size=19, maxw=w - 570)
    return 170


def t_arrows(d, x0, y0, w, a):
    cx, cy = x0 + 150, y0 + 90
    d.line((cx, cy, cx + 230, cy - 60), fill=BLU, width=8)
    d.polygon([(cx + 240, cy - 64), (cx + 215, cy - 72), (cx + 222, cy - 46)], fill=BLU)
    d.line((cx, cy, cx + 230, cy + 50), fill=ORG, width=8)
    d.polygon([(cx + 242, cy + 54), (cx + 222, cy + 34), (cx + 216, cy + 60)], fill=ORG)
    d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=INK)
    label(d, cx + 260, cy - 90, a["a"], col=BLU, size=19, bold=True, maxw=w - 430)
    label(d, cx + 260, cy + 30, a["b"], col=ORG, size=19, bold=True, maxw=w - 430)
    return 170


def t_tower(d, x0, y0, w, a):
    base = y0 + 160
    d.rectangle((x0 + 40, base - 50, x0 + 160, base), fill=AMB)
    label(d, x0 + 100, base + 6, a["have"], col=INK, size=18, center=True)
    box(d, x0 + 300, base - 150, 120, "", GRN, h=150, dashed=True)
    label(d, x0 + 360, base + 6, a["want"], col=GRN, size=18, center=True)
    label(d, x0 + 500, y0 + 30, a.get("note", ""), col=INK, size=19, maxw=w - 510)
    return 200


def t_shortcut(d, x0, y0, w, a):
    box(d, x0, y0 + 50, 220, a["start"], BLU, h=50)
    box(d, x0 + w - 240, y0 + 50, 220, a["end"], BLU, h=50)
    pts = [(x0 + 220, y0 + 75), (x0 + 300, y0 + 140), (x0 + 420, y0 + 140), (x0 + 480, y0 + 30), (x0 + 600, y0 + 30), (x0 + w - 240, y0 + 75)]
    d.line(pts, fill=GRN, width=5)
    label(d, x0 + 330, y0 + 148, a.get("long", "the long way: read the question"), col=GRN, size=17)
    d.line((x0 + 220, y0 + 75, x0 + w - 240, y0 + 75), fill=RED, width=5)
    label(d, x0 + 300, y0 + 82, a["label"], col=RED, size=17, bold=True)
    return 180


def t_knobs(d, x0, y0, w, a):
    def knob(x, y, t, c):
        d.ellipse((x, y, x + 80, y + 80), fill=c, outline=INK, width=3)
        d.line((x + 40, y + 40, x + 40, y + 6), fill="white", width=6)
        label(d, x + 40, y + 90, t, col=INK, size=17, center=True)
    d.text((x0, y0), a["left_title"], font=F(20), fill=GRY)
    knob(x0 + 60, y0 + 34, a["left_knob"], GRY)
    d.text((x0 + 400, y0), a["right_title"], font=F(20), fill=GRN)
    knob(x0 + 420, y0 + 34, a["right_knobs"][0], GRN)
    knob(x0 + 640, y0 + 34, a["right_knobs"][1], GRN)
    return 160


def t_fanout(d, x0, y0, w, a):
    box(d, x0, y0 + 60, 230, a["center"], BLU, h=56)
    n = len(a["items"])
    for i, t in enumerate(a["items"]):
        y = y0 + i * 62
        d.line((x0 + 230, y0 + 88, x0 + 330, y + 28), fill=INK, width=3)
        box(d, x0 + 330, y + 4, 300, t, GRN, h=48, fill="white")
        if a.get("outs"):
            d.line((x0 + 630, y + 28, x0 + 680, y + 28), fill=INK, width=3)
            box(d, x0 + 680, y + 4, w - 690, a["outs"][i], AMB, h=48, fill="white")
    return max(130, n * 62 + 4)


def t_crowd(d, x0, y0, w, a):
    x = x0
    for n, text, c in a["groups"]:
        cols = 10
        for k in range(n):
            cx, cy = x + (k % cols) * 16, y0 + 10 + (k // cols) * 16
            d.ellipse((cx, cy, cx + 12, cy + 12), fill=COL[c])
        rows = (n + cols - 1) // cols
        label(d, x, y0 + 18 + rows * 16, text, col=COL[c], size=19, bold=True)
        x += max(200, int(F(19).getlength(text)) + 40)
    return 30 + ((max(g[0] for g in a["groups"]) + 9) // 10) * 16 + 30


def t_sizes(d, x0, y0, w, a):
    base = y0 + 170
    x = x0 + 20
    for name, hgt, ok in a["blocks"]:
        if ok:
            d.rectangle((x, base - hgt, x + 110, base), fill=BLU)
            d.text((x + 40, base - hgt - 46), "✓", font=F(36), fill=GRN)
        else:
            box(d, x, base - hgt, 110, "", GRY, h=hgt, dashed=True)
            d.text((x + 44, base - hgt - 50), "?", font=F(40), fill=RED)
        label(d, x + 55, base + 6, name, col=INK, size=18, center=True)
        x += 170
    if a.get("note"):
        label(d, x + 20, y0 + 60, a["note"], col=INK, size=19, maxw=x0 + w - x - 30)
    return 205


def t_magnifier(d, x0, y0, w, a):
    d.rectangle((x0 + 10, y0 + 6, x0 + 130, y0 + 156), fill="white", outline=GRY, width=3)
    for k in range(7):
        d.line((x0 + 24, y0 + 24 + k * 18, x0 + 116, y0 + 24 + k * 18), fill=LINE, width=4)
    d.ellipse((x0 + 40, y0 + 52, x0 + 100, y0 + 76), outline=RED, width=3)
    d.ellipse((x0 + 90, y0 + 70, x0 + 190, y0 + 170), outline=INK, width=6)
    d.line((x0 + 175, y0 + 158, x0 + 215, y0 + 198), fill=INK, width=10)
    y = y0 + 20
    for t in a["items"]:
        d.text((x0 + 250, y), "✗", font=F(24), fill=RED)
        y = label(d, x0 + 285, y + 2, t, col=INK, size=19, maxw=w - 300) + 10
    return max(205, y - y0)


def t_scale(d, x0, y0, w, a):
    cx = x0 + 250
    d.polygon([(cx - 20, y0 + 170), (cx + 20, y0 + 170), (cx, y0 + 60)], fill=GRY)
    d.line((cx - 180, y0 + 80, cx + 180, y0 + 50), fill=INK, width=6)
    for sx, sy, t, c in ((cx - 180, y0 + 80, a["left"], BLU), (cx + 180, y0 + 50, a["right"], GRN)):
        d.line((sx, sy, sx, sy + 40), fill=INK, width=3)
        d.rounded_rectangle((sx - 70, sy + 40, sx + 70, sy + 76), 10, fill=c)
        label(d, sx, sy + 46, t, col="white", size=18, bold=True, center=True)
    label(d, x0 + 520, y0 + 50, a.get("note", ""), col=INK, size=19, maxw=w - 530)
    return 185


def t_attack(d, x0, y0, w, a):
    cx, cy = x0 + 420, y0 + 90
    d.polygon([(cx - 60, cy - 70), (cx + 60, cy - 70), (cx + 60, cy + 10), (cx, cy + 70), (cx - 60, cy + 10)], fill=BLU)
    label(d, cx, cy - 20, a.get("shield", "the switch"), col="white", size=17, bold=True, center=True)
    for k, dy in enumerate((-50, 0, 50)):
        d.line((x0 + 20, cy + dy, cx - 80, cy + dy // 3), fill=RED, width=5)
        d.polygon([(cx - 70, cy + dy // 3), (cx - 92, cy + dy // 3 - 10), (cx - 92, cy + dy // 3 + 10)], fill=RED)
    label(d, x0 + 20, cy + 70, a.get("attack", "jailbreak attacks"), col=RED, size=19, bold=True)
    d.text((cx + 90, cy - 30), "holds?", font=F(30), fill=INK)
    return 180


def t_seeds(d, x0, y0, w, a):
    d.text((x0, y0), "now: 1 run", font=F(20), fill=GRY)
    d.ellipse((x0 + 60, y0 + 60, x0 + 84, y0 + 84), fill=BLU)
    d.text((x0 + 400, y0), "asked: several runs, show the spread", font=F(20), fill=GRN)
    xs = [430, 470, 515, 560, 600]
    ys = [70, 52, 82, 62, 76]
    for xx, yy in zip(xs, ys):
        d.ellipse((x0 + xx, y0 + yy, x0 + xx + 24, y0 + yy + 24), fill=GRN)
    d.line((x0 + 420, y0 + 120, x0 + 634, y0 + 120), fill=GRN, width=3)
    d.line((x0 + 420, y0 + 110, x0 + 420, y0 + 130), fill=GRN, width=3)
    d.line((x0 + 634, y0 + 110, x0 + 634, y0 + 130), fill=GRN, width=3)
    return 140


def t_grid(d, x0, y0, w, a):
    rows, cols = a["rows"], a["cols"]
    cx = x0 + 200
    for j, c in enumerate(cols):
        label(d, cx + j * 110 + 50, y0, c, col=GRY, size=16, center=True)
    for i, r in enumerate(rows):
        d.text((x0, y0 + 34 + i * 44), r, font=F(18, False), fill=INK)
        for j in range(len(cols)):
            d.rounded_rectangle((cx + j * 110, y0 + 28 + i * 44, cx + j * 110 + 100, y0 + 66 + i * 44), 6, fill="#cfe8d6", outline=GRN)
    label(d, cx + len(cols) * 110 + 20, y0 + 40, a.get("note", ""), col=INK, size=19, maxw=x0 + w - cx - len(cols) * 110 - 30)
    return 40 + len(rows) * 44


def t_gap(d, x0, y0, w, a):
    base = y0 + 150
    x = x0 + 20
    for name, h1, h2 in a["pairs"]:
        d.rectangle((x, base - h1, x + 60, base), fill=GRN)
        d.rectangle((x + 70, base - h2, x + 130, base), fill=GRY)
        label(d, x + 65, base + 6, name, col=INK, size=18, bold=True, center=True)
        x += 260
    label(d, x0 + 20, base + 32, "green: with the rule · grey: without it (sketch, not data)", col=GRY, size=16)
    label(d, x + 10, y0 + 40, a.get("note", ""), col=INK, size=19, maxw=x0 + w - x - 20)
    return 200


TPL = {k[2:]: v for k, v in globals().items() if k.startswith("t_")}


def render(card, path):
    kind, col = KINDS[card["kind"]]
    tmp = Image.new("RGB", (W, 1400), "white")
    d = ImageDraw.Draw(tmp)
    x0 = 50
    cw = chip(d, x0, 18, kind, col, size=20)
    d.text((x0 + cw + 14, 26), card.get("who", ""), font=F(18, False), fill=GRY)
    y = 72
    for ln in wrap(card["head"], F(26), W - x0 - 40):
        d.text((x0, y), ln, font=F(26), fill=INK)
        y += 34
    for ln in wrap(card.get("sub", ""), F(22, False), W - x0 - 40):
        d.text((x0, y), ln, font=F(22, False), fill=INK)
        y += 30
    y += 16
    used = TPL[card["tpl"]](d, x0, y, W - x0 - 40, card.get("args", {}))
    y += used + 14
    if card.get("fix"):   # owner Sun Dec 13 2026: every weakness, concern and fix card also shows the fix the reviewer asked for
        lines = wrap(card["fix"], F(21, False), W - x0 - 80)
        sh = 48 + len(lines) * 29
        d.rounded_rectangle((x0, y, W - 30, y + sh), 12, fill="#e9f6ec", outline=GRN, width=3)
        d.text((x0 + 18, y + 10), "FIX ASKED", font=F(18), fill=GRN)
        ty = y + 38
        for ln in lines:
            d.text((x0 + 18, ty), ln, font=F(21, False), fill=INK)
            ty += 29
        y += sh + 4
    H = y + 14
    im = tmp.crop((0, 0, W, H))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, W - 3, H - 3), 16, outline=LINE, width=3)
    d.rounded_rectangle((2, 2, 24, H - 3), 10, fill=col)
    im.save(path, optimize=True)


def words(text):
    return re.sub(r"(?m)^\s*!\[[^\]]*\]\(visuals/[^)]*\)\s*$", "", text).split()




def words(text):
    return re.sub(r"(?m)^\s*!\[[^\]]*\]\(visuals/[^)]*\)\s*$", "", text).split()


def run_dir(reviews, stem_strip):
    here = os.path.join(reviews, "visuals")
    cards_path = os.path.join(here, "cards.json")
    if not os.path.exists(cards_path):
        print(f"{reviews}: no visuals/cards.json yet (write one card per reviewer point first)")
        return 0
    cards = json.load(open(cards_path, encoding="utf-8"))
    by_file = {}
    for c in cards:
        by_file.setdefault(c["file"], []).append(c)
    total = 0
    for fname, cs in by_file.items():
        path = os.path.join(reviews, fname)
        lines = open(path, encoding="utf-8").read().split("\n")
        before = words("\n".join(lines))
        stem = re.sub(r"_review$", "", fname[:-3])  # <venue>_review.md (Dec 15 2026): the card folder keeps the venue name
        stem = re.sub(stem_strip, "", stem) if stem_strip else stem
        os.makedirs(os.path.join(here, stem), exist_ok=True)
        located = []
        for c in cs:
            if c["kind"] not in KINDS or c["tpl"] not in TPL:
                sys.exit(f"FAIL {fname}: unknown kind {c['kind']!r} or template {c['tpl']!r}")
            hits = [i for i, ln in enumerate(lines) if ln.startswith(c["anchor"])]
            nth = c.get("nth", 1)
            if len(hits) < nth or (len(hits) > 1 and "nth" not in c):
                sys.exit(f"FAIL {fname}: anchor {c['anchor']!r} found {len(hits)} times")
            located.append((hits[nth - 1], c))
        located.sort(key=lambda t: t[0])
        for n, (i, c) in enumerate(located, 1):
            rel = f"visuals/{stem}/{n:02d}_{c['kind']}.png"
            render(c, os.path.join(reviews, rel))
            c["_img"] = rel
        for i, c in sorted(located, key=lambda t: -t[0]):
            alt = "ELI5: " + re.sub(r"[\[\]()]", "", c["head"])
            indent = "  " if lines[i].lstrip().startswith("- ") or (lines[i].startswith(" ") and not lines[i].startswith("   ")) or c.get("indent") else ""
            img = f"{indent}![{alt}]({c['_img']})"
            if any(c["_img"] in ln for ln in lines[i + 1:i + 4]):
                continue
            nxt_blank = i + 1 < len(lines) and lines[i + 1].strip() == ""
            lines[i + 1:i + 1] = ["", img] if nxt_blank else ["", img, ""]
        out = "\n".join(lines)
        if words(out) != before:
            sys.exit(f"FAIL {fname}: review words changed")
        open(path, "w", encoding="utf-8").write(out)
        total += len(located)
        print(f"{fname}: {len(located)} cards -> visuals/{stem}/ (review words unchanged)")
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.getcwd())
    ap.add_argument("--profile", default=None)
    args = ap.parse_args()
    prof = load_profile(args.root, args.profile)
    total = 0
    for rd in prof["review_dirs"]:
        total += run_dir(os.path.join(args.root, rd), prof["stem_strip"])
    print(f"{total} cards")


if __name__ == "__main__":
    main()
