/* 4 and 5. The real MITA calendar: "What can I spend this weekend?", then "Dinner was $84 tonight." */
(function () {
  const { b, E, seg, key, el, set, noise, lerp, clamp, vo, wt, money } = F;
  const css = document.createElement('style'); css.textContent = `
  .s4 .persp{position:absolute;inset:0;perspective:1800px;perspective-origin:50% 50%}
  .s4 .w3{position:absolute;left:960px;top:540px;width:0;height:0;transform-style:preserve-3d}
  .s4 .board3{position:absolute;left:0;top:0;width:0;height:0;transform-style:preserve-3d}
  .s4 .slab{position:absolute;left:-786px;top:-843px;width:1572px;height:1686px;border-radius:78px}
  .s4 .fig{position:absolute;white-space:nowrap;color:var(--navy);transform-style:preserve-3d}
  .s4 .big{position:absolute;white-space:nowrap;font:800 236px/1 Manrope;letter-spacing:-.06em;color:var(--navy);font-variant-numeric:tabular-nums}
  .s4 .sub{position:absolute;white-space:nowrap;font:600 50px/1.1 Manrope;letter-spacing:-.025em;color:#3F5F77}
  .s4 .dc{position:absolute;border-radius:46px;background:#fff;box-shadow:0 34px 80px rgba(25,60,87,.20),0 0 0 2px rgba(25,60,87,.05);overflow:hidden;color:var(--navy)}
  .s4 .dc .mini{position:absolute;inset:0;background:#EEF0FF;font-family:Inter}.s4 .dc .full{position:absolute;left:0;top:0;width:690px}
  .s4 .dc .hd2{display:flex;align-items:center;gap:22px;padding:30px 36px 0;font:700 40px/1 Manrope;letter-spacing:-.02em}.s4 .dc .hd2 b{display:block;font:800 46px/70px Manrope;letter-spacing:-.04em;width:84px;height:74px;border-radius:22px;background:#EEF0FF;text-align:center}
  .s4 .row{display:flex;align-items:center;gap:24px;padding:22px 36px 0}.s4 .row .t{width:76px;height:76px;border-radius:24px;padding:17px;flex:none}.s4 .row span{font:700 46px/1 Manrope;letter-spacing:-.03em;flex:1}.s4 .row u{font:800 52px/1 Manrope;letter-spacing:-.045em;text-decoration:none;font-variant-numeric:tabular-nums}
  .s4 .keep{position:absolute;display:flex;align-items:center;gap:20px;border-radius:34px;padding:22px 34px 22px 22px;white-space:nowrap;font:700 40px/1 Manrope;letter-spacing:-.025em}.s4 .keep i{display:block;width:62px;height:62px;border-radius:20px;padding:14px}.s4 .keep b{font-weight:800;margin-left:8px}
  .s4 .bub{font-size:66px;border-radius:54px;padding:36px 56px;background:#fff;box-shadow:0 26px 70px rgba(25,60,87,.18),0 0 0 2px rgba(25,60,87,.05)}
  .s4 .bub em{font-style:normal;position:relative;z-index:0;font-weight:700;margin:0 7px}.s4 .bub em i{position:absolute;left:-9px;right:-9px;top:2px;bottom:0;border-radius:16px;background:var(--yellow);z-index:-1;transform-origin:0 50%}
  .s4 .exp{position:absolute;display:flex;align-items:center;gap:20px;background:var(--navy);color:#fff;border-radius:40px;padding:18px 36px 18px 18px;font:800 54px/1 Manrope;letter-spacing:-.04em;white-space:nowrap;box-shadow:0 30px 70px rgba(25,60,87,.35)}.s4 .exp span{width:78px;height:78px;border-radius:26px;background:var(--yellow);color:var(--navy);padding:17px;display:block}
  .s4 .pill3{position:absolute;white-space:nowrap;border-radius:30px;padding:18px 30px;font:700 38px/1 Manrope;letter-spacing:-.02em;box-shadow:0 20px 44px rgba(25,60,87,.24)}
  .s4 .ring{position:absolute;width:300px;height:300px;border-radius:50%;border:14px solid var(--yellow)}`; document.head.appendChild(css);

  F.scene('s4', b(28) - .16, b(46), root => {
    const mesh = F.mesh(root, [['255,210,95', .40], ['204,251,241', .8], ['107,115,255', .15]]);
    const persp = el('div', 'persp', root), w3 = el('div', 'w3', persp), board = el('div', 'board3', w3);
    const shade = el('div', 'slab', board); shade.style.cssText += 'background:rgba(25,60,87,.16);filter:blur(60px)';
    const edge = [30, 20, 10].map((d, i) => { const n = el('div', 'slab', board); n.style.background = ['#D9D2C2', '#E4DED0', '#ECE7DB'][i]; n.style.transform = `translateZ(${-d}px)`; return n; });
    const make = k => {
      const w = F.cal3d(board, k, 3), h = w.host.getBoundingClientRect(), c = w.card.getBoundingClientRect();
      w.cells = w.$$('.cell:not(.blank)').map(n => { const r = n.getBoundingClientRect(); return { n, d: +n.id.slice(-2), x: r.x - c.x + r.width / 2 - 786, y: r.y - c.y + r.height / 2 - 843, amt: n.querySelector('.v') }; }); w.at = d => w.cells.find(q => q.d === d); w.host.style.left = '-786px'; w.host.style.top = -843 - (c.y - h.y) + 'px'; return w;
    };
    const fri = make('fri_full'), sat = make('sat_before_full');
    /* the same day in MITA's own markup after the dinner is recorded */
    const tpl = document.createElement('template'); tpl.innerHTML = WD.sat_after_full.body; const after23 = tpl.content.querySelector('#day-2027-01-23'), before23 = { html: sat.at(23).n.innerHTML, cls: sat.at(23).n.className };
    const amt30 = [+sat.at(30).amt.dataset.amount, +tpl.content.querySelector('#day-2027-01-30 .v').dataset.amount];

    /* scene 4: question and answer */
    const q1 = F.soft(w3, 'bub', 'What can I spend this weekend?'), big = el('div', 'big', w3, '$165.00'), sub = el('div', 'sub', w3, 'planned for Saturday and Sunday');
    const T = F.TINT, row = (ic, l, v) => `<div class="row"><div class="t" style="background:${T[ic][0]};color:${T[ic][1]}">${F.icon(ic, 2.1)}</div><span>${l}</span><u>${v}</u></div>`;
    const dc = [[23, 'Saturday', row('fork', 'Dining out', '$60.00') + row('ticket', 'Entertainment', '$25.00'), 690, 340, 500, -112], [24, 'Sunday', row('basket', 'Groceries', '$80.00'), 690, 238, 500, 206]].map(([d, nm, rows, ww, hh, x, y]) => { const n = F.soft(w3, 'dc', `<div class="full"><div class="hd2"><b>${d}</b>${nm}</div>${rows}</div><div class="mini"></div>`); const c = fri.at(d); const box = n.box, mini = box.lastChild; mini.innerHTML = `<div style="position:absolute;left:24px;top:24px;font:700 40px/1 Inter">${d}</div><div style="position:absolute;left:24px;top:92px;font:700 38px/1 Inter;color:#44505a">${c.amt.dataset.amount}</div>`; return { n, box, mini, d, ww, hh, x, y, c, rows: [...n.querySelectorAll('.row')] }; });
    const keep = [['bill', 'Bills', '$285.99', '#193C57', '#fff', 'rgba(255,210,95,1)', '#193C57'], ['shield', 'Savings', '$500.00', '#CCFBF1', '#0B4F48', '#0FA393', '#fff']].map(([ic, l, v, bg, fg, ib, ifg]) => { const n = el('div', 'keep', w3, `<i style="background:${ib};color:${ifg}">${F.icon('lock', 2.3)}</i>${l}<b>${v}</b>`); n.style.background = bg; n.style.color = fg; return n; });

    /* scene 5: say what happened, the days ahead adjust */
    const q2 = F.soft(w3, 'bub', 'Dinner was <em><i></i>$84</em> tonight.'), mark = q2.querySelector('em i');
    const exp = F.soft(w3, 'exp', `<span>${F.icon('fork', 2.2)}</span>Dinner&nbsp;$84.00`);
    const fig = el('div', 'fig', board), figN = el('div', 'big', fig), figL = el('div', 'sub', fig, 'left to spend<br>through Jan 31'); figN.style.fontSize = '172px'; figL.style.cssText += 'font-size:46px;line-height:1.16';
    const odo = new F.Odo(figN, '$448.30');
    const ring = el('div', 'ring', root); ring.style.cssText += 'left:960px;top:540px;z-index:5'; const p23 = F.soft(board, 'pill3', 'planned $60, spent $84'), p30 = F.soft(board, 'pill3', `Dining out $60 <svg viewBox="0 0 36 24" style="display:inline-block;width:40px;height:27px;vertical-align:-1px;margin:0 3px" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h29M22.5 3.5l9.5 8.5-9.5 8.5"/></svg> $36`); p23.box.style.cssText = 'background:#fff;color:#193C57'; p30.box.style.cssText = 'background:#193C57;color:#FFD25F'; p23.style.transformOrigin = p30.style.transformOrigin = `calc(100% - ${F.PAD}px) 50%`;
    const safe = [['Bills', '$285.99'], ['Savings', '$500.00']].map(([l, v]) => { const n = el('div', 'pill3', board, `<span style="display:inline-block;width:40px;height:40px;vertical-align:-8px;margin-right:12px">${F.icon('check', 3.2)}</span>${l} ${v}`); n.style.cssText += 'background:#CCFBF1;color:#0B4F48;box-shadow:none'; return n; });
    const note = F.note(root), cap = note.firstChild;

    const t0 = b(28), tAsk = wt('p10', 0) - .04, tFly = 14.94, tSum = wt('p10', 4) - .12, dive = 17.30, tQ2 = 17.60, tSay = wt('p12', 0), hit = b(40), tWave = 20.22, tAdj = b(43) - .06, tSafe = 21.52;
    F.cue(t0 + .06, 'bubble'); [0, 1, 2, 3, 4, 5].forEach(i => F.cue(t0 + .05 + i * .06, 'tick', { p: i, g: -5 })); F.cue(tAsk, 'lift'); F.cue(tFly, 'whoosh', { d: .5 }); F.cue(tSum - .1, 'digits', { d: .42 }); F.cue(tSum + .34, 'ding'); [0, 1, 2].forEach(i => F.cue(tFly + .5 + i * .11, 'pop', { p: i + 1, g: -4 })); F.cue(16.02, 'lock', { g: -3 }); F.cue(16.20, 'lock', { g: -3 });
    F.cue(dive, 'whoosh', { d: .7 }); F.cue(tQ2, 'bubble'); F.cue(18.10, 'marker'); F.cue(tSay + .06, 'send'); F.cue(hit - .38, 'whoosh', { d: .38, g: -2 }); F.cue(hit, 'impact', { g: -5 }); F.cue(hit + .12, 'digits', { d: .6 }); for (let i = 0; i < 8; i++) F.cue(tWave + i * .066, 'tick', { p: i, g: 1 }); F.cue(tAdj, 'pop', { p: 4, g: 3 }); F.cue(tAdj + .05, 'digits', { d: .38 }); F.cue(tAdj + .46, 'chime', { g: -2 }); F.cue(tSafe, 'tick', { p: 4 }); F.cue(tSafe + .14, 'tick', { p: 7 });

    /* the pose of the board through both scenes */
    const POSE = { x: [[t0, 0], [tFly, 0], [15.6, -120, E.ioC], [dive, -170, E.lin], [18.05, 0, E.ioC], [b(46), 14, E.lin]],
      y: [[t0 - .16, 1240], [t0 + .50, 285, E.outQt], [tFly, 262, E.lin], [15.6, 430, E.ioC], [dive, 400, E.lin], [18.05, -284, E.ioC], [b(46), -296, E.lin]],
      z: [[t0, -300], [tFly, -260, E.lin], [15.6, -900, E.ioC], [dive, -860, E.lin], [18.05, 0, E.ioC], [hit, 20, E.lin], [b(46), 70, E.lin]],
      rx: [[t0 - .1, 72], [t0 + .7, 48, E.outQt], [tFly, 46, E.lin], [15.6, 58, E.ioC], [dive, 57, E.lin], [18.05, 17, E.ioC], [b(46), 11, E.lin]],
      ry: [[t0, 0], [dive, 0], [18.05, -9, E.ioC], [b(46), 4, E.lin]],
      rz: [[t0 - .1, -34], [t0 + .7, -15, E.outQt], [tFly, -13, E.lin], [15.6, -20, E.ioC], [dive, -16, E.lin], [18.05, 2.2, E.ioC], [b(46), -.6, E.lin]],
      s: [[t0, .78], [tFly, .80, E.lin], [15.6, .70, E.ioC], [dive, .70], [18.05, 1.10, E.ioC], [b(46), 1.12, E.lin]] };
    const pose = t => { const o = {}; for (const k in POSE) o[k] = key(t, POSE[k]); o.x += noise(t * .4, 31) * 7; o.y += noise(t * .37, 32) * 6; o.rx += noise(t * .4, 33) * .8; o.ry += noise(t * .35, 34) * 1.4; if (t > hit) { const q = t - hit, e = Math.exp(-q * 5); o.rx += e * Math.sin(q * 17) * 2.6; o.ry += e * Math.sin(q * 15) * -3.2; o.z -= e * Math.sin(q * 14) * 46; } return o; };
    const world = (o, x, y, z = 0) => { const p = F.mat(o).transformPoint(new DOMPoint(x, y, z)); return { x: p.x, y: p.y, z: p.z }; };

    return t => {
      mesh(t); cap.style.transform = `translateX(${(-150 * seg(t, dive, dive + .7, E.ioC)).toFixed(2)}px)`; const o = pose(t); board.style.transform = `translate3d(${o.x.toFixed(2)}px,${o.y.toFixed(2)}px,${o.z.toFixed(2)}px) rotateX(${o.rx.toFixed(3)}deg) rotateY(${o.ry.toFixed(3)}deg) rotateZ(${o.rz.toFixed(3)}deg) scale3d(${o.s.toFixed(4)},${o.s.toFixed(4)},${o.s.toFixed(4)})`;
      const isSat = t > dive + .34, cal = isSat ? sat : fri; fri.host.style.display = isSat ? 'none' : ''; sat.host.style.display = isSat ? '' : 'none';
      shade.style.transform = 'translate3d(0,70px,-60px)';
      const away = key(t, [[tFly, 0], [15.5, 1, E.ioC], [dive, 1], [dive + .5, 0, E.ioC]]); board.style.filter = 'none';
      /* every day of the month */
      for (const c of cal.cells) {
        let z = 7, op = 1, s = 1, rx = 0, tx = 0, ty = 0; const row = Math.floor((c.d + 4) / 7), col = (c.d + 4) % 7;
        if (!isSat) {
          const a = t0 - .02 + (row + col) * .034, e = key(t, [[a, 0], [a + .42, 1, E.spring(.62, 10)]]); z += (1 - e) * 420; op *= clamp(e * 2.5);
          const wk = c.d === 23 || c.d === 24, l = key(t, [[tAsk, 0], [tAsk + .3, 1, E.spring(.5, 11)]]); if (wk) { z += l * 210; s += l * .12; if (t > tFly) op = 0; } else op *= 1 - .62 * seg(t, tAsk, tAsk + .25, E.lin);
        } else {
          op *= row < 3 ? .16 : c.d < 23 ? .62 : 1;
          if (t > hit) { const q = t - hit, dx = c.x - 640, dy = c.y - 93, r = Math.hypot(dx, dy), ph = q * 1500 - r; if (ph > 0) z += (1 - Math.cos(ph / 92)) * 42 * Math.exp(-ph / 420) * Math.exp(-r / 900); }
          if (c.d >= 24) { const q = t - tWave - (c.d - 24) * .066; if (q > 0) z += Math.sin(Math.min(q * 9, Math.PI)) * 104; }
          if (c.d === 23) { const l = key(t, [[18.02, 0], [18.4, 1, E.spring(.5, 11)], [20.1, 1], [20.5, .35, E.ioC]]); z += l * 90; s += l * .16; const fl = seg(t, hit - .01, hit + .30, E.outQ); rx = fl < .5 ? fl * 178 : (fl - 1) * 178; const done = fl >= .5; const want = done ? after23.innerHTML : before23.html; if (c.now !== done) { c.n.innerHTML = want; c.n.className = done ? after23.className : before23.cls; c.now = done; } }
          if (c.d === 30) { const l = key(t, [[tAdj, 0], [tAdj + .42, 1, E.spring(.45, 12)], [22.0, 1], [22.3, .9, E.lin]]); z += l * 150; s += l * .36; tx = -86 * l; ty = 30 * l; const v = lerp(amt30[0], amt30[1], seg(t, tAdj + .06, tAdj + .44, E.ioQ)); c.amt.textContent = v.toFixed(2); c.n.style.setProperty('border-color', l > .02 ? '#193C57' : 'transparent'); c.n.style.boxShadow = l > .02 ? `0 0 0 1px #193C57` : ''; }
        }
        c.n.style.opacity = op.toFixed(3); c.n.style.transform = `translate3d(${(tx / 3).toFixed(2)}px,${(ty / 3).toFixed(2)}px,${(z / 3).toFixed(2)}px) rotateX(${rx.toFixed(2)}deg) scale(${s.toFixed(4)})`; c.n.style.zIndex = z > 2 ? 3 : '';
        if (c.d !== 30 || !isSat) c.n.style.boxShadow = z > 16 && c.d !== 23 ? `0 ${(z / 12).toFixed(1)}px ${(z / 7).toFixed(1)}px rgba(25,60,87,.22)` : '';
      }
      board.style.opacity = (1 - .58 * away).toFixed(3);

      /* scene 4 */
      const four = t < dive + .5; [q1, big, sub, dc[0].n, dc[1].n, ...keep].forEach(n => { n.style.display = four ? '' : 'none'; });
      if (four) {
        const mv = seg(t, tFly - .06, tFly + .44, E.ioC), ex = seg(t, dive - .06, dive + .36, E.inC);
        set(q1, { cx: -50, cy: -50, x: lerp(0, 372, mv), y: lerp(-330, -408, mv) - ex * 700, z: 120, s: key(t, [[t0 + .06, .3], [t0 + .5, 1.12, E.spring(.5, 12)]]) * lerp(1, .80, mv), o: seg(t, t0 + .06, t0 + .12, E.lin), rz: noise(t * .5, 40) * .6 });
        const e = seg(t, tSum - .08, tSum + .36, E.outC); big.textContent = money(165 * e); set(big, { cx: 0, cy: -50, x: -826 - ex * 1500, y: -118, z: 40, s: key(t, [[tSum - .1, .7], [tSum + .42, 1, E.spring(.45, 13)]]), o: seg(t, tSum - .1, tSum, E.lin) }); big.style.transformOrigin = '0 50%';
        const sb = seg(t, tSum + .26, tSum + .6, E.outC); set(sub, { cx: 0, cy: -50, x: -812 - ex * 1650, y: 36 + (1 - sb) * 40, z: 40, o: sb });
        dc.forEach((q, i) => {
          const a = tFly + i * .07, k = key(t, [[a, 0], [a + .56, 1, E.spring(.72, 9)]]), kk = clamp(k), p = world(o, q.c.x, q.c.y, 210 / 1);
          const f = Math.min(1, k), W = lerp(202 * o.s * 1.12, q.ww, k), H = lerp(222 * o.s * 1.12, q.hh, k); q.box.style.width = W.toFixed(1) + 'px'; q.box.style.height = H.toFixed(1) + 'px'; q.box.style.borderRadius = lerp(24, 46, kk) + 'px';
          set(q.n, { cx: -50, cy: -50, x: lerp(p.x, q.x, k) + ex * 1500 + noise(t * .5, 50 + i) * 5, y: lerp(p.y, q.y, k) - Math.sin(f * Math.PI) * 60 + noise(t * .5, 53 + i) * 5, z: lerp(p.z, 60 + i * 26, k), rx: lerp(o.rx, 0, k), ry: lerp(0, -5, k) + noise(t * .4, 56) * 1.5, rz: lerp(o.rz, 0, k), o: t > tFly ? 1 : 0 });
          q.mini.style.opacity = (1 - seg(t, a + .12, a + .3, E.lin)).toFixed(3); q.rows.forEach((r, j) => { const s0 = a + .30 + j * .1, x = key(t, [[s0, 90], [s0 + .4, 0, E.outQt]]); r.style.transform = `translate3d(${x.toFixed(2)}px,0,0)`; r.style.opacity = seg(t, s0, s0 + .16, E.lin); });
        });
        keep.forEach((n, i) => { const a = 15.98 + i * .18, k = key(t, [[a, 0], [a + .42, 1, E.spring(.5, 12)]]); set(n, { cx: 0, cy: -50, x: (i ? -396 : -820) - ex * (1500 + i * 200), y: 176 + (1 - clamp(k)) * 60, z: 40, s: lerp(.7, 1, k), o: seg(t, a, a + .1, E.lin) }); });
      }

      /* scene 5 */
      const five = t > dive; [q2, exp, fig, ring, p23, p30, ...safe].forEach(n => { n.style.display = five ? '' : 'none'; });
      if (five) {
        const go = seg(t, tSay + .02, tSay + .26, E.inC), y = -404;
        const nz = 300, nk = (1800 - nz) / (1800 - 60); set(q2, { cx: -50, cy: -50, x: 0, y: y * nk, z: nz, s: nk * key(t, [[tQ2, .3], [tQ2 + .44, 1, E.spring(.5, 12)]]) * (1 - go * .72), o: seg(t, tQ2, tQ2 + .06, E.lin) * (1 - seg(t, tSay + .16, tSay + .26, E.lin)), rz: noise(t * .5, 41) * .6 });
        set(mark, { sx: seg(t, 18.10, 18.36, E.outC) });
        /* the message turns into an expense and drops into the day */
        const c23 = sat.at(23), tgt = world(o, c23.x, c23.y, 260), k = seg(t, hit - .40, hit, E.inQ), born = seg(t, tSay + .14, tSay + .30, E.outC);
        set(exp, { cx: -50, cy: -50, x: lerp(0, tgt.x, k), y: lerp(y, tgt.y, k) + Math.sin(k * Math.PI) * 26, z: lerp(150, tgt.z, k), s: lerp(.5, 1, born) * lerp(1.08, .32, E.inC(k)), rz: Math.sin(k * Math.PI) * 9, o: born * (t < hit + .015 ? 1 : 0) });
        /* the wave from the point of impact */
        const q = t - hit, w0 = world(o, c23.x, c23.y, 30), pk = 1800 / (1800 - w0.z); set(ring, { cx: -50, cy: -50, x: w0.x * pk, y: w0.y * pk, rz: 3, sx: 1, sy: .96, s: (.5 + 5.6 * E.outC(clamp(q / .8))) * pk, o: q > 0 ? (1 - clamp(q / .7)) * .95 : 0 });
        const f0 = seg(t, dive + .5, dive + .85, E.outC), v = lerp(448.30, 364.30, seg(t, hit + .10, hit + .78, E.ioC)); set(fig, { x: -480, y: 566, z: 12, o: f0 }); odo.show(F.digitsOf(v, 3, 2)); const bump = t > hit + .74 ? Math.exp(-(t - hit - .74) * 7) * Math.sin((t - hit - .74) * 19) : 0; set(figN, { cx: 0, cy: -50, s: 1 + bump * .06 }); figN.style.transformOrigin = '0 50%'; set(figL, { cx: 0, cy: -50, x: 792, y: 12 });
        set(p23, { cx: -100, cy: -50, x: c23.x - 150 + F.PAD, y: c23.y - 20, z: 150, s: key(t, [[hit + .16, .3], [hit + .56, 1, E.spring(.5, 12)]]), o: seg(t, hit + .16, hit + .24, E.lin) * (1 - seg(t, 20.36, 20.56, E.lin)) });
        const c30 = sat.at(30); set(p30, { cx: -100, cy: -50, x: c30.x - 262 + F.PAD, y: c30.y + 30, z: 230, s: key(t, [[tAdj + .22, .3], [tAdj + .62, 1, E.spring(.48, 12)]]), o: seg(t, tAdj + .22, tAdj + .3, E.lin) });
        safe.forEach((n, i) => { const a = tSafe + i * .14; set(n, { cx: 0, cy: -50, x: 262, y: 588 + (i ? 48 : -46), z: 14, s: key(t, [[a, .3], [a + .4, 1, E.spring(.48, 12)]]), o: seg(t, a, a + .08, E.lin) }); n.style.transformOrigin = '0 50%'; });
        const hide = seg(t, tSafe - .16, tSafe, E.lin); figL.style.opacity = 1 - hide;
      }
    };
  });
})();
