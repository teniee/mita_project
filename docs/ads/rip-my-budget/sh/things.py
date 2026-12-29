"""objects as stickers (cream edge, short shadow) -> pic/<name>.webp; the light umbrella is dyed: black for the funeral, the four colours of MITA for the party
usage: FILM=<folder with cut/> things.py [name ...]   reads cut/props<k>.png"""
import sys, os, numpy as np, cv2; from PIL import Image; HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; D = os.environ.get('FILM', HOME).rstrip('/') + '/'; sys.path.insert(0, HOME + '../paycheck-vs-the-month/sh'); from stick import sticker
THINGS = dict(legs=(0, 470), boots=(1, 560), umbrella=(2, 760), bouquet=(3, 460), stone=(4, 700), brunch=(5, 620))
DYE = dict(black=(47, 51, 62), red=(244, 67, 54), purple=(107, 115, 255), teal=(20, 184, 166), yellow=(255, 210, 95))
def dye(a, c):      # the cloth is what is light and grey; its folds and seams stay, the pole and the tips keep their black
    rgb, al = a[..., :3], a[..., 3:]; l = rgb.mean(-1, keepdims=True); light = np.clip((l - 70) / 60, 0, 1); f = np.clip(l / 205, .30, 1.16); o = a.copy(); C = np.array(c, np.float32); t = C * f; t = np.where(f > 1, C + (255 - C) * (f - 1) * 1.9, t); o[..., :3] = rgb * (1 - light) + t.clip(0, 255) * light; return o
def save(a, w, name, top=0):      # top: the picture is cut there and goes on
    p = 22; im = Image.fromarray((a + .5).clip(0, 255).astype(np.uint8)); im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS); o = np.asarray(im).astype(np.float32); o = cv2.copyMakeBorder(o, 60 if top else 0, 0, 0, 0, cv2.BORDER_REPLICATE); o = cv2.copyMakeBorder(o, 0 if top else p, p, p, p, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)); s = sticker(o.copy(), 9., (7, 10), .36); s = s[40:] if top else s; Image.fromarray((s + .5).clip(0, 255).astype(np.uint8)).save(HOME + f'pic/{name}.webp', quality=92, method=4); print(name, s.shape[1::-1], flush=True)
for n in sys.argv[1:] or THINGS:
    k, w = THINGS[n]; a = np.asarray(Image.open(D + f'cut/props{k}.png')).astype(np.float32); ys, xs = np.where(a[..., 3] > 60); y0 = max(0, ys.min() - 2) if n != 'legs' else 6; a = a[y0:ys.max() + 3, max(0, xs.min() - 2):xs.max() + 3].copy()
    if n == 'umbrella':
        for c in DYE: save(dye(a, DYE[c]), w, 'umbrella_' + c)
    else: save(a, w, n, n == 'legs')
