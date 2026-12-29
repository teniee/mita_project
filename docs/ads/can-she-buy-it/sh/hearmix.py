"""does a recogniser still understand every line inside the finished mix?  alone | in the mix"""
import re, sys, json, numpy as np, soundfile as sf; from scipy.signal import resample_poly; from pocketsphinx import Decoder
import os; D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; V = json.loads(re.search(r'\{.*\}', open(D + 'film/tl.js').read(), re.S).group(0))['vo']; m, sr = sf.read(sys.argv[1]); m = m.mean(1); d = Decoder(samprate=16000, loglevel='FATAL')
def ear(a): a = np.concatenate([np.zeros(4000), a, np.zeros(5000)]); a = (a / np.abs(a).max() * 20000).astype(np.int16); d.start_utt(); d.process_raw(a.tobytes(), full_utt=True); d.end_utt(); return d.hyp().hypstr if d.hyp() else '-'
for k, t in V.items():
    a, s = sf.read(next(p for p in (f'{D}voice/final/{k}.{e}' for e in ('wav', 'flac')) if os.path.exists(p))); i, j = int((t - .06) * sr), int((t + len(a) / s + .10) * sr); print(f'{k:9} {ear(resample_poly(a, 2, 3))} | {ear(resample_poly(m[max(0, i):j], 1, 3))}')
