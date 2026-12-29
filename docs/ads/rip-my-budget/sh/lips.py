"""how the mouths move -> film/say.js, made as for the-23rd-is-calling (its sh/lips.py says what the numbers mean)"""
import os, sys, importlib.util; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); from phones import align, TEXT
s = importlib.util.spec_from_file_location('lips23', H + '/../the-23rd-is-calling/sh/lips.py'); L = importlib.util.module_from_spec(s); s.loader.exec_module(L)
if __name__ == '__main__': L.make(H, list(TEXT), align, TEXT)
