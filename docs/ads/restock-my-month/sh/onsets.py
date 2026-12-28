"""The hardest onsets and what causes them."""
import sys, os, numpy as np, soundfile as sf; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); import plan as P; D = H + '/out/snd/'; from scipy.signal import butter, sosfilt
def env(n): x = sosfilt(butter(2, 60, 'high', fs=48000, output='sos'), sf.read(D + n + '.wav')[0], axis=0); e = (x ** 2).mean(1); return e[:len(e) // 480 * 480].reshape(-1, 480).mean(1)
k = env('mix'); S = {n: env(n) for n in ('music', 'foley', 'melody', 'voice')}; db = 10 * np.log10(k + 1e-9); pre = 10 * np.log10(np.convolve(k, np.ones(15) / 15, 'full')[:len(k)] + 1e-9); on = np.zeros(len(k)); on[2:] = db[2:] - np.maximum(pre[:-2], -60); R = []; o = on.copy()
while len(R) < int(sys.argv[1]) and o.max() > 9: i = int(o.argmax()); R.append((i, o[i])); o[max(0, i - 12):i + 12] = 0
for i, v in sorted(R): s = {n: S[n][max(0, i - 1):i + 2].max() for n in S}; t = sum(s.values()); print(f'{i / 100:6.2f} s  beat {i / 100 / P.B:5.2f}  +{v:4.1f} dB  level {db[i]:6.1f}   ' + ' '.join(f'{n} {100 * q / t:3.0f}%' for n, q in s.items()))
