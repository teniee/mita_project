"""The video transformer of LTX-2.5, run block by block from a GGUF file on a processor with AMX."""
import ctypes as C, json, os, threading, queue, time, math
import numpy as np
from gguf import GGUFReader

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = C.CDLL(HERE + '/libdit.so')
P = C.c_void_p; I = C.c_long
L.big_alloc.restype = P; L.big_alloc.argtypes = [C.c_size_t]
L.pack_q8.argtypes = [P, I, I, P]; L.pack_bf16.argtypes = [P, I, I, P]
L.linear.argtypes = [P, I, I, P, I, P, P]; L.feedforward.argtypes = [P, I, I, I, P, P, P, P, P]
class AW(C.Structure): _fields_ = [(n, P) for n in 'q k v o g bq bk bv bo bg nq nk'.split()]
L.attention.argtypes = [P, I, I, P, I, I, I, C.c_int, P, P, P, P, P, P]
L.norm_mod.argtypes = [P, I, I, P, P, P, P]; L.mod.argtypes = [P, I, I, P, P, P, P]; L.add_gated.argtypes = [P, P, I, I, P, P]
if L.amx_init() != 0: raise SystemExit('no matrix unit')

def a(x):
    if x is None: return None
    assert x.flags.c_contiguous; return x.ctypes.data
def big(n, dtype=np.uint8):
    n = int(n); p = L.big_alloc(n); return np.ctypeslib.as_array(C.cast(p, C.POINTER(C.c_uint8)), (n,)).view(dtype)

class Pool:
    """float32 work arrays that keep their memory between calls"""
    def __init__(s): s.m = {}
    def __call__(s, name, *shape):
        n = int(np.prod(shape)); b = s.m.get(name)
        if b is None or b.size < n: b = s.m[name] = big(n * 4, np.float32)
        return b[:n].reshape(shape)
W = Pool()

class Model:
    ATT = {'attn1': (4096, 4096, 4096, 128), 'attn2': (4096, 4096, 4096, 128), 'audio_attn1': (2048, 2048, 2048, 64), 'audio_attn2': (2048, 2048, 2048, 64),
           'audio_to_video_attn': (4096, 2048, 2048, 64), 'video_to_audio_attn': (2048, 4096, 2048, 64)}
    TAB = 'scale_shift_table audio_scale_shift_table prompt_scale_shift_table audio_prompt_scale_shift_table scale_shift_table_a2v_ca_video scale_shift_table_a2v_ca_audio'.split()
    def __init__(s, path, keep_gb=8.0):
        r = GGUFReader(path); s.path = path; s.cfg = json.loads(r.fields['config'].contents())
        s.t = {t.name: (int(t.data_offset), int(t.n_bytes), t.tensor_type.name, tuple(int(x) for x in t.shape[::-1])) for t in r.tensors}; del r
        s.f = open(path, 'rb', buffering=0); s.n = 48; s.small = {}; s.keep = {}
        s.span = []
        for b in range(s.n):
            v = [x for k, x in s.t.items() if k.startswith('transformer_blocks.%d.' % b)]
            big_ = [x for x in v if x[2] == 'Q8_0']; lo = min(x[0] for x in big_); hi = max(x[0] + x[1] for x in big_); s.span.append((lo, hi))
        s.direct = os.open(path, os.O_RDONLY | os.O_DIRECT); s.room = keep_gb * 1e9
        s.psize = sum(int(np.prod(x[3])) * 2 for k, x in s.t.items() if k.startswith('transformer_blocks.0.') and x[2] == 'Q8_0')
        s.buf = [big(s.psize + (1 << 20)) for _ in range(2)]
        for b in range(s.n):   # small tensors stay in memory
            d = {}
            for k, x in s.t.items():
                if k.startswith('transformer_blocks.%d.' % b) and x[2] != 'Q8_0': d[k.split('.', 2)[2]] = s.get(k)
            s.small[b] = d
    def raw(s, name):
        o, n, ty, sh = s.t[name]; s.f.seek(o); b = s.f.read(n); assert len(b) == n; return b, ty, sh
    def get(s, name):
        """any tensor as float32"""
        b, ty, sh = s.raw(name)
        if ty == 'F32': return np.frombuffer(b, np.float32).reshape(sh).copy()
        if ty == 'BF16': return (np.frombuffer(b, np.uint16).astype(np.uint32) << 16).view(np.float32).reshape(sh)
        from gguf.quants import dequantize; from gguf import GGMLQuantizationType as Q
        return dequantize(np.frombuffer(b, np.uint8).reshape(sh[0], -1), Q[ty]).reshape(sh)
    def fetch(s, b):
        """the packed raw bytes of a block: from memory or straight from disk"""
        if b in s.keep: return s.keep[b]
        lo, hi = s.span[b]; A = 1 << 12; lo0 = lo // A * A; n = (hi - lo0 + A - 1) // A * A
        fresh = s.room >= n
        if fresh: m = big(n); s.room -= n
        else:
            k = 'raw%d' % (b % 2); m = s.__dict__.get(k)
            if m is None or m.size < n: m = big(max(h - l for l, h in s.span) + 2 * A); s.__dict__[k] = m
        mv = memoryview(m)[:n]; got = 0; step = 1 << 25
        while got < n:
            r = os.preadv(s.direct, [mv[got:min(n, got + step)]], lo0 + got)
            if r <= 0: break
            got += r
        assert got >= hi - lo0, (got, hi - lo0)
        if fresh: s.keep[b] = m
        return m
    def load(s, b, slot, m=None):
        """unpack block b into slot; returns addresses"""
        m = s.fetch(b) if m is None else m; lo0 = s.span[b][0] // 4096 * 4096; buf = s.buf[slot]; o = 0; W_ = {}; pre = 'transformer_blocks.%d.' % b
        for k, x in s.t.items():
            if k.startswith(pre) and x[2] == 'Q8_0':
                out, inn = x[3]; L.pack_q8(m.ctypes.data + x[0] - lo0, out, inn, buf.ctypes.data + o); W_[k[len(pre):]] = buf.ctypes.data + o; o += out * inn * 2
        sm = s.small[b]; g = {}
        for at in s.ATT:
            w = sm[at + '.to_gate_logits.weight']; key = (b, at)
            if key not in s.keep:
                q = big(w.size * 2 + 64, np.uint16); u = (w.view(np.uint32) >> 16).astype(np.uint16).copy(); L.pack_bf16(a(u), w.shape[0], w.shape[1], a(q)); s.keep[key] = q
            g[at] = s.keep[key].ctypes.data
        return W_, g, sm

def attn(name, w, xq, xk, rq, rk, out):
    WW, g, sm = w; dq, dk, inner, dh = Model.ATT[name]; f = lambda x: a(sm[name + '.' + x]); n = lambda x: WW[name + '.' + x]
    k = AW(n('to_q.weight'), n('to_k.weight'), n('to_v.weight'), n('to_out.0.weight'), g[name], f('to_q.bias'), f('to_k.bias'), f('to_v.bias'), f('to_out.0.bias'), f('to_gate_logits.bias'), f('q_norm.weight'), f('k_norm.weight'))
    L.attention(a(xq), xq.shape[0], dq, a(xk), xk.shape[0], dk, inner, 32, C.byref(k), a(rq[0]) if rq else None, a(rq[1]) if rq else None, a(rk[0]) if rk else None, a(rk[1]) if rk else None, a(out))
    return out
def nm(h, scale=None, shift=None, kind=None, out='n'):
    o = W(out, *h.shape); L.norm_mod(a(h), h.shape[0], h.shape[1], a(scale), a(shift), a(kind), a(o)); return o
def md(x, scale, shift, kind, out):
    p, q = np.ascontiguousarray(scale), np.ascontiguousarray(shift); L.mod(a(x), x.shape[0], x.shape[1], a(p), a(q), a(kind), a(out)); return out
def ff(name, w, x, out):
    WW, g, sm = w; L.feedforward(a(x), x.shape[0], x.shape[1], x.shape[1] * 4, WW[name + '.net.0.proj.weight'], a(sm.get(name + '.net.0.proj.bias')), WW[name + '.net.2.weight'], a(sm.get(name + '.net.2.bias')), a(out)); return out
def add(h, y, gate=None, kind=None): L.add_gated(a(h), a(y), h.shape[0], h.shape[1], a(gate), a(kind))

def block(w, v, au, tv, ta, T, R):
    """one block; v (Nv x 4096) and au (Na x 2048) are changed in place
    T: noise-level vectors, first index = kind of token; R: rotary tables; tv, ta: text"""
    sm = w[2]; c = lambda x: np.ascontiguousarray(x.astype(np.float32)); kv, ka = T['kv'], T['ka']
    p = c(T['v'] + sm['scale_shift_table'][None]).transpose(1, 0, 2); p = [c(p[i]) for i in range(9)]          # shift, scale, gate | mlp | text query
    q = c(T['a'] + sm['audio_scale_shift_table'][None]).transpose(1, 0, 2); q = [c(q[i]) for i in range(9)]
    add(v, attn('attn1', w, *(2 * [nm(v, p[1], p[0], kv)]), R['v'], R['v'], W('ov', *v.shape)), p[2], kv)
    add(au, attn('audio_attn1', w, *(2 * [nm(au, q[1], q[0], ka, 'na')]), R['a'], R['a'], W('oa', *au.shape)), q[2], ka)
    if tv is not None:
        pt = c(T['pv'] + sm['prompt_scale_shift_table']); qt = c(T['pa'] + sm['audio_prompt_scale_shift_table'])
        e = md(tv, pt[1:2], pt[0:1], None, W('te', *tv.shape)); ea = md(ta, qt[1:2], qt[0:1], None, W('tea', *ta.shape))
        add(v, attn('attn2', w, nm(v, p[7], p[6], kv), e, None, None, W('ov', *v.shape)), p[8], kv)
        add(au, attn('audio_attn2', w, nm(au, q[7], q[6], ka, 'na'), ea, None, None, W('oa', *au.shape)), q[8], ka)
    # sound <-> picture: scale and shift of either side, for either direction
    x = c(T['cv'] + sm['scale_shift_table_a2v_ca_video'][None, :4]); y = c(T['ca'] + sm['scale_shift_table_a2v_ca_audio'][None, :4])
    gv = c(T['gv'] + sm['scale_shift_table_a2v_ca_video'][None, 4:])[:, 0]; ga = c(T['ga'] + sm['scale_shift_table_a2v_ca_audio'][None, 4:])[:, 0]
    k1, k2 = T.get('ckv'), T.get('cka'); nv, na = nm(v, out='n'), nm(au, out='na'); mv, ma = W('mv', *v.shape), W('ma', *au.shape); m = md
    m(nv, x[:, 0], x[:, 1], k1, mv); m(na, y[:, 0], y[:, 1], k2, ma); add(v, attn('audio_to_video_attn', w, mv, ma, R['cv'], R['ca'], W('ov', *v.shape)), c(gv), k1)
    m(nv, x[:, 2], x[:, 3], k1, mv); m(na, y[:, 2], y[:, 3], k2, ma); add(au, attn('video_to_audio_attn', w, ma, mv, R['ca'], R['cv'], W('oa', *au.shape)), c(ga), k2)
    add(v, ff('ff', w, nm(v, p[4], p[3], kv), W('ov', *v.shape)), p[5], kv)
    add(au, ff('audio_ff', w, nm(au, q[4], q[3], ka, 'na'), W('oa', *au.shape)), q[5], ka)
