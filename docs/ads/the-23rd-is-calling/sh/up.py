"""enlarge the pictures four times (Real-ESRGAN, see paycheck-vs-the-month/sh/esr.py) and keep them 1500 wide.  up.py threads name ...   tile/d_<name>.png or c_<name>.png -> up/<name>.png"""
import sys, os, time; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/../paycheck-vs-the-month/sh'); H = os.environ.get('FILM', H); os.makedirs(H + '/up', exist_ok=True); import esr, torch; from PIL import Image
torch.set_num_threads(int(sys.argv[1])); n = esr.Net('realesrgan-x4plus')
for f in sys.argv[2:]:
    if os.path.exists(f'{H}/up/{f}.png'): continue
    src = f'{H}/tile/d_{f}.png'; src = src if os.path.exists(src) else f'{H}/tile/c_{f}.png'
    t = time.time(); o = esr.up(n, Image.open(src)); o = o.resize((1500, round(o.height * 1500 / o.width)), Image.LANCZOS); o.save(f'{H}/up/{f}.png', compress_level=4); print(f, o.size, round(time.time() - t, 1), 's', flush=True)
