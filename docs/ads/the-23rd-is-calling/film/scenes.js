/* the story, scene by scene */
'use strict';
const U = TL.cut, T = { ...U, put: word('b1', 7), down: word('b1', 10), leaf: word('b5', 7), too: word('v1', 6), free: word('v3', 8), nologin: word('v3', 9) };
const DAY = [[-1, 'hook0'], [T.look, 'hook2'], [T.pick + .02, 'hook3'], [T.down + .02, 'day2'], [V.b2 + .1, 'day4'], [V.a1 - .10, 'day5'], [V.b3 + .16, 'hook4'], [V.a2 - .10, 'hook3'], [V.a3 - .12, 'day1'], [V.b5 + .30, 'day0'], [T.back - .1, 'day3'], [V.b7 + .55, 'hook1']];
const NIGHT = [[-1, 'night0'], [T.put - .05, 'night3', [-105, 0]], [V.b2 - .12, 'night1'], [V.b3 - .10, 'night0'], [V.a2 + .55, 'night1'], [V.b4 - .10, 'night2'], [V.a3 + .25, 'night1'], [V.b5 - .10, 'night3', [-105, 0]], [T.zoom - .2, 'night4'], [T.plan - .05, 'night5']];
//             time          D     the 1st: x, y, size   the 23rd: x, y, size
const TALK = [985, 300, 790, .74, 765, 1345, .60], HEAR = [800, 352, 655, .56, 745, 1310, .80];
const MOVE = [[-1, 2260, 574, 1040, .98, 745, 2720, .80], [T.slide, ...HEAR], [U.a1, ...TALK], [U.b3, ...HEAR], [U.a2, 1035, 430, 815, .66, 765, 1395, .56], [U.b4, -270, 300, -330, .56, 525, 1130, .95], [U.a3, ...TALK], [U.b5, 790, 330, 648, .56, 745, 1300, .80],
  [T.zoom - .3, -270, 300, -330, .56, 575, 1120, .92], [T.bag - .22, -270, 300, -330, .56, 492, 1136, .90], [T.back, 1130, 300, 800, .70, ...(V45 ? [775, 1392, .45] : [765, 1492, .58])], [T.plan, 790, 300, 648, .56, 745, 1300, .80], [T.end, 2260, 285, 1376, .57, 795, 1376, .57]];
const go = (t, c, w) => glide(t, MOVE.map(m => [m[0], m[c]]), w || 13), who = (t, c) => [go(t, c), go(t, c + 1), go(t, c + 2)];
const punch = t => bump(t - T.put, .030, .16, 3) + bump(t - word('b4', 2), .034, .18, 3) + bump(t - word('b3', 0), .018, .12, 3);
const isWarm = t => t >= T.lamp, WARM = t => t < T.lamp ? 0 : 1;
// ---- worlds with people
async function up(t) {      // her payday
  const [x, y, k] = who(t, 2), D = go(t, 1), first = t < T.slide + .5; sunny(t, x, y + 60 * k); const gone = E.in2(clamp((t - T.slide) / .30));
  if (t > T.slide && t < T.open) { const m = E.io(seg(t, T.leaf - .05, T.leaf + .30)), q = pop(t - T.slide - .28, 2.6, .12); if (q > .01) leaf(lerp(866, 800, m), lerp(D - 246, 470, m), lerp(.80, 1.18, m) * q, '1', { rot: .06 + .012 * Math.sin(TAU * t / 2.9) + bump(t - T.leaf - .1, .07, .3, 2), head: 'PAYDAY' }); }
  await person('day', t, DAY, x, y, k, { hold: 1, more: tagOn, skirt: t > T.slide - .05 && t < T.slide + .6 || t > T.back - .1 && t < T.back + .6 ? 420 : 0 }); if (first) { table(TBL + 700 * gone, '#FFF3DC', '#F2C988'); await thing('bag', 176, TBL + 42 + 900 * gone, 292, { rot: -.03 }); await opening(t); } await dropped(t);
}
async function dropped(t) {      // “DOWN!”: the candle leaves her hand
  const e = t - T.down - .02; if (e < 0 || e > .5) return; const [x, y, k] = who(T.down, 2), [ax, ay] = ANCHOR.hook3, X = x + (205 - ax) * k + 40 * e, Y = y + (709 - ay) * k - 430 * e + 3100 * e * e; await thing('candle', X, Y, 262 * k, { rot: -2 * e, py: .5 }); g.save(); g.translate(X, Y); g.rotate(-2 * e); g.scale(k, k); tag('$38', 120, 90, { rot: -.12, fs: 58 }); g.restore();
}
const TAG = { day3: [612, 1010, .16], hook0: [352, 790, -.16], hook1: [960, 700, .16], hook2: [300, 960, -.10], hook3: [325, 800, -.12] };
async function tagOn(n, P) { const at = TAG[n], s = 1 - E.in2(clamp((FT - T.end) / .2)); if (at && s > 0) tag('$38', at[0], at[1], { rot: at[2] + .05 * Math.sin(TAU * FT / 1.7), fs: 58, s }); }
function table(y, c, e, a = 1) { if (a <= 0) return; g.save(); g.globalAlpha *= a; g.fillStyle = 'rgba(11,29,44,.22)'; g.fillRect(-60, y - 16, W + 120, 30); g.fillStyle = e; g.fillRect(-60, y, W + 120, H - y + 60); g.fillStyle = c; g.fillRect(-60, y, W + 120, 58); g.fillStyle = 'rgba(255,255,255,.35)'; g.fillRect(-60, y, W + 120, 7); g.restore(); }
const TBL = 1640;
const LAMP = [124, 1672, 336], BULB = [124, 1330], PLATE = [214, V45 ? 340 : 372];
async function down(t) {      // the evening of the 23rd: cold, and later warm around the lamp
  const [x, y, k] = who(t, 5), [bx, by] = BULB, r = 2400 * E.io(clamp((t - T.lamp) / .75)), warm = t > T.lamp, done = r >= 2399, set = t > T.zoom - .3, full = clamp((-go(t, 1)) / 200);
  if (!done) dusk(t, x, y - 60, { moon: full > .02 ? [set ? 905 : 960, lerp(-90, set ? 420 : 640, E.out2(full)), 64] : null }); if (warm) { g.save(); if (!done) { g.beginPath(); g.arc(bx, by, r, 0, TAU); g.clip(); } cozy(t, x, y - 100 * k); g.restore(); }
  const light = kk => { const o = { night: done ? 0 : .74 }; if (warm && !done) { o.wipe = r / kk; o.bulb = [(bx - x) / kk + 605 + 110, (by - y) / kk + 692 + 40]; } if (last(NIGHT, FT) === NIGHT.length - 1) { o.warm = .8; o.lamp = [708, 905, 430]; } else if (warm) { o.warm = .22; o.lamp = [100, 700, 900]; } return o; };
  await person('night', t, NIGHT, x, y, k, { light, hold: 1, more: async n => { if (n === 'night5') flame(598, 902, .84, t); } }); await onTable(t, r, set);
}
async function onTable(t, r, set) {      // noodles and a lamp; later the groceries, and a dinner made of them.  Cold and warm are two drawings of the same things, the circle of light is between them
  const e = t - T.bag, y = TBL + 30, whole = r > 2300, away = E.in2(seg(t, T.back - .1, T.back + .25)), nx = glide(t, [[-1, 212], [T.zoom - .3, 372]]), f = clamp(e / .6), px = nx - 700 * E.out2(f), py = y - 300 * Math.sin(PI * f);
  const all = async warm => {
    table(TBL, warm ? '#F0B667' : '#2B5677', warm ? '#D9934A' : '#1C425F');
    if (set && away < 1) { const q = E.out3(seg(t, T.zoom - .3, T.zoom + .2)), k = 1 + bump(t - T.lamp, .05, .12, 4); if (warm) glow(...BULB, 560, '#FFF1BF', .55 * (1 - away)); await thing(warm ? 'lamp_on' : 'lamp_off', LAMP[0] - 460 * away, LAMP[1], LAMP[2], { sx: q * k, sy: q / k }); }
    if (f < 1) { if (f <= 0) steam(px + 10, y - 330, 1, t, warm ? .8 : .55); await thing(warm ? 'noodles' : 'noodles_night', px, py, 300, { rot: -2.6 * f }); }
  };
  if (!whole) await all(0); if (r > 0) { g.save(); if (!whole) { g.beginPath(); g.arc(...BULB, r, 0, TAU); g.clip(); } await all(1); g.restore(); }
  const fall = clamp((e + .20) / .20), hop = bump(e, .07, .15, 3); if (e > -.2 && t < T.back + .14) { const q = E.in2(seg(t, T.back - .08, T.back + .12)); await thing('groceries', 872 + 540 * q, lerp(-300, y + 6, fall ** 1.8), 384, { sx: 1 + 1.6 * hop, sy: 1 - 1.6 * hop, rot: .02 + .1 * q }); puff(e, 872, y, 430); }
  await dinner(t, E.out3(seg(t, T.back + .06, T.back + .40)));
}
async function dinner(t, i) { if (i <= 0) return; const x = lerp(-300, PLATE[0], i), y = TBL - (V45 ? 60 : 0); steam(x - 20, y - 170, 1.25, t, .85 * i); await thing('plate', x, y + 44, PLATE[1], { rot: .10 * (1 - i) }); }
function steam(x, y, k, t, a) { g.save(); g.translate(x, y); g.scale(k, k); g.lineCap = 'round'; for (let j = 0; j < 3; j++) { const u = (t * .34 + j / 3) % 1, h = 150, y0 = -h * u; g.globalAlpha = 1; for (const [w, o] of [[30, .10], [19, .14], [9, .22]]) { g.strokeStyle = `rgba(255,249,240,${(o * a * Math.sin(PI * u)).toFixed(3)})`; g.lineWidth = w * (.7 + .6 * u); g.beginPath(); for (let q = 0; q <= 12; q++) { const v = q / 12, X = (j - 1) * 46 + 17 * Math.sin(TAU * (v * .85 + t * .30) + j * 2.1) * (.4 + v), Y = y0 - v * 105; g[q ? 'lineTo' : 'moveTo'](X, Y); } g.stroke(); } } g.restore(); }
function puff(e, x, y, w) { if (e < 0 || e > .5) return; const p = e / .5; g.save(); g.globalAlpha *= (1 - p) * .9; g.fillStyle = C.cream; for (let i = 0; i < 9; i++) { const s = i / 8 * 2 - 1; g.beginPath(); g.arc(x + s * w * (.48 + .35 * E.out3(p)), y - 10 - 60 * E.out2(p) * (1 - s * s * .5) * hash(i + 3), (16 + 26 * hash(i)) * (1 - p * .6), 0, TAU); g.fill(); } g.restore(); }
// ---- the first second
const HAND = [890, 1415];
async function opening(t) {
  const k1 = pop(t + .30, 2.6, .10), gone = E.in2(clamp((t - T.slide + .02) / .32)), c2 = pop(t - .16, 2.8, .11); const lab = (s, y, fs, k, bg, c, rot) => { if (k <= .01) return; const f = F.sora(fs), w = tw(s, f, -1.5) + fs * .9, hh = fs * 1.52; g.save(); g.translate(540, y - 620 * gone); g.rotate(rot); g.scale(k, k); box(-w / 2, -hh / 2, w, hh, 26, bg, { b: 0, sh: 9, shc: D3 }); txt(s, 0, fs * .35, f, c, { ls: -1.5 }); g.restore(); };
  lab('POV: it’s payday.', 318, 70, k1, C.white, C.navy, -.012); lab('The 23rd is calling.', 432, 70, c2, C.navy, C.yellow, .010);
  const buzz = TL.ring.reduce((a, r) => { const e = t - r; return a + (e > 0 && e < .42 ? Math.sin(PI * clamp(e / .42)) : 0); }, 0), e = t - .04, q = E.in2(seg(t, T.look - .10, T.look + .07)), x = lerp(836, HAND[0], q), y = lerp(lerp(1950, 1190, pop(e, 2.4, .13)), HAND[1], q); if (e > 0 && q < 1) { if (q < .1) waves(x, y, buzz, t); g.save(); g.translate(x, y); g.scale(1 - .75 * q, 1); g.translate(-x, -y); await phone(x + 7 * buzz * Math.sin(TAU * 26 * t), y, lerp(.82, .78, q), lerp(.10, .17, q) + .035 * buzz * Math.sin(TAU * 23 * t), t); g.restore(); }
}
function waves(x, y, a, t) { if (a < .02) return; g.save(); g.translate(x, y); g.strokeStyle = C.navy; g.lineCap = 'round'; for (const s of [-1, 1]) for (let i = 0; i < 2; i++) { g.globalAlpha = a * (1 - .35 * i); g.lineWidth = 13; g.beginPath(); g.arc(0, 0, 215 + 40 * i + 10 * Math.sin(TAU * 6 * t), s < 0 ? PI - .34 : -.34, s < 0 ? PI + .34 : .34); g.stroke(); } g.restore(); }
// ---- the dialogue: up to the calendar, and again after it
function speech(t) {
  const [dx, dy, dk] = who(t, 2), [nx, ny, nk] = who(t, 5), D = go(t, 1), dm = [dx + 95 * dk, dy + 120 * dk], nm = [nx - 95 * nk, ny + 105 * nk], A = { side: -1, x: 1012 }, N = { side: 1, x: 66, day: '23' };
  const n = (l, R, o) => bubble(l, R, t, { ...N, y: D + 96, tip: nm, till: over(l) + .12, fs: 74, ...o }), a = (l, R, o) => bubble(l, R, t, { ...A, y: 292, tip: dm, till: over(l) + .12, fs: 74, ...o });
  const n3 = [nx - 165 * nk, ny + 130 * nk];      // she leans to the left when she points
  bubble('b1', ['Hey.', 'It’s_you.~2'], t, { side: -1, x: 1004, y: 590, day: '23', fs: 74, tip: [790, 1010], till: T.slide + .02 }); n('b1', ['From', 'the 23rd.~2'], { n0: 3, fs: 78, till: T.put - .10 }); n('b1', ['PUT THE', 'CANDLE', '*DOWN!'], { n0: 7, fs: 82, shout: 1, y: D + 118, tip: n3 });
  n('b2', ['We have', '*$11~2 left.'], {}); a('a1', ['$11…~2', 'a_day?~2'], { fs: 104 }); n('b3', ['*TOTAL.'], { shout: 1, fs: 92, y: D + 190 }); a('a2', ['But it’s #sandalwood!'], { fs: 72, grow: 1 });
  bubble('b4', ['We can’t', '*EAT', 'a_candle!~2'], t, { side: 1, x: 120, y: 300, day: '', shout: 1, fs: 104, tip: [nx - 20, ny - 330], till: over('b4') + .06 });
  a('a3', ['Okay, okay!', 'What do I do?'], { fs: 64 }); n('b5', ['Ask', '@MITA!'], { fs: 96, till: word('b5', 2) - .10, tip: n3 }); n('b5', ['For you,', 'it’s still', 'the *1st!'], { n0: 2, till: T.open - .02, tip: n3 });
  a('a4', ['And the', 'candle?'], { fs: 92 }); n('b7', ['It’s in', 'the +plan.'], {});
}
async function talkScene(t) {
  const D = go(t, 1), z = 1 + punch(t); g.save(); g.translate(540, 1000); g.scale(z, z); g.translate(-540, -1000); if (D > 2100) await up(t); else await split(t, D, () => up(t), () => down(t)); g.restore();
  if (t > T.plan) await tile17(t); speech(t);
}
// ---- MITA lays out the month
const CELL = { 1: [244, 211], 2: [407, 211], 3: [570, 211], 4: [732, 211], 5: [895, 211], 6: [1058, 211] }; for (let d = 7; d <= 28; d++) CELL[d] = [[81, 244, 407, 570, 732, 895, 1058][d % 7], 211 + 168 * Math.floor(d / 7)];
const CARD = { x: 58, y: 372, w: 964, cx: 36, cy: 92, cw: 1216, ch: 1064 }, cs = CARD.w / CARD.cw, cellAt = d => [CARD.x + (CELL[d][0] - CARD.cx) * cs, CARD.y + (CELL[d][1] - CARD.cy) * cs, 151 * cs, 157 * cs];
const ICON = { 1: 'house', 5: 'phone', 12: 'bulb', 17: 'candle', 23: 'groceries', 26: 'car' };
async function month(t) {
  const e = t - T.open, im = await img('../pic/month.png'), z = E.io(seg(t, T.zoom, T.zoom + .55)), [x, y, w, hh] = cellAt(23), b = t - T.too, kk = 1 + 1.75 * pop(b, 2.4, .13), q = clamp((kk - 1) / 1.75), cx = lerp(x + w / 2, 540, .5 * q), cy = y + hh / 2 - 70 * q;
  g.save(); g.translate(cx, cy); g.scale(1 + .4 * z, 1 + .4 * z); g.translate(-cx, -cy); rays('#CCFBF1', '#DDFDF6', 540, 800, 16, t * .05); const k = pop(e - .02, 2.2, .13), sc = .8 + .2 * k;
  { const u = pop(e - .30, 1.7, .16), P = V45 ? [540, 1532 + 420 * (1 - u), .45] : [540, 1712 + 700 * (1 - u), .74]; await person('day', t, [[-1, 'day4']], ...P, { slot: 'peek', mute: 1 }); }
  g.save(); g.translate(540, 800); g.scale(sc, sc); g.translate(-540, -800); const lk = pop(e - .1, 2.6, .11); if (lk > 0) { const f = F.sora(45), two = t > T.too - .02, s = two ? 'The 23rd, too.' : 'lays out the whole month', tx = tw(s, f, -1), lw = two ? 0 : 190, W0 = lerp(190 + 18 + tw('lays out the whole month', f, -1), tw('The 23rd, too.', F.sora(56), -1), soft(t - T.too + .02, 26)) + 84, fl = two ? pop(t - T.too + .02, 2.8, .12) : 1; g.save(); g.translate(540, 312); g.scale(lk, lk); box(-W0 / 2, -52, W0, 100, 50, C.white, { b: 0, sh: 9, shc: 'rgba(25,60,87,.20)' }); if (two) txt(s, 0, 19, F.sora(56), C.red, { ls: -1, s: fl, sx: fl }); else { logo(-W0 / 2 + 42 + 95, -31, 58); txt(s, -W0 / 2 + 42 + 208, 15, f, C.navy, { al: 'left', ls: -1 }); } g.restore(); }
  box(CARD.x, CARD.y, CARD.w, CARD.ch * cs, 44, C.white, { b: 0, sh: 14, shc: 'rgba(25,60,87,.20)' }); const crop = (a, b, c, d) => g.drawImage(im, a, b, c, d, CARD.x + (a - CARD.cx) * cs, CARD.y + (b - CARD.cy) * cs, c * cs, d * cs); crop(70, 132, 1150, 62); crop(70, 1056, 400, 64);
  g.fillStyle = '#F3F5F8'; for (let d = 1; d <= 28; d++) { const [px, py, pw, ph] = cellAt(d); if (e - when(d) < .3) { g.beginPath(); g.roundRect(px + 4, py + 4, pw - 8, ph - 8, 18); g.fill(); } }
  for (let d = 1; d <= 28; d++) { const [a, b] = CELL[d], [px, py, pw, ph] = cellAt(d), q = e - when(d), kk = d === 1 ? (q > 0 ? 1 : 0) : pop(q, 3, .10); if (kk <= .01) continue; g.save(); g.translate(px + pw / 2, py + ph / 2); g.scale(kk, kk); g.drawImage(im, a - 5, b - 5, 161, 167, -pw / 2 - 5 * cs, -ph / 2 - 5 * cs, 161 * cs, 167 * cs); g.restore(); }
  for (const d in ICON) { const [px, py, pw, ph] = cellAt(d), q = pop(e - when(+d) - .10, 2.8, .12), big = { house: 74, phone: 40, bulb: 50, candle: 62, groceries: 66, car: 84 }[ICON[d]]; if (q > .01 && !(d == 23 && b > 0)) { g.save(); g.translate(px + pw * .80, py + ph * .20); g.scale(q, q); g.rotate(.06); await icon(ICON[d], big); g.restore(); } }
  g.restore(); g.restore(); if (b < -.02) return; const c = clamp(z / .3); if (c < 1) { g.save(); g.translate(cx, cy); g.scale(kk, kk); await tile(w, hh, '23', '$85', 'groceries', b); g.restore(); }
  if (z > 0) { const W1 = W * 1.06, H1 = H * 1.05, ww = w * kk * (W1 / (w * kk)) ** z, h2 = hh * kk * (H1 / (hh * kk)) ** z, X = lerp(cx, 540, z), Y = lerp(cy, 960, z), s = lerp(.40, 1, z), rr = lerp(21 * kk, 0, z); g.save(); g.globalAlpha = c; g.fillStyle = C.navy; g.beginPath(); g.roundRect(X - ww / 2 - 14, Y - h2 / 2 - 14, ww + 28, h2 + 28, rr + 14); g.fill(); g.beginPath(); g.roundRect(X - ww / 2, Y - h2 / 2, ww, h2, rr); g.clip(); g.translate(X, Y); g.scale(s, s); g.translate(-lerp(575, 540, z), -lerp(1000, 960, z)); await down(t); g.restore(); }
}
const when = d => { const r = Math.floor(d / 7), c = d % 7; return .40 + .052 * Math.hypot((c - 1) * 1.0, r * 1.35) * 2.6; };
async function icon(n, w) { const own = ['candle', 'groceries'].includes(n), im = await img(own ? `../pic/${n}.webp` : `../../can-she-buy-it/pic/${n}.webp`); g.drawImage(im, -w / 2, -w * im.height / im.width * .5, w, w * im.height / im.width); }
async function tile(w, hh, d, m, pic, b, o = {}) { box(-w / 2, -hh / 2, w, hh, 21, '#EEEFFF', { b: 5, bc: C.navy, sh: 7, shc: D3 }); txt(d, -w * .40, -hh * .16, '800 33px Inter', C.navy, { al: 'left' }); txt(m, -w * .40, hh * .36, '700 34px Inter', '#0C8A7D', { al: 'left' }); const q = pop(b - .12, 2.6, .13); if (q > .01) { g.save(); g.translate(w * .31, -hh * .27); g.rotate(.08); g.scale(q, q); await icon(pic, o.iw || 62); g.restore(); } }
async function tile17(t) { const e = t - word('b7', 3) + .02, k = pop(e, 2.6, .12) * (1 - E.in2(clamp((t - T.end + .05) / .2))); if (k <= .01) return; g.save(); g.translate(822, 500); g.rotate(.05 + .012 * Math.sin(TAU * t / 2)); g.scale(2.35 * k, 2.35 * k); await tile(119.7, 124.5, '17', '$38', 'candle', e, { iw: 66 }); g.restore(); }
// ---- both of them, and what to do now
async function finale(t) {
  const D = go(t, 1, 9), P = edge(D, t), e = t - T.end, hy = 336, ck = pop(t - T.cta, 2.0, .12); sunny(t, 540, 1150); if (D < 2150) { g.save(); g.beginPath(); g.moveTo(-60, H + 60); P.forEach(p => g.lineTo(...p)); g.lineTo(W + 60, H + 60); g.closePath(); g.clip(); cozy(t, 745, 1300); g.restore(); }
  const [dx, dy, dk] = who(t, 2), [nx, ny, nk] = who(t, 5), open = D < 2150; if (open) { g.save(); g.beginPath(); g.moveTo(-60, -60); P.forEach(p => g.lineTo(...p)); g.lineTo(W + 60, -60); g.closePath(); g.clip(); } await person('day', t, DAY, dx, dy, dk, { mute: 1, more: tagOn, skirt: e < .8 ? 420 : 0 }); if (open) g.restore();
  if (open) for (const [w, c, d] of [[30, 'rgba(11,29,44,.28)', 8], [18, C.cream, 0]]) { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); P.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](p[0], p[1] + d)); g.stroke(); }
  await person('night', t, NIGHT, nx, ny, nk, { mute: 1, light: () => ({ warm: .55, lamp: [708, 905, 430] }), more: async n => flame(598, 902, .84, t) }); if (e < .4) table(TBL, '#F0B667', '#D9934A'); table(TBL, '#FFF3DC', '#F2C988', clamp(e / .4)); if (e < .35) await dinner(t, 1 - E.in2(e / .35));
  [['What does your', 0], ['23rd look like?', 3]].forEach(([s, i], j) => { const k = pop(t - word('v2', i) + .10, 2.6, .10); if (k > .01) txt(s, 540, hy + j * 92, F.sora(84), C.navy, { s: k, sx: k, ls: -2, st: 11, stc: C.cream }); });
  if (ck < .99) { const k = pop(t - word('v2', 3) - .10, 2.6, .12) * (1 - clamp(ck)); if (k > .01) { leaf(540, 690, 1.62 * k, '23', { rot: -.03 + .02 * Math.sin(TAU * t / 1.8), head: 'YOURS?', hs: 36 }); } }
  await cta(t, ck);
}
async function cta(t, c) {
  const cy = 476; if (c > .01) { g.save(); g.translate(540, cy + 130); g.scale(c, c); g.translate(-540, -(cy + 130)); box(84, cy, 912, 268, 46, C.white, { b: 0, sh: 13, shc: D3 }); logo(540, cy + 30, 80); box(120, cy + 136, 840, 108, 54, C.navy, { sh: 8, shc: 'rgba(25,60,87,.25)' }); const f = F.sora(46, 700), s1 = 'Try the MITA plugin ', s2 = 'in ChatGPT', w = tw(s1 + s2, f, -.5); txt(s1, 540 - w / 2, cy + 206, f, C.white, { al: 'left', ls: -.5 }); txt(s2, 540 - w / 2 + tw(s1, f, -.5), cy + 206, f, C.yellow, { al: 'left', ls: -.5 });
    const q = Math.max(seg(t, T.cta + .9, T.cta + 1.55) % 1, seg(t, T.nologin + 1.0, T.nologin + 1.65) % 1); if (q > 0) { g.save(); g.beginPath(); g.roundRect(120, cy + 136, 840, 108, 54); g.clip(); const X = lerp(0, W, q), G = g.createLinearGradient(X - 90, cy + 170, X + 90, cy + 210); G.addColorStop(0, 'rgba(255,255,255,0)'); G.addColorStop(.5, 'rgba(255,255,255,.34)'); G.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = G; g.fillRect(X - 130, cy + 130, 260, 120); g.restore(); } g.restore(); }
  const badge = (s, x, y, fs, col, e, rot) => { const z = pop(e, 2.9, .12); if (z <= .01) return; const f = F.sora(fs), w = tw(s, f, -1) + 70, hh = fs * 1.7; g.save(); g.translate(x, y); g.rotate(rot + .012 * Math.sin(TAU * t / 2.3 + x)); g.scale(z, z); box(-w / 2, -hh / 2, w, hh, 26, col, { b: 9, sh: 11, shc: D3 }); txt(s, 0, fs * .35, f, C.white, { ls: -1 }); g.restore(); }; const by = cy + 350; badge('It’s free', 268, by, 80, C.red, t - T.free, -.045); badge('No bank login', 742, by + 4, 60, '#0E9A8B', t - T.nologin, .03);
  const n = seg(t, T.cta + .4, T.cta + .9); if (n > 0) ['Independent app. Not affiliated with, endorsed or sponsored by OpenAI.', 'Fictional account. Calendar figures by MITA. Person is AI-generated.'].forEach((s, i) => txt(s, 540, by + 122 + i * 31, F.man(23.5, 700), 'rgba(25,60,87,.95)', { a: n }));
}
