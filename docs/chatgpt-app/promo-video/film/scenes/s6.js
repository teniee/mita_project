/* 6. No spreadsheets. No bank login. No guilt. Just control. */
(function () {
  const { b, E, seg, key, el, set, rng, noise, lerp, clamp, words, wt } = F;
  const css = document.createElement('style'); css.textContent = `
  .s6 .pg{position:absolute;inset:0;overflow:hidden}
  .s6 .persp{position:absolute;inset:0;perspective:1500px;perspective-origin:50% 50%}
  .s6 .c0{position:absolute;left:960px;top:540px;width:0;height:0;transform-style:preserve-3d}
  .s6 .hh{position:absolute;white-space:nowrap;text-align:center;font-size:206px}
  .s6 .cl{position:absolute;width:236px;height:108px;border-radius:12px;background:#fff;border:2px solid #9FE8DB;font:400 34px/104px "Space Mono";letter-spacing:-.04em;padding:0 20px;color:#3F6E72;white-space:nowrap;overflow:hidden;backface-visibility:visible}
  .s6 .cl.h1{background:#14B8A6;border-color:#14B8A6;color:#fff;font-weight:700}.s6 .cl.er{color:#C62F24;font-weight:700;background:#FFF0EE;border-color:#F8B5AF}
  .s6 .bank{width:820px;height:552px;border-radius:52px;background:#fff;box-shadow:0 50px 120px rgba(24,28,96,.42);padding:50px 60px;color:var(--navy)}
  .s6 .bank h5{margin:0;font:800 52px/1 Manrope;letter-spacing:-.04em;display:flex;align-items:center;gap:20px}.s6 .bank h5 span{width:62px;height:62px;color:#6B73FF}
  .s6 .bank .f{height:104px;border-radius:26px;background:#F0F1FF;margin-top:26px;font:600 40px/104px Manrope;letter-spacing:-.02em;padding:0 34px;color:#5E6690}.s6 .bank .f b{font:700 46px/104px "Space Mono";color:var(--navy);letter-spacing:.12em}
  .s6 .bank .go{height:104px;border-radius:26px;background:var(--navy);color:#fff;margin-top:26px;font:700 40px/104px Manrope;text-align:center}
  .s6 .face{position:absolute;width:760px;height:560px}
  .s6 .wide{position:absolute;left:0;top:0;width:0;height:0;transform-style:preserve-3d}`; document.head.appendChild(css);

  F.scene('s6', b(46), b(56) + .30, root => {
    const R = rng(23), t1 = b(46), t2 = b(48), t3 = b(50), t4 = b(52), t5 = b(56);
    const page = bg => { const p = el('div', 'pg', root); p.style.background = bg; const s = el('div', 'persp', p), c = el('div', 'c0', s); return { p, c }; };
    const A = page('#CCFBF1'), B = page('#6B73FF'), C = page('#FFD25F'), D = page('#FFF9F0');
    const head = (pg, text, color, y) => { const h = el('div', 'hh h', pg.c); h.style.color = color; const w = words(h, text); return { h, w, y }; };

    /* a spreadsheet falls apart */
    const HEAD = ['Date', 'Item', 'Planned', 'Actual', 'Left', 'Notes', 'v3'], BODY = ['1/02', 'dinner', '40.00', '52.40', '=C2-D2', 'fix??', '', '1/03', 'food', '70.00', '62.15', '=C3-D3', '', 'old', '1/09', 'tickets', '25.00', '32.00', '#REF!', 'ask Sam', '', '1/11', 'gas', '30.00', '34.10', '=C5-D5', '', '', '1/14', 'jacket', '60.00', '48.00', '=C6-D6', 'move?', '', '1/16', 'dinner', '40.00', '55.80', '#REF!', '', 'new', '1/17', 'food', '70.00', '54.20', '=C8-D8', '', '', '1/20', 'food', '70.00', '36.80', '=SUM(', 'later', ''];
    const cells = [...HEAD, ...BODY].map((v, i) => { const n = el('div', 'cl' + (i < 7 ? ' h1' : /REF/.test(v) ? ' er' : ''), A.c, v); const col = i % 7, row = Math.floor(i / 7), x = (col - 3) * 244, y = (row - 4) * 116; const a = Math.atan2(y + 20, x) + (R() - .5) * .5, v0 = 900 + R() * 1500; return { n, x, y, vx: Math.cos(a) * v0, vy: Math.sin(a) * v0 - 500, vz: 300 + R() * 1100, wx: (R() - .5) * 900, wy: (R() - .5) * 900, wz: (R() - .5) * 500, d: Math.hypot(x, y) / 5200 }; });
    const hA = head(A, 'No spreadsheets.', '#193C57'); hA.h.style.fontSize = '184px'; hA.w.forEach(w => { w.style.padding = '60px'; w.style.margin = '-60px'; }); const flatA = F.flat(A.p.firstChild, 1500, [...cells.map(c => c.n), ...hA.w]);

    /* a bank sign-in is swiped away */
    const bank = F.soft(B.c, 'bank', `<h5><span>${F.icon('bank', 2)}</span>Bank sign-in</h5><div class="f">User ID</div><div class="f"><b></b></div><div class="go">Continue</div>`), dots = bank.querySelector('b'); const hB = head(B, 'No bank login.', '#fff');

    /* a frown turns into a smile */
    const face = el('div', 'face', C.c, '<svg width="760" height="560" viewBox="-380 -280 760 560" fill="none"><g class="ey" fill="#193C57"><rect x="-190" y="-150" width="84" height="132" rx="42"/><rect x="106" y="-150" width="84" height="132" rx="42"/></g><path class="mo" stroke="#193C57" stroke-width="46" stroke-linecap="round"/></svg>'), mo = face.querySelector('.mo'), ey = face.querySelector('.ey'); const hC = head(C, 'No guilt.', '#193C57');

    /* the whole calendar, its columns floating at different depths */
    const mesh = F.mesh(D.p); D.p.insertBefore(D.p.lastChild, D.p.firstChild);
    const wide = el('div', 'wide', D.c), cal = F.widget(wide, 'sat_after_full', 1.5); cal.host.style.left = '-900px'; cal.host.style.top = '-760px'; cal.host.style.transformStyle = 'preserve-3d';
    const st = document.createElement('style'); st.textContent = '.wbody,.app,.full,.board,.col{transform-style:preserve-3d!important;overflow:visible!important;contain:none!important;background:none!important}.card{border-color:#E9E6DF!important;box-shadow:0 10px 30px rgba(25,60,87,.10)!important}'; cal.sh.appendChild(st);
    const cols = cal.$$('.board > .col'), hd = cal.$('.fhead'), hD = head(D, 'Just control.', '#193C57'); hD.w[1].style.color = '#0FA393';

    F.cue(t1, 'slam'); F.cue(t1 + .40, 'shatter'); F.cue(t2, 'slam', { p: 1 }); F.cue(t2 + .50, 'whip', { d: .42 }); F.cue(t3, 'slam', { p: 2 }); F.cue(t3 + .22, 'boing'); F.cue(t4, 'impact'); F.cue(t4 + .1, 'chime'); F.cue(t5 - .24, 'whoosh', { d: .42, up: 1 });
    const slam = (H, ts, t, y, base = 1, z = 90) => { set(H.h, { cx: -50, cy: -50, y, z, s: base }); H.w.forEach((w, i) => { const a = ts[i] - .05; set(w, { s: key(t, [[a, 1.9], [a + .16, .96, E.outC], [a + .34, 1, E.ioQ]]), y: key(t, [[a, 40], [a + .2, 0, E.outC]]), o: seg(t, a, a + .06, E.lin) }); }); };
    return t => {
      const on = (P, a, z) => { P.p.style.display = t >= a && t < z ? '' : 'none'; return t >= a && t < z; };
      if (on(A, t1 - 1, t2 + .20)) {
        const q0 = t - (t1 + .42); set(A.c, { rz: 0 });
        cells.forEach(c => { const q = Math.max(0, q0 - c.d), k = 1 - seg(t, t1, t1 + .35, E.outQt); set(c.n, { cx: -50, cy: -50, x: c.x + c.vx * q + k * c.x * .25, y: c.y + c.vy * q + 1700 * q * q + k * c.y * .25, z: 40 + c.vz * q - k * 600, rx: -8 + c.wx * q, ry: 3 + c.wy * q, rz: -4 + c.wz * q, o: 1 }); });
        slam(hA, [wt('p14', 0), wt('p14', 1)], t, 0, .56, 710); hA.h.style.textShadow = '0 0 44px #CCFBF1,0 0 44px #CCFBF1,0 0 20px #CCFBF1'; flatA();
      }
      if (on(B, t2, t3 + .20)) {
        const w = seg(t, t2, t2 + .20, E.outQt); B.p.style.clipPath = w < 1 ? `inset(0 0 0 ${((1 - w) * 100).toFixed(2)}% round ${(90 * (1 - w)).toFixed(0)}px)` : '';
        const f = seg(t, t2 + .50, t2 + .86, E.inBack(1.2)); dots.textContent = '•'.repeat(Math.min(8, Math.max(0, Math.floor((t - t2 - .04) / .05))));
        set(bank, { cx: -50, cy: -50, x: f * 1900, y: -176 - f * 160, z: 0, rz: key(t, [[t2, -9], [t2 + .4, -3, E.outC]]) + f * 38, ry: f * -40, s: key(t, [[t2, .7], [t2 + .36, 1, E.spring(.5, 12)]]) });
        slam(hB, [wt('p15', 0), wt('p15', 1), wt('p15', 2)], t, lerp(300, 0, seg(t, t2 + .60, t2 + .92, E.ioC)));
      }
      if (on(C, t3, t4 + .20)) {
        const r = seg(t, t3, t3 + .24, E.outC); C.p.style.clipPath = r < 1 ? `circle(${(r * 1120).toFixed(1)}px at 960px 400px)` : '';
        const m = key(t, [[t3 + .14, 0], [t3 + .60, 1, E.spring(.42, 13)]]), c = lerp(-92, 104, m), y0 = lerp(142, 96, m); mo.setAttribute('d', `M-150 ${(y0).toFixed(1)}Q0 ${(y0 + c * 1.35).toFixed(1)} 150 ${(y0).toFixed(1)}`);
        const bl = Math.max(0, 1 - Math.abs(t - t3 - .20) / .07); ey.setAttribute('transform', `translate(0 ${(-84 * (1 - (1 - bl * .9)) * 1).toFixed(1)}) scale(1 ${(1 - bl * .9).toFixed(3)})`);
        set(face, { cx: -50, cy: -50, y: -150 - Math.abs(Math.sin(clamp((t - t3 - .24) / .5) * Math.PI)) * 46, z: 0, s: key(t, [[t3, .8], [t3 + .4, 1, E.spring(.5, 12)]]), rz: key(t, [[t3, -6], [t3 + .6, 3, E.ioC], [t4 + .2, 0, E.lin]]) });
        slam(hC, [wt('p16', 0), wt('p16', 1)], t, 288);
      }
      if (on(D, t4, t5 + .30)) {
        mesh(t); const w = seg(t, t4, t4 + .22, E.outQt); D.p.style.clipPath = w < 1 ? `inset(${((1 - w) * 100).toFixed(2)}% 0 0 0 round ${(90 * (1 - w)).toFixed(0)}px)` : '';
        const out = seg(t, t5 - .22, t5 + .10, E.inC), a = seg(t, t4, t4 + .8, E.outQt), lin = clamp((t - t4) / (t5 - t4));
        set(wide, { x: lerp(1500, 690, a) - lin * 26 - out * 690, y: lerp(900, 40, a) - lin * 18 - out * 190, z: lerp(-1500, -230, a) + lin * 70 - out * 5200, rx: lerp(58, 20, a) - lin * 5, ry: lerp(-50, -25, a) + lin * 7, rz: lerp(26, 7, a) - lin * 2, s: .92, o: 1 - seg(t, t5 - .02, t5 + .10, E.lin) });
        const ex = key(t, [[t4 + .1, 0], [t4 + .8, 1, E.spring(.6, 8)], [t5 - .5, .55, E.ioQ]]); cols.forEach((c, i) => { c.style.transform = `translateZ(${([70, 0, 118][i] * ex).toFixed(2)}px)`; }); hd.style.transform = `translateZ(${(70 * ex).toFixed(2)}px)`;
        set(hD.h, { cx: 0, cy: -50, x: -792 - out * 1560, y: 0, z: 140 }); hD.h.style.fontSize = '164px'; hD.h.style.textAlign = 'left'; hD.h.style.lineHeight = '1'; hD.h.style.whiteSpace = 'normal'; hD.h.style.width = '700px';
        hD.w.forEach((q, i) => { const a0 = wt('p17', i) - .05; set(q, { y: key(t, [[a0, 90], [a0 + .4, 0, E.spring(.5, 12)]]), o: seg(t, a0, a0 + .08, E.lin) }); });
      }
    };
  });
})();
