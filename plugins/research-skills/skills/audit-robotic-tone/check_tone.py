"""Flag robotic, engineering-report and negatively framed sentences in a paper or a post, one row per sentence. CPU.
    python3 check_tone.py <venue>/0_main.tex [--all] [--max-abstract-numbers 3] [--profile P]
    python3 check_tone.py post.txt          # a social post or any .txt/.md: the whole text is read as the abstract
    python3 check_tone.py --selftest
The project's words live in its profile, .claude/skill-profiles/audit-robotic-tone.md (a ```json block, found by walking up from the
.tex and from the working directory), never in this file. Keys, all optional; unknown keys are refused:
  engineering_add / engineering_drop   operations jargon of this codebase / words that are research words here
  hedges_add                           extra hedge phrases
  model_names_add                      regexes for names or ids whose digits are not numbers (model versions, dataset names, task ids)
  max_abstract_numbers                 how many numbers the abstract may carry (default 3)
  macro_roots                          folders, relative to the .tex folder, that \\input paths resolve from (default [".", ".."])
  ignore_macros                        macro names that carry no number (not reported as unfilled)
  failure_add / credit_add             extra regexes for a shortfall / for crediting it to the work (negative framing)"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SKILL = "audit-robotic-tone"
PROFILE_KEYS = {"engineering_add", "engineering_drop", "hedges_add", "model_names_add", "macro_roots", "ignore_macros", "max_abstract_numbers",
                "failure_add", "credit_add"}
HEDGES = ["not separable", "no resolved", "resolved", "at most", "slightly", "barely", "each interval", "including zero",
          "detectably", "limited", "not yet", "rarely", "weak", "unresolved", "no detectable", "does not move",
          "cannot be checked", "not confirmed", "descriptive", "uncorrected"]
ENGINEERING = ["first turn", "merged", "loading", "loads", "checkpoint", "pipeline", "heuristic", "macro", "registry",
               "harness", "logged", "log", "wrapper", "cache", "parity", "rerun", "re-run", "config", "script"]
FINDING_VERBS = r"\b(we (show|find|found|reveal|discover|demonstrate|observe)|turns out|surpris|strikingly|only two|only one|carries the score|drives the score)\b"
IMPLICATION = r"\b(so |argues|suggests|means|matters|implies|implication|calls for|should|must|we need|which argues|point to|needs)\b"
MODEL_NAMES = [r"[A-Za-z]+[-]?\d+(?:\.\d+)?(?:-[\w.]+)+", r"[A-Z][A-Za-z]*\d+(?:\.\d+)?-\d+B[\w-]*"]
REFS = r"\((?:[^()]*et al\.[^()]*|[^()]*\b(19|20)\d\d[a-z]?)\)|(?:Section|Table|Figure|Fig\.|Eq\.)~?\s*\d+[a-z]?"
# Negative framing (owner, Mon Dec 14 2026: "how 'refuses 96% of safe requests.' shows that our research work is GOOD?"): a sentence
# that states a shortfall and never credits it to the work reads as "our model fails", not "our checks caught it".
FAILURE = [r"fail(s|ed|ure|ures)?", r"collaps\w*", r"over-?refus\w*", r"refus\w* (\d+% of )?(the )?(safe|benign|harmless)",
           r"misleading", r"spurious", r"vanish\w*", r"worse", r"wrong", r"broken", r"no switch", r"loses",
           r"only (\d|one|two|three|a few|a small)"]
CREDIT = [r"we (also |further |then |now )?(show|find|found|reveal|catch|caught|detect|expose|prove|demonstrate|trace|observe)\w*", r"our (\w+ )?(checks?|audit|tests?|method|analysis|benchmark)",
          r"reveal(s|ed)", r"expose(s|d)", r"catch(es)?", r"caught", r"detect(s|ed)?", r"uncover(s|ed)?", r"shows? that"]
LATEX_WORDS = {"textbf", "emph", "textit", "text", "mbox", "cite", "citep", "citet", "ref", "the", "numexpr", "relax"}


def find_profile(starts):
    """The project's profile for this skill: the nearest .claude/skill-profiles/<skill>.md above any start path."""
    for start in starts:
        for d in [start.resolve(), *start.resolve().parents]:
            p = d / ".claude" / "skill-profiles" / f"{SKILL}.md"
            if p.exists():
                return p
    return None


def load_profile(path):
    if path is None:
        return {}
    m = re.search(r"```json\s*\n(.*?)\n```", path.read_text(), re.DOTALL)
    if not m:
        sys.exit(f"FATAL: {path} has no ```json block")
    d = json.loads(m.group(1))
    bad = set(d) - PROFILE_KEYS
    if bad:
        sys.exit(f"FATAL: {path} has unknown keys {sorted(bad)}; allowed {sorted(PROFILE_KEYS)}")
    return d


def numbers(s, names_re):
    s = re.sub(REFS, " ", re.sub(names_re, " ", s))
    return re.findall(r"(?<![\w.])[+\-−]?\d+(?:[.,]\d+)*%?", s)


def signals(s, in_abstract, cfg):
    out = []
    n = len(numbers(s, cfg["names_re"]))
    if n >= (2 if in_abstract else 3):
        out.append(f"number dump ({n} numbers)")
    if re.search(r"\[[^\]]*\d[^\]]*,\s*[^\]]*\d[^\]]*\]|\d\s*%\s*interval|95\\?%|\(\s*[+\-−]?\d[\d.]*\s*(to|,)\s*[+\-−]?\d", s):
        out.append("interval in prose")
    if s.count("(") >= 2:
        out.append(f"parenthesis stack ({s.count('(')})")
    w = len(s.split())
    if w > 35:
        out.append(f"too long ({w} words)")
    if s.count(";") >= 2:
        out.append(f"semicolon chain ({s.count(';')})")
    low = s.lower()
    h = [x for x in cfg["hedges"] if x in low]
    if len(h) >= 2:
        out.append("hedge stack (" + ", ".join(h[:3]) + ")")
    e = [x for x in cfg["engineering"] if re.search(r"\b" + re.escape(x) + r"\b", low)]
    if len(e) >= 2:
        out.append("engineering words (" + ", ".join(e[:3]) + ")")
    ac = set(re.findall(r"\b[A-Z]{2,}[A-Za-z0-9-]*\b", s))
    if len(ac) >= 4:
        out.append(f"acronym soup ({len(ac)})")
    if s.count(":") >= 2:
        out.append("telegraph style (colons)")
    neg = negative(s, cfg)
    if neg:
        out.append("negative framing (" + ", ".join(neg[:2]) + "): credit the shortfall to the finding")
    return out


def negative(s, cfg):
    """The shortfall words of a sentence that never credits them to the work (we show, our checks, reveals ...); [] otherwise."""
    if re.search(r"\b(" + "|".join(cfg["credit"]) + r")\b", s, re.IGNORECASE):
        return []
    return [m.group(0) for m in re.finditer(r"\b(" + "|".join(cfg["failure"]) + r")\b", s, re.IGNORECASE)]


def post_text(path):
    """A post or note read as one abstract. Dropped: links, hashtag lines, @handle and co-author lines, the announcement line that
    ends in "!" and lines under 8 words (sign-offs such as "See you in Montreal, Feb 16-17"). A kept line without end punctuation
    (a title, a bullet) is closed with a full stop so it stays its own sentence."""
    out = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip().lstrip("•-*· ").strip()
        if (not line or "http" in line or line.startswith("#") or re.search(r"(^|\s)@\w|co-?authors?\b", line, re.IGNORECASE)
                or line.endswith("!") or len(line.split()) < 8):
            continue
        out.append(line if line[-1] in ".!?:" else line + ".")
    return " ".join(out)


def sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z“\"(]|[^\x00-\x7F])", text) if len(x.split()) >= 5]


def macros(tex_path, roots):
    """Every \\newcommand / \\providecommand / \\renewcommand reachable through \\input from the main file; paths resolve from each
    root (the profile's macro_roots, like TEXINPUTS in the project's build)."""
    defs, seen, todo = {}, set(), [tex_path]
    while todo:
        f = todo.pop()
        if f in seen or not f.exists():
            continue
        seen.add(f)
        text = f.read_text(errors="replace")
        for name, val in re.findall(r"\\(?:newcommand|providecommand|renewcommand)\{?\\(\w+)\}?\{((?:[^{}]|\{[^{}]*\})*)\}", text):
            if val:
                defs[name] = val
        for m in re.findall(r"\\input\{([^}]+)\}", text):
            rel = m if m.endswith(".tex") else m + ".tex"
            for r in roots:
                todo.append((r / rel).resolve())
    return defs


def detex(s, defs):
    s = re.sub(r"(?<!\\)%.*", "", s)
    for _ in range(3):
        s = re.sub(r"\\(\w+)\{\}", lambda m: defs.get(m.group(1), m.group(0)), s)
        s = re.sub(r"\\(\w+)(?![\w{])", lambda m: defs.get(m.group(1), m.group(0)), s)
    s = re.sub(r"\\(mbox|textbf|emph|textit|text)\{([^}]*)\}", r"\2", s)
    s = re.sub(r"\\cite\w*\{[^}]*\}", "(cite)", s)
    s = re.sub(r"~?\\ref\{[^}]*\}", " N", s)
    s = s.replace("$-$", "-").replace("\\%", "%").replace("``", '"').replace("''", '"').replace("~", " ")
    s = re.sub(r"\$([^$]*)\$", r"\1", s)
    return re.sub(r"\\[a-zA-Z]+", "", s).replace("{", "").replace("}", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tex", type=Path, nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--all", action="store_true", help="also scan the body from the built PDF next to the .tex")
    ap.add_argument("--max-abstract-numbers", type=int, default=None, help="default: the profile's max_abstract_numbers, else 3")
    ap.add_argument("--profile", type=Path, help="default: nearest .claude/skill-profiles/audit-robotic-tone.md")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.tex is None:
        ap.error("give a .tex, .txt or .md file, or --selftest")
    ppath = a.profile or find_profile([a.tex.parent, Path.cwd()])
    prof = load_profile(ppath)
    drop = {w.lower() for w in prof.get("engineering_drop", [])}
    cfg = {"engineering": [w for w in ENGINEERING if w not in drop] + [w.lower() for w in prof.get("engineering_add", [])],
           "hedges": HEDGES + [w.lower() for w in prof.get("hedges_add", [])],
           "names_re": "|".join(MODEL_NAMES + prof.get("model_names_add", [])),
           "failure": FAILURE + prof.get("failure_add", []), "credit": CREDIT + prof.get("credit_add", [])}
    roots = [(a.tex.parent / r) for r in prof.get("macro_roots", [".", ".."])]
    print(f"profile: {ppath if ppath else 'none (generic word lists)'}")
    if a.tex.suffix != ".tex":
        if a.all:
            sys.exit("FATAL: --all needs a .tex with its built PDF")
        abstract = sentences(post_text(a.tex))
    else:
        src = a.tex.read_text()
        m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", src, re.DOTALL)
        if not m:
            sys.exit(f"FATAL: no abstract in {a.tex}")
        raw = m.group(1)
        defs = macros(a.tex, roots)
        skip = LATEX_WORDS | set(prof.get("ignore_macros", []))
        unfilled = sorted({x for x in re.findall(r"\\([a-zA-Z]+)", re.sub(r"(?<!\\)%.*", "", raw)) if x not in defs and x not in skip})
        if unfilled:
            print(f"NOTE: macros not found, their numbers are not counted: {', '.join(unfilled[:8])}")
        abstract = sentences(detex(raw, defs))
    if not abstract:
        sys.exit(f"FATAL: no sentence of 5+ words in {a.tex}")
    if a.max_abstract_numbers is None: a.max_abstract_numbers = int(prof.get("max_abstract_numbers", 3))
    rows, verdicts = [], []
    total_nums = sum(len(numbers(s, cfg["names_re"])) for s in abstract)
    if total_nums > a.max_abstract_numbers:
        verdicts.append(f"abstract carries {total_nums} numbers (max {a.max_abstract_numbers}): keep the 2-3 that carry the claim, move the rest to the body")
    if numbers(abstract[0], cfg["names_re"]) or len(set(re.findall(r"\b[A-Z]{2,}\w*\b", abstract[0]))) >= 2:
        verdicts.append("sentence 1 is a spec, not a problem: open with why a reader should care")
    if not re.search(FINDING_VERBS, " ".join(abstract[:3]), re.IGNORECASE):
        verdicts.append("no finding stated as a finding in sentences 1-3 (we show / we find / surprisingly / only ...)")
    if numbers(abstract[-1], cfg["names_re"]) and not re.search(IMPLICATION, abstract[-1], re.IGNORECASE):
        verdicts.append("last sentence ends on a number, not on why it matters")
    if negative(abstract[-1], cfg):
        verdicts.append("last sentence ends on a shortfall: end on what the finding makes possible")
    hedges = sum(len([x for x in cfg["hedges"] if x in s.lower()]) for s in abstract)
    if hedges >= 4:
        verdicts.append(f"abstract hedges {hedges} times: state the claim once, put the caveats in the body")
    for i, s in enumerate(abstract, 1):
        sig = signals(s, True, cfg)
        if sig:
            rows.append((f"abstract s{i}", sig, s))
    body_n = 0
    if a.all:
        pdf = a.tex.with_suffix(".pdf")
        if not pdf.exists():
            sys.exit(f"FATAL: --all needs the built PDF {pdf}")
        txt = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
        txt = txt.split("\nReferences\n")[0]
        if "Introduction\n" in txt:
            txt = txt[txt.index("Introduction\n"):]
        txt = re.sub(r"-\n(?=[a-z])", "", txt)
        paras = [p for p in re.split(r"\n\s*\n", txt) if len(p.split()) >= 25]
        start = next((i for i, p in enumerate(paras) if "Introduction" in p[:40]), 0)
        for p in paras[start:]:
            for s in sentences(p):
                toks = s.split()
                if sum(bool(re.search(r"\d", t)) for t in toks) > 0.4 * len(toks):
                    continue  # a table row, not prose
                body_n += 1
                sig = signals(s, False, cfg)
                if len(sig) >= 2:
                    rows.append(("body", sig, s))
    print(f"\nROBOTIC-TONE AUDIT: {a.tex}")
    print(f"abstract: {len(abstract)} sentences, {total_nums} numbers; flagged {sum(r[0].startswith('abstract') for r in rows)}"
          + (f"; body: {body_n} sentences, flagged {sum(r[0] == 'body' for r in rows)}" if a.all else ""))
    for v in verdicts:
        print(f"  ABSTRACT: {v}")
    print(f"\n{'where':12s} | {'why it reads as a report':58s} | sentence")
    print("-" * 140)
    for where, sig, s in rows:
        print(f"{where:12s} | {'; '.join(sig)[:58]:58s} | {s[:150]}{'...' if len(s) > 150 else ''}")
    flagged = sum(r[0].startswith("abstract") for r in rows)
    robotic = bool(verdicts) or flagged * 2 > len(abstract)
    print(f"\nVERDICT: {'ROBOTIC: rewrite the flagged lines, then run the fresh-judge veto' if robotic else 'passes the counted checks: still run the fresh-judge veto'}")
    sys.exit(1 if robotic else 0)


def selftest():
    """The owner's real line (Mon Dec 14 2026) must be flagged, its rewrite and neutral safety wording must not."""
    cfg = {"failure": FAILURE, "credit": CREDIT}
    cases = [
        ("The one switch that training does create carries to only 1 of 5 unseen contract pairs and refuses 96% of safe requests.", True),
        ("It refuses 96% of safe requests under the strict contract (17% under the permissive one).", True),
        ("SwiPO collapses at high anchor weights.", True),
        ("Our checks show the one trained switch is mostly over-refusal: it turns down 96% of safe requests.", False),
        ("We find that the trained switch carries to only one of five unseen contract pairs.", False),
        ("Each model refuses harmful requests under the strict contract.", False),
        ("A switchable-safety benchmark should score unseen contracts and safe requests, not one contract pair.", False),
        ("Most reported switches come from how a model is loaded and scored.", False),
        ("We also prove that the loss is unbounded below, and we observe failures consistent with this.", False)]
    bad = [(s, want) for s, want in cases if bool(negative(s, cfg)) != want]
    for s, want in bad:
        print(f"FAIL: expected {'flag' if want else 'no flag'}: {s}")
    print(f"selftest: {len(cases) - len(bad)} of {len(cases)} passed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
