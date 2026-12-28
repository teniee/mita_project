"""Music, effects and voice on the timeline of the picture; writes the master and the stems."""

import json
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, lfilter, resample_poly, sosfiltfilt
from synth import (
    SR,
    TAU,
    bass,
    bell,
    clap,
    crash,
    fx,
    hat,
    hp,
    kick,
    lp,
    pad,
    pluck,
    reverb,
    st,
    tt,
)

ROOT = str(Path(__file__).resolve().parents[1]) + "/"
TL, CUES = json.load(open(ROOT + "film/timeline.json")), json.load(
    open(ROOT + "film/cues.json")
)
B, END = TL["beat"], TL["end"]
N = int((END + 1.5) * SR)
bus = {
    k: np.zeros((N, 2))
    for k in ("drum", "bass", "chord", "pad", "lead", "send", "fx", "fxsend")
}


def T(beat):
    """seconds of a beat"""
    return beat * B


kicks = []


def put(name, x, t, g=1.0, send=0.0):
    i = int(round(t * SR))
    if i < 0:
        x, i = x[-i:], 0
    n = min(len(x), N - i)
    if n <= 0:
        return
    bus[name][i : i + n] += x[:n] * g
    if send:
        bus["fxsend" if name == "fx" else "send"][i : i + n] += x[:n] * g * send


# ---- harmony: D major; the voices move by step, the top stays
CH = {
    "D": ([50, 57, 62, 64, 66, 69], 38),
    "A": ([49, 57, 61, 64, 69, 71], 37),
    "Bm": ([47, 54, 57, 62, 66, 69], 35),
    "G": ([43, 50, 59, 62, 66, 69], 31),
    "Em": ([52, 59, 62, 66, 67, 71], 40),
    "As": ([45, 52, 57, 62, 64, 69], 33),
}
MEL = {
    "D": [(0, 78), (3, 76), (6, 74), (8, 81), (11, 78), (14, 76)],
    "A": [(0, 76), (3, 74), (6, 73), (8, 76), (11, 69), (14, 71)],
    "Bm": [(0, 74), (3, 73), (6, 74), (8, 78), (11, 76), (14, 74)],
    "G": [(0, 74), (3, 76), (6, 78), (8, 83), (11, 81), (14, 78)],
}


def chord(c, beat, g=1.0, d=0.6, decay=0.22, bright=1.0, send=0.25, up=0):
    for i, m in enumerate(CH[c][0]):
        put(
            "chord",
            pluck(m + up, d, decay, bright),
            T(beat) + i * 0.0025,
            g * (0.8 if i < 2 else 1.0) * 0.30,
            send,
        )


def pads(c, beat, beats, g=1.0, top=9, att=0.35, send=0.3):
    for m in CH[c][0]:
        put(
            "pad",
            pad(m, round(T(beats) + 0.45, 3), att, 0.5, top),
            T(beat),
            g * 0.20,
            send,
        )


def K(beat, g=1.0, soft=False):
    put("drum", kick(soft), T(beat), g)
    if not soft:
        kicks.append(T(beat))


def groove(
    c,
    beat,
    beats=4,
    clapg=1.0,
    hats=1.0,
    mel=0.0,
    stabs=1.0,
    bassg=1.0,
    kickg=1.0,
    bright=1.0,
):
    root = CH[c][1]
    for i in range(beats):
        K(beat + i, 0.95 * kickg)
        if clapg and (beat + i) % 2 == 1:
            put("drum", clap(), T(beat + i), 0.62 * clapg, 0.16)
        put("drum", hat(0.075, 23, 0.22), T(beat + i + 0.5), 0.55 * hats)
        for s in range(4):
            put(
                "drum",
                hat(0.018, 25 + s, -0.3 + 0.2 * s),
                T(beat + i + s / 4 + (0.012 if s % 2 else 0)),
                (0.30 if s % 2 else 0.20) * hats,
            )
    for s in [x for x in (2, 5, 6, 10, 13, 14) if x < beats * 4]:
        put(
            "bass",
            bass(root + (12 if s in (5, 13) else 0), 0.19),
            T(beat + s / 4),
            0.62 * bassg,
        )
    for s in [x for x in (0, 8) if x < beats * 4]:
        put("bass", bass(root, 0.30), T(beat + s / 4), 0.50 * bassg)
    for s in [x for x in (0, 3, 6, 8, 11, 14) if x < beats * 4]:
        chord(
            c,
            beat + s / 4,
            0.92 * stabs * (1.0 if s in (0, 8) else 0.78),
            bright=bright,
        )
    if mel:
        for s, m in MEL[c]:
            if s < beats * 4:
                put(
                    "lead",
                    bell(m, 1.1, 0.9, 0.12 if s % 2 else -0.12),
                    T(beat + s / 4),
                    0.50 * mel,
                    0.45,
                )
                put(
                    "lead",
                    bell(m, 1.1, 0.5, 0.6),
                    T(beat + s / 4 + 0.75),
                    0.13 * mel,
                    0.4,
                )


def reverse_swell(beat, d=1.0, g=1.0):
    put(
        "fx",
        crash(2.2)[::-1][-int(d * SR) :] * np.linspace(0, 1, int(d * SR))[:, None],
        T(beat) - d,
        1.05 * g,
        0.2,
    )


# ---- the piece
# payday: bright, then everything stops for a blink
reverse_swell(1, 0.44, 0.6)
for q, g in ((1, 1.0), (1.75, 0.75), (2.5, 0.85)):
    chord("D", q, g, 0.5, 0.2, 1.2, 0.3)
K(1), K(2)
put("drum", clap(), T(2), 0.6, 0.2)
put("bass", bass(38, 0.4), T(1), 0.6), put("bass", bass(38, 0.3), T(2), 0.55)
# where did it all go: thin, a clock, notes that fall
pads("Bm", 3.42, 4.5, 1.0, 7, 0.25)
for i in range(10):
    s = tt(0.05)
    put(
        "fx",
        st(
            np.sin(TAU * (1180 if i % 2 else 940) * s) * np.exp(-s / 0.009),
            0.5 if i % 2 else -0.5,
        ),
        T(3.5 + i * 0.5),
        0.13,
        0.5,
    )
for q, m in ((4.4, 78), (5.2, 76), (5.95, 74), (6.75, 69), (7.4, 66)):
    put("lead", bell(m, 1.6, 0.6, 0.3 * np.sin(q * 3)), T(q), 0.34, 0.7)
for q in (4, 5, 6, 7):
    put("bass", bass(35, 0.34, 1.0), T(q), 0.42)
# budgets look back: muffled, chords played backwards
pads("G", 8, 2, 0.85, 4, 0.1), pads("As", 10, 1.45, 0.8, 5, 0.1)
for q in (8, 9, 10, 11):
    K(q, 0.85, True)
for q, c in ((8.95, "G"), (9.95, "G"), (10.95, "As")):
    for m in CH[c][0]:
        x = lp(pluck(m, 0.45, 0.25, 0.7), 2200)[::-1]
        put("chord", x, T(q) - 0.45, 0.24, 0.4)
for i in range(6):
    put("drum", lp(clap(), 1500 + 900 * i), T(10 + i / 4), 0.16 + 0.055 * i, 0.2)
# MITA looks ahead: the drop
put("drum", crash(), T(12), 1.0, 0.3)
pads("D", 12, 4, 0.9), pads("A", 16, 4, 0.85)
groove("D", 12, 4, mel=1.0), groove("A", 16, 4, mel=0.8, clapg=0.9)
# say what you earn: leaner
pads("Bm", 20, 4, 0.75), pads("G", 24, 4, 0.8)
groove("Bm", 20, 4, clapg=0.0, hats=0.6, stabs=0.75, kickg=0.86), groove(
    "G", 24, 4, clapg=0.75, hats=0.8, stabs=0.85
)
for i in range(4):
    put("drum", clap(), T(27 + i / 4), 0.14 + 0.08 * i, 0.15)
reverse_swell(28, 0.7, 0.8)
# the weekend
put("drum", crash(), T(28), 0.7, 0.3)
pads("D", 28, 4, 0.85), pads("A", 32, 4, 0.85)
groove("D", 28, 4, mel=0.55), groove("A", 32, 4, mel=0.85)
# dinner cost more: the beat holds its breath, falls with the expense, then climbs
pads("Bm", 36, 4, 1.05, 8, 0.12)
for s in (0, 3, 6, 8, 11, 14):
    chord("Bm", 36 + s / 4, 0.55, 0.45, 0.14, 0.55, 0.5)
for q in (36, 38):
    put("bass", bass(35, 0.8, 1.1), T(q), 0.5)
for i in range(8):
    put("drum", hat(0.02, 27, 0.3 if i % 2 else -0.3), T(36 + i / 2), 0.35)
reverse_swell(40, 1.0, 1.0)
put("drum", crash(), T(40), 0.85, 0.3)
pads("G", 40, 4, 0.95), pads("Em", 44, 2, 0.9)
K(40), K(41.5, 0.8)
put("drum", clap(), T(41), 0.6, 0.25)
put("bass", bass(31, 0.9), T(40), 0.7)
for s in (0, 3, 6):
    chord("G", 40 + s / 4, 0.8)
groove("G", 42, 2, stabs=0.9), groove("Em", 44, 2, stabs=0.95)
for i, m in enumerate((67, 69, 71, 74, 76, 78, 81, 83, 71, 74, 76, 78, 81, 83, 86, 88)):
    put("lead", pluck(m, 0.4, 0.11, 1.3), T(42 + i / 4), 0.30 + 0.012 * i, 0.5)
# no spreadsheets, no bank login, no guilt: stops
for q, c in ((46, "As"), (48, "Bm"), (50, "G")):
    chord(c, q, 1.25, 1.0, 0.42, 1.5, 0.45), chord(c, q, 0.55, 0.8, 0.3, 1.5, 0.4, 12)
    K(q, 1.0)
    put("bass", bass(CH[c][1], 0.62), T(q), 0.8)
    for i in range(1, 4):
        put("drum", hat(0.03, 24, 0.2 * (i % 2)), T(q + i / 2), 0.45)
    K(q + 1.5, 0.6)
for i in range(5):
    put("drum", clap(), T(50.75 + i / 4), 0.16 + 0.10 * i, 0.15)
reverse_swell(52, 0.8, 1.0)
# just control: everything together
put("drum", crash(), T(52), 1.0, 0.35)
pads("D", 52, 2, 1.0), pads("A", 54, 2, 1.0)
groove("D", 52, 2, mel=1.15, bright=1.25), groove("A", 54, 2, mel=1.15, bright=1.25)
reverse_swell(56, 0.9, 1.0)
# the name, then the line
put("drum", crash(), T(56), 0.9, 0.4)
pads("G", 56, 2.4, 1.15, 9, 0.05), pads("As", 58.3, 2.5, 1.0, 9, 0.2)
K(56, 0.9)
put("bass", bass(31, 1.1, 1.2), T(56), 0.75), put(
    "bass", bass(33, 1.1, 1.2), T(58.3), 0.6
)
for s in range(0, 18, 1):
    c = "G" if s < 9 else "As"
    put(
        "lead",
        pluck(CH[c][0][2 + (s * 2) % 4] + 12, 0.35, 0.10, 0.9),
        T(56.25 + s / 4),
        0.20,
        0.6,
    )
for m in CH["D"][0]:
    put("pad", pad(m, 3.6, 0.02, 2.9, 9), T(61), 0.26, 0.5)
chord("D", 61, 1.15, 1.4, 0.5, 1.3, 0.6)
K(61, 0.8)
put("bass", bass(38, 2.1, 1.0), T(61), 0.55), put(
    "bass", bass(26, 2.1, 1.0), T(61), 0.5
)
for i, m in enumerate((74, 78, 81, 86, 90)):
    put("lead", bell(m, 2.4, 0.8, -0.5 + 0.25 * i), T(61) + i * 0.062, 0.42, 0.8)

for e in CUES:
    x, pre, g, s = fx(e)
    put("fx", x, e["t"] - pre, g * 10 ** (e.get("g", 0) / 20), s)

# ---- the kick makes room for itself
duck = np.ones(N)
tk = np.arange(int(0.36 * SR)) / SR
curve = 1 - 0.62 * np.exp(-tk / 0.085) * np.minimum(1, tk / 0.004 + 0.2)
for k in kicks:
    i = int(k * SR)
    n = min(len(curve), N - i)
    duck[i : i + n] = np.minimum(duck[i : i + n], curve[:n])
D = duck[:, None]
wet = reverb(hp(bus["send"], 260), 1.9)


def wide(x, amount=1.35):
    """more side than middle, only above 250 Hz"""
    h = hp(x, 250)
    s = (h[:, :1] - h[:, 1:]) / 2
    return x + np.concatenate([s, -s], 1) * (amount - 1)


chords, pads_, lead = (
    wide(hp(bus["chord"], 150)),
    wide(hp(bus["pad"], 130), 1.5),
    wide(bus["lead"], 1.3),
)
music = (
    bus["drum"] * 0.80
    + bus["bass"] * D * 0.60
    + chords * (0.35 + 0.65 * D) * 1.55
    + pads_ * D * 1.25
    + lead * (0.6 + 0.4 * D) * 1.20
    + wide(wet) * (0.5 + 0.5 * D) * 0.30
)
# the blink cuts the music, the silence before the drop cuts it too
gate = np.ones(N)


def cut(a, z, fo=0.02, fi=0.004):
    i, j = int(a * SR), int(z * SR)
    gate[i:j] = 0
    n = int(fo * SR)
    gate[i - n : i] = np.minimum(gate[i - n : i], np.linspace(1, 0, n))
    n = int(fi * SR)
    gate[j : j + n] = np.minimum(gate[j : j + n], np.linspace(0, 1, n))


cut(1.52, 1.63, 0.09), cut(T(11.55), T(12) - 0.002, 0.03)
music *= gate[:, None]
music = np.tanh(music * 1.05) / 1.05
effects = bus["fx"] + reverb(hp(bus["fxsend"], 250), 1.5) * 0.22

# ---- the voice


def peaking(x, f, g, q=1.0):
    a, w = 10 ** (g / 40), TAU * f / SR
    al = np.sin(w) / (2 * q)
    b = np.array([1 + al * a, -2 * np.cos(w), 1 - al * a])
    c = np.array([1 + al / a, -2 * np.cos(w), 1 - al / a])
    return lfilter(b / c[0], c / c[0], x, axis=0)


def shelf(x, f, g):
    a, w = 10 ** (g / 40), TAU * f / SR
    al, cs, r = np.sin(w) / 2 * np.sqrt(2), np.cos(w), 2 * np.sqrt(a)
    b = a * np.array(
        [
            (a + 1) + (a - 1) * cs + r * al,
            -2 * ((a - 1) + (a + 1) * cs),
            (a + 1) + (a - 1) * cs - r * al,
        ]
    )
    c = np.array(
        [
            (a + 1) - (a - 1) * cs + r * al,
            2 * ((a - 1) - (a + 1) * cs),
            (a + 1) - (a - 1) * cs - r * al,
        ]
    )
    return lfilter(b / c[0], c / c[0], x, axis=0)


def follow(x, a, r):
    """peak envelope with separate attack and release, at 1 kHz"""
    s = int(SR / 1000)
    p = np.abs(x[: len(x) // s * s]).reshape(-1, s).max(1)
    ka, kr, y, v = (
        np.exp(-1 / (a * 1000)),
        np.exp(-1 / (r * 1000)),
        np.zeros(len(p)),
        0.0,
    )
    for i, q in enumerate(p):
        k = ka if q > v else kr
        v = k * v + (1 - k) * q
        y[i] = v
    return np.interp(np.arange(len(x)), np.arange(len(p)) * s + s / 2, y)


# a little drama: the blink is quieter, the promises are firmer
ACT = dict(p01=0.8, p02=-1.2, p03=-0.8, p04=-0.8, p05=1.0, p16=-0.3, p17=0.8, p20=0.8)
voice, active = np.zeros(N), np.zeros(N)
for v in TL["vo"]:
    a, sr = sf.read(f"{ROOT}voice/phr/{v['id']}.wav")
    x = resample_poly(a, 2, 1)
    e = np.sqrt(np.maximum(uniform_filter1d(x**2, int(0.05 * SR)), 0))
    x = (
        x
        / np.sqrt((x[e > 0.25 * e.max()] ** 2).mean())
        * 0.10
        * 10 ** (ACT.get(v["id"], 0) / 20)
    )
    i = int(v["t"] * SR)
    voice[i : i + len(x)] += x
    active[i : i + len(x)] = 1


def deess(x, thr, ratio, f=4300):
    """everything above f is turned down when it is louder than thr (RMS over 6 ms, looking 4 ms ahead)"""
    h = sosfiltfilt(butter(3, f, "high", fs=SR, output="sos"), x)
    e = np.sqrt(np.maximum(uniform_filter1d(h**2, int(0.006 * SR)), 0))
    e = uniform_filter1d(maximum_filter1d(e, int(0.008 * SR) | 1), int(0.004 * SR))
    return x - h + h * np.minimum(1, (thr / np.maximum(e, 1e-7)) ** (1 - 1 / ratio))


voice = hp(voice, 85, 4)
voice = peaking(voice, 260, -1.5, 1.0)
voice = peaking(voice, 3000, 1.6, 0.8)
voice = deess(voice, 0.022, 4)
lev = follow(voice, 0.004, 0.09)
voice *= np.minimum(1, (0.13 / np.maximum(lev, 1e-6)) ** 0.62)
voice = np.tanh(voice * 3.0) / 3.0
voice = deess(voice, 0.020, 5)
v2 = np.stack([voice, voice], 1)
soft = lp(v2, 5200)
v2 = (
    v2
    + reverb(hp(soft, 400), 0.55, 0.5) * 0.075
    + reverb(hp(soft, 500), 1.5, 0.6) * 0.035
)

meter = pyln.Meter(SR)
v2 *= 10 ** (
    (-15.6 - meter.integrated_loudness(v2[int(0.3 * SR) : int(30.3 * SR)])) / 20
)
music *= 10 ** ((-16.6 - meter.integrated_loudness(music[: int(END * SR)])) / 20)
effects *= 10 ** ((-21.5 - meter.integrated_loudness(effects[: int(END * SR)])) / 20)

# ---- music steps back under speech, most in the band where words live
act = maximum_filter1d(active, int(0.16 * SR))
act = uniform_filter1d(act, int(0.13 * SR))
lo = sosfiltfilt(butter(2, 190, "low", fs=SR, output="sos"), music, axis=0)
hi = sosfiltfilt(butter(2, 5200, "high", fs=SR, output="sos"), music, axis=0)
mid = music - lo - hi


def g(db):
    """gain curve: db quieter while somebody speaks"""
    return (10 ** (-db * act / 20))[:, None]


bed = lo * g(2.0) + mid * g(8.0) + hi * g(4.5)
flo = sosfiltfilt(butter(2, 300, "low", fs=SR, output="sos"), effects, axis=0)
sfx = flo * g(1.5) + (effects - flo) * g(9.5)
mix = bed + sfx + v2

# ---- master: level, then a look-ahead limiter on the 4x oversampled peak
end = np.ones(N)
i, j = int((END - 0.9) * SR), int(END * SR)
end[i:j] = np.cos(np.linspace(0, np.pi / 2, j - i)) ** 1.2
end[j:] = 0
mix = hp(mix, 26, 2) * end[:, None]


def limit(x, ceil=0.84):
    up = (
        np.abs(resample_poly(x, 4, 1, axis=0))
        .max(1)[: len(x) * 4]
        .reshape(-1, 4)
        .max(1)
    )
    need = np.minimum(1, ceil / np.maximum(up, 1e-9))
    w = int(0.0045 * SR) | 1
    m = -maximum_filter1d(-need, w)
    rel = (
        lfilter([1 - np.exp(-1 / (0.06 * SR))], [1, -np.exp(-1 / (0.06 * SR))], m - 1)
        + 1
    )
    return x * uniform_filter1d(np.minimum(m, rel), w)[:, None]


for _ in range(4):
    mix = limit(
        mix * 10 ** ((-14.0 - meter.integrated_loudness(mix[: int(END * SR)])) / 20)
    )
n = int(END * SR)
out = ROOT + "audio/"
for name, x in (("mix", mix), ("voice", v2), ("music", music), ("effects", sfx)):
    assert np.isfinite(x).all() and np.abs(x).max() > 0.05, f"{name} is broken"
sf.write(out + "master.wav", mix[:n], SR, subtype="PCM_24")
for k, x in (("voice", v2), ("music", music), ("bed", bed), ("sfx", sfx)):
    sf.write(f"{out}stem_{k}.wav", x[:n], SR, subtype="PCM_16")
tp = np.abs(resample_poly(mix[:n], 4, 1, axis=0)).max()
print(
    f"master {meter.integrated_loudness(mix[:n]):.1f} LUFS, true peak {20*np.log10(tp):.2f} dB"
)
m = act[:n] > 0.9


def r(x):
    return 20 * np.log10(np.sqrt((x[:n][m] ** 2).mean()) + 1e-9)


def band(x):
    return sosfiltfilt(butter(2, [300, 4000], "band", fs=SR, output="sos"), x, axis=0)


print(
    f"while speaking, 300-4000 Hz: voice {r(band(v2)):.1f} dB, music {r(band(bed)):.1f} dB, effects {r(band(sfx)):.1f} dB"
)
