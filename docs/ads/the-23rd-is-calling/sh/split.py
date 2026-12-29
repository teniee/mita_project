"""cut a sheet of 3 x 2 pictures along its white gutters.  split.py name ...   img/<name>.png -> tile/c_<name>0..5.png"""
import sys, os, numpy as np; from PIL import Image; D = os.environ.get('FILM', os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'; os.makedirs(D + 'tile', exist_ok=True)
def runs(v):
    r, s = [], None
    for i, x in enumerate(list(v) + [False]):
        if x and s is None: s = i
        if not x and s is not None: r.append((s, i)); s = None
    return r
for name in sys.argv[1:]:
    a = np.asarray(Image.open(D + f'img/{name}.png').convert('RGB')).astype(np.int16); white = a.min(2) > 240
    X = [r for r in runs(~(white.mean(0) > .9)) if r[1] - r[0] > 200]; Y = [r for r in runs(~(white.mean(1) > .9)) if r[1] - r[0] > 200]; print(name, X, Y)
    for j, (y0, y1) in enumerate(Y):
        for i, (x0, x1) in enumerate(X): Image.fromarray(a[y0 + 2:y1 - 2, x0 + 2:x1 - 2].astype(np.uint8)).save(D + f'tile/c_{name}{3 * j + i}.png')
