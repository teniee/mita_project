"""where the top of the hair is in every frame (pixels of the 1420 x 1290 picture), so that things can sit on it"""
import glob, json, os, numpy as np; from PIL import Image; D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; R = {}
for f in sorted(glob.glob(D + 'stk/*/*.webp')):
    a = np.asarray(Image.open(f))[..., 3][:, 420:1000]; row = np.where((a > 200).sum(1) > 70)[0][0]; xs = np.where(a[row + 25] > 200)[0]; R[f'{f.split("/")[-2]}/{f.split("/")[-1][:4]}'] = [int(row), int(420 + xs.mean())]
open(D + 'film/tops.js', 'w').write('const TOPS = ' + json.dumps(R, separators=(',', ':')) + ';\n'); print(len(R), {k: v for k, v in R.items() if k.endswith('/0000') or k.endswith('/1000')})
