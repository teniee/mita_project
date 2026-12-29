"""Text encoder run layer by layer: weights come over the network into memory, only the results are kept."""
import sys, os, json, time, subprocess, threading, tempfile, math
import numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ThreadPoolExecutor
from transformers.models.gemma4_unified.configuration_gemma4_unified import Gemma4UnifiedTextConfig
from transformers.models.gemma4_unified.modeling_gemma4_unified import Gemma4UnifiedTextDecoderLayer, Gemma4UnifiedTextRotaryEmbedding, KVSharingDict
from transformers.masking_utils import create_causal_mask, create_sliding_window_causal_mask
URL = 'https://huggingface.co/unsloth/LTX-2.5-GGUF/resolve/main/text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors'
def head(n0, n1): return subprocess.run(['curl', '-s', '-f', '-L', '-r', f'{n0}-{n1 - 1}', URL], capture_output=True, check=True).stdout
BASE = 8 + int.from_bytes(head(0, 8), 'little'); H = json.loads(head(8, BASE)); META = H.pop('__metadata__')   # where which weight lies in the file
torch.set_num_threads(4); torch.set_grad_enabled(False)
lock = threading.Lock(); signed = [None, 0]
def link():
    with lock:
        if time.time() - signed[1] > 1500:
            r = subprocess.run(['curl', '-s', '-o', '/dev/null', '-w', '%{redirect_url}', URL], capture_output=True, text=True); assert r.stdout.startswith('https://'), r.stdout[:100]
            signed[:] = [r.stdout, time.time()]
        return signed[0]
def get(lo, hi, into=None):
    """bytes lo..hi of the data part"""
    for i in range(6):
        r = subprocess.run(['curl', '-s', '-f', '--max-time', '240', '-r', f'{BASE+lo}-{BASE+hi-1}', link()], capture_output=True)
        if r.returncode == 0 and len(r.stdout) == hi - lo:
            if into is None: return r.stdout
            into[:] = r.stdout; return
        time.sleep(1 + i); signed[1] = 0 if r.returncode == 22 else signed[1]
    raise SystemExit(f'download failed {lo} {hi} code {r.returncode} got {len(r.stdout)}')
pool = ThreadPoolExecutor(10); STEP = 48 << 20
def block(lo, hi):
    b = bytearray(hi - lo); mv = memoryview(b); return b, [pool.submit(get, o, min(hi, o + STEP), mv[o-lo:min(hi, o+STEP)-lo]) for o in range(lo, hi, STEP)]
def tensor(buf, base, name):
    d = H[name]; lo, hi = d['data_offsets']; assert d['dtype'] == 'BF16'; return torch.frombuffer(buf, dtype=torch.bfloat16, count=(hi - lo) // 2, offset=lo - base).reshape(d['shape'])
import prompts
names = sys.argv[1].split(',') if len(sys.argv) > 1 else list(prompts.P)
tj = bytes(get(*H['tokenizer_json']['data_offsets'])); cfgj = json.loads(get(*H['hf_asset__tokenizer_config.json']['data_offsets']))
from tokenizers import Tokenizer
tok = Tokenizer.from_str(tj.decode()); tok.no_padding(); tok.no_truncation()
ids = {}
for n in names:
    e = tok.encode(prompts.P[n].strip(), add_special_tokens=True).ids; bos = tok.token_to_id('<bos>')
    if e[0] != bos: e = [bos] + e
    ids[n] = e
print('tokens', {n: len(v) for n, v in ids.items()}, 'first', ids[names[0]][:6], [tok.id_to_token(i) for i in ids[names[0]][:6]], 'last', tok.id_to_token(ids[names[0]][-1]), 'config', {k: cfgj.get(k) for k in ('tokenizer_class', 'add_bos_token', 'add_eos_token', 'padding_side')}, flush=True)
cfg = Gemma4UnifiedTextConfig(**{k: v for k, v in json.loads(META['gemma_config'])['text_config'].items() if k not in ('dtype', 'model_type')}); cfg._attn_implementation = 'sdpa'
D = cfg.hidden_size
# rows of the word table
uniq = sorted({i for v in ids.values() for i in v}); lo = H['model.embed_tokens.weight']['data_offsets'][0]
rows = dict(zip(uniq, pool.map(lambda i: get(lo + i * D * 2, lo + (i + 1) * D * 2), uniq)))
scale = torch.tensor(D ** 0.5).to(torch.bfloat16)
h = {n: torch.stack([torch.frombuffer(bytearray(rows[i]), dtype=torch.bfloat16) for i in v])[None] * scale for n, v in ids.items()}
print('word table read', len(uniq), flush=True)
rot = Gemma4UnifiedTextRotaryEmbedding(config=cfg); pos, mask = {}, {}
for n in names:
    T = len(ids[n]); p = torch.arange(T)[None]; pos[n] = {t: rot(h[n], p, t) for t in set(cfg.layer_types)}
    k = dict(config=cfg, inputs_embeds=h[n], attention_mask=torch.ones(1, T, dtype=torch.long), cache=None, position_ids=p); mask[n] = {'full_attention': create_causal_mask(**k), 'sliding_attention': create_sliding_window_causal_mask(**k)}
feats = {n: np.empty((len(ids[n]), D, cfg.num_hidden_layers + 1), np.float32) for n in names}
def keep(l):
    for n in names: feats[n][:, :, l] = h[n][0].float().numpy()
keep(0); N = cfg.num_hidden_layers; span = []
for i in range(N):
    o = [H[k]['data_offsets'] for k in H if k.startswith(f'model.layers.{i}.')]; span.append((min(a for a, _ in o), max(b for _, b in o)))
q = {i: block(*span[i]) for i in range(2)}; t0 = time.time(); wait = calc = 0
for i in range(N):
    t = time.time(); buf, fs = q.pop(i); [f.result() for f in fs]; wait += time.time() - t
    if i + 2 < N: q[i + 2] = block(*span[i + 2])
    t = time.time()
    with torch.device('meta'): L = Gemma4UnifiedTextDecoderLayer(cfg, i)
    pre = f'model.layers.{i}.'; sd = {k[len(pre):]: tensor(buf, span[i][0], k) for k in H if k.startswith(pre)}
    miss = L.load_state_dict(sd, assign=True, strict=True); L.eval(); ty = cfg.layer_types[i]
    for n in names: h[n] = L(h[n], shared_kv_states=KVSharingDict(None), position_embeddings=pos[n][ty], attention_mask=mask[n][ty], position_ids=None, cache=None)
    if i < N - 1: keep(i + 1)
    calc += time.time() - t; del L, sd, buf
    if i % 8 == 7: print(f'layer {i+1}/{N}  {time.time()-t0:.0f} s, waiting for data {wait:.0f} s, calculating {calc:.0f} s', flush=True)
w = torch.frombuffer(bytearray(get(*H['model.norm.weight']['data_offsets'])), dtype=torch.bfloat16).float()
for n in names: x = h[n][0].float(); feats[n][:, :, N] = (x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + cfg.rms_norm_eps) * w).numpy()
assert all(np.isfinite(f).all() for f in feats.values())
# the same length for every word and layer, then the projection to picture and sound
X = np.concatenate([feats.pop(n) for n in names]); X *= 1 / np.sqrt((X ** 2).mean(1, keepdims=True) + 1e-6); X = torch.from_numpy(X.reshape(X.shape[0], -1)).to(torch.bfloat16); out = {}
for m, dim in (('video', 4096), ('audio', 2048)):
    k = f'text_embedding_projection.{m}_aggregate_embed.'; a, b = H[k + 'weight']['data_offsets']; W = X.shape[1] * 2; rows_ = 512; Y = []
    q = {}
    for r in range(0, dim, rows_): q[r] = None
    parts = list(q); q = {r: block(a + r * W, a + (r + rows_) * W) for r in parts[:2]}
    for j, r in enumerate(parts):
        buf, fs = q.pop(r); [f.result() for f in fs]
        if j + 2 < len(parts): q[parts[j + 2]] = block(a + parts[j + 2] * W, a + (parts[j + 2] + rows_) * W)
        w = torch.frombuffer(buf, dtype=torch.bfloat16).reshape(rows_, -1); Y.append((X @ w.T).float())
    bias = torch.frombuffer(bytearray(get(*H[k + 'bias']['data_offsets'])), dtype=torch.bfloat16).float(); out[m] = (torch.cat(Y, 1) * math.sqrt(dim / D) + bias).numpy()
o = 0
for n in names:
    T = len(ids[n]); np.savez(f'emb/{n}.raw.npz', video=out['video'][o:o+T], audio=out['audio'][o:o+T], ids=np.array(ids[n])); o += T
print(f'done {time.time()-t0:.0f} s', {n: (float(np.abs(out["video"]).mean()), float(np.abs(out["audio"]).mean())) for n in names[:1]})
