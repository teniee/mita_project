import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import numpy as np, pyloudnorm as pyln; from scipy.signal import butter, sosfiltfilt, resample_poly, lfilter; from scipy.ndimage import maximum_filter1d, uniform_filter1d
SR = 48000; TAU = 2 * np.pi; meter = pyln.Meter(SR)
def peaking(x, f, g, q=1.): a, w = 10 ** (g / 40), TAU * f / SR; al = np.sin(w) / (2 * q); b = np.array([1 + al * a, -2 * np.cos(w), 1 - al * a]); c = np.array([1 + al / a, -2 * np.cos(w), 1 - al / a]); return lfilter(b / c[0], c / c[0], x, axis=0)
def follow(x, a, r):
    s = int(SR / 1000); p = np.abs(x[:len(x) // s * s]).reshape(-1, s).max(1); ka, kr, y, v = np.exp(-1 / (a * 1000)), np.exp(-1 / (r * 1000)), np.zeros(len(p)), 0.
    for i, q in enumerate(p): k = ka if q > v else kr; v = k * v + (1 - k) * q; y[i] = v
    return np.interp(np.arange(len(x)), np.arange(len(p)) * s + s / 2, y)
def deess(x, thr, ratio, f=4300): h = sosfiltfilt(butter(3, f, "high", fs=SR, output="sos"), x); e = np.sqrt(np.maximum(uniform_filter1d(h ** 2, int(.006 * SR)), 0)); e = uniform_filter1d(maximum_filter1d(e, int(.008 * SR) | 1), int(.004 * SR)); return x - h + h * np.minimum(1, (thr / np.maximum(e, 1e-7)) ** (1 - 1 / ratio))
def limit(x, ceil=.84):
    up = np.abs(resample_poly(x, 4, 1, axis=0)).max(1)[:len(x) * 4].reshape(-1, 4).max(1); need = np.minimum(1, ceil / np.maximum(up, 1e-9)); w = int(.0045 * SR) | 1; m = -maximum_filter1d(-need, w); rel = lfilter([1 - np.exp(-1 / (.06 * SR))], [1, -np.exp(-1 / (.06 * SR))], m - 1) + 1; return x * uniform_filter1d(np.minimum(m, rel), w)[:, None]
band = lambda x, a, b: sosfiltfilt(butter(2, [a, b], "band", fs=SR, output="sos"), x, axis=0)
