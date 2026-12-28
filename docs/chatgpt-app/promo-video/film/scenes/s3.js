/* 3. Right inside ChatGPT: say what you earn, get the month planned, bills and savings first */
(function () {
  const { b, E, seg, key, el, set, noise, lerp, clamp, vo, wt } = F;
  const css = document.createElement('style'); css.textContent = `
  .s3 .hold{position:absolute;left:960px;top:540px;width:0;height:0}.s3 .hold>.win{margin:-450px 0 0 -750px}
  .s3 .shadow{position:absolute;left:270px;top:144px;width:960px;height:540px;border-radius:34px;box-shadow:0 26px 70px rgba(25,60,87,.20),0 0 0 2px rgba(25,60,87,.06)}
  .plan{position:absolute;left:100px;top:0;width:1300px}
  .plan .ttl{position:absolute;left:0;top:0;font:800 60px/1 Manrope;letter-spacing:-.045em;color:var(--navy);white-space:nowrap}
  .plan .tag{position:absolute;right:0;top:0;height:62px;border-radius:31px;font:700 33px/62px Manrope;padding:0 28px;white-space:nowrap}
  .plan .tag.no{background:#FFF1CC;color:#7A4F00}.plan .tag.yes{background:#0B7A6E;color:#fff;display:flex;align-items:center;gap:10px}.plan .tag.yes span{width:36px;height:36px;display:block}
  .pc{position:absolute;left:0;top:0;overflow:hidden;border-radius:38px}
  .pc .in{position:absolute;left:36px;top:32px;white-space:nowrap}.pc .l{font:700 40px/1 Manrope;letter-spacing:-.02em}.pc .v{font:800 88px/1 Manrope;letter-spacing:-.055em;margin-top:16px;font-variant-numeric:tabular-nums}
  .pc .ics{display:flex;gap:16px;margin-top:40px}.pc .ics span{width:72px;height:72px;border-radius:22px;padding:16px;display:block}
  .pc .lk{position:absolute;right:28px;top:22px;width:60px;height:60px;border-radius:50%;padding:14px;background:rgba(255,255,255,.2)}
  .pc .fl{position:absolute;left:20px;bottom:24px;font:700 30px/1 Manrope;letter-spacing:-.03em;white-space:nowrap}
  .pay{position:absolute;left:0;top:0;border-radius:44px;background:var(--yellow);color:var(--navy);display:flex;align-items:center;justify-content:space-between;padding:0 52px;font:800 104px/1 Manrope;letter-spacing:-.055em;white-space:nowrap}
  .pay small{font:700 46px/1 Manrope;letter-spacing:-.02em}
  .dots{position:absolute;display:flex;gap:14px}.dots i{width:20px;height:20px;border-radius:50%;background:var(--navy)}`; css.textContent += '.s3{z-index:3}'; document.head.appendChild(css);

  const SAY = 'I make $4,200 a month. I want to save $500.';
  F.scene('s3', b(16) - .12, b(28) + .08, root => {
    const mesh = F.mesh(root), back = root.firstChild, hold = el('div', 'hold', root), W = F.window(hold), body = W.body, shadow = el('div', 'shadow', body);
    const cmp = F.composer(W.w), bub = F.bubble(body, SAY), note = F.note(root);
    const plan = el('div', 'plan', body), ttl = el('div', 'ttl', plan, 'Your January plan'), no = el('div', 'tag no', plan, 'Not saved yet'), yes = el('div', 'tag yes', plan, `<span>${F.icon('check', 3)}</span>Saved`);
    const dots = el('div', 'dots', body, '<i></i><i></i><i></i>');
    const pay = el('div', 'pay', plan, '<small>Income</small><span>$4,200.00</span>');
    const ic = (n, bg, c) => `<span style="background:${bg};color:${c}">${F.icon(n, 2)}</span>`;
    const mk = (bg, fg, l, v, size, icons) => { const n = el('div', 'pc', plan, `<div class="in"><div class="l">${l}</div><div class="v" style="font-size:${size}px">${v}</div>${icons ? `<div class="ics">${icons}</div>` : ''}</div>`); n.style.background = bg; n.style.color = fg; return n; };
    /* first in proportion to the income, then as cards; 1904.49 + 500 + 1055 + 740.51 = 4200 */
    const V = [1904.49, 500, 1055, 740.51], sum = V.reduce((a, c) => a + c, 0), G = 14; let x0 = 0;
    const flat = V.map(v => { const w = v / sum * (1300 - G * 3), r = [x0, 118, w, 176]; x0 += w + G; return r; });
    const cards = [[0, 118, 590, 440], [614, 118, 331, 440], [969, 118, 331, 262], [969, 404, 331, 154]];
    const w = 'rgba(255,255,255,.17)';
    const pcs = [
      mk('#193C57', '#fff', 'Bills', '$1,904.49', 108, ['home', 'car', 'shield', 'bolt', 'phone', 'play'].map(n => ic(n, w, '#FFD25F')).join('')),
      mk('#0FA393', '#fff', 'Savings', '$500.00', 65),
      mk('#6B73FF', '#fff', 'Everyday', '$1,055.00', 55),
      mk('#EDF0F3', '#193C57', 'Not planned', '$740.51', 50)];
    const evIcs = el('div', 'ics', pcs[2].firstChild, ['basket', 'fork', 'ticket', 'bag'].map(n => ic(n, w, '#fff')).join('')); evIcs.style.cssText = 'gap:10px;margin-top:24px'; [...evIcs.children].forEach(s => { s.style.cssText += 'width:57px;height:57px;border-radius:18px;padding:12px'; });
    pcs[3].firstChild.style.top = '28px'; pcs[3].firstChild.children[1].style.marginTop = '10px';
    const coin = el('div', '', pcs[1]); coin.style.cssText = 'position:absolute;left:36px;right:36px;bottom:36px;height:206px';
    const bars = [.28, .42, .58, .78, 1].map((h, i) => { const s = el('i', '', coin); s.style.cssText = `position:absolute;bottom:0;left:${i * 54}px;width:42px;height:${h * 206}px;border-radius:14px;background:${i === 4 ? '#FFD25F' : 'rgba(255,255,255,.38)'};transform-origin:50% 100%`; return s; });
    const fl = pcs.map((q, i) => el('div', 'fl', q, ['Bills', 'Savings', 'Everyday', 'Not planned'][i]));
    const lk = [0, 1].map(i => el('div', 'lk', pcs[i], F.icon('lock', 2.2)));
    const icons = [...pcs[0].querySelectorAll('.ics span')], ev = [...evIcs.children];
    const save = F.bubble(body, 'Looks good. Save it.');

    const S = F.SEND, tType = 8.86, tEnd = 10.22, tPay = 10.86, tCut = wt('p08', 1) + .04, tBills = wt('p08', 4) - .08, tSav = wt('p08', 6) - .08, tFirst = wt('p08', 7) - .02, tSave = 12.98, tYes = 13.22, base = tBills - .16;
    for (let i = 0; i < SAY.length; i += 2) F.cue(tType + (tEnd - tType) * i / SAY.length, 'key', { p: i % 7 });
    F.cue(S, 'send'); F.cue(tPay, 'pop', { p: 1 }); F.cue(tCut, 'slice'); F.cue(tBills, 'pop', { p: 0, g: 2 });
    [0, 1, 2, 3, 4, 5].forEach(i => F.cue(tBills + .1 + i * .045, 'tick', { p: i })); F.cue(tSav, 'pop', { p: 3, g: 2 });
    [0, 1, 2, 3, 4].forEach(i => F.cue(tSav + .12 + i * .05, 'tick', { p: i + 2 })); F.cue(tFirst, 'lock'); F.cue(tSave, 'send', { g: -4 }); F.cue(tYes, 'ding', { g: -2 }); F.cue(b(28) - .2, 'whip', { d: .45, g: -3 });
    return t => {
      mesh(t); const late = t >= b(28) - .16; back.style.display = note.style.display = late ? 'none' : ''; const c = F.chatCam(t), sc = seg(t, tSave - .10, tSave + .22, E.ioC); set(hold, { x: c.x, y: c.y, s: c.s });
      const up = seg(t, b(16) - .10, b(16) + .45, E.outQt), scr = F.chatScroll(t);
      set(W.w, { y: (1 - up) * 160, o: seg(t, b(16) - .12, b(16) + .12, E.lin) });
      set(shadow, { y: -scr * 900, o: seg(t, b(16) + .42, b(16) + .6, E.lin) });
      /* say it */
      const tf = Math.floor(t * 60 + 1e-4) / 60, n = Math.round(SAY.length * clamp((tf - tType) / (tEnd - tType)));
      cmp.type(SAY, t < S ? n : 0, t < tType - .02 ? (Math.floor(tf * 2.4) % 2) : t < S ? 1 : 0);
      set(cmp.send, { s: key(t, [[S - .10, 1], [S, .82, E.outQ], [S + .22, 1, E.spring(.4, 13)]]) }); cmp.send.style.background = n > 0 && t < S + .1 ? '#0d0d0d' : '#c9c9c9';
      set(cmp.c, { y: seg(t, S + .10, S + .52, E.inC) * 260 });
      /* it becomes a message */
      const m = seg(t, S, S + .42, E.ioC); set(bub, { cx: 0, cy: 0, x: lerp(208, 1400 - bub.offsetWidth, m), y: lerp(742, 136, m) - sc * 130, s: key(t, [[S, .86], [S + .5, 1, E.spring(.55, 11)]]), o: seg(t, S - .01, S + .03, E.lin) }); bub.style.transformOrigin = '100% 50%';
      dots.style.display = t > S + .3 && t < tPay + .05 ? '' : 'none'; [...dots.children].forEach((d, i) => set(d, { y: Math.sin(t * 13 - i * .9) * 9, o: .35 + .5 * Math.max(0, Math.sin(t * 13 - i * .9)) })); set(dots, { x: 104, y: 330, o: seg(t, S + .3, S + .4, E.lin) * (1 - seg(t, tPay - .07, tPay + .02, E.lin)) });
      /* the plan */
      plan.style.display = t > tPay - .05 ? '' : 'none';
      if (t > tPay - .05) {
        set(plan, { y: 296 - sc * 130 });
        const a = seg(t, tPay, tPay + .3, E.outC), y1 = seg(t, tYes, tYes + .05, E.lin); set(ttl, { y: (1 - a) * 40, o: a }); set(no, { o: a * (1 - y1) }); set(yes, { o: y1, s: key(t, [[tYes, .5], [tYes + .45, 1, E.spring(.4, 13)]]) });
        pay.style.width = '1300px'; pay.style.height = '176px'; set(pay, { y: 118 + (1 - a) * 60, s: key(t, [[tPay, .7], [tPay + .42, 1, E.spring(.5, 12)]]), o: seg(t, tPay, tPay + .08, E.lin) * (1 - seg(t, tCut + .02, tCut + .12, E.lin)) });
        pcs.forEach((q, i) => {
          const f = flat[i], d = cards[i], cut = key(t, [[tCut, 0], [tCut + .5, 1, E.spring(.45, 13)]]), k = key(t, [[base + i * .012, 0], [base + .46 + i * .012, 1, E.spring(.74, 10)]]);
          q.style.width = lerp(f[2], d[2], k).toFixed(2) + 'px'; q.style.height = lerp(f[3], d[3], k).toFixed(2) + 'px';
          const jump = [tBills, tSav, 99, 99][i], j = t > jump ? Math.exp(-(t - jump) * 7) * Math.sin((t - jump) * 20) : 0;
          set(q, { x: lerp(f[0], d[0], k) + (cut - 1) * (i - 1.5) * G, y: lerp(f[1], d[1], k) - Math.abs(j) * 14, o: seg(t, tCut, tCut + .07, E.lin), s: 1 + j * .035 });
          fl[i].style.opacity = (seg(t, tCut + .1, tCut + .24, E.lin) * (1 - seg(t, base - .04, base + .08, E.lin))).toFixed(3);
          const show = seg(t, base + .16 + i * .05, base + .42 + i * .05, E.outC); set(q.firstChild, { y: (1 - show) * 34, o: show });
        });
        icons.forEach((s, i) => set(s, { s: key(t, [[tBills + .08 + i * .045, 0], [tBills + .5 + i * .045, 1, E.spring(.42, 13)]]) }));
        ev.forEach((s, i) => set(s, { s: key(t, [[tSav + .25 + i * .045, 0], [tSav + .65 + i * .045, 1, E.spring(.42, 13)]]) }));
        bars.forEach((s, i) => { s.style.opacity = t > tSav + .09 + i * .05 ? 1 : 0; s.style.transform = `scaleY(${Math.max(.001, key(t, [[tSav + .08 + i * .05, 0], [tSav + .5 + i * .05, 1, E.spring(.5, 12)]])).toFixed(4)})`; });
        lk.forEach((s, i) => set(s, { s: key(t, [[tFirst + i * .05, 0], [tFirst + .4 + i * .05, 1, E.spring(.38, 14)]]) }));
      }
      set(save, { cx: 0, cy: 0, x: 1400 - save.offsetWidth, y: 752, s: key(t, [[tSave, .4], [tSave + .36, 1, E.spring(.5, 13)]]), o: seg(t, tSave, tSave + .06, E.lin) }); save.style.transformOrigin = '100% 100%';
      set(note, { o: .74 * seg(t, b(16) + .5, b(16) + .8, E.lin) });
      /* leave upwards, fast */
      const out = seg(t, b(28) - .24, b(28) + .07, E.inC); if (out) set(hold, { x: c.x, y: c.y - out * 1240, s: c.s });
    };
  });
})();
