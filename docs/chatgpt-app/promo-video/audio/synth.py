"""Instruments, all synthesised here (no samples)."""

import functools

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 48000
TAU = 2 * np.pi


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tt(d):
    return np.arange(int(d * SR)) / SR


def lp(x, f, o=2):
    return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x, axis=0)


def hp(x, f, o=2):
    return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x, axis=0)


def bp(x, a, b, o=2):
    return sosfilt(butter(o, [a, b], "band", fs=SR, output="sos"), x, axis=0)


def st(x, pan=0.0):
    """mono to stereo, equal power"""
    a = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.2


def fade(x, a=0.002, r=0.01):
    n = len(x)
    e = np.ones(n)
    i, j = max(1, int(a * SR)), max(1, int(r * SR))
    e[:i] *= np.linspace(0, 1, i)
    e[-j:] *= np.linspace(1, 0, j)
    return x * (e[:, None] if x.ndim == 2 else e)


def noise(d, seed):
    return np.random.default_rng(seed).standard_normal(int(d * SR))


def sweep(d, fc, amp, bw=0.7, seed=1, wide=True):
    """noise whose band moves: fc(p), amp(p) with p from 0 to 1"""
    n = int(d * SR)
    N, H = 1024, 256
    win = np.hanning(N)
    fr = np.fft.rfftfreq(N, 1 / SR)
    lf = np.log2(np.maximum(fr, 20))
    out = []
    for ch in range(2 if wide else 1):
        r = np.random.default_rng(seed * 10 + ch).standard_normal(n + 2 * N)
        y = np.zeros(n + 2 * N)
        for i in range(0, n + N, H):
            p = min(1, max(0, (i - N / 2) / n))
            m = np.exp(-0.5 * ((lf - np.log2(fc(p))) / bw) ** 2)
            m = m / np.sqrt((m**2).mean() + 1e-9) * amp(p) * 0.22
            y[i : i + N] += np.fft.irfft(np.fft.rfft(r[i : i + N] * win) * m) * win
        out.append(y[N // 2 : N // 2 + n])
    return fade(np.stack(out if wide else out * 2, 1), 0.003, 0.02)


@functools.lru_cache(None)
def pluck(m, d=0.6, decay=0.22, bright=1.0, det=0.085, voices=5):
    """a bright saw chord voice whose upper partials die first"""
    f, t = mtof(m), tt(d)
    K = min(34, int(15000 / f))
    k = np.arange(1, K + 1)[:, None]
    r = np.random.default_rng(int(m * 7))
    amp = 1 / k**0.95 * np.exp(-t[None] * (1 / decay + (3.4 / bright) * k))
    out = np.zeros((len(t), 2))
    for v in range(voices):
        c = v - (voices - 1) / 2
        ph = r.random((K, 1)) * TAU
        s = (amp * np.sin(TAU * f * 2 ** (c * det / 12) * k * t[None] + ph)).sum(0)
        out += st(s, c * 0.5) / voices**0.5
    return fade(out, 0.0015, 0.03) * 0.34


@functools.lru_cache(None)
def pad(m, d, att=0.35, rel=0.5, top=9):
    f, t = mtof(m), tt(d)
    K = min(top, int(9000 / f))
    k = np.arange(1, K + 1)[:, None]
    r = np.random.default_rng(int(m * 13) + 5)
    out = np.zeros((len(t), 2))
    for v in range(4):
        c = v - 1.5
        vib = 0.0016 * np.sin(TAU * (0.17 + 0.09 * v) * t + r.random() * TAU)
        ph = TAU * f * 2 ** (c * 0.06 / 12) * np.cumsum(1 + vib) / SR
        s = (1 / k**1.55 * np.sin(k * ph[None] + r.random((K, 1)) * TAU)).sum(0)
        out += st(s, c * 0.66) / 4
    e = np.minimum(1, t / att) * np.minimum(1, (d - t) / rel).clip(0)
    return out * (np.sin(e * np.pi / 2) ** 1.2)[:, None] * 0.4


@functools.lru_cache(None)
def bass(m, d=0.22, drive=1.6):
    f, t = mtof(m), tt(d)
    s = np.sin(TAU * f * t) * 0.95
    for k in range(2, 13):
        s += np.sin(TAU * f * k * t) / k**1.15 * np.exp(-t * (5 + 3.2 * k)) * 0.75
    s = np.tanh(s * drive) / np.tanh(drive)
    e = np.minimum(1, t / 0.004) * np.minimum(1, (d - t) / 0.03).clip(0)
    return st(s * e, 0) * 0.5


@functools.lru_cache(None)
def bell(m, d=1.4, bright=1.0, pan=0.0):
    f, t = mtof(m), tt(d)
    mod = np.sin(TAU * f * 3.007 * t) * 1.9 * bright * np.exp(-t * 9)
    s = (
        np.sin(TAU * f * t + mod) * np.exp(-t * 3.4)
        + 0.32 * np.sin(TAU * f * 2.003 * t) * np.exp(-t * 6)
        + 0.12 * np.sin(TAU * f * 5.4 * t) * np.exp(-t * 22)
    )
    return fade(st(s, pan), 0.0015, 0.1) * 0.36


@functools.lru_cache(None)
def kick(soft=False):
    t = tt(0.42)
    f = 47 + 125 * np.exp(-t / 0.028) + 30 * np.exp(-t / 0.09)
    s = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.135)
    s = np.tanh(s * 1.9) / np.tanh(1.9)
    c = hp(noise(0.42, 3), 2200) * np.exp(-t / 0.0035) * 0.22
    x = s + (0 if soft else c)
    return st(fade(lp(x, 260) if soft else x, 0.0008, 0.05), 0) * 0.86


@functools.lru_cache(None)
def clap():
    d = 0.34
    t = tt(d)
    e = np.zeros(len(t))
    for a, g in ((0, 0.7), (0.011, 0.8), (0.022, 1.0)):
        i = int(a * SR)
        e[i:] = np.maximum(e[i:], g * np.exp(-(t[: len(t) - i]) / 0.007))
    i = int(0.024 * SR)
    e[i:] += 0.6 * np.exp(-t[: len(t) - i] / 0.075)
    L, R = (bp(noise(d, s), 950, 6800) for s in (11, 12))
    body = np.sin(TAU * 196 * t) * np.exp(-t / 0.04) * 0.28
    return (
        fade(
            np.stack([L * 0.75 + R * 0.25, R * 0.75 + L * 0.25], 1) * e[:, None] * 0.5
            + body[:, None],
            0.0005,
            0.05,
        )
        * 0.62
    )


@functools.lru_cache(None)
def hat(d=0.045, seed=21, pan=0.15):
    t = tt(max(0.06, d * 4))
    n = [
        lp(hp(noise(len(t) / SR + 1e-6, seed + 50 * c)[: len(t)], 6800, 4), 13500, 4)
        * np.exp(-t / d)
        for c in (0, 1)
    ]
    x = np.stack([n[0] * 0.8 + n[1] * 0.2, n[1] * 0.8 + n[0] * 0.2], 1) * np.array(
        [1 - max(0, pan), 1 + min(0, pan)]
    )
    return fade(x, 0.0005, 0.01) * 0.36


@functools.lru_cache(None)
def crash(d=2.2, seed=31):
    t = tt(d)
    x = np.stack([hp(noise(d, seed), 3600, 2), hp(noise(d, seed + 1), 3600, 2)], 1)
    x += 0.5 * np.stack(
        [bp(noise(d, seed + 2), 5200, 9800), bp(noise(d, seed + 3), 5200, 9800)], 1
    )
    return (
        fade(
            lp(x, 13500, 3)
            * (np.exp(-t / 0.55) * 0.8 + 0.4 * np.exp(-t / 0.08))[:, None],
            0.001,
            0.4,
        )
        * 0.19
    )


@functools.lru_cache(None)
def reverb_ir(rt=1.9, bright=1.0, seed=77):
    d = rt * 1.25
    t = tt(d)
    out = []
    for ch in range(2):
        n = noise(d, seed + ch)
        y = (
            lp(n, 420) * np.exp(-6.9 * t / (rt * 1.05)) * 0.9
            + bp(n, 420, 3200) * np.exp(-6.9 * t / rt)
            + hp(n, 3200) * np.exp(-6.9 * t / (rt * 0.5)) * 0.8 * bright
        )
        y[: int(0.012 * SR)] = 0
        out.append(y * np.minimum(1, t / 0.03))
    ir = np.stack(out, 1)
    return ir / np.sqrt((ir**2).sum(0).mean())


def reverb(x, rt=1.9, bright=1.0):
    ir = reverb_ir(rt, bright)
    return np.stack([fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], 1)


# ---- effects that belong to the picture -------------------------------------------------
SCALE = [
    62,
    64,
    66,
    69,
    71,
    74,
    76,
    78,
    81,
    83,
    86,
]  # D major pentatonic, so that every blip is in key


def deg(p, octave=0):
    p = int(p)
    return SCALE[p % 11] + 12 * octave


def fx(e):
    """one cue of the picture -> (stereo sound, seconds before the cue at which it starts, gain, reverb send)"""
    k, p, d = e["type"], e.get("p", 0), e.get("d", 0.4)
    if k == "pop":
        t = tt(0.16)
        f = mtof(deg(p, 0)) * (1 + 0.9 * (1 - np.exp(-t / 0.018)))
        s = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.034) + 0.25 * bp(
            noise(0.16, p + 3), 1500, 5000
        ) * np.exp(-t / 0.006)
        return st(fade(s, 0.001, 0.02), (p % 5 - 2) * 0.18), 0, 0.34, 0.22
    if k == "tick":
        t = tt(0.14)
        f = mtof(deg(p, 1))
        s = np.sin(TAU * f * t) * np.exp(-t / 0.026) + 0.35 * np.sin(
            TAU * f * 3.93 * t
        ) * np.exp(-t / 0.009)
        return st(fade(s, 0.0008, 0.02), (p % 7 - 3) * 0.16), 0, 0.17, 0.3
    if k == "key":
        t = tt(0.07)
        s = bp(noise(0.07, 100 + p), 1900 + 210 * p, 6200) * np.exp(
            -t / 0.0055
        ) + 0.55 * np.sin(TAU * (170 + 9 * p) * t) * np.exp(-t / 0.013)
        return st(fade(s, 0.0004, 0.01), (p - 3) * 0.07), 0, 0.19, 0.05
    if k == "ding":
        x = bell(81, 1.6, 0.8, -0.2)
        y = bell(86, 1.6, 0.7, 0.25)
        i = int(0.075 * SR)
        x = x.copy()
        x[i:] += y[: len(x) - i] * 0.9
        return x, 0, 0.62, 0.5
    if k == "chime":
        out = np.zeros((int(1.9 * SR), 2))
        for i, m in enumerate((74, 78, 81, 86)):
            y = bell(m, 1.5, 0.7, -0.4 + 0.27 * i)
            j = int(i * 0.055 * SR)
            out[j : j + len(y)] += y
        return out, 0, 0.40, 0.6
    if k == "sparkle":
        out = np.zeros((int(1.7 * SR), 2))
        r = np.random.default_rng(4)
        for i in range(e.get("n", 7)):
            y = bell(
                int(r.choice([86, 88, 90, 93, 95, 98])), 0.9, 0.5, r.uniform(-0.8, 0.8)
            )
            j = int((0.02 + i * 0.058) * SR)
            out[j : j + len(y)] += y * r.uniform(0.5, 1)
        return out, 0, 0.34, 0.7
    if k == "digits":
        n = max(4, int(d * 30))
        out = np.zeros((int((d + 0.12) * SR), 2))
        for i in range(n):
            q = i / n
            t = tt(0.05)
            s = np.sin(TAU * (1500 + 700 * q) * t) * np.exp(-t / 0.006) + 0.6 * hp(
                noise(0.05, i + 9), 3000
            ) * np.exp(-t / 0.003)
            j = int(d * (1 - (1 - q) ** 1.5) * SR)
            out[j : j + len(s)] += st(s, 0.4 * np.sin(i)) * (0.5 + 0.5 * q)
        return out, 0, 0.12, 0.12
    if k in ("whip", "whoosh"):
        up = e.get("up", 0)
        top = 5200 if k == "whip" else 3200
        x = sweep(
            d,
            lambda q: 260
            * (top / 260) ** (np.sin(np.pi * min(1, q * 1.02)) if not up else q),
            lambda q: np.sin(np.pi * q ** (0.8 if k == "whip" else 0.9)) ** 1.7,
            0.75,
            seed=int(e["t"] * 10) + 3,
        )
        q = np.linspace(-0.8, 0.8, len(x))
        x = np.stack(
            [
                x[:, 0] * np.sqrt((1 - q) / 2 + 0.15),
                x[:, 1] * np.sqrt((1 + q) / 2 + 0.15),
            ],
            1,
        )
        return x, 0, 0.92 if k == "whip" else 0.60, 0.25
    if k == "riser":
        x = sweep(
            d, lambda q: 300 * 2 ** (4.4 * q), lambda q: 0.12 + 0.88 * q**2, 0.8, seed=5
        )
        t = tt(d)
        f = mtof(50) * 2 ** (2 * (t / d) ** 1.6)
        s = sum(
            np.sin(TAU * np.cumsum(f * (1 + 0.004 * v)) / SR * k2) / k2
            for v in (-1, 0, 1)
            for k2 in (1, 2, 3, 4, 5, 6)
        )
        x = x + st(s * (t / d) ** 2.4, 0) * 0.045
        c = int(0.09 * SR)
        x[-c:] *= np.linspace(1, 0, c)[:, None] ** 2
        return x, 0, 0.62, 0.35
    if k == "rewind":
        t = tt(d)
        f = 520 + 420 * np.sin(TAU * 5.3 * t) + 700 * t / d
        s = np.sign(np.sin(TAU * np.cumsum(f) / SR)) * 0.5 + 0.8 * noise(d, 8)
        s = (
            bp(s, 700, 3600)
            * (0.5 + 0.5 * np.sin(TAU * 17 * t * (1 + 0.5 * t / d))) ** 2
            * np.sin(np.pi * t / d) ** 0.7
        )
        return st(s, -0.25), 0, 0.085, 0.3
    if k == "impact":
        t = tt(1.7)
        f = 36 + 70 * np.exp(-t / 0.09)
        s = np.tanh(np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.42) * 1.6)
        n = (
            np.stack([lp(noise(1.7, 41), 2600), lp(noise(1.7, 42), 2600)], 1)
            * np.exp(-t / 0.10)[:, None]
        )
        return fade(st(s, 0) * 0.8 + n * 0.55, 0.0008, 0.3), 0, 0.72, 0.55
    if k == "thud":
        t = tt(0.7)
        s = (
            np.sin(TAU * np.cumsum(42 + 60 * np.exp(-t / 0.05)) / SR)
            * np.exp(-t / 0.17)
            + lp(noise(0.7, 45), 500) * np.exp(-t / 0.05) * 0.9
        )
        return st(fade(s, 0.001, 0.1), 0), 0, 0.72, 0.4
    if k == "blink":
        t = tt(0.32)
        s = np.sin(TAU * np.cumsum(150 * np.exp(-t / 0.09) + 34) / SR) * np.exp(
            -t / 0.11
        ) + lp(noise(0.32, 47), 900) * np.exp(-t / 0.045)
        return st(fade(s, 0.004, 0.05), 0), 0, 0.66, 0.2
    if k == "burst":
        x = sweep(
            0.85,
            lambda q: 5200 * 2 ** (-3.4 * q),
            lambda q: np.exp(-q * 3.6),
            1.0,
            seed=6,
        )
        t = tt(0.85)
        s = np.sin(TAU * np.cumsum(40 + 90 * np.exp(-t / 0.06)) / SR) * np.exp(
            -t / 0.22
        )
        return x + st(s, 0) * 0.6, 0, 0.82, 0.5
    if k == "send":
        t = tt(0.22)
        f = 480 * 2 ** (1.55 * (t / 0.22) ** 0.7)
        s = np.sin(TAU * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.22) ** 1.2
        x = sweep(
            0.26,
            lambda q: 900 * 2 ** (2.4 * q),
            lambda q: np.sin(np.pi * q),
            0.6,
            seed=9,
        )
        x[: len(s)] += st(s, 0.1) * 0.55
        return x, 0, 0.36, 0.3
    if k == "bubble":
        out = np.zeros((int(0.3 * SR), 2))
        for i, m in enumerate((69, 76)):
            t = tt(0.18)
            f = mtof(m) * (1 + 0.5 * (1 - np.exp(-t / 0.02)))
            s = st(
                fade(np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.045), 0.001, 0.02),
                -0.1 + 0.2 * i,
            )
            j = int(i * 0.07 * SR)
            out[j : j + len(s)] += s
        return out, 0, 0.40, 0.3
    if k == "slice":
        t = tt(0.5)
        s = sum(
            np.sin(TAU * f * t + i) * np.exp(-t / (0.10 + 0.02 * i))
            for i, f in enumerate((3120, 4710, 6230, 7990))
        )
        x = sweep(
            0.2,
            lambda q: 2600 * 2 ** (1.6 * q),
            lambda q: np.sin(np.pi * q) ** 0.8,
            0.5,
            seed=13,
        )
        y = st(fade(s, 0.002, 0.1), 0.1) * 0.10
        y[: len(x)] += x * 0.9
        return y, 0.04, 0.46, 0.35
    if k == "lock":
        out = np.zeros((int(0.3 * SR), 2))
        for a, f, g in ((0, 1250, 0.7), (0.065, 820, 1.0)):
            t = tt(0.10)
            s = (
                np.sin(TAU * f * t) * np.exp(-t / 0.014)
                + bp(noise(0.10, int(f)), 1800, 7000) * np.exp(-t / 0.005) * 0.9
            )
            j = int(a * SR)
            out[j : j + len(s)] += st(fade(s, 0.0005, 0.01), 0.12) * g
        return out, 0, 0.30, 0.2
    if k == "lift":
        x = sweep(
            0.5,
            lambda q: 500 * 2 ** (2.2 * q),
            lambda q: np.sin(np.pi * q) ** 1.3,
            0.6,
            seed=14,
        )
        return x, 0.05, 0.34, 0.4
    if k == "marker":
        x = sweep(
            0.27,
            lambda q: 2300 + 900 * np.sin(q * 9),
            lambda q: np.sin(np.pi * q) ** 0.6,
            0.35,
            seed=15,
        )
        return x, 0, 0.20, 0.1
    if k == "slam":
        t = tt(0.55)
        s = np.tanh(
            1.8
            * np.sin(TAU * np.cumsum(44 + 130 * np.exp(-t / 0.03)) / SR)
            * np.exp(-t / 0.15)
        )
        c = clap()
        x = st(s, 0) * 0.85
        x[: len(c)] += c * 0.9
        return fade(x, 0.0008, 0.1), 0, 0.72, 0.4
    if k == "shatter":
        out = np.zeros((int(1.0 * SR), 2))
        r = np.random.default_rng(17)
        for i in range(46):
            t = tt(0.06)
            f = r.uniform(1500, 6500)
            s = bp(noise(0.06, 200 + i), f * 0.8, min(16000, f * 1.6)) * np.exp(
                -t / r.uniform(0.004, 0.013)
            )
            j = int((r.random() ** 1.7) * 0.75 * SR)
            out[j : j + len(s)] += st(s, r.uniform(-0.9, 0.9)) * r.uniform(0.35, 1.0)
        x = sweep(
            0.7,
            lambda q: 3600 * 2 ** (-2.2 * q),
            lambda q: np.exp(-q * 3.2),
            0.9,
            seed=18,
        )
        out[: len(x)] += x * 0.8
        return out, 0, 0.55, 0.35
    if k == "boing":
        t = tt(0.7)
        f = (
            392
            * (1 + 0.42 * np.exp(-t / 0.16) * np.sin(TAU * 8.5 * t))
            * 2 ** (0.42 * np.minimum(1, t / 0.2))
        )
        s = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.17) + 0.3 * np.sin(
            2 * TAU * np.cumsum(f) / SR
        ) * np.exp(-t / 0.08)
        return st(fade(s, 0.003, 0.1), 0), 0, 0.33, 0.3
    if k == "logo":
        x = fx({"type": "impact", "t": 0})[0].copy()
        for i, m in enumerate((67, 74, 78, 83)):
            y = bell(m, 1.4, 0.6, -0.45 + 0.3 * i)
            j = int((0.05 + i * 0.045) * SR)
            x[j : j + len(y)] += y[: len(x) - j] * 0.62
        return x, 0, 0.66, 0.6
    raise KeyError(k)
