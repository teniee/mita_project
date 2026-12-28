import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import numpy as np, cv2, json; D = AD; W = 1280; ox, oy = 760, 440
b = cv2.resize(cv2.imread(D + 'up/friend5.png'), (W, W), interpolation=cv2.INTER_AREA).astype(np.float32) / 255; quad = np.array([[852.0, 652.2], [1112.5, 597.7], [1247.8, 1146.7], [964.6, 1210.3]], np.float32)
E = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)); body = np.zeros((W, W), np.uint8); cv2.fillPoly(body, [np.int32(quad)], 1)
ph = cv2.dilate(cv2.erode(body, E(26)), E(26 + 21)); dark = (b.max(2) < .30); g = cv2.GaussianBlur(b, (0, 0), 1); 
reg = np.zeros((W, W), np.uint8); cv2.fillPoly(reg, [np.int32([(66, 440), (128, 440), (150, 560), (215, 800), (330, 842), (78, 842), (50, 600)]) + (ox, oy)], 1); cv2.fillPoly(reg, [np.int32([(408, 285), (450, 280), (485, 340), (522, 365), (522, 842), (200, 842), (200, 790), (400, 760), (500, 700)]) + (ox, oy)], 1)
skin = ((g[..., 2] - g[..., 0] > .13) & (reg > 0)).astype(np.uint8); skin = cv2.morphologyEx(cv2.morphologyEx(skin, cv2.MORPH_CLOSE, E(9)), cv2.MORPH_OPEN, E(5)); n, l, s, _ = cv2.connectedComponentsWithStats(skin); skin = np.isin(l, [k for k in range(1, n) if s[k, 4] > 1500]).astype(np.uint8); skin = cv2.dilate(skin, E(3))
low = np.zeros((W, W), np.uint8); cv2.fillPoly(low, [np.int32([(110, 700), (200, 800), (480, 770), (522, 640), (522, 842), (92, 842)]) + (ox, oy)], 1); m = ph | skin | (low & (cv2.erode(cv2.dilate(skin, E(14)), E(14))))
cs = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]; m = cv2.drawContours(np.zeros_like(m), [max(cs, key=cv2.contourArea)], -1, 1, -1); al = cv2.GaussianBlur(cv2.erode(m, E(1)).astype(np.float32), (0, 0), 1.2)
# the green screen becomes a hole; the picture's own dark edge stays on top of what the page draws there
hsv = cv2.cvtColor(b, cv2.COLOR_BGR2HSV); gr = np.clip((hsv[..., 1] * ((hsv[..., 0] > 80) & (hsv[..., 0] < 165)) - .25) / .25, 0, 1) * cv2.dilate(body, E(4)); al = al * (1 - cv2.GaussianBlur(gr.astype(np.float32), (0, 0), .7)); f = b.copy(); f[..., 1] = np.minimum(f[..., 1], np.maximum(f[..., 0], f[..., 2]) + .04)
x0, y0 = 780, 520; out = np.dstack([f, al])[y0:, x0:]; cv2.imwrite(D + 'cut/phone.png', (out * 255 + .5).astype(np.uint8)); json.dump(dict(x=x0, y=y0, w=W - x0, h=W - y0, quad=(quad - (x0, y0)).round(1).tolist()), open(D + 'cut/phone.json', 'w'))
o = f * al[..., None] + np.array([.4, .8, 1.]) * (1 - al[..., None]); cv2.imwrite(D + 'out/phone.jpg', (o[oy:, ox:] * 255).clip(0, 255).astype(np.uint8))
