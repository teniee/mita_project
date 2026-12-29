"""clean cut-outs from the plain grey background: distance from the background -> sure / unknown -> closed-form matting -> colours without grey.
cutgrey.py width name ...   reads up/<name>.png + cut/p_<name>.png, writes cut/<name>.png (RGBA) and cut/t_<name>.jpg (check on yellow)"""
import sys, os, time, numpy as np, cv2; from pymatting import estimate_alpha_cf, estimate_foreground_ml; cv2.setNumThreads(1); D = os.environ.get('FILM', os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'
W = int(sys.argv[1]); L = sys.argv[2:]
# where the picture holds a pale jar: no windows there (fractions of the picture)
JAR = {'night2': (.64, .20, .99, .90), 'day3': (.24, .66, .62, .99), 'night5': (.36, .62, .72, .99), 'hook0': [(369, 715), (627, 715), (612, 1040), (384, 1040)], 'hook1': [(786, 622), (996, 724), (900, 962), (704, 858)], 'hook2': [(60, 672), (318, 658), (336, 962), (100, 975)], 'hook3': [(62, 560), (316, 548), (345, 850), (100, 872)]}      # a box in fractions, or the corners in the 1200 wide picture
SOLID = {'props1': [(252, 441), (256, 372), (262, 320), (276, 268), (300, 222), (337, 187), (360, 168), (400, 148), (420, 135), (445, 127), (470, 126), (490, 133), (505, 150), (530, 168), (552, 185), (570, 215), (578, 245), (579, 275), (572, 305), (560, 332), (480, 358), (400, 385), (300, 425)]}      # the silver lid has the grey of the background
SILVER = ('gran',)      # silver hair has the grey of the background: there the net's outline decides, no windows between the curls
LOW = dict(man=.46)      # windows only above this height: white cuffs and collars are not background
EMPTY = {'props1': [(225, 95), (610, 95), (610, 232), (424, 244), (424, 330), (396, 404), (330, 480), (225, 480)]}      # grey between and behind things that must go
LIGHT = ('props2',)      # a light canopy with thin ribs: solid
if 'FILM' in os.environ: JAR = SOLID = {}      # these two belong to 'The 23rd is calling', the four others to 'RIP my budget'
else: SILVER = LIGHT = (); LOW = EMPTY = {}
E = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
def fit(I, sure):
    h, w = sure.shape; y, x = np.mgrid[0:h, 0:w].astype(np.float32); x = x / w * 2 - 1; y = y / h * 2 - 1; P = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], -1).reshape(-1, 6); idx = np.where(sure.reshape(-1))[0][::23]; return np.stack([(P @ np.linalg.lstsq(P[idx], I.reshape(-1, 3)[idx, c], rcond=None)[0]).reshape(h, w) for c in range(3)], -1)
for n in L:
    t = time.time(); im = cv2.imread(D + f'up/{n}.png')[..., ::-1]; h = round(W * im.shape[0] / im.shape[1]); I = cv2.resize(im, (W, h), interpolation=cv2.INTER_AREA).astype(np.float64) / 255; P = cv2.resize(cv2.imread(D + f'cut/p_{n}.png', 0), (W, h)).astype(np.float32) / 255; g = cv2.GaussianBlur(I, (0, 0), 1.6)
    sure = (np.abs(g - np.median(g[8:60, 8:60].reshape(-1, 3), 0)).max(2) < .05) & (P < .5); thing = n.startswith('props')
    for _ in range(3): B = fit(I, sure); d = np.abs(g - B).max(2); sure = (d < .03) & (P < .5)
    if thing:      # a soft grey shadow on the ground is background too
        ch = (g - B).max(2) - (g - B).min(2); lum = (g.mean(2) / B.mean(2)); soft = (ch < .045) & (lum > .62) & (lum < 1.03) & (P < .6); d = np.where(soft, 0, d)
    bg = cv2.morphologyEx((d < .045).astype(np.uint8), cv2.MORPH_OPEN, E(1)); k, l, s, c = cv2.connectedComponentsWithStats(bg, 8); edge = set(np.unique(np.concatenate([l[0], l[:, 0], l[:, -1]] + ([l[-1]] if thing else [])))) - {0}; keep = np.array([i in edge or (i > 0 and s[i, 4] > 30 and P[l == i].mean() < .85 and not thing) if s[i, 4] > 12 else False for i in range(k)]); bg = keep[l]
    fg = (d > .10) | (P > .97); q, l, s, _ = cv2.connectedComponentsWithStats((~fg).astype(np.uint8), 8); hole = np.array([i > 0 and s[i, 4] < 90 for i in range(q)]); fg |= hole[l]; fg &= ~bg; r = 3 if thing else 4; core = cv2.erode(fg.astype(np.uint8), E(r)) > 0; q, l, s, _ = cv2.connectedComponentsWithStats(core.astype(np.uint8), 8); core = (l == 1 + s[1:, 4].argmax()) | ((s[l, 4] > 400) & core)
    who = n.rstrip('0123456789'); silver = who in SILVER; top = LOW.get(who, 1)
    if not thing:      # the little windows between the curls: neutral and as light as the background or lighter, close to the outer edge, above the collar
        g1 = cv2.GaussianBlur(I, (0, 0), .7); far = cv2.distanceTransform((~bg).astype(np.uint8), cv2.DIST_L2, 5)
        sk = ((g1[..., 0] - g1[..., 2] > .16) & (g1[..., 0] > g1[..., 1] + .05) & (g1[..., 0] > .5) & (np.arange(h)[:, None] < .8 * h)).astype(np.uint8); sk = cv2.morphologyEx(sk, cv2.MORPH_OPEN, E(4)); q, l, s, _ = cv2.connectedComponentsWithStats(sk, 8); sk = (l == 1 + s[1:, 4].argmax()).astype(np.uint8); hull = np.zeros_like(sk)
        pad_ = 60; z = cv2.copyMakeBorder(sk, pad_, pad_, pad_, pad_, cv2.BORDER_CONSTANT, value=0); z = cv2.morphologyEx(z, cv2.MORPH_CLOSE, E(26))[pad_:-pad_, pad_:-pad_]; q, l, s, _ = cv2.connectedComponentsWithStats(1 - z, 8); face = (z > 0) | np.array([i > 0 and s[i, 4] < 60000 and s[i, 0] > 0 and s[i, 1] > 0 and s[i, 0] + s[i, 2] < W for i in range(q)])[l]; face = cv2.erode(face.astype(np.uint8), E(2)) > 0
        if isinstance(JAR.get(n), tuple): x0, y0, x1, y1 = JAR[n]; face[int(y0 * h):int(y1 * h), int(x0 * W):int(x1 * W)] |= P[int(y0 * h):int(y1 * h), int(x0 * W):int(x1 * W)] > .5
        elif n in JAR: face |= cv2.fillPoly(np.zeros_like(sk), [np.array(JAR[n], np.int32)], 1) > 0
        tel = cv2.morphologyEx(((g1[..., 2] - g1[..., 0] > .10) & (g1[..., 2] > .25)).astype(np.uint8), cv2.MORPH_OPEN, E(3)); tel = cv2.morphologyEx(tel, cv2.MORPH_CLOSE, E(12)); face |= tel > 0      # her phone has light spots
        win = ~face & (g1.mean(2) > B.mean(2) - .07) & (g1.max(2) - g1.min(2) < .085) & (far < 120) & (np.arange(h)[:, None] < min(.71, top) * h) & (not silver); q, l, s, _ = cv2.connectedComponentsWithStats(win.astype(np.uint8), 8); ok = np.array([i > 0 and s[i, 4] >= 5 for i in range(q)]); win = ok[l]; bg = bg | win; core = core & (cv2.dilate(win.astype(np.uint8), E(3)) == 0); keepwin = win
    T = np.full(d.shape, .5); T[core] = 1; T[cv2.erode(bg.astype(np.uint8), E(1)) > 0] = 0
    if silver: up_ = (np.arange(h)[:, None] < .62 * h) & np.ones(d.shape, bool); a1, a0 = cv2.erode((P > .5).astype(np.uint8), E(5)) > 0, cv2.dilate((P > .5).astype(np.uint8), E(5)) == 0; T[up_ & a1] = 1; T[up_ & a0] = 0; T[up_ & ~a1 & ~a0] = .5
    if n in EMPTY: m = cv2.fillPoly(np.zeros(d.shape, np.uint8), [np.array(EMPTY[n], np.int32)], 1) > 0; T[m & (g.max(2) - g.min(2) < .07)] = 0
    if n in LIGHT: m = cv2.erode(cv2.morphologyEx((g.mean(2) - B.mean(2) > .06).astype(np.uint8), cv2.MORPH_CLOSE, E(7)), E(2)) > 0; T[m] = 1
    if n in SOLID: m = cv2.fillPoly(np.zeros(d.shape, np.uint8), [np.array(SOLID[n], np.int32)], 1); i, o = cv2.erode(m, E(4)) > 0, cv2.dilate(m, E(4)) > 0; T[o & ~i & (T == 0)] = .5; T[i] = 1
    if not thing:      # below the collar everything inside the outline is solid (the light stripe of the jacket has nearly the grey of the background)
        T[keepwin] = 0; q, l, st, _ = cv2.connectedComponentsWithStats((d < .06).astype(np.uint8), 8); out = np.isin(l, [i for i in set(np.unique(np.concatenate([l[0], l[:int(.97 * h), 0], l[:int(.97 * h), -1]]))) - {0} if st[i, 4] > 3000]) & (d < .06)
        inside = cv2.distanceTransform((~out).astype(np.uint8), cv2.DIST_L2, 5) > 5; low = np.arange(h)[:, None] > .74 * h; low = np.repeat(low, W, 1)
        T[inside & low] = 1
    a = estimate_alpha_cf(I, T, laplacian_kwargs={'epsilon': 1e-6}, cg_kwargs={'maxiter': 260, 'rtol': 1e-5}); a = np.clip((a - .05) / .90, 0, 1)
    if not thing:      # hatched curls: the grey between the strokes is background, the strokes stay
        g2 = cv2.GaussianBlur(I, (0, 0), .5); c2 = g2.max(2) - g2.min(2); hair = ((I.max(2) < .32) & (I.max(2) - I.min(2) < .12)).astype(np.float32); zone = ~face & (cv2.blur(hair, (27, 27)) > .10) & (np.arange(h)[:, None] < min(.70, top) * h) & (not silver) & (cv2.distanceTransform((~bg).astype(np.uint8), cv2.DIST_L2, 5) < 150); x = np.clip((g2.mean(2) - (B.mean(2) - .27)) / .17, 0, 1) * (1 - np.clip((c2 - .07) / .05, 0, 1)); a = np.where(zone, np.minimum(a, 1 - x), a)
    F = np.clip(estimate_foreground_ml(I, a), 0, 1)
    cv2.imwrite(D + f'cut/{n}.png', (np.dstack([F[..., ::-1], a]) * 255 + .5).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 4]); chk = F * a[..., None] + np.array([1, .824, .373]) * (1 - a[..., None]); fm = np.dstack([face * .5 + T * .5, T, T]) if not thing else np.dstack([T] * 3); cv2.imwrite(D + f'cut/t_{n}.jpg', (np.hstack([chk, fm])[..., ::-1] * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 88]); print(n, (W, h), 'unknown %.2f' % (T == .5).mean(), round(time.time() - t, 1), 's', flush=True)
