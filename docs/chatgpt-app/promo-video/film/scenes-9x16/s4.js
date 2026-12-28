/* 4 and 5. The real MITA calendar, phone layout: "What can I spend this weekend?", then "Dinner was $84 tonight." (9:16) */
(function () {
  const { b, E, seg, key, el, set, noise, lerp, clamp, wt, money } = F;
  const css = document.createElement('style'); css.textContent = `
  .s4 .persp{position:absolute;inset:0;perspective:1800px;perspective-origin:540px 860px}
  .s4 .w3{position:absolute;left:540px;top:860px;width:0;height:0;transform-style:preserve-3d}
  .s4 .board3{position:absolute;left:0;top:0;width:0;height:0;transform-style:preserve-3d}
  .s4 .slab{position:absolute;left:-549px;top:-686px;width:1098px;height:1190px;border-radius:84px}
  .s4 .fig{position:absolute;white-space:nowrap;color:var(--navy);transform-style:preserve-3d}
  .s4 .big{position:absolute;white-space:nowrap;font:800 226px/1 Manrope;letter-spacing:-.06em;color:var(--navy);font-variant-numeric:tabular-nums}
  .s4 .sub{position:absolute;white-space:nowrap;font:600 51px/1.1 Manrope;letter-spacing:-.025em;color:#3F5F77}
  .s4 .dc{position:absolute;border-radius:46px;background:#fff;box-shadow:0 34px 80px rgba(25,60,87,.20),0 0 0 2px rgba(25,60,87,.05);overflow:hidden;color:var(--navy)}
  .s4 .dc .mini{position:absolute;inset:0;background:#EEF0FF;font-family:Inter}.s4 .dc .full{position:absolute;left:0;top:0;width:816px}
  .s4 .dc .hd2{display:flex;align-items:center;gap:22px;padding:28px 36px 0;font:700 42px/1 Manrope;letter-spacing:-.02em}.s4 .dc .hd2 b{display:block;font:800 46px/70px Manrope;letter-spacing:-.04em;width:84px;height:74px;border-radius:22px;background:#EEF0FF;text-align:center}
  .s4 .row{display:flex;align-items:center;gap:24px;padding:20px 40px 0 36px}.s4 .row .t{width:78px;height:78px;border-radius:24px;padding:17px;flex:none}.s4 .row span{font:700 50px/1 Manrope;letter-spacing:-.03em;flex:1}.s4 .row u{font:800 58px/1 Manrope;letter-spacing:-.045em;text-decoration:none;font-variant-numeric:tabular-nums}
  .s4 .keep{position:absolute;display:flex;align-items:center;gap:17px;border-radius:32px;padding:19px 29px 19px 19px;white-space:nowrap;font:700 39px/1 Manrope;letter-spacing:-.03em}.s4 .keep i{display:block;width:58px;height:58px;border-radius:19px;padding:13px}.s4 .keep b{font-weight:800;margin-left:-3px}
  .s4 .bub{font-size:54px;border-radius:50px;padding:31px 44px;background:#fff;box-shadow:0 26px 70px rgba(25,60,87,.18),0 0 0 2px rgba(25,60,87,.05)}.s4 .bub.two{font-size:65px;padding:33px 52px}
  .s4 .bub em{font-style:normal;position:relative;z-index:0;font-weight:700;margin:0 7px}.s4 .bub em i{position:absolute;left:-9px;right:-9px;top:2px;bottom:0;border-radius:16px;background:var(--yellow);z-index:-1;transform-origin:0 50%}
  .s4 .exp{position:absolute;display:flex;align-items:center;gap:20px;background:var(--navy);color:#fff;border-radius:40px;padding:18px 36px 18px 18px;font:800 54px/1 Manrope;letter-spacing:-.04em;white-space:nowrap;box-shadow:0 30px 70px rgba(25,60,87,.35)}.s4 .exp span{width:78px;height:78px;border-radius:26px;background:var(--yellow);color:var(--navy);padding:17px;display:block}
  .s4 .pill3{position:absolute;white-space:nowrap;border-radius:30px;padding:19px 30px;font:700 40px/1 Manrope;letter-spacing:-.025em;box-shadow:0 20px 44px rgba(25,60,87,.24)}
  .s4 .ring{position:absolute;width:300px;height:300px;border-radius:50%;border:14px solid var(--yellow)}`; document.head.appendChild(css);

  F.scene('s4', b(28) - .16, b(46), root => {
    const mesh = F.mesh(root, [['255,210,95', .40], ['204,251,241', .8], ['107,115,255', .15]]);
    const persp = el('div', 'persp', root), w3 = el('div', 'w3', persp), board = el('div', 'board3', w3);
    const shade = el('div', 'slab', board); shade.style.cssText += 'background:rgba(25,60,87,.16);filter:blur(60px)';
    const slabs = [30, 20, 10, 1].map((d, i) => { const n = el('div', 'slab', board); n.style.background = ['#D9D2C2', '#E4DED0', '#ECE7DB', '#fff'][i]; if (i === 3) n.style.boxShadow = 'inset 0 0 0 3px #E9E6DF'; n.style.transform = `translateZ(${-d}px)`; return n; });
    const make = k => {
      const w = F.cal3d(board, k, 3); w.card.style.setProperty('background', 'none', 'important'); w.card.style.setProperty('border-color', 'transparent', 'important'); const h = w.host.getBoundingClientRect(), c = w.card.getBoundingClientRect();
      w.cells = w.$$('.cell:not(.blank)').map(n => { const r = n.getBoundingClientRect(); return { n, d: +n.id.slice(-2), x: r.x - c.x + r.width / 2 - 549, y: r.y - c.y + r.height / 2 - 686, amt: n.querySelector('.v') }; }); w.at = d => w.cells.find(q => q.d === d); w.week = w.$('.weekdays'); w.host.style.left = '-549px'; w.host.style.top = -686 - (c.y - h.y) + 'px'; return w;
    };
    const fri = make('fri_phone'), sat = make('sat_before_phone');
    /* the same day in MITA's own markup after the dinner is recorded */
    const tpl = document.createElement('template'); tpl.innerHTML = WD.sat_after_phone.body; const after23 = tpl.content.querySelector('#day-2027-01-23'), before23 = { html: sat.at(23).n.innerHTML, cls: sat.at(23).n.className };
    const amt30 = [+sat.at(30).amt.dataset.amount, +tpl.content.querySelector('#day-2027-01-30 .v').dataset.amount];

    /* scene 4: question and answer */
    const q1 = F.soft(w3, 'bub', 'What can I spend this weekend?'), big = el('div', 'big', w3, '$165.00'), sub = el('div', 'sub', w3, 'planned for Saturday and Sunday');
    const T = F.TINT, row = (ic, l, v) => `<div class="row"><div class="t" style="background:${T[ic][0]};color:${T[ic][1]}">${F.icon(ic, 2.1)}</div><span>${l}</span><u>${v}</u></div>`;
    const dc = [[23, 'Saturday', row('fork', 'Dining out', '$60.00') + row('ticket', 'Entertainment', '$25.00'), 816, 330, -32, 21], [24, 'Sunday', row('basket', 'Groceries', '$80.00'), 816, 230, -32, 325]].map(([d, nm, rows, ww, hh, x, y]) => { const n = F.soft(w3, 'dc', `<div class="full"><div class="hd2"><b>${d}</b>${nm}</div>${rows}</div><div class="mini"></div>`); const c = fri.at(d); const box = n.box, mini = box.lastChild; mini.innerHTML = `<div style="position:absolute;left:12px;top:15px;font:700 39px/1 Inter">${d}</div><div style="position:absolute;left:12px;bottom:12px;font:650 39px/43px Inter;letter-spacing:-.01em;color:#44505a">${c.amt.textContent}</div>`; return { n, box, mini, d, ww, hh, x, y, c, rows: [...n.querySelectorAll('.row')] }; });
    const keep = [['Bills', '$285.99', '#193C57', '#fff', 'rgba(255,210,95,1)', '#193C57'], ['Savings', '$500.00', '#CCFBF1', '#0B4F48', '#0FA393', '#fff']].map(([l, v, bg, fg, ib, ifg]) => { const n = el('div', 'keep', w3, `<i style="background:${ib};color:${ifg}">${F.icon('lock', 2.3)}</i>${l}<b>${v}</b>`); n.style.background = bg; n.style.color = fg; return n; });

    /* scene 5: say what happened, the days ahead adjust */
    const q2 = F.soft(w3, 'bub two', 'Dinner was <em><i></i>$84</em> tonight.'), mark = q2.querySelector('em i');
    const exp = F.soft(w3, 'exp', `<span>${F.icon('fork', 2.2)}</span>Dinner&nbsp;$84.00`);
    const fig = el('div', 'fig', board), figN = el('div', 'big', fig), figL = el('div', 'sub', fig, 'left to spend<br>through Jan 31'); figN.style.fontSize = '162px'; figL.style.cssText += 'font-size:46px;line-height:1.16';
    const odo = new F.Odo(figN, '$448.30'), figW = figN.offsetWidth;
    const ring = el('div', 'ring', root); ring.style.cssText += 'left:540px;top:860px;z-index:5'; const p23 = F.soft(board, 'pill3', 'planned $60, spent $84'), p30 = F.soft(board, 'pill3', `Dining out $60 <svg viewBox="0 0 36 24" style="display:inline-block;width:42px;height:28px;vertical-align:-1px;margin:0 3px" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h29M22.5 3.5l9.5 8.5-9.5 8.5"/></svg> $36`); p23.box.style.cssText = 'background:#fff;color:#193C57'; p30.box.style.cssText = 'background:#193C57;color:#FFD25F'; p23.style.transformOrigin = p30.style.transformOrigin = `calc(100% - ${F.PAD}px) 50%`;
    const safe = [['Bills', '$285.99'], ['Savings', '$500.00']].map(([l, v]) => { const n = el('div', 'pill3', board, `<span style="display:inline-block;width:40px;height:40px;vertical-align:-8px;margin-right:12px">${F.icon('check', 3.2)}</span>${l} ${v}`); n.style.cssText += 'background:#CCFBF1;color:#0B4F48;box-shadow:none'; return n; });
    F.note(root);
    const caps = F.caps(root, [['p09', 0, ['Big weekend?'], [1], 14.72, 296], ['p11', 0, ['Dinner', 'cost more?'], [2], 18.62], ['p12', 0, ['Just say so.'], [2], 20.08], ['p13', 0, ['The days ahead', 'adjust.'], [3], 99, 350, -28, .95]]);

    const t0 = b(28), tAsk = wt('p10', 0) - .04, tFly = 14.94, tSum = wt('p10', 4) - .12, dive = 17.30, tQ2 = 17.60, tSay = wt('p12', 0), hit = b(40), tWave = 20.22, tAdj = b(43) - .06, tSafe = 21.52;
    /* the pose of the board through both scenes */
    const POSE = { x: [[t0, -26], [tFly, -30], [15.6, -40, E.ioC], [dive, -70, E.lin], [18.05, -38, E.ioC], [b(46), -48, E.lin]],
      y: [[t0 - .16, 1700], [t0 + .50, 236, E.outQt], [tFly, 214, E.lin], [15.6, 560, E.ioC], [dive, 530, E.lin], [18.05, -112, E.ioC], [b(46), -124, E.lin]],
      z: [[t0, -120], [tFly, -80, E.lin], [15.6, -700, E.ioC], [dive, -660, E.lin], [18.05, 0, E.ioC], [hit, 14, E.lin], [b(46), 46, E.lin]],
      rx: [[t0 - .1, 72], [t0 + .7, 39, E.outQt], [tFly, 37, E.lin], [15.6, 56, E.ioC], [dive, 55, E.lin], [18.05, 14, E.ioC], [b(46), 8, E.lin]],
      ry: [[t0, 0], [dive, 0], [18.05, -7, E.ioC], [b(46), 3, E.lin]],
      rz: [[t0 - .1, -30], [t0 + .7, -8.5, E.outQt], [tFly, -7, E.lin], [15.6, -16, E.ioC], [dive, -13, E.lin], [18.05, 1.4, E.ioC], [b(46), -.4, E.lin]],
      s: [[t0, .89], [tFly, .92, E.lin], [15.6, .80, E.ioC], [dive, .80], [18.05, .862, E.ioC], [b(46), .872, E.lin]] };
    const pose = t => { const o = {}; for (const k in POSE) o[k] = key(t, POSE[k]); o.x += noise(t * .4, 31) * 5; o.y += noise(t * .37, 32) * 5; o.rx += noise(t * .4, 33) * .8; o.ry += noise(t * .35, 34) * 1.2; if (t > hit) { const q = t - hit, e = Math.exp(-q * 5); o.rx += e * Math.sin(q * 17) * 2.6; o.ry += e * Math.sin(q * 15) * -3.2; o.z -= e * Math.sin(q * 14) * 46; } return o; };
    const world = (o, x, y, z = 0) => { const p = F.mat(o).transformPoint(new DOMPoint(x, y, z)); return { x: p.x, y: p.y, z: p.z }; };
    const c23 = sat.at(23), c30 = sat.at(30);

    return t => {
      mesh(t); caps(t); const o = pose(t); board.style.transform = `translate3d(${o.x.toFixed(2)}px,${o.y.toFixed(2)}px,${o.z.toFixed(2)}px) rotateX(${o.rx.toFixed(3)}deg) rotateY(${o.ry.toFixed(3)}deg) rotateZ(${o.rz.toFixed(3)}deg) scale3d(${o.s.toFixed(4)},${o.s.toFixed(4)},${o.s.toFixed(4)})`;
      const isSat = t > dive + .34, cal = isSat ? sat : fri, near = seg(t, dive, dive + .75, E.ioC); fri.host.style.display = isSat ? 'none' : ''; sat.host.style.display = isSat ? '' : 'none';
      const H = lerp(1190, 1490, near).toFixed(1) + 'px'; [shade, ...slabs].forEach(n => { n.style.height = H; }); shade.style.transform = 'translate3d(0,70px,-60px)';
      /* close up, only the last three weeks are shown, so the names of the days move down to them */
      cal.week.style.transform = `translate3d(0,${isSat ? 168 : 0}px,2px)`; cal.week.style.opacity = (isSat ? seg(t, dive + .4, dive + .7, E.lin) : 1 - seg(t, dive, dive + .3, E.lin)).toFixed(3);
      const away = key(t, [[tFly, 0], [15.5, 1, E.ioC], [dive, 1], [dive + .5, 0, E.ioC]]);
      /* every day of the month */
      for (const c of cal.cells) {
        let z = 7, op = 1, s = 1, rx = 0, tx = 0, ty = 0; const row = Math.floor((c.d + 4) / 7), col = (c.d + 4) % 7;
        if (!isSat) {
          const a = t0 - .02 + (row + col) * .034, e = key(t, [[a, 0], [a + .42, 1, E.spring(.62, 10)]]); z += (1 - e) * 420; op *= clamp(e * 2.5);
          const wk = c.d === 23 || c.d === 24, l = key(t, [[tAsk, 0], [tAsk + .3, 1, E.spring(.5, 11)]]); if (wk) { z += l * 190; s += l * .14; if (t > tFly) op = 0; } else op *= 1 - .62 * seg(t, tAsk, tAsk + .25, E.lin); if (row < 3) op *= 1 - seg(t, dive, dive + .3, E.lin);
        } else {
          op *= row < 3 ? 0 : c.d < 23 ? .62 : 1;
          if (t > hit) { const q = t - hit, r = Math.hypot(c.x - c23.x, c.y - c23.y), ph = q * 1500 - r; if (ph > 0) z += (1 - Math.cos(ph / 92)) * 42 * Math.exp(-ph / 420) * Math.exp(-r / 900); }
          if (c.d >= 24) { const q = t - tWave - (c.d - 24) * .066; if (q > 0) z += Math.sin(Math.min(q * 9, Math.PI)) * 104; }
          if (c.d === 23) { const l = key(t, [[18.02, 0], [18.4, 1, E.spring(.5, 11)], [20.1, 1], [20.5, .35, E.ioC]]); z += l * 90; s += l * .16; const fl = seg(t, hit - .01, hit + .30, E.outQ); rx = fl < .5 ? fl * 178 : (fl - 1) * 178; const done = fl >= .5; const want = done ? after23.innerHTML : before23.html; if (c.now !== done) { c.n.innerHTML = want; c.n.className = done ? after23.className : before23.cls; c.now = done; } }
          if (c.d === 30) { const l = key(t, [[tAdj, 0], [tAdj + .42, 1, E.spring(.45, 12)], [22.0, 1], [22.3, .9, E.lin]]); z += l * 130; s += l * .40; tx = -20 * l; ty = 44 * l; const v = lerp(amt30[0], amt30[1], seg(t, tAdj + .06, tAdj + .44, E.ioQ)); c.amt.textContent = v.toFixed(0); c.n.style.setProperty('border-color', l > .02 ? '#193C57' : 'transparent'); c.n.style.boxShadow = l > .02 ? `0 0 0 1px #193C57` : ''; }
        }
        c.n.style.opacity = op.toFixed(3); c.n.style.visibility = op < .001 ? 'hidden' : ''; c.n.style.transform = `translate3d(${(tx / 3).toFixed(2)}px,${(ty / 3).toFixed(2)}px,${(z / 3).toFixed(2)}px) rotateX(${rx.toFixed(2)}deg) scale(${s.toFixed(4)})`; c.n.style.zIndex = z > 2 ? 3 : '';
        if (c.d !== 30 || !isSat) c.n.style.boxShadow = z > 16 && c.d !== 23 ? `0 ${(z / 12).toFixed(1)}px ${(z / 7).toFixed(1)}px rgba(25,60,87,.22)` : '';
      }
      board.style.opacity = (1 - .58 * away).toFixed(3);

      /* scene 4 */
      const four = t < dive + .5; [q1, big, sub, dc[0].n, dc[1].n, ...keep].forEach(n => { n.style.display = four ? '' : 'none'; });
      if (four) {
        const mv = seg(t, tFly - .16, tFly + .24, E.ioC), ex = seg(t, dive - .06, dive + .36, E.inC), nk = (1800 - 120) / 1800;
        set(q1, { cx: -50, cy: -50, y: (lerp(-410, -570, mv) - ex * 700) * nk, z: 120, s: nk * key(t, [[t0 + .06, .3], [t0 + .5, 1, E.spring(.5, 12)]]) * lerp(1, .93, mv), o: seg(t, t0 + .06, t0 + .12, E.lin), rz: noise(t * .5, 40) * .6 });
        const e = seg(t, tSum - .08, tSum + .36, E.outC); big.textContent = money(165 * e); set(big, { cx: 0, cy: -50, x: -436 - ex * 1300, y: -362, z: 20, s: key(t, [[tSum - .1, .7], [tSum + .42, 1, E.spring(.45, 13)]]), o: seg(t, tSum - .1, tSum, E.lin) }); big.style.transformOrigin = '0 50%';
        const sb = seg(t, tSum + .26, tSum + .6, E.outC); set(sub, { cx: 0, cy: -50, x: -428 - ex * 1450, y: -210 + (1 - sb) * 40, z: 20, o: sb });
        dc.forEach((q, i) => {
          const a = tFly + i * .07, k = key(t, [[a, 0], [a + .56, 1, E.spring(.72, 9)]]), kk = clamp(k), p = world(o, q.c.x, q.c.y, 190 / 1);
          const f = Math.min(1, k), W = lerp(134 * o.s * 1.14, q.ww, k), Hh = lerp(156 * o.s * 1.14, q.hh, k); q.box.style.width = W.toFixed(1) + 'px'; q.box.style.height = Hh.toFixed(1) + 'px'; q.box.style.borderRadius = lerp(30, 46, kk) + 'px';
          set(q.n, { cx: -50, cy: -50, x: lerp(p.x, q.x, k) + ex * 1300 + noise(t * .5, 50 + i) * 5, y: lerp(p.y, q.y, k) - Math.sin(f * Math.PI) * 60 + noise(t * .5, 53 + i) * 5, z: lerp(p.z, 20 + i * 16, k), rx: lerp(o.rx, 0, k), ry: lerp(0, -4, k) + noise(t * .4, 56) * 1.5, rz: lerp(o.rz, 0, k), o: t > tFly ? 1 : 0 });
          q.mini.style.opacity = (1 - seg(t, a + .12, a + .3, E.lin)).toFixed(3); q.rows.forEach((r, j) => { const s0 = a + .30 + j * .1, x = key(t, [[s0, 90], [s0 + .4, 0, E.outQt]]); r.style.transform = `translate3d(${x.toFixed(2)}px,0,0)`; r.style.opacity = seg(t, s0, s0 + .16, E.lin); });
        });
        keep.forEach((n, i) => { const a = 15.98 + i * .18, k = key(t, [[a, 0], [a + .42, 1, E.spring(.5, 12)]]); set(n, { cx: 0, cy: -50, x: (i ? -436 + keep[0].offsetWidth + 16 : -436) - ex * (1300 + i * 200), y: 508 + (1 - clamp(k)) * 60, z: 20, s: lerp(.7, 1, k), o: seg(t, a, a + .1, E.lin) }); });
      }

      /* scene 5 */
      const five = t > dive; [q2, exp, fig, ring, p23, p30, ...safe].forEach(n => { n.style.display = five ? '' : 'none'; });
      if (five) {
        const go = seg(t, tSay + .02, tSay + .26, E.inC), y = -305;
        const nz = 260, nk = (1800 - nz) / 1800; set(q2, { cx: -50, cy: -50, x: 0, y: y * nk, z: nz, s: nk * key(t, [[tQ2, .3], [tQ2 + .44, 1, E.spring(.5, 12)]]) * (1 - go * .72), o: seg(t, tQ2, tQ2 + .06, E.lin) * (1 - seg(t, tSay + .16, tSay + .26, E.lin)), rz: noise(t * .5, 41) * .6 });
        set(mark, { sx: seg(t, 18.10, 18.36, E.outC) });
        /* the message turns into an expense and drops into the day */
        const tgt = world(o, c23.x, c23.y, 260), k = seg(t, hit - .40, hit, E.inQ), born = seg(t, tSay + .14, tSay + .30, E.outC);
        set(exp, { cx: -50, cy: -50, x: lerp(0, tgt.x, k), y: lerp(y, tgt.y, k) - Math.sin(k * Math.PI) * 60, z: lerp(150, tgt.z, k), s: lerp(.5, 1, born) * lerp(1.08, .30, E.inC(k)), rz: Math.sin(k * Math.PI) * 9, o: born * (t < hit + .015 ? 1 : 0) });
        /* the wave from the point of impact */
        const q = t - hit, w0 = world(o, c23.x, c23.y, 30), pk = 1800 / (1800 - w0.z); set(ring, { cx: -50, cy: -50, x: w0.x * pk, y: w0.y * pk, rz: 3, sx: 1, sy: .96, s: (.5 + 6.4 * E.outC(clamp(q / .8))) * pk, o: q > 0 ? (1 - clamp(q / .7)) * .95 : 0 });
        const f0 = seg(t, dive + .5, dive + .85, E.outC), v = lerp(448.30, 364.30, seg(t, hit + .10, hit + .78, E.ioC)); set(fig, { x: -470, y: 566, z: 12, o: f0 }); odo.show(F.digitsOf(v, 3, 2)); const bump = t > hit + .74 ? Math.exp(-(t - hit - .74) * 7) * Math.sin((t - hit - .74) * 19) : 0; set(figN, { cx: 0, cy: -50, s: 1 + bump * .06 }); figN.style.transformOrigin = '0 50%'; set(figL, { cx: 0, cy: -50, x: figW + 26, y: 10 });
        set(p23, { cx: -100, cy: -50, x: c23.x - 100 + F.PAD, y: c23.y - 6, z: 150, s: key(t, [[hit + .16, .3], [hit + .56, 1, E.spring(.5, 12)]]), o: seg(t, hit + .16, hit + .24, E.lin) * (1 - seg(t, 20.36, 20.56, E.lin)) });
        set(p30, { cx: -100, cy: -50, x: c30.x - 138 + F.PAD, y: c30.y + 44, z: 210, s: key(t, [[tAdj + .22, .3], [tAdj + .62, 1, E.spring(.48, 12)]]), o: seg(t, tAdj + .22, tAdj + .3, E.lin) });
        safe.forEach((n, i) => { const a = tSafe + i * .14; set(n, { cx: 0, cy: -50, x: i ? -464 + safe[0].offsetWidth + 18 : -464, y: 726, z: 14, s: key(t, [[a, .3], [a + .4, 1, E.spring(.48, 12)]]), o: seg(t, a, a + .08, E.lin) }); n.style.transformOrigin = '0 50%'; });
      }
    };
  });
})();
