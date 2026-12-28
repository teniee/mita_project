"""Is it gentle?  Loudness moment by moment, and the hardest onsets, compared with another film if one is given."""
import sys, numpy as np, soundfile as sf, subprocess, io
def read(p):
    if p.endswith('.wav'): return sf.read(p)[0]
    b = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', p, '-f', 'wav', '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s24le', '-'], capture_output=True).stdout; return sf.read(io.BytesIO(b))[0]
from scipy.signal import butter, sosfilt
for p in sys.argv[1:]:
    x = read(p); hp = sosfilt(butter(2, 60, 'high', fs=48000, output='sos'), x, axis=0); e = (hp ** 2).mean(1); f = 480; k = e[:len(e) // f * f].reshape(-1, f).mean(1); db = 10 * np.log10(k + 1e-9); m = np.convolve(k, np.ones(40) / 40, 'same'); M = 10 * np.log10(m + 1e-9); on = db[2:] - np.maximum(10 * np.log10(np.convolve(k, np.ones(15) / 15, 'full')[:len(k)] + 1e-9)[:-2], -60)
    b = np.fft.rfft(x.mean(1)); fr = np.fft.rfftfreq(len(x), 1 / 48000); P = np.abs(b) ** 2; bal = {n: round(10 * np.log10(P[(fr >= a) & (fr < c)].sum() / P[fr > 30].sum()), 1) for n, a, c in (('bass', 30, 150), ('low mid', 150, 600), ('mid', 600, 2000), ('presence', 2000, 6000), ('air', 6000, 16000))}
    print(p.split('/')[-1], '\n  momentary loudness: quietest 5%', M[(M > -60)][:].round(1).__class__ and np.percentile(M[M > -60], 5).round(1), ' median', np.median(M).round(1), ' loudest 5%', np.percentile(M, 95).round(1), '\n  jumps over 10 dB within 20 ms:', int((on > 10).sum()), ' over 14 dB:', int((on > 14).sum()), ' strongest', on.max().round(1), '\n  balance', bal)
