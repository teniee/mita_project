"""The film as data: when everything lands, where the camera looks, what is said.  Picture and sound both read this file.
Times are in beats at 90 beats a minute; 48 beats = 32 seconds."""
import math
BPM = 90; B = 60 / BPM; BEATS = 48; FPS = 30; FRAMES = round(BEATS * B * FPS)
T = lambda b: b * B
# what lands: model, arguments, day, place in the pocket, size, beat, how soft it is, what it sounds like
ITEMS = [('house', (), 1, (-.235, .05), .80, 5.0, .05, 'wood'),
         ('phone', (), 4, (-.13, .0), .95, 7.0, .04, 'click'), ('bulb', (), 11, (-.12, .02), .95, 8.0, .05, 'glass'), ('shield', (), 18, (-.13, 0), .95, 9.0, .05, 'click'), ('car', (), 25, (-.12, 0), .95, 10.0, .07, 'wood')]
T0 = [17, 17.5, 18, 18.5]
ITEMS += [('mug', (), 1 + 7 * k, (.205 if k == 0 else .09, -.05), .84 if k == 0 else .92, T0[k], .07, 'cup') for k in range(4)]
ITEMS += [('donut', (c, d, k + 1), 2 + 7 * k, (.09, -.03), 1., T0[k] + 2, .17, 'soft') for k, (c, d) in enumerate((('#FF9DB8', ('#FFFCF5', '#FFD25F', '#14B8A6', '#6B73FF')), ('#80533A', ('#FFFCF5', '#FFD25F', '#14B8A6', '#FF9DB8')), ('#FFF6E6', ('#F44336', '#FFD25F', '#14B8A6', '#6B73FF')), ('#A5AAFF', ('#FFFCF5', '#FFD25F', '#F44336', '#14B8A6'))))]
ITEMS += [('cupcake', a, 3 + 7 * k, (.09, .02), 1., 21 + .25 * k, .16, 'soft') for k, a in enumerate((('#FFB3C6', '#14B8A6', 'cherry'), ('#FFF6E9', '#F44336', 'dots'), ('#B9BDFF', '#6B73FF', 'cherry'), ('#9FE3D8', '#193C57', 'dots')))]
ITEMS += [('cookie', (k,), 4 + 7 * k, (.315, -.17), .80, 22 + .25 * k, .12, 'soft') for k in range(4)]
ITEMS += [(n, (), 5 + 7 * k, (.08, 0), 1., 24 + .5 * k, s, w) for k, (n, s, w) in enumerate((('popcorn', .13, 'paper'), ('gamepad', .05, 'click'), ('tickets', .08, 'paper'), ('headphones', .06, 'click')))]
ITEMS += [(n, (), 7 + 7 * k, (.08, 0), 1., 26 + .5 * k, s, w) for k, (n, s, w) in enumerate((('bag', .10, 'paper'), ('eggs', .06, 'paper'), ('tomatoes', .06, 'wood'), ('avocado', .10, 'soft')))]
ITEMS += [('burger', (), 6, (.08, 0), 1., 28.0, .16, 'soft'), ('pizza', (), 13, (.07, 0), 1., 28.5, .10, 'soft')]
LEAD = .62                      # seconds between popping up and landing
# the big dinner: comes in, finds the pocket too small, the wall gives way, it settles as the sentence ends
SUSHI = dict(day=20, come=28.9, touch=30.5, slide=(31.9, 33.2), land=34.0, place=(.2, 0)); SLIDE = .4   # 24 of 60 dollars: two fifths of the next Saturday's pocket
ITEMS += [('onigiri', (), 27, (.2, .02), 1., 35.25, .18, 'soft')]
POUR = 11.45                    # the bead simulation starts here
RIPPLE = 37.4; WAVE = .075
LID_OUT = (0, 3.7); LID_IN = (39.1, 42.0)
END = [('mug', ('#14B8A6',), (-1.46, -1.66), 1.3, 42.5, 'cup'), ('donut', ('#FF9DB8', ('#FFFCF5', '#FFD25F', '#14B8A6', '#6B73FF'), 1), (-.5, -1.6), 1.3, 42.75, 'soft'), ('headphones', (), (.52, -1.6), 1.25, 43.0, 'click'), ('avocado', (), (1.5, -1.6), 1.25, 43.25, 'soft')]   # little things on the closed lid
PILL = dict(y=.87, w=3.66, h=.60, fs=.284, land=43.6, press=47.05)   # the button on the lid
# camera: beat, x, y, width of the picture, tilt, blur, y in focus
CAM = [(-1, 0, -.42, 6.9, 30, 0, 0), (0, 0, -.38, 6.72, 30, 0, 0), (2.6, -.08, -.1, 6.1, 30, 1, 0), (4.8, -.78, 1.2, 3.75, 29, 4, 2.0), (6.6, -.80, .62, 3.55, 29, 4, -.2), (8.4, .0, .28, 3.55, 29, 4, -.47), (10.2, .74, .32, 3.65, 29, 4, -.47),
       (12.0, .30, 2.0, 3.75, 30, 5, 3.0), (13.6, .0, 2.12, 3.7, 30, 5, 3.0), (15.0, .05, 1.85, 4.1, 30, 4, 2.6), (16.7, 0, .86, 5.05, 30, 1.5, 1.2), (20, 0, .62, 4.92, 30, 1.5, .8), (22.6, 0, .28, 4.9, 30, 1.5, 0), (24.4, 0, -1.45, 4.85, 30, 1.5, -1.6), (27.4, 0, -1.72, 4.7, 30, 1.5, -2),
       (28.7, .10, -1.78, 4.45, 30, 2, -2.2), (30.6, 1.0, -1.95, 3.25, 30, 4, -2.2), (33.8, 1.08, -1.98, 3.02, 30, 4, -2.2), (35.3, .98, -1.88, 3.22, 30, 4, -2.2), (37.5, 0, -.12, 6.0, 25, 1, 0), (39.5, 0, .02, 6.0, 14, 0, 0), (41.4, 0, .278, 5.02, 0, 0, 0), (49, 0, .278, 5.02, 0, 0, 0)]
sm = lambda x: (lambda t: t * t * (3 - 2 * t))(max(0., min(1., x)))
ss = lambda x: (lambda t: t ** 3 * (t * (6 * t - 15) + 10))(max(0., min(1., x)))

# said (and shown): beat, text
SAID = [(.35, 'hello', 'Restock my month with me.'), (4.25, 'bills', 'Bills first. Each one on its day.'), (11.1, 'save', 'A little for future me.'), (16.3, 'treats', 'Little treats? Obviously.'), (24.0, 'fun', 'Fun Fridays. Sunday groceries.'),
        (28.75, 'big', 'Big dinner on Saturday?'), (31.5, 'room', 'Next Saturday makes room.'), (35.95, 'done', 'Month: restocked.'), (40.35, 'plans', 'Mita plans it, day by day.'), (43.7, 'cta', 'Try the plugin in ChatGPT.')]
lid_out = lambda b: 3.2 + 8.8 * (.35 * min(1.2, b / LID_OUT[1]) + .65 * sm(b / LID_OUT[1]))   # how far the lid has gone
def lid_in(b): u = max(0., min(1., (b - LID_IN[0]) / (LID_IN[1] - LID_IN[0]))); return 11 * (1 - .86 * (1 - (1 - u) ** 2.4) - .14 * u)   # still moving when it clicks shut
def pchip(xs, ys, x):
    """Smooth, never overshooting curve through the keys."""
    n = len(xs); h = [xs[i + 1] - xs[i] for i in range(n - 1)]; d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]; m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else (3 * (h[i] + h[i - 1])) / ((2 * h[i] + h[i - 1]) / d[i - 1] + (h[i] + 2 * h[i - 1]) / d[i]) for i in range(1, n - 1)] + [d[-1]]
    x = max(xs[0], min(xs[-1], x)); i = min(n - 2, max(k for k in range(n) if xs[k] <= x)); t = (x - xs[i]) / h[i]
    return (2 * t ** 3 - 3 * t * t + 1) * ys[i] + (t ** 3 - 2 * t * t + t) * h[i] * m[i] + (3 * t * t - 2 * t ** 3) * ys[i + 1] + (t ** 3 - t * t) * h[i] * m[i + 1]
def _raw(b): xs = [k[0] for k in CAM]; return [pchip(xs, [k[j] for k in CAM], b) for j in range(1, 7)]
_W = [(k * .13, math.exp(-(k * .13 / .42) ** 2 / 2)) for k in range(-9, 10)]; _S = sum(w for _, w in _W)
def cam(b): R = [(w / _S, _raw(b + d)) for d, w in _W]; return [sum(w * r[j] for w, r in R) for j in range(6)]   # the same path, rounded off
