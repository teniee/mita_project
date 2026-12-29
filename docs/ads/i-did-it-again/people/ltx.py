"""LTX-2.5 on a processor: picture and sound from a description, with fixed parts (start frames, earlier sound) if wanted."""
import sys, os, json, time, threading, math, re
import numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/src')
torch.set_grad_enabled(False); torch.set_num_threads(4)
DL = HERE + '/dl/ltx25/'
S1 = [1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0]
S2 = [0.909375, 0.725, 0.421875, 0.0]
CONN = dict(caption_channels=3840, text_proj_in_factor=49, video_connector_num_attention_heads=32, video_connector_attention_head_dim=128, video_connector_num_layers=8, video_connector_num_learnable_registers=128, video_gated_attn=True,
            audio_connector_num_attention_heads=32, audio_connector_attention_head_dim=64, audio_connector_num_layers=8, audio_connector_num_learnable_registers=128, audio_gated_attn=True, connector_rope_base_seq_len=4096, rope_theta=10000.0,
            rope_double_precision=True, causal_temporal_positioning=False, rope_type='split', per_modality_projections=True, video_hidden_dim=4096, audio_hidden_dim=2048, proj_bias=True)

class Net:
    def __init__(s, keep_gb=7.0):
        import dit; s.dit = dit
        from diffusers import LTX2VideoTransformer3DModel
        from diffusers.loaders.single_file_utils import convert_ltx2_transformer_to_diffusers
        s.M = dit.Model(DL + 'ltx-2.5-22b-distilled-Q8_0.gguf', keep_gb)
        with torch.device('meta'):
            s.T = LTX2VideoTransformer3DModel(num_layers=0, gated_attn=True, audio_gated_attn=True, cross_attn_mod=True, audio_cross_attn_mod=True, use_prompt_embeddings=False, rope_type='split', ff_bias=False, audio_ff_bias=True, use_prompt_adaln_single=True, use_keyframes_abs_pos_embedding=True)
        sd = {k.replace('prompt_adaln_single', 'prompt_adaln'): torch.from_numpy(np.ascontiguousarray(s.M.get(k))) for k in s.M.t if not k.startswith('transformer_blocks.') and 'connector' not in k}
        s.T.load_state_dict(convert_ltx2_transformer_to_diffusers(sd), assign=True, strict=True); s.T.eval(); c = s.T.config
        assert (c.num_attention_heads, c.attention_head_dim, c.audio_num_attention_heads, c.audio_attention_head_dim, tuple(c.vae_scale_factors), c.audio_scale_factor, c.pos_embed_max_pos, c.base_height, c.timestep_scale_multiplier) == (32, 128, 32, 64, (8, 32, 32), 4, 20, 2048, 1000), c
        s.R = {}
    def rope(s, F, H, W, Na, fps, sel=None):
        k = (F, H, W, Na, fps, None if sel is None else tuple(sel))
        if s.R.get('k') != k:
            s.R = {}; vc = s.T.rope.prepare_video_coords(1, F, H, W, 'cpu', fps=fps); ac = s.T.audio_rope.prepare_audio_coords(1, Na, 'cpu'); f = lambda r: tuple(np.ascontiguousarray(x[0].transpose(0, 1).float().numpy()) for x in r); assert vc.shape[:3] == (1, 3, F * H * W), vc.shape
            if sel is not None: vc = vc.reshape(1, 3, F, H * W, -1)[:, :, list(sel)].reshape(1, 3, len(sel) * H * W, -1)
            s.R = {'k': k, 'v': f(s.T.rope(vc)), 'a': f(s.T.audio_rope(ac)), 'cv': f(s.T.cross_attn_rope(vc[:, 0:1])), 'ca': f(s.T.cross_attn_audio_rope(ac[:, 0:1]))}
        return s.R
    def __call__(s, xv, xa, sigma, tv, ta, shape, fps=24.0, vfix=None, afix=None, blocks=None, log=None, sel=None):
        """xv (Nv x 128), xa (Na x 128) float32; vfix, afix: tokens that are already clean. Returns the velocity of both."""
        T, dit = s.T, s.dit; t = torch.tensor([sigma * 1000.0]); two = torch.tensor([sigma * 1000.0, 0.0]); R = s.rope(*shape, fps, sel); f32 = torch.float32
        ev, tev = T.time_embed(two, batch_size=2, hidden_dtype=f32); ea, tea = T.audio_time_embed(two, batch_size=2, hidden_dtype=f32); one = lambda m: m(t, batch_size=1, hidden_dtype=f32)[0].numpy()
        kv = None if vfix is None else np.ascontiguousarray(vfix.astype(np.uint8)); ka = None if afix is None else np.ascontiguousarray(afix.astype(np.uint8))
        E = dict(v=ev.reshape(2, 9, 4096).numpy(), a=ea.reshape(2, 9, 2048).numpy(), pv=one(T.prompt_adaln).reshape(2, 4096), pa=one(T.audio_prompt_adaln).reshape(2, 2048), cv=one(T.av_cross_attn_video_scale_shift).reshape(1, 4, 4096), ca=one(T.av_cross_attn_audio_scale_shift).reshape(1, 4, 2048),
                 gv=one(T.av_cross_attn_video_a2v_gate).reshape(1, 1, 4096), ga=one(T.av_cross_attn_audio_v2a_gate).reshape(1, 1, 2048), kv=kv, ka=ka)
        h = np.ascontiguousarray(T.proj_in(torch.from_numpy(xv)).numpy()); g = np.ascontiguousarray(T.audio_proj_in(torch.from_numpy(xa)).numpy()); M = s.M; n = blocks or M.n; box = {}
        def ahead(b): box[b] = M.fetch(b)
        th = None; tl = 0
        for b in range(n):
            t0 = time.time()
            if th: th.join()
            w = M.load(b, b % 2, box.pop(b, None)); tl += time.time() - t0
            th = threading.Thread(target=ahead, args=((b + 1) % M.n,)); th.start()
            dit.block(w, h, g, tv, ta, E, R)
            if log and b % 12 == 11: log(f'   block {b+1}/{n}, loading {tl:.1f} s')
        if th: th.join()
        def head(x, norm, table, emb, proj, k):
            x = norm(torch.from_numpy(x)); e = emb[torch.from_numpy(k.astype(np.int64)) if k is not None else torch.zeros(1, dtype=torch.long)]
            return proj(x * (1 + table[1] + e) + table[0] + e).numpy()
        return head(h, T.norm_out, T.scale_shift_table, tev, T.proj_out, kv), head(g, T.audio_norm_out, T.audio_scale_shift_table, tea, T.audio_proj_out, ka)

def text(name):
    """prompt features after the connectors, 1024 tokens each"""
    p = f'{HERE}/emb/{name}.npz'
    if not os.path.exists(p): connect([name])
    z = np.load(p); return np.ascontiguousarray(z['video']), np.ascontiguousarray(z['audio'])
def connect(names):
    from diffusers import LTX2TextConnectors
    from gguf import GGUFReader
    from gguf.quants import dequantize
    r = GGUFReader(DL + 'ltx-2.5-22b-distilled-Q8_0.gguf'); t = {x.name: x for x in r.tensors if 'connector' in x.name}
    with torch.device('meta'): C = LTX2TextConnectors(**CONN)
    sd = {}
    for k, x in t.items():
        n = k.replace('video_embeddings_connector', 'video_connector').replace('audio_embeddings_connector', 'audio_connector').replace('transformer_1d_blocks', 'transformer_blocks').replace('q_norm', 'norm_q').replace('k_norm', 'norm_k')
        if x.tensor_type.name == 'BF16': v = torch.from_numpy(np.array(x.data).view(np.uint16).astype(np.int32) << 16).view(torch.float32).reshape([int(i) for i in x.shape[::-1]])
        else: v = torch.from_numpy(np.array(dequantize(x.data, x.tensor_type))).reshape([int(i) for i in x.shape[::-1]])
        sd[n] = v.float()
    miss = C.load_state_dict(sd, assign=True, strict=False); left = [k for k in miss.missing_keys if 'text_proj_in' not in k]; assert not left and not miss.unexpected_keys, (left[:5], miss.unexpected_keys[:5])
    for n in names:
        z = np.load(f'{HERE}/emb/{n}.raw.npz'); T = z['video'].shape[0]; out = {}
        for m, con in (('video', C.video_connector), ('audio', C.audio_connector)):
            x = torch.zeros(1, 1024, z[m].shape[1]); x[0, 1024 - T:] = torch.from_numpy(z[m]); am = torch.zeros(1, 1, 1, 1024); am[..., :1024 - T] = -torch.finfo(torch.float32).max   # padding on the left, as the library does
            y, ma = con(x, am); assert (ma > -1e-6).all(); out[m] = y[0].float().numpy()
        np.savez(f'{HERE}/emb/{n}.npz', **out); print('text ready', n, T, {k: round(float(v.std()), 3) for k, v in out.items()}, flush=True)

def sample(net, txt, shape, sigmas, seed, xv=None, xa=None, vfix=None, vclean=None, afix=None, aclean=None, fps=24.0, log=print, save=None, sel=None, keep={}):
    """Euler steps along the straight path from noise to picture; xv, xa: normalised latents to start from (noise is mixed in); sel: only these latent frames are calculated (at their own moment), the others stay as in xv"""
    F, H, W, Na = shape; Nv = F * H * W; g = torch.Generator().manual_seed(seed); n = lambda *q: torch.randn(*q, generator=g); m = np.ones(Nv, bool) if sel is None else np.isin(np.arange(Nv) // (H * W), sel)
    ev = n(128, F, H, W).reshape(128, -1).T.contiguous().numpy()[m]; ea = n(8, Na, 16).permute(1, 0, 2).reshape(Na, 128).contiguous().numpy(); s0 = sigmas[0]
    v = ev.copy() if xv is None else s0 * ev + (1 - s0) * xv[m]; a = ea.copy() if xa is None else s0 * ea + (1 - s0) * xa
    if vfix is not None: vfix, vclean = vfix[m], vclean[m]
    def pin():
        if vfix is not None: v[vfix] = vclean[vfix]
        if afix is not None: a[afix] = aclean[afix]
    pin(); v = np.ascontiguousarray(v, np.float32); a = np.ascontiguousarray(a, np.float32); tv, ta = txt
    for i in range(len(sigmas) - 1):
        t = time.time(); s, z = sigmas[i], sigmas[i + 1]; dv, da = net(v, a, s, tv, ta, shape, fps, vfix, afix, sel=sel); v = v + (z - s) * dv; a = a + (z - s) * da; pin(); v = np.ascontiguousarray(v, np.float32); a = np.ascontiguousarray(a, np.float32)
        assert np.isfinite(v).all() and np.isfinite(a).all(); log(f'  step {i+1}/{len(sigmas)-1} noise {s:.3f}->{z:.3f}  {time.time()-t:.0f} s  spread {v.std():.3f} {a.std():.3f}')
    if sel is not None: w = xv.copy(); w[m] = v; v = w
    if save: np.savez(save, v=v, a=a, shape=np.array(shape), sel=np.array([] if sel is None else sel), **keep)
    return v, a

# --- picture and sound coders ---------------------------------------------------------------------------------------
_c = {}
def coder(name):
    if name in _c: return _c[name]
    from safetensors.torch import load_file
    from diffusers import AutoencoderKLLTX2Video, AutoencoderKLLTX2Audio, LTX2LatentUpsamplerModel
    from diffusers.pipelines.ltx2.vocoder import LTX2VocoderWithBWE
    if name == 'video':
        sd = load_file(DL + 'ltx-2.5-video-vae-conv-bf16.safetensors'); m = AutoencoderKLLTX2Video(block_out_channels=(256, 512, 1024, 1024), decoder_block_out_channels=(256, 512, 512, 1024), layers_per_block=(4, 6, 4, 2, 2), decoder_layers_per_block=(4, 6, 4, 2, 2), spatio_temporal_scaling=(True,) * 4,
            decoder_spatio_temporal_scaling=(True,) * 4, decoder_inject_noise=(False,) * 5, downsample_type=('spatial', 'temporal', 'spatiotemporal', 'spatiotemporal'), upsample_type=('spatiotemporal', 'spatiotemporal', 'temporal', 'spatial'), upsample_residual=(False,) * 4, upsample_factor=(2, 2, 1, 2),
            timestep_conditioning=False, encoder_causal=True, decoder_causal=False, encoder_spatial_padding_mode='zeros', decoder_spatial_padding_mode=os.environ.get('PADMODE', 'zeros'))
        up = {0: 'mid_block', 1: 'up_blocks.0.upsamplers.0', 2: 'up_blocks.0', 3: 'up_blocks.1.upsamplers.0', 4: 'up_blocks.1', 5: 'up_blocks.2.upsamplers.0', 6: 'up_blocks.2', 7: 'up_blocks.3.upsamplers.0', 8: 'up_blocks.3'}; dn = {i: v.replace('up_blocks', 'down_blocks').replace('upsamplers', 'downsamplers') for i, v in
              {0: 'up_blocks.0', 1: 'up_blocks.0.upsamplers.0', 2: 'up_blocks.1', 3: 'up_blocks.1.upsamplers.0', 4: 'up_blocks.2', 5: 'up_blocks.2.upsamplers.0', 6: 'up_blocks.3', 7: 'up_blocks.3.upsamplers.0', 8: 'mid_block'}.items()}; new = {}
        for k, v in sd.items():
            k = re.sub(r'^decoder\.up_blocks\.(\d+)', lambda q: 'decoder.' + up[int(q[1])], k); k = re.sub(r'^encoder\.down_blocks\.(\d+)', lambda q: 'encoder.' + dn[int(q[1])], k)
            new[k.replace('res_blocks', 'resnets').replace('per_channel_statistics.mean-of-means', 'latents_mean').replace('per_channel_statistics.std-of-means', 'latents_std')] = v
        m.load_state_dict(new, strict=True); m = m.to(torch.bfloat16)
    elif name in ('audio', 'voice'):
        sd = load_file(DL + 'ltx-2.5-audio-vae-bf16.safetensors')
        if name == 'audio':
            m = AutoencoderKLLTX2Audio(); sd = {k[10:].replace('per_channel_statistics.mean-of-means', 'latents_mean').replace('per_channel_statistics.std-of-means', 'latents_std'): v.float() for k, v in sd.items() if k.startswith('audio_vae.')}; m.load_state_dict(sd, strict=True); m = m.float()
        else:
            m = LTX2VocoderWithBWE(); want = set(m.state_dict()); new = {}
            for k, v in sd.items():
                if not k.startswith('vocoder.'): continue
                k = k[8:]; k = k.replace('.ups.', '.upsamplers.').replace('.resblocks.', '.resnets.').replace('.conv_pre.', '.conv_in.').replace('.conv_post.', '.conv_out.').replace('.act_post.', '.act_out.').replace('.downsample.lowpass.filter', '.downsample.filter')
                new[k] = v.float()
            r = m.load_state_dict(new, strict=False); left = [k for k in r.missing_keys]; assert not left and all('inverse_basis' in k for k in r.unexpected_keys), (left[:8], r.unexpected_keys[:8]); m = m.float()
    elif name == 'up':
        sd = load_file(DL + 'ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors'); m = LTX2LatentUpsamplerModel(in_channels=128, mid_channels=1024, num_blocks_per_stage=4, dims=3, spatial_upsample=True, temporal_upsample=False, rational_spatial_scale=2.0, use_rational_resampler=False); m.load_state_dict(sd, strict=True); m = m.to(torch.bfloat16)
    m.eval(); _c[name] = m; return m
def grid(v, shape): F, H, W, _ = shape; return torch.from_numpy(np.ascontiguousarray(v)).T.reshape(1, 128, F, H, W)
def flat(x): return np.ascontiguousarray(x[0].reshape(128, -1).T.float().numpy())
def real(m, z): return z * m.latents_std.view(1, -1, 1, 1, 1).float() + m.latents_mean.view(1, -1, 1, 1, 1).float()
def norm(m, z): return (z.float() - m.latents_mean.view(1, -1, 1, 1, 1).float()) / m.latents_std.view(1, -1, 1, 1, 1).float()
_f = {}
def frames(v, shape, keep=None, most=21):
    """latents -> pictures (F x H x W x 3, 8 bit) with my own decoder, closer to the exact result than the library in bf16; keep: (first, last) latent frame wanted, the others stay black; long takes at full size go in parts"""
    import fastvae
    if 'd' not in _f: _f['d'] = fastvae.Decoder(DL + 'ltx-2.5-video-vae-conv-bf16.safetensors')
    d = _f['d']; F, H, W, _ = shape; z = v.reshape(F, H, W, 128) * d.std + d.mean; dec = lambda q: np.concatenate(list(d(np.ascontiguousarray(q)))); a, b = keep or (0, F - 1)
    if H * W < 300 or (F <= most + 1 and keep is None): return dec(z)
    out = np.zeros((8 * F - 7, H * 32, W * 32, 3), np.uint8); i = a
    while i <= b:   # 6 latent frames of context before, 3 behind
        s = max(0, i - 6); e = min(F - 1, s + most - 1, b + 3); last = b if e >= b else e - 3; p = dec(z[s:e + 1]); g0, g1 = max(0, 8 * i - 7), 8 * last; out[g0:g1 + 1] = p[g0 - 8 * s:g1 - 8 * s + 1]; i = last + 1
    return out
def encode(fr):
    """pictures (F x H x W x 3, 8 bit, F = 8k+1) -> normalised latents, tokens x 128"""
    m = coder('video'); x = torch.from_numpy(fr).float().permute(3, 0, 1, 2)[None] / 127.5 - 1; z = m.encode(x.to(torch.bfloat16), return_dict=False)[0].mode(); return flat(norm(m, z)), tuple(z.shape[2:])
def wave(a):
    """sound latents -> 48 kHz stereo"""
    m = coder('audio'); z = torch.from_numpy(a)[None] * m.latents_std.float() + m.latents_mean.float(); z = z.unflatten(2, (-1, 16)).transpose(1, 2); mel = m.decode(z, return_dict=False)[0]; return coder('voice')(mel)[0].float().numpy().T
def upscale(v, shape):
    m, u = coder('video'), coder('up'); z = u(real(m, grid(v, shape)).to(torch.bfloat16)); F, H, W, Na = shape; return flat(norm(m, z)), (F, H * 2, W * 2, Na)
def write(path, fr, wav, fps=24, crf=14):
    """film with sound; crf 0 = without any loss, kept in RGB"""
    import subprocess, soundfile
    h, w = fr.shape[1:3]; d = os.path.splitext(path)[0]; soundfile.write(d + '.wav', wav, 48000, subtype='FLOAT')
    c = ['-c:v', 'libx264rgb', '-crf', '0', '-preset', 'veryfast'] if crf == 0 else ['-c:v', 'libx264', '-crf', str(crf), '-preset', 'medium', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709']
    a = ['-c:a', 'pcm_f32le'] if crf == 0 else ['-c:a', 'aac', '-b:a', '192k']
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(fps), '-i', '-', '-i', d + '.wav', *c, *a, path], stdin=subprocess.PIPE)
    p.stdin.write(fr.tobytes()); p.stdin.close(); assert p.wait() == 0
def read(path, a=0, b=None):
    """frames a..b of a film as 8-bit RGB"""
    import subprocess
    q = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip().split(','); w, h = int(q[0]), int(q[1])
    d = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout; f = np.frombuffer(d, np.uint8).reshape(-1, h, w, 3); return f[a:b].copy()
