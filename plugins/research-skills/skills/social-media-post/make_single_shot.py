#!/usr/bin/env python3
"""make_single_shot.py: ONE unbroken shot of the project's own moving output becomes the day's X video (owner Wed Dec 23 2026: "OUR video
should be just animation of just single shot / currently it seems to be just zooming in and out across various numbers").

  python3 -I make_single_shot.py <facts.json> [--profile <posting project's profile .md>] [--out <dir>]

The shot fills the frame from the first frame to the last. Nothing zooms, nothing cuts, no card replaces it. Words lie over the running shot:
  0 to 4.5 s   the hook, on a band at the top
  all along    a label of one or two lines at the bottom left: what is being done, who does it, and that it is sped up or simulated
  last 6 s     the one command and why to run it, on a band at the top; the shot keeps running under it

facts.film: {"src": the film, "source": where it comes from, "crop": [x, y, w, h] in its pixels, "drop_still": true (repeated frames are
taken out, every frame shown is real), "speed": 3, "start": s, "end": s (seconds AFTER still frames are out and the speed is applied),
"label": "..."}

Writes <facts dir>/x_<date>_<project>.mp4 (1280x720, 30 fps, no sound), video.json (size, sha256) and sheet.png (12 frames, for the look
before sending). Refuses facts that break a text rule, a still picture as source, a crop enlarged over 2 times, a cut inside the shot.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
import common  # noqa: E402
import compare_refs  # noqa: E402

W, H, FPS = 1280, 720, 30
HOOK_S, END_S, FADE = 4.5, 6.0, 0.3
MAX_ENLARGE = 2.0
ACCENT, INK = (255, 170, 60, 255), (13, 18, 30, 215)
FONT_DIR = "/usr/share/fonts/truetype/dejavu/"
font = lambda size, bold=True, mono=False: ImageFont.truetype(FONT_DIR + ("DejaVuSansMono-Bold.ttf" if mono else "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)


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


def hook_layer(text):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = font(50)
    lines = wrap(text, f, W - 100)
    if len(lines) > 2: raise SystemExit("hook: needs over 2 lines at 50 px; shorten it")
    d.rectangle((0, 0, W, 34 + 62 * len(lines)), fill=INK)
    for i, ln in enumerate(lines): d.text(((W - f.getlength(ln)) / 2, 14 + 62 * i), ln, font=f, fill="white")
    return im


def label_layer(text):
    """One or two lines (split at a newline), each as large as fits: what is being done, then who does it and how the film was treated."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); lines = text.split("\n")
    if len(lines) > 2: raise SystemExit("film.label: at most 2 lines")
    fs = [next((font(k) for k in range(34, 27, -1) if font(k).getlength(ln) <= W - 72), None) for ln in lines]
    if None in fs: raise SystemExit("film.label: a line is wider than the frame at 28 px; shorten it")
    h = 46 * len(lines) + 10; w = max(f.getlength(ln) for f, ln in zip(fs, lines)) + 32
    d.rounded_rectangle((18, H - 14 - h, 18 + w, H - 14), 10, fill=INK)
    for i, (f, ln) in enumerate(zip(fs, lines)): d.text((34, H - 14 - h + 28 + 46 * i), ln, font=f, fill="white", anchor="lm")
    return im


def end_layer(cta):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); fw = font(36)
    why = wrap(cta["why"], fw, W - 80)
    if len(why) > 1: raise SystemExit("cta.why: needs over 1 line at 36 px; shorten it")
    for size in range(36, 27, -1):
        fm = font(size, mono=True)
        parts = [wrap(p, fm, W - 130, breaks="/#?&") for p in cta["command"].split(" && ")]
        if sum(map(len, parts)) <= 3 and all(fm.getlength(ln) <= W - 130 for p in parts for ln in p): break
    else: raise SystemExit("cta.command: needs over 3 lines at 28 px; shorten it")
    n = sum(map(len, parts)); lh = int(size * 1.3)
    d.rectangle((0, 0, W, 78 + lh * n + 16), fill=(13, 18, 30, 235)); d.text(((W - fw.getlength(why[0])) / 2, 16), why[0], font=fw, fill=ACCENT)
    y = 74
    for p in parts:
        for i, ln in enumerate(p): d.text((40, y), ("$ " if i == 0 else "  ") + ln, font=fm, fill=(140, 255, 160, 255)); y += lh
    return im


def base(film, src, out):
    """The bare shot, no words: crop, repeated frames out, speed, trim, scale. Returns its length in seconds."""
    p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                                   "stream=width,height,avg_frame_rate,nb_read_packets", "-of", "json", src], capture_output=True, text=True).stdout or "{}")
    st = (p.get("streams") or [{}])[0]
    if int(st.get("nb_read_packets", 0)) < 30: raise SystemExit("film.src: a still picture or under 30 frames; the day's video is a film of the project's own output")
    a, b = map(int, st["avg_frame_rate"].split("/")); rate = a / b * film.get("speed", 1)
    x, y, w, h = film.get("crop", [0, 0, st["width"], st["height"]])
    if W / w > MAX_ENLARGE + 0.01: raise SystemExit(f"film.crop: {w} px wide, enlarged {W / w:.1f} times (at most {MAX_ENLARGE})")
    if abs(w / h - W / H) > 0.02: raise SystemExit(f"film.crop: {w}x{h} is not 16:9")
    vf = [f"crop={w}:{h}:{x}:{y}"] + (["mpdecimate=hi=512:lo=256:frac=0.02"] if film.get("drop_still") else []) + \
         [f"setpts=N/{rate}/TB", f"trim=start={film.get('start', 0)}" + (f":end={film['end']}" if film.get("end") else ""), "setpts=PTS-STARTPTS",
          f"fps={FPS}", f"scale={W}:{H}:flags=lanczos", "setsar=1"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", ",".join(vf), "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", out], check=True)
    c = compare_refs.cuts(out)
    if c: raise SystemExit(f"film: the shot jumps at {c} s; pick start and end inside one unbroken stretch")
    return compare_refs.duration(out)


def build(fx, out_dir):
    film = fx["film"]; tmp = tempfile.mkdtemp(); os.makedirs(out_dir, exist_ok=True)
    shot = os.path.join(tmp, "shot.mp4"); dur = base(film, fx["_film"], shot)
    lo, hi = common.LENGTH
    if not lo <= dur <= hi: raise SystemExit(f"film: {dur:.1f} s; the video is {lo:.0f} to {hi:.0f} s")
    layers = []
    for name, im, t0, t1 in (("label", label_layer(film["label"]), 0, dur), ("hook", hook_layer(fx["hook"]), 0, HOOK_S), ("end", end_layer(fx["cta"]), dur - END_S, dur)):
        p = os.path.join(tmp, name + ".png"); im.save(p); layers.append((p, t0, t1))
    args, fc, cur = [], [], "0:v"
    for i, (p, t0, t1) in enumerate(layers, 1):
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", p]
        fades = (f",fade=in:st={t0:.2f}:d={FADE}:alpha=1" if t0 > 0 else "") + (f",fade=out:st={t1 - FADE:.2f}:d={FADE}:alpha=1" if t1 < dur else "")
        fc += [f"[{i}:v]format=rgba{fades}[l{i}]", f"[{cur}][l{i}]overlay=enable='between(t,{t0:.2f},{t1:.2f})'[v{i}]"]; cur = f"v{i}"
    slug = "".join(c if c.isalnum() else "_" for c in fx["project"].lower()); mp4 = os.path.join(out_dir, f"x_{fx['date']}_{slug}.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", shot, *args, "-filter_complex", ";".join(fc), "-map", f"[{cur}]", "-t", f"{dur:.3f}", "-an", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "20", "-maxrate", f"{int(70000 / dur)}k", "-bufsize", f"{int(140000 / dur)}k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4], check=True)
    fr = compare_refs.frames(mp4, 12, W // 3, H // 3); sh = Image.new("RGB", (W, (H // 3 + 28) * 4), "white"); d = ImageDraw.Draw(sh)
    for i, im in enumerate(fr):
        x, y = (i % 3) * (W // 3), (i // 3) * (H // 3 + 28)
        sh.paste(im, (x, y + 28)); d.text((x + 6, y + 3), f"{(i + 0.5) * dur / 12:.1f} s", font=font(19), fill="black")
    sh.save(os.path.join(out_dir, "sheet.png"))
    sha = hashlib.sha256(open(mp4, "rb").read()).hexdigest()
    info = {"video": os.path.abspath(mp4), "sha256": sha, "sha8": sha[:8], "bytes": os.path.getsize(mp4), "seconds": round(dur, 1), "facts": os.path.join(fx["_dir"], "facts.json")}
    json.dump(info, open(os.path.join(out_dir, "video.json"), "w"), indent=1)
    return info


def main():
    a = sys.argv[1:]
    if not a or a[0].startswith("-"): print(__doc__); return 2
    fx = common.load_facts(a[0])
    prof = common.load_profile(os.getcwd(), a[a.index("--profile") + 1] if "--profile" in a else None)
    bad = common.text_findings(fx, prof)
    if bad: print("REFUSED, the facts break these rules:"); [print(" -", b) for b in bad]; return 1
    print(json.dumps(build(fx, a[a.index("--out") + 1] if "--out" in a else fx["_dir"]), indent=1)); return 0


if __name__ == "__main__":
    sys.exit(main())
