/* 7. MITA Finance. Control your money. Daily. (9:16) */
(function () {
  const { b, E, seg, key, el, set, lerp, clamp, words, wt } = F;
  const css = document.createElement('style'); css.textContent = `
  .s7 .c0{position:absolute;left:540px;top:860px;width:0;height:0}
  .s7 .lock{position:absolute;width:738px;height:219px}
  .s7 .lock .m{position:absolute;left:0;top:0;width:219px;height:213px}.s7 .lock .m svg{position:absolute;inset:0;width:100%;height:100%;overflow:visible}
  .s7 .lock .wd2{position:absolute;left:277px;top:43px;width:461px;height:174px;overflow:hidden}.s7 .lock .wd2 .word{width:461px;height:174px}
  .s7 .tl{position:absolute;white-space:nowrap;text-align:center;font-size:152px;line-height:1.04;color:var(--navy)}
  .s7 .days{position:absolute;display:flex;gap:18px}.s7 .days i{display:block;width:88px;height:88px;border-radius:28px;font:800 42px/88px Manrope;font-style:normal;text-align:center}
  .s7 .in{position:absolute;white-space:nowrap;text-align:center;font:700 52px/1 Manrope;letter-spacing:-.025em;color:var(--navy)}.s7 .in>div{display:flex;align-items:center;justify-content:center;gap:24px;height:78px}.s7 .in b{font-weight:800}.s7 .in em{font:800 42px/1 Manrope;letter-spacing:-.02em;font-style:normal;background:var(--yellow);border-radius:99px;padding:16px 28px 18px}
  .s7 .leg{position:absolute;left:0;right:0;top:1418px;text-align:center;font:500 28px/1.36 Manrope;letter-spacing:-.005em;color:#4B667A}`; document.head.appendChild(css);

  F.scene('s7', b(56) - .24, 60, root => {
    const t0 = b(56), mesh = F.mesh(root, [['255,210,95', .34], ['204,251,241', .7], ['107,115,255', .12]]), bg = root.firstChild, c = el('div', 'c0', root);
    const lock = el('div', 'lock', c), m = el('div', 'm', lock), parts = Object.entries(F.MARK).map(([k, [col, d]]) => { const s = el('div', 'abs', m, `<svg viewBox="0 0 73 71" fill="none"><path fill="${col}" d="${d}"/></svg>`); s.style.width = '100%'; s.style.height = '100%'; return { k, s }; });
    const wd = el('div', 'wd2', lock, F.wordSVG()), word = wd.firstChild;
    const tl = el('div', 'tl h', c, '<div></div><div></div><div></div>'), tw = ['Control', 'your money.', 'Daily.'].flatMap((q, i) => words(tl.children[i], q)); tw[3].style.color = '#0FA393';
    const COL = [['#F44336', '#fff'], ['#6B73FF', '#fff'], ['#14B8A6', '#fff'], ['#FFD25F', '#193C57'], ['#193C57', '#fff'], ['#CCFBF1', '#193C57'], ['#CCFBF1', '#193C57']], days = el('div', 'days', c), ds = [...'MTWTFSS'].map((w, i) => { const n = el('i', '', days, w); n.style.background = COL[i][0]; n.style.color = COL[i][1]; return n; });
    const inn = el('div', 'in', c, `<div><span>MITA in <b>ChatGPT</b></span>${/launch/.test(location.search) ? '' : '<em>Coming soon</em>'}</div><div><b>mitafinance.com</b></div>`);
    const leg = el('div', 'leg', root, 'Fictional account, figures computed by MITA.<br>ChatGPT is a product of OpenAI, not of MITA.');
    const from = { M: [-900, -1300], I: [900, -1300], T: [-900, 1300], A: [900, 1300] }, tD = wt('p20', 0), tW = b(64);
    return t => {
      mesh(t); bg.style.opacity = seg(t, t0 - .20, t0 + .04, E.lin); const z = 1 + Math.max(0, t - t0) * .006;
      set(c, { s: z });
      const slide = key(t, [[t0 + .16, 1], [t0 + .66, 0, E.ioC]]);
      set(lock, { cx: -50, cy: -50, x: slide * 260, y: key(t, [[t0 + .93, -40], [t0 + 1.33, -502, E.ioC]]), s: 1.08 });
      parts.forEach((q, i) => { const a = t0 - .22 + i * .04, e = key(t, [[a, 0], [a + .42, 1, E.spring(.70, 9)]]); set(q.s, { x: from[q.k][0] * (1 - e), y: from[q.k][1] * (1 - e), o: seg(t, a, a + .05, E.lin) }); });
      const wx = seg(t, t0 + .20, t0 + .72, E.outQt); set(word, { x: (1 - wx) * -470 }); wd.style.opacity = seg(t, t0 + .20, t0 + .26, E.lin);
      set(tl, { cx: -50, cy: -50, y: -98 }); tw.forEach((w, i) => { const a = (i < 3 ? wt('p19', i) : tD) - .06; set(w, { y: key(t, [[a, 110], [a + .45, 0, E.spring(.52, 12)]]), o: seg(t, a, a + .1, E.lin), s: i === 3 ? key(t, [[a, .7], [a + .5, 1, E.spring(.42, 13)]]) : 1 }); });
      set(days, { cx: -50, cy: -50, y: 236 }); ds.forEach((n, i) => { const a = tD - .02 + i * .062; set(n, { s: key(t, [[a, 0], [a + .42, 1, E.spring(.42, 13)]]), y: -Math.abs(Math.sin(clamp((t - a) / .36) * Math.PI)) * 26 - Math.sin(clamp((t - tW - i * .06) / .34) * Math.PI) * 20 }); });
      const e = seg(t, tD + .22, tD + .66, E.outC); set(inn, { cx: -50, cy: -50, y: 412 + (1 - e) * 40, o: e }); leg.style.opacity = seg(t, tD + .38, tD + .74, E.lin);
    };
  });
})();
