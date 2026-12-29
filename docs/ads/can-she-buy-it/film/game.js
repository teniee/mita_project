/* the parts of the game: the two heroes, number, price, YES and NO, bills, stamp */
'use strict';
// two layouts on one canvas of 1080 x 1920: the 4:5 version is cut out of y 210-1560
const L = V45 ? { top: 210, pill: 230, bar: 327, has: 386, num: 512, fs: 146, lab: 562, item: [836, 432], iw: 306, chip: 670, she: [1160, 526], he: [1160, 616], slab: [58, 62], press: 60, stamp: 654, slips: [694, 662], bubble: [800, 676] }
              : { top: 0, pill: 258, bar: 356, has: 420, num: 564, fs: 165, lab: 622, item: [836, 478], iw: 338, chip: 732, she: [1240, 660], he: [1240, 744], slab: [68, 72], press: 52, stamp: 740, slips: [770, 732], bubble: [806, 762] };
const D3 = 'rgba(11,29,44,.30)';
// ---- the heroes
const GRID = [0, .02, .04, .06, .08, .1, .12, .16, .2, .24, .28, .33, .38, .62, .67, .72, .76, .8, .84, .88, .9, .92, .94, .96, .98, 1], REST = { she0: 'she01/0000', she1: 'she12/0000', she2: 'she12/1000', she3: 'she34/0000', she4: 'she45/0000', she5: 'she45/1000', he0: 'he01/0000', he1: 'he12/0000', he2: 'he23/0000', he3: 'he34/0000', he4: 'he45/0000', he5: 'he45/1000' };
const DRIFT = { she0: [0, 1], she1: [1, 2], she2: [2, 1], she3: [3, 4], she4: [4, 5], she5: [5, 4], he0: [0, 1], he1: [1, 2], he2: [2, 3], he3: [3, 4], he4: [4, 5], he5: [5, 4] };
const SKIP = { she01: [.24, .76], she12: [.16, .84], she13: [.16, .84], he01: [.24, .76], he23: [.24, .76], she34: [.06, .92], she45: [.06, .92], he12: [.28, .76], he34: [.06, .92], he45: [.06, .92] };
function frames(who, a, b, x) {      // -> two neighbouring pictures and how much of the second one
  if (a > b) { [a, b] = [b, a]; x = 1 - x; } x = clamp(x); const sk = SKIP[who + a + b]; if (sk && x > sk[0] && x < sk[1]) x = x < (sk[0] + sk[1]) / 2 ? sk[0] : sk[1]; let i = 0; while (i < GRID.length - 2 && GRID[i + 1] <= x) i++; const p = GRID[i], q = GRID[i + 1], f = (x - p) / (q - p), n = v => v === 1 ? REST[who + b] : v === 0 ? REST[who + a] : `${who}${a}${b}/${String(Math.round(v * 1000)).padStart(4, '0')}`;
  return q - p > .021 ? [n(f < .5 ? p : q), null, 0] : [n(p), n(q), f];
}
const SIDE = [0, -1, 1, 0, 0, 0];      // where a pose looks
function pose(t, K) {      // K: [[time, pose, seconds], ...]
  let i = 0; while (i < K.length - 1 && t >= K[i + 1][0]) i++; const [t0, p, d] = K[i], e = t - t0, from = i ? K[i - 1][1] : p;
  if (i && e < d) { const x = e / d; return [from, p, x < .5 ? 2 * x * x : 1 - 2 * (1 - x) ** 2, 9, Math.sin(PI * x) * (SIDE[p] - SIDE[from]) , SIDE[p] === SIDE[from] ? Math.sin(PI * x) : 0]; } const r = Math.max(0, e - (i ? d : 0)), n = DRIFT[K.who + p]; return [n[0], n[1], .055 * (.5 - .5 * Math.cos(TAU * r / 2.6)), r, 0, 0];
}
async function hero(who, t, K, o = {}) {      // the drawing changes from frame to frame, only its movement is blurred
  K.who = who; const [w, y0] = L[who], k = w / 1200, [, , , settle, turn, up] = pose(t, K), [a, b, x] = pose(FT, K), [n1, n2, f] = frames(who, a, b, x), i1 = await img(`../stk/${n1}.webp`), i2 = n2 && f > .03 ? await img(`../stk/${n2}.webp`) : null;
  const top = lerp(TOPS[n1][0], n2 ? TOPS[n2][0] : TOPS[n1][0], f) * k, gr = o.groove || 0, beat = t / B, bob = 5 * Math.sin(TAU * t / 2.1) * (1 - gr) - 11 * gr * Math.abs(Math.sin(PI * beat)) ** .8 - 10 * up, hop = settle < 1 ? .026 * Math.exp(-settle / .13) * Math.sin(TAU * 3.4 * settle) : 0, sy = (o.sy ?? 1) * (1 + .004 * Math.sin(TAU * t / 2.1) + hop - .012 * Math.abs(turn) + .016 * up + .005 * gr * Math.cos(TAU * beat)), sx = (o.sx ?? 1) * (2 - sy), sqz = o.squeeze || 0, split = 300, X = 540 + (o.dx || 0) + 20 * turn, Yb = y0 + 1.05 * w, dy = (o.dy || 0) + bob;
  const foot = im => g.drawImage(im, 0, 1282, 1420, 4, 0, 1284 * k, 1420 * k, 120);
  g.save(); g.translate(X, Yb + dy); g.rotate((o.rot || 0) + .006 * Math.sin(TAU * t / 3.7) * (1 - gr) + .013 * gr * Math.sin(PI * beat) + .020 * turn); g.scale(sx, sy); g.translate(-710 * k, -(Yb - y0) - 30 * k);
  const put = im => { foot(im); if (sqz < .004) { g.drawImage(im, 0, 0, 1420 * k, 1290 * k); return; } const n = 15, S = split / n; let y = split; g.drawImage(im, 0, split, 1420, 1290 - split, 0, split * k, 1420 * k, (1290 - split) * k); for (let i = n - 1; i >= 0; i--) { const q = 1 - sqz * (1 - i / n) ** .7, h = S * q; y -= h; g.drawImage(im, 0, i * S, 1420, S + 1, 0, y * k, 1420 * k, (h + 1.2) * k); } };
  put(i1); if (i2) { g.save(); g.globalAlpha *= f; put(i2); g.restore(); } if (o.over) o.over(k, x, a, b); g.restore();
  const n = 15, S = split / n; let ty = top; if (sqz >= .004) { let y = split, u = split; for (let i = n - 1; i >= 0 && u > top / k; i--) { y -= S * (1 - sqz * (1 - i / n) ** .7); u -= S; } ty = y * k; } return Yb + dy - (Yb - y0 + 30 * k - ty) * sy;      // where things on the head must stand
}
// ---- pieces of the game
const pop = (t, f = 3.1, d = .15) => t <= 0 ? 0 : spring(t, f, d), pulse = (t, a = .12, d = .16) => t < 0 ? 0 : a * Math.exp(-t / d) * Math.sin(TAU * 2.6 * t) * 1.7;
function room(c1, c2, t, gl = '#FFE9AE') { rays(c1, c2, 540, L.she[1] + 430, 16, t * .11); glow(540, L.she[1] + 430, 760, gl, .75); }
function pill(text, left, o = {}) {
  const f = F.sora(54), w = tw(text, f, 1) + 92, k = o.k ?? 1; if (k <= .01) return; g.save(); g.translate(540, L.pill + 43); g.scale(k, k); box(-w / 2, -43, w, 86, 43, C.navy, { b: 7, sh: 8, shc: D3 }); txt(text, 1, 19, f, C.cream, { ls: 1 }); g.restore();
  if (left != null && o.bar > .01) { g.save(); g.globalAlpha *= o.bar; const bw = 520; box(540 - bw / 2, L.bar, bw, 16, 8, 'rgba(25,60,87,.22)'); if (left > .02) box(540 - bw / 2, L.bar, Math.max(16, bw * left), 16, 8, left < .3 ? C.red : C.navy); g.restore(); }
}
const dollars = v => '$' + Math.round(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
function number(who, v, o = {}) {      // "She has / $1,240 / in the bank"
  const x = o.x ?? 356, k = o.k ?? 1; if (k <= .01) return; g.save(); g.translate(x, L.num - 60); g.scale(k, k); g.translate(-x, -(L.num - 60)); txt(o.head ?? `${who} has`, x, L.has, F.sora(46, 700), C.navy, { st: 8, stc: C.cream });
  const s = 1 + (o.beat || 0); txt(o.text ?? dollars(v), x, L.num + (s - 1) * 60, F.mono(L.fs), o.c || C.navy, { ls: -6, st: 14, stc: C.cream, sh: 9, shc: D3, s });
  const A = o.label || ['in the bank'], q = clamp(o.flip || 0), lab = q < .5 ? A[0] : A[1], sy = Math.abs(Math.cos(PI * q)), f = F.sora(39, 700), w = lerp(tw(A[0], f), A[1] ? tw(A[1], f) : 0, A[1] ? E.io(q) : 0) + 52; g.translate(x, L.lab); g.scale(1, Math.max(.03, sy)); box(-w / 2, -31, w, 62, 20, q < .5 ? C.cream : C.navy, { sh: 6, shc: D3 }); txt(lab, 0, 14, f, q < .5 ? C.navy : C.cream); g.restore();
}
async function item(kind, price, t, o = {}) {
  const [x, y] = o.at || L.item, k = (o.k ?? 1), im = await img(`../pic/${kind}.webp`), w = L.iw * 1.08; g.save(); g.translate(x, y + 7 * Math.sin(TAU * t / 2.4)); g.rotate((o.rot || 0) + (kind === 'ticket' ? .05 : -.05) + .02 * Math.sin(TAU * t / 3.1)); g.scale(k, k); spr(im, 0, 0, w, { px: .5, py: .5 });
  if (kind === 'ticket') { g.save(); g.rotate(-.183); txt('CONCERT', -w * .085, w * .035, F.sora(w * .115), '#8A5A00', { ls: 1 }); txt('ADMIT ONE', -w * .085, w * .10, F.sora(w * .046, 700), '#8A5A00', { ls: 3 }); g.save(); g.translate(w * .352, 0); g.rotate(PI / 2); txt('LIVE', 0, w * .02, F.sora(w * .07), '#8A5A00', { ls: 2 }); g.restore(); g.restore(); }
  const s = 1 + (o.beat || 0); g.save(); g.translate(w * .25, w * (kind === 'ticket' ? .315 : .33)); g.rotate(-.07 + (o.rot || 0) * -1); g.scale(s, s); const f = F.mono(66), tw_ = tw(price, f, -3) + 50; g.beginPath(); box(-tw_ / 2, -46, tw_, 90, 22, C.red, { b: 7, sh: 7, shc: D3 }); txt(price, -2, 22, f, C.white, { ls: -3 }); g.restore(); g.restore();
}
const dance = (t, side) => { const b = t / B, i = Math.floor(b), f = (b - i) * B; return (((i % 2) + 2) % 2 ? 1 : -1) === side ? .055 * Math.exp(-f / .1) * Math.cos(TAU * 2.6 * f) : 0; };      // the two buttons nod in turn
function chip(label, side, o = {}) {      // a button; side -1 left, 1 right
  const w = 240, h = 116, x = 540 + side * 350 + (o.dx || 0), y = L.chip + (o.dy || 0), k = o.k ?? 1; if (k <= .01) return; const c = o.dead ? '#8A97A3' : label === 'YES' ? C.teal : C.red, d = o.dead ? '#6B7985' : label === 'YES' ? '#0B8477' : '#B92C20', dn = 10 * clamp(o.down || 0);
  g.save(); g.translate(x, y); g.rotate((o.rot || 0) + side * .035); g.scale(k, k); if (o.a != null) g.globalAlpha *= clamp(o.a); if (o.halo > .01) { g.save(); g.globalAlpha *= o.halo; box(-w / 2, -h / 2 + 4, w, h + 8, 38, C.cream, { b: 20, bc: C.white }); g.restore(); }
  box(-w / 2, -h / 2 + 12, w, h, 34, d, { b: 8, sh: 9, shc: D3 }); box(-w / 2, -h / 2 + dn - 2, w, h, 34, c); txt(label, 0, 22 + dn - 2, F.sora(64), C.white, { ls: 1 });
  if (o.tick > .01) { g.save(); g.translate(-w * .44, -h * .46); g.scale(o.tick, o.tick); g.fillStyle = C.cream; g.beginPath(); g.arc(0, 0, 35, 0, TAU); g.fill(); g.fillStyle = C.navy; g.beginPath(); g.arc(0, 0, 29, 0, TAU); g.fill(); check(0, 1, 34, C.yellow, .2, 1); g.restore(); } g.restore();
}
function stamp(word, t, c, end, o = {}) {      // comes down large in the middle, then moves onto the thing it is about
  if (t < 0) return; const k = t < .09 ? lerp(1.9, .94, E.in2(t / .09)) : lerp(.94, 1, spring(t - .09, 4.2, .1)), m = E.io(clamp((t - o.stay) / .42)), x = lerp(540, end[0], m), y = lerp(L.stamp, end[1], m) - 60 * Math.sin(PI * m), s = lerp(1, end[2], m) * k * (o.k ?? 1); g.save(); g.translate(x, y); g.rotate(lerp(-.07, -.13, m) + .02 * Math.sin(TAU * 5 * t) * decay(t, .16)); g.scale(s, s); if (t < .05) g.globalAlpha *= t / .05; txt(word, 0, 78, F.sora(236), c, { ls: -6, st: 13, stc: C.navy, st2: 12, sh: 15, shc: D3 }); g.restore();
}
function puff(t, x, y, w) { if (t <= 0 || t > .34) return; const p = t / .34; g.save(); g.globalAlpha *= (1 - p) ** 1.4 * .9; g.fillStyle = C.cream; for (let i = 0; i < 10; i++) { const s = i % 2 ? 1 : -1, r = 9 + 13 * hash(i + 3), d = E.out3(p) * (40 + 90 * hash(i * 3 + 1)); g.beginPath(); g.arc(x + s * (w / 2 + d), y - 8 - 46 * hash(i * 5) * E.out2(p), r * (1 - .5 * p), 0, TAU); g.fill(); } g.restore(); }
async function slab(name, amt, icon, y, t, o = {}) {      // one bill lying on the pile; y is its lower edge
  const w = 660, h = L.slab[0], im = await img(`../pic/${icon}.webp`), ih = h * 1.42, iw = ih * im.width / im.height, land = o.land ?? 0, sq = land < 1 ? .16 * Math.exp(-land / .09) * Math.cos(TAU * 4.2 * land) : 0; g.save(); g.translate(540 + (o.dx || 0), y); g.rotate(o.rot || 0); g.scale(1 + sq * .35, 1 - sq);
  box(-w / 2, -h, w, h, 18, C.navy, { b: 6, sh: 7, shc: D3 }); { const z = Math.min(1, 118 / iw); spr(im, -w / 2 + 66, -h / 2 - 2, iw * z, { px: .5, py: .5, rot: -.06 }); } const f = h * .60; txt(name, -w / 2 + 142, -h / 2 + f * .36, F.sora(f), C.cream, { al: 'left' }); txt(amt, w / 2 - 26, -h / 2 + f * .36, F.mono(f * 1.06), C.yellow, { al: 'right', ls: -2 }); g.restore();
}
function slip(name, x, y, t, o = {}) {      // a paid bill weighs nothing
  if (t <= 0) return; const k = pop(t, 2.6, .13), f = F.sora(37), w = tw(name, f) + 112; g.save(); g.translate(x + 7 * Math.sin(TAU * t / 2.7 + x), y + 11 * Math.sin(TAU * t / 2.2 + x * .7)); g.rotate((o.rot || 0) + .025 * Math.sin(TAU * t / 2.9 + x)); g.scale(k, k); box(-w / 2, -40, w, 80, 22, C.cream, { sh: 7, shc: D3 }); g.fillStyle = C.teal; g.beginPath(); g.arc(-w / 2 + 42, 0, 24, 0, TAU); g.fill(); check(-w / 2 + 42, 1, 27, C.white, .2, clamp(t / .3)); txt(name, 27, 13, f, C.navy); g.restore();
}
function bubble(text, x, y, t, o = {}) {      // what a hero says
  if (t <= 0 || t > (o.d || 1)) return; const k = pop(t, 3, .13) * (1 - E.in2(seg(t, (o.d || 1) - .14, o.d || 1))), f = F.sora(o.fs || 54), w = tw(text, f) + 64, h = 104; if (k <= .01) return; g.save(); g.translate(x, y); g.rotate(o.rot ?? .04); g.scale(k, k); g.translate(-(o.ax ?? 0), 0); g.fillStyle = D3; g.beginPath(); g.roundRect(-w / 2 + 5, -h / 2 + 8, w, h, 44); g.fill(); g.fillStyle = C.white; g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, 44); g.fill(); const s = o.tail ?? -1; g.beginPath(); g.moveTo(s * w * .22, h / 2 - 6); g.lineTo(s * w * .40, h / 2 + 44); g.lineTo(s * w * .40 - s * 62, h / 2 - 6); g.fill(); txt(text, 0, 19, f, C.navy); g.restore();
}
