"""sound.py out.wav [folder for the parts]   the voice of the takes, cut like the picture; small sounds for what appears; a soft beat from the solution on"""
import io, json, os, subprocess, sys, numpy as np, soundfile as sf; from scipy.ndimage import uniform_filter1d
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); from inst import *; from mastering import peaking, follow, deess, limit, meter
D = json.load(open(H + '/out/timeline.json')); LINES = json.load(open(H + '/script/lines.json')); N = round(D['len'] * SR); P = D['pieces']; MEM = {}
def take(k):
    if k not in MEM: MEM[k] = sf.read(io.BytesIO(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', H + '/' + LINES[k]['file'], '-ac', '1', '-ar', str(SR), '-f', 'wav', '-c:a', 'pcm_f32le', '-'], capture_output=True, check=True).stdout))[0]
    return MEM[k]
def when(p, s): return next(w['a'] for w in D['words'] if w['p'] == p['i'] and s in w['w'].lower())
def voice():
    o = np.zeros(N + SR); x = int(.012 * SR); LV = {}
    for p in P:
        a = take(p['take']); k = p['take']; s = np.abs(a); LV.setdefault(k, .16 / np.sqrt(np.mean(a[s > .12 * np.percentile(s, 99.9)] ** 2)))   # every take speaks equally loud
        i, n, j = round(p['at'] * SR), round(p['len'] * SR), round(p['src'] * SR); u = np.zeros(n + 2 * x); q = np.arange(j - x, j + n + x); m = (q >= 0) & (q < len(a)); u[m] = a[q[m]] * LV[k] * 10 ** (p.get('gain', 0) / 20)
        w = np.ones(len(u)); w[:2 * x] = np.sin(np.linspace(0, np.pi / 2, 2 * x)) ** 2; w[-2 * x:] = w[:2 * x][::-1]; a0 = max(0, i - x); o[a0:i + n + x] += (u * w)[a0 - (i - x):]
    o = o[:N]; o = filt(o, 'high', 80); g = np.minimum(1, (.13 / np.maximum(follow(o, .004, .09), 1e-4)) ** .40); o = o * g; o = peaking(o, 240, -1.2, .9); o = peaking(o, 3100, 2.0, .8); return deess(o, .034, 3., 5400)
def small():
    o = np.zeros((N, 2)); prev = None
    for p in P:
        t = p['at']; sc = p.get('scene') if 'of' not in p else None
        if p.get('mode') == 'green' and (prev is None or prev.get('mode') != 'green'): put(o, pan(whoosh(.34, 3), 0), t - .14, .10)
        if p.get('mode') != 'green' and prev is not None and prev.get('mode') == 'green': put(o, pan(whoosh(.28, 5, 300, 3600), 0), t - .12, .08)
        if sc == 'tell': [put(o, pan(bubble(5 + 4 * i), -.15 + .15 * i), when(p, w) - .08, .30) for i, w in enumerate(('make', 'bills', 'save'))]
        if sc == 'days':
            a, z = when(p, 'splits') - .05, when(p, 'days') + .05
            for d in range(27): put(o, pan(bubble(2 + d % 7 * 2 + d // 7 * 3), (d % 7 - 3) * .13), a + (z - a) * d / 27 + .03, .12 + .002 * d)
        if sc == 'coffee': put(o, pan(whoosh(.24, 9, 500, 3000), 0), t - .02, .05); put(o, pan(click(4), 0), when(p, 'coffee') + .02, .10)
        if sc == 'over': put(o, pan(soft(3), .2), when(p, 'saturday') + .10, .42)
        if sc == 'next': b = when(p, 'next') - .14; put(o, pan(whoosh(.22, 11, 500, 3200), .2), b + .04, .06); put(o, pan(ding(79), .2), b + .24, .10); put(o, pan(ding(84), .2), b + .33, .11)
        if sc == 'end': put(o, pan(whoosh(.36, 13), 0), t - .14, .08); put(o, pan(ding(77), 0), t + .34, .07); put(o, pan(ding(81), 0), t + .42, .07); put(o, pan(ding(84), 0), t + .50, .08)
        prev = p
    for s in D.get('stickers') or []: a = when(P[s['p']], s['w']) - .04 if 'w' in s else P[s['p']]['at'] + s['dt'] + .02; put(o, pan(bubble(2), 0), a, .34); put(o, pan(ding(88, .7), 0), a + .08, .06)
    for h in D.get('horn') or []: put(o, pan(horn(h.get('d', .42)), -.05), h['t'], h.get('g', .10))
    return room(o, .25, .10, 2, 7000)
CH = {'F': (29, (57, 60, 64, 67)), 'Dm': (38, (53, 57, 60, 64)), 'Bb': (34, (57, 60, 62, 65)), 'C': (36, (58, 62, 64, 67)), 'Am': (33, (55, 60, 64, 67))}
def music(t0, t1, bpm=88):   # four chords and an easy beat; the last chord rings under the end card
    B = 60 / bpm; o = np.zeros((N, 2)); dr = np.zeros((N, 2)); r = np.random.default_rng(3); bars = max(1, int(np.ceil((t1 - t0) / (4 * B)))); seq = ['F', 'Dm', 'Bb', 'C']; sw = lambda b: b + (.06 if abs(b * 2 % 2 - 1) < .01 else 0)
    for i in range(bars + 1):
        c = 'F' if i == bars else seq[i % 4]; root, v = CH[c]; b0 = 4 * i; last = i == bars
        for h, vel, d in ([(0, .8, 4.)] if last else [(0, .74, 1.45), (1.5, .44, 1.), (2.75, .40, 1.1)]):
            for k, m in enumerate(v): put(o, ep(m, d * B, vel), t0 + sw(b0 + h) * B + .010 * k + r.uniform(0, .004), .19)
        for h, d, m, g in ([(0, 3., root, 1.)] if last else [(0, 1.3, root, 1.), (1.5, .8, root + 12 if root < 34 else root + 7, .6), (2.5, 1.2, root, .8)]): put(o, bass(m, d * B, g), t0 + sw(b0 + h) * B, .27)
        put(o, pad(v[:3], 4 * B, .5), t0 + b0 * B, .22)
        if last: break
        for b in np.arange(0, 4, .5):
            if b in (0, 2.5): put(dr, kick(.95 if b == 0 else .7), t0 + (b0 + b) * B)
            if b in (1, 3): put(dr, rim(.55, i), t0 + (b0 + b) * B + .006)
            put(dr, shaker(.30 if b % 1 else .17, int(2 * b)), t0 + sw(b0 + b) * B)
    return filt(room(o, .9, .18, 4, 4600), 'low', 7500), room(dr, .3, .07, 5)
if __name__ == '__main__':
    t = np.arange(N) / SR; vo = voice(); sm = small(); a = next(p for p in P if 'plugin' in p.get('say', '') or p.get('music')); t0 = a['at'] - .02; t1 = D['words'][-1]['b'] + .04; bars = int(np.ceil((t1 - t0) * 88 / 240)); mu, dr = music(t0, t1 - .001, 240 * bars / (t1 - t0));   # the last chord falls right after the last word
    e = follow(vo, .012, .28); k = uniform_filter1d(np.clip(e / .09, 0, 1), int(.03 * SR))
    duck = lambda x, d: x * (10 ** (-d * k / 20))[:, None]; dip = lambda x, d: x - filt(x, 'band', [900, 5200], 1) * (1 - 10 ** (-d * k / 20))[:, None]
    mu = dip(duck(mu, 5.), 5.) * .30; dr = dip(duck(dr, 3.), 4.) * .10; sm = dip(duck(sm, 2.), 4.) * .9; vv = np.stack([vo, vo], 1) * 1.30; bed = filt(np.random.default_rng(7).standard_normal((N, 2)), 'band', [120, 3000]) * .0011
    w = np.ones(N); f = int(.45 * SR); w[-f:] = np.cos(np.linspace(0, np.pi / 2, f)) ** 2; mix = filt(mu + dr + sm + vv + bed, 'high', 28) * w[:, None]
    for _ in range(4): mix = limit(mix * 10 ** ((-14.0 - meter.integrated_loudness(mix)) / 20), .80)
    os.makedirs(os.path.dirname(sys.argv[1]) or '.', exist_ok=True); sf.write(sys.argv[1], mix, SR, subtype='PCM_24'); print('loudness', round(meter.integrated_loudness(mix), 2), 'peak dB', round(20 * np.log10(np.abs(mix).max()), 2), len(mix) / SR, 's')
    if len(sys.argv) > 2:
        os.makedirs(sys.argv[2], exist_ok=True)
        for n, x in (('music', mu + dr), ('small', sm), ('voice', vv)): sf.write(f'{sys.argv[2]}/{n}.wav', x * w[:, None], SR, subtype='PCM_24'); print(n, round(meter.integrated_loudness(x), 1), 'LUFS')
