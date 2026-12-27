#!/usr/bin/env python3
"""gpu_finish.py: when the last job has ended, copy every result here, check the copy twice, then stop (and delete) the box. Runs without Claude.

  tmux new -d -s gpu_finish "python3 -I gpu_finish.py --profile .claude/skill-profiles/gpu-watchdog.md 2>&1 | tee -a logs/gpu_finish.log"
  python3 -I gpu_finish.py --check       reads the box and the account, prints the plan, changes nothing
Profile: "after_run": {"action": "stop" or "delete", "provider": "vast", "instance": 68311447, "key_env": "VAST_API_KEY",
  "owner_words": "<the owner's own words for THIS box>", "owner_date": "2026-12-27", "copy_to": "box_back_up/2026-12-27",
  "copy": ["/root/proj/./outputs", "/root/proj/./logs", "/root/./jobs_done.txt"], "exclude": ["/outputs/tmp*"], "must_exist": ["logs/all.done"], "fail_grace_minutes": 90}
Refused: no owner words or date, no copy list, an instance that the account does not hold. Deleting also needs: no failed job left, 0 files that
differ by checksum, and every must_exist file in the copy; otherwise the box stays stopped with its disk. A file /root/autostop_hold pauses it.
"""
import os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpu_watch import find_profile, load_profile  # noqa: E402

SERVICE = r"^(queue|health|autostop|setup.*|prefetch|gpu_util_sampler|gpu_watchdog|ssh_tmux)$"
STATE = r"""q={q}; echo "LEFT $(( $(wc -l < $q/jobs.txt) - $(cat $q/queue_pos) ))"; echo "JOBS $(tmux ls -F '#{{session_name}}' 2>/dev/null | grep -vcE '{service}')"
echo "BAD $(awk '/^EXIT/ {{r[$3]=$2}} END {{for (j in r) if (r[j] != 0) n++; print n + 0}}' $q/jobs_done.txt)"; [ -e /root/autostop_hold ] && echo HOLD; echo END"""
CALL = r"""
import json, os, sys, urllib.request
key, what, iid = sys.argv[1:4]
def call(method, body=None):
    r = urllib.request.Request(f"https://console.vast.ai/api/v0/instances/{iid}/", method=method, data=json.dumps(body).encode() if body else None,
                               headers={"Authorization": "Bearer " + os.environ[key], "Content-Type": "application/json", "Accept": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))
if what == "stop": print("accepted" if call("PUT", {"state": "stopped"}).get("success") else "refused")
elif what == "delete": print("accepted" if call("DELETE").get("success") else "refused")
else:
    d = call("GET").get("instances") or {}
    print(d.get("actual_status") or "gone", d.get("intended_status") or "-")
"""


def say(x):
    print(time.strftime("%a %b %d %-I:%M %p %Z"), x, flush=True)


def why_not(r):
    """Reasons this after_run block may not act on a box."""
    out = [f"after_run needs {k}" for k in ("action", "provider", "instance", "key_env", "owner_words", "owner_date", "copy_to", "copy") if not r.get(k)]
    if r.get("action") not in ("stop", "delete"):
        out.append("action must be stop or delete")
    if r.get("provider") not in (None, "vast"):
        out.append("provider: vast only")
    if r.get("owner_date") and not re.fullmatch(r"\d{4}-\d\d-\d\d", r["owner_date"]):
        out.append("owner_date must be YYYY-MM-DD")
    return out


def may_delete(r, failed, differ, missing):
    return r["action"] == "delete" and failed == 0 and differ == 0 and not missing


def ended(text, r, idle):
    """(new idle count, failed jobs, finished?) from one look at the box, one look every 5 minutes; a failed job waits fail_grace_minutes."""
    m = {k: int(v) for k, v in re.findall(r"^(LEFT|JOBS|BAD) (-?\d+)$", text, re.M)}
    if "END" not in text or len(m) < 3 or "HOLD" in text or m["LEFT"] > 0 or m["JOBS"] > 0:
        return 0, m.get("BAD", 0), False
    need = max(2, int(r.get("fail_grace_minutes", 90)) // 5) if m["BAD"] else 2
    return idle + 1, m["BAD"], idle + 1 >= need


def selftest():
    ok = {"action": "delete", "provider": "vast", "instance": 1, "key_env": "K", "owner_words": "Delete it", "owner_date": "2026-12-27", "copy_to": "b", "copy": ["/root/./x"]}
    clean, busy, failed = "LEFT 0\nJOBS 0\nBAD 0\nEND", "LEFT 0\nJOBS 1\nBAD 0\nEND", "LEFT 0\nJOBS 0\nBAD 1\nEND"
    r = [not why_not(ok), bool(why_not({**ok, "owner_words": ""})), bool(why_not({**ok, "action": "destroy"})), bool(why_not({})),
         may_delete(ok, 0, 0, []), not may_delete(ok, 1, 0, []), not may_delete(ok, 0, 1, []), not may_delete(ok, 0, 0, ["x"]), not may_delete({**ok, "action": "stop"}, 0, 0, []),
         ended(clean, ok, 0) == (1, 0, False), ended(clean, ok, 1)[2], ended(busy, ok, 5) == (0, 0, False), not ended(failed, ok, 5)[2], ended(failed, ok, 17)[2],
         ended("", ok, 9) == (0, 0, False), ended(clean + "\nHOLD", ok, 9)[0] == 0]
    print(f"selftest {sum(r)} of {len(r)} PASS")
    return 0 if all(r) else 1


def main(a):
    if "--selftest" in a:
        return selftest()
    path = a[a.index("--profile") + 1] if "--profile" in a else find_profile(os.getcwd())
    prof = load_profile(path)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(path))))
    r = prof.get("after_run") or {}
    bad = why_not(r) + ([] if prof.get("queue") else ["the profile needs queue"])
    if bad:
        print("REFUSED: " + "; ".join(bad))
        return 2
    host, port = f"{prof['user']}@{prof['host']}", str(prof["port"])
    ssh = ["ssh", "-p", port, "-o", "BatchMode=yes", "-o", "ConnectTimeout=30", "-o", "LogLevel=ERROR", "-o", "ServerAliveInterval=30"]
    dest = os.path.join(root, r["copy_to"])

    def vast(what):
        p = subprocess.run(["keyrun", r["key_env"], "--", sys.executable, "-I", "-c", CALL, r["key_env"], what, str(r["instance"])], capture_output=True, text=True, timeout=90)
        return p.stdout.strip().split("\n")[-1] if p.returncode == 0 and p.stdout.strip() else "no answer"

    def look():
        try:
            return subprocess.run([*ssh, host, STATE.format(q=prof["queue"]["dir"], service=SERVICE)], capture_output=True, text=True, timeout=60).stdout
        except subprocess.TimeoutExpired:
            return ""

    def copy(*flags):
        """None when rsync failed, else the files it named (with --itemize-changes)."""
        cmd = ["rsync", "-aR", *flags, *[f"--exclude={x}" for x in r.get("exclude", [])], "-e", " ".join(ssh), *[f"{host}:{x}" for x in r["copy"]], dest + "/"]
        p = subprocess.run(cmd, capture_output=True, text=True)
        return [x for x in p.stdout.split("\n") if x.startswith(">f")] if p.returncode == 0 else None

    st = vast("status")
    if "--check" in a:
        print(f"box {r['instance']}: {st}; after the last job: copy {len(r['copy'])} paths to {r['copy_to']}, check twice, then {r['action']}")
        print(f"owner, {r['owner_date']}: {r['owner_words']}")
        print("the box says: " + " ".join(look().split()))
        return 0 if st.startswith("running") else 2
    say(f"watching box {r['instance']} ({st}); after the last job: copy, check twice, {r['action']}")
    idle, failed = 0, 0
    while True:
        idle, failed, over = ended(look(), r, idle)
        if over:
            break
        time.sleep(300)
    say(f"every job has ended ({failed} failed); copying")
    os.makedirs(dest, exist_ok=True)
    for t in range(20):
        if copy("--partial") is not None:
            break
        say(f"copy pass {t + 1} failed, trying again")
        time.sleep(60)
    else:
        say("FATAL: the copy never finished; the box was NOT stopped and still costs money")
        return 1
    copy("--partial")
    diff = copy("--checksum", "--dry-run", "--itemize-changes")
    live = [x for x in (diff or []) if not re.search(r"queue\.log|health\.log", x)]
    differ = -1 if diff is None else len(live)
    missing = [x for x in r.get("must_exist", []) if not os.path.exists(os.path.join(dest, x))]
    say(f"second check, by checksum: {'failed' if differ < 0 else str(differ) + ' files differ'}; missing: {missing or 'none'}")
    if differ != 0:
        say("the copies are not equal, so the box is NOT stopped; look at it")
        return 1
    for _ in range(10):
        vast("stop")
        time.sleep(60)
        st = vast("status")
        if st.split()[0] in ("exited", "stopped") or st.endswith("stopped"):
            break
    else:
        say(f"FATAL: the stop was not confirmed ({st}); stop box {r['instance']} in the console")
        return 1
    say("BOX STOPPED")
    if may_delete(r, failed, differ, missing):
        say(f"delete {vast('delete')}; the account now says: {vast('status')}")
    elif r["action"] == "delete":
        say(f"kept, only stopped: {failed} failed jobs, missing {missing or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
