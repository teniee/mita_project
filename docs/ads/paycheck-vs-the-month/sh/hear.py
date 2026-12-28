"""does a recogniser hear the right shout (fixed list) / the right sentence (free)"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, numpy as np, soundfile as sf; from scipy.signal import resample_poly; from pocketsphinx import Decoder
D = AD + "voice/final/"
G = {"payday": "payday", "paycheck": "paycheck", "versus": "versus", "month": "the month", "fight": "fight", "car": "car repair", "vet": "vet bill", "birthday": "birthday", "wedding": "wedding", "sale": "big sale", "concert": "concert", "takeout": "takeout", "day23": "day twenty three", "ko": "k. o.", "round2": "round two", "cleared": "month cleared"}
def dec(**k): return Decoder(samprate=16000, loglevel="FATAL", **k)
def pcm(a): r = resample_poly(a, 1, 3); r = np.concatenate([np.zeros(3200), r, np.zeros(3200)]); return (np.clip(r / np.abs(r).max() * .8, -1, 1) * 32767).astype(np.int16).tobytes()
d = dec(); words = [w for g in G.values() for w in g.split()]; print('missing words', [w for w in set(words) if d.lookup_word(w) is None])
jsgf = "#JSGF V1.0;\ngrammar g;\npublic <s> = " + " | ".join(G.values()) + ";\n"; open(D + '../g.gram', 'w').write(jsgf); g = dec(jsgf=D + '../g.gram', lm=None)
for k, w in G.items():
    a, _ = sf.read(D + f"a_{k}.wav"); g.start_utt(); g.process_raw(pcm(a), full_utt=True); g.end_utt(); h = g.hyp().hypstr if g.hyp() else ''; print(('ok ' if h == w else 'NO '), k, '->', h, round(len(a) / 48000, 2))
for k in ("beat", "plan", "rent", "dinner", "cta"):
    a, _ = sf.read(D + f"f_{k}.wav"); d.start_utt(); d.process_raw(pcm(a), full_utt=True); d.end_utt(); print(k, '|', d.hyp().hypstr if d.hyp() else '')
