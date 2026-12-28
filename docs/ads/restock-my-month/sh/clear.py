"""How far does the voice stand above everything else, phrase by phrase (dB), in the whole band and in 1-4 kHz?"""
import sys, os, numpy as np, soundfile as sf; from scipy.signal import butter, sosfiltfilt
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); import plan as P; D = H + '/out/snd/'; SR = 48000
L = {n: sf.read(D + n + '.wav')[0].mean(1) for n in ('voice', 'music', 'foley', 'melody')}; rest = L['music'] + L['foley'] + L['melody']; bp = lambda x, a, b: sosfiltfilt(butter(3, [a, b], 'band', fs=SR, output='sos'), x)
db = lambda x: 10 * np.log10(np.mean(x ** 2) + 1e-12); vb, rb = bp(L['voice'], 1000, 4000), bp(rest, 1000, 4000); vl, rl = bp(L['voice'], 200, 7000), bp(rest, 200, 7000)
for b, k, s in P.SAID:
    n = sf.info(f'{H}/voice/final/{k}.flac').frames; i = int(P.T(b) * SR); q = slice(i, i + n); w = np.convolve(np.abs(L['voice'][q]), np.ones(960) / 960, 'same') > .02; print(f'{k:7s} all {db(vl[q][w]) - db(rl[q][w]):5.1f}   1-4k {db(vb[q][w]) - db(rb[q][w]):5.1f}   ' + '  '.join(f'{m} {db(bp(L["voice"][q], 1000, 4000)[w]) - db(bp(L[m][q], 1000, 4000)[w]):5.1f}' for m in ('music', 'foley', 'melody')))
