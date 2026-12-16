#!/usr/bin/env python3
"""keyrun: run a command with named keys from the env file in its environment, never printing a value.
    keyrun VAST_API_KEY[,OTHER_KEY] -- <command> [args]    # only the named variables are added
    keyrun --names                                          # variable names in the env file, no values
    keyrun --has VAST_API_KEY                               # exit 0 if set and not empty
    keyrun --compare FILE...                                # per key: set where, same or different values (no values)
The env file: $LAB_ENV_FILE if set, else the nearest .env from the current folder upward (on the devbox each repo links it to
/workspace/.env, the one copy), else /workspace/.env.
Pairs with secret_file_gate.py (owner, Tue Dec 15 2026: "not read .env file but import the API_KEY as needed").
"""
import os
import re
import sys

LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")


def env_file():
    if os.environ.get("LAB_ENV_FILE"):
        return os.environ["LAB_ENV_FILE"]
    d = os.getcwd()
    while True:
        p = os.path.join(d, ".env")
        if os.path.isfile(p):
            return p
        if os.path.dirname(d) == d:
            return "/workspace/.env"
        d = os.path.dirname(d)


def parse(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        m = LINE.match(line)
        if not m:
            continue
        v = m.group(2).strip()
        if v and v[0] in "\"'" and v.count(v[0]) >= 2:
            v = v[1:v.index(v[0], 1)]
        elif v.startswith("#"):   # KEY= # comment: an empty value
            v = ""
        else:
            v = re.split(r"\s+#", v, maxsplit=1)[0].strip()
        out[m.group(1)] = v
    return out


def compare(files):
    """Per key: which files hold it and whether the values agree; never a value. Files newest first."""
    files = sorted(files, key=os.path.getmtime, reverse=True)
    vals = {f: parse(f) for f in files}
    for k in sorted({k for v in vals.values() for k in v}):
        held = [f for f in files if vals[f].get(k)]
        groups = len({vals[f][k] for f in held})
        print(f"{k:24s} set in {len(held)} of {len(files)}; " + ("same value" if groups <= 1 else f"{groups} different values, newest in {held[0]}"))
    return files, vals


def main(argv):
    if argv[:1] == ["--compare"]:
        compare(argv[1:])
        return 0
    path = env_file()
    if not os.path.isfile(path):
        sys.exit(f"keyrun: no env file ({path}); set LAB_ENV_FILE")
    vals = parse(path)
    if argv[:1] == ["--names"]:
        print(f"{path}: " + " ".join(sorted(k for k, v in vals.items() if v)))
        return 0
    if argv[:1] == ["--has"] and len(argv) == 2:
        return 0 if vals.get(argv[1]) else 1
    if len(argv) < 3 or argv[1] != "--":
        sys.exit(__doc__)
    names = [n for n in argv[0].split(",") if n]
    missing = [n for n in names if not vals.get(n)]
    if missing:
        sys.exit(f"keyrun: {', '.join(missing)} not set in {path}")
    env = dict(os.environ, **{n: vals[n] for n in names})
    os.execvpe(argv[2], argv[2:], env)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
