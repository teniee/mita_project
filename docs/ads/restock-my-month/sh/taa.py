"""Steadier, smoother edges: every frame borrows from its neighbours, carried over by the camera's own movement.
Whatever does not agree with the frame itself (things that move, things that were hidden) is not borrowed.
usage: taa.py exrdir outdir first last [radius]"""
import sys, os, math, time, numpy as np; HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE + '/sh'); import plan as P, OpenEXR; from numba import njit, prange; from PIL import Image
W, H = 1080, 1920; FL = 60 / 36 * H   # sensor is fitted to the long side
def load(p):
    c = {n: ch for q in OpenEXR.File(p, separate_channels=True).parts for n, ch in q.channels.items()}
    return neutral(np.stack([c['ViewLayer.Combined.' + q].pixels.astype(np.float32) for q in 'RGB'], 2)), c['ViewLayer.Depth.Z'].pixels.astype(np.float32)
def neutral(c):   # the same view transform the film was lit with (Khronos PBR Neutral), result still linear
    x = c.min(2); o = np.where(x < .08, x - 6.25 * x * x, .04); c = c - o[..., None]; p = c.max(2); s = .76; d = 1 - s; q = 1 - d * d / np.maximum(p + d - s, 1e-6); hot = p >= s; r = np.where(hot, q / np.maximum(p, 1e-6), 1)[..., None] * c; g = np.where(hot, 1 - 1 / (.15 * (p - q) + 1), 0)[..., None]; return np.clip(r * (1 - g) + np.where(hot, q, 0)[..., None] * g, 0, 1).astype(np.float32)
def encode(x, seed=None):   # sRGB, 8 bit, with a breath of noise instead of steps
    y = 255 * np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
    if seed is not None: r = np.random.default_rng(seed); y = y + (r.random(y.shape[:2] + (1,), np.float32) - r.random(y.shape[:2] + (1,), np.float32)) * .5
    return np.clip(np.rint(y), 0, 255).astype(np.uint8)
def camera(f):
    x, y, w, tl, _, _ = P.cam(f / P.FPS / P.B); a = math.radians(tl); d = w / 20.25 * 60; o = np.array([x, y - math.sin(a) * d, .1 + math.cos(a) * d]); return o, np.array([[1, 0, 0], [0, math.cos(a), math.sin(a)], [0, math.sin(a), -math.cos(a)]])   # rows: right, up, forward
@njit(parallel=True, fastmath=True, cache=True)
def blend(C, Z, N, NZ, o0, M0, OO, MM, ww, fl):
    H, W, _ = C.shape; K = N.shape[0]; out = np.empty_like(C)
    for i in prange(H):
        for j in range(W):
            z = Z[i, j]; dx = (j + .5 - W / 2) / fl; dy = -(i + .5 - H / 2) / fl; px = o0[0] + z * (dx * M0[0, 0] + dy * M0[1, 0] + M0[2, 0]); py = o0[1] + z * (dx * M0[0, 1] + dy * M0[1, 1] + M0[2, 1]); pz = o0[2] + z * (dx * M0[0, 2] + dy * M0[1, 2] + M0[2, 2])
            lo = np.array([1e9, 1e9, 1e9]); hi = -lo; m1 = np.zeros(3); m2 = np.zeros(3); n = 0
            for a in range(max(0, i - 1), min(H, i + 2)):
                for b in range(max(0, j - 1), min(W, j + 2)):
                    n += 1
                    for c in range(3): v = C[a, b, c]; lo[c] = min(lo[c], v); hi[c] = max(hi[c], v); m1[c] += v; m2[c] += v * v
            for c in range(3): m1[c] /= n; s = math.sqrt(max(0., m2[c] / n - m1[c] ** 2)); lo[c] = max(lo[c], m1[c] - 1.25 * s) - .004; hi[c] = min(hi[c], m1[c] + 1.25 * s) + .004
            s0 = C[i, j, 0]; s1 = C[i, j, 1]; s2 = C[i, j, 2]; sw = 1.
            for k in range(K):
                rx, ry, rz = px - OO[k, 0], py - OO[k, 1], pz - OO[k, 2]; zz = rx * MM[k, 2, 0] + ry * MM[k, 2, 1] + rz * MM[k, 2, 2]; u = (rx * MM[k, 0, 0] + ry * MM[k, 0, 1] + rz * MM[k, 0, 2]) / zz * fl + W / 2 - .5; v = -(rx * MM[k, 1, 0] + ry * MM[k, 1, 1] + rz * MM[k, 1, 2]) / zz * fl + H / 2 - .5
                x = int(math.floor(u)); y = int(math.floor(v))
                if x < 1 or y < 1 or x > W - 3 or y > H - 3: continue
                fx, fy = u - x, v - y; best = 1e9
                for a in range(2):
                    for b in range(2): best = min(best, abs(NZ[k, y + a, x + b] - zz))
                if best > .02 * zz: continue
                # Catmull-Rom so that repeated borrowing does not soften
                wx = (-.5 * fx + fx * fx - .5 * fx ** 3, 1 - 2.5 * fx * fx + 1.5 * fx ** 3, .5 * fx + 2 * fx * fx - 1.5 * fx ** 3, -.5 * fx * fx + .5 * fx ** 3); wy = (-.5 * fy + fy * fy - .5 * fy ** 3, 1 - 2.5 * fy * fy + 1.5 * fy ** 3, .5 * fy + 2 * fy * fy - 1.5 * fy ** 3, -.5 * fy * fy + .5 * fy ** 3)
                q0 = q1 = q2 = 0.
                for a in range(4):
                    for b in range(4): w = wy[a] * wx[b]; q0 += w * N[k, y + a - 1, x + b - 1, 0]; q1 += w * N[k, y + a - 1, x + b - 1, 1]; q2 += w * N[k, y + a - 1, x + b - 1, 2]
                r0 = min(hi[0], max(lo[0], q0)); r1 = min(hi[1], max(lo[1], q1)); r2 = min(hi[2], max(lo[2], q2)); off = abs(r0 - q0) + abs(r1 - q1) + abs(r2 - q2); w = ww[k] / (1 + 30 * off); s0 += w * r0; s1 += w * r1; s2 += w * r2; sw += w
            out[i, j, 0] = s0 / sw; out[i, j, 1] = s1 / sw; out[i, j, 2] = s2 / sw
    return out
if __name__ == '__main__':
    src, out, first, last = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); R = int(sys.argv[5]) if len(sys.argv) > 5 else 2; LAST = int(sys.argv[6]) if len(sys.argv) > 6 else last; os.makedirs(out, exist_ok=True); mem = {}
    def ready(k): p = f'{src}/{k:04d}.exr'; return os.path.exists(p) and time.time() - os.path.getmtime(p) > 4
    for f in range(first, last):
        ks = [k for k in range(max(0, f - R), min(LAST, f + R + 1))]
        while not all(map(ready, ks)): time.sleep(3)   # the renderer is still working on it
        t = time.time()
        for k in ks:
            if k not in mem: mem[k] = load(f'{src}/{k:04d}.exr') + camera(k)
        for k in [k for k in mem if k < f - R]: del mem[k]
        C, Z, o, M = mem[f]; nb = [k for k in ks if k != f]; r = blend(C, Z, np.stack([mem[k][0] for k in nb]), np.stack([mem[k][1] for k in nb]), o, M, np.stack([mem[k][2] for k in nb]), np.stack([mem[k][3] for k in nb]), np.array([1. / (1 + .35 * (abs(k - f) - 1)) for k in nb], np.float32), FL)
        if 'raw' in sys.argv: Image.fromarray(encode(C)).save(f'{out}/{f:04d}_a.png'); Image.fromarray(encode(r)).save(f'{out}/{f:04d}_b.png')
        else: Image.fromarray(encode(r, f)).save(f'{out}/{f:04d}.jpg', quality=98, subsampling=0)
        print(f, round(time.time() - t, 2), 's', flush=True)
