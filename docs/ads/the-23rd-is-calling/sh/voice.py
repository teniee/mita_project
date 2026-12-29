"""the chosen takes -> voice/final/*.flac (48 kHz): pauses inside a line shortened, a little quicker where the film needs it, cleaned, all at one loudness
usage: voice.py [line ...]      takes: $MITA_TAKES (made with sh/takes.py, not stored here)"""
import sys, os, subprocess, numpy as np, soundfile as sf; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/../paycheck-vs-the-month/sh')
from mastering import peaking, follow, deess, meter; from scipy.signal import resample_poly, butter, sosfiltfilt; SR = 48000; TK = os.environ['MITA_TAKES']
# line: ([(take, from, to[, dB]), ...], tempo, loudness against the others in dB); pieces with a dB are first brought to one loudness, then raised or lowered by it
E = dict(b1=([('b1_2', 0, .56, -2), ('b1_2', 1.06, 1.80, -2), ('b1_2', 2.68, 3.76, -1), ('b1q_2', 0, 1.2, 3)], 1.05, .5), b2=([('b2_2', .28, 2.05)], 1, -.5), a1=([('a1_1', 0, 1.52)], 1, 0), b3=([('b3_0', 0, .8)], 1, 0), a2=([('a2_1', 0, 1.9)], 1.05, 0), b4=([('b4x_2', 0, 1.62)], 1, 1), a3=([('a3_1', 0, 2.3)], 1.06, 0),
         b5=([('b5_1', 0, .72), ('b5_1', 1.55, 3.55)], 1.03, 0), v1=([('v1_1', 0, 1.68), ('v1_1', 2.0, 3.5)], 1.02, 0), b6=([('b6_2', 0, .72), ('b6_2', 1.02, 2.8)], 1, 0), a4=([('a4_2', 0, 1.0)], 1, 0), b7=([('b7_0', 0, 1.1)], 1, 0), v2=([('v2x_2', 1.24, 3.66)], 1.08, 0), v3=([('v3x_4', 0, 1.74), ('v3x_4', 2.06, 2.92), ('v3x_4', 3.14, 4.5)], 1.03, 0))
def tempo(x, k): return x if k == 1 else np.frombuffer(subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', f'atempo={k}', '-f', 'f32le', '-'], input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout, np.float32).astype(np.float64)
def loud(y): e = np.sqrt(np.convolve(y * y, np.ones(1920) / 1920, 'same')); return np.sqrt(np.mean(y[e > .3 * e.max()] ** 2))
def make(n):
    P, k, db = E[n]; o = np.zeros(0)
    for t, a, b, *w in P:
        y, sr = sf.read(f'{TK}/{t}.flac'); y = resample_poly(y, SR, sr) if sr != SR else y; y = y[int(a * SR):int(b * SR)].copy(); y *= .1 * 10 ** (w[0] / 20) / loud(y) if w else 1; f = int(.012 * SR); y[:f] *= np.linspace(0, 1, f) if a > 0 else 1; y[-f:] *= np.linspace(1, 0, f); o = np.concatenate([o, y])
    x = tempo(o, k); x = sosfiltfilt(butter(3, 82, 'high', fs=SR, output='sos'), x); x = peaking(x, 240, -1.5, .9); x = peaking(x, 3200, 2.2, .8); x = peaking(x, 9500, 1.8, .7)
    e = np.sqrt(np.convolve(x * x, np.ones(1920) / 1920, 'same')); x = x * (.1 / np.sqrt(np.mean(x[e > .25 * e.max()] ** 2))); g = follow(x, .006, .09); x = x * np.minimum(1, (.13 / np.maximum(g, 1e-6)) ** .42); x = deess(x, .032, 3.2); e = np.sqrt(np.convolve(x * x, np.ones(1920) / 1920, 'same'))
    q = np.flatnonzero(e > .02 * e.max()); a = max(0, q[0] - int(.03 * SR)); x = x[a:q[-1] + int(.09 * SR)]; x[-int(.05 * SR):] *= np.linspace(1, 0, int(.05 * SR)); e = np.sqrt(np.convolve(x * x, np.ones(1920) / 1920, 'same'))
    x = x * (.1 / np.sqrt(np.mean(x[e > .3 * e.max()] ** 2))) * 10 ** (db / 20); m = np.abs(x).max(); x = x if m < .97 else x * .97 / m; sf.write(f'{H}/voice/final/{n}.flac', x, SR, subtype='PCM_16'); return len(x) / SR
if __name__ == '__main__': print('  '.join(f'{n} {make(n):.2f}' for n in (sys.argv[1:] or E)))
