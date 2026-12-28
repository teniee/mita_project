"""The things that go into the month.  Every one stands on z = 0, its middle at the origin, and fits a pocket of 1.0 x 0.78."""
from kit import *
NAVY, YEL, RED, TEAL, PUR = '#193C57', '#FFD25F', '#F44336', '#14B8A6', '#6B73FF'
WHITE, CREAM, DOUGH, CHOC, LEAF, NORI, KRAFT = '#FFFCF5', '#FFF1DC', '#E8B067', '#5B3423', '#58B25C', '#1F2D2A', '#D9A76C'
R = random.Random

def house():
    w, r, n, y = mat(CREAM, .5), mat(RED, .4, coat=.3), mat(NAVY, .5), mat(YEL, .4, emit=.35)
    body = turn(ext([(-.21, 0, .02), (.21, 0, .02), (.21, .22), (0, .40, .02), (-.21, .22)], .34, w, .02), rx=pi / 2, y=.17)
    roof = turn(ext([(-.31, .19, .02), (0, .475, .03), (.31, .19, .02), (.275, .145, .02), (0, .39, .02), (-.275, .145, .02)], .43, r, .015), rx=pi / 2, y=.215)
    return join([body, roof, box(.075, .075, .19, w, .012, (.15, .07, .27)), box(.095, .095, .03, r, .01, (.15, .07, .455)), box(.105, .03, .165, n, .012, (0, -.17, 0)), ball(.011, y, (.03, -.19, .085), seg=12),
                 *[box(.075, .02, .075, y, .008, (x, -.17, .085)) for x in (-.135, .135)], ball(.036, y, (0, -.17, .285), (1, .35, 1), 20)], 'house')

def phone():
    P = [ext(rr(.31, .58, .055), .05, mat(NAVY, .3, coat=.5), .014), ext(rr(.27, .54, .04), .006, mat('#DDFBF5', .35, coat=.6), .002, z=.0485)]
    for k, c in enumerate((RED, PUR, YEL, TEAL)): P.append(ext(rr(.095, .095, .024), .012, mat(c, .4), .004, z=.054)); mv(P[-1], (-.06, .06)[k % 2], (-.06, -.18)[k // 2])
    P.append(mv(ext([(-.1, -.05, .03), (-.06, -.05), (-.075, -.085), (-.02, -.05), (.1, -.05, .03), (.1, .06, .03), (-.1, .06, .03)], .014, mat(WHITE, .4), .005, z=.054), 0, .15)); P.append(mv(ext(heart(.032), .01, mat(RED, .4), .004, z=.067), 0, .158))
    return turn(join(P, 'phone'), rx=.28, rz=-.16, rest=0)

def bulb(on=.9):
    g = mat('#C9CED6', .3, .8); gl = mat('#FFD867', .25, coat=1, emit=on, name='glass'); S = [(.062, .12), (.066, .155), (.082, .19)] + [(.172 * cos(a), .335 + .172 * sin(a)) for a in [-1.02 + k * (pi / 2 + 1.02) / 22 for k in range(23)]]
    P = [lathe([(0, 0), (.03, 0, .01), (.05, .03, .01), (.062, .035, .005), (.062, .125, .005), (0, .125)], g, 40), lathe(S, gl, 48)] + [ring(.062, .011, g, seg=40, sec=10, at=(0, 0, z)) for z in (.052, .078, .104)]
    return turn(join(P, 'bulb'), rx=-1.22, rz=.62, x=.08, y=-.17, rest=0)

def shield():
    O = [(-.25, .22, .05), (0, .30, .12), (.25, .22, .05), (.25, -.02, .22), (0, -.33, .03), (-.25, -.02, .22)]; k = lambda s, d=0: [(x * s, y * s + d, f * s) for x, y, f in O]; w = mat(WHITE, .35, coat=.4)
    return turn(join([ext(k(1), .085, mat(PUR, .35, coat=.5), .02), ext(k(.78, .002), .02, mat('#A5AAFF', .4), .006, z=.08), tube([(-.1, .0, .108), (-.025, -.08, .108)], .025, w), tube([(-.025, -.08, .108), (.115, .085, .108)], .025, w)], 'shield'), rx=.5, rz=.1, s=.9, rest=0)

def car():
    b, g, d, h = mat(RED, .3, coat=.8), mat('#24506F', .15, coat=1), mat('#2B2F3A', .6), mat('#E9EDF2', .3); P = [box(.54, .27, .125, b, .055, (0, 0, .05)), at_(ext([(-.16, 0, .02), (.15, 0, .02), (.07, .12, .05), (-.12, .12, .05)], .225, g, .02), -.02, 0, .165, pi / 2), box(.2, .2, .025, b, .012, (-.045, 0, .272))]
    for x in (-.165, .165):
        for y in (-.125, .125): P += [at_(lathe([(0, 0), (.068, 0, .018), (.068, .055, .018), (0, .055)], d, 32), x, y + .0275, .068, pi / 2), at_(lathe([(0, 0), (.032, 0, .006), (.032, .062, .006), (0, .062)], h, 24), x, y + .031, .068, pi / 2)]
    P += [ball(.027, mat(YEL, .3, emit=.5), (.262, y, .125), (.5, 1, 1), 16) for y in (-.08, .08)] + [box(.03, .2, .03, h, .012, (.268, 0, .055))]
    return turn(join(P, 'car'), rz=.42, rest=0)

def mug(col=WHITE):
    w = mat(col, .25, coat=.6); sa = mat(WHITE, .3, coat=.5); K = at_(ring(.066, .02, w, -1.45, 1.45, 24, 14), .175, 0, .145, pi / 2)
    P = [lathe([(0, 0), (.15, 0, .01), (.265, .035, .02), (.275, .046, .006), (.15, .016, .02), (0, .016)], sa, 64), lathe([(0, .018), (.105, .018, .03), (.182, .11, .1), (.19, .245, .009), (.17, .245, .009), (.163, .11, .09), (0, .05)], w, 64), K,
         lathe([(0, .214), (.171, .214)], mat('#9A6236', .35), 48), mv(ext(heart(.095), .008, mat('#FFF0D6', .5), .003, z=.212), 0, -.005)]
    return turn(join(P, 'mug'), rz=-.6)

def donut(ice='#FF9DB8', dots=(WHITE, YEL, TEAL, PUR), seed=1):
    RR, r = .158, .092; V = []; F = []; nu, sec = 96, 26; g = R(seed); ph = g.uniform(0, 6)
    for i in range(nu):
        u = tau * i / nu; lo = .12 + .17 * sin(6 * u + ph) + .09 * sin(11 * u + 2 * ph); hi = pi - .12 - .1 * sin(5 * u + ph)
        for j in range(sec + 1): t = j / sec; v = lo + (hi - lo) * t; q = r + .017 * min(1, 5.5 * min(t, 1 - t)) ** .6 - .002; V.append(((RR + q * cos(v)) * cos(u), (RR + q * cos(v)) * sin(u), q * sin(v) * .86))
    for i in range(nu):
        for j in range(sec): a = i * (sec + 1) + j; d = ((i + 1) % nu) * (sec + 1) + j; F.append((a, d, d + 1, a + 1))
    S = []; m = [mat(c, .4) for c in dots]
    for k in range(34):
        u = tau * k / 34 + g.uniform(-.12, .12); v = g.uniform(.75, 2.5); q = r + .019; p = Vector(((RR + q * cos(v)) * cos(u), (RR + q * cos(v)) * sin(u), q * sin(v) * .86)); n = Vector((cos(v) * cos(u), cos(v) * sin(u), sin(v))); d = n.cross(Vector((g.uniform(-1, 1), g.uniform(-1, 1), g.uniform(-1, 1))))
        S.append((p, d, .026, .0085, k % len(m)))
    return turn(join([ring(RR, r, mat(DOUGH, .55), flat=.86, seg=64, sec=24), obj(V, F, mat(ice, .22, coat=.7), 'ice'), pills(S, m)], 'donut'), rx=.12, rest=0, s=.98)

def cupcake(cream='#FFB3C6', cup=TEAL, top='cherry'):
    c = mat(cup, .5); V = []; F = []; nt, nk = 34, 80
    for i in range(nt + 1):
        t = i / nt; rad = .186 * (1 - t ** 1.45) ** .85 + .004
        for k in range(nk): a = tau * k / nk; w = cos(6 * a + 8.5 * t); V.append((rad * (1 + .13 * w) * cos(a), rad * (1 + .13 * w) * sin(a), .155 + .27 * t + .016 * w * (1 - t)))
    for i in range(nt):
        for k in range(nk): F.append((i * nk + k, i * nk + (k + 1) % nk, (i + 1) * nk + (k + 1) % nk, (i + 1) * nk + k))
    P = [lathe([(0, 0), (.125, 0, .012), (.18, .165, .004), (.168, .165), (0, .13)], c, 132, mod=lambda a, r, z: (r * (1 + (.05 * cos(22 * a) if r > .1 else 0)), z)), obj(V, F, mat(cream, .4, coat=.2), 'cream')]
    if top == 'cherry': P += [ball(.05, mat('#E3263B', .15, coat=1), (0, 0, .455), seg=24), tube([(0, 0, .49), (.015, .01, .54), (.045, .02, .575)], .006, mat('#6B8F3A', .5))]
    else: g = R(4); P.append(pills([(Vector((.13 * cos(a) * q, .13 * sin(a) * q, .43 - .14 * q)), (g.uniform(-1, 1), g.uniform(-1, 1), .3), .024, .008, k % 4) for k, (a, q) in enumerate([(g.uniform(0, tau), g.uniform(.25, 1.1)) for _ in range(20)])], [mat(x, .4) for x in (RED, YEL, TEAL, PUR)]))
    return turn(join(P, 'cupcake'), rx=-.5, rest=0, s=1.02, y=-.1)

def cookie(seed=2, s=1.):
    g = R(seed); ph = g.uniform(0, 6); b = lathe([(0, 0), (.15, 0, .025), (.178, .03, .03), (.14, .062, .05), (0, .07)], mat('#D79A52', .7), 72, mod=lambda a, r, z: (r * (1 + .022 * sin(5 * a + ph) + .015 * sin(9 * a)), z + .004 * sin(7 * a + ph) * (r > .05)))
    return turn(join([b, blobs([(q * cos(a), q * sin(a), .066 - .06 * max(0, q - .1), g.uniform(.017, .027), 0, (1, 1, .62)) for a, q in [(2.4 * k + g.uniform(-.3, .3), .145 * math.sqrt((k + .5) / 13)) for k in range(13)]], [mat(CHOC, .35, coat=.3)])], 'cookie'), rx=.2, s=s, rest=0)

def popcorn():
    r, w = mat(RED, .45), mat(WHITE, .45); g = R(7); L = []
    P = [lathe([(0, 0), (.135, 0, .01), (.195, .29, .004), (.185, .29), (0, .24)], [r, w], 64, mi=lambda k, n, p: (k // 4) % 2), ring(.193, .008, w, seg=64, sec=10, at=(0, 0, .29))]
    for k in range(42):
        a = 2.4 * k; q = .185 * math.sqrt((k + .5) / 42); x, y, z = q * cos(a), q * sin(a), .29 + .1 * (1 - (q / .2) ** 2) + g.uniform(-.012, .02); c = g.choice((0, 0, 1, 2))
        L += [(x + g.uniform(-.024, .024), y + g.uniform(-.024, .024), z + g.uniform(-.014, .022), g.uniform(.021, .033), c) for _ in range(5)]
    return turn(join(P + [blobs(L, [mat('#FFF3CF', .6), mat('#FFE08A', .6), mat('#FFFBEE', .6)])], 'popcorn'), rx=-.45, rest=0, y=-.1)

def gamepad():
    w, n = mat(WHITE, .35, coat=.4), mat(NAVY, .4); O = [(-.13, .135, .05), (.13, .135, .05), (.25, .13, .08), (.315, -.13, .07), (.235, -.215, .06), (.13, -.075, .07), (-.13, -.075, .07), (-.235, -.215, .06), (-.315, -.13, .07), (-.25, .13, .08)]
    P = [ext(O, .115, w, .05, n=10), box(.105, .036, .022, n, .008, (-.165, .035, .11)), box(.036, .105, .022, n, .008, (-.165, .035, .11))]
    for (x, y), c in zip(((0, .042), (.042, 0), (0, -.042), (-.042, 0)), (YEL, RED, TEAL, PUR)): P.append(ball(.022, mat(c, .3, coat=.5), (.165 + x, .035 + y, .118), (1, 1, .7), 18))
    for x in (-.075, .075): P += [at_(lathe([(0, 0), (.022, 0), (.022, .025), (.036, .03, .008), (.036, .045, .01), (0, .04)], n, 28), x, -.03, .108)]
    return turn(join(P, 'gamepad'), rx=.3, rz=-.12, rest=0, s=1.02)

def tickets():
    def one(c, d, e):
        W, H, q = .5, .25, .04; arc = lambda x, s: [(x + s * q * cos(a), q * sin(a)) for a in [pi / 2 - pi * k / 8 for k in range(9)]]
        O = [(-W / 2, -H / 2, .02), (W / 2, -H / 2, .02)] + [(W / 2 - q * cos(a), q * sin(a)) for a in [-pi / 2 + pi * k / 8 for k in range(9)]] + [(W / 2, H / 2, .02), (-W / 2, H / 2, .02)] + [(-W / 2 + q * cos(a), q * sin(a)) for a in [pi / 2 - pi * k / 8 for k in range(9)]]
        return join([ext(O, .022, mat(c, .5), .005), mv(ext(star(.075, .037, f=.012), .012, mat(d, .4), .004, z=.02), -.055), blobs([(.13, -.09 + .036 * k, .021, .007, 0, (1, 1, .5)) for k in range(6)], [mat(e, .5)])])
    return turn(join([turn(one(RED, WHITE, WHITE), rz=.34, y=.045, x=-.02), turn(one(YEL, NAVY, NAVY), rz=-.12, z=.026, y=-.05, x=.02)], 'tickets'), rx=.2, rest=0, s=1.05)

def headphones():
    a, n, y = mat(PUR, .35, coat=.5), mat(NAVY, .55), mat(YEL, .4); P = [ring(.215, .024, a, -.15, pi + .15, 48, 16, at=(0, 0, .11)), ring(.215, .031, n, .95, pi - .95, 28, 16, at=(0, 0, .11))]
    for s in (-1, 1): P += [at_(lathe([(0, 0), (.088, 0, .03), (.092, .05, .02), (0, .05)], a, 44), s * .235, -.055, .11, 0, -s * pi / 2, 0), at_(lathe([(0, 0), (.08, 0, .005), (.085, .045, .022), (.05, .045, .02), (0, .03)], n, 44), s * .188, -.055, .11, 0, -s * pi / 2, 0), at_(lathe([(0, 0), (.036, 0, .006), (.036, .008, .004), (0, .008)], y, 32), s * .241, -.055, .11, 0, s * pi / 2, 0)]
    return turn(join(P, 'headphones'), rx=.3, rz=.2, rest=0, s=1.02)

def burger():
    b = mat('#E3A04C', .45, coat=.25); g = R(3); dome = [(0, .172), (.2, .172, .02)] + [(.222 * cos(a), .19 + .145 * sin(a)) for a in [k * pi / 2 / 14 for k in range(15)]]
    ch = ext([(-.185, -.185, .02), (.185, -.185, .02), (.185, .185, .02), (-.185, .185, .02)], .013, mat('#FFC63A', .35, coat=.3), .005, z=.137); ch.data.transform(Matrix.Rotation(.5, 4, 'Z'))
    for v in ch.data.vertices: v.co.z -= max(0, hypot(v.co.x, v.co.y) - .19) * 1.1
    P = [lathe([(0, 0), (.19, 0, .035), (.213, .06, .03), (0, .066)], b, 56), lathe([(0, .068), (.232, .068), (.24, .075), (.23, .082), (0, .082)], mat('#7CC64B', .5), 120, mod=lambda a, r, z: (r * (1 + .05 * sin(9 * a) * (r > .1)), z + .014 * cos(13 * a) * (r > .1))),
         lathe([(0, .08), (.205, .08, .02), (.215, .13, .022), (0, .138)], mat('#6B3A22', .75), 56), ch, lathe([(0, .148), (.19, .148, .01), (.19, .174, .01), (0, .174)], mat('#E8432E', .3, coat=.4), 48), lathe(dome, b, 56),
         pills([((.217 * cos(e) * cos(a), .217 * cos(e) * sin(a), .19 + .143 * sin(e)), (g.uniform(-1, 1), g.uniform(-1, 1), .1), .011, .0085, 0) for a, e in [(2.4 * k + g.uniform(-.2, .2), .62 + .9 * (k / 26) ** .7) for k in range(26)]], [mat('#FFF0CF', .5)])]
    return turn(join(P, 'burger'), rx=-.28, rest=0, s=1.04, y=-.04)

def pizza(s=1.):
    g = R(5); cr = mat('#E0A050', .65); P = [lathe([(0, 0), (.31, 0, .02), (.32, .03), (0, .03)], cr, 72), ring(.305, .036, cr, flat=.95, seg=84, sec=18, at=(0, 0, .034), rr=lambda u: .036 + .004 * sin(9 * u) + .003 * sin(17 * u)), lathe([(0, .04), (.288, .037)], mat('#D9432B', .4), 72),
         lathe([(0, .048), (.262, .046, .004), (.275, .036)], mat('#FFCF5C', .35, coat=.3), 96, mod=lambda a, r, z: (r * (1 + .018 * sin(7 * a) + .014 * sin(12 * a + 1)), z))]
    for k in range(4): P.append(at_(box(.6, .007, .004, mat('#C9893A', .6), .001, (0, 0, 0)), 0, 0, .0495, 0, 0, k * pi / 4 + .2))
    for x, y in ((.0, .02), (.165, .05), (-.155, .085), (.05, .19), (-.09, -.15), (.115, -.145), (-.2, -.05), (.215, -.05)): P.append(at_(lathe([(0, 0), (.047, 0), (.051, .012, .005), (.043, .013), (0, .009)], mat('#C93A2B', .4, coat=.3), 32), x, y, .046, g.uniform(-.1, .1), g.uniform(-.1, .1)))
    for x, y, a in ((.09, .105, .5), (-.06, .115, 2.2), (-.09, -.03, 1.1), (.05, -.07, 2.8), (.02, -.215, .2)): P.append(at_(ball(.036, mat('#3E9B4C', .45), s=(1, .55, .2), seg=16), x, y, .06, .1, -.15, a, (1, .55, .2)))
    P.append(blobs([(x, y, .052, .014, 0, (1, 1, .6)) for x, y in ((-.02, -.1), (.17, .13), (-.21, .03), (-.12, .19), (.19, -.12))], [mat('#2C2A2E', .4)]))
    return turn(join(P, 'pizza'), rx=.06, rest=0, s=s * .97)

def sushi():
    """The big Saturday dinner: 1.26 wide, too wide for one pocket."""
    rice = mat(WHITE, .7); nori = mat(NORI, .5); P = [box(1.27, .6, .05, wood('#7A4A2E', '#955F3C', 0, .45), .022, (0, 0, .03))] + [box(.07, .5, .035, mat('#5E3823', .6), .01, (x, 0, 0)) for x in (-.48, .48)]
    def nigiri(x, y, kind):
        c = {'s': '#FF8552', 't': '#E23A4E', 'e': '#FFC63F'}[kind]; q = [box(.1, .2, .055, rice, .026, (0, 0, .078)), at_(ext(rr(.112, .235, .035), .04, mat(c, .3, coat=.5), .017), 0, 0, .122)]
        if kind == 's': q += [box(.1, .011, .004, mat('#FFD9C4', .4), .002, (0, d, .161), (0, 0, .35)) for d in (-.07, -.025, .02, .065)]
        if kind == 'e': q += [box(.116, .045, .092, nori, .01, (0, 0, .076))]
        o = join(q); o.data.transform(Matrix.Translation((x, y, 0))); return o
    def maki(x, y, c): return join([at_(lathe([(0, 0), (.058, 0, .008), (.058, .085, .006), (.05, .087)], nori, 36), x, y, .078), at_(lathe([(0, 0), (.051, 0, .004)], rice, 36), x, y, .1625), at_(lathe([(0, 0), (.024, 0, .005)], mat(c, .35, coat=.4), 24), x, y, .1655)])
    P += [nigiri(-.535 + .137 * k, .125, 'setsetse'[k]) for k in range(6)]
    P += [maki(-.535 + .137 * k, -.09 - .0 * (k % 2), ('#FF8552', '#8CC152', '#E23A4E')[k % 3]) for k in range(6)]
    P += [at_(lathe([(0, 0), (.06, 0, .01), (.088, .035, .006), (.08, .037), (.055, .014), (0, .014)], mat(WHITE, .25, coat=.6), 40), .45, .12, .08), at_(lathe([(0, .026), (.071, .026)], mat('#4A2415', .12, coat=1), 32), .45, .12, .08), blobs([(.35, -.085, .1, .034, 0), (.368, -.07, .105, .025, 0), (.335, -.075, .1, .024, 0)], [mat('#9CCB5A', .6)]),
          blobs([(.47 + .03 * cos(a) * q, -.085 + .03 * sin(a) * q, .1 + .012 * k, .03, 0, (1.2, .8, .45)) for k, (a, q) in enumerate(((0, 1), (2, 1), (4, 1), (1, .3)))], [mat('#FFB3B8', .4)])]
    P += [pills([((-.02, -.235, .092), (1, .02, 0), .92, .011, 0), ((-.02, -.262, .092), (1, -.012, 0), .92, .011, 0)], [mat(RED, .35, coat=.4)])]
    return join(P, 'sushi')

def onigiri(flat=False):
    n = mat(NORI, .55); k = mat('#22303A', .4); O = [(-.215, -.16, .085), (.215, -.16, .085), (0, .215, .09)]
    P = [ext(O, .15, mat(WHITE, .7), .05, n=10), box(.15, .125, .162, n, .02, (0, -.112, -.006)), *[ball(.0135, k, (x, .035, .149), (1, 1, .5), 14) for x in (-.052, .052)], tube([(-.024, .012, .15), (0, -.004, .151), (.024, .012, .15)], .0055, k), *[ball(.017, mat('#FFB0B0', .6), (x, .008, .147), (1.2, .8, .2), 14) for x in (-.09, .09)]]
    return turn(join(P, 'onigiri'), rx=.1 if flat else .62, rest=0)

def bag():
    k = mat(KRAFT, .8); g = R(9); P = [box(.36, .25, .27, k, .012), box(.335, .225, .01, mat('#8C6238', .9), .003, (0, 0, .264))] + [box(.36, .006, .03, k, .002, (0, y, .262)) for y in (-.122, .122)]
    P += [pills([((.09, .03, .37), (.35, .25, 1), .3, .05, 0), ((-.03, .06, .34), (-.1, .3, 1), .26, .046, 0)], [mat('#DE9C48', .55)], 20)]
    P += [pills([(Vector((.09, .03, .37)) + Vector((.35, .25, 1)).normalized() * d + Vector((0, -.043, .012)), (1, -.1, .35), .05, .008, 0) for d in (-.04, .04, .11)], [mat('#F6D59A', .6)])]
    L = [(-.115 + g.uniform(-.055, .055), -.03 + g.uniform(-.06, .06), .31 + g.uniform(-.02, .055), g.uniform(.026, .042), g.choice((0, 0, 1))) for _ in range(34)]; P += [blobs(L, [mat('#5DB25A', .6), mat('#86CC62', .6)]), ball(.058, mat(RED, .2, coat=.8), (.035, -.07, .31), (1, 1, .9)), ball(.052, mat('#FF9A3D', .5), (.135, -.065, .3)), at_(ext(heart(.05), .008, mat(WHITE, .6), .003), 0, -.127, .13, pi / 2)]
    return turn(join(P, 'bag'), rx=-.22, rz=-.08, rest=0, s=.95, y=-.06)

def eggs():
    p = mat('#B9AFA2', .9); P = [ext(rr(.5, .36, .05), .075, p, .02)]
    for i in range(3):
        for j in range(2): x, y = (i - 1) * .152, (j - .5) * .152; P += [at_(lathe([(.045, .02), (.07, .085, .02), (.076, .092, .006), (.066, .092), (.05, .04)], p, 28), x, y, 0), ball(.063, mat(('#FFF3E2', '#E9BD94', '#F6DCC0', '#D9A27A', '#FFF3E2', '#F0CBA6')[i * 2 + j], .45, coat=.15), (x, y, .115), (1, 1, 1.3), 28)]
    return turn(join(P, 'eggs'), rx=.12, rz=.1, rest=0, s=1.04)

def crate(P, W=.5, H=.36, w=None):
    w = w or wood('#D9A566', '#E8BC82', 0, .6); v = wood('#D9A566', '#E8BC82', 1, .6)
    return P + [box(W, H, .02, w, .006)] + [box(W, .016, .05, w, .006, (0, y, z)) for y in (-H / 2, H / 2) for z in (.015, .08)] + [box(.016, H, .05, v, .006, (x, 0, z)) for x in (-W / 2, W / 2) for z in (.015, .08)] + [box(.03, .03, .14, w, .006, (x, y, 0)) for x in (-W / 2 + .018, W / 2 - .018) for y in (-H / 2 + .018, H / 2 - .018)]

def tomatoes():
    g = R(2); r, l = mat('#EE3A2D', .15, coat=1), mat('#3E8F45', .5); P = []
    for i in range(3):
        for j in range(2): x, y = (i - 1) * .15, (j - .5) * .152; P += [ball(.076, r, (x, y, .105), (1, 1, .86)), at_(ext(star(.045, .014, 5, .004, g.uniform(0, 6)), .008, l, .003), x, y, .166), tube([(x, y, .17), (x + .008, y + .004, .19)], .006, l)]
    return turn(join(crate(P), 'tomatoes'), rx=.16, rz=.09, rest=0, s=1.02)

def avocado():
    def half(pit):
        O = [(0, .235, .09), (-.1, .1, .12), (-.155, -.09, .14), (-.1, -.2, .12), (.1, -.2, .12), (.155, -.09, .14), (.1, .1, .12)]; k = lambda s: [(x * s, (y + .03) * s - .03, f * s) for x, y, f in O]
        q = [ext(k(1), .13, mat('#355E33', .6), .055, n=8), ext(k(.86), .012, mat('#B5D667', .45), .004, z=.122, n=8), ext(k(.66), .01, mat('#EDF0A6', .45), .004, z=.128, n=8)]
        q += [ball(.063, mat('#8B4E2A', .25, coat=.8), (0, -.07, .145), (1, 1, .85), 28)] if pit else [ball(.06, mat('#CFDC83', .5), (0, -.07, .134), (1, 1, .1), 28)]
        return join(q)
    return turn(join([turn(half(True), rz=.35, x=-.14, y=-.02), turn(half(False), rz=-.45, x=.15, y=.03)], 'avocado'), rx=.2, rest=0, s=1.02)
