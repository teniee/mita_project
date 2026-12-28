/* 2. Budgets look back. MITA looks ahead. (9:16) One camera turns through 180 degrees, then the whole world becomes a card inside the chat. */
(function () {
  const { b, E, seg, key, el, set, noise, lerp, clamp, words, wt, W, H, CX, CY } = F;
  const css = document.createElement('style'); css.textContent = `
  .s2{background:#10293C;z-index:4;transform-origin:540px 770px}
  .s2 .pano{position:absolute;left:0;top:0;height:1920px;width:5760px;background:linear-gradient(90deg,#0F2536 0,#1B3F5B 540px,#122B3F 1500px,#5d7280 2300px,#FFE9B0 2750px,#FFF3D8 3200px,#FFF9F0 3840px,#FFF9F0 5760px)}
  .s2 .sky{position:absolute;inset:0;background:linear-gradient(180deg,#FFF9F0 0%,#FFF7E8 28%,#FFEBBB 44.8%,#FFF5E2 45.8%,#FFF9F0 100%)}
  .s2 .sun{position:absolute;left:540px;top:872px;width:1500px;height:1250px;border-radius:50%;background:radial-gradient(closest-side,rgba(255,210,95,.92) 0,rgba(255,210,95,.5) 28%,rgba(255,210,95,0) 100%)}
  .s2 canvas{position:absolute;inset:0;width:1080px;height:1920px}
  .s2 .persp{position:absolute;inset:0;perspective:1400px;perspective-origin:540px 860px}
  .s2 .rig,.s2 .world{position:absolute;left:540px;top:860px;width:0;height:0;transform-style:preserve-3d}.s2 .world{left:0;top:0}
  .s2 .hd{position:absolute;text-align:center;white-space:nowrap;font-size:170px;line-height:1.02}
  .s2 .card{position:absolute;border-radius:34px;background:#2A5371;border:2px solid rgba(210,228,240,.2);padding:34px 38px;color:#C6D7E2;box-shadow:0 40px 90px rgba(4,14,22,.45)}
  .s2 .card h4{margin:0;font:700 36px/1.1 Manrope;color:#EAF2F7}.s2 .card small{font:400 23px/1 "Space Mono";color:#A3BCCC;letter-spacing:.06em;display:block;margin-top:10px}
  .s2 .card .cell{height:46px;border-right:2px solid rgba(210,228,240,.18);border-bottom:2px solid rgba(210,228,240,.18);font:400 22px/46px "Space Mono";padding:0 12px;color:#C0D2DE;overflow:hidden}
  .s2 .day{position:absolute;width:420px;height:420px;border-radius:66px;background:#fff;border:3px solid #ECE7DB;text-align:center;color:var(--navy);box-shadow:0 30px 60px rgba(120,84,0,.10)}
  .s2 .day.plan{background:#EFF0FF;border-color:#D9DCFF}.s2 .day.now{border:10px solid var(--navy)}
  .s2 .day small{display:block;margin-top:42px;font:700 42px/1 "Space Mono";letter-spacing:.1em;color:#6b7f8e}.s2 .day b{display:block;font:800 166px/1 Manrope;letter-spacing:-.05em;margin-top:8px}
  .s2 .day.now small{margin-top:50px}.s2 .day.now b{background:var(--yellow);display:inline-block;border-radius:40px;padding:0 30px 10px;margin-top:18px}
  .s2 .day u{display:inline-flex;align-items:center;gap:14px;text-decoration:none;font:700 52px/1 "Space Mono";letter-spacing:-.05em;margin-top:22px}.s2 .day u span{width:62px;height:62px;border-radius:19px;padding:12px;display:block}
  .s2 .logo{position:absolute;width:210px;height:204px}.s2 .logo svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}`; document.head.appendChild(css);

  F.scene('s2', b(8) - .02, 11.0, root => {
    const T = F.TINT, P = 1400;
    el('div', 'pano', root); const pano = root.firstChild, sky = el('div', 'sky', root), sun = el('div', 'sun', root), cv = el('canvas', '', root); cv.width = W; cv.height = H; const g = cv.getContext('2d');
    const persp = el('div', 'persp', root), rig = el('div', 'rig', persp), past = el('div', 'world', rig), ahead = el('div', 'world', rig);

    /* what a report shows you: money that is already gone */
    const bars = (hs, B, last) => hs.map((h, i) => `<rect x="${i * 62}" y="${B - h}" width="42" height="${h}" rx="10" fill="${i === last ? '#B9CDDA' : '#557A94'}"/>`).join('');
    const donut = (() => { let a = -90; return [[34, '#B9CDDA'], [24, '#8DA9BB'], [18, '#6F90A6'], [14, '#557A94'], [10, '#446A85']].map(([v, c]) => { const r = 104, cc = 2 * Math.PI * r, L = v / 100 * cc - 7; const s = `<circle r="${r}" cx="140" cy="140" fill="none" stroke="${c}" stroke-width="48" stroke-dasharray="${L} ${cc - L}" transform="rotate(${a} 140 140)"/>`; a += v * 3.6; return s; }).join(''); })();
    const cells = ['Date', 'Item', 'Amount', '12/03', 'dinner', '61.20', '12/09', 'gas', '38.75', '12/14', 'gifts', '142.00', '12/27', 'total', '#REF!'];
    const cards = [
      ['<h4>Where it went</h4><small>LAST MONTH</small><svg width="280" height="280" style="margin:22px auto 0;display:block">' + donut + '</svg>', 430, 450, -256, -520, 0, 17, -5],
      ['<h4>Spending report</h4><small>JUL – DEC</small><svg width="364" height="214" style="margin-top:30px;display:block">' + bars([96, 142, 118, 176, 150, 208], 214, 5) + '</svg>', 450, 400, 262, -492, 20, -17, 4],
      ['<h4>budget_FINAL_v3</h4><small>SPREADSHEET</small><div style="display:grid;grid-template-columns:1fr 1.2fr 1.2fr;margin-top:24px;border-left:2px solid rgba(210,228,240,.18);border-top:2px solid rgba(210,228,240,.18)">' + cells.map(c => `<div class="cell">${c}</div>`).join('') + '</div>', 500, 408, 236, 478, -20, -15, -4],
      ['<h4>Last 90 days</h4><small>TREND</small><svg width="424" height="180" style="margin-top:26px;display:block"><path d="M6 150L64 118 122 132 180 84 238 104 296 52 354 74 412 18" fill="none" stroke="#B9CDDA" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/></svg>', 500, 340, -236, 800, -30, 15, 4],
      ['<h4>You went over</h4><small>DEC 31, 11:58 PM</small><div style="font:800 112px/1 Manrope;letter-spacing:-.05em;color:#B9CDDA;margin-top:26px">Oops.</div>', 430, 292, -278, 432, 40, 14, 4],
      ['<h4>Monthly summary</h4><small>NOVEMBER</small><svg width="302" height="140" style="margin-top:26px;display:block">' + bars([70, 110, 88, 130, 96], 140, -1) + '</svg>', 390, 300, 292, 880, -60, -12, 5],
    ].map(([h, w, hh, x, y, z, ry, rz]) => { const n = F.soft(past, 'card', h); n.box.style.width = w + 'px'; n.box.style.height = hh + 'px'; return { n, x, y, z, ry, rz }; });
    const hb = el('div', 'hd h', past, '<div></div><div></div>'); hb.style.cssText += 'color:#fff;text-shadow:0 8px 50px rgba(8,22,34,.75)'; const bw = [...words(hb.children[0], 'Budgets'), ...words(hb.children[1], 'look back.')]; bw.forEach(w => { w.style.padding = '70px'; w.style.margin = '-70px'; }); bw[2].style.color = '#A9C6D8';

    /* what MITA shows you: the days that are still yours, with the figures of its own calendar */
    const DAYS = [['FRI', 22, 'now'], ['SAT', 23, 'plan', 'fork', '85.00'], ['SUN', 24, 'plan', 'basket', '80.00'], ['MON', 25], ['TUE', 26, 'plan', 'car', '270.00'], ['WED', 27], ['THU', 28, 'plan', 'play', '15.99'], ['FRI', 29], ['SAT', 30, 'plan', 'fork', '85.00'], ['SUN', 31, 'plan', 'basket', '80.00']];
    /* where the road runs, day by day: the days ahead stand clear of the ones in front of them */
    const RX = [-900, -640, -330, 95, 650, 366, -57, -592, -1204, -1790, -1580, -1077, -600], X = u => { const f = Math.floor(u), q = u - f, at = i => RX[clamp(i + 2, 0, RX.length - 1)], [p0, p1, p2, p3] = [at(f - 1), at(f), at(f + 1), at(f + 2)]; return p1 + .5 * q * (p2 - p0 + q * (2 * p0 - 5 * p1 + 4 * p2 - p3 + q * (3 * (p1 - p2) + p3 - p0))); };
    const STEP = 600, GY = 930;
    const days = DAYS.map(([w, d, c, ic, amt], i) => ({ i, n: el('div', 'day ' + (c || ''), ahead, `<small>${w}</small><b>${d}</b>${ic ? `<br><u><span style="background:${ic === 'basket' ? '#D9F8F1' : '#fff'};color:${T[ic][1]}">${F.icon(ic, 2.1)}</span>$${amt}</u>` : ''}`) }));
    const logo = el('div', 'logo', ahead), parts = Object.entries(F.MARK).map(([k, [c, d]]) => { const s = el('div', 'abs', logo, `<svg viewBox="0 0 73 71" fill="none"><path fill="${c}" d="${d}"/></svg>`); s.style.width = '100%'; s.style.height = '100%'; return { k, s }; });
    const ha = el('div', 'hd h', ahead, '<div></div><div></div>'), aw = [...words(ha.children[0], 'MITA looks'), ...words(ha.children[1], 'ahead.')]; ha.style.fontSize = '170px'; aw[2].style.color = '#0FA393'; ha.children[1].style.fontSize = '196px';

    const flat = F.flat(persp, P, [...cards.map(c => c.n), ...bw, ...days.map(o => o.n), ...parts.map(q => q.s), ...aw]);
    const t0 = b(8), turn0 = b(12) - .30, turn1 = b(12) + .26, drop = b(12), into = b(16) - .10;
    const from = { M: [-900, -1500], I: [900, -1500], T: [-900, 1600], A: [900, 1600] };
    return t => {
      const p = key(t, [[turn0, 0], [turn1, 1, E.ioQt]]);
      pano.style.transform = `translate3d(${(-p * 3840).toFixed(2)}px,0,0)`;
      const bright = seg(t, drop - .02, drop + .3, E.ioQ); sky.style.opacity = bright; set(sun, { cx: -50, cy: -50, o: bright, s: key(t, [[drop, .3], [drop + 1.1, 1, E.outQt], [b(16), 1.08, E.lin]]) });
      rig.style.transform = `translateZ(${P}px) rotateY(${(p * 180).toFixed(3)}deg) translateZ(-${P}px)`;
      past.style.display = p < .8 ? '' : 'none'; ahead.style.display = p > .2 ? '' : 'none'; g.clearRect(0, 0, W, H);
      if (p < .8) {
        const inn = seg(t, t0 - .10, t0 + .46, E.outQt), back = t - t0;
        set(past, { y: (1 - inn) * 3000, z: 60 - back * 90, rz: noise(t * .5, 7) * 1.1 });
        cards.forEach((c, i) => set(c.n, { cx: -50, cy: -50, x: c.x + noise(t * .5, i) * 12, y: c.y + noise(t * .45, i + 9) * 16, z: c.z - back * (30 + i * 16), ry: c.ry + noise(t * .4, i + 3) * 6, rz: c.rz + noise(t * .4, i + 5) * 2 }));
        set(hb, { cx: -50, cy: -50, x: -28, y: -14, z: 60 + back * 20 });
        bw.forEach((w, i) => { const a = wt('p04', i) - .06; set(w, { y: key(t, [[a, 110], [a + .4, 0, E.spring(.55, 12)]]), x: i === 2 ? key(t, [[a, 260], [a + .55, 0, E.spring(.6, 10)]]) : 0, o: seg(t, a, a + .12, E.lin), rx: key(t, [[a, -60], [a + .4, 0, E.outQt]]) }); });
      }
      if (p > .2) {
        ahead.style.transform = `translateZ(${P}px) rotateY(-180deg) translateZ(-${P}px)`;
        const glide = key(t, [[turn0, -2300], [drop + 1.15, -470, E.outC], [b(16) + .6, 20, E.lin], [11, 700, E.lin]]);
        /* the road, projected by hand with the same camera */
        const pr = (x, y, z) => { const k = P / (P - z); return [CX + x * k, CY + y * k, k]; };
        const grow = seg(t, drop - .05, drop + .9, E.outC) * 11.5, L = [], Rr = [];
        for (let u = -1.6; u <= grow; u += .1) { const z = -u * STEP + glide; if (z > 1150) continue; const x = X(u), a = pr(x - 270, GY, z), c = pr(x + 270, GY, z); L.push(a); Rr.push(c); }
        if (L.length > 2 && p > .98) { const gr = g.createLinearGradient(0, H, 0, CY + 5); gr.addColorStop(0, 'rgba(255,210,95,.95)'); gr.addColorStop(.62, 'rgba(255,214,110,.8)'); gr.addColorStop(1, 'rgba(255,226,150,0)'); g.fillStyle = gr; g.beginPath(); L.forEach((q, i) => i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1])); Rr.reverse().forEach(q => g.lineTo(q[0], q[1])); g.closePath(); g.fill(); }
        days.forEach(o => { const u = o.i, z = -u * STEP + glide, a = drop + .02 + u * .075, up = key(t, [[a, 0], [a + .6, 1, E.spring(.5, 12)]]), far = clamp((z + 5600) / 1500), near = clamp((900 - z) / 260); const x = X(u); if (up > .01 && z < 1150 && p > .98) { const [sx, sy, k] = pr(x, GY, z); g.save(); g.translate(sx, sy); g.scale(1, .16); const rr = 270 * k * up; const sg = g.createRadialGradient(0, 0, 0, 0, 0, rr); sg.addColorStop(0, `rgba(110,74,0,${.34 * far * near})`); sg.addColorStop(1, 'rgba(110,74,0,0)'); g.fillStyle = sg; g.beginPath(); g.arc(0, 0, rr, 0, 7); g.fill(); g.restore(); } set(o.n, { cx: -50, cy: -100, x, y: GY - 18 + (1 - up) * 420 - Math.max(0, Math.sin(t * 2.2 - u)) * 8, z, ry: clamp(-x / 900, -1, 1) * 15, rx: (1 - up) * -70, o: clamp(up * 3) * far * near, blur: z > 480 ? (z - 480) / 40 : 0 }); });
        set(logo, { cx: -50, cy: -50, y: -516, s: key(t, [[drop, 1.0], [b(16), 1.04, E.lin]]) });
        parts.forEach((q, i) => { const a = drop - .12 + i * .045, e = key(t, [[a, 0], [a + .46, 1, E.spring(.72, 9)]]); set(q.s, { x: from[q.k][0] * (1 - e), y: from[q.k][1] * (1 - e), o: seg(t, a, a + .06, E.lin) }); });
        set(ha, { cx: -50, cy: -50, y: -196, s: key(t, [[drop, .96], [b(16) + .6, 1.02, E.lin]]) });
        aw.forEach((w, i) => { const a = wt('p05', i) - .07; set(w, { y: key(t, [[a, 130], [a + .5, 0, E.spring(.5, 12)]]), z: i === 2 ? key(t, [[a, -900], [a + .5, 0, E.outQt]]) : 0, o: seg(t, a, a + .1, E.lin) }); });
      }
      flat();
      /* the whole world becomes a square card in the conversation; when the chat scrolls, it leaves under the header, not over it */
      if (t > into) {
        const k = seg(t, into, into + .62, E.ioC), crop = seg(t, into, into + .36, E.ioC), s = lerp(1, .5926, k), c = F.chatCam(t), dy = -28 - 66 * F.grow(t) - F.chatScroll(t) * 900, r = k * 34 / s;
        const yc = lerp(770, F.WY + c.y + c.s * dy, k), top = Math.max(230 * crop, k < 1 ? 0 : 770 + (-370 - dy) / s), hid = Math.max(0, top - 230 * crop);
        root.style.clipPath = `inset(${top.toFixed(2)}px 0 ${(610 * crop).toFixed(2)}px 0 round ${Math.max(0, r - hid).toFixed(2)}px ${Math.max(0, r - hid).toFixed(2)}px ${r.toFixed(2)}px ${r.toFixed(2)}px)`;
        root.style.transform = `translate3d(${(c.x * k).toFixed(3)}px,${(yc - 770).toFixed(3)}px,0) scale(${(lerp(1, c.s, k) * s).toFixed(5)})`;
      } else { root.style.clipPath = ''; root.style.transform = ''; }
    };
  });
})();
