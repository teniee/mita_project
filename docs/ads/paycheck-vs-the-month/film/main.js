/* one moment of the film: the scenes that are on at that beat, in order */
'use strict';
function safe() { g.save(); g.fillStyle = 'rgba(255,0,200,.18)'; g.fillRect(0, 0, W, 270); g.fillRect(0, 1248, W, 672); g.fillRect(0, 270, 65, 978); g.fillRect(1015, 270, 65, 978); g.fillStyle = 'rgba(0,90,255,.20)'; g.fillRect(940, 860, 75, 388); g.strokeStyle = '#00f'; g.lineWidth = 4; g.strokeRect(0, 210, W, 1350); g.restore(); }
window.seek = async t => { const b = Math.min(t / B, TL.beats - 1e-4); g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; for (const [a, z, f] of SCN) if (b >= a && b < z) { g.save(); await f(b, (b - a) * B); g.restore(); } if (Q.has('safe')) safe(); };
(async () => { await Promise.all([F.sora(40), F.man(40), F.mono(40), F.mono(40, 400)].map(f => document.fonts.load(f, 'A$1−'))); await document.fonts.ready; if (window.PRE) await PRE(); await seek(0); window.READY = true; })();
