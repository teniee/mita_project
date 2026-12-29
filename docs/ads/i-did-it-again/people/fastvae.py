"""Picture decoder of LTX-2.5 on the processor's matrix unit: latents (F x H x W x 128, real scale) -> 8-bit pictures."""
import os, json, struct, ctypes as C, numpy as np, time
HERE = os.path.dirname(os.path.abspath(__file__)); L = C.CDLL(HERE + '/libconv.so'); P = C.c_void_p; I = C.c_long
L.packed_size.restype = I; L.packed_size.argtypes = [I] * 4; L.pack_conv.argtypes = [P, I, I, P]; L.pack_pic.argtypes = [P, I, I, I, I, C.c_int, C.c_float, P]
L.conv3.argtypes = [P, I, I, I, I, P, I, P, P, C.c_int, C.c_int]; L.shuffle.argtypes = [P, I, I, I, I, C.c_int, C.c_int, P]; assert L.amx_init() == 0
def al(shape, dt):
    """memory that starts at a multiple of 64 bytes"""
    n = int(np.prod(shape)) * np.dtype(dt).itemsize; b = np.empty(n + 64, np.uint8); o = -b.ctypes.data % 64; return b[o:o + n].view(dt).reshape(shape)
class Pool:
    def __init__(s): s.b = {}
    def __call__(s, name, shape, dt=np.float32):
        n = int(np.prod(shape)) * np.dtype(dt).itemsize
        if name not in s.b or s.b[name].size < n: s.b[name] = None; s.b[name] = al((n,), np.uint8)
        return s.b[name][:n].view(dt).reshape(shape)
class Decoder:
    def __init__(s, path, log=None):
        f = open(path, 'rb'); n = struct.unpack('<Q', f.read(8))[0]; h = json.loads(f.read(n)); s.w = {}; s.pool = Pool(); s.log = log; mm = np.memmap(path, np.uint8, 'r')
        get = lambda k: np.ascontiguousarray(mm[8 + n + h[k]['data_offsets'][0]:8 + n + h[k]['data_offsets'][1]]).view(np.uint16).reshape(h[k]['shape'])
        fl = lambda a: (a.astype(np.uint32) << 16).view(np.float32); s.std, s.mean = fl(get('per_channel_statistics.std-of-means')), fl(get('per_channel_statistics.mean-of-means'))
        for k in h:
            if k.startswith('decoder.') and k.endswith('.conv.weight'):
                w = get(k); O, Ci = w.shape[:2]; op = (O + 31) // 32; assert Ci % 32 == 0 and w.shape[2:] == (3, 3, 3); p = al((op * 27 * Ci // 32 * 1024,), np.uint16); w = np.ascontiguousarray(w); L.pack_conv(w.ctypes.data, O, Ci, p.ctypes.data)
                b = al((op * 32,), np.float32); b[:] = 0; b[:O] = fl(get(k[:-6] + 'bias')); s.w[k[8:-12]] = (p, b, O, Ci)
        assert not [k for k in h if k.startswith('decoder.') and k[8:].rsplit('.conv.', 1)[0] not in s.w], 'unknown weights'
    def conv(s, name, x, act, y=None, add=False, out='h'):
        p, b, O, Ci = s.w[name]; T, H, W, c = x.shape; assert c == Ci, (name, x.shape); q = s.pool('P', (L.packed_size(T, H, W, c),), np.uint16); t = time.time()
        L.pack_pic(x.ctypes.data, T, H, W, c, int(act), 1e-8, q.ctypes.data); t1 = time.time()
        if y is None: y = s.pool(out, (T, H, W, O))
        L.conv3(q.ctypes.data, T, H, W, c, p.ctypes.data, O, b.ctypes.data, y.ctypes.data, int(add), 256); t2 = time.time()
        if s.log is not None: s.log.append((name, x.shape, O, t1 - t, t2 - t1, 2 * 27 * O * c * T * H * W / (t2 - t1) / 1e12))
        return y
    def res(s, block, n, x):
        for i in range(n): s.conv(f'up_blocks.{block}.res_blocks.{i}.conv1', x, True); s.conv(f'up_blocks.{block}.res_blocks.{i}.conv2', s.pool('h', x.shape), True, y=x, add=True)
        return x
    def up(s, block, x, a, b, out):
        y = s.conv(f'up_blocks.{block}.conv', x, False, out='h'); T, H, W, O = y.shape; z = s.pool(out, (T * a - a + 1, H * b, W * b, O // (a * b * b))); L.shuffle(y.ctypes.data, T, H, W, O, a, b, z.ctypes.data); return z
    def __call__(s, z, core=32, ctx=10):
        """yields pieces of time as 8-bit pictures"""
        x = s.conv('conv_in', np.ascontiguousarray(z, np.float32), False, out='x0'); x = s.res(0, 2, x); x = s.up(1, x, 2, 2, 'x1'); x = s.res(2, 2, x); x = s.up(3, x, 2, 2, 'x0'); x = s.res(4, 4, x); x = s.up(5, x, 2, 1, 'x1'); x = s.res(6, 6, x); s.pool.b.pop('x0')
        for t in range(0, x.shape[0], core):
            a, b = max(0, t - ctx), min(x.shape[0], t + core + ctx); y = s.up(7, x[a:b], 1, 2, 'y'); y = s.res(8, 4, y); y = s.conv('conv_out', y, True, out='o')[t - a:t - a + core]; n, H, W, _ = y.shape
            y = y.reshape(n, H, W, 3, 4, 4).transpose(0, 1, 5, 2, 4, 3).reshape(n, H * 4, W * 4, 3); yield ((np.clip(y, -1, 1) + 1) * 127.5 + .5).astype(np.uint8)
