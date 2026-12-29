"""when every word and every sound of a spoken line begins and ends (pocketsphinx, forced alignment)"""
import numpy as np, soundfile as sf; from scipy.signal import resample_poly; from pocketsphinx import Decoder
TEXT = dict(b1="hey it's you from the twenty third put the candle down", b2="we have eleven dollars left", b3="total", b4="we can't eat a candle", b5="ask mita for you it's still the first", b6="wait we have groceries", b7="it's in the plan",
  a1="eleven dollars a day", a2="but it's sandalwood", a3="okay okay what do i do", a4="and the candle", v1="mita lays out the whole month the twenty third too", v2="what does your twenty third look like", v3="try mita in chat g p t it's free no bank login")
_d = None
def dec(new=None):
    global _d
    if _d is None or new:
        _d = Decoder(samprate=16000, loglevel='FATAL', **(new or {}))
        for w, p in (('mita', 'M IY T AH'), ('sandalwood', 'S AE N D AH L W UH D'), ("it's", 'IH T S')):
            try: _d.add_word(w, p, True)
            except Exception: pass
    return _d
def align(y, sr, text, pad=.2):
    """-> [(word, t0, t1, [(phone, t0, t1)...])...]"""
    g = np.gcd(sr, 16000); a0 = resample_poly(y, 16000 // g, sr // g); err = None
    for cfg, k in (({}, 1.), ({}, .84), (dict(beam=1e-120, wbeam=1e-90, pbeam=1e-120), 1.), (dict(beam=1e-120, wbeam=1e-90, pbeam=1e-120), .84), ({}, .7), (dict(beam=1e-160, wbeam=1e-120, pbeam=1e-160), .7)):      # a high, whining voice is read more easily when it is played slower and lower
        try: a = a0 if k == 1 else resample_poly(a0, 100, int(100 * k)); return [(w, x * k, z * k, [(p, m * k, n * k) for p, m, n in P]) for w, x, z, P in one(dec(cfg), a, text, pad)]
        except (RuntimeError, TypeError) as e: err = e
    raise SystemExit(f'cannot align: {text} {err}')
def one(d, a, text, pad):
    a = np.concatenate([np.zeros(int(pad * 16000)), a, np.zeros(int(pad * 16000))]); a = a + np.random.default_rng(0).normal(0, 1e-4, len(a)); a = (a / np.abs(a).max() * 22000).astype(np.int16).tobytes()
    d.set_align_text(text); d.start_utt(); d.process_raw(a, full_utt=True); d.end_utt(); d.set_alignment(); d.start_utt(); d.process_raw(a, full_utt=True); d.end_utt(); R = []
    for w in d.get_alignment():
        if w.name in ('<s>', '</s>', '<sil>', '(NULL)', '[SPEECH]', '[NOISE]'): continue
        R.append((w.name.split('(')[0], w.start / 100 - pad, (w.start + w.duration) / 100 - pad, [(p.name, p.start / 100 - pad, (p.start + p.duration) / 100 - pad) for p in w]))
    return R
if __name__ == '__main__':
    import sys
    for n in sys.argv[1:]: y, sr = sf.read(f'take/{n}.flac'); print(n, round(len(y) / sr, 2), ' '.join(f'{w}[{a:.2f}-{b:.2f}]' for w, a, b, _ in align(y, sr, TEXT[n[:2]])))
