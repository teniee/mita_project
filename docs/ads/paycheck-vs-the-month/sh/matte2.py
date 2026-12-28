"""clean cut-outs: distance from the flat navy background -> trimap -> closed-form matting -> foreground colours without navy.
matte2.py width name...   reads up/<name>.png, writes cut/<name>.png (RGBA) and cut/t_<name>.jpg (check on red)"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, os, time, numpy as np, cv2; cv2.setNumThreads(1)
D = AD
def bgfit(I, sure):
    h, w = sure.shape; y, x = np.mgrid[0:h, 0:w].astype(np.float32); x = x / w * 2 - 1; y = y / h * 2 - 1; P = np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], -1).reshape(-1, 6); idx = np.where(sure.reshape(-1))[0][::29]; out = np.empty_like(I)
    for c in range(3): out[..., c] = (P @ np.linalg.lstsq(P[idx], I.reshape(-1, 3)[idx, c], rcond=None)[0]).reshape(h, w)
    return out
def big(m, area):
    n, l, s, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8); keep = s[:, 4] >= area; keep[0] = False; return keep[l]
def cut(I, P=None, lo=.036, hi=.10, two=False):
    g = cv2.GaussianBlur(I, (0, 0), 1.6); navy = (g[..., 2] > g[..., 0] + .055) & (g.max(2) < .42) & (g[..., 2] > g[..., 1] + .035); m = np.median(g[navy], 0); sure = np.abs(g - m).max(2) < .045
    for _ in range(3):
        B = bgfit(I, sure); D_ = g - B; u = B / np.linalg.norm(B, axis=2, keepdims=True); par = (D_ * u).sum(2); perp = np.sqrt(np.maximum((D_ ** 2).sum(2) - par ** 2, 0)); d = np.sqrt((np.where(par > 0, .42, .62) * par) ** 2 + perp ** 2); sure = d < .026   # the paint texture changes brightness, not hue
    teal = (g[..., 1] - g[..., 0]) - (B[..., 1] - B[..., 0])
    E = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    bg0 = big(cv2.morphologyEx(((d < lo) & (teal < .03)).astype(np.uint8), cv2.MORPH_OPEN, E(2)) > 0, 40); h, w = d.shape
    if P is None: fill, body = 90, np.zeros(d.shape, bool)
    else:
        n, l, s, c = cv2.connectedComponentsWithStats(bg0.astype(np.uint8), 8); out = np.array([k > 0 and (s[k, 1] < 3 or c[k, 1] < .42 * h or (two and s[k, 4] > 2500 and c[k, 0] < .72 * w)) for k in range(n)]); bg0 = out[l]; fill = 1500; body = (cv2.erode((P > .93).astype(np.uint8), E(5)) > 0) & ~bg0
    fg = ~big(~((d > hi) | body | (teal > .05)), fill); fg &= ~bg0; fg = big(cv2.erode(fg.astype(np.uint8), E(2)) > 0, 40); bg = cv2.erode(bg0.astype(np.uint8), E(2)) > 0
    T = np.full(d.shape, .5); T[fg] = 1; T[bg] = 0; return T, B, d, sure
# hand-drawn help where the jacket has the colour of the background: (sure person, sure background) in parts of width and height
HINT = {'duo0': ([[(.515, .8), (.79, .8), (.80, 1), (.505, 1)]], []), 'duo1': ([[(.585, .78), (.73, .78), (.73, 1), (.575, 1)]], [[(.53, .85), (.55, .85), (.55, 1), (.53, 1)]]),
        'duo3': ([[(.515, .82), (.80, .82), (.80, 1), (.505, 1)]], []), 'duo5': ([[(.522, .75), (.77, .75), (.77, 1), (.595, 1), (.57, .945), (.53, .885)]], [[(.41, .965), (.53, .965), (.55, 1), (.41, 1)]])}
if __name__ == '__main__':
    from pymatting import estimate_alpha_cf, estimate_foreground_ml
    W = int(sys.argv[1])
    for n in sys.argv[2:]:
        t = time.time(); im = cv2.imread(D + f'up/{n}.png')[..., ::-1]; h = round(W * im.shape[0] / im.shape[1]); I = cv2.resize(im, (W, h), interpolation=cv2.INTER_AREA).astype(np.float64) / 255
        P = cv2.imread(D + f'cut/p_{n}.png', 0); P = None if P is None else cv2.resize(P, (W, h)).astype(np.float32) / 255
        T, B, d, sure = cut(I, P, two=n.startswith('duo'));
        for v, L in zip((1, 0), HINT.get(n, ((), ()))): [cv2.fillPoly(T, [np.int32([(x * W, y * h) for x, y in q])], v) for q in L]
        a = estimate_alpha_cf(I, T, laplacian_kwargs={'epsilon': 1e-6}, cg_kwargs={'maxiter': 300, 'rtol': 1e-5}); a = np.clip((a - .03) / .94, 0, 1); F = np.clip(estimate_foreground_ml(I, a), 0, 1)
        os.makedirs(D + 'cut', exist_ok=True); cv2.imwrite(D + f'cut/{n}.png', (np.dstack([F[..., ::-1], a]) * 255 + .5).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])
        chk = F * a[..., None] + np.array([.957, .263, .212]) * (1 - a[..., None]); tv = np.dstack([T] * 3); cv2.imwrite(D + f'cut/t_{n}.jpg', (np.hstack([chk, tv])[..., ::-1] * 255).astype(np.uint8)); print(n, (W, h), 'unknown %.2f' % (T == .5).mean(), 'bg noise %.3f' % np.percentile(d[sure], 95), round(time.time() - t, 1), 's', flush=True)
