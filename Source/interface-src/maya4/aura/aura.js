// Maya's presence: a few calm lines of light. No face, no figure. They move with her voice and change a little with what she does and how she feels.
// The interface uses only this file:  set('listening')  feel('amused',.8)  speak({clock,level,end})  hush()  start()  sleep()  wake()  end()
import {context,program,feed} from './gl.js'
const clamp=(x,a,b)=>x<a?a:x>b?b:x,ease=x=>(x=clamp(x,0,1),x*x*(3-2*x))
export const PRESETS={low:{lines:18,scale:.75,fps:24,glow:0},gaming:{lines:12,scale:.6,fps:20,glow:0},balanced:{lines:34,scale:1,fps:30,glow:1},high:{lines:52,scale:1,fps:60,glow:1}}
/* amp: height of the waves, speed, spread: distance between the lines, weave: how much they cross, run: light that travels along them */
const REST={amp:.42,speed:.30,spread:.85,weave:.12,run:.12,cyan:.12,amber:0,glow:.80,tilt:0,bend:0}
export const STATES={idle:{},listening:{amp:.20,spread:.50,cyan:.95,glow:1,speed:.45},thinking:{amp:.40,weave:.85,speed:.62,run:.5,glow:.95},speaking:{amp:.34,speed:.48,glow:1},researching:{amp:.30,weave:.45,speed:.70,run:1,cyan:.6,glow:1},executing:{amp:.24,spread:.6,run:.85,speed:.55,glow:1},error:{amp:.24,amber:.9,speed:.24,glow:.92},interrupted:{amp:.07,spread:.42,cyan:.6,glow:.95}}
export const MOODS={neutral:{},smile:{bend:.10,glow:.06},sarcastic:{tilt:.085,weave:.12},amused:{amp:.20,bend:.13,speed:.16,glow:.08},curious:{bend:.05,spread:.25,cyan:.25,tilt:-.05},annoyed:{amp:-.16,spread:-.35,weave:.30},surprised:{spread:.75,amp:.16,glow:.12},competitive:{amp:.22,speed:.24,run:.35,glow:.12},serious:{amp:-.16,weave:-.10,run:-.10,speed:-.10,glow:-.08},bored:{amp:-.20,bend:-.10,speed:-.15,glow:-.16},empathetic:{amp:-.08,speed:-.10,glow:-.05,bend:.05}}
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
export class Aura{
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
