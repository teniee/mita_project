"""music, small sounds and voices of the film, on the same plan as the picture (film/tl.js, film/say.js)
one tune, two moods: Chopin's funeral march (op. 35, 1839) in the rain, and after the lid has flown off the same tune in major, as a New Orleans band plays it on the way home
usage: score.py out.wav [ads] [folder for the parts]      ads: the paid version (lines b1s and v2s)"""
import sys, os, re, json; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); A = H + '/..'
sys.path[:0] = [H + '/sh', A + '/restock-my-month/sh', A + '/paycheck-vs-the-month/sh']   # `sound` is the calm film's, `inst` the paycheck film's
from inst import *; import sound as S, soundfile as sf; from mastering import peaking, follow, deess, limit, meter; from band import Band; from scipy.ndimage import uniform_filter1d
js = lambda f: json.loads(re.search(r'\{.*\}', open(f'{H}/film/{f}').read(), re.S).group(0)); TL, SAY = js('tl.js'), js('say.js'); N = round(TL['dur'] * SR); U = TL['cut']; ADS = 'ads' in sys.argv
VO = {k: v for k, v in TL['vo'].items() if k not in (('b1', 'v2') if ADS else ('b1s', 'v2s'))}; W = lambda l, i: VO[l] + SAY[l]['w'][i][1]; B1, V2 = ('b1s', 'v2s') if ADS else ('b1', 'v2'); L = N + 3 * SR
bus = {k: np.zeros((L, 2)) for k in ('fx', 'fx_s', 'air')}
def put(n, x, t, g=1., send=0., p=0.):
    x = st(x, p) if x.ndim == 1 else x; i = int(round(t * SR)); x = x[max(0, -i):]; i = max(0, i); m = min(len(x), L - i)
    if m <= 0: return
    bus[n][i:i + m] += x[:m] * g
    if send: bus['fx_s'][i:i + m] += x[:m] * g * send
fx = lambda x, t, g=1., send=0., p=0.: put('fx', x, t, g, send, p)
# ---- things that sound
@C
def knock(i):      # knuckles on the lid, from inside
    t = tt(.5); w = S.wood(1.75 - .07 * i, 30 + i); x = sat(osc(96 + 70 * E(t, .012)) * E(t, .055), 2.2) * .9 + bp(noise(.5, 500 + i), 220, 1100) * E(t, .024) * 1.5; x[:len(w)] += w * 1.3; return fade(sat(x, 1.4), .0005, .08) * .8
@C
def thunder(d, crack):
    t = tt(d); r = np.random.default_rng(3 + int(d * 10)); env = np.interp(t, np.linspace(0, d, 26), r.uniform(.25, 1, 26)) * E(t, d * .34) * np.minimum(1, t / (.015 if crack else .30)); lo = np.stack([lp(noise(d, 510 + c), 170) * 5 + lp(noise(d, 512 + c), 480) * 1.1 for c in (0, 1)], 1) * env[:, None]
    if crack: lo += np.stack([bp(noise(d, 514 + c), 300, 3200) * (E(t, .05) + .5 * E(np.maximum(0, t - .09), .05) * (t > .09)) for c in (0, 1)], 1) * .8
    return fade(sat(lo * .55, 1.2), .002, .4) * .6
@C
def drops(d):      # rain on umbrellas and grass
    r = np.random.default_rng(8); x = np.stack([bp(noise(d, 520 + c), 1300, 9000) * .055 + bp(noise(d, 522 + c), 350, 1300) * .05 for c in (0, 1)], 1) * (1 + .18 * np.sin(TAU * .23 * tt(d)))[:, None]
    K = [fade(bp(noise(.03, 530 + i), 900 + 260 * i, 3200 + 500 * i) * E(tt(.03), .0045), .0004, .008) for i in range(9)]
    for _ in range(int(d * 95)): place(x, st(K[r.integers(9)], r.uniform(-.9, .9)), r.uniform(0, d - .05), r.uniform(.03, .22) ** 1.2)
    return x
@C
def scratch(d=.42):      # the needle over the record
    t = tt(d); p = t / d; f = 900 * np.exp(-1.2 * p) * (1 + .9 * np.sin(TAU * 5.2 * p)) + 260; x = sat(np.sin(TAU * np.cumsum(f) / SR) + .8 * np.sin(TAU * np.cumsum(f * 2.02) / SR), 2) * .4 + bp(noise(d, 540), 900, 5200) * (.35 + .65 * np.abs(np.sin(TAU * 2.6 * p)))
    return fade(st(bp(x, 350, 5600) * np.sin(np.pi * np.clip(p, 0, 1) ** .6) ** .5, 0), .002, .05) * .55
@C
def cricket(): t = tt(.62); a = sum((np.abs(t - c) < .017) * np.cos(np.pi * (t - c) / .034) for c in (.04, .085, .13, .38, .425, .47)); return fade(np.sin(TAU * 4350 * t) * a + .3 * np.sin(TAU * 4720 * t) * a, .002, .02) * .16
@C
def rub(d=.34): t = tt(d); return fade(bp(noise(d, 541), 120, 1600) * (1 + .7 * np.sin(TAU * 31 * t)) * np.sin(np.pi * t / d) ** .7, .004, .05) * .7      # stone on stone
@C
def spin(d=.95, f0=11): t = tt(d); x = whoosh(d, 2600, 48); return x * (.35 + .65 * np.sin(TAU * f0 * t * (1 - .15 * t)) ** 2)[:len(x), None]      # a lid that turns in the air
@C
def bell(m, d=1.4, v=.6): t = tt(d); f = mtof(m); x = sum(a * np.sin(TAU * f * r * t) * E(t, d * q) for r, a, q in ((1, 1, .30), (2.0, .35, .20), (2.76, .32, .13), (5.4, .12, .06))); return fade(st(x, 0), .0006, .15) * .30 * v
# ---- the band
TUNE = [(0, 1, 0), (1, .75, 0), (1.75, .25, 0), (2, 2, 0), (4, .75, 3), (4.75, .25, 2), (5, .75, 2), (5.75, .25, 0), (6, .75, 0), (6.75, .25, -1), (7, 1, 0)]      # beat, length, step from the first note; in major the 3 is a 4
def march():
    b, q = Band(3), .75; end = U['boots']
    for n, p in (('trombone', -.25), ('horn', .3), ('organ', 0), ('tuba', .05), ('muted', .25), ('pizz', -.2), ('timpani', .1), ('tubular', -.3), ('choir', 0), ('celesta', .2)): b.pan(n, p)
    for bar in (0, 1):
        for a, d, m in TUNE:
            t = (bar * 8 + a) * q; d = min(d * q * .93, end - t - .04)
            if t > end - .1: continue
            if t < U['f2'] - .06: b.play('trombone', t, d, 58 + m, 96 if a in (0, 2, 4) else 84); b.play('horn', t, d, 58 + m, 62); b.play('horn', t, d, 53 + (m if m < 3 else 1), 46)
            else: b.play('pizz', t, .3, (46 + m, 58 + m), 104); b.play('muted', t, d * .7, 70 + m, 66)      # somebody becomes suspicious
    C1, C2, C3 = (46, 53, 58, 61), (42, 54, 58, 61), (41, 53, 57, 63)
    for k in range(13):      # two beats each would be 1.5 s: here every beat, soft, like steps in wet grass
        t = k * q; c = (C1, C1, C2, C2, C1, C3, C3, C1)[k % 8]
        if t > end - .1: break
        b.play('tuba', t, q * .55, c[0] - 12 + (0 if c[0] > 41 else 12), 100 if k % 2 == 0 else 78); b.play('timpani', t, .5, 46 if k % 2 == 0 else 41, 74 if k % 2 == 0 else 46); b.hit('kick2', t, 74 if k % 2 == 0 else 44)
        if t < U['f2'] - .1: b.play('organ', t, q * 1.0, c, 58)
        else: b.play('pizz', t + q / 2, .2, c[1:], 74); b.hit('wood', t + q / 2, 52)
        if k % 4 == 3 and t < U['f2']: [b.hit('snare', t + .30 + .05 * i, 20 + 5 * i) for i in range(9)]
        elif t < U['f2']: b.hit('snare', t + q / 2 + .19, 24); b.hit('snare', t + q / 2 + .28, 30)
    b.play('tubular', 0, 3, 46, 112); b.play('tubular', 0, 3, 58, 70); b.play('tubular', 6, 2, 46, 84)
    b.play('trombone', U['card'], .5, (46, 52), 104); b.play('horn', U['card'], .6, (58, 61, 64), 92); b.play('timpani', U['card'], 1, 41, 110); [b.play('timpani', U['card'] - .30 + .05 * i, .06, 41, 40 + 9 * i) for i in range(6)]      # the cause of death
    # heaven opens over a pair of boots, and closes again
    o = U['boots'] + .10; z = U['she2'] - .06; b.swell('choir', o, o + .5, 60, 118); b.play('choir', o, z - o, (61, 65, 68, 73, 77), 100); b.play('organ', o + .05, z - o, (73, 77, 80), 40); [b.play('celesta', o + .055 * i, .8, m, 74 + 2 * i) for i, m in enumerate((61, 65, 68, 73, 77, 80, 85, 89, 92, 97))]; [b.play('celesta', o + .72 + .09 * i, .5, m, 70) for i, m in enumerate((97, 92, 97))]
    for k, t in enumerate((15 * q, 16 * q)): b.play('tuba', t, .4, 34 - 5 * k, 104); b.play('timpani', t, .5, 46 - 5 * k, 84); b.hit('kick2', t, 78); b.play('pizz', t + q / 2, .2, (53, 58, 61) if k == 0 else (53, 57, 63), 84); b.play('organ', t, .6, (46, 53, 58, 61) if k == 0 else (41, 53, 57, 63), 46); b.play('muted', t + .02, .34, 58 if k == 0 else 57, 62)
    return b.wave(TL['dur'] + 2, .55)
B0, F7, CM, G7 = (62, 65, 70), (63, 65, 69), (63, 67, 72), (62, 65, 71); HARM = (B0, B0, B0, B0, B0, CM, F7, B0); ROOT = (34, 41, 34, 41, 38, 36, 41, 34)
def parade():
    b = Band(5); o, e = U['open'], U['end']
    for n, p in (('trumpet', .22), ('trombone', -.28), ('tuba', 0), ('clarinet', .42), ('banjo', -.42), ('piccolo', .5), ('organ', 0), ('tubular', 0), ('glock', .3), ('sax', -.12)): b.pan(n, p)
    def street(t0, beats, v=1., clap=0, start=0):      # the second line: a drummer who walks
        for i in range(beats * 4):
            t = t0 + .125 * i + (.014 if i % 2 else 0); k = (i + 4 * start) % 16; b.hit('snare', t, (96 if k in (0, 3, 6, 10, 12) else 34 + 8 * (i % 2 == 0)) * v)
            if k in (0, 6, 8, 12): b.hit('kick', t, (112 if k == 12 else 90) * min(1, v + .1))
            if k % 8 == 4: b.hit('pedal', t, 70 * v)
            if clap and k % 8 == 4: b.hit('clap', t, 104 * v); b.hit('tamb', t, 74 * v)
            elif clap and i % 2 == 0: b.hit('tamb', t, 48 * v)
    def two(t0, beats, v=1., start=0, q=.5, chord=1):      # tuba and banjo: oom-pah
        for i in range(beats):
            t = t0 + q * i; k = (i + start) % 8; b.play('tuba', t, q * .62, ROOT[k], 104 * v)
            if chord: b.play('banjo', t + q / 2, .18, HARM[k], 88 * v)
    def tune(t0, q, who, up, v, a0=0, a1=8, short=.72):
        for a, d, m in TUNE:
            if a0 <= a < a1: m = 4 if m == 3 else m; [b.play(n, t0 + (a - a0) * q, max(.07, d * q * short), 58 + u + m, v) for n, u in zip(who, up)]
    def stab(t, c, d=.16, v=112): b.play('trumpet', t, d, c, v); b.play('trombone', t, d, [m - 12 for m in c], v - 4); b.play('tuba', t, d + .05, c[0] - 36 if c[0] - 36 > 28 else c[0] - 24, v); b.hit('kick', t, v); b.hit('snare', t, v - 14)
    # out of the box: one chord in the sun
    stab(o, (70, 74, 77), .34, 120); b.play('clarinet', o, .36, (82, 86), 104); b.hit('crash', o, 108); [b.play('clarinet', o - .13 + .02 * i, .05, m, 84) for i, m in enumerate((70, 72, 74, 76, 77, 79))]; street(o + .5, 3, .62, 0, 1); two(o + .5, 3, .8, 1, chord=0)
    s = TL['scream']; [b.play('trumpet', s + .045 * i, .05, (75, 78, 81) if i % 2 else (74, 77, 80), 88 - 2 * i) for i in range(11)]; [b.play('clarinet', s + .045 * i, .05, (84, 87) if i % 2 else (83, 86), 82 - 2 * i) for i in range(11)]; b.hit('china', s, 62)
    street(o + 2.5, 5, .50, 0, 1); [stab(W('b2', i), c, .15, 104) for i, c in ((1, (70, 74, 77)), (2, (70, 75, 81)))]
    two(o + 4., 2, .72, 0); street(o + 4., 2, .42); [b.play('clarinet', W('b3', 2) - .28 + .055 * i, .06, m, 76) for i, m in enumerate((70, 72, 74, 77, 79))]
    # the calendar: the tune walks on tiptoe
    p = o + 5.; tune(p, .5, ('clarinet', 'glock'), (12, 24), 78, short=.8); two(p, 7, .62); [b.hit('ride', p + .25 * i, 40 if i % 2 else 52) for i in range(15)]; [b.hit('side', p + .5 * i + .5, 50) for i in range(7) if i % 2 == 0]; [b.hit('snare', U['party'] - .5 + .0625 * i, 34 + 9 * i) for i in range(8)]; [b.play('trombone', U['party'] - .26 + .03 * i, .04, 53 + i * .7, 76) for i in range(8)]
    # everybody dances: the whole tune in two seconds
    q = .25; t = U['party']; tune(t, q, ('trumpet', 'trumpet', 'sax', 'trombone'), (12, 16, 7, 0), 116, short=.8); b.hit('crash', t, 116); street(t, 4, .95, 1); two(t, 8, 1., q=.25); run = (82, 84, 86, 89, 91, 89, 86, 84, 86, 88, 89, 91, 89, 87, 86, 84); [b.play('clarinet', t + .125 * i, .11, m, 98) for i, m in enumerate(run)]; [b.play('piccolo', t + .125 * i, .09, m + 12, 66) for i, m in enumerate(run) if i % 2 == 0]; b.hit('open', t + 1.5, 80)
    # back they go
    [stab(W('b4', i), c, d, v) for i, c, d, v in ((1, (65, 70, 73), .14, 96), (2, (65, 69, 75), .14, 100), (3, (70, 73, 77), .30, 114))]
    l = U['lid'] + .12; b.play('tubular', l, 1.5, 58, 112); b.play('organ', l, .34, (46, 53, 58, 61), 84); b.play('trombone', l, .30, (46, 53), 80); b.play('tuba', l, .3, 34, 90)
    # home
    [b.hit('snare', e - .22 + .055 * i, 60 + 12 * i) for i in range(4)]; b.hit('crash', e, 100); tune(e, .5, ('trumpet', 'sax'), (12, 7), 92, short=.7); tune(e, .5, ('trombone',), (0,), 76); two(e, 8, .82); street(e, 8, .62, 1)
    for i, m in enumerate((77, 0, 79, 77, 0, 74, 77, 0, 82, 0, 81, 79, 77, 0, 74, 0, 81, 79, 0, 77, 0, 75, 74, 72, 70, 72, 74, 77, 79, 77, 74, 72)):
        if m: b.play('clarinet', e + .125 * i, .10, m, 70)
    t = e + 4.; two(t, 3, .80, 0); street(t, 3, .55, 1); [b.play('trumpet', t + a, d, m, 84) for a, d, m in ((0, .2, 77), (.375, .1, 74), (.5, .2, 70), (.875, .1, 72), (1., .2, 74), (1.25, .2, 72))]
    f = VO['v3'] + SAY['v3']['w'][-1][2] + .16; [b.hit('snare', f - .16 + .04 * i, 50 + 14 * i) for i in range(4)]; stab(f, (70, 74, 77, 82), .20, 118); b.hit('crash', f, 112); b.play('clarinet', f, .2, (86, 94), 100); b.play('glock', f, .8, (94, 98), 80)      # bop!
    return b.wave(TL['dur'] + 2, .55)
# ---- small sounds for what is seen
def sounds():
    k1, k2, k3 = U['knock']; o = U['open']; put('air', fade(drops(round(o + .25, 2)), .02, .35), 0, 1.); fx(thunder(2.2, False), 0, .50, .1); t = U['card']; fx(thunder(2.4, True), t - .02, .56, .15); fx(slam(), t + .06, .50, .12); fx(S.paper(4, .3), t + .08, .5, .1)
    for k, up in (('f1', 0), ('she', 1), ('f2', 0)): fx(whoosh(.24, 2300 + 700 * up, 41 + up), U[k] - .06, .30, .06)
    t = U['card'] + .20; fx(pop(2), t, .30, .15, .3); fx(S.glass(3), t + .02, .16, .25, .35); t = W('h2', 0) + .04; fx(pop(5), t, .34, .15, -.3); fx(coin(2), t + .05, .9, .3, -.3); t = W('h2', 5); fx(S.paper(7, .22), t - .02, .7, .12, .35); fx(S.wood(1.1, 41), t + .04, .30, .1, .35)
    t = U['boots']; fx(whoosh(.34, 1900, 43), t - .02, .36, .08); t = t + .52; fx(pop(7), t, .32, .2, -.25); fx(bell(98, 1.2, .5), t + .03, .5, .5, -.2); t = U['she2']; fx(whoosh(.30, 2900, 44, True), t - .16, .34, .06); fx(S.soft(3), t + .04, .5)
    for i, k in enumerate((k1, k2, k3)): fx(knock(i), k, (.62, .68, .80)[i], .30, (-.12, .06, -.04)[i])
    fx(pop(0), o - .01, .9, .1); fx(slabs(), o, .75, .15); fx(whoosh(.42, 5200, 45, True), o - .20, .40, .1); fx(spin(), o + .05, .60, .15); fx(S.paper(5, .3), o + .04, .8, .1); [fx(bell(m, 1.4, .6, ), o + .06 + .05 * i, .20, .5, (-.3, 0, .3)[i % 3]) for i, m in enumerate((82, 86, 89, 94))]
    fx(S.wood(1.5, 51), o + .40, .35, .2, .4); fx(thud(), o + .40, .34, .1, .4); t = o + .52; fx(S.soft(5), t, 1.1); fx(boing(), t, .16, .1); fx(clang(), o + 1.02, .10, .6, -.8); fx(slap(2, .1), W(B1, 2) + .06, .20, .1, .1)      # the lid comes down somewhere behind the hedge
    for n, a, z, g, p in (('m3', 0, .92, 2.2, .45), ('h5', .02, .95, 1.5, .25), ('g1', .02, .90, 1.5, -.45)):
        y, sr = sf.read(f'{H}/voice/final/{n}.flac'); y = y[int(a * sr):int(z * sr)] * np.interp(np.arange(int(z * sr) - int(a * sr)) / sr, [0, .03, z - a - .30, z - a], [0, 1, .8, 0]); fx(lp(y, 6500), TL['scream'] + (0, .05, .02)[('m3', 'h5', 'g1').index(n)], g, .35, p)
    y, sr = sf.read(f'{H}/voice/final/m2.flac'); y = y[:int(1.5 * sr)] * np.interp(np.arange(int(1.5 * sr)) / sr, [0, .03, 1.1, 1.5], [0, 1, .9, 0]); fx(lp(y, 5000), TL['sound']['m2'], .34, .3, .4)
    t = VO['b2'] - .10; fx(whoosh(.26, 2600, 46), t, .26, .05); t = W('b3', 2); [fx(bell(m, 1.1, .6), t + q, .16, .4, p) for m, q, p in ((82, 0, -.2), (86, .06, 0), (89, .12, .2))]
    # the calendar
    p = U['plan']; fx(whoosh(.5, 4600, 47, True), p - .06, .42, .12); fx(rise(.42), p, .10, .3); six = p + .62; fx(S.paper(9, .2), six, .8, .1, .3); fx(S.wood(1.0, 43), six + .10, .35, .1, .3); fx(pop(4), six + .22, .30, .15, .35); t = W('v1', 4); fx(pop(8), t - .04, .24, .15, .3)
    c = W('v1', 5) + .10; fx(whoosh(.40, 3000, 49, True), c, .22, .1, .3); [fx(coin(i), c + .44 + .05 * i, 1.0, .35, .3) for i in (3, 5)]; [fx(bell(m, 1.2, .6), c + .46 + q, .22, .5, .25) for m, q in ((89, 0), (94, .07))]; fx(S.wood(1.2, 45), c + .44, .30, .1, .3)
    for t, m, p_ in ((W('v1', 6), 86, -.35), (W('v1', 8), 91, .1)): fx(S.click(60), t + .02, .55, .1, p_); fx(S.wood(1.15, 47), t + .03, .36, .12, p_); fx(bell(m, 1.2, .6), t + .05, .24, .5, p_)
    t = W('v1', 10); fx(S.wood(1.5, 46), t, .40, .1); fx(S.soft(10), t, .9)
    # the party and its end
    t = U['party']; fx(whoosh(.42, 3600, 50, True), t - .36, .40, .1); [fx(fwap(), t - .22 + .06 * i, .20, .1, (-.4, .4, -.8, .8)[i]) for i in range(4)]; [fx(pop(k), t - .05 + .07 * i, .34, .25, (-.6, .6, -.2)[i]) for i, k in enumerate((0, 3, 7))]; put('air', applause(2.3) * np.linspace(1, .8, int(2.3 * SR))[:, None], t, .30)
    s = U['stop']; fx(scratch(), s - .03, .62, .1); [fx(cricket(), s + q, .50, .4, .6) for q in (.72, )]; fx(S.paper(11, .25), s + .10, .25, .1, .3)
    l = U['lid']; fx(whoosh(.30, 2700, 51), l - .56, .30, .08, .1); fx(S.soft(12), l - .24, 1.2, 0, -.1); fx(S.wood(1.6, 52), l - .23, .45, .1, -.1); fx(whoosh(.20, 2200, 53, True), l - .18, .28); fx(slam(), l, .50, .12, -.1); fx(thud(), l, .52, .1, -.1); fx(boxes()[:int(.4 * SR)], l, .5, .1); fx(rub(), l + .10, .60, .15, .35); fx(S.soft(13), l + .34, .9, 0, .35)
    e = U['end']; fx(whoosh(.40, 3400, 45, True), e - .05, .34, .1); [fx(pop(k), W(V2, i) - .04, .30, .2, p) for i, k, p in ((0, 0, -.2), (3, 4, .2))]; t = U['cta']; fx(whoosh(.26, 3200, 46, True), t - .16, .26); fx(S.wood(1.35, 46), t + .10, .42, .2); fx(S.soft(9), t + .10, .9); fx(bell(91, 1.3, .5), t + .14, .20, .5)
    for t, m in ((W('v3', 8), 86), (W('v3', 9), 91)): fx(slap(6, 0), t + .05, .36, .12); fx(S.soft(10), t + .05, 1.0); fx(S.wood(1.2, 47), t + .05, .42, .1); fx(bell(m, 1.3, .6), t + .08, .55, .5)
@C
def slabs(): t = tt(.7); return fade(st(sat(osc(58 + 120 * E(t, .025)) * E(t, .13), 2.4) + bp(noise(.7, 550), 250, 2400) * E(t, .03) * .9 + hp(noise(.7, 551), 3000) * E(t, .12) * .25, 0), .0005, .1) * .8
@C
def rise(d): t = tt(d); q = t / d; return fade(np.stack([sweep(d, lambda p: 500 * (6500 / 500) ** p, lambda p: p ** 2.2, .8, 60 + c)[:, c] for c in (0, 1)], 1) * .8, .02, .02)
# ---- the voices
PAN = dict(m=.22, g=-.3, f=-.04, h=.04, b=0, v=0)
def lines():
    o = np.zeros((N, 2)); sp = {}
    for k, at in VO.items():
        a, sr = sf.read(f'{H}/voice/final/{k}.flac'); x = resample_poly(a, SR // sr, 1) if sr != SR else a; x = x / np.sqrt(np.mean(x[np.abs(x) > .1 * np.abs(x).max()] ** 2)) * .16; x = S.filt(x, 'high', 85 if k[0] in 'mv' else 110)
        x = x * np.minimum(1, (.13 / np.maximum(follow(x, .004, .09), 1e-4)) ** (.42 if k[0] in 'fv' else .34)); x = peaking(x, 230, 1.0, .8); x = peaking(x, 2900, 2.4 if k[0] != 'b' else .6, .8); x = peaking(x, 9500, 2.0, .7); x = deess(x, .030, 3.2, 5200) * 10 ** (dict(b1=.6, b1s=1.2, b2=.6, m1=.2, f1=1., f2=1.2, h1=-1., h4=.4, v1=2.2, v2=.8, v2s=1.8, v3=1.).get(k, 0) / 20); i = int(at * SR); n = min(len(x), N - i); o[i:i + n] += st(x[:n], PAN[k[0]]); sp[k] = (at, at + len(x) / SR)
    return o + reverb(hp(o, 350), .5, .6)[:N] * .05, sp
if __name__ == '__main__':
    out = sys.argv[1]; parts = [q for q in sys.argv[2:] if q != 'ads']; vo, SPAN = lines(); sounds(); a, b = march()[:L], parade()[:L]; pad_ = lambda x: np.vstack([x, np.zeros((max(0, L - len(x)), 2))])[:L]; a, b = pad_(a), pad_(b); lev = lambda x: meter.integrated_loudness(x[:N])
    a *= 10 ** ((-17 - meter.integrated_loudness(a[:int(U['boots'] * SR)])) / 20); b *= 10 ** ((-13.5 - meter.integrated_loudness(b[int(U['party'] * SR):int(U['stop'] * SR)])) / 20)
    a = a + reverb(hp(a, 220), 2.0)[:L] * .30; b = b + reverb(hp(b, 260), .8)[:L] * .14; w = np.ones(L)
    def hole(x, y, v, r=.03): i, j, n = int(x * SR), int(y * SR), int(r * SR); w[i:j] = np.minimum(w[i:j], v); w[i - n:i] = np.minimum(w[i - n:i], np.linspace(1, v, n)); w[j:j + 60] = np.minimum(w[j:j + 60], np.linspace(v, 1, 60))
    hole(U['she2'] - .05, 15 * .75 - .02, .12, .05); hole(U['knock'][0] - .10, U['open'] - .14, 0, .12); a *= w[:, None]; a[int(U['open'] * SR):] = 0; b = tapestop(b, U['stop'] - .02, .26); w[:] = 1; hole(U['stop'] + .22, W('b4', 1) - .02, 0, .02); b *= w[:, None]
    air = bus['air'] + 0; w[:] = 1; hole(U['knock'][0] - .10, U['open'] - .02, .30, .25); air *= w[:, None]; g = np.interp(np.arange(L) / SR, *zip(*[(q, 10 ** (v / 20)) for q, v in ((0, 0), (U['open'], -2), (U['open'] + .9, -2), (U['open'] + 1.1, 2), (TL['scream'] - .1, 2), (TL['scream'], -3), (VO['b2'] - .1, 4), (W('v1', 0) - .3, 4), (W('v1', 0), 7), (U['party'] - .5, 7), (U['party'] - .1, 0), (U['stop'], 0), (U['stop'] + .4, -2), (U['lid'] + .6, -2), (VO['v3'] - .2, -1), (VO['v3'], 4), (VO['v3'] + SAY['v3']['w'][-1][2], 4), (VO['v3'] + SAY['v3']['w'][-1][2] + .12, -2), (TL['dur'] + 3, -2))])); b *= g[:, None]; mus = np.tanh((a + b)[:N] * 1.15) / 1.15; fx_ = (bus['fx'] + reverb(hp(bus['fx_s'], 260), 1.0)[:L] * .20)[:N]; air = air[:N]
    e = follow(np.abs(vo).max(1), .012, .24); k = uniform_filter1d(np.clip(e / .09, 0, 1), int(.03 * SR)); down = lambda x, d: x * (10 ** (-d * k / 20))[:, None]; clear = lambda x, d: x - S.filt(x, 'band', [900, 5200], 1) * (1 - 10 ** (-d * k / 20))[:, None]
    mus *= 10 ** ((-15.6 - lev(mus)) / 20); fx_ *= 10 ** ((-19.0 - lev(fx_)) / 20); air *= 10 ** ((-28.5 - lev(air)) / 20); vo *= 10 ** ((-14.6 - lev(vo)) / 20)
    last = np.zeros(N); i, j = (int(x * SR) for x in (VO['v3'] - .05, VO['v3'] + SAY['v3']['d'])); last[i:j] = 1; i, j = (int(x * SR) for x in (VO['v1'] - .05, VO['v1'] + SAY['v1']['d'])); last[i:j] = .6; last = uniform_filter1d(last, int(.16 * SR)); wet = np.interp(np.arange(N) / SR, [U['open'] - .1, U['open']], [1, 0]); mu = clear(down(mus, 6.5), 8.) * (10 ** (-(3. * last + 3. * wet * k) / 20))[:, None]      # the last line matters most
    f = clear(down(fx_, 3.), 7.) + down(air, 2.); mix = S.filt(mu + f + vo, 'high', 30); z = np.ones(N); n = int(.22 * SR); z[-n:] = np.cos(np.linspace(0, np.pi / 2, n)) ** 1.2; mix = mix * z[:, None]
    for _ in range(4): mix = limit(mix * 10 ** ((-14.0 - lev(mix)) / 20), .80)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); sf.write(out, mix, SR, subtype='PCM_24'); tp = np.abs(resample_poly(mix, 4, 1, axis=0)).max(); print(f'{len(mix) / SR:.2f} s  {lev(mix):.1f} LUFS  true peak {20 * np.log10(tp):.2f} dB')
    db = lambda x, p, q: 20 * np.log10(np.sqrt((S.filt(x[int(p * SR):int(q * SR)], 'band', [300, 4000]) ** 2).mean()) + 1e-9)
    for q, (x, y) in SPAN.items(): print(f'{q:4} {x:6.2f}-{y:5.2f}  voice {db(vo, x, y):6.1f}  music {db(mu, x, y):6.1f}  effects {db(f, x, y):6.1f}')
    if parts: os.makedirs(parts[0], exist_ok=True); [sf.write(f'{parts[0]}/{n}.wav', x, SR, subtype='PCM_16') for n, x in (('music', mu), ('effects', f), ('voice', vo), ('march', a[:N]), ('parade', b[:N]))]
