"""short-time objective intelligibility (Taal 2011) of every line and of the words of the last one: the finished mix against the clean voice; above about 0.8 nearly every word is understood
usage: clear.py mix.wav folder-of-parts"""
import sys, os, re, json, numpy as np, soundfile as sf; from scipy.signal import resample_poly; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FS, NF, NFFT = 10000, 256, 512; f = np.linspace(0, FS / 2, NFFT // 2 + 1); cf = 150 * 2 ** (np.arange(15) / 3); BANDS = np.array([(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6)) for c in cf], float)
def tob(x): fr = np.lib.stride_tricks.sliding_window_view(x, NF)[::NF // 2] * np.hanning(NF + 2)[1:-1]; return np.sqrt(np.abs(np.fft.rfft(fr, NFFT, axis=1)) ** 2 @ BANDS.T).T, 20 * np.log10(np.linalg.norm(fr, axis=1) + 1e-9)
def stoi(c, m):
    X, e = tob(c); Y, _ = tob(m); k = e > e.max() - 40; X, Y = X[:, k], Y[:, k]; seg = min(30, X.shape[1]); d = []
    for i in range(X.shape[1] - seg + 1):
        x, y = X[:, i:i + seg], Y[:, i:i + seg]; y = np.minimum(np.sqrt((x ** 2).sum(1, keepdims=True) / ((y ** 2).sum(1, keepdims=True) + 1e-12)) * y, x * (1 + 10 ** (15 / 20))); x = x - x.mean(1, keepdims=True); y = y - y.mean(1, keepdims=True); d.append(((x * y).sum(1) / (np.linalg.norm(x, axis=1) * np.linalg.norm(y, axis=1) + 1e-12)).mean())
    return float(np.mean(d))
load = lambda p: resample_poly(sf.read(p)[0].mean(1), FS, 48000); V = json.loads(re.search(r'\{.*\}', open(H + '/film/tl.js').read(), re.S).group(0))['vo']; m, v = load(sys.argv[1]), load(sys.argv[2] + '/voice.wav'); out = {}
for k, t in V.items(): p = next(q for q in (f'{H}/voice/final/{k}.wav', f'{H}/voice/final/{k}.flac') if os.path.exists(q)); n = sf.info(p).duration; a, z = max(0, int((t - .03) * FS)), int((t + n + .05) * FS); out[k] = stoi(v[a:z], m[a:z])
print('  '.join(f'{k} {s:.2f}' for k, s in out.items())); print(f'median {np.median(list(out.values())):.2f}  worst {min(out.values()):.2f}')
SAY = json.loads(re.search(r'\{.*\}', open(H + '/film/say.js').read(), re.S).group(0))['v3']['w']; t = V['v3']; print('last line:', '  '.join(f'{w} {stoi(v[int((t + SAY[i][1] - .03) * FS):int((t + SAY[j][2] + .05) * FS)], m[int((t + SAY[i][1] - .03) * FS):int((t + SAY[j][2] + .05) * FS)]):.2f}' for w, i, j in (('Try MITA', 0, 1), ('in ChatGPT', 2, 6), ("It's free", 7, 8), ('No bank login', 9, 11))))
