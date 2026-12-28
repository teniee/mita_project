"""cut the sheets into cells: find the white gutters, trim, save as PNG"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import numpy as np, sys; from PIL import Image
D = AD
def runs(v):
    r, s = [], None
    for i, x in enumerate(list(v) + [False]):
        if x and s is None: s = i
        if not x and s is not None: r.append((s, i)); s = None
    return r
for name, nx, ny in (('punch', 3, 1), ('cake_ko', 3, 2), ('friend', 3, 2), ('round2', 3, 2), ('gags2', 3, 2), ('crowd', 3, 2), ('duo', 3, 2)):
    a = np.asarray(Image.open(D + f'img/{name}.png').convert('RGB')).astype(np.int16); H, W = a.shape[:2]
    w = a.min(2) > 225; cols = w.mean(0) > .9; rows = w.mean(1) > .9
    gx = [g for g in runs(cols)]; gy = [g for g in runs(rows)]
    xs = [r for r in runs(~cols) if r[1] - r[0] > 300]; ys = [r for r in runs(~rows) if r[1] - r[0] > 300]
    print(name, 'x', xs, 'y', ys); assert len(xs) == nx and len(ys) == ny, name
    k = 0
    for y0, y1 in ys:
        for x0, x1 in xs:
            m = 3; c = a[y0 + m:y1 - m, x0 + m:x1 - m].astype(np.uint8); Image.fromarray(c).save(D + f'img/c_{name}{k}.png'); k += 1
