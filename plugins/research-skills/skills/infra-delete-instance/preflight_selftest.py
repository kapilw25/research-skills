#!/usr/bin/env python3
"""preflight_selftest.py: runs preflight.sh on a made-up folder tree (a throwaway git repo, a fake bucket CLI, a fake GPU query).

No network call, no real box, no real bucket: the bucket CLI, the GPU query and the box-only command in the profile are small scripts
written into the temp folder. Prints one PASS or FAIL line per case and "selftest n/m"; exit 1 on any FAIL.
"""
import os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PRE = os.path.join(HERE, "preflight.sh")
GIT = ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t"]


def sh(cmd, cwd, env=None):
    e = dict(os.environ, **(env or {}))
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=e)
    return p.returncode, p.stdout + p.stderr


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(text)
    if mode: os.chmod(path, mode)


def commit_push(repo, msg):
    sh(["git", "add", "-A"], repo); sh(GIT + ["commit", "-q", "-m", msg], repo); sh(["git", "push", "-q"], repo)


def make_repo(d):
    """A git repo with one commit, a pushed 'upstream' (a bare repo beside it), an ignored output folder and one run folder."""
    bare = os.path.join(d, "remote.git"); repo = os.path.join(d, "repo")
    sh(["git", "init", "-q", "--bare", bare], d)
    sh(["git", "init", "-q", repo], d)
    write(os.path.join(repo, "README.md"), "x\n"); write(os.path.join(repo, ".gitignore"), "scratch/\n")
    sh(["git", "add", "."], repo); sh(GIT + ["commit", "-q", "-m", "first"], repo)
    sh(["git", "remote", "add", "origin", bare], repo)
    sh(["git", "push", "-q", "-u", "origin", "HEAD"], repo)
    os.makedirs(os.path.join(repo, "runs", "runA")); write(os.path.join(repo, "runs", "runA", "score.json"), "{}\n")
    commit_push(repo, "runA")
    return repo


def profile(repo, **kw):
    import json
    base = {"gpu_apps_cmd": "true", "hf_cmd": os.path.join(os.path.dirname(repo), "fakehf"), "bucket": "", "output_folders": []}
    base.update(kw)
    write(os.path.join(os.path.dirname(repo), ".claude", "skill-profiles", "infra-delete-instance.md"), "```json\n" + json.dumps(base) + "\n```\n")


def run(repo, *args, env=None):
    return sh(["bash", PRE, "--root", repo, *args], repo, env)


def selftest():
    ok = fail = 0

    def check(name, cond, detail=""):
        nonlocal ok, fail
        ok += bool(cond); fail += (not cond)
        print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + detail[-300:]))

    with tempfile.TemporaryDirectory() as d:
        repo = make_repo(d)
        # a fake bucket CLI: "auth whoami" prints a name; "buckets ls <b>/runs" lists runA only
        write(os.path.join(d, "fakehf"), '#!/bin/sh\n[ "$1" = auth ] && { echo fake-user; exit 0; }\n[ "$1" = buckets ] && { echo "0 2026-01-01 runs/runA/"; exit 0; }\nexit 1\n', 0o755)
        profile(repo, gpu_apps_cmd="true")

        rc, out = run(repo)
        check("clean repo, no bucket: SAFE TO STOP, exit 0", rc == 0 and out.rstrip().endswith("SAFE TO STOP"), out)
        write(os.path.join(repo, "dirty.txt"), "x\n")
        rc, out = run(repo)
        check("an uncommitted file: NOT SAFE TO STOP, exit 1", rc == 1 and "NOT SAFE TO STOP" in out and "uncommitted" in out and "SAFE TO STOP\n" not in out.replace("NOT SAFE TO STOP", ""), out)
        os.remove(os.path.join(repo, "dirty.txt"))
        sh(GIT + ["commit", "-q", "--allow-empty", "-m", "local only"], repo)
        rc, out = run(repo)
        check("an unpushed commit: NOT SAFE", rc == 1 and "unpushed" in out, out)
        sh(["git", "push", "-q"], repo)

        profile(repo, gpu_apps_cmd="echo '123, python'")
        rc, out = run(repo)
        check("a running GPU app: NOT SAFE", rc == 1 and "a GPU job is still running" in out, out)
        profile(repo, gpu_apps_cmd="echo '9, nvidia-cuda-mps-server'")
        rc, out = run(repo)
        check("an ignored compute app (the MPS server) does not count", rc == 0, out)
        profile(repo, gpu_apps_cmd="true", gpu_job_patterns="selftest_job_name_that_runs_nowhere")
        rc, out = run(repo)
        check("a ps pattern that matches nothing passes", rc == 0, out)

        profile(repo, bucket="team/bkt", output_folders=["runs/*:runs"])
        rc, out = run(repo)
        check("output folder present in the bucket: passes", rc == 0 and "missing from the bucket: 0" in out, out)
        os.makedirs(os.path.join(repo, "runs", "runB")); write(os.path.join(repo, "runs", "runB", "score.json"), "{}\n")
        commit_push(repo, "runB")
        rc, out = run(repo)
        check("output folder missing from the bucket is named: NOT SAFE", rc == 1 and "runs/runB" in out and "missing from the bucket: 1" in out, out)
        profile(repo, bucket="team/bkt", output_folders=["runs/*:runs"], throwaway="^runB$")
        rc, out = run(repo)
        check("a throwaway folder needs no upload", rc == 0, out)
        profile(repo, bucket="team/bkt", output_folders=["runs/*:runs"], throwaway="^runB$", hf_cmd=os.path.join(d, "no_such_cli"))
        rc, out = run(repo)
        check("a bucket CLI that fails: NOT SAFE", rc == 1 and ("login FAILED" in out or "not readable" in out), out)
        profile(repo)

        os.makedirs(os.path.join(repo, "scratch", "big")); write(os.path.join(repo, "scratch", "big", "a.bin"), "data\n")
        rc, out = run(repo)
        check("a git-ignored folder with files and no box_only_cmd: NOT SAFE", rc == 1 and "scratch" in out and "box_only_cmd" in out, out)
        profile(repo, box_only_ok="^scratch")
        rc, out = run(repo)
        check("a folder named in box_only_ok passes", rc == 0, out)
        write(os.path.join(d, "store_ok.sh"), '#!/bin/sh\ncat > /dev/null\necho "stored: $*"\nexit 0\n', 0o755)
        write(os.path.join(d, "store_bad.sh"), '#!/bin/sh\ncat > /dev/null\necho "MISS $*"\nexit 1\n', 0o755)
        profile(repo, box_only_cmd=os.path.join(d, "store_ok.sh"))
        rc, out = run(repo)
        check("box_only_cmd exit 0 passes and gets 'check <host>'", rc == 0 and "stored: check" in out, out)
        rc, out = run(repo, "--sync-box-only")
        check("--sync-box-only passes --sync to box_only_cmd", rc == 0 and "stored: check --sync" in out, out)
        profile(repo, box_only_cmd=os.path.join(d, "store_bad.sh"))
        rc, out = run(repo)
        check("box_only_cmd exit 1: NOT SAFE", rc == 1 and "MISS" in out, out)
        lock = os.path.join(d, "split.lock"); write(lock, "split running\n")
        profile(repo, box_only_cmd=os.path.join(d, "store_bad.sh"), sync_lock=lock)
        rc, out = run(repo, "--sync-box-only")
        check("a fresh sync lock skips --sync-box-only (exit 0, says so)", rc == 0 and "SKIPPED" in out, out)
        profile(repo)
        import shutil; shutil.rmtree(os.path.join(repo, "scratch"))

        profile(repo, file_max_mb=1)
        write(os.path.join(repo, "heavy.bin"), "x" * (2 * 1048576)); sh(GIT + ["add", "heavy.bin"], repo); sh(GIT + ["commit", "-q", "-m", "heavy"], repo); sh(["git", "push", "-q"], repo)
        rc, out = run(repo)
        check("a tracked heavy file prints its git rm --cached line: NOT SAFE", rc == 1 and "git rm --cached -- 'heavy.bin'" in out, out)
        sh(["git", "gc", "-q"], repo)   # a packed history, so size-pack is above 0 KiB
        profile(repo, file_max_mb=95, repo_max_gb=0)
        rc, out = run(repo)
        check("a repo history over the size gate: NOT SAFE", rc == 1 and "over the 0 GB gate" in out, out)
        profile(repo)

        sh(GIT + ["checkout", "-q", "-b", "other"], repo)
        write(os.path.join(repo, "c.txt"), "a\n"); sh(GIT + ["add", "."], repo); sh(GIT + ["commit", "-q", "-m", "other"], repo)
        sh(GIT + ["checkout", "-q", "-"], repo)
        write(os.path.join(repo, "c.txt"), "b\n"); sh(GIT + ["add", "."], repo); sh(GIT + ["commit", "-q", "-m", "main"], repo)
        sh(GIT + ["merge", "other"], repo)   # conflict left open
        rc, out = run(repo)
        check("a merge left open: NOT SAFE", rc == 1 and "merge not finished" in out, out)
        sh(GIT + ["merge", "--abort"], repo)

        profile(repo, pass_line="READY, last step: the owner's own download", pass_extra=["  (second line)"], fail_line="NOT READY:")
        sh(["git", "push", "-q"], repo)
        rc, out = run(repo)
        check("pass_line and pass_extra from the profile are printed", rc == 0 and "READY, last step" in out and "(second line)" in out, out)
        write(os.path.join(d, ".claude", "skill-profiles", "infra-delete-instance.md"), '```json\n{"bucket_name": "x"}\n```\n')
        rc, out = run(repo)
        check("a profile with an unknown key is refused (exit 2)", rc == 2 and "unknown keys" in out, out)

    code = [l for l in open(PRE).read().splitlines() if not l.lstrip().startswith("#")]
    bad = [l for l in code if re.search(r"\b(vastai|destroy|terminate|shutdown|poweroff)\b|stop\s+instance", l, re.I)]
    check("preflight.sh has no command that stops or deletes an instance", not bad, "; ".join(bad))
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "preflight_profile.py"), "--selftest"], capture_output=True, text=True)
    check("preflight_profile.py selftest passes", r.returncode == 0, r.stdout)
    print(f"selftest {ok}/{ok + fail}")
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(selftest())
