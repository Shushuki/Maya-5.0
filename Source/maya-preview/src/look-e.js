/* ---- LOOK 5, DEEP SEA: Maya is a glowing jellyfish. Eight of her long arms each hold a small living light ---- */
{
const WAT=NAT+`vec3 wat(vec3 d){float y=d.y;vec3 c=mix(vec3(.0012,.0060,.0150),vec3(.0035,.030,.058),smoothstep(-.50,.18,y));c=mix(c,vec3(.020,.155,.205),smoothstep(.05,.62,y));return c+vec3(.10,.40,.42)*pow(max(dot(d,normalize(vec3(-.32,.74,.62))),0.),9.)*.55;}
`
const BAKE=HEAD+CAM+WAT+`in vec2 uv;out vec4 o;
float ridge(vec3 p,int k){float a=0.,w=.55;for(int i=0;i<k;i++){float n=1.-abs(n3(p+float(i)*5.1).x*1.25);a+=n*n*w;p=p*2.05+1.7;w*=.5;}return a;}
float map(vec3 p,int k){float bed=-2.55+n3(vec3(p.xz*.13,1.)).x*.9+n3(vec3(p.xz*.42,3.)).x*.22;float side=smoothstep(2.6,9.5,abs(p.x+.6*sin(p.z*.31))-1.4*smoothstep(8.,20.,p.z)+n3(vec3(p.z*.35,2.,step(0.,p.x)*7.)).x*1.6);
 bed+=side*(2.0+2.9*ridge(vec3(p.xz*.22,4.),2));float d=p.y-bed;if(d>2.6)return d*.6;d-=(ridge(p*.62,k)-.45)*.75*(.25+side)+n3(p*3.7).x*.05*(.4+side);
 /* corals and sponges on the reef */
 vec2 g=p.xz*1.35,c=floor(g);float h=hash(c+3.);if(h>.45){vec2 j=c+.5+(vec2(hash(c),hash(c+9.))-.5)*.4;vec3 q=vec3((g-j).x/1.35,p.y-bed,(g-j).y/1.35);float r=length(q.xz);float ht=.18+.62*hash(c+5.)*hash(c+6.)*1.6;if(h>.80){float t=clamp(q.y/ht,0.,1.),a=atan(q.z,q.x);float f=length(vec2(r-(.05+.22*t*t),max(q.y-ht,0.)))-.022-.012*sin(a*9.+q.y*14.);d=min(d,f*.6);}else{float b=length(q-vec3(0.,.08,0.))-.20-.05*n3(q*11.+h*9.).x-.02*n3(q*31.).x;d=min(d,b*.7);}}
 return d*.55;}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec3 rd=ray(x);vec3 c=wat(rd);float a=90.,t=1.6;bool hit=false;for(int i=0;i<260;i++){float d=map(EY+rd*t,3);if(d<.0012*t){hit=true;break;}t+=max(d,.002*t);if(t>42.)break;}
 if(hit){vec3 p=EY+rd*t;vec2 e=vec2(.0022*t,0);vec3 n=normalize(vec3(map(p+e.xyy,5)-map(p-e.xyy,5),map(p+e.yxy,5)-map(p-e.yxy,5),map(p+e.yyx,5)-map(p-e.yyx,5)));
  float occ=clamp(.35+map(p+n*.35,3)*2.2,0.,1.)*clamp(.4+map(p+n*.12,3)*7.,0.,1.);float k=n3(p*1.7).x*.5+.5,gr=n3(p*13.).x*.5+.5;vec3 m=mix(vec3(.11,.10,.09),vec3(.26,.21,.15),k)*(.6+.7*gr);m=mix(m,vec3(.32,.11,.15),smoothstep(.55,.8,n3(p*.8+4.).x*.5+.5)*.8);m=mix(m,vec3(.30,.27,.21),smoothstep(.8,.97,n.y)*.6);
  vec3 L=normalize(vec3(-.32,.90,-.10));float df=max(dot(n,L),0.);c=m*(vec3(.20,.80,1.05)*df*.95+vec3(.02,.09,.16)*(.4+.6*n.y))*occ*exp(min(p.y,0.)*.16);
  float sp=n3(p*7.).y;float bi=smoothstep(.62,.80,sp)*smoothstep(-.1,.4,n3(p*.6+9.).z);c+=mix(vec3(.05,.65,.75),vec3(.55,.16,.70),step(.5,n3(p*.5).w*.5+.5))*bi*.40*occ;
  c=mix(wat(vec3(rd.x,rd.y*.35+.02,rd.z)),c,exp(-t*.150));a=t;}
 o=vec4(c,a);}`
const MAIN=HEAD+SOFT+CAM+WAT+`in vec2 uv;out vec4 o;uniform sampler2D I;uniform vec3 C1,TI,MY;uniform float DIM,BL,E,V,ER;
float caus(vec2 p){vec2 q=p*1.3;float a=1.-abs(n3(vec3(q,T*.22)).x+n3(vec3(q*1.7+3.,T*.27)).y*.6);float b=1.-abs(n3(vec3(q*1.25+7.,T*.19)).z+n3(vec3(q*2.1,T*.24)).x*.5);return pow(clamp(min(a,b)*1.12,0.,1.),7.);}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec3 rd=ray(x);vec3 c=soft(I,uv,BL);float t=textureLod(I,uv,0.).a;vec2 q=x/R.y;float as=R.x/R.y;
 if(t<60.){vec3 p=EY+rd*t;c+=c*caus(p.xz+p.y*.4)*1.7*exp(-t*.10);}
 c+=c*(rd.y>0.?caus(rd.xz/(rd.y+.08)*1.2)*.35*smoothstep(.10,.40,rd.y):0.);
 vec2 l=vec2(as*.30,-.55),v=q-l;float an=atan(v.x,v.y);float ra=n3(vec3(an*7.,T*.05,1.)).x*.5+n3(vec3(an*17.,T*.08,4.)).x*.35+n3(vec3(an*39.,T*.10,7.)).x*.15;c+=vec3(.045,.20,.23)*smoothstep(.02,.75,ra)*exp(-length(v)*1.35)*1.35;
 /* the small bits that drift in every real sea */
 for(float i=0.;i<4.;i++){float z=7.+i*7.;vec2 g=q*z+vec2(sin(T*.10+i)*.5+T*.03*(i-1.5),-T*.055*(1.+i*.3)),k=floor(g),f=fract(g)-.5;float h=hash(k+i*17.);vec2 j=(vec2(hash(k+3.),hash(k+8.))-.5)*.7;float r=.010+.022*hash(k+5.),bk=(i<1.)?.05:.0;float d=length(f-j);c+=(vec3(.16,.42,.46)*(.3+uv.y)+C1*exp(-length(q-MY.xy)*4.)*.8)*step(.62,h)*smoothstep(r+bk+.02,r*.3,d)*(i<1.?.12:.42);}
 float d=length(q-MY.xy)/MY.z;c+=C1*exp(-d*.95)*(.030+.075*E+.10*V);c*=TI*DIM;c=mix(c,c*vec3(1.6,1.05,.45),ER);c*=1.-.42*pow(length((uv-vec2(.5,.56))*vec2(1.2,1.)),2.)*2.;c=1.-exp(-c*2.3);c=mix(c,c*c*(3.-2.*c),.55);o=vec4(sqrt(c)+(hash(gl_FragCoord.xy)-.5)/255.,1);}`
/* the bell: light is added up on its way through the thin skin, like through real jelly */
const BELL=HEAD+NAT+`in vec2 p;out vec4 o;uniform vec3 C1,C2;uniform float A,PU,E,V,X,SD,Q;uniform vec2 TL;
void main(){if(length(p*vec2(1.,.92)-vec2(0.,.20))>1.28)discard;float cx=cos(TL.x),sx=sin(TL.x),cz=cos(TL.y),sz=sin(TL.y);mat3 M=mat3(cz,sz,0.,-sz,cz,0.,0.,0.,1.)*mat3(1.,0.,0.,0.,cx,sx,0.,-sx,cx);vec3 a=M*vec3(p,1.5),rd=M*vec3(0,0,-1);vec3 acc=vec3(0);float tr=1.;int n=int(Q);float dt=3./float(n),j=ign(gl_FragCoord.xy+fract(T*7.)*37.);
 for(int i=0;i<n;i++){vec3 q=a+rd*(float(i)+.35+j*.3)*dt;float y=q.y,pw=1.+PU*.17*smoothstep(.55,-.4,y);vec2 h=q.xz/pw;float rr=length(h),ph=atan(h.y,h.x);float S=length(vec3(h.x,y>0.?y*1.24:y*.70,h.y));if(S>1.12||y<-.50)continue;
  float low=-.36+.030*cos(ph*16.)+.012*cos(ph*48.);float cut=smoothstep(low-.02,low+.03,y);float f=(S-.98)/.030,sh=exp(-f*f)*cut;float f2=(S-.82-.030*cos(ph*16.))/.045,in_=exp(-f2*f2)*cut*smoothstep(-.30,.0,y);
  float cn=pow(.5+.5*cos(ph*16.+n3(vec3(rr*3.,cos(ph)*2.,SD)).x*.5),14.)+.55*pow(.5+.5*cos(ph*64.+n3(vec3(rr*4.,cos(ph)*2.,SD+3.)).x*1.4),6.)*smoothstep(.45,.8,rr)*.6;cn*=smoothstep(.10,.35,rr);
  float gd=9.;for(int k=0;k<4;k++){float an=float(k)*1.5708+.785;vec2 g=h-vec2(cos(an),sin(an))*.27;float gp=dot(normalize(g+1e-4),-vec2(cos(an),sin(an)));gd=min(gd,abs(length(g*vec2(1.,1.15))-.125));}float go=exp(-gd*gd*900.)*exp(-pow((y-.40)/.05,2.));
  float fil=smoothstep(1.,.55,S)*cut*.05;float wv=1.+V*1.5*(.5+.5*sin(y*9.+T*5.))+X*.5*(.5+.5*sin(rr*9.-T*3.));float rim=exp(-pow((y-low)/.045,2.))*exp(-pow((S-.96)/.07,2.));
  vec3 s=mix(C1,C2,.35)*sh*(.22+1.35*cn)+C1*in_*(.14+1.7*cn)*.7+C1*fil+mix(C1,C2,.6)*rim*1.7+mix(vec3(1.,.40,.66),C2,.18)*go*2.6;
  acc+=tr*s*wv*dt*(.80+1.5*E);tr*=exp(-(sh*.9+in_*.8+go*4.)*dt*1.6);}
 vec3 c=1.-exp(-acc*1.6);o=vec4(sqrt(c),(1.-tr)*.80)*A;}`
/* long arms: thin ribbons that sway */
const ARMV=HEAD+`uniform vec2 R,MC;uniform vec4 AR[8];uniform float MR,PU,SF[8];uniform int MO,SEG;out vec2 q;flat out float id;out float dp;out float fl;
void main(){float t=float(gl_VertexID>>1)/float(SEG-1),s=float(gl_VertexID&1)*2.-1.;float i=float(gl_InstanceID);id=i;fl=0.;vec2 a[2];float w=1.;for(int k=0;k<2;k++){float u=t+float(k)*.012;vec2 x;
  if(MO==0){float ph=i*2.39996,h=fract(i*.618),z=sin(ph);dp=z;float L=(1.9+2.1*h)*MR;float pw=1.+PU*.15;x=vec2(cos(ph)*.90*pw*(1.-.30*u),.0)*MR;x.y=(.30+.10*z)*MR+L*u;x.x+=MR*u*(.42*sin(T*.55-u*3.6+ph)+.16*sin(T*.9-u*8.+i*1.7))+MR*.10*sin(T*.4)*u;x+=MC;w=mix(1.1,.35,u);}
  else if(MO==1){float f=(i-2.)/2.;dp=1.;float L=(1.75+.35*fract(i*.618))*MR;x=vec2(f*.20*MR*(1.+u*.8),.05*MR+L*u);x.x+=MR*(u*.34*sin(T*.5-u*3.+i*1.3)+u*.07*sin(T*1.1-u*11.+i*2.));x+=MC;w=MR*(.050+.135*sin(min(u*1.25,1.)*3.0)*(1.-.4*u));}
  else{vec4 g=AR[int(i)];vec2 A0=vec2(g.z,.30)*MR+MC,B0=g.xy,v=B0-A0;float r=1.-u;vec2 c1=A0+vec2(v.x*.10,length(v)*.34),c2=B0+vec2(-v.x*.42,abs(v.x)*.10-max(v.y,0.)*.25);x=r*r*r*A0+3.*r*r*u*c1+3.*r*u*u*c2+u*u*u*B0;float e=u*(1.-u)*4.;x+=vec2(sin(T*.6-u*5.+i),.5*cos(T*.5-u*4.+i*2.))*MR*.085*e;dp=1.;fl=SF[int(i)];w=8.;}
  a[k]=x;}vec2 d=normalize(a[1]-a[0]+1e-5),x=a[0]+vec2(-d.y,d.x)*s*(MO==0?w+1.5:w);q=vec2(t,s);gl_Position=vec4(x.x/R.x*2.-1.,1.-x.y/R.y*2.,0,1);}`
const ARMF=HEAD+`in vec2 q;in float dp,fl;flat in float id;out vec4 o;uniform vec3 C1,C2;uniform float A,E,V;uniform int MO;
void main(){float t=q.x,y=q.y;vec3 c;float a=0.;if(MO==0){float k=smoothstep(1.,.15,abs(y));float pu=pow(.5+.5*sin(t*9.-T*1.6+id*2.1),12.);c=mix(C1,C2,.35)*k*(.05+.15*(dp*.5+.5)+pu*(.22+.7*E)+.22*V)*pow(1.-t,.8);c*=smoothstep(0.,.03,t);}
 else if(MO==1){float n=n3(vec3(t*15.,id*3.,T*.25)).x,n2=n3(vec3(t*42.,y*1.5+id,T*.3)).x;float ed=.62+.38*n;float m=smoothstep(ed,ed-.16,abs(y));float f=pow(.5+.5*cos(y*6.+n*4.+n2*1.5),3.);float li=exp(-pow((abs(y)-ed+.08)*11.,2.));c=(mix(C1,C2,.45)*(.10+.42*f+.55*li)+vec3(1.,.5,.7)*.10*f)*m*(.42+.9*E+.7*V)*smoothstep(0.,.10,t)*smoothstep(1.,.55,t);a=m*.30*smoothstep(1.,.6,t)*smoothstep(0.,.1,t);}
 else{float d=abs(y)*8.;float pu=exp(-pow((fract(t*1.2-T*.38+id*.23)-.5)*7.,2.));c=mix(C1,C2,.5)*(smoothstep(2.2,.3,d)*(.34+.9*fl)+exp(-d*d*.07)*(.05+.35*fl))+mix(C1,vec3(1.),.6)*pu*exp(-d*d*.16)*(.16+1.4*fl);c*=smoothstep(0.,.06,t);}
 o=vec4(sqrt(1.-exp(-c*1.5)),a)*A;}`
/* the small lights: clear jelly balls with eight shining rows, as comb jellies have */
const ORB=HEAD+SIGNS+`in vec2 p;out vec4 o;uniform vec3 C1,C2;uniform float A,F,SD;uniform int K;
void main(){float r=length(p),aa=fwidth(r)*1.3;vec3 c=vec3(0);float al=0.;if(r<1.){float z=sqrt(1.-r*r);vec3 n=vec3(p,z);vec3 b=vec3(.0,.022,.036);c=b*(.35+.65*z)+C1*pow(1.-z,2.2)*.60+C1*exp(-r*r*2.4)*(.055+.22*F);
  for(int s=0;s<2;s++){vec3 q=vec3(p,s==0?z:-z);q.xy=rot(.30+.08*sin(T*.4+SD))*q.xy;float ph=atan(q.z,q.x)+T*.10+SD,w=abs(fract(ph/6.2832*8.)-.5)*2.;float wd=length(q.xz);float ln=smoothstep(.17,.05,(1.-w)*wd)*smoothstep(.10,.35,wd);float be=.55+.45*sin(q.y*34.);float ru=.5+.5*sin(q.y*3.4+T*1.3+ph*.5+SD);vec3 ir=.5+.5*cos(6.283*(vec3(.0,.33,.60)+q.y*.55+T*.09+SD*.1));c+=mix(C1,ir,.62)*ln*be*(.10+.62*ru*ru+.5*F)*(s==0?1.:.30);}
  c*=mix(1.,.34,smoothstep(.70,.42,length(p)));float d=sign8(K,p*1.72),w=fwidth(d);c+=mix(vec3(.88,.97,1.),mix(C1,vec3(1.),.6),F)*(smoothstep(w,-w,d)*(1.+.7*F)+exp(-max(d,0.)*8.)*(.06+.22*F));
  vec3 L=normalize(vec3(-.45,.72,.55));c+=vec3(.8,1.,1.)*pow(max(dot(n,L),0.),120.)*1.1+vec3(.5,.8,.9)*pow(max(dot(n,normalize(vec3(.35,-.8,.5))),0.),14.)*.14;al=smoothstep(1.,1.-aa,r);c*=al;al*=.62+.25*(1.-z);}
 float od=max(r-1.,0.);c+=C1*exp(-od*4.6)*(.05+.40*F)*smoothstep(1.-aa,1.+aa,r)*smoothstep(1.9,1.2,r);o=vec4(sqrt(1.-exp(-c*1.6)),al)*A;}`
const near=Nature.near,cs={dim:1,bl:0,pu:0,y:0},HO=[[-.70,.285],[-.555,.500],[-.365,.625],[-.150,.700]]
let ph=0
LOOK.e={id:4,name:'Deep sea',scale:1,tone:{standard:['#5FD8FF','#EAFBFF'],beast:['#B06BFF','#FBE9FF'],local:['#4DF0B8','#E6FFF5'],ghost:['#5FD8FF','#EAFBFF'],gaming:['#5FD8FF','#EAFBFF'],error:['#FFB454','#FFF3DC']},
 warm(){const E=Eng;Nature.warm();this.p={bake:E.prog('e.bake',FULLV,BAKE),main:E.prog('e.main',FULLV,MAIN),bell:E.prog('e.bell',QUADV,BELL),arm:E.prog('e.arm',ARMV,ARMF),orb:E.prog('e.orb',QUADV,ORB)}},leave(){Nature.free()},
 tick(s,dt){
  const {W,H,tall}=s,off=s.mode==='ghost'||s.mode==='gaming',sw=s.calm?0:1;Nature.tint(s,dt);this.b=cam([0,0,0],[0,0,1],H*.90,[W/2,H*.40]);this.c=this.b
  near(cs,'dim',off?.35:1-.40*s.dlg,dt,4);near(cs,'bl',s.dlg*3.2,dt,5);ph+=dt*(1.25+1.5*s.E+1.2*s.V);const b=Math.sin(ph)*.5+.5;cs.pu=(Math.pow(b,1.7)*2-1)*(s.calm?.3:1);cs.y=Math.cos(ph-.5)
  const R=tall?Math.min(H*.088,W*.19):Math.min(H*.132,W*.085),x=W/2+Math.sin(s.T*.21)*R*.08*sw+s.mouse[0]*7,y=H*(tall?.215:.285)+cs.y*R*.07*sw+s.mouse[1]*4;s.maya={x,y:y+R*.02,r:R};this.tl=[.44+Math.sin(s.T*.33)*.05*sw+s.mouse[1]*.08,Math.sin(s.T*.27)*.07*sw+s.mouse[0]*.06]
  s.orbs.forEach((o,j)=>{let ox,oy;const l=j<4,i=l?j:7-j;if(tall){const c=j%2?1:-1,q=j>>1;ox=W/2+c*W*[.345,.31,.335,.20][q];oy=H*[.175,.345,.495,.635][q]}else{const k=Math.min(H,W*.575);ox=W/2+(l?1:-1)*HO[i][0]*k;const y0=HO[0][1];oy=H*(y0+(HO[i][1]-y0)*Math.min(1,Math.max(.3,(H-s.dock-H*.042-112-H*y0)/(H*(HO[3][1]-y0)))))}
   const k=Nature.trip(s,o,j,dt),r0=(tall?Math.min(H*.032,W*.066):H*.042)*(1+.07*o.f);ox+=Math.sin(s.T*.42+j*1.3)*H*.006*sw+s.mouse[0]*4;oy+=Math.cos(s.T*.5+j*2.1)*H*.005*sw;const up=Math.max(0,(k-.35)/.65),e=up*up;o.hx=ox;o.hy=oy;Object.assign(o,{x:ox+(W/2-ox)*e*.35,y:oy+(H*.48-oy)*e*.35,r:r0*(1+1.7*e),a:1});o.lx=ox;o.ly=oy+r0+(tall?2:8);o.al='c'})
  if(s.foc>=0){const o=s.orbs[s.foc];s.src=[o.x,o.y];s.sr=o.r}
 },
 draw(s){
  const E=Eng,gl=E.gl,p=this.p,c=this.c;for(const k in p)if(!E.ready(p[k]))return false;if(!Nature.bake(p.bake,this.b,s,'e'))return false
  const m=s.maya,com={...c,R:[s.W,s.H],T:s.T,C1:s.C1,C2:s.C2,E:s.E,V:s.V,X:s.X,PU:cs.pu},gh=s.mode==='ghost'||s.mode==='gaming',vis=1-s.dlg*.55
  gl.disable(gl.BLEND);E.use(p.main,com,{I:1,TI:Nature.ti,DIM:cs.dim,BL:cs.bl,ER:s.ER*.5,MY:[m.x/s.H,m.y/s.H,m.r/s.H]});E.strip();gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
  if(!gh)for(let i=0;i<5;i++){const u=((s.T*.0035*(1+i*.23)+i*.37)%1.3)-.15,sz=s.H*(.016+.007*(i%3)),x=s.W*(i%2?1.05-u*1.1:u*1.1-.05),y=s.H*(.13+.085*i+.02*Math.sin(s.T*.2+i));E.use(p.bell,com,{O:[x,y,sz,1.35],TL:[.3,i%2?.35:-.35],SD:i,Q:16,A:.42*vis,E:.1,V:0,X:0,PU:Math.sin(s.T*1.4+i*2)*.9});E.strip();E.use(p.arm,com,{MO:0,SEG:20,MC:[x,y],MR:sz,A:.26*vis,E:0,V:0});gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,40,9)}
  const AR=new Float32Array(32),SF=new Float32Array(8);s.orbs.forEach((o,j)=>{SF[j]=Math.max(s.dlg>0?0:o.f,o.tr>0?Math.min(1,o.tr*3):0);{const v=V3.nor([m.x-o.x,(m.y-o.y)*.55,0]);o.ax=o.x+v[0]*o.r*.98;o.ay=o.y+v[1]*o.r*.98}AR.set([o.ax,o.ay,(j<4?-1:1)*[.88,.66,.42,.16][j<4?j:7-j],0],j*4);if(s.tall)AR[j*4+2]=(j%2?1:-1)*[.9,.7,.5,.2][j>>1]})
  const arm=(MO,n,A,SEG=48)=>{E.use(p.arm,com,{MO,SEG,MC:[m.x,m.y],MR:m.r,A,AR,SF});gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,SEG*2,n)}
  arm(0,34,.95*vis);if(!gh)arm(2,8,(1-s.dlg)*1);arm(1,5,vis)
  E.use(p.bell,com,{O:[m.x,m.y,m.r,1.52],TL:this.tl,SD:0,Q:64,A:1-.45*s.dlg});E.strip()
  if(!gh)for(const o of s.orbs){const a=1-Math.min(1,s.dlg*(s.foc===o.k?5:1.6));if(a<.01)continue;E.use(p.orb,com,{O:[o.x,o.y,o.r,2],K:o.k,F:SF[o.k],SD:o.k*1.7,A:a});E.strip()}
  Nature.glass(s,1,s.src,s.sr||40);gl.disable(gl.BLEND);return true
 }}
}
