/* every text with a digit that a viewer can see, sampled through the film -> figures.json */
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const [a, z, step, out] = process.argv.slice(2).map((v, i) => i < 3 ? +v : v);
  const PAGE = process.env.FILM_PAGE || 'index.html', TALL = /9x16/.test(PAGE); const b = await chromium.launch({ args: ['--allow-file-access-from-files'] }); const p = await b.newPage({ viewport: TALL ? { width: 1080, height: 1920 } : { width: 1920, height: 1080 } });
  await p.goto('file://' + __dirname + '/' + PAGE); await p.waitForFunction('window.READY', null, { timeout: 30000 });
  const rows = [];
  for (let t = a; t < z - 1e-6; t += step) {
    const r = await p.evaluate(t => {
      seek(t); const out = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
      const leaf = e => { for (const c of e.children) if (/\d/.test(c.textContent)) return false; return /\d/.test(e.textContent); };
      let e; while ((e = w.nextNode())) {
        if (!leaf(e) || /^(SCRIPT|STYLE)$/.test(e.tagName)) continue;
        let o = 1, q = e, ok = true; while (q && q !== document.documentElement) { const s = getComputedStyle(q); if (s.display === 'none' || s.visibility === 'hidden') { ok = false; break; } o *= +s.opacity; q = q.parentElement; }
        if (!ok || o < .35) continue; const b = e.getBoundingClientRect(); if (b.width < 3 || b.height < 4 || b.right < 0 || b.left > F.W || b.bottom < 0 || b.top > F.H) continue;
        out.push([e.textContent.replace(/\s+/g, ' ').trim(), +o.toFixed(2), Math.round(b.height), e.className && e.className.baseVal === undefined ? String(e.className) : '']);
      } return out;
    }, t);
    for (const x of r) rows.push([+t.toFixed(3), ...x]);
  }
  fs.writeFileSync(out, JSON.stringify(rows)); await b.close(); console.log(out, rows.length);
})();
