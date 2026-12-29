"""how far the shoulders of every picture are from the first picture of the same person (lower part of the picture, whole pixels at 1200 wide)"""
import cv2, numpy as np; import os; D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/cut/'
def load(n, H): a = cv2.imread(D + n + '.png', -1).astype(np.float32); a = a[:H]; return a[..., :3] * a[..., 3:] / 255 + 127 * (1 - a[..., 3:] / 255)
for who, H, box in (('she', 1240, (470, 1010, 730, 1235)), ('he', 1192, (330, 1000, 870, 1188))):
    A = load(who + '0', H); x0, y0, x1, y1 = box; T = A[y0:y1, x0:x1]
    for k in range(6): B = load(f'{who}{k}', H); r = cv2.matchTemplate(B[y0 - 40:H, :], T[: H - y0 - 45 if H - y0 - 45 < y1 - y0 else y1 - y0], cv2.TM_CCOEFF_NORMED); _, v, _, (x, y) = cv2.minMaxLoc(r); print(who, k, 'dx', x - x0, 'dy', y - 40, 'match %.2f' % v)
