"""music, blows and voices of the ad on the timeline of the picture -> sound/master.wav and stems"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, json; sys.path.insert(0, AD + 'sh'); import inst as I; from inst import *; import mastering as M, soundfile as sf; from scipy.ndimage import maximum_filter1d, uniform_filter1d; from scipy.signal import sosfiltfilt
A = AD; V = lambda n: next(p for p in (A + f'voice/final/{n}.wav', A + f'voice/final/{n}.flac') if os.path.exists(p)); os.makedirs(A + 'sound', exist_ok=True); TL = json.load(open(A + 'film/tl.json')); B = 60 / TL['bpm']; END = TL['beats'] * B; N = int((END + 2.5) * SR); T = lambda b: b * B
bus = {k: np.zeros((N, 2)) for k in ('drum', 'low', 'syn', 'pad', 'fx', 'mus_s', 'fx_s', 'crowd')}; kicks = []
def put(n, x, b, g=1., send=0., at=0.):
    i = int(round((T(b) + at) * SR)); x = x[-i:] if i < 0 else x; i = max(0, i); n_ = min(len(x), N - i)
    if n_ <= 0: return
    bus[n][i:i + n_] += x[:n_] * g
    if send: bus['fx_s' if n in ('fx', 'crowd') else 'mus_s'][i:i + n_] += x[:n_] * g * send
def K(b, g=1.): put('drum', hkick(), b, .95 * g); kicks.append((b, g))
def file(n):
    a, _ = sf.read(V(n)); return a if a.ndim == 2 else st(a, 0) / 1.2 / np.cos(np.pi / 4) * .707
# ---- round one: phonk in F sharp minor
R1 = [78, 78, 81, 78, 76, 78, 73, 76, 78, 78, 81, 83, 81, 78, 76, 73]
def phonk(b0, b1, up=0, cow_g=1., riff=R1, low=(30, 30, 33, 28), hats=1., clap_=1., kick_=1., low_g=1.):
    b = b0
    while b < b1 - 1e-6:
        i = int(round(b * 4)); s = i % 4; beat = int(b + 1e-6)
        if s == 0: K(b, kick_)
        if s == 3 and beat % 4 == 1: K(b, .8 * kick_)
        if s == 0 and beat % 2 == 1 and clap_: put('drum', snare(), b, .8 * clap_, .10); put('drum', clap(), b, .5 * clap_, .1)
        if hats: put('drum', hat(.02, 25 + s, -.25 + .17 * s), b, (.8 if s == 2 else .42) * hats); (s == 2) and put('drum', openhat(beat % 3), b, .5 * hats)
        if s % 2 == 0 and cow_g: put('syn', cow(riff[(i // 2) % 16] + up), b, .85 * cow_g, .22)
        if low_g and (i % 16) in (0, 3, 6, 10, 13): r = low[(beat // 4) % len(low)] + up; put('low', sub(r, r + (5 if i % 16 == 13 else 0), T(.7 if i % 16 != 0 else .74)), b, .95 * low_g)
        b += .25
def chord(ms, b, g=1., d=.6, dec=.24, br=1.1): [put('syn', pluck(m, d, dec, br), b, .30 * g, .25, i * .003) for i, m in enumerate(ms)]
def pads(ms, b, L, g=1., top=9, att=.25): [put('pad', pad(m, round(T(L) + .5, 3), att, .5, top), b, .24 * g, .35) for m in ms]
# hook
put('fx', chaching(), 0, .85, .2); put('fx', whoosh(T(1) * .95, 5200, 3, True), .05, .55); [put('syn', cow(m), q, .55, .3) for q, m in ((0, 78), (.5, 81))]; put('low', sub(42, d=.4), 0, .5)
put('fx', punch(1.), 1, 1.35, .22); put('fx', boom(2.2), 1, .85, .1); put('fx', slap(1), 1, .7, .2); put('fx', file('x_oof'), 1.05, .55, .5)
t = tt(1.25); put('fx', st(fade(osc(300 * (.16 + .84 * E(t, .22))) * E(t, .5) * .5, .01, .3), 0), 1.05, .6, .3)
[put('fx', coin(i), 1.15 + i * .17 + (i % 3) * .05, .55, .5) for i in range(11)]; [put('syn', cow(m - 12, .6), q, .34, .7) for q, m in ((2, 78), (2.5, 78), (3, 81), (3.5, 76))]; put('drum', hkick(), 2, .6), put('drum', hkick(), 3, .7), put('fx', punch(.45, 3), 3.02, .4, .2); x = crash(1.6)[::-1]; put('syn', x[-int(T(1.4) * SR):], 2.6, .8)
# title
for q, g in ((4, 1.), (5, .75), (5.7, 1.)): put('fx', slam(), q, .95 * g, .18); K(q, .9); put('low', sub(30, d=.5), q, .9)
put('fx', clang(), 5, .85, .4); [put('syn', cow(m), q, .75, .3) for q, m in ((4, 66), (4.5, 78), (5, 78), (5.5, 81), (6, 83), (6.25, 83), (6.5, 85), (6.75, 85))]; [put('drum', snare(i % 2), 6 + i * .25, .3 + .13 * i, .1) for i in range(4)]; put('drum', hat(.03, 27), 4.5, .8)
put('fx', pop(6), 4.27, .8, .2); put('fx', slam(), 7, 1.2, .2); put('fx', ring(3, .11), 7, .85, .35); put('fx', punch(.8, 5), 7, .6); K(7); put('drum', crash(1.4), 7, .8); [put('drum', snare(i % 2), 7.25 + i * .125, .28 + .07 * i, .08) for i in range(6)]; put('fx', whoosh(.34, 5200, 6), 7.45, .7)
# round one
phonk(8, 12); phonk(13, 16, clap_=.9)
for i in range(4): phonk(16 + i, 17 + i, up=i, cow_g=1.05); [put('drum', snare(k % 2), 16 + i + k * .25, .16 + .05 * i, .06) for k in (1, 2, 3)]
put('drum', crash(1.6), 8, .9); put('drum', crash(1.2), 13, .6); put('drum', crash(1.2), 16, .7)
put('fx', punch(.75, 8), 8, .8, .15); put('fx', boing(), 8, 1.05, .15); put('fx', file('x_oh'), 8.9, .0)
put('fx', punch(.5, 9), 10, .55, .12); put('fx', file('x_meow'), 10.12, .75, .3)
[put('syn', bell(m, 1.0, .7, p), 12 + i * .165, .85, .5) for i, (m, p) in enumerate(((81, -.4), (85, 0), (88, .4), (90, -.2), (93, .3), (97, 0)))]; put('syn', bell(69, 1.4, .4), 12, .5, .4); put('fx', whoosh(.30, 4200, 8), 12.35, .55)
put('fx', splat(), 13, 1.25, .15); put('fx', punch(.7, 10), 13, .75, .1); [put('fx', splat()[int(.05 * SR):int(.3 * SR)], q, .22, .3) for q in (14.1, 15.0)]
put('fx', fwap(), 16, 1.1, .15); put('fx', punch(.55, 11), 16, .7, .1); [put('fx', bigbell(f, 1.3), q, .45, .3) for q, f in ((16.02, 784), (16.4, 659))]
put('fx', boxes(), 17, 1.1, .12); put('fx', punch(.55, 12), 17, .6, .1); put('fx', wub(), 18, 1.15, .1); put('fx', punch(.6, 13), 18, .6, .1); put('fx', slap(3, .9), 19, 1.15, .18); put('fx', punch(.7, 14), 19, .8, .12); put('fx', splat()[:int(.35 * SR)], 19.02, .4)
put('fx', punch(.7, 15), 20, .5, .3); put('crowd', file('c_ohh'), 20.02, .95, .25); put('fx', punch(.95, 16), 20.5, 1.0, .2); put('fx', punch(1., 17), 21.25, 1.05, .2); put('low', sub(33, d=.4), 20.5, .8); put('low', sub(30, 18, .5, gl=.2), 21.25, .9); [put('drum', snare(i % 2), 21.25 + i * .125, .5 - .06 * i, .1) for i in range(4)]
for b, n, a, day in TL['hits']: [put('fx', coin(i + int(b * 4)), b + .06 + i * .085, .42 * (1 if b != 25 else .5), .3) for i in range(3 + (a > 200) + (a > 600))]
for b, n, a, day in TL['hits']: b not in (1, 25) and put('fx', slap(5, 0), b, .34, .08, (.0 if 16 <= b < 20 else .10) + .07)
put('fx', slap(5, 0), 1, .45, .1, .17); put('fx', slam()[:int(.4 * SR)], 22.3, .5, .15, .07)
# count-out: silence, a heart, a clock
put('fx', whoosh(.5, 1500, 9), 21.65, .55); [put('fx', heart(), q, g, .12) for q, g in ((22.05, .9), (23.0, .95), (24.0, 1.05), (24.72, .8))]; [put('fx', clock(i), 22 + i * .5, .75, .25) for i in range(6)]
[put('pad', pad(m, 1.7, .5, .3, 4), 22, .28, .5) for m in (42, 43, 54)]; put('fx', boop(), 25, 1.25, .25); put('fx', slide(.36), 25.6, .95, .35); put('fx', thud(), 27.05, 1.35, .2); put('fx', punch(.6, 31), 27.05, .55, .15); put('fx', whoosh(.24, 2400, 32, True), 26.5, .5)
put('fx', slam(), 26.1, 1.15, .3); put('fx', boom(1.5), 26.1, 1.0, .12); put('fx', bigbell(587., 1.6), 26.1, .8, .5); put('crowd', file('c_ooh'), 26.3, .28, .6); put('syn', cow(54, .8), 26.1, .8, .7); [put('syn', cow(m - 12, .6), q, .3, .8) for q, m in ((27, 73), (27.5, 72))]
# the friend: warm, slowly lifting
for b, ms in ((28, (57, 61, 64, 69, 73)), (30, (56, 59, 64, 68, 71)), (32, (54, 61, 66, 69, 73)), (34, (50, 57, 62, 66, 69))): pads(ms, b, 2.05, 1.0, 9, .2 if b > 28 else .5); [put('syn', pluck(ms[(i * 2 + 1) % 5] + 12, .6, .2, .55), b + i * .5, .20, .5) for i in range(4)]; b >= 30 and put('low', bass(ms[0] - 12 if ms[0] > 52 else ms[0], round(T(1.7), 3), 1.3), b, .34)
[put('drum', kick(True), q, .5) for q in (32, 33, 34, 35)]; [put('drum', hat(.02, 25 + i % 4), 32 + i * .5, .28 + .03 * i) for i in range(8)]; put('fx', whoosh(.34, 3600, 11), 33.45, .8, .2); put('fx', bell(93, 1.3, .6), 34.2, .55, .5); put('fx', bell(97, 1.3, .6), 34.35, .5, .5); put('fx', whoosh(T(1.0), 6800, 12, True), 35.0, .95, .2); [put('drum', snare(i % 2), 35 + i * .125, .08 + .045 * i, .1) for i in range(8)]
# the plan: everything finds its place
PR = [(36, (50, 57, 62, 66, 69), 38), (38, (52, 59, 64, 68, 71), 40), (40, (54, 61, 66, 69, 73), 42), (42, (57, 61, 64, 69, 76), 33)]
for b, ms, r in PR: chord([m + 12 for m in ms], b, 1., .8, .34); pads(ms, b, 2.05, .8, 9, .08); [K(b + i, .72) for i in (0, 1)]; put('drum', clap(), b + 1, .6, .2); [put('low', bass(r, round(T(.42), 3), 1.5), b + q, .8) for q in (0, .75, 1.25)]; [chord([m + 12 for m in ms[2:]], b + q, .5, .4, .14) for q in (.75, 1.5)]
[put('drum', hat(.02, 25 + i % 4, -.2 + .13 * (i % 4)), 36 + i * .25, .55 if i % 4 == 2 else .28) for i in range(32)]; put('drum', crash(2.2), 36, 1.0); put('fx', boom(1.8), 36, .4)
for q, m in ((TL['bills'], 74), (TL['savings'], 78)): put('fx', slap(5, 0), q + .60, .30, .15); put('fx', thud()[:int(.3 * SR)], q + .60, .45); put('fx', pop(4), q, .8, .2); put('fx', whoosh(.22, 3000, 33, True), q + .02, .4); [put('fx', coin(i), q + .62 + i * .1, .5, .4) for i in range(3)]
put('fx', pop(7), 38.4, .75, .25); put('fx', pop(11), 38.62, .75, .25); PEN = [69, 71, 73, 76, 78]; d0, d1 = TL['days0'], TL['days1']
for i in range(31): put('fx', plink(PEN[i % 5] + 12 * (i // 10) + (12 if i // 5 % 2 else 0)), d0 + (d1 - d0) * i / 30, .62 + .012 * i, .35)
put('fx', whoosh(T(1.1), 6500, 13, True), 42.9, .9, .2); [put('drum', snare(i % 2), 43 + i * .125, .10 + .06 * i, .1) for i in range(8)]
# round two: the same riff, now in A major
R2 = [81, 81, 85, 81, 83, 81, 76, 78, 81, 81, 85, 88, 86, 85, 83, 81]; W = ((44, 48, 33, (57, 61, 64, 69)), (48, 52, 28, (56, 59, 64, 68)), (52, 56, 30, (54, 61, 66, 69)), (56, 58, 26, (57, 62, 66, 69)), (58, 60, 28, (56, 62, 64, 71)))
for b0, b1, r, ms in W: phonk(b0, b1, riff=R2, low=(r,) * 20, cow_g=.8); [chord([m + 12 for m in ms], b + q, .85, .5, .2) for b in range(b0, b1, 2) for q in (0, .75, 1.5)]
put('drum', crash(2.0), 44, 1.0); put('fx', slam(), 44, 1., .2); put('fx', ring(2, .13), 44, .75, .35); put('fx', whoosh(.5, 4200, 14, True), 44.8, .7)
put('fx', slap(7, .1), 46, 1.2, .25); put('fx', punch(.8, 20), 46, 1.05, .25); put('fx', clang(), 46, .5, .4); put('fx', whoosh(.3, 3200, 15), 48.45, .7); put('fx', punch(.45, 21), 48.75, .4, .2); put('fx', bell(88, 1.2, .6), 46.5, .3, .4); put('fx', whoosh(.16, 4200, 34, True), 47.9, .5); put('fx', slap(6, 0), 48.36, .55, .15); put('fx', pop(9), 48.38, .7, .2); put('fx', bell(93, 1.3, .6), 48.6, .55, .5)
put('fx', whoosh(.26, 4600, 16), 50.0, .8); put('fx', slap(8, .2), 50.55, 1.15, .18); put('fx', bell(93, 1.2, .6), 50.7, .4, .5); put('fx', chomp(), TL['bite'], 1.0, .1); put('fx', whoosh(.3, 3600, 17), 51.85, .6); put('fx', slam(), TL['next'], .55, .15); put('fx', pop(5), TL['next'] + .06, .6, .2); [put('fx', clock(i), TL['next'] + .82 + i * .12, .62, .1) for i in range(10)]; put('fx', pop(9), TL['next'] + 1.5, .6, .2); put('fx', bell(90, 1.3, .6), TL['next'] + 1.98, .5, .5)
for i in range(8): put('fx', plink(81 + (0, 2, 4, 7, 9, 12, 14, 16)[i]), TL['tick0'] - .5 + i * .125, .8, .3)
put('drum', crash(2.4), 56, 1.1); put('fx', slam(), 56, 1.0, .2); put('crowd', file('c_yeah'), 56.1, .62, .3); put('crowd', file('c_woo'), 57.0, .36, .4); put('crowd', applause(3.4), 56.2, .55, .2); [put('fx', bell(m, 1.4, .8, (-.4, 0, .4, .1)[i]), 56 + i * .25, .75, .5) for i, m in enumerate((81, 85, 88, 93))]; [put('fx', slap(20 + i, 0), q, .35, .5) for i, q in enumerate((56.05, 56.6))]
put('fx', whoosh(.24, 4200, 18), 57.85, .7); put('fx', slap(9, 0), TL['clap5'], 1.35, .4); put('fx', clap(), TL['clap5'], 1.3, .4); put('fx', punch(.6, 22), TL['clap5'], .7, .2)
# the end card
for i, (b, ms, r) in enumerate(((60, (57, 61, 64, 69, 73), 33), (62, (54, 61, 66, 69, 73), 42), (64, (50, 57, 62, 66, 73), 38), (66, (52, 59, 64, 68, 71), 40), (68, (57, 61, 64, 69, 76), 33))):
    chord([m + 12 for m in ms], b, 1.05, .9, .36); pads(ms, b, 2.05 if i < 4 else 1.9, .8, 9, .06); put('drum', clap(), b + 1, .55 if i < 4 else 0, .2); [K(b + q, .75) for q in ((0, 1) if i < 4 else (0,))]; i < 4 and [put('low', bass(r, round(T(.42), 3), 1.5), b + q, .85) for q in (0, .75, 1.25)]; i < 4 and [chord([m + 12 for m in ms[2:]], b + q, .5, .4, .14) for q in (.75, 1.5)]
put('low', sub(33, d=1.0), 68, .8); [put('drum', hat(.02, 25 + i % 4, -.2 + .13 * (i % 4)), 60 + i * .25, .5 if i % 4 == 2 else .25) for i in range(32)]; put('drum', crash(2.2), 60, .9); put('fx', boom(1.6), 60, .45); [put('fx', pop(p), 60 + i * .14, .75, .25) for i, p in enumerate((0, 4, 7, 12))]; [put('syn', bell(m, 1.2, .5, p), 60 + q, .34, .5) for q, m, p in ((.75, 88, -.3), (1.5, 93, .3), (2, 90, 0), (2.75, 85, -.3), (3.5, 81, .3), (4, 86, 0), (4.75, 90, -.3), (5.5, 93, .3), (6, 92, 0), (6.75, 95, -.3), (7.5, 88, .3), (8, 93, 0), (8.25, 97, .2), (8.5, 100, -.2))]; put('fx', whoosh(.3, 3600, 19), TL['cta'] - .55, .5); put('fx', pop(9), TL['cta'], .8, .3); put('fx', slap(5, 0), TL['cta'], .35, .1); put('fx', pop(5), TL['path'], .45, .25); put('fx', pop(12), 68, .6, .3)
# ---- the music bus: pumping, a gap for the cake, the brake at the count-out
duck = np.ones(N)
for b, g in kicks: i = int(T(b) * SR); n = int(.26 * SR); r = 1 - .62 * g * np.exp(-np.arange(n) / SR / .075); m = min(n, N - i); duck[i:i + m] = np.minimum(duck[i:i + m], r[:m])
music = bus['drum'] * 1.0 + (bus['low'] * .95 + bus['syn'] * 1.05 + bus['pad'] * 1.1) * duck[:, None] + reverb(hp(bus['mus_s'], 220), 1.5) * .20 * (0.4 + .6 * duck[:, None])
music = np.tanh(music * 1.35) / 1.35; music = tapestop(music, T(21.45), T(.75)); g = np.ones(N)
def gap(a, b, v): i, j = int(T(a) * SR), int(T(b) * SR); r = int(.012 * SR); g[i:j] = v; g[i - r:i] = np.linspace(1, v, r); g[j:j + 40] = np.linspace(v, 1, 40)
gap(.93, 1.0, .1), gap(12.9, 13.0, .15), gap(43.9, 44.0, .1), gap(45.86, 46.0, .12), gap(59.9, 60.0, .1); i, j = int(T(22.2) * SR), int(T(28) * SR); music *= g[:, None]
fx = bus['fx'] + reverb(hp(bus['fx_s'], 200), 1.4) * .22 + bus['crowd']; fx = np.tanh(fx * 1.15) / 1.15
# ---- voices
def prep(x, lvl): e = np.sqrt(np.maximum(uniform_filter1d(x ** 2, int(.04 * SR)), 0)); return x / np.sqrt((x[e > .3 * e.max()] ** 2).mean()) * lvl
ann, fri, act = np.zeros(N), np.zeros(N), np.zeros(N); VO = {}
for n, b in TL['vo']:
    x, _ = sf.read(V(n)); x = hp(x, 90, 4)
    if n[0] == 'a': x = np.tanh(prep(x, .30) * 2.2) / 2.2; x = M.peaking(M.peaking(x, 2600, 3.0, .8), 180, 1.5, 1.); x = prep(x, .150 if n not in ('a_day23',) else .12)
    else: x = M.peaking(M.peaking(x, 260, -2.5), 2700, 4.5, .7); x = prep(x, .172)
    x = M.deess(x, .03, 4); i = int(T(b) * SR); (ann if n[0] == 'a' else fri)[i:i + len(x)] += x; act[i:i + len(x)] = np.maximum(act[i:i + len(x)], .7 if n[0] == 'a' else 1.); VO[n] = (T(b), T(b) + len(x) / SR)
lev = M.follow(fri, .004, .09); fri = fri * np.minimum(1, (.15 / np.maximum(lev, 1e-6)) ** .6); two = lambda x: np.stack([x, x], 1)
va = two(np.tanh(ann * 2.4) / 2.4); d = int(.019 * SR); wide = np.zeros_like(va); wide[d:, 0] = ann[:-d] * .16; wide[int(1.4 * d):, 1] = ann[:-int(1.4 * d)] * .16; va = va + wide + reverb(hp(two(ann), 350), 1.1, .8) * .13; vf = two(np.tanh(fri * 2.8) / 2.8); vf = vf + reverb(hp(two(fri), 400), .5, .5) * .07
v = va + vf; mt = M.meter; n = int(END * SR); L = lambda x, a=0, b=None: mt.integrated_loudness(x[a:b or n])
def tone(x, lo=.52, hi=1.45): x = hp(x, 34, 4); l = sosfiltfilt(butter(1, 78, 'low', fs=SR, output='sos'), x, axis=0); h = sosfiltfilt(butter(1, 1700, 'high', fs=SR, output='sos'), x, axis=0); return x + (lo - 1) * l + (hi - 1) * h
music = tone(music); fx = tone(fx, .55, 1.4)
music *= 10 ** ((-12.4 - L(music, int(T(8) * SR), int(T(20) * SR))) / 20); fx *= 10 ** ((-14.2 - L(fx)) / 20); v *= 10 ** ((-15.4 - L(v)) / 20)
a = uniform_filter1d(maximum_filter1d(act, int(.13 * SR)), int(.10 * SR)); g = lambda db: (10 ** (-db * a / 20))[:, None]; f3 = lambda x, l, h: (lo := sosfiltfilt(butter(2, l, 'low', fs=SR, output='sos'), x, axis=0), hi := sosfiltfilt(butter(2, h, 'high', fs=SR, output='sos'), x, axis=0), x - lo - hi)
lo, hi, mid = f3(music, 190, 5400); bed = lo * g(1.0) + mid * g(6.5) + hi * g(3.5); lo, hi, mid = f3(fx, 260, 7000); sfx = lo * g(.5) + mid * g(4.) + hi * g(2.5)
# the friend carries the message: while she speaks, music and effects step back in the band that makes words clear
af = uniform_filter1d(maximum_filter1d((np.abs(fri) > 0).astype(float), int(.13 * SR)), int(.10 * SR)); clear = lambda x, d: x - M.band(x, 850, 5200) * (1 - 10 ** (-d * af / 20))[:, None]; bed = clear(bed, 4.5); sfx = clear(sfx, 6.)
mix = hp(bed + sfx + v, 27, 2); end = np.ones(N); j = n; i = j - int(.35 * SR); end[i:j] = np.cos(np.linspace(0, np.pi / 2, j - i)) ** .8; end[j:] = 0; mix *= end[:, None]
for _ in range(4): mix = M.limit(np.tanh(mix * .9) / .9 if _ == 0 else mix, .87); mix = M.limit(mix * 10 ** ((-13.6 - L(mix)) / 20), .87)
for k, x in (('master', mix), ('voice', v), ('music', music), ('bed', bed), ('sfx', sfx)): assert np.isfinite(x).all() and abs(x).max() > .05, k; sf.write(A + f'sound/{k}.wav', x[:n], SR, subtype='PCM_24' if k == 'master' else 'PCM_16')
json.dump(VO, open(A + 'sound/vo.json', 'w')); tp = np.abs(resample_poly(mix[:n], 4, 1, axis=0)).max(); print(f"length {n / SR:.3f} s  loudness {L(mix):.1f} LUFS  true peak {20 * np.log10(tp):.2f} dBTP"); db = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
for k, (s, e) in VO.items(): i, j = int(s * SR), int(e * SR); print(f"{k:10s} {s:6.2f}-{e:5.2f}s  voice {db(M.band(v[i:j], 300, 4000)):6.1f}  music {db(M.band(bed[i:j], 300, 4000)):6.1f}  effects {db(M.band(sfx[i:j], 300, 4000)):6.1f}")
