#!/usr/bin/env python3
"""pii_scan.py: the gate of /audit-pii. Scans a project's written artifacts for personal data and personal attributions.

    python3 -I pii_scan.py [--root DIR] [PATH ...]    scan the paths (default: the profile's scan_paths); exit 1 on any hit, 0 clean
    python3 -I pii_scan.py --selftest

Hit classes (one line each: file:line: class: the text):
    name         a name listed in the profile (whole word, any case)
    attribution  coach, mentor, lead, manager (also 's) or the pronouns he, she, his, her, as the owner of a decision
    meeting      transcript, meeting, team sync, "NN-NN sync" as the origin of a fact
    org          a phrase from the profile's org_phrases (organizational process lifted from a conversation)
    email        an e-mail address (documentation domains such as example.com are skipped)
    ip           an IPv4 address
    key          a key-like string: a known key prefix, or key/token/secret/password = a 24+ character value
    ignore       the transcripts folder exists but git does not ignore it

Project facts: the project's .claude/skill-profiles/audit-pii.md, first ```json block (root = --root, else CLAUDE_PROJECT_DIR, else the
working folder). Keys (unknown keys are refused; every key has a default):
    names            [] names known in this workspace (the scan is only as good as this list)
    scan_paths       ["README.md", "docs", "notes", "plans"]
    scan_exts        ["md", "html", "json", "sh", "py", "txt"]
    skip_paths       ["plans/transcripts/", ".claude/skill-profiles/"]   path fragments never scanned (raw transcripts stay local)
    allow_lines      ["github.com/", "Secrets Manager"]                   a line holding one of these is skipped (handles inside URLs are identifiers)
    org_phrases      [] regexes for organizational process (a channel is messaged, who confirms what, release politics)
    transcripts_dir  "plans/transcripts"   must be git-ignored when it exists
Standard library only.
"""
import json
import os
import re
import subprocess
import sys

KEYS = {"names", "scan_paths", "scan_exts", "skip_paths", "allow_lines", "org_phrases", "transcripts_dir"}
DEFAULTS = {"names": [], "scan_paths": ["README.md", "docs", "notes", "plans"], "scan_exts": ["md", "html", "json", "sh", "py", "txt"],
            "skip_paths": ["plans/transcripts/", ".claude/skill-profiles/"], "allow_lines": ["github.com/", "Secrets Manager"],
            "org_phrases": [], "transcripts_dir": "plans/transcripts"}
ATTRIBUTION = re.compile(r"\b(coach|mentor|lead|manager)('s)?\b|\b(his|her|he|she)\b", re.I)
MEETING = re.compile(r"transcript|meeting|team sync|[0-9]{2}-[0-9]{2} sync", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
EMAIL_OK = re.compile(r"@(?:example\.(?:com|org|net)|[\w.-]*\.invalid|users\.noreply\.github\.com|noreply\.[\w.]+)$|^noreply@", re.I)
IPV4 = re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])")
KEY_PREFIX = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|hf_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_-]{35})")
KEY_ASSIGN = re.compile(r"(?i)\b(?:key|token|secret|passwd|password)\b\s*[:=]\s*['\"]?[A-Za-z0-9_\-+/]{24,}")


def load_profile(root):
    p = os.path.join(root, ".claude", "skill-profiles", "audit-pii.md")
    prof = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    if os.path.exists(p):
        m = re.search(r"```json\s*\n(.*?)\n```", open(p, encoding="utf-8").read(), re.S)
        if not m:
            raise SystemExit(f"profile {p}: no ```json block")
        data = json.loads(m.group(1))
        bad = set(data) - KEYS
        if bad:
            raise SystemExit(f"profile {p}: unknown keys {sorted(bad)}; allowed: {sorted(KEYS)}")
        prof.update(data)
    return prof


def scan_line(line, prof, names_re, org_res):
    hits = []
    if any(a in line for a in prof["allow_lines"]):
        return hits
    if names_re and (m := names_re.search(line)):
        hits.append(("name", m.group(0)))
    if (m := ATTRIBUTION.search(line)):
        hits.append(("attribution", m.group(0)))
    if (m := MEETING.search(line)):
        hits.append(("meeting", m.group(0)))
    for r in org_res:
        if (m := r.search(line)):
            hits.append(("org", m.group(0)))
    for m in EMAIL.finditer(line):
        if not EMAIL_OK.search(m.group(0)):
            hits.append(("email", m.group(0)))
    for m in IPV4.finditer(line):
        hits.append(("ip", m.group(0)))
    if (m := KEY_PREFIX.search(line)) or (m := KEY_ASSIGN.search(line)):
        hits.append(("key", m.group(0)[:12] + "..."))
    return hits


def files_under(root, prof, paths):
    exts = tuple("." + e for e in prof["scan_exts"])
    for p in paths:
        full = p if os.path.isabs(p) else os.path.join(root, p)
        if os.path.isfile(full):
            yield full
        for d, dirs, files in os.walk(full):
            dirs[:] = [x for x in dirs if not x.startswith(".git")]
            for f in files:
                if f.endswith(exts):
                    yield os.path.join(d, f)


def scan(root, prof, paths):
    names_re = re.compile(r"\b(" + "|".join(re.escape(n) for n in prof["names"]) + r")\b", re.I) if prof["names"] else None
    org_res = [re.compile(x, re.I) for x in prof["org_phrases"]]
    out = []
    for f in files_under(root, prof, paths):
        rel = os.path.relpath(f, root)
        if any(s in rel + ("/" if os.path.isdir(f) else "") for s in prof["skip_paths"]):
            continue
        try:
            lines = open(f, encoding="utf-8").read().split("\n")
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(lines, 1):
            for cls, text in scan_line(line, prof, names_re, org_res):
                out.append(f"{rel}:{i}: {cls}: {text}")
    t = os.path.join(root, prof["transcripts_dir"])
    if prof["transcripts_dir"] and os.path.isdir(t) and os.path.isdir(os.path.join(root, ".git")):
        r = subprocess.run(["git", "-C", root, "check-ignore", "-q", os.path.join(prof["transcripts_dir"], "probe.txt")])
        if r.returncode != 0:
            out.append(f"{prof['transcripts_dir']}/: ignore: folder exists but git does not ignore it")
    return out


def selftest():
    import tempfile
    prof = dict(DEFAULTS, names=["Zorblax"], org_phrases=[r"channel is messaged"])
    ip = ".".join(["203", "0", "113", "7"]); mail = "ann" + "@" + "corp-mail.test"; key = "ghp_" + "a1B2c3D4" * 5
    cases = [("name", "Zorblax set the default", "name"), ("name any case", "zorblax set it", "name"),
             ("attribution word", "the lead's call on the plan", "attribution"), ("pronoun", "he decided it", "attribution"),
             ("meeting", "agreed at the team sync", "meeting"), ("org phrase", "the channel is messaged first", "org"),
             ("email", "write to " + mail, "email"), ("ip", "host " + ip + " port 22", "ip"), ("key prefix", "token " + key, "key"),
             ("key assignment", "password = " + "Ab1" * 10, "key")]
    clean = ["Method and model are set as the default", "see https://github.com/Zorblax/repo for it", "mail me at x" + "@" + "example.com",
             "the version " + ".".join("12345") + " string", "the Secrets Manager entry"]
    n_ok = 0
    for name, line, cls in cases:
        got = {c for c, _ in scan_line(line, prof, re.compile(r"\b(Zorblax)\b", re.I), [re.compile(x, re.I) for x in prof["org_phrases"]])}
        ok = cls in got; n_ok += ok; print(("PASS " if ok else "FAIL ") + name)
    for line in clean:
        got = scan_line(line, prof, re.compile(r"\b(Zorblax)\b", re.I), [])
        ok = not got; n_ok += ok; print(("PASS " if ok else "FAIL ") + "clean: " + line[:30])
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "plans", "transcripts")); os.makedirs(os.path.join(d, "docs"))
        open(os.path.join(d, "plans", "transcripts", "raw.md"), "w").write("Zorblax said it in the meeting\n")
        open(os.path.join(d, "docs", "a.md"), "w").write("All fine here\nZorblax is named\n")
        found = scan(d, dict(prof, scan_paths=["plans", "docs"]), ["plans", "docs"])
        ok = len(found) == 1 and found[0].startswith("docs/a.md:2:"); n_ok += ok; print(("PASS " if ok else "FAIL ") + "transcripts skipped, one hit in docs")
    total = len(cases) + len(clean) + 1
    print(f"pii_scan selftest {n_ok} of {total}")
    return 0 if n_ok == total else 1


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        sys.exit(selftest())
    root = os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    if "--root" in argv:
        i = argv.index("--root"); root = os.path.abspath(argv[i + 1]); del argv[i:i + 2]
    prof = load_profile(root)
    hits = scan(root, prof, argv or prof["scan_paths"])
    for h in hits:
        print(h)
    print("OK: 0 hits" if not hits else f"{len(hits)} hit(s): rephrase each impersonally (never delete the fact or date), then add the new phrase to the profile")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
