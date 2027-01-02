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
const $=(s,r=document)=>r.querySelector(s),clear=e=>{e.replaceChildren();return e},fill=(e,...kids)=>{e.replaceChildren(...kids.flat(9).filter(k=>k!=null&&k!==false));return e}
/* one line style for all icons, 24 by 24 */
const I={pulse:'M3 12h4l3-7 4 14 3-7h4',home:'M4 11 12 4l8 7M6 10v9h12v-9M10 19v-5h4v5',studio:'M12 12m-2 0a2 2 0 1 0 4 0 2 2 0 1 0-4 0M8 16a5.6 5.6 0 0 1 0-8M16 8a5.6 5.6 0 0 1 0 8M5.2 18.8a9.6 9.6 0 0 1 0-13.6M18.8 5.2a9.6 9.6 0 0 1 0 13.6',person:'M12 4c.8 4.5 3.500 7.200 8 8-4.500.8-7.200 3.500-8 8-.8-4.500-3.500-7.200-8-8 4.500-.8 7.200-3.500 8-8',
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

return{$,btn,card,choice,clear,dialog,fill,h,ibtn,icon,page,row,scope,slider,store,time,toast,toggle}})();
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
M['desk.js']=(()=>{
// Maya Studio. Everything here comes from desk.py, twice a second while this page is open. Nothing is counted or guessed here.
const {h, clear, page, btn, icon, store}=M['kit.js'];
const MICS = [['usual', 'Usual', 'Say my name, then go on without it for a moment'], ['open', 'Open', 'I listen all the time, no name needed'], ['name', 'Only my name', 'I answer after “Hey Maya”'], ['key', 'Only the key', 'I answer when you press the talk key'], ['off', 'Off', 'My ears are off'], ['viewers', 'To viewers', 'You talk to your viewers. I stay out of it until you switch back'], ['private', 'Private', 'Your microphone in OBS goes off, and I answer here in writing']]
const STATE = {idle: 'Waiting', listening: 'Listening', thinking: 'Thinking', speaking: 'Speaking', researching: 'Looking it up', executing: 'Working', error: 'Something went wrong', interrupted: 'Interrupted', sleeping: 'Asleep'}
const KIND = {queued: 'waits', answered: 'answered', ignored: 'ignored', expired: 'too old', skipped: 'skipped', filtered: 'held back'}
const KEYN = {private: 'Private talk', deafen: 'Talk to viewers', robin: 'Your microphone for viewers', mute: 'Mute Maya', skip: 'Skip this line', auto: 'Maya hosts', afk: 'AFK and back', emergency: 'Emergency stop'}
const FACE = {happy: 'Happy', laughing: 'Laughing', smug: 'Smug', shocked: 'Shocked', angry: 'Annoyed', blush: 'Shy', thinking: 'Curious', sad: 'Sad'}
const str = (x, n = 300) => typeof x === 'string' ? x.slice(0, n) : typeof x === 'number' ? String(x) : ''
const ago = s => s < 60 ? s + ' s' : Math.round(s / 60) + ' min'

function desk(link) {
  let d = null, said = '', saidT = 0, where = 'all', catching = '', fixing = 0, talkSaid = '', waitSaid = false, tk = {}
  const words = {}, order = t => { if (!t) return; if (d?.private) return told('End the private talk first.'); link.send('question', t) ? told('Sent: ' + t) : told('Maya is not connected.') }
  const act = (what, value = true) => link.send('deskSet', {[what]: value})
  const sections = {}
  // A part is drawn anew only when it changed, and never under a finger or a cursor.
  let down = false
  addEventListener('pointerdown', () => { down = true }, true)
  for (const k of ['pointerup', 'pointercancel']) addEventListener(k, () => { down = false }, true)
  function part(name, title, draw, o = {}) {
    const body = h('div.dkb'), key = 'dk_' + name, head = h('button.dkh', {type: 'button', 'aria-expanded': 'true', onclick: () => { s.shut = !s.shut; keep(); paint() }}, h('h2', title), h('span.dkx'), icon('down', 16))
    const el = h('section.card.dk.dk-' + name, {class: o.small ? '' : 'more'}, head, body), s = sections[name] = {el, body, draw, sig: null, shut: shut().includes(name)}
    if (name === 'line') body.addEventListener('click', () => { s.free = Date.now() + 1500 })
    const paint = () => { el.classList.toggle('shut', s.shut); head.setAttribute('aria-expanded', String(!s.shut)) }
    const keep = () => store.set('deskshut', Object.keys(sections).filter(k => sections[k].shut).join(' '))
    s.note = head.querySelector('.dkx'); paint(); return el
  }
  // Robin picks a message. One that still waits goes first; any other is brought up by Robin, and her line is checked like every other
  const answer = r => {
    const waits = (d?.line || []).find(x => x.who === r.who && x.text === r.text)
    if (waits ? act('first', waits.id) : act('topic', ('Answer ' + str(r.who, 40) + ', who wrote this in the chat: ' + str(r.text)).slice(0, 200))) told('She answers ' + r.who + ' next.')
  }
  const shut = () => str(store.get('deskshut')).split(' ')
  const show = (name, data, note = '') => {
    const s = sections[name], sig = JSON.stringify([data, note])
    if (s.sig === sig) return
    if (s.body.contains(document.activeElement) && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || down && s.body.matches(':hover')) return
    if (['chat', 'line'].includes(name) && s.sig && s.body.matches(':hover') && s.tab === where && !(s.free > Date.now())) { s.note.textContent = 'holds still while you point'; return }
    s.tab = where
    const at = s.body.contains(document.activeElement) ? document.activeElement.getAttribute('aria-label') || document.activeElement.textContent : null, lists = () => [s.body, ...s.body.querySelectorAll('.dkscroll')], tops = lists().map(e => [e.scrollTop, e.scrollHeight - e.scrollTop - e.clientHeight < 30])
    s.sig = sig; s.note.textContent = note; clear(s.body).append(...s.draw(data).flat(9).filter(x => x != null && x !== false))
    lists().forEach((e, n) => { const [top, low] = tops[n] || [0, true]; e.scrollTop = e.classList.contains('dkend') && low ? 1e6 : top })
    if (at) [...s.body.querySelectorAll('button')].find(b => (b.getAttribute('aria-label') || b.textContent) === at)?.focus({preventScroll: true})
  }
  const line = (left, main, sub, ...right) => h('div.dkl', left, h('div.dkt', h('p', main), sub && h('small', sub)), ...right)
  const small = (t, go, cls = '') => btn(t, {class: 'small ' + cls, on: go})
  const sw = (name, on, go) => h('button.sw', {type: 'button', role: 'switch', 'aria-label': name, 'aria-checked': String(!!on), onclick: go}, h('i'))
  const choose = (k, v) => act('choose', {[k]: v})
  const pair = (name, sub, ctl) => h('div.row', h('div.rt', h('b', name), sub && h('small', sub)), ctl)
  const slide = (k, name, min, max, step, say) => { const out = h('output', say(d.set[k])), r = h('input', {type: 'range', min, max, step, 'aria-label': name, oninput: () => { out.textContent = say(+r.value); r.style.setProperty('--p', (r.value - min) / (max - min) * 100 + '%') }, onchange: () => { choose(k, +r.value); r.blur() }}); r.value = d.set[k]; r.style.setProperty('--p', (d.set[k] - min) / (max - min) * 100 + '%'); return h('div.slide', r, out) }

  /* ---- always in reach ---- */
  const bar = h('div.dkbar'), note = h('p.dknote', {role: 'status'})
  const big = (name, ic, label, on, go, o = {}) => h('button.dkbtn', {type: 'button', class: (on ? 'on ' : '') + (o.cls || ''), 'aria-pressed': o.plain ? null : String(!!on), disabled: !!o.off, title: o.tip || null, onclick: go}, icon(ic, 20), h('span', label), d.keys.on && d.set.keys[name] && !d.keys.taken.includes(name) ? h('kbd', d.set.keys[name]) : null)
  let barSig = ''
  const drawBar = () => {
    const sig = JSON.stringify([d.show, d.away, d.paused, d.mute, d.deaf, d.private, d.robin, d.keys, d.set.keys, d.obs.on]); if (sig === barSig || down && bar.matches(':hover')) return; barSig = sig
    clear(bar).append(
      h('div.dkslot', d.show ? big('end', 'stop', 'End show', false, () => act('end'), {plain: true}) : h('div.dkstart', h('small', 'Start'), small('Twitch', () => act('start', 'twitch')), small('TikTok', () => act('start', 'tiktok')), small('Practice', () => act('start', 'practice')))),
        big('pause', d.paused ? 'play' : 'pause', d.paused ? 'Go on' : 'Pause', d.paused, () => act(d.paused ? 'resume' : 'pause'), {off: !d.show}),
        big('auto', 'star', 'Maya hosts', d.away, () => act('auto'), {off: !d.show, tip: 'She carries the show alone, without a word about it'}),
        big('afk', 'clock', d.away ? 'I’m back' : 'AFK', false, () => act('afk'), {off: !d.show, plain: true, tip: 'You leave, and she takes over'}),
      big('mute', d.mute ? 'mute' : 'sound', d.mute ? 'Maya is muted' : 'Mute Maya', d.mute, () => act('mute')),
        big('deafen', d.deaf ? 'micoff' : 'mic', d.deaf ? 'She stays out' : 'Talk to viewers', d.deaf, () => act('deafen'), {tip: 'She does not answer you until you switch back. “Stop” still works'}),
        big('robin', d.robin.muted ? 'micoff' : 'mic', !d.robin.known ? 'Your mic: OBS is off' : d.robin.muted ? 'You are muted' : 'Mute yourself', d.robin.muted, () => act('robin'), {off: !d.robin.known, tip: 'Your microphone in OBS. She still hears you'}),
        big('private', 'lock', 'Private', d.private, () => act('private'), {tip: 'Viewers do not hear you, and she answers here in writing'}),
      big('skip', 'right', 'Skip line', false, () => act('skip'), {plain: true}), big('clear', 'close', 'Empty the line', false, () => act('clear'), {plain: true, tip: 'Everything that waits is dropped. Gifts keep their thanks'}), big('emergency', 'warn', 'Emergency stop', false, () => act('emergency'), {plain: true, cls: 'stop'}))
  }

  /* ---- the parts ---- */
  const field = h('input.find', {type: 'text', maxlength: 200, placeholder: 'A subject for her next line', 'aria-label': 'A subject for her next line'})
  const topic = () => { if (field.value.trim() && act('topic', field.value.trim())) field.value = '' }
  field.addEventListener('keydown', e => { if (e.key === 'Enter') topic() })
  const lights = s => h('div.dklights', s.map(([t, on, bad]) => h('span', {class: on ? bad ? 'bad' : 'on' : ''}, h('i'), t)))
  for (const _ of [
    part('now', 'Right now', x => [
      h('div.dkstate', {class: x.state}, h('i'), h('b', x.hushed ? 'Silent after a stop' : x.mute && x.state === 'speaking' ? 'Muted' : STATE[x.state] || x.state), h('span', x.showname || 'No show is running')),
      lights([['Hosts alone', x.away], ['Paused', x.paused], ['Muted', x.mute], ['Stays out', x.deaf], ['Private', x.private], ['Twitch', x.twitch], ['TikTok ' + (x.tik === 'live' ? '' : x.tik === 'waiting' || x.tik === 'connecting' ? '(looking)' : ''), ['live', 'waiting', 'connecting'].includes(x.tik)], ['OBS', x.obs], ['On air', x.live, true], ['Recording', x.rec, true]]),
      x.quiet ? h('p.dkquiet', h('b', 'Why she is quiet '), x.quiet) : null,
      x.says ? line(h('em', 'Says'), x.says) : null, x.next ? line(h('em', 'Next'), x.next, 'Ready. It is said when there is a pause, unless something else comes first') : null,
      ...x.heard.map(r => line(h('em', 'You'), r.text, r.why)),
      x.fixed.length ? h('p.dkp', h('b', 'Last problems '), h('small.dkago', x.fixed.map(f => f.at + ' ' + f.what).join('. '))) : null,
      x.model ? h('p.dkp', h('small.dkago', 'Her brain: ' + x.model)) : null], {small: true}),
    part('draft', 'Look at it first', x => x.length ? x.map(r => { const t = h('textarea', {rows: 2, maxLength: 400, 'aria-label': 'Her line, you can change it'}); t.value = r.text; return h('div.dkdraft', h('small', 'To ' + (r.to || 'chat')), t, h('div.acts', small('Say it', () => { t.blur(); act('draft', {id: r.id, do: 'ok', text: t.value}) }, 'main'), small('Another one', () => { t.blur(); act('draft', {id: r.id, do: 'again'}) }), small('Skip', () => { t.blur(); act('draft', {id: r.id, do: 'skip'}) }))) }) : [h('p.sub', 'Her next line to the chat appears here before anybody hears it. You have 20 seconds. Without an answer it is dropped, only thanks for gifts are said.')], {small: true}),
    part('talk', 'Private talk', x => [h('p.sub', 'Viewers do not hear you through OBS, and nobody hears her. Nothing of this is kept: it is gone when you end it.'), ...x.map(r => h('p.dkp', {class: r.who === 'Maya' ? 'her' : ''}, h('b', r.who + ' '), r.text))], {small: true}),
    part('line', 'Who waits', x => [h('div.dkask', field, small('Bring it up', topic)), ...(x.length ? x.map(r => line(h('span.tag', r.rank), h('b', r.who), r.text, h('small.dkago', ago(r.waits)), small('First', () => act('first', r.id)), small('Skip', () => act('drop', r.id)))) : [h('p.sub', 'Nobody waits.')])], {small: true}),
    part('chat', 'Chat and gifts', x => [h('div.seg', [['all', 'All'], ['twitch', 'Twitch'], ['tiktok', 'TikTok'], ['gifts', 'Gifts']].map(([k, t]) => h('button', {type: 'button', 'aria-checked': String(where === k), role: 'radio', onclick: () => { where = k; draw() }}, t))),
      ...(x.length ? x.map(r => line(h('span.tag.dks', {class: r.state}, KIND[r.state] || r.state), h('b', r.who), [r.kind === 'chat' ? '' : r.kind, r.text].filter(Boolean).join(': ') + (r.why ? ' (' + r.why + ')' : ''), h('small.dkago', ago(r.ago)), r.text && ['chat', 'redeem'].includes(r.kind) ? small(r.state === 'answered' ? 'Again' : 'Answer', () => answer(r)) : null)) : [h('p.sub', 'Nothing yet. People who only join are not listed, and nobody is greeted for it.')])]),
    part('mic', 'How she hears you', x => [
      h('div.dkmics', {role: 'radiogroup', 'aria-label': 'How she hears you'}, MICS.map(([k, t, tip]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.mic === k), onclick: () => act('mic', k)}, h('b', t), h('small', tip)))),
      pair('When you talk into her line', x.finish ? 'She ends it and remembers what you said. A question comes after the sentence, her name or “no, wrong” at the next breath, “stop” at once' : 'She falls silent at once', h('div.seg', [['finish', 'She goes on'], ['stop', 'She stops']].map(([k, t]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.set.talkover === k), onclick: () => choose('talkover', k)}, t)))),
      x.can ? null : h('p.sub', 'The fast ears (RealtimeSTT) are on. They can not hear you while she speaks, so this only works with the usual ears.'),
      pair('How long she waits after your last word', 'Longer when your sentence sounds unfinished', slide('wait', 'How long she waits after your last word', 500, 2000, 50, v => (v / 1000).toFixed(2) + ' s')),
      pair('Quiet moments', 'How long it stays quiet before she starts something herself', slide('calm', 'Quiet moments', 40, 250, 10, v => v === 100 ? 'usual' : v < 100 ? 'shorter, ' + v + ' %' : 'longer, ' + v + ' %')),
      pair('I want to read her lines first', 'Only what she says to the chat, and only while this page is open', sw('I want to read her lines first', x.set.manual, () => choose('manual', !x.set.manual))),
      pair('Recap when I come back', 'Off: she says one short sentence, and you ask “what did I miss?”', sw('Recap when I come back', x.set.recap, () => choose('recap', !x.set.recap)))]),
    part('teach', 'Help her understand you', x => [
      h('p.sub', 'This is what she heard, the newest at the bottom. When something is wrong, press Fix and write what you really said. She remembers it from then on.'),
      h('div.dkscroll.dkend.dkheard', x.spoken.length ? x.spoken.map(r => {
        if (fixing !== r.id) return line(null, r.text, r.fixed ? 'Corrected' : '', small('Fix', () => { fixing = r.id; draw(); sections.teach.body.querySelector('input')?.focus() }))
        const f = h('input.find', {type: 'text', maxlength: 300, 'aria-label': 'What you really said'}); f.value = r.text
        const ok = () => { fixing = 0; f.blur(); act('teach', {id: r.id, text: f.value}); draw() }
        f.addEventListener('keydown', e => { if (e.key === 'Enter') ok(); if (e.key === 'Escape') { e.stopPropagation(); fixing = 0; f.blur(); draw() } })
        return h('div.dkask', f, small('Save', ok, 'main'), small('Cancel', () => { fixing = 0; f.blur(); draw() }))
      }) : h('p.sub', 'Nothing heard yet. Say something to her.')),
      h('p.dkp.dktop2', h('b', 'What you taught her')),
      h('div.dkscroll.dktaught', x.taught.length ? x.taught.map(r => line(null, '“' + r.was + '” means “' + r.right + '”', '', small('Forget', () => act('unteach', r.was)))) : h('p.sub', 'Nothing yet.')),
      h('p.sub', 'Her hearing right now: ' + x.ears + '. To find the one that fits your voice best, close her and open Understand My Voice.bat in the Maya-5.0 folder.')]),
    part('play', 'Games and songs', x => {
      const ask = (t, say, cls = '', off = false) => { const e = small(t, () => say && order(say()), cls); e.disabled = off; return e }
      const box = (k, label, tip) => { const f = h('input.find', {type: 'text', maxlength: 60, placeholder: tip, 'aria-label': label, 'data-k': k, oninput: () => { words[k] = f.value }}); f.value = words[k] || ''; f.addEventListener('keydown', e => { if (e.key === 'Enter') f.nextElementSibling?.click() }); return f }
      const get = k => str(words[k], 60).replace(/[.!?"<>]+/g, ' ').trim(), take = (k, f) => () => { const t = get(k); words[k] = ''; setTimeout(() => { for (const i of sections.play.body.querySelectorAll('input')) i.value = words[i.dataset.k] || '' }, 0); return t && f(t) }, off = !x.on, no = !x.on
      return [
        h('p.dkp', h('b', 'Games'), ' ', h('small.dkago', x.on ? x.game ? 'One is running' : 'Viewers play by commenting' : 'On TikTok and in the simulator')),
        h('div.dkplay', ask('Quiz', () => 'start quiz', '', off), ask('Guess the word', () => 'start word game', '', off), ask('Boss fight', () => 'start boss fight', '', off), ask('Battle', () => 'battle', '', off), ask('Surprise me', () => 'start a game', '', off), ask('Stop the game', () => 'stop the game', 'danger', no)),
        h('div.dkask.dktop2', box('battle', 'Your own battle', 'Your own battle: cats or dogs'), ask('Start', take('battle', t => { const m = /^(.+?)\s+(?:or|vs\.?|against|eller)\s+(.+)$/i.exec(t); if (!m) { told('Write two things with “or” between them, like: cats or dogs.'); words.battle = t; return '' } return 'battle ' + m[1] + ' or ' + m[2] }), '', off)),
        h('p.dkp.dktop2', h('b', 'On the screen')),
        h('div.dkplay', ask('Top gifters', () => 'show top gifters', '', no), ask('Goal: followers', () => { const n = parseInt(get('goal')); return 'set a goal of ' + (n > 0 ? n : 25) + ' followers' }, '', no), ask('Goal: likes', () => { const n = parseInt(get('goal')); return 'set a goal of ' + (n > 0 ? n : 5000) + ' likes' }, '', no), ask('No goal', () => 'remove the goal', '', no)),
        h('div.dkask.dktop2', box('goal', 'How many for the goal', 'How many for the goal, for example 50')),
        h('p.dkp.dktop2', h('b', 'Songs')),
        h('div.dkplay', ask('Sing a song', () => 'sing a song', 'main'), ask('Her newest song', () => 'sing your new song'), ask('Which songs?', () => 'which songs do you know'), h('button.btn.small.danger', {type: 'button', onclick: () => act('skip')}, 'Stop singing')),
        h('div.dkask.dktop2', box('song', 'A song by name', 'A song by name: Pixel Purr'), ask('Sing it', take('song', t => 'sing ' + t))),
        h('div.dkask', box('write', 'A new song about', 'A new song about: pizza'), ask('Write it', take('write', t => 'write a song about ' + t)))]
    }),
    part('obs', 'OBS', x => x.on ? [
      x.scenes.length ? h('div.dkscenes', x.scenes.map(s => h('button', {type: 'button', 'aria-pressed': String(s === x.scene), onclick: () => act('scene', s)}, s))) : null,
      ...x.sounds.map(r => pair(r.name, r.muted ? 'Viewers do not hear it' : 'Viewers hear it', sw(r.name, !r.muted, () => act('sound', {name: r.name, muted: !r.muted})))),
      x.frames.fps !== undefined ? h('p.sub', x.frames.fps + ' pictures a second · ' + x.frames.late + ' late · ' + x.frames.dropped + ' of ' + x.frames.total + ' dropped on the way to the stream') : null,
      pair('Scene for AFK', 'It comes when you leave and goes when you are back', (() => { const s = h('select', {'aria-label': 'Scene for AFK', onchange: () => { choose('afkscene', s.value); s.blur() }}, h('option', {value: ''}, 'Change nothing'), x.scenes.map(n => h('option', {value: n}, n))); s.value = x.scenes.includes(x.afk) ? x.afk : ''; return h('div.pick', s, icon('down', 14)) })())] : [h('p.sub', 'OBS is not connected. Open it, and I find it within some seconds. Sound and scenes in TikTok LIVE Studio can only be changed there.')]),
    part('face', 'Her face', x => [h('p.sub', 'The face shows in VTube Studio. With “Hear it” she says one line with it, but not while viewers could hear it.'), h('div.dkfaces', x.map(f => h('span', small(FACE[f] || f, () => act('face', f)), h('button.dkear', {type: 'button', 'aria-label': 'Hear ' + (FACE[f] || f), title: 'Hear it', onclick: () => act('hear', f)}, icon('sound', 15)))))]),
    part('speed', 'How fast she is', x => {
      const t = (k, name, sub) => h('div.dkn', h('small', name), h('b', x.clock[k] ? x.clock[k].last + ' s' : '–'), h('small', x.clock[k] ? 'usually ' + x.clock[k].middle + ' s' : sub))
      const n = (name, v, sub = '') => h('div.dkn', h('small', name), h('b', v), h('small', sub))
      return [h('div.dknums', t('hear', 'Writing down your words', 'not measured yet'), t('token', 'Her first word is thought', 'not measured yet'), t('sound', 'You hear her', 'not measured yet'), t('whole', 'The whole answer', 'not measured yet'),
        n('Messages', String(x.counts.received || 0), (x.counts.answered || 0) + ' answered, ' + (x.counts.skipped || 0) + ' not'), n('Waiting', String(x.waits)), n('Longest silence', x.silence ? x.silence + ' s' : '–', 'in this show'),
        x.pc.cpu !== undefined ? n('Processor', Math.round(x.pc.cpu) + ' %') : null, x.pc.ram !== undefined ? n('Memory', Math.round(x.pc.ram) + ' %') : null, x.pc.vram !== undefined ? n('Graphics memory', x.pc.vram.toFixed(1) + ' GB', x.pc.vram_total ? 'of ' + x.pc.vram_total.toFixed(0) : '') : null)]
    }),
    part('keys', 'Keys', x => [
      pair('Talk key', catching === 'talk' ? 'Press the key you want, or a side button of your mouse. Esc changes nothing' : x.told || 'Press it once and talk. It always works', h('span.mb', h('button.dkkey', {type: 'button', 'aria-label': 'Talk key', class: catching === 'talk' ? 'wait' : '', onclick: () => { catching = catching === 'talk' ? '' : 'talk'; draw() }}, catching === 'talk' ? 'Press a key…' : x.talk[0] && !/^Mouse/.test(x.talk[0]) ? x.talk[0] : 'None'),
        x.talk[0] === 'Caps Lock' ? null : small('Back to Caps Lock', () => { catching = ''; choose('talk', 'caps_lock') }))),
      pair('Talk button on the mouse', 'The two buttons at the side', h('div.seg', [['Mouse4', 'Mouse 4'], ['Mouse5', 'Mouse 5'], ['none', 'None']].map(([k, t]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.mouse === k), onclick: () => choose('talkmouse', k)}, t)))),
      pair('When they work', x.on ? 'They work right now' : 'They are asleep, so other programs can use them', h('div.seg', [['show', 'During a show'], ['always', 'Always'], ['off', 'Never']].map(([k, t]) => h('button', {type: 'button', role: 'radio', 'aria-checked': String(x.when === k), onclick: () => choose('when', k)}, t)))),
      ...Object.entries(KEYN).map(([k, t]) => pair(t, x.clash[k] ? 'OBS uses this key for “' + x.clash[k] + '”, so I leave it alone. Choose another one' : x.taken.includes(k) ? 'Another program holds this key. Choose another one' : '', h('span.mb', h('button.dkkey', {type: 'button', 'aria-label': 'Key for ' + t, class: catching === k ? 'wait' : '', onclick: () => { catching = catching === k ? '' : k; draw() }}, catching === k ? 'Press a key…' : x.keys[k] || 'None'), x.keys[k] ? small('Remove', () => { catching = ''; choose('keys', {[k]: ''}) }) : null))),
      h('p.sub', 'Your safety keys (Ctrl+Alt+F9, F10 and F12) stay as they are and always work.')])
  ]);
  addEventListener('keydown', e => {
    if (!catching || store.get('page') !== 'desk') return
    e.preventDefault(); e.stopPropagation()
    if (e.key === 'Escape') { catching = ''; return draw() }
    if (catching === 'talk') {
      if (['ControlLeft', 'AltLeft', 'AltRight', 'ShiftLeft', 'MetaLeft', 'MetaRight'].includes(e.code)) return        // hold one of them and press another key
      const c = e.code, side = {ControlRight: [163, 'Right Ctrl'], ShiftRight: [161, 'Right Shift']}[c]
      const plain = c.replace(/^(Key|Digit|Arrow)/, '').replace(/^Numpad/, 'Num ').replace(/([a-z])([A-Z])/g, '$1 $2'), sign = /^(Backquote|Backslash|Bracket|Semicolon|Quote|Comma|Period|Slash|Minus|Equal|Intl)/.test(c) && /^[^:<>]$/.test(e.key) ? e.key.toUpperCase() : plain || 'Key ' + e.keyCode
      const mods = side ? 0 : (e.altKey ? 1 : 0) + (e.ctrlKey ? 2 : 0) + (e.shiftKey ? 4 : 0), name = side ? side[1] : [mods & 2 && 'Ctrl', mods & 1 && 'Alt', mods & 4 && 'Shift', sign].filter(Boolean).join('+')
      catching = ''; talkSaid = ''; waitSaid = true; choose('talk', c === 'CapsLock' ? 'caps_lock' : 'key:' + mods + ':' + (side ? side[0] : e.keyCode) + ':' + name.slice(0, 24)); return draw()
    }
    if (['Control', 'Alt', 'Shift', 'Meta', 'AltGraph'].includes(e.key)) return
    const c = e.code, k = /^F\d+$/.test(c) ? c : /^Key[A-Z]$/.test(c) ? c[3] : /^Digit\d$/.test(c) ? c[5] : /^Numpad\d$/.test(c) ? 'Num' + c[6] : ''
    const name = catching; catching = ''
    if (k) choose('keys', {[name]: [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', k].filter(Boolean).join('+')}); else told('That key does not work here.')
    draw()
  }, true)

  addEventListener('mousedown', e => { if (catching !== 'talk' || e.button < 3) return; e.preventDefault(); catching = ''; talkSaid = ''; waitSaid = true; choose('talkmouse', e.button === 3 ? 'Mouse4' : 'Mouse5'); draw() }, true)
  for (const k of ['mouseup', 'auxclick']) addEventListener(k, e => { if (e.button > 2 && store.get('page') === 'desk') e.preventDefault() }, true)        // a side button must not leave the page
  const told = t => { if (waitSaid) { waitSaid = false; talkSaid = str(t, 200); if (d) setTimeout(draw, 0) } said = str(t, 400); clearTimeout(saidT); note.textContent = said; note.classList.add('on'); saidT = setTimeout(() => note.classList.remove('on'), 6000) }
  function draw() {
    if (!d) return
    drawBar()
    const tik = d.tiktok
    show('now', {state: d.state, showname: d.showname, hushed: d.hushed, mute: d.mute, away: d.away, paused: d.paused, deaf: d.deaf, private: d.private, twitch: d.twitch, tik, obs: d.obs.on, live: d.obs.live, rec: d.obs.recording, says: d.says, next: d.next, heard: d.robinsaid.slice(0, 3).map(r => ({text: r.text, why: r.why})), quiet: !d.show || d.state === 'speaking' || !d.quiet ? '' : d.quiet.why && d.quiet.since > 6 ? d.quiet.why : d.silence > 45 ? 'She looks for something good to say. Nothing is in the way.' : '', fixed: d.quiet?.last || [], model: d.quiet?.model || ''})
    sections.draft.el.hidden = !d.set.manual; sections.talk.el.hidden = !d.private
    const ids = d.drafts.map(r => [r.id, r.text]); if (JSON.stringify(ids) !== sections.draft.ids) { sections.draft.ids = JSON.stringify(ids); sections.draft.sig = null; if (!ids.length) document.activeElement?.closest?.('.dk-draft') && document.activeElement.blur(); show('draft', d.drafts, ids.length ? 'now' : '') }
    show('talk', d.talk)
    show('line', d.line, d.line.length ? String(d.line.length) : '')
    show('chat', d.trail.filter(r => where === 'all' || where === 'gifts' ? where === 'all' || !['chat', 'redeem'].includes(r.kind) : where === 'tiktok' ? r.where === 'tiktok' : ['cohost', 'twitch'].includes(r.where)).slice(0, 25).map(r => ({...r, ago: r.ago < 60 ? Math.floor(r.ago / 5) * 5 : r.ago})))
    sections.chat.was !== where && (sections.chat.was = where, sections.chat.sig = null)
    show('mic', {mic: d.mic, set: d.set, finish: d.set.talkover === 'finish', can: d.can.finish})
    show('teach', {spoken: (d.spoken || []), taught: d.taught || [], ears: d.ears || '', fixing})
    show('play', {on: !!(tk.on || tk.testing) || d.show === 'tiktok', game: !!tk.game})
    show('obs', {...d.obs, afk: d.set.afkscene})
    show('face', d.faces)
    show('speed', {clock: d.clock, counts: d.counts, silence: d.silence, pc: Object.fromEntries(Object.entries(d.pc).map(([k, v]) => [k, Math.round(v * 10) / 10])), waits: d.line.length})
    show('keys', {keys: d.set.keys, when: d.set.when, on: d.keys.on, taken: d.keys.taken, clash: d.keys.clash || {}, talk: d.keys.talk || [], mouse: d.set.talkmouse, catching, told: talkSaid})
  }
  // Each box has one place. Only the width of the window changes the number of columns, never what stands in a box
  const ROOMS = {3: [['now', 'draft', 'talk', 'line', 'chat'], ['mic', 'teach'], ['play', 'obs', 'face', 'speed', 'keys']], 2: [['now', 'draft', 'talk', 'line', 'chat', 'obs'], ['play', 'mic', 'teach', 'face', 'speed', 'keys']], 1: [['now', 'draft', 'talk', 'line', 'play', 'mic', 'teach', 'chat', 'obs', 'face', 'speed', 'keys']]}
  const grid = h('div.dkgrid')
  let many = 0
  const arrange = () => { const w = grid.clientWidth, n = store.get('desksmall') || w && w < 800 ? 1 : w && w < 1180 ? 2 : 3; if (n === many) return; many = n; clear(grid).append(...ROOMS[n].map(c => h('div.dkcol', c.map(k => sections[k].el)))) }
  new ResizeObserver(arrange).observe(grid); arrange()
  const tiny = btn('', {class: 'small', on: () => store.flip('desksmall')})
  const el = page('Maya Studio', 'Only you see this page. Nothing on it goes to the stream.', h('div.dktop', bar, note, tiny), grid)
  el.classList.add('deskpage')
  store.on('desksmall', v => { arrange(); el.classList.toggle('tiny', v); tiny.lastChild ? tiny.lastChild.textContent = v ? 'Show everything' : 'Small view' : tiny.append(h('span', v ? 'Show everything' : 'Small view')) })
  link.on('tiktok', x => { if (x && typeof x === 'object') { tk = {...tk, ...x}; if (d && el.isConnected) draw() } })
  link.on('desk', x => { if (x && typeof x === 'object' && x.set) { d = x; if (el.isConnected) draw() } }).on('deskSaid', t => told(t))
    .on('online', on => { el.classList.toggle('gone', !on); if (on && el.isConnected) act('watch', true) }).on('hello', () => { if (el.isConnected) act('watch', true) })
  return {el, open: () => { act('watch', true); setTimeout(draw, 0) }, left: () => { catching = ''; act('watch', false) }}
}

return{desk}})();
M['hub.js']=(()=>{
// What the playground, the Request Center, Discord and the dashboard share: one line to python/playground.py, and the last thing it said. Nothing in here decides what is allowed, the program does.
const {toast,store}=M['kit.js'];
const long=s=>{s=Math.max(0,Math.round(s));return s<90?s+' s':s<5400?Math.round(s/60)+' min':s<172800?Math.floor(s/3600)+' h '+Math.floor(s%3600/60)+' min':Math.floor(s/86400)+' days'}
const ago=t=>t?long(Date.now()/1000-t)+' ago':''
const short=n=>String(n||'').split('/').pop().replace(/-GGUF|:latest$/g,'')
class Hub{
 constructor(link){this.link=link;this.d=null;this.w=null;this.doing={pending:0,notes:[],seen:{}};this.ears={};this.open=new Set
  link.on('play',d=>{this.d=d;this.tell('play')}).on('wishes',d=>{if(d.rows)this.w=d;this.tell('wishes')}).on('doing',d=>{this.doing=d;this.tell('doing')}).on('source',d=>this.tell('source',d)).on('pictures',d=>this.tell('pictures',d)).on('blank',()=>this.tell('blank')).on('section',d=>this.tell('section',d))
   .on('played',d=>{if(d?.said)toast(d.said,{stay:6000})}).on('note',d=>{if(!d)return;if(d.how==='go'){this.go(d.go);return}toast(d.text,{icon:d.how==='bad'?'warn':d.how==='new'?'bell':undefined,stay:7000,act:d.go?['Look',()=>this.go(d.go)]:undefined})}).on('hello',()=>this.watch())}
 on(k,f){(this.ears[k]||=[]).push(f);return this} tell(k,x){for(const f of this.ears[k]||[])f(x)}
 send(x){if(!this.link.send('playground',x))toast('Connect to Maya first.')}
 /** 'play:studio:ID', 'wishes', 'discord': a page, its tab, and what to choose there */
 go(t){const[p,tab,id]=String(t||'').split(':');if(!p)return;this.want={tab,id};store.set('page',p);this.tell('want');if(this.outside?.(p))this.tell('front',p)}
 look(p,on){on?this.open.add(p):this.open.delete(p);this.watch()}
 watch(){if(this.link.online)this.link.send('playground',{do:'watch',pages:[...this.open]})}
}
/* The closed box for a page that she built. It has another address than this window, so it runs in a process of its own. When it stops breathing, it is taken away. */
function boxOf(h,url,o={}){const f=h('iframe.boxed',{title:o.title||'Preview',referrerPolicy:'no-referrer'});f.setAttribute('sandbox','allow-scripts');f.setAttribute('allow','');const e=h('div.boxwrap',f);let beat=0,dead=false,faults=[]
 const hear=x=>{if(x.source!==f.contentWindow||!x.data)return;if(x.data.maya==='beat')beat=Date.now();if(x.data.maya==='fault'&&faults.length<8){faults.push(String(x.data.d).slice(0,200));o.fault?.(faults)}if(x.data.maya==='score')o.score?.(x.data.d)}
 const wins=new Set,listen=()=>{const w=e.ownerDocument.defaultView;if(w&&!wins.has(w)){wins.add(w);w.addEventListener('message',hear)}}
 const t=setInterval(()=>{if(!e.isConnected){if(e.was)end();return}e.was=true;listen();if(beat&&Date.now()-beat>6000)end('This page hung, so it was closed. Maya goes on.')},1000)
 const end=why=>{if(dead)return;dead=true;clearInterval(t);for(const w of wins)w.removeEventListener('message',hear);f.remove();if(why){e.append(h('p.sub',why));o.hung?.()}}
 addEventListener('message',hear);wins.add(window);f.src=url;e.stop=()=>end('Closed.');return e}

return{Hub,ago,boxOf,long,short}})();
M['requests.js']=(()=>{
// The Request Center: what viewers wish for. A click here asks the program, and the program checks that this wish, in this version, still waits. This page alone can allow nothing.
const {h,clear,fill,btn,ibtn,row,card,icon,dialog}=M['kit.js'];
const {ago}=M['hub.js'];
const KIND={website:['Website','globe'],game:['Game','game'],meme:['Meme','image'],quiz:['Quiz','bulb'],research:['Look up','search'],challenge:['Challenge','bolt'],idea:['Idea','bulb'],change:['Change','edit']}
const TABS=[['pending','Pending',['pending']],['approved','Approved',['approved']],['working','In progress',['working']],['ready','Awaiting presentation',['ready']],['done','Completed',['done']],['later','Later',['later']],['rejected','Rejected',['rejected']],['all','History',null]]
const STATE={pending:['Waits for you','yellow'],approved:['Allowed','green'],working:['She works on it','purple'],ready:['Look at it, then show it','blue'],done:['Done','green'],later:['Later','off'],rejected:['Rejected','red'],expired:['Too old','off'],cancelled:['Stopped','off'],failed:['Did not work','red']}
const FROM={Twitch:'#a970ff',TikTok:'#63e8ff',Discord:'#7f8cff',Practice:'#ffc27a'}
function requests(hub){
 const el=h('div.ctl'),tabs=h('div.seg.ctltabs',{role:'tablist','aria-label':'Request Center'}),body=h('div.ctlbody');let tab='pending',from='',kind='',who='',since=0,open=new Set,edit=null
 const lamp=(c,t)=>h('span.lamp',{class:c},h('i'),t)
 const list=(v,rows,label,set)=>h('div.pick',h('select',{'aria-label':label,onchange:e=>set(e.target.value)},rows.map(([k,t])=>{const o=h('option',{value:k},t);if(k===v)o.selected=true;return o})))
 const say=(r,d,x={})=>hub.send({do:d,id:r.id,version:r.version,...x})
 const one=r=>{const[n,ic]=KIND[r.kind]||[r.kind,'dots'],[st,c]=STATE[r.state]||[r.state,'off'],waits=r.state==='pending'||r.state==='later',area=h('textarea.order',{rows:2,maxLength:600,'aria-label':'The order for Maya'});area.value=edit?.id===r.id?edit.text:r.order;area.oninput=()=>{edit={id:r.id,text:area.value}}
  return h('article.wish',{class:r.warn.length?'warned':''},h('header',h('span.wk',icon(ic,18),n),h('b',r.who),h('span.from',{style:{'--c':FROM[r.platform]||'#bfc9e8'}},r.platform),r.practice?h('span.tag.sim','Simulated'):null,h('small',ago(r.at)),h('div.sp'),lamp(c,st)),
   h('blockquote',r.text||'(nothing)'),r.order!==r.text?h('p.why',h('b','Your order: '),r.order):null,r.idea?h('p.why',h('b','Maya would do this: '),r.idea):null,
   ...r.warn.map(w=>h('p.warnline',icon('warn',16),w)),r.also.length?h('p.why','The same from: '+r.also.join(', ')):null,r.similar?.length?h('p.why','Similar wishes wait from: '+r.similar.join(', ')):null,r.why?h('p.why',r.why):null,
   edit?.id===r.id&&waits?h('div.edit',area,h('div.acts',btn('Allow this order',{class:'main',on:()=>{const t=area.value;edit=null;say(r,'approve',{text:t})}}),btn('Only keep the text',{on:()=>{const t=area.value;edit=null;say(r,'edit',{text:t})}}),btn('Cancel',{class:'quiet',on:()=>{edit=null;draw()}}))):
   h('div.acts',waits?[btn('Approve',{class:'main',icon:'check',on:()=>r.warn.length?dialog('Allow this one?',h('p',r.warn.join(' ')),[['No','quiet'],['Allow it','main',()=>{say(r,'approve')}]]):say(r,'approve')}),btn('Edit and approve',{icon:'edit',on:()=>{edit={id:r.id,text:r.order};draw()}}),btn('Reject',{class:'danger',on:()=>say(r,'reject')}),r.state==='pending'?btn('Later',{on:()=>say(r,'later')}):btn('Back to pending',{on:()=>say(r,'pending')})]:null,
    r.state==='working'?btn('Cancel project',{class:'danger',on:()=>hub.send({do:'stop'})}):null,r.creation?btn('Look at it',{class:r.state==='ready'?'main':'',on:()=>hub.go((r.kind==='meme'?'play:memes:':'play:studio:')+r.creation)}):null,['expired','rejected'].includes(r.state)?btn('Back to pending',{class:'small',on:()=>say(r,'pending')}):null,
    h('div.sp'),waits?[ibtn('down','Move down',()=>hub.send({do:'move',id:r.id,up:false})),ibtn('down','Move up',()=>hub.send({do:'move',id:r.id,up:true}),'flip')]:null,ibtn('star',r.star?'No favourite any more':'Favourite',()=>hub.send({do:'star',id:r.id}),r.star?'lit':''),ibtn('bulb','Save as an idea',()=>hub.send({do:'keep',id:r.id})),ibtn('mute','Take no more wishes from this person',()=>hub.send({do:'mute',id:r.id}))),
   h('details',{open:open.has(r.id),ontoggle:e=>{e.target.open?open.add(r.id):open.delete(r.id)}},h('summary','Details'),h('div.facts',[['Needs',{websites:'Create websites',games:'Create games',memes:'Create memes',search:'Look on the internet'}[{website:'websites',change:'websites',game:'games',quiz:'games',meme:'memes',research:'search'}[r.kind]]||'Only talking'],['Work',['website','game','quiz'].includes(r.kind)?'Big: some minutes':r.kind==='change'?'Medium':'Small'],['Version of the order',r.version]].map(([a,b])=>h('div',h('small',a),h('b',String(b))))),...r.history.map(x=>h('p.why',x.what+', '+ago(x.at)+(x.was?': before "'+x.was+'"':'')))))}
 const set=()=>{const s=hub.w.set,num=(k,t,a,b,u)=>row(t,'',h('div.pick',h('input.text.num',{type:'number',min:a,max:b,value:s[k],'aria-label':t,onchange:e=>hub.send({do:'wishes',name:k,value:Math.round(+e.target.value)})}),h('small',u))),sw=(k,t,x)=>row(t,x,h('button.sw',{type:'button',role:'switch','aria-label':t,'aria-checked':String(s[k]),onclick:()=>hub.send({do:'wishes',name:k,value:!s[k]})},h('i')))
  return card('Rules',{class:'rules'},h('details',{open:open.has('set'),ontoggle:e=>{e.target.open?open.add('set'):open.delete('set')}},h('summary','What viewers may wish for, and how often'),sw('natural','Understand wishes without "!"','For example: "Maya, can you make a website about soup?"'),row('Kinds','',h('div.pick',Object.entries(KIND).map(([k,[n]])=>h('button.chip',{type:'button','aria-pressed':String(s.kinds.includes(k)),onclick:()=>hub.send({do:'wishes',name:'kind',value:k})},n)))),num('each','One person waits',10,3600,'seconds'),num('all','Everybody waits',0,600,'seconds'),num('most','Waiting at most',3,100,'wishes'),num('length','Longest wish',40,280,'letters'),num('expire','Too old after',10,1440,'minutes'),num('talk','She talks about a wish at most every',15,900,'seconds')))}
 const draw=()=>{const f=el.ownerDocument.activeElement;if(el.contains(f)&&f.matches('textarea,input,select')&&draw.was)return;draw.was=true
  const w=hub.w,box=el.closest('.pagebox,.winbody'),y=box?.scrollTop||0;if(!w){fill(body,card('',{},h('p.sub','Maya is not connected.')));return}
  for(const b of tabs.children){const[,n,st]=TABS.find(t=>t[0]===b.dataset.t),c=st?w.rows.filter(r=>st.includes(r.state)).length:0;b.replaceChildren(n,c?h('span.cnt',String(c)):'');b.setAttribute('aria-selected',String(tab===b.dataset.t))}
  const st=TABS.find(t=>t[0]===tab)[2],L=w.rows.filter(r=>(!st||st.includes(r.state))&&(!from||r.platform===from)&&(!kind||r.kind===kind)&&(!since||Date.now()/1000-r.at<since)&&(!who||r.who.toLowerCase().includes(who.toLowerCase())))
  fill(body,h('div.filters',h('button.sw',{type:'button',role:'switch','aria-label':'Take wishes','aria-checked':String(w.set.on),onclick:()=>hub.send({do:'wishes',name:'on',value:!w.set.on})},h('i')),h('span',w.set.on?'Viewers can wish':'Wishes are off. Chat goes on as always'),h('div.sp'),list(from,[['','All platforms'],...Object.keys(FROM).map(x=>[x,x])],'Platform',v=>{from=v;f?.blur();draw()}),list(kind,[['','All kinds'],...Object.entries(KIND).map(([k,[n]])=>[k,n])],'Kind',v=>{kind=v;f?.blur();draw()}),list(String(since),[['0','Any time'],['900','Last 15 minutes'],['3600','Last hour'],['86400','Last day']],'Time',v=>{since=+v;f?.blur();draw()}),h('input.text',{type:'search',placeholder:'Viewer',value:who,'aria-label':'Viewer',onchange:e=>{who=e.target.value.trim();e.target.blur();draw()}})),
   ...(L.length?L.slice(0,60).map(one):[h('div.empty',icon('chat',26),h('b',tab==='pending'?'No wishes are waiting':'Nothing here'),h('p','Viewers can write !website, !game, !meme, !quiz, !research, !challenge, !idea or !change. Maya may react, but nothing is made before you say yes.'),btn('Try it with pretend viewers',{class:'small',on:()=>hub.send({do:'rehearse'})}))]),set())
  if(box)box.scrollTop=y}
 for(const[t,n]of TABS)tabs.append(h('button',{type:'button',role:'tab','data-t':t,onclick:()=>{tab=t;draw.was=false;draw()}},n))
 el.append(tabs,body);hub.on('wishes',()=>{if(el.isConnected)draw()});hub.link.on('online',on=>{if(!on){hub.w=null;draw()}});draw()
 return{el,open:()=>{hub.look('wishes',true);draw()},left:()=>hub.look('wishes',false)}
}

return{requests}})();
M['playground.js']=(()=>{
// The Creative Playground: what Maya builds, draws and finds, and the picture for the stream. Code and previews are the real work of python/play_maker.py, not a show.
const {h,clear,fill,btn,ibtn,row,card,icon,dialog,toast}=M['kit.js'];
const {ago,long,short,boxOf}=M['hub.js'];
const TABS=[['over','Overview'],['studio','Coding Studio'],['games','Game Creator'],['memes','Meme Studio'],['find','Discovery'],['made','My Creations'],['ideas','Idea Board'],['show','Presentation'],['rights','Permissions']]
const KIND={website:'Website',game:'Game',quiz:'Quiz',meme:'Meme',graphic:'Picture',research:'Look up',idea:'Idea',challenge:'Challenge'},ICON={website:'globe',game:'game',quiz:'bulb',meme:'image',graphic:'image',research:'search',idea:'bulb',challenge:'bolt'}
const WAY={off:'Off',ask:'When I ask',auto:'By herself',review:'After my click'}
const day=t=>new Date(t*1000).toLocaleString([], {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})
/* colours for the code. Only text goes in, nothing of it is run */
const RX=/(<!--[\s\S]*?-->|\/\*[\s\S]*?\*\/|(?:^|\s)\/\/[^\n]*)|("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)|(<\/?[a-zA-Z][\w-]*|>)|\b(const|let|var|function|return|if|else|for|while|new|class|of|in|true|false|null|=>)\b|(#[0-9a-fA-F]{3,8}\b|\b\d+(?:\.\d+)?(?:px|vh|vw|em|rem|s|ms|deg|%)?)/g
const paint=(pre,t)=>{const f=document.createDocumentFragment();let at=0;if(t.length<70000)for(const m of t.matchAll(RX)){if(m.index>at)f.append(t.slice(at,m.index));const s=document.createElement('i');s.className=m[1]?'c':m[2]?'s':m[3]?'t':m[4]?'k':'n';s.textContent=m[0];f.append(s);at=m.index+m[0].length}f.append(t.slice(at)+'\n');pre.replaceChildren(f)}
function playground(hub){
 const el=h('div.ctl.play'),tabs=h('div.seg.ctltabs',{role:'tablist','aria-label':'Creative Playground'}),body=h('div.ctlbody');let tab='over',pick=null,view='split',size='wide',search='',kind='',pics=null,box=null,boxUrl='',src=null,dirty=false,mem=null,faults=[],lastJob=null
 const D=()=>hub.d,send=x=>hub.send(x),lamp=(c,t)=>h('span.lamp',{class:c},h('i'),t),by=id=>D()?.creations.find(c=>c.id===id)
 const facts=rows=>h('div.facts',rows.filter(Boolean).map(([a,b,c])=>h('div',h('small',a),h('b',b==null||b===''?'–':String(b)),c?h('small',c):null)))
 const field=(ph,go,o={})=>{const i=h('input.text.wide',{type:'text',placeholder:ph,maxLength:o.max||400,'aria-label':o.label||ph});const run=()=>{if(!i.value.trim()&&!o.empty)return;go(i.value.trim());i.value=''};i.onkeydown=e=>{if(e.key==='Enter')run()};return h('div.fieldrow',i,btn(o.say||'Start',{class:'main',on:run}))}
 const ask=(t,v,go,say='Save')=>{const i=h('input.text.wide',{type:'text',value:v||'',maxLength:400,'aria-label':t});dialog(t,h('div',i),[['Cancel','quiet'],[say,'main',()=>{if(i.value.trim())go(i.value.trim())}]]);setTimeout(()=>i.select(),50)}
 const sure=(t,x,yes,go)=>dialog(t,h('p',x),[['Cancel','quiet'],[yes,'danger',()=>{go()}]])
 const show=c=>{const go=()=>send({do:'show',id:c.id,version:c.now,sha:c.sha});if(D().rights.show==='off')return dialog('Showing on the stream is off',h('p','Switch on "Show on stream" under Permissions first. Then each thing still needs your click.'),[['Later','quiet'],['Open Permissions','main',()=>{go2('rights')}]]);dialog('Show this on the stream?',h('p','"'+c.title+'", version '+c.now+'. Viewers see exactly this version. Later changes stay private until you click again.'+(c.ok?'':' It still has a fault: '+(c.versions[0].errors[0]||''))+(D().live?' You are live now.':'')),[['Not yet','quiet'],['Show it','main',()=>{go()}]])}
 const open=c=>{pick=c.id;dirty=false;src=null;faults=[];if(c.page)go2('studio');else{go2(c.kind==='meme'?'memes':'made')}}
 const tile=c=>h('article.tile',{class:c.shown?'shown':''},h('button.pic',{type:'button','aria-label':'Open '+c.title,onclick:()=>open(c)},c.small?h('img',{src:c.small,alt:'',loading:'lazy'}):icon(ICON[c.kind]||'image',34),c.shown?h('span.onair','On the stream'):null),h('div.tt',h('b',c.title),h('small',(KIND[c.kind]||c.kind)+' · '+(c.origin||'Maya')+' · '+ago(c.changed))),
  h('div.acts',c.page?btn('Open',{class:'small',on:()=>open(c)}):null,c.shown?btn('Hide',{class:'small danger',on:()=>send({do:'hide'})}):btn('Show',{class:'small',icon:'studio',size:15,on:()=>show(c)}),ibtn('star',c.star?'No favourite any more':'Favourite',()=>send({do:'like',id:c.id}),c.star?'lit':''),ibtn('dots','More',e=>more(c,e))))
 const more=c=>dialog(c.title,h('div.morebox',c.about?h('p',c.about):null,c.asked?h('p.why','A viewer wished for it: '+c.asked):null,c.credit?h('p.why','Picture: '+c.credit):null,c.link?h('p.why',c.link):null,
   c.says?.length?h('div',h('h3','What Maya said about it'),...c.says.slice(-5).map(s=>h('p.why','“'+s.text+'”'))):null,c.scores?.length?h('div',h('h3','Best scores'),...c.scores.map(([w,n])=>h('p.why',w+': '+n))):null,
   h('h3','Versions'),...c.versions.slice(0,12).map(v=>row('Version '+v.n+(v.n===c.now?' (newest)':''),day(v.at)+' · '+(v.note||'')+(v.by?' · '+v.by:'')+(v.ok?'':' · fault: '+(v.errors[0]||'')),v.n===c.now?lamp(v.ok?'green':'yellow',v.ok?'Works':'Has a fault'):btn('Restore',{class:'small',on:()=>send({do:'restore',id:c.id,version:v.n})}))),
   h('div.acts',btn('Rename',{class:'small',on:()=>ask('New name',c.title,t=>send({do:'rename',id:c.id,text:t}))}),btn('Duplicate',{class:'small',on:()=>send({do:'copy',id:c.id})}),btn('Export ZIP',{class:'small',icon:'download',on:()=>send({do:'zip',id:c.id})}),btn('Export picture',{class:'small',on:()=>send({do:'image',id:c.id})}),btn('Share on Discord',{class:'small',on:()=>share(c)}),btn('Delete',{class:'small danger',on:()=>sure('Delete "'+c.title+'"?','It goes to the folder Data, playground, deleted. The last twenty stay there.','Delete',()=>send({do:'delete',id:c.id}))}))),[['Close','main']],{class:'bigdlg'})
 const share=c=>{const L=D().discord.guilds.flatMap(g=>g.channels.filter(x=>x.on).map(x=>[x.id,g.name+' · #'+x.name]));if(!L.length)return dialog('Share on Discord',h('p','Connect Discord and choose a channel first.'),[['OK','main']]);const s=h('select',L.map(([v,t])=>h('option',{value:v},t))),t=h('input.text.wide',{type:'text',maxLength:400,placeholder:'A few words with it','aria-label':'Words'});dialog('Share the picture of "'+c.title+'"?',h('div',h('p','Everybody in this channel can see it.'),h('div.pick',s),t),[['Cancel','quiet'],['Share','main',()=>send({do:'share',id:c.id,channel:s.value,text:t.value})]])}
 /* ---- the coding studio: these parts stay, so the editor and the preview are not built anew while you write ---- */
 const pre=h('pre.codeview',{'aria-hidden':'true'}),ta=h('textarea.codein',{spellcheck:false,wrap:'off','aria-label':'The code'}),codeBox=h('div.codebox',pre,ta),prev=h('div.prevbox'),bottom=h('div.studiofoot'),headS=h('div.studiohead'),studio=h('section.studio',headS,h('div.panes',codeBox,prev),bottom)
 ta.oninput=()=>{dirty=true;paint(pre,ta.value);foot()};ta.onscroll=()=>{pre.scrollTop=ta.scrollTop;pre.scrollLeft=ta.scrollLeft};ta.onkeydown=e=>{if(e.key==='Tab'){e.preventDefault();ta.setRangeText('  ',ta.selectionStart,ta.selectionEnd,'end');ta.oninput()}if((e.ctrlKey||e.metaKey)&&e.key==='s'){e.preventDefault();keep()}e.stopPropagation()}
 const keep=()=>{const c=cur();if(c&&dirty){send({do:'code',id:c.id,text:ta.value});dirty=false}}
 const put=t=>{if(ta.value===t)return;const low=ta.scrollHeight-ta.scrollTop-ta.clientHeight<80;ta.value=t;paint(pre,t);if(low&&writing()){ta.scrollTop=pre.scrollTop=1e7}}
 const writing=()=>{const j=D()?.job;return j&&D().busy?j:null},cur=()=>{const j=writing();if(j&&(!pick||pick===j.creation||pick==='job'))return j.creation?by(j.creation):null;return by(pick)||D()?.creations.find(c=>c.page)}
 const look=(c,again)=>{const url=c?.url||'';if(url===boxUrl&&!again)return;boxUrl=url;box?.stop();faults=[];prev.replaceChildren(url?box=boxOf(h,url,{title:'Preview of '+c.title,fault:f=>{faults=f;foot()},hung:foot}):h('div.empty',icon('globe',28),h('b',writing()?'The preview comes when the page is whole':'Nothing to see yet')));prev.classList.toggle('phone',size==='phone')}
 const jump=w=>{const t=ta.value,i=w==='page'?t.search(/<body/i):w==='style'?t.search(/<style/i):t.search(/<script/i);if(i<0)return;ta.focus();ta.setSelectionRange(i,i);ta.scrollTop=Math.max(0,t.slice(0,i).split('\n').length-2)*20}
 const foot=()=>{const d=D(),j=writing(),c=cur(),mine=j&&(!c||j.creation===c?.id||!j.creation),v=c?.versions[0],bad=mine?j.errors:faults.length?faults:v&&!v.ok?v.errors:[]
  fill(bottom,h('div.say',icon('person',20),h('p',mine&&j.say||c?.says?.at(-1)?.text||'Tell me what the world needs.')),
   h('div.prog',h('b',mine?j.phase:dirty?'You changed the code. Ctrl+S keeps and tests it':c?'Version '+c.now+(c.ok?', tested':', has a fault'):'Nothing open'),h('small',mine?[long(Date.now()/1000-j.began),j.written+' letters',j.speed?j.speed+' pieces a second':'',j.gaps?j.gaps+' breaks for talking':'',short(j.model)+' on the '+j.place].filter(Boolean).join(' · '):c?(c.versions[0]?.size/1000).toFixed(1)+' KB · '+c.versions.length+' versions':'')),
   bad.length?h('div.errs',...bad.slice(0,3).map(e=>h('p',icon('warn',15),e))):null,
   h('div.acts',mine?[btn(j.paused?'Go on':'Pause',{icon:j.paused?'play':'pause',on:()=>send({do:'pause'})}),btn('Cancel',{class:'danger',on:()=>send({do:'stop'})})]:null,
    c&&!mine?[dirty?btn('Keep and test',{class:'main',on:keep}):null,btn('Ask Maya to change it',{icon:'wand',on:()=>ask('What should change?','',t=>{pick='job';send({do:'change',id:c.id,text:t})},'Start')}),!c.ok?btn('Fix errors',{class:'main',on:()=>{pick='job';send({do:'repair',id:c.id})}}):null,c.versions.length>1?btn('Undo last change',{icon:'undo',on:()=>send({do:'restore',id:c.id,version:c.versions[1].n})}):null,btn('Versions',{on:()=>more(c)}),btn('Export ZIP',{icon:'download',on:()=>send({do:'zip',id:c.id})}),h('div.sp'),c.shown?btn('Hide from stream',{class:'danger',on:()=>send({do:'hide'})}):null,!c.shown||c.newer?btn(c.newer?'Show the new version':'Show on stream',{class:'main',icon:'studio',on:()=>show(c)}):null]:null),
   c?.newer?h('p.why','The stream still shows version '+d.show.version+'. This one is private.'):null)
  const w=(hub.w?.rows||[]).filter(r=>r.kind==='change'&&r.state==='pending'&&c&&r.about===c.id);if(w.length)bottom.append(h('div.suggest',h('b',w.length+(w.length===1?' suggestion from chat':' suggestions from chat')),...w.slice(0,4).map(r=>h('div.sug',h('span',r.who+': '+r.text),btn('Approve',{class:'small main',on:()=>{pick='job';send({do:'approve',id:r.id,version:r.version})}}),btn('Edit',{class:'small',on:()=>ask('The change for Maya',r.order,t=>{pick='job';send({do:'approve',id:r.id,version:r.version,text:t})},'Allow this')}),btn('Reject',{class:'small danger',on:()=>send({do:'reject',id:r.id,version:r.version})}))),w.length>1?btn('Allow these '+w.length+' together',{class:'small',on:()=>ask('One order for all of them',w.map(r=>r.order).join('. '),t=>{pick='job';for(const r of w.slice(1))send({do:'reject',id:r.id,version:r.version});send({do:'approve',id:w[0].id,version:w[0].version,text:t})},'Allow this')}):null))}
 const drawStudio=()=>{const d=D(),j=writing(),c=cur(),L=d.creations.filter(c=>c.page)
  const sel=h('select',{'aria-label':'Project',onchange:e=>{pick=e.target.value;dirty=false;src=null;boxUrl='-';drawStudio()}},j&&!j.creation?h('option',{value:'job',selected:true},'New: '+(j.title||j.order).slice(0,40)):null,L.map(x=>{const o=h('option',{value:x.id},x.title);if(x.id===c?.id)o.selected=true;return o}))
  if(headS.contains(headS.ownerDocument.activeElement)&&headS.childElementCount);else fill(headS,h('div.pick',sel),h('div.seg',[['page','Page'],['style','Style'],['program','Program']].map(([k,t])=>h('button',{type:'button',onclick:()=>jump(k)},t))),h('div.sp'),h('div.seg',{role:'radiogroup','aria-label':'View'},[['code','Code'],['split','Both'],['look','Preview']].map(([k,t])=>h('button',{type:'button',role:'radio','aria-checked':String(view===k),onclick:()=>{view=k;headS.ownerDocument.activeElement?.blur();drawStudio()}},t))),h('div.seg',[['wide','Computer','monitor'],['phone','Phone','mini']].map(([k,t,i])=>h('button',{type:'button','aria-checked':String(size===k),onclick:()=>{size=k;headS.ownerDocument.activeElement?.blur();prev.classList.toggle('phone',k==='phone');drawStudio()}},icon(i,15),t))),ibtn('undo','Load the preview again',()=>look(cur(),true)),ibtn('expand','Whole screen',()=>{(studio.requestFullscreen?.()||Promise.reject()).catch(()=>toast('Not possible here.'))}))
  studio.dataset.view=view
  if(j&&(!c||j.creation===c.id)){if(j.code)put(j.code);ta.readOnly=true;dirty=false;src=null}else{ta.readOnly=false;const k=c?c.id+'/'+c.now:'';if(c&&src!==k&&!dirty){src=k;send({do:'source',id:c.id})}if(!c)put('')}
  if(lastJob&&!j){boxUrl='-';src=null;if(pick==='job')pick=d.job?.creation||null;lastJob=null;return drawStudio()}lastJob=j;look(c?.versions.length?c:null);foot()}
 hub.on('source',s=>{const c=cur();if(c&&s.id===c.id&&!dirty&&!writing())put(s.code)}).on('pictures',p=>{pics=p;draw()}).on('blank',()=>{box?.stop();boxUrl='-';prev.replaceChildren(h('div.empty',h('b','Stopped.')))})
 const P={
  over:()=>{const d=D(),j=writing(),g=d.pc||{};return[card('What Maya does now',{right:j?lamp('purple','Building'):lamp(d.doing.text?'purple':'off',d.doing.text?'Busy':'Nothing')},h('p.now1',d.doing.text||'She waits for an idea, hers or yours.'),j?.say?h('p.why','“'+j.say+'”'):null,
    h('div.acts',btn('Let Maya choose',{class:'main',icon:'wand',on:()=>send({do:'choose'})}),btn('Suggest an idea',{icon:'bulb',on:()=>ask('Your idea','',t=>send({do:'idea',text:t}))}),btn('Create website',{icon:'globe',on:()=>ask('What is the website about?','',t=>{pick='job';send({do:'make',kind:'website',text:t});go2('studio')},'Start')}),btn('Create game',{icon:'game',on:()=>ask('What happens in the game?','',t=>{pick='job';send({do:'make',kind:'game',text:t});go2('studio')},'Start')}),btn('Find something funny',{icon:'search',on:()=>send({do:'find'})}),btn('Create meme',{icon:'image',on:()=>{send({do:'make',kind:'meme',text:''});go2('memes')}}),btn('Open preview',{icon:'monitor',on:()=>go2('studio')}),d.show.on?btn('Hide from stream',{class:'danger',on:()=>send({do:'hide'})}):btn('Present on stream',{icon:'studio',on:()=>go2('show')}),j?btn('Stop activity',{class:'danger',icon:'stop',on:()=>send({do:'stop'})}):null,btn('Emergency stop',{class:'stop',on:()=>send({do:'emergency'})}))),
   card('State',{},facts([['Project',j?.title||(d.creations[0]?.title||'None yet')],['Looking up',d.find.working||'Nothing'],['Discord',{on:'Connected',off:'Off',connecting:'Connecting',broken:'Broken'}[d.discord.now]],['Ideas that wait',d.ideas.filter(i=>i.state==='open').length],['Who builds',short(j?.model||d.maker.model||d.brain)],['Graphics card',g.gpu!=null?g.gpu+' %':null],['Graphics memory',g.vram!=null?Number(g.vram).toFixed(1)+' GB':null,g.vram_total?'of '+Math.round(g.vram_total)+' GB':''],['Show on stream',WAY[d.rights.show]],['Discord channels',WAY[d.rights.discord]],['By herself',['websites','games','memes','search'].some(k=>d.rights[k]==='auto')?'Yes, during shows':'No']])),
   d.creations.length?card('Newest',{right:btn('All',{class:'small',on:()=>go2('made')})},h('div.tiles',[...d.creations].sort((a,b)=>b.changed-a.changed).slice(0,4).map(tile))):null,
   d.ideas.some(i=>i.state==='open')?card('Ideas',{right:btn('All',{class:'small',on:()=>go2('ideas')})},...d.ideas.filter(i=>i.state==='open').slice(0,3).map(idea)):null]},
  studio:()=>{drawStudio();return[D().busy?null:card('',{class:'slim'},field('A website selling invisible furniture',t=>{pick='job';send({do:'make',kind:'website',text:t})},{label:'What should Maya build?',say:'Build a website'})),studio,card('How she builds',{},h('details',h('summary','Model and time'),row('Who writes the code','Her own brain is always loaded. Another one is slower to start',h('div.pick',h('select',{'aria-label':'Model',onchange:e=>send({do:'maker',name:'model',value:e.target.value})},h('option',{value:''},'Her own brain ('+short(D().brain)+')'),D().models.filter(m=>!/embed/.test(m)&&m!==D().brain).map(m=>{const o=h('option',{value:m},short(m));if(m===D().maker.model)o.selected=true;return o})))),
    row('Where','On the graphics card another model only works while no show runs: both do not fit. On the processor it is slow, and does not disturb her',h('div.seg',[['card','Graphics card'],['processor','Processor']].map(([k,t])=>h('button',{type:'button','aria-checked':String(D().maker.where===k),onclick:()=>send({do:'maker',name:'where',value:k})},t)))),row('Build during a show','She stops writing the moment she has to answer, so it takes longer',h('button.sw',{type:'button',role:'switch','aria-label':'Build during a show','aria-checked':String(D().maker.live),onclick:()=>send({do:'maker',name:'live',value:!D().maker.live})},h('i')))))]},
  games:()=>{const L=D().creations.filter(c=>c.kind==='game'||c.kind==='quiz');return[card('Make a game',{sub:'She writes it herself. A game can listen to chat: !left, !right, !up, !down, !jump, !vote, !guess. These words reach the game and nothing else.'},field('Maya has to catch traffic cones',t=>{pick='job';send({do:'make',kind:'game',text:t});go2('studio')},{say:'Make a game'}),field('Which soup are you?',t=>{pick='job';send({do:'make',kind:'quiz',text:t});go2('studio')},{say:'Make a quiz',label:'A quiz about'}),btn('Maya decides',{on:()=>send({do:'think',kind:'game'})})),card('Games',{sub:'Open one to play it in private.'},h('div.tiles',L.map(tile))),
   ...L.filter(c=>c.scores?.length).map(c=>card(c.title+': best scores',{sub:'Only what the game told while it was on the stream.'},facts(c.scores.map(([w,n])=>[w,n]))))]},
  memes:()=>{const d=D(),L=d.creations.filter(c=>c.kind==='meme'),c=L.find(x=>x.id===pick)||L[0],lay=x=>d.layouts.find(l=>l.id===x),st=h('select',{'aria-label':'Kind of picture'},h('option',{value:''},'She decides'),d.layouts.map(l=>h('option',{value:l.id},l.name)));return[card('New meme',{sub:'She writes the joke, and the picture is drawn here on your PC. No photos of people.',right:st},field('Robin parking a car',t=>send({do:'make',kind:'meme',text:t,layout:st.value}),{say:'Make a meme',empty:true,label:'What about? Empty: she decides'})),
   c?card(c.title,{right:c.fine===true?lamp('green','You like it'):c.fine===false?lamp('red','Rejected'):lamp('yellow','Only you see it')},h('div.memeedit',h('img',{src:c.url,alt:Object.values(c.meme?.words||{}).join('. ')}),h('div',c.meme?[h('div.pick',h('select',{'aria-label':'Kind of picture',onchange:e=>send({do:'caption',id:c.id,words:vals(),layout:e.target.value})},d.layouts.map(l=>{const o=h('option',{value:l.id},l.name);if(l.id===c.meme.layout)o.selected=true;return o}))),...lay(c.meme.layout).fields.map(f=>{const i=h('textarea.order',{rows:2,maxLength:120,'aria-label':f});i.value=mem?.id===c.id&&mem[f]!=null?mem[f]:c.meme.words[f]||'';i.oninput=()=>{mem=mem?.id===c.id?mem:{id:c.id};mem[f]=i.value};i.dataset.f=f;return h('label.capl',h('small',f),i)}),btn('Draw it again',{on:()=>{send({do:'caption',id:c.id,words:vals()});mem=null}})]:null,
    h('div.acts',btn('I like it',{class:'main',icon:'check',on:()=>send({do:'fine',id:c.id,value:true})}),btn('Reject',{class:'danger',on:()=>send({do:'fine',id:c.id,value:false})}),c.shown?btn('Hide',{class:'danger',on:()=>send({do:'hide'})}):btn('Show on stream',{on:()=>show(c)}),btn('Save the image',{icon:'download',on:()=>send({do:'image',id:c.id})}),btn('Share on Discord',{on:()=>share(c)}),btn('More',{on:()=>more(c)})),h('p.why','Only memes that you like can be sent on Discord.')))):null,
   L.length?card('All memes',{},h('div.tiles',L.map(tile))):null]
   function vals(){return Object.fromEntries([...body.querySelectorAll('textarea[data-f]')].map(t=>[t.dataset.f,t.value]))}},
  find:()=>{const d=D();return[card('Look for something strange',{sub:'In Wikipedia. She tells it in her own words, the link stays here with you.',right:d.find.working?lamp('purple','Looking: '+d.find.working):null},field('Strange inventions',t=>send({do:'find',text:t}),{say:'Look'}),h('div.chips',d.find.topics.map(t=>h('button.chip',{type:'button',onclick:()=>send({do:'find',topic:t.id})},t.name)))),
   ...d.find.rows.map(r=>card(r.title,{right:h('small',r.topic+' · '+ago(r.at))},h('p.find',r.text),h('p.why.sel',r.source+': '+r.link+' · asked by '+r.by),h('div.acts',btn('Tell chat',{class:'small main',on:()=>send({do:'tell',id:r.id})}),btn('Show the text on stream',{class:'small',on:()=>send({do:'card',id:r.id})}),btn('Meme about it',{class:'small',on:()=>{send({do:'make',kind:'meme',text:r.title});go2('memes')}}),r.told?lamp('green','Told'):null,h('div.sp'),ibtn('star','Favourite',()=>send({do:'likefind',id:r.id}),r.star?'lit':''),ibtn('trash','Delete',()=>send({do:'dropfind',id:r.id}))))),
   card('Free pictures',{sub:'From Wikimedia Commons, only with a free licence. The name of the maker is kept and shown with it.'},field('goose',t=>send({do:'pictures',text:t}),{say:'Look for pictures'}),d.rights.where.videos?btn('Names of free videos',{class:'small',on:()=>ask('Videos about','',t=>send({do:'videos',text:t}),'Look')}):null,
    pics?h('div.pics',pics.rows.length?pics.rows.map(r=>row(r.title,r.licence+' · '+r.by,r.video?h('small.sel',r.link):btn('Take it',{class:'small',on:()=>send({do:'takepicture',row:r})}))):h('p.sub','Nothing found for "'+pics.what+'".')):null)]},
  made:()=>{const L=D().creations.filter(c=>(!kind||c.kind===kind)&&(!search||(c.title+c.about).toLowerCase().includes(search.toLowerCase())));return[h('div.filters',h('div.seg',[['','All'],['website','Websites'],['game','Games'],['quiz','Quizzes'],['meme','Memes'],['graphic','Pictures']].map(([k,t])=>h('button',{type:'button','aria-checked':String(kind===k),onclick:()=>{kind=k;draw()}},t))),h('div.sp'),h('input.text',{type:'search',placeholder:'Search',value:search,'aria-label':'Search',onchange:e=>{search=e.target.value;e.target.blur();draw()}})),L.length?h('div.tiles.big',L.slice(0,80).map(tile)):h('div.empty',icon('folder',26),h('b','Nothing here yet')),h('p.sub','Everything stays on this PC. Nothing is put on the internet.')]},
  ideas:()=>[card('New idea',{right:btn('Maya, think of something',{class:'small',icon:'wand',on:()=>send({do:'think'})})},field('A hotel for lost spoons',t=>{send({do:'idea',text:t,kind:sel.value})},{say:'Add'}),row('What is it?','',h('div.pick',sel=h('select',{'aria-label':'Kind'},Object.entries(KIND).filter(([k])=>k!=='graphic'&&k!=='challenge').map(([k,t])=>h('option',{value:k},t)))))),...(D().ideas.length?[card('Ideas',{},...D().ideas.slice(0,60).map(idea))]:[h('div.empty',icon('bulb',26),h('b','No ideas yet'))])],
  show:()=>{const d=D(),s=d.show,c=by(s.creation),seen=s.seen||{};return[card('On the stream',{right:s.on?lamp('red','Viewers can see it'):lamp('off','Empty')},d.rights.show==='off'?h('p.warnline',icon('warn',16),'Showing on the stream is off. Switch it on under Permissions.'):null,h('p.now1',s.on?s.title:'Nothing is shown.'),h('div.acts',btn('Hide immediately',{class:s.on?'stop':'',on:()=>send({do:'hide'})}),btn('Emergency blank screen',{class:'stop',on:()=>send({do:'blank'})}),btn('Permissions',{on:()=>go2('rights')})),
     s.kind==='vote'?h('div',h('h3',s.data.question),...s.data.options.map((o,i)=>row('!vote '+'abcd'[i]+'  '+o.text,'',h('b',o.votes))),btn('End the vote',{class:'main',on:()=>send({do:'hide'})})):null,s.on&&c?.scores?.length?facts(c.scores.map(([w,n])=>[w,n])):null),
    card('Preview of the presentation',{sub:'What OBS gets. Only you see this here.'},s.links.look?h('div.lookbox',look2(s.links.look)):null),
    card('Show something',{},h('div.tiles',d.creations.filter(c=>c.versions.length&&!c.practice).slice(0,8).map(tile))),
    card('Ask chat',{sub:'Viewers write !vote a, !vote b and so on. One vote for each person.'},voteForm()),
    card('Put it into OBS or LIVE Studio, once',{},row('OBS and Twitch',"Add a source: Browser. Size 1920 × 1080. Put it above your game. The link is private, so do not show it",h('span.mb',seen.wide!=null?lamp('green','OBS is looking'):null,btn('Copy link',{class:'small',on:()=>copy(s.links.wide)}))),row('TikTok, upright','For OBS with 1080 × 1920',h('span.mb',seen.tall!=null?lamp('green','Somebody is looking'):null,btn('Copy link',{class:'small',on:()=>copy(s.links.tall)}))),row('TikTok LIVE Studio','Add source, Link. It needs a name with a dot, so this link is another one',btn('Copy link',{class:'small',on:()=>copy(s.links.studio)})),h('p.why','When nothing is shown, the source is empty and can be seen through. Maya never starts or stops your broadcast.'))]},
  rights:()=>{const d=D();return[card('What Maya may do',{sub:'The program checks this, not only this page. Viewers, websites and Discord can not change it.'},...d.right.map(r=>row(r.name,r.text,h('div.seg',{role:'radiogroup','aria-label':r.name},r.can.map(c=>h('button',{type:'button',role:'radio','aria-checked':String(d.rights[r.id]===c),onclick:()=>send({do:'right',name:r.id,value:c})},WAY[c])))))),
    card('Where she may look on the internet',{sub:'Your own searches always work when "Look on the internet" is not off and no show runs.'},...d.where.map(w=>row(w.name,'',h('button.sw',{type:'button',role:'switch','aria-label':w.name,'aria-checked':String(d.rights.where[w.id]),onclick:()=>send({do:'right',name:w.id,value:!d.rights.where[w.id]})},h('i'))))),
    card('How often by herself',{},...d.numbers.map(n=>row(n.name,'',h('input.text.num',{type:'number',min:n.low,max:n.high,value:d.rights[n.id],'aria-label':n.name,onchange:e=>send({do:'right',name:n.id,value:Math.round(+e.target.value)})})))),
    card('Not there',{},...d.never.map(n=>row(n.name,n.text,null)))]}}
 let sel,lookE=null,lookU='';const look2=u=>{if(lookU!==u||!lookE){lookU=u;lookE=h('iframe.lookframe',{title:'Presentation',src:u,referrerPolicy:'no-referrer'})}return lookE}
 const copy=async t=>{try{await navigator.clipboard.writeText(t);toast('Link copied',{icon:'copy'})}catch{toast(t,{stay:15000})}}
 const voteForm=()=>{const q=h('input.text.wide',{type:'text',placeholder:'Is soup a drink?',maxLength:120,'aria-label':'Question'}),o=[0,1,2,3].map(i=>h('input.text',{type:'text',placeholder:'Answer '+'ABCD'[i]+(i>1?' (if you want)':''),maxLength:50,'aria-label':'Answer '+(i+1)}));return h('div.votef',q,...o,btn('Show the vote',{class:'main',on:()=>send({do:'vote',text:q.value,options:o.map(x=>x.value)})}))}
 const idea=i=>row(i.title,(i.text!==i.title?i.text+' · ':'')+(KIND[i.kind]||i.kind)+' · from '+i.who+' · '+ago(i.at),h('span.mb',i.state==='done'?lamp('green','Done'):i.state==='begun'?lamp('purple','She works on it'):btn('Do it',{class:'small main',on:()=>send({do:'doidea',id:i.id})}),i.creation?btn('Look',{class:'small',on:()=>{const c=by(i.creation);if(c)open(c)}}):null,ibtn('trash','Delete',()=>send({do:'dropidea',id:i.id}))))
 const go2=t=>{tab=t;draw(true)}
 const draw=force=>{const f=el.ownerDocument.activeElement,d=D();if(!force&&el.contains(f)&&f.matches('input,select,textarea:not([readonly])')){if(tab==='studio'&&d)drawStudio();return}
  for(const b of tabs.children)b.setAttribute('aria-selected',String(b.dataset.t===tab));const sb=el.closest('.pagebox,.winbody'),y=force?0:sb?.scrollTop||0
  if(!d){fill(body,card('',{},h('p.sub',hub.link.online?'Maya opens her playground.':'Maya is not connected.')));return}
  if(tab==='studio'&&!force&&studio.isConnected){drawStudio();return}
  if(tab==='show'&&!force&&lookE?.isConnected){const n=P.show().filter(Boolean);[...body.children].forEach((e,i)=>{if(!e.contains(lookE)&&n[i])e.replaceWith(n[i])});return}
  fill(body,...P[tab]().filter(Boolean));if(tab!=='studio'){box?.stop();boxUrl='-'}if(sb)sb.scrollTop=y}
 for(const[t,n]of TABS)tabs.append(h('button',{type:'button',role:'tab','data-t':t,onclick:()=>go2(t)},n))
 el.append(tabs,body);hub.on('play',()=>{if(el.isConnected)draw()}).on('wishes',()=>{if(el.isConnected&&tab==='studio'&&D())foot()}).on('want',()=>{const w=hub.want;if(w?.tab&&TABS.some(t=>t[0]===w.tab)){tab=w.tab;if(w.id){pick=w.id;src=null;boxUrl='-'}hub.want=null;draw(true)}});hub.link.on('online',on=>{if(!on){hub.d=null;draw(true)}})
 setInterval(()=>{if(el.isConnected&&tab==='studio'&&writing())foot()},1000);draw(true)
 return{el,open:()=>{hub.look('play',true);hub.look('wishes',true);draw(true)},left:()=>{hub.look('play',false);hub.look('wishes',false);box?.stop();boxUrl='-'},tab:go2}
}

return{playground}})();
M['discord.js']=(()=>{
// Maya on Discord. Her own bot account, never Robin's. Private talks are not shown here, only how many there are.
const {h,clear,fill,btn,row,card,icon,dialog}=M['kit.js'];
const {ago}=M['hub.js'];
function discord(hub){
 const el=h('div.ctl'),send=(name,value)=>hub.send({do:'discord',name,value}),lamp=(c,t)=>h('span.lamp',{class:c},h('i'),t)
 const sw=(on,label,go)=>h('button.sw',{type:'button',role:'switch','aria-label':label,'aria-checked':String(!!on),onclick:go},h('i'))
 const key=()=>{const i=h('input.text.wide',{type:'password',autocomplete:'off','aria-label':'Bot token'});dialog('The bot token',h('div',h('p','Paste it here and nowhere else. It is the password of the bot. Windows protects it, and Maya never shows it again.'),i),[['Cancel','quiet'],['Keep it','main',()=>{send('key',i.value);i.value=''}]],{closed:()=>{i.value=''}});setTimeout(()=>i.focus(),50)}
 const draw=()=>{const d=hub.d;if(el.contains(el.ownerDocument.activeElement)&&el.ownerDocument.activeElement.matches('input'))return;if(!d){fill(el,card('',{},h('p.sub','Maya is not connected.')));return}
  const c=d.discord,r=d.rights,S={on:['green','Connected as '+c.name],off:['off','Off'],connecting:['yellow','Connecting'],broken:['red','Broken']}[c.now],num=(k,t,x)=>row(t,x,h('input.text.num',{type:'number',value:c.set[k],'aria-label':t,onchange:e=>send(k,Math.round(+e.target.value))})),right=(n,t,x)=>{const q=d.right.find(a=>a.id===n);return row(t,x,sw(r[n]==='auto'||r[n]==='review',t,()=>hub.send({do:'right',name:n,value:r[n]==='off'?q.can[1]:'off'})))}
  fill(el,card('Connection',{right:lamp(...S)},c.why?h('p.why',c.why):null,h('div.acts',c.key?c.now==='off'||c.now==='broken'?btn('Connect',{class:'main',on:()=>send('connect')}):btn('Stop and disconnect',{class:'danger',on:()=>send('disconnect')}):btn('Put in the bot token',{class:'main',icon:'key',on:key}),c.key?btn('Another token',{on:key}):null,c.key?btn('Delete the token',{class:'danger',on:()=>send('nokey')}):null),
    h('div.facts',[['Connected',c.now==='on'&&c.since?ago(c.since):'–'],['Messages sent',c.sent],['Breaks Discord asked for',c.limited],['People who allowed private messages',c.chats],['People who want memes',c.memes],['Talks in her head now',c.active]].map(([a,b])=>h('div',h('small',a),h('b',String(b))))))
   ,card('What she may do',{sub:'Everything is off until you switch it on.'},right('discord','Answer in channels','Only in the channels below, and only when somebody mentions her or uses a command'),right('dms','Answer private messages','Only people who typed /chat'),right('dm_memes','Send a meme now and then','Only to people who switched that on with /preferences, at most one a day, and only memes that you like'),right('share','Share creations','Each time after your click'),row('Also while a show runs','Discord waits behind Robin and the stream, but it costs her time',sw(c.set.live,'Also while a show runs',()=>send('live',!c.set.live))))
   ,c.guilds.length?card('Channels',{sub:'Choose where she may talk.'},...c.guilds.flatMap(g=>[h('h3',g.name),...g.channels.map(x=>row('#'+x.name,'',sw(x.on,x.name,()=>send('channel',x.id))))])):null
   ,card('Limits',{},num('quiet_from','Quiet hours from','She sends no meme by herself in this time'),num('quiet_to','Quiet hours to',c.night?'It is quiet time now':''),num('each','Answers for one person in an hour',''),num('every','Answers for everybody in an hour',''))
   ,card('Make the bot, once',{},h('ol.steps',h('li','Open discord.com/developers/applications with your own account and click "New Application". Call it Maya.'),h('li','Open "Bot". Click "Reset Token" and copy the token. Leave the three switches under "Privileged Gateway Intents" off. She does not need them.'),h('li','Come back here, click "Put in the bot token" and paste it. Never send it to anybody, also not to me in a chat.'),h('li','Switch on "Answer in channels" or "Answer private messages" above, then click Connect.'),h('li','Copy this link, open it in your browser and choose your server: ',c.invite?btn('Copy the invite link',{class:'small',on:async()=>{try{await navigator.clipboard.writeText(c.invite)}catch{dialog('The link',h('p.sel',c.invite),[['OK','main']])}}}):h('small','(it comes here when she is connected)')),h('li','Choose the channels above. Good names: #talk-to-maya, #maya-memes, #challenge-maya.')),h('p.why','Her commands: '+c.commands.join(', ')+'. The link asks for four rights: see channels, write, links, files. Never administrator.'),h('p.why','Posts by themselves every day are not built: Discord does not allow programs that only keep a server busy.'),h('p.why','Voice in Discord is not built: calls are encrypted in a way that needs a package which is not installed here.'))
   ,card('Try it without Discord',{tag:'Simulated',sub:'Her real brain answers, and nothing leaves this PC.'},d.demo.length?h('div.prac',d.demo.map(([w,t])=>h('p.'+(w==='Maya'?'m':'v'),h('b',w),h('span',t)))):null,(()=>{const i=h('input.text.wide',{type:'text',placeholder:'Hi Maya, what are you doing?',maxLength:300,'aria-label':'Pretend message'}),go=()=>{if(i.value.trim()){hub.send({do:'pretend',text:i.value});i.value='';i.blur()}};i.onkeydown=e=>{if(e.key==='Enter')go()};return h('div.fieldrow',i,btn('Send',{on:go}))})()))}
 hub.on('play',()=>{if(el.isConnected)draw()});hub.link.on('online',on=>{if(!on)draw()});draw()
 return{el,open:()=>{hub.look('discord',true);draw()},left:()=>hub.look('discord',false)}
}

return{discord}})();
M['center.js']=(()=>{
// Maya 7 around the pages: the dashboard, the status line at the top, the messages for Robin, windows of their own for three monitors, and the practice lab.
const {h,clear,fill,btn,ibtn,row,card,icon,toast,dialog,store}=M['kit.js'];
const {ago,short}=M['hub.js'];
const NAV7=[['Main',[['dash','Dashboard','home'],['home','Maya Studio','person'],['stream','Stream Center','studio',['desk','studio','highlights']],['wishes','Request Center','chat']]],['Creativity',[['play','Creative Playground','wand'],['discord','Discord','users']]],['Intelligence',[['mind','Brain & Personality','bulb',['person','voice','performance']],['know','Memory & Learning','memory',['memory','learning']],['lab','Practice Lab','flask']]],['System',[['control','Live Control','pulse'],['care','Health log','clock'],['settings','Settings','settings']]]]
const SUB={desk:'Live desk',studio:'Platforms and OBS',highlights:'Highlights',person:'Personality and brain',voice:'Voice',performance:'Performance',memory:'Memory',learning:'Learning'}
const SAY={idle:'Ready',listening:'Listening',thinking:'Thinking',speaking:'Speaking',researching:'Looking it up',executing:'Working',error:'Something went wrong',interrupted:'Stopped',sleeping:'Asleep'}
const lamp=(c,t)=>h('span.lamp',{class:c},h('i'),t)
const TIK={live:['green','On your live'],waiting:['yellow','Waiting for your live'],connecting:['yellow','Looking for it'],ended:['off','The live is over'],disconnected:['off','Not connected']}
/* ---- the dashboard ---- */
function dashboard(hub,link,more){
 const el=h('div.ctl.dash');let d=null,parts=[],mood='neutral'
 const ask=t=>{if(!link.send('question',t))toast('Maya is not connected.')},act=(k,v=true)=>link.send('deskSet',{[k]:v}),part=id=>parts.find(p=>p.id===id)
 const con=(name,ic,[c,t],go)=>h('button.con',{type:'button',onclick:()=>hub.go(go)},icon(ic,20),h('div',h('b',name),h('small',t)),h('i.dot2',{class:c}))
 const draw=()=>{if(!el.isConnected&&draw.was)return;draw.was=true;const on=link.online,x=d||{},mic=more.mic(),w=(hub.w?.rows||[]).filter(r=>r.state==='pending'),D=hub.doing,st=link.state,bad=parts.filter(p=>p.state==='red'),tk=TIK[x.tiktok]||TIK.disconnected,av=part('avatar'),y=el.closest('.pagebox')?.scrollTop
  fill(el,
   h('section.card.hero',h('div.heroface',h('div.orb',{class:st+(on?'':' off')},h('i'),h('i'),h('i'))),h('div.herotext',h('div.hr1',h('h2',on?SAY[st]||st:'Maya is not running'),lamp(!on?'red':bad.length?'yellow':'green',!on?'Not connected':bad.length?bad.length+(bad.length===1?' part is broken':' parts are broken'):'Everything that is on works'),x.obs?.live?lamp('red','You are live'):null),
     h('p.now1',!on?'Open "Start Maya 5.0.bat". This window finds her by itself.':x.says?'“'+x.says+'”':D.text||(x.showname?'She is in '+x.showname.replace(/^(my|our) /,m=>m==='my '?'her ':'your ')+'.':'No show is running.')),
     h('div.facts',[['Mode',x.away?'Alone, you are AFK':(x.showname||'With you').replace(/^my /,'her ')],['Mood',mood],['Brain',short(x.quiet?.model||D.brain)||'–'],['Voice',more.voice()],['Comes next',x.next?'“'+x.next.slice(0,60)+'”':'–'],['Waiting in chat',x.line?.length??0]].map(([a,b])=>h('div',h('small',a),h('b',String(b))))),
     h('div.acts',!x.show?btn('Start co-host',{class:'main',icon:'play',on:()=>act('start','twitch')}):btn('End her show',{class:'danger',icon:'stop',on:()=>act('end')}),btn(mic?'Microphone on':'Microphone off',{icon:mic?'mic':'micoff',on:()=>link.send('micSet',!mic)}),btn(x.mute?'Voice is off':'Mute voice',{icon:x.mute?'mute':'sound',on:()=>act('mute')}),btn('Interrupt',{icon:'stop',on:()=>link.send('interrupt')}),btn('Practice',{icon:'flask',on:()=>store.set('page','lab')}),btn(x.away?'I am back':'I am AFK',{icon:'moon',disabled:!x.show,on:()=>act('afk')}),btn('Stream Center',{icon:'studio',on:()=>store.set('page','desk')})))),
   h('div.cons',con('Twitch','chat',x.twitch?['green','Her co-host show runs']:['off','Not connected'],'desk'),con('TikTok','music',tk,'studio'),con('OBS','monitor',x.obs?.on?['green',x.obs.live?'On air, '+(x.obs.scene||''):'Connected, not on air']:['off','Not connected'],'studio'),con('VTube Studio','person',av?.state==='green'?['green','Connected']:['off','Not connected'],'control'),con('Discord','users',{on:['green','Connected'],connecting:['yellow','Connecting'],broken:['red','Broken']}[D.discord]||['off','Off'],'discord')),
   h('div.two',card('Wishes from viewers',{right:btn('Open',{class:'small',on:()=>hub.go('wishes')})},...(w.length?w.slice(0,4).map(r=>row(r.who+' · '+r.platform,r.kind+': '+r.text+(r.warn.length?' (look at the warning)':''),h('span.mb',r.warn.length?null:btn('Approve',{class:'small main',on:()=>hub.send({do:'approve',id:r.id,version:r.version})}),btn('No',{class:'small',on:()=>hub.send({do:'reject',id:r.id,version:r.version})})))):[h('p.sub','Nobody waits for your yes.')])),
    card('Creative work',{right:btn('Open',{class:'small',on:()=>hub.go('play:over')})},h('p.now1',D.text||'Nothing is being made.'),D.shown?row('On the stream',D.shown,btn('Hide',{class:'small danger',on:()=>hub.send({do:'hide'})})):null,h('div.acts',btn('Let Maya choose',{class:'small',on:()=>hub.send({do:'choose'})})))),
   h('div.two',card('Chat',{right:btn('Open',{class:'small',on:()=>store.set('page','desk')})},(x.trail||[]).length?h('div.prac.mini',x.trail.slice(0,7).map(r=>h('p.v',h('b',r.who),h('span',r.text||r.kind)))):h('p.sub','No chat now.')),
    card('Health and messages',{right:btn('Open',{class:'small',on:()=>store.set('page','control')})},...bad.slice(0,3).map(p=>row(p.name,p.says,lamp('red','Broken'))),h('div.facts',[['Processor',x.pc?.cpu!=null?Math.round(x.pc.cpu)+' %':'–'],['Graphics card',x.pc?.gpu!=null?Math.round(x.pc.gpu)+' %':'–'],['Memory',x.pc?.ram!=null?Math.round(x.pc.ram)+' %':'–']].map(([a,b])=>h('div',h('small',a),h('b',b)))),...(D.notes||[]).slice(0,4).map(n=>row(n.text,ago(n.at),n.go?btn('Look',{class:'small',on:()=>hub.go(n.go)}):null)))))
  const box=el.closest('.pagebox');if(box&&y)box.scrollTop=y}
 let t=0;const soon=()=>{if(t||!el.isConnected)return;t=setTimeout(()=>{t=0;if(!el.contains(document.activeElement)||document.activeElement===document.body||document.activeElement.matches('button'))draw()},700)}
 link.on('desk',x=>{if(x?.set){d=x;soon()}}).on('control',x=>{if(x?.parts){parts=x.parts;soon()}}).on('state',()=>soon()).on('online',()=>draw()).on('mood',m=>{mood=m?.name||m||mood});hub.on('doing',soon).on('wishes',soon)
 return{el,open:()=>{act('watch',true);link.send('control',null);hub.look('wishes',true);setTimeout(draw,0)},left:()=>{if(!hub.outside?.('desk'))act('watch',false);if(!hub.outside?.('wishes')&&!hub.outside?.('play'))hub.look('wishes',false)},last:()=>d}
}
/* ---- the line at the top: always the same things in the same place ---- */
function statusbar(hub,link,top,more){
 const S=h('div.status',{'aria-label':'Status'}),bell=ibtn('bell','Messages',()=>{const L=hub.doing.notes||[];seen=Date.now()/1000;draw();dialog('Messages',h('div',L.length?L.map(n=>row(n.text,ago(n.at),n.go?btn('Look',{class:'small',on:()=>hub.go(n.go)}):null)):h('p.sub','Nothing since she started.')),[['Close','main']])}),win=ibtn('app','Windows of their own',()=>more.windows());let d=null,seen=Date.now()/1000
 const stop=h('button.estop',{type:'button',title:'Silence, her show ends, and everything that she builds, shows or writes on Discord stops. Your stream goes on',onclick:()=>{link.send('guardSet','emergency');hub.send({do:'emergency'})}},icon('stop',16),h('span','Emergency stop'));document.body.append(stop)
 const chip=(c,t,tip,go,cls='')=>h('button.chip2',{type:'button',title:tip,class:cls,onclick:go},h('i',{class:c}),h('span',t))
 const draw=()=>{const on=link.online,x=d||{},D=hub.doing,n=D.pending||0;stop.hidden=!on;S.replaceChildren(...[chip(on?link.state==='speaking'?'purple':'green':'red',on?SAY[link.state]||'':'Not running','Maya',()=>store.set('page','dash')),chip(x.twitch?'green':'off','Twitch','Twitch: '+(x.twitch?'her show runs':'not connected'),()=>store.set('page','desk'),'opt'),chip((TIK[x.tiktok]||TIK.disconnected)[0],'TikTok','TikTok: '+(TIK[x.tiktok]||TIK.disconnected)[1],()=>store.set('page','studio'),'opt'),
   D.shown?chip('red','On stream: '+D.shown,'Viewers can see this. Click to change it',()=>hub.go('play:show')):null,D.text?chip('purple',D.text,'What she makes now',()=>hub.go('play:over'),'opt long'):null,chip(n?'yellow':'off',n+(n===1?' wish':' wishes'),'Wishes that wait for your yes',()=>hub.go('wishes'),n?'hot':''),D.brain?chip('off',short(D.brain),'Her brain',()=>store.set('page','person'),'opt far'):null].filter(Boolean))
  bell.classList.toggle('lit',(D.notes||[]).some(x=>x.at>seen));const b=more.badge('wishes');if(b){b.dataset.n=n||'';b.classList.toggle('has',!!n)}}
 link.on('desk',x=>{if(x?.set){const k=JSON.stringify([x.twitch,x.tiktok]);d=x;if(k!==draw.k){draw.k=k;draw()}}}).on('state',()=>draw()).on('online',()=>draw()).on('tiktok',x=>{if(x?.state){d={...d,tiktok:x.state};draw()}});hub.on('doing',draw).on('wishes',()=>{if(hub.w)draw()})
 draw();return{el:S,bell,win}
}
/* ---- windows of their own. They belong to this page: no second connection, and they close with it ---- */
function windows(hub,link,P){
 const NAME={wishes:'Request Center',desk:'Live desk: chat and sound',studio:'Platforms and OBS',preview:'Website preview',play:'Creative Playground',control:'System health',discord:'Discord'},SETS={default:'Default',streaming:'Streaming',gaming:'Gaming',development:'Development',practice:'Practice',compact:'Compact'}
 const open=new Map;let layout='default'
 const tell=(what,x={})=>link.online&&link.send('playground',{do:'windows',what,layout,...x}),key=k=>k==='preview'?'play':k
 const show=k=>{const old=open.get(k);if(old&&!old.closed){old.focus();return true}if(k==='preview'&&open.has('play')||k==='play'&&open.has('preview')){toast('The playground is in a window already.');return true}
  const w=window.open('','maya_'+k,'popup,width='+(k==='preview'||k==='play'||k==='control'?1100:560)+',height=760');if(!w){toast('The browser did not allow the window. Start Maya again once with "Start Maya 5.0.bat".',{icon:'warn',stay:9000});return false}
  const doc=w.document;doc.title='Maya window: '+k;doc.body.replaceChildren();doc.head.replaceChildren();const l=doc.createElement('link');l.rel='stylesheet';l.href=location.origin+'/style.css';const t=doc.createElement('title');t.textContent='Maya window: '+k;doc.head.append(t,l);doc.documentElement.lang='en'
  const top=h('header.wintop',h('b',NAME[k]),h('div.sp'),btn('Stay on top',{class:'small',icon:'pin',on:()=>tell('top',{key:k})}),btn('Back into Maya',{class:'small',on:()=>w.close()})),body=h('main.winbody',P[key(k)].el);const root=h('div.winroot',top,body);doc.body.append(doc.adoptNode(root));open.set(k,w);P[key(k)].open();if(k==='preview')P.play.tab('studio')
  w.addEventListener('keydown',e=>{if(e.key==='Escape')link.send('interrupt')});const gone=()=>{if(open.get(k)!==w)return;open.delete(k);document.adoptNode(P[key(k)].el);P[key(k)].left();hub.tell('windows')};w.addEventListener('pagehide',gone);const c=setInterval(()=>{if(w.closed){clearInterval(c);gone()}},800)
  setTimeout(()=>tell('put',{key:k}),500);hub.tell('windows');return true}
 setInterval(()=>{if(open.size)tell('keep',{keys:[...open.keys()]})},4000);addEventListener('beforeunload',()=>{for(const w of open.values())w.close()})
 const use=name=>{const L=hub.doing.layouts?.sets?.[name];if(!L)return;tell('keep',{keys:[...open.keys()]});layout=name;for(const[k,w]of[...open])if(!L.includes(k))w.close();for(const k of L)if(!show(k))break;for(const k of L)setTimeout(()=>tell('put',{key:k}),600)}
 const menu=()=>{const y=hub.doing.layouts||{sets:{},own:[],top:[]},name=h('input.text',{type:'text',maxLength:24,placeholder:'My layout','aria-label':'Name of the layout'});let shut;shut=dialog('Windows of their own',h('div',h('p.sub','Move them to your other monitors. Maya remembers where each one stood. Nothing of this is in the picture for the stream.'),h('div.acts',...Object.keys(y.sets).map(k=>btn(SETS[k]||k,{class:'small'+(k===layout?' main':''),on:()=>{shut();use(k)}}))),...Object.entries(NAME).map(([k,n])=>row(n,y.top.includes(k)?'Stays on top':'',btn(open.has(k)?'Bring back':'Open',{class:'small',on:()=>{shut();open.has(k)?open.get(k).close():show(k)}}))),row('Keep these windows as a layout','',h('span.mb',name,btn('Keep',{class:'small',on:()=>{if(!/^[\w ]{1,24}$/.test(name.value.trim()))return toast('Only letters and numbers.');layout=name.value.trim();tell('save',{keys:[...open.keys()]});shut()}}))),...y.own.map(k=>row('Layout "'+k+'"','',btn('Delete',{class:'small danger',on:()=>{tell('drop',{layout:k});shut()}})))),[['Close','main']],{class:'bigdlg'})}
 const out=p=>[...open.keys()].find(k=>key(k)===p);hub.outside=p=>!!out(p);hub.on('front',p=>open.get(out(p))?.focus())
 return{menu,show,out:p=>out(p),gone:p=>h('div.empty',icon('app',28),h('b','This page is in a window of its own'),h('div.acts',btn('Show it',{class:'main',on:()=>open.get(out(p))?.focus()}),btn('Bring it back',{on:()=>open.get(out(p))?.close()})))}
}
/* ---- practice, all of it in one place, and all of it private ---- */
function lab(hub,link,prac){
 const el=h('div.ctl'),ask=t=>{link.send('question',t)?toast('Sent: '+t):toast('Maya is not connected.')},act=(k,v)=>link.send('deskSet',{[k]:v})
 const b=(t,say,c='')=>btn(t,{class:c,on:()=>ask(say)}),F=['happy','laughing','smug','shocked','angry','thinking']
 const draw=()=>fill(el,
  h('p.warnline.calm',icon('lock',16),'Practice is private. Nothing goes online, and pretend viewers are never remembered as real ones.'),
  card('Practice a show',{},row('With pretend viewers','They write like real ones',b('Start','Start practice mode with viewers','small main')),row('Only the two of you','',b('Start','Start practice mode','small')),row('Alone, with nobody there','Start practice first, then she hosts an empty stream',btn('Host alone',{class:'small',on:()=>act('auto',true)})),row('End it','',b('Stop practice','Stop practice','small danger'))),prac,
  card('Practice the Request Center',{tag:'Simulated',sub:'Three pretend viewers wish for a website, a game and a meme. Say yes, edit or say no, and look at what she builds. Her real brain works, and nobody else sees it.'},h('div.acts',btn('Send the pretend wishes',{class:'main',on:()=>{hub.send({do:'rehearse'});hub.go('wishes')}}),btn('Look at the presentation in private',{on:()=>hub.go('play:show')}))),
  card('Practice Discord',{tag:'Simulated'},row('A talk without Discord','',btn('Open',{class:'small',on:()=>hub.go('discord')}))),
  card('Voice and face',{sub:'Only before a stream: you hear it on your speakers.'},row('Her voice in each mood','',h('span.mb',F.map(f=>btn(f,{class:'small',on:()=>act('hear',f)})))),row('Her face','VTube Studio has to be open',h('span.mb',F.map(f=>btn(f,{class:'small',on:()=>act('face',f)}))))),
  card('Training without viewers',{sub:'By the hour, overnight or for several days, with reports.'},row('Training and reports','',btn('Open Learning',{class:'small',on:()=>store.set('page','learning')}))),
  card('Compare her versions',{},row('Test Maya 6.1.bat','Three versions of her in 150 situations, and a blind test for you. It is in her folder',null)))
 return{el,open:draw,left:()=>{}}
}

return{NAV7,SUB,dashboard,lab,statusbar,windows}})();
M['sections.js']=(()=>{
// Pages of parts that somebody else builds (Avatar Studio, Performance Center, Gaming Mode, Brain Benchmark, Hardware Monitor). python/sections.py says which of them are there. What is not there is not in the menu.
const {h,btn,row,card,dialog,page,fill}=M['kit.js'];
const OWN={},NAME={avatar:'Avatar Studio',performance:'Performance Center',gaming:'Gaming Mode',benchmark:'Brain Benchmark',hardware:'Hardware Monitor',companion:'Mobile Companion'}
/** A page with a drawing of its own: section('avatar', hub => ({el, open, left, data})). Files for that go into pages/ext/ */
const section=(id,make)=>{OWN[id]=make}
const lamp=(c,t)=>h('span.lamp',{class:c},h('i'),t)
function plain(hub,id){
 const el=h('div.ctl'),act=(a,v)=>hub.send({do:'section',id,act:a,value:v}),button=b=>btn(b.text,{class:(b.main?'main ':'')+(b.danger?'danger ':'')+'small',disabled:b.off,on:()=>b.sure?dialog(b.text+'?',h('p',b.sure),[['Cancel','quiet'],[b.text,b.danger?'danger':'main',()=>{act(b.act,b.value)}]]):act(b.act,b.value)})
 const ctl=(c,name)=>{if(!c)return null;if(c.kind==='button')return button(c);if(c.kind==='lamp')return lamp(c.color,c.text);if(c.kind==='switch')return h('button.sw',{type:'button',role:'switch','aria-label':name,'aria-checked':String(c.on),onclick:()=>act(c.act,!c.on)},h('i'))
  if(c.kind==='choice')return h('div.pick',h('select',{'aria-label':name,onchange:e=>act(c.act,e.target.value)},c.choices.map(([k,t])=>{const o=h('option',{value:k},t);if(k===c.value)o.selected=true;return o})))
  const out=h('output',c.value+c.unit),r=h('input',{type:'range',min:c.low,max:c.high,step:c.step,'aria-label':name});r.value=c.value;const p=()=>r.style.setProperty('--p',100*(r.value-c.low)/(c.high-c.low||1)+'%');p();r.oninput=()=>{out.textContent=r.value+c.unit;p()};r.onchange=()=>act(c.act,+r.value);return h('div.slide',r,out)}
 const draw=d=>{const f=el.ownerDocument.activeElement;if(el.contains(f)&&f.matches('input,select'))return
  fill(el,d.sub?h('p.sub',d.sub):null,d.cards.map(c=>card(c.title,{sub:c.sub,right:c.lamp?lamp(c.lamp.color,c.lamp.text):null},c.text?h('p',c.text):null,c.picture?h('img.code',{src:c.picture,alt:'Square for the camera of the phone'}):null,c.facts.length?h('div.facts',c.facts.map(([a,b])=>h('div',h('small',a),h('b',b||'–')))):null,
   ...c.bars.map(b=>row(b.name,b.text,h('div.meter',h('i',{style:{width:(b.value==null?0:Math.max(0,Math.min(100,100*b.value/b.of)))+'%'}})))),...c.rows.map(r=>row(r.title,r.text,ctl(r.control,r.title))),c.buttons.length?h('div.acts',c.buttons.map(button)):null,c.log.length?h('pre.recap',c.log.join('\n')):null)))}
 return{el,open:()=>hub.send({do:'section',id}),left:()=>hub.send({do:'section',id:''}),data:draw}
}
/** The pages for live-app.js. The menu gets a button for each part that is there, and loses it when the part goes away. */
function sections(hub,box,button,shown){
 const made={},get=id=>made[id]||=(OWN[id]||(h2=>plain(h2,id)))(hub),P={};let was='',now=''
 for(const id in NAME)P['x_'+id]=()=>{const m=get(id);now=id;setTimeout(()=>m.open(),0);return page(NAME[id],'',m.el)}
 hub.on('section',d=>{if(d&&made[d.id])made[d.id].data?.(d)})
 hub.on('doing',()=>{if(now&&shown()!=='x_'+now){made[now]?.left?.();now=''}const L=hub.doing.sections||[],k=L.map(x=>x.id).join();if(k===was)return;was=k;fill(box,L.map(x=>button(['x_'+x.id,x.name,x.icon])));const b=box.querySelector('[data-k='+shown()+']');b?.classList.add('on')})
 return P
}

return{sections}})();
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
M['control.js']=(()=>{
// The Live Control Center: updates while Maya runs, her parts, and the way back. Everything in it comes from python/live_parts.py. What nobody measured stands here as a dash, never as a guess.
const {h,clear,btn,row,card,toast,dialog,store}=M['kit.js'];
const TABS=[['over','Overview'],['up','Live Updates'],['parts','Components'],['health','System Health'],['back','Recovery'],['hist','Update History'],['adv','Advanced']]
const WORD={green:'Works',blue:'Loading',yellow:'Look at it',red:'Broken',off:'Off'}
const STATE={found:['Update available','blue'],checking:['Checking','purple'],ready:['Ready','green'],waiting:['Waiting for a good moment','yellow'],busy:['Updating','purple'],next:['Needs a start of Maya','orange'],refused:['Not possible','red'],conflict:['You changed this file','red'],put:['Waits for the next start','orange'],done:['Applied','green'],back:['Taken back','yellow'],failed:['Failed','red']}
const LEVEL={1:'Level 1, at once',2:'Level 2, between two sentences',3:'Level 3, swapped while she runs',4:'Level 4, one part begins again',6:'Level 6, needs a start of Maya'}
const long=s=>{if(s==null)return'–';s=Math.round(s);return s<90?s+' s':s<5400?Math.round(s/60)+' min':Math.floor(s/3600)+' h '+Math.floor(s%3600/60)+' min'}
const ago=t=>t?long(Date.now()/1000-t)+' ago':'never'
const num=(v,u='',d=0)=>v==null?'–':Number(v).toFixed(d)+u
const day=t=>new Date(t*1000).toLocaleString([], {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})
function control(link,nav){
 const el=h('div.ctl'),tabs=h('div.seg.ctltabs',{role:'tablist','aria-label':'Live Control Center'}),body=h('div.ctlbody');let tab='over',d=null,open=new Set(),quick=0
 const send=x=>{if(!link.send('control',x)&&x)toast('Connect to Maya first.')}
 const light=(c,t)=>h('span.lamp',{class:c},h('i'),t)
 const badge=()=>{const b=nav();if(!b)return;const n=(d?.updates||[]).filter(u=>['found','ready','next','conflict','refused'].includes(u.state)).length;b.dataset.n=n||'';b.classList.toggle('has',!!n)}
 const facts=rows=>h('div.facts',rows.map(([a,b,c])=>h('div',h('small',a),h('b',b),c?h('small',c):null)))
 const more=(k,t,...kids)=>{const e=h('details',{open:open.has(k)},h('summary',t),...kids);e.addEventListener('toggle',()=>e.open?open.add(k):open.delete(k));return e}
 const sw=(k,t,s)=>row(t,s,h('button.sw',{type:'button',role:'switch','aria-label':t,'aria-checked':String(!!d.settings[k]),onclick:()=>send({[k]:!d.settings[k]})},h('i')))
 const sure=(t,text,yes,go)=>dialog(t,h('p',text),[['Cancel','quiet'],[yes,'main',()=>{go()}]])
 /* one update */
 const update=u=>{const[s,c]=STATE[u.state]||[u.state,'blue'],busy=['checking','waiting','busy'].includes(u.state);return h('div.upd',
  h('header',h('b',u.title),light(c,s)),
  u.why?h('p',u.why):null,
  h('div.facts',[['Files',u.count],['How',u.how||'Not checked yet'],['She goes on talking',u.level?u.speaks?'Yes':'No':'–'],['Twitch and TikTok stay',u.level?u.platforms?'Yes':'For some seconds not':'–'],['Way back','Yes']].map(([a,b])=>h('div',h('small',a),h('b',String(b))))),
  u.reason?h('p.why',u.reason):null,u.care?h('p.why','It changes the health log or the journal, so it never happens by itself.'):null,
  u.waits?.length?h('p.why','This is in the middle of something and takes the change when it begins anew: '+u.waits.join(', ')+'.'):null,u.notes?.length?h('p.why',u.notes.join(' ')):null,
  more('f'+u.id,'What changed',h('ul.files',u.files.slice(0,60).map(f=>h('li',f))),h('p.why',[u.by&&'Made by '+u.by,u.source==='local'?'Changed in the program folder':u.source==='github'?'From GitHub':'From the folder Updates',u.commit&&'Commit '+u.commit,u.parts?.length&&'Parts: '+u.parts.join(', '),LEVEL[u.level]].filter(Boolean).join(' · '))),
  h('div.acts',u.state==='ready'||u.state==='next'?btn(u.level===6?'Take it at the next start':u.level===4?'Apply, and begin that part again':'Apply',{class:'main',on:()=>send({apply:u.id})}):null,u.state==='next'&&u.source==='local'?null:null,!busy?btn('Check again',{class:'small',on:()=>send({check:u.id})}):null))}
 const P={
  over:()=>{const n=d.numbers,ok=d.parts.filter(p=>p.state==='green').length,bad=d.parts.filter(p=>['red','yellow'].includes(p.state)),find=id=>d.parts.find(p=>p.id===id)||{};return[
   card('Maya '+d.version,{sub:'She has been running for '+long(n.up)+(n.show!=null?'. This show: '+long(n.show)+'.':'. No show is running.'),right:bad.some(p=>p.state==='red')?light('red','Something is broken'):bad.length?light('yellow',bad.length+' to look at'):light('green','All that is on works')},
    h('div.acts',btn('Check for updates',{on:()=>send({do:d.settings.github?'github':'scan'})}),btn('Scan local changes',{on:()=>send({do:'scan'})}),btn('Apply safe updates',{class:'main',on:()=>send({do:'safe'})}),btn('Apply all that fit',{on:()=>sure('Apply all that fit?','One part may begin again, for example her face or this window. What needs a start of Maya waits for the next one. She never stops a stream.','Apply',()=>send({do:'all'}))}),btn('Health check',{on:()=>send({do:'health'})}),btn('See what waits',{on:()=>go('up')}),btn('Undo the last update',{on:()=>send({do:'undo'})}))),
   d.updates.length||d.next.length?card('Updates',{},...d.updates.map(u=>row(u.title,u.how||u.reason||'',light((STATE[u.state]||[0,'blue'])[1],(STATE[u.state]||[u.state])[0]))),...d.next.map(u=>row(u.title,'Comes before Maya starts the next time',light('orange','Waits for a start')))):null,
   bad.length?card('Look at this',{},...bad.map(p=>row(p.name,p.says,light(p.state,WORD[p.state])))):null,
   card('Now',{},facts([['Mode',d.mode,d.live?'You are live':'Not live'],['Brain',d.brain],['Voice',d.voice],['Parts that work',ok+' of '+d.parts.filter(p=>p.state!=='off').length,d.parts.filter(p=>p.state==='off').length+' are off'],['Processor',num(n.cpu,' %')],['Memory of the PC',num(n.ram,' %')],['Graphics card',num(n.gpu,' %')],['Graphics memory',n.vram==null?'–':num(n.vram,' GB',1),n.vram_total?'of '+num(n.vram_total,' GB'):''],['First word written',num(n.first,' s',1),'the middle of the last answers to you'],['First sound',num(n.sound,' s',1),n.answers?'the middle of '+n.answers:'not measured yet'],['People who wait',num(n.queue)]])),
   card('Connections',{},...['twitch','tiktok','obs','avatar','brain'].map(i=>{const p=find(i);return row(p.name,p.says,light(p.state,WORD[p.state]))})),
   card('Last',{},row('Last update',d.last?d.last.title+', '+ago(d.last.at):'None yet',null),row('Last repair by herself',d.healed[0]?d.healed[0].part+': '+d.healed[0].text+' '+ago(d.healed[0].at):'None since she started',null),row('Version',(d.build?'Commit '+d.build:'No commit is known')+(d.branch?' · '+d.branch:''),null))]},
  up:()=>[
   card('How updates are taken',{sub:'Maya always checks an update first, keeps the old files, and takes it back when it makes faults.'},h('div.modes',{role:'radiogroup','aria-label':'How updates are taken'},d.modes.map(m=>h('button.mode',{type:'button',role:'radio','aria-checked':String(d.settings.mode===m.id),onclick:()=>send({mode:m.id})},h('b',m.name),h('small',m.text))))),
   d.updates.length?card('Updates',{right:btn('Apply safe updates',{class:'main small',on:()=>send({do:'safe'})})},...d.updates.map(update)):card('Updates',{},h('p.sub','Nothing is waiting. New ones show up here by themselves.')),
   d.bad.length?card('Not taken',{},...d.bad.map(b=>row(b.name,b.why,light('red','Refused')))):null,
   d.next.length?card('At the next start',{sub:d.keeper?'Maya can start again by herself when you want that.':'Close Maya and open her again with "Start Maya 5.0.bat".'},...d.next.map(u=>row(u.title,'Is put in place before she starts',light('orange','Waits')))):null],
  parts:()=>[card('Components',{sub:'Green means that it did its work or answers right now. Begin one again and everything else goes on.'},...d.parts.map(p=>h('div.part',h('header',h('div',h('b',p.name),h('small',p.text)),light(p.now?'purple':p.state,p.now?'Begins again':WORD[p.state])),h('p',p.says),
    more('p'+p.id,'Details',facts([['Worked last',ago(p.good)],['Begun again',p.again+' times'],['Last fault',p.error||'None'],['Can begin again',p.can?'Yes':'No'],['What that interrupts',p.stops||'–']])),
    h('div.acts',btn('Test',{class:'small',on:()=>send({test:p.id})}),p.can?btn('Begin again',{class:'small',disabled:p.now,on:()=>p.stops&&!p.stops.startsWith('Nothing')?sure('Begin '+p.name+' again?',p.stops,'Begin again',()=>send({again:p.id})):send({again:p.id})}):null))))],
  health:()=>{const n=d.numbers;return[card('System health',{right:btn('Check now',{class:'small',on:()=>send({do:'health'})})},facts([['Maya runs for',long(n.up)],['Memory of Maya',num(n.mine,' GB',2),'most: '+num(n.mine_top,' GB',2)],['Memory of the PC',num(n.ram,' %')],['Processor',num(n.cpu,' %')],['Graphics card',num(n.gpu,' %')],['Graphics memory',num(n.vram,' GB',1),n.vram_top?'most: '+num(n.vram_top,' GB',1):''],['Heat of the card',num(n.temp,' °C')]])),
   card('How fast she is',{sub:'Only your talks with her are measured here.'},facts([['First word written',num(n.first,' s',1)],['First sound',num(n.sound,' s',1)],['Longest silence of this show',long(n.silence)]])),
   card('Work',{},facts([['People who wait',num(n.queue)],['Messages answered',num(n.answered)],['Messages left out',num(n.skipped),'when many write at once'],['Lost in TikTok',num(n.lost)],['Jobs in the background',num(n.tasks)],['Threads',num(n.threads)],['Faults on this page',num(n.faults)]])),
   card('Report for Claude or ChatGPT',{sub:'Numbers, states and the kinds of faults. No messages, no names, no keys.'},h('div.acts',btn('Export diagnostic report',{class:'main',on:()=>send({do:'report'})})))]},
  back:()=>[card('The way back',{sub:'Before each update the old files are kept. The last twelve are there.'},h('div.acts',btn('Restore last working version',{class:'main',on:()=>sure('Take the last update back?','The files and the running program go back to how they were before it. What she learned and remembers stays.','Take it back',()=>send({do:'undo'}))}))),
   card('When something breaks',{sub:'Twitch, TikTok, OBS and VTube Studio connect again by themselves. For her brain program, Lumi Spark and the quick hearing she tries three times, with longer breaks, and then leaves it alone.'},sw('heal','Repair by herself','Never against your mute, your pause or the emergency stop'),sw('back','Take an update back when it makes faults','Three faults in its files within three minutes'),d.keeper?sw('reopen','Open her again after a crash','At most three times in ten minutes. Never after you closed her, and she never starts a stream'):row('Open her again after a crash','Only when she was started with the new "Start Maya 5.0.bat"',null)),
   card('What she repaired',{},...(d.healed.length?d.healed.map(x=>row(x.part,x.text,h('small',day(x.at)))):[h('p.sub','Nothing since she started.')])),
   card('Start Maya again',{sub:d.keeper?'Only needed for updates that say so. She does not start a stream by herself.':'She can not do that by herself this time. Close her and open "Start Maya 5.0.bat".'},d.keeper?h('div.acts',btn('Start again now',{on:()=>sure('Start Maya again now?',d.live?'You are live. She will be silent for about a minute.':'She is gone for about a minute.','Start again',()=>send({do:'restart'}))}),btn(d.again==='stream'?'Do not start again':'After the stream',{on:()=>send({do:'restart_later'})})):null)],
  hist:()=>[card('Update history',{},...(d.history.length?d.history.map(r=>h('div.upd',h('header',h('b',r.title),light((STATE[r.state]||[0,'blue'])[1],(STATE[r.state]||[r.state])[0])),h('small',day(r.at)+' · '+r.count+(r.count===1?' file':' files')+(r.level?' · '+(LEVEL[r.level]||''):'')+(r.commit?' · '+r.commit:'')),r.text?h('p.why',r.text):null,more('h'+r.at,'Files',h('ul.files',r.files.map(f=>h('li',f)))),r.can?h('div.acts',btn('Take it back',{class:'small',on:()=>send({undo:r.point})})):null)):[h('p.sub','No update was taken yet.')]))],
  adv:()=>[card('Switches',{},sw('detect','Look for updates','In the folder Updates, every five seconds'),sw('local','Look for changed files','When somebody changes a file right in the program folder'),sw('github','Look on GitHub','Every 20 minutes, only on the branch below'),sw('check','Check them by herself','Changes nothing'),sw('apply','Take safe ones by herself','Only when the check was good, and between two sentences'),sw('parts','One part may begin again','For example her face, for a second'),sw('defer','Not while I am live','For updates that interrupt a part'),sw('tell','Tell me in this window','Viewers never see or hear it')),
   card('GitHub',{sub:d.settings.repo},row('Branch','Only this one is looked at. Nothing is pulled into the program folder.',h('div.pick',h('input.text',{type:'text',value:d.settings.branch,'aria-label':'Branch',maxLength:80,onchange:e=>send({branch:e.target.value.trim()})}),btn('Look now',{class:'small',on:()=>send({do:'github'})})))),
   card('Folder for updates',{sub:'Claude, ChatGPT or you put a finished update here. LIVE-UPDATE-GUIDE.md says how.'},h('p.files',d.folder))]}
 const go=t=>{tab=t;draw()}
 const draw=()=>{for(const b of tabs.children)b.setAttribute('aria-selected',String(b.dataset.t===tab));const y=body.closest('.pagebox')?.scrollTop||0;clear(body).append(...(d?P[tab]().filter(Boolean):[card('',{},h('p.sub',link.online?'Maya is looking at herself.':'Maya is not connected.'))]));const box=body.closest('.pagebox');if(box)box.scrollTop=y}
 for(const[t,n]of TABS)tabs.append(h('button',{type:'button',role:'tab','data-t':t,onclick:()=>go(t)},n))
 el.append(tabs,body)
 link.on('control',x=>{if(!x)return
  if('how'in x){if(x.how==='style'){const l=document.querySelector('link[rel=stylesheet]');if(l){const n=l.cloneNode();n.href='style.css?'+Date.now();n.onload=()=>l.remove();l.after(n)}}
   else if(x.how==='page'){toast('The window loads again. Maya goes on.');setTimeout(()=>location.reload(),900)}
   else if(x.how==='go')store.set('page','control')
   if(x.note)toast(x.note,{icon:x.how==='bad'?'warn':undefined,stay:7000,act:x.how==='new'?['Look',()=>{tab='up';store.set('page','control')}]:undefined});send(null);return}
  if(x.error){toast('The Live Control Center could not do that.');return}
  d=x;if(d.said)toast(d.said,{stay:6500});badge();const f=document.activeElement;if(el.isConnected&&!(el.contains(f)&&f.matches('input[type=text]')))draw()})
 link.on('hello',()=>send(null)).on('online',on=>{if(!on&&el.isConnected){d=null;draw()}})
 setInterval(()=>{if(link.online&&!document.hidden&&(el.isConnected||++quick%6===0))send(null)},5000)
 draw()
 return{el,open:()=>{send(null);draw()}}
}

return{control}})();
M['live-app.js']=(()=>{
// The real window of Maya 5.0. Everything it shows comes from the program. There is no sample data in it, and what the program does not send is not shown.
const {h,$,icon,store,btn,ibtn,toggle,slider,choice,toast,dialog,clear,time,scope,row,card,page}=M['kit.js'];
const {Aura}=M['aura.js'];
const {LiveLink}=M['live-link.js'];
const {Care}=M['care.js'];
const {control}=M['control.js'];
const {MayaVoice}=M['voice.js'];
const {MayaHighlights}=M['highlights.js'];
const {MayaPerformance}=M['performance.js'];
const {desk}=M['desk.js'];
const {Hub,short}=M['hub.js'];
const {requests}=M['requests.js'];
const {playground}=M['playground.js'];
const {discord}=M['discord.js'];
const {sections}=M['sections.js'];
const {NAV7,SUB,dashboard,statusbar,windows,lab}=M['center.js'];
const {emptyState,takePage,voiceData,highlightsData,performanceData,voiceActions,highlightsActions}=M['host.js'];
const SAY={idle:'',listening:'Listening',thinking:'Thinking',speaking:'Speaking',researching:'Looking it up',executing:'Working on it',error:'Something went wrong',interrupted:'Go ahead',sleeping:'Asleep'}
const MODES={companion:['Personal Companion','Talks with you, helps on the PC, speaks up now and then.','heart'],gaming:['Gaming Companion','Short remarks while you play.','game'],cohost:['Stream Co-host','Talks with you and your chat while you lead the show.','users'],host:['Autonomous Host','Runs the show alone until you take it back.','studio'],practice:['Practice Mode','A private rehearsal. Nothing goes online.','flask'],quiet:['Quiet Mode','Only answers when you ask.','moon']}
const NAV=[['home','Home','home'],['desk','Maya Studio','monitor'],['control','Live Control Center','pulse'],['studio','Stream','studio'],['voice','Voice','sound'],['highlights','Highlights','star'],['learning','Learning','flask'],['performance','Performance','sliders'],['memory','Memory','memory'],['care','Health log','clock'],['settings','Settings','settings']]
const DEF={page:'dash',seven:true,side:true,talk:false,talkFull:false,font:100,calm:matchMedia('(prefers-reduced-motion:reduce)').matches,stamps:true,subs:true,bright:false,preset:'high',fps:'0',density:100,savegame:true,fold:true,barx:-1,bary:-1,deskshut:'',desksmall:false}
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
 const seven=store.get('seven'),groupOf=p=>seven?NAV7.flatMap(g=>g[1]).find(x=>x[0]===p||x[3]?.includes(p)):null,lastSub={}
 const navB=([k,n,ic,sub])=>h('button.nav',{type:'button','data-k':k,'data-tip':n,onclick:()=>go(sub?lastSub[k]||sub[0]:k)},icon(ic,20),h('span',n)),navs=()=>seven?NAV7.flatMap(([t,L])=>[h('small.navcap',t),...L.map(navB),t==='System'?h('div.navmore'):null].filter(Boolean)):[...NAV.map(navB),h('div.navmore')];root.classList.toggle('seven',seven)
 side.append(h('div.brand',h('i.mark'),h('b','Maya')),...navs(),h('div.sp'),h('button.nav.fold',{type:'button','data-tip':'Show names',onclick:()=>store.flip('side')},icon('side',20),h('span','Make smaller')))
 const wide=()=>store.get('side')&&innerWidth>=760,fold=()=>root.classList.toggle('narrowside',!wide());store.on('side',v=>{fold();side.querySelector('.fold').setAttribute('aria-label',v?'Make the sidebar smaller':'Show the names in the sidebar')})
 /* ---- top bar ---- */
 const name=h('b','Maya'),modeB=h('button.modeb',{type:'button',hidden:true,'aria-haspopup':'menu',onclick:e=>menu(e.currentTarget)}),con=h('span.st',h('i.dot'),h('span','Connecting')),micI=h('button.st',{type:'button',hidden:true,onclick:()=>link.send('micSet',!micOn)})
 top.append(h('div.ttl',name),modeB,h('div.statusat'),h('div.sp'),con,micI,h('span.vsep'),ibtn('mini','Small window on top of others',()=>popOut()),ibtn('chat','Conversation (Ctrl+J)',()=>{if(store.get('page')!=='home'){store.set('talk',true);go('home')}else store.flip('talk')},'talkb'))
 let openP=null;const shutP=()=>{openP?.e.remove();openP?.b.setAttribute('aria-expanded',false);openP=null}
 addEventListener('pointerdown',e=>{if(openP&&!openP.e.contains(e.target)&&!openP.b.contains(e.target))shutP()},true)
 const menu=b=>{if(openP)return shutP();const r=b.getBoundingClientRect(),z=+getComputedStyle(root).zoom||1,L=(hi.modes||[]).filter(m=>MODES[m]),e=h('div.pop.glass',{role:'menu'},h('small.cap2','What Maya is for right now'),L.map(m=>h('button.mi',{type:'button',role:'menuitemradio','aria-checked':hi.mode===m,onclick:()=>{shutP();link.send('modeSet',m)}},icon(MODES[m][2],19),h('div',h('b',MODES[m][0]),h('small',MODES[m][1])),hi.mode===m&&icon('check',16))));e.style.top=(r.bottom/z+10)+'px';e.style.left=r.left/z+'px';root.append(e);openP={b,e};b.setAttribute('aria-expanded',true);e.querySelector('button')?.focus()}
 const drawTop=()=>{
  name.textContent='Maya'+(hi.version?' '+str(hi.version,12):'');const m=MODES[hi.mode];modeB.hidden=!m;if(m)clear(modeB).append(icon(m[2],16),h('span',m[0]),(hi.modes||[]).length>1?icon('down',14):'');if(m)modeB.title=m[0];modeB.disabled=(hi.modes||[]).length<2
  micI.hidden=micOn===null;if(micOn!==null){clear(micI).append(icon(micOn?'mic':'micoff',16),h('span',micOn?'Microphone on':'Microphone off'));micI.title=micOn?'Microphone on':'Microphone off';micI.classList.toggle('off',!micOn);micI.setAttribute('aria-pressed',micOn)}
  vb.hidden=voiceOn===null;vb.replaceChildren(icon(voiceOn===false?'mute':'sound'));vb.classList.toggle('off',voiceOn===false)
  if(streaming!==wasLive){wasLive=streaming;for(const m of chat){if(streaming)m.open=false;m.draw?.()}if(find.value)drawLog()}care.cover?.();const cb=side.querySelector('[data-k=care]');cb.hidden=!hi.pages?.includes('care');cb.lastChild.textContent=streaming?'':'Health log';cb.dataset.tip=streaming?'Clock':'Health log';drawGuard();quality()}
 let tik={state:'disconnected',on:false,titles:true};
 /* ---- always in reach while others can see or hear this PC. The keys work without this window too ---- */
 let guard={privacy:false,keys:{}};
 /* The bar stands where Robin puts it: drag it, or use the arrow keys on the grip. A double click brings it back to its place. Kept as a part of the window, so it is never out of sight */
 const zoom=()=>+getComputedStyle(root).zoom||1,put=()=>{const x=store.get('barx'),y=store.get('bary'),own=x>=0&&y>=0;banner.classList.toggle('own',own);if(!own){banner.style.removeProperty('left');banner.style.removeProperty('top');return}
  const z=zoom(),w=innerWidth/z,t=innerHeight/z,r=banner.getBoundingClientRect();banner.style.left=Math.max(6,Math.min(w-r.width/z-6,x*w))+'px';banner.style.top=Math.max(6,Math.min(t-r.height/z-6,y*t))+'px'};
 const moved=(left,y)=>{store.set('barx',Math.min(.98,Math.max(0,left/innerWidth)));store.set('bary',Math.min(.98,Math.max(0,y/innerHeight)));put()};
 const grip=h('button.grip',{type:'button','aria-label':'Move this bar with the arrow keys','data-tip':'Drag to move. Double click: back to its place',onkeydown:e=>{const d={ArrowLeft:[-24,0],ArrowRight:[24,0],ArrowUp:[0,-24],ArrowDown:[0,24]}[e.key];if(!d)return;e.preventDefault();const r=banner.getBoundingClientRect();moved(r.left+d[0],r.top+d[1])}},'⠿');
 banner.addEventListener('dblclick',e=>{if(e.target.closest('button:not(.grip)'))return;store.set('barx',-1);store.set('bary',-1);put()});
 let drag=null;banner.addEventListener('pointerdown',e=>{if(e.button||e.target.closest('button:not(.grip)'))return;const r=banner.getBoundingClientRect();drag={x:e.clientX-r.left,y:e.clientY-r.top,a:e.clientX,b:e.clientY,on:false};banner.setPointerCapture(e.pointerId)});
 banner.addEventListener('pointermove',e=>{if(!drag)return;if(!drag.on&&Math.hypot(e.clientX-drag.a,e.clientY-drag.b)<4)return;drag.on=true;banner.classList.add('drag');moved(e.clientX-drag.x,e.clientY-drag.y)});
 for(const k of['pointerup','pointercancel'])banner.addEventListener(k,()=>{drag=null;banner.classList.remove('drag')});addEventListener('resize',()=>put());
 const drawGuard=()=>{clear(banner);const k=n=>guard.keys?.[n]?' ('+guard.keys[n]+')':'',b=(n,t,tip,c='')=>h('button'+c,{type:'button','data-tip':tip+k(n==='privacyOff'?'privacy':n),onclick:()=>link.send(n==='mic'?'micSet':'guardSet',n==='mic'?!micOn:n)},t);
  if(streaming)banner.append(h('span.red.guard',{role:'group','aria-label':'Safety'},grip,h('span.air',h('i.dot'),tik.on?'You are on TikTok':air),b('quiet','Quiet','Silent at once, the show goes on'),b('mic',micOn===false?'Mic on':'Mic off','My ears. Viewers hear the microphone in OBS'),b('emergency','Emergency stop','Silence, and my show and my texts end. The stream itself goes on','.warn')));
  if(guard.privacy&&guard.told)banner.append(h('span',{role:'status'},guard.told));put()};
 link.on('guard',d=>{if(d&&typeof d==='object'){guard=d;drawGuard()}})
 /* ---- command bar ---- */
 const inp=h('input',{type:'text',placeholder:'Talk to Maya, or type here','aria-label':'Message to Maya',autocomplete:'off',maxLength:4000}),micB=ibtn('mic','Talk',()=>link.send('push'),'big'),vb=ibtn('sound','Voice on or off',()=>link.send('outputSet',voiceOn===false)),stopB=ibtn('stop','Stop her (Esc)',()=>link.send('interrupt'),'stopb'),sendB=h('button.ib.sendb',{type:'submit','aria-label':'Send','data-tip':'Send'},icon('send'))
 bar.append(micB,inp,vb,stopB,sendB)
 const ask=()=>{const t=inp.value.trim();if(!t)return;if(link.send('question',t))inp.value='';else toast('Maya is not connected. Your text stays here.',{icon:'warn'})}
 /* ---- conversation ---- */
 const chat=[],log=h('div.log',{role:'log','aria-label':'Messages'}),find=h('input',{type:'search',placeholder:'Search','aria-label':'Search the conversation',oninput:()=>drawLog()}),fullB=ibtn('expand','Larger',()=>store.flip('talkFull'))
 talk.append(h('header',h('h2','Conversation'),h('div.sp'),fullB,ibtn('close','Close',()=>store.set('talk',false))),h('div.find',icon('search',16),find),log)
 const veil=m=>streaming&&store.get('fold')&&!!m.private&&!m.public&&!m.open,folded=m=>h('button.priv',{type:'button',onclick:()=>{m.open=true;m.draw()}},icon('lock',14),'Personal. Click to read');
 const bub=m=>{
  if(m.who==='tool'){const b=h('b'),p=h('p');m.draw=()=>{const hid=veil(m);b.textContent=hid?'A result':m.name;p.textContent='';if(hid)p.append(folded(m));else p.textContent=m.x};m.draw();return m.e=h('div.msg.tool',icon(m.ic||'check',18),h('div',b,p))}
  const p=h('p');m.draw=()=>{const hid=veil(m);p.textContent='';m.e?.classList.toggle('masked',hid);if(hid)p.append(folded(m));else p.textContent=m.x}
  m.e=h('div.msg',{class:m.who},h('div.b',h('small',m.who==='you'?str(hi.user,40)||'You':'Maya',h('time',m.t)),p),h('button.cp',{type:'button','aria-label':'Copy','data-tip':'Copy',onclick:async()=>{try{await navigator.clipboard.writeText(m.x);toast('Copied',{icon:'copy'})}catch{toast('Copying is not allowed here.',{icon:'warn'})}}},icon('copy',15)));m.draw();return m.e}
 const low=()=>log.scrollHeight-log.scrollTop-log.clientHeight<90,end=()=>{log.scrollTop=1e7}
 const drawLog=()=>{const w=find.value.trim().toLowerCase(),L=chat.filter(m=>!w||!veil(m)&&(m.x+(m.name||'')).toLowerCase().includes(w));clear(log).append(...(L.length?L.map(bub):[h('div.empty',icon(w?'search':'chat',24),h('b',w?'Nothing found':'Nothing said yet'))]));end()};drawLog()
 const add=m=>{const n=low();m.t=time();chat.push(m);if(chat.length>400)chat.shift()?.e?.remove();if(find.value)return drawLog();if(chat.length===1)clear(log);log.append(bub(m));if(n||m.who==='you')end();return m}
 let her=null,last=null;const open=(d,x='')=>her=add({who:'maya',x,private:!!d?.private,public:!!d?.public})
 const text=d=>typeof d==='object'&&d?str(d.text):str(d)
 link.on('user',d=>{her=null;if(text(d))last=add({who:'you',x:text(d),private:!!d?.private,public:!!d?.public})})
  .on('private',()=>{for(const m of[her,last])if(m?.e&&!m.public){m.private=true;m.draw?.()}if(her?.wait!==undefined)her.wait={private:true}})
  .on('start',d=>{her={wait:d}}).on('token',d=>{const x=text(d);if(!x)return;if(!her||her.wait!==undefined){if(!x.trim())return;return open(d?.private?d:her?.wait,x)}const n=low();if(d?.private)her.private=true;her.x+=x;her.draw?.();if(n)end()})
  .on('reminder',d=>{if(text(d)){open(d,text(d));her=null}}).on('tool',d=>{if(d?.name)add({who:'tool',name:str(d.name,80),x:str(d.text),ic:str(d.icon,20),private:!!d.private})})
  .on('clear',()=>{chat.length=0;her=null;drawLog()})
 let lineT=0;link.on('log',d=>{const x=str(d,1600);if(!x)return;line.textContent=x.slice(0,160);line.classList.add('on');clearTimeout(lineT);lineT=setTimeout(()=>line.classList.remove('on'),4500)}).on('partial',d=>{const x=str(d,160);clearTimeout(lineT);line.textContent=x;line.classList.toggle('on',!!x)})
 store.on('stamps',v=>root.classList.toggle('nostamps',!v));store.on('talkFull',v=>{root.classList.toggle('talkfull',v);fullB.replaceChildren(icon(v?'shrink':'expand'));fullB.dataset.tip=v?'Smaller':'Larger';place()},false);root.classList.toggle('talkfull',store.get('talkFull'))
 /* ---- she asks before she does something ---- */
 let shut=null;link.on('approval',d=>{shut?.();shut=null;if(!d||d.id===undefined)return;const args=d.private&&streaming?'Private. Hidden while others can see this.':typeof d.args==='string'?d.args:d.args&&Object.keys(d.args).length?Object.entries(d.args).map(([k,v])=>k+': '+(typeof v==='object'?JSON.stringify(v):v)).join('\n'):'';let said=false;const say=a=>{if(said)return;said=true;link.send('decision',{id:d.id,allow:a})},shutIt=dialog('May I do this?',h('div.ask',h('b',str(d.title||d.name,120).replaceAll('_',' ')),args&&h('pre',args.slice(0,3000))),[['No','quiet',()=>say(false)],['Yes, do it','main',()=>say(true)]],{closed:()=>say(false)});shut=()=>{said=true;shutIt()}})
 /* ---- subtitles, state, greeting ---- */
 let subT=0;link.on('sentence',d=>{clearTimeout(subT);if(d?.on&&d.text&&(d.public||!d.private||!streaming)&&store.get('subs')){clear(subs).append(h('p',h('span.said',str(d.text,400))));subs.classList.add('on')}else subT=setTimeout(()=>subs.classList.remove('on'),d?.cut?120:900)})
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
   card('Personality & speech',{sub:'A preset changes how cheeky, chaotic or kind she is, and how often she begins something. Her voice stays the same.'},
    row('Preset','',h('div.seg',d.presets.map(p=>btn(p,{class:p===d.preset?'small main':'small',on:()=>studioSend({preset:p})})))),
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
 /* ---- what she learned from her shows. It comes from plugins/maya_self_learning.py, and only this window gets it ---- */
 const learnBox=h('div',{style:{display:'contents'}});let learnAt=0;const learnOpen=new Set();let trainFocus='all',trainTime=60,learnData=null;
 function learnSend(change=null){if(!link.send('learning',change)&&change)toast('Connect to Maya first.')}
 setInterval(()=>{if(shown==='learning'&&link.online&&!document.hidden&&!(learnBox.contains(document.activeElement)&&document.activeElement.matches('input[type=text]')))learnSend()},15000);
 link.on('hello',()=>{if(shown==='learning')learnSend()});
 link.on('learning',d=>{
  if(!d||d.error){toast('Maya could not load or save this.');return}
  if(d.said)toast(d.said);learnAt=Date.now();learnData=d
  const focus=learnBox.contains(document.activeElement)?document.activeElement.getAttribute('aria-label'):null
  const sw=(k,title,sub)=>row(title,sub,h('button.sw',{type:'button',role:'switch','aria-label':title,'aria-checked':String(d[k]),onclick:()=>learnSend({[k]:!d[k]})},h('i')))
  const num=(k,title,sub,step,unit)=>{const l=d.limits[k],out=h('output',l.value+unit),r=h('input',{type:'range',min:l.low,max:l.high,step,value:l.value,'aria-label':title,oninput:()=>{out.textContent=r.value+unit;r.style.setProperty('--p',100*(r.value-l.low)/(l.high-l.low)+'%')},onchange:()=>learnSend({[k]:+r.value})});r.style.setProperty('--p',100*(l.value-l.low)/(l.high-l.low)+'%');return row(title,sub,h('div.slide',r,out))}
  const more=(key,title,...kids)=>{const el=h('details',{open:learnOpen.has(key)},h('summary',title),...kids);el.addEventListener('toggle',()=>el.open?learnOpen.add(key):learnOpen.delete(key));return el}
  const mark=(r,x)=>h('div.seg',[['good','Good'],['bad','Not funny'],['harsh','Too harsh'],['person','Wrong person'],['info','Not true'],['again','Never again']].map(([k,t])=>btn(t,{class:'small',on:()=>learnSend({mark:{show:r.id,n:x.n,kind:k}})})))
  const line=(r,x,own)=>row(x.line,[x.about&&'To: '+x.about,x.why].filter(Boolean).join(' · '),own?mark(r,x):null)
  const report=(r,i)=>{const n=r.numbers,m=r.model,key=r.id
   const facts=[['Length',n.minutes+' min'],['Messages',n.messages],['Answered',n.answered],['People who wrote',n.people],['Her lines',n.lines],['Answer ready after',n.wait+' s (slow ones '+n.slow+' s)'],['Questions missed',n.missed+' of '+n.asked],['Repeated lines',n.repeats],['Lines that people liked',n.liked],['Lines with a complaint',n.complaints],['Jokes that came back',n.back],['More than a minute silent',n.silences],['Chat line broke',n.lost],['Other trouble',n.trouble]]
   return card(r.title+' · '+r.when,{tag:r.practice?'practice':r.over==='closed'?'Maya was closed in the middle':'',sub:i?'':'Counted by the program. That people laughed after a line is a hint, not a proof.'},
    h('div.facts',facts.map(([a,b])=>h('div',h('small',a),h('b',String(b))))),
    r.compared&&r.compared.length?more(key+'c','Against the show before',...r.compared.map(c=>row(c.what,c.before+' before',h('b',{class:c.better===null?'':c.better?'up':'down'},c.now)))):null,
    r.best.length?more(key+'b','Best moments',...r.best.map(x=>line(r,x,true))):null,
    r.weak.length||r.weakest.length?more(key+'w','Weak moments',...r.weakest.map(t=>row(t,'',null)),...r.weak.map(x=>line(r,x,true))):null,
    m?more(key+'m','What the second brain thinks',row('Judge',m.judge?m.judge+(m.judges[m.judge]?' · '+m.judges[m.judge].right+' of '+m.judges[m.judge].of+' right in its own exam':''):'none',null),m.stopped?row('Stopped early',m.stopped,null):null,
     ...m.rounds.flatMap((x,k)=>[row((m.rounds.length>1?'Round '+(k+1)+': ':'')+x.looked+' lines judged, '+x.better.length+' of '+x.tried+' weak ones got a better answer',x.test?'Test with new messages: '+x.test.won+' better, '+x.test.lost+' worse, '+x.test.same+' the same. '+(x.test.fine?'Taken.':'Thrown away: '+x.test.why+'.'):'Nothing to test.',null),
      ...x.funny.map(f=>row(f.line,'Funny, '+f.points+' of 3 · To: '+f.about,null)),
      ...x.better.map(b=>h('div.ba',h('small','Chat: '+b.about),h('p','Before: '+b.was),h('p','Better: '+b.now),b.why?h('small','Why: '+b.why):null)),
      ...(x.test?x.test.rows.filter(t=>t.better!=='same').slice(0,6).map(t=>h('div.ba',h('small','New message: '+t.text+' · better: '+t.better),h('p','Without the change: '+(t.old||'(nothing)')),h('p','With the change: '+(t.new||'(nothing)')))):[])]),...(m.final||m.exam?[row(m.exam?'Exam against the Maya from the beginning':'Final check of the whole training',(m.exam||m.final).won+' better, '+(m.exam||m.final).lost+' worse, '+(m.exam||m.final).same+' the same'+(m.exam?'':(m.final.fine?'. Taken.':'. Thrown away: '+m.final.why+'.')),null),...(m.exam||m.final).rows.filter(x=>x.better!=='same').slice(0,8).map(x=>h('div.ba',h('small','New: '+x.text+' · better: '+x.better+(x.why?', '+x.why:'')),h('p','Before: '+(x.old||'(nothing)')),h('p','Now: '+(x.new||'(nothing)'))))]:[])):null)}
  const t=d.training,hours=m=>m>=90?(m/60).toFixed(1).replace('.0','')+' hours':m+' min'
  const pick=(label,value,rows,set)=>h('select',{'aria-label':label,onchange:e=>set(e.target.value)},rows.map(([k,v])=>{const o=h('option',{value:String(k)},v);if(String(k)===String(value))o.selected=true;return o}))
  const sums=(w,title)=>w?h('div',h('p.sub',title),h('div.facts',[['Training',(w.trainings===1?'once':w.trainings+' times')+', '+hours(w.minutes)],['Pretend scenes',w.talks],['Lines judged',w.judged],['Other answers written',w.alternatives],['Minutes alone in an empty stream',w.alone],['Changes kept',w.accepted],['Changes thrown away',w.rejected]].map(([a,b])=>h('div',h('small',a),h('b',String(b))))),w.weak.length?row('Still weak',w.weak.map(k=>d.faults[k]||k).join(', '),null):null):null
  const trainCard=()=>{const s=t.status,c=s&&s.counts||{}
   return card('Training without viewers',{tag:t.running?'running':t.paused?'paused':t.waiting?'waiting':'',sub:t.running?'She trains '+t.focus+', silent and with pretend people.':d.now||'Pretend viewers, a pretend Robin and empty streams. No sound, nothing goes out, no internet.'},
    t.running||t.paused||t.waiting?row('','',h('div.seg',t.paused?btn('Go on',{class:'small main',on:()=>learnSend({do:'resume'})}):btn('Pause',{class:'small',on:()=>learnSend({do:'pause'})}),btn('Stop training',{class:'small',on:()=>learnSend({do:'stop'})})))
     :row('What and how long','It ends by itself',h('div.pick',pick('What she trains',trainFocus,t.choices,v=>trainFocus=v),pick('How long',trainTime,[[30,'30 minutes'],[60,'1 hour'],[120,'2 hours'],[240,'4 hours'],[480,'8 hours']],v=>trainTime=+v),btn('Start training',{class:'small main',on:()=>learnSend({train:{focus:trainFocus,minutes:trainTime}})}))),
    s?h('div.facts',[['Now',s.what],['Scene',s.scene||'-'],['Time',Math.round(s.minutes)+' min'+(t.left!=null?', at most '+hours(t.left)+' left':'')],['Pretend scenes',c.talks||0],['Lines judged',c.judged||0],['Other answers written',c.alternatives||0],['Changes that won a test',c.accepted||0],['Thrown away',c.rejected||0],['Her brain',s.brain],['Pretend audience',s.viewer||'-'],['Judge',s.judge||'-'],...(t.card?[['Graphics card',(t.card.gpu??'?')+' % · '+(t.card.temp??'?')+' °C'],['Its memory',(t.card.vram??'?')+' of '+(t.card.vram_total??'?')+' GB']]:[])].map(([a,b])=>h('div',h('small',a),h('b',String(b))))):null,
    row('Plan',t.plan.on?(t.plan.nightly?'Every night from 23 to 8':'Until '+t.plan.until)+(t.plan.paused?' · paused':'')+' · today: '+t.plan.today:'Short sessions with breaks, at most '+hours(d.limits.budget.value)+' a day. Used today: '+hours(t.used),h('div.seg',t.plan.on?btn('End the plan',{class:'small',on:()=>learnSend({plan:'off'})}):[btn('Every night',{class:'small',on:()=>learnSend({plan:'nights'})}),btn('For 3 days',{class:'small',on:()=>learnSend({plan:'days'})})])),
    row('A subject for each day',t.plan.days.map((x,i)=>['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][i]+' '+x).join(' · '),h('button.sw',{type:'button',role:'switch','aria-label':'A subject for each day','aria-checked':String(t.plan.week),onclick:()=>learnSend({week:!t.plan.week})},h('i'))),
    t.week?more('tw','The last day and week',sums(t.day,'Last 24 hours'),sums(t.week,'Last 7 days')):null,
    t.skills.some(x=>x.seen)?more('ts','How good she is at what',h('p.sub','Points from the second brain, not from people.'),...t.skills.map(x=>row(x.name,x.seen?'Level '+x.level+' of 6 · '+x.seen+' lines':'not trained yet',h('div.meter',{title:x.score+' of 100'},h('i',{style:{width:(x.seen?x.score:0)+'%'}}))))):null,
    t.ends.length?more('te','Why the last ones ended',...t.ends.map(r=>row(r.when+' · '+r.why,Math.round(r.minutes)+' min, '+r.scenes+' scenes'+(r.doing?' · '+r.doing:''),null))):null,
    t.past.length?more('tp','Trainings',...t.past.map(r=>row(r.when+' · '+r.about,[hours(Math.round(r.minutes)),r.talks?r.talks+' scenes':'',r.final?'final check '+r.final.won+' better, '+r.final.lost+' worse':'',r.exam?'exam against the first Maya: '+r.exam.won+' better, '+r.exam.lost+' worse, '+r.exam.same+' the same':'',r.applied?'kept: '+r.changes.join(', '):r.kind==='exam'?'':'nothing kept'].filter(Boolean).join(' · '),r.applied?h('b','version '+r.applied):null))):null)}
  clear(learnBox).append(
   trainCard(),
   card('Maya 6',{sub:'Shorter orders for her brain, moods that pass, opinions that stay, and a life of her own.'},row('Use Maya 6','Off: the Maya from before, at once. Nothing is lost.',h('button.sw',{type:'button',role:'switch','aria-label':'Use Maya 6','aria-checked':String(d.six),onclick:()=>learnSend({six:!d.six})},h('i'))),d.six?row('Maya 6.1','She plays along with an idea over several messages, and makes things together with you. Off: Maya 6.0.',h('button.sw',{type:'button',role:'switch','aria-label':'Use Maya 6.1','aria-checked':String(d.six_one),onclick:()=>learnSend({six_one:!d.six_one})},h('i'))):null,row('Her shows',d.life.standing,null),
    more('lf','Her own little life',h('p.sub','Invented, and she knows it. People who laugh make one come more often.'),...d.life.threads.map(t=>row(t.text,t.told?'Told '+t.told+' times. Last: '+t.far:'not told yet',btn(t.own?'Delete':'Not this one',{class:'small',aria:'Remove: '+t.text,on:()=>learnSend({life:{drop:t.key}})}))),...d.life.off.map(k=>row('Switched off: '+k,'',btn('Bring back',{class:'small',on:()=>learnSend({life:{drop:k}})}))),(()=>{const i=h('input.text',{type:'text',maxlength:160,placeholder:'For example: you are afraid of balloons','aria-label':'Something new for her life'});return row('Add something','Write it as you, for example: you are afraid of balloons',h('div.pick',i,btn('Add',{class:'small main',on:()=>{if(i.value.trim())learnSend({life:{add:i.value.trim()}})}})))})())),
   d.waiting?card('A change waits for you',{sub:d.waiting.proof.join(' · ')},...d.waiting.changes.map(t=>row(t,'',null)),row('','',h('div.seg',btn('Use it',{class:'small main',on:()=>learnSend({do:'yes'})}),btn('No',{class:'small',on:()=>learnSend({do:'no'})})))):'',
   card('Learning',{tag:'version '+d.version,sub:d.now||'She is not learning at the moment.'},
    sw('auto','Learn after each show','About five minutes after the end, when you do not need her'),sw('ask','Ask me first','A change waits here for your yes'),sw('use','Use what she learned','Off: at once as she was made. Nothing is lost.'),
    sw('record','Write shows down','On this PC only, encrypted, without names. Without it she can not learn.'),
    row('','',h('div.seg',btn('Look at the last show',{class:'small',disabled:d.busy,on:()=>learnSend({do:'review'})}),btn('Stop',{class:'small',disabled:!d.busy,on:()=>learnSend({do:'stop'})})))),
   ...d.reports.map(report),d.reports.length?'':card('No report yet',{sub:'It comes after the next show with at least three lines.'}),
   card('What is different now',{sub:d.state.examples+' examples, '+d.state.banned+' jokes that you do not want again'},
    ...d.state.notes.map(k=>row('Works on: '+(d.faults[k]||k),'',null)),...Object.entries(d.state.ways).map(([k,v])=>row(k,v>1?'a little more often':'a little less often',h('b','× '+v.toFixed(2)))),...Object.entries(d.state.traits).map(([k,v])=>row(k,'because of what you said',h('b',(v>0?'+':'')+v))),
    Object.keys(d.state.ways).length||Object.keys(d.state.traits).length||d.state.notes.length?'':row('No change of her character yet','It needs at least two shows that agree.',null)),
   card('Versions',{sub:'Go back whenever you like. What is there now stays a version too.'},...d.history.map(v=>row('Version '+v.version+(v.version===d.version?' (now)':''),[v.when,v.why,...v.proof.slice(0,2)].filter(Boolean).join(' · '),v.version===d.version?null:btn('Go back',{class:'small',aria:'Go back to version '+v.version,on:()=>learnSend({restore:v.version})}))),d.history.length?'':row('None yet','',null)),
   card('Limits',{sub:'Used now: '+d.size+' MB'},num('minutes','One session of the plan','It always ends by itself',10,' min'),num('budget','Most training in one day','For the plan with nights and days',30,' min'),num('rest','Break between two sessions','',5,' min'),num('talks','Scenes in one training','',12,''),num('calls','Questions to the brains','',100,''),num('temp','Pause when the card is hotter than','',1,' °C'),num('days','Keep the record of a show','Then it is deleted',1,' days'),num('disk','Most space on the disk','',50,' MB')),
   card('For a real training one day',{sub:'Writes her pairs of weak and better answers into two files. Nothing is trained and nothing leaves this PC.'},row('','',btn('Write the files',{class:'small',on:()=>learnSend({do:'export'})}))))
  if(focus)Array.from(learnBox.querySelectorAll('[aria-label]')).find(x=>x.getAttribute('aria-label')===focus)?.focus({preventScroll:true})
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
 const tikBox=h('div',{style:{display:'contents'}});
 const tikAsk=t=>{if(!link.send('question',t))toast('Maya is not connected.')};
 const copy=async(t,say)=>{try{await navigator.clipboard.writeText(t);toast(say,{icon:'copy'})}catch{toast(t)}};
 const TIK={disconnected:'Not on TikTok',ended:'The live is over',connecting:'Looking for your live',waiting:'Waiting for your live',live:'On your live'};
 const sw=(name,on,go)=>h('button.sw',{type:'button',role:'switch','aria-label':name,'aria-checked':String(on),onclick:go},h('i'));
 const drawTik=()=>{const on=!!tik.on,b=(t,say,c='small')=>btn(t,{class:c,on:()=>tikAsk(say)});
  clear(tikBox).append(card('TikTok',{sub:'The same Maya as on Twitch: she answers the chat, thanks for gifts and remembers who was here. You start and end the live yourself.',right:h('span.tag',tik.testing?'Testing':TIK[tik.state]||str(tik.state,30))},
   h('div.tikbtns',on?b('Leave TikTok','Disconnect TikTok','main'):b('Connect TikTok','Connect TikTok','main'),on?b(tik.chat===false?'Talk again':'Pause','TikTok chat '+(tik.chat===false?'on':'off')):null,on?b('Connect again','Reconnect TikTok'):null,b('Open the simulator','TikTok simulator')),
   tik.note?h('p.sub',str(tik.note,200)):null,
   on?row('In this live',(tik.comments||0)+' comments · '+(tik.gifts||0)+' gifts · '+(tik.follows||0)+' new followers · '+(tik.viewers||0)+' watching',h('span.tag',tik.connected?(tik.source==='TikFinity'?'TikFinity':'Direct'):'Not yet')):null,
   row('Screen for the phones','Put this link into TikTok LIVE Studio once: Add source, Link. Size 1080 × 1920',h('span.mb',btn('Copy link',{class:'small',on:()=>tik.portrait?copy(tik.portrait,'Link copied'):tikAsk('TikTok screen')}),b('Look at it','TikTok screen'))),
   on||tik.testing?h('div.tikbtns',...[['Battle','battle'],['Quiz','start quiz'],['Guess the word','start word game'],['Boss fight','start boss fight'],['Top gifters','show top gifters']].map(([t,c])=>b(t,c)),tik.game?b('Stop the game','stop the game','small danger'):null):null,
   row('Come by herself','When LIVE Studio or TikFinity is open and your live begins',sw('Come by herself',tik.auto!==false,()=>tikAsk('TikTok auto '+(tik.auto===false?'on':'off')))),
   row('Games by herself','Every 7 to 11 minutes, when at least three people are writing',sw('Games by herself',tik.games!==false,()=>tikAsk('TikTok games '+(tik.games===false?'on':'off')))),
   row('Titles for active viewers','Maya gives them by herself. Or say: give Anna the title Queen of Roses',sw('Titles for active viewers',tik.titles!==false,()=>tikAsk('TikTok titles '+(tik.titles===false?'on':'off')))),
   row('Recap of the last live',tik.recap?'':'Written after each live, in Data, TikTok recaps',tik.recap?null:b('Show it','TikTok recap')),tik.recap?h('pre.recap',str(tik.recap,6000)):null))};
 link.on('tiktok',d=>{if(d&&typeof d==='object'){tik={...tik,...d};drawTik();drawGuard()}});drawTik();
 const deskP=desk(link),hub=new Hub(link),brainBox=()=>{const b=h('div'),draw=()=>clear(b).append(card('Brain',{sub:'Everything runs on this PC.'},row('She thinks with',short(hub.doing.brain)||'not known',btn('Which brains are there?',{class:'small',on:()=>tikAsk('which brain are you using')})),row('Change it','Say: "Maya, switch to Gemma 4". This page changes nothing',null),row('What she learned','Every change can be taken back there',btn('Open Learning',{class:'small',on:()=>go('learning')}))));draw();return b},ctlP=control(link,()=>side.querySelector('[data-k=control]'));link.on('performance',d=>saw('performance',d));
 const wishP=requests(hub),playP=playground(hub),dcP=discord(hub),labP=lab(hub,link,h('div.pracat')),dashP=dashboard(hub,link,{mic:()=>!!micOn,voice:()=>voiceOn===false?'Muted':str(hub.voice,30)||'On'});
 const studioP={el:h('div.pg'),open:()=>{studioP.el.append(checkBox,tikBox,sceneBox);if(link.online)link.send('streamSet',{look:true})},left:()=>{}},winP=windows(hub,link,{wishes:wishP,desk:deskP,studio:studioP,play:playP,control:{el:ctlP.el,open:ctlP.open,left:()=>{}},discord:dcP});
 link.on('control',x=>{if(x?.voice)hub.voice=x.voice});
 const quick=h('div.quick7'),PRE=()=>(hub.studio?.presets||[]),drawQuick=()=>quick.replaceChildren(btn('Interrupt',{class:'small',icon:'stop',on:()=>link.send('interrupt')}),btn('AFK or back',{class:'small',icon:'moon',on:()=>link.send('deskSet',{afk:true})}),btn('Practice',{class:'small',icon:'flask',on:()=>go('lab')}),...PRE().map(p=>btn(p,{class:'small'+(p===hub.studio.preset?' main':''),on:()=>studioSend({preset:p})})));if(seven){root.append(quick);drawQuick();link.on('studio',d=>{if(d?.presets){hub.studio=d;drawQuick()}})}
 const extra=sections(hub,side.querySelector('.navmore'),navB,()=>shown);
 const bar7=seven?statusbar(hub,link,top,{windows:()=>winP.menu(),badge:k=>side.querySelector('[data-k='+k+']')}):null;if(bar7){top.querySelector('.statusat').append(bar7.el);top.querySelector('.vsep').after(bar7.win,bar7.bell)}
 const own=(k,t,x,p)=>()=>{if(winP.out(k))return winP.gone(k);p.open();return page(t,x,p.el)};hub.on('windows',()=>{if(['wishes','desk','studio','play','control','discord'].includes(shown))redraw()});
 const P={home:()=>'',...extra,dash:()=>{dashP.open();return page('Dashboard','',dashP.el)},wishes:own('wishes','Request Center','Viewers wish, you decide. Nothing is made before you say yes, and nothing is shown before you say yes again.',wishP),play:own('play','Creative Playground','What Maya makes. It stays private until you show it.',playP),discord:own('discord','Discord','Her own bot. Private talks never get on a stream.',dcP),lab:()=>{labP.open();labP.el.querySelector('.pracat')?.remove();drawPrac();labP.el.children[2]?.before(pracBox);return page('Practice Lab','Try everything in private.',labP.el)},
  person:()=>{if(link.online)studioSend();return page('Brain & Personality','Who she is, and what she thinks with.',brainBox(),studioBox)},desk:()=>{if(winP.out('desk'))return winP.gone('desk');deskP.open();if(seven)setTimeout(()=>{const t=deskP.el.querySelector('h1');if(t)t.textContent='Live desk'},0);return deskP.el},control:own('control','Live Control Center','Change and repair Maya while she runs. Only you see this.',ctlP),voice:()=>{if(link.online)studioSend();MayaVoice.start(voiceBox,voiceData(pages),voiceActions(link));return voiceBox},highlights:()=>{if(link.online)studioSend();MayaHighlights.start(highBox,highlightsData(pages),{...highlightsActions(link),copyTime:async t=>{try{await navigator.clipboard.writeText(t)}catch{}}});return highBox},performance:()=>{MayaPerformance.start(perfBox,performanceData(pages),{});return perfBox},memory:()=>{memShut();if(link.online)memSend({});return page('Memory','It stays on this PC. The health log is separate and is not shown here.',memBox)},studio:()=>{if(winP.out('studio'))return winP.gone('studio');studioP.open();return page(seven?'Platforms and OBS':'Stream','You start and end the stream yourself. TikTok hosting does not need OBS.',studioP.el,...(seven?[]:[(drawPrac(),pracBox)]))},learning:()=>{if(link.online)learnSend();return page('Learning','What she learned from her shows. Only you see this.',learnBox)},care:()=>care.page(),settings:()=>page('Settings','Your preferences stay on this PC.',...(seven?[]:[studioBox]),
  card('Menu',{},row('The Maya 7 menu','Off brings back the menu from before. All pages stay. The window loads again',toggle('seven','The Maya 7 menu'))),
  card('Picture',{},row('Quality','High looks best. Low is for a busy PC.',choice('preset',[['low','Low'],['balanced','Balanced'],['high','High']],{label:'Quality'})),row('Lines of light','Fewer lines look calmer',slider('density',{label:'Lines of light',unit:' %'})),row('Save power while gaming','Uses almost nothing of the graphics card while you play',toggle('savegame','Save power while gaming')),row('Less movement','Slower and smaller waves',toggle('calm','Less movement'))),
  card('Text',{},row('Text size','',slider('font',{min:85,max:140,unit:' %',label:'Text size'})),row('Stronger contrast','Brighter text and lines',toggle('bright','Stronger contrast')),row('Subtitles','Shows what she says',toggle('subs','Subtitles')),row('Fold personal lines while I am live','Your talk is never hidden. Only a line that sounds personal waits for a click, in case you share this screen',toggle('fold','Fold personal lines while I am live')),row('Times in the conversation','',toggle('stamps','Times in the conversation'))),
  card('Classic window',{sub:'The window of Maya 3.1, with the visualizer, the tools, the armory and all other panels. They move over here one by one.'},row('Open it here','Only one of the two can be open at a time. The way back is at the bottom right.',btn('Open',{class:'small',on:()=>location.assign('/classic/')}))))}
 function box(){const W=innerWidth,H=innerHeight,z=+getComputedStyle(root).zoom||1,sd=(wide()?232:76)*z,home=store.get('page')==='home',tk=home&&store.get('talk')&&W>=760?(store.get('talkFull')?Math.min(860*z,W-sd-330*z):372*z):0,w=W-tk-sd;root.classList.toggle('tight',home?w<250*z:W-sd<860*z);return{mid:[(sd+w/2)/W,.56],size:[Math.min(w*.52,720*z),Math.min(H*.21,w*.24)],l:sd,w}}
 let pip=null;const stage=$('#stage')
 function place(now){if(pip)return;const p=box();spirit.place(p.mid,p.size,now||store.get('calm'));root.style.setProperty('--cx',(p.l+p.w/2)+'px');root.style.setProperty('--cw',Math.max(280,p.w-40)+'px');const off=store.get('page')!=='home';spirit.hidden=off;canvas.style.opacity=off?0:'';if(!off)spirit.kick()}
 let shown='';const redraw=()=>{const p=shown;shown='';paintPage(p)},paintPage=p=>{if(!P[p])p=seven?'dash':'home';if(p===shown)return;const was={dash:dashP,wishes:wishP,play:playP,discord:dcP}[shown];if(was&&!winP.out(shown))was.left();if(p==='settings'&&link.online)studioSend();if(p==='studio'&&link.online)link.send('streamSet',{look:true});if(shown==='care'&&p!=='care')care.left();if(shown==='desk'&&p!=='desk'&&!winP.out('desk'))deskP.left();if(shown==='memory'&&p!=='memory')memShut();shown=p;const grp=groupOf(p);if(grp?.[3])lastSub[grp[0]]=p;for(const b of side.querySelectorAll('.nav[data-k]')){const on=b.dataset.k===(grp?grp[0]:p);b.classList.toggle('on',on);on?b.setAttribute('aria-current','page'):b.removeAttribute('aria-current')}root.dataset.page=p;scope(()=>clear(main).append(...(grp?.[3]?[h('div.seg.subtabs',{role:'tablist','aria-label':grp[1]},grp[3].map(k=>h('button',{type:'button',role:'tab','aria-selected':String(k===p),onclick:()=>go(k)},SUB[k])))]:[]),P[p]()));if(p!=='lab'&&(seven||p!=='studio'))talk.append(pracBox);main.scrollTop=0;place()};store.on('page',p=>paintPage(p));store.on('seven',()=>setTimeout(()=>location.reload(),350),false)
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
