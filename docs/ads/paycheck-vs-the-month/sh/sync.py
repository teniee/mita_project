"""does every blow sound at the moment it is seen: strongest rise of the effects track near each event"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import json, numpy as np, soundfile as sf
A=AD; x,sr=sf.read(A+'sound/sfx.wav'); x=x.mean(1); T=json.load(open(A+'film/tl.json')); B=60/T['bpm']; h=int(.002*sr)
e=np.sqrt(np.convolve(x**2,np.ones(h*2)/(h*2),'same'))[::h]; e=20*np.log10(e+1e-5); rise=np.maximum(0,e[6:]-e[:-6]); 
ev=[(1,'rent'),(4,'paycheck plate'),(4.27,'question'),(5,'versus'),(5.7,'the month'),(7,'fight'),(8,'car'),(10,'vet'),(13,'cake'),(16,'wedding'),(17,'sale'),(18,'concert'),(19,'takeout'),(20.5,'groceries'),(21.25,'power'),(T['boop'],'coffee'),(T['ko'],'k.o.'),(27.05,'falls'),(T['bills']+.62,'bills land'),(T['savings']+.62,'savings land'),(44,'round 2'),(T['stop'],'glove stopped'),(48.36,'set aside'),(T['catch'],'pizza caught'),(T['next'],'next saturday'),(T['bite'],'bite'),(T['cleared'],'month cleared'),(T['clap5'],'high five'),(T['cta'],'button'),(T['path'],'where to find')]
bad=0
for b,n in ev:
    c=int(b*B*sr/h)-6; w=int(.075*sr/h); s=rise[max(0,c-w):c+w+1]; i=int(s.argmax()); d=(max(0,c-w)+i-c)*h/sr*1000; ok=s.max()>5; bad+=not ok or abs(d)>60; print(f'{b:6.2f} {n:15s} rise {s.max():5.1f} dB, {d:+5.0f} ms', '' if ok and abs(d)<=60 else '  <-- look')
print('events',len(ev),'to look at',bad)
