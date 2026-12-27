#!/usr/bin/env python3
"""gpu_wait.py: waits beside a GPU run without using Claude, and ends with ONE line when the owner must hear something.

  python3 -I gpu_wait.py [--profile FILE] [--state FILE]          run it in the background from the session; run it again after every wake
  ALERT|<why>    a job exited non-zero (once per failure), every sample of the last alert_minutes under alert_util, free disk under
                 disk_min_gb, the box unreachable for 4 checks, or the credit ends before the jobs do (money, SKILL.md step 6)
  REPORT|<line>  every report_minutes (default 60): the session sends the picture (gpu_picture.py) and one phone line
Profile keys: see gpu_watch.py. queue = {"dir": "/root"} for a box with jobs.txt, jobs_done.txt ("EXIT <code> <name> <time>"), queue_pos and
queue.log; without it, failures are read from the lane status files.
"""
import os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpu_watch import find_profile, load_profile  # noqa: E402

CHECK_S = 60
READ = r"""tail -240 {util_log} 2>/dev/null; echo ==FAIL; cat {done} 2>/dev/null | grep '^EXIT [1-9]'; for f in {status_glob}; do [ -f "$f" ] && grep -E 'EXIT=[1-9]' "$f"; done
echo ==DISK; df --output=avail -BG / | tail -1 | tr -dc 0-9; echo; echo ==NOW; date +%s; echo ==JOBS; tmux ls -F '#{{session_name}}' 2>/dev/null | tr '\n' ' '; echo; echo ==END"""


def ssh(prof, cmd, timeout=45):
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "LogLevel=ERROR", "-p", str(prof["port"]),
                            f"{prof['user']}@{prof['host']}", cmd], capture_output=True, text=True, timeout=timeout)
        return r.stdout
    except subprocess.TimeoutExpired:
        return ""


def judge(util, now, alert_util, alert_min):
    """(low, average of the last 15 minutes) from [(epoch, percent)]; low only when the whole window is covered and every sample is under."""
    win = [u for t, u in util if t > now - alert_min * 60]
    quarter = [u for t, u in util if t > now - 900]
    covered = len(win) >= 0.8 * alert_min * 2
    return covered and max(win) < alert_util, (sum(quarter) / len(quarter) if quarter else None)


def money_line(folder):
    """gpu_money.py's verdict line, or None when the profile sets no money key."""
    r = subprocess.run([sys.executable, "-I", os.path.join(folder, "gpu_money.py")], capture_output=True, text=True, timeout=90)
    return r.stdout.strip().split("\n")[-1] if r.stdout.strip() else None


def selftest():
    t = 10_000
    s = lambda vals, step=15: [(t - step * (len(vals) - 1 - i), v) for i, v in enumerate(vals)]  # noqa: E731
    cases = [("two idle minutes", s([90] * 20 + [3] * 9), True), ("one busy sample", s([3] * 5 + [80] + [3] * 3), False),
             ("busy", s([95] * 40), False), ("too few samples", s([0, 0]), False)]
    bad = [n for n, u, want in cases if judge(u, t, 25, 2)[0] != want]
    print(f"selftest {len(cases) - len(bad)} of {len(cases)} PASS" + (f"; FAILED {bad}" if bad else ""))
    return 1 if bad else 0


def main(a):
    if "--selftest" in a:
        return selftest()
    prof = load_profile(a[a.index("--profile") + 1] if "--profile" in a else find_profile(os.getcwd()))
    state = a[a.index("--state") + 1] if "--state" in a else os.path.expanduser(f"~/.cache/gpu-watchdog/{prof['host']}_{prof['port']}.seen")
    os.makedirs(os.path.dirname(state), exist_ok=True)
    seen = set(open(state).read().split("\n")) if os.path.exists(state) else set()
    qdir = prof.get("queue", {}).get("dir", "/nonexistent")
    cmd = READ.format(util_log=prof.get("util_log", "/workspace/gpu_util.log"), done=f"{qdir}/jobs_done.txt",
                      status_glob=prof.get("lane_status_glob", "/nonexistent"))
    au, am, every = float(prof.get("alert_util", 25)), int(prof.get("alert_minutes", 2)), int(prof.get("report_minutes", 60)) * 60
    start, miss, looked, here = time.time(), 0, False, os.path.dirname(os.path.abspath(__file__))
    while True:
        out = ssh(prof, cmd)
        if "==END" not in out:
            miss += 1
            if miss >= 4:
                print(f"ALERT|the box did not answer for {miss * CHECK_S // 60} minutes: is it still running?")
                return 0
            time.sleep(CHECK_S)
            continue
        miss = 0
        util = [(int(x), int(y)) for x, y in re.findall(r"^(\d+) (\d+)$", out.split("==FAIL")[0], re.M)]
        fails = [x for x in out.split("==FAIL")[1].split("==DISK")[0].strip().split("\n") if x]
        disk = int(out.split("==DISK")[1].split("==NOW")[0].strip() or 0)
        now = int(out.split("==NOW")[1].split("==JOBS")[0].strip())
        jobs = out.split("==JOBS")[1].split("==END")[0].strip()
        new = [x for x in fails if x not in seen]
        if new:
            open(state, "a").write("\n".join(new) + "\n")
            print("ALERT|failed job: " + "; ".join(new)[:300])
            return 0
        low, avg = judge(util, now, au, am)
        shown = "?" if avg is None else f"{avg:.0f}"
        if low:
            print(f"ALERT|GPU under {au:.0f}% for {am} minutes (15-minute average {shown}%); sessions: {jobs}")
            return 0
        if disk < prof.get("disk_min_gb", 15):
            print(f"ALERT|only {disk} GB of disk left")
            return 0
        if time.time() - start >= every:
            m = money_line(here) if "money" in prof else None
            print(f"REPORT|GPU {shown}% on average over the last 15 minutes; disk {disk} GB; sessions: {jobs}" + (f"; {m}" if m else ""))
            return 0
        if "money" in prof and not looked:      # one look at the credit per run of this script, one alert per day; the hourly line repeats it
            looked, day = True, time.strftime("money %Y-%m-%d")
            m = money_line(here)
            if m and "NOT ENOUGH" in m and day not in seen:
                open(state, "a").write(day + "\n")
                print(f"ALERT|{m}")
                return 0
        time.sleep(CHECK_S)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
