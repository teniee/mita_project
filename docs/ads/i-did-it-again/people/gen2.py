"""second pass at full size: <name>_<seed>[@text][/start noise][+tag][:first-last,first-last latent frames] ... -> doubled, refined -> out/<name>_<seed>.s2<tag>.npz (then dec.py)
the sound of the first pass stays as it is, the picture is refined to it"""
import sys, time, os, re, numpy as np
import ltx
jobs = []; ups = {}; HEAD = [int(q) for q in os.environ.get('HEAD', '3,4,5').split(',')]   # the rest of the beginning is only calculated when it is asked for
for j in sys.argv[1:]:
    job, text, s0, tag, r = re.fullmatch(r'([a-z0-9_]+_[0-9]+)(?:@([a-z0-9_]+))?(?:/([0-9.]+))?(?:[+]([a-z0-9]+))?(?::([0-9,-]+))?', j).groups(); name, seed = job.rsplit('_', 1); z = np.load(f'out/{job}.s1.npz'); t = time.time()
    if job not in ups: ups[job] = ltx.upscale(z['v'], tuple(int(x) for x in z['shape']))
    up, shape = ups[job]; fix = dict(afix=np.ones(shape[3], bool), aclean=z['a']); sel = None if not r else sorted({f for q in r.split(',') for f in range(int(q.split('-')[0]), int(q.split('-')[-1]) + 1)}); assert sel is None or 0 <= sel[0] and sel[-1] < shape[0]
    if 'head' in z and '.s2' in str(z['src']):   # a few sharp frames of the earlier take stay in view: the face and the light are copied from there
        zs = np.load(f"out/{z['src']}.npz"); f0 = int(z['f0']); assert f0 % 8 == 0 and tuple(zs['shape'][1:3]) == shape[1:3]; n = shape[1] * shape[2]; done = set(zs['sel'].tolist()) or set(range(int(zs['shape'][0]))); sv = zs['v'].reshape(-1, n, 128)
        vf = np.zeros((shape[0], n), bool); vc = np.zeros((shape[0], n, 128), np.float32)
        for q in HEAD: assert q < int(z['head']) and q + f0 // 8 in done, (q, sorted(done)); vf[q] = True; vc[q] = sv[q + f0 // 8]
        fix.update(vfix=vf.reshape(-1), vclean=vc.reshape(-1, 128)); sel = sorted(set(sel) | set(HEAD)) if sel else sorted(set(range(int(z['head']), shape[0])) | set(HEAD))
    S = [s for s in ltx.S2 if s <= float(s0 or 1) + .001]; o = f'out/{job}.s2{tag or ""}.npz'; assert not os.path.exists(o), o
    print(f'{job}: doubled in {time.time()-t:.0f} s, {shape}, frames {len(sel) if sel else shape[0]}, text {text or name}, steps {S}', flush=True); jobs.append((job, text or name, seed, shape, up, z['a'], sel, fix, S, o))
ltx._c.clear(); net = ltx.Net(keep_gb=float(os.environ.get('KEEP', 1)))
for job, text, seed, shape, up, a, sel, fix, S, o in jobs:
    t = time.time(); ltx.sample(net, ltx.text(text), shape, S, int(seed) + 1000, xv=up, xa=a, sel=sel, log=lambda x: print(x, flush=True), save=o, **fix); print(f'{o}: {time.time()-t:.0f} s', flush=True)
