/* 9:16: what differs from the wide film. A narrower chat window, a composer that grows to two lines, the calendar in its phone layout, and the spoken phrases as captions.
   TikTok and Instagram cover the top 220 px, the part below 1500 px and a strip on the right with their own controls, so nothing that must be read goes there. */
(function () {
  const { b, E, seg, key, el, set, noise } = F;
  const css = document.createElement('style'); css.textContent = `
  .mesh i{width:1300px;height:1300px}
  .win{width:940px;height:1400px;border-radius:52px}.win .bar{padding:0 40px}.win .bar .nm{font-size:40px}.appchip{padding:12px 26px 12px 16px;font-size:31px}
  .composer{left:44px;bottom:488px;width:852px;height:124px}.composer .plus{left:36px;top:auto;bottom:39px}
  .composer .txt{left:106px;top:29px;font:500 54px/66px Inter;letter-spacing:-.026em}.composer .txt.l2{top:95px}
  .composer .caret{top:33px;width:5px;height:58px}.composer .send{top:auto;bottom:16px;right:18px;width:88px;height:88px;padding:23px}
  .bub{font-size:52px;line-height:1.17;padding:27px 42px;border-radius:46px}
  .kb{position:absolute;left:0;right:0;bottom:0;height:392px;padding:16px 14px 0;background:#ECEEF1;border-top:2px solid #DFE2E6;z-index:7}.kb div{display:flex;justify-content:center;gap:10px;margin-bottom:12px}
  .kb i{width:82px;height:82px;border-radius:15px;background:#fff;box-shadow:0 3px 0 #C8CDD5;font:500 41px/78px Inter;font-style:normal;color:#22303b;text-align:center;flex:none}.kb i.g{background:#D3D8DF;font-size:31px}.kb i svg{width:38px;height:38px;margin-top:21px}
  .note{top:1456px;bottom:auto;font-size:24px}
  .cap{position:absolute;left:540px;width:0;height:0;z-index:40}.cap>.h{position:absolute;text-align:center;white-space:nowrap;font-size:118px;line-height:1.02;color:var(--navy)}`; document.head.appendChild(css);

  F.mesh = (parent, tint = [['255,210,95', .42], ['204,251,241', .75], ['107,115,255', .16]]) => {
    const m = el('div', 'mesh', parent); const is = tint.map(([c, a]) => { const i = el('i', '', m); i.style.background = `radial-gradient(closest-side,rgba(${c},${a}),rgba(${c},0))`; return i; });
    const P0 = [[900, 330], [60, 1130], [760, 1720]];
    return t => is.forEach((i, k) => set(i, { cx: -50, cy: -50, x: P0[k][0] + noise(t * .22, k) * 170, y: P0[k][1] + noise(t * .2, k + 4) * 220, s: 1 + noise(t * .18, k + 8) * .16 }));
  };
  /* two sentences, one per line: the field grows by a line when the second one starts */
  F.composer = parent => {
    const c = el('div', 'composer', parent, `<div class="plus">${F.icon('plus', 1.9)}</div><div class="txt"></div><div class="txt l2"></div><div class="caret"></div><div class="send">${F.icon('up', 2.6)}</div>`);
    const [l1, l2] = c.querySelectorAll('.txt'), caret = c.querySelector('.caret'), send = c.querySelector('.send'); let last = null, w = 0, low = 0;
    return { c, send, grow: k => { c.style.height = (124 + 66 * k).toFixed(2) + 'px'; }, type(s, n, on = 1) { if (n !== last) { const cut = s.indexOf('. ') + 1; l1.textContent = n ? s.slice(0, Math.min(n, cut)) : 'Ask anything'; l1.classList.toggle('ph', !n); l2.textContent = n > cut + 1 ? s.slice(cut + 1, n) : ''; low = n > cut ? 1 : 0; w = !n ? 0 : low ? l2.offsetWidth : l1.offsetWidth; last = n; } caret.style.left = (106 + w + 4) + 'px'; caret.style.top = 33 + low * 66 + 'px'; caret.style.opacity = on; } };
  };

  /* a plain on-screen keyboard: hit(text so far) lights the keys of the last characters */
  F.keyboard = parent => {
    const k = el('div', 'kb', parent), row = (s, a = '', z = '') => el('div', '', k, a + [...s].map(c => `<i data-c="${c}">${c}</i>`).join('') + z), svg = d => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;
    row('qwertyuiop'); row('asdfghjkl'); row('zxcvbnm', `<i class="g" style="width:118px">${svg('M12 4l8 8h-4v7H8v-7H4z')}</i>`, `<i class="g" style="width:118px">${svg('M9 5h11v14H9l-6-7zM12 9.5l5 5M17 9.5l-5 5')}</i>`); el('div', '', k, '<i class="g" data-c="1" style="width:172px">123</i><i data-c=" " style="width:512px"></i><i class="g" style="width:194px">return</i>');
    const all = [...k.querySelectorAll('i')], of = c => all.find(n => n.dataset.c === c.toLowerCase()) || all.find(n => n.dataset.c === '1');
    return { k, hit(s) { const h = new Map(); [...s.slice(-3)].forEach((c, i, q) => { const n = of(c); h.set(n, Math.max(h.get(n) || 0, [1, .5, .2][q.length - 1 - i])); }); all.forEach(n => { const v = h.get(n) || 0; n.style.transform = v ? `translateY(${(-9 * v).toFixed(1)}px) scale(${(1 + .13 * v).toFixed(3)})` : ''; n.style.background = v ? `color-mix(in srgb, #193C57 ${v * 100}%, ${n.className ? '#D3D8DF' : '#fff'})` : ''; n.style.color = v > .4 ? '#fff' : ''; }); } };
  };
  /* a spoken phrase as big type, word by word with the voice: [phrase, its first word, lines, the words in teal, when it goes, y] */
  F.caps = (parent, list) => {
    const cs = list.map(([id, from, lines, hot, out, y = 350, x = 0, k = 1]) => { const c = el('div', 'cap', parent), h = el('div', 'h', c, lines.map(() => '<div></div>').join('')), w = lines.flatMap((q, i) => F.words(h.children[i], q)); hot.forEach(i => w[i].style.color = '#0FA393'); return { c, h, w, at: w.map((_, i) => F.wt(id, from + i) - .07), out, y, x, k }; });
    return t => cs.forEach(q => {
      const on = t > q.at[0] - .02 && t < q.out + .16; q.c.style.display = on ? '' : 'none'; if (!on) return;
      const g = seg(t, q.out, q.out + .16, E.inQ); set(q.c, { x: q.x, y: q.y - g * 90, o: 1 - g }); set(q.h, { cx: -50, cy: -50, s: q.k });
      q.w.forEach((n, i) => { const a = q.at[i]; set(n, { y: key(t, [[a, 46], [a + .42, 0, E.spring(.55, 12)]]), s: key(t, [[a, .82], [a + .42, 1, E.spring(.6, 11)]]), o: seg(t, a, a + .09, E.lin) }); });
    });
  };

  /* the middle of the chat window, the camera over it, and the second line of the composer */
  F.WY = 966; const S = F.SEND;
  F.chatCam = t => ({ s: key(t, [[b(16) + .55, 1], [9.35, 1.02, E.ioC], [S, 1.034, E.lin], [S + .5, 1, E.ioC], [b(28), 1.018, E.lin]]), x: noise(t * .35, 21) * 6, y: noise(t * .33, 22) * 5 });
  F.grow = t => seg(t, 9.41, 9.57, E.ioC) * (1 - seg(t, S, S + .16, E.ioC));

  /* the calendar card of the phone layout alone; every day of it can move in depth */
  F.cal3d = (parent, k, z = 3) => {
    const w = F.widget(parent, k, z), card = w.$('.card.calendar');
    for (let n = card; !n.classList.contains('wbody'); n = n.parentNode) [...n.parentNode.children].forEach(q => { if (q !== n) q.style.setProperty('display', 'none', 'important'); });
    const st = document.createElement('style');
    st.textContent = `.wbody,.app,.full,.board,.col,.card.calendar,.grid{transform-style:preserve-3d!important;overflow:visible!important;contain:none!important;margin:0!important}
      .app,.full{padding:0!important;max-width:none!important;background:none!important;border:0!important}
      .wbody{background:none!important;width:366px!important}.board,.col{display:block!important;width:366px!important}
      .card.calendar{padding:18px 14px 16px!important;border:1px solid #E9E6DF!important;box-shadow:none!important;border-radius:28px!important}
      .cell{overflow:hidden!important}.calfoot{visibility:hidden!important}#day-2027-01-01 .amt{font-size:12px!important;letter-spacing:-.04em!important}`;
    w.sh.appendChild(st); w.host.style.width = 366 * z + 'px'; w.host.style.transformStyle = 'preserve-3d'; w.card = card; return w;
  };
})();
