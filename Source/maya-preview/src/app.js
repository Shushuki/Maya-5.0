/* ---- the page ---- */
{
const $=i=>document.getElementById(i),B=document.body,clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),mix=(a,b,k)=>a+(b-a)*k,ez=k=>k*k*(3-2*k)
const calm=matchMedia('(prefers-reduced-motion:reduce)').matches,wait=ms=>new Promise(r=>setTimeout(r,ms)),now=()=>performance.now()
const el=(to,tag,text='',cls='')=>{const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;to.append(e);return e}
const btn=(to,text,fn,cls='')=>{const b=el(to,'button',text,cls);b.type='button';b.onclick=fn;return b}
const rgb=h=>[1,3,5].map(i=>(parseInt(h.slice(i,i+2),16)/255)**2.2),hex=c=>'#'+c.map(v=>Math.round(255*clamp(v,0,1)**(1/2.2)).toString(16).padStart(2,'0')).join('')
const ms=x=>Math.floor(x/60)+':'+String(Math.floor(x%60)).padStart(2,'0')
/*            energy reach open ripple pull */
const STATE={idle:[.15,.05,.62,.12,0,'Idle'],listening:[.45,0,.95,0,-.06,'Listening'],thinking:[.75,.3,.10,1,.05,'Thinking'],speaking:[.45,.1,.22,.15,.03,'Speaking'],executing:[.6,.3,.05,.45,.05,'Working'],searching:[.7,.9,.45,.35,.20,'Looking up'],error:[.25,0,0,.1,0,'Error']}
let kept={};try{kept=JSON.parse(localStorage.mayaLooks2||'{}')||{}}catch{}
const save=(k,v)=>{kept[k]=v;try{localStorage.mayaLooks2=JSON.stringify(kept)}catch{}}
let W=innerWidth,H=innerHeight,tall=false,st='idle',mode='standard',look=LOOK[kept.look]?kept.look:'d',quality=kept.quality||'high',auto=!kept.quality,side='',run=0,vis=null,sel=-1,next=-1,pickT=0,pickW=0,lookT=-9e9,lookW=0,full=false,hold=false,film=0,lastIn=now(),talking=false,fps=0,dead=false,health=0,ghostFrom=null
const s={W,H,T:0,C1:rgb('#FF7A1A'),C2:rgb('#FFC48A'),E:.2,V:0,X:0,OP:0,RP:0,ER:0,PL:0,mouse:[0,0],foc:-1,fk:0,dlg:0,trip:null,wave:0,mode,tall,calm,maya:{x:W/2,y:H/2,r:80},view:null,rect:null,tabs:[],src:[W/2,H/2],orbs:FN.map((f,i)=>({k:i,x:W/2,y:H/2,r:1,a:0,f:0,lx:0,ly:0,al:'l'}))}
const want=[0,0]

/* ---- where things stand ---- */
function layout(){
 W=innerWidth;H=innerHeight;tall=W/H<1.12||W<860;s.W=W;s.H=H;s.tall=tall;B.classList.toggle('tall',tall);Eng.size?.(W,H,quality,LOOK[look].scale||1.25)
 const d=s.dock=$('dock').offsetHeight;$('say').style.bottom=d+12+'px';B.style.setProperty('--bot',d+(tall?14:62)+'px');B.style.setProperty('--hh',$('head').offsetHeight+'px')
 s.orbs.forEach((o,i)=>{o.lw=$('fn'+i)?.lastChild.offsetWidth||180})
}
/* ---- state, modes and looks ---- */
function setState(k){st=k;$('state').textContent=STATE[k][5];if(k==='error')s.ER=1;for(const b of document.querySelectorAll('[data-st]'))b.setAttribute('aria-pressed',b.dataset.st===k);lastIn=now()}
const NAMES={standard:'',beast:'Beast Mode',local:'Local Mode',ghost:'Ghost Mode',gaming:'Gaming mode'}
function setMode(m){mode=s.mode=m;for(const k in NAMES)B.classList.toggle(k,m===k);$('mode').textContent=NAMES[m];for(const b of document.querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',b.dataset.mode===m);if(m==='ghost'||m==='gaming'){shut();closeSide()}lastIn=now();layout()}
/* a look changes at most once every 2.2 seconds, with a short fade, so quick clicking never flashes */
function setLook(k){
 clearTimeout(lookW);if(k===look&&!B.classList.contains('swap'))return;const left=lookT+2200-now();if(left>0){lookW=setTimeout(()=>setLook(k),left);return}
 lookT=now();for(const b of $('looks').children){b.setAttribute('aria-pressed',b.dataset.k===k);if(b.dataset.k===k&&tall)$('looks').scrollTo({left:b.offsetLeft-W/2+b.offsetWidth/2,behavior:calm?'auto':'smooth'})}shut();B.classList.add('swap');setTimeout(()=>{LOOK[look].leave?.();look=k;save('look',k);B.dataset.look=k;if(!dead)LOOK[k].warm();s.tr=0;for(const o of s.orbs){o.tr=0;o.f=0}const t=LOOK[k].tone[mode]||LOOK[k].tone.standard;s.C1=rgb(t[0]);s.C2=rgb(t[1]);layout();setTimeout(()=>B.classList.remove('swap'),120)},calm?0:360)
}
function step(t){$('cap').textContent=t}
async function speak(text,id){
 if(!text){$('cap').textContent='';setState('idle');return}
 setState('speaking');const c=$('cap');c.textContent='';talking=true
 for(const w of text.split(' ')){if(id!==run)return;c.append((c.textContent?' ':'')+w);await wait(95+w.length*32+(/[.,]$/.test(w)?210:0))}
 if(id===run){talking=false;setState('idle')}
}
const heard=q=>{$('ask').textContent=q}

/* ---- the way to a place: a light flies, a ball rolls or an orb falls, then the window opens ---- */
async function go(to,steps,id){
 s.trip={i:to,k:0,d:calm?.1:Math.max(1.3,steps.length*.95)};if(steps.length)for(const t of steps){step(t);await wait(calm?450:Math.max(950,1300/steps.length));if(id!==run)return false}
 while(s.trip&&s.trip.k<1&&id===run)await wait(30);if(id!==run)return false;s.foc=to;s.wave=.001;if(calm||look!=='a')await wait(calm?60:260);else for(let i=0;i<40&&!(LOOK.a.there&&i>8);i++){await wait(50);if(id!==run)return false}return id===run
}
/* opening something starts at most once every 1.2 seconds; the last click wins */
let openT=-9e9,openW=0
const gate=f=>{clearTimeout(openW);const left=openT+1200-now();if(left>0){openW=setTimeout(()=>gate(f),left);return true}openT=now();f();return false}
const open=(k,q)=>gate(()=>open_(k,q)),room=i=>gate(()=>room_(i))
async function open_(kind,q){
 const D=DATA[kind],id=++run;talking=false;closeSide();if(mode==='ghost'||mode==='gaming')setMode('standard');heard(q||D.ask);$('cap').textContent='';if(vis){await hide()}if(id!==run)return
 for(const i of D.items)Eng.warm?.(i.scene);setState(D.state);if(!await go(D.to,D.steps,id))return
 show({kind,D,to:D.to,where:D.where,items:D.items.map((d,i)=>({...d,i,t0:20+i*13}))});pick(0,true);await wait(calm?100:1250);if(id===run)speak(D.say,id)
}
async function room_(i){
 const f=FN[i],R=ROOM[f.k],id=++run;if(!R)return open_('search');talking=false;closeSide();heard(f.n);$('cap').textContent='';if(vis)await hide();if(id!==run)return
 setState('executing');if(!await go(i,[],id))return;show({kind:'room',D:R,to:i,where:f.to,items:[]});B.classList.add('room');fillRoom(f,R);await wait(calm?100:1100);if(id===run)speak(R.say,id)
}
function show(v){
 vis={...v,go:0};sel=-1;next=-1;film=0;hold=false;full=false;s.view={x:0,y:0,w:0,h:0,I:null,J:null,mx:1,rv:0,a:0,zi:1,zj:1,sh:0};B.classList.remove('room','told','full');B.classList.add('open');$('dlg').hidden=false;$('dlg').classList.add('live')
 const p=$('path');p.replaceChildren('Maya, ',el(document.createElement('p'),'b',FN[v.to].n),', '+v.where);p.style.animation='none';$('tabs').replaceChildren();s.tabs=[]
 v.items.forEach((it,i)=>{const b=btn($('tabs'),'',()=>pick(i),'tab');it.b=b;it.u=el(b,'u');el(b,'span',it.n);b.setAttribute('aria-pressed',false);s.tabs.push({it,x:0,y:0,r:0,a:0,f:0,on:0})})
 $('dlg').style.setProperty('--ox',(s.src[0]-$('dlg').offsetLeft)+'px');$('dlg').style.setProperty('--oy',(s.src[1]-$('dlg').offsetTop)+'px')
}
/* the picture changes at most once every 1.2 seconds; the last click wins */
function pick(i,first){
 if(!vis||vis.end||!vis.items[i])return;clearTimeout(pickW);const left=pickT+1200-now();if(left>0&&!first&&i!==sel){next=i;const v=vis;pickW=setTimeout(()=>{if(vis===v)pick(i)},left);return}
 next=-1;if(i===sel)return;pickT=now();const v=s.view,old=vis.items[sel];sel=i;film=0;hold=false;const it=vis.items[i];it.zt=0;v.I=old||null;v.J=it;v.zi=v.zj;v.zj=1;v.mx=old?0:1;fill();lastIn=now()
}
async function hide(){
 if(!vis)return;const v=vis;v.end=true;sel=-1;B.classList.remove('told');$('dlg').classList.remove('live');while(vis===v&&v.go>0)await wait(30);if(vis!==v)return
 for(const i of v.items)Eng.drop?.(i);vis=null;s.view=null;s.tabs=[];s.foc=-1;s.trip=null;full=false;$('dlg').hidden=true;B.classList.remove('open','room','told','full');layout()
}
function shut(){clearTimeout(openW);run++;talking=false;$('cap').textContent='';heard('');setState('idle');if(!vis){s.foc=-1;s.trip=null}return hide()}
const again=(n,i)=>{n.style.setProperty('--i',i);n.style.animation='none';n.offsetWidth;n.style.animation=''}
function info(it){
 const p=$('info');p.replaceChildren();p.scrollTop=0;$('title').textContent=it.t;again($('title'),0);p.style.setProperty('--d',vis.go<.5?'.55s':'.12s')
 if(it.big)el(p,'div',it.big,'big');if(it.l)el(p,'p',it.l);if(it.f){const d=el(p,'dl');for(const [a,b] of it.f){const x=el(d,'div');el(x,'dt',a);el(x,'dd',b)}}return p
}
const done=()=>{for(const [i,n] of [...$('info').children].entries())n.style.setProperty('--i',i+1);$('dlg').scrollTop=0;layout();const m=$('info').querySelectorAll('.mod');if(m[1]&&$('info').scrollHeight>$('info').clientHeight+2)m[1].remove();more()}
const more=()=>{const p=$('info');p.classList.toggle('more',p.scrollTop+p.clientHeight<p.scrollHeight-6)};$('info').addEventListener('scroll',more)
function fill(){
 const it=vis.items[sel],p=info(it)
 for(const m of [it.mod,it.mod2])if(m){const d=el(p,'div','','mod');el(d,'h3',m.h)
  if(m.k==='bars'){const mx=Math.max(...m.r.map(r=>r[1]));for(const [a,v,t] of m.r){const b=el(d,'div','','bar');el(b,'span',a);el(b,'span',t);el(b,'u').style.setProperty('--v',v/mx)}}
  if(m.k==='list'){const u=el(d,'ul');for(const t of m.r)el(u,'li',t)}
  if(m.k==='dates'){const u=el(d,'div','','dates');for(const [a,b] of m.r){el(u,'em',a);el(u,'span',b)}}
  if(m.k==='band')for(const [a,x,y,t] of m.r){const b=el(d,'div','','bar');el(b,'span',a);el(b,'span',t);const u=el(b,'u','','bd');u.style.setProperty('--a',x*100+'%');u.style.setProperty('--b',y*100+'%')}
  if(m.k==='pal'){const u=el(d,'div','','pal');for(const c of m.r)el(u,'u').style.background=c}
  if(m.k==='hours')d.append(hours(m))
  if(m.k==='beats'||m.k==='chap'){const u=el(d,'div','','beats');for(const [t,n] of m.r){const b=m.k==='chap'?btn(u,'',()=>{film=t;hold=false;$('play').textContent='Pause'}):el(u,'span','','b');el(b,'em',m.k==='chap'?ms(t):t+' s');el(b,'span',n)}}}
 if(it.act||it.act2){const a=el(p,'div','','acts');[it.act,it.act2].forEach((t,i)=>t&&btn(a,t,()=>{const id=++run;talking=false;speak('In the real one I would start on that now. This is a preview with sample data.',id)},i?'':'main'))}
 el(p,'small',(it.src?it.src.startsWith('Page')?'From p'+it.src.slice(1)+'. ':'Source: '+it.src+'. ':'')+'Sample data.')
 $('play').hidden=!it.film;$('play').textContent='Pause';$('track').hidden=!it.film;for(const [i,t] of s.tabs.entries())t.it.b.setAttribute('aria-pressed',i===sel)
 B.classList.remove('told');$('marks').replaceChildren();$('lines').replaceChildren();const v=vis,k=sel;for(const m of it.marks||[]){const c=document.createElementNS('http://www.w3.org/2000/svg','path'),o=document.createElementNS('http://www.w3.org/2000/svg','circle');o.setAttribute('r',6);$('lines').append(c,o);m.p=c;m.o=o;m.s=el($('marks'),'span',m[2])}
 setTimeout(()=>{if(vis===v&&sel===k&&!v.end)B.classList.add('told')},calm?100:v.go<.5?1500:1050);done()
}
function hours(m){
 const NS='http://www.w3.org/2000/svg',v=document.createElementNS(NS,'svg'),n=m.t.length,lo=Math.min(...m.t),hi=Math.max(...m.t),X=i=>24+i*(412/(n-1)),Y=t=>66-(t-lo)/(hi-lo||1)*38,mk=(t,a,x)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);if(x!==undefined)e.textContent=x;v.append(e);return e};v.setAttribute('viewBox','0 0 460 150');v.setAttribute('role','img');v.setAttribute('aria-label','Temperature and rain through the day')
 m.r.forEach((r,i)=>mk('rect',{x:X(i)-15,y:124-r*.42,width:30,height:Math.max(1,r*.42),fill:'var(--ac2)',opacity:.32}));mk('path',{d:m.t.map((t,i)=>(i?'L':'M')+X(i)+' '+Y(t)).join(''),fill:'none',stroke:'var(--ac)','stroke-width':3.5,'stroke-linejoin':'round'});m.t.forEach((t,i)=>{mk('circle',{cx:X(i),cy:Y(t),r:4.5,fill:'var(--ac)'});mk('text',{x:X(i),y:Y(t)-12,'text-anchor':'middle'},String(t).replace('-','−')+'°');mk('text',{x:X(i),y:144,'text-anchor':'middle',class:'m'},6+i*3)});return v
}
/* what a function shows: a drawing of its own at the left, plain facts at the right */
function fillRoom(f,R){
 const p=info(R);if(R.cover)for(const m of R.cover){const d=el(p,'div','','opt'),t=el(d,'span','Covered','cv');btn(d,'Open',e=>{const o=t.className;t.className=o?'':'cv';t.textContent=o?m:'Covered';e.target.textContent=o?'Cover':'Open'})}
 if(R.acts){const a=el(p,'div','','acts');R.acts.forEach((t,i)=>btn(a,t,()=>act(t)))}el(p,'small','Sample data.');$('play').hidden=true;$('track').hidden=true;$('marks').replaceChildren();$('lines').replaceChildren();$('viz').innerHTML=DRAW[f.k]();done()
}
const svg=(w,h,x)=>`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Drawing with sample data">${x}</svg>`,tx=(x,y,t,z=22,a='middle',o=1)=>`<text x="${x}" y="${y}" font-size="${z}" text-anchor="${a}" opacity="${o}">${t}</text>`,cr=(x,y,r,a='')=>`<circle cx="${x}" cy="${y}" r="${r}" ${a}/>`
const arc=(x,y,r,a,b)=>{const P=t=>[x+r*Math.cos(t),y+r*Math.sin(t)].map(v=>v.toFixed(1)).join(' ');return `M${P(a)}A${r} ${r} 0 ${b-a>Math.PI?1:0} 1 ${P(b)}`}
const AC='var(--ac)',LN='var(--ln)',A2='var(--ac2)'
const DRAW={
 memory:()=>{let x='',P=[[180,300],[400,150],[610,330]];for(let i=0;i<46;i++)x+=cr(20+(i*173)%760,20+(i*97)%450,1+i%3,`fill="var(--mut)" opacity=".5"`);x+=`<path d="M180 300L400 150L610 330Z" fill="none" stroke="${LN}" stroke-width="2"/>`;P.forEach(([a,b],i)=>x+=cr(a,b,52,`fill="var(--key)" stroke="${AC}" stroke-width="3"`)+cr(a,b,16,`fill="${AC}"`)+tx(a,b+86,['Answers','Pictures','Habits'][i],24));return svg(800,480,x)},
 vision:()=>svg(800,480,`<rect x="90" y="30" width="620" height="360" rx="8" fill="var(--key)" stroke="${LN}" stroke-width="3"/><rect x="330" y="392" width="140" height="34" fill="var(--key)"/><rect x="230" y="426" width="340" height="12" fill="${LN}"/><rect x="118" y="58" width="250" height="180" fill="${LN}" opacity=".6"/><rect x="390" y="58" width="292" height="80" fill="${LN}" opacity=".6"/><rect x="390" y="158" width="292" height="206" fill="${LN}" opacity=".6"/><path d="M118 262h250M118 292h210M118 322h230" stroke="${LN}" stroke-width="12"/><g stroke="${AC}" stroke-width="5" fill="none"><path d="M280 170v-40h40M520 130h40v40M560 260v40h-40M320 300h-40v-40"/></g><path d="M330 215Q420 145 510 215" fill="none" stroke="${AC}" stroke-width="8" stroke-linecap="round"/>`+[350,385,420,455,490].map(x=>`<path d="M${x} ${206-34*Math.cos((x-420)/70)}l${(x-420)*.14} -18" stroke="${AC}" stroke-width="6" stroke-linecap="round"/>`).join('')),
 voice:()=>{let x='';for(let i=0;i<41;i++){const h=18+190*Math.abs(Math.sin(i*.55)*Math.sin(i*.21+.6))*Math.sin((i+.5)/41*Math.PI);x+=`<rect x="${40+i*17.6}" y="${220-h}" width="9" height="${h*2}" rx="4" fill="${i%7===3?A2:AC}"/>`}return svg(800,480,x+tx(400,462,'Her voice, the last sentence',24))},
 automation:()=>{let x=cr(400,240,170,`fill="none" stroke="${LN}" stroke-width="22"`)+`<path d="${arc(400,240,170,-Math.PI/2,Math.PI*.83)}" fill="none" stroke="${AC}" stroke-width="22"/>`;for(let i=0;i<24;i++){const a=i/12*Math.PI-Math.PI/2;x+=`<path d="M${400+202*Math.cos(a)} ${240+202*Math.sin(a)}L${400+(i%6?212:222)*Math.cos(a)} ${240+(i%6?212:222)*Math.sin(a)}" stroke="var(--mut)" stroke-width="3"/>`}const e=18/24*Math.PI*2-Math.PI/2;x+=cr(400+170*Math.cos(e),240+170*Math.sin(e),20,`fill="#fff" stroke="${AC}" stroke-width="7"`);return svg(800,480,x+tx(400,236,'18:00',70)+tx(400,280,'Call the dentist',25))},
 plugins:()=>{const N=['Mail','Calendar','Blender','DaVinci Resolve','Telegram','Pictures'];let x='';N.forEach((n,i)=>{const a=i/6*Math.PI*2-Math.PI/2,X=400+265*Math.cos(a),Y=236+158*Math.sin(a);x+=`<path d="M400 236L${X} ${Y}" stroke="${AC}" stroke-width="3" stroke-dasharray="4 9"/>`+cr(X,Y,36,`fill="#10141c" stroke="${AC}" stroke-width="4"`)+`<path d="M${X-13} ${Y+1}l9 10 17 -21" fill="none" stroke="#fff" stroke-width="5"/>`+tx(X,Y+66,n,23)});return svg(800,480,x+cr(400,236,58,`fill="${AC}"`)+`<text x="400" y="245" font-size="27" text-anchor="middle" style="fill:var(--on);font-weight:600">Maya</text>`)},
 system:()=>{const M=[['Processor',18,'18%'],['Graphics',31,'31%'],['Graphics memory',74,'11.8 GB'],['Memory',46,'46%']];return svg(800,480,M.map(([n,v,t],i)=>{const X=i%2?590:210,Y=i<2?120:350,a=Math.PI*.75,b=a+Math.PI*1.5;return `<path d="${arc(X,Y,88,a,b)}" fill="none" stroke="${LN}" stroke-width="18"/><path d="${arc(X,Y,88,a,a+(b-a)*v/100)}" fill="none" stroke="${v>70?A2:AC}" stroke-width="18"/>`+tx(X,Y+12,t,38)+tx(X,Y+100,n,23)}).join(''))},
 tasks:()=>{const M=[['Cut out the clipboard picture',1,'Done'],['Build the chair in Blender',.62,'Running, 62%'],['Read the newest mail',1,'Done']];return svg(800,480,M.map(([n,v,t],i)=>{const y=70+i*140;return tx(60,y,n,28,'start')+tx(740,y,t,22,'end')+`<rect x="60" y="${y+22}" width="680" height="20" fill="var(--key)"/><rect x="60" y="${y+22}" width="${680*v}" height="20" fill="${v<1?AC:A2}" opacity="${v<1?1:.55}"/>`}).join(''))}
}
const turn=d=>{if(vis&&sel>=0)pick(((next>=0?next:sel)+d+vis.items.length)%vis.items.length)}
function setFull(on){full=on&&!!vis;$('full').textContent=full?'Smaller':'Full screen';B.classList.toggle('full',full);layout()}

/* ---- the small sheet: speed and the health timer ---- */
function openSide(k){
 if(side===k)return closeSide();side=k;const r=$('sideBody');r.replaceChildren();$('sideName').textContent=k==='speed'?'Speed':'Health log';$('side').hidden=false
 if(k==='speed'){el(r,'p','How fine Maya is drawn. Lower is lighter for your graphics card.');const q=el(r,'div','','sw');for(const k of ['low','medium','high','ultra']){const b=btn(q,k[0].toUpperCase()+k.slice(1),()=>{quality=k;auto=false;save('quality',k);for(const x of q.children)x.setAttribute('aria-pressed',x===b);layout()});b.setAttribute('aria-pressed',k===quality)}el(r,'p').id='speed'}
 else{btn(r,health?'Stop timer':'Start timer',()=>{timer();closeSide()},'wide main');el(r,'p','Entries stay on this PC, and Maya never reads them out. The log itself is not shown in this preview.')}
 $('sideClose').focus({preventScroll:true,focusVisible:false})
}
function closeSide(){side='';$('side').hidden=true}
/* The health timer: always on top, one press, and nothing about it ever blinks */
function timer(){health=health?0:Date.now();tick();$('care').classList.toggle('run',!!health);$('careGo').textContent=health?'Stop':'Start timer'}
function tick(){$('careName').textContent=health?ms(Math.floor((Date.now()-health)/1000)):'Health log';$('clock').textContent=new Date().toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'})}
setInterval(tick,250)

/* ---- one line of work at the top ---- */
let workId=0
async function act(a){
 if(a==='Gaming mode')return setMode(mode==='gaming'?'standard':'gaming');if(a==='Read a document')return open('paper');if(a==='Edit a video'&&!WORK[a])return
 const w=WORK[a];if(!w){const id=++run;talking=false;return speak('That works in the real one. This preview only shows how it looks.',id)}
 const id=++run,mine=++workId;talking=false;if(vis)hide();heard(a);$('cap').textContent='';setState('executing');$('work').hidden=false
 for(let i=0;i<w.length;i++){$('workText').textContent=w[i];$('workBar').style.width=(i+1)/w.length*100+'%';await wait(1700);if(mine!==workId)return;if(id!==run){$('work').hidden=true;return}}
 $('work').hidden=true;heard('');setState('idle')
}
$('workStop').onclick=()=>{workId++;run++;$('work').hidden=true;setState('idle')}
/* Maya asks before she does something that cannot be undone */
function permit(){closeSide();$('permit').show();$('permit').querySelector('button').focus()}
$('permit').onclose=()=>{const id=++run;speak($('permit').returnValue==='yes'?'Thank you. In the real one I would do it now.':'All right, I will leave it.',id)}

/* ---- commands ---- */
function command(t){
 const q=t.trim(),x=q.toLowerCase();if(!q)return;lastIn=now();const has=(...w)=>w.some(k=>x.includes(k)),off=has('exit','leave','stop','off')
 if(has('star map'))return setLook('a');if(has('machine'))return setLook('b');if(has('black hole'))return setLook('c');if(has('lake'))return setLook('d');if(has('deep sea','jellyfish'))return setLook('e');if(has('dew','forest'))return setLook('f')
 if(has('beast'))return setMode(off?'standard':'beast');if(has('local mode'))return setMode(off?'standard':'local');if(has('ghost'))return setMode(off?'standard':'ghost');if(has('gaming'))return setMode(off?'standard':'gaming');if(has('standard','normal mode'))return setMode('standard')
 if(has('health'))return openSide('health');if(has('timer'))return timer()
 if(vis&&has('next'))return turn(1);if(vis&&has('previous','back'))return turn(-1);if(has('close','minimize','minimise'))return vis?shut():closeSide();if(vis&&has('full','expand'))return setFull(true)
 if(has('weather'))return open('weather',q);if(has('idea'))return open('ideas',q);if(has('document','pdf','read'))return open('paper',q);if(has('video','play','film'))return open('video',q);if(has('picture','image','photo','paint'))return open('pictures',q)
 const f=FN.findIndex(f=>x.includes(f.k)||x.includes(f.n.toLowerCase()));if(f>=0&&!has('look up'))return room(f)
 if(has('delete','send'))return permit()
 open('search',has('webb','telescope')?q:q+' (the preview only knows one sample answer)')
}

/* ---- each frame ---- */
let last=0,due=0,cnt=0,acc=0,slow=0,seen=0
const near=(o,k,to,dt,r)=>{o[k]+=(to-o[k])*(1-Math.exp(-dt*r))}
function frame(t){
 requestAnimationFrame(frame);if(document.hidden){last=0;return}
 const quiet=st==='idle'&&!vis&&!s.trip&&t-lastIn>12000,lim=mode==='gaming'?10:mode==='ghost'?20:quiet?(t-lastIn>60000?15:30):60
 if(t<due-1.5)return;due=Math.max(due+1000/lim,t-1000/lim)
 const raw=last?t-last:16;last=t;const dt=Math.min(.05,raw/1000);acc+=raw;cnt++
 if(acc>800){fps=Math.round(cnt*1000/acc);acc=cnt=0;if($('speed'))$('speed').textContent=`${fps} pictures a second now. About ${Math.round(Eng.memory(vis?vis.items.length:0))} MB of graphics memory (estimate).`
  if(auto&&lim===60&&++seen>4){slow=fps<36?slow+1:0;if(slow>2&&quality!=='low'){quality=quality==='high'?'medium':'low';slow=seen=0;layout()}}}
 scene(dt,t);if(!dead)Eng.draw(s,LOOK[look])
}
function scene(dt,t){
 const S=STATE[st],L=LOOK[look],tone=st==='error'?L.tone.error:L.tone[mode],bst=mode==='beast'?.25:0;s.T+=dt*(calm?.35:1)
 near(s,'E',Math.min(1,S[0]+bst),dt,2.4);near(s,'X',S[1],dt,2.2);near(s,'OP',S[2],dt,3);near(s,'RP',calm?0:S[3]+bst,dt,2.5);near(s,'PL',S[4],dt,2.5);near(s,'ER',st==='error'?.22:0,dt,1.6)
 for(const [k,i] of [['C1',0],['C2',1]]){const c=rgb(tone[i]);s[k]=s[k].map((v,j)=>v+(c[j]-v)*(1-Math.exp(-dt*1.5)))}
 const ac=hex(s.C1),a2=hex(s.C2);if(ac!==s.ac){s.ac=ac;B.style.setProperty('--ac',ac);B.style.setProperty('--ac2',a2)}
 const syl=st==='speaking'?.42+.36*Math.sin(t*.0092)*Math.sin(t*.0041+1)+.12*Math.sin(t*.015):st==='listening'?.24+.16*Math.sin(t*.005)*Math.sin(t*.0023):0;near(s,'V',clamp(syl,0,1),dt,8)
 for(const i of[0,1])s.mouse[i]+=(want[i]-s.mouse[i])*(1-Math.exp(-dt*3.5));if(s.wave>0){s.wave+=dt*.5;if(s.wave>=1)s.wave=0}
 if(s.trip&&s.trip.k<1)s.trip.k=Math.min(1,s.trip.k+dt/s.trip.d);near(s,'fk',s.foc>=0?1:0,dt,3)
 if(vis){vis.go=clamp(vis.go+(vis.end?-dt/.5:dt/(calm?.1:look>='d'?1.65:1.15)),0,1);s.dlg=ez(vis.go);s.end=!!vis.end;s.kk=s.end?Math.max(s.kk||0,s.dlg):s.dlg}else s.dlg=s.kk=0
 if(!vis&&!s.trip&&s.foc<0)for(const o of s.orbs)if(o.tr<.001)o.tr=0
 L.tick(s,dt);B.classList.toggle('away',look==='a'&&s.foc>=0&&!vis)
 s.orbs.forEach((o,i)=>{const b=$('fn'+i),h=b.firstChild,l=b.lastChild,on=s.foc===i||s.trip?.i===i,hot=!vis&&b.matches(':hover,:focus-visible');b.classList.toggle('on',on);near(o,'f',on||hot?1:st==='thinking'&&!vis?.18+.18*Math.sin(s.T*1.6+i*.8):mode==='beast'?.3:0,dt,5);const lw=o.lw||160;if(!vis){if(o.al==='l')o.lx=Math.min(o.lx,W-8-lw);else if(o.al==='r')o.lx=Math.max(o.lx,8+lw);else o.lx=clamp(o.lx,8+lw/2,W-8-lw/2)}const r=Math.max(24,Math.min(o.r,H));h.style.cssText=`left:${o.x-r}px;top:${o.y-r}px;width:${r*2}px;height:${r*2}px`;l.style.transform=`translate(${o.lx.toFixed(1)}px,${o.ly.toFixed(1)}px)`+(o.al==='c'?' translateX(-50%)':o.al==='r'?' translateX(-100%)':'');l.style.opacity=look>='d'&&o.tr>.45?0:'';l.className='lab '+o.al})
 const m=s.maya,q=$('maya').style;q.transform=`translate(${m.x-m.r}px,${m.y-m.r}px)`;q.width=q.height=m.r*2+'px'
 const g=$('gl').style;if(mode==='ghost'){const r=clamp(m.r*1.35,40,H*.4),k=58/r;g.clipPath=`circle(${r}px at ${m.x}px ${m.y}px)`;g.transformOrigin='0 0';g.transform=`translate(${W-100-m.x*k}px,${H-170-m.y*k}px) scale(${k})`}else if(g.clipPath){g.clipPath=g.transform=''}
 if(vis)windowFrame(dt)
}
function windowFrame(dt){
 const d=$('dlg'),v=s.view,go=vis.go,D=d.style,e=x=>ez(clamp(x,0,1));D.setProperty('--k',look==='b'?e(go/.42):look==='a'?e(go/.6):e(go/.8));const nat=look>='d';D.setProperty('--o',look==='b'?e((go-.45)/.55):nat?e((go-(look==='d'?.74:.62))/.26):1)
 {const R=$('pane').getBoundingClientRect();s.rect={x:R.left,y:R.top,w:R.width,h:R.height}}const r=$('view').getBoundingClientRect();v.x=r.left;v.y=r.top;v.w=r.width;v.h=r.height
 const it=vis.items[sel>=0?sel:v.J?.i];if(!it)return void(v.a=0)
 for(const x of vis.items){const on=x===it,moving=on&&!hold;x.nn=(x.nn||0)+1;if(moving||!x.has)x.t0+=dt;if(dead)continue;if(!x.has||(x.scene!=='paper'&&(on?moving&&x.nn%2===0:x===v.I&&v.mx<1&&x.nn%4===0)))Eng.picture(x,x.t0)}
 it.zt=(it.zt||0)+dt;v.zj=1+.07*(1-Math.exp(-it.zt/7));if(v.mx<1)v.mx=Math.min(1,v.mx+dt/(calm?.2:1));if(v.mx>=1)v.I=null
 v.rv=look==='a'?e((go-.25)/.75):look==='c'?e(go/.8):nat?e((go-(look==='d'?.70:.5))/.3):1;v.a=look==='b'?(go>.3?1:0):nat?e((go-(look==='d'?.70:.5))/.3):1;if(nat&&vis.end){v.a=Math.min(v.a,e(go));D.setProperty('--o',v.a)}near(v,'sh',full||tall?0:1,dt,6);if(it.zt<.1)v.sh=full||tall?0:1
 for(const t of s.tabs){const q=t.it.u.getBoundingClientRect(),on=t.it===it;t.x=q.left+q.width/2;t.y=q.top+q.height/2;t.r=q.width/2.5;t.a=full?0:look==='b'?e((go-.3)/.3):e((go-.6)/.4);near(t,'on',on?1:0,dt,6);near(t,'f',t.it.b.matches(':hover,:focus-visible')?1:0,dt,6)}
 if(it.film){if(!hold&&go===1&&v.mx===1)film=(film+dt)%it.film;$('track').style.setProperty('--v',film/it.film*100+'%');$('at').textContent=ms(film)+' / '+ms(it.film)}
 if(it.marks){const w=v.w,h=v.h,ar=w/h,cw=Math.min(1,ar/1.7778)/v.zj,ch=Math.min(1,1.7778/ar)/v.zj,cx=clamp(it.foc[0],cw/2,1-cw/2),cy=clamp(it.foc[1],ch/2,1-ch/2);for(const m of it.marks){const x=((m[0]-cx)/cw+.5)*w,y=((m[1]-cy)/ch+.5)*h,sw=m.w||(m.w=m.s.offsetWidth),k=clamp(h/560,.45,1.25),l0=look==='c'&&!tall&&!full?w*.42:look==='b'?24:10;let X=x+m[3]*66*k,Y=clamp(y+m[4]*k,26,h-30);if(m[3]<0)X=Math.max(l0+sw,X);else X=Math.min(w-(look==='b'?24:10)-sw,X);const hid=x<l0||x>w-4||y>h-(look==='c'&&!tall?100:4);m.s.style.transform=`translate(${m[3]<0?X-sw:X}px,${Y-17}px)`;m.s.style.visibility=m.o.style.visibility=m.p.style.visibility=hid?'hidden':'';m.o.setAttribute('cx',x);m.o.setAttribute('cy',y);m.p.setAttribute('d',`M${x} ${y}L${x+(X-x)*.55} ${Y}L${X} ${Y}`)}}
}

/* ---- start ---- */
FN.forEach((f,i)=>{const b=btn($('fns'),'',()=>i===6?open('search'):room(i),'fn');b.id='fn'+i;b.setAttribute('aria-label',f.n+', opens '+f.to);el(b,'span','','hit');const l=el(b,'span','','lab');el(l,'b',f.n);el(l,'i',f.to)})
for(const k in LOOK){const b=btn($('looks'),LOOK[k].name,()=>setLook(k));b.dataset.k=k;b.setAttribute('aria-pressed',k===look)}
for(const k in DATA)btn($('chips'),DATA[k].chip,()=>open(k))
btn($('chips'),'States and modes',e=>{const o=$('more').hidden;$('more').hidden=!o;e.target.setAttribute('aria-expanded',o);layout()}).setAttribute('aria-expanded','false')
for(const k in STATE){const b=btn($('states'),STATE[k][5],()=>{run++;talking=false;$('cap').textContent='';heard('');if(vis&&k!=='speaking')hide();else if(!vis){s.trip=null;s.foc=-1}setState(k)});b.dataset.st=k}
for(const [k,n] of [['standard','Standard'],['beast','Beast'],['local','Local'],['ghost','Ghost'],['gaming','Gaming']]){const b=btn($('modes'),n,()=>setMode(k));b.dataset.mode=k}
btn($('modes'),'Asks permission',permit);btn($('modes'),'Click something for me',()=>act('Click something for me'))
$('close').onclick=()=>shut();$('prev').onclick=()=>turn(-1);$('next').onclick=()=>turn(1);$('full').onclick=()=>setFull(!full);$('play').onclick=()=>{hold=!hold;$('play').textContent=hold?'Play':'Pause'}
$('sideClose').onclick=closeSide;$('speedB').onclick=()=>openSide('speed');$('careOpen').onclick=()=>openSide('health');$('careGo').onclick=timer;$('unghost').onclick=()=>setMode('standard')
$('form').onsubmit=e=>{e.preventDefault();command($('cmd').value);$('cmd').value='';$('cmd').blur()}
$('talk').onclick=$('maya').onclick=()=>{const id=++run;if(st==='listening')return setState('idle');talking=false;s.trip=null;$('cap').textContent='';heard('');setState('listening');setTimeout(()=>{if(id===run)open('search')},2600)}
$('stop').onclick=()=>{clearTimeout(openW);run++;workId++;talking=false;$('work').hidden=true;$('cap').textContent='';if(!vis){s.trip=null;s.foc=-1}setState('idle')}
addEventListener('pointermove',e=>{want[0]=(e.clientX/W-.5)*2;want[1]=(e.clientY/H-.5)*2;lastIn=now()});addEventListener('resize',layout);new ResizeObserver(layout).observe($('dock'));document.fonts?.ready.then(layout);document.fonts?.addEventListener?.('loadingdone',layout)
addEventListener('keydown',e=>{lastIn=now();if($('permit').open){if(e.key==='Escape')$('permit').close('no');return}if(e.target.matches?.('input'))return;if(e.key==='Escape'){if(full)setFull(false);else if(side)closeSide();else if(vis)shut();else $('stop').click()}if(vis&&e.key==='ArrowRight')turn(1);if(vis&&e.key==='ArrowLeft')turn(-1);const k={1:'a',2:'b',3:'c',4:'d',5:'e',6:'f'}[e.key];if(k)setLook(k)})
try{Eng.init();if(/swiftshader|llvmpipe|basic render|software/i.test(Eng.card))quality='low'}catch(e){console.warn(e);dead=true;B.classList.add('flat');$('fail').hidden=false}
B.dataset.look=look;if(!dead)LOOK[look].warm();setMode('standard');setState('idle');layout();$('cap').textContent='What shall we look at?'
window.maya={open,room,shut,pick,setState,setMode,setLook,setFull,openSide,timer,s,get fps(){return fps},get vis(){return vis},get look(){return look}}
requestAnimationFrame(frame)
}
