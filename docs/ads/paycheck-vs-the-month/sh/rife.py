"""RIFE 4.0 (MIT, weights from the vsrife 2.0.0 wheel): in-between frames. flow() is computed at working size, blend() can warp larger pictures with it."""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import torch, torch.nn as nn, torch.nn.functional as F, numpy as np
torch.set_grad_enabled(False)
W = AD + 'tools/vsrife_src/flownet.pkl'
def conv(i, o, k=3, s=1, p=1): return nn.Sequential(nn.Conv2d(i, o, k, s, p), nn.PReLU(o))
class B(nn.Module):
    def __init__(s, i, c):
        super().__init__(); s.conv0 = nn.Sequential(conv(i, c // 2, 3, 2, 1), conv(c // 2, c, 3, 2, 1)); s.convblock = nn.Sequential(*[conv(c, c) for _ in range(8)]); s.lastconv = nn.ConvTranspose2d(c, 5, 4, 2, 1)
    def forward(s, x, flow, scale):
        r = lambda t, k: F.interpolate(t, scale_factor=k, mode='bilinear', align_corners=False, recompute_scale_factor=False)
        x = r(x, 1 / scale)
        if flow is not None: x = torch.cat((x, r(flow, 1 / scale) / scale), 1)
        f = s.conv0(x); t = r(s.lastconv(s.convblock(f) + f), scale * 2)
        return t[:, :4] * scale * 2, t[:, 4:5]
class Net(nn.Module):
    def __init__(s): super().__init__(); s.block0, s.block1, s.block2, s.block3 = B(7, 192), B(12, 128), B(12, 96), B(12, 64)
def warp(x, f):
    n, _, h, w = f.shape; X = torch.linspace(-1, 1, w).view(1, 1, 1, w).expand(n, 1, h, w); Y = torch.linspace(-1, 1, h).view(1, 1, h, 1).expand(n, 1, h, w)
    g = torch.cat([X + f[:, :1] / ((w - 1) / 2), Y + f[:, 1:2] / ((h - 1) / 2)], 1).permute(0, 2, 3, 1)
    return F.grid_sample(x, g, mode='bilinear', padding_mode='border', align_corners=True)
net = Net(); sd = {k.replace('module.', ''): v for k, v in torch.load(W, map_location='cpu', weights_only=True).items()}
_r = net.load_state_dict({k: v for k, v in sd.items() if k.startswith('block')}, strict=False); assert not _r.missing_keys; net.eval()
def flow(a, b, t, S=(8, 4, 2, 1)):
    """a, b: float HxWx3 0..1, same size. -> flow (4 channels), mask logits"""
    h, w = a.shape[:2]; H, Wd = -(-h // 64) * 64, -(-w // 64) * 64
    T = lambda x: F.pad(torch.from_numpy(np.ascontiguousarray(x)).float().permute(2, 0, 1)[None], (0, Wd - w, 0, H - h), mode='replicate')
    i0, i1 = T(a), T(b); ts = torch.full_like(i0[:, :1], t); f = m = None; w0, w1 = i0, i1
    for k, bl in enumerate((net.block0, net.block1, net.block2, net.block3)):
        if f is None: f, m = bl(torch.cat((i0, i1, ts), 1), None, S[k])
        else:
            df, dm = bl(torch.cat((w0, w1, ts, m), 1), f, S[k]); f, m = f + df, m + dm
        w0, w1 = warp(i0, f[:, :2]), warp(i1, f[:, 2:4])
    return f[:, :, :h, :w], m[:, :, :h, :w]
def blend(a, b, f, m):
    """a, b may be larger than the flow field; any number of channels"""
    H, Wd = a.shape[:2]; h, w = f.shape[2:]; T = lambda x: torch.from_numpy(np.ascontiguousarray(x)).float().permute(2, 0, 1)[None]
    if (H, Wd) != (h, w):
        f = F.interpolate(f, size=(H, Wd), mode='bilinear', align_corners=False) * torch.tensor([Wd / w, H / h, Wd / w, H / h]).view(1, 4, 1, 1); m = F.interpolate(m, size=(H, Wd), mode='bilinear', align_corners=False)
    m = torch.sigmoid(m); return (warp(T(a), f[:, :2]) * m + warp(T(b), f[:, 2:4]) * (1 - m))[0].permute(1, 2, 0).clamp(0, 1).numpy()
