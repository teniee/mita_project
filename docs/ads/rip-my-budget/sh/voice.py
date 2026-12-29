"""the chosen takes -> voice/final/*.flac (48 kHz): pauses inside a line shortened, cleaned, all at one loudness; the work itself is in the-23rd-is-calling/sh/voice.py
usage: voice.py [line ...]      takes: $MITA_TAKES (made with sh/takes.py, not stored here).  b1s and v2s are said in the paid version, which has no word about death"""
import sys, os; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/../the-23rd-is-calling/sh'); import voice as V
# line: ([(take, from, to[, dB]), ...], tempo, loudness against the others in dB); pieces with a dB are first brought to one loudness, then raised or lowered by it
E = dict(m1=([('m1_2', 0, 1.44)], 1, 0), f1=([('f1_1', 0, 1.28)], 1, 0), h1=([('h1_5', 0, .72)], 1, -.5), h2=([('h2_1', 0, 1.50), ('h2_1', 1.64, 2.80)], 1, 0), f2=([('f2_1', 0, .56), ('f2_1', 1.02, 2.64)], 1, 0), h3=([('h3_1', 0, 1.9)], 1, 0), h4=([('h4_3', 0, .42), ('h4_3', .72, 1.6)], 1, 0),
         b1=([('b1_3', 0, 1.84)], 1.06, .5), b1s=([('b1s_3', 0, 1.36)], 1, .5), b2=([('b2_3', 0, 2.0)], 1.05, .5), b3=([('b3_3', 0, 1.28)], 1, .3), b4=([('b4_0', 0, 1.76)], 1.05, .5), v1=([('v1_6', 0, 3.42)], 1, 0), v2=([('v2_1', 0, 1.68)], 1, 0), v2s=([('v2s_3', 0, 1.76)], 1, 0),
         m2=([('m2_1', 0, 2.0)], 1, 0), m3=([('m3_0', 0, 2.4)], 1, 0), h5=([('h5_4', 0, 1.6)], 1, 0), g1=([('g1_1', 0, 1.44)], 1, 0))
V.H = H; V.E = E
if __name__ == '__main__': print('  '.join(f'{n} {V.make(n):.2f}' for n in (sys.argv[1:] or E)))
