"""words.py take...   when is each word said?  Forced alignment of the known text -> takes/<take>.words.json"""
import json, os, re, subprocess, sys, io, numpy as np, soundfile as sf; from scipy.signal import resample_poly; from pocketsphinx import Decoder
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); LINES = json.load(open(H + '/script/lines.json'))
EXTRA = (('mita', 'M IY T AH'), ('chatgpt', 'CH AE T JH IY P IY T IY'), ('plugins', 'P L AH G IH N Z'), ('plugin', 'P L AH G IH N'), ('takeout', 'T EY K AW T'), ('gonna', 'G AH N AH'), ('wanna', 'W AA N AH'), ('eh', 'EH'), ('ey', 'EY'))
def sound(p, sr=16000): return sf.read(io.BytesIO(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', p, '-ac', '1', '-ar', str(sr), '-f', 'wav', '-c:a', 'pcm_f32le', '-'], capture_output=True, check=True).stdout))[0]
def align(path, text, a0=0, a1=None):   # a0, a1: the part of the take in which these words are said
    say = re.sub(r"[^a-z' ]+", ' ', text.lower().replace('’', "'")).split(); d = Decoder(samprate=16000, loglevel='FATAL', beam=1e-80, wbeam=1e-60, pbeam=1e-80)
    [d.add_word(w, p, True) for w, p in EXTRA if d.lookup_word(w) is None]; miss = [w for w in say if d.lookup_word(w) is None]; assert not miss, ('not in the dictionary', miss)
    a = sound(path); n = 3200; a = a[round(a0 * 16000):None if a1 is None else round(a1 * 16000)]; a = np.concatenate([np.zeros(n), a, np.zeros(n)]); raw = (np.clip(a / np.abs(a).max() * .8, -1, 1) * 32767).astype(np.int16).tobytes()
    d.set_align_text(' '.join(say)); d.start_utt(); d.process_raw(raw, full_utt=True); d.end_utt(); d.set_alignment(); d.start_utt(); d.process_raw(raw, full_utt=True); d.end_utt()
    W = [[round(a0 + max(0, w.start / 100 - .2), 3), round(a0 + (w.start + w.duration) / 100 - .2, 3)] for w in d.get_alignment() if not w.name.startswith('<')]; T = text.split(); assert len(W) == len(T), (len(W), len(T), say); return [[t, *w] for t, w in zip(T, W)]
if __name__ == '__main__':
    os.makedirs(H + '/takes', exist_ok=True)
    for k in sys.argv[1:]:
        L = LINES[k]; f = f'{H}/{L["file"]}'; K = L.get('known', []); W = [list(x) for x in K] + align(f, ' '.join(L['text'].split()[len(K):]), *L.get('part', (0, None)));   # known: first words with their times by hand
        json.dump(W, open(f'{H}/takes/{k}.words.json', 'w')); print(k, ' '.join(f'{t}@{a:.2f}' for t, a, b in W))
