import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys; sys.path.insert(0, AD + 'sh'); import numpy as np, cv2; from PIL import Image; from stick import sticker; D = AD
def cut(name, u0, u1, v0, v1, out, W=None):
    a = np.asarray(Image.open(D + f'cut/{name}.png').convert('RGBA')).astype(np.float32); h, w = a.shape[:2]; c = a[int(v0 * h):int(v1 * h), int(u0 * w):int(u1 * w)].copy(); m = (c[..., 3] > 100).astype(np.uint8); n, l, s, _ = cv2.connectedComponentsWithStats(m); k = 1 + s[1:, 4].argmax(); c[..., 3] *= cv2.dilate((l == k).astype(np.uint8), np.ones((5, 5)))
    c = np.pad(c, ((26, 26), (0, 26), (0, 0))); o = sticker(c, 9.); Image.fromarray((o + .5).astype(np.uint8)).save(D + f'spr/{out}.png'); print(out, o.shape)
cut('round20', 0, .372, .26, .69, 'glove')
