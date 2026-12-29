"""first pass at half size, only the latents: name:seed:seconds[:earlier take:first frame:latent frames taken over] -> out/<name>_<seed>.s1.npz (then dec.py)"""
import sys, time, os, numpy as np
import ltx
W, H = 11, 20; jobs = []
def half(fr): n, h, w, c = fr.shape; return np.round(fr.reshape(n, h // 2, 2, w // 2, 2, c).astype(np.float32).mean((2, 4))).astype(np.uint8)   # a sharp take as the beginning
for j in sys.argv[1:]:   # beginnings taken from an earlier take: picture coded anew, sound latents of the same moment
    q = j.split(':'); name, seed, sec = q[:3]; F = round(float(sec) * 24 / 8) + 1; n = (F - 1) * 8 + 1; Na = round(n / 24 * 25); fix, keep = {}, {}
    if len(q) > 3:
        src, f0, k = q[3], int(q[4]), int(q[5]); m = (k - 1) * 8 + 1; fr = ltx.read(f'out/{src}.mkv', f0, f0 + m); fr = half(fr) if fr.shape[2] == 64 * W else fr; hv, hs = ltx.encode(fr); assert hs == (k, H, W), hs
        N = F * H * W; vfix = np.zeros(N, bool); vfix[:k * H * W] = True; vc = np.zeros((N, 128), np.float32); vc[:k * H * W] = hv
        za = np.load(f'out/{src}.npz')['a']; a0 = round(f0 / 24 * 25); ka = round(m / 24 * 25); afix = np.zeros(Na, bool); afix[:ka] = True; ac = np.zeros((Na, 128), np.float32); ac[:ka] = za[a0:a0 + ka]
        fix = dict(vfix=vfix, vclean=vc, afix=afix, aclean=ac); keep = dict(head=k, src=src, f0=f0, headA=ka, aclean=ac[:ka])
    jobs.append((name, seed, (F, H, W, Na), fix, keep))
ltx._c.clear(); net = ltx.Net(keep_gb=float(os.environ.get('KEEP', 1)))
for name, seed, shape, fix, keep in jobs:
    t = time.time(); print(f'{name}_{seed}: {shape}, {shape[0]*shape[1]*shape[2]} picture tokens', flush=True)
    ltx.sample(net, ltx.text(name), shape, ltx.S1, int(seed), log=lambda x: print(x, flush=True), save=f'out/{name}_{seed}.s1.npz', keep=keep, **fix); print(f'{name}_{seed}: {time.time()-t:.0f} s', flush=True)
