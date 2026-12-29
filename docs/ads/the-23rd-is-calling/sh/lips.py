"""how the mouth moves in every line -> film/say.js: from the sounds of the words (phones.py) and the loudness of the voice.  60 values a second.
d: length; w: words with their beginnings and ends; j: how far the jaw is open (0-100); r: round (+) or spread (-) lips; e: loudness"""
import sys, os, json, numpy as np, soundfile as sf; from scipy.ndimage import gaussian_filter1d
JAW = dict(AA=1., AE=1., AH=.66, AO=.88, AW=(.95, .42), AY=(1., .45), EH=.72, ER=.42, EY=(.66, .40), IH=.46, IY=.34, OW=(.74, .36), OY=(.8, .4), UH=.42, UW=.27, M=0, B=0, P=0, F=.10, V=.12, TH=.24, DH=.26, T=.24, D=.26, N=.28, L=.34, S=.16, Z=.18, SH=.2, ZH=.2, CH=.2, JH=.22, K=.34, G=.34, NG=.34, HH=.42, R=.32, W=.18, Y=.3)
LIP = dict(AA=0, AE=-.10, AO=.55, AW=(-.05, .7), AY=(0, -.25), EH=-.12, ER=.3, EY=(-.2, -.4), IH=-.2, IY=-.5, OW=(.55, .85), OY=(.7, -.2), UH=.5, UW=.9, SH=.55, ZH=.5, CH=.5, JH=.5, R=.4, W=1., S=-.2, Z=-.2, F=-.05, V=-.05, Y=-.4)
FPS = 60
def make(H, names, align, TEXT):
    O = {}
    for n in names:
        y, sr = sf.read(f'{H}/voice/final/{n}.flac'); N = int(np.ceil(len(y) / sr * FPS)) + 1; tt = np.arange(N) / FPS; A = align(y, sr, TEXT[n]); K, shut = [], []
        e = np.sqrt(np.convolve(y * y, np.ones(1440) / 1440, 'same')); e = np.interp(tt, np.arange(len(e)) / sr, e); e = e / np.percentile(e, 96); env = np.clip(e, 0, 1.15)
        for w, a, b, P in A:
            for p, x, z in P:
                p = p.rstrip('012'); j, l = JAW.get(p, .2), LIP.get(p, 0); j = j if isinstance(j, tuple) else (j, j); l = l if isinstance(l, tuple) else (l, l); K += [(x + .3 * (z - x), j[0], l[0]), (x + .75 * (z - x), j[1], l[1])]
                if p in ('M', 'B', 'P'): shut.append((x, z))
        T = np.array([k[0] for k in K]); J = np.interp(tt + .035, T, [k[1] for k in K], 0, 0); L = np.interp(tt + .035, T, [k[2] for k in K], 0, 0); J = gaussian_filter1d(J, 1.35); L = gaussian_filter1d(L, 2.4)      # the mouth is a little ahead of the sound
        talk = gaussian_filter1d((env > .07).astype(float), 1.6); J = J * talk * np.clip(.42 + .72 * env ** .7, 0, 1.12)
        for x, z in shut: c, h = (x + z) / 2 - .03, max(.028, (z - x) / 2); J *= 1 - np.exp(-((tt - c) / (h * .9)) ** 4)      # the lips really meet
        s = gaussian_filter1d(env, 5); O[n] = dict(d=round(len(y) / sr, 3), w=[[w, round(max(0, a), 3), round(b, 3)] for w, a, b, _ in A], j=[int(round(100 * v)) for v in np.clip(J, 0, 1.15)], r=[int(round(100 * v)) for v in np.clip(L * talk, -.6, 1)], e=[int(round(100 * v)) for v in s])
    open(H + '/film/say.js', 'w').write('/* made by sh/lips.py */\nconst SAY = ' + json.dumps(O, separators=(',', ':')) + ';\n')
    print('  '.join(f"{n} {v['d']}" for n, v in O.items())); print('sum', round(sum(v['d'] for v in O.values()), 2))
if __name__ == '__main__': H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); from phones import align, TEXT; make(H, ('b1', 'b2', 'a1', 'b3', 'a2', 'b4', 'a3', 'b5', 'v1', 'b6', 'a4', 'b7', 'v2', 'v3'), align, TEXT)
