"""brightness-difference histogram method (the published description of the broadcast flash test): between two frames take the largest change that a quarter of the picture shares, separately up and down, keep the larger one; add up runs of one direction; two opposite runs of >= 10 % = one flash; no more than three in a second"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import sys, subprocess, numpy as np
sys.argv+=['']; f=sys.argv[1]; fps=float(sys.argv[2]); off=float(sys.argv[3] or 0); W,H=108,192
raw=subprocess.run(['ffmpeg','-v','error','-i',f,'-vf',f'scale={W}:{H}:flags=area','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE).stdout
a=np.frombuffer(raw,np.uint8).reshape(-1,H,W,3); lut=np.arange(256)/255; lut=np.where(lut<=.04045,lut/12.92,((lut+.055)/1.055)**2.4).astype(np.float32); L=lut[a]; Y=L@np.array([.2126,.7152,.0722],np.float32); n=len(Y)
R,G,Bl=L[...,0],L[...,1],L[...,2]; s=R+G+Bl+1e-6; red=np.where(R/s>=.8,1,0)*np.maximum(0,R-G-Bl)*320/200
def test(V,name):
    x=[]; q=int(.25*W*H)
    for i in range(1,n):
        d=(V[i]-V[i-1]).ravel(); hi=np.partition(d,-q)[-q]; lo=np.partition(d,q)[q]; p=max(hi,0); m=max(-lo,0); x.append(p if p>=m else -m)
    ext=[]; acc=0
    for i,v in enumerate(x,1):
        if abs(v)<.004: continue
        if acc*v>=0: acc+=v
        else: ext.append((i-1,acc)); acc=v
        last=i
    ext.append((n-1,acc)); big=[e for e in ext if abs(e[1])>=.10]; alt=[]
    for e in big:
        if not alt or alt[-1][1]*e[1]<0: alt.append(e)
    best=(0,0)
    for i in range(len(alt)):
        c=sum(1 for e in alt if alt[i][0]-fps<e[0]<=alt[i][0]); best=max(best,(c//2,alt[i][0]))
    print(f'{name}: {len(alt)} opposite changes in the whole film, at most {best[0]} flashes in one second (beat {(best[1]/fps+off)/(60/140):.1f})','PASS' if best[0]<=3 else 'FAIL')
test(Y,'brightness'); test(red,'saturated red')
