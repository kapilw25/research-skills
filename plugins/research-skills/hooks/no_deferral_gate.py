#!/usr/bin/env python3
"""no_deferral_gate: a final reply may not park work it could start now (hardcoded Stop hook, no skill, no agent).

Owner, Tue Dec 8 2026 ~7:30 PM PST, on an ETA table whose rows said "needs code" and a closing line "G15 is the job I build
next": "LAZY ALERT: whenever you say 'needs code' >> you must jump of building & [unit, integration, etc] testing code in
parallel not wait queued jobs to finish", and "HARDCODED solution - to not let go CLAUDE code go in similar LAZY mode".

Common practice (Claude Code hooks docs and community write-ups, checked Dec 8 2026): a Stop hook that returns
{"decision": "block", "reason": ...} keeps the session working and the reason says what is left; it exits early when
stop_hook_active is set and caps its refusals so it can never loop.

Rule, per line of the final reply (the text after the turn's last tool call; code fences and inline code are skipped):
  a line that parks work ("needs code", "not built yet", "I build X next", "later", "after the queue finishes", "for after
  the deadline", "follow-up", "deferred" ...) passes only when
    (a) it names an owner-only blocker on the same line (owner's go or pick, credential, login, licence, money, approval), or
    (b) it says the work is under way now (building now, in progress, started, launched, agent, testing) AND this turn
        really started work: an Agent call, an Edit/Write to a code or config file, or a Bash run of tests or a SANITY.
  Anything else refuses the stop once with the lines (at most 2 refusals in 10 minutes per project).

  python3 -I no_deferral_gate.py --stop        # Stop hook (reads the hook JSON on stdin)
  python3 -I no_deferral_gate.py --selftest    # cases from the Dec 8 2026 reply that triggered the order
  python3 -I no_deferral_gate.py FILE ...      # scan text files (exit 1 on hits)
"""
import json
import os
import re
import sys
import time

STATE = "/tmp/no_deferral_gate_" + re.sub(r"[^A-Za-z0-9]+", "-", os.getcwd()).strip("-") + ".json"
WINDOW_S, MAX_BLOCKS = 600, 2

DEFER = re.compile(r"""(
    \bneeds?\s+(?:new\s+|more\s+|its\s+own\s+|the\s+)?(?:code|coding|configs?|a\s+(?:one-stage\s+)?config|a\s+script|an?\s+implementation|implementing|building)\b
  | \bcode\s+first\b
  | \bnot\s+(?:yet\s+)?(?:built|implemented|written|coded|wired)\b
  | \b(?:yet\s+)?to\s+be\s+(?:built|implemented|written|coded)\b
  | \b(?:I|we)\s*(?:'ll|\s+will|\s+can|\s+could|\s+should)?\s+(?:build|write|implement|code|add|fix|test|wire)\b[^.\n|]{0,60}\b(?:next|later|afterwards|tomorrow)\b
  | \bthe\s+(?:job|task|thing|one)\s+I\s+(?:build|write|do|start)\s+next\b
  | \bnext\s+(?:turn|session)\b
  | \bin\s+a\s+(?:later|future|follow-?up)\s+(?:turn|session|pass|step|PR|commit)\b
  | \bfollow-?up\s+(?:turn|task|PR|work)\b
  | \b(?:after|once|when)\s+(?:the\s+)?(?:queue|queued\s+jobs?|current\s+(?:jobs?|runs?)|GPU|box|training|runs?)\s+(?:is\s+|are\s+)?(?:finish(?:es|ed)?|done|free|frees|idle|clears?)\b
  | \bfor\s+after\s+the\s+deadline\b
  | \b(?:left|parked|saved|kept)\s+for\s+later\b
  | \b(?:deferred|postponed?)\b
  | \blater\s+(?:today|tonight|this\s+week)\b
)""", re.I | re.X)
NOW = re.compile(r"\b(?:now|in\s+progress|under\s+way|underway|started|launched|running|building|testing|being\s+(?:built|tested)|agents?|builders?)\b", re.I)
BLOCKER = re.compile(r"\b(?:owner(?:'s)?\s+(?:go|pick|call|decision|approval|ok)|your\s+(?:go|pick|call|decision|approval|ok)|credentials?|log-?in|"
                     r"licen[cs]e|money|budget|payment|approval|after\s+ICML|blocked\s+by)\b", re.I)
CLAIM = re.compile(r"\b(?:being\s+(?:built|tested)|building\s+(?:it\s+|them\s+)?now|(?:built|tested)\s+now)\b", re.I)   # says work runs
CODE_FILE = re.compile(r"\.(?:py|sh|ya?ml|json|js|ts|toml|cfg|ini)$")
TEST_RUN = re.compile(r"\b(?:pytest|unittest|--selftest|--SANITY|py_compile|ruff\s+check|shellcheck|test_[A-Za-z0-9_]+\.py)\b")


def strip_code(text):
    text = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    return re.sub(r"`[^`\n]*`", " ", text)


def read_turn(transcript):
    """(final reply texts, tool calls) since the owner's last typed message."""
    rows = []
    try:
        for line in open(transcript, encoding="utf-8"):
            try: rows.append(json.loads(line))
            except ValueError: pass
    except OSError:
        return [], []
    start = 0
    for i in range(len(rows) - 1, -1, -1):
        r = rows[i]; msg = r.get("message") or {}
        if r.get("type") == "user" and not r.get("isMeta"):
            c = msg.get("content")
            if isinstance(c, str) or (isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "text" for x in c)):
                start = i + 1; break
    tools, final = [], []
    for r in rows[start:]:
        if r.get("type") != "assistant": continue
        for x in (r.get("message") or {}).get("content") or []:
            if not isinstance(x, dict): continue
            if x.get("type") == "tool_use":
                tools.append((x.get("name", ""), x.get("input") or {})); final = []
            elif x.get("type") == "text":
                final.append(x.get("text", ""))
    return final, tools


def work_started(tools):
    for name, inp in tools:
        if name in ("Agent", "Task", "Workflow"): return True
        if name in ("Edit", "Write", "NotebookEdit") and CODE_FILE.search(str(inp.get("file_path", ""))): return True
        if name == "Bash" and TEST_RUN.search(str(inp.get("command", ""))): return True
    return False


def hits_in(text, started):
    out = []
    for ln in strip_code(text).splitlines():
        m = DEFER.search(ln)
        if not m and not started and CLAIM.search(ln):
            out.append((CLAIM.search(ln).group(0) + " (claimed, no work started this turn)", ln.strip()[:140])); continue
        if not m or BLOCKER.search(ln): continue
        if started and NOW.search(ln): continue
        out.append((m.group(0).strip(), ln.strip()[:140]))
    return out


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
    final, tools = read_turn(data.get("transcript_path", ""))
    found = hits_in("\n".join(final), work_started(tools))
    if not found or not may_block(): return 0
    lines = "; ".join(f"{p!r} in: {ln}" for p, ln in found[:6])
    print(json.dumps({"decision": "block", "reason":
        f"no_deferral_gate: the reply parks work it could start now ({lines}). Start it in this turn: spawn builders in "
        f"parallel with the Agent tool, write the code with Edit/Write and run its unit and integration tests (CPU here, "
        f"the smallest SANITY on the GPU box), without waiting for queued jobs. A line may only wait on an owner-only "
        f"blocker (owner's go, credential, licence, money), named on that line. Then reply again."}))
    return 0


def selftest():
    agent = [("Agent", {"description": "Build and test G15"})]
    todo_edit = [("Edit", {"file_path": "/w/overleaf/TODOs.md"})]
    tests = [("Bash", {"command": "python -m pytest tests/test_g15_dispersion.py"})]
    real_row = "| G15 | 🩹 RAW plus the dispersion fix, seeds 1 to 3 | 🧪 📐 | 🔴 needs code | ~10:50 | ~24:20 |"
    real_close = "The training lane goes idle at ~10:50 unless G15's code is ready, so I build G15 next."
    cases = [
        ("Dec 8 ETA row and closing line, no work started (real)", real_row + "\n" + real_close, todo_edit, 2),
        ("Dec 8 rows G10 and G16 (real)", "| G10 | 🧱 Unstaged RAW control | 🧪 | 🔴 needs a one-stage config | ~22:50 | ~36:20 |\n"
         "| G16 | 🚗 Forecasting head | 🏆 | 🔴 needs code, waits for G15 | ~24:20 | ~28:20 |", [], 2),
        ("same row, building now, agent spawned", "| G15 | 🩹 RAW plus the fix | 🛠️ code being built and tested now (agent) | ~10:50 |", agent, 0),
        ("building-now claim with no work in the turn", "| G15 | 🩹 RAW plus the fix | 🛠️ code being built now | ~10:50 |", todo_edit, 1),
        ("owner-only blocker named", "G4 waits for the owner's go (money), configs are tested.", [], 0),
        ("after-ICML row", "| G5 | CaSSLe and EWC | deferred after ICML |", [], 0),
        ("Continual reply of Dec 8 (real)", "The other 8 tables are a fix for after the deadline.", [], 1),
        ("clean status line", "RAW seed 4 is in stage 2, done in ~3:10.", tests, 0),
        ("deferral inside code fence ignored", "Queue:\n```bash\n# later: add G10\n```\nAll jobs queued.", [], 0),
    ]
    ok = 0
    for name, text, tools, want in cases:
        got = len(hits_in(text, work_started(tools)))
        g = got == want; ok += g
        print(("ok   " if g else "FAIL ") + name + ("" if g else f": got {got} hits, want {want}"))
    g = work_started(tests) and work_started(agent) and not work_started(todo_edit); ok += g
    print(("ok   " if g else "FAIL ") + "work evidence: tests and agents count, a TODOs.md edit does not")
    n = len(cases) + 1
    print(f"selftest {ok}/{n}"); return 0 if ok == n else 1


def main():
    a = sys.argv[1:]
    if "--selftest" in a: return selftest()
    if "--stop" in a: return stop()
    paths = [x for x in a if not x.startswith("--")]
    if not paths: print(__doc__); return 2
    found = []
    for p in paths:
        for pat, ln in hits_in(open(p, encoding="utf-8").read(), False): found.append(p); print(f"{p}: {pat!r} in: {ln}")
    print(f"{'FAIL' if found else 'PASS'} no_deferral_gate: {len(found)} hits")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
