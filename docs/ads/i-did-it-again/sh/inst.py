"""Instruments and small sounds, all computed (no samples)."""
import numpy as np; from scipy.signal import butter, sosfiltfilt, fftconvolve; from scipy.ndimage import uniform_filter1d
SR = 48000; TAU = 2 * np.pi
tt = lambda d: np.arange(int(d * SR)) / SR; E = lambda t, tau: np.exp(-t / tau); mtof = lambda m: 440 * 2 ** ((m - 69) / 12)
def filt(x, kind, f, o=2): return sosfiltfilt(butter(o, f, kind, fs=SR, output='sos'), x, axis=0)
def noise(d, seed): return np.random.default_rng(seed).standard_normal(int(d * SR))
def fade(x, a=.0008, b=.02): x = x.copy(); n, m = max(1, int(a * SR)), max(1, int(b * SR)); w = np.ones(len(x)); w[:n] = np.sin(np.linspace(0, np.pi / 2, n)) ** 2; w[-m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2; return x * (w[:, None] if x.ndim > 1 else w)
def pan(x, p): a = (np.clip(p, -1, 1) + 1) * np.pi / 4; return np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.2
def put(out, x, t, g=1.):
    i = int(round(t * SR)); j = max(0, -i); n = min(len(x) - j, len(out) - max(0, i))
    if n > 0: out[max(0, i):max(0, i) + n] += x[j:j + n] * g
def modal(F, A, D, d, seed=0): t = tt(d); r = np.random.default_rng(seed); return sum(a * np.sin(TAU * f * t + r.uniform(0, .6)) * E(t, q) for f, a, q in zip(F, A, D))
def room(x, d=.35, wet=.12, seed=1, lp=5200):
    r = np.random.default_rng(seed); t = tt(d * 2.2); ir = r.standard_normal((len(t), 2)) * E(t, d / 3)[:, None]; ir = filt(filt(ir, 'low', lp), 'high', 260); ir[:int(.006 * SR)] = 0; ir /= np.sqrt((ir ** 2).sum(0)); return x + wet * np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in (0, 1)], 1)
def click(seed=0): t = tt(.12); j = np.random.default_rng(seed).uniform(.95, 1.05, 4); return fade(modal(np.array([1450, 2650, 4100, 6300]) * j, [.5, .55, .4, .2], [.012, .010, .007, .004], .12, seed) + .35 * np.sin(TAU * 230 * t) * E(t, .02) + .4 * filt(noise(.12, seed), 'band', [2000, 9000]) * E(t, .0022), .0002)
def soft(seed=0): t = tt(.26); f = 92 + 75 * E(t, .025); return fade(np.sin(TAU * np.cumsum(f) / SR) * E(t, .055) + .9 * filt(noise(.26, seed), 'low', 900) * E(t, .022) + .16 * filt(noise(.26, seed + 1), 'band', [1200, 4200]) * E(t, .010), .0045)
def paper(seed=0, d=.2):
    r = np.random.default_rng(seed); n = int(d * SR); x = np.zeros(n); k = r.integers(0, n, 130); x[k] = r.standard_t(2.5, 130) * E(k / SR, .045); x = np.clip(x, -6, 6); return fade(.55 * filt(x, 'band', [1500, 9500]) * 3 + .10 * filt(noise(d, seed), 'band', [2500, 9000]) * E(tt(d), .035) + .45 * np.sin(TAU * 165 * tt(d)) * E(tt(d), .025), .0004)
def bubble(k=0): d = .075; t = tt(d); f = (330 + 26 * k) * (1 + .75 * (t / d) ** .7); return fade(np.sin(TAU * np.cumsum(f) / SR) * np.sin(np.pi * np.minimum(1, t / d) ** .55) ** 1.3, .002, .012)
def ep(m, d, v=.7):   # an electric piano with enough middle to be heard on a phone
    f = mtof(m); t = tt(d + .5); I = v * (2.3 * E(t, .5) + .75); w = TAU * f * t; r = 14 if m < 58 else 11 if m < 66 else 7; x = np.sin(w + I * np.sin(w)) * .72 + .30 * np.sin(2 * w + .5 * I * np.sin(2 * w)) * E(t, .9) + .16 * np.sin(3 * w) * E(t, .7) + .11 * np.sin(4 * w) * E(t, .55) + .13 * v * np.sin(r * w) * E(t, .10); e = E(t, 1.9 * (60 / m) ** .8) * np.minimum(1, t / .004); k = int(d * SR); e[k:] *= E(t[:len(t) - k], .13); a = .17 * np.sin(TAU * 4.3 * t + m); x = np.tanh(1.5 * x * e) / 1.5
    return fade(np.stack([x * (1 - a), x * (1 + a)], 1) * v, .003, .05)
def bass(m, d, v=.8): f = mtof(m); t = tt(d + .12); w = TAU * f * t; x = np.sin(w) + .28 * np.sin(2 * w) * E(t, .5) + .10 * np.sin(3 * w) * E(t, .2); e = np.minimum(1, t / .009) * E(t, 1.4); k = int(d * SR); e[k:] *= E(t[:len(t) - k], .035); x = np.tanh(2.6 * x * e) * .55 * v; return fade(np.stack([x, x], 1), .003, .03)
def pad(ms, d, v=.3):
    t = tt(d + .9); x = np.zeros((len(t), 2))
    for m in ms:
        for c, dt in ((0, .997), (1, 1.003), (0, 1.0012), (1, .9988)): f = mtof(m) * dt; x[:, c] += sum(np.sin(TAU * f * h * t + h * m) / h ** 1.7 for h in range(1, 7))
    e = np.sin(np.minimum(1, t / .8) * np.pi / 2) ** 2; k = int(d * SR); e[k:] *= np.cos(np.linspace(0, np.pi / 2, len(t) - k)) ** 2; return filt(x, 'low', 1500) * e[:, None] * v / len(ms)
def kick(v=1.): t = tt(.3); f = 50 + 78 * E(t, .022); x = np.tanh(1.6 * np.sin(TAU * np.cumsum(f) / SR) * E(t, .10)) + .08 * filt(noise(.3, 5), 'band', [900, 3000]) * E(t, .004); return fade(np.stack([x, x], 1) * v, .001, .06)
def rim(v=1., s=0): t = tt(.2); x = modal([410, 1180, 1790], [.5, .6, .35], [.018, .012, .008], .2, s) + .45 * filt(noise(.2, 40 + s), 'band', [1300, 6500]) * E(t, .038) * np.minimum(1, t / .003); return pan(fade(x) * v, .08)
def shaker(v=1., s=0): d = .11; t = tt(d); return pan(fade(filt(noise(d, 70 + s % 9), 'band', [5200, 12000]) * np.minimum(1, t / .016) * E(np.maximum(0, t - .016), .024) * v, .002), -.28)
def whoosh(d=.30, seed=3, lo=420, hi=5200):
    n = int(d * SR); x = np.random.default_rng(seed).standard_normal(n); t = np.linspace(0, 1, n); out = np.zeros(n); K = 14   # a band of air that rises and falls
    for k in range(K): c = (k + .5) / K; w = np.maximum(0, 1 - np.abs(t - c) * K); f = lo * (hi / lo) ** np.sin(np.pi * c); out += filt(x, 'band', [f * .7, min(f * 1.45, 20000)]) * w
    return fade(out * np.sin(np.pi * t) ** 1.6, .01, .05)
def ding(m=84, d=.9): f = 440 * 2 ** ((m - 69) / 12); t = tt(d); return fade(np.sin(TAU * f * t) * E(t, .22) + .35 * np.sin(TAU * 2.76 * f * t) * E(t, .07) + .12 * np.sin(TAU * 5.4 * f * t) * E(t, .03), .001, .2)
def horn(d=.42):   # a short car horn, two notes a third apart, heard from inside the car
    t = tt(d); x = sum(np.sin(TAU * f * h * t + .3 * h) / h ** .75 for f in (415., 503.) for h in range(1, 12)); e = np.minimum(1, t / .012) * np.minimum(1, (d - t) / .035); return filt(np.tanh(.9 * x) * e, 'band', [260, 5200], 1)
