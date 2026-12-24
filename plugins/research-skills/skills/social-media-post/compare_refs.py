#!/usr/bin/env python3
"""compare_refs.py: measure the day's video beside the 6 most-liked research-result videos (owner Wed Dec 23 2026: "download these videos
and update /social-media-post SKILL to compare each day's generated video with these 6 ones / goal: OUR video should be just animation of
just single shot / currently it seems to be just zooming in and out across various numbers").

  python3 -I compare_refs.py --fetch   --refs <local dir>                  # download the 6 videos again at full size from their X posts
  python3 -I compare_refs.py --measure --refs <local dir>                  # measure them again into reference_videos.json
  python3 -I compare_refs.py <our.mp4> [--refs <local dir>] [--out <dir>]  # table, verdict and compare.png (default: the small copies in reference_videos/)
  python3 -I compare_refs.py --selftest

What is measured:
  cuts    jumps to another shot (ffmpeg scene score over 0.30); a single shot has 0
  moves   share of the film in which things move BY THEMSELVES. Frames 0.2 s apart are blurred (so fine text does not shimmer) and shrunk,
          the one zoom and pan that best turns the first into the second is taken out, and what is left is read on a 9 x 5 grid. At least
          3 tiles must still differ by 4 grey levels. A camera gliding over a still picture leaves nothing; a moving hand or robot does.
  starts  seconds until something first moves by itself
Refused (exit 1): any cut, or a moves share under the lowest of the reference videos that are one unbroken shot (reference_videos.json).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from multiprocessing import Pool

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageStat

HERE = os.path.dirname(os.path.abspath(__file__))
REF_JSON = os.path.join(HERE, "reference_videos.json")
REF_DIR = os.path.join(HERE, "reference_videos")   # small copies (480 px high at most), credited in its README.md
GW, GH, FPS = 128, 72, 5
BOX = (10, 10, GW - 10, GH - 10)   # the frame edge brings new picture in during a pan, so it is not judged
CUT = 0.30                         # ffmpeg scene score of a jump to another shot
TILE, NTILES = 4, 3                # grey levels, and how many of the 45 tiles must differ by that much
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
UA = {"User-Agent": "Mozilla/5.0"}


def duration(mp4):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def cuts(mp4):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", mp4, "-vf", f"scale=320:-2,select='gt(scene,{CUT})',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [round(float(t), 2) for t in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def grey(mp4):
    w, h = 512, 288
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vf", f"fps={FPS},scale={w}:{h}:flags=area,format=gray", "-an", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    n = w * h
    return [Image.frombytes("L", (w, h), raw[i:i + n]).filter(ImageFilter.GaussianBlur(7)).resize((GW, GH), Image.BOX)
            for i in range(0, len(raw) - n + 1, n)]


def warp(a, s, tx, ty):
    cx, cy = GW / 2, GH / 2
    return a.transform((GW, GH), Image.AFFINE, (1 / s, 0, cx - (cx + tx) / s, 0, 1 / s, cy - (cy + ty) / s), Image.BILINEAR)


def moves(pair):
    """True when no single zoom and pan of the first frame gives the second one."""
    a, b = (Image.frombytes("L", (GW, GH), x) for x in pair)
    left = lambda s, tx, ty: ImageStat.Stat(ImageChops.difference(warp(a, s, tx, ty).crop(BOX), b.crop(BOX))).mean[0]
    best = (left(1, 0, 0), 1.0, 0.0, 0.0)
    if best[0] <= 0.02: return False
    for s in (0.85, 0.92, 0.97, 1.0, 1.03, 1.08, 1.17):
        for tx in range(-16, 17, 4):
            for ty in range(-12, 13, 4): best = min(best, (left(s, tx, ty), s, tx, ty))
    ds, dt = 0.03, 2.0
    for _ in range(6):
        _, s0, x0, y0 = best
        for s in (s0 - ds, s0, s0 + ds):
            for tx in (x0 - dt, x0, x0 + dt):
                for ty in (y0 - dt, y0, y0 + dt): best = min(best, (left(s, tx, ty), s, tx, ty))
        ds /= 2; dt /= 2
    t = ImageChops.difference(warp(a, *best[1:]).crop(BOX), b.crop(BOX)).resize((9, 5), Image.BOX)
    return sorted(t.tobytes(), reverse=True)[NTILES - 1] >= TILE


def measure(mp4):
    fr = [f.tobytes() for f in grey(mp4)]
    if len(fr) < 3: raise SystemExit(f"{mp4}: under 3 frames at {FPS} a second; not a film")
    with Pool() as p: mv = p.map(moves, list(zip(fr, fr[1:])), chunksize=8)
    ct = cuts(mp4)
    for c in ct:                                   # the jump of a cut is not motion
        for k in range(len(mv)):
            if k / FPS - 0.05 < c <= (k + 1) / FPS + 0.05: mv[k] = False
    return {"seconds": round(duration(mp4), 1), "cuts": len(ct), "moves_pct": round(100 * sum(mv) / len(mv)),
            "starts_s": next((round(k / FPS, 1) for k, x in enumerate(mv) if x), None)}


def refs(): return json.load(open(REF_JSON, encoding="utf-8"))


def ref_dir(d=None):
    """The first folder that holds all 6 videos: the given one, else the small copies beside this script; None when neither does."""
    return next((x for x in (d, REF_DIR) if x and all(os.path.exists(os.path.join(x, v["file"])) for v in refs()["videos"])), None)


def floor_pct(r=None):
    """The lowest moves share among the reference videos that are one unbroken shot."""
    return min(v["moves_pct"] for v in (r or refs())["videos"] if v["cuts"] == 0)


def findings(m, r=None):
    lo, out = floor_pct(r), []
    if m["cuts"]: out.append(f"single shot: {m['cuts']} cut(s) to another shot; the video must be one unbroken shot (0 cuts)")
    if m["moves_pct"] < lo:
        out.append(f"single shot: things move by themselves in {m['moves_pct']}% of the film; the lowest single-shot reference has {lo}%. "
                   "A camera zooming or gliding over a still picture does not count")
    return out


def fetch(d):
    os.makedirs(d, exist_ok=True)
    for v in refs()["videos"]:
        p = os.path.join(d, v["file"])
        if os.path.exists(p): print("have", v["file"]); continue
        user, _, i = v["post"].split("/")[-3:]
        t = json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.fxtwitter.com/{user}/status/{i}", headers=UA), timeout=30))["tweet"]
        with urllib.request.urlopen(urllib.request.Request(t["media"]["videos"][0]["url"], headers=UA), timeout=300) as s, open(p + ".part", "wb") as o:
            while (b := s.read(1 << 20)): o.write(b)
        os.rename(p + ".part", p); print("saved", v["file"], os.path.getsize(p) // 1024, "KB")


def frames(mp4, n, w, h):
    out, d = [], duration(mp4)
    for k in range(n):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{(k + 0.5) * d / n:.2f}", "-i", mp4, "-frames:v", "1", "-vf",
                              f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True).stdout
        out.append(Image.frombytes("RGB", (w, h), raw) if len(raw) == w * h * 3 else Image.new("RGB", (w, h)))
    return out


def picture(rows, path):
    """One row per video: 6 frames spread over its whole length, its numbers above. Holds other people's frames, so it stays local."""
    w, h, n, top = 256, 144, 6, 34
    im = Image.new("RGB", (w * n, (h + top) * len(rows)), "white"); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 20)
    for i, (name, mp4, m) in enumerate(rows):
        y = i * (h + top)
        d.text((8, y + 5), f"{name}: {m['seconds']:.0f} s, {m['cuts']} cuts, moves by itself {m['moves_pct']}% of the time", font=f, fill=(200, 60, 0) if i == 0 else (0, 0, 0))
        for k, fr in enumerate(frames(mp4, n, w, h)): im.paste(fr, (k * w, y + top))
    im.save(path)


def table(name, m, r):
    row = lambda *c: print("| " + " | ".join(str(x) for x in c) + " |")
    row("Video", "Likes", "Seconds", "Cuts", "Moves by itself"); row(*["---"] * 5)
    row(f"**{name}**", "", m["seconds"], m["cuts"], f"{m['moves_pct']}%")
    for v in r["videos"]: row(v["name"], f"{v['likes']:,}", v["seconds"], v["cuts"], f"{v['moves_pct']}%")


def selftest():
    tmp = tempfile.mkdtemp()
    still = Image.new("RGB", (2560, 1440), "white"); d = ImageDraw.Draw(still); f = ImageFont.truetype(FONT, 90)
    for i in range(24):
        x, y = 80 + (i % 6) * 410, 80 + (i // 6) * 340
        d.rectangle((x, y, x + 300, y + 40 + 9 * i), fill=((i * 53) % 256, (i * 97) % 256, (i * 29) % 256)); d.text((x, y + 250), str(i * 37), font=f, fill="black")
    still.save(os.path.join(tmp, "still.png"))
    mk = lambda out, *a: (subprocess.run(["ffmpeg", "-v", "error", "-y", *a, "-pix_fmt", "yuv420p", os.path.join(tmp, out)], check=True), os.path.join(tmp, out))[1]
    zoom = mk("zoom.mp4", "-i", os.path.join(tmp, "still.png"), "-vf",
              "zoompan=z='1.6+0.6*sin(on/40)':x='(iw-iw/zoom)*(0.5+0.4*sin(on/55))':y='(ih-ih/zoom)*(0.5+0.4*cos(on/47))':d=240:s=1280x720:fps=30", "-frames:v", "240")
    ball = lambda c, bg: ["-f", "lavfi", "-i", f"color={bg}:s=1280x720:r=30:d=4", "-f", "lavfi", "-i", f"color={c}:s=320x320:r=30:d=4"]
    ov = "[0][1]overlay=x='480+400*sin(3*t)':y='200+180*cos(4*t)'"
    one = mk("one.mp4", *ball("orange", "navy"), "-filter_complex", ov)
    two = mk("two.mp4", *ball("black", "white"), "-filter_complex", ov)
    lst = os.path.join(tmp, "l.txt"); open(lst, "w").write(f"file '{one}'\nfile '{two}'\n")
    cut = mk("cut.mp4", "-f", "concat", "-safe", "0", "-i", lst)
    frozen = mk("frozen.mp4", "-loop", "1", "-i", os.path.join(tmp, "still.png"), "-vf", "scale=1280:720", "-t", "4", "-r", "30")
    bad = 0
    for name, p, want in (("a camera zooming and gliding over a still chart", zoom, False), ("one shot with a moving thing", one, True),
                          ("two shots joined by a cut", cut, False), ("a frozen picture", frozen, False)):
        m = measure(p); got = not findings(m); bad += got != want
        print(f"{'ok  ' if got == want else 'FAIL'} {name}: {'pass' if got else 'refused'} {m}")
    print(f"selftest {4 - bad}/4"); return 1 if bad else 0


def main():
    a = sys.argv[1:]; opt = lambda k: a[a.index(k) + 1] if k in a else None
    if "--selftest" in a: return selftest()
    d = opt("--refs")
    if "--fetch" in a and d: fetch(d); return 0
    if "--measure" in a and d:
        r = refs()
        for v in r["videos"]: v.update(measure(os.path.join(d, v["file"]))); print(v["name"], {k: v[k] for k in ("seconds", "cuts", "moves_pct", "starts_s")}, flush=True)
        json.dump(r, open(REF_JSON, "w", encoding="utf-8"), indent=1, ensure_ascii=False); print("lowest single-shot reference:", floor_pct(r), "%"); return 0
    if not a or a[0].startswith("-"): print(__doc__); return 2
    r = refs(); m = measure(a[0]); table("Ours", m, r)
    src = ref_dir(d)
    if src:
        out = opt("--out") or d or os.path.dirname(os.path.abspath(a[0])); os.makedirs(out, exist_ok=True); p = os.path.join(out, "compare.png")
        picture([("OURS", a[0], m)] + [(v["name"], os.path.join(src, v["file"]), v) for v in r["videos"]], p); print("picture:", p)
    bad = findings(m, r); print("\n".join(["REFUSED:"] + [" - " + b for b in bad]) if bad else f"PASS: one shot, moving by itself {m['moves_pct']}% of the time (floor {floor_pct(r)}%)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
