"""sounds for the ad that my older toolbox does not have; all generated, 48 kHz stereo"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, functools; sys.path.insert(0, PV + 'audio')
from synth import *
from scipy.signal import resample_poly, lfilter
C = functools.lru_cache(None); sat = lambda x, g: np.tanh(x * g) / np.tanh(g); osc = lambda f: np.sin(TAU * np.cumsum(f) / SR); E = lambda t, d: np.exp(-t / d)
def place(out, x, t, g=1.):
    i = int(t * SR); n = min(len(x), len(out) - i)
    if n > 0: out[i:i + n] += x[:n] * g
    return out
@C
def cow(m, d=.42, g=1.):
    """pitched cowbell: two square-like voices a rough fifth apart, short click, long thin tail"""
    f, t = mtof(m), tt(d); s = 0
    for r, a in ((1., 1.), (1.482, .8)):
        for k in range(1, 40, 2):
            if f * r * k > 14000: break
            s = s + a / k ** .85 * np.sin(TAU * f * r * k * t + k)
    s = bp(s, max(300, f * .8), 7000, 1); e = .62 * E(t, .035) + .38 * E(t, .15); return fade(st(sat(s * e * 1.2, 1.8), 0), .0008, .03) * .30
@C
def sub(m0, m1=None, d=.4, drive=2.6, gl=.05):
    """808: sine with a pitch drop at the start, a glide to m1, driven until the harmonics can be heard on a phone"""
    t = tt(d); a = mtof(m0); b = mtof(m1 if m1 is not None else m0); f = a * (1 + 1.6 * E(t, .012)); f = f + (b - a) * np.clip((t - d * .55) / max(gl, .01), 0, 1); s = osc(f)
    x = sat(s, drive) + .22 * lp(sat(s, 9.), 1500); return fade(st(x, 0), .002, .05) * np.minimum(1, (d - t) / .06).clip(0)[:, None] * .5
@C
def hkick():
    t = tt(.34); f = 50 + 190 * E(t, .018) + 60 * E(t, .06); x = sat(osc(f) * E(t, .11), 3.4) + .35 * hp(noise(.34, 5), 1800) * E(t, .004) + .12 * bp(noise(.34, 6), 300, 900) * E(t, .02); return fade(st(sat(x, 1.5), 0), .0006, .04) * .85
@C
def snare(seed=0):
    t = tt(.26); x = bp(noise(.26, 40 + seed), 1100, 9000) * E(t, .06) + .7 * np.sin(TAU * 205 * t + 3 * E(t, .01)) * E(t, .035) + .5 * hp(noise(.26, 41 + seed), 4000) * E(t, .02); return fade(st(sat(x, 1.6), 0), .0004, .03) * .5
@C
def openhat(seed=0): t = tt(.22); return fade(np.stack([hp(noise(.22, 60 + seed + c), 7000, 4) * E(t, .075) for c in (0, 1)], 1), .0006, .03) * .22
# ---- the blows
@C
def punch(big=1., seed=0):
    """thump, smack, air: big 1 = the first one, .6 = a jab"""
    t = tt(.9); f = 46 + 120 * big * E(t, .03) + 40 * E(t, .12); th = sat(osc(f) * E(t, .11 + .13 * big), 2.6); r = noise(.9, 70 + seed)
    sm = bp(r, 1300, 5200) * (E(t, .010) + .25 * E(t, .045)); kn = bp(noise(.9, 71 + seed), 260, 950) * E(t, .032); lea = lp(hp(noise(.9, 72 + seed), 500), 2400) * E(t, .018)
    x = np.stack([th + 1.1 * sm + .9 * kn + .8 * lea] * 2, 1); air = np.stack([hp(noise(.9, 73 + seed + c), 2600) * E(t, .11) * .12 * big for c in (0, 1)], 1); return fade(sat(x * 1.1 + air, 1.5), .0003, .15) * .8
@C
def slap(seed=0, wet=.5):
    t = tt(.4); a = bp(noise(.4, 80 + seed), 900, 6500) * (E(t, .007) + .2 * E(t, .05)); b = bp(noise(.4, 81 + seed), 200, 800) * E(t, .03); w = bp(noise(.4, 82 + seed), 500, 2600) * E(t, .09) * wet * (1 + np.sin(TAU * 38 * t)) * .5; return fade(st(sat((a + b + w) * 1.4, 1.6), 0), .0004, .06) * .75
@C
def splat():
    d = .8; t = tt(d); r = np.random.default_rng(4); x = bp(noise(d, 90), 260, 1500) * E(t, .07) + bp(noise(d, 91), 1500, 6000) * E(t, .02) * .8 + sat(osc(60 + 120 * E(t, .03)) * E(t, .1), 2)
    for i in range(16):  # drops
        q = tt(.09); f = r.uniform(300, 900); s = osc(f * (1 + 1.2 * q / .09)) * E(q, .018) * r.uniform(.15, .5); j = int(r.uniform(.04, .5) * SR); x[j:j + len(q)] += s
    return fade(st(sat(x, 1.7), 0), .0005, .1) * .7
@C
def boing():
    d = .75; t = tt(d); f = 165 * (1 + .55 * np.sin(TAU * 10.5 * t) * E(t, .22)) * (1 + .5 * E(t, .03)); s = sum(osc(f * k) / k ** 1.2 for k in (1, 2, 3, 5)); th = sat(osc(48 + 90 * E(t, .03)) * E(t, .12), 2.4); r = bp(noise(d, 95), 250, 1300) * E(t, .03); return fade(st(sat(s * E(t, .2) * .55 + th + r, 1.4), 0), .0006, .1) * .7
@C
def boxes():
    out = np.zeros((int(.8 * SR), 2))
    for i, (q, g) in enumerate(((0, 1.), (.15, .75), (.30, .8), (.38, .4))):
        t = tt(.3); x = bp(noise(.3, 100 + i), 120, 900) * E(t, .045) + sat(osc(70 + 60 * E(t, .03)) * E(t, .07), 2) * .8 + bp(noise(.3, 104 + i), 1500, 4500) * E(t, .008) * .7; place(out, st(fade(sat(x, 1.5), .0005, .04), (-.3, .35, -.1, .4)[i]), q, g * .8)
    return out
@C
def wub():
    d = .62; t = tt(d); f = 55.; s = sum(np.sin(TAU * f * k * t) / k ** .7 for k in range(1, 40)); l = .5 - .5 * np.cos(TAU * 7 * t + .4); lo, mi = lp(s, 240), bp(s, 240, 2600); x = sat((lo + mi * l * 1.3) * .5, 3.) * np.minimum(1, (d - t) / .1); sq = np.sin(TAU * 2480 * t + 2 * np.sin(TAU * 6 * t)) * np.minimum(1, t / .2) * .05; return fade(st(x + sq, .25), .002, .06) * .55
@C
def fwap(): t = tt(.35); return fade(st(bp(noise(.35, 110), 350, 2400) * E(t, .035) + lp(noise(.35, 111), 300) * E(t, .05) * 1.5 + hp(noise(.35, 112), 3000) * E(t, .1) * .25, 0), .0006, .06) * .8
@C
def bigbell(f=622., d=1.6):
    t = tt(d); x = sum(a * np.sin(TAU * f * r * t + r) * E(t, q) for r, a, q in ((1, 1, .6), (2.02, .55, .4), (2.74, .5, .3), (4.1, .3, .2), (5.42, .22, .12), (.5, .35, .7))); return fade(st(x + .4 * hp(noise(d, 7), 3000) * E(t, .003), 0), .0004, .2) * .30
@C
def ring(n=3, gap=.13):
    out = np.zeros((int((1.5 + n * gap) * SR), 2)); [place(out, bigbell(1175., 1.4), i * gap, .9) for i in range(n)]; return out
@C
def coin(i=0):
    t = tt(.30); m = (83, 86, 88, 90, 93, 95)[i % 6]; x = np.sin(TAU * mtof(m) * t) * E(t, .05) + .7 * np.sin(TAU * mtof(m) * 2.76 * t) * E(t, .035) + .3 * np.sin(TAU * mtof(m) * 5.4 * t) * E(t, .012); return fade(st(x, ((i * 37) % 11 - 5) * .14), .0004, .05) * .20
@C
def chaching():
    out = np.zeros((int(1.3 * SR), 2)); t = tt(.05); [place(out, st(bp(noise(.05, 120 + i), 1500, 6000) * E(t, .006), -.2), q, .5) for i, q in enumerate((0, .045))]; place(out, bigbell(2093., 1.1), .075, .75); place(out, bigbell(2637., 1.1), .1, .6); [place(out, coin(i), .1 + .045 * i, .8) for i in range(6)]; return out
@C
def boop():
    d = .34; t = tt(d); f = 620 + 620 * np.sin(np.pi * np.clip(t / .16, 0, 1)) ** 1.3 + 40 * np.sin(TAU * 30 * t); s = osc(f) + .35 * osc(f * 2) + .2 * osc(f * 3); a = np.minimum(1, t / .008) * np.where(t < .13, 1, E(t - .13, .035)); return fade(st((s + bp(noise(d, 130), 1500, 5000) * .15) * a, 0), .001, .04) * .42
@C
def slide(d=.42, a=1750., b=260.): t = tt(d); p = t / d; f = a * (b / a) ** (p ** 1.15) * (1 + .012 * np.sin(TAU * 13 * t)); return fade(st((osc(f) + .14 * osc(2 * f) + .05 * bp(noise(d, 131), 1000, 5000)) * np.sin(np.pi * np.clip(p, 0, 1) ** .5) ** .5, 0), .008, .05) * .30
@C
def heart():
    t = tt(.42); x = sat(osc(44 + 34 * E(t, .03)) * E(t, .07), 2.4); y = np.zeros_like(x); j = int(.17 * SR); y[j:] = x[:-j] * .7; return fade(st(lp(x + y, 320, 2) + .25 * lp(hp(x + y, 90), 700), 0), .001, .05) * .9
@C
def clock(i=0): t = tt(.06); return st(fade(bp(noise(.06, 140 + i), 2600 - 500 * (i % 2), 6000) * E(t, .004) + .4 * np.sin(TAU * (2100 - 400 * (i % 2)) * t) * E(t, .008), .0003, .01), .2 - .4 * (i % 2)) * .30
@C
def thud(): t = tt(.8); return fade(st(sat(osc(38 + 60 * E(t, .04)) * E(t, .17), 2.2) + lp(noise(.8, 150), 500) * E(t, .05) * 1.6 + bp(noise(.8, 151), 80, 260) * E(t, .15), 0), .0006, .1) * .85
@C
def boom(d=2.4): t = tt(d); f = 47 + 60 * E(t, .09); x = sat(osc(f) * E(t, .19 * d), 3.2) + .22 * lp(noise(d, 152), 220) * E(t, .5) + .5 * bp(noise(d, 153), 300, 2600) * E(t, .03) + .3 * hp(noise(d, 154), 2500) * E(t, .08); return fade(st(sat(x, 1.4), 0), .0005, .4) * .85
@C
def slam(): t = tt(.7); x = sat(osc(52 + 110 * E(t, .025)) * E(t, .13), 2.6) + bp(noise(.7, 155), 400, 3600) * E(t, .022) * .9 + hp(noise(.7, 156), 3500) * E(t, .05) * .35; return fade(st(sat(x, 1.5), 0), .0005, .1) * .8
@C
def clang(): t = tt(1.); x = sum(a * np.sin(TAU * f * t) * E(t, q) for f, a, q in ((421, .7, .3), (617, .8, .28), (988, .8, .2), (1461, .6, .16), (2214, .5, .1), (3307, .3, .06))); return fade(st(sat(x * .6 + sat(osc(60 + 90 * E(t, .02)) * E(t, .1), 2) * .8 + bp(noise(1., 157), 1500, 6000) * E(t, .006), 1.3), 0), .0004, .2) * .5
@C
def chomp():
    out = np.zeros((int(.42 * SR), 2)); r = np.random.default_rng(9)
    for i in range(26): t = tt(.03); q = r.beta(1.3, 3) * .3; place(out, st(bp(noise(.03, 160 + i), 900 + 80 * i, 5200) * E(t, r.uniform(.002, .008)), r.uniform(-.3, .3)), q, r.uniform(.4, 1.) * .9)
    t = tt(.12); return place(out, st(bp(noise(.12, 190), 180, 700) * E(t, .02), 0), 0, .9)
@C
def pop(p=0): t = tt(.14); f = 420 * 2 ** (p / 12) * (1 + 1.1 * (1 - E(t, .02))); return fade(st(osc(f) * E(t, .032) + .2 * bp(noise(.14, 200 + p), 1500, 5000) * E(t, .005), ((p * 5) % 7 - 3) * .12), .0008, .02) * .42
@C
def plink(m): t = tt(.5); f = mtof(m); x = np.sin(TAU * f * t + 1.2 * np.sin(TAU * f * 3.01 * t) * E(t, .02)) * E(t, .11) + .3 * np.sin(TAU * f * 2 * t) * E(t, .06); return fade(st(x, ((m * 5) % 9 - 4) * .13), .0008, .06) * .27
@C
def applause(d=2.6):
    r = np.random.default_rng(12); out = np.zeros((int(d * SR), 2)); K = []
    for i in range(14): t = tt(.06); c = r.uniform(900, 1900); K.append(bp(noise(.06, 210 + i), c * .6, c * 2.6) * E(t, r.uniform(.006, .014)))
    for i in range(int(d * 230)): q = r.uniform(0, d - .07); place(out, st(K[r.integers(14)], r.uniform(-.9, .9)), q, r.uniform(.1, .5) * min(1, q / .12 + .3) * min(1, (d - q) / .9))
    return out * .55
def whoosh(d=.35, top=4200, seed=3, up=False): x = sweep(d, lambda q: 240 * (top / 240) ** (np.sin(np.pi * min(1, q * 1.02)) if not up else q), lambda q: np.sin(np.pi * q ** .85) ** 1.6 if not up else .1 + .9 * q ** 2.2, .75, seed); q = np.linspace(-.8, .8, len(x)); return np.stack([x[:, 0] * np.sqrt((1 - q) / 2 + .15), x[:, 1] * np.sqrt((1 + q) / 2 + .15)], 1)
def tapestop(x, t0, d):
    """the tape is braked: speed falls from 1 to 0 within d seconds"""
    i, n = int(t0 * SR), int(d * SR); p = np.arange(n) / n; pos = i + np.cumsum((1 - p) ** 1.3); k = pos.astype(int); f = (pos - k)[:, None]; y = x[k] * (1 - f) + x[np.minimum(k + 1, len(x) - 1)] * f; out = x.copy(); out[i:i + n] = y * np.minimum(1, (1 - p) * 6)[:, None]; return out
