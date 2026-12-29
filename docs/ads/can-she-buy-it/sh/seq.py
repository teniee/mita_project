"""in-between frames of the two heroes and their sticker edge.  seq.py part parts [shot...]  -> stk/<shot>/<position>.webp (RGBA) + index.json
A shot goes from one pose to the next; the blurred middle of a quick move is skipped."""
import sys, os, json, time, numpy as np, cv2; D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; sys.path.insert(0, D + '../paycheck-vs-the-month/sh'); cv2.setNumThreads(1)
from PIL import Image; import torch; torch.set_num_threads(1); import rife; from stick import sticker
PAD = 110; W, H = 1200 + 2 * PAD, 1290; TOP = 30
OFF = {'she0': (0, 0), 'she1': (-43, -4), 'she2': (81, -3), 'she3': (0, -16), 'she4': (6, 0), 'she5': (58, -24), 'he0': (0, 0), 'he1': (-28, 2), 'he2': (-53, 1), 'he3': (-3, -10), 'he4': (3, -20), 'he5': (-27, -20)}
R = lambda a, b, s: [round(a + s * i, 3) for i in range(int(round((b - a) / s)) + 1)]
AT = R(0, .12, .02) + [.16, .20, .24, .28, .33, .38, .62, .67, .72, .76, .80, .84] + R(.88, 1, .02)
SHOTS = {f'{w}{a}{b}': (f'{w}{a}', f'{w}{b}') for w, P in (('she', ((0, 1), (1, 2), (1, 3), (3, 4), (4, 5))), ('he', ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5)))) for a, b in P}
def load(n):
    a = cv2.imread(D + f'cut/{n}.png', -1).astype(np.float32) / 255; a = a[2:a.shape[0] - 3, 3:-3]; dx, dy = OFF[n]; a[..., :3] *= a[..., 3:]
    l, t = PAD + 3 - dx, TOP - dy; h = H - t; body = a[:h]; o = cv2.copyMakeBorder(body, 0, max(0, h - body.shape[0]), l, W - l - body.shape[1], cv2.BORDER_REPLICATE)     # sleeves go on to the sides, the jacket goes on downwards
    top = max(0, t); o = np.vstack([np.zeros((top, W, 4), np.float32), o])[:H]
    return o
def small(o): g = o[..., :3] + .5 * (1 - o[..., 3:]); return cv2.resize(g, (512, 448), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
if __name__ == '__main__':
    part, parts = int(sys.argv[1]), int(sys.argv[2]); L = sys.argv[3:] or list(SHOTS)
    J = [(s, x) for s in L for x in AT if not (x == 1 and s not in ('she45', 'he45', 'she12'))]
    K = {}; t0 = time.time()
    for s, x in J[part::parts]:
        a, b = SHOTS[s]
        for n in (a, b):
            if n not in K: o = load(n); K[n] = (small(o), o)
        if x == 0: o = K[a][1]
        elif x == 1: o = K[b][1]
        else: f, m = rife.flow(K[a][0], K[b][0], x); o = np.asarray(rife.blend(K[a][1], K[b][1], f, m))
        al = np.clip(o[..., 3:], 0, 1); rgb = np.where(al > .004, o[..., :3] / np.maximum(al, .004), 0); q = np.dstack([rgb[..., ::-1], al]).clip(0, 1) * 255; os.makedirs(D + f'stk/{s}', exist_ok=True)
        Image.fromarray((sticker(q.astype(np.float32), 9., (8, 11), .36) + .5).astype(np.uint8)).save(D + f'stk/{s}/{round(x * 1000):04d}.webp', quality=88, method=0)
    print(part, len(J[part::parts]), round(time.time() - t0), 's', flush=True)
