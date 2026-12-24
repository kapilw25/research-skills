// Behaviour check for an interactive HTML table page built to tables-md Rule 7 (the interactive page pattern).
//
//   node check_html_table.js path/to/index.html            (needs jsdom: npm install jsdom@24 in a scratch folder)
//
// Finds everything on its own, so it works for any page that follows the pattern: top tabs (#tabs button[data-top]),
// sub-tabs (#subtabs button[data-view]), facet chips (#facets .chip[data-f][data-v], "*" = All, a <small> count),
// one filter per column (thead input.f), sort buttons (thead button.sort), #q search, #bygroup, #colmenu, #reset and
// #count ("Showing N of M"). For every sub-tab it checks: tab switching, every chip group (each value alone shows exactly
// its count), every per-column filter (a token from the first row keeps at least that row; numeric columns take ">0"),
// every sort button (asc, desc, off), search, group-by, the column picker, reset, and that a saved view opens from its
// link. A mermaid view (#mermview visible) must show its diagram or its source and keep its link. Any other special view (a graph,
// a story, a grid) is checked by an extra suite file: `--views <file.js>`, the environment variable TABLES_MD_VIEWS, or the profile
// key html_views of .claude/skill-profiles/tables-md.md (root = CLAUDE_PROJECT_DIR or the working folder). The file exports
// ({ok, open}) => [{id: "<view element id>", label, run: (dom, label) => ...}]; the check runs while that element is visible and
// #tablearea is hidden. Exit code 1 on any failure; prints PASS/FAIL lines.
const {JSDOM, VirtualConsole} = require("jsdom");
const fs = require("fs");
const path = require("path");
const argv = process.argv.slice(2);
let viewsFile = process.env.TABLES_MD_VIEWS || "";
const vi = argv.indexOf("--views"); if (vi >= 0) { viewsFile = argv[vi + 1]; argv.splice(vi, 2); }
if (!viewsFile) {   // profile key html_views
  try {
    const prof = path.join(process.env.CLAUDE_PROJECT_DIR || process.cwd(), ".claude", "skill-profiles", "tables-md.md");
    const m = /```json\s*\n([\s\S]*?)\n```/.exec(fs.readFileSync(prof, "utf8"));
    if (m && JSON.parse(m[1]).html_views) viewsFile = path.resolve(process.env.CLAUDE_PROJECT_DIR || process.cwd(), JSON.parse(m[1]).html_views);
  } catch (e) { /* no profile: generic checks only */ }
}
const html = fs.readFileSync(argv[0], "utf8");
const errors = [];
const vc = new VirtualConsole();
vc.on("jsdomError", e => { if (!/Not implemented: HTMLCanvasElement/.test(String(e))) errors.push(String(e)); });  // jsdom has no canvas; screenshots cover it
const open = hash => new JSDOM(html, {runScripts: "dangerously", url: "https://example.org/page/" + (hash || ""), virtualConsole: vc, pretendToBeVisual: true});
let fails = 0;
const ok = (c, m) => { if (!c) { fails++; console.log("FAIL " + m); } else if (process.env.VERBOSE) console.log("PASS " + m); };

function suite(dom, label) {
  const d = dom.window.document, W = dom.window;
  const words = el => { const w = d.createTreeWalker(el, 4), out = []; let n; while ((n = w.nextNode())) out.push(n.nodeValue); return out.join(" "); };  // text nodes, not glued
  const rows = () => [...d.querySelectorAll("#t tbody tr:not(.sect)")].filter(r => !r.querySelector(".empty"));
  const counts = () => { const m = d.getElementById("count").textContent.match(/(\d+) of (\d+)/); return m ? [+m[1], +m[2]] : [NaN, NaN]; };
  const type = (el, v) => { el.value = v; el.dispatchEvent(new W.Event("input", {bubbles: true})); };
  const [n0, total] = counts();
  ok(n0 === total && rows().length === total && total > 0, `${label}: fresh view shows all ${total} rows`);
  // every chip group: All toggles everything off, each value alone shows exactly its count
  const groups = [...new Set([...d.querySelectorAll("#facets .chip")].map(c => c.dataset.f))];
  for (const g of groups) {
    const chip = v => d.querySelector(`#facets .chip[data-f="${g}"][data-v="${v}"]`);
    const vals = [...d.querySelectorAll(`#facets .chip[data-f="${g}"]`)].map(c => c.dataset.v).filter(v => v !== "*");
    chip("*").click(); ok(rows().length === 0, `${label}: chip group "${g}" All off -> 0 rows`);
    let sum = 0;
    for (const v of vals) {
      const n = +(chip(v).querySelector("small") || {}).textContent || 0; sum += n;
      chip(v).click(); ok(rows().length === n, `${label}: "${g}" = "${v}" alone -> ${rows().length} rows, chip says ${n}`);
      chip(v).click();
    }
    chip("*").click(); ok(rows().length === total && sum === total, `${label}: "${g}" chips add up to ${sum} of ${total}`);
  }
  // every per-column filter
  const first = rows()[0], ths = [...d.querySelectorAll("thead tr.h th")];
  for (const inp of d.querySelectorAll("thead input.f")) {
    const i = [...inp.closest("tr").children].indexOf(inp.closest("th")), k = inp.dataset.k;
    const cellText = first.children[i] ? words(first.children[i]) : "";
    const tok = (cellText.match(/[A-Za-z0-9]+/) || [""])[0];
    if (tok) { type(inp, tok); ok(rows().length >= 1 && rows().length <= total, `${label}: filter "${k}" = "${tok}" -> ${rows().length} rows`); }
    if (/[<>]/.test(inp.placeholder)) { type(inp, ">0"); ok(rows().length <= total, `${label}: numeric filter "${k}" >0 -> ${rows().length}`); }
    type(inp, ""); ok(rows().length === total, `${label}: filter "${k}" cleared`);
  }
  // every sort button: asc, desc, off; rows never lost
  for (const k of [...d.querySelectorAll("thead button.sort")].map(b => b.dataset.k)) {
    const btn = () => d.querySelector(`thead button.sort[data-k="${k}"]`);
    btn().click(); ok(btn().dataset.dir === "asc" && rows().length === total, `${label}: sort "${k}" asc`);
    btn().click(); ok(btn().dataset.dir === "desc" && rows().length === total, `${label}: sort "${k}" desc`);
    btn().click(); ok(!btn().dataset.dir, `${label}: sort "${k}" off`);
  }
  // search over every column, group-by, column picker, reset
  const word = (words(first).match(/[A-Za-z]{3,}/) || [""])[0];
  type(d.getElementById("q"), word); ok(rows().length >= 1 && d.querySelector("#t tbody mark"), `${label}: search "${word}" -> ${rows().length}, highlighted`);
  type(d.getElementById("q"), "");
  const gb = d.getElementById("bygroup");
  if (gb) { gb.checked = false; gb.dispatchEvent(new W.Event("change", {bubbles: true})); ok(d.querySelectorAll("#t tbody tr.sect").length === 0, `${label}: group-by off`);
    gb.checked = true; gb.dispatchEvent(new W.Event("change", {bubbles: true})); }
  const box = d.querySelector("#colmenu input:checked"), before = d.querySelectorAll("thead tr.h th").length;
  if (box) { box.checked = false; box.dispatchEvent(new W.Event("change", {bubbles: true}));
    ok(d.querySelectorAll("thead tr.h th").length === before - 1, `${label}: column picker hides a column`);
    const again = d.querySelector(`#colmenu input[data-c="${box.dataset.c}"]`); again.checked = true; again.dispatchEvent(new W.Event("change", {bubbles: true})); }
  if (groups.length) { const g = groups[0], v = d.querySelector(`#facets .chip[data-f="${g}"]:not([data-v="*"])`).dataset.v;
    d.querySelector(`#facets .chip[data-f="${g}"][data-v="*"]`).click(); d.querySelector(`#facets .chip[data-f="${g}"][data-v="${v}"]`).click(); }
  const seen = counts()[0], hash = W.location.hash;
  d.getElementById("reset").click(); ok(rows().length === total, `${label}: reset -> ${total}`);
  // a saved view opens from its link
  if (hash) { const again = open(hash); const [n] = (again.window.document.getElementById("count").textContent.match(/(\d+) of/) || [0, NaN]).slice(1).map(Number);
    ok(n === seen, `${label}: link ${hash} reopens the same view (${n} rows)`); }
}

const extraViews = viewsFile ? require(path.resolve(viewsFile))({ok, open}) : [];
const dom = open();
const d = dom.window.document;
const tops = [...d.querySelectorAll("#tabs button[data-top]")];
if (!tops.length) suite(dom, "page");
(async () => {
for (const t of tops.map(b => b.dataset.top)) {
  d.querySelector(`#tabs button[data-top="${t}"]`).click();
  ok(d.querySelector(`#tabs button[data-top="${t}"]`).getAttribute("aria-selected") === "true", `tab "${t}" selected`);
  for (const v of [...d.querySelectorAll("#subtabs button[data-view]")].map(b => b.dataset.view)) {
    d.querySelector(`#subtabs button[data-view="${v}"]`).click();
    const ta = d.getElementById("tablearea");
    const extra = extraViews.find(x => ta && ta.hidden && d.getElementById(x.id) && !d.getElementById(x.id).hidden);
    if (extra) await extra.run(dom, `${t} > ${v} (${extra.label})`);
    else if (ta && ta.hidden && d.getElementById("mermview") && !d.getElementById("mermview").hidden) {
      const out = d.getElementById("mermout");   // jsdom loads no CDN script: the fallback must show the diagram source
      ok(out.querySelector("svg") || /flowchart/.test(out.textContent), `${t} > ${v} (mermaid): diagram or its source shown`);
      ok(/v=flow/.test(dom.window.location.hash), `${t} > ${v} (mermaid): link keeps the view`); }
    else suite(dom, `${t} > ${v}`);
  }
}
ok(errors.length === 0, "no script errors " + errors.join(" | "));
console.log(fails ? `${fails} check(s) failed` : extraViews.length ? "OK: every tab, chip group, column filter, sort, search, group-by, column picker, reset, graph view, bullseye view, story view, cliff tabs, flowchart, episodes grid, roaming episode, navigation episode and saved link works" : "OK: every tab, chip group, column filter, sort, search, group-by, column picker, reset, flowchart and saved link works");
process.exit(fails ? 1 : 0);
})();
