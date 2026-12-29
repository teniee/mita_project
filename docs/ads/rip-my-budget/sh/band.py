"""a small brass band: notes in seconds -> a MIDI file written here -> FluidSynth with the free sound font FluidR3 GM (MIT licence; Ubuntu: fluid-soundfont-gm).
b = Band(); b.play('tuba', t, length, note, loudness 0-127); y = b.wave(seconds)   # stereo, 48 kHz"""
import os, struct, subprocess, tempfile, numpy as np, soundfile as sf; SR = 48000; FONT = os.environ.get('SOUNDFONT', '/usr/share/sounds/sf2/FluidR3_GM.sf2')
GM = dict(piano=0, honky=3, celesta=8, glock=9, vibes=11, marimba=12, tubular=14, organ=19, reed=20, accordion=21, bass=32, strings=48, pizz=45, timpani=47, choir=52, trumpet=56, trombone=57, tuba=58, muted=59, horn=60, brass=61, sax=66, clarinet=71, piccolo=72, banjo=105)
KIT = dict(kick=36, kick2=35, side=37, snare=38, clap=39, snare2=40, tom1=41, hat=42, tom2=43, pedal=44, tom3=45, open=46, tom4=47, crash=49, tom5=50, ride=51, china=52, tamb=54, splash=55, cow=56, wood=76, woodlo=77, triangle=81, shaker=82, whistle=71)
PPQ, TICK = 480, 960      # 120 quarters a minute: 960 ticks a second
class Band:
    def __init__(s, seed=1): s.ch = {}; s.ev = []; s.r = np.random.default_rng(seed)
    def channel(s, n):
        if n == 'kit': return 9
        if n not in s.ch: c = len(s.ch); c += c >= 9; assert c < 16, 'too many instruments'; s.ch[n] = c; p = GM[n.split('_')[0]]; s.ev += [(0, 0, bytes([0xC0 | c, p])), (0, 0, bytes([0xB0 | c, 101, 0])), (0, 0, bytes([0xB0 | c, 100, 0])), (0, 0, bytes([0xB0 | c, 6, 12])), (0, 0, bytes([0xB0 | c, 91, 0])), (0, 0, bytes([0xB0 | c, 93, 0]))]      # the bend wheel reaches an octave; no built-in reverb or chorus
        return s.ch[n]
    def play(s, n, t, d, m, v=90, loose=.006):
        for q in (m if isinstance(m, (tuple, list)) else (m,)):
            c = s.channel(n); a = max(0, t + s.r.normal(0, loose)); u = int(np.clip(v + s.r.normal(0, 3), 1, 127)); s.ev += [(a, 2, bytes([0x90 | c, int(q), u])), (a + d, 1, bytes([0x80 | c, int(q), 0]))]
    def hit(s, n, t, v=90, loose=.004): s.play('kit', t, .08, KIT[n], v, loose)
    def bend(s, n, t0, t1, a, b, k=1.):      # semitones from a to b
        c = s.channel(n)
        for q in np.linspace(0, 1, max(2, int((t1 - t0) / .008))): v = int(np.clip(8192 + (a + (b - a) * q ** k) / 12 * 8191, 0, 16383)); s.ev.append((t0 + q * (t1 - t0), 1.5, bytes([0xE0 | c, v & 127, v >> 7])))
    def swell(s, n, t0, t1, a, b, cc=11):      # 0..127
        c = s.channel(n)
        for q in np.linspace(0, 1, max(2, int((t1 - t0) / .012))): s.ev.append((t0 + q * (t1 - t0), 1.4, bytes([0xB0 | c, cc, int(np.clip(a + (b - a) * q, 0, 127))])))
    def pan(s, n, p): s.ev.append((0, .5, bytes([0xB0 | s.channel(n), 10, int(np.clip(64 + 63 * p, 0, 127))])))
    def wave(s, dur, gain=.5):
        E = sorted(((int(round(t * TICK)), o, b) for t, o, b in s.ev), key=lambda e: (e[0], e[1])); out = bytearray(b'\x00\xff\x51\x03' + (500000).to_bytes(3, 'big')); last = 0
        def var(n):
            b = [n & 127]; n >>= 7
            while n: b.append(128 | n & 127); n >>= 7
            return bytes(reversed(b))
        for t, _, b in E: out += var(t - last) + b; last = t
        out += var(max(0, int(dur * TICK) - last)) + b'\xff\x2f\x00'
        with tempfile.TemporaryDirectory() as d:
            open(d + '/a.mid', 'wb').write(b'MThd' + struct.pack('>IHHH', 6, 0, 1, PPQ) + b'MTrk' + struct.pack('>I', len(out)) + bytes(out)); subprocess.run(['fluidsynth', '-ni', '-q', '-R', '0', '-C', '0', '-g', str(gain), '-r', str(SR), '-O', 'float', '-T', 'wav', '-F', d + '/a.wav', FONT, d + '/a.mid'], check=True, capture_output=True); y, sr = sf.read(d + '/a.wav', always_2d=True)
        assert sr == SR; n = int(dur * SR); y = y[:n]; return np.vstack([y, np.zeros((n - len(y), 2))]) if len(y) < n else y
if __name__ == '__main__':      # the first bars of Chopin's march (op. 35, 1839), and the same tune in a good mood
    import sys; b = Band(); q = .75; T = [(0, 1, 58), (1, .75, 58), (1.75, .25, 58), (2, 1, 58), (3, .75, 61), (3.75, .25, 60), (4, .75, 60), (4.75, .25, 58), (5, .75, 58), (5.75, .25, 57), (6, 2, 58)]
    for a, d, m in T: b.play('trombone', a * q, d * q * .92, m, 88); b.play('horn', a * q, d * q * .92, m + 12, 60)
    for i in range(4): b.play('organ', i * 2 * q, 2 * q, (46, 53, 58, 61) if i % 2 == 0 else (46, 54, 58, 61), 60); b.play('tuba', i * 2 * q, q * 1.6, 34 if i % 2 == 0 else 42, 90); b.hit('kick2', i * 2 * q, 90)
    q = .5
    for a, d, m in T: m += (m == 61); b.play('trumpet', 6.2 + a * q, d * q * .7, m + 12, 100)
    for i in range(8): b.play('tuba', 6.2 + i * q, .3, (34, 41)[i % 2] + (12 if i % 2 == 0 else 0), 100); b.play('banjo', 6.2 + (i + .5) * q, .2, (62, 65, 70), 80); b.hit('snare', 6.2 + (i + .5) * q, 70); b.hit('kick', 6.2 + i * q, 90)
    y = b.wave(10.6); print('peak', np.abs(y).max(), 'rms', np.sqrt((y ** 2).mean())); sf.write(sys.argv[1], y / np.abs(y).max() * .8, SR)
