// ---- The star map: how it is drawn ----
// WebGL 2 without any library. Everything is made from formulas, so it needs little graphics memory: a sheet of points that bends under
// the weight of nine bodies, Maya as a small sun inside 320 loose plates, and eight planets with surfaces of their own.
const Star=(()=>{
const HEAD=`#version 300 es
precision highp float;precision highp int;precision highp sampler3D;
uniform sampler3D N;uniform float T;
vec4 n3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return textureLod(N,(i+f+.5)/32.,0.)*2.-1.;}
float hash(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,-s,s,c);}
float ign(vec2 p){return fract(52.98*fract(dot(p,vec2(.06711,.00584))));}
`
/* the camera, the same for every look */
const CAM=`uniform vec2 R,PP;uniform vec3 EY,BX,BY,BZ;uniform float FL;
vec3 pr(vec3 w){vec3 v=w-EY;float z=max(dot(v,BZ),.05);return vec3(PP+FL*vec2(dot(v,BX),-dot(v,BY))/z,z);}
vec3 ray(vec2 x){vec2 q=(x-PP)/FL;return normalize(BZ+BX*q.x-BY*q.y);}
vec4 px(vec2 x){return vec4(x.x/R.x*2.-1.,1.-x.y/R.y*2.,0,1);}
`
const QUADV=HEAD+`uniform vec2 R;uniform vec4 O;out vec2 p;
void main(){vec2 q=vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.;p=q*O.w;vec2 s=O.xy+p*O.z;gl_Position=vec4(s.x/R.x*2.-1.,1.-s.y/R.y*2.,0,1);p.y=-p.y;}`
const FULLV=HEAD+`out vec2 uv;void main(){uv=vec2(gl_VertexID&1,gl_VertexID>>1);gl_Position=vec4(uv*2.-1.,0,1);}`
const Eng=(()=>{
 let cv=null,gl,par,vao,noise,progs={},SW=1,SH=1,scale=1,card=''
 const FINE={low:.6,medium:.8,high:1,ultra:2}
 function prog(name,v,f){
  let p=progs[name];if(p)return p
  const mk=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return o}
  p=progs[name]={id:gl.createProgram(),v:mk(gl.VERTEX_SHADER,v),f:mk(gl.FRAGMENT_SHADER,f),ok:false,u:{}}
  gl.attachShader(p.id,p.v);gl.attachShader(p.id,p.f);['a0','a1','a2'].forEach((n,i)=>gl.bindAttribLocation(p.id,i,n));gl.linkProgram(p.id);return p
 }
 function ready(p){
  if(p.ok)return true;if(p.bad)return false
  if(par&&!gl.getProgramParameter(p.id,par.COMPLETION_STATUS_KHR))return false
  if(!gl.getProgramParameter(p.id,gl.LINK_STATUS)){p.bad=true;console.error(gl.getShaderInfoLog(p.v),gl.getShaderInfoLog(p.f),gl.getProgramInfoLog(p.id));return false}
  const n=gl.getProgramParameter(p.id,gl.ACTIVE_UNIFORMS);for(let i=0;i<n;i++){const a=gl.getActiveUniform(p.id,i),k=a.name.replace('[0]','');p.u[k]={l:gl.getUniformLocation(p.id,a.name),t:a.type,n:a.size}}
  return p.ok=true
 }
 function use(p,...os){
  gl.useProgram(p.id);if(p.u.N)gl.uniform1i(p.u.N.l,0)
  for(const o of os)for(const k in o){const u=p.u[k],v=o[k];if(!u)continue
   switch(u.t){case gl.FLOAT:u.n>1?gl.uniform1fv(u.l,v):gl.uniform1f(u.l,v);break;case gl.INT:case gl.SAMPLER_2D:case gl.SAMPLER_3D:gl.uniform1i(u.l,v);break;case gl.FLOAT_VEC2:gl.uniform2fv(u.l,v);break;case gl.FLOAT_VEC3:gl.uniform3fv(u.l,v);break;case gl.FLOAT_VEC4:gl.uniform4fv(u.l,v);break;case gl.FLOAT_MAT3:gl.uniformMatrix3fv(u.l,false,v)}}
 }
 function target(w,h,lev,fmt){const t=gl.createTexture(),f=gl.createFramebuffer();gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,t);gl.texStorage2D(gl.TEXTURE_2D,lev||1,fmt||gl.RGBA8,w,h)
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,fmt?gl.NEAREST:lev?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR);if(fmt)gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);for(const k of ['TEXTURE_WRAP_S','TEXTURE_WRAP_T'])gl.texParameteri(gl.TEXTURE_2D,gl[k],gl.CLAMP_TO_EDGE)
  gl.bindFramebuffer(gl.FRAMEBUFFER,f);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);gl.bindFramebuffer(gl.FRAMEBUFFER,null);return {t,f,w,h}}
 const free=t=>{if(t){gl.deleteTexture(t.t);gl.deleteFramebuffer(t.f)}}
 const bind=(n,t)=>{gl.activeTexture(gl.TEXTURE0+n);gl.bindTexture(gl.TEXTURE_2D,t)}
 function init(canvas){
  cv=canvas;  gl=cv.getContext('webgl2',{alpha:false,antialias:false,depth:false,stencil:false});if(!gl)throw Error('no WebGL 2')
  const di=gl.getExtension('WEBGL_debug_renderer_info');card=String(gl.getParameter(di?di.UNMASKED_RENDERER_WEBGL:gl.RENDERER));par=gl.getExtension('KHR_parallel_shader_compile')
  let s=7;const r=()=>{s=Math.imul(s^s>>>15,1|s)+0x6D2B79F5|0;let t=Math.imul(s^s>>>7,61|s);return((t^t>>>14)>>>0)&255},d=new Uint8Array(32*32*32*4);for(let i=0;i<d.length;i++)d[i]=r()
  noise=gl.createTexture();gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_3D,noise);gl.texImage3D(gl.TEXTURE_3D,0,gl.RGBA8,32,32,32,0,gl.RGBA,gl.UNSIGNED_BYTE,d);gl.texParameteri(gl.TEXTURE_3D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_3D,gl.TEXTURE_MAG_FILTER,gl.LINEAR)
  vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.disable(gl.DEPTH_TEST);
 }
 const strip=(n=4)=>gl.drawArrays(gl.TRIANGLE_STRIP,0,n)
 function size(W,H,q,soft){const d=Math.min(devicePixelRatio||1,2),s=soft?.36:q==='low'||q==='medium'?FINE[q]:Math.min(d*1.25,FINE[q]*1.25);scale=s;const w=Math.round(W*s),h=Math.round(H*s);if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}SW=w;SH=h}
 function draw(s,look){
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_3D,noise);gl.bindVertexArray(vao);gl.disable(gl.BLEND);gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,SW,SH)
  if(look.draw(s))return true;gl.clearColor(.012,.015,.025,1);gl.clear(gl.COLOR_BUFFER_BIT);return false
 }
 return {init,size,draw,prog,ready,use,target,bind,strip,get card(){return card},get gl(){return gl},get vao(){return vao},get SW(){return SW},get SH(){return SH},get scale(){return scale},get broken(){return Object.entries(progs).filter(([,p])=>p.bad).map(([k])=>k)},get waiting(){return Object.values(progs).some(p=>!p.ok&&!p.bad)}}
})()
/* small maths */
const V3={sub:(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dot:(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],nor:a=>{const l=Math.hypot(...a)||1;return a.map(v=>v/l)},cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
const view=(eye,to,FL,PP)=>{const BZ=V3.nor(V3.sub(to,eye)),BX=V3.nor(V3.cross([0,1,0],BZ)),BY=V3.cross(BZ,BX);return {EY:eye,BX,BY,BZ,FL,PP}}
const proj=(c,p)=>{const v=V3.sub(p,c.EY),z=V3.dot(v,c.BZ),k=c.FL/Math.max(z,.05);return {x:c.PP[0]+k*V3.dot(v,c.BX),y:c.PP[1]-k*V3.dot(v,c.BY),z,k:z>.05?k:0}}
const SKY=HEAD+CAM+`in vec2 uv;out vec4 o;uniform float DIM,WK,WA;uniform sampler2D WP;
vec3 lay(vec3 d,float k,float s,float th){vec3 a=abs(d);vec2 u;float f;if(a.x>a.y&&a.x>a.z){u=d.yz/a.x;f=d.x>0.?1.:2.;}else if(a.y>a.z){u=d.xz/a.y;f=d.y>0.?3.:4.;}else{u=d.xy/a.z;f=d.z>0.?5.:6.;}
 u*=k;vec2 i=floor(u),q=fract(u)-.5;float h=hash(i+f*37.+k);vec2 j=(vec2(hash(i+f+3.),hash(i+f+9.))-.5)*.7;float b=hash(i+f+21.);return mix(vec3(1.,.80,.62),vec3(.70,.84,1.),hash(i+5.))*step(1.-th,h)*exp(-dot(q-j,q-j)*s)*(.25+b*b);}
void main(){vec2 x=vec2(uv.x,1.-uv.y)*R;vec3 d=ray(x);float b=dot(d,normalize(vec3(.34,.90,-.26)));float n=n3(d*2.6+3.).x*.5+n3(d*6.+3.).x*.3+n3(d*15.).x*.2;
 vec3 c=vec3(.0016,.0026,.0062);c+=mix(vec3(.010,.022,.070),vec3(.075,.030,.045),smoothstep(-.25,.35,n3(d*1.9+9.).y))*exp(-b*b*7.)*smoothstep(-.30,.55,n)*.95;c*=1.-.6*exp(-b*b*60.)*smoothstep(-.1,.4,n3(d*8.+20.).z);
 c+=lay(d,34.,1500.,.045)*1.5+lay(d,74.,620.,.13)*.55*(1.+2.*exp(-b*b*9.));
 if(WK>.002){float ar=R.x/R.y;vec2 q=(uv-.5)*vec2(min(1.,ar/WA),min(1.,WA/ar))+.5;c=mix(c,c*.35-log(1.-min(texture(WP,q).rgb,vec3(.95))*texture(WP,q).rgb)/10.,WK);}
 c*=DIM;c*=1.-.45*pow(length((uv-.5)*vec2(1.1,1.)),2.)*2.;o=vec4(sqrt(1.-exp(-c*1.6))+(hash(gl_FragCoord.xy)-.5)/255.,1);}`
/* the sheet of light that bends under everything heavy */
const SHEETV=HEAD+CAM+`uniform vec4 WL[9];uniform float YS,DPR,V,X,WV,DIM,RX;uniform int NX,NY;uniform vec3 C1;out vec4 c;
void main(){int i=gl_VertexID;vec2 n=vec2(float(NX),float(NY));vec2 g=(vec2(float(i%NX),float(i/NX))+.5-n*.5)/n*vec2(36.75*RX,29.7);float y=YS,hot=0.,ring=0.;
 for(int k=0;k<9;k++){vec2 d=g-WL[k].xy;float r2=dot(d,d),w=k==0?1.25/(r2*.30+.42):WL[k].z/(r2*2.2+.36);y-=w;hot+=k==0?exp(-r2*.16):WL[k].w*exp(-r2*1.1);}
 float r=length(g);y+=sin(r*2.6-T*3.4)*.09*V*exp(-r*.16)+sin(r*1.7-T*2.2)*.07*X*exp(-r*.10);float wd=r-WV*15.;float wa=exp(-wd*wd*1.6)*step(.001,WV)*(1.-WV);y+=wa*.38;
 vec3 q=pr(vec3(g.x,y,g.y));gl_Position=px(q.xy);if(q.z<.2)gl_Position=vec4(9.,9.,0.,1.);
 float fa=smoothstep(17.,7.,length(g*vec2(.95/RX,1.)))*DIM;c=vec4(mix(vec3(.38,.56,.95),C1*1.2,clamp(hot*.85+wa,0.,1.)),(.62+1.5*hot+1.2*wa)*fa*clamp(13./q.z,.4,1.5));gl_PointSize=clamp(2.5*DPR*13./q.z,1.2,5.*DPR);}`
const SHEETF=HEAD+`in vec4 c;out vec4 o;void main(){float d=length(gl_PointCoord-.5)*2.;o=vec4(c.rgb*c.a*smoothstep(1.1,.3,d)*.80,0);}`
/* a way from Maya to a planet: dashes, and a light that travels along it */
const WAYV=HEAD+CAM+`uniform vec3 P0,P1,PC;uniform float WD;out vec2 q;vec3 b(float t){return mix(mix(P0,PC,t),mix(PC,P1,t),t);}
void main(){float t=float(gl_VertexID>>1)/63.,s=float(gl_VertexID&1)*2.-1.;vec3 a=pr(b(t)),e=pr(b(t+.01));vec2 d=normalize(e.xy-a.xy+1e-5);q=vec2(t,s);gl_Position=px(a.xy+vec2(-d.y,d.x)*s*WD);if(a.z<.2)gl_Position=vec4(9.,9.,0.,1.);}`
const WAYF=HEAD+`in vec2 q;out vec4 o;uniform vec3 C1;uniform float A,F,TK,WD,DN;
void main(){float d=abs(q.y)*WD,x=fract(q.x*DN-T*.28*(.3+F));float da=smoothstep(.0,.08,x)*smoothstep(.62,.54,x);float l=smoothstep(1.7,.6,d)*da;vec3 c=mix(vec3(.55,.68,.9)*.42,C1*1.5,F)*l*(.55+.7*F);c+=C1*F*exp(-d*d*.02)*.16;
 float h=q.x-TK,t=step(h,0.)*exp(h*9.)*step(.001,TK)*step(TK,.999);c+=mix(C1,vec3(1.),.35)*t*(exp(-d*d*.22)*1.6+exp(-d*d*.025)*.5);float dot_=exp(-(h*h*9000.+d*d*.035))*step(.001,TK)*step(TK,.999);c+=vec3(1.,.95,.88)*dot_*2.2;
 float e=smoothstep(0.,.10,q.x)*smoothstep(1.,.93,q.x);o=vec4((1.-exp(-c*1.4))*e*A,0);}`
/* eight planets, eight surfaces */
const PLANET=HEAD+CAM+`in vec2 p;out vec4 o;uniform int K;uniform vec3 L,FD,FC,TI;uniform float A,F,V,U,MV;
float fb(vec3 q){return n3(q).x*.5+n3(q*2.1+3.).x*.27+n3(q*4.3+7.).x*.15+n3(q*9.+1.).x*.08;}
vec3 surf(vec3 q,vec3 vq,out vec3 em,out float gl,out float bu){em=vec3(0);gl=0.;bu=0.;float a;vec3 c;
 if(K==0){float b=q.y*7.+fb(q*1.6)*2.2;c=mix(vec3(.34,.24,.62),vec3(.86,.76,.93),.5+.5*sin(b*1.7));c=mix(c,vec3(.20,.13,.42),smoothstep(.5,1.,sin(b*4.1+1.))*.6);c*=.86+.3*n3(q*vec3(9.,40.,9.)).x;}
 else if(K==1){vec3 e=normalize(vec3(.25,.12,1.));float d=acos(clamp(dot(vq,e),-1.,1.));vec3 t=normalize(cross(e,vec3(0,1,0))),u=cross(e,t);float an=atan(dot(vq,u),dot(vq,t));float sw=n3(vec3(cos(an+d*5.-T*.05)*2.2,sin(an+d*5.-T*.05)*2.2,d*9.)).x+.5*n3(vec3(cos(an+d*5.)*7.,sin(an+d*5.)*7.,d*20.)).y;
  c=mix(vec3(.02,.11,.30),vec3(.16,.55,.85),smoothstep(-.4,.7,fb(q*2.+sw*.2)));float ir=smoothstep(.20,.26,d)*smoothstep(.80,.62,d);c=mix(c,mix(vec3(.85,.97,1.),vec3(.06,.42,.78),smoothstep(.24,.72,d)+sw*.35),ir);c=mix(c,vec3(.004,.012,.03),smoothstep(.25,.20,d));gl=smoothstep(.25,.20,d);em=vec3(.25,.75,1.)*exp(-abs(d-.24)*30.)*.35;}
 else if(K==2){float w=sin(atan(q.z,q.x)*6.+q.y*7.)*(.030+.10*V)+fb(q*vec3(2.,3.4,2.))*.15+n3(q*vec3(5.,16.,5.)).x*.030;float b=(q.y+w)*12.;c=mix(vec3(.92,.22,.24),vec3(1.,.80,.60),smoothstep(-.5,.6,sin(b)));c=mix(c,vec3(.40,.04,.13),smoothstep(.25,.7,sin(b*.5+1.))*.8);c*=.9+.25*n3(q*vec3(7.,46.,7.)).y;}
 else if(K==3){float la=asin(q.y),lo=atan(q.z,q.x);vec2 g=vec2(lo*3.82,la*4.);vec2 i=floor(g),f=abs(fract(g)-.5);float s=max(f.x,f.y);c=mix(vec3(.50,.27,.13),vec3(.78,.50,.26),hash(i))*(.7+.6*fb(q*5.));bu=smoothstep(.44,.48,s);c*=1.-.72*bu;float ri=abs(length(fract(g)-.5)-.24);c*=1.-.5*smoothstep(.05,.02,ri)*step(.45,hash(i+3.));em=vec3(1.,.60,.22)*smoothstep(.455,.49,s)*step(.35,hash(i+floor(T*.5+hash(i)*7.)*.0+9.))*1.1;}
 else if(K==4){float h=fb(q*2.3);c=mix(vec3(.02,.16,.15),vec3(.13,.50,.28),smoothstep(-.12,.10,h));c=mix(c,vec3(.75,.85,.62),smoothstep(.16,.40,h));vec3 w=q*15.;float t=step(.62,hash(floor(w.xy)+floor(w.z)*7.))*smoothstep(.02,.16,h);em=vec3(.55,1.,.62)*t*exp(-dot(fract(w)-.5,fract(w)-.5)*16.)*1.8;gl=smoothstep(-.10,-.14,h);}
 else if(K==5){vec4 z=n3(q*2.6),y=n3(q*5.8+z.xyz*.7);float cr=min(abs(z.x),abs(y.x)*1.3);c=vec3(.075,.062,.066)*(1.+1.3*fb(q*6.));bu=smoothstep(.07,.0,cr);em=mix(vec3(1.,.16,.02),vec3(1.,.74,.28),smoothstep(.05,.0,cr))*(exp(-cr*34.)*1.9+exp(-cr*9.)*.12)*(.65+U*.7+.15*sin(T*.7+z.w*4.));}
 else if(K==6){float h=fb(q*1.9+2.)+.035*n3(q*24.).x+.02*n3(q*51.).y;c=mix(vec3(.012,.07,.20),vec3(.03,.22,.42),smoothstep(-.2,.02,h));gl=smoothstep(.03,.0,h);c=mix(c,mix(vec3(.16,.28,.10),vec3(.55,.46,.30),smoothstep(.10,.32,h)),smoothstep(.02,.05,h));vec3 r=q;r.xz=rot(T*.012)*r.xz;float cl=smoothstep(.02,.40,fb(r*2.7+vec3(n3(r*2.).xy*.5,8.))+.10*n3(r*22.+n3(r*9.).xyz).x+.05*n3(r*47.).y);c=mix(c,vec3(.93,.95,1.),cl);gl*=1.-cl;vec4 k=n3(q*34.),k2=n3(q*9.+4.);em=vec3(1.,.70,.34)*pow(clamp(k.x*1.6+.15,0.,1.),2.)*pow(clamp(n3(q*80.).y*1.6+.3,0.,1.),2.)*smoothstep(-.05,.5,k2.x)*smoothstep(.02,.06,h)*(1.-cl)*5.;}
 else{float cr=0.;for(float i=0.;i<9.;i++){vec3 s=normalize(vec3(hash(vec2(i,1.)),hash(vec2(i,2.)),hash(vec2(i,3.)))-.5);float d=length(q-s)/(.16+.24*hash(vec2(i,4.)));cr+=smoothstep(1.,.84,d)*-.35+smoothstep(.20,.0,abs(d-1.))*.35;}c=vec3(.66,.72,.80)*(.86+.35*fb(q*3.2)+cr);}
 return c;}
void main(){float r=length(p),aa=fwidth(r)*1.3;vec3 col=vec3(0);float al=0.;
 vec3 rn=normalize(vec3(.22,.93,K==7?.34:.20));vec3 vn=vec3(dot(rn,BX),dot(rn,BY),-dot(rn,BZ));float rz=-(vn.x*p.x+vn.y*p.y)/vn.z,rr=length(vec3(p,rz));vec3 rc=vec3(0);float ra=0.;
 if(K==0||K==7){float e=fwidth(rr);vec3 rp=vec3(p,rz);float b=dot(rp,L);float sh=1.-.92*smoothstep(1.05,.95,length(rp-L*b))*step(b,0.);
  if(K==0){float g=smoothstep(1.32,1.36,rr)*smoothstep(2.14,2.10,rr),t=.5+.5*n3(vec3(rr*19.,1.,1.)).x+.35*n3(vec3(rr*60.,2.,1.)).x;ra=g*clamp(t,.12,.95)*(1.-smoothstep(.035,.015,abs(rr-1.78)))*(1.-.5*smoothstep(.0,.3,e));rc=mix(vec3(.88,.78,.95),vec3(.50,.40,.86),smoothstep(1.4,2.1,rr))*(1.1+.9*F)*sh;}
  else{float an=atan(rp.z,rp.x)-T*.10,g=smoothstep(1.44,1.5,rr)*smoothstep(1.86,1.8,rr);vec2 q=vec2(an*20.,rr*22.);float h=hash(floor(q)),d=length(fract(q)-.5);ra=g*step(.45,h)*smoothstep(.42,.25,d);rc=vec3(.85,.92,1.)*(.5+h)*sh*1.2;}
  rc*=ra;}
 bool fr=rz>0.;
 if(!fr||r>1.){}
 if((K==0||K==7)&&!fr){col=rc;al=ra;}
 if(r<1.){vec3 n=vec3(p,sqrt(1.-r*r)),w=n.x*BX+n.y*BY-n.z*BZ,q=w;q.xy=rot(.32)*q.xy;q.xz=rot(T*.05+float(K))*q.xz;vec3 em;float gl,bu;vec3 c=surf(q,n,em,gl,bu);
  float h=n3(q*7.).x*.5+n3(q*15.).x*.3;vec3 nn=normalize(n+vec3(dFdx(h),dFdy(h),0.)*-.0);float di=smoothstep(-.08,1.,dot(nn,L)),ft=max(0.,dot(nn,FD));
  vec3 li=c*(di*vec3(2.1,1.86,1.6)+FC*ft*.85+vec3(.150,.150,.172)*(.35+.95*n.z));li+=em*mix(1.,.16,di);li+=(vec3(1.,.9,.78)*pow(max(0.,dot(reflect(-L,n),vec3(0,0,1))),34.)*1.3+FC*pow(max(0.,dot(reflect(-FD,n),vec3(0,0,1))),40.)*1.5)*gl;
  float fre=pow(1.-n.z,3.);li+=TI*fre*(di*1.7+ft*.7+.10+.7*F);if(K==0){vec3 s=n;float tt=-dot(s,vn)/dot(L,vn);vec3 hi=s+L*tt;float hr=length(hi);li*=1.-.55*step(0.,tt)*smoothstep(1.3,1.4,hr)*smoothstep(2.15,2.05,hr);}
  float m=smoothstep(1.,1.-aa,r);col=mix(col,li,m);al=mix(al,1.,m);}
 float od=max(r-1.,0.);float lit=.5+.5*dot(normalize(vec3(p,.3)),L);col+=TI*exp(-od*11.)*smoothstep(1.-aa,1.+aa,r)*(lit*lit*.30+.02+.55*F)*smoothstep(1.9,1.4,r)*(1.-al);
 if((K==0||K==7)&&fr){col=mix(col,rc/max(ra,.001),ra);al=max(al,ra);}
 col*=1.-.75*MV;col=1.-exp(-col*1.45);o=vec4(sqrt(col),al)*A;}`
/* Maya: 320 loose armour plates around a small sun */
const PLATEV=HEAD+`in vec3 a0;in vec3 a1;in vec2 a2;uniform vec3 EY,BX,BY,BZ;uniform float FL,GAP,OPN,RIP,V,ERR,SPN,BR;out vec3 w;out vec3 e;out float hh;flat out float lay;
void main(){vec3 c=a1,q=a0;float h=hash(c.xy*91.+c.z*17.);vec3 te=normalize(EY);mat2 m=rot(SPN*(.6+.0*h));c.xz=m*c.xz;q.xz=m*q.xz;m=rot(.35);c.xy=m*c.xy;q.xy=m*q.xy;
 float d=dot(c,te),ap=smoothstep(1.-OPN*.42,1.-OPN*.42+.10,d)*step(.01,OPN);vec3 sd=normalize(c-te*d+1e-4);
 float off=BR+RIP*(.10*sin(dot(c,normalize(vec3(.5,.8,.2)))*6.-T*3.2)+.06*n3(c*2.+T*.5).x)+V*.26*(n3(c*1.7+vec3(0,T*1.7,0)).x+.25)+ERR*(h-.5)*.5+.05*step(.86,h);
 vec3 u=(q-c)*(1.-GAP)*(1.+off*.35);float tw=ERR*(h-.5)*2.2+ap*.9;vec3 ax=normalize(cross(sd,c)+1e-4);u=u*cos(tw)+cross(ax,u)*sin(tw);
 w=c*(1.+off+a2.x*.075)+u+sd*ap*.52+c*ap*.28;e=vec3(gl_VertexID%3==0,gl_VertexID%3==1,gl_VertexID%3==2);lay=a2.x+a2.y*2.;hh=h;
 vec3 v=w-EY;float z=dot(v,BZ);gl_Position=vec4(FL*dot(v,BX),FL*dot(v,BY),(z-6.)/(30.-6.)*2.*z-z,z);}`
const PLATEF=HEAD+`in vec3 w;in vec3 e;in float hh;flat in float lay;out vec4 o;uniform vec3 EY,C1,C2;uniform float E,V;
vec3 env(vec3 d){float k=smoothstep(.0,.9,d.y);vec3 c=mix(vec3(.006,.009,.018),vec3(.10,.15,.26),k);c+=vec3(1.0,1.05,1.15)*smoothstep(.93,.985,dot(d,normalize(vec3(-.45,.72,-.55))))*2.2;c+=C1*smoothstep(.72,.99,dot(d,normalize(vec3(.8,-.25,-.35))))*.7;return c;}
void main(){vec3 n=normalize(cross(dFdx(w),dFdy(w))),vd=normalize(w-EY);if(dot(n,vd)>0.)n=-n;float r=length(w);vec3 l=-w/r;float s=max(0.,dot(n,l));vec3 sun=mix(C2,C1,.86);
 vec3 c=env(reflect(vd,n))*(.40+.60*hh)*mix(vec3(1),vec3(.78,.86,1.),.6)*.8;c+=vec3(.010,.013,.02);c*=.80;c+=pow(1.-abs(dot(n,vd)),4.)*vec3(.08,.11,.19);
 c+=sun*s*(.95+1.6*E+1.5*V)/(r*r*r)*(.75+.5*hh);float ed=min(e.x,min(e.y,e.z)),ew=fwidth(ed);if(lay==1.)c+=C1*smoothstep(.035+ew,.035,ed)*(.10+.55*E+.6*V)*step(0.,dot(n,w));
 if(lay==1.&&hh>.90)c+=C1*smoothstep(.10,.16,ed)*smoothstep(.22,.16,ed)*.8;o=vec4(sqrt(1.-exp(-c*1.3)),1);}`
const SUNV=HEAD+`uniform float SC;out vec2 p;void main(){p=(vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.);gl_Position=vec4(p*SC,0.,1.);}`
const SUNF=HEAD+`in vec2 p;out vec4 o;uniform vec3 C1,C2;uniform float E,V,ZF;void main(){float r=length(p);if(r>1.)discard;float z=sqrt(1.-r*r);vec3 q=vec3(p,z);q.xz=rot(T*.2)*q.xz;float g=n3(q*5.+vec3(0,T*.4,0)).x*.6+n3(q*12.-T*.3).x*.4;vec3 c=mix(C1*vec3(1.7,1.1,.8),mix(C2,vec3(1.),.62)*2.6,smoothstep(.12,.80,z+g*.22))*(1.+.35*E+.4*V);o=vec4(sqrt(1.-exp(-c)),1);gl_FragDepth=ZF;}`
const MAYA=HEAD+`in vec2 p;out vec4 o;uniform sampler2D I;uniform vec3 C1,C2;uniform float A,E,V,X,XT,MV;
void main(){float r=length(p);vec2 u=p/XT*.5+.5;vec4 t=vec4(0);vec3 b=vec3(0);if(max(abs(p.x),abs(p.y))<XT){t=texture(I,u);float f=smoothstep(XT,XT*.75,max(abs(p.x),abs(p.y)));for(float i=2.;i<6.;i++){vec3 m=textureLod(I,u,i).rgb;b+=m*m*f*.20;}}
 vec3 c=t.rgb*t.rgb;vec3 sun=mix(C1,vec3(1.,.9,.8),.18);vec2 e=p/max(r,1e-3);float ry=pow(max(0.,n3(vec3(e*3.2,T*.10)).x+.15),2.)+.5*pow(max(0.,n3(vec3(e*8.,T*.14)).y),2.);
 float ha=exp(-r*2.1)*(.34+.30*E+.4*V)+exp(-r*1.0)*.06+ry*exp(-r*1.3)*(.32+.9*E);vec3 g=(b*(.55+.5*E)*(1.-t.a)+b*.42+sun*ha*mix(1.,.10,t.a));g*=smoothstep(3.3,1.8,r);
 c=c*t.a+g;c*=1.-.90*MV;o=vec4(sqrt(1.-exp(-c*1.5)),t.a)*A;}`
/* the cone of light that carries the window */
const BEAMV=HEAD+`uniform vec2 R,Q[4];out vec2 q;void main(){int i=gl_VertexID;float t=float(i>>1)/23.,s=float(i&1);vec2 x=mix(mix(Q[0],Q[1],s),mix(Q[2],Q[3],s),t);q=vec2(t,s);gl_Position=vec4(x.x/R.x*2.-1.,1.-x.y/R.y*2.,0,1);}`
const BEAMF=HEAD+`in vec2 q;out vec4 o;uniform vec3 C1;uniform float A;void main(){float s=q.y-.5;float st=.55+.45*n3(vec3(q.y*26.,T*.25,q.x*.6)).x+.35*n3(vec3(q.y*70.,T*.4,1.)).x;float e=smoothstep(.5,.40,abs(s))*.55+smoothstep(.022,.0,.5-abs(s))*.9;
 float du=pow(max(0.,n3(vec3(q.x*16.-T*.5,q.y*22.,T*.12)).y),6.)*2.;vec3 c=mix(C1,vec3(1),.25)*(st*e*.30+du*e)*mix(1.15,.30,q.x);o=vec4(sqrt(1.-exp(-c*A)),0);}`

let vaoP,nP,fb,PW=640
function plates(gl){
 const g=(1+Math.sqrt(5))/2;let v=[[-1,g,0],[1,g,0],[-1,-g,0],[1,-g,0],[0,-1,g],[0,1,g],[0,-1,-g],[0,1,-g],[g,0,-1],[g,0,1],[-g,0,-1],[-g,0,1]].map(V3.nor),f=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]].map(t=>t.map(i=>v[i]))
 const mid=(a,b)=>V3.nor(a.map((x,i)=>x+b[i]));for(let k=0;k<2;k++)f=f.flatMap(([a,b,c])=>{const x=mid(a,b),y=mid(b,c),z=mid(c,a);return[[a,x,z],[x,b,y],[z,y,c],[x,y,z]]})
 const d=[];for(const t of f){const c=V3.nor([0,1,2].map(i=>t[0][i]+t[1][i]+t[2][i])),p=(q,l,s)=>d.push(...q,...c,l,s);for(const q of t)p(q,1,0);for(const q of [t[0],t[2],t[1]])p(q,0,0);for(let i=0;i<3;i++){const a=t[i],b=t[(i+1)%3];for(const [q,l] of [[a,1],[a,0],[b,1],[b,1],[a,0],[b,0]])p(q,l,1)}}
 vaoP=gl.createVertexArray();gl.bindVertexArray(vaoP);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(d),gl.STATIC_DRAW);[[0,3,0],[1,3,12],[2,2,24]].forEach(([i,n,o])=>{gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,n,gl.FLOAT,false,32,o)});gl.bindVertexArray(null);nP=d.length/8
 const c=gl.createRenderbuffer(),z=gl.createRenderbuffer(),n=Math.min(4,gl.getParameter(gl.MAX_SAMPLES));fb={m:gl.createFramebuffer(),t:Eng.target(PW,PW,7)};gl.bindRenderbuffer(gl.RENDERBUFFER,c);gl.renderbufferStorageMultisample(gl.RENDERBUFFER,n,gl.RGBA8,PW,PW);gl.bindRenderbuffer(gl.RENDERBUFFER,z);gl.renderbufferStorageMultisample(gl.RENDERBUFFER,n,gl.DEPTH_COMPONENT16,PW,PW)
 gl.bindFramebuffer(gl.FRAMEBUFFER,fb.m);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.RENDERBUFFER,c);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,z);gl.bindFramebuffer(gl.FRAMEBUFFER,null)
}
const TINT=['#B79BFF','#4FC3FF','#FF8E86','#FFB05C','#62E8A0','#FF6A2A','#7FBEFF','#DDE9F7'].map(h=>[1,3,5].map(i=>(parseInt(h.slice(i,i+2),16)/255)**2.2))
/* x, height, z, size, side of the name */
const WIDE=[[-7.5,.75,1.6,.66,0],[-4.9,.35,-3.5,.62,1],[2.7,.25,-4.3,.60,1],[5.0,.45,-1.9,.60,1],[7.6,1.0,3.4,.66,1],[-5.6,1.0,5.9,.70,1],[3.7,1.1,6.2,.74,1],[-.9,1.5,9.4,.70,1]]
const TALL=[[-1.95,.5,5.2,.62,0],[1.95,.5,5.2,.62,0],[2.35,.4,1.9,.56,0],[2.35,.3,-1.5,.52,0],[1.75,.2,-4.3,.46,0],[-1.75,.2,-4.3,.46,0],[-2.35,.4,1.9,.56,0],[-2.35,.3,-1.5,.52,0]]
const YS=-1.35,cs={az:-Math.PI/2,ra:12.4,h:4.9,pi:.36,px:.5,py:.46},cv={}
const near=(o,k,to,dt,r)=>{o[k]+=(to-o[k])*(1-Math.exp(-dt*r))}
const look={mv:0,
 warm(){const E=Eng;this.p={sky:E.prog('a.sky',FULLV,SKY),sheet:E.prog('a.sheet',SHEETV,SHEETF),way:E.prog('a.way',WAYV,WAYF),planet:E.prog('a.planet',QUADV,PLANET),plate:E.prog('a.plate',PLATEV,PLATEF),sun:E.prog('a.sun',SUNV,SUNF),maya:E.prog('a.maya',QUADV,MAYA),beam:E.prog('a.beam',BEAMV,BEAMF)}},
 tick(s,dt){
  const {W,H,tall}=s,A=s.stage,P=tall?TALL:WIDE,i=s.foc;this.P=P;s.spin=(s.spin||0)+dt*(.10+.5*s.X+.25*s.E)*(s.calm?.3:1)
  const FL=tall?Math.min(A.w*1.95,A.h*1.42):Math.max(240,Math.min((A.w-(A.w<1200?300:380))*.87,A.h*1.76))
  const to=tall?{az:-Math.PI/2,ra:9.6,h:11,pi:.86,px:A.cx/W,py:(A.cy-A.h*.06)/H}:{az:-Math.PI/2,ra:12.4,h:4.9,pi:.355,px:A.cx/W,py:(A.cy+A.h*.02)/H}
  // Close to one planet, with Maya behind it: the planet is as large as the free part of the page allows
  if(i>=0){const p=P[i],D=Math.hypot(p[0],p[2]),d=p[3]*FL/Math.max(40,Math.min(A.w*.25,A.h*.27,H*.21)),e=.47;to.az=Math.atan2(p[2],p[0]);to.ra=D+d*Math.cos(e);to.h=p[1]+d*Math.sin(e);to.pi=(e+Math.atan2(to.h,to.ra))/2;to.px=A.cx/W;to.py=(A.cy+A.h*.04)/H}
  let da=to.az-cs.az;da-=Math.round(da/6.2832)*6.2832;to.az=cs.az+da
  if(!this.on){this.on=1;Object.assign(cs,to)}
  const a0=cs.az,p0=cs.px,rt=s.calm?30:i>=0?3.3:2.5;for(const k in cs){cv[k]=cv[k]??cs[k];near(cv,k,to[k],dt,rt);near(cs,k,cv[k],dt,rt)}{const m=Math.min(1,(Math.abs(cs.az-a0)+Math.abs(cs.px-p0)*2)/Math.max(dt,.001)*1.6);near(this,'mv',m,dt,m>this.mv?16:3.5)}
  this.fl=this.fl??FL;near(this,'fl',FL,dt,s.calm?30:3)
  const sw=s.calm?0:1,az=cs.az+s.turn+s.mouse[0]*.035*sw+Math.sin(s.T*.05)*.03*sw,h=cs.h+s.mouse[1]*.25*sw,eye=[Math.cos(az)*cs.ra,h,Math.sin(az)*cs.ra]
  const c=this.c=view(eye,[eye[0]-Math.cos(az)*Math.cos(cs.pi),h-Math.sin(cs.pi),eye[2]-Math.sin(az)*Math.cos(cs.pi)],this.fl,[W*cs.px,H*cs.py])
  const m=proj(c,[0,0,0]);s.maya={x:m.x,y:m.y,r:m.k}
  P.forEach((p,j)=>{const o=s.orbs[j],y=p[1]+Math.sin(s.T*.4+j*1.7)*.05*sw,w=[p[0],y,p[2]],q=proj(c,w),r=p[3]*q.k*(1+.05*o.f);o.w=w;Object.assign(o,{x:q.x,y:q.y,r,z:q.z});if(p[4]&&i<0){o.lx=q.x+r+14;o.ly=q.y-24;o.al='l'}else{o.lx=q.x;o.ly=q.y+r+(tall?4:10);o.al='c'}})
 },
 draw(s){
  const j2=(o,s)=>o===s.was?1:1-s.fk            // on the way back the other planets come in slowly
  const E=Eng,gl=E.gl,p=this.p,c=this.c;if(!vaoP)plates(gl);for(const k in p)if(!E.ready(p[k])&&k!=='beam')return false
  const com={...c,R:[s.W,s.H],T:s.T,C1:s.C1,C2:s.C2,E:s.E,V:s.V,X:s.X},hid=s.few>.98,lit=1-s.few,dim=(1-.55*s.dlg)*lit
  /* Maya, in a picture of her own so her edges are smooth */
  const te=V3.nor(c.EY).map(v=>v*Math.min(26,Math.hypot(...c.EY))),l=Math.hypot(...te),c2=view(te,[0,0,0],1,[0,0]),XT=1.75,f2=1/((XT)/l);gl.bindFramebuffer(gl.FRAMEBUFFER,fb.m);gl.viewport(0,0,PW,PW);gl.enable(gl.DEPTH_TEST);gl.depthMask(true);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
  const far=l>28?0:1,zd=l-.5;E.use(p.sun,com,{SC:.55/XT,ZF:far?Math.min(1,Math.max(0,(zd-6)/24)):0});gl.depthFunc(gl.ALWAYS);E.strip();gl.depthFunc(gl.LESS)
  gl.bindVertexArray(vaoP);E.use(p.plate,com,{...c2,FL:f2,GAP:.085+.05*s.E,OPN:s.OP,RIP:s.RP,ERR:s.ER,SPN:s.spin,BR:.03*Math.sin(s.T*.8)+.05*s.E+s.PL});gl.drawArrays(gl.TRIANGLES,0,nP)
  gl.disable(gl.DEPTH_TEST);gl.bindFramebuffer(gl.READ_FRAMEBUFFER,fb.m);gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,fb.t.f);gl.blitFramebuffer(0,0,PW,PW,0,0,PW,PW,gl.COLOR_BUFFER_BIT,gl.NEAREST);gl.bindFramebuffer(gl.FRAMEBUFFER,null);E.bind(1,fb.t.t);gl.generateMipmap(gl.TEXTURE_2D)
  gl.viewport(0,0,E.SW,E.SH);gl.bindVertexArray(E.vao);if(s.wall)E.bind(2,s.wall.t);E.use(p.sky,com,{DIM:(1-.45*s.dlg)*(.45+.55*lit),WP:2,WK:s.wall?s.wk:0,WA:s.wall?s.wall.a:1});E.strip()
  gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
  const WL=new Float32Array(36);WL.set([0,0,1,1]);this.P.forEach((q,j)=>WL.set([q[0],q[2],.16+.10*q[3],.25+.9*s.orbs[j].f],4+j*4))
  if(!hid){E.use(p.sheet,com,{WL,YS,DPR:E.scale,WV:s.wave,DIM:dim,RX:s.tall?.62:1,NX:s.NX,NY:s.NY});gl.drawArrays(gl.POINTS,0,s.NX*s.NY)
   s.orbs.forEach((o,j)=>{const w=o.w,d=Math.hypot(...w),g=w.map(v=>v/d*1.25),on=s.foc>=0?(s.foc===j?1:.0):1;E.use(p.way,com,{P0:g,P1:w,PC:[w[0]*.5,Math.max(w[1],0)+1.5,w[2]*.5],WD:9,A:on*lit,F:o.f,TK:o.tk,DN:d*2.4});E.strip(128)})}
  const pl=o=>{if(hid||o.z<.6||o.r<1||o.r>s.H*2)return;const w=o.w,L=V3.nor(w.map(v=>-v)),vL=[V3.dot(L,c.BX),V3.dot(L,c.BY),-V3.dot(L,c.BZ)];const ov=(s.foc>=0?s.orbs[s.foc]!==o?1-s.fk:1:j2(o,s))*lit;if(ov<.01)return;E.use(p.planet,com,{O:[o.x,o.y,o.r,2.3],K:o.k,L:vL,FD:V3.nor([.86,.12,.5]),FC:s.C1.map(v=>(.42+v*.42)*s.dlg*(s.orbs[s.foc]===o?1:0)),TI:TINT[o.k],A:ov,F:o.f*(1-.75*s.dlg),V:s.V,U:.5,MV:this.mv});E.strip()}
  const by=[...s.orbs].sort((a,b)=>b.z-a.z),mz=V3.dot(V3.sub([0,0,0],c.EY),c.BZ);for(const o of by)if(o.z>=mz)pl(o)
  E.bind(1,fb.t.t);E.use(p.maya,com,{O:[s.maya.x,s.maya.y,s.maya.r,3.4],I:1,XT,A:1,MV:this.mv});E.strip()
  for(const o of by)if(o.z<mz)pl(o)
  if(s.dlg>.01&&s.rect&&s.foc>=0&&E.ready(p.beam)){const o=s.orbs[s.foc],r=s.rect,k=s.dlg;E.use(p.beam,com,{Q:new Float32Array([o.x+o.r*.80,o.y-o.r*.58,o.x+o.r*.90,o.y+o.r*.40,r.x,r.y,r.x,r.y+r.h]),A:.9*k});E.strip(48)}
  gl.disable(gl.BLEND);return true
 }}
/* a picture of a theme, behind the stars */
function wall(img){
 const gl=Eng.gl,t=gl.createTexture();gl.activeTexture(gl.TEXTURE2);gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false)
 for(const [k,v] of [['MIN_FILTER',gl.LINEAR],['MAG_FILTER',gl.LINEAR],['WRAP_S',gl.CLAMP_TO_EDGE],['WRAP_T',gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,gl['TEXTURE_'+k],v)
 return {t,a:img.width/img.height,drop:()=>gl.deleteTexture(t)}
}
return {start(canvas){Eng.init(canvas);look.warm()},size:Eng.size,tick:(s,dt)=>look.tick(s,dt),draw:s=>Eng.draw(s,look),wall,near,get card(){return Eng.card},get gl(){return Eng.gl},get broken(){return Eng.broken},get waiting(){return Eng.waiting}}
})()
