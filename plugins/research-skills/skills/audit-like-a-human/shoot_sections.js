// shoot_sections.js: layer 1 of /audit-like-a-human.
//   node shoot_sections.js <site dir> <out dir> [--tab body|<panel id>] [--zones PST,PDT] [--theme-key key] [--scheme dark|light] [--only id1,id2] [--page index.html] [--width 1440] [--open "#id1,#id2"] [--hash "#frag"]
// --width N: window width in px (default 1440; the lint rule L8 is judged at that width). --hash: load the page with this fragment. --scenes file.json: shoot only these scenes (reload, optional hash, open the listed <details> by css selector, click the listed selectors in order, then one picture of the section "section" id): [{"name":"closed","section":"d0films","hash":"#day0","open":["#d0films details"],"click":["button[data-chore=T10]"]}]
// Opens <site dir>/index.html at 1440x900, device scale 1 (a reader's screen, never zoomed), picks the tab, and saves ONE PNG per section:
// each table or chart of the viewer (chosen through the left panel one by one), the header, every other section, and every <details>
// of a section (opened alone). Tall sections are saved whole. Writes <out dir>/sections.json with metrics and layer-1 findings L1..L8.
// Run it through shoot.sh (a scratch Playwright folder, so nothing is installed into a project environment).
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

// ---- in-page lint: runs in the browser on one element (the section) ----
function lintSection(root, opt) {
  const ZONES = (opt && opt.zones) || [];
  const W = innerWidth, H = opt.vh;
  const findings = [];
  const add = (rule, kind, reason, n) => findings.push({ rule, kind, reason, n: n || 1 });
  const short = (s, k) => { s = (s || '').replace(/\s+/g, ' ').trim(); return s.length > (k || 40) ? s.slice(0, (k || 40) - 1) + '…' : s; };
  const vis = (el) => { try { return el.checkVisibility ? el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) : el.getClientRects().length > 0; } catch (e) { return true; } };
  const inter = (a, b) => ({ l: Math.max(a.l, b.l), t: Math.max(a.t, b.t), r: Math.min(a.r, b.r), b: Math.min(a.b, b.b) });
  const R = (r) => ({ l: r.left, t: r.top, r: r.right, b: r.bottom });
  const describe = (el) => { let s = el.tagName.toLowerCase(); if (el.id) s += '#' + el.id; else if (typeof el.className === 'string' && el.className.trim()) s += '.' + el.className.trim().split(/\s+/)[0]; return s; };
  const clipOf = (node) => { // visible clip rect from overflow-clipping ancestors inside the page
    let c = null;
    for (let a = node; a && a !== document.body && a !== document.documentElement; a = a.parentElement) {
      if (a.tagName === 'svg' || a.namespaceURI === 'http://www.w3.org/2000/svg') { if (a.tagName !== 'svg') continue; }
      const cs = getComputedStyle(a);
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') { const r = R(a.getBoundingClientRect()); c = c ? inter(c, r) : r; }
    }
    return c;
  };

  // ---- text boxes ----
  const boxes = []; const seenSvg = new Set();
  const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let words_total = 0, words_prose = 0;
  const NOPROSE = 'button,label,summary,th,td,svg,select,option,input,textarea,h1,h2,h3,h4,figcaption';
  let longP = { w: 0, t: '' };
  for (let n; (n = tw.nextNode());) {
    const s = n.nodeValue; if (!/\S/.test(s)) continue;
    const p = n.parentElement; if (!p || p.closest('script,style,title,noscript,template,option,[hidden]')) continue;
    const svgText = p.closest('svg text');
    const el = svgText || p;
    if (!vis(el)) continue;
    const toks = s.split(/\s+/).filter((w) => /[A-Za-z0-9]{2}/.test(w)).length;
    words_total += toks;
    if (!p.closest(NOPROSE)) words_prose += toks;
    let rects = [], fs;
    if (svgText) {
      if (seenSvg.has(svgText)) continue; seenSvg.add(svgText);
      rects = [svgText.getBoundingClientRect()];
      const ctm = svgText.getScreenCTM(); fs = parseFloat(getComputedStyle(svgText).fontSize) * (ctm ? Math.abs(ctm.a) : 1);
    } else {
      const rg = document.createRange(); rg.selectNodeContents(n); rects = [...rg.getClientRects()];
      fs = parseFloat(getComputedStyle(p).fontSize);
    }
    const text = svgText ? svgText.textContent : s;
    const clip = clipOf(el);
    for (const rr of rects) {
      if (rr.width < 2 || rr.height < 2) continue;
      let b = R(rr); let cut = false;
      if (clip) { const i = inter(b, clip); if (i.r <= i.l || i.b <= i.t) { cut = true; continue; } b = i; }
      boxes.push({ text: short(text, 30), b, fs, svg: !!svgText, node: svgText || n, el });
    }
  }

  // L1 overlap of visible text boxes
  boxes.sort((x, y) => x.b.t - y.b.t);
  const pairs = [];
  for (let i = 0; i < boxes.length; i++) {
    const A = boxes[i]; const ah = A.b.b - A.b.t;
    for (let j = i + 1; j < boxes.length; j++) {
      const B = boxes[j]; if (B.b.t > A.b.b) break;
      if (A.node === B.node) continue;
      const bh = B.b.b - B.b.t;
      const a = { l: A.b.l, r: A.b.r, t: A.b.t + ah * 0.15, b: A.b.b - ah * 0.15 };
      const b = { l: B.b.l, r: B.b.r, t: B.b.t + bh * 0.15, b: B.b.b - bh * 0.15 };
      const i2 = inter(a, b); const iw = i2.r - i2.l, ih = i2.b - i2.t;
      if (iw < 3 || ih < 2) continue;
      const area = iw * ih, mn = Math.min((a.r - a.l) * (a.b - a.t), (b.r - b.l) * (b.b - b.t));
      if (mn > 0 && area / mn > 0.25) pairs.push(A.text + '" over "' + B.text);
    }
  }
  if (pairs.length) add('L1', 'overlap', pairs.length + ' pair(s) of text overlap, e.g. "' + pairs.slice(0, 3).join('"; "') + '"', pairs.length);

  // L1 cut text, columns out of view
  const all = [root, ...root.querySelectorAll('*')];
  const cutList = [], colList = [];
  for (const el of all) {
    if (el.namespaceURI === 'http://www.w3.org/2000/svg' || el === document.body || el === document.documentElement) continue;
    if (!vis(el)) continue;
    const cs = getComputedStyle(el); const cw = el.clientWidth, sw = el.scrollWidth;
    if (cw > 0 && sw > cw + 2) {
      if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') {
        const tb = el.querySelector('table'); let hid = 0, cols = 0;
        if (tb) { const row = tb.querySelector('tbody tr') || tb.querySelector('tr'); const bl = el.getBoundingClientRect(); if (row) for (const c of row.children) { cols++; if (c.getBoundingClientRect().left >= bl.right - 2) hid++; } }
        colList.push(describe(el) + ' shows ' + cw + ' px of ' + sw + ' px of content (' + Math.round(100 * (sw - cw) / sw) + '% out of view' + (tb ? '; table, ' + hid + ' of ' + cols + ' columns fully out of view' : '') + ')');
      } else if ((cs.overflowX === 'hidden' || cs.overflowX === 'clip') && (el.innerText || '').trim()) {
        cutList.push(describe(el) + ' cuts ' + (sw - cw) + ' px of "' + short(el.innerText, 24) + '"');
      }
    }
    const ch = el.clientHeight, sh = el.scrollHeight;
    if ((cs.overflowY === 'hidden' || cs.overflowY === 'clip') && ch >= 8 && sh > ch + 2 && (el.innerText || '').trim() && el.tagName !== 'DETAILS') cutList.push(describe(el) + ' cuts ' + (sh - ch) + ' px of height of "' + short(el.innerText, 24) + '"');
  }
  if (colList.length) add('L1', 'columns_out_of_view', 'a box is narrower than its content: ' + colList.slice(0, 2).join('; '), colList.length);
  if (cutList.length) add('L1', 'cut_text', 'text is cut by its container: ' + cutList.slice(0, 2).join('; '), cutList.length);

  // L2 spill: section taller than 2 screens (a scroll box counts as its box: its rect is already the box)
  const rr = root.getBoundingClientRect();
  const screens = rr.height / H;
  if (screens > 2) add('L2', 'spill', 'section is ' + rr.height.toFixed(0) + ' px tall, ' + screens.toFixed(2) + ' screens of ' + H + ' px (limit 2)', 1);

  // L3 small text
  const small = new Map(); let minfs = 99;
  for (const b of boxes) {
    if (!(b.fs > 0)) continue; if (b.fs < minfs) minfs = b.fs;
    if (b.fs < 12 - 1e-6) { const k = b.fs.toFixed(1); if (!small.has(k)) small.set(k, { n: 0, t: b.text }); small.get(k).n++; }
  }
  if (small.size) { const tot = [...small.values()].reduce((s, x) => s + x.n, 0); const ex = [...small.entries()].sort((a, b) => parseFloat(a[0]) - parseFloat(b[0])).slice(0, 2).map(([k, v]) => k + ' px "' + v.t + '" x' + v.n); add('L3', 'small_text', tot + ' text box(es) under 12 px, smallest ' + ex.join('; '), tot); }
  const imgs = [...root.querySelectorAll('img')].filter((i) => vis(i) && i.naturalWidth > 0);
  for (const i of imgs) { const sc = i.getBoundingClientRect().width / i.naturalWidth; if (sc < 0.5) add('L3', 'picture_shrunk', 'a picture is drawn at ' + Math.round(sc * 100) + '% of its native size (' + i.naturalWidth + ' px shown in ' + Math.round(i.getBoundingClientRect().width) + ' px): text inside it shrinks the same way', 1); }

  // L4 text dump
  if (words_prose > 250) add('L4', 'dump', words_prose + ' words of prose outside table cells (limit 250)', words_prose);
  let maxCell = { w: 0, t: '' }, nCell = 0;
  for (const c of root.querySelectorAll('td,th')) { if (!vis(c)) continue; const w = (c.innerText || '').split(/\s+/).filter(Boolean).length; if (w > 12) { nCell++; if (w > maxCell.w) maxCell = { w, t: c.innerText }; } }
  if (nCell) add('L4', 'long_cell', nCell + ' table cell(s) over 12 words, longest ' + maxCell.w + ' words: "' + short(maxCell.t, 50) + '"', nCell);
  for (const p of root.querySelectorAll('p,li')) { if (!vis(p) || p.closest('table,button,label,summary')) continue; const w = (p.innerText || '').split(/\s+/).filter(Boolean).length; if (w > longP.w) longP = { w, t: p.innerText }; }
  if (longP.w > 60) add('L4', 'long_paragraph', 'one paragraph or list item holds ' + longP.w + ' words: "' + short(longP.t, 50) + '"', 1);

  // L5 repeated controls, legends, labels
  const CTRL = 'button,input[type=checkbox],input[type=radio],select,[role=button],[role=tab]';
  const CAPS = 'h2,h3,h4,h5,h6,b,strong,legend,[class*=cap],[class*=grp-t]';
  const groups = [];
  for (const cap of root.querySelectorAll(CAPS)) {
    if (!vis(cap)) continue; const ct = (cap.textContent || '').trim(); if (!ct || ct.split(/\s+/).length > 3) continue;
    const ctrls = [];
    for (let s = cap.nextElementSibling; s; s = s.nextElementSibling) {
      if (s.matches(CAPS)) break;
      if (s.matches(CTRL)) ctrls.push(s); ctrls.push(...s.querySelectorAll(CTRL));
    }
    const vc = ctrls.filter((c) => vis(c.matches('input') && c.closest('label') ? c.closest('label') : c));
    if (vc.length >= 2) {
      const labels = vc.map((c) => { let t = (c.closest('label') || c).textContent || c.value || c.getAttribute('aria-label') || ''; return t.replace(/\s+/g, ' ').trim(); }).filter(Boolean);
      const where = cap.closest('aside') ? 'left panel' : (cap.closest('figure,[class*=hbix],[class*=plot],svg') ? 'the chart\'s own chips' : describe(cap.parentElement));
      groups.push({ cap: ct, key: ct.toLowerCase().replace(/[^a-z]/g, '').replace(/s$/, ''), labels, where, n: vc.length });
    }
  }
  const dup = [];
  for (let i = 0; i < groups.length; i++) for (let j = i + 1; j < groups.length; j++) {
    const a = groups[i], b = groups[j];
    const shared = a.labels.filter((x) => b.labels.includes(x)).length;
    if ((a.key && a.key === b.key) || (shared >= 3 && shared >= 0.5 * Math.min(a.labels.length, b.labels.length)))
      dup.push('"' + a.cap + '" (' + a.n + ' choices, ' + a.where + ') and "' + b.cap + '" (' + b.n + ' choices, ' + b.where + ')');
  }
  if (dup.length) add('L5', 'duplicate_filter', 'the same filter is offered twice on screen: ' + dup.slice(0, 3).join('; '), dup.length);
  const legs = [];
  for (const lg of root.querySelectorAll('legend,[class*=legend],[class*=leg-],[class*=-leg]')) {
    if (!vis(lg)) continue; const seen = {};
    for (const c of lg.children) { const t = (c.textContent || '').replace(/\s+/g, ' ').trim(); if (!t) continue; seen[t] = (seen[t] || 0) + 1; }
    for (const [t, k] of Object.entries(seen)) if (k >= 2) legs.push('"' + short(t, 24) + '" x' + k);
  }
  if (legs.length) add('L5', 'duplicate_legend_entry', 'the same legend entry appears twice: ' + legs.slice(0, 3).join(', '), legs.length);
  const NUMERIC = /^[\s\d.,\-–+%$€£/×x:()*✔✗●·−]+$/;
  const reps = [];
  for (const sv of root.querySelectorAll('svg')) {
    if (!vis(sv)) continue; const cnt = {};
    for (const t of sv.querySelectorAll('text')) { const s = (t.textContent || '').replace(/\s+/g, ' ').trim(); if (!s || NUMERIC.test(s) || !vis(t)) continue; cnt[s] = (cnt[s] || 0) + 1; }
    for (const [s, k] of Object.entries(cnt)) if (k >= 4) reps.push('"' + short(s, 24) + '" x' + k);
  }
  if (reps.length) add('L5', 'repeated_label', 'the same label is written 4 or more times in one chart: ' + reps.slice(0, 3).join(', '), reps.length);

  // L6 number scraped from text: a plotted mark whose tooltip holds a table cell that is a sentence
  const cells = [];
  for (const c of root.querySelectorAll('td')) { if (!c.previousElementSibling) continue; /* first cell of a row is its row label (a name), not a data cell; same split as th scope=row in axe and WCAG H63 */ const t = (c.innerText || '').replace(/\s+/g, ' ').trim(); const w = t.split(/\s+/).filter((x) => /[A-Za-z]{2}/.test(x)).length; if (w > 3) cells.push(t); }
  const scraped = new Map();
  if (cells.length) {
    for (const sv of root.querySelectorAll('svg')) {
      if (!vis(sv)) continue;
      for (const ti of sv.querySelectorAll('title')) {
        const tt = (ti.textContent || '').replace(/\s+/g, ' ').trim(); const mark = ti.parentElement;
        const hit = cells.find((c) => tt.includes(c) && !tt.startsWith(c + ':')); /* a cell that is the tooltip's own label (a name in a data column, e.g. 'Intervals separate from') is a label, not the source of the bar length */
        if (!hit) continue;
        let val = ''; const nx = mark && mark.nextElementSibling; if (nx && nx.tagName === 'text') val = nx.textContent.trim();
        if (!scraped.has(hit)) scraped.set(hit, { n: 0, val });
        scraped.get(hit).n++;
      }
    }
  }
  if (scraped.size) { const tot = [...scraped.values()].reduce((s, x) => s + x.n, 0); const ex = [...scraped.entries()].slice(0, 2).map(([k, v]) => 'a bar' + (v.val ? ' of length ' + v.val : '') + ' drawn from the sentence "' + short(k, 40) + '" x' + v.n); add('L6', 'number_from_text', tot + ' plotted mark(s) take their number from a sentence cell: ' + ex.join('; '), tot); }

  // L7 clock: a time in UTC, or (when --zones is given) a time not followed by one of those zones
  let txt = root.innerText || '';
  for (const t of root.querySelectorAll('svg title')) txt += '\n' + (t.textContent || '');
  for (const t of root.querySelectorAll('[title]')) txt += '\n' + t.getAttribute('title');
  const bad = [];
  for (const m of txt.matchAll(/\b(UTC|GMT)\b|\b\d{1,2}:\d{2}(:\d{2})?\s?Z\b|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}[^\s]*|\+00:?00\b|\d{4}-\d{2}-\d{2} \d{2}:\d{2}(:\d{2})?/g)) {
    const after = txt.slice(m.index + m[0].length, m.index + m[0].length + 12);
    if (ZONES.length && new RegExp('^\\s*(AM|PM)?\\s*(' + ZONES.join('|') + ')\\b').test(after)) continue;
    bad.push(short(txt.slice(Math.max(0, m.index - 14), m.index + m[0].length + 6), 40));
  }
  if (bad.length) add('L7', 'utc_clock', bad.length + ' time(s) shown ' + (ZONES.length ? 'without ' + ZONES.join(' or ') : 'in UTC or as a raw timestamp') + ', e.g. "' + bad.slice(0, 2).join('", "') + '"', bad.length);

  // L8 text or a box runs past the right or left edge of the window (W = the window width of this shot, 1440 by default)
  const off = boxes.filter((b) => b.b.r > W + 1 || b.b.l < -1);
  if (off.length) add('L8', 'sideways', off.length + ' text box(es) run past the screen edge (' + W + ' px wide), e.g. "' + off[0].text + '"', off.length);
  const offBox = [];
  for (const el of root.querySelectorAll('*')) {
    if (el.namespaceURI === 'http://www.w3.org/2000/svg' || !vis(el)) continue;
    const tg = el.tagName; if (/^(SCRIPT|STYLE|SOURCE|TRACK|BR|OPTION|TEMPLATE)$/.test(tg)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 8 || r.height < 4) continue;
    if (!(r.right > W + 1 || r.left < -1)) continue;
    const cl = el.parentElement ? clipOf(el.parentElement) : null;
    if (cl && cl.r <= W + 1 && cl.l >= -1) continue;                 // scrolled or cut inside a box that sits in the window: judged by L1
    const cs = getComputedStyle(el); const bordered = /^(VIDEO|IMG|CANVAS|IFRAME|TABLE|SVG|DETAILS|SUMMARY|BUTTON|ASIDE|FIGURE)$/.test(tg) || parseFloat(cs.borderTopWidth) > 0 || parseFloat(cs.borderLeftWidth) > 0 || (cs.backgroundColor && cs.backgroundColor !== 'rgba(0, 0, 0, 0)');
    if (bordered) offBox.push(describe(el) + ' ends at ' + Math.round(r.right) + ' px');
  }
  if (offBox.length) add('L8', 'box_past_edge', offBox.length + ' box(es) run past the window edge (' + W + ' px wide), e.g. ' + offBox.slice(0, 2).join('; '), offBox.length);

  const tables = [...root.querySelectorAll('table')].filter(vis).length;
  const svgs = [...root.querySelectorAll('svg')].filter((s) => vis(s) && s.getBoundingClientRect().width > 80).length;
  return { metrics: { height: Math.round(rr.height), width: Math.round(rr.width), screens: +screens.toFixed(2), words_prose, words_total, min_font_px: minfs === 99 ? null : +minfs.toFixed(1), tables, charts: svgs, text_boxes: boxes.length }, findings };
}

(async () => {
  const args = process.argv.slice(2);
  const pos = args.filter((a, i) => !a.startsWith('--') && !(i > 0 && ['--tab', '--scheme', '--theme', '--theme-key', '--zones', '--only', '--page', '--width', '--hash', '--scenes'].includes(args[i - 1])));
  const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
  const base = process.env.ORIG_PWD || process.cwd();
  const [siteDir0, outDir0] = pos;
  const siteDir = siteDir0 && path.resolve(base, siteDir0), outDir = outDir0 && path.resolve(base, outDir0);
  if (!siteDir || !outDir) { console.error('usage: node shoot_sections.js <site dir> <out dir> [--tab body|<panel id>] [--zones PST,PDT] [--scheme dark|light] [--theme dark|light] [--only id,id] [--page index.html] [--width 1440] [--hash #frag]'); process.exit(2); }
  const tab = opt('--tab', 'body'), scheme = opt('--scheme', 'dark'), page_name = opt('--page', 'index.html');
  const ZONES = opt('--zones', '').split(',').map((z) => z.trim()).filter(Boolean);
  const only = opt('--only', '') ? opt('--only', '').split(',') : null;
  fs.mkdirSync(outDir, { recursive: true });
  const VW = parseInt(opt('--width', '1440'), 10) || 1440, VH = 900;
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: VW, height: VH }, deviceScaleFactor: 1, colorScheme: scheme });
  const p = await ctx.newPage();
  const themeArg = opt('--theme', ''); if (themeArg === 'dark' || themeArg === 'light') await ctx.addInitScript(([k, t]) => { try { localStorage.setItem(k, t); } catch (e) {} }, [opt('--theme-key', 'theme'), themeArg]);   // the reader's remembered theme choice (localStorage key from --theme-key): shoot the page in the theme a click would set
  const hashArg = opt('--hash', ''); await p.goto('file://' + path.resolve(siteDir, page_name) + (hashArg ? (hashArg.startsWith('#') ? hashArg : '#' + hashArg) : '#' + tab)); await p.waitForTimeout(1500);
  // pick the tab: a panel id like day3 is opened by its button #tab3, or by the button whose aria-controls names it
  const picked = await p.evaluate((tab) => {
    const panel = document.getElementById(tab); if (!panel) return 'no_panel';
    const num = tab.replace(/^day/, ''); const btn = document.getElementById('tab' + num) || document.querySelector('[aria-controls="' + tab + '"]');
    if (btn) btn.click(); return panel.hidden ? 'hidden' : 'ok';
  }, tab);
  await p.waitForTimeout(600);
  const rows = []; let seq = 0;
  const pad = (n) => String(n).padStart(2, '0');
  const wantOnly = (id) => !only || only.includes(id);

  async function capture(sel, id, title, kind, extra) {
    if (!wantOnly(id)) return;
    const h = await p.evaluateHandle(sel.fn, sel.arg);
    const el = h.asElement(); if (!el) { console.error('skip (no element)', id); return; }
    await el.evaluate((e) => e.scrollIntoView({ block: 'start' })); await p.waitForTimeout(250);
    await el.evaluate(async (e) => { const ims = [...e.querySelectorAll('img')]; await Promise.race([Promise.all(ims.map((i) => i.complete ? 1 : new Promise((r) => { i.onload = i.onerror = r; }))), new Promise((r) => setTimeout(r, 4000))]); });
    const res = await el.evaluate(lintSection, { vh: VH, zones: ZONES });
    await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(150); // sticky bars then sit at the page top, never over the section
    const bb = await el.evaluate((e) => { const r = e.getBoundingClientRect(); return { x: 0, y: Math.max(0, r.top + scrollY - 6), w: document.documentElement.clientWidth, h: r.height + 12 }; });
    seq++;
    const png = pad(seq) + '_' + id.replace(/[^A-Za-z0-9_.-]+/g, '_') + '.png';
    await p.screenshot({ path: path.join(outDir, png), fullPage: true, clip: { x: bb.x, y: bb.y, width: bb.w, height: Math.min(bb.h, 15000) } });
    rows.push({ id, title, kind, png, metrics: res.metrics, findings: res.findings, ...(extra || {}) });
    console.log(JSON.stringify({ id, h: res.metrics.height, screens: res.metrics.screens, findings: res.findings.map((f) => f.rule + ':' + f.kind) }));
    await h.dispose();
  }

  const scenesFile = opt('--scenes', '');
  if (scenesFile) {   // scene mode: one picture per scene, the page reloaded for each so no state leaks
    const scenes = JSON.parse(fs.readFileSync(path.resolve(base, scenesFile), 'utf8'));
    for (const sc of scenes) {
      await p.goto('file://' + path.resolve(siteDir, page_name) + (sc.hash || '#' + tab)); await p.reload(); await p.waitForTimeout(1200);
      await p.evaluate((tab) => { const num = tab.replace(/^day/, ''); const btn = document.getElementById('tab' + num); if (btn) btn.click(); }, tab); await p.waitForTimeout(500);
      for (const sel of (sc.open || [])) await p.evaluate((q) => { const e = document.querySelector(q); if (e) e.open = true; }, sel);
      for (const sel of (sc.click || [])) { const ok = await p.evaluate((q) => { const e = document.querySelector(q); if (!e) return false; e.click(); return true; }, sel); if (!ok) console.error('scene ' + sc.name + ': no element for ' + sel); await p.waitForTimeout(350); }
      await p.waitForTimeout(500);
      await capture({ fn: (id) => document.getElementById(id), arg: sc.section }, 'scene_' + sc.name, sc.title || sc.name, 'scene', { scene: sc });
      { const pgs = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })); const last = rows[rows.length - 1]; if (last && pgs.sw > pgs.cw + 1) last.findings.push({ rule: 'L8', kind: 'page_scrolls_sideways', reason: 'the page is ' + pgs.sw + ' px wide in a ' + pgs.cw + ' px window: it scrolls sideways', n: 1 }); }
    }
    const pg0 = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
    rows.push({ id: '_page', title: 'whole page (sideways scroll)', kind: 'page', png: '', metrics: { scrollWidth: pg0.sw, clientWidth: pg0.cw }, findings: pg0.sw > pg0.cw + 1 ? [{ rule: 'L8', kind: 'page_scrolls_sideways', reason: 'the page is ' + pg0.sw + ' px wide in a ' + pg0.cw + ' px window: it scrolls sideways', n: 1 }] : [] });
    const stamp0 = new Date().toLocaleString('en-US', { timeZone: 'America/Los_Angeles', timeZoneName: 'short' });
    fs.writeFileSync(path.join(outDir, 'sections.json'), JSON.stringify({ site: path.resolve(siteDir), page: page_name, tab, viewport: [VW, VH], scale: 1, scheme, created_pst: stamp0, scenes: scenesFile, sections: rows }, null, 1));
    console.log('WROTE ' + path.join(outDir, 'sections.json') + ' sections=' + rows.length); await b.close(); return;
  }
  if (picked === 'no_panel' && tab !== 'body') { console.error('no panel #' + tab); await b.close(); process.exit(3); }
  // sections of the tab: panel > .wrap (or the panel itself) children, or body > section for fixtures
  const secInfo = await p.evaluate((tab) => {
    const pn = document.getElementById(tab) || document.body; const w = pn.querySelector(':scope > .wrap') || pn; const out = [];
    [...w.children].forEach((c, i) => {
      if (/^(STYLE|SCRIPT|NOSCRIPT|TEMPLATE)$/.test(c.tagName)) return;
      const r = c.getBoundingClientRect(); if (r.height < 2) return;
      const h = c.querySelector(':scope > h1, :scope > h2, :scope > h3');
      const viewer = !!c.querySelector('button[data-t]');
      out.push({ i, tag: c.tagName, id: c.id || '', title: (h ? h.textContent : (c.querySelector('summary') ? c.querySelector('summary').textContent : c.tagName)).replace(/\s+/g, ' ').trim(), viewer, details: [...c.querySelectorAll(':scope > details')].map((d, k) => ({ k, id: d.id || '', title: (d.querySelector('summary') ? d.querySelector('summary').textContent : 'details').replace(/\s+/g, ' ').trim() })) });
    });
    return out;
  }, tab);

  const closeAll = () => p.evaluate((tab) => { for (const d of (document.getElementById(tab) || document.body).querySelectorAll('details')) d.open = false; }, tab);
  for (const s of secInfo) {
    const sid = s.id || ('sec' + s.i + '_' + s.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 24));
    const nth = (tabx, i) => ({ fn: ([t, i]) => { const pn = document.getElementById(t) || document.body; const w = pn.querySelector(':scope > .wrap') || pn; return w.children[i]; }, arg: [tabx, i] });
    if (s.viewer) {
      // a viewer that sits inside a closed <details> is opened first; otherwise every table and chart picture is an empty strip and layer 1 has nothing to measure
      await p.evaluate(([t, i]) => { const pn = document.getElementById(t) || document.body; const w = pn.querySelector(':scope > .wrap') || pn; w.children[i].querySelectorAll(':scope > details').forEach((d) => { d.open = true; }); }, [tab, s.i]);
      await p.waitForTimeout(400);
      const list = await p.evaluate(([t, i]) => { const pn = document.getElementById(t) || document.body; const w = pn.querySelector(':scope > .wrap') || pn; return [...w.children[i].querySelectorAll('button[data-t]')].filter((b) => b.closest('aside, .d0tl, [role=group]')).map((b) => ({ t: b.getAttribute('data-t'), title: b.textContent.replace(/\s+/g, ' ').trim() })); }, [tab, s.i]);
      for (const it of list) {
        const id = 't' + pad(parseInt(it.t, 10) || 0);
        if (!wantOnly(id)) continue;
        await p.evaluate(([t, i, tn]) => { const pn = document.getElementById(t) || document.body; const w = pn.querySelector(':scope > .wrap') || pn; w.children[i].querySelector('button[data-t="' + tn + '"]').click(); }, [tab, s.i, it.t]);
        await p.waitForTimeout(800);
        await capture(nth(tab, s.i), id, it.title, 'viewer');
      }
    } else {
      await closeAll(); await p.waitForTimeout(150);
      await capture(nth(tab, s.i), sid, s.title, s.tag === 'HEADER' ? 'header' : 'section');
      for (const d of s.details) {
        const did = sid + '/' + (d.id || ('d' + d.k));
        if (!wantOnly(did)) continue;
        await closeAll();
        await p.evaluate(([t, i, k]) => { const pn = document.getElementById(t) || document.body; const w = pn.querySelector(':scope > .wrap') || pn; w.children[i].querySelectorAll(':scope > details')[k].open = true; }, [tab, s.i, d.k]);
        await p.waitForTimeout(500);
        await capture({ fn: ([t, i, k]) => { const pn = document.getElementById(t) || document.body; const w = pn.querySelector(':scope > .wrap') || pn; return w.children[i].querySelectorAll(':scope > details')[k]; }, arg: [tab, s.i, d.k] }, did, d.title, 'details');
      }
      await closeAll();
    }
  }
  // page level: does the page scroll sideways?
  const pg = await p.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }));
  const pageFindings = pg.sw > pg.cw + 1 ? [{ rule: 'L8', kind: 'page_scrolls_sideways', reason: 'the page is ' + pg.sw + ' px wide in a ' + pg.cw + ' px window: it scrolls sideways', n: 1 }] : [];
  const stamp = new Date().toLocaleString('en-US', { timeZone: 'America/Los_Angeles', timeZoneName: 'short' });
  rows.push({ id: '_page', title: 'whole page (sideways scroll)', kind: 'page', png: '', metrics: { scrollWidth: pg.sw, clientWidth: pg.cw }, findings: pageFindings });
  fs.writeFileSync(path.join(outDir, 'sections.json'), JSON.stringify({ site: path.resolve(siteDir), page: page_name, tab, viewport: [VW, VH], scale: 1, scheme, created_pst: stamp, sections: rows }, null, 1));
  console.log('WROTE ' + path.join(outDir, 'sections.json') + ' sections=' + rows.length);
  await b.close();
})();
