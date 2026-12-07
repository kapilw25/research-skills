#!/usr/bin/env python3
"""Gate for the tables-joined-words skill: in any table, no visible token joins more than 2 words.

A token is a run of characters with no space. Its words are the pieces between joiners
(- _ . / \\ : + = @ # ~ and dashes) that contain at least one letter, so numbers, dates and
versions (2026-11-26, 3:59, 2602.10757) count as zero words. A token with more than MAX words
(default 2) cannot wrap on GitHub or in a terminal, so its column takes the table's width.

Tables checked:
  * GitHub markdown pipe tables (outside code fences)
  * box-drawing tables (lines with a vertical bar character, inside or outside fences)
  * ASCII "+---+" tables inside code fences
  * HTML <td>/<th> cells

Only the text a reader sees counts: a markdown link counts its label, never its target.

Opt out for one table (verbatim quotes only: a paper title, a licence name, a reviewer's words): put
  <!-- joined-words: off --> <!-- why: ... -->
on the line above the table. Raise the limit for one table:  <!-- joined-words: max=3 -->.

Usage:
  check_joined_words.py FILE [FILE ...]   check files (exit 1 on any violation)
  check_joined_words.py -                 check text from stdin (a chat reply draft)
  check_joined_words.py --selftest        run the built-in cases
Standard library only, so the folder can be copied into any repo.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass

MAX_WORDS = 2
JOINERS = re.compile(r"[-_./\\:+=@#~‐‑‒–—―]+")
EDGE_PUNCT = "()[]{}<>\"'`*,;!?“”‘’|"
BOX_BARS = ("│", "┃", "║")  # │ ┃ ║
FENCE = re.compile(r"^\s*(```|~~~)")
DIRECTIVE = re.compile(r"<!--\s*joined-words:\s*(off|max=(\d+))\s*-->")
MD_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
MD_REF_LINK = re.compile(r"\[([^\]]*)\]\[[^\]]*\]")
HTML_A = re.compile(r"<a\b[^>]*>(.*?)</a>", re.I | re.S)
HTML_TAG = re.compile(r"<[^>]+>")
AUTOLINK = re.compile(r"<(https?://[^>]+)>")
HTML_CELL = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.I | re.S)


@dataclass
class Hit:
    line: int
    token: str
    words: int
    kind: str

    def advice(self) -> str:
        t = self.token
        if re.match(r"(?i)^(https?://|www\.)", t) or re.search(r"\.(io|org|com|net|edu|ai|dev)\b", t):
            return "show a short link label instead of the address, e.g. [site](...) or [OpenReview](...)"
        if "/" in t or re.search(r"\.(md|py|tex|pdf|json|ya?ml|sh|txt|html|csv)$", t):
            return "link the path with a 1-2 word label, e.g. [v1 folder](...), or move it under the table"
        if "_" in t:
            return "write it with spaces, or move the identifier to a note under the table"
        return "replace the joiners with spaces (data-to-agent -> data to agent)"


def visible_text(cell: str) -> str:
    """Return the text a reader sees in a markdown or HTML cell."""
    s = MD_IMAGE.sub(r"\1", cell)
    s = MD_LINK.sub(r"\1", s)
    s = MD_REF_LINK.sub(r"\1", s)
    s = AUTOLINK.sub(r"\1", s)
    s = HTML_A.sub(r"\1", s)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = HTML_TAG.sub(" ", s)
    s = s.replace("&nbsp;", " ").replace(" ", " ")
    return s


def count_words(token: str) -> int:
    t = token.strip(EDGE_PUNCT)
    t = t.rstrip(".:").lstrip(".")
    t = t.strip(EDGE_PUNCT)
    return sum(1 for part in JOINERS.split(t) if any(ch.isalpha() for ch in part))


def check_cell(cell: str, line_no: int, limit: int, kind: str) -> list[Hit]:
    hits = []
    for tok in visible_text(cell).split():
        n = count_words(tok)
        if n > limit:
            hits.append(Hit(line_no, tok.strip(EDGE_PUNCT), n, kind))
    return hits


def split_pipe_row(line: str) -> list[str]:
    s = line.strip().replace("\\|", "\u0000")
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.replace("\u0000", "|") for c in s.split("|")]


def is_separator_row(line: str) -> bool:
    return bool(re.fullmatch(r"\s*\|?(\s*:?-{2,}:?\s*\|)+\s*:?-{0,}:?\s*\|?\s*", line))


def check_text(text: str) -> list[Hit]:
    lines = text.splitlines()
    hits: list[Hit] = []
    in_fence = False
    limit, off = MAX_WORDS, False
    i = 0
    while i < len(lines):
        line = lines[i]
        m = DIRECTIVE.search(line)
        if m:
            off = m.group(1) == "off"
            limit = int(m.group(2)) if m.group(2) else MAX_WORDS
            i += 1
            continue
        if FENCE.match(line):
            in_fence = not in_fence
            i += 1
            continue
        is_box = any(b in line for b in BOX_BARS)
        is_pipe = line.lstrip().startswith("|")
        if is_box or (is_pipe and (in_fence or (i + 1 < len(lines) and is_separator_row(lines[i + 1])) or (i > 0 and lines[i - 1].lstrip().startswith("|")))):
            # one table: consume consecutive table lines
            while i < len(lines) and (any(b in lines[i] for b in BOX_BARS) or lines[i].lstrip().startswith(("|", "+", "┌", "├", "└", "╔", "╠", "╚"))):
                row = lines[i]
                if not off and not is_separator_row(row):
                    if any(b in row for b in BOX_BARS):
                        cells = re.split("|".join(BOX_BARS), row)
                        kind = "box table"
                    elif row.lstrip().startswith("|"):
                        cells = split_pipe_row(row)
                        kind = "ascii table" if in_fence else "markdown table"
                    else:
                        cells = []
                        kind = ""
                    for c in cells:
                        hits.extend(check_cell(c, i + 1, limit, kind))
                if FENCE.match(lines[i]):
                    break
                i += 1
            limit, off = MAX_WORDS, False
            continue
        i += 1
    # HTML table cells anywhere in the file
    for m in HTML_CELL.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        hits.extend(check_cell(m.group(1), line_no, MAX_WORDS, "html table"))
    return hits


def report(name: str, hits: list[Hit]) -> None:
    for h in hits:
        print(f"{name}:{h.line}: {h.kind}: '{h.token}' joins {h.words} words (max {MAX_WORDS}); {h.advice()}")


def selftest() -> int:
    cases = [
        # (text, expected number of hits)  real cells from venues.md on 2026-11-26
        ("| a | b |\n|---|---|\n| x | [agentic-mobility-workshop.github.io](https://agentic-mobility-workshop.github.io/cfp.html) |\n", 1),
        ("| a | b |\n|---|---|\n| x | [site](https://agentic-mobility-workshop.github.io/cfp.html) · [OpenReview](https://openreview.net/group?id=AAAI.org/2027/Workshop/Human-Centric_AgMS) |\n", 0),
        ("| a | b |\n|---|---|\n| x | ≤4 p excl. refs ([v1_Human_Centric/](v1_Human_Centric/) READY) |\n", 1),
        ("| a | b |\n|---|---|\n| x | ≤4 p excl. refs ([v1 folder](v1_Human_Centric/), ready) |\n", 0),
        ("| a | b |\n|---|---|\n| x | OpenReview AAAI.org/2027/Bridge/Continual_Causality_Novel |\n", 1),
        ("| a | b |\n|---|---|\n| x | double-blind, non-archival, 2026-11-26, 3:59 AM, arXiv 2602.10757, e.g. AAAI-27 |\n", 0),
        ("| a | b |\n|---|---|\n| x | a data-to-agent story |\n", 1),
        ("```text\n┌──────┬──────┐\n│ venue│ paper │\n│ x    │ v1_Human_Centric  READY │\n└──────┴──────┘\n```\n", 1),
        ("```text\n│ x    │ v1 Human-Centric  READY │\n```\n", 0),
        ("<!-- joined-words: off -->\n| a | b |\n|---|---|\n| x | data-to-agent-flow |\n", 0),
        ("<!-- joined-words: max=3 -->\n| a | b |\n|---|---|\n| x | data-to-agent |\n| y | a-b-c-d |\n", 1),
        ("Prose outside a table: agentic-mobility-workshop.github.io is fine here.\n", 0),
        ("<table><tr><td>see `masked_predict_l1`</td></tr></table>\n", 1),
        ("| a | b |\n|---|---|\n| x | `src/m12d_future_mse.py` |\n", 1),
        ("| a | b |\n|---|---|\n| x | `m12d_future_mse.py` |\n", 1),
        ("| a | b |\n|---|---|\n| x | [L1 code](src/m12d_future_mse.py) |\n", 0),
    ]
    bad = 0
    for k, (text, want) in enumerate(cases, 1):
        got = len(check_text(text))
        ok = got == want
        bad += not ok
        print(f"case {k:2d}: want {want} got {got} {'ok' if ok else 'FAIL'}")
    print(f"selftest: {len(cases) - bad} of {len(cases)} passed")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    if argv[0] == "--selftest":
        return selftest()
    total = 0
    for name in argv:
        text = sys.stdin.read() if name == "-" else open(name, encoding="utf-8").read()
        hits = check_text(text)
        report("stdin" if name == "-" else name, hits)
        total += len(hits)
    if total:
        print(f"FAIL: {total} joined token(s) in tables")
        return 1
    print("OK: no table token joins more than 2 words")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
