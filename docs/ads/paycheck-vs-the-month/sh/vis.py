"""the friend's mouth shapes and the steps between them (no cut-out, the dark background stays).  vis.py part parts -> seq/friend/<a><b>_<t>.jpg"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, os, json, numpy as np, cv2; sys.path.insert(0, AD + 'sh'); cv2.setNumThreads(1); import torch; torch.set_num_threads(1); import rife
D = AD; part, parts = int(sys.argv[1]), int(sys.argv[2]); W, H = 1280, 1280; os.makedirs(D + 'seq/friend', exist_ok=True)
S = [cv2.resize(cv2.imread(D + f'img/c_friend{k}.png'), (512, 512), interpolation=cv2.INTER_AREA).astype(np.float32)[..., ::-1].copy() / 255 for k in range(6)]; B = [cv2.resize(cv2.imread(D + f'up/friend{k}.png'), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 for k in range(6)]
J = [(k, k, 0) for k in range(6)] + [(a, b, t) for a, b in ((0, 1), (0, 2), (0, 3), (0, 4), (1, 2), (1, 3), (2, 3), (1, 4), (2, 4), (3, 4), (4, 5)) for t in (15, 30, 45, 60, 75, 90)]
for a, b, t in J[part::parts]:
    if a == b: o = B[a]
    else: f, m = rife.flow(S[a], S[b], t / 100); o = rife.blend(B[a], B[b], f, m)
    cv2.imwrite(D + f'seq/friend/{a}{b}_{t:02d}.jpg', (np.clip(o, 0, 1) * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
print('ok', part)
