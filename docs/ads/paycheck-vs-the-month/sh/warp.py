"""single pictures that were hit: spring-like wobble by a smooth warp.  warp.py part parts shot...  -> seq/<shot>/<frame>.webp at 60 frames a second, frame 0 = the moment of the hit"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, os, json, time, numpy as np, cv2; from PIL import Image; cv2.setNumThreads(1)
D = AD; pi = np.pi
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
spring = lambda t, f, d, ph=0.: 0. if t < 0 else float(np.exp(-t / d) * np.cos(2 * pi * f * t + ph))
def head(U, V, px, py, lo, hi, ang, dx, dy, sq):
    """inverse map of: squash the head towards the neck, turn it round the neck, push it. weight 1 above hi, 0 below lo"""
    w = ss(lo, hi, V); a = -ang * w; x, y = U - px - dx * w, V - py - dy * w; c, s = np.cos(a), np.sin(a); xr, yr = c * x - s * y, s * x + c * y; k = 1 - sq * w; return px + xr * (1 - .5 * sq * w) ** -1 * (1 - sq * w * .5) , py + yr / k
def turn(U, V, cx, cy, rx, ry, px, py, ang):
    w = 1 - ss(.55, 1., np.sqrt(((U - cx) / rx) ** 2 + ((V - cy) / ry) ** 2)); a = -ang * w; x, y = U - px, V - py; c, s = np.cos(a), np.sin(a); return px + c * x - s * y, py + s * x + c * y
def tyre(U, V, t):
    u, v = head(U, V, .49, .97, 1., .62, .035 * spring(t, 3.1, .22, -1.2), 0, .012 * spring(t, 4.4, .16), .15 * spring(t, 4.4, .15)); w = np.exp(-(((U - .49) / .2) ** 2 + ((V - .80) / .10) ** 2)); return u + w * .006 * np.sin(2 * pi * (V * 9 - t * 11)) * np.exp(-t / .3), v
def boxes(U, V, t):
    n = sum(spring(t - q, 5, .10) for q in (0, .15, .30)); u, v = head(U, V, .62, .80, .86, .58, .05 * spring(t, 3.2, .2, -1.), 0, .022 * n, .05 * n)
    u, v = turn(u, v, .05, .60, .20, .38, .1, .95, .10 * np.sin(2 * pi * 4.2 * t)); return turn(u, v, .93, .80, .20, .30, .9, 1.0, -.10 * np.sin(2 * pi * 4.2 * t + .8))
def slice_(U, V, t):
    u, v = head(U, V, .60, .74, .80, .56, .11 * spring(t, 3.4, .17), .030 * spring(t, 3.4, .16), 0, .02 * spring(t, 5, .1)); w = np.exp(-(((U - .56) / .10) ** 2 + ((V - .50) / .12) ** 2)); return u + w * .009 * np.sin(2 * pi * (V * 7 - t * 12)) * np.exp(-t / .22), v
def speaker(U, V, t):
    on = min(1., t / .05); u, v = head(U, V, .42, .76, .84, .60, .03 * np.sin(2 * pi * 6 * t) - .035, -.012 + .006 * np.sin(2 * pi * 17 * t), 0, 0)
    w = (1 - ss(.38, .66, U)) * (1 - ss(.55, .74, V)) * on; u = u + w * .014 * np.sin(2 * pi * (U / .13 + 7 * t)); v = v + w * .011 * np.sin(2 * pi * (U / .11 + 8 * t) + 1.)
    r = np.sqrt(((U - .935) / .085) ** 2 + ((V - .36) / .17) ** 2); k = (1 - ss(.7, 1.1, r)) * .16 * abs(np.sin(2 * pi * (7 / 3) * t)); return u - (U - .935) * k, v - (V - .36) * k
def cat(U, V, t):
    u, v = head(U, V, .56, .84, .88, .62, -.055 * spring(t, 2.9, .24) + .012 * np.sin(2 * pi * 1.3 * t), 0, .010 * spring(t, 4, .15), .07 * spring(t, 4, .14))
    return turn(u, v, .16, .16, .30, .36, .24, .44, .13 * np.sin(2 * pi * 1.75 * t + .4))
def flowers(U, V, t):
    u, v = head(U, V, .36, .84, .88, .62, -.075 * spring(t, 3.2, .18), -.022 * spring(t, 3.2, .17), 0, 0); return turn(u, v, .68, .52, .46, .62, .62, 1.0, .07 * spring(t, 4.1, .2, 1.))
SH = {'g_tyre': ('gags20', tyre, 62), 'g_boxes': ('gags21', boxes, 40), 'g_pizza': ('gags22', slice_, 40), 'g_speaker': ('gags23', speaker, 40), 'g_cat': ('gags24', cat, 62), 'g_flowers': ('gags25', flowers, 40)}
if __name__ == '__main__':
    part, parts = int(sys.argv[1]), int(sys.argv[2])
    for s in sys.argv[3:]:
        n, f, N = SH[s]; a = cv2.imread(D + f'cut/{n}.png', -1).astype(np.float32); a[..., :3] *= a[..., 3:] / 255; H, W = a.shape[:2]; os.makedirs(D + 'seq/' + s, exist_ok=True); V, U = np.mgrid[0:H, 0:W].astype(np.float32); U /= W; V /= H; t0 = time.time()
        if part == 0: json.dump(dict(w=W, h=H, n=N), open(D + f'seq/{s}/index.json', 'w'))
        for i in range(part, N, parts):
            u, v = f(U, V, i / 60); o = cv2.remap(a, np.float32(u * W), np.float32(v * H), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101); al = np.clip(o[..., 3:], 0, 255); rgb = np.where(al > 1, o[..., :3] * 255 / np.maximum(al, 1), 0)
            Image.fromarray(np.clip(np.dstack([rgb[..., ::-1], al]) + .5, 0, 255).astype(np.uint8)).save(D + f'seq/{s}/{i:05d}.webp', quality=93, method=0)
        print(s, part, round(time.time() - t0), 's', flush=True)
