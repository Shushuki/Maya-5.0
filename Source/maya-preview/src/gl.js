/* ---- drawing: WebGL 2 without any library. Everything is made from formulas, so it needs little graphics memory ---- */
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
/* the signs of the eight functions, used on steel balls and in black glass */
const SIGNS=`float bx(vec2 p,vec2 b){vec2 d=abs(p)-b;return length(max(d,0.))+min(max(d.x,d.y),0.);}
float ln(vec2 p,vec2 a,vec2 b){vec2 v=b-a,w=p-a;return length(w-v*clamp(dot(w,v)/dot(v,v),0.,1.));}
float sign8(int k,vec2 p){float d=9.;
 if(k==0){vec2 a=vec2(-.62,-.3),b=vec2(-.08,.45),c=vec2(.6,-.05);d=min(min(length(p-a),length(p-b)),length(p-c))-.17;d=min(d,min(ln(p,a,b),ln(p,b,c))-.05);}
 else if(k==1){float l=length(p-vec2(0,-.62))-1.05,m=length(p-vec2(0,.62))-1.05;d=min(abs(max(l,m))-.06,length(p)-.2);}
 else if(k==2){for(int i=0;i<5;i++){float h=i==2?.7:(i==1||i==3)?.42:.18;d=min(d,ln(p,vec2(float(i-2)*.3,-h),vec2(float(i-2)*.3,h))-.075);}}
 else if(k==3){d=abs(length(p)-.68)-.065;d=min(d,min(ln(p,vec2(0),vec2(0,.42)),ln(p,vec2(0),vec2(.3,-.12)))-.06);}
 else if(k==4){vec2 q=abs(p)-.36;d=abs(bx(q,vec2(.17)))-.055;if(p.x>0.&&p.y>0.)d=length(q)-.25;}
 else if(k==5){d=min(abs(bx(p,vec2(.42)))-.06,bx(p,vec2(.14)));vec2 a=abs(p);if(a.x<a.y)a=a.yx;d=min(d,ln(vec2(a.x,abs(a.y-.0)-.22),vec2(.5,0),vec2(.74,0))-.05);}
 else if(k==6){d=min(abs(length(p-vec2(-.14,.14))-.44)-.07,ln(p,vec2(.2,-.2),vec2(.62,-.62))-.09);}
 else{for(int i=0;i<3;i++){float y=.42-.42*float(i);d=min(d,ln(p,vec2(-.2,y),vec2(.62,y))-.06);d=min(d,length(p-vec2(-.55,y))-.1);}}
 return d;}
`
/* the picture in the window. LK 0 star map: a light sweeps over it. 1 machine: slats turn. 2 black hole: it opens from the middle */
const VIEWV=HEAD+`uniform vec2 R;uniform vec4 O;out vec2 u;void main(){u=vec2(gl_VertexID&1,gl_VertexID>>1);vec2 s=O.xy+u*O.zw;gl_Position=vec4(s.x/R.x*2.-1.,1.-s.y/R.y*2.,0,1);}`
const VIEWF=HEAD+`in vec2 u;out vec4 o;uniform sampler2D I,J;uniform vec4 O;uniform vec2 FI,FJ;uniform float ZI,ZJ,MX,RV,A,SH;uniform int LK;uniform vec3 C1;
vec2 cov(vec2 w,vec2 f,float z){float ar=O.z/O.w;vec2 c=(ar>1.7778?vec2(1.,1.7778/ar):vec2(ar/1.7778,1.))/z;return clamp(f,c*.5,1.-c*.5)+(w-.5)*c;}
vec3 a(vec2 w){vec2 q=cov(w,FI,ZI);vec3 c=texture(I,vec2(q.x,1.-q.y)).rgb;return c*c;}
vec3 b(vec2 w){vec2 q=cov(w,FJ,ZJ);vec3 c=texture(J,vec2(q.x,1.-q.y)).rgb;return c*c;}
void main(){vec3 c;float al=1.,m=MX;vec2 e=u-.5;
 if(LK==0){float h=m*1.24-.12,d=u.x-h;vec2 w=u;float k=exp(-abs(d)*14.);w.y+=k*.02*(hash(vec2(floor(u.y*60.),1.))-.5);c=d<0.?b(w):a(w);c=mix(c,c*c*1.2+C1*.10,k*step(m,.999)*step(.001,m));c+=C1*exp(-abs(d)*220.)*1.2*step(.001,m)*step(m,.999);
  float y=RV*1.15-u.y;al=smoothstep(0.,.05,y);c+=C1*exp(-abs(y)*34.)*.7*step(RV,.999);c*=.94+.06*sin(u.y*O.w*1.6);}
 else if(LK==1){float n=10.,i=floor(u.x*n),f=fract(u.x*n)-.5,t=clamp(m*1.7-i/n*.7,0.,1.);t=t*t*(3.-2.*t);float w=max(abs(cos(t*3.14159)),.001);vec2 q=vec2((i+.5+f/w)/n,u.y);bool on=abs(f)<w*.5;c=on?(t<.5?a(q):b(q))*(.35+.65*w):vec3(.004);float sd=min(abs(f+.5),abs(f-.5));c*=mix(1.,smoothstep(0.,.03,sd),step(.001,t)*step(t,.999));al=1.;}
 else if(LK>2){vec2 q=e*vec2(O.z/O.w,1.);float r=length(q),g=m*1.5*(.5+O.z/O.w*.5)-.1,d=r-g,k=exp(-d*d*60.)*sin(d*38.)*step(.001,m)*step(m,.999);vec2 w=u-normalize(e+1e-4)*k*.030;c=mix(a(w),b(w),smoothstep(.10,-.10,d));c*=1.+.15*k;
  float rc=LK==3?14.:LK==4?64.:24.;vec2 b2=abs(e)*O.zw-O.zw*.5+rc;float bd=length(max(b2,0.))+min(max(b2.x,b2.y),0.)-rc;al=smoothstep(.7,-.7,bd);if(LK==4)al*=mix(1.,smoothstep(1.,.84,u.x),SH);c*=.6+.4*RV;}
 else{float r=length(e*vec2(O.z/O.w,1.)),g=m*1.35*(.5+O.z/O.w*.5),d=r-g;vec2 w=u-normalize(e+1e-4)*exp(-abs(d)*9.)*.07*step(.001,m)*step(m,.999);c=mix(a(w),b(w),smoothstep(.015,-.015,d));c+=mix(C1,vec3(1),.6)*exp(-abs(d)*60.)*.5*step(.001,m)*step(m,.999);
  float y=abs(e.y)*2.;al=smoothstep(RV+.002,RV-.004,y*1.001);c+=vec3(1.,.8,.75)*exp(-abs(y-RV)*O.w*.05)*.5*step(RV,.999);
  c*=mix(1.,.06,smoothstep(.66,.38,u.x)*SH);c*=mix(1.,.16,smoothstep(.68,1.,u.y)*SH*.8);}
 o=vec4(sqrt(1.-exp(-c*1.5)),1)*al*A;}`
/* a result as a small orb with its picture in it */
const TABF=HEAD+`in vec2 p;out vec4 o;uniform sampler2D I;uniform float A,F,ON;uniform vec2 FI;uniform vec3 C1;uniform int LK;
void main(){float r=length(p),aa=fwidth(r)*1.2;vec3 c=vec3(0);float al=0.;if(r<1.){float z=sqrt(1.-r*r);vec2 q=FI+p*vec2(.5625,1.)*(.30+.10*r*r)+vec2(sin(T*.4)*.02,0);vec3 t=texture(I,vec2(q.x,q.y+(1.-2.*FI.y)*0.)).rgb;c=t*t*(.35+.8*z)*(.75+.5*F+.3*ON);float fr=pow(1.-z,2.6);c+=mix(vec3(.5,.6,.7),C1,max(ON,F))*fr*.9;vec3 n=vec3(p,z);c+=vec3(1)*pow(max(0.,dot(reflect(vec3(0,0,-1),n),normalize(vec3(-.5,.65,.55)))),60.)*.6;al=smoothstep(1.,1.-aa,r);c*=al;}
 float d=abs(r-1.16)-.028;c+=C1*smoothstep(aa,-aa,d)*ON;al=max(al,smoothstep(aa,-aa,d)*ON);o=vec4(sqrt(1.-exp(-c*1.6)),al)*A;}`

const LOOK={}
const Eng=(()=>{
 const cv=document.getElementById('gl');let gl,par,vao,noise,progs={},SW=1,SH=1,scale=1,card='',extra=0,f16=false
 const QL={low:.6,medium:.8,high:1,ultra:2}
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
 function init(){
  gl=cv.getContext('webgl2',{alpha:false,antialias:false,depth:false,stencil:false});if(!gl)throw Error('no WebGL 2')
  const di=gl.getExtension('WEBGL_debug_renderer_info');card=String(gl.getParameter(di?di.UNMASKED_RENDERER_WEBGL:gl.RENDERER));par=gl.getExtension('KHR_parallel_shader_compile');f16=!!(gl.getExtension('EXT_color_buffer_float')||gl.getExtension('EXT_color_buffer_half_float'))
  let s=7;const r=()=>{s=Math.imul(s^s>>>15,1|s)+0x6D2B79F5|0;let t=Math.imul(s^s>>>7,61|s);return((t^t>>>14)>>>0)&255},d=new Uint8Array(32*32*32*4);for(let i=0;i<d.length;i++)d[i]=r()
  noise=gl.createTexture();gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_3D,noise);gl.texImage3D(gl.TEXTURE_3D,0,gl.RGBA8,32,32,32,0,gl.RGBA,gl.UNSIGNED_BYTE,d);gl.texParameteri(gl.TEXTURE_3D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_3D,gl.TEXTURE_MAG_FILTER,gl.LINEAR)
  vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.disable(gl.DEPTH_TEST);prog('view',VIEWV,VIEWF);prog('tab',QUADV,TABF)
 }
 const strip=(n=4)=>gl.drawArrays(gl.TRIANGLE_STRIP,0,n)
 function size(W,H,q,k=1){const d=Math.min(devicePixelRatio||1,2),s=(q==='low'||q==='medium'?QL[q]:Math.min(d*1.25,QL[q]*k));scale=s;const w=Math.round(W*s),h=Math.round(H*s);if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}SW=w;SH=h}
 /* pictures of the results */
 function picture(it,t){
  if(it.scene==='paper'){if(!it.tex){it.tex=target(1280,720,4);bind(1,it.tex.t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.texSubImage2D(gl.TEXTURE_2D,0,0,0,gl.RGBA,gl.UNSIGNED_BYTE,paper(it.arg||0));gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.generateMipmap(gl.TEXTURE_2D);it.has=true}return}
  const p=warm(it.scene);if(!ready(p))return
  if(!it.tex)it.tex=target(1280,720,4)
  gl.disable(gl.BLEND);gl.bindFramebuffer(gl.FRAMEBUFFER,it.tex.f);gl.viewport(0,0,1280,720);gl.bindVertexArray(vao);use(p,{T:t,S:it.arg||0});strip();gl.bindFramebuffer(gl.FRAMEBUFFER,null);bind(1,it.tex.t);gl.generateMipmap(gl.TEXTURE_2D);it.has=true
 }
 const warm=k=>k==='paper'?null:prog('s:'+k,FULLV,SCENEHEAD+SCENES[k]+TAIL)
 const drop=it=>{free(it.tex);it.tex=null;it.has=false}
 function draw(s,look){
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_3D,noise);gl.bindVertexArray(vao);gl.disable(gl.BLEND);gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,SW,SH)
  const done=look.draw(s);if(!done){gl.clearColor(.012,.015,.025,1);gl.clear(gl.COLOR_BUFFER_BIT);return false}
  gl.bindVertexArray(vao);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA)
  const v=s.view;if(v&&v.a>.01&&v.w>2&&v.h>2){const p=prog('view');if(ready(p)&&v.J.has){const I=v.I&&v.I.has?v.I:v.J;bind(2,I.tex.t);bind(3,v.J.tex.t);use(p,{T:s.T,R:[s.W,s.H],O:[v.x,v.y,v.w,v.h],I:2,J:3,FI:I.foc,FJ:v.J.foc,ZI:v.zi,ZJ:v.zj,MX:v.mx,RV:v.rv,A:v.a,SH:v.sh,LK:look.id,C1:s.C1});strip()}}
  for(const t of s.tabs){const p=prog('tab');if(t.a<.01||!t.it.has||!ready(p))continue;bind(2,t.it.tex.t);use(p,{T:s.T+t.x,R:[s.W,s.H],O:[t.x,t.y,t.r,1.25],I:2,FI:[t.it.foc[0],1-t.it.foc[1]],A:t.a,F:t.f,ON:t.on,C1:s.C1,LK:look.id});strip()}
  gl.disable(gl.BLEND);return true
 }
 return {init,size,draw,picture,drop,warm,prog,ready,use,target,free,bind,strip,get f16(){return f16},get card(){return card},get gl(){return gl},get vao(){return vao},get SW(){return SW},get SH(){return SH},get scale(){return scale},add(n){extra=n},get pending(){return Object.entries(progs).filter(([,p])=>!p.ok).map(([k,p])=>k+(p.bad?' BAD':''))},memory:n=>(SW*SH*12+131072+n*1280*720*4*1.33+extra)/1048576}
})()
/* small maths */
const V3={sub:(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dot:(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],nor:a=>{const l=Math.hypot(...a)||1;return a.map(v=>v/l)},cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
const cam=(eye,to,FL,PP)=>{const BZ=V3.nor(V3.sub(to,eye)),BX=V3.nor(V3.cross([0,1,0],BZ)),BY=V3.cross(BZ,BX);return {EY:eye,BX,BY,BZ,FL,PP}}
const proj=(c,p)=>{const v=V3.sub(p,c.EY),z=V3.dot(v,c.BZ),k=c.FL/Math.max(z,.05);return {x:c.PP[0]+k*V3.dot(v,c.BX),y:c.PP[1]-k*V3.dot(v,c.BY),z,k:z>.05?k:0}}
