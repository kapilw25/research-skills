#!/usr/bin/env python3
"""gpu_picture.py: the owner's picture of a GPU run: every open task with its gain, status, timeline and finish time, the average GPU use of
the last 15 minutes, the money, and when the box stops. One read-only ssh call; prints one summary line for the phone. Needs Pillow.

  python3 gpu_picture.py --out logs/gpu_tasks.png [--profile FILE]          tasks_file and queue come from the profile (SKILL.md step 3)
The finish times replay the queue's own rules (gpu_queue.sh: in order, at most max_jobs, memory that running jobs may still claim), with
hours per job from the tasks file, corrected by live progress ("12/1347") for jobs that print it.
"""
import argparse, datetime as dt, fnmatch, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpu_watch import find_profile, load_profile  # noqa: E402

READ = r"""
date +%s; echo ==pos; cat {q}/queue_pos; echo ==jobs; cut -d'|' -f1 {q}/jobs.txt; echo ==log; grep -aE '^[0-9]{{2}}:[0-9]{{2}} (started|holding queue:) ' {q}/queue.log; echo ==done; grep ^EXIT {q}/jobs_done.txt
echo ==live; tmux ls -F '#{{session_name}}'; echo ==steps
cd {logs} && for f in {names}; do [ -f "$f.log" ] && echo "$f $(tail -c 6000 "$f.log" | tr '\r' '\n' | grep -aoE '{progress}' | tail -1)"; done
echo ==gpu; nvidia-smi --query-gpu=utilization.gpu,power.draw,memory.used,memory.total,power.limit --format=csv,noheader,nounits; echo ==util; tail -240 {util}
"""


def sections(text):
    out, k = {"now": []}, "now"
    for ln in text.split("\n"):
        if re.fullmatch(r"==(pos|jobs|log|done|live|steps|gpu|util)", ln):   # a job's own "=====" line is not a separator
            k = ln[2:].strip()
            out[k] = []
        elif ln.strip():
            out[k].append(ln.strip())
    return out


def clocks(times, now):
    """UTC moments of a file's "HH:MM" lines. They carry no date but stand in time order, so each is the latest one not after the line below it."""
    out, limit = [], now.astimezone(dt.timezone.utc)
    for hhmm in reversed(times):
        h, m = map(int, hhmm.split(":"))
        t = limit.replace(hour=h, minute=m, second=0)
        limit = t if t <= limit + dt.timedelta(minutes=2) else t - dt.timedelta(days=1)
        out.append(limit)
    return out[::-1]


def simulate(s, C):
    """(now, start, finish, state, steps done) per job."""
    now = dt.datetime.fromtimestamp(int(s["now"][0]), dt.timezone.utc)
    light = lambda j: any(fnmatch.fnmatch(j, g) for g in C["light_jobs"])  # noqa: E731
    barrier = C["barriers"]
    begun, ended, steps = {}, {}, {}
    log = [m for m in (re.match(r"(\d\d:\d\d) (?:started|holding queue:) (\S+)", ln) for ln in s["log"]) if m]
    for m, at in zip(log, clocks([m[1] for m in log], now)):
        begun[m[2]] = at
    done = [ln.split()[:4] for ln in s["done"]]
    for (_, code, name, _), at in zip(done, clocks([x[3] for x in done], now)):
        ended[name] = (at, "done" if code == "0" else "failed")
    for ln in s["steps"]:
        m = re.match(r"(\S+) (\d+)/(\d+)", ln)
        if m:
            steps[m[1]] = int(m[2]) / int(m[3])
    live, pos, names = set(s["live"]), int(s["pos"][0]), list(dict.fromkeys(s["jobs"]))
    start, fin, state = {}, {}, {}
    for j, (at, st) in ended.items():
        if j not in live and not (st == "failed" and j in s["jobs"][pos:]):
            start[j], fin[j], state[j] = begun.get(j, at), at, st
    work = lambda j: next((h for g, h in C["hours"].items() if fnmatch.fnmatch(j, g)), 0.0)  # noqa: E731
    left, todo = {}, []
    for j in names:
        if j in fin:
            continue
        if j in live or (j.startswith("wait_") and j not in barrier and j in begun and s["jobs"].index(j) == pos):
            spent = steps[j] * work(j) if j in steps else (now - begun.get(j, now)).total_seconds() / 3600
            left[j], start[j], state[j] = max(0.08, work(j) - spent), begun.get(j, now), "running"
        else:
            todo.append(j)

    def gb(j, first):
        g = next((v for k, v in C["gb"].items() if fnmatch.fnmatch(j, k)), C["gb_default"])
        return g[0 if first else 1] if isinstance(g, list) else g

    def speed(j):
        lights = sum(map(light, left))
        heavy = len(left) - lights
        table = C["speed"]["light" if light(j) else "heavy"]      # rows: heavy jobs running, columns: light jobs running
        return table[min(heavy, len(table) - 1)][min(lights, len(table[0]) - 1)]

    t = now
    while left or todo:
        while todo:
            j = todo[0]
            before = [x for x in names[:names.index(j)] if not x.startswith("wait_")]
            need = (barrier[j] or before) if j in barrier else []
            if any(x in left for x in need) or any(k.startswith("wait_") for k in left):
                break
            if j in barrier:
                start[j], fin[j], state[j] = t, t, "queued"
            elif not left or (len(left) < C["max_jobs"] and sum(gb(k, False) for k in left) + gb(j, True) <= C["card_gb"]):
                left[j], start[j], state[j] = work(j) or 0.05, t, "queued"
            else:
                break
            todo.pop(0)
        if not left:
            continue
        v = {j: speed(j) for j in left}
        step = min(left[j] / v[j] for j in left)
        t += dt.timedelta(hours=step)
        for j in list(left):
            left[j] -= step * v[j]
            if left[j] < 1e-6:
                fin[j] = t
                del left[j]
    return now, start, fin, state, steps


DEFAULTS = {"light_jobs": ["train_*"], "barriers": {}, "gb": {}, "gb_default": 24, "max_jobs": 3, "card_gb": 95, "copy_hours": 0.4, "people": [], "smoke": [],
            "timezone": "America/Los_Angeles", "progress": r"[0-9]+/[0-9]+ \[[0-9:]+<", "after": "stops", "gain_title": "Gain",
            "speed": {"light": [[1.0, 1.0, 0.72, 0.5], [0.4, 0.4, 0.4, 0.3], [0.3, 0.3, 0.3, 0.3]], "heavy": [[1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 1.0], [0.8, 0.8, 0.8, 0.8], [0.6, 0.6, 0.6, 0.6]]}}


def selftest():
    C = {**DEFAULTS, "hours": {"train_*": 2.0, "eval_*": 1.0, "wait_all": 0}, "barriers": {"wait_all": []}, "max_jobs": 2}
    now = 1_800_000_000
    hm = dt.datetime.fromtimestamp(now - 3600, dt.timezone.utc).strftime("%H:%M")
    s = {"now": [str(now)], "pos": ["2"], "jobs": ["train_a", "eval_a", "eval_b", "wait_all", "eval_c"], "log": [f"{hm} started train_a (x)", f"{hm} started eval_a (x)"],
         "done": [f"EXIT 0 eval_a {hm}"], "live": ["queue", "train_a"], "steps": ["train_a 50/100 [10:00<"]}
    _, start, fin, state, _ = simulate(s, C)
    r = [state["eval_a"] == "done", state["train_a"] == "running", state["eval_b"] == "queued", fin["eval_b"] <= fin["wait_all"], start["eval_c"] >= fin["train_a"],
         fin["wait_all"] >= fin["train_a"], len(fin) == 5]
    noon = dt.datetime(2026, 12, 28, 12, 30, tzinfo=dt.timezone.utc)      # a run longer than a day: 11:58 of the first day is not today's 11:58
    r.append([t.strftime("%d %H:%M") for t in clocks(["11:58", "12:36", "22:18", "00:56", "08:24", "12:31"], noon)] == ["27 11:58", "27 12:36", "27 22:18", "28 00:56", "28 08:24", "28 12:31"])
    r.append([t.strftime("%d %H:%M") for t in clocks(["23:58", "00:01", "00:00"], noon.replace(hour=0, minute=1))] == ["27 23:58", "28 00:01", "28 00:00"])
    print(f"selftest {sum(r)} of {len(r)} PASS")
    return 0 if all(r) else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    from PIL import Image, ImageDraw, ImageFont
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--profile")
    a = ap.parse_args()
    path = a.profile or find_profile(os.getcwd())
    prof = load_profile(path)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(path))))
    C = json.load(open(os.path.join(root, prof["tasks_file"])))
    bad = set(C) - set(DEFAULTS) - {"tasks", "hours", "rented", "dollars_per_hour", "extra_dollars", "note"}
    if bad:
        raise SystemExit(f"FATAL: unknown keys in {prof['tasks_file']}: {sorted(bad)}")
    C = {**DEFAULTS, **C}
    tz = ZoneInfo(C["timezone"])
    names = " ".join(sorted({j for t in C["tasks"] for j in t["jobs"]}))
    cmd = READ.format(q=prof["queue"]["dir"], logs=prof["log_dir"], names=names, progress=C["progress"], util=prof.get("util_log", "/workspace/gpu_util.log"))
    r = subprocess.run(["ssh", "-p", str(prof["port"]), "-o", "BatchMode=yes", "-o", "ConnectTimeout=30", "-o", "LogLevel=ERROR", f"{prof['user']}@{prof['host']}", cmd],
                       capture_output=True, text=True, timeout=90)
    s = sections(r.stdout)
    if not s.get("gpu"):
        raise SystemExit(f"FATAL: the box did not answer: {r.stderr[-200:]}")
    now, start, fin, state, steps = simulate(s, C)
    missing = {j for t in C["tasks"] for j in t["jobs"]} - set(fin)
    if missing:
        raise SystemExit(f"FATAL: tasks_file names jobs the queue does not have: {sorted(missing)}")
    stop = max(fin.values()) + dt.timedelta(hours=C["copy_hours"])
    cache = os.path.expanduser(f"~/.cache/gpu-watchdog/{prof['host']}_{prof['port']}.end")
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    open(cache, "w").write(stop.isoformat())
    rented = dt.datetime.fromisoformat(C["rented"])
    spent, total = [(x - rented).total_seconds() / 3600 * C["dollars_per_hour"] + C.get("extra_dollars", 0) for x in (now, stop)]
    util, power, mem, mem_all, limit = [float(x) for x in s["gpu"][0].split(",")]
    quarter = [int(x.split()[1]) for x in s["util"] if int(x.split()[0]) > now.timestamp() - 900]
    avg = sum(quarter) / len(quarter) if quarter else util
    money, enough = None, True
    if "money" in prof:
        m = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gpu_money.py"), "--profile", path], capture_output=True, text=True, timeout=90)
        money, enough = m.stdout.strip().split("\n")[-1], m.returncode == 0
    when = lambda t: t.astimezone(tz).strftime("%a %-I:%M %p")  # noqa: E731
    zone = now.astimezone(tz).strftime("%Z")

    F = lambda n, b=False: ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if b else ''}.ttf", n)  # noqa: E731
    ink, grey, green, blue, orange, red = "#1c1c1c", "#6b6b6b", "#2e8b57", "#2f6fd6", "#d67814", "#c62828"
    gain = any("gain" in t for t in C["tasks"])
    W, RH, XQ, XS, X0, X1 = 2150, 62, 440 if gain else 140, 1130, 1290, 1800
    rows = [dict(t, who=None) for t in C["tasks"]] + [dict(p, jobs=[]) for p in C["people"]]
    rows.sort(key=lambda t: (-t["gain"][1], -t["gain"][0]) if gain else (max((fin[j] for j in t["jobs"]), default=stop),))
    im = Image.new("RGB", (W, 270 + RH * len(rows) + 110), "white")
    d = ImageDraw.Draw(im)
    d.text((40, 24), f"The box {C['after']}: {when(stop)} {zone} (estimate)", font=F(44, True), fill=ink)
    d.text((40, 84), f"GPU, average of the last 15 minutes: {avg:.0f}%", font=F(30, True), fill=green if avg >= prof.get("min_util", 85) else orange if avg >= prof.get("alert_util", 25) else red)
    d.text((860, 88), f"now {util:.0f}%, {power:.0f} of {limit:.0f} W, {mem / 1024:.0f} of {mem_all / 1024:.0f} GB.  Updated {when(now)} {zone}.", font=F(24), fill=grey)
    d.text((40, 126), f"This box: ${spent:.0f} so far, about ${total:.0f} at the end.", font=F(24, True), fill=ink)
    if money:
        d.text((40, 160), "Account: " + money.split(" (automatic")[0], font=F(24, True), fill=green if enough else red)
    y = 220
    heads = [(40, "Task"), (XQ, "Question"), (XS, "Status"), (X0 + 90, "Timeline"), (X1 + 30, f"Ready ({zone})")] + ([(140, C["gain_title"])] if gain else [])
    for x, h in heads:
        d.text((x, y), h, font=F(24, True), fill=ink)
    begin = min([rented, *start.values()])
    span = (stop - begin).total_seconds()
    px = lambda t: X0 + (X1 - X0) * max(0, min(1, (t - begin).total_seconds() / span))  # noqa: E731
    y, done = y + 44, 0
    for t in rows:
        d.line((40, y - 8, W - 40, y - 8), fill="#e4e4e4")
        if gain:
            lo, hi = t["gain"]
            u = 130 / max(x["gain"][1] for x in rows)
            d.rectangle((140, y + 12, 140 + hi * u, y + 32), fill="#cfe6d6")
            if lo:
                d.rectangle((140, y + 12, 140 + lo * u, y + 32), fill=green)
            d.text((284, y + 8), f"+{lo} to +{hi}" if lo else f"0 to +{hi}", font=F(24, True), fill=green)
        d.text((XQ, y + 8), t["question"], font=F(24), fill=ink)
        if t["who"]:
            d.text((40, y + 6), t["id"], font=F(27, True), fill=orange)
            d.text((XS, y + 8), t["who"], font=F(24, True), fill=orange)
            d.text((X0 + 90, y + 8), "no GPU needed", font=F(24), fill=grey)
            d.text((X1 + 30, y + 8), t.get("by", ""), font=F(24), fill=orange)
            y += RH
            continue
        st = [state[j] for j in t["jobs"]]
        word, c = (("done", green) if all(x == "done" for x in st) else ("fixing", red) if "failed" in st else ("running", blue) if "running" in st
                   else ("part done", blue) if "done" in st else ("queued", grey))
        done += word == "done"
        d.text((40, y + 6), t["id"], font=F(27, True), fill=c)
        d.text((XS, y + 8), word, font=F(24, True), fill=c)
        d.rounded_rectangle((X0, y + 10, X1, y + 34), 8, fill="#efefef")
        for j in t["jobs"]:
            x0 = px(start[j])
            d.rectangle((x0, y + 10, max(x0 + 3, px(fin[j])), y + 34), fill={"done": green, "running": blue, "failed": red}.get(state[j], "#b9c4d6"))
        d.text((X1 + 30, y + 6), when(max(fin[j] for j in t["jobs"])), font=F(27, True), fill=c)
        y += RH
    d.line((px(now), 256, px(now), y - 10), fill=red, width=3)
    d.text((px(now) - 14, 234), "now", font=F(18, True), fill=red)
    d.text((40, y + 14), C.get("note", ""), font=F(22), fill=grey)
    d.text((40, y + 46), "Timeline: green finished, blue running, grey queued. Times are estimates.", font=F(22), fill=grey)
    im.save(a.out)
    pct = ", ".join(f"{k} {100 * v:.0f}%" for k, v in steps.items() if state.get(k) == "running")
    failed = [j for j, x in state.items() if x == "failed"]
    print(f"{done} of {len(C['tasks'])} tasks done; GPU {avg:.0f}% on average over 15 min; box {C['after']} {when(stop)} {zone}; ${spent:.0f} so far, ${total:.0f} at the end"
          + (f"; {pct}" if pct else "") + (f"; FAILED {' '.join(failed)}" if failed else "") + ("" if enough else f"; {money}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
