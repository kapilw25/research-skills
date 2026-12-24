#!/usr/bin/env python3
"""print_reject_table.py: the 'why benchmark papers get rejected' table, printed on EVERY call of /audit-as-target-conference, with a verdict per reason.

  python3 -I print_reject_table.py --checklist <checklist.json>   verdicts from a fresh review: {"rows": {"D01": "PASS", "B04": "FAIL", ...}}
  python3 -I print_reject_table.py --verdicts <verdicts.json>     verdicts for a question that is not a whole paper (a plan, a table, an ablation set):
                                                               {"what": "...", "reasons": {"J04": ["FAIL", "evidence in 2-8 words"], ...}}
  python3 -I print_reject_table.py --blank                        the list alone (every verdict 'not judged')
  python3 -I print_reject_table.py --selftest
  Add --reasons <file.json> to use a project's own wording (default: the profile key reject_reasons, else reject_reasons.json beside this script).
A reason is X when any of its checklist rows is FAIL, ok when every row it has a verdict for is PASS, and not judged when no row was judged.
Exit 1 when a reason has no verdict (except with --blank): the table is never printed with a silent gap. Exit 3: a table cell would carry a checklist
row code or a reason id (the table is for readers, in plain words, three columns).
"""
import re, json, os, sys
import re as _rc
# Owner, Sun Nov 15 2026 ~11:03 PM PST: the table in three plain columns, no coded words. A reviewer row code (D01..W05) or a reason id (J01..J13)
# in any table cell is refused at print time, so a coded table cannot leave this script. The owner's rule ids (R1..R24) carry no leading zero.
CODED = _rc.compile(r"\b(?:[DLCBEXWJ]\d{2}|R0[1-5])\b")
HERE = os.path.dirname(os.path.abspath(__file__)); LIST = json.load(open(os.path.join(HERE, "reject_reasons.json")))
SKILL = "audit-as-target-conference"
PROFILE_KEYS = {"conference", "contribution_type", "conferences", "paper_dir", "pdfs", "shots_dir", "tex_globs", "arxiv_skip",
                "reject_reasons", "extra_rules", "judge_files", "project_scripts"}


def profile_reasons():
    """reject_reasons (a path, relative to the project root) from the nearest .claude/skill-profiles/<skill>.md above the working directory."""
    d = os.getcwd()
    while True:
        p = os.path.join(d, ".claude", "skill-profiles", SKILL + ".md")
        if os.path.exists(p):
            m = re.search(r"```json\s*\n(.*?)\n```", open(p).read(), re.S)
            if not m: sys.exit(f"FATAL: {p} has no ```json block")
            prof = json.loads(m.group(1)); bad = set(prof) - PROFILE_KEYS
            if bad: sys.exit(f"FATAL {p}: unknown keys {sorted(bad)}; allowed {sorted(PROFILE_KEYS)}")
            r = prof.get("reject_reasons")
            return os.path.join(d, r) if r else None
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)

MARK = {"PASS": "✅ no", "FAIL": "❌ yes", None: "➖ not judged", "NA": "➖ does not apply"}


def from_rows(rows):
    """{reason id: (verdict, what the reviewer saw in plain words)}; no checklist code reaches the table"""
    out = {}; words = LIST.get("row_words", {})
    for r in LIST["reasons"]:
        got = {k: rows.get(k) for k in r["rows"] if rows.get(k) in ("PASS", "FAIL")}; bad = sorted(k for k, v in got.items() if v == "FAIL")
        if bad:
            seen = []
            for k in bad:   # as many plain phrases as fit in about 12 words, then a count of the rest
                w = words.get(k, "a check failed")
                if seen and len(" ".join(seen + [w]).split()) > 11: break
                seen.append(w)
            more = len(bad) - len(seen)
            out[r["id"]] = ("FAIL", "; ".join(seen) + (f"; {more} more" if more else ""))
        elif got: out[r["id"]] = ("PASS", "all its checks pass")
        else: out[r["id"]] = (None, "not judged yet")
    return out


def table(verdicts, what, nexts=None):
    """3 columns in plain words (owner Sun Nov 15 2026 ~11:03 PM PST): reject reason, does it apply, next step to resolve it"""
    lines = [f"**Why benchmark papers get rejected, checked against: {what}**", "", "| 🧾 Reject reason | ⚠️ Does it apply? | 🛠️ Next step to resolve it |", "|---|---|---|"]
    n = 0
    for r in LIST["reasons"]:
        v, ev = verdicts.get(r["id"], (None, "not judged yet")); n += v == "FAIL"
        mark = {"FAIL": "❌ Yes: ", "PASS": "✅ No: ", "NA": "➖ Does not apply: "}.get(v, "➖ Not judged: ")
        step = "✅ Nothing now: keep it this way." if v == "PASS" else ("➖ None." if v == "NA" else "🔧 " + ((nexts or {}).get(r["id"]) or r.get("next_step", "")))
        lines.append(f"| {r['emoji']} {r['reason']} | {mark}{ev} | {step} |")
    lines += ["", f"🧒 {n} of {len(LIST['reasons'])} reject reasons apply. Each ❌ is something a reviewer can reject the paper for; the last column says what removes it."]
    return "\n".join(lines), n


def main(argv):
    global LIST
    if "--selftest" in argv: return selftest()
    if "--reasons" in argv:
        i = argv.index("--reasons"); LIST = json.load(open(argv[i + 1])); argv = argv[:i] + argv[i + 2:]
    elif profile_reasons(): LIST = json.load(open(profile_reasons()))
    if argv == ["--blank"]:
        print(table({}, "nothing yet (list only)")[0]); return 0
    if len(argv) == 2 and argv[0] == "--checklist":
        d = json.load(open(argv[1])); v = from_rows(d["rows"]); what = f"the paper pages reviewed (PDF compiled {d.get('pdf_compiled', 'date not given')})"; nexts = d.get("next")
    elif len(argv) == 2 and argv[0] == "--verdicts":
        d = json.load(open(argv[1])); v = {k: (x[0] if x[0] in ("PASS", "FAIL", "NA") else None, x[1]) for k, x in d["reasons"].items()}; what = d["what"]; nexts = d.get("next")
    else: print(__doc__); return 2
    txt, n = table(v, what, nexts)
    coded = sorted(set(CODED.findall("\n".join(l for l in txt.splitlines() if l.startswith("| ")))))
    if coded:
        print("REFUSED: the table would carry coded labels (" + ", ".join(coded[:8]) + "); the owner asked for plain words in three columns. "
              "Put plain words in the verdict texts, in reject_reasons.json (row_words, next_step) or in the checklist's 'next' texts.", file=sys.stderr)
        return 3
    print(txt)
    gaps = [r["id"] for r in LIST["reasons"] if v.get(r["id"], (None,))[0] is None]
    if gaps: print(f"\nMISSING VERDICT for {', '.join(gaps)}: judge each reason before the table goes to the owner.", file=sys.stderr); return 1
    return 0


def selftest():
    ok = 0; n = 0
    def case(name, good): 
        nonlocal ok, n; n += 1; ok += bool(good); print(f"{'ok  ' if good else 'FAIL'} {name}")
    ids = [r["id"] for r in LIST["reasons"]]; allrows = [k for r in LIST["reasons"] for k in r["rows"]]
    case("13 reasons, unique ids, each with rows, a plain name, a next step of at most 15 words and a source", len(ids) == 13 == len(set(ids)) and all(r["rows"] and r["src"] and r.get("reason") and 3 <= len(r.get("next_step", "").split()) <= 15 for r in LIST["reasons"]))
    case("no checklist row belongs to two reasons", len(allrows) == len(set(allrows)))
    case("every source id is listed with a link or a note", all(s in LIST["sources"] and (LIST["sources"][s].startswith("http") or s == "CALL") for r in LIST["reasons"] for s in r["src"]))
    sk = open(os.path.join(HERE, "checklist.md")).read()
    skrows = set(re.findall(r"^\| \S+ ([DLCBERXW]\d\d) ", sk, re.M))
    case(f"every checklist row of checklist.md is under a reason ({len(skrows)} rows)", skrows and skrows == set(allrows))
    v = from_rows({"D01": "PASS", "B04": "FAIL", "B03": "PASS"})
    case("one FAIL row makes its reason apply", v["J05"][0] == "FAIL" and v["J01"][0] == "PASS" and v["J02"][0] is None)
    case("every checklist row has plain words", all(k in LIST.get("row_words", {}) for k in allrows))
    t3, _ = table(from_rows({k: "FAIL" for k in allrows}), "selftest: every row failing")
    body = [l for l in t3.splitlines() if l.startswith("| ") and "---" not in l]
    case("the table has 3 columns and shows no checklist or reason code", all(len(l.strip("|").split("|")) == 3 for l in body) and not CODED.search("\n".join(body[1:])))
    case("no table cell is longer than 15 words", all(len(c.split()) <= 16 for l in body[1:] for c in l.strip("|").split("|")))
    import tempfile, io, contextlib
    tf = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump({"what": "selftest", "reasons": {i: ["FAIL", "fails rows D07 and L01"] for i in ids}}, tf); tf.close()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()): rc = main(["--verdicts", tf.name])
    os.unlink(tf.name); case("a verdict text that carries reviewer row codes is refused at print time (exit 3)", rc == 3)
    print(f"selftest {ok}/{n}"); return 0 if ok == n else 1


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
