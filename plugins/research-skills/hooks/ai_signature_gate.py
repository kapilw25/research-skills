#!/usr/bin/env python3
"""ai_signature_gate.py: hardcoded AI-signature detector (no skill, no agent). Standard-library Python only.

Owner Tue Dec 8 2026 ~4:50 AM PST, after the OpenReview TL;DR I handed over carried a semicolon: "add HARDCODE solution [no skill,
no agent] to detect AI signatures e.g - [";", "--"] anything else?", then "in research-skills [so that all repo get this
HARDCODED solution]". Shipped as a plugin hook (hooks/hooks.json), so every project with research-skills enabled runs it.

Two uses:
  Stop hook (--stop, wired in hooks.json): every copy-paste block (a ``` fence with no language, or text / md / markdown / plain /
      tex / latex) in the replies of the current turn is scanned; any signature below refuses the stop once with the hits (at
      most 2 refusals in 10 minutes per project, so it cannot loop). Code fences (bash, python, json ...) are skipped.
  Files (paths): LaTeX prose of each .tex and every file it \\input s (comments, math, table bodies, \\cite/\\ref/\\label arguments
      and number ranges stripped) or plain text of .md/.txt; prints every hit with file:line; exit 1 when any. --report-only
      prints and exits 0. A paper build calls it on each open draft's main .tex.
    python3 -I <plugin>/hooks/ai_signature_gate.py --selftest
"""
import json, os, re, sys, time

STATE = "/tmp/ai_signature_gate_" + re.sub(r"[^A-Za-z0-9]+", "-", os.getcwd()).strip("-") + ".json"   # one counter per project
MAX_BLOCKS, WINDOW_S = 2, 600

# --- the hardcoded list: (name, regex, why) ------------------------------------------------------------------------------
PUNCT = [
    ("semicolon", r";", "owner: ';' reads as machine-written; use a full stop or a comma"),
    ("double hyphen", r"(?<!-)--(?!-)", "owner: '--' (an en dash in LaTeX); write 'to' for ranges, a comma or colon otherwise"),
    ("triple hyphen", r"---", "an em dash in LaTeX"),
    ("em dash", "\u2014", "the best-known LLM tell"),
    ("en dash", "\u2013", "same as '--'"),
    ("ellipsis glyph", "\u2026", "a typed ellipsis character"),
    ("curly quote", "[\u201c\u201d\u2018\u2019]", "curly quotes pasted from a chat window"),
    ("exclamation", r"(?<![\\!])!(?=\s|$)", "excitement marks do not belong in a paper or a form answer"),
    ("arrow glyph", "[\u2192\u21d2\u2190]", "arrows in prose are a chat habit"),
]
OPENERS = r"(?:Moreover|Furthermore|Additionally|Notably|Importantly|Crucially|Interestingly|Overall|Ultimately|Indeed)"
WORDS = [
    r"\bdelv(?:e|es|ing)\b", r"\btapestr(?:y|ies)\b", r"\bpivotal\b", r"\bseamless(?:ly)?\b", r"\bunderscor(?:e|es|ing)\b",
    r"\bshowcas(?:e|es|ing)\b", r"\bmultifaceted\b", r"\bholistic\b", r"\bmeticulous(?:ly)?\b", r"\bintricate\b", r"\brealm\b",
    r"\bever[- ]evolving\b", r"\bgame[- ]chang(?:er|ing)\b", r"\bparadigm shift\b", r"\bgroundbreaking\b", r"\brevolutioni[sz]e\b",
    r"\bcutting[- ]edge\b", r"\btestament to\b", r"\bembark(?:s|ing)?\b", r"\bnavigat(?:e|ing) the\b", r"\bunlock(?:s|ing)?\b",
    r"\bharness(?:es|ing)?\b", r"\bit(?: is|'s) worth noting\b", r"\bin conclusion\b", r"\bat its core\b",
    r"\bplays? a (?:crucial|pivotal|key|vital) role\b", r"\bcrucial(?:ly)?\b", r"\bvital\b", r"\bfoster(?:s|ing)?\b",
    r"\belevat(?:e|es|ing)\b", r"\bnuanced?\b", r"\bdive (?:deep )?into\b", r"\bnot only\b[^.]{0,80}\bbut also\b", r"\blandscape\b",
    r"\bremarkabl(?:e|y)\b", r"\bleverag(?:e|es|ed|ing)\b", r"\brobustly\b", r"\bcomprehensive\b", r"\bstreamlin(?:e|ed|ing)\b",
    r"\bin today's\b", r"\bboasts?\b", r"\bpaves? the way\b", r"\bshed(?:s|ding)? light\b", r"\bmyriad\b", r"\bplethora\b",
    r"\bcommendable\b", r"\bnoteworthy\b", r"\bsynerg(?:y|ies|istic)\b", r"\bempower(?:s|ing)?\b", r"\bintricacies\b",
    r"\bfirst and foremost\b", r"\bin essence\b", r"\bkey takeaways?\b", r"\bresonat(?:e|es|ing)\b",
]
RULES = PUNCT + [("connector opener", r"(?:^|[.!?]\s+)" + OPENERS + r",", "stock LLM sentence opener")] + \
    [("stock word", w, "stock LLM vocabulary") for w in WORDS]
COMPILED = [(n, re.compile(rx, 0 if n != "stock word" else re.I), why) for n, rx, why in RULES]
PROSE_FENCES = {"", "text", "txt", "md", "markdown", "plain", "tex", "latex"}


def hits_in(text):
    """[(name, matched text, why, line number)] for every signature in plain text."""
    out = []
    for ln, line in enumerate(text.splitlines(), 1):
        for name, rx, why in COMPILED:
            for m in rx.finditer(line):
                out.append((name, m.group(0).strip(), why, ln))
    return out


def tex_prose(src):
    """LaTeX source to prose, line numbers kept: comments, math, reference arguments and number ranges blanked."""
    keep = lambda m: re.sub(r"[^\n]", " ", m.group(0))
    s = re.sub(r"(?<!\\)%.*", keep, src)
    # table bodies first (before \begin is blanked): cells and their '--' empty markers are not prose; captions stay prose
    s = re.sub(r"\\begin\{(tabular[x*]?|longtable)\}.*?\\end\{\1\}", keep, s, flags=re.S)
    s = re.sub(r"\$\$.*?\$\$|\\\[.*?\\\]|(?<!\\)\$.*?(?<!\\)\$", keep, s, flags=re.S)
    s = re.sub(r"\\(?:cite[a-z]*|[cC]?ref|autoref|eqref|label|input|include|includegraphics|url|href|bibliography\w*|usepackage"
               r"|documentclass|newcommand|renewcommand|providecommand|begin|end|setlength|externaldocument)\*?(?:\[[^\]]*\])*\{[^}]*\}",
               keep, s)
    s = re.sub(r"(\\[A-Za-z]+(?:\{\})?|[\d}])--(?=[\d\\])", r"\1  ", s)          # 0.252--0.274, \nLo--\nHi ranges
    s = re.sub(r"\\[;!]", "  ", s)                                                 # LaTeX spacing commands \; \!
    return s


def with_inputs(paths):
    """Each .tex plus every file it pulls in with \\input / \\include (recursively, once each)."""
    seen, todo = [], list(paths)
    while todo:
        p = todo.pop(0)
        if p in seen or not os.path.exists(p): continue
        seen.append(p)
        if p.endswith(".tex"):
            src = re.sub(r"(?<!\\)%.*", "", open(p, encoding="utf-8", errors="replace").read())
            for name in re.findall(r"\\(?:input|include)\{([^}]+)\}", src):
                q = os.path.normpath(os.path.join(os.path.dirname(p), name))
                todo.append(q if q.endswith(".tex") or os.path.exists(q) else q + ".tex")
    return seen


def scan_files(paths):
    out = []
    for p in with_inputs(paths):
        t = open(p, encoding="utf-8", errors="replace").read()
        for h in hits_in(tex_prose(t) if p.endswith(".tex") else t):
            out.append((p,) + h)
    return out


def fences(text):
    """Copy-paste blocks of a reply: fenced blocks whose language is prose (PROSE_FENCES)."""
    return [body for lang, body in re.findall(r"```([A-Za-z]*)[^\n]*\n(.*?)```", text or "", flags=re.S)
            if lang.lower() in PROSE_FENCES]


def turn_texts(transcript):
    """Assistant text blocks since the owner's last typed message."""
    rows = []
    try:
        for line in open(transcript, encoding="utf-8"):
            try: rows.append(json.loads(line))
            except ValueError: pass
    except OSError:
        return []
    out = []
    for r in reversed(rows):
        msg = r.get("message") or {}
        if r.get("type") == "user" and not r.get("isMeta"):
            c = msg.get("content")
            if isinstance(c, str) or (isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "text" for x in c)):
                break
        if r.get("type") == "assistant":
            for x in msg.get("content") or []:
                if isinstance(x, dict) and x.get("type") == "text": out.append(x.get("text", ""))
    return out[::-1]


def may_block():
    now = time.time()
    try: st = json.load(open(STATE))
    except (OSError, ValueError): st = {"blocks": []}
    st["blocks"] = [b for b in st.get("blocks", []) if now - b < WINDOW_S]
    if len(st["blocks"]) >= MAX_BLOCKS: return False
    st["blocks"].append(now); json.dump(st, open(STATE, "w")); return True


def stop():
    data = json.load(sys.stdin)
    if data.get("stop_hook_active"): return 0
    found = []
    for t in turn_texts(data.get("transcript_path", "")):
        for block in fences(t):
            found += hits_in(block)
    if not found or not may_block(): return 0
    lines = ", ".join(f"{n} {m!r}" for n, m, _, _ in found[:8])
    print(json.dumps({"decision": "block", "reason":
        f"ai_signature_gate: a copy-paste block holds AI signatures ({lines}). Rewrite those blocks without them "
        f"(full stops or commas for ';', 'to' for ranges) and resend."}))
    return 0


def selftest():
    cases = [
        ("TL;DR of Tue Dec 8 (real)", "We release DENSEWORLD-115k, dense Indian street video; adapting a video world model to it improves "
         "prediction", ["semicolon"]),
        ("clean TL;DR", "We release DENSEWORLD-115k, dense Indian street video, and show that adapting a video world model improves "
         "prediction.", []),
        ("LaTeX range and dash", None, ["double hyphen"]),
        ("stock words", "Moreover, we delve into a pivotal question.", ["connector opener", "stock word", "stock word"]),
        ("em dash and curly", "A result \u2014 \u201cbig\u201d.", ["em dash", "curly quote", "curly quote"]),
    ]
    ok = 0
    for name, text, want in cases:
        if text is None:
            src = "Kendall $\\tau$ 0.252--0.274 and \\nLo--\\nHi; the update -- gains.  % a comment; ignored\n"
            got = sorted(h[0] for h in hits_in(tex_prose(src)))
            want = sorted(["double hyphen", "semicolon"])
        else:
            got = sorted(h[0] for h in hits_in(text)); want = sorted(want)
        g = got == want; ok += g
        print(("ok   " if g else "FAIL ") + name + ("" if g else f": got {got}, want {want}"))
    reply = "Title\n```\nA clean title\n```\n```bash\nset -o pipefail; echo ok\n```\n```\nbad; text\n```"
    g = sum(len(hits_in(b)) for b in fences(reply)) == 1; ok += g
    print(("ok   " if g else "FAIL ") + "reply fences: prose block checked, bash block skipped")
    n = len(cases) + 1
    print(f"selftest {ok}/{n}"); return 0 if ok == n else 1


def main():
    a = sys.argv[1:]
    if "--selftest" in a: return selftest()
    if "--stop" in a: return stop()
    report = "--report-only" in a
    paths = [x for x in a if not x.startswith("--")]
    if not paths: print(__doc__); return 2
    found = scan_files(paths)
    for p, n, m, why, ln in found: print(f"{p}:{ln}: {n} {m!r} ({why})")
    counts = {}
    for f in found: counts[f[1]] = counts.get(f[1], 0) + 1
    summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])) or "none"
    print(f"{'PASS' if not found else ('REPORT' if report else 'FAIL')} ai_signature_gate: {len(found)} hits ({summary})")
    return 0 if (report or not found) else 1


if __name__ == "__main__":
    sys.exit(main())
