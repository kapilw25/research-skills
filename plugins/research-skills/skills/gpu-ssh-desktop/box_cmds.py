#!/usr/bin/env python3
"""box_cmds.py: print the ssh and scp calls of the gpu-ssh-desktop skill with the project's box values filled in.

  python3 -I box_cmds.py [test|clone|peek|wait|pull|copy|secret|all] [--profile P] [--root R]
  python3 -I box_cmds.py --selftest

Profile: .claude/skill-profiles/gpu-ssh-desktop.md (one ```json block), found above --root or the current folder. No profile: the
documentation address 203.0.113.7, port 22, user root. Unknown keys are refused. The script makes no network call and never prints a
secret value (the secret step prints only the variable's name).

Every printed ssh or scp call must be a lone command: outside single quotes there is no pipe, && , ; , redirect or $( ... ), and inside the
quotes no $( ... ) either (the sandbox treats the call as sandboxed again). The selftest checks this for every template.
"""
import json, os, re, shlex, sys, tempfile

KEYS = {"host", "port", "user", "key", "repo_dir", "repo_url", "tmux_session", "setup_cmd", "log_file", "result_dir", "local_result_dir",
        "secret_names", "thaw_cmd", "thaw_limit_min", "idle_watch_cmd", "wheel_note"}
DEFAULTS = {"host": "203.0.113.7", "port": 22, "user": "root", "key": "", "repo_dir": "/root/repo", "repo_url": "https://example.invalid/owner/repo.git",
            "tmux_session": "setup", "setup_cmd": "./setup.sh", "log_file": "logs/setup.log", "result_dir": "outputs/xyz",
            "local_result_dir": "/abs/local/path/outputs/", "secret_names": ["TOKEN_NAME"], "thaw_limit_min": 60}


def find_profile(start):
    d = os.path.abspath(start)
    while True:
        p = os.path.join(d, ".claude", "skill-profiles", "gpu-ssh-desktop.md")
        if os.path.isfile(p): return p
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)


def load_profile(path):
    m = re.search(r"```json\n(.*?)```", open(path, encoding="utf-8").read(), re.S)
    if not m: raise SystemExit(f"{path}: no ```json block")
    j = json.loads(m.group(1)); bad = set(j) - KEYS
    if bad: raise SystemExit(f"{path}: unknown keys {sorted(bad)}")
    return {**DEFAULTS, **j}


def lone(cmd):
    """True when the call is one ssh or scp alone: no local pipe, chain, redirect or substitution, and no $( ... ) anywhere."""
    if "$(" in cmd or "`" in cmd: return False
    outside = re.sub(r"'[^']*'", "''", cmd)
    return not re.search(r"[|&;<>]", outside) and bool(re.match(r"(ssh|scp)\s", outside))


def templates(P):
    h, port, u = P["host"], P["port"], P["user"]; rd = P["repo_dir"]; repo = os.path.basename(rd.rstrip("/")) or "repo"
    ssh = f"ssh -o BatchMode=yes -p {port}" + (f" -i {P['key']}" if P["key"] else "")
    scp = f"scp -o BatchMode=yes -P {port}" + (f" -i {P['key']}" if P["key"] else "")
    tgt = f"{u}@{h}"; s = P["tmux_session"]; log = f"{rd}/{P['log_file']}"
    sec = P["secret_names"][0]
    return {
        "test": f"{ssh} -o ConnectTimeout=20 -o StrictHostKeyChecking=accept-new {tgt} 'nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; nproc; df -h / | tail -1'",
        "clone": f"{ssh} {tgt} 'cd {os.path.dirname(rd.rstrip('/')) or '/root'} && (test -d {repo} || git clone -q {P['repo_url']}) && cd {rd} && mkdir -p logs && tmux new-session -d -s {s} \"{P['setup_cmd']} 2>&1 | tee {P['log_file']}\"'",
        "peek": f"{ssh} {tgt} 'tail -5 {log}'",
        "wait": f"{ssh} -o ServerAliveInterval=30 {tgt} 'while tmux has-session -t {s} 2>/dev/null; do sleep 20; done; echo DONE; tail -30 {log}'",
        "pull": f"{ssh} {tgt} 'cd {rd} && git pull -q && git log --oneline -1'",
        "copy": f"{scp} -r {tgt}:{rd}/{P['result_dir']} {P['local_result_dir']}",
        "secret2": f"{scp} /abs/tmpdir/s.env {tgt}:{rd}/.env",
        "secret4": f"{ssh} {tgt} 'chmod 600 {rd}/.env; grep -c \"^{sec}=\" {rd}/.env'",
    }


SECRET_LOCAL = ("1  (local, sandboxed is fine; prints only the line count): cd /abs/repo && umask 077 && grep '^{sec}=' .env > $TMPDIR/s.env && wc -l < $TMPDIR/s.env",
                "3  (local): rm -f /abs/tmpdir/s.env")


def show(P, what):
    t = templates(P)
    if what == "secret":
        print("Only with the owner's explicit OK; never cat the file; tell the owner to rotate the token after the run.")
        print(SECRET_LOCAL[0].format(sec=P["secret_names"][0]))
        print("2  " + t["secret2"]); print(SECRET_LOCAL[1]); print("4  " + t["secret4"]); return
    for k in (["test", "clone", "peek", "wait", "pull", "copy"] if what == "all" else [what]):
        print(f"{k:6} {t[k]}")
    if what in ("all", "wait"): print("(wait: send it with run_in_background: true; one Bash call each)")


def selftest():
    ok = fail = 0

    def check(name, cond):
        nonlocal ok, fail
        ok += cond; fail += (not cond); print(("PASS " if cond else "FAIL ") + name)
    P = dict(DEFAULTS)
    t = templates(P)
    check("default host is the documentation address", P["host"] == "203.0.113.7" and "203.0.113.7" in t["test"])
    for k, c in t.items(): check(f"template {k} is a lone call", lone(c))
    check("a local pipe is refused", not lone("ssh -p 22 root@h 'nvidia-smi' | tail -3"))
    check("a cd chain is refused", not lone("cd repo && scp -P 22 f root@h:/root/"))
    check("a substitution inside the quotes is refused", not lone("ssh root@h 'ls $(find /x)'"))
    check("a redirect is refused", not lone("ssh root@h 'ls' > out.txt"))
    check("a pipe inside the quotes is allowed", lone("ssh root@h 'ls | head -2'"))
    check("the secret steps print the name, never a value", "TOKEN_NAME" in templates(P)["secret4"] and "=" in templates(P)["secret4"] and "hf_" not in str(t))
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, ".claude", "skill-profiles"))
        p = os.path.join(d, ".claude", "skill-profiles", "gpu-ssh-desktop.md")
        open(p, "w").write('```json\n{"host": "198.51.100.9", "port": 2222, "key": "~/.ssh/k"}\n```\n')
        Q = load_profile(find_profile(os.path.join(d, "x") if os.makedirs(os.path.join(d, "x")) is None else d))
        check("profile values are used", Q["port"] == 2222 and "198.51.100.9" in templates(Q)["peek"] and "-i ~/.ssh/k" in templates(Q)["peek"])
        check("every template is still lone with a profile", all(lone(c) for c in templates(Q).values()))
        open(p, "w").write('```json\n{"hots": "x"}\n```\n')
        try: load_profile(p); check("unknown key refused", False)
        except SystemExit as e: check("unknown key refused", "unknown keys" in str(e))
    print(f"selftest {ok}/{ok + fail}")
    return 0 if not fail else 1


def main(argv):
    if "--selftest" in argv: return selftest()
    root = argv[argv.index("--root") + 1] if "--root" in argv else os.getcwd()
    pp = argv[argv.index("--profile") + 1] if "--profile" in argv else find_profile(root)
    P = load_profile(pp) if pp else dict(DEFAULTS)
    what = next((a for a in argv if a in ("test", "clone", "peek", "wait", "pull", "copy", "secret", "all")), "all")
    show(P, what)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
