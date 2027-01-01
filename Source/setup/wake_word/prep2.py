"""Sound -> features of openWakeWord. python prep.py <data> <part> <parts>"""
import sys,glob,json,os,random,re
sys.path.append(os.path.join(os.path.dirname(__file__),'..','..','python'))
import places; MEDIA=places.MEDIA.as_posix()
import numpy as np,av
from scipy.signal import fftconvolve,resample_poly
from openwakeword.utils import AudioFeatures
D=sys.argv[1];part,parts=int(sys.argv[2]),int(sys.argv[3]);rng=np.random.default_rng(100+part);random.seed(100+part)
SR=16000;LEN=int(3.6*SR)
def voice(f): return os.path.basename(f).split('__')[0]
def test(v): return (sum(map(ord,v))%5)==0
def text(f): return json.load(open(f[:-4]+'.json'))['text']
def trim(x):
    e=np.abs(x.astype(float));k=np.convolve(e,np.ones(320)/320,'same');i=np.flatnonzero(k>max(60,k.max()*.03));return x[i[0]:i[-1]+1] if len(i) else x
def load(p):
    r=av.AudioResampler(format='s16',layout='mono',rate=SR);out=[]
    with av.open(p) as s:
        if not s.streams.audio: return np.zeros(0,np.int16)
        for f in s.decode(audio=0): out+=[q.to_ndarray().ravel() for q in r.resample(f)]
    return np.concatenate(out) if out else np.zeros(0,np.int16)
back=[load(p) for p in (glob.glob(MEDIA+'/Music/**/*.mp3',recursive=True)[:12]+glob.glob(MEDIA+'/Assets/SFX/**/*.mp3',recursive=True)[:20])]
back=[b for b in back if len(b)>SR]
def noise(n):
    k=rng.integers(0,4)
    if k<2 and back:
        b=random.choice(back);b=np.tile(b,n//len(b)+2);i=rng.integers(0,len(b)-n);return b[i:i+n].astype(float)
    w=rng.normal(size=n)
    if k==2: w=np.cumsum(w);w-=np.convolve(w,np.ones(800)/800,'same')
    return w
def aug(x):
    x=x.astype(float)
    if rng.random()<.35: s=rng.choice([92,95,105,108]);x=resample_poly(x,100,s)
    if rng.random()<.5:
        n=int(rng.uniform(.05,.35)*SR);h=rng.normal(size=n)*np.exp(-np.arange(n)/(n/6));h[0]=rng.uniform(2,8);y=fftconvolve(x,h)[:len(x)];x=y/(np.abs(y).max()+1)*(np.abs(x).max()+1)
    p=np.sqrt((x**2).mean())+1;q=noise(len(x));q=q/(np.sqrt((q**2).mean())+1e-9)
    x=x+q*p*10**(-rng.choice([5,10,15,20,30,40])/20)
    return (x/np.abs(x).max()*rng.uniform(1200,30000)).astype(np.int16)
F=AudioFeatures(inference_framework='onnx',ncpu=2)
neg=sorted(glob.glob(D+'/neg/*.npy'));speech={t:[np.load(f) for f in neg if test(voice(f))==t] for t in (0,1)}
def bit(t,n):
    x=random.choice(speech[t]);i=rng.integers(0,max(1,len(x)-n));y=x[i:i+n];return np.pad(y,(0,n-len(y)))
out={k:[] for k in ('Xhey','Xbare','Xjar','Xneg','They','Tbare','Tjar','Tneg')}
def one(core,t):
    """The name ends 0.05 to 0.3 s before the end of the sound; before it is quiet or somebody talks."""
    core=trim(core);after=int(rng.uniform(.04,.30)*SR);n=LEN-len(core)-after
    if n<0: core=core[-(LEN-after):];n=0
    if rng.random()<.45:
        gap=min(n,int(rng.uniform(.1,.6)*SR));b=np.concatenate([bit(t,n-gap),np.zeros(gap,np.int16)])
    else: b=np.zeros(n,np.int16)
    a=bit(t,after) if rng.random()<.5 else np.zeros(after,np.int16)
    y=aug(np.concatenate([b,core,a]))[-LEN:];return np.pad(y,(LEN-len(y),0))
from faster_whisper import WhisperModel
M=WhisperModel('small.en',device='cpu',compute_type='int8',cpu_threads=6)
def feats(c): return F.embed_clips(np.stack(c),batch_size=64,ncpu=2)[:,-16:,:].astype('float32') if c else np.zeros((0,16,96),'float32')
def inside(x,e,t):
    """The name in the middle of a sentence: what he says next is already in the sound."""
    after=min(int(rng.uniform(.0,.28)*SR),len(x)-e);c=x[:e+after];n=max(0,LEN-len(c))
    b=bit(t,n) if rng.random()<.35 and n else np.zeros(n,np.int16)
    y=aug(np.concatenate([b,c])[-LEN:])[-LEN:];return np.pad(y,(LEN-len(y),0))
bad=0
for f in sorted(glob.glob(D+'/pos/*.npy')):
    if 'time' not in text(f): continue
    x=trim(np.load(f));t=int(test(voice(f)))
    w=[w for g in M.transcribe(x.astype('float32')/32768,word_timestamps=True,beam_size=1,initial_prompt='Hey Maya, what time is it?')[0] for w in g.words]
    k=[i for i,q in enumerate(w) if q.word.strip().lower().startswith('what')]
    if not k or k[0]<1 or not .35<w[k[0]-1].end<1.6: bad+=1;print('no',f[-30:],[q.word for q in w][:4]);continue
    e=int(w[k[0]-1].end*SR)
    for _ in range(8 if t else 36): out['TX'[1-t]+'hey'].append(inside(x,e,t))
print('left out',bad)
res={k:feats(v) for k,v in out.items() if 'neg' not in k};res['Xneg']=res['Tneg']=np.zeros((0,16,96),'float32')
np.savez(f'{D}/f4.npz',**res);print({k:v.shape for k,v in res.items()})
