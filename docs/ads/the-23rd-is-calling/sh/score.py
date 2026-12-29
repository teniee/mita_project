"""music, small sounds and voices of the film, on the same plan as the picture (film/tl.js, film/say.js); everything but the voices is computed here
one tune for one woman: bright on the 1st, muted and minor on the 23rd, and once the 23rd has a plan, both in one key
usage: score.py out.wav [folder for the parts]"""
import sys, os, re, json; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ADS = H + '/..'
sys.path[:0] = [ADS + '/restock-my-month/sh', ADS + '/paycheck-vs-the-month/sh']   # `sound` is the calm film's, `inst` the paycheck film's
from inst import *; import sound as S, soundfile as sf; from mastering import peaking, follow, deess, limit, meter; from scipy.ndimage import uniform_filter1d
js = lambda f: json.loads(re.search(r'\{.*\}', open(f'{H}/film/{f}').read(), re.S).group(0)); TL, SAY = js('tl.js'), js('say.js'); N = round(TL['dur'] * SR); VO, U = TL['vo'], TL['cut']; W = lambda l, i: VO[l] + SAY[l]['w'][i][1]; G = .25      # one eighth
bus = {k: np.zeros((N + 3 * SR, 2)) for k in ('drum', 'low', 'syn', 'pad', 'fx', 'mus_s', 'fx_s')}; kicks = []
def put(n, x, t, g=1., send=0., p=0.):
    x = st(x, p) if x.ndim == 1 else x; i = int(round(t * SR)); x = x[max(0, -i):]; i = max(0, i); m = min(len(x), len(bus[n]) - i)
    if m <= 0: return
    bus[n][i:i + m] += x[:m] * g
    if send: bus['fx_s' if n == 'fx' else 'mus_s'][i:i + m] += x[:m] * g * send
# ---- instruments
@C
def snap(s=0):   # two fingers
    t = tt(.16); x = bp(noise(.16, 300 + s), 1500, 4200) * (E(t, .004) + .35 * E(np.maximum(0, t - .011), .011) * (t > .011)) + .55 * np.sin(TAU * (1750 + 60 * (s % 3)) * t) * E(t, .010) + .3 * np.sin(TAU * 980 * t) * E(t, .008); return fade(x, .0004, .03) * .55
@C
def pizz(m, d=.42):   # a plucked string, damped by the hand
    t = tt(d); x = S.pluck(m, d); x = x if x.ndim == 1 else x.mean(1); return fade(x * E(t, .13) + .25 * np.sin(TAU * mtof(m) * t) * E(t, .05) + .10 * bp(noise(d, m), 900, 3200) * E(t, .006), .0008, .05) * .9
@C
def mute(m, d=.5):   # the same string under a blanket
    t = tt(d); f = mtof(m); return fade(lp(S.pluck(m, d) * E(t, .11), 900) * 1.5 + (.5 * np.sin(TAU * f * t) + .28 * np.sin(TAU * 2 * f * t) * E(t, .08) + .12 * np.sin(TAU * 3 * f * t) * E(t, .05)) * E(t, .15), .002, .06) * .8
@C
def uke(ms, d=.55, up=0):   # four thin strings, one stroke
    o = np.zeros((int((d + .06) * SR), 2)); [place(o, st(hp(S.pluck(m, d), 180) * E(tt(d), .16), (-.2, -.05, .1, .25)[j % 4]), .011 * i, .8) for i, (j, m) in enumerate(sorted(enumerate(ms), key=lambda q: -q[1] if up else q[1]))]; return o
@C
def walk(m, d=.4):   # a bass that a phone can play: the string and its knock
    t = tt(d + .1); f = mtof(m); k = np.sin(TAU * f * t) + .55 * np.sin(TAU * 2 * f * t + .3) * E(t, .22) + .36 * np.sin(TAU * 3 * f * t) * E(t, .13) + .2 * np.sin(TAU * 4 * f * t) * E(t, .08) + .12 * np.sin(TAU * 6 * f * t) * E(t, .04); e = np.minimum(1, t / .004) * E(t, .55); n = int(d * SR); e[n:] *= E(t[:len(t) - n], .02)
    return fade(sat(k * e * .8, 2.0) + .22 * bp(noise(d + .1, m), 500, 1900) * E(t, .008), .001, .02) * .52
@C
def buzz(d=.40):   # a phone that trembles on a table
    t = tt(d); a = .55 + .45 * np.sign(np.sin(TAU * 27 * t)); x = sat(np.sin(TAU * 152 * t) + .6 * np.sin(TAU * 304 * t + 1) + .35 * np.sin(TAU * 608 * t), 2.) * uniform_filter1d(a, 90) + .35 * bp(noise(d, 21), 700, 3200) * uniform_filter1d(a, 60); return fade(x * np.sin(np.pi * np.clip(t / d, 0, 1)) ** .35, .012, .05) * .32
def melody(up=0): return [(o, S.kal(m + up, .8), g) for o, m, g in ((0, 79, .9), (.09, 84, 1.), (.18, 88, 1.), (.30, 84, .8))]      # how the 23rd rings: the tune of the film
@C
def slabhit(k):   # something lands
    t = tt(.6); x = sat(osc((62 - 4 * k) + 88 * E(t, .028)) * E(t, .12), 2.4); y = np.zeros(len(t)); w = S.wood(1.45 - .08 * k, 20 + k); y[:len(w)] = w; return fade(x * .95 + y * .6 + lp(noise(.6, 400 + k), 420) * E(t, .035) * 1.1, .0006, .1) * .72
@C
def whistle(a, b, d): t = tt(d); p = t / d; f = a * (b / a) ** (p ** 1.2) * (1 + .010 * np.sin(TAU * 12 * t)); return fade((osc(f) + .10 * osc(2 * f)) * np.sin(np.pi * np.clip(p, 0, 1) ** .55) ** .6, .01, .04) * .3
@C
def rise(d): t = tt(d); q = t / d; return fade(np.stack([sweep(d, lambda p: 500 * (6500 / 500) ** p, lambda p: p ** 2.2, .8, 60 + c)[:, c] for c in (0, 1)], 1) * .8, .02, .02)
@C
def switch(): x = np.zeros(int(.2 * SR)); a, b = S.click(7), S.click(8); x[:len(a)] += a; i = int(.028 * SR); x[i:i + len(b)] += .6 * b[:len(x) - i]; return x
# ---- the tune
DAYM = [67, 72, 76, 0, 74, 72, 69, 0, 67, 0, 72, 76, 79, 0, 76, 0]; LATE = [55, 60, 63, 0, 62, 60, 56, 0, 55, 0, 60, 63, 67, 0, 63, 0]; WARM = [55, 60, 64, 0, 62, 60, 57, 0, 55, 0, 60, 64, 67, 0, 64, 0]
CH = [(60, 64, 67, 72), (60, 65, 69, 72), (60, 64, 69, 72), (59, 62, 67, 74)]; CHN = [(48, 55, 60, 63), (44, 56, 60, 63), (48, 55, 60, 63), (43, 55, 59, 62)]; RT = [48, 53, 45, 43]; RTN = [36, 44, 36, 43]
steps = lambda a, b: [(i, round(a + i * G, 3)) for i in range(int(round((b - a) / G)))]
def day(a, b, i0=0, g=1., snaps=1, bass=1):
    for i, t in steps(a, b):
        k = (i + i0) % 16; c = k // 4; m = DAYM[k]
        if m: put('syn', pizz(m), t, .40 * g, .22, -.12); put('syn', S.kal(m + 12, .8), t, .13 * g, .4, .2)
        if k % 2: put('syn', uke(CH[c], .5, k % 4 == 3), t, .17 * g, .18)
        if k % 4 == 0 and bass: put('low', walk(RT[c], .30), t, .85 * g)
        if k % 4 == 2 and bass: put('low', walk(RT[c] + 7 if RT[c] < 46 else RT[c] - 5, .2), t, .60 * g)
        if round(t / G) % 4 == 2 and snaps: put('drum', snap(i), t, .66 * g, .22, .12); put('drum', snap(i + 1), t + .012, .34 * g, .2, -.3)
        put('drum', S.shaker(.50 if round(t / G) % 2 else .28, i), t, .55 * g)
def late(a, b, i0=0, g=1., tune=1, rest=()):
    for i, t in steps(a, b):
        k = (i + i0) % 16; c = k // 4; m = LATE[k]; quiet = any(x <= t < y for x, y in rest)
        if not quiet:
            if m and tune: put('syn', mute(m), t, .62 * g, .3, .15); put('syn', S.ep(m, .5, .34), t, .10 * g, .3)
            if k % 4 == 0: put('low', walk(RTN[c] if RTN[c] > 40 else RTN[c] + 12, .42), t, .80 * g); [put('pad', pad(q, 1.35, .10, .5, 5), t, .11 * g, .4) for q in CHN[c][1:]]
        put('drum', clock(i), t, (.50 if i % 2 == 0 else .34) * g * (.6 if quiet else 1), .2)
def warm(a, b, i0=0, g=1.):
    for i, t in steps(a, b):
        k = (i + i0) % 16; c = k // 4; m = WARM[k]
        if m: put('syn', mute(m + 12), t, .40 * g, .3, .15); put('syn', S.kal(m + 24, .9), t, .12 * g, .4, -.1)
        if k % 4 == 0: put('low', walk(RT[c], .45), t, .85 * g); [put('syn', S.ep(q, 1.0, .55), t + .012 * j, .13 * g, .3) for j, q in enumerate((RT[c] + 12,) + CH[c][:3])]
        if round(t / G) % 4 == 2: put('drum', snap(i), t, .5 * g, .2, .1)
        put('drum', S.shaker(.42 if round(t / G) % 2 else .24, i), t, .5 * g)
def groove(a, b, g=1., clap_=1):
    for i, t in steps(a, b):
        q = round(t / G) % 4
        if q % 2 == 0: put('drum', S.kick(1.), t, .72 * g); kicks.append((t, .7 * g))
        if q == 2 and clap_: put('drum', clap(), t, .30 * g, .15); put('drum', snap(i), t, .45 * g, .2, .1)
        for h, v in ((0, .22), (.125, .16)): put('drum', hat(.02, 25 + i % 4, -.2 + .13 * (i % 4)), t + h, (v + (.18 if q % 2 and not h else 0)) * g)
def chord(t, ms, d, g=1., root=None):
    [put('pad', pad(m, round(d + .5, 3), .05, .5, 9), t, .17 * g, .35) for m in ms]; [put('syn', S.ep(m, d, .55), t + .013 * i, .13 * g, .35) for i, m in enumerate(ms)]
    if root: put('low', walk(root, d * .9), t, .85 * g)
# ---- the 1st: a day like a song.  Then the phone
day(0, U['pick'], 0, 1.); [put('syn', bell(m, 1.2, .5, p), .01 * i, .14, .4) for i, (m, p) in enumerate(((72, -.2), (76, .2), (79, 0)))]
for i, t in enumerate(np.arange(1.25, 2.24, G)): put('drum', clock(i), t, .42, .2); i % 2 == 0 and put('syn', mute(48), t, .42, .3)
late(U['slide'], U['a1'], 0, 1., 1, ((W('b1', 7) - .1, 4.64), (W('b2', 2) - .02, 6.0))); [put('syn', mute(m), W('b2', 4) + .30 + .25 * i, .42, .4, .1) for i, m in enumerate((60, 56, 55))]
day(U['a1'], U['b3'], 0, .95); put('drum', clock(0), 8.2, .5, .3); put('drum', clock(1), 8.33, .35, .3)
day(U['a2'], U['b4'], 8, .62, 0)
for i, t in steps(U['b4'], U['a3'] - .12):      # she has had enough
    hit = abs(t - W('b4', 2)) < .13
    if t < 11.7: put('low', walk(48 if i % 2 == 0 else 51, .16), t, .78); put('syn', mute(60 if i % 2 == 0 else 63), t, .34, .2, .1); put('drum', S.kick(.8), t, .34 if i % 2 == 0 else .16); put('drum', clock(i), t, .4)
for i, t in enumerate(np.arange(U['a3'], U['b5'], G / 2)): c = CH[2] if t < 13. else CH[1]; put('syn', pizz(c[(0, 2, 1, 3)[i % 4]] + (0 if i % 8 < 4 else 0)), t, .27 + .1 * (i % 2 == 0), .2, (-.25, .25)[i % 2]); i % 2 == 0 and put('drum', S.shaker(.4, i), t, .5); i % 4 == 0 and put('low', walk((45, 45, 41, 43)[i // 4], .35), t, .75)
for i, t in steps(U['b5'], U['open']):      # up the stairs to the first
    m = (48, 48, 50, 51, 53, 53, 54, 55, 55, 57, 59)[i]; g = .6 + .04 * i; put('low', walk(m, .2), t, g); put('syn', mute(m + 12), t, .5 * g, .25, .1); put('syn', pizz(m + 24), t, .05 * i, .25, -.1); put('drum', S.shaker(.25 + .05 * i, i), t + G / 2, .5); put('drum', clock(i), t, .4)
    if i > 5: put('drum', S.kick(.7), t, .3 + .05 * (i - 5))
# ---- MITA: the whole month in one breath
o, z = U['open'], U['zoom']; chord(o, (60, 64, 67, 71, 74), 1.3, 1.25, 48); chord(o + 1.25, (60, 65, 69, 72, 76), .95, 1.1, 53); chord(o + 2.25, (62, 67, 71, 74), .5, 1., 55); groove(17.0, 19.25, .62, 0); [put('drum', S.shaker(.4 if i % 2 else .22, i), t, .5) for i, t in steps(17., 19.25)]
# ---- the evening of the 23rd: first still cold, then somebody has left the light on
[put('pad', pad(m, 1.5, .25, .4, 6), z + .1, .15, .4) for m in (55, 60, 63, 67)]; put('low', walk(36 + 12, .9), z + .25, .7); [put('drum', clock(i), t, .5 if i % 2 == 0 else .34, .25) for i, t in steps(z + .25, U['lamp'])]
chord(U['lamp'], (55, 60, 64, 67, 74), .7, 1.2, 48); [put('syn', S.kal(m, 1.5), U['lamp'] + .02 + .06 * i, .17, .5, (-.3, 0, .3)[i % 3]) for i, m in enumerate((72, 76, 79, 84))]
warm(U['bag'], U['back'], 0, 1.); groove(U['bag'], U['back'], .75); day(U['back'], U['plan'], 0, .92, 1); warm(U['plan'], U['end'], 8, 1.); groove(U['plan'], U['end'], .5, 0)
# ---- both of them
e, c = U['end'], U['cta']; both = [(e, (60, 64, 67, 72), .75, 48), (e + .75, (60, 65, 69, 72), 1., 53), (e + 1.75, (59, 62, 67, 74), .75, 55), (c, (60, 64, 67, 72), 1., 48), (c + 1., (60, 64, 69, 72), 1., 45), (c + 2., (60, 65, 69, 72), 1., 41), (c + 3., (59, 62, 67, 74), .75, 43)]
for t, ms, d, r in both:
    chord(t, ms, d, .85, r); [put('syn', uke(ms, .5, j % 2), t + .25 + .5 * j, .20, .2) for j in range(int(d / .5))]; put('low', walk(r + 12 if r < 46 else r, .18), t + d / 2 + .125, .55)
groove(e, 31.0, .92); [put('drum', S.shaker(.45 if i % 2 else .25, i), t, .5) for i, t in steps(e, 31.)]
for i, t in steps(e, c + 1.5):
    m = DAYM[i % 16]
    if m: g = 1. if t < c else .55; put('syn', pizz(m), t, .36 * g, .22, -.15); put('syn', S.kal(m + 12, .9), t, .17 * g, .4, .2); put('syn', mute(WARM[i % 16] + 12), t, .26 * g, .3, .15)
for t, m, g in ((29.25, 77, .6), (29.75, 76, .5), (30.25, 74, .6), (30.75, 71, .5)): put('syn', S.kal(m, 1.), t, .15 * g, .4, .1)
for m in (60, 64, 67, 72, 76): put('pad', pad(m, 1.0, .03, .7, 9), 31., .20, .4); put('syn', pluck(m + 12, 1., .34, .8), 31., .24, .35)
put('low', walk(48, .9), 31., .9); put('low', walk(36, .9), 31., .5); put('drum', S.kick(1.), 31., .85); put('drum', crash(1.6), 31., .16, .2)
# ---- small sounds for what is seen
for r in TL['ring']: put('fx', buzz(), r, .55, .05, -.3); [put('fx', x, r + q, .22 * g, .35, -.2) for q, x, g in melody()]
t = U['look']; put('fx', whoosh(.20, 2600, 39), t - .10, .30, .1, .2); put('fx', S.soft(14), t + .05, .8, 0, .25); put('fx', S.paper(14, .2), t + .02, .25, .1, .2)      # she takes it
t = U['pick']; put('fx', whoosh(.22, 3200, 40), t - .04, .32, .1); put('fx', S.click(60), t + .17, .6, .1, .25); put('fx', S.wood(.85, 61), t + .19, .3, .1, .25)
hiss = bp(noise(1.3, 9), 500, 3000) * .010; put('fx', fade(hiss, .05, .2), 1.18, 1., 0, .15)
def turn(t, up): put('fx', whoosh(.24, 2300 + 900 * up, 41 + int(t * 4)), t - .06, .34, .06); put('fx', S.wood(1.1 - .25 * up, 60 + int(t)), t + .16, .22, .1, -.2 if up else .2)
t = U['slide']; put('fx', S.paper(4, .3), t, .75, .15); put('fx', whoosh(.34, 1700, 42, True), t - .10, .42, .08); put('fx', slabhit(1), t + .20, .62, .1)
[turn(U[k], k[0] == 'a') for k in ('a1', 'b3', 'a2', 'b4', 'a3', 'b5')]
talkb = lambda l, i, k, p: put('fx', S.bubble(k), W(l, i) - .07, .42, .2, p)
for l, i, k, p in (('b1', 0, 5, .3), ('b1', 1, 7, .3), ('b1', 3, 3, -.3), ('b2', 0, 2, -.3), ('b2', 2, 1, -.3), ('a1', 0, 8, .3), ('a1', 2, 11, .3), ('a2', 0, 7, .3), ('a2', 2, 10, .3), ('a3', 0, 6, .3), ('a3', 2, 9, .3), ('b5', 0, 4, -.3), ('b5', 2, 6, -.3), ('a4', 0, 8, .3), ('b7', 0, 6, -.3), ('b6', 0, 5, 0)): talkb(l, i, k, p)
t = W('b1', 7); put('fx', slap(3, .1), t - .06, .30, .15, -.2); t = W('b1', 10); put('fx', slabhit(0), t, .80, .12); put('fx', slap(5, .1), t, .34, .2)
put('fx', whistle(900, 1500, .12), t + .03, .07, .2, -.4); put('fx', whistle(1500, 520, .20), t + .14, .08, .2, -.4); put('fx', S.wood(.80, 63), t + .36, .42, .12, -.35); put('fx', S.soft(15), t + .36, .9, 0, -.35); put('fx', bell(96, .35, .4), t + .37, .10, .3, -.35)      # the candle leaves her hand and lands
t = W('b3', 0) + .02; put('fx', slabhit(3), t, .95, .2); put('low', walk(36, .8), t, .85); put('syn', mute(48), t, .8, .4)
t = W('b4', 0); put('fx', slap(4, .1), t - .05, .28, .15); t = W('b4', 2); put('fx', slabhit(0), t, .85, .15); put('fx', slap(6, .1), t, .40, .2)
t = W('b5', 1); [put('fx', bell(m, 1.3, .6, p), t + q, .20, .5) for m, q, p in ((76, 0, -.2), (79, .06, .2), (84, .12, 0))]
t = W('b5', 7) - .05; put('fx', pop(5), t, .42, .25, .4); put('fx', S.paper(5), t + .03, .5, .2, .4)
t = o; put('fx', rise(.95), t - .92, .20, .2); put('fx', whoosh(.50, 4200, 43, True), t - .12, .50, .12); put('fx', S.paper(6, .35), t, .6, .15); put('fx', S.wood(1.1, 62), t + .40, .5, .12, -.4); put('fx', S.soft(3), t + .40, .8, 0, -.4); [put('fx', bell(m, 1.8, .7, p), t + .02 + q, .22, .5) for m, q, p in ((79, 0, -.3), (84, .05, .3), (88, .10, 0))]
when = lambda d: .40 + .052 * float(np.hypot((d % 7 - 1) * 1.0, (d // 7) * 1.35)) * 2.6; PENTA = [60 + 12 * (i // 5) + (0, 2, 4, 7, 9)[i % 5] for i in range(30)]
for i, d in enumerate(sorted(range(1, 29), key=when)): p = ((d % 7) - 3) * .2; put('fx', S.kal(PENTA[min(24, 5 + int(i * .72))], 1.0), o + when(d), .085 + .0016 * i, .45, p); put('fx', S.click(90 + d), o + when(d), .10, .08, p)
for d in (1, 5, 12, 17, 23, 26): put('fx', S.bubble(4 + d % 7), o + when(d) + .10, .26, .2, ((d % 7) - 3) * .2)
t = W('v1', 6); put('fx', S.wood(1.2, 47), t - .02, .30, .1); put('fx', S.soft(10), t - .02, .9); [put('fx', bell(m, 1.4, .7, p), W('v1', 9) + .06 + q, .26, .5) for m, q, p in ((84, 0, -.1), (91, .08, .1))]; put('fx', S.paper(8), t + .12, .25, .2, .2)
put('fx', whoosh(.60, 2600, 44, True), z - .06, .50, .15); put('fx', S.soft(6), z + .5, .7)
t = U['lamp']; put('fx', switch(), t, 1.0, .15, -.5); put('fx', S.soft(7), t + .02, .6, 0, -.4)
t = U['bag']; put('fx', whistle(1300, 420, .30), t - .27, .10, .2, .3); put('fx', slabhit(1), t, 1.0, .1, 0); put('fx', S.paper(9, .4), t + .02, 1.0, .15, .35); [put('fx', S.wood(.8 - .1 * i, 48 + i), t + .07 + .06 * i, .22 - .05 * i, .1, .3) for i in range(3)]; put('fx', whistle(700, 1500, .42), t + .04, .13, .3, -.4)
put('fx', S.paper(11, .3), U['back'] - .06, .5, .15); turn(U['back'], 1); turn(U['plan'], 0); t = U['back'] + .36; put('fx', S.wood(1.5, 64), t, .22, .12, -.4); put('fx', bell(93, .5, .4), t, .09, .3, -.4)      # a plate
t = W('b7', 3); put('fx', pop(7), t, .40, .3, .3); [put('fx', bell(m, 1.4, .6, .2), t + .03 + q, .28, .5) for m, q in ((79, 0), (84, .07), (88, .14))]
t = U['end']; put('fx', whoosh(.40, 3400, 45, True), t - .05, .42, .1); [put('fx', pop(k), W('v2', i) - .05, .34, .2, p) for i, k, p in ((0, 0, -.2), (3, 4, .2))]; t = W('v2', 3) + .10; put('fx', S.paper(12), t + .04, .55, .2); put('fx', S.wood(1.2, 49), t + .06, .32, .1); put('fx', bell(86, 1.2, .5), t + .06, .16, .5)
t = U['cta']; put('fx', whoosh(.26, 3200, 46, True), t - .16, .28); put('fx', S.wood(1.35, 46), t + .10, .42, .2); put('fx', S.soft(9), t + .10, .9); put('fx', bell(91, 1.3, .5), t + .14, .12, .5)
for t, m in ((W('v3', 8), 84), (W('v3', 9), 88)): put('fx', slap(6, 0), t + .05, .40, .12); put('fx', S.soft(10), t + .05, 1.0); put('fx', S.wood(1.2, 47), t + .05, .42, .1); put('fx', bell(m, 1.3, .6), t + .08, .40, .5); put('fx', S.kal(m, 1.2), t + .08, .28, .4)
[put('fx', x, 31.12 + q, .26 * g, .5, .1) for q, x, g in melody()]      # and it rings once more, happily
# ---- the voices
def lines():
    o = np.zeros((N, 2)); dry = np.zeros((N, 2)); cold = np.zeros((N, 2)); sp = {}
    for k, at in VO.items():
        a, sr = sf.read(f'{H}/voice/final/{k}.flac'); x = resample_poly(a, SR // sr, 1) if sr != SR else a; x = x / np.sqrt(np.mean(x[np.abs(x) > .1 * np.abs(x).max()] ** 2)) * .16; x = S.filt(x, 'high', 85)
        x = x * np.minimum(1, (.13 / np.maximum(follow(x, .004, .09), 1e-4)) ** (.42 if k not in ('b1', 'b4') else .30)); x = peaking(x, 230, 1.0, .8); x = peaking(x, 2900, 2.6, .8); x = peaking(x, 9500, 2.2, .7); x = deess(x, .030, 3.2, 5200); i = int(at * SR); n = min(len(x), N - i); p = {'a': -.10, 'b': .10, 'v': 0}[k[0]]
        if k == 'b1':      # out of the telephone, until we see who it is
            t = at + np.arange(len(x)) / SR; w = np.clip((t - U['slide'] - .02) / .22, 0, 1); q = S.filt(x, 'band', [420, 3100], 3); q = np.tanh(q * 5.5) / 5.5 * 2.1; x = x * w + q * (1 - w)
        o[i:i + n] += st(x[:n], p); sp[k] = (at, at + len(x) / SR)
        if k[0] == 'b' and at < U['lamp']: cold[i:i + n] += st(x[:n], p)      # a colder, emptier room on the 23rd
    return o + reverb(hp(o, 350), .5, .6)[:N] * .045 + reverb(hp(cold, 400), 1.1, .5)[:N] * .045, sp
if __name__ == '__main__':
    vo, SPAN = lines(); duck = np.ones(N + 3 * SR)
    for t, g in kicks: i = int(t * SR); r = 1 - .32 * g * np.exp(-np.arange(int(.2 * SR)) / SR / .07); duck[i:i + len(r)] = np.minimum(duck[i:i + len(r)], r[:len(duck) - i])
    mus = bus['drum'] * .95 + (bus['low'] * .80 + bus['syn'] * 1.0 + bus['pad'] * 1.0) * duck[:, None] + reverb(hp(bus['mus_s'], 240), 1.1)[:len(duck)] * .20; mus = mus[:N]; w = np.ones(N)
    def hole(a, b, v, r=.03): i, j, n = int(a * SR), int(b * SR), int(r * SR); w[i:j] = np.minimum(w[i:j], v); w[i - n:i] = np.minimum(w[i - n:i], np.linspace(1, v, n)); w[j:j + 60] = np.minimum(w[j:j + 60], np.linspace(v, 1, 60))
    mus = tapestop(mus, U['pick'] - .02, .24); hole(U['b3'], W('b3', 0) - .01, 0, .04); hole(W('b1', 7) - .06, W('b1', 10) - .02, .22, .04); hole(U['a3'] - .14, U['a3'], 0, .05); hole(U['open'] - .06, U['open'], .1, .02); mus = np.tanh(mus * w[:, None] * 1.2) / 1.2
    fx_ = (bus['fx'] + reverb(hp(bus['fx_s'], 260), .9)[:len(duck)] * .20)[:N]
    e = follow(np.abs(vo).max(1), .012, .24); k = uniform_filter1d(np.clip(e / .09, 0, 1), int(.03 * SR)); L = lambda x: meter.integrated_loudness(x)
    down = lambda x, d: x * (10 ** (-d * k / 20))[:, None]; clear = lambda x, d: x - S.filt(x, 'band', [900, 5200], 1) * (1 - 10 ** (-d * k / 20))[:, None]
    mus *= 10 ** ((-14.6 - L(mus)) / 20); fx_ *= 10 ** ((-18.5 - L(fx_)) / 20); vo *= 10 ** ((-14.8 - L(vo)) / 20)
    last = np.zeros(N); a, b = (int(x * SR) for x in (VO['v3'] - .05, VO['v3'] + SAY['v3']['d'])); last[a:b] = 1; last = uniform_filter1d(last, int(.16 * SR)); mu = clear(down(mus, 6.), 8.) * (10 ** (-3. * last / 20))[:, None]      # the last line matters most
    f = clear(down(fx_, 3.), 8.); mix = S.filt(mu + f + vo, 'high', 30); z = np.ones(N); n = int(.30 * SR); z[-n:] = np.cos(np.linspace(0, np.pi / 2, n)) ** 1.2; mix = mix * z[:, None]
    for _ in range(4): mix = limit(mix * 10 ** ((-14.0 - L(mix)) / 20), .80)
    os.makedirs(os.path.dirname(os.path.abspath(sys.argv[1])), exist_ok=True); sf.write(sys.argv[1], mix, SR, subtype='PCM_24'); tp = np.abs(resample_poly(mix, 4, 1, axis=0)).max(); print(f'{len(mix) / SR:.2f} s  {L(mix):.1f} LUFS  true peak {20 * np.log10(tp):.2f} dB')
    db = lambda x, a, b: 20 * np.log10(np.sqrt((S.filt(x[int(a * SR):int(b * SR)], 'band', [300, 4000]) ** 2).mean()) + 1e-9)
    for q, (a, b) in SPAN.items(): print(f'{q:4} {a:6.2f}-{b:5.2f}  voice {db(vo, a, b):6.1f}  music {db(mu, a, b):6.1f}  effects {db(f, a, b):6.1f}')
    if len(sys.argv) > 2: os.makedirs(sys.argv[2], exist_ok=True); [sf.write(f'{sys.argv[2]}/{n}.wav', x, SR, subtype='PCM_16') for n, x in (('music', mu), ('effects', f), ('voice', vo))]
