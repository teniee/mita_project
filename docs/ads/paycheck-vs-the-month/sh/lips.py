"""phone timings of the friend's lines -> mouth shapes.  writes voice/final/lips.json {line: [[t0,t1,phone]...], words: ...}"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import json, numpy as np, soundfile as sf; from scipy.signal import resample_poly; from pocketsphinx import Decoder
D = AD + "voice/final/"; T = {"beat": "nobody beats a whole month but anyone can beat one day", "plan": "bills and savings first then a plan for every day", "rent": "rent already set aside", "dinner": "big dinner next saturday covers it", "cta": "control your money daily try the meeta plugin in chatgpt"}
d = Decoder(samprate=16000, loglevel="FATAL"); d.add_word("meeta", "M IY T AH", False); d.add_word("chatgpt", "CH AE T JH IY P IY T IY", True); out = {}
for k, s in T.items():
    a, _ = sf.read(D + f"f_{k}.wav"); P = 3200; r = np.concatenate([np.zeros(P), resample_poly(a, 1, 3), np.zeros(P)]); raw = (np.clip(r / np.abs(r).max() * .8, -1, 1) * 32767).astype(np.int16).tobytes()
    d.set_align_text(s); d.start_utt(); d.process_raw(raw, full_utt=True); d.end_utt(); d.set_alignment(); d.start_utt(); d.process_raw(raw, full_utt=True); d.end_utt()
    W, H = [], []; off = P / 16000
    for w in d.get_alignment():
        t0, t1 = w.start / 100 - off, (w.start + w.duration) / 100 - off
        if not w.name.startswith('<') : W.append([round(max(0, t0), 3), round(t1, 3), w.name])
        for p in w: H.append([round(max(0, p.start / 100 - off), 3), round((p.start + p.duration) / 100 - off, 3), p.name])
    out[k] = dict(len=round(len(a) / 48000, 3), words=W, phones=H); print(k, out[k]['len'], ' '.join(f"{w[2]}@{w[0]}-{w[1]}" for w in W))
json.dump(out, open(D + 'lips.json', 'w'))
