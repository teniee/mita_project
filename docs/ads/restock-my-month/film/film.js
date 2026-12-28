/* The lettering over the 3D film: captions, price tags, counters, soft glints, the print on the lid.
   Everything that belongs to a thing in the picture is placed through the picture's own camera.   seek(t) draws the moment t. */
'use strict';
const W = 1080, H = 1920, B = D.B, PI = Math.PI, TAU = 2 * PI, Q = new URLSearchParams(location.search);
const C = { navy: '#193C57', yellow: '#FFD25F', red: '#F44336', teal: '#14B8A6', purple: '#6B73FF', mint: '#CCFBF1', cream: '#FFF9F0', dteal: '#0B7F73' };
const cv = document.getElementById('c'); let g = cv.getContext('2d', { alpha: false }); g.imageSmoothingQuality = 'high';
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, k) => a + (b - a) * k, seg = (t, a, b) => clamp((t - a) / (b - a)), io = x => x * x * (3 - 2 * x), out3 = x => 1 - (1 - x) ** 3;
const soft = x => { x = clamp(x); return 1 + 2.1 * (x - 1) ** 3 + 1.1 * (x - 1) ** 2; };   // arrives with a small overshoot, like the things in the picture
const T = b => b * B, hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const F = { sora: (s, w = 800) => `${w} ${s}px Sora`, man: (s, w = 700) => `${w} ${s}px Manrope`, mono: s => `700 ${s}px "Space Mono"` };
const tw = (s, f, ls = 0) => { g.save(); g.font = f; g.letterSpacing = ls + 'px'; const w = g.measureText(s).width; g.restore(); return w; };
function txt(s, x, y, f, c, al = 'center', ls = 0, a = 1) { g.save(); g.globalAlpha *= a; g.font = f; g.fillStyle = c; g.textAlign = al; g.letterSpacing = ls + 'px'; g.fillText(s, x, y); g.restore(); }
const money = v => '$' + (Math.round(v * 100) % 100 ? v.toFixed(2) : String(Math.round(v))).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
// ---- the picture's camera
function cam(t) { const p = clamp(t * D.rate, 0, D.cam.length / 4 - 1.001), i = p | 0, f = p - i, v = k => lerp(D.cam[i * 4 + k], D.cam[i * 4 + 4 + k], f), a = v(3) * PI / 180, d = v(2) / 20.25 * 60, s = Math.sin(a), c = Math.cos(a); return { x: v(0), s, c, cy: v(1) - s * d, cz: .1 + c * d }; }
function proj(q, x, y, z) { const rx = x - q.x, ry = y - q.cy, rz = z - q.cz, f = ry * q.s - rz * q.c; return [540 + rx / f * 3200, 960 - (ry * q.c + rz * q.s) / f * 3200, 3200 / f]; }
const lidAt = t => { const p = clamp(t * D.rate, 0, D.lid.length - 1.001), i = p | 0; return lerp(D.lid[i], D.lid[i + 1], p - i); };
// ---- pictures
const mem = new Map(), load = async p => { if (mem.has(p)) return mem.get(p); let e = null; try { const i = new Image(); i.src = p; await i.decode(); e = await createImageBitmap(i); } catch (_) { } mem.set(p, e); if (mem.size > 12) { const [k, v] = mem.entries().next().value; mem.delete(k); v && v.close(); } return e; };
const pad = n => String(n).padStart(4, '0');
async function picture(f) { let e = await load(`../out/pic/${pad(f)}.jpg`); if (!e && Q.has('draft')) e = f >= 812 ? await load(`../out/end/${pad(Math.min(954, 810 + Math.round((f - 810) / 8) * 8))}.png`) : await load(`../out/pv3/${pad(Math.min(950, Math.round(f / 10) * 10))}.png`); if (!e) throw new Error('no picture ' + f); g.drawImage(e, 0, 0, W, H); }
// ---- logo
const MP = Object.entries(LOGO.mark).map(([k, [c, d]]) => [c, new Path2D(d)]), WP = new Path2D(LOGO.word);
function mark(x, y, h, col = c => c) { const s = h / 71; g.save(); g.translate(x, y); g.scale(s, s); for (const [c, p] of MP) { g.fillStyle = col(c); g.fill(p); } g.restore(); }
function word(x, y, h, c) { const s = h / 57.8; g.save(); g.translate(x, y); g.scale(s, s); g.fillStyle = c; g.fill(WP); g.restore(); }
// ---- the print on the lid (multiplied, so light and shade of the picture stay); sizes are pixels of the end card, 0,0 is the lid's corner
const S = 3200 / (14.8741 - .52), LW = D.lidsize[0] * S, LH = D.lidsize[1] * S, PAPER = [.965, .925, .862], ink = h => '#' + [1, 3, 5].map((i, k) => Math.round(255 * Math.min(1, parseInt(h.substr(i, 2), 16) / 255 / PAPER[k])).toString(16).padStart(2, '0')).join('');
function logoRow(cx, y, h) { const w = h * 72.97 / 71, wh = h * .72, ww = LOGO.wordW ? LOGO.wordW * wh / 57.8 : wh * 3.6, gap = h * .3, x = cx - (w + gap + ww) / 2; mark(x, y, h, ink); word(x + w + gap, y + (h - wh) / 2, wh, ink(C.navy)); }
function printStart() { txt('My', LW / 2, 262, F.sora(224), ink(C.navy), 'center', -8); txt('month', LW / 2, 478, F.sora(224), ink(C.navy), 'center', -8); logoRow(LW / 2, 590, 78); }
const CARD = { logo: 66, h1: 252, h2: 352, sub: 440 };
function printEnd() {
  logoRow(LW / 2, CARD.logo, 92); const f = F.sora(82), w = tw('Daily.', f, -2.5); g.fillStyle = ink(C.yellow); g.beginPath(); g.roundRect(LW / 2 - w / 2 - 16, CARD.h2 - 60, w + 34, 74, 14); g.fill();
  txt('Control your money.', LW / 2, CARD.h1, f, ink(C.navy), 'center', -2.5); txt('Daily.', LW / 2, CARD.h2, f, ink(C.navy), 'center', -2.5); txt('MITA plans it, day by day.', LW / 2, CARD.sub, F.man(40, 700), ink('#3A5A74'));
  txt('Developed independently. Not affiliated with, endorsed or sponsored by OpenAI.', LW / 2, 836, F.man(23, 600), ink('#5F7688')); txt('Fictional example. Plan figures by MITA.', LW / 2, 870, F.man(23, 600), ink('#5F7688'));
}
const sheet = (draw) => { const c = new OffscreenCanvas(Math.ceil(LW), Math.ceil(LH)), k = g; g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); draw(); g = k; return c; }; let TEX = {};
const lay = new OffscreenCanvas(W, H), lg = lay.getContext('2d');
function printOnLid(t, which, z) {   // drawn row by row through the camera, averaged over the open shutter
  const v = Math.abs(lidAt(t + .004) - lidAt(t - .004)) / .008, n = v < .02 ? 1 : 9, sh = .5 / D.fps; lg.globalCompositeOperation = 'source-over'; lg.imageSmoothingQuality = 'high';
  for (let k = 0; k < n; k++) {
    const tt = Math.max(0, t + (n > 1 ? (k / (n - 1) - .5) * sh : 0)), q = cam(tt), ly = lidAt(tt); lg.globalAlpha = 1 / (k + 1); const one = one_; one.globalCompositeOperation = 'source-over'; one.fillStyle = '#fff'; one.fillRect(0, 0, W, H);
    if (q.s < 1e-4) { const [x, y, s] = proj(q, -D.lidsize[0] / 2, ly + D.lidsize[1] / 2, z); one.save(); one.translate(x, y); one.scale(s / S, s / S); const kk = g; g = one; which(); g = kk; one.restore(); }
    else { const h = q.cz - z, tex = TEX[which.name]; for (let py = 0; py < H; py++) { const e = (960 - py - .5) / 3200, dy = h * (q.s + e * q.c) / (q.c - e * q.s), f = dy * q.s + h * q.c, sc = 3200 / f, vy = (ly + D.lidsize[1] / 2 - q.cy - dy) * S; if (vy < 0 || vy > LH - 2) continue; const e2 = (960 - py - 1.5) / 3200, dy2 = h * (q.s + e2 * q.c) / (q.c - e2 * q.s), sh2 = Math.max(.5, (dy - dy2) * S); one.drawImage(tex, 0, vy - sh2 / 2, tex.width, sh2, 540 + (-D.lidsize[0] / 2 - q.x) * sc, py, tex.width / S * sc, 1); } }
    lg.drawImage(oneC, 0, 0);
  }
  g.save(); g.globalCompositeOperation = 'multiply'; g.drawImage(lay, 0, 0); g.restore();
}
const oneC = new OffscreenCanvas(W, H), one_ = oneC.getContext('2d'); one_.imageSmoothingQuality = 'high';
// ---- captions: a quiet pill, words come up as they are said
const CAPS = []; { const add = (l, a, b, o = {}) => { const L = WORDS[l], t0 = T(L.beat); CAPS.push({ l, a, b, words: L.text.slice(a, b + 1), at: L.at.slice(a, b + 1).map(w => t0 + w[0]), in: l === 'hello' ? -1 : t0 + L.at[a][0] - .14, end: t0 + L.at[b][1], ...o }); };
  add('hello', 0, 4); add('bills', 0, 1); add('bills', 2, 6); add('save', 0, 4); add('treats', 0, 1); add('treats', 2, 2); add('fun', 0, 1); add('fun', 2, 3); add('big', 0, 3); add('room', 0, 3); add('done', 0, 1);
  CAPS.forEach((c, i) => { const n = CAPS[i + 1]; c.next = n && n.l === c.l; c.out = c.next ? n.in : Math.min(c.end + .75, n ? n.in - .12 : 1e9); c.prev = i && CAPS[i - 1].l === c.l; if (c.l === 'done') { c.next = true; c.out = T(38.05); } }); }   // the last pill turns into the counter
const CF = 52, CY = 318; function panel(x, y, w, h, r, a = .97, k = 1) { g.save(); g.translate(x, y); g.scale(k, k); g.shadowColor = 'rgba(66,44,24,.26)'; g.shadowBlur = 26; g.shadowOffsetY = 8; g.fillStyle = `rgba(255,250,243,${a})`; g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, r); g.fill(); g.restore(); }
const capWords = c => c.w ??= c.words.map(w => tw(w, F.sora(CF), -1.2)), capW = c => capWords(c).reduce((a, b) => a + b, 0) + CF * .27 * (c.words.length - 1);
function captions(t) {
  const f = F.sora(CF), sp = CF * .27, wide = capWords, full = capW;
  CAPS.forEach((c, i) => {
    if (t < c.in || t > c.out + .2) return; const ein = seg(t, c.in, c.in + .30), eout = c.next ? 0 : seg(t, c.out, c.out + .2), chg = seg(t, c.out, c.out + .16); if (c.next && t > c.out) { return; }
    const p = CAPS[i - 1], w1 = full(c) + 76, w = c.prev ? lerp(full(p) + 76, w1, io(seg(t, c.in, c.in + .22))) : w1, k = c.prev ? 1 : lerp(.86, 1, soft(ein)); g.save(); g.globalAlpha = (c.prev ? 1 : io(seg(t, c.in, c.in + .14))) * (1 - eout); panel(540, CY, w, 92, 46, .97, k * (1 - .04 * eout)); if (c.prev) { g.beginPath(); g.roundRect(540 - w / 2, CY - 46, w, 92, 46); g.clip(); } g.translate(540, CY + 18); g.scale(k, k);
    let x = -full(c) / 2; c.words.forEach((s, j) => { const on = io(seg(t, c.at[j] - .05, c.at[j] + .10)), a = (c.prev ? io(seg(t, c.in + .05, c.in + .18)) : 1) * (c.next ? 1 - io(seg(t, c.out - .10, c.out + .01)) : 1) * (c.l === 'hello' ? 1 : lerp(.30, 1, on)), dy = -5 * Math.sin(PI * seg(t, c.at[j] - .04, c.at[j] + .20)); txt(s, x, dy, f, C.navy, 'left', -1.2, a); x += wide(c)[j] + sp; }); g.restore();
  });
}
// ---- price tags
function tag(t, t0, t1, [x, y], label, amount, o = {}) {   // [x, y] is the tip of the pointer; o.up: the tag hangs below its thing
  if (t < t0 || t > t1) return; const k = lerp(.55, 1, soft(seg(t, t0, t0 + .32))) * (1 + (o.bump || 0)), a = io(seg(t, t0, t0 + .12)) * (1 - io(seg(t, t1 - .24, t1))), fs = o.fs || 46, ls = o.ls || 29, fl = F.man(ls, 700), fa = F.mono(fs), fu = F.man(fs * .72, 700), ck = o.check != null ? fs * .95 : 0, wu = o.unit ? tw(o.unit, fu) + fs * .26 : 0, wm = tw(amount, fa, -2), wa = Math.max(wm, tw('0'.repeat(o.min || 1), fa, -2)) + wu + ck, w = Math.max(tw(label, fl), wa) + 46, h = ls + fs + 38, top = o.up ? 16 : -h - 16; x = clamp(x, 62 + w / 2, 1018 - w / 2);
  g.save(); g.globalAlpha *= a; g.translate(x, y); g.scale(k, k); g.save(); g.shadowColor = 'rgba(66,44,24,.30)'; g.shadowBlur = 22; g.shadowOffsetY = 7; g.fillStyle = '#FFFBF5'; g.beginPath(); g.roundRect(-w / 2, top, w, h, 22); g.fill(); g.restore(); { const q = o.up ? 1 : -1; g.fillStyle = '#FFFBF5'; g.beginPath(); g.moveTo(-15, q * 17); g.lineTo(15, q * 17); g.quadraticCurveTo(3, q * 7, 0, 0); g.quadraticCurveTo(-3, q * 7, -15, q * 17); g.fill(); }
  txt(label, 0, top + 17 + ls * .78, fl, '#5B7489'); const yb = top + h - 17, x0 = -(wm + wu) / 2 - ck / 2 * io(clamp((o.check || 0) * 1.6)); txt(amount, x0, yb, fa, o.ac || C.navy, 'left', -2); if (o.unit) txt(o.unit, x0 + wm + fs * .26, yb, fu, C.navy, 'left'); if (ck) tick(x0 + wm + wu + fs * .52, yb - fs * .32, fs * .62, C.teal, o.check); g.restore();
}
function tick(x, y, s, c, p) { if (p <= 0) return; g.save(); g.translate(x, y); g.strokeStyle = c; g.lineWidth = s * .24; g.lineCap = g.lineJoin = 'round'; const P = [[-.42, .02], [-.12, .32], [.44, -.32]], a = clamp(p * 2.4), b = clamp((p - .42) / .58); g.beginPath(); g.moveTo(P[0][0] * s, P[0][1] * s); g.lineTo(lerp(P[0][0], P[1][0], a) * s, lerp(P[0][1], P[1][1], a) * s); if (b > 0) g.lineTo(lerp(P[1][0], P[2][0], b) * s, lerp(P[1][1], P[2][1], b) * s); g.stroke(); g.restore(); }
const IT = (n, d) => D.items.find(i => i.n === n && i.day === d), above = (q, i, dy = .33, z = .42) => proj(q, i.x, i.y + dy, z).slice(0, 2);
function tags(t, q) {
  const one = (n, d, l, a, b1, dy, z, o) => { const i = IT(n, d); tag(t, T(i.b) + .02, T(b1), above(q, i, dy, z), l, a, o); };
  one('house', 1, 'Rent', '$1,400', 7.4, -.34, .1, { up: 1 }); one('phone', 4, 'Phone', '$45', 8.9, .34, .3); one('bulb', 11, 'Power', '$78.50', 9.9, .30, .4); one('shield', 18, 'Car insurance', '$95', 10.9, .30, .3); one('car', 25, 'Car loan', '$270', 12.0, .24, .45);
  { const t0 = T(D.pour), n = D.beads.filter(b => b <= t - t0).length / D.beads.length, v = Math.round(500 * n), dn = t0 + D.beads[D.beads.length - 1], p = proj(q, 0, D.save - D.sv / 2 - .04, .30); tag(t, t0 + D.beads[0] - .12, T(16.35), [p[0], p[1] + 6], 'Savings', money(v), { up: 1, fs: 74, ls: 34, min: 4, check: seg(t, dn, dn + .3), bump: .05 * Math.sin(PI * seg(t, dn, dn + .3)) }); }
  const rim = (r, x = 0) => proj(q, x, D.row[r] + D.ph / 2 + D.th / 2, .30).slice(0, 2);
  const under = (r, x = 540) => [x, rim(r)[1] + 8], over = (r, x = 540) => [x, rim(r)[1] - 8];
  tag(t, T(17) + .02, T(23.3), under(4), 'Little treats', '$6', { up: 1, unit: 'a day' }); tag(t, T(24) + .02, T(25.9), under(5), 'Fun Friday', '$25', { up: 1 }); tag(t, T(26) + .02, T(27.9), over(6), 'Groceries', '$80');
  { const [a, b] = D.sushi.slide.map(T), u = io(seg(t, a, b)), d = Math.round(24 * u), dn = T(D.sushi.land), tt = T(D.sushi.touch), y = proj(q, 0, D.row[5] - D.ph / 2 - .02, .3)[1] + 8, X = (c, dx) => proj(q, D.col[c] + dx, D.row[5], .3)[0], w = io(seg(t, tt - .34, tt)) ** 1.6;
    tag(t, T(28) + .02, T(29.1), [X(0, 0) * .5 + X(1, 0) * .5, rim(5)[1] - 6], 'Dinner out', '$60');
    tag(t, T(D.sushi.come) + .12, T(31.4), proj(q, D.col[2] + .2, D.row[5] + .34, 1.38 * (1 - w) + .42 * w).slice(0, 2), 'Big dinner', '$84');
    const roll = u > 0 && u < 1 ? C.dteal : C.navy; tag(t, T(30.8), T(35.2), [X(2, .12), y], 'Sat 20', money(60 + d), { up: 1, ac: roll, check: seg(t, dn, dn + .3), bump: .06 * Math.sin(PI * seg(t, dn, dn + .3)) }); tag(t, T(31.0), T(36.1), [X(3, .16), y], 'Sat 27', money(60 - d), { up: 1, ac: roll }); }
}
// ---- soft rewards
function puff(t, t0, q, x, y, z, r) {   // a breath of light around something that has just found its place
  const k = seg(t, t0, t0 + .55); if (k <= 0 || k >= 1) return; const [px, py, s] = proj(q, x, y, z), e = out3(k), R = s * r * (.9 + .9 * e); g.save(); g.translate(px, py); g.scale(1, q.c); g.globalAlpha = .62 * (1 - k) ** 1.5 * clamp(k / .06); const G = g.createRadialGradient(0, 0, R * .45, 0, 0, R); G.addColorStop(0, 'rgba(255,253,246,0)'); G.addColorStop(.72, 'rgba(255,253,246,.85)'); G.addColorStop(1, 'rgba(255,253,246,0)'); g.fillStyle = G; g.beginPath(); g.arc(0, 0, R, 0, TAU); g.fill(); g.restore(); }
function sweep(t, t0, q, y0, y1, xl = -D.iw / 2 - .02, xr = D.iw / 2 + .02) { const k = seg(t, t0, t0 + .75); if (k <= 0 || k >= 1) return; const P = [[xl, y1], [xr, y1], [xr, y0], [xl, y0]].map(([x, y]) => proj(q, x, y, .28)); g.save(); g.beginPath(); P.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](p[0], p[1])); g.closePath(); g.clip(); const L = P[0][0], R = P[1][0], w = (R - L) * .30, c = lerp(L - w * .6, R + w * .6, io(k)), gr = g.createLinearGradient(c - w, 0, c + w, (R - L) * .10); g.globalAlpha = io(clamp(k / .28)) * io(clamp((1 - k) / .28)); gr.addColorStop(0, 'rgba(255,253,244,0)'); gr.addColorStop(.28, 'rgba(255,253,244,.12)'); gr.addColorStop(.5, 'rgba(255,253,244,.40)'); gr.addColorStop(.72, 'rgba(255,253,244,.12)'); gr.addColorStop(1, 'rgba(255,253,244,0)'); g.globalCompositeOperation = 'screen'; g.fillStyle = gr; g.fillRect(L - 60, 0, R - L + 120, H); g.restore(); }
function glow(t, t0, q, x, y, rx, ry) {   // warm light breathes out from under the thing that finally fits
  const u = t - t0; if (u <= 0 || u >= 1.1) return; const [px, py, s] = proj(q, x, y, .1), k = u / 1.1, a = io(clamp(k / .16)) * (1 - io(clamp((k - .16) / .84))), e = 1 + .30 * out3(k); g.save(); g.globalCompositeOperation = 'screen'; g.translate(px, py); g.scale(s * rx * e, s * ry * e * q.c); g.globalAlpha = .60 * a; const G = g.createRadialGradient(0, 0, 0, 0, 0, 1); G.addColorStop(0, 'rgba(255,214,120,.10)'); G.addColorStop(.42, 'rgba(255,214,120,.22)'); G.addColorStop(.62, 'rgba(255,214,120,.70)'); G.addColorStop(1, 'rgba(255,214,120,0)'); g.fillStyle = G; g.beginPath(); g.arc(0, 0, 1, 0, TAU); g.fill(); g.restore(); }
function glints(t, t0, q, x, y, P) {   // a few soft glints on its edges, one after another
  for (const [dx, dy, r, d] of P) { const k = (t - t0 - d) / .62; if (k <= 0 || k >= 1) continue; const [px, py, s] = proj(q, x + dx, y + dy, .34), a = Math.sin(PI * k) ** 1.3, R = s * r * (.45 + .55 * Math.sin(PI * k ** .8)); g.save(); g.translate(px, py); g.globalAlpha = a; g.globalCompositeOperation = 'screen'; const G = g.createRadialGradient(0, 0, 0, 0, 0, R * .95); G.addColorStop(0, 'rgba(255,232,160,.85)'); G.addColorStop(.4, 'rgba(255,222,140,.28)'); G.addColorStop(1, 'rgba(255,222,140,0)'); g.fillStyle = G; g.beginPath(); g.arc(0, 0, R * .95, 0, TAU); g.fill(); g.globalCompositeOperation = 'source-over'; g.fillStyle = '#FFFEF6'; const c = R * .085; g.beginPath(); g.moveTo(0, -R); g.quadraticCurveTo(c, -c, R * .72, 0); g.quadraticCurveTo(c, c, 0, R); g.quadraticCurveTo(-c, c, -R * .72, 0); g.quadraticCurveTo(-c, -c, 0, -R); g.fill(); g.restore(); } }
function rewards(t, q) {
  for (const i of D.items) if (['house', 'phone', 'bulb', 'shield', 'car', 'burger', 'pizza', 'onigiri'].includes(i.n)) puff(t, T(i.b) + .02, q, i.x, i.y, .2, .36); const w = D.ph / 2 + .02; [[18.5, 0], [20.5, 1], [21.75, 2], [22.75, 3], [25.5, 4], [27.5, 6], [35.25, 5]].forEach(([b, r]) => sweep(t, T(b) + .12, q, D.row[r] - w, D.row[r] + w)); sweep(t, T(D.pour) + 2.45, q, D.save - D.sv / 2, D.save + D.sv / 2);
  glints(t, T(D.pour) + D.beads[D.beads.length - 1] + .06, q, 0, D.save, [[-1.42, .10, .11, 0], [-.55, -.12, .13, .13], [.30, .17, .17, .26], [1.36, -.04, .12, .40], [.92, .20, .085, .20]]);
  { const x = D.col[2] + .2, y = D.row[5], t0 = T(D.sushi.land) + .02; glow(t, t0, q, x, y, 1.15, .82); sweep(t, t0 + .10, q, D.row[5] - w, D.row[5] + w, D.col[2] - .54, D.col[2] + .94); glints(t, t0, q, x, y, [[-.60, .29, .125, .06], [.46, .33, .16, .16], [.62, -.10, .10, .30], [-.30, -.36, .105, .24], [.22, -.34, .13, .40], [-.66, -.08, .09, .46]]); }
}
// ---- the count of planned days runs with the ripple
function count(t) { const t0 = T(38.05), t1 = T(40.6); if (t < t0 || t > t1) return; const n = Math.min(28, [...Array(28).keys()].filter(d => t >= T(D.ripple) + D.wave * (1.6 * Math.floor(d / 7) + d % 7) + .30).length), dn = T(D.ripple) + D.wave * 10.8 + .30, f = F.mono(52), l = F.man(40, 700), a = `${n}/28`, wa = tw('28/28', f, -2), wl = tw('days planned', l), w = wa + 20 + wl + 62; const r = io(seg(t, dn - .10, dn + .14)), W1 = lerp(capW(CAPS[CAPS.length - 1]) + 76, w + 76 - 62 * (1 - r), io(seg(t, t0, t0 + .26))), k = 1 + .05 * Math.sin(PI * seg(t, dn, dn + .3)); g.save(); g.globalAlpha = 1 - io(seg(t, t1 - .25, t1)); panel(540, CY, W1, 92, 46, .97, k); g.globalAlpha *= io(seg(t, t0 + .06, t0 + .20)); g.translate(540 + 31 * (1 - r), CY); g.scale(k, k); txt(a, -w / 2 + wa, 18, f, C.navy, 'right', -2); txt('days planned', -w / 2 + wa + 20, 14, l, '#3A5A74', 'left'); tick(w / 2 - 20, 0, 40, C.teal, seg(t, dn, dn + .3)); g.restore(); }
// ---- the end card's last line and the button's ring
function endcard(t) {
  const a = io(seg(t, T(44.6), T(44.6) + .4)); if (a > 0) { const f1 = F.man(37, 600), f2 = F.man(37, 800), P = [['Open ', f1], ['Plugins', f2], [', find ', f1], ['MITA Finance', f2]], w = P.map(([s, f]) => tw(s, f)); let x = 540 - w.reduce((p, c) => p + c, 0) / 2; g.save(); g.globalAlpha = a; g.translate(0, 10 * (1 - a)); P.forEach(([s, f], i) => { txt(s, x, 972, f, C.navy, 'left'); x += w[i]; }); g.restore(); }
  const u = t - T(D.pill.press); if (u > 0 && u < .8) { const k = u / .8, e = out3(k), s = 3200 / (14.8741 - .6), w = D.pill.w * s / 2, h = D.pill.h * s / 2, y = 960 - (D.pill.y - .278) * s, d = 46 * e; g.save(); g.globalAlpha = .5 * (1 - k) ** 1.4; g.strokeStyle = C.teal; g.lineWidth = lerp(9, 2, e); g.beginPath(); g.roundRect(540 - w - d, y - h - d, 2 * (w + d), 2 * (h + d), h + d); g.stroke(); g.restore(); }
}
async function seek(t) {
  t = clamp(t, 0, D.T - 1e-4); const q = cam(t); await picture(clamp(Math.round(t * D.fps), 0, D.frames - 1)); g.save();
  if (t < 1.6) printOnLid(t, printStart, D.lidz[0]); if (t > T(39.6)) printOnLid(t, printEnd, D.lidz[1]);
  if (t < T(39)) { rewards(t, q); tags(t, q); } captions(t); count(t); endcard(t); g.restore();
}
(async () => { await Promise.all([F.sora(40), F.man(40, 600), F.man(40, 700), F.man(40, 800), F.mono(40)].map(f => document.fonts.load(f, 'My$1'))); { const m = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', LOGO.word); m.appendChild(p); document.body.appendChild(m); const b = p.getBBox(); LOGO.wordW = b.x + b.width; m.remove(); } TEX = { printStart: sheet(printStart), printEnd: sheet(printEnd) }; window.seek = seek; window.READY = true; })();
