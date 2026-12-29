/* one moment of the film; a frame is the mean of several */
'use strict';
function safe() { g.save(); g.fillStyle = 'rgba(255,0,200,.18)'; g.fillRect(0, 0, W, 270); g.fillRect(0, 1248, W, 672); g.fillRect(0, 270, 65, 978); g.fillRect(1015, 270, 65, 978); g.strokeStyle = '#00f'; g.lineWidth = 4; g.strokeRect(0, 210, W, 1350); g.restore(); }
async function story(t) { const c = await backyard(t); await closeups(t); title(t); speech(t, c); if (t > T.party - .2 && t < T.stop + .9) { const d = Math.max(0, t - T.stop - .10); g.save(); g.translate(0, 3400 * d * d); confetti(Math.min(t, T.stop + .04) - T.party + .12, 84, { seed: 3 }); g.restore(); } if (t > T.end) await finale(t); }
async function at(t) {
  const dive = E.io(seg(t, T.boots - .02, T.boots + .34)) - E.io(seg(t, T.she2 - .14, T.she2 + .20)); if (dive > 0) { g.save(); g.translate(0, -H * dive); if (dive < .999) await story(t); g.translate(0, H); g.beginPath(); g.rect(0, 0, W, H); g.clip(); await boots(t); g.restore(); return; }
  const e = t - T.plan, up = E.io(seg(t, T.party - .34, T.party + .06)); if (e < 0 || up >= 1) return story(t);
  if (e < .5) { await story(t); const c = cam_(t), [x, y] = scr(c, 540 + 300, 860 - 60), r = 2500 * E.io(clamp(e / .48)); g.save(); g.beginPath(); g.arc(x, y, r, 0, TAU); g.clip(); await month(t); g.restore(); g.strokeStyle = C.cream; g.lineWidth = 18; g.beginPath(); g.arc(x, y, r, 0, TAU); g.stroke(); return; }
  if (up > 0) { await story(t); g.save(); g.translate(0, -1980 * up); g.beginPath(); g.rect(0, 0, W, H); g.clip(); await month(t); g.restore(); g.fillStyle = C.cream; g.fillRect(0, H - 1980 * up - 4, W, 20); return; } return month(t);
}
window.seek = async t => { t = Math.min(t, TL.dur - 1e-4); FT = Math.floor(t * 60 + 1e-4) / 60; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.filter = 'none'; g.save(); await at(t); g.restore(); if (Q.has('safe')) safe(); };
let sum;
window.frame = async (i, n) => {      // frame i as a JPEG: the mean of n moments within half a frame, added up in floating point
  if (!sum) { const o = document.createElement('canvas'); o.width = W; o.height = V45 ? 1350 : H; sum = o.getContext('2d', { colorType: 'float16', alpha: false }); }
  for (let s = 0; s < n; s++) { await seek((i + s / n * .5) / 60); sum.globalAlpha = 1 / (s + 1); sum.drawImage(g.canvas, 0, V45 ? -210 : 0); } return sum.canvas.toDataURL('image/jpeg', 1).slice(23);
};
(async () => { await Promise.all([F.sora(40), F.sora(40, 700), F.man(40, 700), F.mono(40), '700 30px Inter', '800 30px Inter'].map(f => document.fonts.load(f, 'A$1−’…✓'))); await document.fonts.ready; await seek(0); window.READY = true; })();
