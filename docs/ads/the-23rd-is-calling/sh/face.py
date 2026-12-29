"""478 points of the face (MediaPipe Face Landmarker) of every picture -> face/<name>.npy, plus out/face.jpg to look at them.  face.py face_landmarker.task name ..."""
import sys, os, numpy as np, cv2, mediapipe as mp; from mediapipe.tasks.python import vision; from mediapipe.tasks.python.core.base_options import BaseOptions; H = os.environ.get('FILM', os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'; [os.makedirs(H + d, exist_ok=True) for d in ('face', 'out')]
F = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=sys.argv[1]), num_faces=1, min_face_detection_confidence=.2, min_face_presence_confidence=.2))
S = []
for n in sys.argv[2:]:
    im = cv2.imread(H + f'tile/d_{n}.png')[..., ::-1]; im = cv2.resize(im, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC); r = F.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=im.copy())); h, w = im.shape[:2]
    if not r.face_landmarks: print(n, 'no face'); continue
    p = np.array([[q.x, q.y] for q in r.face_landmarks[0]]); np.save(H + f'face/{n}.npy', p); v = im.copy()
    for j, (x, y) in enumerate(p): cv2.circle(v, (int(x * w), int(y * h)), 3 if j in (13, 14, 61, 291, 78, 308, 0, 17, 152, 159, 145, 386, 374) else 1, (255, 0, 0) if j in (13, 14, 78, 308) else (0, 255, 255), -1)
    S.append(cv2.resize(v[int(.1 * h):int(.85 * h), int(.2 * w):int(.85 * w)], (490, 560))); print(n, 'mouth open', round(float(np.linalg.norm(p[13] - p[14]) / np.linalg.norm(p[10] - p[152])), 3))
R = [np.hstack(S[i:i + 6]) for i in range(0, len(S), 6)]; m = max(r.shape[1] for r in R); cv2.imwrite(H + 'out/face.jpg', np.vstack([np.pad(r, ((0, 0), (0, m - r.shape[1]), (0, 0))) for r in R])[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 85])
