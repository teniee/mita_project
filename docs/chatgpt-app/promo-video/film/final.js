/* the finished picture: 1920 frames at 60 fps with motion blur, rendered in parts by four processes; every run writes into a new folder */
const { spawn } = require('child_process'); const fs = require('fs'), path = require('path');
const FAST = [[0, 42, 12], [84, 132, 10], [210, 252, 12], [330, 372, 16], [456, 498, 10], [621, 648, 8], [792, 864, 10], [894, 930, 10], [1032, 1086, 10], [1146, 1182, 8], [1182, 1218, 12], [1326, 1410, 10], [1422, 1476, 10], [1506, 1542, 10], [1608, 1668, 10]], END = 1920, CARD = 1776;
const parts = []; let a = 0; for (const [x, y, n] of [...FAST, [CARD, END, 4]]) { if (x > a) parts.push([a, x, 4]); parts.push([x, y, n]); a = y; }
const cost = ([x, y, n]) => { let c = 0; for (let i = x; i < y; i++) c += n * (i >= 810 && i < 1332 ? .43 : .15); return c; };
// long parts are divided so that the four processes finish together
const jobs = []; for (const [x, y, n] of parts) { const k = Math.max(1, Math.ceil(cost([x, y, n]) / 75)); for (let i = 0; i < k; i++) { const p = Math.round(x + (y - x) * i / k), q = Math.round(x + (y - x) * (i + 1) / k); jobs.push({ x: p, y: q, n, q: '' }); } }
const main = jobs.slice(); jobs.push({ x: CARD, y: END, n: 4, q: '?launch' });
fs.mkdirSync(path.join(__dirname, '../out'), { recursive: true }); const dir = fs.mkdtempSync(path.join(__dirname, '../out/final-')); jobs.forEach(j => { j.f = `${j.q ? 'launch' : 'main'}_${String(j.x).padStart(4, '0')}_${String(j.y).padStart(4, '0')}.mp4`; j.c = cost([j.x, j.y, j.n]); });
fs.writeFileSync(path.join(dir, 'main.txt'), main.map(j => `file '${j.f}'`).join('\n') + '\n'); fs.writeFileSync(path.join(dir, 'launch.txt'), main.filter(j => j.x < CARD).map(j => `file '${j.f}'`).concat(jobs.filter(j => j.q).map(j => `file '${j.f}'`)).join('\n') + '\n');
console.log(dir, jobs.length, 'parts, about', (jobs.reduce((s, j) => s + j.c, 0) / 4 / 60).toFixed(1), 'min'); const queue = jobs.slice().sort((p, q) => q.c - p.c); const t0 = Date.now(); let left = jobs.length;
const next = () => { const j = queue.shift(); if (!j) return; const c = spawn('node', [path.join(__dirname, 'render.js'), path.join(dir, j.f), j.x, j.y, j.n], { env: { ...process.env, FILM_QUERY: j.q } }); let log = ''; c.stdout.on('data', d => log += d); c.stderr.on('data', d => log += d); c.on('close', k => { left--; console.log(`${((Date.now() - t0) / 1000).toFixed(0)}s ${j.f} n=${j.n} exit ${k} ${/ERROR|rror/.test(log) ? log.slice(0, 300) : ''} left ${left}`); if (!left) console.log('ALL DONE'); next(); }); };
for (let i = 0; i < 4; i++) next();
