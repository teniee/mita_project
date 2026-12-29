"""a stretch of a sharp take with calmer skin, coded anew, so that the next take does not copy the redness: tone.py <take> <first frame> [table] [letter] -> out/<take><letter>.mkv, .npz (57 frames, 8 latent frames)"""
import sys, os, subprocess, time, numpy as np
import ltx
src, f0 = sys.argv[1], int(sys.argv[2]); lut = sys.argv[3] if len(sys.argv) > 3 else 'skin.cube'; x = sys.argv[4] if len(sys.argv) > 4 else 'c'; assert f0 % 8 == 0; o = f'out/{src}{x}.npz'; assert not os.path.exists(o), o; t = time.time()
q = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', f'out/{src}.mkv'], capture_output=True, text=True).stdout.strip().split(','); w, h = int(q[0]), int(q[1])
d = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'out/{src}.mkv', '-vf', f"trim=start_frame={f0}:end_frame={f0 + 57},setpts=PTS-STARTPTS,lut3d=file={lut}:interp=tetrahedral,format=rgb24", "-fps_mode", "passthrough", "-f", "rawvideo", '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
fr = np.frombuffer(d, np.uint8).reshape(-1, h, w, 3); assert len(fr) == 57, len(fr); print('pictures', fr.shape, f'{time.time()-t:.0f} s', flush=True)
z = np.load(f'out/{src}.npz'); F, H, W, Na = (int(x) for x in z['shape']); v = np.zeros((F, H * W, 128), np.float32)
hv, hs = ltx.encode(fr[:41]); assert hs == (6, H, W), hs; k = f0 // 8; v[k:k + 6] = hv.reshape(6, H * W, 128); old = z['v'].reshape(F, H * W, 128)
for q in range(6): a, b = v[k + q].ravel(), old[k + q].ravel(); print(f'latent {q}: agreement with the original {np.corrcoef(a, b)[0, 1]:.3f}, size {a.std():.3f} / {b.std():.3f}', flush=True)
np.savez(o, v=v.reshape(-1, 128), a=z['a'], shape=z['shape'], sel=np.arange(k + 1, k + 6)); full = np.zeros((8 * F - 7, h, w, 3), np.uint8); full[f0:f0 + 57] = fr
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-n', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', '24', '-i', '-', '-c:v', 'libx264rgb', '-crf', '0', '-preset', 'veryfast', f'out/{src}{x}.mkv'], stdin=subprocess.PIPE); p.stdin.write(full.tobytes()); p.stdin.close(); assert p.wait() == 0; print(f'{o}: {time.time()-t:.0f} s')
