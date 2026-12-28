"""What the lettering needs to know about the picture: camera and lid at 120 moments a second, landings, places."""
import json, os, sys; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); import plan as P; import numpy as np
PW, PH, TH, SV, B = 1.0, .78, .09, .86, .17; IW, IH = 4 * PW + 3 * TH, SV + TH + 7 * PH + 6 * TH; colx = lambda c: (c - 1.5) * (PW + TH); rowy = lambda r: IH / 2 - SV - TH - PH / 2 - r * (PH + TH)   # as in tray.py
R = 120; n = round(P.BEATS * P.B * R) + 13; cams = []; lid = []
for i in range(n):
    b = i / R / P.B; x, y, w, t, _, _ = P.cam(b); cams += [round(x, 4), round(y, 4), round(w, 4), round(t, 3)]; e = b * P.B - P.T(P.LID_IN[1])
    lid.append(round(-B / 2 - P.lid_out(b), 4) if b < 6 else round(-B / 2 - P.lid_in(b) - (.03 * np.exp(-14 * e) * np.sin(30 * e) if e > 0 else 0), 4))
z = np.load(H + '/out/beads.npz'); born = z['born']; pos = z['pos']; fps = float(z['fps']); k = [next((j for j in range(int(born[i] * fps), pos.shape[0]) if pos[j, i, 2] < .30), pos.shape[0]) / fps for i in range(pos.shape[1])]; k = np.sort(k); print('beads arrive', k[0].round(2), np.median(k).round(2), k[-1].round(2))
D = dict(fps=P.FPS, frames=P.FRAMES, B=P.B, rate=R, cam=cams, lid=lid, lidz=[.355, .62], lidsize=[IW - .01, IH + B - .02], items=[dict(n=n, day=d, x=round(colx((d - 1) // 7) + x, 3), y=round(rowy((d - 1) % 7) + y, 3), b=b, s=s) for n, a, d, (x, y), s, b, *_ in P.ITEMS], end=[dict(n=n, x=x, y=y, b=b) for n, a, (x, y), s, b, _ in P.END], pill=P.PILL,
         col=[round(colx(c), 4) for c in range(4)], row=[round(rowy(r), 4) for r in range(7)], save=round(IH / 2 - SV / 2, 4), pw=PW, ph=PH, th=TH, ih=round(IH, 4), iw=IW, sv=SV, sushi=P.SUSHI, slide=P.SLIDE, pour=P.POUR, ripple=P.RIPPLE, wave=P.WAVE, beads=[round(float(x), 3) for x in k[::4]], T=P.BEATS * P.B)
open(H + '/film/data.js', 'w').write('const D = ' + json.dumps(D) + ';\n'); print(os.path.getsize(H + '/film/data.js') // 1024, 'KB', n)
