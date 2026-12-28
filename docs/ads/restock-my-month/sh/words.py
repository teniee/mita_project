"""When is each word said?  Forced alignment of every line -> film/words.js"""
import json, os, sys, numpy as np, soundfile as sf; from scipy.signal import resample_poly; from pocketsphinx import Decoder
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); import plan as P
SAY = dict(hello='restock my month with me', bills='bills first each one on its day', save='a little for future me', treats='little treats obviously', fun='fun fridays sunday groceries', big='big dinner on saturday', room='next saturday makes room', done='month restocked', plans='meeta plans it day by day', cta='try the plugin in chatgpt')
d = Decoder(samprate=16000, loglevel='FATAL'); [d.add_word(w, p, True) for w, p in (('meeta', 'M IY T AH'), ('chatgpt', 'CH AE T JH IY P IY T IY'), ('restock', 'R IY S T AA K'), ('restocked', 'R IY S T AA K T')) if d.lookup_word(w) is None]; out = {}
for b, k, s in P.SAID:
    a, _ = sf.read(f'{H}/voice/final/{k}.flac'); n = 3200; r = np.concatenate([np.zeros(n), resample_poly(a, 1, 3), np.zeros(n)]); raw = (np.clip(r / np.abs(r).max() * .8, -1, 1) * 32767).astype(np.int16).tobytes()
    d.set_align_text(SAY[k]); d.start_utt(); d.process_raw(raw, full_utt=True); d.end_utt(); d.set_alignment(); d.start_utt(); d.process_raw(raw, full_utt=True); d.end_utt()
    W = [[round(max(0, w.start / 100 - .2), 3), round((w.start + w.duration) / 100 - .2, 3)] for w in d.get_alignment() if not w.name.startswith('<')]; T = s.split(); assert len(W) == len(T), (k, len(W), len(T)); out[k] = dict(beat=b, text=T, at=W, len=round(len(a) / 48000, 3)); print(k, ' '.join(f'{t}@{w[0]}' for t, w in zip(T, W)))
os.makedirs(H + '/film', exist_ok=True); open(H + '/film/words.js', 'w').write('const WORDS = ' + json.dumps(out) + ';\n')
