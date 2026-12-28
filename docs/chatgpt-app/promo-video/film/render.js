/* node render.js out.mp4 firstFrame lastFrame subframes [fps]
   FILM_PAGE=index-9x16.html renders the vertical film.
   Renders the output frames [first, last) with motion blur: every frame is the average of N moments within a 180 degree shutter. */
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const fs = require('fs');
(async () => {
  const [out, a, z, n, f] = process.argv.slice(2); const A = +a, Z = +z, N = +n || 4, FPS = +f || 60, SHUTTER = .5, PAGE = process.env.FILM_PAGE || 'index.html', TALL = /9x16/.test(PAGE);
  const b = await chromium.launch({ args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--disable-lcd-text', '--font-render-hinting=none'] });
  const p = await b.newPage({ viewport: TALL ? { width: 1080, height: 1920 } : { width: 1920, height: 1080 } }); let bad = 0; p.on('pageerror', e => { bad++; console.log('ERROR', e.message); });
  await p.goto('file://' + __dirname + '/' + PAGE + (process.env.FILM_QUERY || '')); await p.waitForFunction('window.READY', null, { timeout: 30000 });
  const cdp = await p.context().newCDPSession(p);
  const avg = N > 1 ? `tmix=frames=${N}:weights='${Array(N).fill(1).join(' ')}',select='eq(mod(n\\,${N})\\,${N - 1})',setpts=N/${FPS}/TB,` : '';
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(FPS * N), '-i', '-', '-vf', `${avg}format=yuv444p`, '-r', String(FPS), '-c:v', 'libx264', '-preset', 'veryfast', '-qp', '8', '-pix_fmt', 'yuv444p', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const t0 = Date.now(); let k = 0;
  for (let i = A; i < Z; i++) for (let s = 0; s < N; s++) {
    const t = Math.max(0, (i + (N > 1 ? (s / N) * SHUTTER : 0)) / FPS); await p.evaluate(t => seek(t), t);
    const r = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 97, optimizeForSpeed: true });
    if (!ff.stdin.write(Buffer.from(r.data, 'base64'))) await new Promise(q => ff.stdin.once('drain', q));
    if (++k % 60 === 0) fs.writeFileSync(out + '.progress', `${i - A + 1}/${Z - A} ${((Date.now() - t0) / k).toFixed(0)}ms`);
  }
  ff.stdin.end(); await new Promise(q => ff.on('close', q)); await b.close(); fs.writeFileSync(out + '.progress', `done ${Z - A} ${((Date.now() - t0) / k).toFixed(0)}ms errors ${bad}`); console.log(out, 'done', bad);
})();
