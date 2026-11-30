#!/usr/bin/env python3
"""layout_digest.py: a fingerprint of how a page is LAID OUT, never of what numbers it shows.

A page rebuilt often for new numbers would never pass a gate that demands pictures newer than every rebuild. This digest changes only when
the layout changes: it is built from
  structure  every section, header, details, summary, nav, aside, figure and table (tag, id, classes) and the text of every h1-h4 and summary,
             with digits replaced by '#', so '16 robot films' and '17 robot films' read the same;
  controls   every button, input, select, textarea, video, in-page link and role=tab/button/tablist: (tag, type, role, classes, names of its data-/aria- attributes),
             as a SET (adding a row of the same kind changes nothing, a new kind of control does);
  css        the text of every <style> block, whitespace collapsed;
  script     the text of every <script> block that is code (not type=application/json or other data), whitespace collapsed.
Never part of it: row counts, numbers, times, JSON data blocks, table cells, paragraph text, attribute values.
digest(html) -> {"sha": whole, "parts": {"css":..,"script":..,"structure":..,"controls":..,"sec:<panel>/<id>":..}}; changed(old, new) -> list of part names that differ.

    python3 layout_digest.py <page.html>          print the digest json
    python3 layout_digest.py --selftest
"""
import hashlib
import json
import re
import sys
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
STRUCT = {"section", "header", "details", "summary", "nav", "aside", "figure", "table", "h1", "h2", "h3", "h4", "main", "article", "footer"}
TEXTY = {"h1", "h2", "h3", "h4", "summary"}
CONTROL = {"button", "input", "select", "textarea", "video"}
DATA_TYPES = ("application/json", "application/ld+json", "text/template", "text/plain", "importmap")


def _n(s):
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", s or "")).strip().lower()


def _h(x):
    return hashlib.sha256(x.encode("utf-8")).hexdigest()[:16]


class _P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []            # open elements: [tag, attrs, text parts]
        self.panel = "page"
        self.panel_stack = []
        self.secs = []             # open sections: (key, struct list, control list)
        self.struct, self.controls, self.css, self.script = [], [], [], []
        self.sec_of = {}           # key -> [struct, controls]
        self.sec_stack = []
        self.cur_script = None

    def _cls(self, a):
        return " ".join(sorted(_n(c) for c in (a.get("class") or "").split()))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "style":
            self.cur_script = ("css", [])
        elif tag == "script":
            self.cur_script = ("script" if not any(t in (a.get("type") or "").lower() for t in DATA_TYPES) else "data", [])
        if tag in VOID:
            self._el(tag, a, void=True)
            return
        self.stack.append([tag, a, []])
        if a.get("role") == "tabpanel" and a.get("id"):
            self.panel_stack.append(len(self.stack))
            self.panel = a["id"]
        self._el(tag, a)
        if tag == "section" or (tag == "details" and a.get("id")):
            key = f"sec:{self.panel}/{a.get('id') or _n(a.get('class') or tag)}"
            self.sec_of.setdefault(key, [[], []])
            self.sec_stack.append((len(self.stack), key))

    def _add(self, kind, item):
        # A structure element inside a table row (for example a small <details> in a cell) is row data: it counts once per kind,
        # like the controls set, so another row of the same kind changes nothing and a new kind of row content still does.
        if kind == "s" and any(e[0] == "tr" for e in self.stack):
            item = "row:" + item
            if item not in self.struct: self.struct.append(item)
            for _, key in self.sec_stack:
                if item not in self.sec_of[key][0]: self.sec_of[key][0].append(item)
            return
        (self.struct if kind == "s" else self.controls).append(item)
        for _, key in self.sec_stack:
            self.sec_of[key][0 if kind == "s" else 1].append(item)

    def _el(self, tag, a, void=False):
        if tag in STRUCT:
            self._add("s", f"{tag}|{_n(a.get('id'))}|{self._cls(a)}")
        names = ",".join(sorted(k for k in a if k.startswith(("data-", "aria-"))))
        if tag in CONTROL or a.get("role") in ("tab", "button", "tablist", "tabpanel", "switch") or (tag == "a" and (a.get("href") or "").startswith("#")):
            href = _n(a.get("href")) if tag == "a" else ""
            self._add("c", f"{tag}|{a.get('type') or ''}|{a.get('role') or ''}|{self._cls(a)}|{names}|{href}")

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag in ("style", "script") and self.cur_script:
            kind, parts = self.cur_script
            txt = re.sub(r"\s+", " ", "".join(parts)).strip()
            if kind == "css":
                self.css.append(txt)
            elif kind == "script":
                self.script.append(txt)
            self.cur_script = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                t, a, parts = self.stack[i]
                del self.stack[i:]
                if t in TEXTY:
                    self._add("s", f"{t}-text|{_n(''.join(parts))}")
                while self.panel_stack and self.panel_stack[-1] > len(self.stack):
                    self.panel_stack.pop()
                    self.panel = "page" if not self.panel_stack else self.panel
                while self.sec_stack and self.sec_stack[-1][0] > len(self.stack):
                    self.sec_stack.pop()
                break

    def handle_data(self, d):
        if self.cur_script:
            self.cur_script[1].append(d)
            return
        for el in self.stack:
            if el[0] in TEXTY:
                el[2].append(d)


def digest(html):
    p = _P()
    p.feed(html)
    p.close()
    parts = {"css": _h("\n".join(p.css)), "script": _h("\n".join(p.script)),
             "structure": _h("\n".join(p.struct)), "controls": _h("\n".join(sorted(set(p.controls))))}
    for key, (s, c) in p.sec_of.items():
        parts[key] = _h("\n".join(s) + "\n--\n" + "\n".join(sorted(set(c))))
    return {"sha": _h(json.dumps(parts, sort_keys=True)), "parts": parts}


def changed(old, new):
    """names of the parts whose hash differs (a part present on one side only counts)"""
    o, n = old.get("parts", {}), new.get("parts", {})
    return sorted(k for k in set(o) | set(n) if o.get(k) != n.get(k))


def selftest():
    base = ("<html><head><style>.a{color:red}</style></head><body><div role='tabpanel' id='day0'><header><h1>Tables</h1></header>"
            "<section id='d0films'><h2>Chore films</h2><details class='d0c' id='fd'><summary>16 robot films, 52 run films</summary>"
            "<button class='c' data-chore='T1'>T1</button><button class='c' data-chore='T2'>T2</button>"
            "<table><tr><td>3 of 5</td></tr></table><script type='application/json'>{\"n\":1}</script><script>var x=1;</script></details></section>"
            "<section id='d0b'><h2>Board 7 of 40</h2><table><tr><td>a</td></tr></table></section></div></body></html>")
    d0 = digest(base)
    cases = []
    nums = (base.replace("16 robot films, 52 run films", "17 robot films, 53 run films").replace("3 of 5", "4 of 5").replace("7 of 40", "8 of 40")
            .replace('{"n":1}', '{"n":2,"more":[1,2,3]}').replace("<tr><td>a</td></tr>", "<tr><td>a</td></tr><tr><td>b</td></tr><tr><td>c</td></tr>")
            .replace("<button class='c' data-chore='T2'>T2</button>", "<button class='c' data-chore='T2'>T2</button><button class='c' data-chore='T3'>T3</button>"))
    cases.append(("numbers, rows, JSON data and a repeated control kind change nothing", changed(d0, digest(nums)) == []))
    cases.append(("a new heading changes the structure and that section", {"structure", "sec:day0/d0films"} <= set(changed(d0, digest(base.replace("<h2>Chore films</h2>", "<h2>Films of the chores</h2>"))))))
    cases.append(("a new kind of control changes the controls part", "controls" in changed(d0, digest(base.replace("<table><tr><td>3 of 5", "<select><option>a</option></select><table><tr><td>3 of 5")))))
    cases.append(("CSS text changes the css part", changed(d0, digest(base.replace(".a{color:red}", ".a{color:red;width:99px}"))) == ["css"]))
    cases.append(("script code changes the script part", changed(d0, digest(base.replace("var x=1;", "var x=2;"))) == ["script"]))
    cases.append(("an untouched section keeps its digest when another changes", "sec:day0/d0b" not in changed(d0, digest(base.replace("<h2>Chore films</h2>", "<h2>Other</h2>")))))
    for name, ok in cases:
        print(("PASS " if ok else "FAIL ") + name)
    n = sum(1 for _, ok in cases if ok)
    print(f"layout_digest selftest {n} of {len(cases)}")
    return 0 if n == len(cases) else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        sys.exit(selftest())
    if len(sys.argv) == 2:
        print(json.dumps(digest(open(sys.argv[1]).read()), indent=1))
        sys.exit(0)
    print(__doc__)
    sys.exit(2)
