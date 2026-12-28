"""Short-time objective intelligibility (Taal 2011) of every phrase in the finished mix against the clean voice. 1 = identical; above about 0.8 nearly every word is understood."""

import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

R = str(Path(__file__).resolve().parents[1]) + "/"
TL = json.load(open(R + "film/timeline.json"))
FS = 10000
NF = 256
NFFT = 512
N = 30
BETA = -15


def load(n):
    x, sr = sf.read(R + "audio/" + n + ".wav")
    return resample_poly(x.mean(1), FS, sr)


f = np.linspace(0, FS / 2, NFFT // 2 + 1)
cf = 150 * 2 ** (np.arange(15) / 3)
H = np.array([(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6)) for c in cf], float)


def tob(x):
    w = np.hanning(NF + 2)[1:-1]
    fr = np.lib.stride_tricks.sliding_window_view(x, NF)[:: NF // 2] * w
    return np.sqrt(np.abs(np.fft.rfft(fr, NFFT, axis=1)) ** 2 @ H.T).T, 20 * np.log10(
        np.linalg.norm(fr, axis=1) + 1e-9
    )


def stoi(c, m):
    X, e = tob(c)
    Y, _ = tob(m)
    k = e > e.max() - 40
    X, Y = X[:, k], Y[:, k]
    n = X.shape[1]
    seg = min(N, n)
    d = []
    for i in range(0, n - seg + 1):
        x, y = X[:, i : i + seg], Y[:, i : i + seg]
        a = np.sqrt(
            (x**2).sum(1, keepdims=True) / ((y**2).sum(1, keepdims=True) + 1e-12)
        )
        y = np.minimum(a * y, x * (1 + 10 ** (-BETA / 20)))
        x = x - x.mean(1, keepdims=True)
        y = y - y.mean(1, keepdims=True)
        d.append(
            (
                (x * y).sum(1)
                / (np.linalg.norm(x, axis=1) * np.linalg.norm(y, axis=1) + 1e-12)
            ).mean()
        )
    return np.mean(d)


v, m = load("stem_voice"), load("master")
out = []
for p in TL["vo"]:
    a, z = int((p["t"] - 0.05) * FS), int((p["end"] + 0.1) * FS)
    s = stoi(v[a:z], m[a:z])
    out.append(s)
    print(f'{p["id"]} {s:.2f} {" ".join(w["w"] for w in p["words"])}')
print(f"median {np.median(out):.2f}, worst {min(out):.2f}")
