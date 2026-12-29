/* node render.js out.mp4 sound.wav|- [45] [firstFrame lastFrame]
   Draws the film in several browsers at once and encodes it in one go, so nothing big has to lie on the disk in between.
   A frame is the mean of several moments within a 180 degree shutter: 4 where little moves, 16 in the quickest moves, else 8.
   45: the 4:5 layout, 1080 x 1350. */
'use strict';
const { chromium } = require('playwright'), { spawn } = require('child_process'), fs = require('fs');
const FPS = 60, CHUNK = 5, WORK = +(process.env.WORK || 5), AHEAD = 3 * WORK, TL = new Function(fs.readFileSync(__dirname + '/tl.js', 'utf8') + ';return TL')(), U = TL.cut, SAY = new Function(fs.readFileSync(__dirname + '/say.js', 'utf8') + ';return SAY')(), word = (l, i) => TL.vo[l] + SAY[l].w[i][1];
const QUIET = [[5.4, 6.1], [7.0, 7.6], [9.6, 10.1], [13.2, 13.9], [15.2, 15.9], [18.2, 18.6], [29.2, 29.5], [31, 32]];      // seconds
const FAST = [[0, .12], ...TL.ring.map(r => [r, r + .42]), [U.look - .12, U.look + .2], [U.pick - .02, U.pick + .3], ...['slide', 'a1', 'b3', 'a2', 'b4', 'a3', 'b5', 'back', 'plan'].map(k => [U[k] - .02, U[k] + .36]), [word('b1', 10) - .04, word('b1', 10) + .3], [word('b4', 2) - .04, word('b4', 2) + .3], [U.open - .02, U.open + .56], [word('v1', 6) - .02, word('v1', 6) + .3], [U.zoom - .05, U.zoom + .6], [U.lamp, U.lamp + .5], [U.bag - .26, U.bag + .6], [U.end - .02, U.end + .45], [U.cta - .02, U.cta + .35], [word('v3', 8), word('v3', 8) + .2], [word('v3', 9), word('v3', 9) + .2]];
const inside = (L, q) => L.some(([a, z]) => q >= a - .034 && q < z), moments = i => { const q = i / FPS; return inside(FAST, q) ? 16 : inside(QUIET, q) ? 4 : 8; };
const [out, snd, ...o] = process.argv.slice(2), V45 = o[0] === '45'; if (V45) o.shift(); const A = +(o[0] || 0), Z = +(o[1] || Math.round(TL.dur * FPS)), mute = A || snd === '-';
if (fs.existsSync(out)) { console.log(out, 'exists'); process.exit(1); }
const vf = 'scale=in_color_matrix=bt601:in_range=full:out_range=full:flags=accurate_rnd+full_chroma_int,format=gbrp10,deband=1thr=0.012:2thr=0.012:3thr=0.012:4thr=0.012:range=28:blur=1,scale=in_range=full:out_color_matrix=bt709:out_range=limited:flags=accurate_rnd+full_chroma_int:sws_dither=ed,format=yuv420p,noise=alls=2:allf=t';
const ff = spawn('ffmpeg', ['-n', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(FPS), '-i', '-', ...(mute ? [] : ['-i', snd]), '-vf', vf, '-map', '0:v', ...(mute ? [] : ['-map', '1:a', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000']),
  '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-profile:v', 'high', '-level', '4.2', '-g', '120', '-maxrate', '16M', '-bufsize', '24M', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
  '-map_metadata', '-1', '-metadata', 'title=The 23rd is calling', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
let bad = 0, next = 0, taken = 0, drawn = 0; const N = Math.ceil((Z - A) / CHUNK), done = new Map(), t0 = Date.now(), wait = ms => new Promise(q => setTimeout(q, ms)); ff.on('close', c => { if (next < N) { console.log('ffmpeg stopped', c); process.exit(1); } });
async function worker() {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--allow-file-access-from-files', '--force-color-profile=srgb', '--disable-lcd-text', '--font-render-hinting=none'] }), p = await b.newPage({ viewport: { width: 1080, height: 1920 } }); p.on('pageerror', e => { bad++; console.log('ERROR', e.message); });
  await p.goto('file://' + __dirname + '/call-9x16.html' + (V45 ? '?45=1' : '')); await p.waitForFunction('window.READY', null, { timeout: 60000 });
  while (taken < N) { const c = taken++, L = []; while (c > next + AHEAD) await wait(15); for (let i = A + c * CHUNK; i < Math.min(Z, A + (c + 1) * CHUNK); i++) { const n = moments(i); L.push(Buffer.from(await p.evaluate(([i, n]) => frame(i, n), [i, n]), 'base64')); drawn += n; } done.set(c, L); } await b.close();
}
async function writer() { while (next < N) { const L = done.get(next); if (!L) { await wait(8); continue; } done.delete(next); for (const r of L) if (!ff.stdin.write(r)) await new Promise(q => ff.stdin.once('drain', q)); next++; if (next % 12 === 0) fs.writeFileSync(out + '.progress', `${next * CHUNK}/${Z - A} ${((Date.now() - t0) / 1000).toFixed(0)}s\n`); } ff.stdin.end(); await new Promise(q => ff.on('close', q)); }
(async () => { await Promise.all([writer(), ...Array.from({ length: WORK }, worker)]); console.log(out, `${Z - A} frames, ${drawn} moments, ${((Date.now() - t0) / 1000).toFixed(0)} s, errors ${bad}`); })();
