/* Deterministic timeline helpers: every frame is a pure function of t (seconds). */
(function () {
  const BPM = 124, B = 60 / BPM;
  const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x;
  const lerp = (a, b, p) => a + (b - a) * p;
  const E = {
    lin: p => p,
    inQ: p => p * p, outQ: p => 1 - (1 - p) * (1 - p), ioQ: p => p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2,
    inC: p => p * p * p, outC: p => 1 - Math.pow(1 - p, 3), ioC: p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2,
    outQt: p => 1 - Math.pow(1 - p, 5), inQt: p => p ** 5, ioQt: p => p < .5 ? 16 * p ** 5 : 1 - Math.pow(-2 * p + 2, 5) / 2,
    outX: p => p >= 1 ? 1 : 1 - Math.pow(2, -10 * p), inX: p => p <= 0 ? 0 : Math.pow(2, 10 * p - 10),
    ioX: p => p <= 0 ? 0 : p >= 1 ? 1 : p < .5 ? Math.pow(2, 20 * p - 10) / 2 : (2 - Math.pow(2, -20 * p + 10)) / 2,
    back: (s = 1.70158) => p => 1 + (s + 1) * Math.pow(p - 1, 3) + s * Math.pow(p - 1, 2),
    inBack: (s = 1.70158) => p => (s + 1) * p * p * p - s * p * p,
    // closed-form damped spring from 0 to 1 over p in [0,1]; z damping ratio, w angular speed
    spring: (z = .55, w = 14) => p => { if (p <= 0) return 0; if (p >= 1) return 1; const d = w * Math.sqrt(1 - z * z); const v = 1 - Math.exp(-z * w * p) * (Math.cos(d * p) + (z * w / d) * Math.sin(d * p)); const end = p > .9 ? (p - .9) / .1 : 0; return lerp(v, 1, end * end); },
  };
  /* progress of t in [a,b] with an ease */
  const seg = (t, a, b, e = E.outC) => e(clamp((t - a) / (b - a)));
  /* keyframes: [[time, value, easeIntoThis], ...] */
  const key = (t, ks) => { if (t <= ks[0][0]) return ks[0][1]; for (let i = 1; i < ks.length; i++) if (t < ks[i][0]) { const [t0, v0] = ks[i - 1], [t1, v1, e] = ks[i]; return lerp(v0, v1, (e || E.ioC)((t - t0) / (t1 - t0))); } return ks[ks.length - 1][1]; };
  const rng = seed => { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let x = Math.imul(s ^ (s >>> 15), 1 | s); x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 4294967296; }; };
  /* smooth value noise, 1D */
  const hash = n => { const x = Math.sin(n * 127.1) * 43758.5453; return x - Math.floor(x); };
  const noise = (x, s = 0) => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(hash(i + s * 57.3), hash(i + 1 + s * 57.3), u) * 2 - 1; };
  const el = (tag, cls, parent, html) => { const n = document.createElement(tag); if (cls) n.className = cls; if (html !== undefined) n.innerHTML = html; if (parent) parent.appendChild(n); return n; };
  /* write a transform + opacity in one go */
  const set = (n, o) => {
    const s = n.style; let tr = '';
    if (o.cx !== undefined || o.cy !== undefined) tr += `translate(${o.cx ?? -50}%,${o.cy ?? -50}%) `;
    if (o.x || o.y || o.z) tr = `translate3d(${(o.x || 0).toFixed(3)}px,${(o.y || 0).toFixed(3)}px,${(o.z || 0).toFixed(3)}px) ` + tr;
    if (o.rx) tr += `rotateX(${o.rx.toFixed(4)}deg) `; if (o.ry) tr += `rotateY(${o.ry.toFixed(4)}deg) `; if (o.rz) tr += `rotateZ(${o.rz.toFixed(4)}deg) `;
    if (o.sk) tr += `skewX(${o.sk.toFixed(4)}deg) `;
    if (o.s !== undefined || o.sx !== undefined || o.sy !== undefined) { const a = (o.s ?? 1) * (o.sx ?? 1), b = (o.s ?? 1) * (o.sy ?? 1); tr += `scale(${Math.max(a, .0001).toFixed(5)},${Math.max(b, .0001).toFixed(5)}) `; }
    s.transform = tr || 'none';
    if (o.o !== undefined) { s.opacity = clamp(o.o).toFixed(4); s.visibility = o.o <= .001 ? 'hidden' : ''; }
    if (o.blur !== undefined) s.filter = o.blur > .15 ? `blur(${o.blur.toFixed(2)}px)` : 'none';
  };
  /* split a headline into words (and letters) wrapped for masks */
  const words = (node, text, cls = '') => { node.innerHTML = ''; return text.split(' ').map((w, i) => { if (i) node.appendChild(document.createTextNode(' ')); const m = el('span', 'wm', node); const s = el('span', 'w ' + cls, m); s.textContent = w; return s; }); };
  const chars = (node, text) => { node.innerHTML = ''; return [...text].map(c => { const s = el('span', 'ch', node); s.textContent = c === ' ' ? '\u00a0' : c; return s; }); };
  const money = (v, dec = 2) => '$' + v.toFixed(dec).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  /* an odometer: columns of digits that roll to a value */
  class Odo { constructor(parent, sample, cls = '') { this.root = el('span', 'odo ' + cls, parent); this.cols = []; [...sample].forEach(c => { if (/\d/.test(c)) { const w = el('span', 'od', this.root); const r = el('span', 'odr', w); for (let i = 0; i < 12; i++) { const d = el('i', '', r); d.textContent = (i + 9) % 10; } this.cols.push({ w, r }); } else { const f = el('span', 'of', this.root); f.textContent = c; this.cols.push({ f, c }); } }); }
    /* digits: array of fractional digit positions, left to right */
    show(ds) { let k = 0; for (const c of this.cols) if (c.r) { const v = ((ds[k++] % 10) + 10) % 10; c.r.style.transform = `translate3d(0,${(-(v + 1) * 100 / 12).toFixed(4)}%,0)`; } } }
  /* fractional digits of a value that is counting: the last column turns continuously, the others only near a carry */
  const digitsOf = (v, whole, dec) => { const out = [], n = Math.max(0, v) * 10 ** dec; for (let p = whole + dec - 1; p >= 0; p--) { const u = n / 10 ** p; const f = Math.floor(u + 1e-9); let r = 0; if (p === 0) r = u - f; else { const below = (n % 10 ** p) / 10 ** p; r = below > .9 ? (below - .9) / .1 : 0; } out.push(f % 10 + r); } return out; };
  const vo = id => TL.vo.find(v => v.id === id);
  const wt = (id, i) => vo(id).words[i].t;
  /* the frame: size and optical centre; a page for another format sets FORMAT before this file */
  window.F = { ...(window.FORMAT || { W: 1920, H: 1080, CX: 960, CY: 540 }), BPM, B, b: n => n * B, clamp, lerp, E, seg, key, rng, noise, hash, el, set, words, chars, money, Odo, digitsOf, vo, wt, scenes: [], events: [] };
  F.scene = (name, a, b, build) => F.scenes.push({ name, a, b, build });
  /* sound cues, read by the audio build */
  F.cue = (t, type, o = {}) => F.events.push({ t: +t.toFixed(4), type, ...o });
  F.start = () => { const stage = document.getElementById('stage'); for (const s of F.scenes) { s.root = el('section', 'scene ' + s.name, stage); s.update = s.build(s.root); s.root.style.display = 'none'; }
    window.seek = t => { for (const s of F.scenes) { const on = t >= s.a && t < s.b; if (on !== s.on) { s.root.style.display = on ? '' : 'none'; s.on = on; } if (on) s.update(t); } }; window.READY = true; };
})();
