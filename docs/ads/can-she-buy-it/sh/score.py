"""music, small sounds and voices of the film, on the same plan as the picture (film/tl.js); everything but the voices is computed here
usage: score.py out.wav [folder for the parts]"""
import sys, os, re, json, functools; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ADS = H + '/..'
sys.path[:0] = [ADS + '/restock-my-month/sh', ADS + '/paycheck-vs-the-month/sh']   # `sound` is the calm film's, `inst` the paycheck film's
from inst import *; import sound as S, soundfile as sf; from mastering import peaking, follow, deess, limit, meter; from scipy.ndimage import uniform_filter1d
TL = json.loads(re.search(r'\{.*\}', open(H + '/film/tl.js').read(), re.S).group(0)); B = 60 / TL['bpm']; N = round(TL['beats'] * B * SR); T = lambda b: b * B; VO = TL['vo']; Q = lambda s: s / B
bus = {k: np.zeros((N + 3 * SR, 2)) for k in ('drum', 'low', 'syn', 'pad', 'fx', 'crowd', 'mus_s', 'fx_s')}; kicks = []; sw = lambda b: b + (.05 if round(b * 4) % 2 else 0)
def put(n, x, b, g=1., send=0., p=0., at=0.):
    x = st(x, p) if x.ndim == 1 else x; i = int(round((T(b) + at) * SR)); x = x[max(0, -i):]; i = max(0, i); m = min(len(x), len(bus[n]) - i); bus[n][i:i + m] += x[:m] * g
    if send: bus['fx_s' if n in ('fx', 'crowd') else 'mus_s'][i:i + m] += x[:m] * g * send
def file(n): a, _ = sf.read(f'{ADS}/paycheck-vs-the-month/voice/final/{n}.flac'); return a
# ---- instruments the older films do not have
@C
def snap(s=0):   # two fingers
    t = tt(.16); x = bp(noise(.16, 300 + s), 1500, 4200) * (E(t, .004) + .35 * E(np.maximum(0, t - .011), .011) * (t > .011)) + .55 * np.sin(TAU * (1750 + 60 * (s % 3)) * t) * E(t, .010) + .3 * np.sin(TAU * 980 * t) * E(t, .008); return fade(x, .0004, .03) * .55
@C
def pizz(m, d=.42):   # a plucked string, damped by the hand
    t = tt(d); x = S.pluck(m, d); x = x if x.ndim == 1 else x.mean(1); return fade(x * E(t, .13) + .25 * np.sin(TAU * mtof(m) * t) * E(t, .05) + .10 * bp(noise(d, m), 900, 3200) * E(t, .006), .0008, .05) * .9
@C
def walk(m, d=.4, v=1.):   # a bass that a phone can play: the string and its knock
    t = tt(d + .1); f = mtof(m); k = np.sin(TAU * f * t) + .55 * np.sin(TAU * 2 * f * t + .3) * E(t, .22) + .36 * np.sin(TAU * 3 * f * t) * E(t, .13) + .2 * np.sin(TAU * 4 * f * t) * E(t, .08) + .12 * np.sin(TAU * 6 * f * t) * E(t, .04); e = np.minimum(1, t / .004) * E(t, .55); n = int(d * SR); e[n:] *= E(t[:len(t) - n], .02)
    return fade(sat(k * e * .8, 2.0) + .22 * bp(noise(d + .1, m), 500, 1900) * E(t, .008), .001, .02) * .52 * v
@C
def nope():   # the wrong-answer sound, kept round
    d = .52; t = tt(d); s = sum(np.sin(TAU * f * k * t + k) / k ** 1.05 for f in (98., 103.8) for k in range(1, 16)); e = np.minimum(1, t / .006) * np.minimum(1, (d - t) / .09); g = 1 - .75 * np.exp(-((t - .19) / .022) ** 2); return fade(lp(sat(s * .35, 2.2), 1900) * e * g, .003, .04) * .42
@C
def yes():   # the right-answer sound
    o = np.zeros((int(1.9 * SR), 2)); [place(o, bell(m, 1.5, .7, p), q, g) for m, q, p, g in ((79, 0, -.2, .8), (83, .055, .2, .8), (86, .11, -.1, .9), (91, .165, .1, 1.))]; return o
@C
def whistle(a, b, d):   # a slide whistle
    t = tt(d); p = t / d; f = a * (b / a) ** (p ** 1.2) * (1 + .010 * np.sin(TAU * 12 * t)); return fade((osc(f) + .10 * osc(2 * f) + .10 * bp(noise(d, 7), 1200, 5000)) * np.sin(np.pi * np.clip(p, 0, 1) ** .55) ** .6, .01, .04) * .3
@C
def slabhit(k):   # a heavy tile lands on a pile
    t = tt(.6); x = sat(osc((62 - 4 * k) + 88 * E(t, .028)) * E(t, .12), 2.4) ; y = np.zeros(len(t)); w = S.wood(1.45 - .08 * k, 20 + k); y[:len(w)] = w; c = S.click(30 + k); y[:len(c)] += .35 * c; return fade(x * .95 + y * .75 + lp(noise(.6, 400 + k), 420) * E(t, .035) * 1.1, .0006, .1) * .72
@C
def spring(k):   # the hair under it
    d = .3; t = tt(d); f = (300 + 45 * k) * (1 + .30 * np.sin(TAU * 17 * t) * E(t, .10)); return fade((osc(f) + .35 * osc(2 * f)) * E(t, .075), .004, .05) * .2
@C
def tick(i): return clock(i)
@C
def reel(d):   # counters running: a soft purr of ticks
    o = np.zeros((int((d + .1) * SR), 2)); n = int(d * 26); [place(o, st(S.click(50 + i % 7) * (.6 + .4 * ((i * 7) % 5) / 4), .5 * np.sin(i)), d * (i / n) ** 1.0, .5) for i in range(n)]; return o
# ---- the band.  G minor and curious while we guess, G major when the answer is known
RIFF = (((0, 43, .42), (.75, 43, .16), (1.5, 46, .26), (2, 48, .40), (2.75, 50, .16), (3.5, 41, .32)), ((0, 43, .42), (.75, 43, .16), (1.5, 46, .26), (2, 48, .36), (2.5, 49, .2), (3, 50, .36), (3.5, 53, .28)))
def guess(b0, b1, bright=0):
    for k, b in enumerate(np.arange(b0, b1, 4.)):
        for q, m, d in RIFF[k % 2]: b + q < b1 and put('low', walk(m, T(d) + .03), sw(b + q), .92)
        for q, ms in ((.5, (58, 62, 65)), (1.0, (58, 62, 65)), (2.5, (58, 62, 64)), (3.0, (58, 62, 64))):
            if b + q < b1: [put('syn', pizz(m + 12), b + q, .30, .2, (-.35, 0, .35)[i], i * .006) for i, m in enumerate(ms)]
        for q, ms in ((0, (53, 58, 62, 65)), (2, (52, 58, 62, 64))): b + q < b1 and [put('syn', S.ep(m, T(1.7), .5), b + q, .065, .3, (-.3, .3)[i % 2], .008 * i) for i, m in enumerate(ms)]
        for q, m in (((1.75, 74), (2.25, 77), (3.75, 79)), ((1.75, 79), (2.25, 77), (2.75, 74), (3.75, 70)))[k % 2]: b + q < b1 and put('syn', S.kal(m + 0, .8), sw(b + q), .13, .4, .3 if m % 2 else -.3)
    for b in np.arange(b0, b1, .25):
        q = b % 4 if b0 % 4 == 0 else (b - b0) % 4
        if q in (0, 2, 2.75): put('drum', S.kick(.8 if q != 2.75 else .45), sw(b), .62); kicks.append((b, .6))
        if q in (1, 3): put('drum', snap(int(b)), b, .62, .22, .12); put('drum', snap(int(b) + 1), b, .30, .2, -.3, .013)
        if b % .5 == 0: put('drum', S.shaker(.55 if q % 1 else .30, int(b * 2)), b, .55)
        elif bright: put('drum', S.shaker(.22, int(b * 4)), sw(b), .55)
def climb(b0, b1, notes):   # two bars of holding one's breath
    n = len(notes); [(put('syn', pizz(m), b, .50 + .22 * i / n, .25, -.2), put('syn', pizz(m + 12), b, .30 + .2 * i / n, .25, .2)) for i, (b, m) in enumerate(notes)]
    for i, b in enumerate(np.arange(b0, b1, .5)): put('low', walk(int(notes[min(n - 1, i)][1]) - 24, T(.3)), b, .62); put('drum', S.shaker(.35 + .10 * i, i), b + .25, .5)
def party(b0, b1, prog, drums=1., lead=()):
    for b, n, ms, r in prog:
        [put('pad', pad(m, round(T(n) + .35, 3), .05, .35, 9), b, .16, .3) for m in ms]
        for q, g in ((0, 1.), (.75, .7), (1.5, .8)):
            if q < n: [put('syn', pluck(m + 12, .42, .16, .75), sw(b + q), .19 * g, .25, 0, i * .003) for i, m in enumerate(ms)]
        for q, m, d in ((0, r, .55), (.75, r, .2), (1.25, r + 7 if r < 45 else r - 5, .2), (1.5, r + 12 if r < 41 else r, .3)):
            if q < n: put('low', walk(m, T(d)), sw(b + q), .95)
    for b in np.arange(b0, b1, .25):
        q = b % 1
        if q == 0: put('drum', S.kick(1.), b, .85 * drums); kicks.append((b, .8 * drums))
        if q == 0 and b % 2 == 1: put('drum', clap(), b, .38 * drums, .15); put('drum', snap(int(b)), b, .5 * drums, .2, .1)
        put('drum', hat(.02, 25 + int(b * 4) % 4, -.2 + .13 * (int(b * 4) % 4)), sw(b), (.42 if q == .5 else .20) * drums)
    for b, m, g in lead: put('syn', S.kal(m, 1.3), b, .30 * g, .4, .15); put('syn', bell(m + 12, .9, .35), b, .10 * g, .5)
G, Em, Cc, D, Bm = (55, 59, 62, 67), (52, 59, 64, 67), (52, 60, 64, 67), (54, 57, 62, 66), (54, 59, 62, 66)
guess(0, 8); climb(8, 10, ((8, 62), (8.5, 63), (9, 64), (9.5, 65), (9.75, 66)))
put('syn', yes(), 0, .13, .3); put('fx', pop(4), 0, .30, .2)
# the bills: the bass walks down with every slab
for i, b in enumerate(TL['bills']): put('low', walk((43, 41, 39, 38)[i], T(.8)), b, 1.0); [put('syn', pizz(m), b, .34, .3, (-.2, .25)[j]) for j, m in enumerate(((67, 70), (65, 69), (63, 67), (62, 66))[i])]; put('drum', S.shaker(.4, i), b + .5, .5)
for b, ms, g in ((17.0, (55, 58, 62, 64), .8), (18.5, (54, 57, 60, 62), .7)): [put('syn', S.ep(m, T(1.3), g), b, .17, .3, 0, .012 * i) for i, m in enumerate(ms)]
for b, m in ((17.0, 43), (18.5, 38)): put('low', walk(m, T(1.2)), b, .75)
for b, m in ((19.0, 62), (19.25, 63), (19.5, 64), (19.75, 65)): put('syn', pizz(m), b, .42, .25, .1)
put('drum', snap(3), 19, .55, .25)
guess(20, 24, 1); climb(24, 27, ((24, 62), (24.5, 62), (25, 63), (25.5, 64), (26, 65), (26.25, 66), (26.5, 67), (26.75, 69)))
party(27, 32.25, ((27, 2, G, 43), (29, 2, Cc, 48), (31, 1.25, D, 38)), 1., ((27, 79, 1.), (27.5, 83, .9), (28, 86, 1.), (28.75, 88, .7), (29, 86, .9)))
# what MITA shows: the room gets quiet
for b, n, ms, r in ((32.6, 1.6, (52, 59, 64, 66, 71), 40), (34.2, 2.1, (48, 55, 64, 67, 71), 36), (36.3, 1.8, (55, 62, 66, 71, 74), 43), (38.1, 1.9, (50, 57, 62, 66, 69), 38)):
    [put('pad', pad(m, round(T(n) + .7, 3), .25, .6, 8), b, .24, .4) for m in ms]; [put('syn', S.ep(m + (12 if m < 55 else 0), T(n), .62), b, .15, .35, 0, .018 * i) for i, m in enumerate(ms)]; put('low', walk(r, T(n) * .9), b, .62)
[put('drum', S.shaker(.30, i), b, .42) for i, b in enumerate(np.arange(36.5, 39.6, .5))]; [put('drum', S.kick(.6), b, .5) for b in (36.5, 38.1)]
for i, b in enumerate((33.1, 33.6, 34.35, 34.85, 35.35)): put('syn', pizz((71, 74, 76, 79, 78)[i]), b, .20, .5, (-.3, .3)[i % 2])
# your turn
LEAD = ((40, 74, .9), (40.75, 79, .9), (41.5, 83, .8), (41.9, 81, .5), (44.6, 79, .4), (45.4, 84, .5), (47.05, 78, .4), (48, 79, .9), (49.0, 83, 1.), (49.25, 86, 1.), (49.5, 91, 1.1))
party(40, 48, ((40, 2, G, 43), (42, 2, Em, 40), (44, 2, Cc, 48), (46, 2, D, 38)), .78, LEAD)
for m in (55, 62, 67, 71, 74): put('pad', pad(m, 1.6, .03, .7, 9), 48, .22, .4); put('syn', pluck(m + 12, 1.1, .34, .8), 48, .26, .35)
put('low', walk(43, T(1.7)), 48, 1.); put('low', walk(31, T(1.6)), 48, .5); put('drum', S.kick(1.), 48, .9); put('drum', crash(1.8), 48, .22, .2); put('drum', clap(), 49, .30, .2); put('drum', S.kick(.8), 49, .6)
# ---- small sounds for what is seen
def turn(b, up=0, g=1.): put('fx', whoosh(.20, 2600 + 500 * up, 40 + int(b * 10)), b - .04, .26 * g); put('fx', S.kal(74 + 5 * up, .6), b + .25, .10 * g, .4, -.3 if up else .3)
def pick(b, p): put('fx', S.click(60), b + .02, .55, .1, p); put('fx', S.wood(.85, 61), b + .05, .42, .1, p); put('fx', S.bubble(9), b + .16, .5, .2, p); put('fx', S.kal(86, .7), b + .20, .16, .4, p)
for b0, b1 in ((3.6, 10), (22.6, 27)): L = np.arange(np.ceil(b0 * 2) / 2, b1, .5); [put('fx', tick(i), b, .42 + .75 * (i / len(L)) ** 1.5, .14) for i, b in enumerate(L)]
b = Q(VO['bank1'] + .45); put('fx', coin(1), b, .55, .3); put('fx', coin(4), b + .14, .5, .3); put('fx', pop(5), Q(VO['bank1'] + 1.92), .55, .2)
b = Q(VO['bank2']); put('fx', S.bubble(5), b - .02, .45, .2, -.3); put('fx', coin(0), b + .10, .45, .3); put('fx', S.bubble(8), Q(VO['bank2'] + 1.10), .45, .2, .3); put('fx', S.paper(3), Q(VO['bank2'] + 1.12), .35, .2, .3); put('fx', pop(7), Q(VO['bank2'] + 1.55), .40, .2); put('fx', pop(0), 20.38, .34, .2, -.4); put('fx', pop(5), 20.63, .34, .2, .4)
turn(TL['glance'][0], 1, .6); turn(TL['glance'][1], 0, .6); turn(TL['look'][0], 1); turn(TL['look'][1], 0); turn(TL['look'][2], 1, .8); pick(TL['pick'], -.45); turn(TL['look2'][0], 1); turn(TL['look2'][1], 0); pick(TL['pick2'], .45)
b = TL['nope']; put('fx', nope(), b, 1.0, .12); put('fx', S.soft(3), b + .14, 1.1); put('fx', slabhit(1), b + .14, .75, .1); put('fx', whistle(1500, 330, .62), b + .42, .30, .3, -.35); put('fx', S.wood(1.5, 44), b + 2.05, .20, .5, -.5); put('fx', whoosh(.34, 2600, 51), b + 1.1, .24); put('fx', slap(5, 0), b + 1.92, .24, .15)
for i, b in enumerate(TL['bills']): put('fx', whoosh(.20, 1700 - 150 * i, 60 + i, True), b - .40, .30); put('fx', slabhit(i), b, 1.05, .10); put('fx', spring(i), b + .05, .55, .2); [put('fx', S.click(70 + j), b + .08 + .07 * j, .13, .1, .25 * (-1) ** j) for j in range(8)]
b = TL['rest']; put('fx', S.kal(70, 1.2), b, .22, .4, -.1); put('fx', S.kal(67, 1.4), b + .30, .22, .4, .1)
put('fx', whoosh(.46, 3400, 52), TL['swipe'][0] - .02, .50, .1); put('fx', S.bubble(6), TL['swipe'][1], .4, .3)
b = TL['yep']; put('fx', yes(), b, 1.0, .35); put('fx', S.soft(4), b + .14, .8); put('fx', crash(1.8), b, .30, .2); [put('fx', pop(p), b + .10 + .16 * i, .42, .3) for i, p in enumerate((0, 7, 4, 12, 9))]; put('fx', whistle(1500, 400, .55), b + .42, .13, .3, .4)
put('crowd', file('c_yeah'), b + .15, .42, .3); put('crowd', file('c_woo'), b + 1.4, .16, .4); put('crowd', applause(2.4), b + .25, .36, .2); put('fx', S.soft(5), 28.72, .6); put('fx', S.soft(6), 29.44, .4); put('fx', slap(5, 0), b + 1.75, .22, .15)
for i, b in enumerate(TL['paid']): put('fx', S.bubble(4 + 3 * i), b, .38, .3, (-.4, 0, .4)[i]); put('fx', S.kal((79, 83, 86)[i], 1.), b + .06, .17, .4, (-.4, 0, .4)[i]); put('fx', S.click(80 + i), b + .30, .08, .1, (-.4, 0, .4)[i])
b = TL['show']; put('fx', whoosh(.34, 3000, 53), b + .08, .30, .1); put('fx', S.paper(4), b + .72, .55, .2, .35); put('fx', S.kal(91, 1.), b + .78, .20, .5, .35); put('fx', whoosh(.46, 2300, 54), TL['wipe'][0], .42, .2)
b = TL['flip']; put('fx', whoosh(.30, 3000, 55), b - .10, .28, .1); put('fx', S.paper(7), b + .30, .34, .15); put('fx', S.wood(1.05, 45), b + .52, .16, .2); [put('fx', S.kal(m, 1.6), b + 1.02 + .09 * i, .12, .5, (-.2, .2, 0)[i]) for i, m in enumerate((79, 83, 90))]
put('fx', S.paper(9, .3), TL['cal'] + .12, .5, .2); put('fx', whoosh(.30, 2200, 56), TL['cal'], .22)
for i, b in enumerate(TL['days']): put('fx', S.click(90 + i), b, .30, .1, (-.1, .1, .25, -.4, .4)[i]); put('fx', S.kal((74, 78, 81, 83, 86)[i], 1.4), b, .25 if i < 4 else .36, .45, (-.1, .1, .25, -.4, .4)[i])
b = TL['five']; put('fx', slap(7, .1), b + .04, .50, .3); put('fx', clap(), b + .04, .34, .3); put('fx', S.soft(12), b, .5); put('fx', S.bubble(7), TL['flip'] + .75, .30, .3); put('fx', bell(98, 1.3, .5), TL['days'][4] + .03, .30, .5); put('fx', S.soft(8), TL['days'][4], .7); put('fx', whoosh(.44, 4200, 57, True), TL['up'][0] - .1, .34, .1)
put('fx', S.bubble(8), TL['up'][0] + .5, .5, .3); put('fx', reel(T(TL['cta'] - TL['up'][0] - .8)), TL['up'][0] + .75, .30, .1)
b = TL['cta']; put('fx', whoosh(.26, 3200, 58, True), b - .28, .28); put('fx', S.wood(1.35, 46), b + .24, .42, .2); put('fx', S.soft(9), b + .24, .9); put('fx', S.bubble(5), b + .30, .3, .3); put('fx', bell(91, 1.3, .5), b + .30, .13, .5)
for b, m in ((TL['free'] + .16, 86), (TL['nologin'] + .16, 90)): put('fx', slap(6, 0), b, .46, .12); put('fx', S.soft(10), b, 1.0); put('fx', S.wood(1.2, 47), b, .45, .1); put('fx', bell(m, 1.3, .6), b + .03, .42, .5); put('fx', S.kal(m, 1.2), b + .03, .3, .4)
# ---- the lines
def lines():
    o = np.zeros((N, 2)); sp = {}
    for k, at in VO.items():
        a, sr = sf.read(next(p for p in (f'{H}/voice/final/{k}.wav', f'{H}/voice/final/{k}.flac') if os.path.exists(p))); x = resample_poly(a, SR // sr, 1); x = x / np.sqrt(np.mean(x[np.abs(x) > .1 * np.abs(x).max()] ** 2)) * (.16 if k not in ('rent', 'car', 'electric', 'phone') else .15); x = S.filt(x, 'high', 85)
        x = x * np.minimum(1, (.13 / np.maximum(follow(x, .004, .09), 1e-4)) ** .42); x = peaking(x, 230, 1.0 if k != 'go' else -1., .8); x = peaking(x, 2900, 3.0, .8); x = peaking(x, 9500, 2.5, .7); x = deess(x, .030, 3.2, 5200); i = int(at * SR); n = min(len(x), N - i); o[i:i + n] += st(x[:n], {'what': .10, 'go': -.08}.get(k, 0)); sp[k] = (at, at + len(x) / SR)
    return o + reverb(hp(o, 350), .5, .6)[:N] * .05, sp
if __name__ == '__main__':
    vo, SPAN = lines(); duck = np.ones(N + 3 * SR)
    for b, g in kicks: i = int(T(b) * SR); r = 1 - .34 * g * np.exp(-np.arange(int(.2 * SR)) / SR / .07); duck[i:i + len(r)] = np.minimum(duck[i:i + len(r)], r)
    mus = bus['drum'] * .95 + (bus['low'] * .80 + bus['syn'] * 1.0 + bus['pad'] * 1.0) * duck[:, None] + reverb(hp(bus['mus_s'], 240), 1.1)[:len(duck)] * .20; mus = mus[:N]; w = np.ones(N)
    def hole(a, b, v, r=.02): i, j, n = int(T(a) * SR), int(T(b) * SR), int(r * SR); w[i:j] = np.minimum(w[i:j], v); w[i - n:i] = np.minimum(w[i - n:i], np.linspace(1, v, n)); w[j:j + 60] = np.minimum(w[j:j + 60], np.linspace(v, 1, 60))
    hole(.12, 2.35, .74, .05); hole(TL['nope'] - .02, TL['bills'][0] - .01, .0, .03); hole(TL['yep'] - .10, TL['yep'], .15); mus = np.tanh(mus * w[:, None] * 1.2) / 1.2
    fx_ = (bus['fx'] + reverb(hp(bus['fx_s'], 260), .9)[:len(duck)] * .20)[:N]; cr = (bus['crowd'] + reverb(hp(bus['crowd'], 300), 1.2)[:len(duck)] * .12)[:N]
    e = follow(np.abs(vo).max(1), .012, .24); k = uniform_filter1d(np.clip(e / .09, 0, 1), int(.03 * SR)); L = lambda x: meter.integrated_loudness(x)
    down = lambda x, d: x * (10 ** (-d * k / 20))[:, None]; clear = lambda x, d: x - S.filt(x, 'band', [900, 5200], 1) * (1 - 10 ** (-d * k / 20))[:, None]
    mus *= 10 ** ((-14.2 - L(mus)) / 20); fx_ *= 10 ** ((-19.0 - L(fx_)) / 20); cr *= 10 ** ((-21.5 - L(cr)) / 20); vo *= 10 ** ((-14.8 - L(vo)) / 20)
    last = np.zeros(N); a, b = (int(x * SR) for x in (VO['cta'] - .05, VO['cta'] + 3.35)); last[a:b] = 1; last = uniform_filter1d(last, int(.16 * SR)); mu = clear(down(mus, 5.5), 8.) * (10 ** (-3.2 * last / 20))[:, None];      # the last line matters most
    f = clear(down(fx_, 2.5), 8.); c = clear(down(cr, 7.), 6.); mix = S.filt(mu + f + c + vo, 'high', 30); z = np.ones(N); n = int(.30 * SR); z[-n:] = np.cos(np.linspace(0, np.pi / 2, n)) ** 1.2; mix = mix * z[:, None]
    for _ in range(4): mix = limit(mix * 10 ** ((-14.0 - L(mix)) / 20), .80)
    os.makedirs(os.path.dirname(os.path.abspath(sys.argv[1])), exist_ok=True); sf.write(sys.argv[1], mix, SR, subtype='PCM_24'); tp = np.abs(resample_poly(mix, 4, 1, axis=0)).max(); print(f'{len(mix) / SR:.2f} s  {L(mix):.1f} LUFS  true peak {20 * np.log10(tp):.2f} dB')
    db = lambda x, a, b: 20 * np.log10(np.sqrt((S.filt(x[int(a * SR):int(b * SR)], 'band', [300, 4000]) ** 2).mean()) + 1e-9)
    for q, (a, b) in SPAN.items(): print(f'{q:9} {a:6.2f}-{b:5.2f}  voice {db(vo, a, b):6.1f}  music {db(mu, a, b):6.1f}  effects {db(f + c, a, b):6.1f}')
    if len(sys.argv) > 2: os.makedirs(sys.argv[2], exist_ok=True); [sf.write(f'{sys.argv[2]}/{n}.wav', x, SR, subtype='PCM_16') for n, x in (('music', mu), ('effects', f), ('crowd', c), ('voice', vo))]
