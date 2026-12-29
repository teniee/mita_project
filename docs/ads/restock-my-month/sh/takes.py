"""The chosen takes: soft voice (a blend of two), a little slower than talking."""
import sys, os, numpy as np, soundfile as sf; from scipy.signal import resample_poly
# MITA_VOICE_TOOLS: a folder with voice/tts.py (Kokoro-82M) and ad/sh/v3.py
SP = os.environ.get('MITA_VOICE_TOOLS', ''); sys.path[:0] = [SP + '/voice', SP + '/ad/sh', os.path.dirname(os.path.abspath(__file__))]; import tts; from voice import LINES
L = dict(LINES); L.pop('cta'); L['plans'] = "mˈitə plˈænz ɪt, dˈA bI dˈA."; L['cta'] = "tɹˈI ðə plˈʌɡˌɪn ɪn ʧˈæt ʤˌi pˌi tˈi."
SPEED = dict(hello=.9, bills=.95, save=.9, treats=.95, fun=.94, big=.95, room=.92, done=.9, plans=.98, cta=.98); v = tts.Voice(4)
for k, ph in L.items():
    x = v.say(ph, {'af_heart': .55, 'af_nicole': .45}, SPEED[k]); e = np.convolve(np.abs(x), np.ones(240) / 240, 'same'); on = np.where(e > .012 * e.max())[0]; x = x[max(0, on[0] - 480):on[-1] + 2400]; n = 480; x[:n] *= np.linspace(0, 1, n) ** 2; x[-n * 3:] *= np.linspace(1, 0, n * 3) ** 2
    sf.write(f'{SP}/month/voice/final/{k}.flac', resample_poly(x, 2, 1), 48000); print(k, round(len(x) / 24000, 2), end=' | ')
print()
