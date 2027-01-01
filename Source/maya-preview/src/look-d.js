/* ---- LOOK 4, LAKE: evening at a mountain lake. Maya is a ball of liquid metal above the water, a path of light on the water leads to each orb ---- */
{
const SKY=NAT+`const vec3 SUN=vec3(-.5236,.0591,.8448);
vec3 sky(vec3 d){float y=max(d.y,0.),s=max(dot(d,SUN),0.),b=smoothstep(.5,-.8,d.z);
 vec3 c=mix(mix(mix(vec3(.115,.105,.17),vec3(.38,.17,.10),pow(s,3.5)),vec3(.13,.095,.17),b),vec3(.052,.074,.165),smoothstep(0.,.21,y));c=mix(c,vec3(.010,.020,.066),smoothstep(.12,.66,y));
 return c+vec3(1.,.40,.14)*(pow(s,8.)*.60*exp(-y*4.)+pow(s,30.)*.5)+vec3(1.,.70,.38)*pow(s,260.)*1.6;}
vec3 cloud(vec3 d,vec3 c){float y=max(d.y,0.);if(y<.004)return c;vec2 q=d.xz/(y+.16);float s=max(dot(d,SUN),0.);vec2 w=vec2(fb(vec3(q*.7,1.)),fb(vec3(q*.7,8.)))*.5;float n=fb(vec3(q*vec2(.42,1.15)+w,3.)),m=smoothstep(.09,.46,n+.10*fb(vec3(q*4.+w*2.,6.)));
 vec3 l=mix(vec3(.105,.085,.155),vec3(.95,.37,.18),.06+.94*pow(s,5.5))*(1.15-.55*smoothstep(.15,.5,n));return mix(c,l,m*.74*smoothstep(.0,.10,y)*smoothstep(1.2,.35,y));}
`
const BAKE=HEAD+CAM+SKY+`in vec2 uv;out vec4 o;
float ridge(vec2 p,int k){float a=0.,w=.55,pr=1.;for(int i=0;i<k;i++){float n=1.-abs(n3(vec3(p,float(i)*3.7+.5)).x*1.25);n*=n;a+=n*w*pr;pr=clamp(n*1.3,0.,1.);p=rot(.63)*p*2.03+3.1;w*=.52;}return a;}
float shore(vec2 p){return p.y-(17.5-abs(p.x-1.)*.42+n3(vec3(p.x*.22,p.y*.1,2.)).x*2.6+n3(vec3(p.x*.9,p.y*.4,5.)).x*.5);}
float land(vec2 p,int k){float s=shore(p);if(s<0.)return -.25+s*.05;float v=.30+.70*smoothstep(4.,34.,abs(p.x-3.-p.y*.05));return min(s*.10,.35)+smoothstep(0.,16.,s)*(1.1+n3(vec3(p*.16,4.)).x*.8)*v+ridge(p*.036+vec2(.35,.1),k)*25.*smoothstep(5.,46.,s)*v;}
float tree(vec2 p,float h,out float id){vec2 g=p*2.9;vec2 c=floor(g);float b=0.;id=0.;for(int y=0;y<2;y++)for(int x=0;x<2;x++){vec2 k=c+vec2(x,y)-step(fract(g),vec2(.5));vec2 j=k+.5+(vec2(hash(k),hash(k+7.))-.5)*.75;float e=hash(k+3.),den=smoothstep(-.60,-.15,n3(vec3(k*.045,9.)).x+(e-.5)*.4);float H=(.55+.75*e)*den*smoothstep(5.6,3.2,h+e)*smoothstep(.02,.30,h);H*=step(.30,H);
  float r=length(g-j)/(.40+.14*e);float t=H*(1.-r);t+=.09*H*(fract(t/H*6.+e)-.5)*step(.01,H);if(r<1.&&t>b){b=t;id=e+.01;}}return b;}
vec3 planet(vec2 q,vec3 c,vec3 d){vec2 m=vec2(.335,-.292);float r=.118;vec2 v=(q-m)/r;v=rot(.42)*v;float l=length(v);vec3 L=normalize(vec3(-.62,-.58,.34));L.xy=rot(.42)*L.xy;float lit=0.;vec3 pc=vec3(0);float on=smoothstep(1.,.985,l)*.96;
 if(l<1.){vec3 n=vec3(v,sqrt(1.-l*l));lit=smoothstep(-.10,.75,dot(n,L));float bn=n3(vec3(v.x*.6,v.y*7.+n3(vec3(v*3.,1.)).x*.5,1.)).x*.5+n3(vec3(v.x*2.,v.y*22.,3.)).x*.25;pc=mix(vec3(.62,.46,.40),vec3(.86,.72,.60),.5+bn)*lit*.42;}
 vec2 e=vec2(v.x,v.y/.20);float er=length(e),k=smoothstep(1.32,1.36,er)*smoothstep(2.25,2.18,er)*(.45+.4*n3(vec3(er*11.,2.,2.)).x+.25*n3(vec3(er*31.,5.,2.)).x)*(1.-.85*smoothstep(1.70,1.73,er)*smoothstep(1.80,1.77,er));float bh=step(v.y,0.)*on;float sh=smoothstep(.95,1.05,length(v-L.xy/max(.3,.62)*-.0-vec2(.5,.45)));
 c=mix(c,c*.80+pc,on);return c+vec3(.62,.50,.44)*max(k,0.)*.30*(1.-bh)*mix(.25,1.,sh);}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec3 rd=ray(x);vec2 q=(x-PP)/R.y;vec3 c=sky(rd);
 for(float i=0.;i<2.;i++){vec2 g=q*(46.+i*50.),f=fract(g)-.5,k=floor(g);float h=hash(k+i*9.);c+=vec3(.9,.95,1.)*step(.90,h)*exp(-dot(f,f)*(420.-160.*i))*smoothstep(.10,.55,rd.y)*(.25+.7*hash(k+2.));}
 c=planet(q,c,rd);c=cloud(rd,c);float a=900.;
 if(rd.y<.50){float t=9.,h=0.,id=0.,pt=t;bool hit=false;
  for(int i=0;i<620;i++){vec3 w=EY+rd*t;if(t>150.||w.y>27.)break;h=land(w.xz,4);float d=w.y-h;if(d<1.5&&h<5.5&&h>.05){float tr=tree(w.xz,h,id);d-=tr;if(tr<=0.)id=0.;}else id=0.;if(d<.0015*t*.5){hit=true;break;}pt=t;t+=max(d*(id>0.||d<1.5?.20:.42),.0035*t*.6);}
  if(hit){float l=pt,r=t;for(int i=0;i<7;i++){float m=(l+r)*.5;vec3 w=EY+rd*m;float hh=land(w.xz,4),z;if(hh<5.5&&hh>.05)hh+=tree(w.xz,hh,z);if(w.y<hh)r=m;else l=m;}t=r;
   vec3 w=EY+rd*t;float e=.0034*t;h=land(w.xz,7);vec3 n=normalize(vec3(h-land(w.xz+vec2(e,0),7),e*1.15,h-land(w.xz+vec2(0,e),7)));vec3 L=normalize(vec3(-.86,.36,.10));
   float sh=1.;{float s=.4;for(int i=0;i<34;i++){vec3 v=w+vec3(0,.12,0)+L*s;float g=v.y-land(v.xz,3);sh=min(sh,smoothstep(-.02,.10,g/s*2.2+.03));s+=.35+s*.11;if(sh<.01)break;}}
   float nn=fb(vec3(w.xz*.7,w.y*.7));vec3 m=mix(vec3(.055,.050,.056),vec3(.16,.135,.125),smoothstep(-.35,.4,nn));m=mix(m,vec3(.045,.060,.034),smoothstep(.72,.88,n.y)*smoothstep(8.5,4.,w.y+nn*3.));float sn=smoothstep(.52,.80,n.y+nn*.26)*smoothstep(5.2,8.2,w.y+nn*4.);m=mix(m,vec3(.78,.82,.92),sn);
   float df=max(dot(n,L),0.),am=.5+.5*n.y;
   if(id>0.){vec3 v=vec3(rd.x,0,rd.z);float ed=n3(vec3(w.xz*26.,w.y*20.)).x;n=normalize(vec3(n3(w*9.).x,.7,-.5));m=mix(vec3(.016,.030,.024),vec3(.040,.055,.030),id)*(1.+.5*ed);df=max(dot(n,L),0.)*.5+.12*smoothstep(.0,1.,w.y-h);am=.35+.5*clamp((w.y-h)*1.4,0.,1.);}
   vec3 s=m*(vec3(2.3,1.02,.50)*df*sh+vec3(.13,.18,.36)*am+vec3(.30,.16,.13)*.15*max(0.,-n.z));vec3 hz=sky(normalize(vec3(rd.x,.03,rd.z)));float f=1.-exp(-max(t-12.,0.)*.0098);s=mix(s,hz*.80,f*(1.-.35*smoothstep(0.,14.,w.y)));c=s;a=t;}}
 o=vec4(c,a);}`
/* what a mirror ball sees: the same evening all around */
const ENV=SKY+`vec3 env(vec3 d){float m=1.;if(d.y<0.){d.y=-d.y;m=.62;}float az=atan(d.x,d.z);vec3 c=sky(d);float s=max(dot(d,SUN),0.);float n=n3(vec3(d.xz/(d.y+.25)*vec2(.8,1.6),3.)).x*.6+n3(vec3(d.xz/(d.y+.25)*vec2(2.,4.),7.)).x*.3;c=mix(c,mix(vec3(.12,.10,.175),vec3(1.05,.44,.24),.05+.95*pow(s,4.)),smoothstep(.0,.45,n)*.7*smoothstep(.02,.2,d.y));
 float r=.13+.10*n3(vec3(sin(az)*2.2,cos(az)*2.2,2.)).x+.045*n3(vec3(sin(az)*7.,cos(az)*7.,4.)).x;float g=smoothstep(.012,-.012,d.y-r);c=mix(c,mix(vec3(.030,.034,.052),sky(vec3(d.x,.03,d.z))*.45,.30+.4*smoothstep(0.,.2,d.y)),g);c*=1.-.55*smoothstep(.03,.0,d.y);return c*m;}
`
const MAIN=HEAD+SOFT+CAM+ENV+`in vec2 uv;out vec4 o;uniform sampler2D I;uniform vec4 SP[9];uniform float SF[9],E,V,X,DIM,BL,WV,ER,PA;uniform vec4 WN,RP;uniform vec3 C1,C2,TI;
vec2 rip(vec2 p,vec2 c,float f,float sp,float a,float k){vec2 v=p-c;float r=length(v)+.001;return v/r*cos(r*f-T*sp)*a*exp(-r*k);}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec3 rd=ray(x);vec3 c;float hy=PP.y/R.y;
 float yh=max(x.y,PP.y+.5);
 if(rd.y>=0.){c=soft(I,uv,BL);float t=textureLod(I,uv,0.).a;t=min(t,70.);float h=EY.y+rd.y*t;for(float i=0.;i<3.;i++){float z=mix(13.,40.,i/2.);if(z>t)break;vec3 w=EY+rd*z;float n=.5+.5*fb(vec3(w.x*.10+T*.018*(i+1.),w.y*.55,z*.1+T*.01));c=mix(c,sky(vec3(rd.x,.05,rd.z))*.85,smoothstep(.30,.85,n)*exp(-w.y*(1.6-.35*i))*.50);}}
 else{float t=min(-EY.y/rd.y,400.);vec2 p=EY.xz+rd.xz*t;float lod=exp(-t*.030);
  vec2 n=(n3(vec3(p*.9,T*.20)).xy*.5+n3(vec3(p*2.3+4.,T*.33)).yz*.34+n3(vec3(p*6.1,T*.5)).xy*.16)*.032*lod+n3(vec3(p.x*.25,p.y*.09,T*.05)).xy*.006;float calm=smoothstep(-.2,.5,n3(vec3(p*vec2(.12,.35),T*.02)).x);n*=.45+.8*calm;
  n+=rip(p,SP[8].xz,8.,3.6,.012+.085*V+.02*E,.85);for(int i=0;i<8;i++)n+=rip(p,SP[i].xz,24.,3.2,.012+.07*SF[i],3.4);
  if(RP.z>.001){vec2 v=p-RP.xy;float r=length(v)+.001,f=RP.z*7.;n+=v/r*sin((r-f)*7.)*.20*RP.w*exp(-pow((r-f)*1.1,2.))*(1.-RP.z);}
  vec3 N_=normalize(vec3(n.x,1.,n.y)),rf=reflect(rd,N_);rf.y=abs(rf.y);float fr=.03+.97*pow(1.-max(dot(-rd,N_),0.),4.);fr=mix(fr,1.,.22);
  vec2 q=vec2(x.x,2.*PP.y-x.y)+vec2(n.x*1.1,-n.y*2.6)*FL*.8;q.y=PP.y-abs(PP.y-q.y);q.x=clamp(q.x,2.,R.x-2.);vec3 m=q.y>0.?soft(I,vec2(q.x/R.x,1.-q.y/R.y),max(BL,1.2)):env(rf);m=mix(m,env(rf),smoothstep(R.y*.10,0.,q.y));
  vec3 P=vec3(p.x,0.,p.y);float sh=1.;for(int i=0;i<9;i++){vec3 k=P-SP[i].xyz;float r=SP[i].w;if(r<.001)continue;float b=dot(k,rf),d=b*b-dot(k,k)+r*r,e=fwidth(b)*r*.5+.0001;if(d>0.&&b<0.){vec3 sn=(k+rf*(-b-sqrt(d)))/r;vec3 e2=env(reflect(rf,normalize(sn)))*.95;m=mix(m,e2,smoothstep(0.,.18*r*r,d));}m+=C1*SF[i]*exp(-max(sqrt(max(dot(k,k)-b*b,0.))/r-1.,0.)*5.)*.10*step(b,0.);}
  c=mix(vec3(.004,.011,.017),m*.93,fr);
  /* the paths of light from Maya to the orbs */
  float gl=n3(vec3(p*vec2(9.,5.),T*.6)).x*.5+.5;gl=smoothstep(.42,.85,gl);float all=0.;for(int i=0;i<8;i++){vec2 a=SP[8].xz,b=SP[i].xz,v=b-a;float L=length(v),u=clamp(dot(p-a,v)/(L*L),0.,1.);vec2 w=vec2(-v.y,v.x)/L;float off=dot(p-a,w)+sin(u*3.1416)*.22*sign(v.x)+n.x*3.;float wd=.055+.03*u;float d=(u<=0.||u>=1.)?length(p-(a+v*u)):abs(off);float g=exp(-d*d/(wd*wd));float fl=SF[i];float pu=fract(u-T*.35);all=max(all,g*(.15+.45*gl)*(.55+1.8*fl)*PA)+g*fl*exp(-pow((pu-.5)*6.,2.))*1.1*PA;float rr=length(p-b)/max(SP[i].w,.01);c+=C1*exp(-pow((rr-1.15)*5.,2.))*(.10+.7*fl)*PA+C1*exp(-rr*rr*.5)*(.05+.35*fl)*PA;c+=C1*exp(-d*d*9.)*fl*.10*PA;}
  c+=mix(C1,vec3(1.),.25)*all*.85;c+=C1*exp(-dot(p-SP[8].xz,p-SP[8].xz)*.55)*(.02+.09*E+.12*V);
  if(WN.z>1.){vec2 u=vec2((x.x+n.x*500.-WN.x)/WN.z,(x.y-WN.y-WN.w-6.)/90.);c=mix(c,mix(C1*.20,vec3(.55,.55,.6)*.2,.5),smoothstep(-.01,.02,u.x)*smoothstep(1.01,.98,u.x)*exp(-max(u.y,0.)*1.6)*.6*DIM);}
  float t2=min(t,40.);float mi=.5+.5*fb(vec3(p.x*.10+T*.03,.2,p.y*.12));c=mix(c,sky(vec3(rd.x,.05,rd.z))*.85,smoothstep(.30,.9,mi)*smoothstep(8.,26.,t2)*.42);}
 c*=TI*DIM;c=mix(c,c*vec3(1.35,1.,.55),ER);c*=1.-.32*pow(length((uv-.5)*vec2(1.15,1.)),2.)*2.;c=1.-exp(-c*1.95);c=mix(c,c*c*(3.-2.*c),.30);o=vec4(sqrt(c)+(hash(gl_FragCoord.xy)-.5)/255.,1);}`
const ORB=HEAD+CAM+ENV+SIGNS+`in vec2 p;out vec4 o;uniform vec3 CW,C1,C2,TI;uniform float A,F,E,V,LI,DIM;uniform int K;
void main(){float r=length(p),aa=fwidth(r)*1.3;vec3 c=vec3(0);float al=0.;if(r<1.){float z=sqrt(1.-r*r);vec3 v=vec3(p,z),n=v.x*BX+v.y*BY-v.z*BZ,rd=normalize(CW-EY);bool big=K>7;vec3 m=n;float ln=0.;
  if(big){vec3 q=n*1.5+vec3(0,T*.10,T*.07);vec4 w=n3(q),w2=n3(q*2.1+w.xyz*.8);m=normalize(n+(w.xyz*.34+w2.xyz*.17)*(.85+.45*E)+n*0.+normalize(vec3(n.x,0.,n.z)+.001)*sin(n.y*15.+T*6.5)*V*.22);float h=w.w*.6+w2.w*.4+n.y*.35;float f=abs(fract(h*5.-T*.12*LI)-.5),wd=fwidth(h*5.);ln=smoothstep(wd*1.6,wd*.3,f)+exp(-f*9.)*.10;ln*=smoothstep(.02,.35,z);}
  else m=normalize(n+n3(n*2.+CW).xyz*.05);
  vec3 rf=reflect(rd,m);c=env(rf)*vec3(.95,.955,.98);float fr=pow(1.-z,4.);c=mix(c,env(rf)*1.15,fr);c*=.55+.45*smoothstep(-1.,-.1,n.y);c+=vec3(1.,.62,.36)*pow(max(dot(rf,SUN),0.),90.)*2.2;
  if(big){c*=.92;c+=C1*ln*(.60*smoothstep(.2,.9,E)+.45*V);c+=C1*pow(1.-z,2.2)*(.05+.22*V+.12*E);}
  else{float d=sign8(K,p*1.62),w=fwidth(d);c*=mix(1.,.30,smoothstep(.98,.55,r)*.85);c+=mix(vec3(.95,.93,.9),mix(C1,vec3(1.),.35),F)*(smoothstep(w,-w,d)*(.95+.8*F)+exp(-max(d,0.)*10.)*(.05+.22*F));c+=C1*pow(1.-z,2.)*(.05+.7*F);}
  al=smoothstep(1.,1.-aa,r);c*=TI*DIM;c=1.-exp(-c*1.95);c=mix(c,c*c*(3.-2.*c),.25);c=sqrt(c)*al;}
 float od=max(r-1.,0.);vec3 g=C1*exp(-od*5.5)*(K>7?.05+.10*E+.16*V:.02+.34*F)*smoothstep(1.-aa,1.+aa,r)*smoothstep(1.9,1.2,r)*DIM;o=vec4(c+sqrt(g*g+g*.05)*(1.-al),al)*A;}`
/* x and y on the screen (in window heights from the horizon), how far away, size */
const WIDE=[[-.31,-.215,9,.031],[-.585,-.165,8,.035],[-.70,.035,6,.041],[-.425,.045,5.4,.043]],near=Nature.near,cs={dim:1,bl:0,pa:1}
const P8=[...WIDE,...[3,2,1,0].map(i=>[-WIDE[i][0],...WIDE[i].slice(1)])]
LOOK.d={id:3,name:'Lake',scale:1,tone:{standard:['#FFCB8A','#FFF1DC'],beast:['#E08CFF','#FFE9FF'],local:['#7CF0C4','#E9FFF6'],ghost:['#FFCB8A','#FFF1DC'],gaming:['#FFCB8A','#FFF1DC'],error:['#FFB03A','#FFF0CF']},
 warm(){const E=Eng;Nature.warm();this.p={bake:E.prog('d.bake',FULLV,BAKE),main:E.prog('d.main',FULLV,MAIN),orb:E.prog('d.orb',QUADV,ORB)}},leave(){Nature.free()},
 tick(s,dt){
  const {W,H,tall}=s,gh=s.mode==='ghost'||s.mode==='gaming',FL=H*.90,hy=tall?H*.30:H*.445,ey=.9;Nature.tint(s,dt)
  this.b=cam([0,ey,0],[0,ey,1],FL,[W/2,hy]);const c=this.c=this.b,sw=s.calm?0:1
  near(cs,'dim',gh?.35:1-.42*s.dlg,dt,4);near(cs,'bl',s.dlg*3.4,dt,5);near(cs,'pa',1-s.dlg,dt,5)
  const R=tall?Math.min(H*.082,W*.17):Math.min(H*.128,W*.085),z=7,mx=W/2+s.mouse[0]*5,my=hy-H*(tall?-.012:.022)+Math.sin(s.T*.55)*H*.006*sw;const wp=(x,y,z)=>[(x-W/2)/FL*z,ey-(y-hy)/FL*z,z];this.mw=[...wp(mx,my,z),R/FL*z];s.maya={x:mx,y:my,r:R}
  s.orbs.forEach((o,j)=>{let [ox,oy,oz,or]=P8[j],x,y;if(tall){const c=j%2?1:-1,q=j>>1;x=W/2+c*W*(q===1||q===2?.335:.27);y=hy+H*[-.115,.045,.205,.352][q];oz=[7,4.6,3,2.05][q];or=.030}else{x=W/2+ox*Math.min(H,W*.575);y=hy+oy*H}
   const k=Nature.trip(s,o,j,dt),r0=or*H*(1+.07*o.f);y+=Math.sin(s.T*.6+j*1.9)*H*.005*sw;x+=s.mouse[0]*(3+8/oz);const wy=hy+ey/oz*FL,dive=Math.max(0,(k-.45)/.55);const y2=y+(wy+r0*1.5-y)*dive*dive;o.w=[...wp(x,y2,oz),r0/FL*oz];o.wy=wy;Object.assign(o,{x,y:y2,r:r0,a:1});o.lx=x;o.ly=y+r0+(tall?2:7);o.al='c'})
  if(s.foc>=0){const o=s.orbs[s.foc];s.src=[o.x,o.wy]}
 },
 draw(s){
  const E=Eng,gl=E.gl,p=this.p,c=this.c;for(const k in p)if(!E.ready(p[k]))return false;if(!Nature.bake(p.bake,this.b,s,'d'))return false
  const SP=new Float32Array(36),SF=new Float32Array(9);s.orbs.forEach((o,j)=>{SP.set(o.w,j*4);SF[j]=Math.max(o.f*(s.dlg>0?0:1),o.tr>0?Math.min(1,o.tr*3):0)});SP.set(this.mw,32)
  let RP=[0,0,0,0];const d=s.orbs.find(o=>o.tr>.62);if(d)RP=[d.w[0],d.w[2],Math.min(1,(d.tr-.62)/.38*.35+s.wave*.65+(s.foc>=0?.35*(s.wave>0?0:1):0)),s.wave>0||d.tr<1?1:0]
  const com={...c,R:[s.W,s.H],T:s.T,C1:s.C1,C2:s.C2,E:s.E,V:s.V,X:s.X,TI:Nature.ti,DIM:cs.dim},r=s.rect;gl.disable(gl.BLEND)
  E.use(p.main,com,{I:1,SP,SF,BL:cs.bl,WV:s.wave,ER:s.ER*.5,PA:s.mode==='gaming'?0:cs.pa,RP,WN:s.dlg>.3&&r?[r.x,r.y,r.w,r.h]:[0,0,0,0]});E.strip();gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
  const ball=(o,w,K,F)=>{if(o.y-o.r>(o.wy||9e9))return;const cut=o.wy&&o.y+o.r>o.wy;if(cut){gl.enable(gl.SCISSOR_TEST);const y=Math.round((s.H-o.wy)*E.scale);gl.scissor(0,y,E.SW,E.SH)}E.use(p.orb,com,{O:[o.x,o.y,o.r,2],CW:w.slice(0,3),K,F,A:1,LI:.3+s.E});E.strip();if(cut)gl.disable(gl.SCISSOR_TEST)}
  if(s.mode!=='gaming'&&s.mode!=='ghost')for(const j of[0,7,1,6,2,5,3,4]){const o=s.orbs[j];ball(o,o.w,j,SF[j])}
  ball(s.maya,this.mw,8,0);Nature.glass(s,0,s.src,10);gl.disable(gl.BLEND);return true
 }}
}
