"""the spoken lines of the film (Kokoro-82M, Apache-2.0) -> voice/final/*.wav, 24 kHz.  The style row decides how a line is said: some rows end a question upwards, some do not."""
import sys, os, numpy as np, soundfile as sf
SP = os.environ['MITA_VOICE_TOOLS']   # a folder with tts.py (runs the Kokoro-82M ONNX model) and shape.py (pitch and length); not stored here
sys.path.insert(0, SP); import tts
from shape import shape, trim
v = tts.Voice(4); OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/voice/final/'; S = {n: v.style(n) for n in ('af_heart', 'af_bella', 'am_puck', 'am_fenrir')}
def say(ph, voice='af_heart', speed=1.1, row=None): i = v.ids(ph); return trim(v.s.run(None, {'input_ids': np.array([[0, *i, 0]], dtype=np.int64), 'style': S[voice][len(i) if row is None else row].astype(np.float32), 'speed': np.array([speed], np.float32)})[0].squeeze())
def split(a, n, gap=.045):
    """cut a list of words at its longest silences"""
    e = np.sqrt(np.convolve(a * a, np.ones(360) / 360, 'same')); q = e < .035 * e.max(); R, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]: j += 1
            if i > 0 and j < len(q): R.append((j - i, i, j))
            i = j
        else: i += 1
    R = sorted(sorted(R, reverse=True)[:n - 1], key=lambda r: r[1]); assert len(R) == n - 1 and min(r[0] for r in R) > gap * 24000 * .6, [round(r[0] / 24000, 3) for r in R]
    E = [0] + [(b + c) // 2 for _, b, c in R] + [len(a)]; return [trim(a[x:y]) for x, y in zip(E, E[1:])]
T = dict(q1=say('kˈæn ʃi bˈI ðˈiz?', speed=1.0, row=12), bank1=say('ʃiz ɡˌɑt twˈɛlv hˈʌndɹəd ɪn ðə bˈæŋk. ðˌɛɹ nˈInti.', speed=1.13), nope=say('nˈOp!', speed=.92),
         leaves=say('twˈɛnti fˈɔɹ bˈʌks lˈɛft.', speed=1.08, row=30), q2=say('ˌOkˈA, kæn hˈi?', speed=1.05, row=7), bank2=say('hiz ɡˌɑt wˈʌn fˈɔɹti. ðə tˈɪkɪts sˈɪksti.', speed=1.13), yep=say('jˈɛp!', speed=.92), paid=say('hɪz bˈɪlz ɑɹ ɔlɹˈɛdi pˈAd.', speed=1.10),
         there=say('ðə bˈæŋk ʃˈOz wʌts ðˈɛɹ.', speed=1.08), left=say('mˈitə ʃˈOz wʌts lˈɛft.', speed=1.08), number=say('wˌʌts jˈʊɹ nˈʌmbəɹ?', speed=1.02), cta=say('tɹˈI mˈitə ɪn ʧˈæt ʤˌi pˌi tˈi. ɪts fɹˈi. nˈO bˈæŋk lˈɔɡˌɪn.', speed=1.10),
         what=say('wˈAt, wˈʌt?', 'af_bella', 1.05, 18), go=say('lˌɛts ɡˈO!', 'am_puck', 1.0, 14))
def first(cands, n):
    for ph, sp, row in cands:
        try: r = split(say(ph, speed=sp, row=row), n); print('took', ph, sp, row); return r
        except (AssertionError, IndexError): pass
    raise SystemExit('no take with clear gaps: ' + cands[0][0])
T['yes'], T['orno'] = first([('jˈɛs? ɔɹ nˈO?', 1.0, r) for r in (11, 14, 17, 9, 20)] + [('jˈɛs. ɔɹ nˈO?', 1.0, r) for r in (11, 14, 17, 9)], 2)
a = say('ɹˈɛnt. kˈɑɹ. ɪlˈɛktɹɪk. fˈOn.', speed=1.0, row=26); ease = lambda x: x * np.minimum(1, np.minimum(np.arange(len(x)), np.arange(len(x))[::-1]) / 200); T['rent'], T['car'], T['electric'], T['phone'] = [ease(a[int(x * 24000):int(y * 24000)]) for x, y in ((0, .30), (.30, .74), (.76, 1.33), (1.30, 9))]
T['go'] = trim(shape(T['go'], pitch=1.22, expr=1.35, formant=1.02, stretch=((.30, .52, 1.35),)))
for k, a in T.items(): sf.write(OUT + k + '.wav', a, 24000); print(f'{k}:{len(a) / 24000:.2f}', end='  ')
print()
