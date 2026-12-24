// Screenshots of every tab of an interactive HTML table page (tables-md Rule 7), in light, dark and phone views.
//
//   node shoot_html_page.js path/to/index.html out_dir
//
// Needs playwright + a headless Chromium in a scratch folder (never the live venv or the system):
//   npm install playwright@1 && PLAYWRIGHT_BROWSERS_PATH=$PWD/browsers npx playwright install chromium
// On a minimal container Chromium may also need libraries the image lacks; unpack them into the scratch folder, no install:
//   apt-get download libnspr4 libnss3 libatk1.0-0t64 libatk-bridge2.0-0t64 libxcomposite1 libxdamage1 libatspi2.0-0t64
//   for f in *.deb; do dpkg -x "$f" libs; done
//   export LD_LIBRARY_PATH=$(find $PWD/libs -name "*.so*" -printf "%h\n" | sort -u | tr '\n' ':')
// Prints page errors and horizontal overflow (must be 0) per shot; then READ every image (research-skills:plot-standards).
const {chromium} = require("playwright");
const path = require("path");
(async () => {
  const [file, out] = process.argv.slice(2);
  const b = await chromium.launch();
  let bad = 0;
  for (const [name, w, h, scheme] of [["light", 1440, 1000, "light"], ["dark", 1440, 1000, "dark"], ["phone", 390, 844, "light"]]) {
    const p = await b.newPage({viewport: {width: w, height: h}, colorScheme: scheme});
    const errs = []; p.on("pageerror", e => errs.push(e.message));
    await p.goto("file://" + path.resolve(file)); await p.waitForTimeout(300);
    const tops = await p.$$eval("#tabs button[data-top]", bs => bs.map(x => x.dataset.top));
    for (const t of (tops.length ? tops : [null])) {
      if (t) await p.click(`#tabs button[data-top="${t}"]`);
      const views = await p.$$eval("#subtabs button[data-view]", bs => bs.map(x => x.dataset.view));
      for (const v of (views.length ? views : [null])) {
        if (v) await p.click(`#subtabs button[data-view="${v}"]`);
        await p.waitForTimeout(200);
        const shot = path.join(out, `${[t, v, name].filter(Boolean).join("_")}.png`);
        await p.screenshot({path: shot});
        const over = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        if (over > 0 || errs.length) bad++;
        console.log(`${shot}: page errors ${errs.length}, horizontal overflow ${over}px`);
      }
    }
    await p.close();
  }
  await b.close();
  process.exit(bad ? 1 : 0);
})();
