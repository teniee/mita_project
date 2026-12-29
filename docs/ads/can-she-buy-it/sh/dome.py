"""her bun touches the upper edge of the picture: free space above, and the corners of the flat cut are taken away so that the top is round again"""
import numpy as np, sys; from PIL import Image; D = sys.argv[1]; PAD = 24
for k in range(6):
    a = np.asarray(Image.open(f'{D}/c_she{k}.png').convert('RGB')).astype(np.float32); h, w = a.shape[:2]; bg = np.median(a[4:70, 4:20].reshape(-1, 3), 0)
    o = np.empty((h + PAD, w, 3), np.float32); src = a[70:70 + PAD, 4:26]; tile = np.tile(src, (1, w // 22 + 1, 1))[:, :w]; plain = tile + (bg - np.median(src.reshape(-1, 3), 0)); o[:PAD] = plain; o[PAD:] = a
    dark = np.convolve((a[0:4].max(2).min(0) < 110).astype(float), np.ones(15) / 15, 'same') > .25; xs = np.where(dark)[0]; x0, x1 = xs.min() - 5, xs.max() + 5; c, r = (x0 + x1) / 2, (x1 - x0) / 2; H = min(13., .13 * (x1 - x0) + 2); x = np.arange(w)
    u = np.clip(np.abs(x - c) / r, 0, 1); cut = H * (1 - np.sqrt(1 - u ** 2.0)) + .5 + (.9 * np.sin(x / 3.1 + k) + .7 * np.sin(x / 1.9 + 2 * k)) * (u < 1)   # so many rows go away here
    for y in range(int(H) + 2): m = np.where(np.abs(x - c) <= r + 1, np.clip(cut - y, 0, 1), 0)[:, None]; o[PAD + y] = o[PAD + y] * (1 - m) + plain[y % PAD] * m
    Image.fromarray(o.clip(0, 255).astype(np.uint8)).save(f'{D}/d_she{k}.png'); print(k, 'from', x0, 'to', x1, 'corner', round(H, 1))
