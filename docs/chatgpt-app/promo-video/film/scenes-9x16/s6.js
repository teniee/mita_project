/* 6. No spreadsheets. No bank login. No guilt. Just control. (9:16) "No" stands still, the world behind it changes on the beat. */
(function () {
  const { b, E, seg, key, el, set, rng, noise, lerp, clamp, words, wt } = F;
  const css = document.createElement('style'); css.textContent = `
  .s6 .pg{position:absolute;inset:0;overflow:hidden}
  .s6 .persp{position:absolute;inset:0;perspective:1500px;perspective-origin:540px 860px}
  .s6 .c0{position:absolute;left:540px;top:860px;width:0;height:0;transform-style:preserve-3d}
  .s6 .hh{position:absolute;white-space:nowrap;text-align:center;line-height:1}
  .s6 .cl{position:absolute;width:236px;height:108px;border-radius:12px;background:#fff;border:2px solid #9FE8DB;font:400 34px/104px "Space Mono";letter-spacing:-.04em;padding:0 20px;color:#3F6E72;white-space:nowrap;overflow:hidden;backface-visibility:visible}
  .s6 .cl.h1{background:#14B8A6;border-color:#14B8A6;color:#fff;font-weight:700}.s6 .cl.er{color:#C62F24;font-weight:700;background:#FFF0EE;border-color:#F8B5AF}
  .s6 .bank{width:820px;height:552px;border-radius:52px;background:#fff;box-shadow:0 50px 120px rgba(24,28,96,.42);padding:50px 60px;color:var(--navy)}
  .s6 .bank h5{margin:0;font:800 52px/1 Manrope;letter-spacing:-.04em;display:flex;align-items:center;gap:20px}.s6 .bank h5 span{width:62px;height:62px;color:#6B73FF}
  .s6 .bank .f{height:104px;border-radius:26px;background:#F0F1FF;margin-top:26px;font:600 40px/104px Manrope;letter-spacing:-.02em;padding:0 34px;color:#5E6690}.s6 .bank .f b{font:700 46px/104px "Space Mono";color:var(--navy);letter-spacing:.12em}
  .s6 .bank .go{height:104px;border-radius:26px;background:var(--navy);color:#fff;margin-top:26px;font:700 40px/104px Manrope;text-align:center}
  .s6 .face{position:absolute;width:760px;height:560px}
  .s6 .strip{-webkit-mask-image:linear-gradient(180deg,transparent 730px,#000 850px);mask-image:linear-gradient(180deg,transparent 730px,#000 850px)}
  .s6 .wide{position:absolute;left:0;top:0;width:0;height:0;transform-style:preserve-3d}`; document.head.appendChild(css);

  F.scene('s6', b(46), b(56) + .30, root => {
    const R = rng(23), t1 = b(46), t2 = b(48), t3 = b(50), t4 = b(52), t5 = b(56);
    const page = bg => { const p = el('div', 'pg', root); p.style.background = bg; const s = el('div', 'persp', p), c = el('div', 'c0', s); return { p, c }; };
    const A = page('#CCFBF1'), B = page('#6B73FF'), C = page('#FFD25F'), D = page('#FFF9F0');
    /* two lines: the same first word in the same place, the second as wide as the frame allows */
    const head = (pg, lines, color, sizes) => { const h = el('div', 'hh h', pg.c, lines.map((_, i) => `<div style="font-size:${sizes[i]}px"></div>`).join('')); h.style.color = color; return { h, w: lines.flatMap((q, i) => words(h.children[i], q)) }; };

    /* a spreadsheet falls apart */
    const HEAD = ['Date', 'Item', 'Planned', 'Actual', 'Left'], BODY = ['1/02', 'dinner', '40.00', '52.40', '=C2-D2', '1/02', 'tickets', '25.00', '18.00', '=C3-D3', '1/03', 'food', '70.00', '62.15', '=C4-D4', '1/08', 'dinner', '30.00', '24.60', 'fix??', '1/09', 'dinner', '40.00', '47.20', '#REF!', '1/09', 'tickets', '25.00', '32.00', '=C7-D7', '1/10', 'food', '70.00', '58.90', '=C8-D8', '1/11', 'gas', '30.00', '34.10', 'ask Sam', '1/13', 'food', '30.00', '27.95', '=C10-D10', '1/14', 'jacket', '60.00', '48.00', 'move?', '1/16', 'dinner', '40.00', '55.80', '#REF!', '1/16', 'tickets', '25.00', '25.00', '=C13-D13', '1/17', 'food', '70.00', '54.20', '=C14-D14', '1/20', 'food', '70.00', '36.80', '=SUM(', '1/21', 'gas', '30.00', '29.60', 'later'];
    const cells = [...HEAD, ...BODY].map((v, i) => { const n = el('div', 'cl' + (i < 5 ? ' h1' : /REF/.test(v) ? ' er' : ''), A.c, v); const col = i % 5, row = Math.floor(i / 5), x = (col - 2) * 244, y = (row - 7) * 116; const a = Math.atan2(y + 240, x) + (R() - .5) * .5, v0 = 900 + R() * 1500; return { n, x, y, vx: Math.cos(a) * v0, vy: Math.sin(a) * v0 - 500, vz: 300 + R() * 1100, wx: (R() - .5) * 900, wy: (R() - .5) * 900, wz: (R() - .5) * 500, d: Math.hypot(x, y + 240) / 5600 }; });
    const hA = head(A, ['No', 'spreadsheets.'], '#193C57', [330, 128]); hA.w.forEach(w => { w.style.padding = '60px'; w.style.margin = '-60px'; }); const flatA = F.flat(A.p.firstChild, 1500, [...cells.map(c => c.n), ...hA.w]);

    /* a bank sign-in is swiped away */
    const bank = F.soft(B.c, 'bank', `<h5><span>${F.icon('bank', 2)}</span>Bank sign-in</h5><div class="f">User ID</div><div class="f"><b></b></div><div class="go">Continue</div>`), dots = bank.querySelector('b'); const hB = head(B, ['No', 'bank login.'], '#fff', [330, 160]);

    /* a frown turns into a smile */
    const face = el('div', 'face', C.c, '<svg width="760" height="560" viewBox="-380 -280 760 560" fill="none"><g class="ey" fill="#193C57"><rect x="-190" y="-150" width="84" height="132" rx="42"/><rect x="106" y="-150" width="84" height="132" rx="42"/></g><path class="mo" stroke="#193C57" stroke-width="46" stroke-linecap="round"/></svg>'), mo = face.querySelector('.mo'), ey = face.querySelector('.ey'); const hC = head(C, ['No', 'guilt.'], '#193C57', [330, 300]);

    /* the whole component, two long strips of it sliding past each other */
    const mesh = F.mesh(D.p); D.p.insertBefore(D.p.lastChild, D.p.firstChild);
    const ps = D.p.lastChild; ps.classList.add('strip'); const wide = el('div', 'wide', D.c);
    const cols = [0, 1].map(i => { const w = F.widget(wide, 'sat_after_phone', 1.9), st = document.createElement('style'); st.textContent = '.wbody,.app,.full,.board,.col{background:none!important}.fhead{visibility:hidden!important}.card{border-color:#E9E6DF!important;box-shadow:0 10px 26px rgba(25,60,87,.13)!important}'; w.sh.appendChild(st); w.host.style.left = (i ? 4 : -752) + 'px'; return w; });
    const D2 = el('div', 'persp', D.p), dc = el('div', 'c0', D2), hD = head({ c: dc }, ['Just', 'control.'], '#193C57', [222, 222]); hD.w[1].style.color = '#0FA393';

    const slam = (H, ts, t, y, z = 90) => { set(H.h, { cx: -50, cy: -50, y, z, s: (1500 - z) / 1500 }); H.w.forEach((w, i) => { const a = ts[i] - .05; set(w, { s: key(t, [[a, 1.9], [a + .16, .96, E.outC], [a + .34, 1, E.ioQ]]), y: key(t, [[a, 40], [a + .2, 0, E.outC]]), o: seg(t, a, a + .06, E.lin) }); }); };
    const TOP = -300;
    return t => {
      const on = (P, a, z) => { P.p.style.display = t >= a && t < z ? '' : 'none'; return t >= a && t < z; };
      if (on(A, t1 - 1, t2 + .20)) {
        const q0 = t - (t1 + .42); set(A.c, { rz: 0 });
        cells.forEach(c => { const q = Math.max(0, q0 - c.d), k = 1 - seg(t, t1, t1 + .35, E.outQt); set(c.n, { cx: -50, cy: -50, x: c.x + c.vx * q + k * c.x * .25, y: c.y + c.vy * q + 1700 * q * q + k * c.y * .25, z: 40 + c.vz * q - k * 600, rx: -6 + c.wx * q, ry: 3 + c.wy * q, rz: -4 + c.wz * q, o: 1 }); });
        slam(hA, [wt('p14', 0), wt('p14', 1)], t, TOP * (1500 - 710) / 1500, 710); hA.h.style.textShadow = '0 0 44px #CCFBF1,0 0 44px #CCFBF1,0 0 20px #CCFBF1'; flatA();
      }
      if (on(B, t2, t3 + .20)) {
        const w = seg(t, t2, t2 + .20, E.outQt); B.p.style.clipPath = w < 1 ? `inset(0 0 0 ${((1 - w) * 100).toFixed(2)}% round ${(90 * (1 - w)).toFixed(0)}px)` : '';
        const f = seg(t, t2 + .50, t2 + .86, E.inBack(1.2)); dots.textContent = '•'.repeat(Math.min(8, Math.max(0, Math.floor((t - t2 - .04) / .05))));
        set(bank, { cx: -50, cy: -50, x: f * 1350, y: 262 - f * 160, z: 0, rz: key(t, [[t2, -9], [t2 + .4, -3, E.outC]]) + f * 38, ry: f * -40, s: key(t, [[t2, .7], [t2 + .36, 1, E.spring(.5, 12)]]) });
        slam(hB, [wt('p15', 0), wt('p15', 1), wt('p15', 2)], t, (TOP + 170 * seg(t, t2 + .60, t2 + .92, E.ioC)) * .94);
      }
      if (on(C, t3, t4 + .20)) {
        const r = seg(t, t3, t3 + .24, E.outC); C.p.style.clipPath = r < 1 ? `circle(${(r * 1340).toFixed(1)}px at 540px 1130px)` : '';
        const m = key(t, [[t3 + .14, 0], [t3 + .60, 1, E.spring(.42, 13)]]), c = lerp(-92, 104, m), y0 = lerp(142, 96, m); mo.setAttribute('d', `M-150 ${(y0).toFixed(1)}Q0 ${(y0 + c * 1.35).toFixed(1)} 150 ${(y0).toFixed(1)}`);
        const bl = Math.max(0, 1 - Math.abs(t - t3 - .20) / .07); ey.setAttribute('transform', `translate(0 ${(-84 * (1 - (1 - bl * .9)) * 1).toFixed(1)}) scale(1 ${(1 - bl * .9).toFixed(3)})`);
        set(face, { cx: -50, cy: -50, y: 300 - Math.abs(Math.sin(clamp((t - t3 - .24) / .5) * Math.PI)) * 52, z: 0, s: key(t, [[t3, .85], [t3 + .4, 1.14, E.spring(.5, 12)]]), rz: key(t, [[t3, -6], [t3 + .6, 3, E.ioC], [t4 + .2, 0, E.lin]]) });
        slam(hC, [wt('p16', 0), wt('p16', 1)], t, TOP * .94);
      }
      if (on(D, t4, t5 + .30)) {
        mesh(t); const w = seg(t, t4, t4 + .22, E.outQt); D.p.style.clipPath = w < 1 ? `inset(${((1 - w) * 100).toFixed(2)}% 0 0 0 round ${(90 * (1 - w)).toFixed(0)}px)` : '';
        const out = seg(t, t5 - .22, t5 + .10, E.inC), a = seg(t, t4, t4 + .8, E.outQt), lin = clamp((t - t4) / (t5 - t4));
        set(wide, { x: lerp(400, 150, a) - lin * 26, y: lerp(1300, 440, a) + out * 1700, z: lerp(-900, -90, a) + lin * 60 - out * 900, rx: lerp(66, 40, a) - lin * 5, rz: lerp(34, 15, a) - lin * 4, o: 1 - seg(t, t5 - .02, t5 + .10, E.lin) });
        /* one strip runs up, the other down */
        cols.forEach((q, i) => { const run = lerp(760, 0, a) + lin * 190; q.host.style.transform = `translate3d(0,${(i ? -2240 - run : -560 + run * .8).toFixed(2)}px,${i ? 46 : 0}px)`; });
        set(hD.h, { cx: -50, cy: -50, y: TOP - 20 - out * 1300, z: 60, s: .96 });
        hD.w.forEach((q, i) => { const a0 = wt('p17', i) - .05; set(q, { y: key(t, [[a0, 90], [a0 + .4, 0, E.spring(.5, 12)]]), s: key(t, [[a0, .8], [a0 + .45, 1, E.spring(.5, 12)]]), o: seg(t, a0, a0 + .08, E.lin) }); });
      }
    };
  });
})();
