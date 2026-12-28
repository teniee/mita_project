/* shared parts: the stylised chat window, bubbles, the real MITA calendar component */
(function () {
  const { b, E, seg, key, el, set, noise, lerp, clamp } = F;
  const css = document.createElement('style'); css.textContent = `
  .mesh{position:absolute;inset:0;background:#FFF9F0;overflow:hidden}.mesh i{position:absolute;border-radius:50%;width:1400px;height:1400px;left:0;top:0}
  .win{position:absolute;left:0;top:0;width:1500px;height:900px;border-radius:46px;background:#fff;box-shadow:0 2px 0 rgba(25,60,87,.05),0 60px 130px rgba(25,60,87,.20),0 12px 34px rgba(25,60,87,.08);overflow:hidden;font-family:Inter;color:#0d0d0d}
  .win .bar{position:absolute;left:0;right:0;top:0;height:104px;display:flex;align-items:center;justify-content:space-between;padding:0 44px;background:#fff;border-bottom:2px solid #F0EEE9;z-index:5}
  .win .bar .nm{font:600 38px/1 Inter;letter-spacing:-.02em;display:flex;align-items:center;gap:8px}.win .bar .nm span{width:34px;height:34px;color:#8b8b8b;display:block}
  .appchip{display:flex;align-items:center;gap:16px;border:2px solid #E9E6DF;border-radius:99px;padding:12px 28px 12px 18px;font:700 30px/1 Manrope;color:var(--navy);background:#fff}.appchip .mark{width:38px;height:37px}
  .composer{position:absolute;left:100px;bottom:44px;width:1300px;height:124px;border-radius:62px;background:#fff;border:2px solid #E2DED6;box-shadow:0 14px 40px rgba(25,60,87,.10);z-index:6}
  .composer .plus{position:absolute;left:34px;top:38px;width:46px;height:46px;color:#5d5d5d}
  .composer .txt{position:absolute;left:108px;top:0;line-height:120px;font:500 46px/120px Inter;letter-spacing:-.022em;white-space:pre;color:#0d0d0d}
  .composer .ph{color:#9a9a9a}.composer .caret{position:absolute;top:33px;width:4px;height:56px;border-radius:2px;background:var(--purple)}
  .composer .send{position:absolute;right:20px;top:18px;width:84px;height:84px;border-radius:50%;background:#0d0d0d;color:#fff;padding:22px}
  .bub{position:absolute;white-space:nowrap;background:#EDF0F3;border-radius:42px;padding:30px 44px;font:500 50px/1.14 Inter;letter-spacing:-.024em;color:#0d0d0d}
  .note{position:absolute;left:0;right:0;bottom:24px;text-align:center;font:400 22px/1 "Space Mono";letter-spacing:-.01em;color:#193C57;z-index:60}.note span{display:inline-block;padding:9px 22px;border-radius:99px;background:rgba(255,249,240,.95)}
  .soft{position:absolute;padding:130px}.soft>*{position:relative!important}`; document.head.appendChild(css);

  /* a calm moving background out of brand tints */
  F.mesh = (parent, tint = [['255,210,95', .42], ['204,251,241', .75], ['107,115,255', .16]]) => {
    const m = el('div', 'mesh', parent); const is = tint.map(([c, a]) => { const i = el('i', '', m); i.style.background = `radial-gradient(closest-side,rgba(${c},${a}),rgba(${c},0))`; return i; });
    const P0 = [[1500, 160], [260, 900], [1080, 1060]];
    return t => is.forEach((i, k) => set(i, { cx: -50, cy: -50, x: P0[k][0] + noise(t * .22, k) * 220, y: P0[k][1] + noise(t * .2, k + 4) * 170, s: 1 + noise(t * .18, k + 8) * .16 }));
  };
  F.window = parent => { const w = el('div', 'win', parent); const body = el('div', 'fill', w); el('div', 'bar', w, `<div class="nm">ChatGPT<span>${F.icon('chev', 2.2)}</span></div><div class="appchip">${F.markSVG()}MITA Finance</div>`); return { w, body }; };
  F.composer = parent => {
    const c = el('div', 'composer', parent, `<div class="plus">${F.icon('plus', 1.9)}</div><div class="txt"></div><div class="caret"></div><div class="send">${F.icon('up', 2.6)}</div>`);
    const txt = c.querySelector('.txt'), caret = c.querySelector('.caret'), send = c.querySelector('.send'); let last = null, w = 0;
    return { c, send, type(s, n, on = 1) { const show = s.slice(0, n), k = n ? show : '\u0000'; if (k !== last) { txt.textContent = n ? show : 'Ask anything'; txt.classList.toggle('ph', !n); w = n ? txt.offsetWidth : 0; last = k; } caret.style.left = (108 + w + 4) + 'px'; caret.style.opacity = on; } };
  };
  F.note = (parent, text = 'Simulated chat · fictional account · figures computed by MITA') => el('div', 'note', parent, `<span>${text}</span>`);
  F.PAD = 130; F.soft = (parent, cls, html) => { const n = el('div', 'soft', parent); n.box = el('div', cls, n, html); return n; };
  /* The browser cuts planes that cross in one 3D space and sometimes loses a piece of them. F.flat gives every leaf its whole matrix, camera included, and stacks the leaves by their depth within their group, so there is nothing to cut; equal depth keeps the order of the scene.
     Call it at the end of a scene's build, while nothing has moved yet; call what it returns after every update. */
  F.flat = (persp, P, leaves) => {
    const R0 = persp.getBoundingClientRect(), T = (x, y) => new DOMMatrix().translate(x, y, 0), box = new Map(), holders = new Set();
    const measure = n => { if (!box.has(n)) { const r = n.getBoundingClientRect(); box.set(n, { x: r.left - R0.left + r.width / 2, y: r.top - R0.top + r.height / 2, w: r.width, h: r.height }); } };
    const items = leaves.map(n => { const up = []; for (let k = n.parentElement; k !== persp; k = k.parentElement) up.unshift(k); [n, ...up].forEach(measure); up.forEach(k => holders.add(k)); if (getComputedStyle(n).position === 'static') n.style.position = 'relative'; return { n, up, group: up.filter(k => !k.classList.contains('wm')).pop() }; });
    const eye = T(F.CX, F.CY).multiply(new DOMMatrix([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, -1 / P, 0, 0, 0, 1])).multiply(T(-F.CX, -F.CY));
    const own = n => { const s = n.style.transform, q = box.get(n); return !s || s === 'none' ? new DOMMatrix() : T(q.x, q.y).multiply(new DOMMatrix(s.replace(/translate\((-?[\d.]+)%, ?(-?[\d.]+)%\)/g, (_, a, b) => `translate(${q.w * a / 100}px, ${q.h * b / 100}px)`))).multiply(T(-q.x, -q.y)); };
    let on = false;
    return (active = true) => {
      if (active !== on) { on = active; persp.style.perspective = on ? 'none' : ''; persp.style.isolation = on ? 'isolate' : ''; holders.forEach(k => k.style.transformStyle = on ? 'flat' : ''); }
      if (!on) return;
      const memo = new Map(), get = k => { if (!memo.has(k)) memo.set(k, own(k)); return memo.get(k); };
      const out = items.map(({ n, up, group }, i) => { const q = box.get(n), g = box.get(group), o = own(n), u = up.reduce((m, k) => m.multiply(get(k)), new DOMMatrix()), w = u.multiply(o); return { n, i, z: u.transformPoint(new DOMPoint(g.x, g.y, o.transformPoint(new DOMPoint(q.x, q.y, 0)).z)).z, m: T(-q.x, -q.y).multiply(eye).multiply(w).multiply(T(q.x, q.y)) }; });
      holders.forEach(k => k.style.transform = 'none');
      out.sort((a, b) => a.z - b.z || a.i - b.i).forEach((o, k) => { o.n.style.transform = o.m.toString(); o.n.style.zIndex = k + 1; });
    };
  };
  F.bubble = (parent, html) => el('div', 'bub', parent, html);

  /* the camera over the chat (2D: scale about a point of the window) and how far the conversation has scrolled */
  const S = F.SEND = 10.42;
  F.chatCam = t => {
    const s = key(t, [[b(16), 1.0], [b(16) + .55, 1.0], [9.35, 1.16, E.ioC], [S, 1.19, E.lin], [S + .5, 1.135, E.ioC], [b(28), 1.165, E.lin]]);
    const y = key(t, [[b(16) + .55, 0], [9.35, -150, E.ioC], [S, -168, E.lin], [S + .5, 2, E.ioC]]);
    return { s, x: noise(t * .35, 21) * 8, y: y + noise(t * .33, 22) * 5 };
  };
  F.chatScroll = t => key(t, [[S, 0], [S + .46, 1, E.ioC]]);
  F.camCSS = c => `translate3d(${c.x.toFixed(3)}px,${c.y.toFixed(3)}px,0) scale(${c.s.toFixed(5)})`;

  /* the real component, inside a shadow root so that its own CSS applies; z = layout zoom for sharp text */
  F.widget = (parent, k, z = 1) => {
    const d = WD[k]; const host = el('div', 'wd', parent); host.style.cssText = `position:absolute;left:0;top:0;width:${d.w * z}px;height:${d.h * z}px;`;
    const sh = host.attachShadow({ mode: 'open' });
    sh.innerHTML = `<style>${d.css}\n:host{--font-sans:Inter,sans-serif}.wbody{width:${d.w}px;zoom:${z};font-family:Inter,sans-serif;text-align:left}*{animation:none!important;transition:none!important}</style><div class="wbody">${d.body}</div>`;
    return { host, sh, z, $: q => sh.querySelector(q), $$: q => [...sh.querySelectorAll(q)] };
  };
  /* the calendar card alone; every day of it can move in depth */
  F.cal3d = (parent, k, z = 3) => {
    const w = F.widget(parent, k, z), card = w.$('.card.calendar'), col = card.closest('.col');
    [...card.parentNode.children].forEach(n => { if (n !== card) n.style.setProperty('display', 'none', 'important'); });
    [...col.parentNode.children].forEach(n => { if (n !== col) n.style.setProperty('display', 'none', 'important'); });
    const st = document.createElement('style');
    st.textContent = `.fhead{display:none!important}
      .wbody,.app,.full,.board,.col,.card.calendar,.grid{transform-style:preserve-3d!important;overflow:visible!important;contain:none!important;margin:0!important}
      .app,.full{padding:0!important;max-width:none!important;background:none!important;border:0!important}
      .wbody{background:none!important;width:524px!important}.board{display:block!important;width:524px!important}.col{display:block!important}
      .card.calendar{padding:14px 14px 16px!important;border:1px solid #E9E6DF!important;box-shadow:none!important;border-radius:26px!important}
      .cell{overflow:hidden!important}.calfoot{visibility:hidden!important}`;
    w.sh.appendChild(st); w.host.style.width = 524 * z + 'px'; w.host.style.transformStyle = 'preserve-3d'; w.card = card;
    w.cell = d => w.$('#day-2027-01-' + String(d).padStart(2, '0'));
    return w;
  };
  /* the matrix of a tilted plane, in the same order as set() writes it */
  F.mat = o => new DOMMatrix().translate(o.x || 0, o.y || 0, o.z || 0).rotateAxisAngle(1, 0, 0, o.rx || 0).rotateAxisAngle(0, 1, 0, o.ry || 0).rotateAxisAngle(0, 0, 1, o.rz || 0).scale(o.s ?? 1, o.s ?? 1, o.s ?? 1);
})();
