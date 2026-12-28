"""What does a speech recogniser understand?  Free listening, and a forced choice between right and near-miss sentences."""
import sys, glob, os, numpy as np, soundfile as sf; from scipy.signal import resample_poly; from pocketsphinx import Decoder
def pcm(a, sr): r = resample_poly(a, 16000, sr); r = np.concatenate([np.zeros(4000), r, np.zeros(4000)]); return (np.clip(r / np.abs(r).max() * .8, -1, 1) * 32767).astype(np.int16).tobytes()
SAY = dict(hello='restock my month with me', bills='bills first each one on its day', save='a little for future me', treats='little treats obviously', fun='fun fridays sunday groceries', big='big dinner on saturday', room='next saturday makes room', done='month restocked', cta='meeta plans it day by day try the plugin in chatgpt')
def wer(a, b):
    a, b = a.split(), b.split(); D = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p = D[:]; D[0] = i
        for j, y in enumerate(b, 1): D[j] = min(p[j] + 1, D[j - 1] + 1, p[j - 1] + (x != y))
    return D[-1]
if __name__ == '__main__':
    d = Decoder(samprate=16000, loglevel='FATAL'); [d.add_word(w, p, True) for w, p in (('meeta', 'M IY T AH'), ('chatgpt', 'CH AE T JH IY P IY T IY'), ('restock', 'R IY S T AA K'), ('restocked', 'R IY S T AA K T')) if d.lookup_word(w) is None]; print('missing', [w for s in SAY.values() for w in s.split() if d.lookup_word(w) is None])
    for n in sys.argv[1].split(','):
        e = 0; t = 0
        for k, s in SAY.items():
            a, sr = sf.read(f'{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/voice/try/{n}_{k}.wav'); d.start_utt(); d.process_raw(pcm(a, sr), full_utt=True); d.end_utt(); h = d.hyp().hypstr if d.hyp() else ''; q = wer(s, h); e += q; t += len(s.split()); print(n, k, q, '|', h)
        print('==', n, 'wrong words', e, 'of', t)
