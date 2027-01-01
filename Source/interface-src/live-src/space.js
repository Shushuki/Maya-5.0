// ---- Real 3D for what she looks up ----
// Works the same in every look. The open card is a slab with a thickness, its picture stands out of it in relief, and more pictures float
// around as objects of their own. Everything can be taken with the mouse and left anywhere on the page. One WebGL 2 canvas above the page
// draws the depth; the elements of the page get the same movement as a CSS matrix, so buttons, keys and screen readers work as before.
const space=(()=>{
const $=s=>document.querySelector(s),B=document.body,TAU=Math.PI*2,D=1500,clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),mix=(a,b,k)=>a+(b-a)*k
const still=matchMedia('(prefers-reduced-motion:reduce)'),phone=matchMedia('(max-width:899px)'),MOST=12
let W=innerWidth,H=innerHeight,T=0,last=0,seen=performance.now(),running=false,order=0,gl=null,dead=false,broken=false
let bodies=[],card=null,cv,box,tidy,grab=null,here=null,mouse=[0,0],P={},vao,buf,now=null
/* matrices, column by column like CSS and WebGL want them */
const mul=(a,b)=>{const o=new Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o}
const move=(x,y,z=0)=>[1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1],grow=s=>[s,0,0,0,0,s,0,0,0,0,s,0,0,0,0,1]
const turn=(x,y,z)=>{const a=Math.cos(x),b=Math.sin(x),c=Math.cos(y),d=Math.sin(y),e=Math.cos(z),f=Math.sin(z);return mul(mul([c,0,-d,0,0,1,0,0,d,0,c,0,0,0,0,1],[1,0,0,0,0,a,b,0,0,-b,a,0,0,0,0,1]),[e,f,0,0,-f,e,0,0,0,0,1,0,0,0,0,1])}
const LENS=[1,0,0,0,0,1,0,0,0,0,1,-1/D,0,0,0,1]
const at=(m,x,y,z=0)=>{const p=[0,1,2].map(i=>m[i]*x+m[4+i]*y+m[8+i]*z+m[12+i]),w=1-p[2]/D;return [p[0]/w+W/2,p[1]/w+H/2,p[2]]}
const css=(m,w,h,l=0,t=0)=>'matrix3d('+mul(mul(move(W/2-l,H/2-t),LENS),mul(m,move(-w/2,-h/2))).map(v=>+v.toFixed(6)).join()+')'
/* the point in the plane at height z that lies under the pointer */
const under=(x,y,z)=>[(x-W/2)*(1-z/D),(y-H/2)*(1-z/D)]

/* ---- shaders ---- */
const HEAD='#version 300 es\nprecision highp float;precision highp int;\n'
const VIEW='uniform vec2 R;vec4 eye(vec3 p){return vec4(p.x*2./R.x,-p.y*2./R.y,.6639-p.z*7.984e-4,1.-p.z/1500.);}\n'
const TILEV=HEAD+VIEW+`uniform mat4 M;uniform vec3 S,LAG;uniform vec2 Z;uniform float K,F,L,POP,T,LAY,CUT;uniform int NX,NY;uniform sampler2D MAP;
out vec2 u;out float fly,wv;flat out float h;
float hs(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float deep(vec2 q){vec4 m=textureLod(MAP,q,0.);return LAY>.5?POP*L*(m.r*1.5-.45):POP*L*(m.b*1.5-.45)*(1.-CUT)*smoothstep(0.,.12,min(min(q.x,1.-q.x),min(q.y,1.-q.y)));}
void main(){
 int n=gl_InstanceID;vec2 N=vec2(float(NX),float(NY)),c=vec2(float(n%NX),float(n/NX)),k=vec2(float(gl_VertexID==1||gl_VertexID==3||gl_VertexID==4),float(gl_VertexID==2||gl_VertexID==4||gl_VertexID==5));
 vec2 q=(c+.5)/N;u=(c+k)/N;h=hs(c);
 wv=sin(q.x*9.+T*1.7)*cos(q.y*7.-T*1.3)*.5+sin((q.x+q.y)*13.-T*2.1)*.25;
 float a=clamp(K*1.75-.75*(h*.45+length(q-.5)*.75),0.,1.),e=a*a*(3.-2.*a);
 float sc=mix(.34,1.,F)*mix(.42,1.,smoothstep(.55,1.,e)),lift=wv*26.*(1.-F);
 vec2 loc=(u-.5)*Z,mid=(q-.5)*Z;
 vec3 lp=vec3(loc,deep(u)*F+lift),mp=vec3(mid,deep(q)*F+lift);
 // what stands in front sways a little when the picture is moved
 if(LAY>.5){lp.xy-=LAG.xy*textureLod(MAP,u,0.).r*L;mp.xy-=LAG.xy*textureLod(MAP,q,0.).r*L;}
 vec3 wp=(M*vec4(lp,1.)).xyz,wm=(M*vec4(mp,1.)).xyz;
 vec3 way=wm-S;vec2 side=normalize(vec2(-way.y,way.x)+1e-3);
 vec3 fr=S+vec3(hs(c+3.)-.5,hs(c+7.)-.5,hs(c+9.)-.5)*90.,p=mix(fr,wm,e);
 p.xy+=side*sin(3.1416*e)*(hs(c+5.)-.5)*(120.+.35*length(way));p.z+=sin(3.1416*e)*(hs(c+2.)*190.);
 p+=(wp-wm)*sc;fly=1.-e;if(e>=1.&&F>=1.)p=wp;   // exactly the same point for neighbours, else there are pinholes
 gl_Position=eye(p);if(a<=0.)gl_Position=vec4(2.,2.,2.,1.);
}`
const TILEF=HEAD+`uniform sampler2D PIC,BG,MAP;uniform mat4 M;uniform vec3 A,LI;uniform vec2 Z;uniform float F,L,POP,LAY,CUT,O,T,SW;in vec2 u;in float fly,wv;flat in float h;out vec4 o;
void main(){
 vec4 m=texture(MAP,u);float al=1.;vec3 c;
 if(LAY>.5){al=smoothstep(.36,.64,m.g)*smoothstep(0.,.25,L);if(al<.04)discard;c=texture(PIC,u).rgb;}
 else c=mix(texture(PIC,u).rgb,texture(BG,u).rgb,smoothstep(.0,.35,L));
 vec2 e=vec2(2./320.,2./240.);vec4 x1=textureLod(MAP,u+vec2(e.x,0.),1.),x0=textureLod(MAP,u-vec2(e.x,0.),1.),y1=textureLod(MAP,u+vec2(0.,e.y),1.),y0=textureLod(MAP,u-vec2(0.,e.y),1.);
 vec2 g=LAY>.5?vec2(x1.r-x0.r,y1.r-y0.r):vec2(x1.b-x0.b,y1.b-y0.b);g*=POP*L/(2.*e*Z);
 vec3 n=normalize(mat3(M)*vec3(-g*.8,1.));float df=dot(n,LI),sp=pow(max(dot(reflect(-LI,n),vec3(0.,0.,1.)),0.),26.);
 c*=mix(1.,.62+.52*max(df,0.),.35+.65*L);c+=sp*mix(vec3(1.),A,.4)*(LAY>.5?.13:.07)*(.4+L);
 if(LAY<.5){
  // the subject throws a soft shadow on what is behind it
  float s=textureLod(MAP,u+vec2(.018,-.024)*(LI.x>0.?vec2(-1.,1.):vec2(1.,1.))*vec2(1.,-1.),3.2).g;c*=1.-.42*s*L;
  if(CUT>.0){vec2 q=abs(fract(u*Z/34.)-.5);float gr=smoothstep(.47,.5,max(q.x,q.y));vec3 gl=mix(vec3(.012,.018,.036),A*.16,.35+.4*u.y)+A*gr*.13+A*.32*exp(-3.6*length((u-vec2(.5,.56))*vec2(1.,1.25)));c=mix(c,gl*(1.-.5*s),CUT*smoothstep(0.,.5,L));}
  float r=u.x*.9+u.y*.45;c+=vec3(.9,.95,1.)*.05*smoothstep(.09,.0,abs(r-.32-SW*.25))+vec3(.9,.95,1.)*.025*smoothstep(.03,.0,abs(r-.46-SW*.25));
 }
 // one soft line of light runs over the picture while it lifts
 float ln=u.y-(L*1.5-.25);c+=A*exp(-ln*ln*900.)*.5*step(.001,L)*(1.-L);
 vec3 sc=A*(.55+.6*wv+.25*h);c=mix(sc,c,F);c=mix(c,A*.8+.05,smoothstep(.12,.75,fly)*.6);
 float k=al*O*mix(.62,1.,F)*(1.-.35*fly);o=vec4(c*k,k);
}`
const SOLIDV=HEAD+VIEW+'uniform mat4 M;layout(location=0)in vec3 p;layout(location=1)in vec4 q;out vec4 v;out vec3 l;void main(){v=q;l=p;gl_Position=eye((M*vec4(p,1.)).xyz);}'
/* v: brightness, how much of the accent, opacity, run along the edge */
const SOLIDF=HEAD+'uniform vec3 A;uniform float O,T;in vec4 v;in vec3 l;out vec4 o;void main(){float r=.5+.5*sin(v.w*.012-T*.9);vec3 c=mix(vec3(.05,.07,.12),A,v.y)*v.x*(.85+.3*r*v.y);float k=v.z*O;o=vec4(c*k,k);}'
const GLOWF=HEAD+'uniform vec3 A;uniform float O,HOLE;uniform vec2 Z;in vec4 v;in vec3 l;out vec4 o;void main(){vec2 d=abs(l.xy)-Z*.5;float s=length(max(d,0.))+min(max(d.x,d.y),0.);if(HOLE>.5&&s<0.)discard;float g=exp(-max(s,0.)/38.)*.34+exp(-max(s,0.)/9.)*.22;g*=smoothstep(150.,60.,s);o=vec4(A*g*O,g*O*.16);}'
const BACKF=HEAD+'uniform sampler2D PIC;uniform vec3 A;uniform float O;uniform vec2 Z;in vec4 v;in vec3 l;out vec4 o;void main(){vec2 u=l.xy/Z+.5;u.x=1.-u.x;vec4 t=texture(PIC,u);vec2 q=abs(fract(u*Z/30.)-.5);float g=smoothstep(.475,.5,max(q.x,q.y));vec3 c=vec3(.02,.03,.06)+A*(.05+.07*g+.1*u.y);c=mix(c,t.rgb/max(t.a,.001),t.a);o=vec4(c*O,O);}'
const ROPEF=HEAD+'uniform vec3 A;uniform float O,T;in vec4 v;out vec4 o;void main(){float e=1.-abs(v.x),d=smoothstep(.35,.0,abs(fract(v.w*7.-T*.22)-.5)),k=(e*.3+e*d*.9)*O*sin(3.1416*clamp(v.w,0.,1.));o=vec4(A*k,k*.3);}'
function prog(v,f){
 const p=gl.createProgram();for(const [k,s] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const x=gl.createShader(k);gl.shaderSource(x,s);gl.compileShader(x);gl.attachShader(p,x)}
 gl.linkProgram(p);p.u={};return p
}
function ready(p){
 if(p.ok)return true
 if(p.wait&&!gl.getProgramParameter(p,0x91B1))return false
 if(!gl.getProgramParameter(p,gl.LINK_STATUS)){console.warn('space',gl.getProgramInfoLog(p),gl.getAttachedShaders(p).map(s=>gl.getShaderInfoLog(s)).join(' '));flat();return false}
 const n=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);for(let i=0;i<n;i++){const a=gl.getActiveUniform(p,i);p.u[a.name]=[gl.getUniformLocation(p,a.name),a.type]}
 return p.ok=true
}
function use(p,o){
 gl.useProgram(p);for(const k in o){const u=p.u[k];if(!u)continue;const [l,t]=u,v=o[k]
  if(t===gl.FLOAT)gl.uniform1f(l,v);else if(t===gl.FLOAT_VEC2)gl.uniform2fv(l,v);else if(t===gl.FLOAT_VEC3)gl.uniform3fv(l,v);else if(t===gl.FLOAT_MAT4)gl.uniformMatrix4fv(l,false,v);else gl.uniform1i(l,v)}
}
let blank=null
function texture(src,small){
 const t=gl.createTexture();gl.activeTexture(gl.TEXTURE7);gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.NONE);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,!!small)
 if(src)gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,src);else gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([90,0,90,255]))
 gl.generateMipmap(gl.TEXTURE_2D);for(const [k,v] of [['MIN_FILTER',gl.LINEAR_MIPMAP_LINEAR],['MAG_FILTER',gl.LINEAR],['WRAP_S',gl.CLAMP_TO_EDGE],['WRAP_T',gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,gl['TEXTURE_'+k],v)
 return t
}
function open(){
 if(gl||dead)return
 cv=document.createElement('canvas');cv.id='space';cv.setAttribute('aria-hidden','true');B.append(cv)
 gl=cv.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:true,powerPreference:'high-performance'})
 if(!gl){flat();return}
 const slow=gl.getExtension('KHR_parallel_shader_compile');P={tile:prog(TILEV,TILEF),solid:prog(SOLIDV,SOLIDF),glow:prog(SOLIDV,GLOWF),back:prog(SOLIDV,BACKF),rope:prog(SOLIDV,ROPEF)};for(const k in P)P[k].wait=!!slow
 vao=gl.createVertexArray();gl.bindVertexArray(vao);buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,28,0);gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,4,gl.FLOAT,false,28,12)
 blank=texture(null);cv.addEventListener('webglcontextlost',e=>{e.preventDefault();flat()});size()
}
/* No WebGL 2, or the driver gave up: the pictures are still there and can still be moved, only without relief */
function flat(){dead=true;gl=null;cv?.remove();for(const b of bodies)b.el?.classList.add('plain');uncover()}
function size(){
 W=innerWidth;H=innerHeight;if(!gl)return
 const k=Math.min(devicePixelRatio||1,noct.quality==='ultra'?2:noct.quality==='high'?1.5:1);cv.width=Math.round(W*k);cv.height=Math.round(H*k)
}
const plain=()=>dead||noct.quality==='low'

/* ---- the objects ---- */
function body(o){return {x:0,y:0,z:0,vx:0,vy:0,vz:0,rx:0,ry:0,rz:0,wx:0,wy:0,tx:0,ty:0,tz:0,s:1,ts:1,w:260,h:190,K:0,F:0,L:0,O:1,pop:46,cut:0,ph:Math.random()*TAU,rank:0,out:false,pinned:false,from:origin(),...o}}
/* Where things come from: the planet, or the middle of the core */
function origin(){
 let x=W*.24,y=H*.5;const m=noct.map
 if(m){const k=m.foc>=0?m.foc:6,o=m.orbs[k];x=o.x;y=o.y}
 else{const a=document.querySelector('#say');if(a?.style.left)x=parseFloat(a.style.left);y=H*.45}
 return [clamp(x,0,W)-W/2,clamp(y,0,H)-H/2,-60]
}
function load(b,data){
 b.src=data;const img=new Image();img.onload=()=>{if(b.gone||!gl||b.src!==data)return;b.iw=img.naturalWidth;b.ih=img.naturalHeight;b.pic&&gl.deleteTexture(b.pic);b.pic=texture(img);fit(b);if(b.wait)relief(b,b.wait)};img.src=data
}
/* The depth of a picture: near and far, what stands in front, and what is behind it */
function relief(b,d){
 if(!b.pic){b.wait=d;return}
 b.wait=null;const map=new Image(),bg=new Image();let n=0
 const done=()=>{if(++n<2||b.gone||!gl)return;b.map&&gl.deleteTexture(b.map);b.bg&&gl.deleteTexture(b.bg);b.map=texture(map);b.bg=texture(bg);b.front=!!d.front;b.cut=d.cut?1:0;b.deep=true;wake()}
 map.onload=bg.onload=done;map.src='data:image/png;base64,'+d.map;bg.src='data:image/jpeg;base64,'+d.bg
}
function fit(b){
 if(b.slot)return
 const a=b.iw/b.ih,area=b.area||52000;b.w=Math.sqrt(area*a);b.h=b.w/a;if(b.el){b.el.style.width=b.w+'px';b.el.style.height=b.h+'px'}
}
function free(b){b.gone=true;b.el?.remove();if(gl)for(const k of ['pic','map','bg','note'])if(b[k])gl.deleteTexture(b[k])}
/* the back of a picture: its name, and who made it */
function note(b){
 const c=document.createElement('canvas'),k=2;c.width=b.w*k;c.height=b.h*k;const g=c.getContext('2d'),face=getComputedStyle(B).fontFamily,u=b.w*k;g.textBaseline='top'
 const say=(text,px,y,most,tint)=>{g.font=`600 ${px}px ${face}`;g.fillStyle=tint;let line='';const rows=[];for(const w of String(text||'').split(/\s+/)){if(line&&g.measureText(line+' '+w).width>u*.86){rows.push(line);line=w}else line=line?line+' '+w:w}if(line)rows.push(line);if(rows.length>most){rows.length=most;rows[most-1]+='…'}for(const r of rows){g.fillText(r,u*.07,y);y+=px*1.22}return y}
 const y=say(b.title,u*.085,b.h*k*.1,3,'#fff');say(b.by,u*.055,y+u*.03,3,'#c9d3e4');b.note=texture(c)
}
const LABEL={turn:'Turn over',big:'Larger',close:'Close'}
/* An element of the page lies exactly on every loose picture: it takes the mouse and the keys */
function element(b){
 const e=b.el=document.createElement('div');e.className='loose'+(plain()?' plain':'');e.tabIndex=0;e.setAttribute('role','group');e.setAttribute('aria-label','Picture: '+b.title+'. Drag to move, arrow keys move it too.');e.style.width=b.w+'px';e.style.height=b.h+'px'
 const img=document.createElement('img');img.src=b.src;img.alt=b.title;img.draggable=false;e.append(img)
 const bar=document.createElement('div');bar.className='looseBar';for(const k in LABEL){const x=document.createElement('button');x.type='button';x.textContent=LABEL[k];x.dataset.do=k;x.onclick=ev=>{ev.stopPropagation();act(b,k)};bar.append(x)}
 e.append(bar);e.addEventListener('pointerdown',ev=>take(ev,b));e.addEventListener('wheel',ev=>{ev.preventDefault();b.ts=clamp(b.ts*Math.exp(-ev.deltaY*.0012),.45,limit(b));b.user=true;wake()},{passive:false})
 e.addEventListener('dblclick',ev=>{if(!ev.target.closest('button'))act(b,'big')});e.addEventListener('contextmenu',ev=>ev.preventDefault())
 e.addEventListener('pointerenter',()=>{here=b;wake()});e.addEventListener('pointerleave',()=>{if(here===b)here=null})
 e.addEventListener('keydown',ev=>{
  const go={ArrowLeft:[-40,0],ArrowRight:[40,0],ArrowUp:[0,-40],ArrowDown:[0,40]}[ev.key]
  if(ev.target!==e)return
  if(go){pin(b);b.x+=go[0];b.y+=go[1]}else if(ev.key==='+')b.ts=clamp(b.ts*1.15,.45,limit(b));else if(ev.key==='-')b.ts=clamp(b.ts/1.15,.45,limit(b));else if(ev.key==='Enter')act(b,'big');else if(ev.key==='t')act(b,'turn');else if(ev.key==='Delete')act(b,'close');else return
  ev.preventDefault();wake()
 })
 box.append(e);front(b)
}
const limit=b=>Math.min(3.4,(H*.86)/b.h,(W*.9)/b.w)
function front(b){b.rank=++order;const l=bodies.filter(x=>x.el).sort((a,c)=>a.rank-c.rank);l.forEach((x,i)=>{x.lay=i;x.el.style.zIndex=i+1})}
function pin(b){b.pinned=true;b.home=null;button()}
function act(b,k){
 if(k==='close'){if(b.taken?.isConnected)back(b);else{leave(b);button();wake()}return}
 if(k==='turn'){b.ty+=Math.PI;b.tx=0}
 if(k==='big'){front(b);if(b.back){Object.assign(b,{home:null,ts:b.back.s,goal:[b.back.x,b.back.y]});b.back=null}else{b.back={x:b.x,y:b.y,s:b.ts};b.ts=limit(b)*.92;b.goal=[0,(top()-bottom())/2];b.ty=Math.round(b.ty/TAU)*TAU;b.tx=0}b.pinned=true;button();const x=b.el.querySelector('[data-do=big]');x.textContent=b.back?'Smaller':LABEL.big}
 wake()
}
function leave(b){if(b.out)return;b.out=true;b.from=origin();if(b.el)b.el.style.pointerEvents='none';if(plain())b.K=0}
function button(){const n=bodies.filter(b=>b.pinned&&!b.out&&b.el).length;tidy.hidden=!n;tidy.textContent=n>1?`Put ${n} pictures away`:'Put the picture away'}

/* ---- the mouse ---- */
function take(e,b){
 if(e.target.closest('button,a,input,select,textarea,video,audio,summary,[contenteditable]')||grab&&grab.b!==b)return
 if(grab&&grab.b===b&&e.pointerType==='touch'){grab.two={id:e.pointerId,x:e.clientX,y:e.clientY,d:Math.hypot(e.clientX-grab.x,e.clientY-grab.y),s:b.ts};return}
 if(e.button>2)return
 const spin=e.button===2||e.shiftKey,[ux,uy]=under(e.clientX,e.clientY,b.z);grab={b,spin,id:e.pointerId,x:e.clientX,y:e.clientY,ox:b.x-ux,oy:b.y-uy,tx:b.tx,ty:b.ty,far:0}
 const r=b.el.getBoundingClientRect();
 b.goal=null;if(b!==card)front(b);if(e.button===1||spin)e.preventDefault();wake()
}
function drag(e){
 mouse=[e.clientX,e.clientY];seen=performance.now();if(!grab)return
 if(grab.two&&e.pointerId===grab.two.id){grab.b.ts=clamp(grab.two.s*Math.hypot(e.clientX-grab.x,e.clientY-grab.y)/Math.max(20,grab.two.d),.45,limit(grab.b));return}
 if(e.pointerId!==grab.id)return
 const b=grab.b,dx=e.clientX-grab.x,dy=e.clientY-grab.y;grab.far=Math.max(grab.far,Math.hypot(dx,dy));if(grab.far<5)return
 if(!grab.on){grab.on=true;B.classList.add('holding');getSelection()?.removeAllRanges();if(b===card)b.moved=true;else if(!grab.spin){pin(b);if(b.back){b.back=null;b.el.querySelector('[data-do=big]').textContent=LABEL.big}}}
 grab.px=e.clientX;grab.py=e.clientY
 if(grab.spin&&b!==card){b.ty=grab.ty+dx*.0085;b.tx=clamp(grab.tx-dy*.0085,-1.35,1.35)}
 if(e.cancelable)e.preventDefault();wake()
}
function drop(e){
 if(!grab||e.pointerId!==grab.id&&e.pointerId!==grab.two?.id)return
 if(grab.two&&e.pointerId===grab.two.id){grab.two=null;return}
 const b=grab.b,on=grab.on;grab=null;B.classList.remove('holding');if(!on)return
 // Nearly straight becomes straight
 if(b!==card){const n=Math.round(b.ty/Math.PI)*Math.PI;if(Math.abs(b.ty-n)<.3)b.ty=n;if(Math.abs(b.tx)<.3)b.tx=0}
 const most=1600,v=Math.hypot(b.vx,b.vy);if(v>most){b.vx*=most/v;b.vy*=most/v}
 addEventListener('click',ev=>{ev.stopPropagation();ev.preventDefault()},{capture:true,once:true});setTimeout(()=>{},0)
 if(b.taken?.isConnected&&!e.shiftKey){const r=b.taken.getBoundingClientRect();if(e.clientX>r.left&&e.clientX<r.right&&e.clientY>r.top&&e.clientY<r.bottom&&!b.out)back(b)}
 wake()
}
function back(b){b.slot=b.taken;b.taken=null;b.slot.classList.remove('taken');b.snap={M:b.M,t:0};b.el.remove();b.el=null;b.pinned=false;b.s=b.ts=1;b.tx=b.ty=0;b.back=null;if(here===b)here=null;button();wake()}
let spot=null

/* ---- the card ---- */
const wins=()=>[$('#visualizer'),$('#stream')].find(e=>e&&!e.hidden&&!e.matches('.small,.fullscreen')&&e.offsetWidth)
function hold(){
 const e=ghosted()||phone.matches?null:wins();if(card&&card.el!==e){card.el.style.transform='';card.el.classList.remove('slab');card=null}
 e?.classList.add('slab')
 if(e&&!card){card=body({el:e,K:1,rest:true});card.x=card.y=0;measure(card);if(spot&&!phone.matches){card.dx=spot.dx;card.dy=spot.dy}}
}
function measure(b){const e=b.el;b.w=e.offsetWidth;b.h=e.offsetHeight;b.left=e.offsetLeft;b.top=e.offsetTop;b.hx=b.left+b.w/2-W/2;b.hy=b.top+b.h/2-H/2;if(!b.placed){b.placed=true;b.x=b.hx+(spot?.dx||0);b.y=b.hy+(spot?.dy||0)}}
const ghosted=()=>B.classList.contains('ghost')
const top=()=>Math.max(0,...['.r','#careBtn'].map(()=>0)),bottom=()=>$('#bar')?.offsetHeight||0
/* The pictures of the card: they lie in it until someone takes them out */
function slots(){
 const list=card?[...card.el.querySelectorAll('.holoPic,.canvasBox')]:[]
 for(const b of bodies)if(b.slot&&!b.slot.isConnected){const n=list[b.n];if(n&&!n.querySelector('svg')||n&&card.el.classList.contains('loading'))b.slot=n;else leave(b),b.slot=null,b.lost=true}
 list.forEach((slot,n)=>{
  let b=bodies.find(x=>x.slot===slot);const img=slot.querySelector('img'),src=img?.src
  if(slot.classList.contains('taken'))return
  if(!b){if(!src&&!card.el.classList.contains('loading'))return;b=body({slot,n,title:img?.alt||'',by:'',w:slot.offsetWidth,h:slot.offsetHeight});b.K=still.matches?1:0;bodies.push(b);if(depths[n])b.wait=depths[n]}
  if(src&&b.src!==src){b.title=img.alt;load(b,src)}
 })
}
let depths=[]
function uncover(){for(const e of document.querySelectorAll('.lifted'))e.classList.remove('lifted')}
function inside(b){let x=0,y=0,e=b.slot;const stop=card.el;while(e&&e!==stop){x+=e.offsetLeft;y+=e.offsetTop;const up=e.offsetParent;let q=e.parentElement;while(q&&q!==up&&q!==stop){y-=q.scrollTop;q=q.parentElement}if(up&&up!==stop)y-=up.scrollTop;e=up}return [x,y]}
/* Out of the card, as an object of its own */
function pull(e,b){
 if(e.button||e.target.closest('button,a')||!b.pic)return false
 const m=b.M,c=at(m,0,0),slot=b.slot;b.x=m[12];b.y=m[13];b.z=m[14];b.slot=null;b.taken=slot;slot.classList.add('taken');slot.classList.remove('lifted');element(b);button();b.ts=1;take(e,b);return true
}

/* ---- movement ---- */
function pillbox(){const out=[];for(const s of ['#carePill','#clockCard','#careBtn']){const e=$(s);if(!e||e.hidden)continue;const r=e.getBoundingClientRect();if(r.width)out.push(r)}return out}
function step(b,dt){
 const held=grab?.b===b&&grab.on&&!grab.spin
 if(b===card){
  measure(b);const ox=b.hx+(b.dx||0),oy=b.hy+(b.dy||0)
  if(held){const [ux,uy]=under(grab.px,grab.py,0),k=1-Math.exp(-dt*24),nx=mix(b.x,ux+grab.ox,k),ny=mix(b.y,uy+grab.oy,k);b.vx=mix(b.vx,(nx-b.x)/dt,.35);b.vy=mix(b.vy,(ny-b.y)/dt,.35);b.x=nx;b.y=ny;b.free=true}
  else if(b.free){b.x+=b.vx*dt;b.y+=b.vy*dt;const f=Math.exp(-dt*4.2);b.vx*=f;b.vy*=f;walls(b);if(Math.hypot(b.vx,b.vy)<4)b.vx=b.vy=0}
  else{b.x=b.hx+(spot?.dx||0);b.y=b.hy+(spot?.dy||0)}
  if(b.free)spot={dx:b.x-b.hx,dy:b.y-b.hy}
  const over=b.el.matches(':hover')&&!held,face=over||still.matches||b.el.contains(document.activeElement)&&document.activeElement!==B?0:1
  tilt(b,dt,clamp(-b.vy*.00022,-.3,.3),clamp(b.vx*.00022,-.35,.35)-face*clamp(b.x/W*.42,-.2,.2),0)
  if(Math.abs(b.rx)<.0004&&Math.abs(b.wx)<.0004&&!held&&b.vy===0)b.rx=0;if(over&&Math.abs(b.ry)<.0006)b.ry=b.wy=0
  b.M=mul(move(b.x,b.y,0),turn(b.rx,b.ry,0));const t=b.rx||b.ry||Math.abs(b.x-b.hx)>.2||Math.abs(b.y-b.hy)>.2?css(b.M,b.w,b.h,b.left,b.top):'';if(t!==b.css)b.el.style.transform=b.css=t
  return
 }
 // arriving and leaving
 const go=b.out?0:1;if(go&&!b.pic&&!b.K&&gl)return;b.K=still.matches?go:clamp(b.K+(go?dt/1.35:-dt/.8),0,1);if(b.out&&b.K<=0){free(b);return}
 b.F=clamp(b.F+(b.pic?dt/.9:0),0,1);b.L=b.deep&&b.K>.93?clamp(b.L+dt/1.1,0,1):b.L
 if(b.slot){
  if(!card){b.slot.classList.remove('lifted');leave(b);b.slot=null;b.lost=true;return}
  const [x,y]=inside(b),w=b.slot.offsetWidth,h=b.slot.offsetHeight,a=b.pic?b.iw/b.ih:w/h,k=Math.min(w/a,h);b.w=k*a;b.h=k;const view=b.slot.closest('.holoBody'),v0=view?view.offsetTop:0,v1=view?v0+view.clientHeight:1e9
  b.show=y+h*.5>v0&&y+h*.5<v1;b.O=mix(b.O,b.show?1:0,1-Math.exp(-dt*12));b.M=mul(card.M,move(x+w/2-card.w/2,y+h/2-card.h/2,3));if(b.snap){const s=b.snap,k=still.matches?1:Math.min(1,s.t+=dt/.4),q=k*k*(3-2*k);b.M=b.M.map((v,i)=>mix(s.M[i],v,q));if(k>=1)b.snap=null}b.slot.classList.toggle('lifted',!plain()&&b.show)
  return
 }
 if(b.lost){b.O=mix(b.O,0,1-Math.exp(-dt*5));return}
 if(held){
  const z=90,[ux,uy]=under(grab.px,grab.py,b.z),k=1-Math.exp(-dt*22),nx=mix(b.x,ux+grab.ox,k),ny=mix(b.y,uy+grab.oy,k);b.vx=mix(b.vx,(nx-b.x)/dt,.35);b.vy=mix(b.vy,(ny-b.y)/dt,.35);b.x=nx;b.y=ny
 }else if(b.goal){b.x=mix(b.x,b.goal[0],1-Math.exp(-dt*6));b.y=mix(b.y,b.goal[1],1-Math.exp(-dt*6));b.vx=b.vy=0;if(Math.hypot(b.x-b.goal[0],b.y-b.goal[1])<.5)b.goal=null}
 else if(b.home){const h=b.home(),s=still.matches?0:1,x=h[0]+Math.sin(T*.5+b.ph)*9*s,y=h[1]+Math.sin(T*.7+b.ph*2)*8*s;b.vx=(x-b.x)*3.2;b.vy=(y-b.y)*3.2;b.x+=b.vx*dt;b.y+=b.vy*dt}
 else{b.x+=b.vx*dt;b.y+=b.vy*dt;const f=Math.exp(-dt*3.6);b.vx*=f;b.vy*=f;if(Math.hypot(b.vx,b.vy)<3)b.vx=b.vy=0;walls(b)}
 const up=(held?95:here===b?40:0)+(b.lay||0)*9+(b.back?60:0);b.z=mix(b.z,up,1-Math.exp(-dt*9));b.s=mix(b.s,b.ts,1-Math.exp(-dt*8))
 const calm=still.matches||here===b&&!held?0:1,sx=Math.sin(T*.6+b.ph)*.055*calm,sy=Math.sin(T*.47+b.ph*1.7)*.12*calm-calm*clamp(b.x/W*.5,-.22,.22)
 const lx=here===b&&!held&&!still.matches?clamp((mouse[0]-W/2-b.x)/b.w*.34,-.3,.3):0,ly=here===b&&!held&&!still.matches?clamp((mouse[1]-H/2-b.y)/b.h*.3,-.26,.26):0
 tilt(b,dt,b.tx+sx-ly+clamp(-b.vy*.00042,-.55,.55)*!b.home,b.ty+sy+lx+clamp(b.vx*.00042,-.6,.6)*!b.home,clamp(b.vx*.00006,-.08,.08)*!b.home)
 b.M=mul(mul(move(b.x,b.y,b.z),turn(b.rx,b.ry,b.rz)),grow(b.s));b.el.style.transform=css(b.M,b.w,b.h);b.el.classList.toggle('over',Math.cos(b.ry)<0)
}
/* a spring that swings a little past its goal */
function tilt(b,dt,x,y,z){
 if(still.matches){b.rx=b.tx;b.ry=b===card?0:b.ty;return}
 for(let i=0;i<2;i++){const h=dt/2;b.wx+=((x-b.rx)*110-b.wx*13)*h;b.wy+=((y-b.ry)*110-b.wy*13)*h;b.rx+=b.wx*h;b.ry+=b.wy*h}
 b.rz=mix(b.rz,z,1-Math.exp(-dt*7))
}
/* Soft walls at the edge of the page. The health timer is never covered: what comes near it is pushed away. */
function walls(b){
 const w=b.w*b.s/2,h=b.h*b.s/2,x0=-W/2+Math.min(w,W/2)*.35,x1=W/2-Math.min(w,W/2)*.35,y0=-H/2+Math.min(h,H*.45),y1=H/2-bottom()-Math.min(h*1.04+10,H*.45)
 if(b.x<x0){b.x=x0;b.vx=Math.abs(b.vx)*.45}if(b.x>x1){b.x=x1;b.vx=-Math.abs(b.vx)*.45}if(b.y<y0){b.y=y0;b.vy=Math.abs(b.vy)*.45}if(b.y>Math.max(y0,y1)){b.y=Math.max(y0,y1);b.vy=-Math.abs(b.vy)*.45}
}
function away(b){
 if(b===card&&grab?.b===b||b.slot||!b.M)return
 for(const r of pillbox()){
  const w=b.w*b.s/2+14,h=b.h*b.s/2+14,k=b===card?1:1/(1-b.z/D),x=b.x*k+W/2,y=b.y*k+H/2;if(x+w<r.left||x-w>r.right||y+h<r.top||y-h>r.bottom)continue
  const down=r.bottom+h-y,up=y-(r.top-h),left=x-(r.left-w);if(r.top<H/2){if(down<=left||r.left-w*2<0)b.y+=down*.3;else b.x-=left*.3}else b.y-=up*.3
  b.vx*=.6;b.vy*=.6;if(b.goal)b.goal=null
 }
}

/* ---- drawing ---- */
function outline(w,h,r,cut){
 const o=[],n=cut?1:6;for(const [cx,cy,a] of [[w/2-r,-h/2+r,-1.5708],[w/2-r,h/2-r,0],[-w/2+r,h/2-r,1.5708],[-w/2+r,-h/2+r,3.1416]])for(let i=0;i<=n;i++){const t=a+1.5708*i/n;o.push([cx+Math.cos(t)*r,cy+Math.sin(t)*r])}
 return o
}
let V=[]
const quad=(a,b,c,d,q)=>{for(const p of [a,b,c,b,d,c])V.push(p[0],p[1],p[2],q[0],q[1],q[2],p[3]??0)}
function flush(mode){if(!V.length)return;gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(V),gl.STREAM_DRAW);gl.drawArrays(mode??gl.TRIANGLES,0,V.length/7);V=[]}
/* The frame: a thin bright front edge and dark sides with a line of light in them */
function solid(b,com,deep,rim,only){
 const star=!!noct.map,r=only?parseFloat(getComputedStyle(b.el).borderTopLeftRadius)||2:star?12:14,o=outline(b.w+rim*2,b.h+rim*2,Math.min(r,b.h/3),star&&!only),i=outline(b.w-2,b.h-2,Math.max(1,Math.min(r,b.h/3)-rim),star&&!only),n=o.length;let run=0
 for(let k=0;k<n;k++){
  const p=o[k],q=o[(k+1)%n],l=Math.hypot(q[0]-p[0],q[1]-p[1]),nx=(q[1]-p[1])/(l||1),ny=-(q[0]-p[0])/(l||1),a=run,c=run+l;run=c
  // only sides that face the eye
  const w0=[0,1,2].map(j=>b.M[j]*(p[0]+q[0])/2+b.M[4+j]*(p[1]+q[1])/2-b.M[8+j]*deep/2+b.M[12+j]),N=[0,1,2].map(j=>b.M[j]*nx+b.M[4+j]*ny),see=-w0[0]*N[0]-w0[1]*N[1]+(D-w0[2])*N[2]>0
  if(see){const lit=.55+.45*Math.max(0,-ny);for(const [z0,z1,q0] of [[0,.14,[1.15,.85,1]],[.14,.55,[lit,.16,.96]],[.55,.66,[1,.7,1]],[.66,1,[lit*.8,.12,.96]]])quad([p[0],p[1],-deep*z0,a],[q[0],q[1],-deep*z0,c],[p[0],p[1],-deep*z1,a],[q[0],q[1],-deep*z1,c],q0)}
  if(!only){const p2=i[k],q2=i[(k+1)%n],m=(a,b,t)=>[mix(a[0],b[0],t),mix(a[1],b[1],t)],p1=m(p,p2,.2),q1=m(q,q2,.2);quad([p1[0],p1[1],.5,a],[q1[0],q1[1],.5,c],[p2[0],p2[1],.5,a],[q2[0],q2[1],.5,c],[.55,.13,.9]);quad([p[0],p[1],.6,a],[q[0],q[1],.6,c],[p1[0],p1[1],.6,a],[q1[0],q1[1],.6,c],[1.15,.85,1])}
 }
 if(!only){const x=b.w/2+rim+7,y=b.h/2+rim+7,l=Math.min(34,b.h*.2),t=2.6;for(const s of [-1,1])for(const v of [-1,1]){quad([s*x,v*y,8,0],[s*(x-l),v*y,8,0],[s*x,v*(y-t),8,0],[s*(x-l),v*(y-t),8,0],[1.25,.8,1]);quad([s*x,v*y,8,0],[s*(x-t),v*y,8,0],[s*x,v*(y-l),8,0],[s*(x-t),v*(y-l),8,0],[1.25,.8,1])}}
 use(P.solid,com);flush()
}
function draw(){
 const k=cv.width/W,rgb=noct.color.split(',').map(v=>+v/255),fine={low:[40,30],medium:[56,42],high:[80,60],ultra:[128,96]}[noct.quality]||[80,60]
 gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.viewport(0,0,cv.width,cv.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.depthFunc(gl.LEQUAL)
 const base={R:[W,H],A:rgb,T,PIC:0,BG:1,MAP:2},li=[clamp((mouse[0]/W-.5)*.9,-.45,.45),clamp((mouse[1]/H-.5)*.7-.35,-.7,.1),.86],ln=Math.hypot(...li);li.forEach((v,i)=>li[i]=v/ln)
 const quadAt=(w,h,z)=>{quad([-w/2,-h/2,z],[w/2,-h/2,z],[-w/2,h/2,z],[w/2,h/2,z],[0,0,0])}
 if(card){
  gl.disable(gl.DEPTH_TEST);const com={...base,M:card.M,O:1};quadAt(card.w+300,card.h+300,0);use(P.glow,{...com,Z:[card.w,card.h],HOLE:1,O:.8});flush();solid(card,com,24,0,true)
 }
 const list=bodies.filter(b=>b.M&&b.O>.01).sort((a,b)=>(a.slot?-1:a.lay)-(b.slot?-1:b.lay))
 // threads of light to the place where they came from
 gl.disable(gl.DEPTH_TEST);const s=origin();for(const b of list)if(b.home&&!b.out&&b.K>.5){
  const a=[s[0],s[1]],e=[b.x,b.y],dx=e[0]-a[0],dy=e[1]-a[1],l=Math.hypot(dx,dy)||1,n=24,c=[a[0]+dx*.5-dy*.18,a[1]+dy*.5+dx*.18],pt=t=>[mix(mix(a[0],c[0],t),mix(c[0],e[0],t),t),mix(mix(a[1],c[1],t),mix(c[1],e[1],t),t)]
  for(let i=0;i<=n;i++){const p=pt(i/n),q=pt(i/n+.01),ax=q[0]-p[0],ay=q[1]-p[1],m=Math.hypot(ax,ay)||1;for(const d of [-1,1])V.push(p[0]-ay/m*2.4*d,p[1]+ax/m*2.4*d,-40,d,0,0,i/n)}
  use(P.rope,{...base,M:move(0,0,0),O:.55*clamp(b.K*2-1,0,1)});flush(gl.TRIANGLE_STRIP)
 }
 gl.enable(gl.DEPTH_TEST);gl.depthMask(true)
 for(const b of list){
  gl.clear(gl.DEPTH_BUFFER_BIT)
  const own=!b.slot,full=clamp(b.K*2.2-1.2,0,1)*b.O,com={...base,M:b.M,O:b.O,LI:li,Z:[b.w,b.h],S:b.from,K:b.K,F:b.F*b.F*(3-2*b.F),L:b.L*b.L*(3-2*b.L),POP:b.pop*Math.min(1.5,Math.sqrt(b.w*b.h)/260),CUT:b.cut,NX:fine[0],NY:fine[1],LAG:own&&!b.home&&!still.matches?[clamp(b.vx*.014,-15,15),clamp(b.vy*.014,-15,15),0]:[0,0,0],SW:b.ry*2+b.rx}
  if(own){
   if(!b.home||b===here){gl.depthMask(false);quadAt(b.w+300,b.h+300,-30);use(P.glow,{...com,O:full*(b===here||grab?.b===b?.95:.5),HOLE:0});flush();gl.depthMask(true)}
   const thick=16+com.POP*.46*com.L;if(full>.01){solid(b,{...com,O:full},thick,7);if(!b.note)note(b);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,b.note);quadAt(b.w+8,b.h+8,-thick);use(P.back,{...com,O:full});flush()}
  }
  for(const [i,t] of [[0,b.pic],[1,b.bg||b.pic],[2,b.map]]){gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t||blank)}
  use(P.tile,{...com,LAY:0});gl.drawArraysInstanced(gl.TRIANGLES,0,6,fine[0]*fine[1])
  if(b.front&&b.L>0){use(P.tile,{...com,LAY:1});gl.drawArraysInstanced(gl.TRIANGLES,0,6,fine[0]*fine[1])}
 }
}

/* ---- the loop: only while there is something to show ---- */
function wake(){if(!running){running=true;last=0;requestAnimationFrame(loop)}}
let due=0,low=H*.8
function loop(t){
 hold();const busy=grab||bodies.length||card
 if(!busy){running=false;B.classList.remove('spaced','floating');if(gl){gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)}return}
 requestAnimationFrame(loop);if(document.hidden){last=0;return}
 const cap=grab?0:performance.now()-seen>9000&&!bodies.some(b=>b.K<1||b.L>0&&b.L<1)?30:60;if(cap){if(t<due-1.5)return;due=Math.max(due+1000/cap,t-1000/cap)}
 {const e=$('#say'),t=e?.offsetHeight?e.offsetTop:H-bottom();low=clamp(t,H*.62,H-bottom()-20)}
 const dt=clamp(last?(t-last)/1000:.016,.001,.04);last=t;T+=dt*(still.matches?0:1);B.classList.toggle('spaced',!ghosted());B.classList.toggle('floating',bodies.some(b=>b.home&&!b.out))
 if(card)step(card,dt);if(!plain())slots();else{uncover();for(const b of bodies)if(b.slot)b.lost=true,b.slot=null,leave(b)}
 for(const b of bodies)if(!b.gone)step(b,dt);for(const b of bodies)if(!b.gone&&b.el)away(b);if(card)away(card)
 bodies=bodies.filter(b=>!b.gone);box.hidden=ghosted()
 if(gl){const hide=ghosted()||plain()||!!$('.holo.fullscreen:not([hidden])');cv.hidden=hide;box.classList.toggle('plain',plain());if(!hide&&Object.values(P).every(ready))draw()}
}

/* ---- what comes from the program ---- */
function gallery(rows){
 // The older ones that nobody touched make room
 for(const b of bodies)if(b.el&&!b.pinned&&b.group!==now)leave(b)
 const room=Math.max(0,MOST-bodies.filter(b=>b.pinned&&!b.out).length);rows=rows.slice(0,phone.matches?0:room)
 rows.forEach((r,i)=>{
  const b=body({title:r.title,by:r.by||'',area:clamp((card&&!card.free?card.left:W*.62)*(H-bottom())*.036,16000,56000),pop:40,group:now});b.home=()=>{const all=bodies.filter(x=>x.home&&!x.out&&x.group===b.group),n=Math.max(3,all.length),i=all.indexOf(b)
   // around the planet or the core, in the part of the page that the card leaves free
   const right=card&&!card.free?card.left:W*.62,cx=right/2-W/2,cy=(84+low)/2-H/2,rx=Math.max(60,right/2-b.w*.5-62),ry=Math.max(60,(low-84)/2-b.h*.5-22),a=-1.9+i/n*TAU+T*.018;return [cx+Math.cos(a)*rx,cy+Math.sin(a)*ry]}
  b.src='data:image/jpeg;base64,'+r.data;b.K=still.matches?1:0;bodies.push(b);const h=b.home();b.x=h[0];b.y=h[1];element(b);b.el.addEventListener('focus',()=>{here=b;wake()});b.el.addEventListener('blur',()=>{if(here===b)here=null})
  const img=new Image();img.onload=()=>{b.iw=img.naturalWidth;b.ih=img.naturalHeight;fit(b)};img.src=b.src;if(gl)load(b,b.src);if(r.map)relief(b,r)
 });wake()
}
function hear(kind,data){
 if(kind==='visualizer'){open();if(!data){depths=[];for(const b of bodies)if(!b.pinned)leave(b)}else if(data.mode!=='stream'&&data.id!==now){now=data.id;depths=[];for(const b of bodies)if(!b.pinned&&!b.slot)leave(b)}wake()}
 else if(kind==='visualizer_size'){hold();wake()}
 else if(kind==='space'){
  if(data?.clear){for(const b of bodies)if(!b.slot)leave(b);tidy.hidden=true;wake();return}
  if(!data||data.id!==now)return
  if(data.depth){depths[data.n]=data.depth;const b=bodies.find(b=>b.n===data.n&&(b.slot||b.taken));if(b)relief(b,data.depth)}
  if(data.pictures&&$('#visualizer')&&!$('#visualizer').hidden)gallery(data.pictures)
  wake()
 }
}
function start(){
 box=document.createElement('div');box.id='loose';B.append(box);tidy=document.createElement('button');tidy.type='button';tidy.id='tidy';tidy.hidden=true;tidy.onclick=()=>{for(const b of bodies)if(b.pinned)leave(b);tidy.hidden=true;wake()};B.append(tidy)
 const old=noct.hear;noct.hear=(k,d)=>{old(k,d);try{hear(k,d)}catch(e){console.warn('space',e)}}
 addEventListener('pointermove',drag,{passive:false});addEventListener('pointerup',drop);addEventListener('pointercancel',drop);addEventListener('resize',()=>{size();for(const b of bodies)if(b.el&&!b.home)walls(b);wake()})
 // The card itself: everything on it that is not a button or a link moves it. Its picture comes out of it.
 for(const id of ['#visualizer','#stream'])$(id).addEventListener('pointerdown',e=>{
  if(!card||card.el!==e.currentTarget||e.button||e.target.closest('button,a,input,select,textarea,video,audio,summary'))return
  const r=e.target.closest('.holoBody');if(r&&e.offsetX>r.clientWidth&&e.target===r)return            // the scroll bar
  const slot=e.target.closest('.holoPic,.canvasBox'),b=slot&&bodies.find(b=>b.slot===slot);if(b&&!plain()&&pull(e,b))return
  if(e.pointerType==='touch'&&!e.target.closest('.holoBar'))return                                       // a finger scrolls the text
  take(e,card)
 })
 new MutationObserver(wake).observe(B,{attributes:true,attributeFilter:['data-holo','class']})
}
start()
return {hear,get bodies(){return bodies},get card(){return card},get dead(){return dead},get gl(){return gl},origin}
})()
