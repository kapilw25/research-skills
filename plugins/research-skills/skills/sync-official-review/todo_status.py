#!/usr/bin/env python3
"""Status dots and one picture per section for the review TODO file, from the task statuses in the project's living TODO files.
    python3 -I todo_status.py [--root <project>] [--profile <profile.md>]   # rewrites the dots of the two fix columns and the section pictures
    python3 -I todo_status.py --selftest
Without --profile it runs the project's profile and every second list beside it (sync-official-review_<name>.md, such as other people's papers),
so one timer line keeps all lists current.
With todo.resources in the profile, a fourth column says what each row still needs (GPU, raters, CPU ...): the kinds of its tasks that
are not done or skipped. A task's kind comes from its section heading in the living TODO file (resources.sections), unless its Status
cell carries a marker emoji (resources.markers), which then replaces it.
"""
import argparse
import glob
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_util import load_profile  # noqa: E402

DOT = {"done": "🟢", "part": "🟡", "queued": "🔵", "open": "🔴", "skip": "⚪"}
DOTS = tuple(DOT.values())
INK, GRY, LINE, SOFT = "#1d2b33", "#6f8089", "#d5dde2", "#f3f6f8"
RGB = {"done": "#2e9e44", "part": "#e0a800", "queued": "#2f6fd6", "open": "#d23c3c", "skip": "#9aa5ab"}
WORD = {"done": "done", "part": "partly", "queued": "queued", "open": "open", "skip": "skipped"}
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans{}.ttf"


def state(cell):
    """Status symbol at the start of a living-TODO status cell."""
    c = cell.strip()
    if c.startswith("✅"):
        return "done"
    if c.startswith(("🟡", "🏃")):     # 🏃 running (hospitalbench-lab legend, Tue Dec 15 2026): partly done
        return "part"
    if c.startswith(("⏳", "🔒")):     # 🔒 locked until a planned later step: queued
        return "queued"
    if c.startswith(("🔴", "⛔")):     # ⛔ blocked: still open work
        return "open"
    if c.startswith(("⚪", "🔵", "🗑️")):
        return "skip"
    return None


def task_status(paths, task_id, res=None):
    """Status of every task id in the living TODO files, and (with res) the kinds of work each still needs."""
    found, kinds = {}, {}
    rx = re.compile(rf"^({task_id})$")
    for path in paths:
        head, section = None, ""
        for line in open(path, encoding="utf-8"):
            if line.startswith("## "):
                section = line[3:].strip()
            if not line.startswith("|"):
                head = None
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if head is None:
                head = cells
                continue
            m = rx.match(cells[0])
            col = next((i for i, h in enumerate(head) if "Status" in h), None)
            if m and col is not None and col < len(cells) and state(cells[col]):
                found[m.group(1)] = state(cells[col])
                if res:
                    marks = [k for e, k in res.get("markers", {}).items() if e in cells[col]]
                    sec = [k for name, k in res.get("sections", {}).items() if section == name or section.split(" ", 1)[-1] == name]
                    kinds[m.group(1)] = marks or sec
    return (found, kinds) if res else found


def compose(kinds, rules):
    """Deferred work keeps its real need (hospitalbench-lab owner, Tue Dec 15 2026: "mention [later(API), later(GPU)] as needed"): a task
    marked both `later` and `api` becomes `later_api`, per the profile's resources.compose {"later": {"api": "later_api", ...}}."""
    out = {}
    for x, ks in kinds.items():
        for base_kind, m in (rules or {}).items():
            hit = next((m[k] for k in m if k in ks), None) if base_kind in ks else None
            if hit:
                ks = [hit] + [k for k in ks if k != base_kind and k not in m]
        out[x] = ks
    return out


def one_kind(kinds, pri):
    """One need per task (hospitalbench-lab owner pick, Tue Dec 15 2026, "each row has only 1 Needs"): a task keeps only its first kind
    in the profile's priority order, so a paid-model run that also needs the GPU shows as the API kind alone."""
    return {x: ([next(k for k in pri if k in ks)] if any(k in pri for k in ks) else ks) for x, ks in kinds.items()}


def needs(ids, status, kinds, res, ours):
    """The fourth column: what the row's unfinished tasks need, in the profile's kind order."""
    if not ids:
        return res["kinds"]["dropped" if ours == "skip" else "untracked"]
    left = [x for x in ids if status.get(x) not in ("done", "skip")]
    if not left:
        return res["kinds"]["done" if any(status.get(x) == "done" for x in ids) else "dropped"]
    want = {k for x in left for k in kinds.get(x, [])}
    if any(not kinds.get(x) for x in left):
        want.add("untracked")
    return " ".join(v for k, v in res["kinds"].items() if k in want)


def add_column(lines, row_rx, header):
    """Give every table of review rows a fourth header cell once (idempotent)."""
    for i in range(1, len(lines) - 1):
        if lines[i].startswith("|---") and row_rx.match(lines[i + 1]):
            head = [c for c in lines[i - 1].strip().strip("|").split("|")]
            if len(head) == 3:
                lines[i - 1] = lines[i - 1].rstrip() + f" {header} |"
                lines[i] = "|---|---|---|---|"


def combine(states):
    s = set(states)
    if not s:
        return None
    if s - {"skip"}:      # a deferred task beside live ones is a plan choice; the reviewer dot (cover) carries it
        s -= {"skip"}
    if s == {"done"}:
        return "done"
    if s == {"skip"}:
        return "skip"
    if s & {"done", "part"}:
        return "part"
    if "queued" in s and "open" not in s:
        return "queued"
    return "open"


def strip_dot(cell):
    c = cell.strip()
    for d in DOTS:
        if c.startswith(d):
            return c[len(d):].strip()
    return c


def font(size, bold=True):
    return ImageFont.truetype(FONT.format("-Bold" if bold else ""), size)


# ---------- toys: one small drawing per section, words from the profile ----------
def toy(d, kind, a, x0, y0):
    if kind == "roads":
        d.rectangle((x0, y0 + 50, x0 + 200, y0 + 62), fill="#9aa5ab")
        d.rounded_rectangle((x0 + 60, y0 + 20, x0 + 130, y0 + 48), 8, fill=RGB["queued"])
        d.ellipse((x0 + 68, y0 + 40, x0 + 86, y0 + 58), fill=INK)
        d.ellipse((x0 + 104, y0 + 40, x0 + 122, y0 + 58), fill=INK)
        for i, lab in enumerate(a["labels"][:3]):
            x = x0 + 270 + i * 210
            d.rectangle((x, y0 + 50, x + 170, y0 + 62), fill=LINE)
            d.text((x + 72, y0), "?", font=font(40), fill=RGB["open"])
            d.text((x, y0 + 68), lab, font=font(15, False), fill=GRY)
    elif kind == "race":
        for i, lab in enumerate(a["labels"][:6]):
            x = x0 + i * 145
            d.rounded_rectangle((x, y0 + 20, x + 125, y0 + 62), 10, outline=RGB["queued"], width=3, fill=SOFT)
            d.text((x + 12, y0 + 30), lab, font=font(17), fill=INK)
        d.line((x0, y0 + 80, x0 + 860, y0 + 80), fill=GRY, width=3)
        d.text((x0, y0 + 86), a.get("caption", ""), font=font(15, False), fill=GRY)
    elif kind == "board":
        d.rounded_rectangle((x0, y0, x0 + 520, y0 + 100), 10, fill="#244b3c")
        for k, s in enumerate(a["lines"][:3]):
            d.text((x0 + 24, y0 + 10 + k * 30), s, font=font(20), fill="white")
    elif kind == "doors":
        for i, (lab, ok) in enumerate(a["items"][:2]):
            x = x0 + i * 330
            d.rectangle((x, y0, x + 90, y0 + 100), outline=INK, width=4, fill="#e9eef1")
            d.ellipse((x + 68, y0 + 48, x + 78, y0 + 58), fill=INK)
            d.text((x + 104, y0 + 18), lab, font=font(18), fill=INK)
            d.text((x + 104, y0 + 50), a.get("verb", "refuse") + " " + ("✓" if ok else "✗"), font=font(22),
                   fill=RGB["done"] if ok else RGB["open"])
    elif kind == "grid":
        for r in range(3):
            for c in range(4):
                d.rounded_rectangle((x0 + c * 70, y0 + r * 34, x0 + c * 70 + 62, y0 + r * 34 + 28), 5, fill="#cfe8d6", outline=RGB["done"])
        notes = a["notes"]
        d.text((x0 + 300, y0 + 10), notes[0], font=font(17, False), fill=INK)
        if len(notes) > 1:
            d.rounded_rectangle((x0 + 300, y0 + 50, x0 + 520, y0 + 96), 8, outline=RGB["queued"], width=3)
            d.text((x0 + 314, y0 + 62), notes[1], font=font(16, False), fill=INK)
    elif kind == "page":
        d.rectangle((x0, y0, x0 + 80, y0 + 100), fill="white", outline=GRY, width=3)
        for k in range(5):
            d.line((x0 + 12, y0 + 14 + k * 15, x0 + 68, y0 + 14 + k * 15), fill=LINE, width=4)
        d.ellipse((x0 + 16, y0 + 36, x0 + 62, y0 + 52), outline=RGB["open"], width=3)
        d.ellipse((x0 + 56, y0 + 40, x0 + 116, y0 + 100), outline=INK, width=5)
        d.line((x0 + 106, y0 + 92, x0 + 124, y0 + 110), fill=INK, width=8)
        d.text((x0 + 170, y0 + 20), a.get("note", ""), font=font(17, False), fill=INK)
    elif kind == "box":
        d.rectangle((x0, y0 + 30, x0 + 300, y0 + 110), outline=GRY, width=4, fill=SOFT)
        d.text((x0 + 20, y0 + 60), a.get("title", "left out"), font=font(20), fill=GRY)
        for i, lab in enumerate(a.get("chips", [])[:4]):
            d.rounded_rectangle((x0 + 340 + i * 140, y0 + 50, x0 + 465 + i * 140, y0 + 86), 16, outline=GRY, width=2)
            d.text((x0 + 352 + i * 140, y0 + 57), lab, font=font(15, False), fill=GRY)
    elif kind == "receipt":
        d.polygon([(x0, y0), (x0 + 190, y0), (x0 + 190, y0 + 98)] + [(x0 + 190 - k * 19, y0 + 98 + (6 if k % 2 else 0)) for k in range(11)]
                  + [(x0, y0 + 98)], fill="white", outline=GRY)
        for k, s in enumerate(a["lines"][:4]):
            d.text((x0 + 12, y0 + 8 + k * 22), s, font=font(15, False), fill=INK)
        st = a.get("stamp", "")
        if st:
            w = int(font(20).getlength(st)) + 30
            d.rounded_rectangle((x0 + 240, y0 + 30, x0 + 240 + w, y0 + 76), 10, outline=RGB["open"], width=4)
            d.text((x0 + 255, y0 + 41), st, font=font(20), fill=RGB["open"])
        if a.get("note"):
            d.text((x0 + 240, y0 + 86), a["note"], font=font(16, False), fill=GRY)
    else:
        raise SystemExit(f"todo_status: unknown toy {kind!r}; known: roads, race, board, doors, grid, page, box, receipt")


def bar(d, x, y, w, title, states):
    d.text((x, y), title, font=font(17), fill=GRY)
    y += 28
    n = len(states)
    for k in ["done", "part", "queued", "open", "skip"]:
        c = states.count(k)
        if c:
            ww = round(w * c / n)
            d.rectangle((x, y, x + ww, y + 34), fill=RGB[k])
            if ww > 26:
                d.text((x + 7, y + 7), str(c), font=font(17), fill="white")
            x += ww
    return y + 40


def picture(title, sec, rows, labels, path):
    W = 1000
    im = Image.new("RGB", (W, 1800), "white")
    d = ImageDraw.Draw(im)
    d.text((50, 16), title, font=font(21), fill=GRY)
    if font(25).getlength(sec["question"]) > W - 60:
        raise SystemExit(f"todo_status FAIL: the question of section {title!r} is too wide for the picture; shorten it in the profile")
    d.text((50, 46), sec["question"], font=font(25), fill=INK)
    toy(d, sec["toy"], sec.get("args", {}), 50, 92)
    y = 248
    d.text((50, y - 30), "reviewer", font=font(15), fill=GRY)
    d.text((136, y - 30), "ours", font=font(15), fill=GRY)
    for oid, theirs, ours in rows:
        d.ellipse((62, y, 86, y + 24), fill=RGB[theirs])
        d.ellipse((140, y, 164, y + 24), fill=RGB[ours])
        d.text((196, y), oid, font=font(19), fill=INK)
        d.text((266, y), labels.get(oid) or labels[re.sub(r"[a-z]$", "", oid)], font=font(19, False), fill=INK)
        y += 40
    yb = bar(d, 620, 240, 340, "reviewer asks met", [r[1] for r in rows])
    yb = bar(d, 620, yb + 14, 340, "our fixes", [r[2] for r in rows])
    lx = 620
    for k in ["done", "part", "queued", "open", "skip"]:
        d.ellipse((lx, yb + 22, lx + 14, yb + 36), fill=RGB[k])
        d.text((lx + 18, yb + 20), WORD[k], font=font(14, False), fill=GRY)
        lx += 28 + int(font(14, False).getlength(WORD[k]))
    H = max(y + 20, yb + 60)
    im = im.crop((0, 0, W, H))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 2, W - 3, H - 3), 16, outline=LINE, width=3)
    d.rounded_rectangle((2, 2, 24, H - 3), 10, fill=RGB["queued"])
    im.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.getcwd())
    ap.add_argument("--profile", default=None)
    args = ap.parse_args()
    if args.profile:
        return update(args.root, args.profile)
    second = sorted(glob.glob(os.path.join(args.root, ".claude", "skill-profiles", "sync-official-review_*.md")))
    return max([update(args.root, p) for p in [None] + second])   # every list runs, a failure in one still fails the call


def update(root, profile):
    """The dots and pictures of one list."""
    prof = load_profile(root, profile)
    t = prof["todo"]
    if t is None:
        print("todo_status: the profile has no 'todo' block, nothing to do")
        return 0
    target = os.path.join(root, t["file"])
    here = os.path.dirname(target)
    res = t["resources"]
    if res:
        status, kinds = task_status([os.path.join(root, s) for s in t["sources"]], t["task_id"], res)
    else:
        status, kinds = task_status([os.path.join(root, s) for s in t["sources"]], t["task_id"]), {}
    if res and res.get("compose"):
        kinds = compose(kinds, res["compose"])
    if res and res.get("priority"):
        kinds = one_kind(kinds, res["priority"])
    id_rx = re.compile(rf"(?<![\w-])({t['task_id']})(?![\w-])")
    row_rx = re.compile(rf"^\| \*\*({t['row_id']})\*\*")
    lines = open(target, encoding="utf-8").read().split("\n")
    if res:
        add_column(lines, row_rx, res["header"])
    base = lambda o: re.sub(r"[a-z]$", "", o)   # O11a, O11b ... are sub-rows of issue O11 (one need per row)
    issue_ids = {}
    for line in lines:
        m = row_rx.match(line)
        if m:
            c = [x for x in line.strip().strip("|").split("|")][:3]
            issue_ids.setdefault(base(m.group(1)), []).extend(id_rx.findall(strip_dot(c[2])) + id_rx.findall(c[0]))
    unknown, rows, sections, title = set(), 0, {}, None
    for i, line in enumerate(lines):
        if line.startswith("## "):
            title = re.sub(r"^## \S+ ", "", line).strip()
            continue
        m = row_rx.match(line)
        if not m:
            continue
        oid = m.group(1)
        issue, ask, fix = [c for c in line.strip().strip("|").split("|")][:3]
        ids = id_rx.findall(strip_dot(fix)) + id_rx.findall(issue)
        unknown |= {x for x in ids if x not in status}
        ours = combine([status[x] for x in ids if x in status]) or ("skip" if strip_dot(fix).startswith(t["skip_marker"]) else "open")
        cover = t["cover"].get(oid, t["cover"].get(base(oid), "full"))
        whole = ours
        if oid != base(oid):   # a sub-row: the reviewer's ask is met only when every sub-row of the issue is
            whole = combine([status[x] for x in issue_ids[base(oid)] if x in status]) or ours
        theirs = "skip" if cover == "none" else ("part" if cover == "part" and whole == "done" else whole)
        lines[i] = f"|{issue}| {DOT[theirs]} {strip_dot(ask)} | {DOT[ours]} {strip_dot(fix)} |"
        if res:
            lines[i] += f" {needs(ids, status, kinds, res, ours)} |"
        sections.setdefault(title, []).append((oid, theirs, ours))
        rows += 1
    if unknown:
        print(f"todo_status FAIL: task ids not found in {', '.join(t['sources'])}: {', '.join(sorted(unknown))}")
        return 1
    missing = [s for s in sections if s not in t["sections"]] + [o for s in sections.values() for o, _, _ in s
                                                                  if o not in t["labels"] and base(o) not in t["labels"]]
    if t["sections"] and missing:
        print(f"todo_status FAIL: the profile has no section or label for: {', '.join(missing)}")
        return 1
    made = set()
    if t["sections"]:
        pdir = os.path.join(here, t["pictures_dir"])
        os.makedirs(pdir, exist_ok=True)
        for n, (title, srows) in enumerate(sections.items(), 1):
            sec = t["sections"][title]
            name = f"{n:02d}_{sec['slug']}.png"
            rel = f"{t['pictures_dir']}/{name}"
            picture(title, sec, srows, t["labels"], os.path.join(here, rel))
            made.add(name)
            h = next(i for i, ln in enumerate(lines) if ln.startswith("## ") and ln.endswith(title))
            img = f"![{sec['question']}]({rel})"
            old = [k for k in range(h + 1, min(h + 4, len(lines))) if lines[k].startswith("![") and f"({t['pictures_dir']}/" in lines[k]]
            if old:
                lines[old[0]] = img
            else:
                lines[h + 1:h + 1] = ["", img]
        for f in os.listdir(pdir):
            if f.endswith(".png") and f not in made:
                os.remove(os.path.join(pdir, f))
    text = "\n".join(lines)
    changed = text != open(target, encoding="utf-8").read()
    if changed:
        open(target, "w", encoding="utf-8").write(text)
    print(f"review TODO dots: {rows} rows, {len(made)} section pictures, {'updated' if changed else 'no change'}")
    return 0


def selftest():
    """The needs column on a tiny living file: section kinds, a marker that replaces one, done, dropped and untracked rows."""
    import tempfile
    res = {"header": "🧰 Needs", "kinds": {"gpu": "🖥️ GPU", "raters": "👥 raters", "cpu": "✍️ CPU", "api": "💵 API", "owner": "👤 owner",
           "done": "✅ done", "untracked": "❔ untracked", "dropped": "⚪ dropped"},
           "sections": {"Human rating": "raters", "Non-GPU tasks": "cpu", "GPU tasks": "gpu"}, "markers": {"👥": "raters", "👤": "owner", "💵": "api"}}
    living = ("## 🖥️ GPU tasks\n\n| # | Task | Status |\n|---|---|---|\n| G1 | run | ⏳ |\n| G2 | old | ✅ |\n\n"
              "## ✍️ Non-GPU tasks\n\n| # | Task | Status |\n|---|---|---|\n| N1 | stats | 🟡 👥 human kappa left |\n| N2 | repo | 🔴 👤 mirror |\n| N3 | write | 🔴 |\n\n"
              "## 👥 Human rating\n\n| # | Task | Status |\n|---|---|---|\n| H1 | rate | 🟡 |\n\n"
              "## 📝 Critiques\n\n| # | Critique | Status |\n|---|---|---|\n| R1 | no marker | 🔴 |\n"
              "| R2 | running | 🏃 run 3 of 9 |\n| R3 | blocked | ⛔ crashes |\n| R4 | locked | 🔒 final test |\n")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "living.md")
        open(p, "w", encoding="utf-8").write(living)
        status, kinds = task_status([p], r"[GHNR]\d+", res)
    cases = [(["G1", "G2"], "open", "🖥️ GPU"), (["G2"], "done", "✅ done"), (["N1", "H1"], "part", "👥 raters"),
             (["N2", "G1"], "open", "🖥️ GPU 👤 owner"), ([], "open", "❔ untracked"), ([], "skip", "⚪ dropped"),
             (["R1"], "open", "❔ untracked"), (["N3"], "open", "✍️ CPU")]
    bad = [(c, needs(c[0], status, kinds, res, c[1])) for c in cases if needs(c[0], status, kinds, res, c[1]) != c[2]]
    want = {"R2": "part", "R3": "open", "R4": "queued"}   # running, blocked and locked symbols are read, not refused as unknown
    bad += [(k, status.get(k)) for k, v in want.items() if status.get(k) != v]
    pri = one_kind({"G3": ["gpu", "api"], "N2": ["owner"], "N3": ["cpu"]}, ["owner", "raters", "api", "gpu", "cpu"])
    if pri != {"G3": ["api"], "N2": ["owner"], "N3": ["cpu"]}:
        bad.append(("one kind per task", pri))
    later = compose({"F1": ["later", "gpu"], "G17": ["later", "api"], "F9": ["later"], "G3": ["gpu", "api"]},
                    {"later": {"api": "later_api", "gpu": "later_gpu"}})
    if later != {"F1": ["later_gpu"], "G17": ["later_api"], "F9": ["later"], "G3": ["gpu", "api"]}:
        bad.append(("later keeps its real need", later))
    lines = ["| A | B | C |", "|---|---|---|", "| **O1** x | y | z |"]
    add_column(lines, re.compile(r"^\| \*\*(O\d+)\*\*"), "🧰 Needs")
    add_column(lines, re.compile(r"^\| \*\*(O\d+)\*\*"), "🧰 Needs")
    if lines[:2] != ["| A | B | C | 🧰 Needs |", "|---|---|---|---|"]:
        bad.append(("header", lines[:2]))
    for b in bad:
        print("FAIL", b)
    # sub-rows (Tue Dec 15 2026): O1a's task is done and O1b's is open, so O1a's own dot is done but the reviewer's ask is not met yet
    import json
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, ".claude", "skill-profiles"))
        prof = {"todo": {"file": "review.md", "sources": ["living.md"], "row_id": r"O\d+[a-z]?", "task_id": r"[GHNR]\d+",
                         "sections": {}, "labels": {}, "resources": res}}
        open(os.path.join(d, ".claude", "skill-profiles", "sync-official-review.md"), "w").write("```json\n" + json.dumps(prof) + "\n```\n")
        open(os.path.join(d, "living.md"), "w", encoding="utf-8").write(living)
        open(os.path.join(d, "review.md"), "w", encoding="utf-8").write(
            "## S\n\n| Issue | Ask | Fix |\n|---|---|---|\n| **O1a** x | 🔴 a | 🔴 old (G2) |\n| **O1b** same | 🔴 b | 🔴 run (G1) |\n")
        sys.argv = ["todo_status.py", "--root", d]
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            main()
        rows = [l for l in open(os.path.join(d, "review.md"), encoding="utf-8").read().split("\n") if l.startswith("| **O1")]
        if rows[0].split("|")[2].strip().startswith(DOT["done"]) or not rows[0].split("|")[3].strip().startswith(DOT["done"]):
            bad.append(("sub-row dots", rows[0]))
    print(f"selftest: {len(cases) + 7 - len(bad)} of {len(cases) + 7} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
