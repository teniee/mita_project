/* 7. MITA Finance. Control your money. Daily. */
(function () {
  const { b, E, seg, key, el, set, noise, lerp, clamp, words, wt } = F;
  const css = document.createElement('style'); css.textContent = `
  .s7 .c0{position:absolute;left:960px;top:540px;width:0;height:0}
  .s7 .lock{position:absolute;width:738px;height:219px}
  .s7 .lock .m{position:absolute;left:0;top:0;width:219px;height:213px}.s7 .lock .m svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
  .s7 .lock .wd2{position:absolute;left:277px;top:43px;width:461px;height:174px;overflow:hidden}.s7 .lock .wd2 .word{width:461px;height:174px}
  .s7 .tl{position:absolute;white-space:nowrap;font-size:132px;color:var(--navy)}
  .s7 .days{position:absolute;display:flex;gap:16px}.s7 .days i{display:block;width:62px;height:62px;border-radius:20px;font:800 30px/62px Manrope;font-style:normal;text-align:center}
  .s7 .in{position:absolute;white-space:nowrap;display:flex;align-items:center;gap:26px;font:700 46px/1 Manrope;letter-spacing:-.025em;color:var(--navy)}.s7 .in b{font-weight:800}.s7 .in em{font:800 38px/1 Manrope;letter-spacing:-.02em;font-style:normal;background:var(--yellow);border-radius:99px;padding:14px 26px 15px;margin-left:-4px}.s7 .in s{width:10px;height:10px;border-radius:50%;background:var(--teal);display:block}
  .s7 .leg{position:absolute;left:0;right:0;bottom:30px;text-align:center;font:500 25px/1 Manrope;letter-spacing:-.005em;color:#4B667A}`; document.head.appendChild(css);

  F.scene('s7', b(56) - .24, 60, root => {
    const t0 = b(56), mesh = F.mesh(root, [['255,210,95', .34], ['204,251,241', .7], ['107,115,255', .12]]), bg = root.firstChild, c = el('div', 'c0', root);
    const lock = el('div', 'lock', c), m = el('div', 'm', lock), parts = Object.entries(F.MARK).map(([k, [col, d]]) => { const s = el('div', 'abs', m, `<svg viewBox="0 0 73 71" fill="none"><path fill="${col}" d="${d}"/></svg>`); s.style.width = '100%'; s.style.height = '100%'; return { k, s }; });
    const wd = el('div', 'wd2', lock, F.wordSVG()), word = wd.firstChild;
    const tl = el('div', 'tl h', c), tw = words(tl, 'Control your money. Daily.'); tw[3].style.color = '#0FA393';
    const COL = [['#F44336', '#fff'], ['#6B73FF', '#fff'], ['#14B8A6', '#fff'], ['#FFD25F', '#193C57'], ['#193C57', '#fff'], ['#CCFBF1', '#193C57'], ['#CCFBF1', '#193C57']], days = el('div', 'days', c), ds = [...'MTWTFSS'].map((w, i) => { const n = el('i', '', days, w); n.style.background = COL[i][0]; n.style.color = COL[i][1]; return n; });
    const inn = el('div', 'in', c, `<span>MITA in <b>ChatGPT</b></span>${/launch/.test(location.search) ? '' : '<em>Coming soon</em>'}<s></s><b>mitafinance.com</b>`);
    const leg = el('div', 'leg', root, 'Fictional account, figures computed by MITA. ChatGPT is a product of OpenAI, not of MITA.');
    const from = { M: [-1300, -760], I: [1300, -760], T: [-1300, 760], A: [1300, 760] }, tD = wt('p20', 0);
    F.cue(t0, 'logo'); [0, 1, 2, 3].forEach(i => F.cue(t0 + .10 + i * .05, 'tick', { p: i * 2 })); [0, 1, 2, 3, 4, 5, 6].forEach(i => F.cue(tD - .02 + i * .062, 'tick', { p: i, g: 2 })); F.cue(tD + .36, 'chime', { g: 1 }); const tW = b(64); [0, 1, 2, 3, 4, 5, 6].forEach(i => F.cue(tW + i * .06, 'tick', { p: i, g: -5 }));
    return t => {
      mesh(t); bg.style.opacity = seg(t, t0 - .20, t0 + .04, E.lin); const z = 1 + Math.max(0, t - t0) * .009;
      set(c, { s: z });
      const slide = key(t, [[t0 + .16, 1], [t0 + .66, 0, E.ioC]]);
      set(lock, { cx: -50, cy: -50, x: slide * 260, y: key(t, [[t0 + .93, -30], [t0 + 1.33, -200, E.ioC]]) });
      parts.forEach((q, i) => { const a = t0 - .22 + i * .04, e = key(t, [[a, 0], [a + .42, 1, E.spring(.70, 9)]]); set(q.s, { x: from[q.k][0] * (1 - e), y: from[q.k][1] * (1 - e), o: seg(t, a, a + .05, E.lin) }); });
      const wx = seg(t, t0 + .20, t0 + .72, E.outQt); set(word, { x: (1 - wx) * -470 }); wd.style.opacity = seg(t, t0 + .20, t0 + .26, E.lin);
      set(tl, { cx: -50, cy: -50, y: 48 }); tw.forEach((w, i) => { const a = (i < 3 ? wt('p19', i) : tD) - .06; set(w, { y: key(t, [[a, 110], [a + .45, 0, E.spring(.52, 12)]]), o: seg(t, a, a + .1, E.lin), s: i === 3 ? key(t, [[a, .7], [a + .5, 1, E.spring(.42, 13)]]) : 1 }); });
      set(days, { cx: -50, cy: -50, y: 196 }); ds.forEach((n, i) => { const a = tD - .02 + i * .062; set(n, { s: key(t, [[a, 0], [a + .42, 1, E.spring(.42, 13)]]), y: -Math.abs(Math.sin(clamp((t - a) / .36) * Math.PI)) * 20 - Math.sin(clamp((t - tW - i * .06) / .34) * Math.PI) * 15 }); });
      const e = seg(t, tD + .22, tD + .66, E.outC); set(inn, { cx: -50, cy: -50, y: 338 + (1 - e) * 40, o: e }); leg.style.opacity = seg(t, tD + .38, tD + .74, E.lin);
    };
  });
})();
