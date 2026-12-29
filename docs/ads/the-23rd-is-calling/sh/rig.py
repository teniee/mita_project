"""The puppet: for every pose, where each point of the picture comes from when the jaw moves (JAW) and when the eyelids move (EYE).
Backward maps in half floats, one point every two pixels of the 1200 wide picture; made from the 478 points of the face.
rig.py name ...  reads cut/<name>.png + face/<name>.npy -> stk/<name>.webp (sticker), film/rig/<name>.bin + film/rig.js   (in the folder FILM, if it is set)"""
import sys, os, json, numpy as np, cv2; from PIL import Image; HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; D = os.environ.get('FILM', HOME).rstrip('/') + '/'; os.makedirs(D + 'stk', exist_ok=True); sys.path.insert(0, HOME + '../paycheck-vs-the-month/sh'); from stick import sticker
JAW = [0., .1, .2, .32, .45, .6, .75, .9, 1., 1.12, 1.25]; LID = [0., .3, .55, .8, 1.]; PAD = 110; TOP = 40
IU, IL = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308], [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308]; OU, OL = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291], [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291]
CHIN = [58, 172, 136, 150, 149, 176, 148, 152, 377, 400, 378, 379, 365, 397, 288]
EYES = [([33, 246, 161, 160, 159, 158, 157, 173, 133], [33, 7, 163, 144, 145, 153, 154, 155, 133], [70, 63, 105, 66, 107], [46, 53, 52, 65, 55]), ([362, 398, 384, 385, 386, 387, 388, 466, 263], [362, 382, 381, 380, 374, 373, 390, 249, 263], [336, 296, 334, 293, 300], [285, 295, 282, 283, 276])]
NECK = {'day3': .035, 'night5': .03}      # a jar right under the chin must not move with the skin
STILL = ('she7', 'she8')      # something red held against the cheek does not move with the jaw
sm = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
def curve(P, x, ends=None):      # a smooth height over x through the points
    P = P[np.argsort(P[:, 0])]; return np.interp(x, P[:, 0], P[:, 1])
def smooth(a, s): return cv2.GaussianBlur(a.astype(np.float32).reshape(1, -1), (0, 0), s).ravel() if s > 0 else a
JAR = {'day3': (505, 128, 886, 18), 'night5': (600, 140, 872, 20)}      # the upper rim of a jar under the chin: middle, half width, height, sag
FLAME = {'day3': (484, 520, 893, 976), 'night5': (574, 622, 830, 912)}      # painted flames are taken out (the film draws a live one): each row goes from its left to its right neighbour
def clean(n, im):
    if n in FLAME:
        x0, x1, y0, y1 = FLAME[n]; a = im[y0:y1, x0 - 3:x0].astype(np.float32).mean(1, keepdims=True); b = im[y0:y1, x1:x1 + 3].astype(np.float32).mean(1, keepdims=True); k = np.linspace(0, 1, x1 - x0)[None, :, None]; im[y0:y1, x0:x1] = a * (1 - k) + b * k
    if n == 'day3': o = im[..., :3].copy(); cv2.line(o, (503, 936), (502, 974), (48, 40, 38), 7, cv2.LINE_AA); im[..., :3] = o
    return im
def sides(a, x0=52, x1=12):      # where the picture cuts a shoulder off, the shoulder ends in a round contour of its own
    h, w = a.shape[:2]; y = np.arange(h, dtype=np.float32)
    for flip in (0, 1):
        b = a[:, ::-1] if flip else a; col = b[:, x0, 3] > 128
        if not col[int(h * .7):].any(): continue
        r = int(np.argmax(np.convolve(col.astype(int), np.ones(40), 'valid') >= 40)); f = np.where(y < r, x0, x1 + (x0 - x1) * np.exp(-(np.maximum(y - r, 0) / 95) ** 1.25)); X = np.arange(w)[None]; cov = np.clip(X - f[:, None] + .5, 0, 1); ink = np.clip(3.2 - np.abs(X - f[:, None] - 2.5) + .5, 0, 1) * (y >= r - 2)[:, None] * (b[..., 3] > 60); b[..., :3] = b[..., :3] * (1 - ink[..., None]) + np.array([34, 26, 28]) * ink[..., None]; b[..., 3] *= cov
    return a
def rig(n):
    im = clean(n, cv2.imread(D + f'cut/{n}.png', -1)); H, W = im.shape[:2]; P = np.load(D + f'face/{n}.npy') * [W, H]; up = P[10] - P[152]; ang = np.arctan2(up[0], -up[1]); c, s = np.cos(ang), np.sin(ang); C = P[1].copy()      # the axis of the face
    R = np.array([[c, s], [-s, c]]); L = (P - C) @ R.T                      # upright coordinates: u to the right, v down, 0 at the tip of the nose
    fw, fh = np.ptp(L[:, 0]), np.ptp(L[:, 1]); info = dict(w=W, h=H, ang=round(float(ang), 4), nose=[round(float(v), 1) for v in C], fw=round(float(fw), 1), fh=round(float(fh), 1))
    def field(box, fn, step=2):      # box in picture pixels; fn(u, v) -> source (u, v)
        x0, y0, x1, y1 = box; xs, ys = np.arange(x0, x1, step) + step / 2, np.arange(y0, y1, step) + step / 2; X, Y = np.meshgrid(xs, ys); u = (X - C[0]) * c + (Y - C[1]) * s; v = -(X - C[0]) * s + (Y - C[1]) * c; return X, Y, u, v
    # --- jaw
    up_in, lo_in, chin = L[IU], L[IL], L[CHIN]; nose = L[2][1]; cx = (L[78][0] + L[308][0]) / 2; mw = L[308][0] - L[78][0]; g0 = float((lo_in[:, 1] - np.interp(lo_in[:, 0], up_in[:, 0], up_in[:, 1])).max()); lip = float(L[17][1] - L[14][1])
    bx = [C + R.T @ np.array(q) for q in ((-fw * .56, nose - 8), (fw * .56, nose - 8), (-fw * .56, L[152][1] + fh * .30), (fw * .56, L[152][1] + fh * .30))]; bx = np.array(bx); box = [int(max(0, bx[:, 0].min())) // 2 * 2, int(max(0, bx[:, 1].min())) // 2 * 2, int(min(W, bx[:, 0].max())) // 2 * 2, int(min(H, bx[:, 1].max())) // 2 * 2]
    X, Y, u, v = field(box, None); q = np.linspace(-fw * .75, fw * .75, 1500); vu, vl = smooth(curve(up_in, q), 3), smooth(curve(lo_in, q), 3); inside = sm((np.minimum(q - L[78][0], L[308][0] - q)) / (mw * .05) + .1); gap = np.maximum(0, vl - vu) * inside; mid = (vu + vl) / 2; vu = np.where(gap > 0, vu, mid); vl = vu + gap
    vc = smooth(curve(chin, q), 20); vc = np.maximum(vc, vl + 30); jh = np.exp(-((q - cx) / (fw * .30)) ** 2)                   # the chin goes with the jaw
    maps = []; calm = 1.
    if n in STILL: b_, g_, r_ = [im[..., i].astype(np.float32) for i in range(3)]; red = ((r_ - np.maximum(g_, b_) > 90) & (np.minimum(g_, b_) < 70) & (im[..., 3] > 128)).astype(np.uint8); red = cv2.morphologyEx(cv2.morphologyEx(red, cv2.MORPH_OPEN, np.ones((9, 9))), cv2.MORPH_CLOSE, np.ones((75, 75))); num, lab, st_, _ = cv2.connectedComponentsWithStats(red); red = (lab == 1 + int(np.argmax(st_[1:, 4]))).astype(np.uint8); calm = 1 - cv2.GaussianBlur(cv2.dilate(red, np.ones((13, 13))).astype(np.float32), (0, 0), 5)[box[1]:box[3]:2, box[0]:box[2]:2]; print(n, 'held still:', int(red.sum()))
    for k in JAW:
        d = (1 - k) * gap; du, dl = .16 * d, -.84 * d; dj = -(1 - k) * g0 * (0 if n in JAR else .62) * jh; out = np.empty(u.shape + (2,), np.float32); iu = np.clip((u + fw * .75) / (fw * 1.5) * 1499, 0, 1499); a = iu.astype(int); vis = np.minimum(1, k)
        f = lambda z: np.interp(u.ravel(), q, z).reshape(u.shape); U, LO, G, DU, DL, DJ, VC = map(f, (vu, vl, gap, du, dl, dj, vc)); n0 = nose; v1u, v1l, v1c = U + DU, LO + DL, VC + DJ; end = VC + (NECK.get(n, .24) * fh)
        g1 = np.maximum(v1l - v1u, 1e-3); part = .55; comp = 1 + .35 * (1 / max(k, .12) - 1) if k < 1 else 1 / k; sv = np.where(v < n0, v, 0.)
        sv = np.where((v >= n0) & (v < v1u), n0 + (v - n0) * (U - n0) / np.maximum(v1u - n0, 1), sv)                                 # the upper lip
        t = v - v1u; top = U + np.minimum(t * comp, G * part); low = LO - np.minimum((v1l - v) * comp, G * (1 - part)); sv = np.where((v >= v1u) & (v < v1l), np.where(t < g1 * part, top, low), sv)
        sv = np.where((v >= v1l) & (v < v1c), LO + (v - v1l) * (VC - LO) / np.maximum(v1c - v1l, 1), sv); sv = np.where((v >= v1c) & (v < end), VC + (v - v1c) * (end - VC) / np.maximum(end - v1c, 1), sv); sv = np.where(v >= end, v, sv)
        dv = sv - v; edge = sm((fw * .56 - np.abs(u)) / (fw * .10)); dv = dv * edge * calm; out[..., 0] = -dv * s; out[..., 1] = dv * c
        if n in JAR: jx, jw, jy, sag = JAR[n]; e = (X - jx) / jw; rim = jy + sag * e * e; col = np.abs(e) < 1.03; below = col & (Y >= rim - 1); out[below] = 0; ab = col & (Y < rim - 1); out[..., 1] = np.where(ab, np.minimum(Y + out[..., 1], rim - 3) - Y, out[..., 1])
        maps.append(out)                                              # back to picture axes: (u, v) = R (x, y)
    f = lambda z: np.interp(u.ravel(), q, z).reshape(u.shape); inner = sm((v - f(vu)) / 3 + .5) * sm((f(vl) - v) / 3 + .5) * (f(gap) > 1.5)
    J = np.stack(maps).astype(np.float16); info['jaw'] = dict(box=box, n=len(JAW), size=[J.shape[2], J.shape[1]], gap=round(g0, 1), mouth=[round(float(z), 1) for z in (C + R.T @ np.array([cx, (L[13][1] + L[14][1]) / 2]))], mw=round(float(mw), 1))
    # --- eyelids
    pts = np.concatenate([L[a + b + br + bb] for a, b, br, bb in EYES]); u0, u1, w0, w1 = pts[:, 0].min() - 34, pts[:, 0].max() + 34, pts[:, 1].min() - 20, pts[:, 1].max() + 26; bx = np.array([C + R.T @ np.array(q_) for q_ in ((u0, w0), (u1, w0), (u0, w1), (u1, w1))]); boxe = [int(max(0, bx[:, 0].min())) // 2 * 2, int(max(0, bx[:, 1].min())) // 2 * 2, int(min(W, bx[:, 0].max())) // 2 * 2, int(min(H, bx[:, 1].max())) // 2 * 2]
    X, Y, u, v = field(boxe, None); E = []
    for b in LID:
        dv = np.zeros(u.shape, np.float32)
        for a_, b_, br, bb in EYES:
            A, B_ = L[a_], L[b_]; e0, e1 = min(A[0, 0], A[-1, 0]), max(A[0, 0], A[-1, 0]); T, Z = curve(A, u.ravel()).reshape(u.shape), curve(B_, u.ravel()).reshape(u.shape); BR = np.minimum(curve(L[bb], u.ravel()).reshape(u.shape) + 4, T - 16); m = sm(np.minimum(u - e0 + 10, e1 + 10 - u) / 16)
            open_ = np.maximum(Z - T, 0); T1 = T + b * np.where(open_ > 0, open_ + .013 * fh * sm(open_ / 14), 0); lash = 5.; T0 = T + lash; T1l = T1 + lash * (1 - b * .4)      # the dark line of the lashes moves with the lid
            sv = np.where((v > BR) & (v < T1l), BR + (v - BR) * (T0 - BR) / np.maximum(T1l - BR, 1), v); dv += (sv - v) * m
        E.append(np.stack([-dv * s, dv * c], -1))
    E = np.stack(E).astype(np.float16); info['eye'] = dict(box=boxe, n=len(LID), size=[E.shape[2], E.shape[1]]); ctr = lambda ids: [round(float(z), 1) for z in P[ids].mean(0)]; info['brow'] = [ctr(EYES[0][2] + EYES[0][3]), ctr(EYES[1][2] + EYES[1][3])]
    M = (np.clip(inner, 0, 1) * 255).astype(np.uint8); os.makedirs(D + 'film/rig', exist_ok=True); open(D + f'film/rig/{n}.bin', 'wb').write(J.tobytes() + E.tobytes() + M.tobytes())
    # --- the sticker, with free space for the edge; the body goes on to the sides and downwards
    a = im.astype(np.float32); a = sides(a[2:H - 3, 3:-3].copy()); o = cv2.copyMakeBorder(a, 0, 40, PAD + 3, PAD + 3, cv2.BORDER_REPLICATE); o = np.vstack([np.zeros((TOP + 2, o.shape[1], 4), np.float32), o]); q_ = o[..., [2, 1, 0, 3]].copy(); st = sticker(q_, 9., (8, 11), .36); Image.fromarray((st + .5).astype(np.uint8)).save(D + f'stk/{n}.webp', quality=93, method=3); info['pad'] = [PAD, TOP]; info['size'] = [int(st.shape[1]), int(st.shape[0])]; return info
if __name__ == '__main__':
    J = D + 'film/rig.json'; I = json.load(open(J)) if os.path.exists(J) else {}
    for n in sys.argv[1:]: I[n] = rig(n); print(n, I[n]['size'], 'gap', I[n]['jaw']['gap'], 'jaw box', I[n]['jaw']['box'], 'eye box', I[n]['eye']['box'], flush=True)
    json.dump(I, open(J, 'w')); open(D + 'film/rig.js', 'w').write('const RIG = ' + json.dumps(I, separators=(',', ':')) + ';\n')
