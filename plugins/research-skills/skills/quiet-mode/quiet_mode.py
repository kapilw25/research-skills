#!/usr/bin/env python3
"""quiet_mode.py: the owner's quiet-mode switch, held in code (owner Sun Dec 6 2026 ~7:40 PM PST: "create and install SKILL for following
'quite-mode' ON or OFF toggle: quite mode on / do not POLLUT this chat, with your robtotic updates unless asked / answer in max1 line").

  --prompt   UserPromptSubmit hook. A prompt whose first line starts with "quiet mode on" or "quiet mode off" (the typo "quite" too), or a
             prompt of 80 characters or less that says it, turns the switch on or off for that project. While on, every prompt gets a reminder
             in context: final reply 1 line or up to 5 short bullets, no mid-turn status updates unless the owner asked.
  --stop     Stop hook. While on, the final reply may hold only bullets of at most 15 words, compiled markdown table rows, fenced code
             blocks (text to copy and paste, not counted) and short headings; a paragraph line, a longer bullet or more than 5 bullets is
             refused (exit 2) with the lines at fault, at most 2 times in 10 minutes so a refusal can never loop. Owner, Sat Dec 26 2026:
             "always,... always AVOID PARAGRAPHS / always answer in BULLET LINEs, with max15 words per bullet line / use colorful and
             copy-paste, etc formatted text for ADHD support / use compiled [not ASCII table] as we are on claude code desktop app" (after
             Wed Dec 23 "Always answer in bullet lines" and Thu Dec 24 "Up to 5 bullets"). The owner's own request for detail ("list",
             "table", "explain", "details", "full", "show me", "step by step") lifts the 5-bullet cap for that turn, never the other rules.
  --status   print on or off for the current folder.
  --selftest
State: ~/.claude/quiet-mode/state/<project key>.json (outside the plugin folder, so a plugin update keeps the switch); the key is the
session's working folder, so each project has its own switch. Part of the research-skills plugin: its hooks/hooks.json wires --prompt
and --stop into every session that has the plugin enabled.
"""
import json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(os.path.expanduser("~"), ".claude", "quiet-mode", "state")
MAX_BULLETS, MAX_WORDS, MAX_HEAD_WORDS, MAX_BLOCKS, WINDOW_S = 5, 15, 8, 2, 600
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+\S")
TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")                                         # a compiled markdown table row (desktop app)
HEADING = re.compile(r"^\s*#{1,6}\s+\S")
FENCE = re.compile(r"^\s*(```|~~~)")
LINK = re.compile(r"\]\([^)]*\)|https?://\S+")                                    # a link's address is not text the owner reads
TOGGLE = re.compile(r"\bqui?e?te?\s+mode\s*(?:is\s+)?(on|off)\b", re.I)          # quiet / quite mode on|off
ASKED = re.compile(r"\b(list|table|explain|details?|full|show me|step by step|elaborate|why not)\b", re.I)


def key(cwd):
    return re.sub(r"[^A-Za-z0-9]+", "-", os.path.realpath(cwd or os.getcwd())).strip("-") or "root"


def flag_path(cwd): return os.path.join(STATE_DIR, key(cwd) + ".json")


def is_on(cwd): return os.path.exists(flag_path(cwd))


def toggle_from(prompt):
    """'on', 'off' or None: only the first line, or a short prompt, may toggle (a long message that quotes the words does not)"""
    p = (prompt or "").strip()
    first = p.splitlines()[0].strip() if p else ""
    m = re.match(r"^\W*" + TOGGLE.pattern, first, re.I) or (len(p) <= 80 and TOGGLE.search(p))
    return m.group(1).lower() if m else None


def set_state(cwd, on, prompt=""):
    os.makedirs(STATE_DIR, exist_ok=True)
    if on: json.dump({"on_since": time.strftime("%Y-%m-%d %H:%M:%S %z"), "prompt": prompt[:200], "cwd": cwd}, open(flag_path(cwd), "w"))
    elif os.path.exists(flag_path(cwd)): os.remove(flag_path(cwd))


def turn(path):
    """the current turn of the transcript: (owner prompt text, [assistant text blocks in order])"""
    prompt, texts = "", []
    for line in open(path, errors="replace"):
        try: e = json.loads(line)
        except ValueError: continue
        if e.get("isSidechain") or e.get("isMeta"): continue   # skill loads and hook feedback are meta, not the owner
        c = (e.get("message") or {}).get("content")
        if e.get("type") == "user" and not e.get("toolUseResult"):
            t = c if isinstance(c, str) else " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text") if isinstance(c, list) else ""
            if t.strip() and not t.lstrip().startswith(("<system-reminder", "<task-notification", "Stop hook feedback", "[Request interrupted")):
                prompt, texts = t, []
        elif e.get("type") == "assistant" and isinstance(c, list):
            texts += [b["text"] for b in c if isinstance(b, dict) and b.get("type") == "text" and b.get("text", "").strip()]
    return prompt, texts


def words(line):
    """words a reader reads: a link's address, the bullet mark and emoji do not count, a `code span` counts as one"""
    s = LINK.sub("]", line)
    s = re.sub(r"`[^`]*`", " code ", re.sub(r"^\s*(?:[-*•]|\d+[.)]|#{1,6})\s+", "", s))
    return sum(1 for w in s.split() if re.search(r"[A-Za-z0-9]", w))


def faults(final, asked):
    """the lines that break the ADHD reading rules: paragraphs, long bullets, too many bullets (code blocks are exempt)"""
    bad, n_bul, code = [], 0, False
    for l in (final or "").splitlines():
        if FENCE.match(l): code = not code; continue
        if code or not l.strip() or TABLE_ROW.match(l): continue
        if HEADING.match(l):
            if words(l) > MAX_HEAD_WORDS: bad.append(f"heading over {MAX_HEAD_WORDS} words: {l.strip()[:60]}")
        elif BULLET.match(l):
            n_bul += 1
            if words(l) > MAX_WORDS: bad.append(f"bullet of {words(l)} words: {l.strip()[:60]}")
        else:
            bad.append(f"paragraph line: {l.strip()[:60]}")
    if n_bul > MAX_BULLETS and not asked: bad.append(f"{n_bul} bullets, the cap is {MAX_BULLETS}")
    return bad


def refusal(final, prompt, on, n_updates=0):
    if not on: return ""
    bad = faults(final, bool(ASKED.search(prompt or "")))
    if not bad: return ""
    extra = f" This turn also sent {n_updates} status update(s) before the answer; quiet mode wants none unless asked." if n_updates else ""
    return ("quiet_mode: quiet mode is ON and this reply breaks the owner's reading rules (Sat Dec 26 2026: \"always AVOID PARAGRAPHS\", "
            f"\"BULLET LINEs, with max15 words per bullet line\", ADHD support): {'; '.join(bad[:3])}. Reply again with up to {MAX_BULLETS} bullets "
            f"of at most {MAX_WORDS} words, the answer first, one fact each with an emoji marker; text to copy goes in a fenced code block, "
            "comparisons in a compiled markdown table; a decision goes on AskUserQuestion buttons, never in text." + extra)


def stop(data):
    cwd = data.get("cwd") or os.getcwd()
    path = data.get("transcript_path")
    if not path or not is_on(cwd): return 0
    prompt, texts = turn(path)
    if not texts: return 0
    msg = refusal(texts[-1], prompt, True, max(0, len(texts) - 1))
    if not msg: return 0
    st_f = os.path.join(STATE_DIR, key(cwd) + ".blocks.json")
    try: st = [x for x in json.load(open(st_f)) if time.time() - x < WINDOW_S]
    except Exception: st = []
    if len(st) >= MAX_BLOCKS: return 0
    st.append(time.time()); json.dump(st, open(st_f, "w"))
    print(msg, file=sys.stderr); return 2


def prompt_hook(data):
    cwd = data.get("cwd") or os.getcwd(); p = data.get("prompt") or ""
    t = toggle_from(p)
    if t: set_state(cwd, t == "on", p)
    if is_on(cwd):
        note = ("Quiet mode is ON for this project (owner: \"do not POLLUT this chat with your robotic updates unless asked\"). Send no mid-turn status updates unless the owner asked for them. "
                "ADHD reading rules (owner Sat Dec 26 2026): no paragraphs ever; the final reply is up to 5 bullets of at most 15 words, the answer first, "
                "one fact each, an emoji marker at the start (done, failed, risk, you do, link), the key word in bold; text to copy and paste goes in its own "
                "fenced code block; comparisons go in a compiled markdown table, never an ASCII box table; steps are numbered. Only what changed or what the "
                "owner must decide. Decisions go on AskUserQuestion buttons. The owner turns it off with \"quiet mode off\".")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}))
    elif t == "off":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": "Quiet mode is OFF for this project (owner)."}}))
    return 0


def selftest():
    import tempfile
    global STATE_DIR
    STATE_DIR = tempfile.mkdtemp(prefix="quiet_")
    cwd = "/tmp/proj_x"
    tr = os.path.join(STATE_DIR, "t.jsonl")
    def write(prompt, texts):
        rows = [{"type": "user", "message": {"content": prompt}}] + [{"type": "assistant", "message": {"content": [{"type": "text", "text": t}]}} for t in texts]
        open(tr, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    long_reply = "I've built the prompt.\n- Step 4 prices rows.\n- Hours are measured.\nThe two GPU decisions are still open."
    cases = []
    cases.append(("'quite mode on' (the owner's typo) turns it on", toggle_from("quite mode on"), "on"))
    cases.append(("'quiet mode off' turns it off", toggle_from("quiet mode off"), "off"))
    cases.append(("the owner's real 7:40 PM message (first line asks for a skill, quotes the words later) does not toggle",
                  toggle_from("<!-- reply 1 -->\n> The two GPU decisions...\nwhy are you NOT invoking BUTTONs ?\ncreate and install SKILL\n\"\"\"\nquite mode on\n\"\"\""), None))
    set_state(cwd, True, "quite mode on")
    write("check the deadlines page", [long_reply])
    cases.append(("a 4-line reply is refused while on", stop({"cwd": cwd, "transcript_path": tr}), 2))
    write("check the deadlines page", ["- ✅ Page **updated**, version 1796613746-f983."])
    cases.append(("a 1-bullet reply passes", stop({"cwd": cwd, "transcript_path": tr}), 0))
    cases.append(("a 1-line sentence that is not a bullet is refused (no paragraphs)", bool(refusal("Page updated, version 1796613746-f983.", "check", True)), True))
    write("check the deadlines page", ["- Page updated.\n- [The commit](https://github.com/" + "x" * 300 + ")\n- You: rent the box by Mon Dec 28."])
    cases.append(("3 short bullets pass, a long link address does not count", stop({"cwd": cwd, "transcript_path": tr}), 0))
    cases.append(("6 bullets are refused", bool(refusal("\n".join(["- one fact"] * 6), "check", True)), True))
    cases.append(("a bullet that is a paragraph is refused", bool(refusal("- one fact\n- " + "word " * 60, "check", True)), True))
    cases.append(("a bullet of 15 words passes, 16 are refused",
                  (bool(refusal("- " + "word " * 15, "check", True)), bool(refusal("- " + "word " * 16, "check", True))), (False, True)))
    table_code = ("- ✅ Copy the prompt below into each window.\n\n| Window | Do |\n|---|---|\n| claude_ICWM | paste it |\n\n"
                  "```\n" + "a long prompt with many words to copy and paste " * 10 + "\n```")
    cases.append(("a compiled table and a fenced code block pass (code is not counted)", bool(refusal(table_code, "check", True)), False))
    cases.append(("a short heading passes, a long one is refused",
                  (bool(refusal("### Done\n- ✅ one fact", "check", True)), bool(refusal("### " + "word " * 9 + "\n- one fact", "check", True))), (False, True)))
    write("explain the Step 4 changes in a table", ["\n".join(["- one fact here"] * 8)])
    cases.append(("the owner asked to explain: 8 short bullets pass", stop({"cwd": cwd, "transcript_path": tr}), 0))
    write("explain the Step 4 changes in a table", [long_reply])
    cases.append(("the owner asked to explain: paragraph lines are still refused", stop({"cwd": cwd, "transcript_path": tr}), 2))
    write("check", [long_reply])
    stop({"cwd": cwd, "transcript_path": tr})
    cases.append(("a third refusal inside 10 minutes is not sent (no loop)", stop({"cwd": cwd, "transcript_path": tr}), 0))
    set_state(cwd, False)
    write("check the deadlines page", [long_reply])
    cases.append(("off: a long reply passes", stop({"cwd": "/tmp/proj_y", "transcript_path": tr}), 0))
    ok = sum(g == w for _, g, w in cases)
    for n, g, w in cases: print(f"{'ok  ' if g == w else 'FAIL'} {n}: {g!r}")
    print(f"selftest {ok}/{len(cases)}"); return ok == len(cases)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--selftest"]: sys.exit(0 if selftest() else 1)
    if a == ["--status"]: print("on" if is_on(os.getcwd()) else "off"); sys.exit(0)
    try: data = json.load(sys.stdin) or {}
    except Exception: data = {}
    try: sys.exit(stop(data) if a == ["--stop"] else prompt_hook(data) if a == ["--prompt"] else 0)
    except SystemExit: raise
    except Exception: sys.exit(0)
