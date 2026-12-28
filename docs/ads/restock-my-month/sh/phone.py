"""What is left on a phone's small speaker (nothing below ~450 Hz)?  Loudness of every layer there, in speech and between speech."""
import sys, os, numpy as np, soundfile as sf; from scipy.signal import butter, sosfiltfilt
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); import plan as P; D = H + '/out/snd/'; SR = 48000; hp = butter(4, 450, 'high', fs=SR, output='sos')
L = {n: sf.read(D + n + '.wav')[0] for n in ('voice', 'music', 'melody', 'foley')}; N = len(L['voice']); sp = np.zeros(N, bool)
for b, k, s in P.SAID: i = int(P.T(b) * SR); sp[i:i + sf.info(f'{H}/voice/final/{k}.flac').frames] = True
db = lambda x: 10 * np.log10(np.mean(x ** 2) + 1e-12)
for n, x in L.items(): y = sosfiltfilt(hp, x, axis=0); print(f'{n:7s} full {db(x[sp]):6.1f} / {db(x[~sp]):6.1f}   phone {db(y[sp]):6.1f} / {db(y[~sp]):6.1f}   (in speech / between)')
m = L['music']; f = np.fft.rfftfreq(SR * 4, 1 / SR); S = np.mean([np.abs(np.fft.rfft(m[i:i + SR * 4, 0] * np.hanning(SR * 4))) ** 2 for i in range(0, N - SR * 4, SR * 2)], 0); print('music by octave', {int(a): round(10 * np.log10(S[(f >= a) & (f < 2 * a)].sum() / S.sum()), 1) for a in (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000)})
