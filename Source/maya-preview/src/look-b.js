/* ---- LOOK 2, MACHINE: Maya is an armoured eye in a steel deck. Steel balls roll along rails into the gate they belong to ---- */
{
const STUDIO=`uniform vec3 C1;
float sb(vec3 d,vec3 c,vec3 u,vec3 v,vec2 s){float t=dot(d,c);if(t<.05)return 0.;vec3 q=d/t-c;vec2 a=abs(vec2(dot(q,u),dot(q,v)))-s;return smoothstep(.05,-.05,max(a.x,a.y));}
vec3 env(vec3 d){float k=d.y*.5+.5;vec3 c=mix(vec3(.004,.005,.007),vec3(.040,.047,.056),k*k);
 c+=vec3(1.,1.02,1.05)*2.6*sb(d,normalize(vec3(-.62,.75,-.25)),normalize(vec3(.77,.64,0.)),vec3(0,.0,1.),vec2(.16,.62));
 c+=vec3(.75,.85,1.)*1.3*sb(d,normalize(vec3(.75,.62,.30)),normalize(vec3(-.64,.77,0.)),vec3(0,0,1.),vec2(.07,.75));
 c+=vec3(1.,.97,.92)*.9*sb(d,normalize(vec3(.05,.55,.95)),vec3(1,0,0),normalize(vec3(0,.86,-.5)),vec2(.9,.10));return c;}
`
const DECK=HEAD+CAM+STUDIO+`in vec2 uv;out vec4 o;uniform vec4 GA[8],BL[8];uniform float GO[8],E,V,X,DIM,GR,WV,GH;uniform vec2 LK2;
float sg(vec2 p,vec2 a,vec2 b,out float t){vec2 v=b-a;t=clamp(dot(p-a,v)/dot(v,v),0.,1.);float d=length(p-a-v*t);t*=length(v);return d;}
float gv(vec2 p){float d=9.,t;for(int i=0;i<8;i++){vec4 g=GA[i];vec2 s=normalize(g.xy)*1.9;d=min(d,min(sg(p,s,g.xy,t),sg(p,g.xy,g.zw,t)));}return d;}
float pan(vec2 p,out vec2 id){vec2 q=p*mat2(.7071,-.7071,.7071,.7071)*.40;q.x+=.5*floor(q.y);id=floor(q);vec2 f=abs(fract(q)-.5);float d=min(.5-f.x,.5-f.y);return min(d,(1.-f.x-f.y-.16)*.7071)/.40;}
float ht(vec2 p){float g=gv(p),r=length(p),h=0.;vec2 id;h-=.10*smoothstep(.035,.012,pan(p,id));float w=GR;h-=g<w?sqrt(max(w*w-g*g,0.))*.75:0.;h+=.045*smoothstep(w+.13,w+.10,g)*smoothstep(w,w+.02,g);
 h+=.10*smoothstep(2.32,2.28,r)*smoothstep(1.98,2.02,r);h-=.9*smoothstep(2.0,1.94,r);
 for(int i=0;i<8;i++){float d=length(p-GA[i].zw);h+=.09*smoothstep(GR*2.25,GR*2.2,d)*smoothstep(GR*1.72,GR*1.77,d);h=mix(h,-.03,smoothstep(GR*1.75,GR*1.70,d));}return h;}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec3 rd=ray(x);float t=-EY.y/rd.y;vec3 c=vec3(0);
 if(rd.y<-.01&&GH<.99){vec2 p=EY.xz+rd.xz*t;float e=t*1.3/FL,h=ht(p),hx=ht(p+vec2(e,0)),hz=ht(p+vec2(0,e));vec3 n=normalize(vec3((h-hx)/e,1.,(h-hz)/e));vec2 id;float pn=pan(p,id),g=gv(p),r=length(p),hs=hash(id);
  float br=n3(vec3(p*vec2(1.6,60.),1.)).x*.5+n3(vec3(p*vec2(5.,190.),4.)).y*.5,wr=n3(vec3(p*2.2,7.)).x*.6+n3(vec3(p*7.,3.)).y*.4;vec3 nn=normalize(n+vec3(br*.012+(hs-.5)*.022,0.,br*.028+(hash(id+4.)-.5)*.022));
  vec3 rf=reflect(rd,nn);vec3 al=vec3(.36,.39,.42)*(.72+.5*hs);float bev=smoothstep(.12,.02,1.-n.y);
  float so=exp(-dot(p-vec2(-1.6,3.2),p-vec2(-1.6,3.2))*.030);c=mix(min(env(rf),vec3(.9))*.55,vec3(.075,.084,.095)*(.35+so*1.1)*(1.+br*.55),bev)*al*(.80+.5*wr)*smoothstep(8.6,5.5,length(p*vec2(1.,1.25)))+al*(.018+.05*max(0.,dot(nn,normalize(vec3(-.5,.8,-.2)))));
  
  float ao=1.;for(int i=0;i<8;i++){vec2 d=p-BL[i].xy-vec2(.10,.06)*BL[i].z;ao*=1.-.86*exp(-dot(d,d)/(BL[i].z*BL[i].z)*1.05)*step(.01,BL[i].z);}ao*=1.-.75*smoothstep(3.4,1.7,r)*step(1.9,r);c*=ao*(1.-.55*smoothstep(GR,GR*.2,g));
  /* light in the rails: arrows that point to the gate */
  for(int i=0;i<8;i++){vec4 G=GA[i];vec2 s=normalize(G.xy)*1.9;float t1,t2,d1=sg(p,s,G.xy,t1),d2=sg(p,G.xy,G.zw,t2),L1=length(G.xy-s),L2=length(G.zw-G.xy);bool sec=d2<d1;float d=min(d1,d2),tt=sec?L1+t2:t1,lit=BL[i].w;
   c+=C1*(exp(-d*d/(GR*GR)*24.)*(.03+.30*lit)*smoothstep(GR*1.75,GR*2.1,length(p-G.zw))+smoothstep(.045,.02,d)*(.16+1.1*lit)*step(GR*2.,length(p-G.zw)))*step(1.95,r);
   if(sec){vec2 v=normalize(G.zw-G.xy),w=p-G.xy;float a=dot(w,v),b=abs(dot(w,vec2(-v.y,v.x)));float m=(a+b*.8)/.62-T*.9*lit,f=fract(m);float ch=smoothstep(.0,.04,f)*smoothstep(.30,.26,f)*smoothstep(GR*.72,GR*.66,b)*smoothstep(GR*1.5,GR*1.9,a)*smoothstep(L2-GR*1.6,L2-GR*2.2,a);c+=mix(C1,vec3(1.),.12)*ch*(.16+1.5*lit);}
   float dg=length(p-G.zw)/GR;float op=GO[i];if(dg<1.72){float an=atan(p.y-G.w,p.x-G.z);float ir=1.62*op;float bl=cos(mod(an+dg*.9+op*1.6,1.0472)-.5236)*dg;float hole=smoothstep(ir+.04,ir-.02,bl)*step(.01,op);vec3 lid=c*(.75+.5*smoothstep(.04,.0,abs(mod(an+dg*.9+op*1.6,1.0472)-.03)))*(.7+.3*smoothstep(1.72,1.2,dg));vec3 in_=C1*(.10+1.1*smoothstep(1.7,.2,dg))*(.6+.4*sin(dg*22.+T*3.))*op;c=mix(lid,in_,hole);}
   c+=C1*(exp(-pow((dg-1.98)*22.,2.))*(.42+1.1*max(lit,op))+exp(-pow((dg-1.98)*7.,2.))*(.05+.35*max(lit,op)))+C1*exp(-max(dg-2.,0.)*1.3)*step(2.,dg)*.14*max(lit,op);}
  /* Maya's own light on the deck */
  float ri=exp(-pow((r-2.15)*16.,2.));float seg=step(.18,fract(atan(p.y,p.x)*3.8197+T*.10));c+=C1*ri*seg*(.35+.9*E+.8*V);c+=C1*exp(-max(r-2.1,0.)*1.5)*step(2.05,r)*(.030+.07*E+.12*V)*(1.+wr);
  float wd=r-WV*11.;c+=C1*exp(-wd*wd*9.)*step(.001,WV)*(1.-WV)*.55;if(r<1.95)c*=.25;
  c*=exp(-pow(length((p-vec2(0,GR<.3?-3.4:.2))/vec2(9.6,GR<.3?9.:6.8)),4.)*.9);}
 c*=DIM*(1.-GH);c+=vec3(.0035,.004,.005);o=vec4(sqrt(1.-exp(-c*1.7))+(hash(gl_FragCoord.xy)-.5)/255.,1);}`
const BALL=HEAD+CAM+STUDIO+SIGNS+`in vec2 p;out vec4 o;uniform mat3 RM;uniform vec3 CW;uniform vec2 DR;uniform float RW,A,F,SK;uniform int K;
void main(){float r=length(p),aa=fwidth(r)*1.3;vec3 c=vec3(0);float al=0.;if(r<1.){vec3 v=vec3(p,sqrt(1.-r*r)),n=v.x*BX+v.y*BY-v.z*BZ,q=transpose(RM)*n;vec3 rd=normalize(CW-EY);
  float gd=abs(q.y),rg=smoothstep(.075,.055,gd),rl=smoothstep(.030,.018,gd);vec3 nn=normalize(n+RM*vec3(0,sign(q.y),0)*(smoothstep(.10,.07,gd)-smoothstep(.07,.05,gd))*.55);
  float em=0.,et=0.;for(float s=-1.;s<2.;s+=2.){if(q.y*s>.30){float d=sign8(K,vec2(q.x,q.z*s)*1.62);float w=fwidth(d);em=smoothstep(w,-w,d);et=smoothstep(.10,.0,abs(d))*.4;float cr=abs(length(q.xz)-.74);rg=max(rg,smoothstep(.026,.014,cr));}}
  vec3 rf=reflect(rd,nn);vec3 e=env(rf)*mix(1.,.16,smoothstep(.72,.66,length(q.xz))*step(.3,abs(q.y)));float fr=pow(1.-max(0.,-dot(rd,n)),4.);
  if(rf.y<0.){vec3 h=CW+n*RW;float t=h.y/max(-rf.y,.03);vec2 g=h.xz+rf.xz*t;float d=abs(dot(g-CW.xz,vec2(-DR.y,DR.x)));float tn=.5+.5*n3(vec3(g*1.4,2.)).x;e=vec3(.020,.023,.027)*(1.+tn)*smoothstep(9.,1.,length(g-CW.xz))+C1*exp(-d*d*9.)*(.05+.40*F);e*=1.-.75*exp(-dot(g-CW.xz,g-CW.xz)*.9/(RW*RW));}
  vec3 bs=vec3(.82,.86,.90);e+=vec3(.10,.115,.13)*pow(max(rf.y,0.),1.5)+vec3(.16,.18,.20)*smoothstep(.35,.0,abs(rf.y-.12));c=e*mix(bs,vec3(1.),fr)*(1.-.85*rg);c+=vec3(.012);c=mix(c,c*.25,et);c+=C1*(rl*(.35+1.2*F)+em*(.95+.9*F));c*=.45+.55*smoothstep(-1.,.1,n.y);al=smoothstep(1.,1.-aa,r);c*=al*SK;}
 o=vec4(sqrt(1.-exp(-c*1.6)),al)*A;}`
/* the armoured eye, built from nested balls with holes in them */
const EYE=HEAD+CAM+STUDIO+`in vec2 p;out vec4 o;uniform vec3 ED;uniform float E,V,X,ERR,A,PU,BL_,SP;uniform vec2 GY;
mat3 fr(vec3 d){vec3 x=normalize(cross(vec3(0,1,.001),d)),y=cross(d,x);return mat3(x,y,d);}
float pl(vec3 q,out float id){float th=acos(clamp(q.z,-1.,1.)),ph=atan(q.y,q.x);float a,b,n,s;if(th<.60){id=-1.;return th-.60;}if(th<.80){a=.60;b=.80;n=24.;s=SP*.9;id=0.;}else if(th<1.24){a=.80;b=1.24;n=8.;s=-SP*.45;id=1.;}else if(th<1.72){a=1.24;b=1.72;n=12.;s=SP*.30;id=2.;}else if(th<2.25){a=1.72;b=2.25;n=8.;s=-SP*.2;id=3.;}else{a=2.25;b=3.3;n=5.;s=0.;id=4.;}
 float w=6.28318/n,u=(ph+s)/w,f=abs(fract(u)-.5),st=sin(th);float dl=(.5-f)*w*st,dt=min(th-a,b-th);float cut=(dl+dt)*.7071-(id==1.||id==3.?.075:.02);id+=.1*mod(floor(u),n)/n*9.;float gp=(id<1.?.010:.016)+ERR*.05*hash(vec2(floor(u),id));return min(min(dl,dt),cut)-gp;}
vec3 lens(vec3 q,vec3 v,vec3 n){float th=acos(clamp(q.z,-1.,1.))/.60,ph=atan(q.y,q.x);vec3 c=vec3(.004,.005,.006);
 float nb=9.,an=mod(ph+th*1.1+PU*2.,6.28318/nb)-3.14159/nb;float pd=th*cos(an)/cos(3.14159/nb);float pu=PU;
 float fi=.55+.45*n3(vec3(cos(ph)*9.,sin(ph)*9.,th*3.+T*.1)).x+.4*n3(vec3(cos(ph)*24.,sin(ph)*24.,th*5.)).y;float ir=smoothstep(pu,pu+.03,pd)*smoothstep(.80,.76,th);
 c+=mix(C1*1.5+.15,C1*.16,smoothstep(pu,.80,th))*ir*(.35+fi)*(.55+.75*E+.6*V);c+=C1*exp(-abs(pd-pu)*46.)*1.3*(.6+E);c+=C1*exp(-pd*pd/(pu*pu)*3.5)*(.05+.5*V);
 float tk=smoothstep(.83,.85,th)*smoothstep(.95,.93,th);float n1=fract(ph/6.28318*48.-SP*.6);c+=mix(vec3(.75),C1,step(.82,fract(ph/6.28318*3.+SP*.11)))*tk*smoothstep(.0,.08,n1)*smoothstep(.40,.32,n1)*(.5+E*.5);c+=vec3(.05)*smoothstep(.95,.98,th);return c;}
void main(){float r2=dot(p,p),r=sqrt(r2),aa=fwidth(r)*1.3;vec3 c=vec3(0);float al=0.;mat3 W=mat3(BX,BY,-BZ),F=fr(ED);vec3 rd=BZ;
 vec3 sq=vec3(0);
 if(r<1.){float z=sqrt(1.-r2);vec3 v=vec3(p,z),n=W*v,q=transpose(F)*v;float id=0.,e=pl(q,id),st=0.;vec3 q0=q;float zz=z;
  if(e<0.&&id>-.5)for(int i=1;i<9;i++){zz=z-.018*float(i);vec3 a=vec3(p,zz);if(dot(a,a)<.80)break;q=transpose(F)*normalize(a);e=pl(q,id);if(e>0.){st=float(i);break;}if(id<-.5)break;}
  if(id<-.5){vec3 a=vec3(p,zz);q=normalize(transpose(F)*a);float rr=.90,zi=sqrt(max(rr*rr-r2,0.));vec3 li=r<rr?lens(normalize(transpose(F)*vec3(p,zi)),v,n):vec3(0);float th=acos(clamp(q0.z,-1.,1.));li*=smoothstep(.62,.50,th)*.85+.15;
   vec3 rf=reflect(rd,n);li+=env(rf)*(.10+.55*pow(1.-z,2.));vec2 w=q0.xy;float wn=smoothstep(.02,.0,max(abs(w.x+.20)-.075,abs(w.y-.23)-.05));li+=vec3(.9,.97,1.)*wn*.75+vec3(.8,.9,1.)*exp(-dot(w-vec2(.24,-.22),w-vec2(.24,-.22))*260.)*.35;c=li;}
  else if(e>0.){float bv=smoothstep(.045,.0,e)*step(st,.5);vec2 gr=vec2(dFdx(e),dFdy(e));gr=length(gr)>.06?vec2(0):gr;vec3 vn=normalize(v+vec3(-gr/max(fwidth(r),1e-4),0.)*bv*.55);if(st>.5)vn=normalize(vec3(v.xy*.3,.25));vec3 nn=W*vn,rf=reflect(rd,nn);float h=hash(vec2(id*7.,3.));float br=n3(q*vec3(3.,3.,60.)).x;
   vec3 al2=mix(vec3(.30,.33,.36),vec3(.62,.66,.70),h)*(1.+.12*br);if(id<1.)al2*=.55;c=env(rf)*al2*1.2+al2*(.015+.075*max(0.,dot(nn,normalize(vec3(-.45,.8,-.35)))));c+=vec3(.05,.055,.06)*bv;if(st>.5)c=c*.35+C1*(.10+.35*E)*(st/8.);
   if(id>=1.&&id<2.){float d=abs(e-.075)-.006;c+=C1*smoothstep(.006,.0,d)*(.10+.75*E+.7*V)*step(.35,h);}if(id>=3.){c+=C1*smoothstep(.016,.008,abs(e-.05))*.10*step(.6,h);}}
  else{float rr=.885,zi=sqrt(max(rr*rr-r2,0.));vec3 a=normalize(transpose(F)*vec3(p,zi));float l=min(abs(sin(a.x*30.+a.y*9.)),abs(sin(a.z*26.)));c=vec3(.004)+C1*(.16+.9*E+.9*V)*(.30+.7*smoothstep(.25,.0,l));}
  c*=mix(1.,.35,smoothstep(.1,-.9,n.y));c+=C1*smoothstep(-.35,-1.,n.y)*(.05+.10*E);al=smoothstep(1.,1.-aa,r);c*=al;}
 /* two rings around her */
 for(int k=0;k<2;k++){float R1=k==0?1.13:1.23,wd=k==0?.030:.022;if(r<R1){float z=sqrt(R1*R1-r2);float a=SP*(k==0?.35:-.27)+float(k)*1.9;vec3 ax=normalize(vec3(sin(a)*.8,cos(a*.7)*.75,.55+.25*sin(a*.5)));for(float s=-1.;s<2.;s+=2.){vec3 q=vec3(p,z*s)/R1;float d=abs(dot(q,ax));float ee=fwidth(d)+.001;float m=smoothstep(wd+ee,wd-ee,d);if(s<0.)m*=1.-al;if(m>.0){vec3 n=W*(q*(s>0.?1.:-1.)*vec3(1,1,s));vec3 cc=env(reflect(rd,normalize(n+W*ax*.6*sign(dot(q,ax))*smoothstep(wd*.5,wd,d))))*.75+.012;cc+=C1*smoothstep(.007,.003,d)*(.25+.9*E);if(s<0.)cc*=.35;c=mix(c,cc,m);al=max(al,m);}}}}
 float od=max(r-1.,0.);c+=C1*exp(-od*7.)*(.02+.08*E+.12*V)*smoothstep(1.-aa,1.+aa,r)*(1.-al)*smoothstep(1.5,1.1,r);o=vec4(sqrt(1.-exp(-c*1.7)),al)*A;}`

/* bend of the rail x,z, then the gate x,z */
const WIDE=[[-3.7,2.95,-6.5,2.95],[-4.05,1.0,-6.6,1.0],[-3.9,-.95,-6.15,-.95],[-3.3,-2.75,-5.55,-2.75],[3.3,-2.75,5.55,-2.75],[3.9,-.95,6.15,-.95],[4.05,1.0,6.6,1.0],[3.7,2.95,6.5,2.95]]
const TALL=[-3.1,-4.85,-6.6,-8.35].flatMap(z=>[[-.62,z,-2.0,z],[.62,z,2.0,z]])
const near=(o,k,to,dt,r)=>{o[k]+=(to-o[k])*(1-Math.exp(-dt*r))},cs={x:0,z:0,k:0,g:0},I3=[1,0,0,0,1,0,0,0,1]
const mul=(a,b)=>{const r=[];for(let c=0;c<3;c++)for(let q=0;q<3;q++)r.push(a[q]*b[c*3]+a[q+3]*b[c*3+1]+a[q+6]*b[c*3+2]);return r}
const roll=(d,a)=>{const x=d[1],z=-d[0],c=Math.cos(a),s=Math.sin(a),t=1-c;return[t*x*x+c,s*z,t*x*z,-s*z,c,s*x,t*x*z,-s*x,t*z*z+c]} // turn around the level axis across the way
let spin=0
LOOK.b={id:1,name:'Machine',tone:{standard:['#C6FF3D','#F4FFD9'],beast:['#FF8A1F','#FFE3C2'],local:['#3DFFC2','#DFFFF5'],ghost:['#C6FF3D','#F4FFD9'],gaming:['#C6FF3D','#F4FFD9'],error:['#FFB020','#FFF0CF']},
 warm(){const E=Eng;E.add(0);this.p={deck:E.prog('b.deck',FULLV,DECK),ball:E.prog('b.ball',QUADV,BALL),eye:E.prog('b.eye',QUADV,EYE)}},
 tick(s,dt){
  const {W,H,tall}=s,GA=tall?TALL:WIDE,RW=tall?.33:.53,GR=tall?.26:.42;this.GA=GA;this.RW=RW;this.GR=GR;spin+=dt*(.12+1.1*s.E*s.E+.8*s.X)
  const i=s.foc,gh=s.mode==='ghost';near(cs,'k',i>=0?1:0,dt,2.6);near(cs,'g',gh?1:0,dt,3);if(i>=0){near(cs,'x',GA[i][2],dt,3);near(cs,'z',GA[i][3],dt,3)}else{near(cs,'x',0,dt,2.4);near(cs,'z',0,dt,2.4)}
  const sw=s.calm?0:1,pan=.13,tx=cs.x*pan+s.mouse[0]*.22*sw,tz=cs.z*pan-s.mouse[1]*.12*sw,zo=1+.10*cs.k,FL=tall?16*Math.min(H*.0555,W/6.6):Math.min((W-440)*.837,H*1.21)
  const eye=tall?[tx*.3,16,-5.6]:[tx*1.6,11.2,-6.3+tz],c=this.c=cam(eye,[tx,0,tall?-3.3:-.12+tz],FL*zo,[W/2,H*(tall?.445:.475)])
  const mr=1.62,mc=[0,.42,0],m=proj(c,mc);s.maya=gh?{x:W-90,y:H-190,r:44}:{x:m.x,y:m.y,r:mr*m.k};this.mr=mr;s.L=[]
  s.orbs.forEach((o,j)=>{const g=GA[j],a=[g[0],g[1]],b=[g[2],g[3]],L=Math.hypot(b[0]-a[0],b[1]-a[1]),d=[(b[0]-a[0])/L,(b[1]-a[1])/L],tr=s.trip&&s.trip.i===j?s.trip.k:s.foc===j&&s.dlg>0?1:0
   if(tr>0&&o.tr===undefined||tr>(o.tr||0))o.tr=tr;else o.tr=Math.max(tr,(o.tr||0)-dt*.9)
   const k=o.tr*o.tr*(3-2*o.tr),along=k*L,sink=Math.max(0,Math.min(1,(o.tr-.86)/.14)),x=a[0]+d[0]*along,z=a[1]+d[1]*along,w=[x,RW*.52-sink*RW*2.4,z],q=proj(c,w);o.w=w;o.d=d;o.R=mul(roll(d,along/RW),I3)
   o.go=Math.max(0,Math.min(1,(o.tr-.45)/.35));Object.assign(o,{x:q.x,y:q.y,r:RW*q.k,a:1,sk:1-sink})
   const G=proj(c,[b[0],0,b[1]]),R=GR*2.05*G.k;o.gx=G.x;o.gy=G.y;if(tall){o.lx=G.x;o.ly=G.y+R*.92-3;o.al='c'}else{const right=b[0]>0;o.lx=G.x+(right?R+12:-R-12);o.ly=G.y-29;o.al=right?'l':'r'}})
  s.src=i>=0?[s.orbs[i].gx,s.orbs[i].gy]:[m.x,m.y]
 },
 draw(s){
  const E=Eng,gl=E.gl,p=this.p,c=this.c;for(const k in p)if(!E.ready(p[k]))return false
  const com={...c,R:[s.W,s.H],T:s.T,C1:s.C1,E:s.E,V:s.V,X:s.X,GR:this.GR},GA=new Float32Array(this.GA.flat()),BL=new Float32Array(32),GO=new Float32Array(8),hid=s.mode==='gaming';s.orbs.forEach((o,j)=>{BL.set([o.w[0],o.w[2],this.RW*o.sk,Math.max(o.f,o.tr>0?1:0)],j*4);GO[j]=o.go})
  E.use(p.deck,com,{GA,BL,GO,DIM:(1-.62*s.dlg)*(hid?.4:1),WV:s.wave,GH:cs.g});E.strip();gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
  if(cs.g<.5&&!hid)for(const o of [...s.orbs].sort((a,b)=>b.w[2]-a.w[2])){if(o.sk<.02)continue;E.use(p.ball,com,{O:[o.x,o.y,o.r*(.75+.25*o.sk),1.06],RM:o.R,CW:o.w,DR:o.d,RW:this.RW,A:1,F:Math.max(o.f,o.tr>0?1:0),SK:o.sk*o.sk*(1-.5*s.dlg),K:o.k});E.strip()}
  const lk=s.foc>=0?[s.orbs[s.foc].gx/s.W-.5,s.orbs[s.foc].gy/s.H-.5]:[s.mouse[0]*.36,s.mouse[1]*.36];this.lk=this.lk||[0,0];for(const i of[0,1])this.lk[i]+=(lk[i]-this.lk[i])*.07
  const d=V3.nor([this.lk[0]*1.25+Math.sin(s.T*.31)*.05*(s.calm?0:1),-this.lk[1]*1.1+.10+Math.sin(s.T*.23)*.04*(s.calm?0:1),1])
  E.use(p.eye,com,{O:[s.maya.x,s.maya.y,s.maya.r,1.5],ED:d,ERR:s.ER,PU:.30+.16*s.OP-.10*s.RP+.10*s.V+.02*Math.sin(s.T*.7),SP:spin,A:1-.45*s.dlg});E.strip();gl.disable(gl.BLEND);return true
 }}
}
