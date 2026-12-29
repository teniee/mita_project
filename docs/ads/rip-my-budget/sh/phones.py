"""when every word of a spoken line begins and ends: the aligner is the-23rd-is-calling/sh/phones.py, here are the words of this film"""
import os, sys, importlib.util; s = importlib.util.spec_from_file_location('phones23', os.path.dirname(os.path.abspath(__file__)) + '/../../the-23rd-is-calling/sh/phones.py'); P = importlib.util.module_from_spec(s); s.loader.exec_module(P)
from scipy.signal import resample_poly; import numpy as np
TEXT = dict(m1="it was so young", f1="how did it happen", h1="brunch", h2="twenty dollars over on the sixth", f2="wait where'd you get the shoebox", h3="the month was already ruined", b1="i'm not dead", b1s="i'm still alive", b2="it's twenty bucks", b3="just ask mita",
  v1="mita takes it from next saturday rent and savings stay put", h4="and the boots", b4="the boots go back", v2="one brunch can't kill a month", v2s="one brunch can't ruin a month", v3="try mita in chat g p t it's free no bank login")
def heard(y, sr, a, b):      # a word begins where it is loud, not in the silence before it
    h = int(.02 * sr); e = np.array([np.sqrt(np.mean(y[i:i + h] ** 2)) for i in range(0, len(y) - h, h)]); on = [i * .02 for i in range(len(e)) if e[i] > .08 * np.percentile(e, 95) and a - .01 <= i * .02 < b]; return (max(a, on[0] - .02) if on and on[0] - a > .06 else a, b)
def align(y, sr, text):      # shouting is hard to follow: it is tried slower and lower, with more and with less silence around, until every word has its place
    g = np.gcd(sr, 16000); a0 = resample_poly(y, 16000 // g, sr // g); wide = dict(beam=1e-120, wbeam=1e-90, pbeam=1e-120)
    for cfg in ({}, wide):
        for k in (1., .84, .92, .76, .7, .64, .58):
            for pad in (.2, .35, .1):
                a = a0 if k == 1 else resample_poly(a0, 100, int(100 * k))
                P._d = None      # a fresh ear: the old one still hears the line before
                try: R = P.one(P.dec(cfg), a, text, pad)
                except (RuntimeError, TypeError): continue
                if len(R) == len(text.split()): return [(w, *heard(y, sr, x * k, z * k), [(p, m * k, n * k) for p, m, n in Q]) for w, x, z, Q in R]
    raise SystemExit('cannot align: ' + text)
