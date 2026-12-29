"""enlarge the pictures four times (Real-ESRGAN, see paycheck-vs-the-month/sh/esr.py) and keep them 1500 wide.  up.py part parts"""
import sys, os, time; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/../paycheck-vs-the-month/sh'); import esr, torch; from PIL import Image
torch.set_num_threads(2); part, parts = int(sys.argv[1]), int(sys.argv[2]); L = [f'd_she{k}' for k in range(6)] + [f'c_he{k}' for k in range(6)] + [f'c_things{k}' for k in range(6)]; n = esr.Net('realesrgan-x4plus')
for f in L[part::parts]:
    t = time.time(); o = esr.up(n, Image.open(f'{H}/img/{f}.png')); o = o.resize((1500, round(o.height * 1500 / o.width)), Image.LANCZOS); o.save(f'{H}/up/{f[2:]}.png', compress_level=6); print(f, o.size, round(time.time() - t, 1), 's', flush=True)
