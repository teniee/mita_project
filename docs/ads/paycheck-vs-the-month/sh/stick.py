"""every cut-out frame becomes a sticker: cream contour and a short hard shadow baked in.  stick.py part parts shot... -> stk/<shot>/<frame>.webp + index.json"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, os, json, time, shutil, numpy as np, cv2; from PIL import Image; cv2.setNumThreads(1); D = AD
CREAM, NAVY = np.array([255, 249, 240], np.float32), np.array([13, 30, 46], np.float32)
def sticker(a, r=10., off=(9, 13), sh=.42):
    al = a[..., 3] / 255; H, W = al.shape; m = (al > .42).astype(np.uint8); n, l, st, _ = cv2.connectedComponentsWithStats(m); keep = np.zeros(n, bool); keep[1:] = st[1:, 4] > 260; big = keep[l].astype(np.uint8)
    d = cv2.distanceTransform(1 - big, cv2.DIST_L2, 5); o = np.clip(r + .5 - d, 0, 1).astype(np.float32); s = cv2.warpAffine(o, np.float32([[1, 0, off[0]], [0, 1, off[1]]]), (W, H)); s = cv2.GaussianBlur(s, (0, 0), 2.2) * sh
    rgb = a[..., :3]; ca = al[..., None]; oa = o[..., None]; sa = s[..., None]; A = sa * (1 - oa) + oa; C = (NAVY * sa * (1 - oa) + CREAM * oa); C = C * (1 - ca) + rgb * ca; A = A * (1 - ca) + ca; return np.dstack([np.where(A > .002, C / np.maximum(A, .002), 0), A * 255]).clip(0, 255)
if __name__ == '__main__':
    part, parts = int(sys.argv[1]), int(sys.argv[2])
    for s in sys.argv[3:]:
        ix = json.load(open(D + f'seq/{s}/index.json')); os.makedirs(D + 'stk/' + s, exist_ok=True); F = [round(p * 1e4) for p in ix['at']] if 'at' in ix else list(range(ix['n'])); t0 = time.time()
        if part == 0: json.dump(ix, open(D + f'stk/{s}/index.json', 'w'))
        for k in F[part::parts]:
            a = np.asarray(Image.open(D + f'seq/{s}/{k:05d}.webp').convert('RGBA')).astype(np.float32).copy()
            if s == 'cake' and (k < 3500 or k > 13000):  # the dark halo round the little flames
                h, w = a.shape[:2]; y0, y1, x0, x1 = (0, int(.26 * h), int(.70 * w), w) if k < 3500 else (0, int(.105 * h), int(.55 * w), int(.74 * w)); q = a[y0:y1, x0:x1]; warm = np.clip((q[..., 0] - np.maximum(q[..., 2], 40) - 40) / 50, 0, 1); lum = np.clip((q[..., :3].max(2) - 150) / 60, 0, 1); keep = cv2.GaussianBlur(cv2.morphologyEx(np.maximum(warm * np.clip((q[..., 0] - 120) / 50, 0, 1), lum), cv2.MORPH_CLOSE, np.ones((9, 9))), (0, 0), 1.); q[..., 3] *= keep
            Image.fromarray((sticker(a) + .5).astype(np.uint8)).save(D + f'stk/{s}/{k:05d}.webp', quality=92, method=0)
        print(s, part, len(F[part::parts]), round(time.time() - t0), 's', flush=True)
