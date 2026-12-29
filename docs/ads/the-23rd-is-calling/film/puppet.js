/* The puppet: one picture of her that can talk, blink, raise its brows, turn a little, and let the hair follow.  Drawn by the graphics unit into one small canvas, then copied.
   Every pixel asks backwards where it comes from: head -> hair -> brows -> mouth width -> jaw and eyelids (maps made by sh/rig.py) -> picture. */
'use strict';
const PUP = (() => {
  const VS = `#version 300 es
in vec2 a; uniform vec2 S; out vec2 p; void main(){ p = a * S; gl_Position = vec4(a.x * 2. - 1., 1. - a.y * 2., 0., 1.); }`;
  const FS = `#version 300 es
precision highp float; precision highp sampler2DArray; in vec2 p; out vec4 o;
uniform sampler2D T, M; uniform sampler2DArray J, E; uniform vec2 S, pad, nose, ax, mouth, br0, br1; uniform vec4 jb, eb, head, hair, fig; uniform float ji, ei, dark, brow, wide, mw, lod, night, wipe, side, warm; uniform vec3 lamp; uniform vec2 bulb;
float g2(vec2 d, vec2 r){ d /= r; return exp(-dot(d, d)); }
vec2 arr(sampler2DArray A, vec2 q, vec4 b, float i){ vec2 t = (q - b.xy) / (b.zw - b.xy); if (t.x < 0. || t.y < 0. || t.x > 1. || t.y > 1.) return vec2(0.); float f = floor(i); return mix(texture(A, vec3(t, f)).rg, texture(A, vec3(t, f + 1.)).rg, i - f); }
void main(){
  vec2 q = p - pad, R = vec2(ax.y, -ax.x); float fw = fig.x, fh = fig.y;                    // ax = (sin, cos) of the tilt; u to her right cheek on the picture, v down the face
  vec2 U = vec2(ax.y, ax.x), V = vec2(-ax.x, ax.y); vec2 d = q - nose; float u = dot(d, U), v = dot(d, V);
  float k = 1. - smoothstep(.46 * fh, .98 * fh, v);                                          // the head moves on the neck, the shoulders stay
  vec2 pv = nose + V * (.80 * fh); float a = -head.x * k; vec2 e = q - pv; q = pv + vec2(cos(a) * e.x - sin(a) * e.y, sin(a) * e.x + cos(a) * e.y) - head.yz * k;
  d = q - nose; u = dot(d, U); v = dot(d, V);
  float top = smoothstep(-.42 * fh, -1.05 * fh, v), cu = smoothstep(.50 * fw, .80 * fw, u * side) * smoothstep(-.55 * fh, .25 * fh, v) * (1. - smoothstep(.45 * fh, .72 * fh, v)); q -= hair.xy * top + hair.zw * cu;
  d = q - nose; u = dot(d, U); v = dot(d, V); float z = sqrt(max(0., 1. - pow(u / (.60 * fw), 2.) - pow((v + .10 * fh) / (.74 * fh), 2.))); q -= (U * fig.z + V * fig.w) * z;      // a little turn of the face
  q += V * brow * (g2(q - br0, vec2(.17 * fw, .085 * fh)) + g2(q - br1, vec2(.17 * fw, .085 * fh)));
  d = q - mouth; q += U * dot(d, U) * wide * g2(vec2(dot(d, U), dot(d, V)), vec2(.62 * mw, .55 * mw));
  vec2 j = arr(J, q, jb, ji), y = arr(E, q, eb, ei); q += j + y;
  vec4 c = textureLod(T, (q + pad) / S, lod); vec3 r = c.a > .001 ? c.rgb / c.a : vec3(0.);
  if (dark > 0.) { vec2 t = (q - jb.xy) / (jb.zw - jb.xy); if (t.x > 0. && t.y > 0. && t.x < 1. && t.y < 1.) r = mix(r, vec3(.235, .078, .086), texture(M, t).r * dark); }
  float n = night * (wipe > -9000. ? smoothstep(wipe - 110., wipe + 110., length(p - bulb)) : 1.);      // warm light opens like a circle around the lamp
  if (n > 0.) { vec3 m = vec3(dot(r, vec3(.56, .10, .02)) + .008, dot(r, vec3(.05, .62, .08)) + .030, dot(r, vec3(.05, .15, .82)) + .085); float l = mix(1.16, .60, smoothstep(-.75 * fw, .85 * fw, -u * side)); l *= mix(1., .80, smoothstep(.3 * fh, 1.4 * fh, v)); m *= l; m += vec3(.10, .13, .30) * (1. - smoothstep(0., .55 * fw, length(vec2(u + side * -.62 * fw, (v - .08 * fh) * .8)))) * .55; r = mix(r, m, n); }
  if (warm > 0.) { float w = exp(-dot(p - lamp.xy, p - lamp.xy) / (lamp.z * lamp.z)); r += r * vec3(.46, .25, .02) * w * warm; }
  r = clamp(r, 0., 1.); o = vec4(r * c.a, c.a);
}`;
  let cv, gl, pr, L = {}; const tex = new Map();
  const init = () => {
    cv = document.createElement('canvas'); cv.width = 1420; cv.height = 1340; gl = cv.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: true, depth: false }); if (!gl) throw Error('no webgl2');
    const sh = (t, s) => { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(x)); return x; };
    pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(pr)); gl.useProgram(pr);
    const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.bindAttribLocation(pr, 0, 'a'); gl.linkProgram(pr); gl.useProgram(pr); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    for (let i = 0; i < gl.getProgramParameter(pr, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(pr, i).name; L[n] = gl.getUniformLocation(pr, n); } gl.disable(gl.BLEND);
  };
  const bin = p => new Promise((ok, no) => { const x = new XMLHttpRequest(); x.open('GET', p); x.responseType = 'arraybuffer'; x.onload = () => ok(x.response); x.onerror = () => no(Error('cannot read ' + p)); x.send(); });
  const lin = (t, m) => { gl.texParameteri(t, gl.TEXTURE_MIN_FILTER, m || gl.LINEAR); gl.texParameteri(t, gl.TEXTURE_MAG_FILTER, gl.LINEAR); gl.texParameteri(t, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(t, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); };
  async function load(n) {
    if (tex.has(n)) { const e = tex.get(n); tex.delete(n); tex.set(n, e); return e; } if (!gl) init(); const I = RIG[n], [B, im] = await Promise.all([bin('rig/' + n + '.bin'), (async () => { const i = new Image(); i.src = '../stk/' + n + '.webp'; await i.decode(); return i; })()]); const e = { I };
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); e.T = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, e.T); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, im); gl.generateMipmap(gl.TEXTURE_2D); lin(gl.TEXTURE_2D, gl.LINEAR_MIPMAP_LINEAR); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    let at = 0; for (const [k, q] of [['J', I.jaw], ['E', I.eye]]) { const [w, h] = q.size, c = w * h * q.n * 2; e[k] = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D_ARRAY, e[k]); gl.texImage3D(gl.TEXTURE_2D_ARRAY, 0, gl.RG16F, w, h, q.n, 0, gl.RG, gl.HALF_FLOAT, new Uint16Array(B, at, c)); lin(gl.TEXTURE_2D_ARRAY); at += c * 2; }
    const [w, h] = I.jaw.size; e.M = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, e.M); gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, w, h, 0, gl.RED, gl.UNSIGNED_BYTE, new Uint8Array(B, at, w * h)); lin(gl.TEXTURE_2D); tex.set(n, e); return e;
  }
  const JAW = [0, .1, .2, .32, .45, .6, .75, .9, 1, 1.12, 1.25], LID = [0, .3, .55, .8, 1], place = (A, v) => { v = Math.min(A[A.length - 1] - 1e-4, Math.max(0, v)); let i = 0; while (A[i + 1] <= v) i++; return i + (v - A[i]) / (A[i + 1] - A[i]); };
  /* o: jaw 0 shut .. 1 as painted .. 1.25, wide -.15 .. .3 (> 0 rounds the lips), blink 0 .. 1, brow px, rot, dx, dy (head), tx, ty (turn), hx, hy (hair on top), cx, cy (curls), night 0 .. 1, wipe (px), warm, lamp [x, y, r], q (size), side: where the loose curls hang (-1, 1; 0: nowhere) */
  async function draw(n, o = {}) {
    const e = await load(n), I = e.I, [w, h] = I.size, q = Math.min(1, o.q || 1), W = Math.ceil(w * q), H = Math.ceil(h * q), f = (k, ...v) => { if (L[k]) gl['uniform' + v.length + 'f'](L[k], ...v); }, m = [I.jaw.mouth[0], I.jaw.mouth[1]];
    gl.viewport(0, cv.height - H, W, H); const t = (u, tg, x, k) => { gl.activeTexture(gl.TEXTURE0 + u); gl.bindTexture(tg, x); gl.uniform1i(L[k], u); }; t(0, gl.TEXTURE_2D, e.T, 'T'); t(1, gl.TEXTURE_2D, e.M, 'M'); t(2, gl.TEXTURE_2D_ARRAY, e.J, 'J'); t(3, gl.TEXTURE_2D_ARRAY, e.E, 'E');
    f('S', w, h); f('pad', ...I.pad); f('nose', ...I.nose); f('ax', Math.sin(I.ang), Math.cos(I.ang)); f('mouth', ...m); f('br0', ...I.brow[0]); f('br1', ...I.brow[1]); f('jb', ...I.jaw.box); f('eb', ...I.eye.box); f('mw', I.jaw.mw); f('lod', Math.max(0, -Math.log2(q)));
    const jaw = o.jaw ?? 1; f('ji', place(JAW, jaw)); f('ei', place(LID, o.blink || 0)); f('dark', Math.max(0, 1 - jaw / .3) * .85); f('brow', o.brow || 0); f('wide', o.wide || 0); f('head', o.rot || 0, o.dx || 0, o.dy || 0, 0); f('hair', o.hx || 0, o.hy || 0, o.cx || 0, o.cy || 0); f('fig', I.fw, I.fh, o.tx || 0, o.ty || 0); f('side', o.side ?? (n.startsWith('night') ? 1 : -1)); f('night', o.night || 0); f('wipe', o.wipe ?? -9999); f('warm', o.warm || 0); f('bulb', ...(o.bulb || [0, 0])); f('lamp', ...(o.lamp || [0, 0, 1]));
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); return { c: cv, w: W, h: H, W: w, H: h, I };
  }
  return { draw, load, get gl() { return gl; } };
})();
