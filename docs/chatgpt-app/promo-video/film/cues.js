// writes every sound cue that the scenes declare
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'] }); const p = await b.newPage(); await p.goto('file://' + __dirname + '/index.html'); await p.waitForFunction('window.READY');
  const ev = await p.evaluate(() => F.events.sort((a, b) => a.t - b.t)); fs.writeFileSync(__dirname + '/cues.json', JSON.stringify(ev)); await b.close();
  const n = {}; ev.forEach(e => { n[e.type] = (n[e.type] || 0) + 1; }); console.log(ev.length, JSON.stringify(n));
})();
