/* one moment of the film; a frame is the mean of several */
'use strict';
function safe() { g.save(); g.fillStyle = 'rgba(255,0,200,.18)'; g.fillRect(0, 0, W, 270); g.fillRect(0, 1248, W, 672); g.fillRect(0, 270, 65, 978); g.fillRect(1015, 270, 65, 978); g.fillStyle = 'rgba(0,90,255,.20)'; g.fillRect(940, 860, 75, 388); g.strokeStyle = '#00f'; g.lineWidth = 4; g.strokeRect(0, 210, W, 1350); g.restore(); }
async function at(t) {
  if (t < T.open) return talkScene(t); if (t < T.open + .5) { await month(t); const k = E.in2(clamp((t - T.open) / .48)), D = go(t, 1), P = edge(D, t); g.save(); g.translate(0, -1500 * k); g.beginPath(); g.moveTo(-60, -900); P.forEach(p => g.lineTo(...p)); g.lineTo(W + 60, -900); g.closePath(); g.clip(); await up(t); g.restore(); g.save(); g.translate(0, 1500 * k); g.beginPath(); g.moveTo(-60, H + 900); P.forEach(p => g.lineTo(...p)); g.lineTo(W + 60, H + 900); g.closePath(); g.clip(); await down(t); g.restore();
    for (const s of [-1500, 1500]) { g.strokeStyle = C.cream; g.lineWidth = 18; g.beginPath(); P.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](p[0], p[1] + s * k)); g.stroke(); } const m = E.io(clamp((t - T.open) / .42)); if (m < 1) { const [px, py, pw, ph] = cellAt(1); leaf(lerp(800, px + pw / 2, m), lerp(470, py + ph / 2, m) - 90 * Math.sin(PI * m), lerp(1.18, .62, m), '1', { rot: .06 * (1 - m), head: 'PAYDAY' }); } return; }
  if (t < T.zoom + .55) return month(t); if (t < T.back - .02) { await down(t); bubble('b6', ['Wait.'], t, { side: 1, x: 380, y: 330, day: '23', fs: 104, tip: [560, 640], till: word('b6', 1) - .08 }); return bubble('b6', ['We have', '+GROCERIES?!'], t, { side: 1, x: 130, y: 300, day: '', shout: 1, n0: 1, fs: 88, tip: [560, 640], till: T.back - .06 }); }
  if (t < T.end) return talkScene(t); return finale(t);
}
window.seek = async t => { t = Math.min(t, TL.dur - 1e-4); FT = Math.floor(t * 60 + 1e-4) / 60; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.filter = 'none'; g.save(); await at(t); g.restore(); if (Q.has('safe')) safe(); };
let sum;
window.frame = async (i, n) => {      // frame i as a JPEG: the mean of n moments within half a frame, added up in floating point
  if (!sum) { const o = document.createElement('canvas'); o.width = W; o.height = V45 ? 1350 : H; sum = o.getContext('2d', { colorType: 'float16', alpha: false }); }
  for (let s = 0; s < n; s++) { await seek((i + s / n * .5) / 60); sum.globalAlpha = 1 / (s + 1); sum.drawImage(g.canvas, 0, V45 ? -210 : 0); } return sum.canvas.toDataURL('image/jpeg', 1).slice(23);
};
(async () => { await Promise.all([F.sora(40), F.sora(40, 700), F.man(40, 700), F.mono(40), '700 30px Inter', '800 30px Inter'].map(f => document.fonts.load(f, 'A$1−’…'))); await document.fonts.ready; await seek(0); window.READY = true; })();
