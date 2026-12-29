/* one moment of the film; two scenes at once while one gives way to the next */
'use strict';
const DUO = [0, .01, .02, .03, .04, .05, .06, .07, .08, .09, .1, .11, .12, .1633, .2066, .2499, .2932, .3365, .3798, .62, .6633, .7066, .7499, .7932, .8365, .8798, .9]; for (let v = .92; v < 2.001; v += .02) DUO.push(+v.toFixed(2));
function safe() { g.save(); g.fillStyle = 'rgba(255,0,200,.18)'; g.fillRect(0, 0, W, 270); g.fillRect(0, 1248, W, 672); g.fillRect(0, 270, 65, 978); g.fillRect(1015, 270, 65, 978); g.fillStyle = 'rgba(0,90,255,.20)'; g.fillRect(940, 860, 75, 388); g.strokeStyle = '#00f'; g.lineWidth = 4; g.strokeRect(0, 210, W, 1350); g.restore(); }
async function at(b, t) {
  const [s0, s1] = TL.swipe, [w0, w1] = TL.wipe, [u0, u1] = TL.up; const part = async (f, dx = 0, dy = 0) => { g.save(); g.translate(dx, dy); g.beginPath(); g.rect(dx ? 0 : -60, -60, dx ? W : W + 120, H + 120); g.clip(); await f(b, t); g.restore(); };
  if (b < s0) return part(she); if (b < s1) { const k = E.io(seg(b, s0, s1)); await part(she, -W * k); return part(he, W * (1 - k)); }
  if (b < w0) return part(he); if (b < w1) { const k = E.io(seg(b, w0, w1)), hand = [496 + L.he[0] * .3225, L.he[1] + L.he[0] * .538]; await part(he); g.save(); g.beginPath(); g.arc(hand[0], hand[1], 2100 * k, 0, TAU); g.clip(); await part(show); return g.restore(); }
  if (b < u0) return part(show); if (b < u1) { const k = E.io(seg(b, u0, u1)); await part(show, 0, -H * k); return part(cta, 0, H * (1 - k)); } return part(cta);
}
let FT = 0;      // the time of the frame, the same for all moments that are averaged into it
window.seek = async t => { FT = Math.floor(t * 60 + 1e-4) / 60; const b = Math.min(t / B, TL.beats - 1e-4); g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.save(); { let z = 0; for (const [q, a] of [[TL.nope, .035], [TL.yep, .04]]) { const e = (b - q) * B; if (e > 0 && e < 1) z += a * Math.exp(-e / .11) * Math.cos(TAU * 3 * e); } g.translate(540, V45 ? 885 : 900); g.scale(1 + z, 1 + z); g.translate(-540, -(V45 ? 885 : 900)); } await at(b, b * B); g.restore(); if (Q.has('safe')) safe(); };
let sum;
window.frame = async (i, n) => {      // frame i as a JPEG: the mean of n moments within half a frame, added up in floating point
  if (!sum) { const o = document.createElement('canvas'); o.width = W; o.height = V45 ? 1350 : H; sum = o.getContext('2d', { colorType: 'float16', alpha: false }); }
  for (let s = 0; s < n; s++) { await seek((i + s / n * .5) / 60); sum.globalAlpha = 1 / (s + 1); sum.drawImage(g.canvas, 0, V45 ? -210 : 0); } return sum.canvas.toDataURL('image/jpeg', 1).slice(23);
};
(async () => { await Promise.all([F.sora(40), F.sora(40, 700), F.man(40, 700), F.mono(40), '700 30px Inter'].map(f => document.fonts.load(f, 'A$1−’'))); await document.fonts.ready; await seek(0); window.READY = true; })();
