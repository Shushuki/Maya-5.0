/* ---- LOOK 3, BLACK HOLE: Maya is a black hole. Black glass orbs hang on her rim, a thread of light leads from each one to its name ---- */
{
/* the path of light is worked out once per window size: for every point, where it goes through the disc */
const BAKE=HEAD+CAM+`in vec2 uv;out vec4 o;uniform float RO;
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec2 s=x-PP;s=rot(RO)*s;vec3 v=ray(PP+s),p=EY;float h2=dot(cross(p,v),cross(p,v));o=vec4(99.);int n=0;
 for(int i=0;i<420;i++){float r2=dot(p,p),r=sqrt(r2);if(r<1.02||(r>24.&&dot(p,v)>0.))break;float dt=clamp(r*.055,.03,.9);v-=1.5*h2*p/(r2*r2*r)*dt;vec3 q=p+v*dt;if(p.y*q.y<0.){vec3 c=mix(p,q,p.y/(p.y-q.y));float rc=length(c.xz);if(rc>2.&&rc<14.){if(n==0)o.xy=c.xz;else{o.zw=c.xz;break;}n++;}}p=q;}}`
const HOLE=HEAD+CAM+`in vec2 uv;out vec4 o;uniform highp sampler2D I;uniform vec3 C1,C2;uniform float RO,E,V,X,DIM,WV,TP,ER,LB,FV;
float nz(vec2 c,float r,float ph,float t){float a=ph-7.5*pow(r,-1.5)*t;vec3 q=vec3(cos(a),sin(a),0.)*r;float l=n3(vec3(q.xy*.85,r*2.6)).x*.40+n3(vec3(q.xy*2.1,r*6.)).y*.32+n3(vec3(q.xy*.4,r*17.)).z*.34;return l;}
vec3 disc(vec2 c){float r=length(c);if(r>12.)return vec3(0);float ph=atan(c.y,c.x);float P=9.,a=fract(TP/P),b=fract(TP/P+.5);float n=mix(nz(c,r,ph,(a-.5)*P),nz(c+3.,r,ph+2.,(b-.5)*P),abs(a*2.-1.));
 float d=smoothstep(2.55,3.3,r)*smoothstep(11.8,5.,r);float f=max(0.,.42+n*1.25);f=f*f*1.7+.10;float te=pow(3./r,1.35);
 vec3 hot=mix(C1*vec3(.55,.35,.40),C1*1.25,smoothstep(.10,.34,te));hot=mix(hot,C2*1.9,smoothstep(.34,.95,te));float dop=pow(1./(1.+.42*c.x/r*sqrt(3./r)*1.25),3.2);
 float wv=exp(-pow(r-2.6-WV*10.,2.)*1.4)*step(.001,WV)*(1.-WV);float pu=V*.75*(.5+.5*sin(r*3.2-T*3.));return hot*d*f*(te*2.6+.10)*dop*(1.+.45*E+pu+X*.18*sin(ph*2.+T*1.2)+wv*.7);}
vec3 stars(vec2 q){vec3 c=vec3(0);for(float i=0.;i<2.;i++){vec2 g=q*(30.+i*34.),f=fract(g)-.5,d=floor(g);float h=hash(d+i*9.);vec2 j=(vec2(hash(d+3.),hash(d+5.))-.5)*.6;c+=mix(vec3(1.,.82,.78),vec3(.8,.86,1.),hash(d+8.))*step(.93,h)*exp(-dot(f-j,f-j)*(900.-300.*i))*(.35+hash(d+2.));}return c;}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec4 b=texelFetch(I,ivec2(gl_FragCoord.xy),0);vec2 s=x-PP;vec2 s2=rot(RO)*s;vec3 rd=ray(PP+s2);float bi=length(cross(EY,rd)),bc=2.598;
 vec2 q=s/R.y;float bend=1.-min(.95,(bc*bc*1.15)/(bi*bi));vec3 c=stars(q*bend+vec2(3.,1.)+T*.0006)*smoothstep(bc,bc+.7,bi)*.8;float nb=n3(vec3(q*bend*1.6,4.)).x*.6+n3(vec3(q*bend*4.,2.)).y*.4;c+=mix(vec3(.030,.006,.014),vec3(.012,.010,.026),.5+.5*nb)*smoothstep(-.3,.8,nb)*.5*smoothstep(bc,bc+1.6,bi);
 vec3 d=disc(b.xy)+disc(b.zw)*.8;c+=d;float g=bi-bc;c+=mix(C1,C2,.75)*(g>0.?exp(-g*17.)*1.7+exp(-g*3.2)*.20:exp(g*42.)*1.7)*(1.+.5*E+.9*V);
 float ed=length(s2/R.y*vec2(1.,3.1));c+=C1*exp(-ed*4.6)*.055*(1.+E+V)*smoothstep(bc*.8,bc*1.6,bi);
 c=mix(c,c*vec3(1.4,1.05,.6),ER);c*=mix(1.,smoothstep(-.02,.62,uv.x)*.86+.14,LB);c*=DIM;c*=1.-.30*pow(length((uv-.5)*vec2(1.1,1.)),2.)*2.;c+=vec3(.0022,.0018,.0030);c=1.-exp(-c*1.35);float sat=max(0.,c.r*.26-c.g-c.b);c.gb+=sat*vec2(.62,.38);o=vec4(sqrt(c)+(hash(gl_FragCoord.xy)-.5)/230.,1);}`
const ORB=HEAD+SIGNS+`in vec2 p;out vec4 o;uniform int K;uniform vec3 C1,C2,L;uniform float A,F,V;
void main(){float r=length(p),aa=fwidth(r)*1.3;vec3 c=vec3(0);float al=0.;if(r<1.){float z=sqrt(1.-r*r);vec3 n=vec3(p,z);vec3 rf=reflect(vec3(0,0,-1),n);float fr=pow(1.-z,3.);
  c=vec3(.0035,.003,.005);float st=n3(vec3(rf.x*1.4,rf.y*7.,rf.z*1.4)+vec3(T*.10,0.,0.)).x;float di=dot(rf,L);c+=mix(C1,C2,smoothstep(.82,1.,di))*(smoothstep(.45,1.,di)*(.75+.7*st)*1.7+smoothstep(.97,1.,di)*2.)*(.3+fr);c+=C1*fr*(.30+1.3*max(0.,dot(n,L))+.8*F);
  c+=vec3(.9,.95,1.)*smoothstep(.02,.0,abs(length(p-vec2(.10,-.12))-.93)-.012)*smoothstep(.3,.95,dot(normalize(p),normalize(vec2(-.6,.8))))*.5;
  vec2 q=p*(1.52+.18*r*r);float d=sign8(K,q),w=fwidth(d);c+=mix(vec3(.80,.78,.80),mix(C1,vec3(1),.55),F*.6)*(smoothstep(w,-w,d)*(.75+.8*F)+exp(-max(d,0.)*9.)*(.05+.28*F));al=smoothstep(1.,1.-aa,r);c*=al;}
 float od=max(r-1.,0.);c+=(C1+vec3(0.,.10,.06)*C1.r)*(exp(-od*7.)*(.10+.75*F))*smoothstep(1.-aa,1.+aa,r)*smoothstep(1.9,1.3,r);o=vec4(sqrt(1.-exp(-c*1.5)),al)*A;}`
const THV=HEAD+`uniform vec2 R,P0,P1,PC,PD;uniform float WD;out vec2 q;vec2 b(float t){float u=1.-t;return u*u*u*P0+3.*u*u*t*PC+3.*u*t*t*PD+t*t*t*P1;}
void main(){float t=float(gl_VertexID>>1)/63.,s=float(gl_VertexID&1)*2.-1.;vec2 a=b(t),e=b(t+.01),d=normalize(e-a+1e-5);vec2 x=a+vec2(-d.y,d.x)*s*WD;q=vec2(t,s);gl_Position=vec4(x.x/R.x*2.-1.,1.-x.y/R.y*2.,0,1);}`
const THF=HEAD+`in vec2 q;out vec4 o;uniform vec3 C1;uniform float A,F,WD,SD;void main(){float d=abs(q.y)*WD;float x=fract(q.x*1.1-T*.42+SD);float pu=exp(-pow((x-.5)*7.,2.))*F;vec3 c=mix(vec3(.75,.68,.72)*.34,C1*1.5,F)*smoothstep(1.3,.2,d)+C1*F*exp(-d*d*.05)*.14+mix(C1,vec3(1.),.7)*pu*(exp(-d*d*.35)*1.2+exp(-d*d*.03)*.25);o=vec4(sqrt(1.-exp(-c*1.4))*smoothstep(0.,.05,q.x)*smoothstep(1.,.96,q.x)*A,0);}`
let map=null,key=''
const near=(o,k,to,dt,r)=>{o[k]+=(to-o[k])*(1-Math.exp(-dt*r))},cs={lb:1,dim:1}
LOOK.c={id:2,name:'Black hole',scale:1,tone:{standard:['#FF2F4F','#FFF0E4'],beast:['#A33BFF','#FFEAF6'],local:['#21D6A4','#EDFFF9'],ghost:['#FF2F4F','#FFF0E4'],gaming:['#FF2F4F','#FFF0E4'],error:['#FFA62B','#FFF3DC']},
 warm(){const E=Eng;this.p={bake:E.prog('c.bake',FULLV,BAKE),hole:E.prog('c.hole',FULLV,HOLE),orb:E.prog('c.orb',QUADV,ORB),th:E.prog('c.th',THV,THF)}},
 leave(){Eng.free(map);map=null;key='';Eng.add(0)},
 tick(s,dt){
  const {W,H,tall}=s,gh=s.mode==='ghost';const hx=tall?W*.60:W*.655,hy=tall?H*.27:H*.445,S=tall?Math.min(W*.62,H*.42):Math.min(H,W*.60)
  const D=15,inc=.145,eye=[0,Math.sin(inc)*D,-Math.cos(inc)*D];this.c=cam(eye,[0,0,0],S*.90,[hx,hy]);this.ro=-.30
  const sh=2.6/D*S*.90;s.maya={x:hx,y:hy,r:sh};s.TPc=(s.TPc||0)+dt*(.34+.14*s.E+.12*s.X);near(cs,'dim',gh||s.mode==='gaming'?.22:1-.50*s.dlg,dt,4);s.src=[hx,hy]
  const x0=tall?22:Math.max(34,W*.034),top=tall?Math.max(118,H*.13):H*.155,bot=tall?H*.80:H*.80,st=(bot-top)/8,or=Math.min(st*.36,tall?24:34)
  s.orbs.forEach((o,j)=>{const y=top+st*(j+.5),u=(j-3.5)/3.5,ty=y,ay=tall?y:H*.465+u*S*.31,ax=tall?W-or-20-Math.sin((j+.5)/8*Math.PI)*8:hx-Math.sqrt(Math.max(0,1-u*u*.62))*S*.44;let x=ax+s.mouse[0]*5,yy=ay+Math.sin(s.T*.5+j*1.3)*2.5+s.mouse[1]*3,r=or*(1+.10*o.f),a=1
   const k=s.trip&&s.trip.i===j?s.trip.k:s.foc===j&&s.dlg>0?1:0;if(k>0)o.tr=Math.max(k,o.tr||0);else o.tr=Math.max(0,(o.tr||0)-dt*.9);const t=o.tr*o.tr*(3-2*o.tr)
   if(t>0){const dx=x-hx,dy=yy-hy,R0=Math.hypot(dx,dy),a0=Math.atan2(dy,dx),rr=R0*(1-t)+sh*.55*t,an=a0-t*4.3;x=hx+Math.cos(an)*rr;yy=hy+Math.sin(an)*rr*(1-.45*Math.sin(t*Math.PI));r*=1-.72*t;a=Math.min(1,(1-t)*7)}
   Object.assign(o,{x,y:yy,r,a});o.lx=x0;o.ly=ty-st*.36;o.al='l';o.ty=ty;o.big=1})
 },
 draw(s){
  const E=Eng,gl=E.gl,p=this.p,c=this.c;for(const k in p)if(!E.ready(p[k]))return false
  const nk=[E.SW,E.SH,s.W,s.H].join();if(nk!==key){key=nk;E.free(map);map=E.target(E.SW,E.SH,1,E.f16?gl.RGBA16F:gl.RGBA8);E.add(E.SW*E.SH*8);gl.bindFramebuffer(gl.FRAMEBUFFER,map.f);gl.viewport(0,0,E.SW,E.SH);E.use(p.bake,c,{R:[s.W,s.H],RO:this.ro});E.strip();gl.bindFramebuffer(gl.FRAMEBUFFER,null)}
  const com={...c,R:[s.W,s.H],T:s.T,C1:s.C1,C2:s.C2,E:s.E,V:s.V,X:s.X};E.bind(1,map.t);E.use(p.hole,com,{I:1,RO:this.ro,DIM:cs.dim,WV:s.wave,TP:s.TPc%900,ER:s.ER*.6,LB:s.tall?.0:1});E.strip()
  if(s.mode==='ghost'||s.mode==='gaming')return true
  gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
  s.orbs.forEach((o,j)=>{const x1=o.lx+(o.lw||200)+14,y1=o.ty,x0=o.x-o.r*1.05,m=(1-s.dlg)*(1-Math.min(1,(o.tr||0)*4));if(m<.01||x0-x1<12)return;E.use(p.th,com,{P0:[x0,o.y],P1:[x1,y1],PC:[x0-(x0-x1)*.45,o.y],PD:[x1+(x0-x1)*.45,y1],WD:9,A:m,F:o.f,SD:j*.23});E.strip(128)})
  for(const o of s.orbs){const a=o.a*(1-s.dlg*.85);if(a<.01)continue;const d=[s.maya.x-o.x,o.y-s.maya.y],l=Math.hypot(...d)||1;E.use(p.orb,com,{O:[o.x,o.y,o.r,2],K:o.k,L:V3.nor([d[0]/l,d[1]/l,.12]),A:a,F:o.f,V:s.V});E.strip()}
  gl.disable(gl.BLEND);return true
 }}
}
