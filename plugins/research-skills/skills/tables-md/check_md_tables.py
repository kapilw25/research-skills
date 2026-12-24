#!/usr/bin/env python3
"""Gate for markdown files that GitHub renders (README, results tables, plans): (1) no repo path as bare code text; a path to a file
in the repo must be a link (`[label](relative/path)`), because a reader cannot click backticks; (2) every table must fit GitHub's
content width without a horizontal scrollbar: at most 6 columns, no cell above 60 characters (links count by their label), and
the row of longest cells summed under 190 characters; (3) numeric result tables (metric columns) keep the numbers in one row per
arm, with descriptions and checkpoint links in a separate details table; a prose table of at most 4 columns with no metric column
may hold long cells (GitHub wraps text inside cells); (4) every cell starts with an emoji; (5) model price tables run cheapest first.
Exit 1 with one line per violation.

    python3 check_md_tables.py [--root DIR] FILE.md [...]     (no file: README.md)
    python3 check_md_tables.py --selftest

Project facts come from the project's profile, .claude/skill-profiles/tables-md.md (first ```json block; root = --root, else the
environment variable CLAUDE_PROJECT_DIR, else the working folder). Keys read here (unknown keys are refused, defaults when there is no profile):
    path_dirs       top-level dirs whose backticked paths must be links                (default results,plans,docs,scripts,configs,deploy,logs)
    metric_words    header words that mark a scoreboard                                (default PSNR,SSIM,LPIPS,FID,dB,acc,score)
    max_cols, max_cell, max_row, max_score_rows                                         (default 6, 60, 190, 12)
    scoreboard      {"header": "🏷️ arm", "ours": "🏁", "trained": ["🥊","🏁"], "reference": ["⬜","🎯","🟦","⬛"], "diagnostic": "🧪"}
    price_tags      row tags of a model price table                                    (default ["🏆","🪶"]); price column mark default "💰"
Environment variables MD_TABLES_PATH_DIRS and MD_TABLES_METRIC_WORDS (comma separated) override the profile.
Standard library only; run with python3 -I.
"""

import json
import os
import re
import sys
from pathlib import Path

PROFILE_KEYS = {"path_dirs", "metric_words", "max_cols", "max_cell", "max_row", "max_score_rows", "scoreboard", "price_tags", "price_mark",
                "words_max", "words_globs", "words_skip_prefixes", "words_skip_dirs", "words_recent_minutes", "words_block_reason",
                "html_views", "audit_agent"}
SCORE_KEYS = {"header", "ours", "trained", "reference", "diagnostic"}


def project_root():
    a = sys.argv
    if "--root" in a and a.index("--root") + 1 < len(a):
        return os.path.abspath(a[a.index("--root") + 1])
    return os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def load_profile(root):
    p = os.path.join(root, ".claude", "skill-profiles", "tables-md.md")
    if not os.path.exists(p):
        return {}
    m = re.search(r"```json\s*\n(.*?)\n```", open(p, encoding="utf-8").read(), re.S)
    if not m:
        raise SystemExit(f"profile {p}: no ```json block")
    data = json.loads(m.group(1))
    bad = set(data) - PROFILE_KEYS
    if bad:
        raise SystemExit(f"profile {p}: unknown keys {sorted(bad)} (a typo?); allowed: {sorted(PROFILE_KEYS)}")
    return data


PROF = load_profile(project_root())
MAX_COLS, MAX_CELL, MAX_ROW = PROF.get("max_cols", 6), PROF.get("max_cell", 60), PROF.get("max_row", 190)
MAX_SCORE_ROWS = PROF.get("max_score_rows", 12)   # rule 4: a README scoreboard is one row per arm
SB = {"header": "🏷️ arm", "ours": "🏁", "trained": ["🥊", "🏁"], "reference": ["⬜", "🎯", "🟦", "⬛"], "diagnostic": "🧪"}
SB.update(PROF.get("scoreboard", {}))
if set(PROF.get("scoreboard", {})) - SCORE_KEYS:
    raise SystemExit(f"profile scoreboard: unknown keys {sorted(set(PROF['scoreboard']) - SCORE_KEYS)}")
REFS, TRAINED, DIAG = " ".join(SB["reference"]), " ".join(SB["trained"]), SB["diagnostic"]
PRICE_TAGS = tuple(PROF.get("price_tags", ["🏆", "🪶"]))
PRICE_MARK = PROF.get("price_mark", "💰")
PATH_DIRS = os.environ.get("MD_TABLES_PATH_DIRS") and os.environ["MD_TABLES_PATH_DIRS"].split(",") or PROF.get("path_dirs", "results,plans,docs,scripts,configs,deploy,logs".split(","))
METRIC_WORDS = os.environ.get("MD_TABLES_METRIC_WORDS") and os.environ["MD_TABLES_METRIC_WORDS"].split(",") or PROF.get("metric_words", "PSNR,SSIM,LPIPS,FID,dB,acc,score".split(","))
CODE_PATH = re.compile(r"`((?:" + "|".join(re.escape(d.strip()) for d in PATH_DIRS) + r")/[^`\s]+)`")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def visible(cell):
    """Rendered width of a cell: links count their text only, and a cell broken into lines with <br> counts its widest LINE."""
    plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell)
    plain = re.sub(r"\*\*", "", plain)
    plain = re.sub(r"</?(span|strong|em|b|i|sup|sub)\b[^>]*>", "", plain)  # inline tags (a coloured score) are not seen
    return max((seg.strip() for seg in re.split(r"<br\s*/?>", plain)), key=len, default="")


# Rule 10: every header and body cell starts with ONE emoji, so a column reads by glyph alone.
# Skill and agent files under .claude/ are instructions, not owner-facing tables, and are exempt; one table may opt out with
# `<!-- tables-md: no-emoji -->` on the line above it (say why in the line under the table).
EMOJI_START = re.compile("^(?:[\u00a9\u00ae\u203c\u2049\u2122\u2139\u2194-\u2199\u21a9\u21aa\u231a\u231b\u2328\u23cf"
                         "\u23e9-\u23fa\u24c2\u25aa-\u25fe\u2600-\u27bf\u2934\u2935\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55"
                         "\u3030\u303d\u3297\u3299\U0001f000-\U0001faff]|[0-9#*]\ufe0f?\u20e3)")


def starts_with_emoji(cell):
    c = re.sub(r"^(?:\*\*|__|~~|\[|<[^>]+>|\s)+", "", cell)
    return bool(EMOJI_START.match(c))


def check(path):
    problems = []
    emoji_rule = "/.claude/" not in "/" + str(Path(path).resolve()).replace(os.sep, "/")
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(lines, 1):
        for m in CODE_PATH.finditer(l):
            problems.append(f"{path}:{i}: repo path as code text, make it a link: `{m.group(1)}`")
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            header = cells(lines[i]); j = i + 2
            rows = []
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append(cells(lines[j])); j += 1
            widths = [max([len(visible(header[k]))] + [len(visible(r[k])) for r in rows if k < len(r)]) for k in range(len(header))]
            strict = len(header) > 4 or any(k.strip() in " ".join(header) for k in METRIC_WORDS)   # a prose table of <= 4 columns wraps fine
            # Per-table override: the line right above the table may read `<!-- md-tables: max_cols=7 max_row=240 -->`;
            # the widened limits apply to that one table only.
            max_cols, max_row = MAX_COLS, MAX_ROW
            prev = lines[i - 1].strip() if i > 0 else ""
            m_over = re.match(r"^<!--\s*(?:md-tables|tables-md):\s*(.*?)\s*-->$", prev)   # old and new keyword (the skill was renamed once)
            if m_over:
                if "prose" in m_over.group(1).split():   # `<!-- md-tables: prose -->`: long wrapped cells are intended, skip the width budget
                    strict = False
                for kv in m_over.group(1).split():
                    key, _, val = kv.partition("=")
                    if key == "max_cols" and val.isdigit():
                        max_cols = int(val)
                    if key == "max_row" and val.isdigit():
                        max_row = int(val)
            no_emoji = bool(m_over) and "no-emoji" in m_over.group(1).split()
            if emoji_rule and not no_emoji:
                bare = [(r, k) for r, row in enumerate([header] + rows) for k, c in enumerate(row) if c.strip() and not starts_with_emoji(c)]
                if bare:
                    where = ", ".join(f"{'header' if r == 0 else 'row ' + str(r)} col {k + 1}" for r, k in bare[:6])
                    problems.append(f"{path}:{i}: {len(bare)} cell(s) without a leading emoji (rule 10): {where}{' ...' if len(bare) > 6 else ''}")
            # Rule 11: a model price table (rows tagged 🏆 frontier or 🪶 light) lists models
            # cheapest first by its first 💰 column, so the cheapest strong model is the first 🏆 row.
            pcol = next((k for k, h in enumerate(header) if PRICE_MARK in h), None)
            tagged = [r for r in rows if r and re.sub(r"^(?:\*\*|__|~~|\[|<[^>]+>|\s)+", "", r[0]).startswith(PRICE_TAGS)]
            if pcol is not None and tagged and not (bool(m_over) and "unsorted" in m_over.group(1).split()):
                vals = []
                for r in tagged:
                    mm = re.search(r"\$\s*([0-9][0-9,]*(?:\.[0-9]+)?)", r[pcol]) if pcol < len(r) else None
                    if mm: vals.append((float(mm.group(1).replace(",", "")), visible(r[0])[:30]))
                for (a1, n1), (a2, n2) in zip(vals, vals[1:]):
                    if a2 < a1:
                        problems.append(f"{path}:{i}: model rows not cheapest first (rule 11): '{n2}' (${a2:g}) comes after '{n1}' (${a1:g})")
                        break
            if len(header) > max_cols:
                problems.append(f"{path}:{i}: table has {len(header)} columns (max {max_cols}); move descriptions and links to a details table")
            for k, w in enumerate(widths):
                if strict and w > MAX_CELL:
                    problems.append(f"{path}:{i}: column '{visible(header[k])[:20]}' has a {w}-character cell (max {MAX_CELL})")
            if strict and sum(widths) > max_row:
                problems.append(f"{path}:{i}: longest cells sum to {sum(widths)} characters (max {max_row}); GitHub will scroll sideways")
            # Rule 4: a README scoreboard is one row per arm at its best configuration, never an experiment log. Applies to table A
            # (header starts with the profile's arm column, path is a README): at most MAX_SCORE_ROWS rows, at most 2 rows per dataset,
            # at most one "ours" row; every other configuration goes to a sweep table linked from ONE note.
            if Path(path).name.lower().startswith("readme") and header and visible(header[0]).startswith(SB["header"]) and "details" not in visible(header[0]):
                arms = [visible(r[0]) for r in rows if r]
                if len(arms) > MAX_SCORE_ROWS:
                    problems.append(f"{path}:{i}: scoreboard has {len(arms)} rows (max {MAX_SCORE_ROWS}); one row per arm, sweeps go to a sweep table")
                ds = {}
                for a in arms:
                    key = re.sub(r"^\S+\s+", "", a).split(" ·")[0].split(" (")[0].strip().lower()
                    ds[key] = ds.get(key, 0) + 1
                for key, n in ds.items():
                    if n > 2:
                        problems.append(f"{path}:{i}: dataset '{key}' has {n} scoreboard rows (max 2: one reference, one best configuration); move the rest to a sweep table")
                ours = sum(1 for a in arms if a.startswith(SB["ours"]))
                if ours > 1:
                    problems.append(f"{path}:{i}: {ours} OURS rows on the scoreboard (max 1, the best); older OURS rows go to the sweep table")
                # Rule 5: references (⬜ floor or ceiling, 🎯 as-released target, 🟦 previous-paper row, ⬛ base) and recipe-trained arms
                # (🥊 rivals, 🏁 OURS) are two separate tables, references first; a 🧪 diagnostic row never sits on a README scoreboard.
                refs = sum(1 for a in arms if a[:1] in SB["reference"])
                trained = sum(1 for a in arms if a[:1] in SB["trained"])
                if refs and trained:
                    problems.append(f"{path}:{i}: scoreboard mixes {refs} reference rows ({REFS}, not trained under the recipe) with {trained} trained arms ({TRAINED}); split into a 'References, not trained here' table above a 'Trained arms under the shared recipe' table")
                diag = sum(1 for a in arms if a.startswith(SB["diagnostic"]))
                if diag:
                    problems.append(f"{path}:{i}: {diag} {DIAG} diagnostic row(s) on a README scoreboard; diagnostics live in a results folder and are linked from one note")
            i = j
        else:
            i += 1
    return problems


def selftest():
    import tempfile
    cases = [("good", "| 🔹 a | 🔹 b |\n|---|---|\n| 🔹 x | 🔹 y |\n", 0),
             ("bare cell", "| 🔹 a | b |\n|---|---|\n| 🔹 x | y |\n", 1),
             ("code path", "| 🔹 a |\n|---|\n| `results/x.md` |\n", 1),
             ("seven columns", "| " + " | ".join(f"🔹 c{i}" for i in range(7)) + " |\n|" + "---|" * 7 + "\n| " + " | ".join("🔹 v" for _ in range(7)) + " |\n", 1),
             ("wide scoreboard cell", "| 🔹 arm | 🔹 score |\n|---|---|\n| 🔹 " + "w" * 70 + " | 🔹 1 |\n", 1),
             ("prose table may be long", "| 🔹 a | 🔹 b |\n|---|---|\n| 🔹 " + "w " * 40 + " | 🔹 1 |\n", 0),
             ("price table unsorted", "| 🔹 model | 💰 price |\n|---|---|\n| 🏆 a | 💰 $10 |\n| 🏆 b | 💰 $5 |\n", 1),
             ("price table sorted", "| 🔹 model | 💰 price |\n|---|---|\n| 🏆 a | 💰 $5 |\n| 🏆 b | 💰 $10 |\n", 0)]
    ok = 0
    with tempfile.TemporaryDirectory() as d:
        for name, body, want in cases:
            f = os.path.join(d, "t.md")
            open(f, "w", encoding="utf-8").write(body)
            got = 1 if check(f) else 0
            print(("PASS " if got == want else "FAIL ") + name)
            ok += got == want
    print(f"check_md_tables selftest {ok} of {len(cases)}")
    sys.exit(0 if ok == len(cases) else 1)


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        selftest()
    if "--root" in args:
        i = args.index("--root")
        del args[i:i + 2]
    paths = args or ["README.md"]
    problems = [p for path in paths for p in check(path)]
    for p in problems:
        print("FAIL:", p)
    if not problems:
        print(f"OK: {len(paths)} file(s), every repo path is a link, every table fits {MAX_COLS} columns / {MAX_CELL} chars per cell / {MAX_ROW} per row, every cell starts with an emoji")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
