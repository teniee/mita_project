"""objects as stickers (cream edge, short shadow) and the pieces of MITA's real card -> pic/*.webp"""
import sys, os, numpy as np; D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; sys.path.insert(0, D + '../paycheck-vs-the-month/sh'); from PIL import Image; from stick import sticker
for k, name, w in ((0, 'sneaker', 760), (1, 'ticket', 760), (2, 'house', 300), (3, 'car', 340), (4, 'bulb', 190), (5, 'phone', 170)):
    im = Image.open(D + f'cut/things{k}.png'); a = np.asarray(im)[..., 3]; ys, xs = np.where(a > 60); im = im.crop((xs.min() - 2, ys.min() - 2, xs.max() + 3, ys.max() + 3)); h = round(im.height * w / im.width); im = im.resize((w, h), Image.LANCZOS); p = 26 if w > 400 else 18; o = Image.new('RGBA', (w + 2 * p, h + 2 * p)); o.paste(im, (p, p)); q = np.asarray(o).astype(np.float32).copy()
    r = (11, (9, 13)) if w > 400 else (7, (4, 6)); s = Image.fromarray((sticker(q, float(r[0]), r[1], .38) + .5).astype(np.uint8)); s.save(D + f'pic/{name}.webp', quality=93, method=4); print(name, s.size)
E = Image.open(D + 'look/she_inline.png').convert('RGB'); F = Image.open(D + 'look/she_fullscreen.png').convert('RGB'); c = lambda im, x0, y0, x1, y1: im.crop(tuple(round(v * 3) for v in (x0, y0, x1, y1)))
for n, im in (('card_top', c(E, 4, 54, 386, 140)), ('cal', c(F, 16, 962, 414, 1277))): im.save(D + f'pic/{n}.png'); print(n, im.size)
