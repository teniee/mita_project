"""Looks for single frames that do not belong: sparkles, jumps of light, frames in the wrong place.
Every frame against the mean of its two neighbours, whole picture and worst tile.  usage: steady.py dir first last"""
import sys, numpy as np; from PIL import Image; D, a, z = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
def get(f): i = Image.open(f'{D}/{f:04d}.jpg'); i.draft('RGB', (270, 480)); return np.asarray(i.convert('RGB').resize((270, 480), Image.BOX), np.float32)
I = {f: get(f) for f in range(a, z)}; R = []
for f in range(a + 1, z - 1):
    d = np.abs(I[f] - (I[f - 1] + I[f + 1]) / 2).mean(2); t = d.reshape(24, 20, 15, 18).mean((1, 3)); R.append((f, d.mean(), t.max(), np.unravel_index(t.argmax(), t.shape), I[f].mean() - (I[f - 1].mean() + I[f + 1].mean()) / 2))
m = np.array([r[1] for r in R]); w = np.array([r[2] for r in R]); print(f'{len(R)} frames {a}-{z - 1}: whole picture median {np.median(m):.2f} max {m.max():.2f}; worst tile median {np.median(w):.2f} max {w.max():.2f}; light step max {max(abs(r[4]) for r in R):.2f}')
for i in range(len(R)):
    lo, hi = max(0, i - 4), i + 5; q = np.r_[m[lo:i], m[i + 1:hi]]; s = np.r_[w[lo:i], w[i + 1:hi]]
    if m[i] > 1.8 * np.median(q) + .25 or w[i] > 2.2 * np.median(s) + 2.5: print('  look at frame', R[i][0], f'whole {m[i]:.2f} (around {np.median(q):.2f})  tile {w[i]:.1f} (around {np.median(s):.1f}) at', R[i][3])
