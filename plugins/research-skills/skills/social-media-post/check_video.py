#!/usr/bin/env python3
"""check_video.py: the gate every daily X video passes before the owner is asked to approve it.

  python3 -I check_video.py <dir with video.json and facts.json> [--profile P] [--root <posting project>]
  python3 -I check_video.py --selftest

Refuses (exit 1):
  shot   compare_refs.py: any cut, or things moving by themselves for less of the film than in the lowest of the 4 single-shot videos among
         the 6 most-liked research-result videos on X (owner Wed Dec 23 2026: "just animation of just single shot"), nothing moving by
         itself in the first second, a still stretch over 2.5 s
  video  not 15 to 59.5 s, not 1280x720 H.264, a sound track, over 9.5 MB (Claude in Chrome uploads at most 10 MB), a file that is not
         the one video.json names (sha256)
  words  every rule of common.text_findings (one film, no link or @handle in the main post, the reply carries the links and the end
         command, the command starts with git clone or pip install, each number has a source, banned words, a closing question)
  repeat a stretch of film already posted (the posts log keeps each posted film's sha256, start and end)
Prints our video beside the 6 references; it also writes compare.png into the profile's refs_dir, else beside the video (never in a post).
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
import compare_refs  # noqa: E402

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
    lo, hi = common.LENGTH
    if not lo <= dur <= hi: out.append(f"video: {dur:.1f} s; {lo:.0f} to {hi} s")
    m = motion(mp4)
    still, worst = 0, 0
    for x in m:
        still = still + 1 if x <= 0.05 else 0; worst = max(worst, still)
    if worst > 75: out.append(f"video: {worst / 30:.1f} s with nothing moving (at most 2.5)")
    return out


def shot_findings(mp4, refs_dir):
    """The video beside the 6 references: table, picture, and what the single-shot rule refuses."""
    r = compare_refs.refs(); m = compare_refs.measure(mp4); compare_refs.table("Ours", m, r)
    src = compare_refs.ref_dir(refs_dir)
    if src:
        out = refs_dir or os.path.dirname(os.path.abspath(mp4)); os.makedirs(out, exist_ok=True); p = os.path.join(out, "compare.png")
        compare_refs.picture([("OURS", mp4, m)] + [(v["name"], os.path.join(src, v["file"]), v) for v in r["videos"]], p); print("picture:", p)
    late = m["starts_s"] is None or m["starts_s"] > 1
    return m, compare_refs.findings(m, r) + ([f"single shot: nothing moves by itself in the first second (first at {m['starts_s']} s)"] if late else [])


def film_id(fx): return {"sha256": hashlib.sha256(open(fx["_film"], "rb").read()).hexdigest(), "start": fx["film"].get("start", 0), "end": fx["film"].get("end")}


def repeat_findings(fx, log):
    if not os.path.exists(log): return []
    me = film_id(fx); inf = float("inf")
    for p in json.load(open(log)).get("posts", []):
        q = p.get("film") or {}
        if q.get("sha256") == me["sha256"] and me["start"] < (q.get("end") or inf) and q.get("start", 0) < (me["end"] or inf):
            return [f"film: this stretch was already posted on {p.get('date')} ({p.get('project')}); each day a new shot"]
    return []


def check(d, prof, root, write=True):
    info = json.load(open(os.path.join(d, "video.json")))
    fx = common.load_facts(os.path.join(d, "facts.json"))
    log = os.path.join(root, prof["posts_log"])
    bad = common.text_findings(fx, prof) + video_findings(d, info)
    if os.path.isfile(fx["_film"]): bad += repeat_findings(fx, log)
    if os.path.exists(info["video"]):
        m, shot = shot_findings(info["video"], os.path.join(root, prof["refs_dir"]) if prof["refs_dir"] else None); bad += shot
    if not bad and write:
        os.makedirs(os.path.dirname(log), exist_ok=True)
        latest = {"sha8": info["sha8"], "sha256": info["sha256"], "video": info["video"], "facts": os.path.join(fx["_dir"], "facts.json"),
                  "project": fx["project"], "date": fx["date"], "film": film_id(fx), "shot": m,
                  "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        json.dump(latest, open(os.path.join(os.path.dirname(log), "latest_video.json"), "w"), indent=1)
    return bad


def selftest():
    tmp = tempfile.mkdtemp()
    open(os.path.join(tmp, "film.mp4"), "wb").write(b"fake film")
    film = {"src": "film.mp4", "source": "run 7", "label": "one run, 3x speed, pauses removed", "speed": 3, "drop_still": True}
    open(os.path.join(tmp, "results.json"), "w").write("{}")
    nov = {"step": "diagnostic evaluation", "contribution": "Shows which step breaks a run", "closest": "earlier tests give one score per run",
           "shown": "the run stops at step 2", "on_screen": "3 of 4 runs fail", "source": "results.json"}
    good = {"novelty": nov, "project": "Demo", "date": "2026-12-24", "film": film, "hook": "3 of 4 runs fail",
            "cta": {"command": "git clone https://github.com/a/b", "why": "Replay the runs"},
            "post": "3 of 4 runs fail at step 2. Why?", "reply": "Code: git clone https://github.com/a/b", "numbers": {"3": "t", "4": "t", "2": "t"},
            "update": {"what": "step 2 rerun", "evidence": "abc1234", "time": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()}}
    prof = dict(common.DEFAULTS, banned_words=["CVPR"])
    cases = [("good facts", {}, True), ("link in the main post", {"post": "3 of 4 fail at step 2, see https://x.co/a. Why?"}, False),
             ("handle in the main post", {"post": "3 of 4 fail at step 2 @lab. Why?"}, False),
             ("no closing question", {"post": "3 of 4 runs fail at step 2."}, False),
             ("reply without a link", {"reply": "git clone b"}, False),
             ("command not git clone or pip install", {"cta": {"command": "curl -L x | sh", "why": "w"}}, False),
             ("reply lacks the command", {"reply": "see https://github.com/a/b"}, False),
             ("number with no source", {"post": "3 of 7 runs fail at step 2. Why?"}, False),
             ("two films", {"film": [film, film]}, False), ("banned word", {"hook": "Our CVPR result"}, False),
             ("a still picture with boxes to zoom to", {"film": {"image": "fig1.png", "beats": [{"box": [0, 0, 1, 1]}]}}, False),
             ("speed not told", {"film": dict(film, label="one run, pauses removed")}, False),
             ("removed pauses not told", {"film": dict(film, label="one run, 3x speed")}, False),
             ("post over 280", {"post": "a" * 280 + "?"}, False),
             ("no novelty entry", {"novelty": {}}, False),
             ("step outside the research direction", {"novelty": dict(nov, step="marketing")}, False),
             ("contribution over 25 words", {"novelty": dict(nov, contribution="word " * 26)}, False),
             ("what is new is not on screen", {"novelty": dict(nov, on_screen="a new check")}, False),
             ("novelty source missing", {"novelty": dict(nov, source="nowhere.json")}, False),
             ("novelty source outside the repo", {"novelty": dict(nov, source="/etc/hostname")}, False),
             ("novelty source is the film", {"novelty": dict(nov, source="film.mp4")}, False),
             ("work 3 days old (no age limit since Dec 31 2026)", {"update": {"what": "x", "evidence": "y", "time": (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()}}, True),
             ("work dated in the future", {"update": {"what": "x", "evidence": "y", "time": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}}, False),
             ("the old name last_24h", {"update": {}, "last_24h": good["update"]}, True),
             ("no update line", {"update": {}}, False)]
    bad = 0
    for name, change, want in cases:
        f = dict(good, **change); f["_dir"] = tmp
        f["_film"] = os.path.join(tmp, "film.mp4")
        got = not common.text_findings(f, prof)
        bad += got != want; print(f"{'ok  ' if got == want else 'FAIL'} {name}: {'pass' if got else 'refused'}")
    log = os.path.join(tmp, "log.json"); f = dict(good, _film=os.path.join(tmp, "film.mp4"), film=dict(film, start=5, end=30)); sha = film_id(f)["sha256"]
    rep = [("the same stretch again", 5, 30, False), ("a stretch that overlaps", 25, 60, False), ("another stretch of the same film", 30, 60, True)]
    for name, t0, t1, want in rep:
        json.dump({"posts": [{"date": "2026-12-23", "project": "Demo", "film": {"sha256": sha, "start": t0, "end": t1}}]}, open(log, "w"))
        got = not repeat_findings(f, log); bad += got != want; print(f"{'ok  ' if got == want else 'FAIL'} {name}: {'pass' if got else 'refused'}")
    n = len(cases) + len(rep); print(f"selftest {n - bad}/{n}"); return 1 if bad else 0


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
