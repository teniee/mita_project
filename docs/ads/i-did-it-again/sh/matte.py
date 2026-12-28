"""matte.py take [first last]   cuts the person out of the frames of a take: frames/<take>/00001.jpg -> frames/<take>_a/00001.png (with transparency)
the outline comes from a net (ISNet), is fitted to the picture (guided filter), held still in time (3 frames) and cleaned of the colour of the background"""
import os, sys, glob, time, numpy as np; from multiprocessing import Pool; from PIL import Image; from scipy.ndimage import uniform_filter, gaussian_filter, label, binary_dilation, zoom
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); MODEL = os.environ.get('ISNET', H + '/../ad/dl_imgly/medium.onnx'); S = None
def start():
    global S; import onnxruntime as ort; o = ort.SessionOptions(); o.intra_op_num_threads = 1; o.inter_op_num_threads = 1; S = ort.InferenceSession(MODEL, o, providers=['CPUExecutionProvider'])
def net(f):
    im = Image.open(f).convert('RGB'); x = np.asarray(im.resize((1024, 1024), Image.BILINEAR)).astype(np.float32); y = S.run(None, {S.get_inputs()[0].name: ((x - 128) / 256).transpose(2, 0, 1)[None]})[0].squeeze().astype(np.float32); y = np.clip(y, 0, 1)
    lab, n = label(y > .5)
    if n > 1: big = np.bincount(lab.ravel())[1:].argmax() + 1; y = y * binary_dilation(lab == big, iterations=24)   # only the largest piece: the person
    return y
def finish(a):
    f, ms, out = a; im = np.asarray(Image.open(f).convert('RGB')).astype(np.float32) / 255; h, w = im.shape[:2]; m = np.median(np.stack(ms), 0) if len(ms) > 2 else ms[0]; m = np.asarray(Image.fromarray(m).resize((w, h), Image.BICUBIC)); g = im @ np.array([.3, .59, .11], np.float32)
    def guided(p, r, e): b = lambda x: uniform_filter(x, 2 * r + 1, mode='nearest'); mi, mp = b(g), b(p); a = (b(g * p) - mi * mp) / (b(g * g) - mi * mi + e); return b(a) * g + b(mp - a * mi)
    q = np.clip(guided(m, 6, 6e-4), 0, 1); q = np.clip((q - .10) / .82, 0, 1); q = np.where(m > .985, 1, np.where(m < .01, 0, q))
    # colour of the background near the outline, taken out of the half transparent pixels
    B = (q < .02).astype(np.float32); d = np.stack([gaussian_filter(im[..., c] * B, 22) for c in range(3)], -1) / (gaussian_filter(B, 22)[..., None] + 1e-4); k = q[..., None]; F = np.clip((im - (1 - k) * d) / np.maximum(k, .12), 0, 1); F = np.where(k > .97, im, np.where(k > .02, F, im)); rgba = np.dstack([F, q]); Image.fromarray((rgba * 255 + .5).astype(np.uint8), 'RGBA').save(out, compress_level=1); return float(q.mean())
if __name__ == '__main__':
    k = sys.argv[1]; L = sorted(glob.glob(f'{H}/frames/{k}/*.jpg')); a, z = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1, len(L)); idx = list(range(max(1, a), min(len(L), z) + 1)); os.makedirs(f'{H}/frames/{k}_a', exist_ok=True); t = time.time()
    with Pool(4, start) as P:
        M = dict(zip(idx, P.map(net, [L[i - 1] for i in idx], chunksize=4))); t1 = time.time(); r = P.map(finish, [(L[i - 1], [M[j] for j in (i - 1, i, i + 1) if j in M], f'{H}/frames/{k}_a/{i:05d}.png') for i in idx], chunksize=2)
    print(k, len(idx), 'frames, outline %.0f s, finish %.0f s, person fills %.0f %% (%.0f to %.0f)' % (t1 - t, time.time() - t1, 100 * np.mean(r), 100 * min(r), 100 * max(r)))
