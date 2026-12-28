"""Everything you hear, computed: a soft lo-fi band, close-up sounds of wood, cups, paper and beads, and the voice.
Every sound is placed from plan.py, the beads from the bead simulation.   usage: sound.py out.wav [stems]"""
import sys, os, json, numpy as np, soundfile as sf; from scipy.signal import butter, sosfiltfilt, sosfilt, fftconvolve; from scipy.ndimage import uniform_filter1d
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE + '/sh'); import plan as P; from mastering import peaking, follow, deess, limit, meter
SR = 48000; TAU = 2 * np.pi; N = round(P.BEATS * P.B * SR); T = P.T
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
# ---- close-up sounds
def wood(big=1., seed=0): t = tt(.32); j = np.random.default_rng(seed).uniform(.96, 1.04, 5); return fade(modal(np.array([210, 480, 930, 1720, 2850]) * j / big, [.9, .8, .55, .3, .16], [.05 * big, .038 * big, .024, .014, .008], .32, seed) + .5 * filt(noise(.32, seed + 9), 'band', [700, 5000]) * E(t, .0035), .0010)
def click(seed=0): t = tt(.12); j = np.random.default_rng(seed).uniform(.95, 1.05, 4); return fade(modal(np.array([1450, 2650, 4100, 6300]) * j, [.5, .55, .4, .2], [.012, .010, .007, .004], .12, seed) + .35 * np.sin(TAU * 230 * t) * E(t, .02) + .4 * filt(noise(.12, seed), 'band', [2000, 9000]) * E(t, .0022), .0002)
def cup(seed=0):
    t = tt(.5); j = np.random.default_rng(seed).uniform(.985, 1.015); a = modal(np.array([2130, 3420, 4870, 7050]) * j, [.5, .32, .2, .08], [.075, .05, .035, .02], .5, seed) + .4 * np.sin(TAU * 520 * j * t) * E(t, .03); x = np.zeros(int(.6 * SR)); x[:len(a)] += a
    for d, g in ((.047, .34), (.081, .16)): i = int(d * SR); x[i:i + len(a)] += g * a[:len(x) - i]
    return fade(x, .0003)
def glass(seed=0): return fade(modal([1870, 3150, 5230, 7900], [.5, .45, .28, .1], [.16, .11, .07, .04], .8, seed) + .3 * filt(noise(.8, seed), 'band', [3000, 9000]) * E(tt(.8), .002), .0003)
def soft(seed=0): t = tt(.26); f = 92 + 75 * E(t, .025); return fade(np.sin(TAU * np.cumsum(f) / SR) * E(t, .055) + .9 * filt(noise(.26, seed), 'low', 900) * E(t, .022) + .16 * filt(noise(.26, seed + 1), 'band', [1200, 4200]) * E(t, .010), .0045)
def paper(seed=0, d=.2):
    r = np.random.default_rng(seed); n = int(d * SR); x = np.zeros(n); k = r.integers(0, n, 130); x[k] = r.standard_t(2.5, 130) * E(k / SR, .045); x = np.clip(x, -6, 6); return fade(.55 * filt(x, 'band', [1500, 9500]) * 3 + .10 * filt(noise(d, seed), 'band', [2500, 9000]) * E(tt(d), .035) + .45 * np.sin(TAU * 165 * tt(d)) * E(tt(d), .025), .0004)
def bubble(k=0): d = .075; t = tt(d); f = (330 + 26 * k) * (1 + .75 * (t / d) ** .7); return fade(np.sin(TAU * np.cumsum(f) / SR) * np.sin(np.pi * np.minimum(1, t / d) ** .55) ** 1.3, .002, .012)
def kal(m, d=1.7):
    f = mtof(m); t = tt(d); q = (60 / m) ** 1.2; return fade(np.sin(TAU * f * t * 1.0006) * E(t, .52 * q) + .5 * np.sin(TAU * f * t * .9992) * E(t, .75 * q) * .6 + .10 * np.sin(TAU * 2.004 * f * t) * E(t, .2) + .17 * np.sin(TAU * 5.42 * f * t) * E(t, .055) * (5.42 * f < 9000) + .06 * np.sin(TAU * 8.9 * f * t) * E(t, .03) * (8.9 * f < 12000) + .25 * np.sin(TAU * 190 * t) * E(t, .018) + .10 * filt(noise(d, m), 'band', [1500, 6000]) * E(t, .003), .0012, .2)
SND = dict(wood=lambda s: wood(1., s), click=click, cup=cup, glass=glass, soft=soft, paper=paper); LEVEL = dict(wood=.33, click=.36, cup=.27, glass=.24, soft=.44, paper=.34)
def rub(v, seed, lo=260, hi=3000):   # wood sliding on wood, as fast as it moves
    n = len(v); r = np.random.default_rng(seed); x = r.standard_normal(n); a = filt(x, 'band', [lo, hi]) + .5 * filt(r.standard_normal(n), 'band', [90, 260]) * 1.2 + .22 * filt(r.standard_normal(n), 'band', [3000, 8500]); g = uniform_filter1d(np.abs(filt(r.standard_normal(n), 'low', 38)) ** 1.1, 200); g = .55 + .45 * g / g.mean(); return a * g * v
# ---- the band
def ep(m, d, v=.7):   # an electric piano with enough middle to be heard on a phone
    f = mtof(m); t = tt(d + .5); I = v * (2.3 * E(t, .5) + .75); w = TAU * f * t; r = 14 if m < 58 else 11 if m < 66 else 7; x = np.sin(w + I * np.sin(w)) * .72 + .30 * np.sin(2 * w + .5 * I * np.sin(2 * w)) * E(t, .9) + .16 * np.sin(3 * w) * E(t, .7) + .11 * np.sin(4 * w) * E(t, .55) + .13 * v * np.sin(r * w) * E(t, .10); e = E(t, 1.9 * (60 / m) ** .8) * np.minimum(1, t / .004); k = int(d * SR); e[k:] *= E(t[:len(t) - k], .13); a = .17 * np.sin(TAU * 4.3 * t + m); x = np.tanh(1.5 * x * e) / 1.5
    return fade(np.stack([x * (1 - a), x * (1 + a)], 1) * v, .003, .05)
def pluck(m, d=1.1, seed=0):   # a soft nylon string
    f = mtof(m); n = int(d * SR); p = SR / f; k = int(p); r = np.random.default_rng(seed + m); b = r.standard_normal(k); b = np.convolve(np.concatenate([b, b[:9]]), np.ones(9) / 9, 'valid')[:k]; b -= b.mean(); y = np.zeros(n + k + 2); y[:k] = b; fr = p - k; from scipy.signal import lfilter; g = .996 ** (220 / f)
    a = np.zeros(k + 3); a[0] = 1; a[k] = -g * .5 * (1 - fr); a[k + 1] = -g * .5; a[k + 2] = -g * .5 * fr; x = np.zeros(n); x[:k] = b[:n]; y = lfilter([1.], a, x); y /= np.abs(y).max(); return fade(filt(y, 'low', 3600, 1) * E(tt(d), .55), .002, .1)
def bass(m, d, v=.8): f = mtof(m); t = tt(d + .12); w = TAU * f * t; x = np.sin(w) + .28 * np.sin(2 * w) * E(t, .5) + .10 * np.sin(3 * w) * E(t, .2); e = np.minimum(1, t / .009) * E(t, 1.4); k = int(d * SR); e[k:] *= E(t[:len(t) - k], .035); x = np.tanh(2.6 * x * e) * .55 * v; return fade(np.stack([x, x], 1), .003, .03)
def pad(ms, d, v=.3):
    t = tt(d + .9); x = np.zeros((len(t), 2))
    for m in ms:
        for c, dt in ((0, .997), (1, 1.003), (0, 1.0012), (1, .9988)): f = mtof(m) * dt; x[:, c] += sum(np.sin(TAU * f * h * t + h * m) / h ** 1.7 for h in range(1, 7))
    e = np.sin(np.minimum(1, t / .8) * np.pi / 2) ** 2; k = int(d * SR); e[k:] *= np.cos(np.linspace(0, np.pi / 2, len(t) - k)) ** 2; return filt(x, 'low', 1500) * e[:, None] * v / len(ms)
def kick(v=1.): t = tt(.3); f = 50 + 78 * E(t, .022); x = np.tanh(1.6 * np.sin(TAU * np.cumsum(f) / SR) * E(t, .10)) + .08 * filt(noise(.3, 5), 'band', [900, 3000]) * E(t, .004); return fade(np.stack([x, x], 1) * v, .001, .06)
def rim(v=1., s=0): t = tt(.2); x = modal([410, 1180, 1790], [.5, .6, .35], [.018, .012, .008], .2, s) + .45 * filt(noise(.2, 40 + s), 'band', [1300, 6500]) * E(t, .038) * np.minimum(1, t / .003); return pan(fade(x) * v, .08)
def shaker(v=1., s=0): d = .11; t = tt(d); return pan(fade(filt(noise(d, 70 + s % 9), 'band', [5200, 12000]) * np.minimum(1, t / .016) * E(np.maximum(0, t - .016), .024) * v, .002), -.28)
CH = {'F': (29, (57, 60, 64, 67)), 'Dm': (38, (53, 57, 60, 64)), 'Bb': (34, (57, 60, 62, 65)), 'Cs': (36, (58, 62, 65, 67)), 'C': (36, (58, 62, 64, 67)), 'Am': (33, (55, 60, 64, 67)), 'Gm': (31, (53, 57, 58, 62))}
SONG = [(0, 4, 'F'), (4, 4, 'Dm'), (8, 4, 'Bb'), (12, 2, 'Cs'), (14, 2, 'C'), (16, 4, 'F'), (20, 2, 'Am'), (22, 2, 'Dm'), (24, 4, 'Bb'), (28, 2, 'Gm'), (30, .5, 'Cs'), (34, 2, 'F'), (36, 2, 'Bb'), (38, 2, 'Cs'), (40, 2, 'Dm'), (42, 3, 'F'), (45, 1.75, 'Bb'), (46.75, 1.25, 'F')]
def band():
    o = np.zeros((N, 2)); dr = np.zeros((N, 2)); r = np.random.default_rng(3); sw = lambda b: b + (.055 if abs(b * 2 % 2 - 1) < .01 else 0)
    for b, n, c in SONG:
        root, v = CH[c]; hits = [(0, .78, min(n, 1.45)), (1.5, .46, 1.0), (2.75, .40, 1.1)] if n >= 4 and 4 <= b < 42 and b != 12 else [(0, .74, n + (.8 if b >= 42 else 0))] + ([(1.5, .42, .5)] if n >= 2 and 16 <= b < 42 else [])
        for h, vel, d in hits:
            for k, m in enumerate(v): put(o, ep(m, T(d), vel * (1.0 if k else .9)), T(sw(b + h)) + .011 * k + r.uniform(0, .004), .19)
        if b >= 4 and not 12 <= b < 16:
            for h, d, m, g in ((0, 1.3, root, 1.), (1.5, .8, root + 12 if root < 34 else root + 7, .62), (2.5, 1.2, root, .8)) if n >= 4 else ((0, n * .92, root, 1.),): put(o, bass(m, T(d), g), T(sw(b + h)), .27)
    for b, n, c in SONG:   # a quiet string pattern in eighths over the chords
        if b < 4 or b >= 42 or 12 <= b < 16 or 30 <= b < 34: continue
        v = CH[c][1]; line = [v[1] + 12, v[2] + 12, v[3] + 12, v[2] + 12, v[0] + 12, v[2] + 12, v[3] + 12, v[1] + 24 if v[1] + 24 < 87 else v[1] + 12]
        for k in range(int(n * 2)):
            if (k % 8) in (0, 2, 3, 5, 6) and b * 1. + k / 2 < 42: put(o, pan(pluck(line[k % 8], 1.1, k), -.32 if k % 2 else .30), T(sw(b + k / 2)) + r.uniform(0, .006), .11 * (1. if k % 4 == 0 else .75))
    for b, n, c in ((12, 4, (46, 53, 58, 62, 67)), (30.5, 3.5, (48, 55, 58)), (34, 2, (53, 57, 60, 64)), (36, 6, (46, 53, 57, 62)), (42, 5.2, (53, 57, 60, 67))): put(o, pad(c, T(n), .55), T(b), .30)
    for b in np.arange(4, 42, .25):
        if 11.9 < b < 16 or 30.4 < b < 34: continue
        q = b % 4
        if q in (0, 2.5) or (q == 1.75 and b > 16): put(dr, kick(.95 if q == 0 else .7 if q == 2.5 else .35), T(b))
        if q in (1, 3): put(dr, rim(.55, int(b)), T(b) + .006)
        if b * 2 % 1 == 0: put(dr, shaker(.34 if q % 1 else .19, int(b * 2)), T(sw(b)))
        elif b > 16 and r.random() < .3: put(dr, shaker(.10, int(b * 4)), T(b))
    o = filt(room(o, .9, .20, 4, 4600), 'low', 7500); return o, room(dr, .3, .07, 5)
# ---- the melody: every landing is a note
NOTE = [69, 72, 74, 77, 81] + [65, 69, 72, 76] + [69, 72, 76, 79] + [72, 76, 79, 81] + [74, 77, 81, 84] + [70, 74, 77, 81] + [74, 77, 81, 82] + [74, 77] + [84]
def foley():
    dry = np.zeros((N, 2)); mel = np.zeros((N, 2)); z = np.load(HERE + '/out/beads.npz'); x_of = lambda day: ((day - 1) // 7 - 1.5) * 1.09
    side = lambda x, b: max(-.75, min(.75, (x - P.cam(b)[0]) / P.cam(b)[2] * 1.5))
    for i, (n, a, day, (x, y), s, land, sf_, snd) in enumerate(P.ITEMS):
        p = side(x_of(day) + x, land); put(dry, pan(SND[snd](i * 7 + 1), p), T(land), LEVEL[snd] * (1.0 if i < 5 else .8)); put(mel, pan(kal(NOTE[i]), p * .8), T(land) + .004, .26 if i < 5 else .205); put(dry, pan(bubble(i % 5 + (NOTE[i] - 65) // 3), p), T(land) - P.LEAD + .05, .052)
        if n == 'onigiri': put(mel, pan(kal(89), p * .8), T(land) + .11, .10)
    # lid: out at the start, in at the end
    t = np.arange(N) / SR; b = t / P.B; f = np.arange(0, N, 240); lo = np.array([P.lid_out(q) for q in b[f]]); v = np.interp(np.arange(N), f, np.gradient(lo, 240 / SR)) * (b < 3.4); v *= np.clip((3.4 - b) / 1.2, 0, 1) * np.clip(t / .03, 0, 1); put(dry, pan(rub(np.clip(v / 5, 0, 1.1) ** .8, 11), 0), 0, .115)
    li = np.array([P.lid_in(q) for q in b[f]]); v = -np.interp(np.arange(N), f, np.gradient(li, 240 / SR)) * (b > P.LID_IN[0]) * (b < P.LID_IN[1]); g = np.clip((b - P.LID_IN[0]) / .8, 0, 1); put(dry, pan(rub(np.clip(v / 6, 0, 1.) ** .75 * g, 12), 0), 0, .10)
    e = T(P.LID_IN[1]); put(dry, pan(wood(1.7, 21), 0), e, .40); put(dry, pan(wood(1.15, 22), .1), e + .052, .16); put(dry, pan(click(23), -.05), e, .11)
    for i, (n, a, (x, y), s, land, snd) in enumerate(P.END): put(mel, pan(kal((77, 81, 84, 88)[i]), x / 3), T(land), .15); put(dry, pan(SND[snd](60 + i), x / 3), T(land), LEVEL[snd] * .62); put(dry, pan(bubble(5 + i), x / 3), T(land) - P.LEAD + .05, .03)
    e, p = T(P.PILL['land']), T(P.PILL['press']); put(dry, pan(wood(1.2, 61), 0), e, .23); put(dry, pan(soft(62), 0), e, .22); put(mel, pan(kal(77), -.1), e, .12); put(mel, pan(kal(89), .1), e, .09)
    put(dry, pan(wood(.95, 63), 0), p, .28); put(dry, pan(click(64), 0), p, .25); put(dry, pan(soft(65), 0), p, .28); put(dry, pan(click(66), .05), p + .15, .17); put(mel, pan(kal(84, 1.2), 0), p + .02, .12); put(mel, pan(kal(89, 1.2), 0), p + .10, .10)
    # beads: each knock of the simulation is one tiny click
    K = z['knocks']; r = np.random.default_rng(8); bank = []
    for k in range(90): q = r.uniform(.62, 1.45); d = .03; bank.append(fade(modal(np.array([3300, 5150, 7600]) * q, [.6, .4, .2], [.0065, .0045, .003], d, k) + .25 * filt(noise(d, k + 300), 'band', [2500, 9000]) * E(tt(d), .0015), .0002, .008))
    low = [fade(modal(np.array([780, 1650, 3100]) * r.uniform(.7, 1.4), [.8, .4, .2], [.014, .009, .005], .06, k + 50), .0003, .01) for k in range(40)]; g = np.minimum(1, (K[:, 1] / 11)) ** 1.35; be = np.zeros((N, 2))
    for (tk, sp, x, wall), gg in zip(K, g):
        if gg > .012: put(be, pan((lambda L: L[r.integers(len(L))])(low if wall > .5 and r.random() < .7 else bank), np.clip(x / 2.6, -.8, .8)), T(P.POUR) + tk, gg * (.7 if wall > .5 else 1.))
    be = be / np.sqrt((uniform_filter1d((be ** 2).mean(1), 4800)).max()) * .085; dry += be; e = follow(np.abs(be).max(1), .02, .15); wash = pan(filt(noise(N / SR, 77)[:N], 'band', [2200, 8000]), 0) * (e / e.max())[:, None]; dry += wash * .012
    # the big dinner: rests on the rim, the wall slides, everything fits
    q = P.SUSHI; tt_, t1 = T(q['touch']), T(q['land']); put(dry, pan(bubble(1), 0), T(q['come']) + .05, .07); put(dry, pan(wood(1.25, 31), -.2), tt_, .30); put(dry, pan(wood(1.1, 32), .2), tt_ + .16, .16); put(dry, pan(wood(1.0, 33), -.1), tt_ + .33, .07); put(mel, pan(kal(70), 0), tt_, .15); put(mel, pan(kal(69), 0), tt_ + .16, .09)
    a, c = map(T, q['slide']); w = np.clip((t - a) / (c - a), 0, 1); v = 30 * w ** 2 * (1 - w) ** 2 / 1.875; put(dry, pan(rub(v, 13, 420, 3800), .15), 0, .12)
    for k in range(9): put(dry, pan(click(80 + k), .15), a + (c - a) * (.16 + .68 * k / 8), .05 + .02 * (k in (3, 4, 5)))
    put(dry, pan(wood(.9, 34), .2), c, .36); put(dry, pan(click(35), .2), c, .14); put(dry, pan(wood(1.45, 36), -.05), t1, .33); put(dry, pan(soft(37), 0), t1, .36); put(dry, pan(cup(38), .15), t1 + .02, .06)
    for k, m in enumerate((65, 72, 76, 79, 84)): put(mel, pan(kal(m, 2.2), -.3 + .15 * k), t1 + .045 * k, .20)
    # the glints on the full savings and on the dinner that fits: far, high, quiet
    D = json.loads(open(HERE + '/film/data.js').read()[len('const D = '):].rstrip().rstrip(';')); t2 = T(P.POUR) + D['beads'][-1] + .06
    for t0, G, a in ((t2, ((-.5, 0, 84), (-.2, .13, 89), (.3, .20, 93), (.1, .26, 96), (.5, .40, 101)), .060), (t1 + .02, ((-.4, .06, 89), (.2, .16, 93), (-.2, .24, 96), (.4, .30, 101), (.1, .40, 98), (-.4, .46, 105)), .036)):
        for p, d, m in G: put(mel, pan(kal(m, .9), p), t0 + d + .11, a)
    # the ripple: one soft run up the scale
    sc = [53, 55, 57, 60, 62]; run = [sc[k % 5] + 12 * (k // 5) for k in range(28)]; days = sorted(range(1, 29), key=lambda d: 1.6 * ((d - 1) // 7) + (d - 1) % 7)
    for k, d in enumerate(days): put(mel, pan(kal(run[min(27, k)] + 0, 1.2), side(x_of(d), 38)), T(P.RIPPLE) + P.WAVE * (1.6 * ((d - 1) // 7) + (d - 1) % 7), .062 + .0012 * k)
    return room(dry, .22, .10, 2, 7000), room(mel, 1.1, .24, 3, 6500)
def voice():
    o = np.zeros(N); spans = []
    for b, k, s in P.SAID: x, _ = sf.read(f'{HERE}/voice/final/{k}.flac'); x = x / np.sqrt(np.mean(x[np.abs(x) > .1 * np.abs(x).max()] ** 2)) * .16; i = int(T(b) * SR); o[i:i + len(x)] += x[:N - i]; spans.append((T(b), T(b) + len(x) / SR))
    o = filt(o, 'high', 85); g = np.minimum(1, (.13 / np.maximum(follow(o, .004, .09), 1e-4)) ** .42); o = o * g; o = peaking(o, 230, 1.2, .8); o = peaking(o, 2900, 3.2, .8); o = peaking(o, 9500, 2.5, .7); o = deess(o, .030, 3.2, 5200); return o, spans
if __name__ == '__main__':
    mu, dr = band(); fo, me = foley(); vo, spans = voice(); t = np.arange(N) / SR; e = follow(vo, .012, .28); k = np.clip(e / .09, 0, 1); k = uniform_filter1d(k, int(.03 * SR))
    ident = lambda x, d: x * (10 ** (-d * k / 20))[:, None]; dip = lambda x, d: x - filt(x, 'band', [900, 5200], 1) * (1 - 10 ** (-d * k / 20))[:, None]
    mu = dip(ident(mu, 4.5), 5.) * .46; dr = dip(ident(dr, 2.5), 4.) * .15; fo = dip(ident(fo, 3.), 6.) * 1.05; me = dip(ident(me, 3.5), 4.5) * .42; vv = np.stack([vo, vo], 1) * 1.30
    crackle = np.random.default_rng(6); c = np.zeros(N); i = crackle.integers(0, N, 420); c[i] = crackle.standard_t(3, 420) * .02; hiss = filt(np.random.default_rng(7).standard_normal((N, 2)), 'band', [300, 7000]) * .00055; bed = filt(np.stack([c, np.roll(c, 9)], 1), 'band', [900, 6500]) + hiss
    mix = mu + dr + fo + me + vv + bed * np.clip(t / .3, 0, 1)[:, None]; w = np.ones(N); w[:1920] = np.sin(np.linspace(0, np.pi / 2, 1920)) ** 2; f = int(.35 * SR); w[-f:] = np.cos(np.linspace(0, np.pi / 2, f)) ** 2; mix = filt(mix, 'high', 28) * w[:, None]
    for _ in range(4): mix = limit(mix * 10 ** ((-14.0 - meter.integrated_loudness(mix)) / 20), .80)
    print('loudness', round(meter.integrated_loudness(mix), 2), 'peak dB', round(20 * np.log10(np.abs(mix).max()), 2), 'speech', [(round(a, 2), round(b, 2)) for a, b in spans]); sf.write(sys.argv[1], mix, SR, subtype='PCM_24')
    if len(sys.argv) > 2:
        for n, x in (('music', mu + dr), ('foley', fo), ('melody', me), ('voice', vv)): sf.write(f'{sys.argv[2]}/{n}.wav', x * w[:, None], SR, subtype='PCM_24'); L = x[np.abs(x).max(1) > 1e-3]; print(n, round(meter.integrated_loudness(x), 1), 'LUFS')
