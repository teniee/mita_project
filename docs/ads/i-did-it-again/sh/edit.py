"""edit.py [script/edit.json]   turns the list of pieces (which words of which take) into the timeline -> film/data.js, out/timeline.json"""
import json, os, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); E = json.load(open(sys.argv[1] if len(sys.argv) > 1 else H + '/script/edit.json')); fps = E['fps']; W = {}; P = []; words = []; f = 0
def where(w, say):   # the words of this piece in the take
    T = say.split(); L = [x[0] for x in w]; hit = [i for i in range(len(L) - len(T) + 1) if L[i:i + len(T)] == T]; assert len(hit) == 1, (say, hit); return hit[0], hit[0] + len(T) - 1
for i, p in enumerate(E['pieces']):
    k = p['take']; w = W.setdefault(k, json.load(open(f'{H}/takes/{k}.words.json')) if os.path.exists(f'{H}/takes/{k}.words.json') else []); a, b = where(w, p['say']) if 'say' in p else (0, len(w) - 1)
    t0 = p['t0'] if 't0' in p else w[a][1] - p.get('lead', .07); t1 = p['t1'] if 't1' in p else w[b][2] + p.get('tail', .10); s0 = round(t0 * fps); n = max(1, round((t1 - t0) * fps))
    q = dict(p, i=i, f0=f, n=n, s0=s0, at=round(f / fps, 4), src=round(s0 / fps, 4), len=round(n / fps, 4)); P.append(q)
    if w and p.get('talk', 1): words += [dict(w=t, a=round(f / fps + x - s0 / fps, 3), b=round(f / fps + y - s0 / fps, 3), p=i, k=k, j=j) for j, (t, x, y) in enumerate(w) if a <= j <= b]
    f += n
D = dict(fps=fps, frames=f, len=round(f / fps, 4), pieces=P, words=words, cells=json.load(open(H + '/film/cells.json')), src=E.get('src', {}), hook=E.get('hook'), stickers=E.get('stickers', []), notes=E.get('notes', []), label=E.get('label', ''))
open(H + '/film/data.js', 'w').write('const D = ' + json.dumps(D) + ';\n'); os.makedirs(H + '/out', exist_ok=True); json.dump(D, open(H + '/out/timeline.json', 'w')); print(f, 'frames', D['len'], 's')
for q in P: print(f"{q['at']:6.2f} {q['len']:5.2f}  {q['take']:4} {q.get('mode', 'full'):6}", ' '.join(w['w'] for w in words if w['p'] == q['i']))
miss = []
for q in P:   # every picture the film will ask for
    k = (D['src'].get(q['take']) or {}).get('warp')
    for f0 in range(q['s0'], q['s0'] + q['n']):
        g = round(k[1] + max(0, f0 - k[0]) * (k[2] - k[1]) / (k[2] - k[0])) if k and f0 < k[2] else f0; miss += [x for x in [f"frames/{q['take']}/{g + 1:05d}.jpg"] + ([f"frames/{q['take']}_a/{g + 1:05d}.png"] if q.get('mode') == 'green' else []) if not os.path.exists(f'{H}/{x}')]
if miss: print('MISSING PICTURES:', len(miss), miss[:6])
