"""cuts.py   listens to both sides of every cut: is a sound doubled, chopped or missing?"""
import json, subprocess, io, os, numpy as np, soundfile as sf
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; D = json.load(open(S + 'out/timeline.json')); L = json.load(open(S + 'script/lines.json')); P = D['pieces']; M = {}; SR = 16000; bad = 0
def take(k):
    if k not in M: M[k] = np.pad(sf.read(io.BytesIO(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', S + L[k]['file'], '-ac', '1', '-ar', str(SR), '-f', 'wav', '-c:a', 'pcm_f32le', '-'], capture_output=True, check=True).stdout))[0], (SR, SR))
    return M[k]
def lev(k, a, b, h=.02): x = take(k); return [20 * np.log10(np.sqrt(np.mean(x[int((t + 1) * SR):int((t + 1 + h) * SR)] ** 2)) + 1e-6) for t in np.arange(a, b - 1e-6, h)]
for i, p in enumerate(P):
    a, b = p['s0'] / 24, (p['s0'] + p['n']) / 24; s, e = lev(p['take'], a, a + .06), lev(p['take'], b - .06, b); q = P[i + 1] if i + 1 < len(P) else None; note = ''
    if max(s) > -38 and i: note += ' BEGINS IN A SOUND'
    if max(e) > -38: note += ' ENDS IN A SOUND'
    if q and q['take'] == p['take'] and q['s0'] < p['s0'] + p['n']: note += f" DOUBLED {(p['s0'] + p['n'] - q['s0']) / 24:.2f} s"
    bad += bool(note); print(f"{i:2} {p['take']:9} {a:6.3f} to {b:6.3f}  first {[round(v) for v in s]} last {[round(v) for v in e]}{note}")
print('cuts to look at:', bad)
