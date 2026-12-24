#!/usr/bin/env python3
"""preflight_profile.py: read the infra-delete-instance profile and print shell assignments for preflight.sh (no network, standard library).

  python3 -I preflight_profile.py [--root R] [--profile P]      prints CFG_<key>=<quoted value> lines (lists become bash arrays)
  python3 -I preflight_profile.py --selftest

Profile: .claude/skill-profiles/infra-delete-instance.md (one ```json block), searched upward from --root or the current folder. No
profile: every default below. Unknown keys are refused (exit 2).
"""
import json, os, re, shlex, sys, tempfile

DEFAULTS = {
    "repo": "",                       # folder to check; default: the git top level of --root or the current folder
    "push_cmd": "git push",           # the push command named in fix lines
    "gpu_apps_cmd": "nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader",
    "gpu_ignore": "nvidia-cuda-mps-server",   # regex of compute apps that do not count as a running job
    "gpu_job_patterns": "",           # regex of process names (ps) that count as a running job; empty = none
    "output_folders": [],             # "glob:prefix": every matching folder must be in the bucket under prefix/<name>/
    "throwaway": "^$",                # regex of folder names that need no upload
    "bucket": "",                     # bucket the output folders must be in; empty = no bucket check
    "hf_cmd": "",                     # the bucket CLI; empty = hf found on PATH or in /venv/main/bin, /root/.local/bin
    "env_file": ".env",               # sourced (if present) before the bucket check, for the CLI's token
    "box_skip": r"(^|/)(\.venv[^/]*|venv[^/]*|node_modules|__pycache__|\.pytest_cache|\.mypy_cache|\.git)/",
    "box_only_cmd": "",               # command run in the repo, folder list on stdin, args: check [--sync] <host>; exit 0 = all stored
    "box_only_ok": "^$",              # regex of git-ignored folders the owner chose to leave on the box
    "sync_lock": "",                  # while this file exists (under 12 h old), --sync-box-only does nothing
    "hub_url": "",                    # a public page that must answer 200; empty = no check
    "repo_max_gb": 4,                 # refuse a repo history over this size
    "file_max_mb": 95,                # tracked file over this size is listed with its git rm --cached line
    "ignored_min_mb": 20,             # tracked file of this size or more that is now git-ignored is listed too
    "pass_line": "SAFE TO STOP",
    "pass_extra": [],                 # lines printed after pass_line (a last step the project still needs)
    "fail_line": "NOT SAFE TO STOP:",
}
LISTS = {"output_folders", "pass_extra"}


def find_profile(start):
    d = os.path.abspath(start)
    while True:
        p = os.path.join(d, ".claude", "skill-profiles", "infra-delete-instance.md")
        if os.path.isfile(p): return p
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)


def load(path):
    cfg = dict(DEFAULTS)
    if not path: return cfg
    m = re.search(r"```json\n(.*?)```", open(path, encoding="utf-8").read(), re.S)
    if not m: raise SystemExit(f"{path}: no ```json block")
    j = json.loads(m.group(1)); bad = set(j) - set(DEFAULTS)
    if bad: raise SystemExit(f"{path}: unknown keys {sorted(bad)}")
    for k, v in j.items():
        if (k in LISTS) != isinstance(v, list): raise SystemExit(f"{path}: key {k} must be {'a list' if k in LISTS else 'a single value'}")
    cfg.update(j)
    return cfg


def shell(cfg):
    out = []
    for k, v in cfg.items():
        if k in LISTS: out.append(f"CFG_{k}=(" + " ".join(shlex.quote(str(x)) for x in v) + ")")
        else: out.append(f"CFG_{k}={shlex.quote(str(v))}")
    return "\n".join(out)


def main(argv):
    if "--selftest" in argv: return selftest()
    root = argv[argv.index("--root") + 1] if "--root" in argv else os.getcwd()
    path = argv[argv.index("--profile") + 1] if "--profile" in argv else find_profile(root)
    try: print(shell(load(path)))
    except SystemExit as e:
        print(e, file=sys.stderr); return 2
    return 0


def selftest():
    ok = fail = 0

    def check(name, cond):
        nonlocal ok, fail
        ok += bool(cond); fail += (not cond); print(("PASS " if cond else "FAIL ") + name)
    check("defaults load with no profile", load(None)["pass_line"] == "SAFE TO STOP")
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, ".claude", "skill-profiles"))
        p = os.path.join(d, ".claude", "skill-profiles", "infra-delete-instance.md")
        open(p, "w").write('```json\n{"bucket": "team/bucket name", "output_folders": ["out/*:scores"], "repo_max_gb": 2}\n```\n')
        c = load(find_profile(d))
        check("profile values override defaults", c["bucket"] == "team/bucket name" and c["repo_max_gb"] == 2)
        check("lists become bash arrays and values are quoted", "CFG_output_folders=('out/*:scores')" in shell(c) and "CFG_bucket='team/bucket name'" in shell(c))
        open(p, "w").write('```json\n{"bukket": "x"}\n```\n')
        try: load(p); check("unknown key refused", False)
        except SystemExit as e: check("unknown key refused", "unknown keys" in str(e))
        open(p, "w").write('```json\n{"output_folders": "x"}\n```\n')
        try: load(p); check("a list key given a string is refused", False)
        except SystemExit as e: check("a list key given a string is refused", "must be a list" in str(e))
    print(f"selftest {ok}/{ok + fail}")
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
