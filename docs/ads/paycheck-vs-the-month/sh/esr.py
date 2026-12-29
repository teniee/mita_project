"""Real-ESRGAN x4 (BSD-3, weights from the realesrgan-ncnn-py wheel) run by PyTorch in bf16. esr.py general|anime in.png out.png [in out ...]"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, time, zipfile, numpy as np, torch, torch.nn.functional as F; from PIL import Image
torch.set_grad_enabled(False)
Z = zipfile.ZipFile(os.environ.get('ESRGAN_WHEEL', AD + 'wheels/realesrgan_ncnn_py-2.0.0-cp312-none-manylinux1_x86_64.whl'))
class Net:
    def __init__(s, name, dt=torch.bfloat16):
        s.dt = dt; b = Z.read(f'realesrgan_ncnn_py/models/{name}.bin'); p = 0; s.L = []
        ch = {}
        for ln in Z.read(f'realesrgan_ncnn_py/models/{name}.param').decode().split('\n')[2:]:
            t = ln.split()
            if not t: continue
            ty, ni, no = t[0], int(t[2]), int(t[3]); i, o = t[4:4 + ni], t[4 + ni:4 + ni + no]; a = dict(x.split('=') for x in t[4 + ni + no:]); w = None
            if ty == 'Convolution':
                out, k, n = int(a['0']), int(a['1']), int(a['6']); assert b[p:p + 4].hex() == '476b3001', ln; p += 4
                W = np.frombuffer(b, np.float16, n, p).astype(np.float32).reshape(out, -1, k, k); p += (n * 2 + 3) // 4 * 4; B = np.frombuffer(b, np.float32, out, p).copy(); p += out * 4
                w = (torch.from_numpy(W).to(dt).to(memory_format=torch.channels_last), torch.from_numpy(B).to(dt), int(a.get('4', 0)), float(a['-23310'].split(',')[1]) if a.get('9') == '2' else None)
            s.L.append((ty, i, o, a, w))
        assert p == len(b), (p, len(b))
    def __call__(s, x):
        v = {}; use = {}
        for _, i, _, _, _ in s.L:
            for n in i: use[n] = use.get(n, 0) + 1
        for ty, i, o, a, w in s.L:
            I = [v[n] for n in i]
            if ty == 'Input': r = [x.to(s.dt).contiguous(memory_format=torch.channels_last)]
            elif ty == 'Split': r = [I[0]] * len(o)
            elif ty == 'Concat': r = [torch.cat(I, 1)]
            elif ty == 'Convolution':
                y = F.conv2d(I[0], w[0], w[1], padding=w[2]); r = [y if w[3] is None else F.leaky_relu_(y, w[3])]
            elif ty == 'Eltwise': c = [float(q) for q in a['-23301'].split(',')[1:]]; r = [I[0] * c[0] + I[1] * c[1]]
            elif ty == 'BinaryOp': r = [I[0] + I[1]]
            elif ty == 'Interp': r = [F.interpolate(I[0], scale_factor=2, mode='nearest')]
            else: raise ValueError(ty)
            for n in i: v.pop(n)
            for n, q in zip(o, r): v[n] = q
        return v['output'].float()
def up(net, im):
    x = torch.from_numpy(np.asarray(im.convert('RGB')).astype(np.float32) / 255).permute(2, 0, 1)[None]; x = F.pad(x, (8, 8, 8, 8), mode='reflect')
    y = net(x)[0, :, 32:-32, 32:-32].clamp(0, 1).permute(1, 2, 0).numpy(); return Image.fromarray((y * 255 + .5).astype(np.uint8))
if __name__ == '__main__':
    n = Net({'general': 'realesrgan-x4plus', 'anime': 'realesrgan-x4plus-anime'}[sys.argv[1]])
    for a, b in zip(sys.argv[2::2], sys.argv[3::2]):
        t = time.time(); o = up(n, Image.open(a)); o.save(b, compress_level=1); print(b.split('/')[-1], o.size, round(time.time() - t, 1), 's', flush=True)
