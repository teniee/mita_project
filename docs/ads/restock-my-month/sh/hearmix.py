"""Does the recogniser still understand every line inside the finished mix?"""
import sys, os, numpy as np, soundfile as sf; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); from hear import *; import plan as P
SAY['plans'] = 'meeta plans it day by day'; SAY['cta'] = 'try the plugin in chatgpt'
d = Decoder(samprate=16000, loglevel='FATAL'); [d.add_word(w, p, True) for w, p in (('meeta', 'M IY T AH'), ('chatgpt', 'CH AE T JH IY P IY T IY'), ('restock', 'R IY S T AA K'), ('restocked', 'R IY S T AA K T')) if d.lookup_word(w) is None]
m, sr = sf.read(sys.argv[1]); m = m.mean(1); e = t = 0
for b, k, s in P.SAID:
    n = sf.info(f'{H}/voice/final/{k}.flac').frames; i = int(P.T(b) * sr); a = m[max(0, i - 4800):i + n + 4800]; d.start_utt(); d.process_raw(pcm(a, sr), full_utt=True); d.end_utt(); h = d.hyp().hypstr if d.hyp() else ''; q = wer(SAY[k], h); e += q; t += len(SAY[k].split()); print(f'{k:7s} {q} | {h}')
print('wrong words in the mix', e, 'of', t)
