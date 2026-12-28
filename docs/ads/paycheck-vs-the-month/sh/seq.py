"""in-between frames of one continuous shot.  seq.py shot part parts   -> seq/<shot>/0000.webp (RGBA)
A shot is a list of key pictures and a function local time -> position on the key axis (0 = first key, 1.5 = halfway between 2nd and 3rd)"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, os, time, numpy as np, cv2; sys.path.insert(0, AD + 'sh'); cv2.setNumThreads(1)
from PIL import Image; import torch; torch.set_num_threads(1); import rife
D = AD; B = 60 / 140
cl = lambda x, a=0., b=1.: max(a, min(b, x)); out = lambda x, p=3: 1 - (1 - cl(x)) ** p; io = lambda x: (lambda x: x * x * (3 - 2 * x))(cl(x))
def ramp(t, *k):
    """piecewise: (time, value, ease) ..."""
    for (a, va, _), (b, vb, e) in zip(k, k[1:]):
        if t < b: x = (t - a) / (b - a); return va + (vb - va) * {'l': cl(x), 'o': out(x), 'i': cl(x) ** 2.2, 's': io(x)}[e]
    return k[-1][1]
def R(a, b, step): return [round(a + step * i, 4) for i in range(int(round((b - a) / step)) + 1)]
def hold(k): return R(max(0, k - .1), k + .12, .01)
FAST = lambda k: R(k + .12, k + .38, .0433) + R(k + .62, k + .88, .0433)     # the blurred middle of a quick move is skipped
SHOTS = {   # key pictures, size, positions to draw on the key axis
 'punch': dict(keys=['punch0', 'punch1', 'punch2'], size=(1160, 2120), at=R(0, .3, .02) + R(.3, 2, .0125)),
 'cake': dict(keys=['cake_ko0', 'cake_ko1', 'cake_ko2'], size=(1280, 1284), at=hold(0) + FAST(0) + hold(1) + FAST(1) + hold(2)),
 'coffee': dict(keys=['cake_ko3', 'cake_ko4', 'cake_ko5'], size=(1280, 1284), at=R(0, .42, .01) + R(.6, .9, .02) + hold(1) + FAST(1) + hold(2)),
 'glove2': dict(keys=['round20', 'round21', 'round22'], size=(1280, 1272), at=hold(0) + FAST(0) + hold(1) + R(1.1, 1.9, .02) + hold(2)),
 'pizza2': dict(keys=['round23', 'round24', 'round25'], size=(1280, 1272), at=hold(0) + FAST(0) + hold(1) + FAST(1) + hold(2)),
 'crowdA': dict(keys=['crowd0', 'crowd1', 'crowd2'], size=(1280, 1276), at=hold(0) + FAST(0) + hold(1) + FAST(1) + hold(2)),
 'crowdB': dict(keys=['crowd3', 'crowd4', 'crowd5'], size=(1280, 1276), at=hold(0) + FAST(0) + hold(1) + FAST(1) + hold(2)),
 'duoA': dict(keys=['duo0', 'duo1', 'duo2'], size=(1280, 1246), at=hold(0) + FAST(0) + hold(1) + FAST(1) + hold(2)),
 'duoB': dict(keys=['duo3', 'duo4', 'duo5'], size=(1280, 1298), at=hold(0) + FAST(0) + R(.9, 2, .02)),
}
def positions(S): return sorted({round(x, 4) for x in S['at'] if x <= len(S['keys']) - 1})
def load(n, W, H):
    c = cv2.imread(D + f'img/c_{n}.png').astype(np.float32) / 255; a = cv2.imread(D + f'cut/{n}.png', -1).astype(np.float32) / 255; h = min(H, a.shape[0]); a = a[:h]; ch = round(c.shape[0] * h / round(W * c.shape[0] / c.shape[1])); c = c[:ch]
    fw = 512; fh = round(fw * H / W / 64) * 64; a[..., :3] *= a[..., 3:]; return cv2.resize(c, (fw, fh), interpolation=cv2.INTER_AREA)[..., ::-1].copy(), cv2.resize(a, (W, H), interpolation=cv2.INTER_LINEAR)
if __name__ == '__main__':
    import json; part, parts = int(sys.argv[1]), int(sys.argv[2])
    for shot in sys.argv[3:]:
        S = SHOTS[shot]; W, H = S['size']; K = [load(k, W, H) for k in S['keys']]; os.makedirs(D + 'seq/' + shot, exist_ok=True); P = positions(S); t0 = time.time()
        if part == 0: json.dump(dict(w=W, h=H, at=P), open(D + f'seq/{shot}/index.json', 'w'))
        for x in P[part::parts]:
            i0 = min(int(x), len(K) - 2); f = x - i0
            if f < .004: o = K[i0][1]
            elif f > .996: o = K[i0 + 1][1]
            else:
                with torch.no_grad(): fl, m = rife.flow(K[i0][0], K[i0 + 1][0], f); o = np.asarray(rife.blend(K[i0][1], K[i0 + 1][1], fl, m))
            a = np.clip(o[..., 3:], 0, 1); rgb = np.where(a > .004, o[..., :3] / np.maximum(a, .004), 0); Image.fromarray((np.clip(np.dstack([rgb[..., ::-1], a]), 0, 1) * 255 + .5).astype(np.uint8)).save(D + f'seq/{shot}/{round(x * 1e4):05d}.webp', quality=93, method=0)
        print(shot, part, len(P[part::parts]), 'of', len(P), round(time.time() - t0), 's', flush=True)
