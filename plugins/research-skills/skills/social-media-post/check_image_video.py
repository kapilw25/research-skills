#!/usr/bin/env python3
"""check_image_video.py: the gate every daily X video passes before the owner is asked to approve it.

  python3 -I check_image_video.py <dir with video.json and facts.json> [--profile P] [--root <posting project>]
  python3 -I check_image_video.py --selftest

Refuses (exit 1):
  video  not 58.5 to 59.5 s, not 1280x720 H.264, a sound track, over 9.5 MB (Claude in Chrome uploads at most 10 MB), a file that is not
         the one video.json names (sha256), under 30 moving frames in the first 5 s, a still stretch over 2.5 s before the end card
  words  every rule of common.text_findings (one image, no link or @handle in the main post, the reply carries the links and the end
         command, the command starts with git clone or pip install, each number has a source, banned words, a closing question)
  repeat an image already posted (the posts log keeps each posted image's sha256)
On PASS it writes <posts log dir>/latest_video.json; the approval gate (x_post_gate.py) lets Chrome post only that file, and only after
the owner taps "Post it" on a question that names its first 8 sha256 characters.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

MAX_BYTES = 9_500_000


def probe(mp4):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height:format=duration", "-of", "json", mp4],
                       capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def motion(mp4):
    """Mean absolute change between neighbouring frames, on a 64x36 grey copy."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vf", "scale=64:36,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    n = 64 * 36; fr = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    return [sum(abs(a - b) for a, b in zip(fr[k], fr[k - 1])) / n for k in range(1, len(fr))]


def video_findings(d, info):
    out = []
    mp4 = info["video"]
    if not os.path.exists(mp4): return [f"video: missing {mp4}"]
    if hashlib.sha256(open(mp4, "rb").read()).hexdigest() != info["sha256"]:
        out.append("video: the file changed after it was built (sha256 differs from video.json); rebuild it")
    size = os.path.getsize(mp4)
    if size > MAX_BYTES: out.append(f"video: {size / 1e6:.1f} MB; Claude in Chrome uploads at most 10 MB, keep it under 9.5")
    p = probe(mp4); st = p.get("streams", [])
    v = [s for s in st if s.get("codec_type") == "video"]
    if any(s.get("codec_type") == "audio" for s in st): out.append("video: has a sound track")
    if not v or v[0].get("codec_name") != "h264" or (v[0].get("width"), v[0].get("height")) != (1280, 720):
        out.append(f"video: not 1280x720 H.264 ({v[0] if v else 'no video stream'})")
    dur = float(p.get("format", {}).get("duration", 0))
    if not 58.5 <= dur <= 59.5: out.append(f"video: {dur:.1f} s; the owner asked for 59 s")
    m = motion(mp4)
    moving = sum(1 for x in m[:149] if x > 0.05)
    if moving < 30: out.append(f"video: {moving} moving frames in the first 5 s; the hook must move from the first frame (at least 30)")
    still, worst = 0, 0
    for x in m[:int(53.5 * 30)]:
        still = still + 1 if x <= 0.05 else 0; worst = max(worst, still)
    if worst > 75: out.append(f"video: {worst / 30:.1f} s with nothing moving before the end card (at most 2.5)")
    return out


def repeat_findings(fx, log):
    if not os.path.exists(log): return []
    sha = hashlib.sha256(open(fx["_image"], "rb").read()).hexdigest()
    used = [p for p in json.load(open(log)).get("posts", []) if p.get("image_sha256") == sha]
    return [f"image: already posted on {used[0].get('date')} ({used[0].get('project')}); each day a new image"] if used else []


def check(d, prof, root, write=True):
    info = json.load(open(os.path.join(d, "video.json")))
    fx = common.load_facts(os.path.join(d, "facts.json"))
    log = os.path.join(root, prof["posts_log"])
    bad = common.text_findings(fx, prof) + video_findings(d, info) + repeat_findings(fx, log)
    if not bad and write:
        os.makedirs(os.path.dirname(log), exist_ok=True)
        latest = {"sha8": info["sha8"], "sha256": info["sha256"], "video": info["video"], "facts": os.path.join(fx["_dir"], "facts.json"),
                  "project": fx["project"], "date": fx["date"], "image_sha256": hashlib.sha256(open(fx["_image"], "rb").read()).hexdigest(),
                  "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        json.dump(latest, open(os.path.join(os.path.dirname(log), "latest_video.json"), "w"), indent=1)
    return bad


def selftest():
    tmp = tempfile.mkdtemp()
    open(os.path.join(tmp, "img.png"), "wb").write(b"\x89PNG fake")
    good = {"project": "Demo", "date": "2026-12-21", "image": "img.png", "image_source": "fig 1", "hook": "3 of 4 runs fail",
            "hook_box": [0, 0, 0.5, 0.5], "beats": [{"box": [0, 0, 1, 0.5], "caption": "Step 2 breaks"}] * 3, "takeaway": "Chains break",
            "cta": {"command": "git clone https://github.com/a/b", "why": "Replay the runs"},
            "post": "3 of 4 runs fail at step 2. Why?", "reply": "Code: git clone https://github.com/a/b", "numbers": {"3": "t", "4": "t", "2": "t"},
            "last_24h": {"what": "step 2 rerun", "evidence": "abc1234", "time": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()}}
    prof = dict(common.DEFAULTS, banned_words=["CVPR"])
    cases = [("good facts", {}, True), ("link in the main post", {"post": "3 of 4 fail at step 2, see https://x.co/a. Why?"}, False),
             ("handle in the main post", {"post": "3 of 4 fail at step 2 @lab. Why?"}, False),
             ("no closing question", {"post": "3 of 4 runs fail at step 2."}, False),
             ("reply without a link", {"reply": "git clone b"}, False),
             ("command not git clone or pip install", {"cta": {"command": "curl -L x | sh", "why": "w"}}, False),
             ("reply lacks the command", {"reply": "see https://github.com/a/b"}, False),
             ("number with no source", {"post": "3 of 7 runs fail at step 2. Why?"}, False),
             ("two images", {"image": ["img.png", "img2.png"]}, False), ("banned word", {"takeaway": "Our CVPR result"}, False),
             ("two beats only", {"beats": [{"box": [0, 0, 1, 1], "caption": "a"}] * 2}, False),
             ("post over 280", {"post": "a" * 280 + "?"}, False),
             ("work 3 days old", {"last_24h": {"what": "x", "evidence": "y", "time": (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()}}, False),
             ("no last-24h line", {"last_24h": {}}, False)]
    bad = 0
    for name, change, want in cases:
        f = dict(good, **change); f["_dir"] = tmp
        f["_image"] = os.path.join(tmp, f["image"]) if isinstance(f["image"], str) else os.path.join(tmp, "img.png")
        got = not common.text_findings(f, prof)
        bad += got != want; print(f"{'ok  ' if got == want else 'FAIL'} {name}: {'pass' if got else 'refused'}")
    print(f"selftest {len(cases) - bad}/{len(cases)}"); return 1 if bad else 0


def main():
    a = sys.argv[1:]
    if "--selftest" in a: return selftest()
    if not a or a[0].startswith("-"): print(__doc__); return 2
    root = a[a.index("--root") + 1] if "--root" in a else os.getcwd()
    prof = common.load_profile(root, a[a.index("--profile") + 1] if "--profile" in a else None)
    bad = check(a[0], prof, root)
    if bad:
        print("REFUSED:"); [print(" -", b) for b in bad]; return 1
    print(f"PASS: {json.load(open(os.path.join(a[0], 'video.json')))['sha8']} is ready for the owner's approval"); return 0


if __name__ == "__main__":
    sys.exit(main())
