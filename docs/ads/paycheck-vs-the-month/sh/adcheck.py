"""adcheck.py film.mp4 [joints]: streams, length, frozen or empty frames, joints, loudness, shift of sound against the master, sound against picture at the blows"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import json, subprocess, sys, numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.signal import resample_poly
A=AD; F=sys.argv[1]; JO=[int(x) for x in sys.argv[2].split(",")] if len(sys.argv)>2 else []; bad=[]
run=lambda *a: subprocess.run(a,capture_output=True)
p=json.loads(run("ffprobe","-v","error","-show_streams","-show_format","-of","json",F).stdout)
for s in p["streams"]: print({k:s.get(k) for k in ("codec_name","profile","level","width","height","pix_fmt","r_frame_rate","nb_frames","start_time","duration","bit_rate","color_space","color_range","sample_rate","channels") if s.get(k)})
print("size %.1f MB, %.2f s"%(int(p["format"]["size"])/1e6,float(p["format"]["duration"])),'| tags',p["format"].get("tags"))
W,H=54,96; raw=run("ffmpeg","-loglevel","error","-i",F,"-vf",f"scale={W}:{H}:flags=area,format=rgb24","-f","rawvideo","-").stdout
v=np.frombuffer(raw,np.uint8).reshape(-1,H,W,3).astype(float); d=np.abs(np.diff(v,axis=0)).mean((1,2,3)); same=int((d<.02).sum()); flat=[i for i in range(len(v)) if v[i].std((0,1)).max()<1.2]
print("frames",len(v),"| identical neighbours:",same,"| flat frames:",flat[:20]); (len(v)==round(json.load(open(A+'film/tl.json'))['beats']*60/140*60)) or bad.append('frame count'); same<8 or bad.append('frozen'); flat and bad.append('flat')
for j in JO: print(f"joint {j} (beat {j/60/(60/140):.2f}) step {d[j-1]:.2f}, before {d[j-3]:.2f} {d[j-2]:.2f} | after {d[j]:.2f} {d[j+1]:.2f}")
w=run("ffmpeg","-loglevel","error","-i",F,"-f","f32le","-ac","2","-ar","48000","-").stdout; a=np.frombuffer(w,np.float32).reshape(-1,2).astype(float); m,_=sf.read(A+"sound/master.wav"); n=min(len(a),len(m))
c=np.fft.irfft(np.fft.rfft(a[:n].mean(1),2*n)*np.conj(np.fft.rfft(m[:n].mean(1),2*n))); k=int(np.argmax(c)); k=k-2*n if k>n else k; L=pyln.Meter(48000).integrated_loudness(a); tp=20*np.log10(np.abs(resample_poly(a,4,1,axis=0)).max())
print(f"sound: {len(a)/48000:.3f} s, shift {k/48:.2f} ms, {L:.1f} LUFS, true peak {tp:.2f} dB"); abs(k/48)<2 or bad.append('shift'); -15<L<-12.5 or bad.append('loudness'); tp<-1 or bad.append('peak')
B=60/140; T=json.load(open(A+"film/tl.json")); 
for b,n_ in ((1,'rent'),(8,'car'),(10,'vet'),(13,'cake'),(16,'wedding'),(17,'sale'),(18,'concert'),(19,'takeout'),(26.1,'k.o.'),(44,'round 2'),(46,'glove stopped'),(50.55,'pizza'),(56,'month cleared'),(60,'end card')):
    i=b*B*60; q=d[int(i)-6:int(i)+7]; f=int(i)-6+int(np.argmax(q))+1; ok=abs(f-i)<=3.2; ok or bad.append('sync '+n_); print(f'{n_:<14} sound {b*B:.3f} s, picture changes most {f/60:.3f} s', '' if ok else ' <-- look')
print('RESULT', 'PASS' if not bad else 'LOOK AT '+', '.join(bad))
