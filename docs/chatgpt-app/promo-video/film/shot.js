// [FILM_PAGE=index-9x16.html] node shot.js out.png cols t1 t2 ... : contact sheet of frames (for my review). Every run writes its frames into a new folder.
const { chromium } = require('playwright'); const fs = require('fs'); const path = require('path'); const { execFileSync } = require('child_process');
(async () => {
  const [out, cols, ...ts] = process.argv.slice(2);
  const frames = path.join(path.dirname(out), 'frames'); fs.mkdirSync(frames, { recursive: true }); const dir = fs.mkdtempSync(path.join(frames, path.basename(out, '.png') + '-'));
  const b = await chromium.launch({ args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--disable-lcd-text', '--font-render-hinting=none'] });
  const PAGE = process.env.FILM_PAGE || 'index.html', TALL = /9x16/.test(PAGE); const p = await b.newPage({ viewport: TALL ? { width: 1080, height: 1920 } : { width: 1920, height: 1080 } });
  p.on('pageerror', e => console.log('ERROR', e.message, (e.stack || '').split('\n')[1])); p.on('console', m => m.type() === 'error' && console.log('console', m.text()));
  await p.goto('file://' + __dirname + '/' + PAGE + (process.env.FILM_QUERY || '')); await p.waitForFunction('window.READY', null, { timeout: 15000 });
  const cdp = await p.context().newCDPSession(p); let i = 0; const t0 = Date.now();
  for (const t of ts) { await p.evaluate(t => seek(t), +t); const r = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true }); fs.writeFileSync(path.join(dir, String(i++).padStart(3, '0') + '.png'), Buffer.from(r.data, 'base64')); }
  console.log(((Date.now() - t0) / ts.length).toFixed(0), 'ms/frame', dir); await b.close();
  const w = +cols === 1 ? 1600 : Math.floor(1920 / cols);
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', '1', '-i', path.join(dir, '%03d.png'), '-vf', `scale=${w}:-2:flags=lanczos,tile=${cols}x${Math.ceil(ts.length / cols)}:padding=6:color=0x888888`, '-frames:v', '1', out]);
})();
