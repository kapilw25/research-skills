#!/usr/bin/env python3
"""make_image_video.py: ONE image becomes a 59-second animated video for X (owner Mon Dec 21 2026: "59 second [highly single image
animation] but of just 1 image [do NOT add lot of projects] ... end [CTA] each video with a single command ... how and why to execute
the package within 5 seconds").

  python3 -I make_image_video.py <facts.json> [--profile <posting project's profile .md>] [--out <dir>]

Scenes (1280x720, 30 fps, no sound, captions burned in):
  0-5 s    hook: the camera already moving on the hook region, the hook line large at the top
  5-49 s   3 to 6 beats: the camera glides to each region, an orange frame marks it, one caption at the bottom
  49-54 s  pull back to the whole image, the takeaway line
  54-59 s  end card: a title ("Try it yourself" unless cta.title says more), the one command (git clone or pip install), why to run it, "command and link in the reply"

Writes <facts dir>/x_<date>_<project>.mp4, video.json (size, sha256) and sheet.png (one frame per scene, for the look before sending).
Refuses facts that break a text rule (common.text_findings) and a region so small the picture would be blown up over 1.6 times.
"""
import hashlib
import math
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import common  # noqa: E402

W, H, FPS, DUR = 1280, 720, 30, 59.0
HOOK_END, BEATS_END, TAKE_END = 5.0, 49.0, 54.0
MOVE = 1.4
MAX_UPSCALE = 1.6
ACCENT = (255, 122, 0)
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
font = lambda size, bold=True, mono=False: ImageFont.truetype(FONT_DIR + ("DejaVuSansMono-Bold.ttf" if mono else "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def wrap(text, f, width, breaks=""):
    """Word wrap; a word longer than the line is cut after one of `breaks` (a command's / # ?), else left whole."""
    words = []
    for w in text.split(" "):
        while breaks and f.getlength(w) > width:
            cut = max((i for i, c in enumerate(w) if c in breaks and f.getlength(w[:i + 1]) <= width), default=None)
            if cut is None: break
            words.append(w[:cut + 1]); w = w[cut + 1:]
        words.append(w)
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + ([cur] if cur else [])


HOOK_SAFE = (40, 186, W - 40, H - 24)   # below the hook band (2 lines of 54 px)
BEAT_SAFE = (40, 76, W - 40, H - 160)   # below the project chip, above the caption band (2 lines of 44 px)


class Camera:
    """A view rect in image pixels. Each region is fitted into the part of the frame no caption covers; outside the image the frame
    shows the image's own edge colour. Every frame maps whole output pixels to exact image coordinates, so nothing wobbles."""
    def __init__(self, img):
        self.img = img.convert("RGB"); self.iw, self.ih = img.size
        edge = [self.img.getpixel((x, y)) for x in (0, self.iw - 1) for y in (0, self.ih - 1)]
        self.bg = max(set(edge), key=edge.count)

    def rect(self, box, safe=BEAT_SAFE, pad=0.03):
        x0, y0, x1, y1 = box[0] * self.iw, box[1] * self.ih, box[2] * self.iw, box[3] * self.ih
        bw, bh = (x1 - x0) * (1 + 2 * pad), (y1 - y0) * (1 + 2 * pad)
        s = min((safe[2] - safe[0]) / bw, (safe[3] - safe[1]) / bh)
        rx = (x0 + x1) / 2 - (safe[0] + safe[2]) / 2 / s
        ry = (y0 + y1) / 2 - (safe[1] + safe[3]) / 2 / s
        return (rx, ry, rx + W / s, ry + H / s)

    def full(self, safe=BEAT_SAFE):
        return self.rect((0, 0, 1, 1), safe, 0.02)

    def shot(self, r):
        sx = (r[2] - r[0]) / W; sy = (r[3] - r[1]) / H
        if r[0] >= 0 and r[1] >= 0 and r[2] <= self.iw and r[3] <= self.ih:
            return self.img.resize((W, H), Image.LANCZOS, box=r)
        fr = Image.new("RGB", (W, H), self.bg)
        px0 = max(0, math.ceil(-r[0] / sx)); py0 = max(0, math.ceil(-r[1] / sy))
        px1 = min(W, math.floor((self.iw - r[0]) / sx)); py1 = min(H, math.floor((self.ih - r[1]) / sy))
        if px1 > px0 and py1 > py0:
            src = (r[0] + px0 * sx, r[1] + py0 * sy, r[0] + px1 * sx, r[1] + py1 * sy)
            fr.paste(self.img.resize((px1 - px0, py1 - py0), Image.LANCZOS, box=src), (px0, py0))
        return fr

    def to_frame(self, box, r):
        sx, sy = W / (r[2] - r[0]), H / (r[3] - r[1])
        x0, y0, x1, y1 = box[0] * self.iw, box[1] * self.ih, box[2] * self.iw, box[3] * self.ih
        return ((x0 - r[0]) * sx, (y0 - r[1]) * sy, (x1 - r[0]) * sx, (y1 - r[1]) * sy)


def zoom(r, k):
    cx, cy, w, h = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, (r[2] - r[0]) * k, (r[3] - r[1]) * k
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def band(frame, text, top, alpha, size=44):
    if alpha <= 0: return frame
    f = font(size)
    lines = wrap(text, f, W - 120)[:2]
    lh = int(size * 1.25); bh = lh * len(lines) + 36
    y0 = 0 if top else H - bh
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rectangle((0, y0, W, y0 + bh), fill=(17, 24, 39, int(255 * alpha)))
    for i, ln in enumerate(lines):
        d.text(((W - f.getlength(ln)) / 2, y0 + 18 + i * lh), ln, font=f, fill=(255, 255, 255, int(255 * alpha)))
    return Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")


def spot(frame, q, a):
    """Dim everything outside the region q (frame pixels), so neighbours cut by the frame edge read as background, not as content."""
    if a <= 0: return frame
    m = Image.new("L", (W, H), int(190 * a)); ImageDraw.Draw(m).rectangle([round(v) for v in q], fill=0)
    return Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), frame, m)


def chip(frame, project):
    f = font(26); d = ImageDraw.Draw(frame)
    w = f.getlength(project) + 28
    d.rounded_rectangle((18, 18, 18 + w, 62), 10, fill=(17, 24, 39))
    d.text((32, 24), project, font=f, fill=(255, 255, 255))
    return frame


def end_card(fx, alpha):
    card = Image.new("RGB", (W, H), (17, 24, 39)); d = ImageDraw.Draw(card)
    t = fx["cta"].get("title", "Try it yourself"); f = font(58)
    d.text(((W - f.getlength(t)) / 2, 56), t, font=f, fill=(255, 255, 255))
    cmd = fx["cta"]["command"]
    for size in range(44, 29, -2):
        fm = font(size, mono=True)
        parts = [wrap(p, fm, W - 220, breaks="/#?&") for p in cmd.split(" && ")]
        lines = [ln for p in parts for ln in p]
        starts = {sum(len(q) for q in parts[:k]) for k in range(len(parts))}
        if len(lines) <= 4 and all(fm.getlength(ln) <= W - 220 for ln in lines): break
    else:
        raise SystemExit("cta: the command needs over 4 lines at 30 px on the end card; shorten it")
    lh = int(size * 1.3); top = 160; gap = lh // 2; bh = lh * len(lines) + gap * (len(starts) - 1) + 40
    d.rounded_rectangle((60, top, W - 60, top + bh), 18, fill=(0, 0, 0), outline=ACCENT, width=4)
    for i, ln in enumerate(lines):
        y = top + 20 + i * lh + gap * sum(1 for k in starts if 0 < k <= i)
        d.text((90, y), ("$ " if i in starts else "  ") + ln, font=fm, fill=(120, 255, 140))
    fw = font(40, bold=False)
    for i, ln in enumerate(wrap(fx["cta"]["why"], fw, W - 160)[:2]):
        d.text(((W - fw.getlength(ln)) / 2, top + bh + 40 + i * 52), ln, font=fw, fill=(255, 255, 255))
    ff = font(32); t = "Command and link in the reply"
    d.text(((W - ff.getlength(t)) / 2, H - 82), t, font=ff, fill=ACCENT)
    return card, size


def build(fx, out_dir):
    img = Image.open(fx["_image"]).convert("RGB")
    cam = Camera(img)
    boxes = [fx["hook_box"]] + [b["box"] for b in fx["beats"]]
    for i, bx in enumerate(boxes):
        r = cam.rect(bx, HOOK_SAFE if i == 0 else BEAT_SAFE)
        up = W / (r[2] - r[0])
        if up > MAX_UPSCALE:
            raise SystemExit(f"region {i} is {r[2] - r[0]:.0f} px wide in the image: the video would blow it up {up:.1f}x "
                             f"(limit {MAX_UPSCALE}x); give a larger render of the image (a PDF figure at 300 dpi or more)")
    n = len(fx["beats"]); beat = (BEATS_END - HOOK_END) / n
    hook_r = cam.rect(fx["hook_box"], HOOK_SAFE)
    take_r = cam.rect(fx["takeaway_box"]) if fx.get("takeaway_box") else cam.full()
    plan = [(HOOK_END + i * beat, cam.rect(b["box"]), b) for i, b in enumerate(fx["beats"])]
    card, cmd_size = end_card(fx, 1.0)

    def at(t):
        if t < HOOK_END:
            r = zoom(hook_r, 1.08 - 0.08 * ease(t / HOOK_END))
            fr = spot(cam.shot(r), cam.to_frame(fx["hook_box"], r), 1.0)
            return band(fr, fx["hook"], True, 1.0, 54), r, None
        if t < BEATS_END:
            i = min(int((t - HOOK_END) // beat), n - 1); t0, r1, b = plan[i]
            prev = hook_r if i == 0 else plan[i - 1][1]
            u = (t - t0) / MOVE
            if u < 1: r = lerp(prev, zoom(r1, 1.05), ease(u))
            else: r = zoom(r1, 1.05 - 0.05 * ease((t - t0 - MOVE) / (beat - MOVE)))
            fr = cam.shot(r)
            a = ease((t - t0 - MOVE + 0.2) / 0.4) * (1 - ease((t - (t0 + beat - 0.25)) / 0.25))
            if a > 0:
                fr = spot(fr, cam.to_frame(b["box"], r), a)
                d = ImageDraw.Draw(fr); q = cam.to_frame(b["box"], r)
                d.rectangle(q, outline=ACCENT, width=6)
            return band(fr, b["caption"], False, a), r, None
        if t < TAKE_END:
            u = (t - BEATS_END) / 1.6
            r = lerp(plan[-1][1], zoom(take_r, 1.05), ease(u)) if u < 1 else \
                zoom(take_r, 1.05 - 0.05 * ease((t - BEATS_END - 1.6) / (TAKE_END - BEATS_END - 1.6)))
            fr = cam.shot(r)
            a = ease((t - BEATS_END - 1.4) / 0.4)
            if fx.get("takeaway_box") and a > 0:
                fr = spot(fr, cam.to_frame(fx["takeaway_box"], r), a)
                ImageDraw.Draw(fr).rectangle(cam.to_frame(fx["takeaway_box"], r), outline=ACCENT, width=6)
            return band(fr, fx["takeaway"], False, a), r, None
        u = ease((t - TAKE_END) / 0.5)
        last = cam.shot(cam.full())
        return Image.blend(last, card, u) if u < 1 else card, None, "card"

    os.makedirs(out_dir, exist_ok=True)
    slug = "".join(c if c.isalnum() else "_" for c in fx["project"].lower())
    mp4 = os.path.join(out_dir, f"x_{fx['date']}_{slug}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "22", "-maxrate", "1100k", "-bufsize", "2200k", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    sheet_t = [0.3, 2.5, 4.7] + [HOOK_END + (i + 0.6) * beat for i in range(n)] + [TAKE_END - 0.5, DUR - 0.5]
    sheet = []
    for k in range(int(DUR * FPS)):
        t = k / FPS
        fr = at(t)[0]
        if HOOK_END <= t < TAKE_END: fr = chip(fr, fx["project"])
        p.stdin.write(fr.tobytes())
        if any(abs(t - s) < 0.5 / FPS for s in sheet_t): sheet.append((t, fr.copy()))
    p.stdin.close()
    if p.wait() != 0: raise SystemExit("ffmpeg failed")
    cols = 3; th = (W // 3, H // 3); rows = (len(sheet) + cols - 1) // cols
    sh = Image.new("RGB", (cols * th[0], rows * (th[1] + 30)), "white"); d = ImageDraw.Draw(sh)
    for i, (t, fr) in enumerate(sheet):
        x, y = (i % cols) * th[0], (i // cols) * (th[1] + 30)
        sh.paste(fr.resize(th, Image.LANCZOS), (x, y + 30)); d.text((x + 6, y + 4), f"{t:.1f} s", font=font(20), fill=(0, 0, 0))
    sh.save(os.path.join(out_dir, "sheet.png"))
    sha = hashlib.sha256(open(mp4, "rb").read()).hexdigest()
    info = {"video": os.path.abspath(mp4), "sha256": sha, "sha8": sha[:8], "bytes": os.path.getsize(mp4), "end_command_px": cmd_size,
            "facts": os.path.join(fx["_dir"], "facts.json")}
    json.dump(info, open(os.path.join(out_dir, "video.json"), "w"), indent=1)
    return info


def main():
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        print(__doc__); return 2
    fx = common.load_facts(a[0])
    prof = common.load_profile(os.getcwd(), a[a.index("--profile") + 1] if "--profile" in a else None)
    bad = common.text_findings(fx, prof)
    if bad:
        print("REFUSED, the facts break these rules:"); [print(" -", b) for b in bad]; return 1
    info = build(fx, a[a.index("--out") + 1] if "--out" in a else fx["_dir"])
    print(json.dumps(info, indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
