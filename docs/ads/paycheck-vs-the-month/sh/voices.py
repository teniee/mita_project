"""final voices, 48 kHz mono, dry: announcer (a_*), friend (f_*), crowd (c_*, stereo).  voices.py announcer|friend|crowd"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys; sys.path[:0] = [AD + "sh", PV + 'voice']
import numpy as np, soundfile as sf, tts; from shape import shape, trim; from scipy.signal import resample_poly, butter, sosfilt
OUT = AD + "voice/final/"; v = tts.Voice(2); up = lambda a: resample_poly(a, 2, 1).astype(np.float32)
def loud(a, th=.35):
    """start and end of the loudest voiced stretch"""
    e = np.sqrt(np.convolve(a * a, np.ones(720) / 720, 'same')); k = e.argmax(); m = e > th * e.max(); i = k
    while i > 0 and m[i]: i -= 1
    j = k
    while j < len(m) - 1 and m[j]: j += 1
    return i / 24000, j / 24000
which = sys.argv[1]
if which == 'announcer':
    #      phonemes, speed, pitch, expressiveness, formant, stretch of the loudest vowel, pitch curve
    rise = lambda k: (lambda x: 1 + k * x); fall = lambda k: (lambda x: 1 + k * (1 - x) - k * .5)
    A = {"payday": ("pˈAdˌA!", 1.12, .90, 1.5, .94, 1.0, rise(.12)), "paycheck": ("pˈAʧˌɛk!", 1.0, .84, 1.4, .92, 1.0, None), "versus": ("vˈɜɹsəs!", 1.05, .84, 1.3, .92, 1.0, None), "month": ("ðə mˈʌnθ!", .95, .82, 1.4, .92, 1.55, fall(.16)), "fight": ("fˈIt!", .92, .86, 1.5, .92, 1.75, rise(.12)),
         "car": ("kˈɑɹ ɹᵻpˈɛɹ!", 1.10, .86, 1.4, .93, 1.0, None), "vet": ("vˈɛt bˈɪl!", 1.06, .88, 1.45, .93, 1.0, None), "birthday": ("bˈɜɹθdˌA!", 1.05, .90, 1.5, .93, 1.0, None), "wedding": ("wˈɛdɪŋ!", 1.10, .90, 1.5, .93, 1.0, None), "sale": ("bˈɪɡ sˈAl!", 1.25, .93, 1.5, .93, 1.0, None), "concert": ("kˈɑnsəɹt!", 1.20, .96, 1.5, .93, 1.0, None), "takeout": ("tˈAkˌWt!", 1.12, 1.0, 1.6, .93, 1.0, rise(.1)),
         "day23": ("dˈA twˈɛnti θɹˈi.", .92, .78, 1.0, .92, 1.0, None), "ko": ("kˈA ˈO!", .80, .80, 1.4, .90, 1.5, fall(.22)), "round2": ("ɹˈWnd tˈu!", 1.0, .88, 1.5, .93, 1.25, rise(.14)), "cleared": ("mˈʌnθ klˈɪɹd!", .90, .90, 1.5, .93, 1.35, rise(.12))}
    for k, (ph, sp, pt, ex, fo, stx, cu) in A.items():
        a = v.say(ph, "am_fenrir", sp); a = np.concatenate([np.zeros(600, np.float32), a, np.zeros(1200, np.float32)]); i, j = loud(a); b = trim(shape(a, pt, ex, fo, [(i, j, stx)] if stx != 1 else (), cu)); b = up(b / np.abs(b).max() * .9); sf.write(OUT + f"a_{k}.wav", b, 48000); print(k, round(len(b) / 48000, 2), 's')
elif which == 'friend':
    F = {"beat": ("nˈObˌɑdi bˈits ə hˈOl mˈʌnθ. bˌʌt ˈɛniwˌʌn kæn bˈit, wˈʌn dˈA.", 1.0), "plan": ("bˈɪlz ænd sˈAvɪŋz fˈɜɹst. ðˈɛn, ə plˈæn fɔɹ ˈɛvɹi dˈA.", 1.05), "rent": ("ɹˈɛnt? ɔlɹˈɛdi sˈɛt əsˈId.", 1.0), "dinner": ("bˈɪɡ dˈɪnəɹ? nˈɛkst sˈæɾəɹdˌA kˈʌvəɹz ɪt.", 1.0), "cta": ("kəntɹˈOl jʊɹ mˈʌni, dˈAli. tɹˈI ðə mˈitə plˈʌɡˌɪn ɪn ʧˈæt ʤˌi pˌi tˈi.", 1.05)}
    for k, (ph, sp) in F.items():
        if sys.argv[2:] and k not in sys.argv[2:]: continue
        a = trim(v.say(ph, "af_heart", sp)); a = up(a / np.abs(a).max() * .9); sf.write(OUT + f"f_{k}.wav", a, 48000); print(k, round(len(a) / 48000, 2), 's')
else:
    rng = np.random.default_rng(5); names = "af_bella af_nova af_sarah af_sky am_adam am_eric am_liam am_michael am_onyx am_puck bf_emma bm_george bm_lewis am_fenrir".split()
    def crowd(ph, dur, n, spread, curve, seed, layers=2, st=(2.2, 3.2)):
        r = np.random.default_rng(seed); L = int((dur + 1.2) * 48000); o = np.zeros((L, 2), np.float32)
        for nm in names[:n]:
            a = v.say(ph, nm, .9); a = np.concatenate([np.zeros(600, np.float32), a, np.zeros(1200, np.float32)]); i, j = loud(a, .3)
            for _ in range(layers):
                k = dur * r.uniform(.75, 1.05) / max(.12, j - i); b = trim(shape(a, r.uniform(.86, 1.22), 1.2, r.uniform(.93, 1.07), [(i, j, max(1, k))], curve)); b = up(b / np.abs(b).max()); w = r.uniform(0, spread); p = r.uniform(.1, .9); at = int(w * 48000); m = min(len(b), L - at); far = r.uniform(.45, 1.)
                o[at:at + m, 0] += b[:m] * np.sqrt(1 - p) * far; o[at:at + m, 1] += b[:m] * np.sqrt(p) * far
        return o / np.abs(o).max() * .85
    J = {"ohh": ("ˈO!", 1.0, 14, .10, lambda x: 1.10 - .28 * x, 1), "ooh": ("ˈu!", .9, 12, .12, lambda x: .95 + .22 * np.sin(np.pi * x), 2), "yeah": ("jˈæ!", 1.1, 14, .22, lambda x: 1.12 - .12 * x, 3), "woo": ("wˈu!", .9, 10, .35, lambda x: 1. + .35 * x, 4)}
    for k in sys.argv[2:]: o = crowd(*J[k]); sf.write(OUT + f"c_{k}.wav", o, 48000); print(k, round(len(o) / 48000, 2), 's')
