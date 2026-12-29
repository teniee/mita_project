/* node prev.js out.mp4 first last [fps=30] [45]   quick small version of the film (540x960) */
const { chromium } = require('playwright'), { spawn } = require('child_process');
(async () => {
  const [out, a, z, fps = 30, v] = process.argv.slice(2), w = 540, h = 960; const br = await chromium.launch({ args: ['--allow-file-access-from-files', '--force-color-profile=srgb', '--disable-lcd-text'] }), p = await br.newPage({ viewport: { width: 1080, height: 1920 } }); p.on('pageerror', e => { console.log('ERROR', e.message); });
  await p.goto('file://' + __dirname + '/can-she-9x16.html' + (v ? '?45=1' : '')); await p.waitForFunction('window.READY', null, { timeout: 9000 });
  const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', fps, '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  await p.evaluate(([w, h]) => { window.S2 = document.createElement('canvas'); S2.width = w; S2.height = h; window.C2 = S2.getContext('2d'); }, [w, h]);
  for (let f = +a; f < +z; f++) { const r = await p.evaluate(async ([t, w, h]) => { try { await seek(t); } catch (e) { return 'ERR ' + e.stack; } C2.drawImage(document.querySelector('canvas'), 0, 0, w, h); return S2.toDataURL('image/jpeg', .93); }, [f / fps, w, h]); if (r.startsWith('ERR')) { console.log(f, r.slice(0, 300)); continue; } if (!ff.stdin.write(Buffer.from(r.slice(23), 'base64'))) await new Promise(k => ff.stdin.once('drain', k)); }
  ff.stdin.end(); await new Promise(k => ff.on('close', k)); await br.close();
})();
