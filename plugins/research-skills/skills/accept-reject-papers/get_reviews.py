#!/usr/bin/env python3
"""get_reviews.py: save the PDF and the word-for-word reviews of every picked paper through OpenReview's own API.
    keyrun OPENREVIEW_USERNAME,OPENREVIEW_PASSWORD -- python3 -I get_reviews.py accept_reject.json [--only ID,ID] [--dry-run]
    python3 -I get_reviews.py accept_reject.json --dry-run       # no login: what is saved, what would be fetched
    python3 -I get_reviews.py accept_reject.json --shrink        # no login: smaller images in saved PDFs over 4 MB, before a git push
    python3 -I get_reviews.py --selftest
Writes <Venue>_<Year>_<title>.pdf and .md per paper beside the list, in accept/ or reject/, inside one folder per stage when the list
names groups (1_diagnostic_evaluation/accept/). A file that exists is never changed.
The login is the only thing sent; every other request reads (GET), one at a time. The login, its answer and the account's name are
never printed or saved. A reply or field that only this account may read (its own reviews, say) is left out. OpenReview has no read-only key: the same password can also edit submissions, so keep it in the key file only.
Accounts with multi-factor login need the authenticator app method and its setup secret in OPENREVIEW_TOTP_SECRET (add it to keyrun).
"""
import argparse
import base64
import datetime
import hashlib
import hmac
import http.server
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api2.openreview.net"
SKIP = {"venue", "venueid", "pdf", "_bibtex", "paperhash", "supplementary_material", "authorids"}


def totp(secret, now=None):
    """the 6-digit code of an authenticator app (RFC 6238, SHA-1, 30 s)"""
    s = secret.replace(" ", "").upper()
    key = base64.b32decode(s + "=" * (-len(s) % 8))
    h = hmac.new(key, struct.pack(">Q", int((time.time() if now is None else now) // 30)), hashlib.sha1).digest()
    o = h[-1] & 15
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 10 ** 6:06d}"


class Api:
    def __init__(self, base=API):
        self.base, self.token = base, None

    def call(self, path, params=None, body=None):
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        for attempt in range(6):
            r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                       headers={"User-Agent": "accept-reject-papers", "Content-Type": "application/json"})
            if self.token:
                r.add_unredirected_header("Authorization", "Bearer " + self.token)   # never follows a redirect to another host
            try:
                return urllib.request.urlopen(r, timeout=90).read()
            except urllib.error.HTTPError as e:
                if body is None and e.code in (429, 500, 502, 503, 504) and attempt < 5:
                    wait = e.headers.get("Retry-After", "")
                    time.sleep(min(int(wait), 300) if wait.isdigit() else 2 ** attempt)
                    continue
                try:
                    name = json.loads(e.read()).get("name", "")
                except ValueError:
                    name = ""
                # the server's message can repeat the account name, so only its error name is shown
                sys.exit(f"get_reviews: {path} answered {e.code} {name}" + (" (a human check: stop here, never work around it)"
                         if "Verification" in name or "Challenge" in name else ""))

    def login(self, user, password, secret=None):
        a = json.loads(self.call("/login", body={"id": user, "password": password, "expiresIn": 1800}))
        if a.get("mfaPending"):
            if "totp" not in a.get("mfaMethods", []) or not secret:
                sys.exit("get_reviews: this account asks for a second login step (" + ", ".join(a.get("mfaMethods", [])) +
                         "); a script can only use the authenticator app, with OPENREVIEW_TOTP_SECRET set")
            a = json.loads(self.call("/mfa/verify", body={"mfaPendingToken": a["mfaPendingToken"], "method": "totp", "code": totp(secret)}))
        self.token = a["token"]


def val(x):
    v = x.get("value") if isinstance(x, dict) and "value" in x else x
    return ", ".join(map(str, v)) if isinstance(v, list) else ("" if v is None else str(v))


def day(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime("%b %d %Y") if ms else "no date"


def kind(n):
    return (n.get("invitations") or ["/-/Note"])[0].split("/-/")[-1].replace("_", " ")


def who(n):
    return ", ".join(s.split("/")[-1].replace("_", " ") for s in n.get("signatures", []))


def public(x):
    return "everyone" in x.get("readers", [])


def fields(n):
    return [(k.replace("_", " "), val(v)) for k, v in n.get("content", {}).items() if k not in SKIP and val(v).strip()
            and not (isinstance(v, dict) and v.get("readers") and not public(v))]


def markdown(forum, notes):
    """the page as text: the paper, then every reply under the one it answers, each field word for word"""
    root = next(n for n in notes if n["id"] == forum)
    c = root["content"]
    out = [f"# {val(c['title'])}", "", f"- Page: https://openreview.net/forum?id={forum}", f"- Venue: {val(c.get('venue', ''))}",
           f"- Paper licence: {root.get('license') or 'not stated'}", "- Reviews: CC BY 4.0, OpenReview", ""]
    for k, v in fields(root):
        if k != "title":
            out += [f"**{k}:** {v}", ""]
    kids = {}
    for n in notes:
        if n["id"] != forum:
            kids.setdefault(n.get("replyto") or forum, []).append(n)
    ids = {n["id"] for n in notes}
    top = [n for p, ns in kids.items() if p == forum or p not in ids for n in ns]

    def put(n, depth):
        out.extend([f"{'#' * min(2 + depth, 5)} {kind(n)}, by {who(n)}, {day(n.get('cdate'))}", ""])
        for k, v in fields(n):
            out.extend([f"**{k}:** {v}", ""])
        for m in sorted(kids.get(n["id"], []), key=lambda m: m.get("cdate") or 0):
            put(m, depth + 1)
    first = {"Decision": 0, "Meta Review": 1, "Official Review": 2}
    for n in sorted(top, key=lambda n: (first.get(kind(n), 3), n.get("cdate") or 0)):
        put(n, 0)
    return "\n".join(out)


def lost(text, notes):
    """every field of every note must stand in the text unchanged"""
    return [f"{kind(n)}: {k}" for n in notes for k, v in fields(n) if v not in text]


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def place(folder, d, side, p):
    """<number>_<stage>/<side> when the list names groups, else <side>"""
    if not d.get("groups"):
        return folder / side
    w = [x if x.isupper() else x.lower() for x in re.findall(r"[A-Za-z0-9]+", p["group"])]
    return folder / f"{d['groups'].index(p['group']) + 1}_{'_'.join(w)}" / side


def saved(folder, side, title):
    for f in sorted(folder.rglob("*.md")):
        if f.parent.name == side and norm(title) in norm(f.read_text(errors="replace")[:4000]):
            return f
    return None


def stem(p):
    v = {"neurips": "NeurIPS", "iclr": "ICLR", "icml": "ICML"}.get(p["source"].split("-")[0], p["source"].split("-")[0])
    y = re.search(r"20\d\d", p["source"])
    return f"{v}_{y[0] if y else ''}_" + re.sub(r"[^A-Za-z0-9]+", "_", p["title"])[:28].strip("_")


def run(list_file, api, only=None, dry=False):
    folder = Path(list_file).resolve().parent
    d = json.loads(Path(list_file).read_text())
    todo = [(side, p) for side in ("reject", "accept") for p in d[side] if not only or p["id"] in only]
    todo.sort(key=lambda t: not t[1].get("open_first"))
    n = 0
    for i, (side, p) in enumerate(todo, 1):
        have = saved(folder, side, p["title"])
        print(f"[{i}/{len(todo)}] {side} {p['id']} {p['title'][:60]}: " + (f"saved as {have.relative_to(folder)}" if have else "to fetch"), flush=True)
        if have or dry:
            continue
        got = json.loads(api.call("/notes", {"forum": p["id"], "limit": 1000}))["notes"]
        notes = [x for x in got if public(x)]
        root = next((x for x in notes if x["id"] == p["id"]), None)
        if not root or norm(val(root["content"]["title"])) != norm(p["title"]):
            sys.exit(f"get_reviews: {p['id']} is not the paper named in the list")
        if not any(kind(x) == "Official Review" for x in notes):
            sys.exit(f"get_reviews: {p['id']} shows no review to this account, nothing saved")
        text = markdown(p["id"], notes)
        if lost(text, notes):
            sys.exit(f"get_reviews: words lost in {p['id']}: {lost(text, notes)[:3]}")
        pdf = api.call("/pdf", {"id": p["id"]})
        if not pdf.startswith(b"%PDF"):
            sys.exit(f"get_reviews: {p['id']} gave no PDF")
        to = place(folder, d, side, p)
        to.mkdir(parents=True, exist_ok=True)
        for ext, data in ((".pdf", pdf), (".md", text.encode())):     # the .md last: it marks the paper as saved
            f = to / (stem(p) + ext)
            if not f.exists():
                f.write_bytes(data)
        n += 1
        print(f"    {sum(kind(x) == 'Official Review' for x in notes)} reviews, {len(notes) - 1} replies, {len(pdf) // 1024} KB PDF, "
              f"paper licence {root.get('license') or 'not stated'}" + (f", {len(got) - len(notes)} not public, left out" if len(got) > len(notes) else ""), flush=True)
    print(f"{n} papers fetched, {sum(bool(saved(folder, s, p['title'])) for s, p in todo)} of {len(todo)} saved")


def good_copy(old, new):
    """(bytes, pages, words) of both: the copy counts only if it is much smaller, with every page and (within 1%) every word"""
    return new[0] < 0.8 * old[0] and new[1] == old[1] > 0 and abs(new[2] - old[2]) <= 0.01 * old[2]


def measure(f):
    info = subprocess.run(["pdfinfo", str(f)], capture_output=True, text=True).stdout
    words = subprocess.run(["pdftotext", str(f), "-"], capture_output=True).stdout.split()
    return f.stat().st_size, int((re.search(r"Pages:\s+(\d+)", info) or [0, 0])[1]), len(words)


def shrink(list_file, over=4_000_000):
    """31 papers of one project were 236 MB, 52 MB after this (Thu Dec 24 2026); git keeps every byte forever"""
    folder = Path(list_file).resolve().parent
    pdfs = sorted(folder.glob("**/accept/*.pdf")) + sorted(folder.glob("**/reject/*.pdf"))
    before = sum(f.stat().st_size for f in pdfs)
    for f in [f for f in pdfs if f.stat().st_size > over]:
        with tempfile.TemporaryDirectory() as t:
            new = Path(t) / "small.pdf"
            r = subprocess.run(["gs", "-dSAFER", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/ebook", f"-sOutputFile={new}", str(f)],
                               capture_output=True)
            old_m, new_m = measure(f), measure(new) if r.returncode == 0 and new.exists() else (0, 0, 0)
            ok = good_copy(old_m, new_m)
            if ok:
                f.write_bytes(new.read_bytes())
        print(f"{'smaller' if ok else 'kept   '} {old_m[0] / 1e6:6.1f} MB -> {new_m[0] / 1e6:5.1f} MB, words {old_m[2]} -> {new_m[2]}, {f.name}", flush=True)
    print(f"{len(pdfs)} PDFs: {before / 1e6:.0f} MB -> {sum(f.stat().st_size for f in pdfs) / 1e6:.0f} MB")


def selftest():
    seen, busy = [], [1]
    paper = {"id": "F1", "forum": "F1", "invitations": ["V/-/Submission"], "signatures": ["V/Authors"],
             "content": {"title": {"value": "A Toy: Paper"}, "venue": {"value": "V 2026"}, "abstract": {"value": "We test."}, "pdf": {"value": "/pdf/x"}}}
    rev = {"id": "R1", "replyto": "F1", "cdate": 1000, "invitations": ["V/Submission1/-/Official_Review"], "signatures": ["V/Submission1/Reviewer_ab"],
           "content": {"summary": {"value": "Line one.\n\n- *kept* as is"}, "rating": {"value": 2}, "soundness": {"value": ["a", "b"]}}}
    reb = {"id": "C1", "replyto": "R1", "cdate": 2000, "invitations": ["V/Submission1/-/Rebuttal"], "signatures": ["V/Submission1/Authors"],
           "content": {"comment": {"value": "Thank you."}}}
    dec = {"id": "D1", "replyto": "F1", "cdate": 3000, "invitations": ["V/Submission1/-/Decision"], "signatures": ["V/Program_Chairs"],
           "content": {"decision": {"value": "Reject"}}}

    sec = {"id": "S1", "replyto": "F1", "invitations": ["V/Submission1/-/Official_Comment"], "signatures": ["V"], "readers": ["~Me1"],
           "content": {"comment": {"value": "For one account only."}}}
    for x in (paper, rev, reb, dec):
        x["readers"] = ["everyone"]
    rev["content"]["note"] = {"value": "A hidden field.", "readers": ["V/Chairs"]}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, **h):
            self.send_response(code)
            for k, v in h.items():
                self.send_header(k.replace("_", "-"), v)
            self.end_headers()
            self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

        def do_POST(self):
            b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(("POST", self.path))
            if self.path == "/mfa/verify":
                return self.send(200, {"token": "T"}) if len(b["code"]) == 6 else self.send(400, {"name": "MfaError"})
            if b["password"] == "bad":
                return self.send(400, {"name": "LoginError", "message": "wrong password for me@x.org"})
            self.send(200, {"mfaPending": True, "mfaPendingToken": "P", "mfaMethods": ["totp"]} if b["id"] == "mfa" else {"token": "T"})

        def do_GET(self):
            seen.append(("GET", self.path))
            if self.headers.get("Authorization") != "Bearer T":
                return self.send(403, {"name": "HumanVerificationRequiredError"})
            if busy:
                busy.pop()
                return self.send(429, {}, Retry_After="0")
            self.send(200, b"%PDF-1.5 toy" if self.path.startswith("/pdf") else {"notes": [paper, reb, dec, rev, sec]})
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"

    def dies(f):
        try:
            f()
        except SystemExit as e:
            return str(e)
        return ""
    ok = []
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        lst = t / "accept_reject.json"
        lst.write_text(json.dumps({"accept": [], "reject": [{"source": "iclr-db-2026", "id": "F1", "title": "A Toy: Paper"}]}))
        ok.append(("a 6-digit code matches RFC 6238", totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59) == "287082"))
        m = dies(lambda: Api(base).login("me@x.org", "bad"))
        ok.append(("a wrong password stops and the account is not shown", "LoginError" in m and "me@x.org" not in m))
        ok.append(("a second login step without its secret stops", "OPENREVIEW_TOTP_SECRET" in dies(lambda: Api(base).login("mfa", "x"))))
        a = Api(base)
        a.login("mfa", "x", "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ")
        ok.append(("a second login step with its secret passes", a.token == "T"))
        ok.append(("a human check stops the run", "never work around" in dies(lambda: run(lst, Api(base)))))
        run(lst, a, dry=True)
        ok.append(("a dry run writes nothing", not (t / "reject").exists()))
        run(lst, a)
        md, pdf = t / "reject/ICLR_2026_A_Toy_Paper.md", t / "reject/ICLR_2026_A_Toy_Paper.pdf"
        text = md.read_text()
        ok.append(("PDF and page are saved after a busy answer", pdf.read_bytes().startswith(b"%PDF") and not busy))
        ok.append(("a review is kept word for word", "Line one.\n\n- *kept* as is" in text and "**rating:** 2" in text))
        ok.append(("decision first, rebuttal under its review", text.index("## Decision") < text.index("## Official Review") < text.index("### Rebuttal")))
        ok.append(("a lost field is noticed", lost(text.replace("Thank you.", ""), [paper, rev, reb, dec]) == ["Rebuttal: comment"]))
        ok.append(("a reply or field that is not public is left out", "one account only" not in text and "hidden field" not in text))
        md.write_text("A Toy: Paper, the owner's own copy")
        k = len(seen)
        run(lst, a)
        ok.append(("a saved page is never changed or fetched again", "own copy" in md.read_text() and len(seen) == k))
        ok.append(("nothing but the login is ever posted", {p for m, p in seen if m == "POST"} <= {"/login", "/mfa/verify"}))
        md.unlink()
        lst.write_text(json.dumps({"accept": [], "reject": [{"source": "iclr-db-2026", "id": "F1", "title": "Another Paper"}]}))
        ok.append(("a wrong id is refused", "not the paper" in dies(lambda: run(lst, a))))
        lst.write_text(json.dumps({"groups": ["Theory", "ABC-30K bench"], "accept": [], "reject": [
            {"source": "iclr-db-2026", "id": "F1", "title": "A Toy: Paper", "group": "ABC-30K bench"}]}))
        run(lst, a)
        ok.append(("a list with stages gets one folder per stage", (t / "2_ABC_30K_bench/reject/ICLR_2026_A_Toy_Paper.md").exists()))
    srv.shutdown()
    ok.append(("a smaller PDF with every page and word is used", good_copy((45_000_000, 27, 15104), (1_700_000, 27, 15104))))
    ok.append(("a smaller PDF that lost words is not (FindingDory, Dec 24 2026)", not good_copy((43_309_000, 38, 25903), (13_494_000, 38, 20822))))
    for name, good in ok:
        print("ok  " if good else "FAIL", name)
    print(f"selftest {sum(g for _, g in ok)}/{len(ok)}")
    return 0 if all(g for _, g in ok) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("list", nargs="?")
    ap.add_argument("--only", help="paper ids, comma separated")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--shrink", action="store_true", help="smaller images in saved PDFs over 4 MB (needs gs and poppler)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.list:
        ap.error("give the accept_reject.json")
    if a.shrink:
        return shrink(a.list) or 0
    api = Api()
    if not a.dry_run:
        user, password = os.environ.get("OPENREVIEW_USERNAME"), os.environ.get("OPENREVIEW_PASSWORD")
        if not user or not password:
            sys.exit("get_reviews: run it through keyrun OPENREVIEW_USERNAME,OPENREVIEW_PASSWORD -- ...")
        api.login(user, password, os.environ.get("OPENREVIEW_TOTP_SECRET"))
    run(a.list, api, set(a.only.split(",")) if a.only else None, a.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
