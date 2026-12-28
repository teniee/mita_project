"""Golden beads poured into the savings pocket: a small bead-by-bead simulation.  Saves where every bead is at every
frame and when, how hard and against what it knocks, so that the sound is the sound of these beads.
usage: beads.py out.npz [count]"""
import sys, time, numpy as np
from numba import njit
PW, PH, TH, SV, H = 1.0, .78, .09, .86, .28
IW = 4 * PW + 3 * TH; R = .07; N = int(sys.argv[2]) if len(sys.argv) > 2 else 420; FPS = 60; DT = 1 / 6000; T = 4.4; G = 26.
@njit(cache=True)
def run(P, V, born, steps, every, hx, hy, h, r, g, dt, fx, fy):
    n = len(P); out = np.zeros((steps // every + 1, n, 3), np.float32); ev = np.zeros((60000, 4), np.float32); ne = 0; k = 5200.; c = 9.; mu = .32; m = 1.; touch = np.zeros((n, n + 6), np.uint8); cell = 2 * r; W = np.zeros((n, 3))
    nx = int(2 * hx / cell) + 3; ny = int(2 * hy / cell) + 3; nz = 60
    for s in range(steps + 1):
        t = s * dt
        if s % every == 0: out[s // every] = P
        A = np.zeros((n, 3)); A[:, 2] = -g; on = born <= t
        head = -np.ones(nx * ny * nz, np.int32); nxt = -np.ones(n, np.int32)
        for i in range(n):
            if not on[i]: A[i, 2] = 0; continue
            a = min(max(int((P[i, 0] + hx) / cell) + 1, 0), nx - 1); b = min(max(int((P[i, 1] + hy) / cell) + 1, 0), ny - 1); d = min(max(int(P[i, 2] / cell), 0), nz - 1); q = (a * ny + b) * nz + d; nxt[i] = head[q]; head[q] = i
        for i in range(n):
            if not on[i]: continue
            for w in range(5):
                if w == 0: nrm = (0., 0., 1.); dep = r - P[i, 2]
                elif w == 1: nrm = (1., 0., 0.); dep = r - (P[i, 0] + hx)
                elif w == 2: nrm = (-1., 0., 0.); dep = r - (hx - P[i, 0])
                elif w == 3: nrm = (0., 1., 0.); dep = r - (P[i, 1] + hy)
                else: nrm = (0., -1., 0.); dep = r - (hy - P[i, 1])
                if dep > 0:
                    vn = V[i, 0] * nrm[0] + V[i, 1] * nrm[1] + V[i, 2] * nrm[2]; f = max(0., k * dep - c * 2.2 * vn)
                    if touch[i, n + w] == 0 and vn < -.6 and ne < 60000: ev[ne, 0] = t; ev[ne, 1] = -vn; ev[ne, 2] = P[i, 0]; ev[ne, 3] = 1; ne += 1
                    touch[i, n + w] = 1; tx = V[i, 0] - vn * nrm[0]; ty = V[i, 1] - vn * nrm[1]; tz = V[i, 2] - vn * nrm[2]; q = (tx * tx + ty * ty + tz * tz) ** .5 + 1e-6; ft = min(mu * f, 14 * q)
                    A[i, 0] += (f * nrm[0] - ft * tx / q) / m; A[i, 1] += (f * nrm[1] - ft * ty / q) / m; A[i, 2] += (f * nrm[2] - ft * tz / q) / m
                elif dep < -.004: touch[i, n + w] = 0
            a = min(max(int((P[i, 0] + hx) / cell) + 1, 0), nx - 1); b = min(max(int((P[i, 1] + hy) / cell) + 1, 0), ny - 1); d = min(max(int(P[i, 2] / cell), 0), nz - 1)
            for a2 in range(max(0, a - 1), min(nx, a + 2)):
                for b2 in range(max(0, b - 1), min(ny, b + 2)):
                    for d2 in range(max(0, d - 1), min(nz, d + 2)):
                        j = head[(a2 * ny + b2) * nz + d2]
                        while j >= 0:
                            if j > i:
                                x = P[i, 0] - P[j, 0]; y = P[i, 1] - P[j, 1]; z = P[i, 2] - P[j, 2]; l2 = x * x + y * y + z * z
                                if l2 < 4 * r * r:
                                    l = l2 ** .5 + 1e-9; x /= l; y /= l; z /= l; u0 = V[i, 0] - V[j, 0]; u1 = V[i, 1] - V[j, 1]; u2 = V[i, 2] - V[j, 2]; vn = u0 * x + u1 * y + u2 * z; f = max(0., k * (2 * r - l) - c * vn)
                                    if touch[i, j] == 0 and vn < -.8 and ne < 60000: ev[ne, 0] = t; ev[ne, 1] = -vn; ev[ne, 2] = P[i, 0]; ev[ne, 3] = 0; ne += 1
                                    touch[i, j] = 1; tx = u0 - vn * x; ty = u1 - vn * y; tz = u2 - vn * z; q = (tx * tx + ty * ty + tz * tz) ** .5 + 1e-6; ft = min(mu * f, 8 * q)
                                    fx_ = f * x - ft * tx / q; fy_ = f * y - ft * ty / q; fz_ = f * z - ft * tz / q; A[i, 0] += fx_; A[i, 1] += fy_; A[i, 2] += fz_; A[j, 0] -= fx_; A[j, 1] -= fy_; A[j, 2] -= fz_
                                elif l2 > 4.3 * r * r: touch[i, j] = 0
                            j = nxt[j]
        for i in range(n):
            if on[i]:
                for q in range(3): V[i, q] += A[i, q] * dt; V[i, q] *= (1 - .25 * dt); P[i, q] += V[i, q] * dt
    return out, ev[:ne]
g = np.random.default_rng(5); born = np.sort(g.beta(1.5, 1.35, N)) * 1.75; u = born / 1.75
x = -1.62 + 3.24 * (u * u * (3 - 2 * u)); P = np.stack([x + g.normal(0, .1, N), g.normal(0, .085, N), 5.2 + g.uniform(-.25, .25, N)], 1); V = np.stack([g.normal(0, .12, N), g.normal(0, .1, N), g.uniform(-5.2, -4.2, N)], 1); t0 = time.time()
Q, E = run(P.copy(), V.copy(), born, int(T / DT), int(1 / FPS / DT), IW / 2, SV / 2, H, R, G, DT, 0., 0.)
print('took', round(time.time() - t0, 1), 's; top', round(float(Q[-1, :, 2].max()), 3), 'outside', int((np.abs(Q[-1, :, 0]) > IW / 2).sum() + (np.abs(Q[-1, :, 1]) > SV / 2).sum()), 'below', int((Q[-1, :, 2] < 0).sum()), 'knocks', len(E), 'last hard knock', round(float(E[E[:, 1] > 1][:, 0].max()), 2), 'still moving at the end', round(float(np.abs(Q[-1] - Q[-6]).max()), 4))
for k in (30, 60, 90, 120, 150, 180): print(round(k / 60, 2), 'fallen', int((Q[k, :, 2] < .6).sum()), end=' | ')
np.savez_compressed(sys.argv[1], pos=Q, knocks=E, born=born, r=R, fps=FPS); print()
