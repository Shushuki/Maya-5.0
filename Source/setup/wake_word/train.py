import sys,glob,numpy as np,torch,time
from torch import nn
D=sys.argv[1];mode=sys.argv[2];torch.manual_seed(3);torch.set_num_threads(6)
z=[np.load(f) for f in sorted(glob.glob(D+'/f?.npz'))];g=lambda k:np.concatenate([q[k] for q in z])
P=np.concatenate([g('Xhey')]+[g('They')]*4)
N,J=np.concatenate([g('Xneg'),g('Tneg')]),np.concatenate([g('Xjar'),g('Tjar')]);T={k:g(k) for k in ('They','Tbare','Tjar','Tneg')}
print(mode,'wanted',len(P),'other',len(N),'old name',len(J))
class Net(nn.Module):
    def __init__(s,h=96):
        super().__init__();s.n=nn.LayerNorm(96);s.c=nn.Conv1d(96,h,3,padding=1);s.f=nn.Sequential(nn.Flatten(),nn.Dropout(.3),nn.Linear(h*16,64),nn.LayerNorm(64),nn.ReLU(),nn.Dropout(.2),nn.Linear(64,1))
    def forward(s,x): return torch.sigmoid(s.logit(x))
    def logit(s,x): return s.f(torch.relu(s.c(s.n(x).transpose(1,2))))
m=Net();opt=torch.optim.AdamW(m.parameters(),1e-3,weight_decay=1e-2)
P,N,J=map(torch.from_numpy,(P,N,J));hard=N;end=time.time()+float(sys.argv[3]);i=0
steps=6000;sched=torch.optim.lr_scheduler.CosineAnnealingLR(opt,steps)
while i<steps and time.time()<end:
    p=P[torch.randint(len(P),(128,))];n=N[torch.randint(len(N),(256,))];h=hard[torch.randint(len(hard),(256,))];j=J[torch.randint(len(J),(32,))]
    x=torch.cat([p,n,h,j]);x=x+torch.randn_like(x)*.3;y=torch.cat([torch.ones(128),torch.zeros(544)])
    l=m.logit(x)[:,0];w=torch.where(y>0,2.5,1.5);loss=nn.functional.binary_cross_entropy_with_logits(l,y,weight=w)
    opt.zero_grad();loss.backward();opt.step();sched.step();i+=1
    if i%700==0:                      # look for what still fools it
        m.eval()
        with torch.no_grad(): s=torch.cat([m.logit(N[k:k+8192])[:,0] for k in range(0,len(N),8192)])
        hard=N[s.topk(min(6000,len(N)//8)).indices];m.train()
m.eval();print('steps',i,'loss',round(loss.item(),4))
with torch.no_grad(): S={k:m(torch.from_numpy(v))[:,0].numpy() for k,v in T.items() if len(v)}
hours=len(T['Tneg'])*.08/3600
def alarms(s,t):
    k=np.flatnonzero(s>t);return 0 if not len(k) else 1+int((np.diff(k)>25).sum())
for t in (.3,.4,.5,.55,.6,.7,.8,.9): print(f'{t}: hey {(S["They"]>t).mean():.3f}  alone {(S["Tbare"]>t).mean():.3f}  old name {(S["Tjar"]>t).mean():.3f}  false {alarms(S["Tneg"],t)} in {hours:.2f} h')
torch.save(m.state_dict(),D+f'/final.pt')
torch.onnx.export(m,torch.zeros(1,16,96),D+f'/final.onnx',input_names=['x'],output_names=['y'],opset_version=17)
