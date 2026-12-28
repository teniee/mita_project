"""Builds the scene, writes every movement as keyframes and renders frames.
usage: film.py -- width,height,samples first last step outdir [exr]"""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bpy
bpy.ops.wm.read_factory_settings(use_empty=True); import numpy as np; from kit import *; from tray import *; import things as TH_; import plan as P
from math import exp, cos, sin, pi
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'; F = lambda t: t * P.FPS + 1   # frame 1 is t = 0

def pop(x):  # 0..1 with a soft overshoot
    x = max(0., min(1., x)); return 1 + 2.1 * (x - 1) ** 3 + 1.1 * (x - 1) ** 2
def key(o, f, loc=None, sc=None, rot=None):
    if loc is not None: o.location = loc; o.keyframe_insert('location', frame=f)
    if sc is not None: o.scale = sc; o.keyframe_insert('scale', frame=f)
    if rot is not None: o.rotation_euler = rot; o.keyframe_insert('rotation_euler', frame=f)
def settle(t, soft):  # what a landing does to the shape: flatter and wider, then back
    if t < 0: return 1., 1., 0.
    e = exp(-9.5 * t) * cos(24 * t); hop = .05 * abs(sin(pi * t / .15)) * exp(-9 * t) if soft < .09 and t < .3 else 0.; return 1 - soft * 1.25 * e, 1 + soft * .55 * e, hop
def hop(t):  # the ripple at the end
    if t < 0 or t > .9: return 0., 1., 1.
    if t < .30: u = t / .30; return .27 * 4 * u * (1 - u), 1 + .05 * sin(pi * u), 1 - .025 * sin(pi * u)
    a, b, _ = settle(t - .30, .10); return 0., a, b
def lands(o, x, y, s, land, soft, z0=0., high=.86, lead=P.LEAD, spin=.35, ripple=None, grow=.30):
    """Pop up above the place, wait a moment, come down, settle; later take part in the ripple."""
    t1 = P.T(land); a = t1 - lead; fall = .27; f0, f1 = int(F(a)), int(F(t1 + .75)) + 1; key(o, f0 - 1, (x, y, z0 + high), (0, 0, 0), (0, 0, spin)); o.hide_render = True; o.keyframe_insert('hide_render', frame=1); o.hide_render = False; o.keyframe_insert('hide_render', frame=max(2, f0))
    for f in range(f0, f1 + 1):
        t = (f - 1) / P.FPS; k = pop((t - a) / grow); u = max(0., min(1., (t - (t1 - fall)) / fall)); z = high * (1 - u ** 2.1) + .05 * sin(5 * (t - a)) * (1 - u); sz, sx, h = settle(t - t1, soft); st = 1 + .07 * sin(pi * u) * (t < t1)
        key(o, f, (x, y, z0 + z * (t < t1) + h), (s * k * sx * (2 - st), s * k * sx * (2 - st), s * k * sz * st), (0, 0, spin * (1 - P.ss((t - a) / (lead - .04)))))
    if ripple is not None:
        for f in range(int(F(ripple)), int(F(ripple + .95)) + 1): h, sz, sx = hop((f - 1) / P.FPS - ripple); key(o, f, (x, y, z0 + h), (s * sx, s * sx, s * sz))

def build():
    S = P_scene; tray, div, lid, l27 = build_tray(HERE + '/fonts'); table(); g, d = lights(); objs = {'tray': tray, 'lid': lid}
    for k, o in enumerate(g):   # leaves in the sun, moving a little
        p = Vector((-3.0 + 1.55 * k, 3.7 - .7 * (k % 2), 0)); o.location = p + d * (3.6 / d.z); r = 2.3 + .5 * k
        away = ((-.5, 0), (-1.3, .5), (.2, 2.9), (1.35, .5), (.6, 0))[k]   # the wind takes them aside when the lid closes
        for f in range(1, P.FRAMES + 12, 2): t = f / P.FPS; u = P.ss((t / P.B - 38.4) / 4.2); key(o, f, tuple(p + d * (3.6 / d.z) + Vector((*away, 0)) * u), rot=(0, 0, r + .05 * sin(.9 * t + k) + .025 * sin(2.1 * t + 2 * k)))
    R = P.T(P.RIPPLE); rip = lambda day: R + P.WAVE * (1.6 * ((day - 1) // 7) + (day - 1) % 7)
    for n, a, day, (x, y), s, land, soft, snd in P.ITEMS: o = getattr(TH_, n)(*a); c = cell(day); lands(o, c[0] + x, c[1] + y, s, land, soft, ripple=rip(day)); objs[f'{n}{day}'] = o
    # the big dinner
    o = TH_.sushi(); q = P.SUSHI; c = cell(20); X, Y = c[0] + q['place'][0], c[1]; t0, tt, t1 = P.T(q['come']), P.T(q['touch']), P.T(q['land']); RIM = .285; o.hide_render = True; o.keyframe_insert('hide_render', frame=1); o.hide_render = False; o.keyframe_insert('hide_render', frame=int(F(t0)))
    for f in range(int(F(t0)), int(F(t1 + .9)) + 1):
        t = (f - 1) / P.FPS; k = pop((t - t0) / .36); w = P.sm((t - (tt - .34)) / .34); z = 1.25 + .05 * sin(4 * (t - t0)); r = [0., 0., .22 * (1 - P.ss((t - t0) / .8))]; dx = .13 * (1 - P.ss((t - P.T(P.SUSHI['slide'][0])) / .5)); z = z * (1 - w ** 1.6) + RIM * w ** 1.6
        if t >= tt: e = t - tt; z = RIM + .035 * abs(sin(pi * e / .2)) * exp(-7 * e); r[1] = .05 * exp(-3.2 * e) * sin(15 * e); r[0] = .02 * exp(-3 * e) * sin(12 * e + 1)
        u = P.ss((t - (t1 - .24)) / .24) if t > t1 - .24 else 0.; z = z * (1 - u); sz, sx, h = settle(t - t1, .08); key(o, f, (X - dx * .0, Y, z + h), (k * sx, k * sx, k * sz), r)
    for f in range(int(F(rip(20))), int(F(rip(20) + .95)) + 1): h, sz, sx = hop((f - 1) / P.FPS - rip(20)); key(o, f, (X, Y, h), (sx, sx, sz))
    objs['sushi20'] = o
    # the wall between two Saturdays gives way: 24 of 60 dollars, two fifths of the pocket
    o = div[5, 2]; x0, y0, _ = o.location; a, b = map(P.T, q['slide'])
    for f in range(int(F(a)) - 1, int(F(b + .5)) + 1): t = (f - 1) / P.FPS; u = P.ss((t - a) / (b - a)); e = t - b; key(o, f, (x0 + P.SLIDE * u + (.012 * exp(-12 * e) * sin(40 * e) if e > 0 else .004 * sin(70 * t) * (0 < u < 1)), y0, 0)); key(l27, f, (P.SLIDE * u, 0, 0))
    # the lid
    lx, ly, lz = LID; a, b = map(P.T, P.LID_OUT); c, e = map(P.T, P.LID_IN)
    for f in range(1, int(F(b)) + 2): t = (f - 1) / P.FPS; key(lid, f, (lx, ly - P.lid_out(t / P.B), lz))
    lid.keyframe_insert('location', frame=int(F(c)) - 1)
    for f in range(int(F(c)), int(F(e + .5)) + 1): t = (f - 1) / P.FPS; w = t - e; key(lid, f, (lx, ly - P.lid_in(t / P.B) - (.03 * exp(-14 * w) * sin(30 * w) if w > 0 else 0), .56))
    for n, a, (x, y), s, land, _ in P.END: o = getattr(TH_, n)(*a); lands(o, x, y, s, land, .15, z0=.62, high=.8, spin=.5)
    # the button: lands with the last sentence, is pressed once
    q = P.PILL; f8 = bpy.data.fonts.load(HERE + '/fonts/sora800.ttf'); body = turn(ext(rr(q['w'], q['h'], q['h'] / 2 - .001), .15, mat('#193C57', .42, coat=.2), .05, n=26)); L = [text(s, q['fs'], mat(c, .6), f8, .006, (0, -q['fs'] * .355, .152)) for s, c in (('Try the MITA plugin', '#FFF9F0'), ('in ChatGPT', '#FFD25F'))]; ends = [(min(v.co.x for v in o.data.vertices), max(v.co.x for v in o.data.vertices)) for o in L]; gap = q['fs'] * .2; w = sum(b - a for a, b in ends) + gap; x = -w / 2
    for o, (a, b) in zip(L, ends): o.location.x = x - a; x += b - a + gap
    print('button text', round(w, 2), 'of', q['w']); btn = join([body] + L, 'button'); lands(btn, 0, q['y'], 1., q['land'], .06, z0=.59, high=.7, spin=0., lead=.95, grow=.66); tp = P.T(q['press'])
    for f in range(int(F(tp - .2)), P.FRAMES + 12): t = (f - 1) / P.FPS - tp; u = P.sm((t + .16) / .16) if t < 0 else 1 - P.sm((t - .05) / .16) if t < .21 else -.10 * exp(-9 * (t - .21)) * sin(22 * (t - .21)); key(btn, f, (0, q['y'], .59), (1 - .018 * u, 1 - .018 * u, 1 - .62 * u))
    objs['button'] = btn
    # beads
    z = np.load(HERE + '/out/beads.npz'); Q = z['pos']; rb = float(z['r']); born = z['born']; b0 = ball(rb, mat('#F7B733', .3, .6, coat=.5), seg=20); me = b0.data; me.materials[0].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (1., .62, .12, 1); bpy.data.objects.remove(b0); t0 = P.T(P.POUR); col = bpy.data.collections.new('beads'); S.collection.children.link(col)
    step = int(z['fps']) // P.FPS; n = Q.shape[1]; last = Q.shape[0] // step
    for i in range(n):
        o = bpy.data.objects.new('bead', me); col.objects.link(o); k0 = int(born[i] * P.FPS); o.hide_render = True; o.keyframe_insert('hide_render', frame=1); o.hide_render = False; o.keyframe_insert('hide_render', frame=int(F(t0)) + k0)
        done = next((k for k in range(last - 1, 0, -1) if np.abs(Q[k * step, i] - Q[(last - 1) * step, i]).max() > .004), 0) + 1
        for k in range(k0, min(done + 1, last)): x, y, zz = Q[k * step, i]; o.location = (x, y + SAVE_Y, zz); o.keyframe_insert('location', frame=int(F(t0)) + k)
    c = camera()
    for f in range(0, P.FRAMES + 3): b = (f - 1) / P.FPS / P.B; x, y, W, tl, bl, fy = P.cam(b); aim(c, x, y, W, tl, f=bl, fo=(x, fy, .1)); c.keyframe_insert('location', frame=f); c.keyframe_insert('rotation_quaternion', frame=f); c.data.dof.keyframe_insert('focus_distance', frame=f); c.data.dof.keyframe_insert('aperture_fstop', frame=f)
    c.data.dof.use_dof = True; c.data.dof.aperture_blades = 0
    return objs, c

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]; w, h, spp = map(int, a[0].split(',')); first, last, step = map(int, a[1:4]); out = a[4]; os.makedirs(out, exist_ok=True); t0 = time.time()
    P_scene = world_setup(w, h, spp); objs, c = build(); S = P_scene; S.frame_start, S.frame_end = 1, P.FRAMES; S.render.use_motion_blur = True; S.render.motion_blur_shutter = .5; S.render.motion_blur_position = 'CENTER'; print('built', round(time.time() - t0, 1), flush=True)
    if 'exr' in a: V = S.view_layers[0]; V.use_pass_z = True; S.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'; S.render.image_settings.file_format = 'OPEN_EXR_MULTILAYER'; S.render.image_settings.color_depth = '16'; S.render.image_settings.exr_codec = os.environ.get('CODEC', 'DWAA')
    for f in range(first, last, step):
        p = f'{out}/{f:04d}'; t = time.time(); S.cycles.seed = f % 64; S.cycles.samples = spp if f < 836 else spp * 3; S.frame_set(f + 1); S.render.filepath = p; S.render.use_file_extension = True; bpy.ops.render.render(write_still=True); print(f, round(time.time() - t, 2), 's', flush=True)
else: P_scene = bpy.context.scene
