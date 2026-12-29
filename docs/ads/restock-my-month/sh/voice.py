"""The soft voice: every line in a few takes."""
import sys, os, numpy as np, soundfile as sf
# MITA_VOICE_TOOLS: a folder with voice/tts.py (Kokoro-82M) and ad/sh/v3.py
SP = os.environ.get('MITA_VOICE_TOOLS', ''); sys.path[:0] = [SP + '/voice', SP + '/ad/sh']; import tts
from v3 import f0
LINES = dict(hello="ɹˌistˈɑk mI mˈʌnθ wɪð mˌi.", bills="bˈɪlz fˈɜɹst. ˈiʧ wˈʌn ˌɔn ɪts dˈA.", save="ɐ lˈɪTᵊl fɔɹ fjˈuʧəɹ mˈi.", treats="lˈɪTᵊl tɹˈits? ˈɑbviəsli.", fun="fˈʌn fɹˈIdˌAz. sˈʌndˌA ɡɹˈOsəɹiz.", big="bˈɪɡ dˈɪnəɹ ˌɔn sˈæTəɹdˌA?", room="nˈɛkst sˈæTəɹdˌA mˌAks ɹˈum.", done="mˈʌnθ, ɹˌistˈɑkt.", cta="mˈitə plˈænz ɪt, dˈA bI dˈA. tɹˈI ðə plˈʌɡˌɪn ɪn ʧˈæt ʤˌi pˌi tˈi.")
VOICES = dict(nicole='af_nicole', heart='af_heart', mix={'af_heart': .55, 'af_nicole': .45}, mix2={'af_bella': .4, 'af_nicole': .6})
if __name__ == '__main__':
    v = tts.Voice(4)
    for n, w in VOICES.items():
        for k, ph in LINES.items():
            x = v.say(ph, w, .92); a = np.abs(x); on = np.where(a > .02 * a.max())[0]; x = x[max(0, on[0] - 600):on[-1] + 1800]; sf.write(f'{SP}/month/voice/try/{n}_{k}.wav', x, 24000)
            S = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; f = np.fft.rfftfreq(len(x), 1 / 24000); lo = S[(f > 80) & (f < 1000)].sum(); hi = S[(f > 1000) & (f < 5000)].sum(); q = f0(x); q = q[q > 0] if hasattr(q, '__len__') else np.array([0.])
            print(n, k, round(len(x) / 24000, 2), 's', 'bright', round(10 * np.log10(hi / lo), 1), 'pitch', round(float(np.median(q)), 0), 'voiced', round(len(q) / max(1, len(x) / 240), 2), flush=True)
