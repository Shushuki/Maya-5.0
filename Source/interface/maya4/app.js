if(document.body){
/* One public display slot. Only the caller supplies data. */
(() => {
  "use strict";
  const types = new Map([
    ["follow", ["New follower","M16 27 5 16C-2 6 11 1 16 10 21 1 34 6 27 16Z"]],
    ["follower_goal", ["Follower goal","M18 11a5 5 0 1 1-10 0 5 5 0 1 1 10 0M3 26c0-11 20-11 20 0M25 10v8M21 14h8"]],
    ["subscriber_goal", ["Subscriber goal","M16 3l4 8 9 1-6.5 6.5L24 28l-8-4-8 4 1.5-9.5L3 12l9-1Z"]],
    ["stream_goal", ["Stream goal","M7 28V5c6-5 11 5 19 0v14c-8 5-13-5-19 0"]]
  ]);
  function node(parent,cls,tag="div",attrs=null) {
    const el=attrs ? document.createElementNS("http://www.w3.org/2000/svg",tag) : document.createElement(tag);
    if(cls) el.setAttribute("class",cls);
    if(attrs) for(const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
    parent.appendChild(el);
    return el;
  }
  const root=node(document.body,"");
  root.id="maya5-public";
  root.hidden=true;
  const panel=node(root,"m5panel");
  const wave=node(panel,"m5wave","svg",{viewBox:"0 0 500 40",preserveAspectRatio:"none","aria-hidden":true});
  for(let i=0;i<17;i++){
    node(wave,"","path",{d:"M0 42 Q130 "+(50-i*2)+" 240 33 T500 "+(2+i*2),
      opacity:i===8?.55:.14,"stroke-width":.8});
  }
  const badge=node(panel,"m5badge");
  const icon=node(node(badge,"","svg",{viewBox:"0 0 32 32","aria-hidden":true}),"","path",{});
  const info=node(panel,"m5info");
  const head=node(info,"m5head");
  const category=node(head,"","span");
  const mark=node(head,"m5test","span");
  mark.textContent="TEST";
  const count=node(head,"m5count","span");
  const title=node(info,"m5title","bdi");
  const track=node(info,"m5track");
  const bar=node(track,"m5bar");
  const clean=value=>{
    if(typeof value!=="string") return "";
    const chars=Array.from(value.slice(0,512).replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g," ").trim());
    return chars.length>120 ? chars.slice(0,119).join("")+"…" : chars.join("");
  };
  const valid=n=>Number.isInteger(n)&&n>=0&&n<=9999999;
  let pending=null, timer=0, last=-Infinity;
  function render(){
    const data=pending;
    pending=null;
    timer=0;
    last=performance.now();
    const [label,path]=types.get(data.kind);
    const goal=data.kind!=="follow";
    icon.setAttribute("d",path);
    category.textContent=label;
    mark.hidden=!data.test;
    title.textContent=data.text;
    title.style.fontSize=data.text.length>42?"1.24em":data.text.length>24?"1.55em":"2em";
    track.hidden=count.hidden=!goal;
    count.textContent=goal ? data.current+" / "+data.target : "";
    bar.style.width=goal?Math.min(100,100*data.current/data.target)+"%":"0%";
    root.hidden=false;
    root.getBoundingClientRect();
    root.classList.add("visible");
  }
  function show(d){
    if(!d || !types.has(d.kind)) return false;
    const goal=d.kind!=="follow";
    if(goal&&(!valid(d.current)||!valid(d.target)||!d.target)) return false;
    const text=goal?(clean(d.label)||({follower_goal:"Followers", subscriber_goal:"Subscribers",stream_goal:"Stream progress"})[d.kind]):clean(d.name);
    if(!text) return false;
    pending={kind:d.kind,text,current:d.current,target:d.target,test:d.test===true};
    const wait=1800-(performance.now()-last);
    if(!timer){
      if(wait>0) timer=setTimeout(render,wait);
      else render();
    }
    return true;
  }
  function clear(){
    clearTimeout(timer);
    pending=null;
    timer=0;
    root.hidden=true;
    root.classList.remove("visible");
    title.textContent=count.textContent="";
    bar.style.width="0%";
  }
  window.MayaCards=Object.freeze({show,clear});
})();

}
// Built by Source/interface-src/maya4/build.py. Do not edit here.
'use strict';const M={};
M['gl.js']=(()=>{
// The few WebGL 2 helpers that the lines need. No library.
function context(canvas){
 const gl=canvas.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:false,depth:false,stencil:false,powerPreference:'high-performance',preserveDrawingBuffer:false})
 if(!gl)return null
 gl.getExtension('EXT_color_buffer_float');gl.getExtension('EXT_color_buffer_half_float');gl.getExtension('OES_texture_float_linear')
 return gl
}
function program(gl,vs,fs,defs=''){
 const p=gl.createProgram(),head='#version 300 es\nprecision highp float;precision highp int;precision highp sampler2D;precision highp sampler2DShadow;\n'+defs
 for(const[t,s]of[[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
  const o=gl.createShader(t);gl.shaderSource(o,head+s);gl.compileShader(o)
  if(!gl.getShaderParameter(o,gl.COMPILE_STATUS)&&!gl.isContextLost()){const log=gl.getShaderInfoLog(o),n=+(/0:(\d+)/.exec(log)||[])[1];throw Error(log+'\n'+(head+s).split('\n').slice(Math.max(0,n-3),n+2).join('\n'))}
  gl.attachShader(p,o);gl.deleteShader(o)
 }
 gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS)&&!gl.isContextLost())throw Error(gl.getProgramInfoLog(p))
 const u={},n=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS)
 for(let i=0;i<n;i++){const a=gl.getActiveUniform(p,i),k=a.name.replace('[0]','');u[k]={at:gl.getUniformLocation(p,a.name),type:a.type}}
 return{p,u}
}
/** Sets every uniform of the program that has a value in one of the given objects. */
function feed(gl,pr,...sets){
 let unit=0
 for(const k in pr.u){
  let v;for(let i=sets.length-1;i>=0;i--)if(k in sets[i]){v=sets[i][k];break}
  const{at,type}=pr.u[k]
  if(v===undefined){if(type===gl.SAMPLER_2D||type===gl.SAMPLER_2D_SHADOW)throw Error('no texture '+k);continue}
  if(type===gl.FLOAT)v.length?gl.uniform1fv(at,v):gl.uniform1f(at,v)
  else if(type===gl.INT||type===gl.BOOL)gl.uniform1i(at,v)
  else if(type===gl.FLOAT_VEC2)gl.uniform2fv(at,v)
  else if(type===gl.FLOAT_VEC3)gl.uniform3fv(at,v)
  else if(type===gl.FLOAT_VEC4)gl.uniform4fv(at,v)
  else if(type===gl.FLOAT_MAT4)gl.uniformMatrix4fv(at,false,v)
  else if(type===gl.SAMPLER_2D||type===gl.SAMPLER_2D_SHADOW){gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,v);gl.uniform1i(at,unit++)}
 }
}

return{context,feed,program}})();
M['aura.js']=(()=>{
// Maya's presence: a few calm lines of light. No face, no figure. They move with her voice and change a little with what she does and how she feels.
// The interface uses only this file:  set('listening')  feel('amused',.8)  speak({clock,level,end})  hush()  start()  sleep()  wake()  end()
const {context,program,feed}=M['gl.js'];
const clamp=(x,a,b)=>x<a?a:x>b?b:x,ease=x=>(x=clamp(x,0,1),x*x*(3-2*x))
const PRESETS={low:{lines:18,scale:.75,fps:24,glow:0},gaming:{lines:12,scale:.6,fps:20,glow:0},balanced:{lines:34,scale:1,fps:30,glow:1},high:{lines:52,scale:1,fps:60,glow:1}}
/* amp: height of the waves, speed, spread: distance between the lines, weave: how much they cross, run: light that travels along them */
const REST={amp:.42,speed:.30,spread:.85,weave:.12,run:.12,cyan:.12,amber:0,glow:.80,tilt:0,bend:0}
const STATES={idle:{},listening:{amp:.20,spread:.50,cyan:.95,glow:1,speed:.45},thinking:{amp:.40,weave:.85,speed:.62,run:.5,glow:.95},speaking:{amp:.34,speed:.48,glow:1},researching:{amp:.30,weave:.45,speed:.70,run:1,cyan:.6,glow:1},executing:{amp:.24,spread:.6,run:.85,speed:.55,glow:1},error:{amp:.24,amber:.9,speed:.24,glow:.92},interrupted:{amp:.07,spread:.42,cyan:.6,glow:.95}}
const MOODS={neutral:{},smile:{bend:.10,glow:.06},sarcastic:{tilt:.085,weave:.12},amused:{amp:.20,bend:.13,speed:.16,glow:.08},curious:{bend:.05,spread:.25,cyan:.25,tilt:-.05},annoyed:{amp:-.16,spread:-.35,weave:.30},surprised:{spread:.75,amp:.16,glow:.12},competitive:{amp:.22,speed:.24,run:.35,glow:.12},serious:{amp:-.16,weave:-.10,run:-.10,speed:-.10,glow:-.08},bored:{amp:-.20,bend:-.10,speed:-.15,glow:-.16},empathetic:{amp:-.08,speed:-.10,glow:-.05,bend:.05}}
const VS=`in float dummy;uniform vec2 res,mid;uniform float wide,tall,n,seg,ph,ph2,amp,spread,weave,tilt,bend,level,form,thick;out float side,u0,l0,env0;
float at(float u,float l){float x=u*2.-1.,e=exp(-x*x*3.4)*(1.-pow(abs(x),6.)),a=amp*(1.+.85*level);
 float y=sin(x*2.9+ph+l*1.7)*.55+sin(x*5.1-ph*.72+l*2.9)*.30+sin(x*1.6+ph*.41-l*2.2)*.35;
 y=y*a+(l-.5)*spread*.52*(.62+.38*sin(x*2.2+ph2+1.))+weave*.20*sin(x*6.8+ph*1.25+l*6.283)+level*.09*sin(x*8.5-ph*1.3+l*3.4);
 return y*e*tall+(tilt*x+bend*(x*x*2.2-.35))*tall*exp(-x*x*1.2);}
void main(){int q=gl_VertexID;float s=float(q>>1),g=float(q&1)*2.-1.,l=n<2.?.5:float(gl_InstanceID)/(n-1.);float u=.5+(s/seg-.5)*form;
 vec2 p=vec2((u*2.-1.)*wide,at(u,l)),d=vec2((u+.004)*2.*wide-wide,at(u+.004,l))-p;d=normalize(d);p+=vec2(-d.y,d.x)*g*thick;
 side=g;u0=u;l0=l;env0=smoothstep(.0,.30,u)*smoothstep(1.,.70,u);vec2 c=(mid*res+p)/res*2.-1.;gl_Position=vec4(c,0,1);}`
const FS=`in float side,u0,l0,env0;uniform float n,cyan,amber,glow,run,ph2,soft,light,level;out vec4 o;
void main(){float d=abs(side),a=soft>.5?exp(-d*d*4.2)*(1.-d):smoothstep(1.,.15,d);
 vec3 lav=vec3(.678,.549,1.),vio=vec3(.525,.365,1.),cy=vec3(.388,.910,1.),pe=vec3(.918,.918,1.);
 vec3 c=mix(vio,lav,smoothstep(.0,.75,l0+.25*sin(u0*5.+ph2)));c=mix(c,cy,clamp(smoothstep(.45,1.,u0)*smoothstep(.2,1.,l0)*.75+cyan*.72,0.,1.));
 float core=exp(-pow((l0-.5)/.20,2.));c=mix(c,pe,core*(.40+.2*level));
 float w=pow(.5+.5*sin(u0*9.-ph2*3.+l0*6.),5.);c=mix(c,vec3(1.,.76,.48),amber);
 float k=(.20+.55*core+run*w*.55)*glow*env0*light*(soft>.5?.046:.43)*sqrt(40./max(n,8.));o=vec4(c*a*k,a*k*.75);}`
class Aura{
 constructor(canvas,{preset='balanced',follow=true}={}){
  this.canvas=canvas;this.v={...REST};this.dv={};this.state='idle';this.mood='neutral';this.force=0;this.ear={};this.stage={name:'awake',t:0};this.t=0;this.ph=2;this.ph2=0;this.level=0;this.form=1;this.light=1;this.mid=[.5,.5];this.size=[600,150];this.to={mid:[.5,.5],size:[600,150]};this.many=1;this.cap=0;this.frames=[];this.cpu=0;this.fps=0;this.due=0
  this.gl=context(canvas);if(!this.gl)throw Error('This window has no WebGL 2.');this.make();this.preset(preset);this.loop=this.loop.bind(this)
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();this.lost=true});canvas.addEventListener('webglcontextrestored',()=>{this.make();this.lost=false})
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)this.kick()})
 }
 make(){this.pr=program(this.gl,VS.replace('in float dummy;',''),FS);this.none=this.gl.createVertexArray()}
 set(s){if(!STATES[s]||s===this.state)return;if(this.state==='speaking')this.words=null;this.state=s}
 feel(m,f=1){if(MOODS[m]){this.mood=m;this.force=clamp(f,0,1)}}
 speak({clock,level,end=1e9}){this.words={clock,level,end};this.set('speaking')}
 hush(next='listening'){this.words=null;this.set('interrupted');this.after={at:this.t+.75,state:next}}
 done(){this.happy=this.t} fail(){this.set('error');this.after={at:this.t+2.1,state:'idle'}}
 on(k,f){this.ear[k]=f;return this}
 start(){this.stage={name:'start',t:0};this.kick()} sleep(){if(!['sleep','end'].includes(this.stage.name))this.stage={name:'sleep',t:0}} end(){if(this.stage.name!=='end')this.stage={name:'end',t:0}}
 wake(){if(this.stage.name==='sleep')this.stage={name:'wake',t:0,form:this.form,light:this.light};else if(this.stage.name==='end')this.start();this.kick()}
 skip(){if(['start','wake'].includes(this.stage.name)){this.stage={name:'awake',t:0};this.ear.ready?.()}}
 get asleep(){return this.stage.name==='sleep'&&this.stage.t>3||this.stage.name==='end'&&this.stage.t>3}
 preset(n){this.presetName=n;this.q=PRESETS[n]} density(x){this.many=x} limit(f){this.cap=f} calm(on){this.still=on}
 /** mid: 0..1 from the left and from the bottom. size: half width and height in pixels. */
 place(mid,size,now){this.to={mid,size};if(now){this.mid=[...mid];this.size=[...size]}}
 /* follows softly and never trembles, at any frame rate */
 go(k,x,rate,dt){const y=this.v[k]-x,v=this.dv[k]||0,q=(v+rate*y)*dt,e=Math.exp(-rate*dt);this.dv[k]=(v-rate*q)*e;this.v[k]=x+(y+q)*e}
 step(dt){
  const t=this.t+=dt;if(this.after&&t>=this.after.at){const a=this.after;this.after=null;if(this.state==='interrupted'||this.state==='error')this.set(a.state)}
  const S=STATES[this.state],M=MOODS[this.mood],hp=this.happy!=null?Math.max(0,1-(t-this.happy)/1.6):0
  for(const k in REST){let x=(S[k]??REST[k])+(M[k]||0)*this.force;if(k==='glow')x+=hp*.12+(this.beast?.12:0);if(k==='bend')x+=hp*.10;if(k==='run'&&this.beast)x+=.35;if(k==='speed'){x=Math.max(.06,x+(this.beast?.08:0));if(this.still)x*=.35}if(k==='amp'){x=Math.max(.05,x);if(this.hushed)x*=.6}if(k==='spread')x=Math.max(.2,x);if(k==='run'||k==='weave')x=Math.max(0,x);this.go(k,x,this.state==='interrupted'&&k==='amp'?9:3.4,dt)}
  let lv=0;const w=this.words;if(w){const c=w.clock();lv=typeof w.level==='function'?w.level():w.level?.[clamp(Math.floor(c*50),0,w.level.length-1)]||0;if(c>w.end){this.words=null;this.ear.said?.()}}
  this.level+=(lv*(this.still?.5:1)-this.level)*(1-Math.exp(-dt*(this.state==='interrupted'?7:lv>this.level?3.4:1.6)));this.ph+=this.v.speed*dt*2.1;this.ph2+=this.v.speed*dt*1.3+dt*.12
  const s=this.stage;s.t+=dt;if(s.name==='awake'){this.form=1;this.light=1}
  if(s.name==='start'){this.form=.02+.98*ease((s.t-.25)/2.1);this.light=ease((s.t-.1)/1.3);if(!s.said&&s.t>1.9){s.said=true;this.ear.ready?.()}if(s.t>2.5)this.stage={name:'awake',t:0}}
  if(s.name==='sleep'){const u=ease(s.t/2.6);this.form=1-.66*u;this.light=1-.74*u;this.v.amp*=1-Math.min(.9,u)*dt*4}
  if(s.name==='wake'){const u=ease(s.t/1.5);this.form=s.form+(1-s.form)*u;this.light=s.light+(1-s.light)*u;if(s.t>1.6){this.stage={name:'awake',t:0};this.ear.ready?.()}}
  if(s.name==='end'){this.form=1-.98*ease((s.t-.2)/1.9);this.light=1-ease((s.t-1.2)/1.5)}
 }
 draw(){
  if(this.lost)return;const gl=this.gl,c=this.canvas,d=Math.min(devicePixelRatio||1,2)*this.q.scale,W=Math.max(8,Math.round(c.clientWidth*d)),H=Math.max(8,Math.round(c.clientHeight*d));if(c.width!==W||c.height!==H){c.width=W;c.height=H}
  const v=this.v,n=Math.max(5,Math.round(this.q.lines*(.25+.75*this.many))),U={res:[W,H],mid:this.mid,wide:this.size[0]*d,tall:this.size[1]*d,n,seg:150,ph:this.ph,ph2:this.ph2,amp:v.amp,spread:v.spread,weave:v.weave,tilt:v.tilt,bend:v.bend,level:this.level,form:this.form,cyan:clamp(v.cyan,0,1),amber:clamp(v.amber,0,1),glow:v.glow,run:v.run,light:this.light}
  gl.viewport(0,0,W,H);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.useProgram(this.pr.p);gl.bindVertexArray(this.none)
  if(this.q.glow){gl.blendFunc(gl.ONE,gl.ONE);feed(gl,this.pr,U,{thick:Math.max(14,this.size[1]*.30)*d,soft:1});gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,302,n)}
  gl.blendFunc(gl.ONE,gl.ONE);feed(gl,this.pr,U,{thick:Math.max(1.0,1.25*d),soft:0});gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,302,n)
 }
 get rate(){return this.asleep?6:Math.min(this.cap||this.q.fps,this.q.fps)}
 kick(){if(!this.running){this.running=true;this.last=performance.now();this.due=0;requestAnimationFrame(this.loop)}}
 loop(now){
  if(document.hidden||this.hidden){this.running=false;return}requestAnimationFrame(this.loop);const gap=1000/this.rate;if(now-this.due<gap-1)return
  this.due=Math.max(this.due+gap,now-gap);const dt=clamp((now-this.last)/1000,0,.25),a=performance.now(),k=1-Math.exp(-dt*5);this.last=now;for(const i of[0,1]){this.mid[i]+=(this.to.mid[i]-this.mid[i])*k;this.size[i]+=(this.to.size[i]-this.size[i])*k}
  this.step(dt);this.draw();this.cpu+=(performance.now()-a-this.cpu)*.06;this.frames.push(now);while(now-this.frames[0]>1000)this.frames.shift();this.fps=this.frames.length
 }
 get stats(){return{fps:this.fps,cpu:this.cpu,size:[this.canvas.width,this.canvas.height]}}
}

return{Aura}})();
M['kit.js']=(()=>{
// Small building blocks for every page: elements, icons, and one store that all switches and sliders are bound to.
// A setting that appears in two places is the same key in the store, so both places always agree.
function h(tag,p,...kids){
 const[t,...cl]=tag.split('.'),e=document.createElement(t||'div');if(cl.length)e.className=cl.join(' ')
 if(p&&(typeof p!=='object'||p instanceof Node||Array.isArray(p))){kids.unshift(p);p=null}
 for(const k in p||{}){const v=p[k];if(k.startsWith('aria-')&&v!=null){e.setAttribute(k,String(v));continue}if(v==null||v===false)continue;if(k.startsWith('on'))e.addEventListener(k.slice(2),v);else if(k==='class')e.className+=' '+v;else if(k==='style')for(const s in v)s.startsWith('--')?e.style.setProperty(s,v[s]):e.style[s]=v[s];else if(k in e&&!k.includes('-')&&k!=='list'&&k!=='role')e[k]=v;else e.setAttribute(k,v===true?'':v)}
 for(const c of kids.flat(9))if(c!=null&&c!==false)e.append(c);return e}
const $=(s,r=document)=>r.querySelector(s),clear=e=>{e.replaceChildren();return e}
/* one line style for all icons, 24 by 24 */
const I={home:'M4 11 12 4l8 7M6 10v9h12v-9M10 19v-5h4v5',studio:'M12 12m-2 0a2 2 0 1 0 4 0 2 2 0 1 0-4 0M8 16a5.6 5.6 0 0 1 0-8M16 8a5.6 5.6 0 0 1 0 8M5.2 18.8a9.6 9.6 0 0 1 0-13.6M18.8 5.2a9.6 9.6 0 0 1 0 13.6',person:'M12 4c.8 4.5 3.500 7.200 8 8-4.500.8-7.200 3.500-8 8-.8-4.500-3.500-7.200-8-8 4.500-.8 7.200-3.500 8-8',
memory:'M5 6h.01M12 4.500h.01M18.500 9h.01M8 13.500h.01M15 15h.01M11 20h.01M5 6l7-1.500L18.500 9 15 15 8 13.500 5 6M8 13.500l3 6.500 4-5',vision:'M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6',tools:'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM17 14v6M14 17h6',settings:'M4 7h9M17 7h3M4 12h3M11 12h9M4 17h11M19 17h1M15 5v4M9 10v4M17 15v4',
mic:'M12 3.500a2.700 2.700 0 0 0-2.700 2.700v5a2.700 2.700 0 0 0 5.400 0v-5A2.700 2.700 0 0 0 12 3.500M6 11a6 6 0 0 0 12 0M12 17v3.500',micoff:'M9.300 9.300v1.900a2.700 2.700 0 0 0 4.300 2.200M14.700 11V6.200a2.700 2.700 0 0 0-5-1.400M6 11a6 6 0 0 0 9.500 4.900M18 11a6 6 0 0 1-.6 2.600M12 17v3.500M4 4l16 16',send:'M5 12h13M12.500 6l6 6-6 6',sound:'M4 9.500v5h3.500L12 18.500v-13L7.500 9.500zM15.500 9a4.200 4.200 0 0 1 0 6M18 6.500a8 8 0 0 1 0 11',mute:'M4 9.500v5h3.500L12 18.500v-13L7.500 9.500zM16 9.500l5 5M21 9.500l-5 5',stop:'M7 7h10v10H7z',
chat:'M4.500 5.500h15v10.500h-8L7 19.500V16H4.500z',bell:'M6 16.500V11a6 6 0 0 1 12 0v5.500l1.500 1.500h-15zM10 20.500h4',search:'M10.500 4.500a6 6 0 1 0 0 12 6 6 0 0 0 0-12M15 15l5 5',copy:'M8.500 8.500h11v11h-11zM15.500 8.500v-4h-11v11h4',expand:'M14 5h5v5M10 19H5v-5M19 5l-6 6M5 19l6-6',shrink:'M19 10h-5V5M5 14h5v5M14 10l6-6M10 14l-6 6',close:'M6 6l12 12M18 6L6 18',right:'M9.500 5.500 16 12l-6.500 6.500',down:'M5.500 9.500 12 16l6.500-6.500',plus:'M12 5v14M5 12h14',pin:'M9 4h6l-1 6 3 3H7l3-3zM12 13v7',trash:'M5 7h14M9.500 7V4.500h5V7M7 7l.8 12.500h8.400L17 7',edit:'M5 19l1-4L16.500 4.500l3 3L9 18z',play:'M8 5.500v13l10.500-6.500z',pause:'M8.500 6v12M15.500 6v12',
shield:'M12 3.500l7 2.500v5.500c0 4.500-3 7.500-7 9-4-1.500-7-4.500-7-9V6z',monitor:'M3.500 5h17v11h-17zM9 20h6M12 16v4',crop:'M7 3v14h14M3 7h14v14',app:'M4 5h16v14H4zM4 9h16M7 7h.01',game:'M7.500 8h9a4.500 4.500 0 0 1 4.400 5.400l-.6 2.900a2 2 0 0 1-3.500.9L15 15H9l-1.800 2.200a2 2 0 0 1-3.500-.9l-.6-2.900A4.500 4.500 0 0 1 7.500 8M8 10.500v3M6.500 12h3M15.500 11h.01M17.500 13h.01',music:'M9 17.500V6l10-2v11.500M9 17.500a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0M19 15.500a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0',bulb:'M9 17.500h6M10 20.500h4M12 3.500a6 6 0 0 0-3.500 10.900V17h7v-2.600A6 6 0 0 0 12 3.500',mail:'M3.500 6h17v12h-17zM3.500 7l8.500 6.500L20.500 7',calendar:'M4.500 6h15v13.500h-15zM4.500 10h15M8.500 3.500V7M15.500 3.500V7',globe:'M12 3.500a8.500 8.500 0 1 0 0 17 8.500 8.500 0 0 0 0-17M3.500 12h17M12 3.500c3 3 3 14 0 17M12 3.500c-3 3-3 14 0 17',
code:'M8.500 7.500 4 12l4.500 4.500M15.500 7.500 20 12l-4.500 4.500',folder:'M3.500 6h6l2 2.500h9V18.500h-17z',film:'M4 5h16v14H4zM8 5v14M16 5v14M4 9.500h4M4 14.500h4M16 9.500h4M16 14.500h4',heart:'M12 19.500S4 15 4 9.500A4 4 0 0 1 12 8a4 4 0 0 1 8 1.500C20 15 12 19.500 12 19.500',lock:'M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 0 1 7 0v3',download:'M12 4v11M7.500 11l4.500 4.500 4.500-4.500M5 19.500h14',upload:'M12 15.500V4.500M7.500 9 12 4.500 16.500 9M5 19.500h14',star:'M12 4l2.400 5 5.600.7-4.100 3.800 1.100 5.500L12 16.300 7 19l1.100-5.500L4 9.700 9.600 9z',clock:'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16M12 8v4.500l3 2',bolt:'M13 3.500 6 13.500h5l-1 7 7-10h-5z',moon:'M19.500 14A8 8 0 1 1 10 4.500a6.500 6.500 0 0 0 9.500 9.500',users:'M9 11.500a3.200 3.200 0 1 0 0-6.400 3.200 3.200 0 0 0 0 6.400M3.500 19c0-3 2.500-5 5.500-5s5.500 2 5.500 5M15.500 5.500a3 3 0 0 1 0 5.800M17 14.300c2 .6 3.500 2.300 3.500 4.700',
sliders:'M6 4v7M6 15v5M12 4v3M12 11v9M18 4v9M18 17v3M4 13h4M10 9h4M16 15h4',mini:'M3.500 5h17v14h-17zM12 12h6v4.500h-6z',warn:'M12 4.500 21 19.500H3zM12 10v4.500M12 17h.01',check:'M5 12.500l4.500 4.500L19 7.500',undo:'M8 5 4 9l4 4M4 9h10a5.500 5.500 0 0 1 0 11h-3',link:'M10 14l4-4M8.500 11 6 13.500a3.500 3.500 0 0 0 5 5l2.500-2.500M15.500 13 18 10.500a3.500 3.500 0 0 0-5-5L10.500 8',dots:'M6 12h.01M12 12h.01M18 12h.01',side:'M4 5h16v14H4zM9.500 5v14',flask:'M9.500 4h5M10.500 4v6L5 19h14l-5.500-9V4',ghost:'M6 20V10a6 6 0 0 1 12 0v10l-3-2-3 2-3-2zM10 10.500h.01M14 10.500h.01',cloud:'M7 18a4 4 0 0 1-.5-8A6 6 0 0 1 18 11a3.500 3.500 0 0 1-.5 7z',image:'M4 5h16v14H4zM8.500 10h.01M4 17l5-5 4 4 2.500-2.500L20 18',book:'M5 4.500h6.500a2 2 0 0 1 .5 1 2 2 0 0 1 .5-1H19V18h-6.500l-.5 1.500-.5-1.500H5zM12 5.500v14',key:'M8 11a4 4 0 1 0 0 .01M12 11h8.500v3.500M17 11v2.500',wand:'M5 19 15 9M17 4v3M15.500 5.500h3M19.500 9.500v2M18.500 10.500h2M9.500 4.500v2M8.500 5.500h2'}
const icon=(n,size=20)=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('width',size);s.setAttribute('height',size);s.setAttribute('aria-hidden','true');s.classList.add('ic');const p=document.createElementNS(s.namespaceURI,'path');p.setAttribute('d',I[n]||I.dots);s.append(p);return s}
/* ---- the store ---- */
const KEY='maya4';let kept={};try{kept=JSON.parse(localStorage.getItem(KEY))||{}}catch{}
const V={},subs={},keep=new Set
const store={
 init(def){for(const k in def){V[k]=def[k];if(!k.startsWith('_')){keep.add(k);if(k in kept&&typeof kept[k]===typeof def[k])V[k]=kept[k]}}},
 get:k=>V[k],
 set(k,v){if(V[k]===v)return;V[k]=v;if(keep.has(k)){kept[k]=v;clearTimeout(this.w);this.w=setTimeout(()=>{try{localStorage.setItem(KEY,JSON.stringify(kept))}catch{}},200)}for(const f of[...subs[k]||[]])f(v)},
 flip(k){this.set(k,!V[k])},
 on(k,f,now=true){(subs[k]||=new Set).add(f);if(now)f(V[k]);return()=>subs[k].delete(f)},
 reset(){kept={};try{localStorage.removeItem(KEY)}catch{}}}
/* A control that is on a page lives as long as the page. */
let bin=[];const bind=(k,f)=>{bin.push(store.on(k,f))},scope=f=>{for(const u of bin)u();bin=[];return f()}
let n=0;const uid=()=>'c'+ ++n
const btn=(label,o={})=>h('button.btn',{type:'button',class:o.class||'',onclick:o.on,title:o.tip,'aria-label':o.aria||(label?null:o.tip),disabled:o.disabled},o.icon&&icon(o.icon,o.size||18),label&&h('span',label))
const ibtn=(ic,tip,on,cls='')=>h('button.ib',{type:'button',class:cls,'data-tip':tip,'aria-label':tip,onclick:on},icon(ic))
function toggle(key,label,o={}){const b=h('button.sw',{type:'button',role:'switch','aria-label':label,onclick:()=>{if(o.ask&&!store.get(key)&&!o.ask())return;store.flip(key)}},h('i'));(o.free?((k,f)=>store.on(k,f)):bind)(key,v=>b.setAttribute('aria-checked',!!v));return b}
function slider(key,o={}){const{min=0,max=100,step=1,unit='',free,label}=o,out=h('output'),r=h('input',{type:'range',min,max,step,'aria-label':label,oninput:()=>{store.set(key,+r.value);o.live?.(+r.value)}});(free?((k,f)=>store.on(k,f)):bind)(key,v=>{r.value=v;r.style.setProperty('--p',(v-min)/(max-min)*100+'%');out.textContent=o.say?o.say(v):v+unit});return h('div.slide',r,out)}
function choice(key,opts,o={}){const s=h('div.seg',{role:'radiogroup','aria-label':o.label});for(const x of opts){const[v,t,ic]=Array.isArray(x)?x:[x,x];s.append(h('button',{type:'button',role:'radio','data-v':v,onclick:()=>{store.set(key,v);o.on?.(v)}},ic&&icon(ic,16),t))}(o.free?((k,f)=>store.on(k,f)):bind)(key,v=>{for(const b of s.children)b.setAttribute('aria-checked',b.dataset.v===String(v))});return s}
function pick(key,opts,label){const s=h('select',{'aria-label':label,onchange:()=>store.set(key,s.value)},opts.map(x=>{const[v,t]=Array.isArray(x)?x:[x,x];return h('option',{value:v},t)}));bind(key,v=>s.value=v);return h('div.pick',s,icon('down',14))}
const row=(label,desc,ctl,o={})=>h('div.row',{class:o.class||''},o.icon&&h('div.ric',icon(o.icon,18)),h('div.rt',h('b',label),desc&&h('small',desc)),ctl)
const card=(title,o={},...kids)=>h('section.card',{class:o.class||''},title&&h('header',h('h2',title),o.tag&&h('span.tag',{class:o.tagc||''},o.tag),o.right&&h('div.r',o.right)),o.sub&&h('p.sub',o.sub),...kids)
const page=(title,sub,...kids)=>h('div.pg',h('div.pgh',h('h1',title),sub&&h('p',sub)),...kids)
const box=h('div.toasts',{role:'status','aria-live':'polite'})
function toast(t,o={}){if(!box.isConnected)document.body.append(box);const e=h('div.toast',{class:o.kind||''},o.icon&&icon(o.icon,18),h('span',t),o.act&&btn(o.act[0],{class:'quiet small',on:()=>{o.act[1]();e.remove()}}));box.append(e);while(box.children.length>3)box.firstChild.remove();setTimeout(()=>{e.classList.add('bye');setTimeout(()=>e.remove(),350)},o.stay||4200)}
/** A window in front of everything. Returns the function that closes it. */
function dialog(title,body,acts=[],o={}){const was=document.activeElement,shut=()=>{o.closed?.();w.remove();removeEventListener('keydown',k,true);was?.focus?.()},w=h('div.veil',{onpointerdown:e=>{if(e.target===w)shut()}},h('div.dlg.glass',{role:'dialog','aria-modal':'true','aria-label':title,class:o.class||''},h('header',h('h2',title),ibtn('close','Close',()=>shut())),body,!!acts.length&&h('footer',acts.map(([t,c,f])=>btn(t,{class:c,on:()=>{if(f?.()!==false)shut()}})))));const k=e=>{if(e.key==='Escape'){e.stopPropagation();e.preventDefault();shut()}if(e.key==='Tab'){const f=[...w.querySelectorAll('button,input,select,textarea,[tabindex="0"]')].filter(x=>!x.disabled&&x.offsetParent);if(!f.length)return;const a=f[0],z=f.at(-1);if(e.shiftKey&&document.activeElement===a){e.preventDefault();z.focus()}else if(!e.shiftKey&&document.activeElement===z){e.preventDefault();a.focus()}}};addEventListener('keydown',k,true);document.body.append(w);(w.querySelector('[data-first]')||w.querySelector('input,textarea,footer .btn'))?.focus();return shut}
const time=(d=new Date)=>d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',hour12:false})

return{$,btn,card,choice,clear,dialog,h,ibtn,icon,page,row,scope,slider,store,time,toast,toggle}})();
M['rules.js']=(()=>{
// Shared rules for the three pages. No invented numbers, no HTML from text, no private lines.
const UNKNOWN = 'not known yet'

function asText(value, n = 400) {
  if (value === null || value === undefined) return ''
  return String(value).slice(0, n)
}

function isNum(value) {
  return typeof value === 'number' && Number.isFinite(value)
}

function knownText(value, n = 400) {
  const t = asText(value, n).trim()
  return t
}

function showNumber(value, format) {
  if (!isNum(value)) return UNKNOWN
  return format ? format(value) : String(value)
}

function levelOf(level) {
  const raw = asText(level).toLowerCase()
  return raw === 'green' || raw === 'yellow' || raw === 'red' ? raw : ''
}

function hasAction(actions, name) {
  return !!(actions && typeof actions[name] === 'function')
}

/** Moments the page may show. Private is never shown. While live, only public: true. */
function visibleMoments(moments, {streaming = false} = {}) {
  if (!Array.isArray(moments)) return []
  const out = []
  for (const m of moments) {
    if (!m || typeof m !== 'object') continue
    if (m.private === true) continue
    if (streaming && m.public !== true) continue
    out.push(m)
  }
  return out
}

function matchesFilter(moment, filter) {
  const needle = asText(filter).trim().toLowerCase()
  if (!needle) return true
  const hay = (asText(moment && moment.time) + ' ' + asText(moment && moment.text)).toLowerCase()
  return hay.indexOf(needle) !== -1
}

/** Free graphics memory, only when both used and total came from the program. */
function freeMemory(used, total) {
  if (!isNum(used) || !isNum(total)) return null
  return Math.round((total - used) * 10) / 10
}

function focusKey(element) {
  const active = document.activeElement
  if (!active || !element.contains(active)) return null
  return active.getAttribute('aria-label') || active.id || null
}

function restoreFocus(element, key) {
  if (!key) return
  const again = element.querySelector('[aria-label="' + CSS.escape(key) + '"]') || element.querySelector('#' + CSS.escape(key))
  if (again && typeof again.focus === 'function') again.focus()
}

return{UNKNOWN,asText,focusKey,freeMemory,hasAction,isNum,knownText,levelOf,matchesFilter,restoreFocus,visibleMoments}})();
M['host.js']=(()=>{
// Turns messages that Maya's program already sends, or that CONNECT.md asks for, into page data.
// A missing field stays missing. The pages then say "not known yet".
const {isNum, asText, freeMemory}=M['rules.js'];
const SAFE_MARKS = new Set([
  'Audience laughter', 'Raid', 'Personal best', 'Victory', 'Defeat',
  'Race finished', 'Lap time', 'Game over', 'Checkpoint'
])

function emptyState() {
  return {
    hello: null,
    output: null,
    studio: null,
    stats: null,
    mode: null,
    streamCheck: null,
    provider: null,
    performance: null,
    voice: null
  }
}

function takePage(state, kind, data) {
  if (!state || typeof state !== 'object') return state
  if (kind === 'hello' && data && typeof data === 'object') state.hello = data
  else if (kind === 'output') state.output = !!data
  else if (kind === 'studio' && data && typeof data === 'object' && !data.error) state.studio = data
  else if (kind === 'stats' && data && typeof data === 'object') state.stats = data
  else if (kind === 'mode' && data && typeof data === 'object') state.mode = data
  else if (kind === 'streamCheck' && data && typeof data === 'object' && data.rows) state.streamCheck = data
  else if (kind === 'provider' && data && typeof data === 'object') state.provider = data
  else if (kind === 'performance' && data && typeof data === 'object') state.performance = data
  else if (kind === 'voice' && data && typeof data === 'object') state.voice = data
  else if (kind === 'mic' && state.hello && typeof data === 'boolean') state.hello = {...state.hello, mic: data}
  return state
}

function streamingOf(state) {
  const mode = state.mode || (state.hello && state.hello.mode)
  if (mode && typeof mode === 'object') return !!(mode.streaming || mode.hide)
  return false
}

function voiceData(state) {
  const hello = state.hello || {}
  const studio = state.studio || {}
  const voice = state.voice || {}
  const provider = state.provider || {}
  const delivery = studio.levels && isNum(studio.levels.delivery) ? studio.levels.delivery : null
  let voiceOn = null
  if (typeof state.output === 'boolean') voiceOn = state.output
  else if (typeof hello.sound === 'boolean') voiceOn = hello.sound

  let voiceName = knownName(voice.name)
  if (!voiceName && knownName(provider.local)) voiceName = knownName(provider.local)

  return {
    demo: false,
    voiceName: voiceName || null,
    voices: Array.isArray(voice.voices) ? voice.voices.map(v => asText(v, 40)).filter(Boolean) : null,
    speed: isNum(voice.speed) ? voice.speed : delivery,
    volume: isNum(voice.volume) ? voice.volume : null,
    voiceOn,
    status: knownName(voice.status) || ''
  }
}

function knownName(value) {
  const t = asText(value, 80).trim()
  return t || ''
}

function markMoment(raw, index) {
  if (raw && typeof raw === 'object') {
    return {
      id: asText(raw.id, 40) || String(index),
      time: asText(raw.time, 20),
      text: asText(raw.text, 240),
      public: raw.public === true,
      private: raw.private === true
    }
  }
  const line = asText(raw, 240)
  const m = /^(\d{2}:\d{2}:\d{2})\s+(.*)$/.exec(line)
  const time = m ? m[1] : ''
  const text = m ? m[2] : line
  return {
    id: String(index),
    time,
    text,
    public: SAFE_MARKS.has(text),
    private: false
  }
}

function highlightsData(state) {
  const studio = state.studio || {}
  const extra = state.performance && Array.isArray(state.performance.moments) ? state.performance.moments : null
  const marks = extra || (Array.isArray(studio.marks) ? studio.marks : null)
  return {
    demo: false,
    streaming: streamingOf(state),
    moments: marks ? marks.map(markMoment) : null,
    markersOn: studio.options && typeof studio.options.markers === 'boolean' ? studio.options.markers : null
  }
}

function metric(src, key) {
  if (!src || typeof src !== 'object') return null
  const item = src[key]
  if (item && typeof item === 'object') return item
  if (isNum(item) || (typeof item === 'string' && item.trim())) return {value: item}
  return null
}

function performanceData(state) {
  const stats = state.stats || {}
  const sent = state.performance || {}
  const used = isNum(sent.vram) ? sent.vram : (isNum(stats.vram) ? stats.vram : null)
  const total = isNum(sent.vram_total) ? sent.vram_total : (isNum(stats.vram_total) ? stats.vram_total : null)
  const free = isNum(sent.freeGraphicsMemory) ? sent.freeGraphicsMemory : freeMemory(used, total)

  const graphics = metric(sent, 'graphicsMemory') || (isNum(used) || isNum(total) ? {
    used, total, free,
    value: isNum(used) && isNum(total) ? used.toFixed(1) + ' of ' + total.toFixed(0) + ' GB used' : null
  } : null)

  return {
    demo: false,
    graphicsMemory: graphics,
    freeGraphicsMemory: isNum(free) ? {value: free, unit: 'GB'} : (metric(sent, 'freeGraphicsMemory')),
    answerTime: metric(sent, 'answerTime'),
    longestSilence: metric(sent, 'longestSilence'),
    droppedFrames: metric(sent, 'droppedFrames'),
    errors: metric(sent, 'errors'),
    secondVoiceFits: typeof sent.secondVoiceFits === 'boolean' ? sent.secondVoiceFits : null,
    secondVoiceHint: knownName(sent.secondVoiceHint) || null
  }
}

function voiceActions(link) {
  if (!link || typeof link.send !== 'function') return {}
  return {
    setVoiceOn: on => link.send('outputSet', !!on),
    setSpeed: value => link.send('studio', {delivery: Math.round(value)}),
    test: () => link.send('testVoice'),
    stop: () => link.send('interrupt')
  }
}

function highlightsActions(link) {
  if (!link || typeof link.send !== 'function') return {}
  return {
    refresh: () => link.send('studio'),
    clear: () => link.send('studio', {clear: true})
  }
}

return{emptyState,highlightsActions,highlightsData,performanceData,takePage,voiceActions,voiceData}})();
M['voice.js']=(()=>{
// Voice page for Maya's window. Data comes from the host. A missing number is "not known yet".
const {h, clear, page, card, row, btn, icon}=M['kit.js'];
const {UNKNOWN, isNum, hasAction, knownText, focusKey, restoreFocus}=M['rules.js'];
function slide(label, value, min, max, step, say, onChange) {
  const out = h('output')
  const r = h('input', {
    type: 'range', min, max, step, 'aria-label': label,
    disabled: !(onChange && isNum(value))
  })
  const paint = v => {
    r.value = String(v)
    r.style.setProperty('--p', ((v - min) / (max - min) * 100) + '%')
    out.textContent = say(v)
  }
  if (isNum(value)) paint(value)
  else {
    r.value = String(min)
    r.style.setProperty('--p', '0%')
    out.textContent = UNKNOWN
  }
  if (onChange && isNum(value)) {
    r.addEventListener('input', () => {
      const v = +r.value
      r.style.setProperty('--p', ((v - min) / (max - min) * 100) + '%')
      out.textContent = say(v)
    })
    r.addEventListener('change', () => onChange(+r.value))
  }
  return h('div.slide', r, out)
}

function start(element, data, actions) {
  if (!element) return
  data = data && typeof data === 'object' ? data : {}
  actions = actions && typeof actions === 'object' ? actions : {}
  const keep = focusKey(element)
  clear(element)

  const name = knownText(data.voiceName, 80)
  const voices = Array.isArray(data.voices) ? data.voices.map(v => knownText(v, 40)).filter(Boolean) : []
  const speed = isNum(data.speed) ? data.speed : null
  const volume = isNum(data.volume) ? data.volume : null
  const voiceOn = typeof data.voiceOn === 'boolean' ? data.voiceOn : null

  const kids = []
  if (data.demo) kids.push(h('p', h('span.tag.sim', 'DEMO')))

  const voiceCtl = []
  if (hasAction(actions, 'setVoice') && voices.length) {
    const sel = h('select', {
      'aria-label': 'Choose a voice',
      onchange: () => actions.setVoice(sel.value)
    }, voices.map(v => h('option', {value: v, selected: v === name}, v)))
    if (name && !voices.includes(name)) sel.prepend(h('option', {value: name, selected: true}, name))
    voiceCtl.push(h('div.pick', sel, icon('down', 14)))
  }

  kids.push(card('Which voice is on', {sub: 'The name comes from the program. If it has not sent one, this page does not guess.'},
    row('Voice', name || UNKNOWN, voiceCtl[0] || null, {icon: 'sound'}),
    row('Voice output', voiceOn === null ? UNKNOWN : (voiceOn ? 'On' : 'Off'),
      hasAction(actions, 'setVoiceOn') && voiceOn !== null
        ? h('button.sw', {
          type: 'button', role: 'switch', 'aria-label': 'Voice output',
          'aria-checked': String(voiceOn),
          onclick: () => actions.setVoiceOn(!voiceOn)
        }, h('i'))
        : null,
      {icon: voiceOn === false ? 'mute' : 'sound'})
  ))

  kids.push(card('Speed and volume', {sub: 'A slider appears only when the program has sent the number and the host can change it.'},
    row('Speed', speed === null ? UNKNOWN : 'Kokoro pace, 50 is the original speed',
      speed === null ? null : slide('Speed', speed, 0, 100, 1, v => String(Math.round(v)), hasAction(actions, 'setSpeed') ? actions.setSpeed : null),
      {icon: 'sliders'}),
    row('Volume', volume === null ? UNKNOWN : 'How loud her voice is',
      volume === null ? null : slide('Volume', volume, 0, 100, 1, v => Math.round(v) + ' %', hasAction(actions, 'setVolume') ? actions.setVolume : null),
      {icon: 'sound'})
  ))

  const acts = h('div.acts')
  if (hasAction(actions, 'test')) acts.append(btn('Test', {class: 'main', icon: 'play', on: () => actions.test()}))
  if (hasAction(actions, 'stop')) acts.append(btn('Stop', {class: 'stop', icon: 'stop', on: () => actions.stop()}))
  if (acts.childNodes.length) {
    kids.push(card('Try the voice', {sub: 'Test speaks one short line. Stop ends what she is saying now.'}, acts))
  }

  const status = knownText(data.status, 200)
  if (status) kids.push(h('p.sub', {role: 'status'}, status))

  element.append(page('Voice', 'Which voice is on, how fast it is, and how loud it is.', ...kids))
  restoreFocus(element, keep)
}

const MayaVoice = {start}

return{MayaVoice}})();
M['highlights.js']=(()=>{
// Highlights page. Private moments never appear. While live, only moments marked public.
const {h, clear, page, card, btn, icon}=M['kit.js'];
const {hasAction, knownText, visibleMoments, matchesFilter, focusKey, restoreFocus}=M['rules.js'];
const held = new WeakMap()

function start(element, data, actions) {
  if (!element) return
  data = data && typeof data === 'object' ? data : {}
  actions = actions && typeof actions === 'object' ? actions : {}

  const state = held.get(element) || {filter: ''}
  held.set(element, state)

  const keepFilter = document.activeElement && element.contains(document.activeElement) && document.activeElement.id === 'maya-highlights-filter'
  const caret = keepFilter ? document.activeElement.selectionStart : null
  const keep = keepFilter ? null : focusKey(element)

  clear(element)

  const streaming = !!data.streaming
  const raw = data.moments
  const moments = raw == null ? null : visibleMoments(raw, {streaming})
  const shown = moments ? moments.filter(m => matchesFilter(m, state.filter)) : []

  const kids = []
  if (data.demo) kids.push(h('p', h('span.tag.sim', 'DEMO')))
  if (streaming) kids.push(h('p', h('span.tag.warn', 'Live: only what viewers could see or hear')))

  const filter = h('input.find', {
    id: 'maya-highlights-filter',
    type: 'search',
    value: state.filter,
    placeholder: 'A time or a word',
    'aria-label': 'Filter highlights',
    autocomplete: 'off',
    oninput: () => {
      state.filter = filter.value
      start(element, data, actions)
    }
  })

  const headRight = h('div.acts')
  if (hasAction(actions, 'refresh')) headRight.append(btn('Refresh', {class: 'small', on: () => actions.refresh()}))
  if (hasAction(actions, 'clear') && moments && moments.length) headRight.append(btn('Clear', {class: 'small', on: () => actions.clear()}))

  const list = h('div.hl-list')
  if (raw == null) {
    list.append(h('p.sub', 'The list is not known yet.'))
  } else if (!moments.length) {
    list.append(h('div.empty', icon('star', 24), h('b', streaming ? 'Nothing public to show' : 'No moments yet'),
      h('p', streaming ? 'While you are live, this page shows only moments viewers could also see or hear.' : 'Marked moments of the show will appear here.')))
  } else if (!shown.length) {
    list.append(h('p.sub', 'No moments match this filter.'))
  } else {
    for (const moment of shown) {
      const time = knownText(moment.time, 20) || 'No time'
      const text = knownText(moment.text, 240) || 'No text'
      const buttons = h('div.acts')
      if (hasAction(actions, 'copyTime')) {
        buttons.append(btn('Copy time', {class: 'small', icon: 'copy', on: () => actions.copyTime(moment)}))
      }
      if (hasAction(actions, 'remove')) {
        buttons.append(btn('Remove from list', {class: 'small', on: () => actions.remove(moment)}))
      }
      list.append(h('article.hl-item',
        h('time', time),
        h('p', text),
        buttons.childNodes.length ? buttons : null
      ))
    }
  }

  kids.push(card('Moments', {
    sub: data.markersOn === false ? 'Markers are off. The program is not keeping new moments.' : 'Local time. Private things are never on this page.',
    right: headRight.childNodes.length ? headRight : null
  }, h('label.lab2', {for: 'maya-highlights-filter'}, 'Filter'), filter, list))

  const status = knownText(data.status, 200)
  if (status) kids.push(h('p.sub', {role: 'status'}, status))

  element.append(page('Highlights', 'Moments from the show, with a time and a short text.', ...kids))

  if (keepFilter) {
    const again = element.querySelector('#maya-highlights-filter')
    if (again) {
      again.focus()
      if (caret !== null && again.setSelectionRange) again.setSelectionRange(caret, caret)
    }
  } else restoreFocus(element, keep)
}

const MayaHighlights = {start}

return{MayaHighlights}})();
M['performance.js']=(()=>{
// Performance page. Every number must come from the program. Else the page says "not known yet".
const {h, clear, page, card, row}=M['kit.js'];
const {UNKNOWN, isNum, levelOf, knownText, freeMemory}=M['rules.js'];
const WORD = {green: 'Fine', yellow: 'Take a look', red: 'Fix first', '': UNKNOWN}

function reading(item) {
  if (item == null) return {value: null, text: '', level: '', sentence: ''}
  if (typeof item === 'number' || typeof item === 'string') {
    return {value: item, text: String(item), level: '', sentence: ''}
  }
  if (typeof item !== 'object') return {value: null, text: '', level: '', sentence: ''}
  let value = null
  let text = ''
  if (isNum(item.value)) {
    value = item.value
    text = knownText(item.unit, 12) ? (String(item.value) + ' ' + knownText(item.unit, 12)) : String(item.value)
  } else if (knownText(item.value, 80)) {
    text = knownText(item.value, 80)
  } else if (isNum(item.used) && isNum(item.total)) {
    value = item.used
    text = item.used.toFixed(1) + ' of ' + item.total.toFixed(0) + ' GB used'
  }
  return {
    value,
    text,
    level: levelOf(item.level),
    sentence: knownText(item.sentence, 200)
  }
}

function metricCard(title, item, fallbackSentence) {
  const got = reading(item)
  const known = !!got.text
  const level = known ? got.level : ''
  return h('section.card.perf1', {'aria-label': title},
    h('header', h('h2', title), known && level ? h('span.tag', {class: level === 'green' ? 'ok' : level === 'yellow' ? 'warn' : ''}, WORD[level]) : null),
    h('p.perf-value', known ? got.text : UNKNOWN),
    h('p.sub', got.sentence || (known ? fallbackSentence : 'The program has not sent this reading.'))
  )
}

function start(element, data, actions) {
  if (!element) return
  data = data && typeof data === 'object' ? data : {}
  clear(element)

  const kids = []
  if (data.demo) kids.push(h('p', h('span.tag.sim', 'DEMO')))

  const gfx = data.graphicsMemory
  let freeItem = data.freeGraphicsMemory
  if (freeItem == null && gfx && typeof gfx === 'object') {
    const free = isNum(gfx.free) ? gfx.free : freeMemory(gfx.used, gfx.total)
    if (isNum(free)) freeItem = {value: free, unit: 'GB', level: gfx.level, sentence: gfx.freeSentence}
  }

  kids.push(h('div.perf-grid',
    metricCard('Graphics memory', gfx, 'How much of the graphics card is in use.'),
    metricCard('Free graphics memory', freeItem, 'How much of the graphics card is still free.'),
    metricCard('Answer time', data.answerTime, 'How long a recent answer took.'),
    metricCard('Longest silence', data.longestSilence, 'The longest quiet stretch of this show.'),
    metricCard('Dropped frames', data.droppedFrames, 'Frames the picture did not keep up with.'),
    metricCard('Errors', data.errors, 'Errors the program counted.')
  ))

  let hint = knownText(data.secondVoiceHint, 240)
  if (!hint) {
    if (data.secondVoiceFits === true) hint = 'A second voice fits in the free graphics memory.'
    else if (data.secondVoiceFits === false) hint = 'A second voice does not fit. Stay on the normal voice, or free some graphics memory.'
    else hint = UNKNOWN
  }
  kids.push(card('Second voice', {sub: 'A simple hint, only when the program can tell.'},
    row('Does a second voice fit?', hint, null, {icon: data.secondVoiceFits === false ? 'warn' : 'sound'})
  ))

  const status = knownText(data.status, 200)
  if (status) kids.push(h('p.sub', {role: 'status'}, status))

  element.append(page('Performance', 'Readings from this PC. A missing reading is not filled in.', ...kids))
}

const MayaPerformance = {start}

return{MayaPerformance}})();
M['live-link.js']=(()=>{
// The line between the window and Maya's program. One WebSocket, every message is {kind,data}, both ways. The list of kinds is in CONNECT.md.
// It also understands the words of Maya 3.1 (state as free text, playing, record), so the program can move to the new kinds one by one.
const STATES=['idle','listening','thinking','speaking','researching','executing','error','interrupted','sleeping']
const OLD={'standing by':'idle',ready:'idle',thinking:'thinking',planning:'thinking',writing:'thinking',translating:'thinking',working:'executing',looking:'researching',searching:'researching',listening:'listening',speaking:'speaking'}
/* moods of Shadow's list for 4.0 that the lines have no own movement for */
const MOOD={playful:'amused',mischievous:'sarcastic',thoughtful:'serious',relaxed:'empathetic',excited:'competitive',confident:'smile',happy:'smile',kind:'empathetic'}
const KNOWN=['neutral','smile','sarcastic','amused','curious','annoyed','surprised','competitive','serious','bored','empathetic']
const num=(x,d=0)=>{x=Number(x);return Number.isFinite(x)?Math.min(1,Math.max(0,x)):d}
class LiveLink{
 constructor(spirit,url){this.spirit=spirit;this.url=url;this.ears={};this.base='idle';this.state='idle';this.online=false;this.lv=0;this.at=0;this.tries=0}
 on(k,f){(this.ears[k]||=[]).push(f);return this} tell(k,...a){for(const f of this.ears[k]||[])f(...a)}
 open(){
  clearTimeout(this.again);let w;try{w=this.ws=new WebSocket(this.url)}catch{return this.lost()}
  w.onmessage=e=>{if(w!==this.ws)return;let p;try{p=JSON.parse(e.data)}catch{return}if(!this.online){this.online=true;this.tries=0;this.tell('online',true)}if(p&&typeof p.kind==='string')this.take(p.kind,p.data)}
  w.onopen=()=>{if(w===this.ws&&!this.online){this.online=true;this.tries=0;this.tell('online',true)}};w.onclose=()=>{if(w===this.ws)this.lost()}
 }
 lost(){const was=this.online;this.online=false;this.ws=null;this.playing=this.record=false;this.base='idle';this.show();if(was||!this.tries)this.tell('online',false);this.again=setTimeout(()=>this.open(),Math.min(8000,1000*2**this.tries++))}
 send(kind,data=null){if(this.ws?.readyState!==1)return false;this.ws.send(JSON.stringify({kind,data}));return true}
 /** loudness now; if the program stops sending, the lines come to rest by themselves */
 loud(){return performance.now()-this.at<500?this.lv:0}
 show(){
  const s=this.playing?'speaking':this.record?'listening':this.base;if(s===this.state)return;const was=this.state;this.state=s;clearTimeout(this.cool);const a=this.spirit
  if(!a){this.tell('state',s);return}
  if(was==='sleeping')a.wake()
  if(s==='sleeping'){a.set('idle');a.sleep()}else if(s==='interrupted')a.hush('idle');else if(s==='error')a.fail();else a.set(s)
  a.words=s==='speaking'||s==='listening'?{clock:()=>0,level:()=>this.loud(),end:1}:null
  if(s==='interrupted'||s==='error')this.cool=setTimeout(()=>{if(this.state===s){this.base='idle';this.show()}},s==='error'?2600:1100)
  this.tell('state',s)
 }
 mood(m){let n=m,f=.85;if(m&&typeof m==='object'){n=m.name;f=num(m.strength,.85)}n=String(n||'neutral').toLowerCase();n=MOOD[n]||n;if(!KNOWN.includes(n))n='neutral';if(this.spirit)this.spirit.feel(n,f)}
 take(k,d){
  if(k==='state'){const t=String(d||'').toLowerCase();this.base=STATES.includes(t)?t:OLD[t]||(t?'thinking':'idle');if(STATES.includes(t)&&t!=='speaking')this.playing=false;return this.show()}
  if(k==='playing'||k==='record'){this[k]=!!d;return this.show()}
  if(k==='level'){this.lv=num(d);this.at=performance.now();return}
  if(k==='mood')return this.mood(d)
  if(k==='done')return this.spirit&&this.spirit.done()
  if(k==='hello'&&d&&typeof d==='object'){if(d.mood)this.mood(d.mood);if(d.state)this.take('state',d.state)}
  this.tell(k,d)
 }
}

return{LiveLink}})();
M['care.js']=(()=>{
// ---- The health log ----
// plugins/seizure_tracker.py keeps the time and the entries. The window shows a clock while a timer runs, on every page. Everything else comes only after the user opens
// the page, and it is gone when they leave it. Nothing here blinks or flashes, on purpose.
const {h,store,toast,clear,card,page}=M['kit.js'];
const span=s=>{s=Math.max(0,Math.floor(s));const p=n=>String(n).padStart(2,'0');return s>=3600?Math.floor(s/3600)+':'+p(Math.floor(s/60)%60)+':'+p(s%60):Math.floor(s/60)+':'+p(s%60)}
const hour=t=>new Date(t*1000).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'}),day=t=>new Date(t*1000).toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short',...(new Date(t*1000).getFullYear()===new Date().getFullYear()?{}:{year:'numeric'})})
class Care{
 constructor(link,live){this.link=link;this.live=live;this.timer=null;this.full=null;this.said='';this.step='day';this.editing=null;this.days=0;this.on=false
  this.time=h('b.caretime');this.note=h('span');this.pill=h('div.carepill.glass',{hidden:true,role:'timer','aria-label':'Timer'},this.time,this.note,h('button.btn.small',{type:'button',onclick:()=>this.ask('end')},'Stop'),this.open=h('button.btn.small.quiet',{type:'button',onclick:()=>store.set('page','care')},'Open'))
  this.box=h('div.care');link.on('tracker',d=>this.hear(d||{}));link.on('quietAnswer',d=>this.quiet(d||{}));this.told=h('div.carequiet.glass',{hidden:true,role:'alert'},h('small','Only you see this'),h('p'),h('button.btn.small',{type:'button',onclick:()=>this.told.hidden=true},'OK'));document.body.append(this.told);setInterval(()=>this.tick(),250)}
 /* while a stream or a recording runs an answer stands here and is not spoken. Python waits for careSeen, and says it aloud when none comes */
 quiet(d){if(d.gone){this.told.hidden=true;this.told.children[1].textContent='';return}if(!d.text)return;this.told.children[1].textContent=String(d.text).slice(0,1500);this.told.hidden=false;clearTimeout(this.toldOff);this.toldOff=setTimeout(()=>this.told.hidden=true,90000);this.link.send('careSeen',{id:d.id,visible:document.visibilityState==='visible'})}
 ask(tracker,more={}){return this.link.send('reminderGet',{tracker,...more})}
 page(){this.on=true;this.said='';this.editing=null;clear(this.box).append(h('p.sub','Opening the log.'));if(this.live())this.covered();else this.ask('get');setTimeout(()=>{if(this.on&&!this.full&&!this.live())clear(this.box).append(h('p','No answer yet. The timer still works: say it, or press Start.'),this.start())},2500);return page(this.live()?'':'Health log',this.live()?'':'Encrypted on this PC. Nothing of it stands anywhere else in this window.',this.box)}
 /* others can see the window now: the entries leave the page at once, the timer stays */
 cover(){const c=this.live();if(c===this.hidden)return;this.hidden=c;if(c)document.querySelector('.toasts')?.replaceChildren();this.tick();if(this.on){store.set('page','home');store.set('page','care')}}
 covered(){clear(this.box).append(card('',{class:'caretop'},this.timer?[h('b.caretime.big'),h('div.acts',this.b('Stop',()=>this.ask('end'),'main'))]:h('button.btn.main.carestart',{type:'button',onclick:()=>this.ask('start')},'Start')));this.tick()}
 left(){this.on=false;setTimeout(()=>this.tick());this.full=null;this.said='';this.editing=null;clear(this.box)}
 start(){return h('button.btn.main.carestart',{type:'button',onclick:()=>this.ask('start')},'Start the timer now')}
 tick(){const t=this.timer,now=Date.now()/1000,late=t&&now-t.start>=t.limit,text=t?span(now-t.start):'',note=t&&!this.live()?(late&&!t.called?'Time to call 113':'Since '+hour(t.start)+(t.called?', 113 called':'')):''
  this.pill.hidden=!t||this.on&&!!this.box.querySelector('.caretime.big');this.open.hidden=this.note.hidden=!!this.live();this.pill.classList.toggle('late',!!late);for(const e of[this.time,...this.box.querySelectorAll('.caretime')])if(e.textContent!==text)e.textContent=text;for(const e of[this.note,...this.box.querySelectorAll('.carenote')])if(e.textContent!==note)e.textContent=note}
 hear(d){this.timer=d.timer||null;if(d.close&&this.on)store.set('page','home');if(d.open&&!this.live())store.set('page','care');if(d.say&&!this.live())toast(d.say,{icon:'clock',stay:7000});if(d.full)this.full=d.full;else if(d.changed&&this.on)this.ask('get');if(d.answer){if(this.on)this.said=d.answer;else if(!d.say&&!this.live())toast('The answer stands in the health log.',{icon:'lock',act:['Open',()=>{store.set('page','care');this.said=d.answer}]})}
  if(!this.on)this.full=null;else if(this.live()){this.full=null;this.said='';this.covered()}else if(!this.busy())this.draw();this.tick()}
 /* what somebody is typing is never taken away */
 busy(){const a=document.activeElement;return this.editing!=null||this.box.contains(a)&&/^(?:INPUT|TEXTAREA)$/.test(a.tagName)&&a.value&&!a.dataset.sent}
 b(t,f,c=''){return h('button.btn.small',{type:'button',class:c,onclick:f},t)}
 draw(){const F=this.full;if(!F||!this.on)return;const run=F.rows.find(r=>r.running),done=F.rows.filter(r=>!r.running),b=clear(this.box)
  b.append(card('',{class:'caretop'},this.timer?[h('b.caretime.big'),h('p.carenote'),h('div.acts',this.b('It is over',()=>this.ask('end'),'main')),this.line(run,'What do you see?')]:this.start(),F.trouble&&h('p.warn','The disk did not take the last change. Maya keeps trying. Write the time down too.'),this.said&&h('p',{role:'status'},this.said),F.report&&this.b('Open the PDF',()=>this.ask('openReport'))))
  b.append(card('',{},h('div.carecounts',['today','this week','this month'].map(k=>h('div',h('b',String(F.counts[k])),h('small',k))))),this.chart())
  const list=card('Entries',{});if(F.gone!=null)list.append(h('div.row',h('div.rt','One entry was deleted.'),this.b('Bring it back',()=>this.ask('restore',{id:F.gone}))))
  if(!done.length)list.append(h('p.sub','Nothing in the log yet. Say “She has a seizure” to start the timer, or press the button above.'));for(const r of done)list.append(this.entry(r));if(F.total>F.rows.length)list.append(h('p.sub','The newest '+F.rows.length+' of '+F.total+'. The PDF has them all.'));b.append(list,this.paper(),this.plan());this.tick()}
 line(r,hint){const i=h('input',{type:'text',maxLength:2000,placeholder:hint,'aria-label':hint});return h('form.careline',{onsubmit:e=>{e.preventDefault();if(!i.value.trim())return;this.ask('note',{id:r?.id,text:i.value});i.value='';i.dataset.sent=1}},i,h('button.btn.small',{type:'submit'},'Add'))}
 chart(){const rows=this.full.bars[this.step],most=Math.max(1,...rows.map(r=>r.n)),seg=h('div.seg',['day','week','month'].map(k=>h('button',{type:'button',role:'radio','aria-checked':k===this.step,onclick:()=>{this.step=k;this.draw()}},k[0].toUpperCase()+k.slice(1))))
  return card({day:'Last 14 days',week:'Last 12 weeks',month:'Last 12 months'}[this.step],{right:seg},h('div.carebars',{role:'img','aria-label':'Seizures per '+this.step+': '+rows.filter(r=>r.n).map(r=>r.label+', '+r.n).join('; ')},rows.map((r,n)=>h('div',{title:r.label+': '+r.n},h('b',r.n?String(r.n):''),h('i',{class:r.n?'':'none',style:{height:r.n?Math.max(6,r.n/most*64)+'px':'2px'}}),h('small',this.step==='month'?r.label.slice(0,3):n%4===(rows.length-1)%4?r.label:'')))))}
 entry(r){const top=h('div.row',h('div.rt',h('b',day(r.start)+', '+hour(r.start)),h('small',r.end==null?'length not known':span(r.end-r.start)+(r.end-r.start>=3600?'':' min')))),d=h('div.careentry',top);if(this.editing===r.id){d.append(this.edit(r));return d}
  const x=this.b('Delete',()=>{if(x.dataset.sure)return this.ask('delete',{id:r.id});x.dataset.sure=1;x.textContent='Sure?';setTimeout(()=>{delete x.dataset.sure;x.textContent='Delete'},4000)},'quiet');top.append(this.b('Edit',()=>{this.editing=r.id;this.draw()},'quiet'),x);for(const n of r.notes)d.append(h('p',h('time',hour(n.at)),' ',n.text));return d}
 edit(r){const local=t=>{const x=new Date(t*1000);return new Date(x-x.getTimezoneOffset()*60000).toISOString().slice(0,19)},put=(name,type,value,more={})=>{const i=h(type==='area'?'textarea':'input',{...(type==='area'?{}:{type}),...more});i.value=value;return[h('label',name,i),i]}
  const[al,a]=put('Started','datetime-local',local(r.start),{step:1}),[ml,m]=put('Minutes','number',r.end==null?'':Math.floor((r.end-r.start)/60),{min:0,max:1440}),[sl,s]=put('Seconds','number',r.end==null?'':Math.floor(r.end-r.start)%60,{min:0,max:59}),N=[...r.notes.map(n=>n.text),''].map((t,n)=>put(n<r.notes.length?'Note, '+hour(r.notes[n].at):'New note','area',t))
  return h('form.careedit',{onsubmit:e=>{e.preventDefault();let start=new Date(a.value).getTime()/1000;if(!start)return;if(a.value===local(r.start))start=r.start;const none=m.value===''&&s.value==='';this.editing=null;this.ask('edit',{id:r.id,start,end:none?null:start+(+m.value||0)*60+(+s.value||0),notes:N.map(n=>n[1].value)})}},al,h('div.two',ml,sl),N.map(n=>n[0]),h('div.acts',h('button.btn.small.main',{type:'submit'},'Save'),this.b('Cancel',()=>{this.editing=null;this.draw()},'quiet')))}
 paper(){const s=h('select',{'aria-label':'Period of the report',onchange:()=>this.days=+s.value},[[0,'Everything'],[31,'Last month'],[92,'Last 3 months'],[366,'Last year']].map(([n,t])=>h('option',{value:n},t)));s.value=this.days;return card('For the doctor',{sub:'The log is encrypted on this PC. A PDF is not, so only make one when you need it.'},h('div.careline',h('div.pick',s),this.b('Make a PDF',()=>this.ask('report',this.days?{days:this.days}:{}))))}
 plan(){const i=h('input',{type:'number',min:1,max:30,step:.5,value:this.full.limit,'aria-label':'Minutes until the reminder',onchange:()=>{if(+i.value>=1&&+i.value<=30){i.dataset.sent=1;this.ask('limit',{minutes:+i.value})}}});return card('Reminder to call 113',{sub:'Usual first aid advice is 5 minutes, or at once when another seizure follows and she does not wake up in between, when she is hurt or breathes badly, or when you are in doubt. A plan from her own doctor goes first. Maya never calls anyone.'},h('div.careline.short',i,h('span','minutes after the start')))}
}

return{Care}})();
M['live-app.js']=(()=>{
// The real window of Maya 5.0. Everything it shows comes from the program. There is no sample data in it, and what the program does not send is not shown.
const {h,$,icon,store,btn,ibtn,toggle,slider,choice,toast,dialog,clear,time,scope,row,card,page}=M['kit.js'];
const {Aura}=M['aura.js'];
const {LiveLink}=M['live-link.js'];
const {Care}=M['care.js'];
const {MayaVoice}=M['voice.js'];
const {MayaHighlights}=M['highlights.js'];
const {MayaPerformance}=M['performance.js'];
const {emptyState,takePage,voiceData,highlightsData,performanceData,voiceActions,highlightsActions}=M['host.js'];
const SAY={idle:'',listening:'Listening',thinking:'Thinking',speaking:'Speaking',researching:'Looking it up',executing:'Working on it',error:'Something went wrong',interrupted:'Go ahead',sleeping:'Asleep'}
const MODES={companion:['Personal Companion','Talks with you, helps on the PC, speaks up now and then.','heart'],gaming:['Gaming Companion','Short remarks while you play.','game'],cohost:['Stream Co-host','Talks with you and your chat while you lead the show.','users'],host:['Autonomous Host','Runs the show alone until you take it back.','studio'],practice:['Practice Mode','A private rehearsal. Nothing goes online.','flask'],quiet:['Quiet Mode','Only answers when you ask.','moon']}
const NAV=[['home','Home','home'],['studio','Stream','studio'],['voice','Voice','sound'],['highlights','Highlights','star'],['performance','Performance','sliders'],['memory','Memory','memory'],['care','Health log','clock'],['settings','Settings','settings']]
const DEF={page:'home',side:true,talk:false,talkFull:false,font:100,calm:matchMedia('(prefers-reduced-motion:reduce)').matches,stamps:true,subs:true,bright:false,preset:'high',fps:'0',density:100,savegame:true}
const str=(x,n=8000)=>typeof x==='string'?x.slice(0,n):typeof x==='number'?String(x):''
function boot(){
 const q=new URLSearchParams(location.search),obs=q.get('view')==='obs',at=location.origin.replace(/^http/,'ws');store.init(DEF);document.documentElement.classList.toggle('obs',obs)
 const root=$('#app'),canvas=h('canvas',{id:'spirit','aria-label':'Maya',role:'img'});root.append(h('div.stage',{id:'stage'},canvas))
 let spirit;try{spirit=new Aura(canvas,{preset:obs?'high':store.get('preset')})}catch(e){console.error(e);root.append(h('div.fail.glass',icon('warn',30),h('h2','Maya cannot be shown here'),h('p','This window has no 3D graphics. Check that graphics acceleration is switched on in the browser settings.')));return}
 const link=new LiveLink(spirit,at+(obs?'/ws/stream':'/ws'));window.maya={spirit,link,store}
 if(obs){const num=(k,d,a,b)=>{const v=parseFloat(q.get(k));return isFinite(v)?Math.min(b,Math.max(a,v)):d},px=num('x',.5,0,1),py=num('y',.5,0,1),z=num('zoom',1,.1,3),sy=num('subs',0,.05,.97),sub=h('div.viewsub',h('p'));let subOff=0;
  const fit=()=>{const w=innerWidth;const half=Math.min(.5,.5*z);spirit.place([Math.min(1-half,Math.max(half,px)),1-py],[w*.5*z,Math.min(innerHeight*.26,w*.22)*z],true);sub.style.top=sy*100+'%'};if(sy)root.append(sub);
  const gift=h('div.viewcard',h('b'),h('span')),cards=[];let cardOn=0,cardT=0;gift.classList.toggle('low',py<.35);root.append(gift);
  const ask=h('div.viewboard',h('b'),h('p'),h('span'));ask.style.left=num('askx',.04,0,.68)*100+'%';ask.style.top=num('asky',.06,0,.8)*100+'%';root.append(ask);link.on('board',d=>{const on=!!d?.text;if(on){ask.children[0].textContent=str(d.title,60);ask.children[1].textContent=str(d.text,160);ask.children[2].textContent=str(d.count,12)}ask.classList.toggle('on',on);document.documentElement.classList.toggle('asking',on)}).on('online',on=>{if(!on)ask.classList.remove('on')});
  const nextCard=()=>{if(cardOn||!cards.length)return;const d=cards.shift();cardOn=1;if(d.pub){const P=window.MayaCards;if(!P.show(d.pub)){cardOn=0;return nextCard()}cardT=setTimeout(()=>{P.clear();cardOn=0;nextCard()},7000);return}gift.firstChild.textContent=str(d.name,30);gift.lastChild.textContent=str(d.text,60);gift.classList.add('on');cardT=setTimeout(()=>{gift.classList.remove('on');cardT=setTimeout(()=>{cardOn=0;nextCard()},900)},5500)};
  const noCards=()=>{clearTimeout(cardT);cards.length=0;cardOn=0;gift.classList.remove('on');window.MayaCards.clear()};link.on('publicCard',d=>{if(!d||d.hide)return noCards();if(cards.length<8){cards.push({pub:d});nextCard()}}).on('online',on=>{if(!on)noCards()});
  const hush=()=>{clearTimeout(subOff);subOff=setTimeout(()=>sub.classList.remove('on'),700)};
  link.on('subtitle',d=>{if(!sy)return;if(d?.on&&d.text){clearTimeout(subOff);sub.firstChild.textContent=str(d.text,300);sub.classList.add('on')}else hush()}).on('overlay',d=>{canvas.style.opacity=d?.lines===false?0:1;if(d?.cards===false)noCards()}).on('card',d=>{if(d?.name&&cards.length<8){cards.push(d);nextCard()}}).on('online',on=>{if(!on)hush()});
  canvas.style.transition='opacity .6s';fit();addEventListener('resize',fit);spirit.start();link.open();return}
 /* ---- parts ---- */
 let cover=false,wasLive=false,hi={},streaming=false,air='',gaming=false,micOn=null,voiceOn=null
 const side=h('nav.side.glass',{'aria-label':'Main'}),top=h('header.top'),main=h('main.pagebox',{id:'main'}),subs=h('div.subs',{'aria-live':'off'}),hello=h('div.hello'),state=h('div.state.hide',h('i.dot'),h('span')),line=h('div.quiet1',{role:'status'}),bar=h('form.bar.glass',{onsubmit:e=>{e.preventDefault();ask()}}),talk=h('aside.talk.glass',{'aria-label':'Conversation'}),banner=h('div.banner')
 root.classList.add('nolab');root.append(side,main,top,subs,hello,state,line,bar,talk,banner)
 const go=p=>store.set('page',p)
 const care=new Care(link,()=>streaming);document.body.append(care.pill)
 side.append(h('div.brand',h('i.mark'),h('b','Maya')),...NAV.map(([k,n,ic])=>h('button.nav',{type:'button','data-k':k,'data-tip':n,onclick:()=>go(k)},icon(ic,21),h('span',n))),h('div.sp'),h('button.nav.fold',{type:'button','data-tip':'Show names',onclick:()=>store.flip('side')},icon('side',20),h('span','Make smaller')))
 const wide=()=>store.get('side')&&innerWidth>=760,fold=()=>root.classList.toggle('narrowside',!wide());store.on('side',v=>{fold();side.querySelector('.fold').setAttribute('aria-label',v?'Make the sidebar smaller':'Show the names in the sidebar')})
 /* ---- top bar ---- */
 const name=h('b','Maya'),modeB=h('button.modeb',{type:'button',hidden:true,'aria-haspopup':'menu',onclick:e=>menu(e.currentTarget)}),con=h('span.st',h('i.dot'),h('span','Connecting')),micI=h('button.st',{type:'button',hidden:true,onclick:()=>link.send('micSet',!micOn)})
 const coverB=ibtn('shield','Hide private things, when others can see this screen',()=>link.send('coverSet',!cover));top.append(h('div.ttl',name),modeB,h('div.sp'),con,micI,h('span.vsep'),coverB,ibtn('mini','Small window on top of others',()=>popOut()),ibtn('chat','Conversation (Ctrl+J)',()=>{if(store.get('page')!=='home'){store.set('talk',true);go('home')}else store.flip('talk')},'talkb'))
 let openP=null;const shutP=()=>{openP?.e.remove();openP?.b.setAttribute('aria-expanded',false);openP=null}
 addEventListener('pointerdown',e=>{if(openP&&!openP.e.contains(e.target)&&!openP.b.contains(e.target))shutP()},true)
 const menu=b=>{if(openP)return shutP();const r=b.getBoundingClientRect(),z=+getComputedStyle(root).zoom||1,L=(hi.modes||[]).filter(m=>MODES[m]),e=h('div.pop.glass',{role:'menu'},h('small.cap2','What Maya is for right now'),L.map(m=>h('button.mi',{type:'button',role:'menuitemradio','aria-checked':hi.mode===m,onclick:()=>{shutP();link.send('modeSet',m)}},icon(MODES[m][2],19),h('div',h('b',MODES[m][0]),h('small',MODES[m][1])),hi.mode===m&&icon('check',16))));e.style.top=(r.bottom/z+10)+'px';e.style.left=r.left/z+'px';root.append(e);openP={b,e};b.setAttribute('aria-expanded',true);e.querySelector('button')?.focus()}
 const drawTop=()=>{
  name.textContent='Maya'+(hi.version?' '+str(hi.version,12):'');const m=MODES[hi.mode];modeB.hidden=!m;if(m)clear(modeB).append(icon(m[2],16),h('span',m[0]),(hi.modes||[]).length>1?icon('down',14):'');if(m)modeB.title=m[0];modeB.disabled=(hi.modes||[]).length<2
  micI.hidden=micOn===null;if(micOn!==null){clear(micI).append(icon(micOn?'mic':'micoff',16),h('span',micOn?'Microphone on':'Microphone off'));micI.title=micOn?'Microphone on':'Microphone off';micI.classList.toggle('off',!micOn);micI.setAttribute('aria-pressed',micOn)}
  vb.hidden=voiceOn===null;vb.replaceChildren(icon(voiceOn===false?'mute':'sound'));vb.classList.toggle('off',voiceOn===false)
  if(streaming!==wasLive){wasLive=streaming;for(const m of chat){if(streaming)m.open=false;m.draw?.()}if(streaming){clearTimeout(subT);subs.classList.remove('on');clear(subs);line.textContent='';line.classList.remove('on')}if(find.value)drawLog()}care.cover?.();const cb=side.querySelector('[data-k=care]');cb.hidden=!hi.pages?.includes('care');cb.lastChild.textContent=streaming?'':'Health log';cb.dataset.tip=streaming?'Clock':'Health log';coverB.setAttribute('aria-pressed',cover);coverB.classList.toggle('on',cover);drawGuard();quality()}
 /* ---- always in reach while others can see or hear this PC. The keys work without this window too ---- */
 let guard={privacy:false,keys:{}};
 const drawGuard=()=>{clear(banner);const k=n=>guard.keys?.[n]?' ('+guard.keys[n]+')':'',b=(n,t,tip,c='')=>h('button'+c,{type:'button','data-tip':tip+k(n==='privacyOff'?'privacy':n),onclick:()=>link.send(n==='mic'?'micSet':'guardSet',n==='mic'?!micOn:n)},t);
  if(streaming)banner.append(h('span.red.guard',{role:'group','aria-label':'Safety'},h('i.dot'),air,b('quiet','Quiet','Silent at once, the show goes on'),b('mic',micOn===false?'Mic on':'Mic off','My ears. Viewers hear the microphone in OBS'),b('emergency','Emergency stop','Silence, and my show and my texts end. The stream itself goes on','.warn')));
  if(guard.privacy&&guard.told)banner.append(h('span',{role:'status'},guard.told))};
 link.on('guard',d=>{if(d&&typeof d==='object'){guard=d;drawGuard()}})
 /* ---- command bar ---- */
 const inp=h('input',{type:'text',placeholder:'Talk to Maya, or type here','aria-label':'Message to Maya',autocomplete:'off',maxLength:4000}),micB=ibtn('mic','Talk',()=>link.send('push'),'big'),vb=ibtn('sound','Voice on or off',()=>link.send('outputSet',voiceOn===false)),stopB=ibtn('stop','Stop her (Esc)',()=>link.send('interrupt'),'stopb'),sendB=h('button.ib.sendb',{type:'submit','aria-label':'Send','data-tip':'Send'},icon('send'))
 bar.append(micB,inp,vb,stopB,sendB)
 const ask=()=>{const t=inp.value.trim();if(!t)return;if(link.send('question',t))inp.value='';else toast('Maya is not connected. Your text stays here.',{icon:'warn'})}
 /* ---- conversation ---- */
 const chat=[],log=h('div.log',{role:'log','aria-label':'Messages'}),find=h('input',{type:'search',placeholder:'Search','aria-label':'Search the conversation',oninput:()=>drawLog()}),fullB=ibtn('expand','Larger',()=>store.flip('talkFull'))
 talk.append(h('header',h('h2','Conversation'),h('div.sp'),fullB,ibtn('close','Close',()=>store.set('talk',false))),h('div.find',icon('search',16),find),log)
 const bub=m=>{
  if(m.who==='tool'){const b=h('b'),p=h('p');m.draw=()=>{const hid=streaming||m.private&&!m.open;b.textContent=hid?'A result':m.name;p.textContent='';if(streaming)p.append(h('span.priv',icon('lock',14),'Hidden while others can see this'));else if(hid)p.append(h('button.priv',{type:'button',onclick:()=>{m.open=true;m.draw()}},icon('lock',14),'Private. Click to read'));else p.textContent=m.x};m.draw();return m.e=h('div.msg.tool',icon(m.ic||'check',18),h('div',b,p))}
  const p=h('p');m.draw=()=>{const hid=streaming?!m.public:m.private&&!m.open;p.textContent='';m.e?.classList.toggle('masked',hid);if(hid)p.append(streaming?h('span.priv',icon('lock',14),'Hidden while others can see this'):h('button.priv',{type:'button',onclick:()=>{m.open=true;m.draw()}},icon('lock',14),'Private. Click to read'));else p.textContent=m.x}
  m.e=h('div.msg',{class:m.who},h('div.b',h('small',m.who==='you'?str(hi.user,40)||'You':'Maya',h('time',m.t)),p),h('button.cp',{type:'button','aria-label':'Copy','data-tip':'Copy',onclick:async()=>{try{await navigator.clipboard.writeText(m.x);toast('Copied',{icon:'copy'})}catch{toast('Copying is not allowed here.',{icon:'warn'})}}},icon('copy',15)));m.draw();return m.e}
 const low=()=>log.scrollHeight-log.scrollTop-log.clientHeight<90,end=()=>{log.scrollTop=1e7}
 const drawLog=()=>{const w=find.value.trim().toLowerCase(),L=chat.filter(m=>!w||(streaming?m.public:!m.private||m.open)&&(m.x+(m.name||'')).toLowerCase().includes(w));clear(log).append(...(L.length?L.map(bub):[h('div.empty',icon(w?'search':'chat',24),h('b',w?'Nothing found':'Nothing said yet'))]));end()};drawLog()
 const add=m=>{const n=low();m.t=time();chat.push(m);if(chat.length>400)chat.shift()?.e?.remove();if(find.value)return drawLog();if(chat.length===1)clear(log);log.append(bub(m));if(n||m.who==='you')end();return m}
 let her=null,last=null;const open=(d,x='')=>her=add({who:'maya',x,private:!!d?.private,public:!!d?.public})
 const text=d=>typeof d==='object'&&d?str(d.text):str(d)
 link.on('user',d=>{her=null;if(text(d))last=add({who:'you',x:text(d),private:!!d?.private,public:!!d?.public})})
  .on('private',()=>{for(const m of[her,last])if(m?.e&&!m.public){m.private=true;m.draw?.()}if(her?.wait!==undefined)her.wait={private:true}})
  .on('start',d=>{her={wait:d}}).on('token',d=>{const x=text(d);if(!x)return;if(!her||her.wait!==undefined){if(!x.trim())return;return open(d?.private?d:her?.wait,x)}const n=low();if(d?.private)her.private=true;her.x+=x;her.draw?.();if(n)end()})
  .on('reminder',d=>{if(text(d)){open(d,text(d));her=null}}).on('tool',d=>{if(d?.name)add({who:'tool',name:str(d.name,80),x:str(d.text),ic:str(d.icon,20),private:!!d.private})})
  .on('clear',()=>{chat.length=0;her=null;drawLog()})
 let lineT=0;link.on('log',d=>{const x=str(d,1600);if(!x)return;if(x.startsWith('TikTok: ')){tikRead(x.slice(8));return}line.textContent=x.slice(0,160);line.classList.add('on');clearTimeout(lineT);lineT=setTimeout(()=>line.classList.remove('on'),4500)}).on('partial',d=>{const x=str(d,160);clearTimeout(lineT);line.textContent=x;line.classList.toggle('on',!!x)})
 store.on('stamps',v=>root.classList.toggle('nostamps',!v));store.on('talkFull',v=>{root.classList.toggle('talkfull',v);fullB.replaceChildren(icon(v?'shrink':'expand'));fullB.dataset.tip=v?'Smaller':'Larger';place()},false);root.classList.toggle('talkfull',store.get('talkFull'))
 /* ---- she asks before she does something ---- */
 let shut=null;link.on('approval',d=>{shut?.();shut=null;if(!d||d.id===undefined)return;const args=d.private&&streaming?'Private. Hidden while others can see this.':typeof d.args==='string'?d.args:d.args&&Object.keys(d.args).length?Object.entries(d.args).map(([k,v])=>k+': '+(typeof v==='object'?JSON.stringify(v):v)).join('\n'):'';let said=false;const say=a=>{if(said)return;said=true;link.send('decision',{id:d.id,allow:a})},shutIt=dialog('May I do this?',h('div.ask',h('b',str(d.title||d.name,120).replaceAll('_',' ')),args&&h('pre',args.slice(0,3000))),[['No','quiet',()=>say(false)],['Yes, do it','main',()=>say(true)]],{closed:()=>say(false)});shut=()=>{said=true;shutIt()}})
 /* ---- subtitles, state, greeting ---- */
 let subT=0;link.on('sentence',d=>{clearTimeout(subT);if(d?.on&&d.text&&(streaming?d.public:!d.private)&&store.get('subs')){clear(subs).append(h('p',h('span.said',str(d.text,400))));subs.classList.add('on')}else subT=setTimeout(()=>subs.classList.remove('on'),d?.cut?120:900)})
 const label=()=>{const s=link.state;state.className='state '+s+(SAY[s]&&link.online?'':' hide');state.lastChild.textContent=SAY[s];if(s!=='speaking'){clearTimeout(subT);subT=setTimeout(()=>subs.classList.remove('on'),s==='interrupted'?120:900)}
  const t=new Date().getHours(),who=str(hi.user,40);hello.textContent=link.online?(t<5?'Good night':t<12?'Good morning':t<18?'Good afternoon':'Good evening')+(who?', '+who:''):'Maya’s program is not running. I keep looking for it.';hello.classList.toggle('on',s==='idle');bar.classList.toggle('talking',s==='speaking'||s==='thinking'||s==='executing'||s==='researching');micB.classList.toggle('on',s==='listening');root.classList.toggle('asleep',s==='sleeping')}
 link.on('state',label).on('online',on=>{root.classList.toggle('offline',!on);con.firstChild.classList.toggle('live',on);con.lastChild.textContent=on?'Connected':'Not connected';for(const b of[micB,sendB])b.disabled=!on;if(!on){shut?.();shut=null;streaming=false;micOn=voiceOn=null;hi={version:hi.version,user:hi.user};her=null;drawTop()}label()})
 setInterval(()=>{if(link.state==='idle')label()},60000)
 const take=m=>{hi.mode=m.name;streaming=!!(m.streaming||m.hide);cover=!!m.cover;air=m.streaming?'You are live':m.recording?'You are recording':cover?'Private things are hidden':'Stream mode';gaming=!!m.gaming}
 const pages=emptyState(),voiceBox=h('div',{style:{display:'contents'}}),highBox=h('div',{style:{display:'contents'}}),perfBox=h('div',{style:{display:'contents'}})
 const drawExtra=()=>{const p=store.get('page');if(p==='voice')MayaVoice.start(voiceBox,voiceData(pages),voiceActions(link));if(p==='highlights')MayaHighlights.start(highBox,highlightsData(pages),{...highlightsActions(link),copyTime:async t=>{try{await navigator.clipboard.writeText(t)}catch{}}});if(p==='performance')MayaPerformance.start(perfBox,performanceData(pages),{})}
 const saw=(kind,data)=>{takePage(pages,kind,data);drawExtra()}
 link.on('hello',d=>{if(!d||typeof d!=='object')return;hi=d;const m=d.mode&&typeof d.mode==='object'?d.mode:null;if(m)take(m);if(typeof d.mic==='boolean')micOn=d.mic;if(typeof d.sound==='boolean')voiceOn=d.sound;saw('hello',d);drawTop();label()})
  .on('mode',d=>{if(typeof d==='string')hi.mode=d;else if(d?.name){take(d);saw('mode',d)}else return;drawTop()}).on('mic',d=>{micOn=!!(d&&typeof d==='object'?d.on:d);drawTop()}).on('output',d=>{voiceOn=!!d;saw('output',d);drawTop()}).on('stats',d=>saw('stats',d)).on('provider',d=>saw('provider',d)).on('streamCheck',d=>saw('streamCheck',d))
 /* ---- settings of this window. The program's own settings come here when it has them ---- */
 const studioBox=h('div',{style:{display:'contents'}})
 function studioSend(change=null){
  if(!link.send('studio',change))toast('Connect to Maya to change these settings.')
 }
 link.on('hello',()=>studioSend())
 link.on('studio',d=>{
  if(!d||d.error){toast('Maya could not load or save this change.');return}
  const focus=studioBox.contains(document.activeElement)?document.activeElement.getAttribute('aria-label'):null
  const level=(k,title,sub)=>{
   const out=h('output',String(d.levels[k])), r=h('input',{type:'range',min:0,max:100,value:d.levels[k],'aria-label':title,
    oninput:()=>{out.textContent=r.value;r.style.setProperty('--p',r.value+'%')},onchange:()=>studioSend({[k]:+r.value})})
   r.style.setProperty('--p',r.value+'%')
   return row(title,sub,h('div.slide',r,out))
  }
  const option=(k,title,sub)=>row(title,sub,h('button.sw',{type:'button',role:'switch','aria-label':title,'aria-checked':String(d.options[k]),onclick:()=>studioSend({[k]:!d.options[k]})},h('i')))
  clear(studioBox).append(
   card('Personality & speech',{sub:'Presets change these three sliders. They never start a stream.'},
    row('Preset','',h('div.seg',d.presets.map(p=>btn(p,{class:'small',on:()=>studioSend({preset:p})})))),
    level('sarcasm','Teasing','Dry humour and sarcasm'),level('initiative','Initiative','How often Maya starts a topic'),
    level('delivery','Kokoro pace','Slower to faster · 50 is the original speed. Lumi uses its own voice.'),
    option('natural','Natural conversation','Conversational recaps, smoother handoffs and follow-up questions'),
    option('mood','Moods','Let her mood shape her replies'),option('character','Tastes and opinions','Use her preferences in conversation')),
   card('Co-host',{sub:'Applies to shows and practice where supported.'},
    option('director','Quiet moments','Let Maya choose a new subject'),option('interests','Ongoing interests','Return to unfinished subjects'),
    option('humour','Audience humour','Learn from live reactions, excluding practice'),
    option('recognition','Returning Twitch viewers','Remember name, account ID and answered days locally when memory and recording are on.'),
    option('review','Check for repeats',d.skipped+' similar solo remarks skipped this show'),
    option('scoreboard','Game results only','During automatic game commentary, react only to supported result banners and lap times.')),
   card('Highlights',{sub:'Local time · last 12 markers · cleared at the next show or restart',right:btn('Refresh',{class:'small',on:()=>studioSend()})},
    option('markers','Keep markers','Raids, laughter and game results. Turning this off clears the list.'),
    ...d.marks.map(t=>row(t,'',null)),d.marks.length?row('','',btn('Clear',{class:'small',on:()=>studioSend({clear:true})})):row('No markers yet','',null)))
  if(focus)Array.from(studioBox.querySelectorAll('[aria-label]')).find(x=>x.getAttribute('aria-label')===focus)?.focus({preventScroll:true})
  saw('studio',d)
 })
 /* ---- before and during a stream ---- */
 const checkBox=h('div',{style:{display:'contents'}}),sceneBox=h('div',{style:{display:'contents'}});let checking=false,look=null,scenes={list:[],now:'',subs:true,lines:true};
 const FIX={mic:'Switch on',voice:'Switch on',room:'Make room',brain:'Make room',privacyOff:'End privacy'},WORD={green:'Fine',yellow:'Take a look',red:'Fix first'};
 const drawCheck=()=>{const L=look?.rows||[],by=s=>L.filter(r=>r.state===s),go1=btn(checking?'Checking…':look?'Check again':'Prepare for stream',{class:'main',on:()=>{if(checking||!link.send('streamSet',{check:true}))return;checking=true;drawCheck()}});go1.disabled=checking;
  clear(checkBox).append(card('Prepare for stream',{sub:look?'Checked at '+str(look.at,8)+'. This never starts a stream.':'Looks at everything a stream needs. It makes no sound and never starts a stream.',right:go1},
   ...['red','yellow','green'].flatMap(s=>by(s).map(r=>h('div.chk1.'+s,h('i',{'aria-hidden':'true'}),h('div',h('b',str(r.name,60)),h('p',str(r.text,500))),h('small',WORD[s]),FIX[r.fix]?btn(FIX[r.fix],{class:'small',on:()=>link.send('streamSet',{fix:r.fix})}):null)))))};
 const drawScenes=()=>clear(sceneBox).append(card('Scenes in OBS',{sub:scenes.list.length?'A click shows the scene at once, also while you are live.':'OBS is not connected, or it has no scenes.',right:btn('Refresh',{class:'small',on:()=>link.send('streamSet',{look:true})})},scenes.list.length?h('div.scenes',scenes.list.map(n=>h('button',{type:'button','aria-pressed':String(n===scenes.now),onclick:()=>link.send('streamSet',{scene:n})},n))):null),
  card('My picture on the stream',{sub:'The browser source “Maya” in OBS. It only shows, and can reach nothing on this PC.'},...[['subs','Subtitles','Only what viewers hear anyway'],['lines','Lines of light','My lines on the stream'],['cards','Thank-you cards','Raids, subs, gifts and bits, for a few seconds'],['board','Questions for chat','The open vote, trivia, prediction or question of the day']].map(([k,t,s])=>row(t,s,h('button.sw',{type:'button',role:'switch','aria-label':t,'aria-checked':String(!!scenes[k]),onclick:()=>link.send('streamSet',{[k]:!scenes[k]})},h('i')))),
   row('Try a card',scenes.tested===true?'Sent. Look at OBS: viewers would see it too.':scenes.tested===false?'Nothing to show it on. Is the browser source in OBS, is this switch on, and is the privacy mode off?':'Shows a card with an invented name in OBS',btn('Show it',{on:()=>link.send('streamSet',{test:true})})),
   row('Try a question','Shows an invented question in OBS for eight seconds',btn('Show question',{on:()=>link.send('streamSet',{board_test:true})}))),
  scenes.shows?.length?card('After the show',{sub:'Counted, not guessed. No names and no messages are kept, and practice does not count.'},...scenes.shows.map(r=>row(str(r.day,20)+' · '+str(r.name,40),str(r.text,400)+(r.marks?.length?' Moments: '+r.marks.map(m=>str(m,60)).join(', ')+'.':''),null))):'');
 link.on('guard',()=>{if(store.get('page')==='memory')memSend(same())});link.on('streamCheck',d=>{if(!d)return;checking=!!d.running;if(d.rows)look=d;drawCheck()}).on('streamLook',d=>{if(d){scenes={...scenes,...d};drawScenes()}});drawCheck();drawScenes();
 /* ---- the pretend chat of a practice, to read beside her answers: only here, never kept ---- */
 const pracBox=h('div',{style:{display:'contents'}});let prac=[],pracOn=false;
 const drawPrac=()=>{clear(pracBox);if(!prac.length)return;const list=h('div.prac',{role:'log','aria-label':'Simulated practice chat',tabindex:0},prac.map(([who,text])=>h('p.'+(who==='Maya'?'m':who==='You'?'y':who?'v':'n'),who?h('b',who==='Maya'||who==='You'?who:who+' (simulated)'):null,h('span',text))));pracBox.append(card('Practice chat',{tag:'Simulated. Nothing of it is real',sub:'Invented viewers, with their names, and Maya’s answers. It is never saved, and OBS does not see it.',right:btn('Clear',{class:'small',on:()=>{prac=[];drawPrac()}})},list));list.scrollTop=list.scrollHeight};
 const pracAdd=(who,text)=>{prac.push([who,str(text,400)]);if(prac.length>200)prac.shift();drawPrac()};
 talk.append(pracBox);
 link.on('practice',d=>{const m=/^Practice viewer ([^:]{1,40}): (.*)$/s.exec(str(d,400));if(m){pracOn=true;pracAdd(m[1],m[2])}else{if(/^Practice (?:ended|stopped)/.test(str(d,40)))pracOn=false;else pracOn=true;pracAdd('',d)}}).on('sentence',d=>{if(d?.on&&pracOn&&d.public&&!d.private)pracAdd('Maya',d.text)}).on('user',d=>{if(pracOn&&d&&!d.private)pracAdd('You',d.text)}).on('mode',d=>{if(d?.hide){prac=[];pracOn=false;drawPrac()}});
 /* ---- what she remembers ---- */
 const memBox=h('div',{style:{display:'contents'}});let mem=null,mq='',edit=null,sure=null;
 const memSend=d=>link.send('memoryPage',d),same=()=>({kind:mem?.kind||'',search:mq}),memShut=()=>{mem=null;mq='';edit=sure=null;clear(memBox)};
 const MK={fact:['What you told me','You asked me to remember these.'],learned:['What I learned','Folders, wishes and habits.'],viewer:['Viewers','Notes from shows. A viewer can also type !forgetme.'],talk:['Our talks','Search for a word to find old sentences.']};
 const drawMem=()=>{if(!mem)return;if(mem.closed){clear(memBox).append(card('Closed for now',{sub:mem.closed}));return}
  const k=mem.kind,find=h('input.find',{type:'search',value:mq,placeholder:k==='talk'?'A word from the talk':'Search','aria-label':'Search',onchange:()=>{mq=find.value;memSend({kind:k,search:mq})}}),key=r=>JSON.stringify([k,r.id]);
  const line=r=>{const id=key(r),ask=k==='viewer'?'Forget '+r.who:'Delete';if(edit===id){const f=h('input.find',{type:'text',value:r.text,maxlength:300,'aria-label':'Correct this memory'}),save=()=>{edit=null;memSend({...same(),do:'edit',id:r.id,text:f.value})};f.addEventListener('keydown',e=>{if(e.key==='Enter')save();if(e.key==='Escape'){e.stopPropagation();edit=null;drawMem()}});queueMicrotask(()=>f.focus());return h('div.mem1',f,h('span.mb',btn('Save',{class:'small',on:save}),btn('Cancel',{class:'small',on:()=>{edit=null;drawMem()}})))}
   return h('div.mem1',h('div',h('p',(r.who?str(r.who,40)+': ':'')+str(r.text,400)),h('small',[r.day,k==='fact'&&r.was?.length?'before: '+str(r.was[0],120):''].filter(Boolean).join(' · '))),k==='talk'?null:h('span.mb',k==='fact'?btn('Correct',{class:'small',on:()=>{edit=id;sure=null;drawMem()}}):null,sure===id?btn('Yes, delete for good',{class:'small danger',on:()=>{sure=null;memSend(k==='viewer'?{...same(),do:'forget',who:r.who}:{...same(),do:'delete',id:r.id})}}):btn(ask,{class:'small',on:()=>{sure=id;drawMem()}}),sure===id?btn('Keep',{class:'small',on:()=>{sure=null;drawMem()}}):null))};
  clear(memBox).append(card('Remember things',{},row('Memory','When this is off, I remember nothing new and use nothing old. Nothing is deleted.',h('button.sw',{type:'button',role:'switch','aria-label':'Memory','aria-checked':String(!!mem.on),onclick:()=>memSend({...same(),do:'on',on:!mem.on})},h('i')))),
   h('div.memk',Object.entries(MK).map(([n,[t]])=>h('button',{type:'button','aria-pressed':String(n===k),onclick:()=>{mq='';edit=sure=null;memSend({kind:n})}},h('b',t),h('small',String(mem.counts?.[n]??0))))),
   k?card(MK[k][0],{sub:MK[k][1],right:find},mem.said?h('p.said',{role:'status'},str(mem.said,200)):null,...(mem.rows||[]).map(line),mem.rows?.length?null:h('p.sub',k==='talk'&&!mq?'Nothing is shown until you search.':'Nothing here.'),mem.more?h('p.sub',mem.more+' more. Search to find them.'):null):h('p.sub','Choose one to open it. Until then nothing is shown.'))};
 link.on('memoryPage',d=>{if(!d||store.get('page')!=='memory')return;mem=d;drawMem()});
 const tikBox=h('div',{style:{display:'contents'}});let tik={state:'disconnected',last:'none yet',gifts:0,follows:0,shares:0,subs:0,viewers:0,queue:0,review:[]};
 const tikAsk=t=>{if(!link.send('question',t))toast('Maya is not connected.')};
 const drawTik=()=>clear(tikBox).append(card('TikTok',{sub:'Connect reads the local TikFinity feed. This never starts a stream and never posts chat.',right:h('span.tag',tik.state)},
  row('TikFinity',tik.connected?'Connected':'No active connection',null),
  row('Maya',(tik.chat?'Chat on':'Chat off')+' · '+(tik.spoken||0)+' spoken · '+(tik.result||'Waiting'),null),
  row('Last event',tik.last,null),
  row('Counts','Gifts '+tik.gifts+' · follows '+tik.follows+' · shares '+tik.shares+' · subs '+tik.subs+' · viewers '+(tik.viewers||'unknown')+' · comments '+(tik.comments||0),null),
  h('div.tikbtns',btn('Connect TikTok',{class:'main',on:()=>tikAsk('Connect TikTok')}),btn('Status',{class:'small',on:()=>tikAsk('TikTok status')}),btn(tik.chat?'Chat off':'Chat on',{class:'small',on:()=>tikAsk(tik.chat?'TikTok chat off':'TikTok chat on')}),btn('Test TikTok',{class:'small',on:()=>tikAsk('Test TikTok')}),btn('Pause',{class:'small',on:()=>tikAsk('Pause TikTok')}),btn('Resume',{class:'small',on:()=>tikAsk('Resume TikTok')}),btn('Disconnect',{class:'small',on:()=>tikAsk('Disconnect TikTok')}),btn('Captions',{class:'small',on:()=>tikAsk('TikTok captions')}),btn('Stop',{class:'small danger',on:()=>link.send('interrupt')})),
  ...(tik.review||[]).map(q=>row(str(q.name,32),str(q.text,180),null))));
 const tikRead=raw=>{try{tik={...tik,...JSON.parse(raw)};drawTik()}catch{}};
 drawTik();
 const P={home:()=>'',voice:()=>{if(link.online)studioSend();MayaVoice.start(voiceBox,voiceData(pages),voiceActions(link));return voiceBox},highlights:()=>{if(link.online)studioSend();MayaHighlights.start(highBox,highlightsData(pages),{...highlightsActions(link),copyTime:async t=>{try{await navigator.clipboard.writeText(t)}catch{}}});return highBox},performance:()=>{MayaPerformance.start(perfBox,performanceData(pages),{});return perfBox},memory:()=>{memShut();if(link.online)memSend({});return page('Memory','It stays on this PC. The health log is separate and is not shown here.',memBox)},studio:()=>page('Stream','You start and end the stream yourself. TikTok hosting does not need OBS.',checkBox,tikBox,sceneBox,(drawPrac(),pracBox)),care:()=>care.page(),settings:()=>page('Settings','Your preferences stay on this PC.',studioBox,
  card('Picture',{},row('Quality','High looks best. Low is for a busy PC.',choice('preset',[['low','Low'],['balanced','Balanced'],['high','High']],{label:'Quality'})),row('Lines of light','Fewer lines look calmer',slider('density',{label:'Lines of light',unit:' %'})),row('Save power while gaming','Uses almost nothing of the graphics card while you play',toggle('savegame','Save power while gaming')),row('Less movement','Slower and smaller waves',toggle('calm','Less movement'))),
  card('Text',{},row('Text size','',slider('font',{min:85,max:140,unit:' %',label:'Text size'})),row('Stronger contrast','Brighter text and lines',toggle('bright','Stronger contrast')),row('Subtitles','Shows what she says',toggle('subs','Subtitles')),row('Times in the conversation','',toggle('stamps','Times in the conversation'))),
  card('Classic window',{sub:'The window of Maya 3.1, with the visualizer, the tools, the armory and all other panels. They move over here one by one.'},row('Open it here','Only one of the two can be open at a time. The way back is at the bottom right.',btn('Open',{class:'small',on:()=>location.assign('/classic/')}))))}
 function box(){const W=innerWidth,H=innerHeight,z=+getComputedStyle(root).zoom||1,sd=(wide()?212:76)*z,home=store.get('page')==='home',tk=home&&store.get('talk')&&W>=760?(store.get('talkFull')?Math.min(860*z,W-sd-330*z):372*z):0,w=W-tk-sd;root.classList.toggle('tight',home?w<250*z:W-sd<860*z);return{mid:[(sd+w/2)/W,.56],size:[Math.min(w*.52,720*z),Math.min(H*.21,w*.24)],l:sd,w}}
 let pip=null;const stage=$('#stage')
 function place(now){if(pip)return;const p=box();spirit.place(p.mid,p.size,now||store.get('calm'));root.style.setProperty('--cx',(p.l+p.w/2)+'px');root.style.setProperty('--cw',Math.max(280,p.w-40)+'px');const off=store.get('page')!=='home';spirit.hidden=off;canvas.style.opacity=off?0:'';if(!off)spirit.kick()}
 let shown='home';store.on('page',p=>{if(!P[p])p='home';if(p==='settings'&&link.online)studioSend();if(p==='studio'&&link.online)link.send('streamSet',{look:true});if(shown==='care'&&p!=='care')care.left();if(shown==='memory'&&p!=='memory')memShut();shown=p;for(const b of side.querySelectorAll('.nav[data-k]')){const on=b.dataset.k===p;b.classList.toggle('on',on);on?b.setAttribute('aria-current','page'):b.removeAttribute('aria-current')}root.dataset.page=p;scope(()=>clear(main).append(P[p]()));if(p!=='studio')talk.append(pracBox);main.scrollTop=0;place()})
 store.on('talk',v=>{root.classList.toggle('notalk',!v);$('.talkb',top).setAttribute('aria-pressed',v);place();if(v)end()});store.on('side',()=>place(),false);addEventListener('resize',()=>{fold();place(true)})
 function quality(){const p=gaming&&store.get('savegame')?'gaming':store.get('preset');if(p!==spirit.presetName)spirit.preset(p);root.classList.toggle('light',p==='low'||p==='gaming');spirit.density(store.get('density')/100)}for(const k of['preset','density','savegame'])store.on(k,quality)
 store.on('font',v=>{root.style.setProperty('--fs',v/100);root.style.zoom=v/100;place()});store.on('calm',v=>{root.classList.toggle('calm',v);spirit.calm(v)});store.on('bright',v=>root.classList.toggle('bright',v))
 /* ---- small window that stays on top ---- */
 const popOut=async()=>{if(pip){pip.close();return}if(!window.documentPictureInPicture){toast('This browser cannot keep her on top. Chrome or Edge can.',{icon:'warn'});return}try{pip=await documentPictureInPicture.requestWindow({width:360,height:200});const s=pip.document.body.style;s.margin='0';s.background='#070a16';s.overflow='hidden';canvas.style.width='100vw';canvas.style.height='100vh';canvas.style.display='block';pip.document.body.append(canvas);const f=()=>spirit.place([.5,.5],[pip.innerWidth*.5,pip.innerHeight*.28],true);f();pip.addEventListener('resize',f);pip.addEventListener('pagehide',()=>{canvas.style.width=canvas.style.height=canvas.style.display='';pip=null;stage.append(canvas);place(true)});spirit.hidden=false;canvas.style.opacity='';spirit.kick()}catch{pip=null;toast('The small window could not be opened.',{icon:'warn'})}}
 addEventListener('keydown',e=>{const c=e.ctrlKey||e.metaKey,k=e.key.toLowerCase();if(c&&!e.altKey&&k==='j'){e.preventDefault();store.flip('talk')}else if(c&&k==='b'){e.preventDefault();store.flip('side')}else if(e.altKey&&!c&&(k==='1'||k==='2')){e.preventDefault();go(k==='1'?'home':'settings')}else if(e.key==='Escape'){if(openP)shutP();else link.send('interrupt')}else if(e.key==='/'&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)&&store.get('page')==='home'){e.preventDefault();inp.focus()}})
 drawTop();label();place(true);spirit.start();link.open()
}

return{boot}})();
M['live-app.js'].boot();
