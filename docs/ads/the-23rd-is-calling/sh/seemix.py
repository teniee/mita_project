"""a picture of the mix: spectrogram, loudness over time of voice, music and effects, beats and events"""
import sys, re, json, numpy as np, soundfile as sf; from PIL import Image, ImageDraw; from scipy.signal import stft
import os; D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; mix, sr = sf.read(sys.argv[1]); parts = {k: sf.read(f'{sys.argv[2]}/{k}.wav')[0] for k in ('voice', 'music', 'effects')}; TL = json.loads(re.search(r'\{.*\}', open(D + 'film/tl.js').read(), re.S).group(0))
W, H = 2000, 420; f, t, z = stft(mix.mean(1), sr, nperseg=2048, noverlap=1536); p = 20 * np.log10(np.abs(z) + 1e-7); fr = np.geomspace(50, 16000, H)[::-1]; col = np.linspace(0, p.shape[1] - 1, W).astype(int); row = np.searchsorted(f, fr).clip(0, len(f) - 1); im = ((p[row][:, col] + 95) / 75).clip(0, 1); rgb = np.stack([im ** .8 * 255, im ** 1.6 * 230, 90 * (1 - im) * im * 4 + 40 * im], 2).astype(np.uint8)
C = Image.new('RGB', (W, H + 330), 'white'); C.paste(Image.fromarray(rgb), (0, 0)); d = ImageDraw.Draw(C); dur = len(mix) / sr; X = lambda s: s / dur * W
for b in range(round(TL['dur'] * 2) + 1): d.line([X(b / 2), H, X(b / 2), H + 330], fill='#ddd' if b % 4 else '#999'); b % 4 == 0 and d.text((X(b / 2) + 2, H + 2), str(b), fill='black')
def lev(x, w=.1): n = int(w * sr); q = (x ** 2).mean(1); q = np.convolve(q, np.ones(n) / n, 'same')[::480]; return 10 * np.log10(q + 1e-9)
for k, c in (('music', '#14B8A6'), ('effects', '#F44336'), ('voice', '#193C57')):
    y = lev(parts[k]); pts = [(X(i / 100), H + 330 - (max(-60, v) + 60) * 330 / 55) for i, v in enumerate(y)]; d.line(pts, fill=c, width=2)
for v in (-50, -40, -30, -20, -10): y = H + 330 - (v + 60) * 6; d.line([0, y, W, y], fill='#eee'); d.text((2, y - 11), str(v), fill='#888')
[(d.line([X(q), H - 60, X(q), H], fill='#ff3'), d.text((X(q) + 3, H - 58 + 11 * (i % 4)), n, fill='#ff3')) for i, (n, q) in enumerate(TL['cut'].items())]; C.save(sys.argv[3], quality=88); q = lev(mix, .4); print('loudest 0.4 s at', round(np.argmax(q) / 100, 2), 's', round(q.max(), 1), 'dB; steps of more than 9 dB within 50 ms:', [round(i / 100, 2) for i in range(5, len(q)) if q[i] - q[i - 5] > 9][:10])
