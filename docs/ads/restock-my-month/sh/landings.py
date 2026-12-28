"""Does every little sound meet its picture?  For each landing: the moment the thing stops falling, seen in the finished film
(its pocket is held still by the camera's own numbers), against the moment its sound starts in the close-up track.
usage: landings.py film.mp4|dir_of_frames foley.wav [last beat]"""
import sys, os, glob, json, math, subprocess, numpy as np, soundfile as sf; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); import plan as P
D = json.loads(open(H + '/film/data.js').read()[len('const D = '):].rstrip().rstrip(';')); S = 1 / 3; w, h = round(1080 * S), round(1920 * S); FL = 60 / 36 * 1920 * S; F = sys.argv[1]; END = float(sys.argv[3]) if len(sys.argv) > 3 else 48
if os.path.isdir(F):
    from PIL import Image; mem = {}; pic = lambda f: mem.setdefault(f, np.asarray(Image.open(f'{F}/{f:04d}.jpg').convert('L').resize((w, h), Image.BOX), np.float32))
else: V = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', F, '-vf', f'scale={w}:{h}:flags=area,format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout, np.uint8).reshape(-1, h, w); pic = lambda f: V[f].astype(np.float32)
def camera(f): x, y, wd, tl, _, _ = P.cam(f / P.FPS / P.B); a = math.radians(tl); d = wd / 20.25 * 60; return np.array([x, y - math.sin(a) * d, .1 + math.cos(a) * d]), np.array([[1, 0, 0], [0, math.cos(a), math.sin(a)], [0, math.sin(a), -math.cos(a)]])
G = np.stack(np.meshgrid(np.linspace(-.27, .27, 24), np.linspace(-.25, .30, 24)), -1).reshape(-1, 2)
def pocket(f, x, y, z=.16):   # the same patch of the box in every frame
    o, M = camera(f); q = np.c_[G + [x, y], np.full(len(G), z)] - o; r = q @ M.T; u = r[:, 0] / r[:, 2] * FL + w / 2 - .5; v = -r[:, 1] / r[:, 2] * FL + h / 2 - .5; I = pic(f); i = np.clip(np.floor(v).astype(int), 0, h - 2); j = np.clip(np.floor(u).astype(int), 0, w - 2); a, b = v - i, u - j; ok = (u > 2) & (v > 2) & (u < w - 3) & (v < h - 3)
    return (I[i, j] * (1 - a) * (1 - b) + I[i, j + 1] * (1 - a) * b + I[i + 1, j] * a * (1 - b) + I[i + 1, j + 1] * a * b), ok
x, SR = sf.read(sys.argv[2]); e = (np.diff(x.mean(1), prepend=0) ** 2); k = SR // 500; e = np.sqrt(e[:len(e) // k * k].reshape(-1, k).mean(1)); out = []; items = [(i['n'], i['x'], i['y'], i['b']) for i in D['items'] if i['b'] < END]
for n, X, Y, b in items:
    t = P.T(b); f0 = round(t * P.FPS); d = []
    for f in range(f0 - 9, f0 + 8): (A, a), (B, c) = pocket(f - 1, X, Y), pocket(f, X, Y); m = a & c; d.append(np.abs(A - B)[m].mean() if m.sum() > 60 else np.nan)
    d = np.array(d); hi = np.nanmax(d[:11]); drop = next((i for i in range(int(np.nanargmax(d[:11])), len(d) - 1) if d[i + 1] < .45 * hi), None); tp = (f0 - 9 + drop) / P.FPS if drop is not None else np.nan
    i0 = int(round((t - .06) * 500)); seg = e[i0:i0 + 90]; base = np.median(e[max(0, i0 - 40):i0]) + 1e-7; q = int(np.argmax(seg)); st = q
    while st > 0 and seg[st - 1] > .25 * seg[q]: st -= 1
    ts = (i0 + st) / 500; out.append((ts - t, tp - t)); print(f'{n:<11} beat {b:5.2f}  sound {1000 * (ts - t):+5.0f} ms   picture at rest {1000 * (tp - t):+5.0f} ms')
o = np.array(out); print(f'{len(o)} landings; sound against plan: median {1000 * np.median(o[:, 0]):+.0f} ms, worst {1000 * np.abs(o[:, 0]).max():.0f}; picture against sound: median {1000 * np.nanmedian(o[:, 1] - o[:, 0]):+.0f} ms, worst {1000 * np.nanmax(np.abs(o[:, 1] - o[:, 0])):.0f} ms')
