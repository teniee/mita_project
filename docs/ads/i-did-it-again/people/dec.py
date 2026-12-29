"""latents -> film without loss (.mkv) and sound: dec.py out/<x>.npz[:first-last] ...
of a partly refined take only the longest refined stretch, the rest stays black; another stretch on request, it goes to out/<x>_<first-last>.mkv"""
import sys, time, numpy as np
import ltx
for p in sys.argv[1:]:
    p, _, only = p.partition(':'); z = np.load(p); sh = tuple(int(x) for x in z['shape']); sel = z['sel'].astype(int).tolist() if 'sel' in z else []; keep = None
    if sel:
        runs = []
        for f in sel:
            if runs and runs[-1][1] == f - 1: runs[-1][1] = f
            else: runs.append([f, f])
        r = max(runs, key=lambda r: r[1] - r[0]); keep = None if r == [0, sh[0] - 1] or (r[0] == 0 and sh[0] <= 22) else tuple(r)
    if only: keep = tuple(int(q) for q in only.split('-'))
    t = time.time(); fr = ltx.frames(z['v'], sh, keep); t1 = time.time(); w = ltx.wave(z['a']); ltx.write(p[:-4] + ('_' + only if only else '') + '.mkv', fr, w, crf=0); print(f'{p}: picture {t1-t:.0f} s, sound {time.time()-t1:.0f} s, {fr.shape}, latent frames {keep or "all"}', flush=True)
