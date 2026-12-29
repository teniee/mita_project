/* "I did it again": the takes of the person, cut together, with captions and MITA's own calendar card.   seek(t) draws the moment t.
   full  = the person fills the picture;   green = the person stands in front of a picture, like the green-screen effect in the apps */
'use strict';
const W = 1080, H = 1920, PI = Math.PI, TAU = 2 * PI, Q = new URLSearchParams(location.search), P = D.pieces, C = { navy: '#193C57', yellow: '#FFD25F', red: '#F44336', teal: '#14B8A6', purple: '#6B73FF', mint: '#CCFBF1', cream: '#FFF9F0', dteal: '#0B7F73', ink: '#0D0D0D', gray: '#5D6B76' };
const cv = document.getElementById('c'), g = cv.getContext('2d', { alpha: false }); g.imageSmoothingQuality = 'high';
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x, lerp = (a, b, k) => a + (b - a) * k, seg = (t, a, b) => clamp((t - a) / (b - a)), io = x => x * x * (3 - 2 * x), out3 = x => 1 - (1 - x) ** 3;
const pop = x => { x = clamp(x); return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2; };   // quick arrival with a small overshoot
const F = { sora: (s, w = 800) => `${w} ${s}px Sora`, man: (s, w = 800) => `${w} ${s}px Manrope`, mono: s => `700 ${s}px "Space Mono"`, ui: (s, w = 700) => `${w} ${s}px Inter` };
const tw = (s, f, ls = 0) => { g.save(); g.font = f; g.letterSpacing = ls + 'px'; const w = g.measureText(s).width; g.restore(); return w; };
function txt(s, x, y, f, c, al = 'center', ls = 0, a = 1) { g.save(); g.globalAlpha *= a; g.font = f; g.fillStyle = c; g.textAlign = al; g.letterSpacing = ls + 'px'; g.fillText(s, x, y); g.restore(); }
function box(x, y, w, h, r, fill, sh = 0) { g.save(); if (sh) { g.shadowColor = 'rgba(12,30,46,.22)'; g.shadowBlur = sh; g.shadowOffsetY = sh * .3; } g.fillStyle = fill; g.beginPath(); g.roundRect(x, y, w, h, r); g.fill(); g.restore(); }
function at(x, y, k, draw, rot = 0, a = 1) { if (a <= 0 || k <= 0) return; g.save(); g.globalAlpha *= a; g.translate(x, y); g.rotate(rot); g.scale(k, k); g.translate(-x, -y); draw(); g.restore(); }
// ---- pictures
const mem = new Map(), load = async p => { if (mem.has(p)) return mem.get(p); let e = null; try { const i = new Image(); i.src = p; await i.decode(); e = i; } catch (_) { } mem.set(p, e); if (mem.size > 40) for (const k of mem.keys()) { if (!k.startsWith('ui/')) { mem.delete(k); break; } } return e; };
const pad = n => String(n).padStart(5, '0'), UI = {}, MP = Object.entries(LOGO.mark).map(([k, [c, d]]) => [c, new Path2D(d)]), WP = new Path2D(LOGO.word);
function mark(x, y, h) { const s = h / 71; g.save(); g.translate(x, y); g.scale(s, s); for (const [c, p] of MP) { g.fillStyle = c; g.fill(p); } g.restore(); }
function word(x, y, h, c) { const s = h / 57.8; g.save(); g.translate(x, y); g.scale(s, s); g.fillStyle = c; g.fill(WP); g.restore(); }
function logoRow(cx, y, h, c = C.navy) { const w = h * 72.97 / 71, wh = h * .72, ww = LOGO.wordW ? LOGO.wordW * wh / 57.8 : wh * 3.6, gap = h * .3, x = cx - (w + gap + ww) / 2; mark(x, y, h); word(x + w + gap, y + (h - wh) / 2, wh, c); }
// a plain stand-in until the takes are there
function dummy(green, t) { if (!green) { const q = g.createLinearGradient(0, 0, 0, H); q.addColorStop(0, '#6E7F8C'); q.addColorStop(1, '#3C4A55'); g.fillStyle = q; g.fillRect(-W, -H, 3 * W, 3 * H); } g.fillStyle = '#C9B4A2'; const y = green ? 1230 : 740, r = green ? 150 : 250; g.beginPath(); g.ellipse(540, y, r * .8, r, 0, 0, TAU); g.fill(); g.fillStyle = '#8B97A1'; g.beginPath(); g.roundRect(540 - r * 1.9, y + r * 1.15, r * 3.8, 1400, r * .7); g.fill(); g.fillStyle = '#7a3b36'; g.beginPath(); g.ellipse(540, y + r * .45, r * .22, r * (.04 + .10 * Math.abs(Math.sin(t * 13))), 0, 0, TAU); g.fill(); }
async function person(p, n, t) {   // warp [a, b, c] of a take: instead of its pictures a..c only b..c are shown, a little slower
  const green = p.mode === 'green', src = (D.src || {})[p.take] || {}, k = src.warp, f0 = p.s0 + n, f = k && f0 < k[2] ? Math.round(k[1] + Math.max(0, f0 - k[0]) * (k[2] - k[1]) / (k[2] - k[0])) : f0, dir = Q.has('stand') ? 'stand' : p.take, e = await load(`../frames/${dir}${green ? '_a' : ''}/${pad(Q.has('stand') ? 1 : f + 1)}.${green ? 'png' : 'jpg'}`);
  g.save();
  if (!e) { if (!green) { g.translate(540, 800); g.scale(p.zoom || 1, p.zoom || 1); g.translate(-540, -800); } dummy(green, t); }
  else if (green) {   // she sits in a small window in front of the picture, her head sticks out of it
    const s = (p.gs || src.gs || 1), w = W * s, h = w * e.height / e.width, cx = p.gx ?? src.gx ?? 540, y0 = (p.gy ?? src.gy ?? H) - h, draw = i => { g.save(); if (p.flip ?? src.flip) { g.translate(2 * cx, 0); g.scale(-1, 1); } g.drawImage(i, cx - w / 2, y0, w, h); g.restore(); }, win = p.win ?? src.win;
    if (!win) draw(e);
    else { const [x, y, a, b] = win, room = await load(`../frames/${dir}/${pad(f + 1)}.jpg`); box(x - 8, y - 8, a + 16, b + 16, 52, '#fff', 46); g.save(); g.beginPath(); g.roundRect(x, y, a, b, 44); g.clip(); draw(room); g.restore(); g.beginPath(); g.rect(x - 8, 0, a + 16, y + .5); g.clip(); draw(e); }
  }
  else { const z = Math.max(W / e.width, H / e.height) * (p.zoom || 1) * lerp(1, 1.018, n / Math.max(1, p.n)), w = e.width * z, h = e.height * z, x = clamp(540 - (p.cx ?? src.cx ?? .5) * w, W - w, 0), y = clamp(800 - (p.cy ?? src.cy ?? .4167) * h, H - h, 0); g.drawImage(e, x, y, w, h); }
  g.restore();
}
// ---- the pictures behind the person
const WD = p => D.words.filter(w => w.p === p.i), when = (p, s) => { const w = WD(p).find(w => w.w.toLowerCase().includes(s)); if (!w) throw Error('no word ' + s); return w.a; };
const SC = .9 * W / 390, CX = W * .05, TOP = 394, CW = D.cells.w, KX = 19, KS = .9 * W / (CW - 2 * KX);   // one unit of the card on the film, where the card begins; the calendar comes from a phone CW units wide and is shown from KX on
function backdrop(t) { g.fillStyle = C.cream; g.fillRect(0, 0, W, H); g.fillStyle = 'rgba(25,60,87,.075)'; for (let y = 18; y < H; y += 44) for (let x = 18; x < W; x += 44) { g.beginPath(); g.arc(x, y, 2.4, 0, TAU); g.fill(); } }
function cardPart(img, y0, y1, dy = 0, dim = null) {   // a strip of MITA's card (its own units) in a white frame
  const h = (y1 - y0) * SC; box(CX, TOP, 390 * SC, h, 44, '#fff', 46); g.save(); g.beginPath(); g.roundRect(CX, TOP, 390 * SC, h, 44); g.clip(); const s = img.width / 390; g.drawImage(img, 0, (y0 + dy) * s, 390 * s, (y1 - y0) * s, CX, TOP, 390 * SC, h); if (dim) dim(); g.restore();
}
function ring(x, y, w, h, r, c, k, lw = 9) { if (k <= 0) return; g.save(); g.strokeStyle = c; g.lineWidth = lw; g.lineCap = 'round'; const L = 2 * (w + h); g.setLineDash([L * k, L * 2]); g.beginPath(); g.roundRect(x, y, w, h, r); g.stroke(); g.restore(); }
const CY0 = 16, CALH = 24 + 26.1 + 4 * 56 - CY0 + 4;   // the week days and four whole rows
const CELL = (set, day) => { const c = D.cells[set], b = c.cells[day - 1][1]; return [CX + (b[0] - KX) * KS, TOP + (b[1] - c.y0 - CY0) * KS, b[2] * KS, b[3] * KS]; };
function calendar(img, over = null, veil = 0) { const h = CALH * KS, s = img.width / CW; box(CX, TOP, .9 * W, h, 44, '#fff', 46); g.save(); g.beginPath(); g.roundRect(CX, TOP, .9 * W, h, 44); g.clip(); g.drawImage(img, KX * s, CY0 * s, (CW - 2 * KX) * s, CALH * s, CX, TOP, .9 * W, h); if (over) over(); if (veil) { g.fillStyle = `rgba(255,255,255,${veil})`; g.fillRect(CX, TOP, .9 * W, h); } g.restore(); }
const cellImg = (set, day, k = 1, grow = 1) => { const c = D.cells[set], b = c.cells[day - 1][1], s = UI['cal_' + set].width / CW, [x, y, w, h] = CELL(set, day); at(x + w / 2, y + h / 2, k * grow, () => { g.save(); g.beginPath(); g.roundRect(x, y, w, h, 12 * KS); g.clip(); g.drawImage(UI['cal_' + set], b[0] * s, (b[1] - c.y0) * s, b[2] * s, b[3] * s, x, y, w, h); g.restore(); }, 0, clamp(k * 1.6)); };
const ICON = { make: x => { g.beginPath(); g.roundRect(-30, -20, 60, 40, 7); g.stroke(); g.beginPath(); g.arc(0, 0, 9, 0, TAU); g.stroke(); }, bill: x => { g.beginPath(); g.moveTo(-20, -28); g.lineTo(20, -28); g.lineTo(20, 28); g.lineTo(10, 20); g.lineTo(0, 28); g.lineTo(-10, 20); g.lineTo(-20, 28); g.closePath(); g.stroke(); g.beginPath(); g.moveTo(-9, -12); g.lineTo(9, -12); g.moveTo(-9, 2); g.lineTo(9, 2); g.stroke(); }, save: x => { g.beginPath(); g.moveTo(-30, 26); g.lineTo(30, 26); g.moveTo(0, 26); g.lineTo(0, -6); g.stroke(); g.beginPath(); g.ellipse(-13, -10, 15, 9, .5, 0, TAU); g.stroke(); g.beginPath(); g.ellipse(13, -18, 15, 9, -.5, 0, TAU); g.stroke(); } };
const gone = (day, k) => { const [x, y, w, h] = CELL('before', day); if (k > 0) { g.save(); g.globalAlpha = clamp(k * 3); g.fillStyle = '#fff'; g.fillRect(x - 5, y - 5, w + 10, h + 10); g.restore(); } };   // a day that was lifted out leaves its place empty
const LEFT = 118;   // the enlarged Saturdays step to the left, away from the icons of the app
// one Saturday, larger than the rest: the amount changes from MITA's calendar before the dinner to the one after it
function sat(x, y, w, h, day, k, u, c) { at(x + w / 2, y + h / 2, k, () => { box(x - 5, y - 5, w + 10, h + 10, 14 * KS, '#fff', 40); const set = u > .5 ? 'after' : 'before', e = CELL(set, day); g.save(); g.translate(x - e[0], y - e[1]); cellImg(set, day); g.restore(); ring(x, y, w, h, 12 * KS, c, u, 8); }); }
const SCENE = {
  tell(p, t) {   // the logo until the first line comes
    const l = 1 - seg(t, when(p, 'make') - .20, when(p, 'make') - .04); at(540, 560, .84 + .16 * pop(seg(t, p.at, p.at + .22)), () => logoRow(540, 484, 152), 0, l);
    [['make', 'make', 'You make', '$3,400', C.mint, C.dteal], ['bills', 'bill', 'Your bills', '$1,888.50', '#FFE9E6', C.red], ['save', 'save', 'You save', '$500', '#FFF1CC', '#9A6A00']].forEach(([w, ic, a, b, c, d], i) => {
      const k = seg(t, when(p, w) - .10, when(p, w) + .16), y = TOP + i * 200; at(540, y + 88, .7 + .3 * pop(k), () => { box(CX, y, 390 * SC, 176, 40, '#fff', 40); box(CX + 34, y + 34, 108, 108, 30, c); g.save(); g.translate(CX + 88, y + 88); g.strokeStyle = d; g.lineWidth = 6; g.lineJoin = g.lineCap = 'round'; ICON[ic](); g.restore(); txt(a, CX + 176, y + 106, F.man(50, 700), C.navy, 'left', -1); txt(b, CX + 390 * SC - 40, y + 108, F.sora(56, 700), C.navy, 'right', -2); }, 0, clamp(k * 2)); });
  },
  days(p, t) {   // the empty month fills up, one date after the other
    const s = D.cells.feb01, a = when(p, 'splits') - .05, z = when(p, 'days') + .05; calendar(UI.cal_feb01, () => { g.fillStyle = '#fff'; g.fillRect(CX, TOP + (s.cells[0][1][1] - s.y0 - CY0 - 2) * KS, .9 * W, 1000); });
    for (let d = 1; d <= 27; d++) { const k = seg(t, lerp(a, z, (d - 1) / 27), lerp(a, z, (d - 1) / 27) + .20); if (k > 0) cellImg('feb01', d, .5 + .5 * pop(k)); }
  },
  month(p, t) {   // the sum of the month, marked with a yellow pen
    const k = io(seg(t, when(p, 'eight') - .05, when(p, 'hundred') + .25)); cardPart(UI.inline, 0, 212, 0, () => { if (k > 0) { g.save(); g.globalCompositeOperation = 'multiply'; g.fillStyle = C.yellow; g.beginPath(); g.roundRect(CX + 10 * SC, TOP + 64 * SC, 162 * SC * k, 29 * SC, 7 * SC); g.fill(); g.restore(); } });
  },
  coffee(p, t) {
    const roll = io(seg(t, p.at - .02, p.at + .38)), y0 = lerp(0, 253, roll), k = io(seg(t, when(p, 'coffee') - .05, when(p, 'coffee') + .3)); cardPart(UI.inline, 0, 212, y0, () => { g.fillStyle = '#fff'; g.fillRect(CX, TOP + (253 - y0) * SC, 390 * SC, 9.5 * SC); if (k > 0) { g.fillStyle = `rgba(255,255,255,${.66 * k})`; const a = TOP + (294 - y0) * SC, b = TOP + (341 - y0) * SC; g.fillRect(CX, TOP, 390 * SC, Math.max(0, a - TOP)); g.fillRect(CX, b, 390 * SC, 900); } });
    ring(CX + 9 * SC, TOP + (294 - y0) * SC, 372 * SC, 47 * SC, 14 * SC, C.yellow, k, 11);
  },
  over(p, t) {
    const b = when(p, 'saturday'), v = io(seg(t, b - .25, b)); calendar(UI.cal_before, null, .62 * v); const u = seg(t, b + .06, b + .30), [x, y, w, h] = CELL('before', 20), k = 1 + .36 * v; gone(20, v); if (v > 0) sat(x - LEFT * v, y - 30 * v, w, h, 20, k, u, C.red);
  },
  next(p, t) {
    calendar(UI.cal_before, null, .62); gone(20, 1); const [x, y, w, h] = CELL('after', 20), [x2, y2] = CELL('after', 27), b = when(p, 'next') - .14, v = io(seg(t, b, b + .22)), u = seg(t, b + .20, b + .42);
    gone(27, v); sat(x - LEFT, y - 30, w, h, 20, 1.36, 1, C.red); if (v > 0) sat(x2 - LEFT * v, y2 + 26 * v, w, h, 27, 1 + .36 * v, u, C.teal);
    const q = seg(t, b + .08, b + .44); if (q > 0) { const X = x - LEFT - 40, Y0 = y - 30 + h * .5, Y1 = y2 + 26 + h * .55; g.save(); g.strokeStyle = C.navy; g.lineWidth = 11; g.lineCap = g.lineJoin = 'round'; g.setLineDash([420 * io(q), 900]); g.beginPath(); g.moveTo(X, Y0); g.bezierCurveTo(X - 92, Y0 + 6, X - 92, Y1 - 6, X - 6, Y1); g.stroke(); g.setLineDash([]); if (q > .8) { g.beginPath(); g.moveTo(X - 34, Y1 - 26); g.lineTo(X - 4, Y1); g.lineTo(X - 34, Y1 + 26); g.stroke(); } g.restore();
      const m = (Y0 + Y1) / 2, px = X - 210; at(px, m, pop(seg(t, b + .20, b + .46)), () => { box(px - 104, m - 50, 208, 100, 50, C.navy, 24); txt('−$24', px, m + 22, F.sora(60, 700), '#fff', 'center', -2); }, 0, clamp(q * 3)); }
  },
  end(p, t) {
    const k = n => seg(t, p.at + n * .10, p.at + n * .10 + .24), up = (n, d) => { const q = k(n); g.save(); g.globalAlpha *= clamp(q * 2); g.translate(0, (1 - out3(q)) * 40); d(); g.restore(); };
    up(0, () => logoRow(540, 300, 84)); up(1, () => { txt('Try the MITA plugin', 540, 500, F.sora(74), C.navy, 'center', -2.6); txt('in ChatGPT', 540, 586, F.sora(74), C.navy, 'center', -2.6); });
    at(540, 684, pop(seg(t, p.at + .32, p.at + .60)), () => { box(540 - 158, 634, 316, 100, 50, C.yellow, 26); txt("It's free", 540, 702, F.sora(54), C.navy, 'center', -1.6); }, -.02);
    const o = seg(t, when(p, 'open') - .05, when(p, 'open') + .2), m = seg(t, when(p, 'mita') - .05, when(p, 'mita') + .2), f = F.man(44, 800), a = 'Open Plugins', b = 'find MITA Finance', wa = tw(a, f, -.6), wb = tw(b, f, -.6), full = wa + wb + 90 + 100, x = 540 - full / 2; box(x, 776, full, 104, 52, '#fff', 30);
    txt(a, x + 50, 844, f, C.navy, 'left', -.6, lerp(.35, 1, o)); g.save(); g.globalAlpha *= lerp(.35, 1, m); g.strokeStyle = C.teal; g.lineWidth = 8; g.lineCap = g.lineJoin = 'round'; const ax = x + 50 + wa + 26; g.beginPath(); g.moveTo(ax, 828); g.lineTo(ax + 38, 828); g.moveTo(ax + 24, 814); g.lineTo(ax + 38, 828); g.lineTo(ax + 24, 842); g.stroke(); g.restore(); txt(b, x + 50 + wa + 90, 844, f, C.navy, 'left', -.6, lerp(.35, 1, m));
['ChatGPT account and free MITA account needed. Fictional example.', 'MITA is independent and not affiliated with or endorsed by OpenAI.'].forEach((l, i) => txt(l, 540, 926 + i * 36, F.man(26, 600), C.gray, 'center', -.4));
  }
};
// ---- captions: a few words at a time, the spoken one is yellow
const CAPS = []; for (const p of P) { const w = WD(p); if (!w.length || p.nocap) continue; let parts = p.cap ? p.cap.split('|').map(s => s.trim().split(/\s+/).length) : null; if (!parts) { parts = []; let n = 0, len = 0; w.forEach((x, i) => { n++; len += x.w.length + 1; const nx = w[i + 1]; if (!nx || /[.!?,]”?$/.test(x.w) && len > 6 || len + nx.w.length > 17) { parts.push(n); n = 0; len = 0; } }); } let i = 0; for (const n of parts) { const u = w.slice(i, i + n); if (u.length) CAPS.push({ p, words: u, in: u[0].a - .04, out: u.at(-1).b + .12 }); i += n; } if (i !== w.length) throw Error('caption of piece ' + p.i + ' does not add up'); }
CAPS.forEach((c, i) => { const n = CAPS[i + 1], e = c.p.at + c.p.len; c.out = Math.min(n && n.p === c.p ? n.in : e, n ? n.in : 1e9); if (i && CAPS[i - 1].p !== c.p) c.in = Math.max(c.in, c.p.at); if (n && n.p !== c.p) c.out = e; else if (!n) c.out = c.words.at(-1).b + .3; });
const clean = s => s.replace(/[“”]/g, '').replace(/[.,]$/, '');
function captions(t) {
  for (const c of CAPS) {
    if (t < c.in - .002 || t >= c.out - .002) continue; const green = c.p.mode === 'green', big = c.p.big ? 1 : 0, y = c.p.cy2 ?? (green ? 352 : 1190); let s = c.p.big || (green ? 66 : 78); const f0 = F.man(100), sp = 26, full = c.words.reduce((a, w) => a + tw(clean(w.w), f0, -2), 0) + sp * (c.words.length - 1); s = Math.min(s, 880 / full * 100); const f = F.man(s), k = .86 + .14 * pop(seg(t, c.in, c.in + .12));
    at(540, y - s * .3, k, () => { let x = 540 - full * s / 200; for (const w of c.words) { const v = clean(w.w), on = t >= w.a - .03 && t < w.b + .05, a = tw(v, f, -2 * s / 100); g.save(); g.font = f; g.letterSpacing = -2 * s / 100 + 'px'; g.lineJoin = 'round'; if (!green || c.p.scene === 'end') { } g.shadowColor = 'rgba(8,20,32,.55)'; g.shadowBlur = green ? 0 : 16; g.shadowOffsetY = green ? 0 : 5; g.strokeStyle = C.navy; g.lineWidth = s * .20; g.strokeText(v, x, y); g.shadowColor = 'transparent'; g.fillStyle = on ? C.yellow : '#fff'; g.fillText(v, x, y); g.restore(); x += a + sp * s / 100; } });
  }
}
// ---- the words over the first seconds, in the look of the apps' own text
function tag(s, x, y, size, bg, c, k, rot = 0) { const f = F.man(size), w = tw(s, f, -1.2) + size * .74, h = size * 1.42; at(x, y, k, () => { box(x - w / 2, y - h / 2, w, h, size * .30, bg, 18); txt(s, x, y + size * .345, f, c, 'center', -1.2); }, rot, clamp(k * 2)); return h; }
function hook(t) { const h = D.hook; if (!h || t > h.out) return; const a = 1 - seg(t, h.out - .10, h.out); g.save(); g.globalAlpha = a; h.lines.forEach((l, i) => tag(l.s, 540, h.y + i * 104, 70, l.y ? C.yellow : '#fff', C.navy, 1)); g.restore(); }
function stickers(t) { for (const s of D.stickers || []) { const p = P[s.p], a = s.w ? when(p, s.w) - .06 : p.at + s.dt, e = P[s.to ?? s.p], z = s.until ? e.at + e.len : a + (s.len || 1.2); if (t < a || t > z - .002) continue; const k = pop(seg(t, a, a + .2)); tag(s.s, s.x || 540, s.y || 340, s.size || 120, s.bg || C.yellow, s.c || C.navy, k * (1 + .02 * Math.sin((t - a) * 9)), s.rot || 0); } }
function notes(t) { for (const n of D.notes || []) { const a = P[n.p].at, z = P[n.to ?? n.p], e = z.at + z.len; if (t < a - .002 || t >= e - .002) continue; const f = F.man(29, 700), w = tw(n.s, f); box(540 - w / 2 - 22, n.y - 35, w + 44, 52, 26, 'rgba(10,22,33,.62)'); txt(n.s, 540, n.y, f, '#fff'); } }   // small print beside the claim
function label() { const s = D.label; if (!s) return; const f = F.man(27, 700), w = tw(s, f); box(65, 224, w + 40, 50, 25, 'rgba(10,22,33,.50)'); txt(s, 85, 259, f, '#fff', 'left'); }
function safe() { g.save(); g.fillStyle = 'rgba(255,0,200,.18)'; g.fillRect(0, 0, W, 270); g.fillRect(0, 1248, W, 672); g.fillRect(0, 270, 65, 978); g.fillRect(1015, 270, 65, 978); g.fillStyle = 'rgba(0,90,255,.20)'; g.fillRect(940, 860, 75, 388); g.strokeStyle = '#00f'; g.lineWidth = 4; g.strokeRect(0, 210, W, 1350); g.restore(); }
window.seek = async t => {   // of: a piece that goes on in the scene of an earlier one
  const f = Math.min(D.frames - 1, Math.floor(t * D.fps + 1e-6)), p = P.find(p => f >= p.f0 && f < p.f0 + p.n), n = f - p.f0; t = f / D.fps; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
  if (p.mode === 'green') { backdrop(t); SCENE[p.scene](p.of === undefined ? p : P[p.of], t); } await person(p, n, t); if (!(p.scene === 'end')) captions(t); hook(t); stickers(t); notes(t); label(); if (Q.has('safe')) safe();
};
(async () => { await Promise.all([F.sora(40), F.man(40), F.mono(40), F.ui(40)].map(f => document.fonts.load(f))); for (const n of ['inline', 'cal_feb01', 'cal_before', 'cal_after']) { UI[n] = await load(`ui/${n}.png`); if (!UI[n]) throw Error('picture ' + n); } UI.boxes = { sum: [16, 56, 358, 42.55] }; await seek(0); window.READY = true; })();
