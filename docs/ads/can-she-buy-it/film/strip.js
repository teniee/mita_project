/* node strip.js outprefix firstBeat lastBeat stepBeats cols [45]   small frames in a row, to judge the movement */
const { chromium } = require('playwright');
(async () => {
  const [out, a, z, st, cols, v] = process.argv.slice(2); const L = []; for (let b = +a; b < +z - 1e-9; b += +st) L.push(b); const cw = 150, ch = 267;
  const br = await chromium.launch({ args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--disable-lcd-text'] }), p = await br.newPage({ viewport: { width: 1080, height: 1920 } }); p.on('pageerror', e => console.log('ERROR', e.message));
  await p.goto('file://' + __dirname + '/can-she-9x16.html' + (v ? '?45=1' : '')); await p.waitForFunction('window.READY', null, { timeout: 9000 }); const R = [];
  for (const s of L) { const r = await p.evaluate(async q => { try { await seek(q * B); } catch (e) { return 'ERR ' + e.stack; } const c = document.createElement('canvas'); c.width = 300; c.height = 533; c.getContext('2d').drawImage(document.querySelector('canvas'), 0, 0, 300, 533); return c.toDataURL('image/jpeg', .86); }, s); if (r.startsWith('ERR')) { console.log(s, r.slice(0, 300)); R.push(''); } else R.push(r); }
  const q = await br.newPage({ viewport: { width: cols * cw, height: Math.ceil(L.length / cols) * ch } }); await q.setContent('<style>body{margin:0;display:flex;flex-wrap:wrap;background:#fff}div{position:relative;line-height:0}span{position:absolute;left:2px;top:2px;background:#000;color:#fff;font:11px/14px sans-serif;padding:0 3px}</style>' + R.map((r, i) => `<div><img width=${cw} height=${ch} src="${r}"><span>${+L[i].toFixed(3)}</span></div>`).join('')); await q.waitForTimeout(250); await q.screenshot({ path: out, type: 'jpeg', quality: 86 }); await br.close();
})();
