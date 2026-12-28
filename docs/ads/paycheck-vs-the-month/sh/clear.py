"""how well each spoken line stands above music and effects: level in the speech band 1-4 kHz, word by word, and what a recogniser hears in the mix"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import json, sys, numpy as np, soundfile as sf; from scipy.signal import butter, sosfiltfilt, resample_poly; from pocketsphinx import Decoder
A=AD; TL=json.load(open(A+'film/tl.json')); B=60/TL['bpm']; L=json.load(open(A+'voice/final/lips.json')); vo=dict(TL['vo'])
v,sr=sf.read(A+'sound/voice.wav'); m,_=sf.read(A+'sound/bed.wav'); s,_=sf.read(A+'sound/sfx.wav'); M,_=sf.read(A+'sound/master.wav'); n=min(map(len,(v,m,s,M))); q=butter(4,[1000,4000],'band',fs=sr,output='sos')
mono=lambda x:(x[:n].mean(1) if x.ndim>1 else x[:n]); V,U,S=(sosfiltfilt(q,mono(x)) for x in (v,m,s)); db=lambda x:20*np.log10(np.sqrt((x**2).mean())+1e-9)
def hear(x):
    r=resample_poly(x,1,3); r=np.concatenate([np.zeros(3200),r,np.zeros(3200)]); d=Decoder(samprate=16000,loglevel='FATAL'); d.start_utt(); d.process_raw((np.clip(r/np.abs(r).max()*.8,-1,1)*32767).astype(np.int16).tobytes(),full_utt=True); d.end_utt(); return d.hyp().hypstr if d.hyp() else ''
for k in ('beat','plan','rent','dinner','cta'):
    t0=vo['f_'+k]*B; W=L[k]['words']; a,b=int(t0*sr),int((t0+W[-1][1]+.15)*sr)
    print(f"{k}: voice over music {db(V[a:b])-db(U[a:b]):+.1f} dB, over music+effects {db(V[a:b])-db((U+S)[a:b]):+.1f} dB | mix heard as: {hear(mono(M)[a:b])}")
    print('   ',' '.join(f"{w.split('(')[0]}{db(V[int((t0+x)*sr):int((t0+y)*sr)])-db((U+S)[int((t0+x)*sr):int((t0+y)*sr)]):+.0f}" for x,y,w in W))
