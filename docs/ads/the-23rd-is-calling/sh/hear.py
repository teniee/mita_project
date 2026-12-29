"""what Distil-Whisper hears: every line alone and inside the finished mix; and the whole mix in one go.  hear.py model-folder mix.wav [lines to leave out]      FILM: the folder of another film"""
import sys, os, re, json, numpy as np, soundfile as sf, librosa, torch; torch.set_grad_enabled(False); torch.set_num_threads(4); R = os.environ.get('FILM', os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'
from transformers import WhisperForConditionalGeneration, WhisperProcessor
proc=WhisperProcessor.from_pretrained(sys.argv[1]); asr=WhisperForConditionalGeneration.from_pretrained(sys.argv[1],dtype=torch.float32).eval()
V=json.loads(re.search(r'\{.*\}',open(R+'film/tl.js').read(),re.S).group(0))['vo']; V={k:t for k,t in V.items() if k not in sys.argv[3:]}; m,sr=sf.read(sys.argv[2]); m=librosa.resample(m.mean(1).astype(np.float32),orig_sr=sr,target_sr=16000)
def ear(L): x=proc([np.concatenate([np.zeros(4000,np.float32),a,np.zeros(4000,np.float32)]) for a in L],sampling_rate=16000,return_tensors='pt'); return [s.strip() for s in proc.batch_decode(asr.generate(x.input_features,max_new_tokens=60),skip_special_tokens=True)]
A=[];B=[]
for k,t in V.items(): a,s=sf.read(f'{R}voice/final/{k}.flac'); A.append(librosa.resample(a.astype(np.float32),orig_sr=s,target_sr=16000)); B.append(m[max(0,int((t-.05)*16000)):int((t+len(a)/s+.08)*16000)])
o=ear(A+B); n=len(V); [print(f'{k:4} {o[i]}  |  {o[i+n]}') for i,k in enumerate(V)]
