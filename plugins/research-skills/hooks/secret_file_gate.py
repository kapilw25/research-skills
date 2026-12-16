#!/usr/bin/env python3
"""secret-file-gate: Claude never reads, prints, edits or greps a secrets file (.env and its variants, .git-credentials, .netrc).
PreToolUse hook (Read, Edit, Write, MultiEdit, NotebookEdit, Grep, Bash). A key reaches a command only through keyrun, which puts
the named variables into that command's environment and never prints a value:
    python3 -I <plugin>/hooks/keyrun.py VAST_API_KEY -- python3 pull.py
    python3 -I <plugin>/hooks/keyrun.py --names              # variable names only
Owner, Tue Dec 15 2026: "HARDCODE safety rules to not read .env file but import the API_KEY as needed".
    python3 -I secret_file_gate.py --selftest
"""
import json
import os
import re
import shlex
import sys

SECRET_BASE = re.compile(r"^(?:\.env(?:\.(?!example$|sample$|template$)[\w-]+)?|\.git-credentials|\.netrc)$")
SECRET_IN_CMD = re.compile(r"(?<![\w.-])(?:[\w./~$-]*/)?(?:\.env(?:\.(?!example\b|sample\b|template\b)[\w-]+)?|\.git-credentials|\.netrc)(?![\w.-])")
SAFE_FIRST = {"ls", "test", "[", "stat", "chmod", "chown", "touch"}   # look at or protect the file, never its content
MSG = ("secret-file-gate: Claude does not read, print, edit or grep a secrets file (owner rule Tue Dec 15 2026). Load a key into a "
       "command with keyrun instead: python3 -I \"$(ls -d ~/.claude/plugins/cache/research-skills/research-skills/*/ | sort -V | tail -1)"
       "hooks/keyrun.py\" NAME -- <command> (or `keyrun NAME -- <command>` where installed); `keyrun --names` lists variable names. "
       "In a commit message, write 'env file' instead of the file name.")


def secret_path(p):
    return bool(p) and bool(SECRET_BASE.match(os.path.basename(str(p).rstrip("/"))))


def segment_ok(seg):
    """A command segment that names a secrets file is allowed only for keyrun, metadata checks and git check-ignore."""
    try:
        words = shlex.split(seg, posix=True)
    except ValueError:
        words = seg.split()
    while words and re.match(r"^\w+=", words[0]):   # leading VAR=value assignments
        words = words[1:]
    if not words:
        return False
    w0 = os.path.basename(words[0])
    if w0 in SAFE_FIRST:
        return True
    if w0 == "keyrun" or any(os.path.basename(w) == "keyrun.py" for w in words[:4]):
        return True
    if w0 == "git" and len(words) > 1 and words[1] == "check-ignore":
        return True
    return False


def bash_ok(cmd):
    if not SECRET_IN_CMD.search(cmd):
        return True
    for seg in re.split(r"\|\||&&|[;|\n]", cmd):
        if SECRET_IN_CMD.search(seg) and not segment_ok(seg.strip()):
            return False
    return True


def decide(tool, inp):
    if tool == "Bash":
        return bash_ok(inp.get("command", ""))
    if tool in ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit"):
        return not secret_path(inp.get("file_path") or inp.get("notebook_path"))
    if tool == "Grep":
        return not (secret_path(inp.get("path")) or SECRET_IN_CMD.search(str(inp.get("glob") or "")))
    return True


def selftest():
    cases = [
        ("Read", {"file_path": "/workspace/lab-ledger/.env"}, False),
        ("Read", {"file_path": "/workspace/x/.env.local"}, False),
        ("Read", {"file_path": "/workspace/x/.env.example"}, True),
        ("Read", {"file_path": "/workspace/x/env.py"}, True),
        ("Edit", {"file_path": "/root/.git-credentials"}, False),
        ("Grep", {"pattern": "KEY", "path": "/workspace/a/.env"}, False),
        ("Bash", {"command": "cat .env"}, False),
        ("Bash", {"command": "grep -m1 '^VAST_API_KEY=' /workspace/lab-ledger/.env | cut -d= -f2"}, False),
        ("Bash", {"command": "python3 -c \"print(open('.env').read())\""}, False),
        ("Bash", {"command": "set -a; . ./.env; set +a; python3 x.py"}, False),
        ("Bash", {"command": "ls -la .env && git check-ignore -q .env"}, True),
        ("Bash", {"command": "keyrun VAST_API_KEY -- python3 pull.py"}, True),
        ("Bash", {"command": "python3 -I /p/hooks/keyrun.py --names"}, True),
        ("Bash", {"command": "venv/bin/python src/train.py --env prod"}, True),
        ("Bash", {"command": "cat .envrc_notes.md"}, True),
        ("Bash", {"command": "source venv/bin/activate && python3 a.py"}, True),
    ]
    bad = [(t, i, want) for t, i, want in cases if decide(t, i) != want]
    for t, i, want in bad:
        print(f"FAIL {t} {i} expected {'allow' if want else 'deny'}")
    print(f"secret-file-gate selftest: {len(cases) - len(bad)} of {len(cases)} pass")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    data = json.load(sys.stdin)
    if not decide(data.get("tool_name", ""), data.get("tool_input") or {}):
        print(MSG, file=sys.stderr)
        sys.exit(2)
    sys.exit(0)
