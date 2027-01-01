/* ---- LOOK 6, MORNING DEW: very close to a dewy web in a forest at sunrise. Maya is the biggest drop, a thread runs from her to every drop ---- */
{
const BAKE=HEAD+CAM+NAT+`in vec2 uv;out vec4 o;
vec3 base(vec2 q){float s=exp(-dot(q-vec2(.52,-.46),q-vec2(.52,-.46))*1.5);float n=fb(vec3(q*1.5+3.,2.))+.5*fb(vec3(q*vec2(4.,2.)+7.,5.));vec3 c=mix(vec3(.004,.016,.008),vec3(.030,.090,.022),smoothstep(-.5,.5,n+s*.6));c+=vec3(.30,.36,.060)*s*(.7+n*.8)+vec3(.95,.72,.26)*exp(-dot(q-vec2(.58,-.52),q-vec2(.58,-.52))*7.)*.9;return max(c,vec3(.002));}
/* a leaf against the light, a the middle line from 0 to 1 */
float leaf(vec2 p,vec2 a,vec2 b,float w,float se,inout vec3 c,float bl){vec2 v=b-a;float L=length(v);v/=L;vec2 d=p-a;float t=dot(d,v)/L,y=dot(d,vec2(-v.y,v.x))/L;y+=.10*sin(t*3.1);if(t<-.05||t>1.05)return 0.;float tt=clamp(t,0.,1.);float wd=w*pow(sin(3.1416*pow(tt,.72)),.85)*(1.+(.016*sin(tt*74.)+.02*n3(vec3(tt*30.,se,1.)).x)*(1.-bl));float e=bl*.05+.004;float m=smoothstep(e,-e,abs(y)-wd);
 float sg=sign(y),vn=abs(fract((tt-abs(y)*.95)*8.+.13*n3(vec3(tt*4.,sg,se)).x)-.5);float vein=smoothstep(.10+bl*.2,.0,vn)*smoothstep(wd,.0,abs(y))*.8;float mid=smoothstep(.014+bl*.02,.0,abs(y));float cell=n3(vec3(d*170./L*L*1.3,se)).x*.5+.5;float n=fb(vec3(d*9.,se));
 vec3 g=mix(vec3(.10,.23,.018),vec3(.36,.48,.055),clamp(.45+n*.7+y/w*.35,0.,1.))*(.80+.30*cell);g=mix(g,vec3(.55,.62,.16),vein*.45);g=mix(g,vec3(.50,.55,.18),mid*.8);g*=.30+.9*exp(-dot(p-vec2(.55,-.45),p-vec2(.55,-.45))*.95);g*=mix(1.,.72,smoothstep(wd*.4,wd,abs(y)));c=mix(c,g,m);return m;}
void stem(vec2 p,vec2 a,vec2 b,float bow,float w,float bl,vec3 col,inout vec3 c){vec2 v=b-a;float L=length(v);v/=L;vec2 d=p-a;float t=clamp(dot(d,v)/L,0.,1.);float y=dot(d-v*t*L,vec2(-v.y,v.x))-bow*sin(t*3.1416);if(dot(d,v)<-.02||dot(d,v)>L+.02)return;float ww=w*(1.-.45*t)*(1.+.12*n3(vec3(t*L*30.,1.,bow)).x*(1.-bl)),m=smoothstep(ww+bl*.03+.0012,ww-bl*.03-.0012,abs(y));float u=y/ww;float bk=fb(vec3(t*L*50.,u*3.,bow*9.));vec3 g=col*(.55+.9*bk*(1.-bl)+.7*smoothstep(-.2,1.,-u))*(.25+1.1*exp(-dot(p-vec2(.55,-.4),p-vec2(.55,-.4))*.8));g+=vec3(.75,.65,.30)*pow(clamp(-u,0.,1.),5.)*.35;c=mix(c,g,m);}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec2 q=(x-R*.5)/R.y;float W=R.x/R.y*.5;vec3 c=base(q)*.46;
 /* light through the leaves far away, out of focus */
 for(int i=0;i<230;i++){float f=float(i);vec2 h=vec2(hash(vec2(f,1.3)),hash(vec2(f,7.7))),k=vec2(hash(vec2(f,3.1)),hash(vec2(f,9.4)));vec2 m=(h-.5)*vec2(W*2.2,1.15);float r=mix(.012,.062,k.x*k.x);vec2 d=q-m;float a=atan(d.y,d.x),l=length(d)*(1.+.03*cos(a*7.)*.4);if(l>r*1.1)continue;vec3 b=base(m);float lu=dot(b,vec3(.4,.6,.1));float ed=.72+.28*smoothstep(r*.45,r*.96,l);c+=(b*.9+lu*vec3(.5,.45,.12))*ed*smoothstep(r,r*.88,l)*(.06+.36*k.y*k.y)*smoothstep(.02,.35,lu+k.y*.12);}
 stem(q,vec2(-W-.05,.18),vec2(-W+.52,-.62),.05,.030,1.,vec3(.05,.10,.03),c);stem(q,vec2(W*.35,.62),vec2(W+.1,.22),-.05,.035,1.,vec3(.05,.09,.03),c);
 leaf(q,vec2(W+.12,.42),vec2(W-.42,.60),.30,4.,c,1.);leaf(q,vec2(-W-.15,-.12),vec2(-W+.24,-.50),.30,8.,c,.8);
 stem(q,vec2(-W+.015,.60),vec2(-W+.10,-.60),-.020,.0125,.0,vec3(.13,.085,.045),c);stem(q,vec2(W-.10,-.60),vec2(W-.012,.60),.022,.0125,.0,vec3(.13,.085,.045),c);
 leaf(q,vec2(-W+.030,.33),vec2(-W+.265,.505),.23,1.,c,.0);leaf(q,vec2(-W+.022,.44),vec2(-W-.14,.20),.24,2.,c,.0);leaf(q,vec2(W-.03,.30),vec2(W-.27,.47),.24,3.,c,.0);leaf(q,vec2(W-.07,-.28),vec2(W-.30,-.43),.22,5.,c,.0);leaf(q,vec2(-W+.085,-.30),vec2(-W+.27,-.47),.20,6.,c,.0);leaf(q,vec2(W-.045,-.02),vec2(W+.16,-.20),.24,7.,c,.0);
 o=vec4(c,1.);}`
const MAIN=HEAD+SOFT+NAT+`in vec2 uv;out vec4 o;uniform sampler2D I;uniform vec2 R;uniform vec3 C1,TI,MY;uniform float DIM,BL,E,V,ER;
void main(){vec2 q=(vec2(uv.x,1.-uv.y)*R-R*.5)/R.y;vec3 c=soft(I,uv,BL);vec2 l=q-vec2(.70,-.72);float an=atan(l.x,l.y);float ra=n3(vec3(an*6.,T*.035,1.)).x*.6+n3(vec3(an*15.,T*.05,4.)).x*.4;c+=vec3(.55,.45,.17)*smoothstep(-.05,.65,ra)*exp(-length(l)*1.35)*.42;c*=1.+.10*n3(vec3(q*1.4,T*.12)).x;
 for(float i=0.;i<3.;i++){float z=5.+i*5.;vec2 g=q*z+vec2(T*.05*(i+1.),sin(T*.12+i)*.6-T*.02),k=floor(g),f=fract(g)-.5;float h=hash(k+i*13.);vec2 j=(vec2(hash(k+2.),hash(k+6.))-.5)*.7;c+=vec3(1.,.85,.45)*step(.72,h)*smoothstep(.045,.0,length(f-j))*.20*(.6+.4*sin(T*.5+h*40.))*exp(-length(q-vec2(.4,-.3))*1.2);}
 c+=C1*exp(-length(q-MY.xy)/MY.z*1.1)*(.02+.06*E+.10*V);c*=mix(1.,.40,smoothstep(.80,1.,uv.y));c*=TI*DIM;c=mix(c,c*vec3(1.5,1.,.4),ER);c*=1.-.40*pow(length((uv-.5)*vec2(1.15,1.)),2.)*2.;c=1.-exp(-c*2.0);c=mix(c,c*c*(3.-2.*c),.45);o=vec4(sqrt(c)+(hash(gl_FragCoord.xy)-.5)/255.,1);}`
const SWAY=`vec2 sw(vec2 p){return vec2(sin(T*.62+p.y*.0040+p.x*.0016)+.4*sin(T*1.3+p.x*.007),cos(T*.51+p.x*.0034)+.5*sin(T*.9+p.y*.006))*SA;}
`
const WEBV=HEAD+`layout(location=0) in vec4 a0;layout(location=1) in vec4 a1;uniform vec2 R;uniform float SA,SF[8];out vec2 q;out float fl;flat out float sd;flat out float ou;
`+SWAY+`vec2 cu(float t){return mix(a0.xy,a0.zw,t)+a1.xy*4.*t*(1.-t);}
void main(){float t=float(gl_VertexID>>1)/11.,s=float(gl_VertexID&1)*2.-1.;vec2 x=cu(t),d=normalize(cu(t+.01)-x+1e-5);x+=sw(x)+vec2(-d.y,d.x)*s*4.;q=vec2(t,s*4.);sd=a1.w;ou=0.;fl=0.;float k=a1.z;if(k>=0.){int i=int(k+.01);ou=k-float(i)>.3?1.:0.;fl=ou>.5?0.:SF[i];if(ou<.5)ou=-1.;}gl_Position=vec4(x.x/R.x*2.-1.,1.-x.y/R.y*2.,0,1);}`
const WEBF=HEAD+`in vec2 q;in float fl;flat in float sd,ou;out vec4 o;uniform vec3 C1;uniform float A,E;void main(){float d=abs(q.y);float g=.45+.55*n3(vec3(q.x*6.+sd*7.,sd,T*.10)).x;float w=ou<-.5?1.15:.75;vec3 c=vec3(1.,.96,.80)*smoothstep(w+.8,w-.5,d)*(.03+.30*max(g,0.)*max(g,0.)*2.)*(ou<-.5?2.1:.62);if(ou<-.5){float pu=exp(-pow((fract(q.x-T*.42+sd*.37)-.5)*7.,2.));c+=C1*(smoothstep(2.4,.2,d)*fl*.9+exp(-d*d*.28)*fl*.35+exp(-d*d*.25)*pu*(.06+.5*E*E+1.3*fl));}o=vec4(sqrt(1.-exp(-c*1.5))*A,0);}`
const REF=`uniform sampler2D I;uniform vec3 TI;uniform float DIM;
/* a drop shows the world behind it upside down */
vec3 drop(vec2 c,vec2 p,float r2,float k,float l){float z=sqrt(max(1.-r2,0.));vec2 q=c+vec2(-p.x,p.y)*k*(1.+1.6*r2*r2);q=.5+.47*sin((q-.5)*2.2)/ .90;vec3 b=textureLod(I,vec2(q.x,1.-q.y),l).rgb*TI;b*=1.25;b*=mix(.10,1.,smoothstep(.0,.42,z));b*=.62+.75*smoothstep(-.35,.85,-p.y);return b;}
`
const BEADV=HEAD+`layout(location=0) in vec4 a0;uniform vec2 R;uniform float SA;out vec2 p,ce;flat out float sd;
`+SWAY+`void main(){vec2 s=vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.;vec2 x=a0.xy+sw(a0.xy)+vec2(0,a0.z*.35);ce=x/R;p=vec2(s.x,-s.y)*1.15;sd=a0.w;x+=s*a0.z*1.15;gl_Position=vec4(x.x/R.x*2.-1.,1.-x.y/R.y*2.,0,1);}`
const BEADF=HEAD+REF+`in vec2 p,ce;flat in float sd;out vec4 o;uniform float A;void main(){float r=length(p);float aa=fwidth(r)*1.2;if(r>1.+aa)discard;vec3 c=drop(ce,p,min(r*r,1.),.13,4.5)*1.35;vec2 h=p-vec2(.34,.38);c+=vec3(1.,.95,.78)*exp(-dot(h,h)*34.)*1.9;c+=vec3(1.,.92,.6)*smoothstep(.35,.9,-p.y-.25*p.x)*smoothstep(1.,.72,r)*.45;c*=DIM;float al=smoothstep(1.+aa,1.-aa,r);o=vec4(sqrt(1.-exp(-c*2.2)),1)*al*A;}`
const DROP=HEAD+SIGNS+REF+`in vec2 p;out vec4 o;uniform vec3 C1,C2;uniform vec2 CE;uniform float A,F,E,V,X,OP,G;uniform int K;
/* the light in Maya: a dandelion clock, every hair ends in a spark */
vec3 seed(vec2 p){vec3 c=vec3(0);float a=T*.11,ca=cos(a),sa=sin(a);float rr=.60+.10*OP+.035*sin(T*.8);for(int i=0;i<150;i++){float f=float(i)+.5,y=1.-2.*f/150.,r=sqrt(1.-y*y),h=f*2.39996;vec3 d=vec3(cos(h)*r,y,sin(h)*r);d=vec3(d.x*ca+d.z*sa,d.y,-d.x*sa+d.z*ca);d.yz=rot(.35)*d.yz;float sp=fract(f*.6180);float R1=rr*(.90+.16*sp)*(1.+V*.16*sin(f*1.7+T*6.));vec2 e=d.xy*R1;float dp=.55+.45*d.z;float t=clamp(dot(p,e)/dot(e,e),0.,1.);vec2 v=p-e*t;float l=dot(v,v);float pu=exp(-pow((t-fract(T*.35+sp))*6.,2.))*(.15+1.6*E*E+.5*X);c+=(mix(C1,C2,.7)*exp(-l*22000.)*(.20+.30*t)+C1*exp(-l*5200.)*pu)*dp;
  vec2 u=p-e;float uu=dot(u,u);if(uu<.02){float an=atan(u.y,u.x);float st=pow(.5+.5*cos(an*7.+f),6.);c+=(C2*exp(-uu*5200.)*(.9+1.6*V+1.2*E)+C1*exp(-uu*420.)*(.10+.22*E+.25*V)+C2*st*smoothstep(.075,.0,sqrt(uu))*.16)*dp;}}
 float l=dot(p,p);return c+C2*exp(-l*160.)*(.9+E+V)+C1*exp(-l*9.)*(.10+.22*E+.30*V);}
void main(){vec2 q=p;q.x*=1.+.07*smoothstep(-.3,1.,q.y);float r=length(q),aa=fwidth(r)*1.3;vec3 c=vec3(0);float al=0.;bool big=K>7;if(r<1.){float z=sqrt(1.-r*r);vec3 n=vec3(q,z);c=drop(CE,q,r*r,big?.20:.12,big?1.2:2.);if(big)c*=mix(.42,1.,smoothstep(.45,.95,r));else c*=mix(.50,1.,smoothstep(.45,.9,r));
  float cr=smoothstep(.55,.93,-q.y*.92-q.x*.30)*smoothstep(1.,.90,r);c+=vec3(1.,.90,.52)*cr*.75;c+=vec3(.9,1.,.75)*pow(1.-z,5.)*.30;
  vec2 h=rot(.75)*(q-vec2(.44,.52));h.y+=h.x*h.x*1.1;h*=vec2(1.,2.3);float wn=smoothstep(.20,.10,length(h));c+=vec3(1.,.97,.84)*(wn*1.3+exp(-dot(h,h)*13.)*.30);c+=vec3(1.)*exp(-dot(q-vec2(-.50,.42),q-vec2(-.50,.42))*300.)*.6;
  if(big)c+=seed(q)*(1.+.2*F);else{float d=sign8(K,q*1.70),w=fwidth(d);c*=1.-.45*exp(-max(d,0.)*5.);c+=mix(vec3(1.),mix(C1,vec3(1.),.35),F)*(smoothstep(w,-w,d)*(1.5+.8*F)+exp(-max(d,0.)*8.)*(.05+.30*F));c+=C1*pow(1.-z,1.6)*F*.5;}
  al=smoothstep(1.,1.-aa,r);c*=al*DIM;}
 float od=max(r-1.,0.);c+=C1*exp(-od*5.)*(big?.012+.09*E+.14*V:.40*F)*G*smoothstep(1.-aa,1.+aa,r)*smoothstep(1.9,1.2,r);c=1.-exp(-c*2.2);c=mix(c,c*c*(3.-2.*c),.25);o=vec4(sqrt(c),al)*A;}`
const near=Nature.near,cs={dim:1,bl:0,pa:1},HO=[[-.355,-.235],[-.655,-.120],[-.680,.130],[-.385,.255]]
let key='',vW=null,vB=null,bW,bB,nW=0,nB=0
/* threads and drops, worked out once per window size */
function web(s,P){
 const gl=Eng.gl,{W,H}=s,cx=P.x,cy=P.y;let sd=11;const rnd=()=>{sd=(sd*16807)%2147483647;return sd/2147483647},w=[],b=[],lab=s.orbs.map(o=>[o.hx-Math.max(o.lw||160,90)/2-8,o.hy+o.hr-2,o.hx+Math.max(o.lw||160,90)/2+8,o.hy+o.hr+58])
 const free=(x,y,r)=>lab.every(l=>x<l[0]||x>l[2]||y<l[1]||y>l[3])&&Math.hypot(x-cx,y-cy)>P.r*1.12&&s.orbs.every(o=>Math.hypot(x-o.hx,y-o.hy)>o.hr*1.1+r),bead=(x,y,r)=>{if(x>-20&&x<W+20&&y>-20&&y<H+20&&free(x,y,r))b.push(x,y,r,rnd())}
 const Q=(p,q,sx,sy,t)=>[p[0]+(q[0]-p[0])*t+sx*4*t*(1-t),p[1]+(q[1]-p[1])*t+sy*4*t*(1-t)],u=H/1080
 const line=(p,q,sx,sy,k,dens)=>{w.push(p[0],p[1],q[0],q[1],sx,sy,k,rnd());const L=Math.hypot(q[0]-p[0],q[1]-p[1]);for(let d=rnd()*14*u;d<L;){const r=(1.3+Math.pow(rnd(),6)*8.5)*u*dens;const [x,y]=Q(p,q,sx,sy,d/L);bead(x,y,r);d+=r*2+(4+rnd()*17)*u}}
 const sp=s.orbs.map((o,i)=>({a:Math.atan2(o.hy-cy,o.hx-cx),l:Math.hypot(o.hx-cx,o.hy-cy),i}));const A=sp.slice().sort((p,q)=>p.a-q.a),all=[];A.forEach((p,i)=>{const q=A[(i+1)%A.length],da=(q.a-p.a+Math.PI*2)%(Math.PI*2),n=da>.95?2:1;all.push(p);for(let k=1;k<=n;k++)all.push({a:p.a+da*k/(n+1),l:(p.l+q.l)/2*(.9+.1*rnd()),i:-1})})
 const at=(p,r)=>[cx+Math.cos(p.a)*p.l*r,cy+Math.sin(p.a)*p.l*r];for(const p of all){const r0=P.r/p.l;if(p.i>=0){const o=s.orbs[p.i],k=1-o.hr*.9/p.l;line(at(p,r0),at(p,k),0,5*u,p.i,.8);line(at(p,1+o.hr/p.l),at(p,2.7),0,6*u,p.i+.5,1)}else line(at(p,r0),at(p,2.7),0,7*u,-1,1)}
 for(let r=.47;r<2.3;r*=1.115)all.forEach((p,i)=>{const q=all[(i+1)%all.length];if(rnd()<.11)return;const e=.985+.03*rnd(),a=at(p,r*e),z=at(q,r*(.985+.03*rnd())),m=[(a[0]+z[0])/2,(a[1]+z[1])/2],L=Math.hypot(a[0]-z[0],a[1]-z[1]),d=[cx-m[0],cy-m[1]],l=Math.hypot(...d)||1;if(L>W)return;line(a,z,d[0]/l*L*.055,d[1]/l*L*(.03+.05*rnd())+L*.035,-1,.75+.5*rnd())})
 const buf=(v,B,D,n)=>{gl.bindVertexArray(v);gl.bindBuffer(gl.ARRAY_BUFFER,B);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(D),gl.STATIC_DRAW);for(let i=0;i<n;i++){gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,4,gl.FLOAT,false,n*16,i*16);gl.vertexAttribDivisor(i,1)}}
 if(!vW){vW=gl.createVertexArray();vB=gl.createVertexArray();bW=gl.createBuffer();bB=gl.createBuffer()}buf(vW,bW,w,2);buf(vB,bB,b,1);nW=w.length/8;nB=b.length/4;gl.bindVertexArray(Eng.vao)
}
LOOK.f={id:5,name:'Morning dew',scale:1,tone:{standard:['#C8E86B','#FCFFE6'],beast:['#D79BFF','#FFF0FF'],local:['#7DF0B0','#EFFFF6'],ghost:['#C8E86B','#FCFFE6'],gaming:['#C8E86B','#FCFFE6'],error:['#FFB84A','#FFF3D6']},
 warm(){const E=Eng;Nature.warm();key='';this.p={bake:E.prog('f.bake',FULLV,BAKE),main:E.prog('f.main',FULLV,MAIN),web:E.prog('f.web',WEBV,WEBF),bead:E.prog('f.bead',BEADV,BEADF),drop:E.prog('f.drop',QUADV,DROP)}},leave(){Nature.free()},
 tick(s,dt){
  const {W,H,tall}=s,off=s.mode==='ghost'||s.mode==='gaming',sw=s.calm?0:1,u=H/1080;Nature.tint(s,dt);this.b=cam([0,0,0],[0,0,1],H,[W/2,H/2]);this.sa=2.6*u*sw
  near(cs,'dim',off?.35:1-.30*s.dlg,dt,4);near(cs,'bl',s.dlg*3,dt,5);near(cs,'pa',1-s.dlg,dt,5)
  const sway=(x,y)=>[(Math.sin(s.T*.62+y*.004+x*.0016)+.4*Math.sin(s.T*1.3+x*.007))*this.sa,(Math.cos(s.T*.51+x*.0034)+.5*Math.sin(s.T*.9+y*.006))*this.sa]
  const R=tall?Math.min(H*.088,W*.185):Math.min(H*.142,W*.09),mx=W/2,my=H*(tall?.37:.435),a=sway(mx,my);this.home={x:mx,y:my,r:R};s.maya={x:mx+a[0],y:my+a[1],r:R*(1+.02*s.V)}
  s.orbs.forEach((o,j)=>{let x,y;const l=j<4,i=l?j:7-j;if(tall){const c=j%2?1:-1,q=j>>1;x=W/2+c*W*[.25,.345,.33,.22][q];y=H*[.185,.315,.485,.63][q]}else{const k=Math.min(H,W*.575);x=W/2+(l?1:-1)*HO[i][0]*k;const v=HO[i][1];y=my+H*v*(v>0?Math.min(1,Math.max(.3,(H-s.dock-H*.043-112-my)/(H*HO[3][1]))):1)}
   const k=Nature.trip(s,o,j,dt),r0=tall?Math.min(H*.033,W*.068):H*.043;o.hx=x;o.hy=y;o.hr=r0;const v=sway(x,y),up=Math.max(0,(k-.40)/.60),e=up*up;Object.assign(o,{x:x+v[0]+(W/2-x)*e*.22,y:y+v[1]+e*H*.10,r:r0*(1+.07*o.f+2.*e),a:1});o.lx=x+v[0];o.ly=y+v[1]+r0+(tall?2:8);o.al='c'})
  if(s.foc>=0){const o=s.orbs[s.foc];s.src=[o.x,o.y];s.sr=o.r}
 },
 draw(s){
  const E=Eng,gl=E.gl,p=this.p;for(const k in p)if(!E.ready(p[k]))return false;if(!Nature.bake(p.bake,this.b,s,'f'))return false
  const nk=[s.W,s.H,...s.orbs.map(o=>o.lw)].join();if(nk!==key){key=nk;web(s,this.home)}gl.bindVertexArray(E.vao)
  const m=s.maya,off=s.mode==='ghost'||s.mode==='gaming',SF=new Float32Array(8);s.orbs.forEach((o,j)=>SF[j]=Math.max(s.dlg>0?0:o.f,o.tr>0?Math.min(1,o.tr*3):0))
  const com={R:[s.W,s.H],T:s.T,C1:s.C1,C2:s.C2,E:s.E,V:s.V,X:s.X,OP:s.OP,TI:Nature.ti,DIM:cs.dim,I:1,SA:this.sa,SF,BL:cs.bl};gl.disable(gl.BLEND)
  E.use(p.main,com,{ER:s.ER*.5,MY:[(m.x-s.W/2)/s.H,(m.y-s.H/2)/s.H,m.r/s.H]});E.strip();gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
  const v=cs.pa*(off?0:1);if(v>.01){E.use(p.web,com,{A:v});gl.bindVertexArray(vW);gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,24,nW);E.use(p.bead,com,{A:v});gl.bindVertexArray(vB);gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,nB);gl.bindVertexArray(E.vao)
   for(const o of s.orbs){const a=v*(s.dlg>0&&s.foc===o.k?Math.max(0,1-s.dlg*5):1);if(a<.01)continue;E.use(p.drop,com,{O:[o.x,o.y,o.r,2],CE:[o.x/s.W,o.y/s.H],K:o.k,F:SF[o.k],G:1-.85*Math.max(0,((o.tr||0)-.4)/.6),A:a});E.strip()}}
  E.use(p.drop,com,{O:[m.x,m.y,m.r,2],CE:[m.x/s.W,m.y/s.H],K:8,F:0,G:1,A:1-.9*s.dlg});E.strip()
  Nature.glass(s,2,s.src,s.sr||40);gl.disable(gl.BLEND);return true
 }}
}
