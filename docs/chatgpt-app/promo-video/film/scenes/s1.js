/* 1. Payday. Blink. Where did it all go? */
(function () {
  const { b, E, seg, key, el, set, rng, noise, lerp, clamp, words, vo, wt, money } = F;
  const css = document.createElement('style'); css.textContent = `
  .s1{background:radial-gradient(1200px 900px at 50% 48%,#235072 0%,#193C57 46%,#10293C 100%)}
  .s1 .cam{position:absolute;left:960px;top:540px;width:0;height:0;transform-style:preserve-3d}
  .s1 .persp{position:absolute;inset:0;perspective:1500px;perspective-origin:50% 50%}.s1 .flat{position:absolute;left:960px;top:540px;width:0;height:0}
  .s1 .num{position:absolute;white-space:nowrap;font:800 300px/1 Manrope;letter-spacing:-.05em;color:#fff;transform-style:preserve-3d}
  .s1 .num .ch{will-change:transform;font-variant-numeric:tabular-nums}
  .s1 .pill{position:absolute;display:flex;align-items:center;gap:18px;padding:18px 36px;border-radius:99px;background:var(--yellow);color:var(--navy);font:700 40px/1 "Space Mono";letter-spacing:.16em;white-space:nowrap}
  .s1 .q{position:absolute;text-align:center;white-space:nowrap;font-size:196px;color:#fff;text-shadow:0 10px 60px rgba(8,22,34,.55)}
  .s1 .q em{font-style:normal;color:var(--yellow)}
  .chip{position:absolute;display:flex;align-items:center;gap:20px;padding:16px 34px 16px 16px;border-radius:30px;background:#fff;white-space:nowrap;box-shadow:0 26px 60px rgba(6,18,28,.34)}
  .soft.far{padding:120px;backface-visibility:hidden}.s1 .q .w{padding:80px;margin:-80px}
  .chip .t{width:68px;height:68px;border-radius:20px;padding:15px}
  .chip b{font:700 32px/1.1 Manrope;color:var(--navy);display:block}.chip i{font:400 21px/1.2 "Space Mono";color:#6b7f8e;display:block;font-style:normal;margin-top:4px}
  .chip u{font:700 34px/1 "Space Mono";letter-spacing:-.03em;color:var(--navy);text-decoration:none;margin-left:22px}
  .s1 canvas{position:absolute;inset:0;width:1920px;height:1080px}
  .s1 .lid{position:absolute;inset:0;width:1920px;height:1080px}`; document.head.appendChild(css);

  const TINT = { fork: ['#FFE9E7', '#D5342A'], ticket: ['#E9EAFF', '#4A50C4'], basket: ['#D9F8F1', '#0B6E64'], pump: ['#E9EAFF', '#4A50C4'], bag: ['#FFF1CC', '#8A5A00'], home: ['#FFF1CC', '#8A5A00'], phone: ['#D9F8F1', '#0B6E64'], bolt: ['#FFF1CC', '#8A5A00'], shield: ['#D9F8F1', '#0B6E64'], car: ['#FFE9E7', '#D5342A'], play: ['#E9EAFF', '#4A50C4'] };
  F.TINT = TINT;
  /* the month of the film's fictional account, as recorded in MITA */
  const SPENT = [['home', 'Rent', 'Jan 1', '1,400.00'], ['fork', 'Dining out', 'Jan 2', '52.40'], ['ticket', 'Entertainment', 'Jan 2', '18.00'], ['basket', 'Groceries', 'Jan 3', '62.15'], ['phone', 'Phone plan', 'Jan 5', '45.00'], ['fork', 'Dining out', 'Jan 8', '24.60'], ['fork', 'Dining out', 'Jan 9', '47.20'], ['ticket', 'Entertainment', 'Jan 9', '32.00'], ['basket', 'Groceries', 'Jan 10', '58.90'], ['pump', 'Gas', 'Jan 11', '34.10'], ['bolt', 'Electricity', 'Jan 12', '78.50'], ['basket', 'Groceries', 'Jan 13', '27.95'], ['bag', 'Clothing', 'Jan 14', '48.00'], ['fork', 'Dining out', 'Jan 16', '55.80'], ['ticket', 'Entertainment', 'Jan 16', '25.00'], ['basket', 'Groceries', 'Jan 17', '54.20'], ['shield', 'Car insurance', 'Jan 18', '95.00'], ['basket', 'Groceries', 'Jan 20', '36.80'], ['pump', 'Gas', 'Jan 21', '29.60'], ['car', 'Car loan', 'Jan 26', '270.00'], ['play', 'Streaming', 'Jan 28', '15.99']];
  F.chip = (parent, [ic, name, day, amt]) => { const c = F.soft(parent, 'chip', `<div class="t" style="background:${TINT[ic][0]};color:${TINT[ic][1]}">${F.icon(ic, 2.1)}</div><div><b>${name}</b><i>${day}</i></div><u>−$${amt}</u>`); c.classList.add('far'); return c; };

  F.scene('s1', 0, b(8), root => {
    const cv = el('canvas', '', root); cv.width = 1920; cv.height = 1080; const g = cv.getContext('2d');
    const far = el('div', 'flat', root), persp = el('div', 'persp', root), cam = el('div', 'cam', persp), close3 = el('div', 'flat', root);
    const glow = el('div', 'abs', cam); glow.style.cssText = 'width:1500px;height:900px;border-radius:50%;background:radial-gradient(closest-side,rgba(255,210,95,.34),rgba(255,210,95,0))';
    const R = rng(11);
    /* chips are placed by where they must land on screen (a ring around the question), then pushed back in depth */
    const list = [...SPENT, ...SPENT.slice(1, 14)], P = 1500;
    const chips = list.map((d, i) => { const near = i % 7 === 3, n = F.chip(near ? close3 : far, d); const a = i * 2.39996 + .4; const k = .90 + (i % 4) * .13 + R() * .08; let sx = Math.cos(a) * 800 * k, sy = Math.sin(a) * 418 * k; if (near) { const q = [[-1, -1], [1, 1], [1, -1], [-1, 1], [-1, .2]][(i / 7 | 0) % 5]; sx = q[0] * (770 + R() * 90); sy = q[1] * (430 + R() * 40); } const z = near ? 300 + R() * 200 : -380 - (i % 5) * 330 - R() * 200; const f = (P - z) / P; n.style.zIndex = Math.round(z + 3000); return { n, x: sx * f, y: sy * f, z, rx: (R() - .5) * 34, ry: (R() - .5) * 46, rz: (R() - .5) * 26, sp: .7 + R() * .8, d: R() * .07, k: 5.4 + R() * 2.2 }; });
    const num = el('div', 'num', cam); const cs = F.chars(num, '$4,200.00'); const nums = [...'4200.00'];
    const pill = el('div', 'pill', cam, `<span style="width:44px;height:44px;display:block">${F.icon('calendar', 2.4)}</span>PAYDAY`);
    const q = el('div', 'q h', cam); q.innerHTML = '<div class="l1"></div><div class="l2"></div>'; const w1 = words(q.firstChild, 'Where did it'), w2 = words(q.lastChild, 'all go?'); w2.forEach(x => x.style.color = 'var(--yellow)'); const qw = [...w1, ...w2];
    const lid = el('div', 'lid', root, `<svg width="1920" height="1080"><path class="u" fill="#081722"/><path class="d" fill="#081722"/></svg>`); const up = lid.querySelector('.u'), dn = lid.querySelector('.d');
    /* confetti */
    const COL = ['#F44336', '#6B73FF', '#14B8A6', '#FFD25F']; const conf = Array.from({ length: 90 }, (_, i) => { const a = -Math.PI / 2 + (R() - .5) * 2.7, v = 900 + R() * 1500; return { x: 960 + (R() - .5) * 700, y: 520 + (R() - .5) * 60, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: 9 + R() * 17, c: COL[i % 4], w: 3 + R() * 9, p: R() * 6.28, k: i % 3, f: 1.3 + R() }; });
    const flat = F.flat(persp, P, [glow, ...cs, pill, ...qw]);
    const tPay = .42, tBlink = vo('p02').t, close = tBlink + .02, shut = close + .10, open = shut + .07, wide = open + .2, tQ = vo('p03').t, tOut = b(8) - .30;
    F.cue(tPay + .05, 'ding'); F.cue(tPay + .08, 'sparkle', { n: 7 }); F.cue(0, 'digits', { d: .48, g: 3 }); F.cue(close, 'blink'); F.cue(open, 'burst'); [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].forEach(i => F.cue(open + .03 + i * .045, 'pop', { p: i % 5, g: -8 })); F.cue(tOut, 'whip', { d: .5 });
    return t => {
      const out = seg(t, tOut, b(8), E.inC);
      set(cam, { z: key(t, [[0, -200], [.9, 0, E.outQt], [open, 40, E.ioQ], [b(8), 190, E.lin]]), rx: noise(t * .5, 1) * 2.4, ry: noise(t * .45, 2) * 4.5 - out * 34, rz: noise(t * .4, 3) * 1.1 + key(t, [[open, 0], [b(8), -2.4, E.lin]]), x: -out * 3000 });
      const burst = t > open ? t - open : 0;
      /* the salary */
      const showNum = t < open + .55;
      num.style.display = showNum ? '' : 'none'; pill.style.display = showNum ? '' : 'none';
      if (showNum) {
        set(num, { cx: -50, cy: -50, y: 26, o: 1, s: key(t, [[0, .74], [.42, .88, E.ioQ], [.86, 1, E.spring(.42, 13)]]) });
        const str = money(4200 * seg(t, 0, .47, E.ioQ)), pad = 9 - str.length; cs.forEach((c, i) => {
          c.textContent = i < pad ? '' : str[i - pad];
          if (burst) { const dx = (i - 4), e = 1 - Math.exp(-burst * 6); set(c, { x: dx * 230 * e + dx * burst * 90, y: ((i * 37) % 5 - 2) * 170 * e, z: 900 * e * (.4 + ((i * 13) % 7) / 7), rx: burst * 300 * ((i % 2) ? 1 : -1), ry: burst * 220, rz: burst * 120 * (dx || 1) / 4, o: 1 - seg(t, open + .12, open + .5, E.lin) }); } else c.style.transform = 'none';
        });
        set(pill, { cx: -50, cy: -50, y: -196, s: key(t, [[.36, .3], [.86, 1, E.spring(.5, 13)]]), o: seg(t, .36, .44, E.lin) * (1 - seg(t, open, open + .12, E.lin)) });
      }
      set(glow, { cx: -50, cy: -50, z: -300, s: key(t, [[0, .7], [.36, .75], [.9, 1.15, E.outQt], [open, 1], [b(8), 1.5]]), o: key(t, [[0, .35], [.36, .4], [.5, 1], [open, .75], [open + .6, .32]]) });
      /* confetti */
      g.clearRect(0, 0, 1920, 1080);
      const tc = t - tPay; if (tc > 0 && t < open) for (const c of conf) { const dr = 1.9, e = (1 - Math.exp(-dr * tc)) / dr; const x = c.x + c.vx * e, y = c.y + c.vy * e + 620 * tc * tc * .5 + 0; g.save(); g.translate(x, y); g.rotate(c.p + tc * c.w * .7); g.scale(1, Math.cos(tc * c.w * c.f + c.p)); g.globalAlpha = clamp(1.3 - tc * .55); g.fillStyle = c.c; g.beginPath(); if (c.k === 0) g.roundRect(-c.r, -c.r * .62, c.r * 2, c.r * 1.24, 5); else if (c.k === 1) g.arc(0, 0, c.r * .72, 0, 7); else { g.moveTo(-c.r, -c.r); g.arcTo(c.r, -c.r, c.r, c.r, c.r * 1.6); g.lineTo(c.r, c.r); g.arcTo(-c.r, c.r, -c.r, -c.r, c.r * 1.6); } g.fill(); g.restore(); }
      /* what it went on: thrown out fast, then almost still */
      for (const c of chips) { const tt = burst - c.d; if (tt <= 0) { c.n.style.display = 'none'; continue; } c.n.style.display = ''; const e = 1 - Math.exp(-c.k * tt), dr = tt * .045; const whip = out * out; const z = c.z * e + tt * 26 * c.sp; const blur = Math.min(9, z > 280 ? (z - 280) / 46 : z < -900 ? (-z - 900) / 260 : 0); set(c.n, { cx: -50, cy: -50, x: c.x * (e + dr) - whip * (500 + z) * 1.2, y: c.y * (e + dr) + tt * 16 * c.sp, z, rx: c.rx * (e + tt * .16 * c.sp), ry: c.ry * (e + tt * .2 * c.sp), rz: c.rz * (e + tt * .1), s: .5 + .5 * e, o: seg(tt, 0, .07, E.lin) }); c.n.style.transform = `translate(-50%,-50%) perspective(${P}px) ${cam.style.transform} translate(50%,50%) ${c.n.style.transform}`; c.n.box.style.filter = blur > .15 ? `blur(${blur.toFixed(2)}px)` : 'none'; }
      /* the question */
      q.style.display = t > tQ - .1 ? '' : 'none';
      set(q, { cx: -50, cy: -50, z: 60, s: key(t, [[tQ, .96], [b(8), 1.05, E.lin]]) });
      const at = [0, 1, 2, 3, 4].map(i => wt('p03', i)); qw.forEach((w, i) => { const a = at[i] - .07; w.style.display = 'inline-block'; set(w, { z: key(t, [[a, -500], [a + .4, 0, E.outQt]]), y: key(t, [[a, 60], [a + .45, 0, E.spring(.55, 11)]]), rx: key(t, [[a, -50], [a + .4, 0, E.outQt]]), o: seg(t, a, a + .12, E.lin), s: i === 4 ? key(t, [[a, .7], [a + .5, 1, E.spring(.42, 13)]]) : 1 }); });
      flat(burst > 0);
      /* a literal blink */
      const c = t < shut ? seg(t, close, shut, E.inQ) : 1 - seg(t, open, wide, E.outC); lid.style.display = c > .001 ? '' : 'none'; if (c > .001) { const bow = lerp(1500, 24, c), lift = lerp(-420, 548, c), low = lerp(1500, 532, c); up.setAttribute('d', `M-200 -50H2120V${lerp(-60, 540, Math.pow(c, .5))}Q960 ${lift - bow * .06} -200 ${lerp(-60, 540, Math.pow(c, .5))}Z`); dn.setAttribute('d', `M-200 1130H2120V${lerp(1140, 540, Math.pow(c, .5))}Q960 ${low + bow * .06} -200 ${lerp(1140, 540, Math.pow(c, .5))}Z`); }
    };
  });
})();
