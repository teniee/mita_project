"""objects as stickers (cream edge, short shadow) -> pic/<name>.webp; for the evening of the 23rd also as pic/<name>_night.webp, in the colours the puppet has at night (film/puppet.js)
usage: things.py [name ...]   reads cut/props<k>.png"""
import sys, os, numpy as np, cv2; from PIL import Image; R = D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; sys.path.insert(0, R + '../paycheck-vs-the-month/sh'); from stick import sticker
THINGS = dict(candle=(0, 420), noodles=(1, 420), groceries=(2, 640), lamp=(3, 560), bag=(4, 480), plate=(5, 620))
def night(a):      # the same mixing as in the puppet's shader
    r = a[..., :3] / 255; m = np.stack([r @ [.56, .10, .02] + .008, r @ [.05, .62, .08] + .030, r @ [.05, .15, .82] + .085], -1); h, w = r.shape[:2]; l = np.linspace(1.14, .74, w)[None, :, None]; o = a.copy(); o[..., :3] = np.clip(r * .20 + m * l * .80, 0, 1) * 255; return o
def off(a):      # the lamp without its light: the glow of the shade is divided out, the weave of the cloth stays
    o = a.copy(); h, w = a.shape[:2]; s = np.zeros((h, w), np.float32); s[:int(.468 * h)] = 1; s = cv2.GaussianBlur(s, (0, 0), 1.2)[..., None]; rgb = a[..., :3]; al = a[..., 3:] / 255; low = cv2.GaussianBlur(rgb * al, (0, 0), 22) / np.maximum(cv2.GaussianBlur(al[..., 0], (0, 0), 22)[..., None], 1e-3); x = np.linspace(-1, 1, w)[None, :, None]; flat = np.array([176, 166, 150], np.float32) * (1 - .22 * np.abs(x) ** 1.6) * np.linspace(.92, 1.05, h)[:, None, None]
    o[..., :3] = np.where(s > 0, rgb * (1 - s) + np.clip(rgb / np.maximum(low, 1) * flat, 0, 255) * s, rgb); return o
def save(a, w, name, dark=0):
    p = 22; im = Image.fromarray((a + .5).clip(0, 255).astype(np.uint8)); im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS); o = Image.new('RGBA', (im.width + 2 * p, im.height + 2 * p)); o.paste(im, (p, p)); s = sticker(np.asarray(o).astype(np.float32).copy(), 9., (7, 10), .36); s = night(s) if dark else s; Image.fromarray((s + .5).clip(0, 255).astype(np.uint8)).save(R + f'pic/{name}.webp', quality=92, method=4); print(name, s.shape[1::-1], flush=True)
for n in sys.argv[1:] or THINGS:
    k, w = THINGS[n]; a = np.asarray(Image.open(D + f'cut/props{k}.png')).astype(np.float32); ys, xs = np.where(a[..., 3] > 60); a = a[max(0, ys.min() - 2):ys.max() + 3, max(0, xs.min() - 2):xs.max() + 3].copy()
    if n == 'lamp': save(a, w, 'lamp_on'); save(off(a), w, 'lamp_off', 1)
    else: save(a, w, n)
    if n == 'noodles': save(a, w, 'noodles_night', 1)
