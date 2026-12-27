#!/usr/bin/env python3
"""gpu_smoke.py: one short test per KIND of job on the box, before the queue starts, so a missing login or file shows up now and not at night.

  python3 -I gpu_smoke.py [--profile FILE] [--only NAME ...]      exit 0 = every kind passed; exit 2 = fix these before starting the queue
The tests are the "smoke" list of the profile's tasks_file: {"name": "judge", "cmd": "cd /root/proj && python -u judge.py --limit 4", "seconds": 60}.
A test passes when it ends with exit 0, or still runs after its seconds with no error in its output. It is then ended with its whole process
group. Give each command a small limit and a scratch output folder: a test must never write into the real results.
"""
import json, os, re, shlex, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpu_watch import find_profile, load_profile  # noqa: E402

BAD = re.compile(r"Traceback|Error:|FATAL|No such file|command not found|401 Client|403 Client|api_key not configured|CUDA out of memory")


def passed(code, out):
    """124 = ended by timeout: fine when nothing in the output looks like an error."""
    return code == 0 or (code == 124 and not BAD.search(out))


def selftest():
    cases = [(0, "done", True), (124, "step 3 of 90", True), (124, "wandb.errors.UsageError: api_key not configured", False), (1, "", False), (124, "Traceback (most recent call last)", False)]
    bad = [i for i, (c, o, w) in enumerate(cases) if passed(c, o) != w]
    print(f"selftest {len(cases) - len(bad)} of {len(cases)} PASS")
    return 1 if bad else 0


def main(a):
    if "--selftest" in a:
        return selftest()
    path = a[a.index("--profile") + 1] if "--profile" in a else find_profile(os.getcwd())
    prof = load_profile(path)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(path))))
    spec = json.load(open(os.path.join(root, prof["tasks_file"])))
    only = a[a.index("--only") + 1:] if "--only" in a else None
    failed = []
    for t in spec.get("smoke", []):
        if only and t["name"] not in only:
            continue
        sec = int(t.get("seconds", 60))
        cmd = f"timeout -k 5 {sec} bash -c {shlex.quote(t['cmd'])} 2>&1 | tail -c 4000; exit ${{PIPESTATUS[0]}}"
        r = subprocess.run(["ssh", "-p", str(prof["port"]), "-o", "BatchMode=yes", "-o", "LogLevel=ERROR", f"{prof['user']}@{prof['host']}", f"bash -c {shlex.quote(cmd)}"],
                           capture_output=True, text=True, timeout=sec + 60)
        ok = passed(r.returncode, r.stdout)
        print(f"{'PASS' if ok else 'FAIL'}  {t['name']}" + ("" if ok else "\n" + "\n".join("      " + x for x in r.stdout.strip().split("\n")[-6:])))
        if not ok:
            failed.append(t["name"])
    print("ALL KINDS PASS: start the queue" if not failed else f"DO NOT START YET: {', '.join(failed)}")
    return 2 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
