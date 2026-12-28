/* 3. Right inside ChatGPT: say what you earn, get the month planned, bills and savings first (9:16) */
(function () {
  const { b, E, seg, key, el, set, noise, lerp, clamp, wt } = F;
  const css = document.createElement('style'); css.textContent = `
  .s3{z-index:3}.s3 .hold{position:absolute;left:540px;top:966px;width:0;height:0}.s3 .hold>.win{margin:-474px 0 0 -470px}
  .s3 .shadow{position:absolute;left:150px;top:126px;width:640px;height:640px;border-radius:34px;box-shadow:0 26px 70px rgba(25,60,87,.20),0 0 0 2px rgba(25,60,87,.06)}
  .s3 .bub{font-size:50px;padding:25px 42px}
  .plan{position:absolute;left:44px;top:0;width:852px}
  .plan .ttl{position:absolute;left:0;top:2px;font:800 53px/1 Manrope;letter-spacing:-.045em;color:var(--navy);white-space:nowrap}
  .plan .tag{position:absolute;right:0;top:0;height:58px;border-radius:29px;font:700 32px/58px Manrope;padding:0 26px;white-space:nowrap}
  .plan .tag.no{background:#FFF1CC;color:#7A4F00}.plan .tag.yes{background:#0B7A6E;color:#fff;display:flex;align-items:center;gap:10px}.plan .tag.yes span{width:34px;height:34px;display:block}
  .pc{position:absolute;left:0;top:0;overflow:hidden;border-radius:36px}
  .pc .in{position:absolute;left:36px;right:32px;top:30px;bottom:0;white-space:nowrap}.pc .l{font:700 40px/1 Manrope;letter-spacing:-.02em;display:flex;align-items:center;gap:14px}.pc .v{font:800 88px/1 Manrope;letter-spacing:-.055em;margin-top:8px;font-variant-numeric:tabular-nums}
  .pc .ics{display:grid;grid-template-columns:repeat(3,66px);gap:12px;position:absolute;right:0;top:0}.pc .ics span{width:66px;height:66px;border-radius:21px;padding:14px;display:block}
  .pc .lk{width:48px;height:48px;border-radius:50%;padding:11px;background:rgba(255,255,255,.22);margin:-4px 0}
  .pc .fl{position:absolute;left:36px;top:50%;font:700 38px/1 Manrope;letter-spacing:-.025em;white-space:nowrap}
  .pc .segs{position:absolute;left:0;right:4px;bottom:24px;height:26px;display:flex;gap:10px}.pc .segs i{flex:1;border-radius:11px;transform-origin:0 50%}
  .pay{position:absolute;left:0;top:0;width:852px;height:528px;border-radius:44px;background:var(--yellow);color:var(--navy);white-space:nowrap}
  .pay small{position:absolute;left:52px;top:132px;font:700 60px/1 Manrope;letter-spacing:-.03em}.pay span{position:absolute;left:44px;top:212px;font:800 163px/1 Manrope;letter-spacing:-.06em}
  .dots{position:absolute;display:flex;gap:14px}.dots i{width:20px;height:20px;border-radius:50%;background:var(--navy)}`; document.head.appendChild(css);

  const SAY = 'I make $4,200 a month. I want to save $500.';
  F.scene('s3', b(16) - .12, b(28) + .08, root => {
    const mesh = F.mesh(root), back = root.firstChild, hold = el('div', 'hold', root), W = F.window(hold), body = W.body, shadow = el('div', 'shadow', body);
    const cmp = F.composer(W.w), kb = F.keyboard(W.w), bub = F.bubble(body, SAY.replace('. ', '.<br>')), note = F.note(root);
    const plan = el('div', 'plan', body), ttl = el('div', 'ttl', plan, 'Your January plan'), no = el('div', 'tag no', plan, 'Not saved yet'), yes = el('div', 'tag yes', plan, `<span>${F.icon('check', 3)}</span>Saved`);
    const dots = el('div', 'dots', body, '<i></i><i></i><i></i>');
    const pay = el('div', 'pay', plan, '<small>Income</small><span>$4,200.00</span>');
    const ic = (n, bg, c) => `<span style="background:${bg};color:${c}">${F.icon(n, 2)}</span>`, lock = `<div class="lk">${F.icon('lock', 2.2)}</div>`;
    const mk = (bg, fg, l, v, size, more = '') => { const n = el('div', 'pc', plan, `<div class="in"><div class="l">${l}</div><div class="v" style="font-size:${size}px">${v}</div>${more}</div>`); n.style.background = bg; n.style.color = fg; return n; };
    /* first in proportion to the income, then as cards; 1904.49 + 500 + 1055 + 740.51 = 4200 */
    const V = [1904.49, 500, 1055, 740.51], sum = V.reduce((a, c) => a + c, 0), G = 12, TOP = 80; let y0 = TOP;
    const strips = V.map(v => { const h = v / sum * (528 - G * 3), r = [0, y0, 852, h]; y0 += h + G; return r; });
    const cards = [[0, TOP, 852, 206], [0, TOP + 218, 420, 222], [432, TOP + 218, 420, 222], [0, TOP + 452, 852, 76]];
    const w = 'rgba(255,255,255,.17)', SG = [1, 1, 1, 1, 1].map((_, i) => `<i style="background:${i === 4 ? '#FFD25F' : 'rgba(255,255,255,.42)'}"></i>`).join('');
    const pcs = [
      mk('#193C57', '#fff', 'Bills' + lock, '$1,904.49', 104, `<div class="ics">${['home', 'car', 'shield', 'bolt', 'phone', 'play'].map(n => ic(n, w, '#FFD25F')).join('')}</div>`),
      mk('#0FA393', '#fff', 'Savings' + lock, '$500.00', 80, `<div class="segs">${SG}</div>`),
      mk('#6B73FF', '#fff', 'Everyday', '$1,055.00', 75, `<div class="ics ev">${['basket', 'fork', 'ticket', 'bag'].map(n => ic(n, w, '#fff')).join('')}</div>`),
      mk('#EDF0F3', '#193C57', 'Not planned', '$740.51', 48)];
    const evIcs = pcs[2].querySelector('.ics'); evIcs.style.cssText = 'left:0;top:131px;right:auto;grid-template-columns:repeat(4,48px);gap:10px'; [...evIcs.children].forEach(s => { s.style.cssText += 'width:48px;height:48px;border-radius:16px;padding:10px'; });
    const last = pcs[3].firstChild; last.style.top = '18px'; last.firstChild.style.cssText = 'line-height:40px'; last.children[1].style.cssText += 'position:absolute;right:4px;top:-4px;margin:0';
    const fl = pcs.map((q, i) => el('div', 'fl', q, ['Bills', 'Savings', 'Everyday', 'Not planned'][i]));
    const lk = [0, 1].map(i => pcs[i].querySelector('.lk')), icons = [...pcs[0].querySelectorAll('.ics span')], ev = [...evIcs.children], segs = [...pcs[1].querySelectorAll('.segs i')];
    const save = F.bubble(body, 'Looks good. Save it.');
    const caps = F.caps(root, [['p06', 0, ['Right inside', 'ChatGPT.'], [1], 9.51], ['p07', 0, ['Tell it what', 'you earn.'], [4], 10.64], ['p08', 0, ['It plans', 'your month:'], [3], 11.70], ['p08', 4, ['Bills and', 'savings first.'], [3], 99]]), capBox = [...root.querySelectorAll('.cap')].pop();

    const S = F.SEND, tType = 8.86, tEnd = 10.22, tPay = 10.86, tCut = wt('p08', 1) + .04, tBills = wt('p08', 4) - .08, tSav = wt('p08', 6) - .08, tFirst = wt('p08', 7) - .02, tSave = 12.98, tYes = 13.22, base = tBills - .16;
    return t => {
      mesh(t); const late = t >= b(28) - .16; back.style.display = note.style.display = late ? 'none' : ''; const c = F.chatCam(t), sc = seg(t, tSave - .10, tSave + .22, E.ioC), out = seg(t, b(28) - .24, b(28) + .07, E.inC);
      /* the window turns a little in depth once the plan is on it */
      const tilt = seg(t, S + .5, S + 1.1, E.ioC), rx = tilt * (3.2 + noise(t * .4, 23) * 1.4), ry = tilt * (key(t, [[S + .5, -6.5], [b(28), 6, E.ioQ]]) + noise(t * .4, 24)) * (1 - out);
      hold.style.transform = `translate3d(${c.x.toFixed(3)}px,${(c.y - out * 2060).toFixed(3)}px,0) perspective(2200px) rotateX(${rx.toFixed(3)}deg) rotateY(${ry.toFixed(3)}deg) scale(${c.s.toFixed(5)})`;
      const up = seg(t, b(16) - .10, b(16) + .45, E.outQt), scr = F.chatScroll(t), grow = F.grow(t);
      set(W.w, { y: (1 - up) * 160, o: seg(t, b(16) - .12, b(16) + .12, E.lin) });
      set(shadow, { y: -grow * 66 - scr * 900, o: seg(t, b(16) + .42, b(16) + .6, E.lin) });
      caps(t); if (out) capBox.style.transform = `translate3d(0,${(350 - out * 2060).toFixed(2)}px,0)`;
      /* say it */
      const tf = Math.floor(t * 60 + 1e-4) / 60, n = Math.round(SAY.length * clamp((tf - tType) / (tEnd - tType)));
      cmp.type(SAY, t < S ? n : 0, t < tType - .02 ? (Math.floor(tf * 2.4) % 2) : t < S ? 1 : 0); cmp.grow(grow); kb.hit(n > 0 && t < tEnd + .05 ? SAY.slice(0, n) : '');
      set(cmp.send, { s: key(t, [[S - .10, 1], [S, .82, E.outQ], [S + .22, 1, E.spring(.4, 13)]]) }); cmp.send.style.background = n > 0 && t < S + .1 ? '#0d0d0d' : '#c9c9c9';
      const shut = seg(t, S + .06, S + .50, E.ioC); set(cmp.c, { y: shut * 452 }); set(kb.k, { y: shut * 420 });
      /* it becomes a message */
      const m = seg(t, S, S + .42, E.ioC); set(bub, { cx: 0, cy: 0, x: lerp(108, 896 - bub.offsetWidth, m), y: lerp(726, 126, m) - sc * 190, s: key(t, [[S, .9], [S + .5, 1, E.spring(.55, 11)]]), o: seg(t, S - .01, S + .03, E.lin) }); bub.style.transformOrigin = '100% 50%';
      dots.style.display = t > S + .3 && t < tPay + .05 ? '' : 'none'; [...dots.children].forEach((d, i) => set(d, { y: Math.sin(t * 13 - i * .9) * 9, o: .35 + .5 * Math.max(0, Math.sin(t * 13 - i * .9)) })); set(dots, { x: 48, y: 344, o: seg(t, S + .3, S + .4, E.lin) * (1 - seg(t, tPay - .07, tPay + .02, E.lin)) });
      /* the plan: the whole income, cut into its parts, then put in order */
      plan.style.display = t > tPay - .05 ? '' : 'none';
      if (t > tPay - .05) {
        set(plan, { y: 318 - sc * 190 });
        const a = seg(t, tPay, tPay + .3, E.outC), y1 = seg(t, tYes, tYes + .05, E.lin); set(ttl, { y: (1 - a) * 40, o: a }); set(no, { o: a * (1 - y1) }); set(yes, { o: y1, s: key(t, [[tYes, .5], [tYes + .45, 1, E.spring(.4, 13)]]) });
        set(pay, { y: TOP + (1 - a) * 90, s: key(t, [[tPay, .7], [tPay + .42, 1, E.spring(.5, 12)]]), o: seg(t, tPay, tPay + .08, E.lin) * (1 - seg(t, tCut + .02, tCut + .12, E.lin)) });
        pcs.forEach((q, i) => {
          const f = strips[i], d = cards[i], cut = key(t, [[tCut, 0], [tCut + .5, 1, E.spring(.45, 13)]]), k = key(t, [[base + i * .012, 0], [base + .46 + i * .012, 1, E.spring(.74, 10)]]);
          q.style.width = lerp(f[2], d[2], k).toFixed(2) + 'px'; q.style.height = lerp(f[3], d[3], k).toFixed(2) + 'px'; q.style.borderRadius = lerp(Math.min(36, f[3] * .42), i === 3 ? 30 : 36, clamp(k)).toFixed(1) + 'px';
          const jump = [tBills, tSav, 99, 99][i], j = t > jump ? Math.exp(-(t - jump) * 7) * Math.sin((t - jump) * 20) : 0, slip = (1 - clamp(k)) * Math.max(0, cut) * (i % 2 ? 1 : -1) * 13;
          set(q, { x: lerp(f[0], d[0], k) + slip, y: lerp(f[1], d[1], k) + (cut - 1) * (i - 1.5) * G - Math.abs(j) * 14, o: seg(t, tCut, tCut + .07, E.lin), s: 1 + j * .035 });
          set(fl[i], { cx: 0, cy: -50, o: seg(t, tCut + .1, tCut + .24, E.lin) * (1 - seg(t, base - .04, base + .08, E.lin)) });
          const show = seg(t, base + .16 + i * .05, base + .42 + i * .05, E.outC); set(q.firstChild, { y: (1 - show) * 34, o: show });
        });
        icons.forEach((s, i) => set(s, { s: key(t, [[tBills + .08 + i * .045, 0], [tBills + .5 + i * .045, 1, E.spring(.42, 13)]]) }));
        ev.forEach((s, i) => set(s, { s: key(t, [[tSav + .25 + i * .045, 0], [tSav + .65 + i * .045, 1, E.spring(.42, 13)]]) }));
        segs.forEach((s, i) => { s.style.opacity = t > tSav + .09 + i * .05 ? 1 : 0; s.style.transform = `scaleX(${Math.max(.001, key(t, [[tSav + .08 + i * .05, 0], [tSav + .5 + i * .05, 1, E.spring(.55, 12)]])).toFixed(4)})`; });
        lk.forEach((s, i) => set(s, { s: key(t, [[tFirst + i * .05, 0], [tFirst + .4 + i * .05, 1, E.spring(.38, 14)]]) }));
      }
      set(save, { cx: 0, cy: 0, x: 896 - save.offsetWidth, y: 762, s: key(t, [[tSave, .4], [tSave + .36, 1, E.spring(.5, 13)]]), o: seg(t, tSave, tSave + .06, E.lin) }); save.style.transformOrigin = '100% 100%';
      set(note, { o: .74 * seg(t, b(16) + .5, b(16) + .8, E.lin) });
    };
  });
})();
