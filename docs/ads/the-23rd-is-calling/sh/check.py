"""check.py film.mp4 [mix.wav]: the sums, streams, length, stillness, flashes, loudness, shift of the sound, metadata.  look() is used by later films too"""
import json, re, subprocess, sys, io, numpy as np, soundfile as sf, pyloudnorm as pyln; from scipy.signal import resample_poly
import os; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); run = lambda *a: subprocess.run(a, capture_output=True); lut = np.arange(256) / 255; lut = np.where(lut <= .04045, lut / 12.92, ((lut + .055) / 1.055) ** 2.4).astype(np.float32)
# the sums: what the film shows against what MITA answered for the account
def sums():
    P = json.load(open(H + '/plan/month.json')); code = open(H + '/film/scenes.js').read(); D = {int(d[-2:]): (float(v['planned']), v['what'][0]) for d, v in P['days'].items()}; S = {k: float(v) for k, v in P['summary'].items()}
    tiles = {int(d): int(m) for d, m in re.findall(r"'(\d+)', '\$(\d+)', '\w+'", code)}; icons = {int(d): n for d, n in re.findall(r"(\d+): '(\w+)'", re.search(r'const ICON = .*', code).group(0))}; NAME = dict(house='Rent', phone='Phone', bulb='Electric', candle='Sandalwood candle', groceries='Groceries', car='Car loan')
    ok = tiles == {23: 85, 17: 38} and all(D[d][0] == m for d, m in tiles.items()) and all(D[d][1] == NAME[n] for d, n in icons.items()) and sum(v for v, _ in D.values()) + S['set_aside_planned'] == S['total_planned'] == S['stated_monthly_income'] and S['not_covered_by_income'] == 0
    print('tiles', tiles, '| things on', {d: D[d] for d in icons}, '| dated', sum(v for v, _ in D.values()), '+ savings', S['set_aside_planned'], '= income', S['stated_monthly_income'], '|', 'right' if ok else 'WRONG'); return [] if ok else ['sums']
def small(f, w=108): p = json.loads(run('ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height,r_frame_rate', '-of', 'json', f).stdout)['streams'][0]; h = round(w * p['height'] / p['width'] / 2) * 2; a, b = p['r_frame_rate'].split('/'); return np.frombuffer(run('ffmpeg', '-v', 'error', '-i', f, '-vf', f'scale={w}:{h}:flags=area,format=rgb24', '-f', 'rawvideo', '-').stdout, np.uint8).reshape(-1, h, w, 3), int(a) / int(b)
def gentle(v, fps, name):   # everything per 1/30 s, so films of different speed compare
    k = max(1, round(fps / 30)); u = v[::k].astype(np.float32); d = np.abs(np.diff(u, axis=0)).mean((1, 2, 3)); L = lut[v[::k]] @ np.array([.2126, .7152, .0722], np.float32); dl = np.abs(np.diff(L.mean((1, 2)))); print(f'{name}: change from frame to frame, median {np.median(d):.2f}, highest {d.max():.2f} at {d.argmax() * k / fps:.2f} s; frames that change by more than 12: {(d > 12).sum()}; largest step of the whole picture\'s light {100 * dl.max():.2f} %'); return d
def flashes(v, fps):   # brightness-difference histogram method (the published description of the broadcast test)
    Lc = lut[v]; Y = Lc @ np.array([.2126, .7152, .0722], np.float32); R, G, B = Lc[..., 0], Lc[..., 1], Lc[..., 2]; red = np.where(R / (R + G + B + 1e-6) >= .8, 1, 0) * np.maximum(0, R - G - B) * 320 / 200; out = []
    for V in (Y, red):
        x = []; q = int(.25 * V[0].size)
        for i in range(1, len(V)): dd = (V[i] - V[i - 1]).ravel(); hi = np.partition(dd, -q)[-q]; lo = np.partition(dd, q)[q]; a, m = max(hi, 0), max(-lo, 0); x.append(a if a >= m else -m)
        ext = []; acc = 0
        for i, w in enumerate(x, 1):
            if abs(w) < .004: continue
            if acc * w >= 0: acc += w
            else: ext.append((i - 1, acc)); acc = w
        ext.append((len(V) - 1, acc)); alt = []
        for e in ext:
            if abs(e[1]) >= .10 and (not alt or alt[-1][1] * e[1] < 0): alt.append(e)
        out.append(max([sum(1 for e in alt if a[0] - fps < e[0] <= a[0]) // 2 for a in alt] or [0]))
    return out
def look(F, mix, LEN):   # everything about the file itself -> what is wrong with it
    bad = []; p = json.loads(run('ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', F).stdout)
    for s in p['streams']: print({k: s.get(k) for k in ('codec_name', 'profile', 'level', 'width', 'height', 'pix_fmt', 'r_frame_rate', 'nb_frames', 'duration', 'bit_rate', 'color_space', 'color_transfer', 'color_primaries', 'color_range', 'sample_rate', 'channels') if s.get(k)})
    print('size %.1f MB, %.3f s' % (int(p['format']['size']) / 1e6, float(p['format']['duration'])), '| tags', p['format'].get('tags')); abs(float(p['format']['duration']) - LEN) < .06 or bad.append('length')
    v, fps = small(F); len(v) == round(LEN * fps) or bad.append('frame count')
    d = gentle(v, fps, 'this film'); same = int((d < .02).sum()); print('identical neighbours', same, '| empty frames', [i for i in range(len(v)) if v[i].std((0, 1)).max() < 1.2]); same < 30 or bad.append('frozen')
    f = flashes(v, fps); print('flashes in the worst second: light', f[0], ' saturated red', f[1], '(limit 3)'); max(f) <= 3 or bad.append('flashes')
    a = sf.read(io.BytesIO(run('ffmpeg', '-loglevel', 'error', '-i', F, '-f', 'wav', '-c:a', 'pcm_f32le', '-ar', '48000', '-ac', '2', '-').stdout))[0]; L = pyln.Meter(48000).integrated_loudness(a); tp = 20 * np.log10(np.abs(resample_poly(a, 4, 1, axis=0)).max()); print(f'sound {len(a) / 48000:.3f} s, {L:.1f} LUFS, true peak {tp:.2f} dB'); -15 < L < -13 or bad.append('loudness'); tp < -1 or bad.append('peak')
    if mix:
        m = sf.read(mix)[0]; n = min(len(a), len(m)); c = np.fft.irfft(np.fft.rfft(a[:n].mean(1), 2 * n) * np.conj(np.fft.rfft(m[:n].mean(1), 2 * n))); k = int(np.argmax(c)); k = k - 2 * n if k > n else k; print(f'sound is shifted by {k / 48:.2f} ms against the mix'); abs(k / 48) < 2 or bad.append('shift')
    return bad
if __name__ == '__main__':
    bad = sums() + look(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, json.loads(re.search(r'\{.*\}', open(H + '/film/tl.js').read(), re.S).group(0))['dur']); print('RESULT', 'PASS' if not bad else 'LOOK AT ' + ', '.join(bad))
