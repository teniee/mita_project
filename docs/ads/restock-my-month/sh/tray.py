"""The month as a box: four weeks across, Monday to Sunday down, savings on top, a sliding lid."""
from kit import *
import things as T
PW, PH, TH, SV, B, H = 1.0, .78, .09, .86, .17, .28
IW, IH = 4 * PW + 3 * TH, SV + TH + 7 * PH + 6 * TH
ROWS = ['#FF9A88', '#FFB676', '#FFDC7C', '#A3DEAC', '#6FD0C3', '#88BCF2', '#ABAEFF']
DAYS = 'MON TUE WED THU FRI SAT SUN'.split()
colx = lambda c: (c - 1.5) * (PW + TH)
rowy = lambda r: IH / 2 - SV - TH - PH / 2 - r * (PH + TH)
SAVE_Y = IH / 2 - SV / 2
def cell(day): return colx((day - 1) // 7), rowy((day - 1) % 7)
def dark(h, k=.55, to='#193C57'): a = [int(h[i:i + 2], 16) for i in (1, 3, 5)]; b = [int(to[i:i + 2], 16) for i in (1, 3, 5)]; return '#%02X%02X%02X' % tuple(round(p * (1 - k) + q * k) for p, q in zip(a, b))

def build_tray(fonts):
    """Returns the still tray, the 21 dividers {(row, gap): object} and the lid."""
    A, C = ('#DDAE78', '#EDC797'); wx, wy = wood(A, C, 0, .5), wood(A, C, 1, .5); f = bpy.data.fonts.load(fonts + '/sora800.ttf'); P = []
    W, D = IW + 2 * B, IH + 2 * B
    P.append(ext(rr(W, D, .2), .1, wy, .03, z=-.13))
    for s in (-1, 1): P.append(box(B, D - .06, .42, wy, .035, (s * (IW + B) / 2, 0, -.05)))
    P.append(box(IW + .06, B - .02, .416, wx, .03, (0, (IH + B) / 2 - .012, -.05))); P.append(box(IW + .06, B - .02, H + .03, wx, .03, (0, -(IH + B) / 2 + .012, -.05)))
    for r in range(7): y = rowy(r) + PH / 2 + TH / 2; P.append(box(IW + .02, TH, H + .03, wx, .022, (0, y, -.03)))
    P.append(box(IW, SV, .02, mat('#1B4160', .95, sheen=.3), .002, (0, SAVE_Y, -.02)))
    P.append(text('SAVINGS', .2, mat('#5F87A6', .8), f, .002, (0, SAVE_Y - .07, .001), 'CENTER', 1.25))
    for d in range(1, 29):
        x, y = cell(d); r = (d - 1) % 7; h = mat(dark(ROWS[r], .5), .8)
        L = [text(DAYS[r], .066, h, f, .002, (x - PW / 2 + .055, y + PH / 2 - .105, .001), 'LEFT', 1.12), text(str(d), .15, h, f, .002, (x - PW / 2 + .05, y + PH / 2 - .245, .001))]
        if d == 27: label27 = join(L, 'label27')   # moves with its wall
        else: P += L
    for r in range(7): P.append(box(IW, PH, .02, mat(ROWS[r], .95, sheen=.25), .002, (0, rowy(r), -.02)))
    tray = join(P, 'tray'); cr = mat('#FFF4E2', .5); div = {}
    for r in range(7):
        for g in range(3): o = box(TH - .02, PH - .004, H - .005, cr, .02, (0, 0, 0)); div[r, g] = o; turn(o); o.location = (colx(g) + PW / 2 + TH / 2, rowy(r), 0)
    lid = box(IW - .01, IH + B - .02, .06, mat('#FFF9F0', .55, name='lid'), .018, (0, 0, 0)); turn(lid)
    return tray, div, lid, label27
LID = (0, -B / 2, .295)   # the closed lid

def table(col='#F3DCC6'):
    me = bpy.data.meshes.new('table'); me.from_pydata([(-40, -40, -.13), (40, -40, -.13), (40, 40, -.13), (-40, 40, -.13)], [], [(0, 1, 2, 3)]); me.materials.append(mat(col, .75)); return link(bpy.data.objects.new('table', me))

def lights(sun=3.1, sky=.62, leaves=True):
    S = bpy.context.scene; L = bpy.data.lights.new('sun', 'SUN'); L.energy = sun; L.angle = math.radians(3.6); L.color = (1, .925, .83); o = link(bpy.data.objects.new('sun', L)); d = Vector((-.62, .5, 1.0)).normalized(); o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    W = bpy.data.worlds.new('w'); S.world = W; W.use_nodes = True; b = W.node_tree.nodes['Background']; b.inputs[0].default_value = (1, .945, .9, 1); b.inputs[1].default_value = sky; g = []
    if leaves:
        rnd = random.Random(11); m = mat('#3E6B45', .8)
        for k in range(5):
            P = []; n = 13; bend = rnd.uniform(-.25, .25)
            for i in range(n):
                t = i / (n - 1); side = 1 if i % 2 else -1; s = .3 + .55 * sin(pi * (t * .85 + .1)); leaf = ext([(0, 0, .02), (.12 * s, .3 * s, .1), (0, .9 * s, .02), (-.12 * s, .3 * s, .1)], .01, m, .002, n=5)
                P.append(turn(leaf, s=1.9, rz=-side * (.95 - .35 * t) + bend * t * 2, x=bend * t * t * 2.4, y=2.6 * t))
            P.append(tube([(0, 0, 0), (bend * .6, 1.3, 0), (bend * 2.4, 2.7, 0)], .018, m)); o = join(P, 'branch'); o.visible_camera = False; o.visible_glossy = False; g.append(o)
    return g, d

def world_setup(w=540, h=960, spp=16):
    S = bpy.context.scene; S.render.engine = 'CYCLES'; y = S.cycles; y.device = 'CPU'; y.samples = spp; y.use_denoising = True; y.max_bounces = 4; y.diffuse_bounces = 2; y.glossy_bounces = 2; y.transmission_bounces = 0; y.transparent_max_bounces = 2; y.caustics_reflective = False; y.caustics_refractive = False
    y.use_light_tree = False; y.sampling_pattern = 'BLUE_NOISE'; y.denoising_prefilter = 'FAST'; y.use_adaptive_sampling = False; S.render.use_persistent_data = True; S.view_settings.view_transform = 'Khronos PBR Neutral'; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = w, h, 100; S.render.fps = 30; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.compression = 15
    return S

def camera(lens=60):
    C = bpy.data.cameras.new('cam'); C.lens = lens; C.sensor_width = 36; C.clip_end = 200; o = link(bpy.data.objects.new('cam', C)); o.rotation_mode = 'QUATERNION'; bpy.context.scene.camera = o; return o

def aim(cam, x, y, W, tilt, f=0., z=.1, fo=None, roll=0.):
    """Look at (x, y) so that W units fill the frame's width, leaning back by tilt degrees; f is the blur (0 = none)."""
    d = W / (36 * 9 / 16) * cam.data.lens; a = math.radians(tilt); p = Vector((x, y, z)); cam.location = p + Vector((0, -sin(a), cos(a))) * d
    q = Euler((a, 0, 0)).to_quaternion(); cam.rotation_quaternion = q
    cam.data.dof.use_dof = f > 0; cam.data.dof.aperture_fstop = 1 / max(f, 1e-4)
    t = Vector(fo) if fo else p; cam.data.dof.focus_distance = max(.1, (cam.matrix_basis.inverted() @ t).z * -1)
