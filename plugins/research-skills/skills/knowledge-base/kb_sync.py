#!/usr/bin/env python3
"""kb_sync.py: one knowledge-base folder holds the only copy of every figure, table and number; this script proves it on every run.

  1 UPDATED?   run the profile's update commands; every file of the folder is hashed before and after. A changed file means the
               folder was stale and is now updated ("NO, updated now"); nothing changed means "YES". A pinned item (an approved
               figure) must still match its recorded sha256.
  2 ONE COPY   every alias (an old folder or file name) must be a link into the folder; no regular file in the scanned folders may
               carry the name of a folder item, except the allow list (each entry with its reason).
  3 DRAFTS     each open draft (no frozen marker file) is rebuilt when the folder changed in step 1 or its PDF is older than the
               newest item (always with --rebuild, never with --check-only); its LaTeX log must show every figure, table and number
               file it read coming from the folder (text sections excepted by pattern).
  4 SITES      each publish command runs (not with --check-only); every shipped picture or table of each manifest must come from the
               folder; each pushed or live copy must be byte for byte the folder's item; extra check commands must pass.

  python3 -I kb_sync.py [--profile P] [--check-only] [--rebuild] [--json out.json]     exit 1 on any FAIL
  python3 -I kb_sync.py --selftest
Profile: .claude/skill-profiles/knowledge-base.md (one json block), found above the working directory.
"""
import fnmatch, hashlib, json, os, re, subprocess, sys, time, urllib.request

KEYS = {"folder", "update", "pinned", "aliases", "scan", "allow", "drafts", "text_patterns", "publish", "manifests", "repo_files",
        "live_files", "checks", "grace_min", "media_ext"}


def find_profile(start):
    d = os.path.abspath(start)
    while True:
        p = os.path.join(d, ".claude", "skill-profiles", "knowledge-base.md")
        if os.path.isfile(p): return p
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)


def load_profile(path):
    m = re.search(r"```json\n(.*?)```", open(path, encoding="utf-8").read(), re.S)
    if not m: raise SystemExit(f"{path}: no ```json block")
    j = json.loads(m.group(1)); bad = set(j) - KEYS
    if bad: raise SystemExit(f"{path}: unknown keys {sorted(bad)}")
    for k in ("folder", "drafts"):
        if k not in j: raise SystemExit(f"{path}: missing key {k}")
    return j


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def snapshot(folder):
    out = {}
    for r, ds, fs in os.walk(folder):
        ds[:] = [d for d in ds if not d.startswith(".")]
        for f in fs:
            p = os.path.join(r, f)
            rel = os.path.relpath(p, folder)   # the folder's own lists (root-level .md files, manifest.json) describe the items; they are not items
            if os.path.isfile(p) and not f.startswith(".") and not (os.path.dirname(rel) == "" and (f.endswith(".md") or f == "manifest.json")): out[rel] = sha(p)
    return out


def inside(p, folder):
    rp, rf = os.path.realpath(p), os.path.realpath(folder)
    return rp == rf or rp.startswith(rf + os.sep)


def run(cmd, cwd, timeout=1800):
    try:
        r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired: return 124, f"timeout after {timeout} s"


LOG_TEX = re.compile(r"\(((?:\.{1,2}/|/)[^\s()]*?\.tex)")
LOG_GFX = re.compile(r"<((?:use )?[^<>\s,]+?\.(?:pdf|png|jpe?g))[,>]")


def log_reads(log_text, cwd):
    """the files a LaTeX run read, from its .log: (.tex inputs, graphics)"""
    t = log_text.replace("\n", "")
    tex = {os.path.normpath(os.path.join(cwd, f)) for f in LOG_TEX.findall(t)}
    gfx = {os.path.normpath(os.path.join(cwd, f[4:] if f.startswith("use ") else f)) for f in LOG_GFX.findall(t)}
    return tex, gfx


def draft_offenders(tex, gfx, folder, text_patterns, root):
    """every file the draft read that is not text and does not resolve into the folder"""
    bad = []
    for p in sorted(tex | gfx):
        if not os.path.exists(p) or "/texmf" in p or p.startswith("/usr/"): continue
        rel = os.path.relpath(p, root)
        if p in tex and any(fnmatch.fnmatch(rel, pat) for pat in text_patterns): continue
        if not inside(p, folder): bad.append(rel)
    return bad


def main(argv):
    if "--selftest" in argv: return selftest()
    prof_path = argv[argv.index("--profile") + 1] if "--profile" in argv else find_profile(os.getcwd())
    if not prof_path: raise SystemExit("no .claude/skill-profiles/knowledge-base.md above the working directory (or pass --profile)")
    P = load_profile(prof_path); root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(prof_path))))
    folder = os.path.join(root, P["folder"]); gate = "--gate" in argv; check_only = "--check-only" in argv or gate
    # --gate (owner Wed Dec 2 2026, rule to code): the fast refusal a draft build or a site push runs on every update: one copy, each open
    # draft's log reads only from the folder, every shipped picture from the folder; no update, no build, no network, no staleness test
    rows, fails = [], []

    def row(step, what, verdict, detail=""):
        rows.append((step, what, verdict, detail))
        if verdict == "FAIL": fails.append(f"{what}: {detail}")

    # 1 UPDATED?
    before = snapshot(folder)
    for cmd in ([] if check_only else P.get("update", [])):
        rc, out = run(cmd, root)
        if rc: row("1 updated", cmd.split()[-1][:60], "FAIL", f"update command exit {rc}: {out.splitlines()[-1][:160] if out else ''}")
    after = snapshot(folder)
    changed = sorted(k for k in after if before.get(k) != after[k]); gone = sorted(set(before) - set(after))
    if check_only: row("1 updated", "folder", "SKIP", "--check-only: update commands not run")
    elif changed or gone: row("1 updated", "folder", "NO, updated now", f"{len(changed)} changed, {len(gone)} removed: " + ", ".join((changed + gone)[:8]))
    else: row("1 updated", "folder", "YES", f"{len(after)} files, none changed by the {len(P.get('update', []))} update commands")
    for item, want_file in P.get("pinned", {}).items():
        p = os.path.join(folder, item); want = open(os.path.join(root, want_file)).read().split()[0]
        got = sha(p) if os.path.isfile(p) else "missing"
        row("1 updated", item, "PASS" if got == want else "FAIL", "approved copy unchanged" if got == want else f"sha {got[:12]} is not the approved {want[:12]} ({want_file})")

    # 2 ONE COPY
    # an old name that a writer turned back into a regular file (it wrote a new file instead of writing through the link) is adopted:
    # its new content becomes the folder's item and the link is restored, so no second copy survives a run (Wed Dec 2 2026: 9 of 48
    # old names were rewritten by the 15-minute number sync within one hour). The target of each link is remembered in .aliases.json.
    amap_f = os.path.join(folder, ".aliases.json"); amap = json.load(open(amap_f)) if os.path.isfile(amap_f) else {}
    bad_alias, adopted = [], []
    for a in P.get("aliases", []):
        p = os.path.join(root, a)
        if os.path.islink(p) and inside(p, folder): amap[a] = os.path.relpath(os.path.realpath(p), folder); continue
        tgt = amap.get(a)
        if os.path.isfile(p) and not os.path.islink(p) and tgt and not check_only:
            dst = os.path.join(folder, tgt); same = os.path.isfile(dst) and sha(dst) == sha(p)
            with open(p, "rb") as f: data = f.read()
            with open(dst, "wb") as f: f.write(data)
            os.remove(p); os.symlink(os.path.relpath(dst, os.path.dirname(p)), p)
            adopted.append(a + ("" if same else " (new content)")); continue
        bad_alias.append(a + (" (a regular file: a writer replaced the link)" if os.path.exists(p) else " (missing)"))
    json.dump(amap, open(amap_f, "w"), indent=1, sort_keys=True)
    if adopted: after = snapshot(folder); changed = sorted(set(changed) | {k for k in after if before.get(k) != after[k]})
    row("2 one copy", "old names", "PASS" if not bad_alias else "FAIL",
        (f"{len(P.get('aliases', []))} old names, each a link into the folder" + (f"; {len(adopted)} rewritten by their writer, content taken in and link restored: " + ", ".join(os.path.basename(x) for x in adopted[:6]) if adopted else ""))
        if not bad_alias else "; ".join(bad_alias[:5]))
    names = {os.path.basename(k) for k in after}
    allow = {a["path"]: a["why"] for a in P.get("allow", [])}
    frozen_dirs = [os.path.join(root, d["folder"]) for d in P["drafts"] if os.path.exists(os.path.join(root, d["folder"], d.get("frozen_file", "FROZEN")))]
    dup = []
    for s in P.get("scan", []):
        for r, ds, fs in os.walk(os.path.join(root, s)):
            ds[:] = [d for d in ds if not d.startswith(".") and not os.path.islink(os.path.join(r, d)) and not any(os.path.join(r, d).startswith(f) for f in frozen_dirs)]
            for f in fs:
                p = os.path.join(r, f); rel = os.path.relpath(p, root)
                if f in names and not os.path.islink(p) and not inside(p, folder) and rel not in allow: dup.append(rel)
    row("2 one copy", "second copies", "PASS" if not dup else "FAIL", f"none ({len(allow)} allowed, reasons in the profile)" if not dup else f"{len(dup)}: " + ", ".join(dup[:8]))

    # 3 DRAFTS
    built_f = os.path.join(folder, ".drafts_built.json")   # what each draft read at its last build, by content (a touch without a change is not staleness)
    built_rec = json.load(open(built_f)) if os.path.isfile(built_f) else {}
    for d in P["drafts"]:
        dd = os.path.join(root, d["folder"])
        if os.path.exists(os.path.join(dd, d.get("frozen_file", "FROZEN"))): row("3 drafts", d["name"], "SKIP", "frozen (submitted)"); continue
        pdf = os.path.join(dd, d.get("pdf", "0_main.pdf")); rec = built_rec.get(d["name"], {})
        stale = not os.path.isfile(pdf) or not rec or any(not os.path.isfile(os.path.join(root, f)) or sha(os.path.join(root, f)) != h for f, h in rec.items())
        if not check_only and ("--rebuild" in argv or stale):   # stale = a file this draft read changed (by content) since its last build
            rc, out = run(d["build"], root)
            if rc: row("3 drafts", d["name"], "FAIL", f"build exit {rc}: {out.splitlines()[-1][:160] if out else ''}"); continue
            built = "rebuilt"
        else: built = "built from the current items" if not stale else "STALE PDF: an item it read changed since its build (check-only)"
        lg = os.path.join(dd, d["log"])
        if not os.path.isfile(lg): row("3 drafts", d["name"], "FAIL", f"no build log {d['log']}"); continue
        tex, gfx = log_reads(open(lg, errors="replace").read(), dd)
        bad = draft_offenders(tex, gfx, folder, P.get("text_patterns", []), root)
        n = len([p for p in tex | gfx if os.path.exists(p) and inside(p, folder)])
        if built == "rebuilt" and not bad:
            built_rec[d["name"]] = {os.path.relpath(p, root): sha(p) for p in tex | gfx if os.path.isfile(p) and inside(p, folder)}
            json.dump(built_rec, open(built_f, "w"), indent=1)
        v = "FAIL" if bad or (built.startswith("STALE") and not gate) else "PASS"
        row("3 drafts", d["name"], v, f"{built}; {n} figure/table/number files, all from the folder" if not bad else f"{len(bad)} read from outside: " + ", ".join(bad[:6]))

    # 4 SITES
    published_now = False
    for cmd in ([] if check_only else P.get("publish", [])):
        rc, out = run(cmd, root); published_now = published_now or bool(re.search(r"\bpushed\b", out))
        row("4 sites", cmd.split()[-1][:60] if cmd.split() else cmd, "PASS" if rc == 0 else "FAIL", out.splitlines()[-1][:160] if out else f"exit {rc}")
    media = tuple(P.get("media_ext", [".png", ".jpg", ".jpeg", ".pdf", ".svg", ".webp", ".tex"]))
    for mf in P.get("manifests", []):
        m = json.load(open(os.path.join(root, mf["file"]))); base = os.path.join(root, mf.get("base", "."))
        pairs = [f for g in m.get("groups", []) if g.get("name") in mf.get("groups", [g.get("name")]) for f in g.get("files", []) if isinstance(f, list)]
        bad = [a for a, b in pairs if a.lower().endswith(media) and not any(fnmatch.fnmatch(a, x) for x in mf.get("except", [])) and not inside(os.path.join(base, a), folder)]
        row("4 sites", os.path.basename(mf["file"]), "PASS" if not bad else "FAIL", f"{len(pairs)} shipped files; every picture and table from the folder" if not bad else f"{len(bad)} shipped from outside: " + ", ".join(bad[:6]))
    fetched = set()
    for rf in ([] if gate else P.get("repo_files", [])):
        repo = rf["repo"]; p = os.path.join(repo, rf["path"]); item = os.path.join(folder, rf["item"])
        if repo not in fetched: run("git fetch -q", repo, 120); fetched.add(repo)   # a push through a token URL leaves the tracking ref stale
        if not os.path.isfile(p): row("4 sites", rf["path"], "FAIL", f"missing in {repo}"); continue
        same = sha(p) == sha(item); rc, st = run(f"git status --porcelain -- {rf['path']}", repo, 60); rc2, ahead = run("git rev-list --count @{u}..HEAD", repo, 60)
        pushed = not st and ahead.strip() == "0"
        row("4 sites", rf["path"], "PASS" if same and pushed else "FAIL", "same bytes as the folder, pushed" if same and pushed else ("differs from " + rf["item"] if not same else "not pushed yet"))
    grace = P.get("grace_min", 20)
    for lf in ([] if gate else P.get("live_files", [])):
        item = os.path.join(folder, lf["item"])
        try:
            req = urllib.request.Request(lf["url"] + ("&" if "?" in lf["url"] else "?") + f"nocache={int(time.time())}", headers={"Cache-Control": "no-cache"})
            got = hashlib.sha256(urllib.request.urlopen(req, timeout=30).read()).hexdigest()
        except Exception as e: row("4 sites", lf["url"], "FAIL", f"not readable: {str(e)[:80]}"); continue
        if got == sha(item): row("4 sites", lf["url"], "PASS", "live bytes = the folder's " + lf["item"]); continue
        young = time.time() - os.path.getmtime(item) < grace * 60 or published_now   # a push this run: the host serves it within minutes
        row("4 sites", lf["url"], "PENDING" if young else "FAIL", "live copy differs from " + lf["item"] + (" (just changed or pushed; the next run must see it)" if young else ""))
    for c in ([] if gate else P.get("checks", [])):
        rc, out = run(c, root, 1500)
        row("4 sites", c.split()[-1] if c.split() else c, "PASS" if rc == 0 else "FAIL", out.splitlines()[-1][:160] if out else f"exit {rc}")

    # the folder's own list of what it holds (rewritten only when an item changed)
    man = os.path.join(folder, "manifest.json"); items = {k: {"sha256": v, "bytes": os.path.getsize(os.path.join(folder, k))} for k, v in sorted(after.items())}
    old = json.load(open(man)).get("items") if os.path.isfile(man) else None
    if old != items: json.dump({"what": "every file of the knowledge base with its sha256 (written by kb_sync.py)", "items": items}, open(man, "w"), indent=1)

    w = max(len(r[1][:48]) for r in rows) if rows else 10
    for st, what, v, det in rows: print(f"{st:11s} {what[:48]:{w}s}  {v:16s} {det}")
    verdict = "KNOWLEDGE BASE FAIL: " + " | ".join(fails) if fails else ("knowledge base PASS" + (" (live copies pending)" if any(r[2] == "PENDING" for r in rows) else ""))
    print(verdict)
    if "--json" in argv: json.dump({"rows": rows, "verdict": verdict}, open(argv[argv.index("--json") + 1], "w"), indent=1)
    return 1 if fails else 0


def selftest():
    import tempfile
    t = tempfile.mkdtemp(); kb = os.path.join(t, "kb"); os.makedirs(f"{kb}/tables"); os.makedirs(f"{t}/draft")
    open(f"{kb}/tables/macros.tex", "w").write("x"); open(f"{t}/draft/own.tex", "w").write("y"); open(f"{t}/draft/0_main.tex", "w").write("z")
    os.symlink("../kb/tables", f"{t}/draft/data")
    tex, gfx = log_reads("(./0_main.tex (./data/macros.tex) (./own.tex) <figs/a.pdf, id=1>", f"{t}/draft")
    cases = [(len(tex), 3),
             (draft_offenders(tex, gfx, kb, ["draft/0_main.tex"], t), ["draft/own.tex"]),     # a number file outside the folder is caught
             (draft_offenders({f"{t}/draft/data/macros.tex"}, set(), kb, [], t), []),       # read through a link into the folder: fine
             (inside(f"{t}/draft/data/macros.tex", kb), True), (inside(f"{t}/draft/own.tex", kb), False)]
    bad = [i for i, (g, w) in enumerate(cases) if g != w]
    print(f"selftest {len(cases) - len(bad)}/{len(cases)}" + (f" FAILED {bad}" if bad else "")); return 1 if bad else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
