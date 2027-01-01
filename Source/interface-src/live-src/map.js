/* ---- the map: Maya in the middle, a planet for each function, and the way to a planet when something of it opens ---- */
let quality=kept.quality||(innerWidth<900?'medium':'high'),dens=kept.dens||.75,fpsCap=kept.fps??60,color1='255,122,26',W=innerWidth,H=innerHeight,drag=null,soft=false,setQ=q=>{quality=q},frameGL=()=>{},stage={cx:0,cy:0,w:1,h:1,top:0,tall:false}
const lin=c=>c.map(v=>v**2.2),mini=matchMedia('(max-width:899px)')
/*              energy reach open ripple pull error */
const MOVE={idle:[.15,.05,.62,.12,0,0],listening:[.45,0,.95,0,-.06,0],thinking:[.75,.3,.10,1,.05,0],speaking:[.45,.1,.22,.15,.03,0],executing:[.6,.3,.05,.45,.05,0],searching:[.7,.9,.45,.35,.20,0],error:[.25,0,0,.1,0,.22],offline:[0,0,0,0,-.04,0]}
const m={W,H,T:0,C1:lin(TONE.std[0]),C2:lin(TONE.std[2]),E:.1,V:0,X:0,OP:0,RP:0,PL:0,ER:0,mouse:[0,0],turn:0,foc:-1,fk:0,dlg:0,few:1,wk:0,wave:0,wall:null,rect:null,was:null,calm,tall:false,stage,NX:210,NY:180,maya:{x:W/2,y:H/2,r:60},orbs:NODES.map((n,k)=>({k,x:W/2,y:H/2,z:1,r:1,f:0,tk:0,w:[0,0,0],lx:0,ly:0,al:'l'}))}
const points=()=>(m.NX*m.NY).toLocaleString('en-GB')
/* Which window is open, and which planet it belongs to. The camera leaves the health log and the settings alone. */
const LEADS=[['weather',6],['render',1],['media',1],['skill',3],['ideas',7],['stream',6],['compare',6],['brief',6],['intel',6]]
function opened(){
 if(ghost||gaming||mini.matches)return null
 for(const id of ['visualizer','stream']){const e=$(id);if(!e.hidden&&!e.matches('.small,.fullscreen'))return {e,k:LEADS.find(l=>e.classList.contains(l[0]))?.[1]??6}}
 const p=listed();if(p==='memory')return {e:$('manager'),k:0}
 if(p&&p!=='armory'&&p!=='plugins')return {e:$('manager'),k:{signs:1,reminders:3,phone:5}[p]??-1}
 if(rail)return {e:$('rail'),k:NI[rail]??-1}
 return null
}
function layout(){
 W=m.W=innerWidth;H=m.H=innerHeight;const dk=$('bar').offsetHeight+14;root.style.setProperty('--dock',dk+'px')
 const wide=!mini.matches,o=opened(),t=(wide?74:$('vitals').offsetTop+$('vitals').offsetHeight+22)+$('top').offsetHeight;let r=W,b=H-dk-Math.max(wide?96:112,$('say').offsetHeight+24)
 if(o&&o.e.offsetWidth)r=Math.min(r,o.e.offsetLeft-16)
 else if(rail&&$('rail').offsetWidth){if(wide)r=$('rail').offsetLeft-16;else b=H-dk-$('rail').offsetHeight-62}
 else if(talk&&$('talk').offsetWidth&&wide)r=W-$('talk').offsetWidth-28
 const w=Math.max(200,r),h=Math.max(120,b-t),tall=(wide?w/h<1.12:H>W)&&!(o&&o.k>=0)
 B.classList.toggle('tight',w<930);stage=m.stage={cx:w/2,cy:t+h/2,w,h,top:t,tall};m.tall=tall
 $('say').style.left=stage.cx+'px';$('say').style.maxWidth=Math.max(260,w-32)+'px';$('top').style.left=stage.cx+'px';if(dead)place()
}
let lastGo=-9e9,lastEl=null
function aim1(){
 const o=opened(),k=o?o.k:-1
 if(o?.e!==lastEl){lastEl=o?.e;layout()}
 // The camera sets out for another planet at most once in 1.2 seconds, so quick changes never make the page flicker
 if(k!==m.foc&&now()-lastGo>1200){lastGo=now();if(m.foc>=0)m.was=m.orbs[m.foc];m.foc=k;layout()}
 if(o&&m.foc>=0&&k===m.foc){const r=o.e.getBoundingClientRect();m.rect={x:r.left,y:r.top,w:r.width,h:r.height};return true}
 return false
}
function init3D(){
 const cv=document.createElement('canvas');$('gl').append(cv);Star.start(cv)
 const size=()=>{Star.size(W,H,quality,soft);B.classList.toggle('flat',quality==='low')}
 setQ=q=>{quality=q;size()}
 const want=[0,0],near=Star.near;let lit=0,back=0,waited=0
 cv.addEventListener('pointerdown',e=>{drag=e.clientX;cv.setPointerCapture(e.pointerId)})
 addEventListener('pointermove',e=>{want[0]=e.clientX/W*2-1;want[1]=e.clientY/H*2-1;seen=now();if(drag!==null){m.turn=clamp(m.turn+(e.clientX-drag)*.0045,-2.6,2.6);drag=e.clientX;back=now()+2500}})
 frameGL=(dt,amp)=>{
  const s=m,A=MOVE[st],bst=tone==='beast'?.25:0,few=ghost||gaming||!nodesOut,go=aim1()
  s.T+=dt*(calm?.3:1);near(s,'E',Math.min(1,A[0]+bst),dt,2.4);near(s,'X',A[1],dt,2.2);near(s,'OP',A[2],dt,3);near(s,'RP',calm?0:A[3]+bst,dt,2.5);near(s,'PL',A[4],dt,2.5);near(s,'ER',A[5],dt,1.6)
  // The voice and the microphone themselves move her
  const v=st==='speaking'||st==='listening'?Math.min(1,amp*1.15):0;near(s,'V',v,dt,v>s.V?14:6)
  const tn=TONE[st==='error'?'error':tone];for(const [k,i] of [['C1',0],['C2',2]]){const c=lin(tn[i]);s[k]=s[k].map((x,j)=>x+(c[j]-x)*(1-Math.exp(-dt*1.6)))}
  near(s,'few',few?1:0,dt,3);near(s,'fk',s.foc>=0?1:0,dt,3);near(s,'dlg',go&&s.fk>.35?1:0,dt,go?3.2:7);near(s,'wk',wallOn?1:0,dt,2.4)
  for(const i of [0,1])s.mouse[i]+=(want[i]-s.mouse[i])*(1-Math.exp(-dt*3.5))
  if(drag===null&&now()>back)near(s,'turn',0,dt,1.2)
  if(s.foc>=0)near(s,'turn',0,dt,5)
  const n=Math.sqrt(dens/.75)*(quality==='low'?.7:1);s.NX=Math.round(210*n);s.NY=Math.round(180*n)
  if(s.wave>0){s.wave+=dt*.5;if(s.wave>=1)s.wave=0}
  s.orbs.forEach((o,i)=>{
   const a=actT[i],hot=nb[i].matches(':hover,:focus-visible');act[i]=lerp(act[i],a,1-Math.exp(-dt*4));near(o,'f',Math.max(a,hot?.8:0,st==='thinking'?.16:0),dt,4)
   // While a function works, a light travels to its planet, again and again
   if(o.tk>0||a>=.8&&st!=='offline'){if(!o.tk&&!s.wave&&!calm)s.wave=.001;o.tk+=dt/1.7;if(o.tk>=1)o.tk=a>=.8?.001:0}
  })
  Star.tick(s,dt);const ok=Star.draw(s);if(!ok&&Star.broken.length&&!dead)return noGL('The star map could not be drawn by this graphics driver. Everything else works.')
  labels()
  const q=$('sun').style;q.transform=`translate(${s.maya.x-s.maya.r}px,${s.maya.y-s.maya.r}px)`;q.width=q.height=s.maya.r*2+'px'
  // Ghost Mode keeps only her, small, in the corner
  const g=cv.style;if(ghost){const r=clamp(s.maya.r*1.5,40,H*.4),k=42/r;g.clipPath=`circle(${r}px at ${s.maya.x}px ${s.maya.y}px)`;g.transformOrigin='0 0';g.transform=`translate(${W-60-s.maya.x*k}px,${H-58-s.maya.y*k}px) scale(${k})`}else if(g.clipPath)g.clipPath=g.transform=''
  lit+=dt;if(lit>.07){lit=0;const c=s.C1.map(x=>Math.round(clamp(x,0,1)**(1/2.2)*255)).join(',');if(c!==color1){color1=c;root.style.setProperty('--glow',c)}}
 }
 cv.addEventListener('webglcontextlost',e=>{e.preventDefault();noGL('The graphics driver reset. Reload the page to bring the star map back.')})
 layout();size();addEventListener('resize',()=>{layout();size()})
}
let seen=now()
/* The name of a function stands next to its planet. Close to one planet the other seven wait in a row at the top. */
function labels(){
 const away=m.foc>=0,cols=stage.w<430?2:4,cw=Math.min(150,(stage.w-24)/cols),x0=stage.cx-cw*cols/2;let n=0;B.classList.toggle('near',away)
 m.orbs.forEach((o,i)=>{
  const b=nb[i],s=b.style,mine=m.foc===i;b.classList.toggle('row',away&&!mine)
  if(away&&!mine){s.transform=`translate(${(x0+n%cols*cw).toFixed(0)}px,${(stage.top+4+Math.floor(n/cols)*40).toFixed(0)}px)`;s.width=cw-6+'px';s.height='36px';n++;return}
  const r=clamp(o.r,22,H),w=o.lw||(o.lw=b.firstElementChild.offsetWidth)||150,l=b.firstElementChild
  let x=o.lx,y=o.ly;if(o.al==='l')x=Math.min(x,stage.w-w-6);else x=clamp(x,8+w/2,Math.max(9+w/2,stage.w-8-w/2));y=Math.min(y,stage.top+stage.h-46)
  s.transform=`translate(${(o.x-r).toFixed(1)}px,${(o.y-r).toFixed(1)}px)`;s.width=s.height=(2*r).toFixed(1)+'px';l.className='lab '+o.al
  l.style.transform=`translate(${(x-o.x+r).toFixed(1)}px,${(y-o.y+r).toFixed(1)}px)`+(o.al==='c'?' translateX(-50%)':'')
 })
}
