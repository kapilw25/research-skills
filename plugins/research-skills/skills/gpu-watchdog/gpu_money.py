#!/usr/bin/env python3
"""gpu_money.py: does the rental credit last until the jobs end? One line, exit 2 when it does not. Read-only: it never rents, stops or pays.

  python3 -I gpu_money.py [--profile FILE] [--until "<ISO time>"]       the end time comes from gpu_picture.py's last run when --until is absent
Profile: "money": {"provider": "vast", "instance": 68311447, "key_env": "VAST_API_KEY"}. The key is loaded by keyrun into this one call
and is never printed. Every running box of the account burns the same credit, so all of them are counted.
"""
import datetime as dt
import json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpu_watch import find_profile, load_profile  # noqa: E402

CALL = r"""
import json, os, sys, urllib.request
def g(p):
    r = urllib.request.Request("https://console.vast.ai/api/v0/" + p, headers={"Authorization": "Bearer " + os.environ[sys.argv[1]], "Accept": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))
u = g("users/current/")
print(json.dumps({"credit": u.get("credit"), "topup": bool(u.get("balance_threshold_enabled") and u.get("has_billing")), "topup_at": u.get("autobill_threshold"),
                  "boxes": [[d["id"], d.get("actual_status"), d.get("dph_total") or 0] for d in g("instances/")["instances"]]}))
"""


def verdict(d, mine, now, end):
    """(text, enough) from the credit, every running box's price per hour and the time the jobs end."""
    burn = sum(p for _, st, p in d["boxes"] if st == "running")
    others = [i for i, st, _ in d["boxes"] if st == "running" and i != mine]
    if not burn:
        return f"credit ${d['credit']:.2f}, no running box", True
    out = now + dt.timedelta(hours=d["credit"] / burn)
    also = f", {len(others)} other box{'es' if len(others) > 1 else ''} on the same credit" if others else ""
    text = f"credit ${d['credit']:.2f} at ${burn:.2f} an hour{also}: lasts until {out:%a %-I:%M %p}"
    if end is None:
        return text, True
    ok = out > end + dt.timedelta(hours=1)
    text += f"; jobs end {end:%a %-I:%M %p}: " + ("enough" if ok else "NOT ENOUGH, add credit")
    if not ok and d["topup"]:
        text += f" (automatic top-up is on at ${d['topup_at']:.0f}; check that its card works)"
    return text, ok


def selftest():
    now = dt.datetime(2026, 12, 27, 4, 0)
    d = {"credit": 28.6, "topup": True, "topup_at": 20, "boxes": [[1, "running", 1.08], [2, "running", 1.37], [3, "exited", 9.0]]}
    r = [verdict(d, 1, now, now + dt.timedelta(hours=18))[1] is False, verdict(d, 1, now, now + dt.timedelta(hours=8))[1] is True,
         verdict({**d, "boxes": [[1, "running", 1.08]]}, 1, now, now + dt.timedelta(hours=18))[1] is True, verdict({**d, "boxes": []}, 1, now, None)[1] is True]
    print(f"selftest {sum(r)} of {len(r)} PASS")
    return 0 if all(r) else 1


def main(a):
    if "--selftest" in a:
        return selftest()
    prof = load_profile(a[a.index("--profile") + 1] if "--profile" in a else find_profile(os.getcwd()))
    m = prof.get("money")
    if not m:
        print("money: not set in the profile")
        return 0
    if m["provider"] != "vast":
        sys.exit(f"gpu_money: provider {m['provider']} is not known (vast only)")
    r = subprocess.run(["keyrun", m["key_env"], "--", sys.executable, "-I", "-c", CALL, m["key_env"]], capture_output=True, text=True, timeout=80)
    if r.returncode:
        print(f"money: the account could not be read ({r.stderr.strip().splitlines()[-1][:120] if r.stderr.strip() else 'no message'})")
        return 1
    now = dt.datetime.now().astimezone()
    end = None
    cache = os.path.expanduser(f"~/.cache/gpu-watchdog/{prof['host']}_{prof['port']}.end")
    if "--until" in a:
        end = dt.datetime.fromisoformat(a[a.index("--until") + 1]).astimezone()
    elif os.path.exists(cache):
        end = dt.datetime.fromisoformat(open(cache).read().strip()).astimezone()
    text, ok = verdict(json.loads(r.stdout.strip().split("\n")[-1]), m.get("instance"), now, end)
    print(text)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
