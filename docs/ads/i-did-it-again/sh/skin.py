"""skin.cube: a colour table that takes the pink out of the skin and leaves lips, neck and everything else as they are"""
import sys, numpy as np
A = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
B = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]])
def lab(c): c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); return np.cbrt(c @ A.T) @ B.T
def rgb(o): c = ((o @ np.linalg.inv(B).T) ** 3) @ np.linalg.inv(A).T; c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
S = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def calm(c, hue=.46, chroma=.13, even=.52, lift=.10):
    """pink skin goes toward a natural hue; what is redder than normal skin (blotches) is pulled back to it; lips are kept by their darker tone"""
    o = lab(c); L, C, h = o[..., 0], np.hypot(o[..., 1], o[..., 2]), np.degrees(np.arctan2(o[..., 2], o[..., 1]))
    k = S(L, .62, .70); w = S(h, 20 - 14 * k, 33 - 15 * k) * (1 - S(h, 48, 62)) * S(C, .035, .07) * (1 - S(C, .19, .24)) * S(L, .28, .45); C1 = C * (1 - chroma * w); more = np.maximum(0, C1 - .070) * w
    h2 = np.radians(h + hue * w * (52 - h)); C2 = C1 - even * more; return rgb(np.stack([L + .006 * w + lift * more, C2 * np.cos(h2), C2 * np.sin(h2)], -1))
if __name__ == '__main__':
    n = 64; g = np.linspace(0, 1, n); b, gr, r = np.meshgrid(g, g, g, indexing='ij'); t = calm(np.stack([r, gr, b], -1).reshape(-1, 3)); open(sys.argv[1], 'w').write(f'TITLE "calm skin"\nLUT_3D_SIZE {n}\n' + '\n'.join('%.6f %.6f %.6f' % tuple(x) for x in t) + '\n'); print(sys.argv[1], len(t))
