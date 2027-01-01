const $=s=>document.querySelector(s), ws=new WebSocket('ws://'+location.host+'/ws')
let state='Standing by',record=false,playing=false,level=0,line=null,ticket=null
const send=(kind,data)=>{if(ws.readyState===1)ws.send(JSON.stringify({kind,data}))}
const clock=()=>new Date().toLocaleTimeString('en-GB')
setInterval(()=>$('time').textContent=clock(),500)
function add(parent,tag,text=''){
 const el=document.createElement(tag);el.textContent=text;parent.append(el);return el
}
function log(text){
 const el=add($('#log'),'div');add(el,'span',clock());el.append(text)
 if($('#log').children.length>120)$('#log').firstChild.remove()
 $('#log').scrollTop=1e8
}
function message(text,user=false,who='Maya'){
 const el=add($('#chat'),'div');if(user)el.className='user'
 add(el,'label',user?'You':who)
 const p=add(el,'p',text);$('#chat').scrollTop=1e8;return p
}
// Chatbot team: one chip each, lit while it works. Click a chip to ask that chatbot directly.
let partial='',talkKey='Caps Lock',team=[],speaker,autoGaming=true
const busy=new Set()
const marks={waiting:'○',busy:'▸',done:'✓',partly:'≈',failed:'✕',skipped:'–'}
function brain(profile,model){
 const el=$('#model');el.replaceChildren();if(profile)add(el,'em',profile);el.append(model);el.title='Say: switch your brain to fast, heavy, uncensored or standard'
}
let cam={on:false},obs={on:false}
const clockOf=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
function badges(){
 const rows=[],film=cam.on&&cam.since
 if(film)rows.push(['rec','● REC '+clockOf((Date.now()-cam.since)/1000),'The webcam is being recorded'])
 if(obs.on){
  if(obs.live)rows.push(['live','● LIVE','You are live with OBS'])
  if(obs.recording)rows.push(['rec',obs.paused?'❚❚ OBS REC':'● OBS REC',obs.paused?'The recording in OBS is paused':'OBS is recording'])
  if(obs.muted)rows.push(['mute','MIC MUTED','Your microphone is muted in OBS'])
  if(obs.scene)rows.push(['scene','OBS · '+obs.scene,'The scene in OBS'])
 }
 const box=$('#badges')
 // Only touch what changed, so the pulse does not start again every second
 rows.forEach(([kind,text,about],n)=>{const b=box.children[n]||add(box,'span');if(b.className!==kind)b.className=kind;if(b.textContent!==text)b.textContent=text;b.title=about})
 while(box.children.length>rows.length)box.lastChild.remove()
 box.hidden=!rows.length;const t=$('#camTitle');t.textContent=film?'● REC '+clockOf((Date.now()-cam.since)/1000):cam.desk?'● CAM ON, '+(cam.desk==='away'?'AWAY':'HERE'):'● CAM ON';t.classList.toggle('rec',!!film)
}
setInterval(()=>{if(cam.on&&cam.since)badges()},500)
// Asks for the next picture only when the last one is on the screen, so the picture never runs behind.
async function camLoop(key){
 const c=$('#cam canvas'),g=c.getContext('2d');let at=0,bad=0
 while(cam.on&&cam.key===key){
  if(document.hidden){await new Promise(r=>setTimeout(r,300));continue}
  try{
   const r=await fetch('/webcam/'+key+'?after='+at,{cache:'no-store'})
   if(r.status===404)return
   if(r.status===200){
    const pic=await createImageBitmap(await r.blob());at=+r.headers.get('X-Number')||at
    if(c.width!==pic.width||c.height!==pic.height){c.width=pic.width;c.height=pic.height}
    g.drawImage(pic,0,0);pic.close()
   }
   bad=0
  }catch{if(++bad>20)return;await new Promise(r=>setTimeout(r,200))}
 }
}
function showCam(data){
 const el=$('#cam'),fresh=data.on&&cam.key!==data.key
 cam=data;if(fresh)camLoop(data.key);cam.since=data.rec!=null?Date.now()-data.rec*1000:0;badges();el.hidden=!data.on
 for(const k of ['watch','mouse']){const b=$(`#cam [data-k=${k}]`);b.classList.toggle('on',!!data[k]);b.setAttribute('aria-pressed',!!data[k])}
 $('#cam [data-k=mouse]').disabled=!data.hands;$('#cam p').textContent=data.on?data.note||'':'';$('#cam p').hidden=!data.note
}
$('#cam').onclick=e=>{
 const k=e.target.dataset?.k
 if(k==='close')send('webcamClose',true)
 if(k==='signs')openSigns()
 if(k==='watch')send('question',cam.watch?'Stop the commentary':'Start the commentary')
 if(k==='mouse')send('question',cam.mouse?'Turn off the gesture mouse':'Turn on the gesture mouse')
}
function showTask(data){
 $('#task').hidden=!data
 if(!data)return
 $('#taskTitle').textContent=data.title
 $('#taskState').textContent={question:'Needs an answer',plan:'Ready',running:'Working',done:'Done',stopped:'Stopped',failed:'Failed'}[data.state]||''
 $('#taskSteps').replaceChildren()
 for(const s of data.steps){
  const row=add($('#taskSteps'),'li');row.className=s.state;row.title=s.who+': '+s.do
  add(row,'i',marks[s.state]||'○').setAttribute('aria-label',s.state);add(row,'span',s.do)
 }
 const now=$('#taskSteps .busy');if(now)$('#taskSteps').scrollTop=now.offsetTop-$('#taskSteps').offsetTop-20
 $('#taskStop').textContent=data.state==='running'?'Stop':'Close'
}
function showLook(data){
 // What Maya saw, only on this page. It is gone after a reload.
 document.querySelectorAll('.look .row').forEach(x=>x.remove())
 const old=[...document.querySelectorAll('.look')];old.slice(0,data?-2:undefined).forEach(x=>x.remove());if(!data)return
 const el=add($('#chat'),'div');el.className='look'
 if(data.picture){const img=add(el,'img');img.alt='What Maya sees';img.src='data:image/jpeg;base64,'+data.picture;img.onload=()=>$('#chat').scrollTop=1e8}
 if(data.ask){
  const row=add(el,'div');row.className='row'
  for(const word of ['Yes','No']){const b=add(row,'button',word);b.type='button';b.onclick=()=>{row.remove();send('question',word)}}
 }
}
function handoff(text){$('#handoff').textContent=text.length>90?text.slice(0,89)+'…':text}
function askBot(bot){$('input').value='Ask '+bot.name+' to ';$('input').focus()}
function showTeam(){
 $('#team').replaceChildren()
 for(const bot of team){
  const lead=bot.id==='jarvis',on=busy.has(bot.id)||lead&&!busy.size&&(state==='Thinking'||state==='Working')
  const chip=add($('#team'),'button',bot.name)
  chip.type='button';chip.title=bot.enabled?bot.job:bot.name+' is switched off'
  chip.classList.toggle('busy',on);chip.disabled=!bot.enabled
  chip.setAttribute('aria-label',bot.name+(on?', working':bot.enabled?', ready':', off'))
  chip.onclick=()=>lead?$('input').focus():askBot(bot)
 }
}
const meters=[['cpu','Processor','cpu'],['gpu','Graphics','gpu'],['ram','System memory','ram'],['vram','Graphics memory']].map(([key,name,share])=>{
 const row=add($('#meters'),'div');row.className='row';add(row,'span',name)
 const value=add(row,'span','—'),track=add($('#meters'),'div');track.className='bar'
 const bar=add(track,'i');bar.style.width='0'
 return data=>{
  const part=share?data[share]:data.vram!=null&&data.vram_total?data.vram/data.vram_total*100:null
  let text=part==null&&data[key]==null?'N/A':share?Math.round(data[share])+'%':data.vram+(data.vram_total?' of '+data.vram_total:'')+' GB'
  if(key==='gpu')text+=[data.temp!=null&&data.temp+'°C',data.power!=null&&Math.round(data.power)+' W'].filter(Boolean).map(x=>' · '+x).join('')
  value.textContent=text;value.classList.toggle('hot',key==='gpu'&&data.temp>85||key==='vram'&&data.vram>14.5);bar.style.width=(part||0)+'%'
 }
})
ws.onopen=()=>{$('#link').textContent='Connected';$('#link').classList.add('ok')}
ws.onclose=()=>{$('#link').textContent='Offline';$('#link').classList.remove('ok');$('dialog').close();log('Disconnected. Close other HUD tabs and reload.');$('#state').textContent='Disconnected'}
ws.onmessage=e=>{
 const {kind,data}=JSON.parse(e.data)
 orb.hear(kind,data)
 switch(kind){
 case 'resultRequest':window.postMessage(JSON.stringify({jarvisLinkRequest:data}),location.origin);break
 case 'armory':armory=data;if(data.hint)hints[data.hint.id]=data.hint.text;if(panel.open&&mode==='armory')renderArmory();break
 case 'catalog':catalog=data;if(panel.open&&mode==='plugins')renderPlugins();break
 case 'events':if(panel.open&&mode==='logs'&&journalTab==='events')renderLogs(data);break
 case 'journalSetting':
  saveTurns=data
  $('#logsBtn').textContent=data?'Logs · On':'Logs · Off'
  break
 case 'journalRows':if(panel.open&&mode==='logs'&&journalTab==='turns')renderTurns(data);break
 case 'task':showTask(data);break
 case 'teaching':$('#watching').hidden=!data;document.title='Maya • '+(data?'WATCHING':'Local console');break
 case 'stream_source':holo.source(data);break
 case 'visualizer':holo.show(data);break
 case 'visualizer_size':if(data)holo.size(data.window,data.size);break
 case 'visualizerSaved':holo.saved(data);break
 case 'tiktok_creators':holo.creators(data);break
 case 'tiktok_chat':holo.chat(data);break
 case 'look':showLook(data);break
 case 'webcam':showCam(data);break
 case 'obs':obs=data;badges();break
 case 'phone':if(panel.open&&mode==='phone')renderPhone(data);break
 case 'panel':if(data==='logs'&&!panel.open&&!ticket)openPanel('logs');break
 case 'partial':partial=String(data||'');break
 case 'provider':{
  const b=$('#fish')
  b.classList.toggle('on',data.enabled)
  b.dataset.ready=String(data.ready)
  b.textContent=data.enabled?(data.name||'Fish')+' · cloud':(data.local||'Piper')+' · local'
  b.title=data.enabled?'Switch to the local voice':data.ready?'Enable '+(data.name||'Fish Audio'):'Run Ryan-Setup.cmd and restart';b.dataset.company=data.company||'Fish Audio'
  break
 }
 case 'talkKey':talkKey=String(data);break
 case 'log':log(data);if(/^\w+ → \w+ · /.test(data))handoff(data);break
 case 'state':state=data;if(data==='Standing by'){busy.clear();handoff('')}showTeam();break
 case 'team':team=data;showTeam();if(panel.open&&mode==='plugins')renderPlugins();break
 case 'reminders':planned=data;countdown();if(panel.open&&mode==='reminders')renderReminders();break
 case 'reminder':message(data);break
 case 'memories':if(panel.open&&mode==='memory')renderMemory(data);break
 case 'signs':if(data.open&&!ticket)openSigns(data);else if(panel.open&&mode==='signs')renderSigns(data);break
 case 'autoGaming':autoGaming=data;if(panel.open&&mode==='plugins')renderPlugins();break
 case 'bot':data.busy?busy.add(data.id):busy.delete(data.id);showTeam();break
 case 'playing':playing=data;break
 case 'record':record=data;break
 case 'level':level=data;break
 case 'user':message(data,true);break
 case 'start':line=null;speaker=data||undefined;break
 case 'token':if(!line)line=message('',false,speaker);line.append(data);$('#chat').scrollTop=1e8;break
 case 'mic':case 'output':{
  const b=$('#'+kind);b.classList.toggle('on',data);b.textContent=(kind==='mic'?'Mic':'Voice')+(data?' on':' off');break
 }
 case 'brain':brain(data.profile,data.model);$('#engine').textContent={online:'Online',loading:'Loading the new brain…',offline:'Ollama offline'}[data.state]||'';break
 case 'stats':
  meters.forEach(fn=>fn(data));brain(data.brain,data.model)
  $('#gaming').classList.toggle('on',!!data.gaming);$('#gaming').textContent=(data.game?data.game+' · ':'')+'Gaming mode '+(data.gaming?'on':'off')
  $('#engine').textContent=data.loaded?'Loaded in memory':data.online?'Online · on demand':'Ollama offline';break
 case 'approval':
  ticket=data?.id
  if(!data){$('dialog').close();break}
  panel.close()
  $('dialog label').textContent='AUTHORISATION REQUIRED · ASKED BY '+(data.who||'Maya').toUpperCase()
  $('h1').textContent=data.name;$('pre').textContent=data.name==='run_program'?data.args.purpose+'\n\nRuns sealed off: no internet, no files.\n\n'+data.args.code:JSON.stringify(data.args,null,2)
  $('dialog').showModal();$('#deny').focus();break
 }
 $('#state').textContent=ticket?'Awaiting approval':record?'Listening':playing?'Speaking':state
 $('#hint').textContent=partial?'“'+partial+'”':record?'Pause to finish':$('#mic').classList.contains('on')?'Microphone enabled · '+talkKey+' to talk':'Type a command or press '+talkKey
 noct.hear(kind,data)
}
$('#allow').onclick=()=>send('decision',{id:ticket,allow:true})
$('#deny').onclick=()=>send('decision',{id:ticket,allow:false})
$('dialog').oncancel=e=>{e.preventDefault();$('#deny').click()}
$('form').onsubmit=e=>{e.preventDefault();send('question',$('input').value);$('input').value=''}
document.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>send('question',b.dataset.q))
for(const id of ['mic','output'])$('#'+id).onclick=e=>send(id+'Set',!e.currentTarget.classList.contains('on'))
$('#watching button').onclick=()=>send('question','Got it')
$('#push').onclick=()=>send('push')
$('#stop').onclick=()=>send('interrupt')
onkeydown=e=>{if(e.key==='Escape'&&!ticket)send('interrupt')}
// ---- Holographic windows ----
// Two of them: one for a card, one for a live stream, so a price can open while a stream plays.
// Everything on a card comes from shops and websites. It is only ever written as text, and pictures arrive as data.
const holo=(()=>{
 const wins={card:$('#visualizer'),stream:$('#stream')},sizes={card:'normal',stream:'normal'},ids={card:null,stream:null}
 const names={small:['▁','Small'],normal:['◫','Normal size'],fullscreen:['⛶','Full screen']}
 let player=null,video=null,wanted=.6,source=()=>{},page='',saved_=[],who='',aside=false
 function button(to,text,title,run){const b=add(to,'button',text);b.type='button';b.title=title;b.setAttribute('aria-label',title);b.onclick=run;return b}
 function frame(which,label){
  const el=wins[which];el.replaceChildren();for(let n=0;n<4;n++)add(el,'i').setAttribute('aria-hidden','true')
  const bar=add(el,'div');bar.className='holoBar';add(bar,'label',label)
  for(const s in names){const b=button(bar,...names[s],()=>size(which,s));b.dataset.size=s}
  button(bar,'✕','Close',()=>{send('visualizerClose',ids[which]);close(which)})
  const body=add(el,'div');body.className='holoBody';return body
 }
 // The audio core moves aside for a window of normal size
 function room(){
  const w=!wins.stream.hidden&&sizes.stream==='normal'?'stream':!wins.card.hidden&&sizes.card==='normal'?wins.card.classList.contains('compare')?'compare':'intel':''
  document.body.dataset.holo=!wins.card.hidden&&sizes.card==='normal'&&wins.card.classList.contains('compare')?'compare':w
 }
 function size(which,to){
  which=wins[which]?which:'card'
  if(!names[to]||wins[which].hidden)return
  const el=wins[which];sizes[which]=to
  for(const s in names)el.classList.toggle(s,s===to)
  room();el.querySelectorAll('[data-size]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.size===to))
  // The browser only gives the whole screen after a click. By voice the window fills the page.
  if(to==='fullscreen'){if(navigator.userActivation?.isActive&&!document.fullscreenElement)document.documentElement.requestFullscreen?.().catch(()=>{})}
  else if(document.fullscreenElement&&!Object.values(sizes).includes('fullscreen'))document.exitFullscreen().catch(()=>{})
 }
 function close(which){
  if(which==='stream'){halt();who='';docks()}
  if(which==='card'){tape?.pause();tape=null}
  sizes[which]='normal';ids[which]=null;wins[which].hidden=true;wins[which].replaceChildren();room()
  if(which==='card'&&aside&&sizes.stream==='small')size('stream','normal')
  aside=false
  if(document.fullscreenElement&&!Object.values(sizes).includes('fullscreen'))document.exitFullscreen().catch(()=>{})
 }
 function safe(url){try{const u=new URL(url);return /^https?:$/.test(u.protocol)?u.href:''}catch{return ''}}
 function link(to,url,text){
  if(!(url=safe(url)))return
  const a=add(to,'a',text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a
 }
 function picture(to,data,alt){
  const box=add(to,'div');box.className='holoPic'
  const none=()=>{
   box.classList.remove('photo')
   const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 48 48');svg.setAttribute('role','img');svg.setAttribute('aria-label','No picture')
   for(const d of ['M24 3 42 13.5v21L24 45 6 34.5v-21Z','M24 13a11 11 0 1 0 .01 0Z','M24 19.5a4.5 4.5 0 1 0 .01 0Z','M24 3v10M24 35v10M6 13.5l8.5 5M33.500 29.500l8.500 5']){const path=document.createElementNS(ns,'path');path.setAttribute('d',d);svg.append(path)}
   box.replaceChildren(svg)
  }
  if(!data)return none()
  const img=add(box,'img');img.alt=alt;img.onerror=none;box.classList.add('photo');img.src='data:image/jpeg;base64,'+data
 }
 function list(to,rows,kind){if(!rows?.length)return;const ul=add(to,'ul');if(kind)ul.className=kind;for(const r of rows)add(ul,'li',r)}
 function cost(to,item){
  if(!item.price&&item.stock==null)return
  const p=add(to,'p');if(item.price)add(p,'span',item.price).className='price'
  if(item.stock!=null){const s=add(p,'span',item.stock?'In stock':'Not in stock');s.className='stock'+(item.stock?'':' out')}
 }
 // ---- Weather ----
 // The sky of a place, drawn on one small canvas from what plugins/weather_visualizer.py sends: sky, cloud, power, wind and day or night.
 // At most 30 pictures a second, fewer in Gaming mode, and none while the page is away. The accent is the colour of the core.
 let heaven=0
 function puff(tint,seed){
  // One soft cloud, made once and then only moved
  let s=seed;const r=()=>(s=(s*16807)%2147483647)/2147483647,c=document.createElement('canvas');c.width=720;c.height=340;const g=c.getContext('2d');g.scale(2,2)
  for(let i=0;i<34;i++){
   const x=180+(r()+r()-1)*125,hill=1-Math.abs(x-180)/150,y=112-r()*62*hill,z=22+r()*36*hill,f=g.createRadialGradient(x,y-z*.25,0,x,y,z)
   f.addColorStop(0,`rgba(${tint},.2)`);f.addColorStop(1,`rgba(${tint},0)`);g.fillStyle=f;g.fillRect(x-z,y-z,z*2,z*2)
  }
  return c
 }
 function sky(c,data){
  const mine=++heaven,g=c.getContext('2d'),calm=matchMedia('(prefers-reduced-motion:reduce)').matches,TAU=Math.PI*2
  const {sky:kind,cloud=0,power=0,night=false}=data,blow=Math.min(1.6,(data.wind||0)/9),storm=kind==='storm',wet=kind==='rain'||storm
  const light=noct.quality==='low',few=light?.45:1,rnd=Math.random
  const tints=storm?['92,82,138','62,56,98']:wet||kind==='snow'?['150,144,188','98,92,140']:night?['128,120,178','84,78,128']:['214,212,236','152,146,196']
  const puffs=[puff(tints[0],7),puff(tints[1],41),puff(tints[0],977)]
  const clouds=Array.from({length:kind==='fog'?4:Math.round(cloud*9)},(_,i)=>({x:(i*.37+.1)%1.3-.15,y:cloud>=.9?(i%3)*.13-.12:.02+(i*.29%1)*.36,z:.75+(i*.53%1)*.75,v:.006+(i%3)*.004,p:i%3}))
  const amount=(wet?70+power*190:kind==='snow'?50+power*130:0)*few,drops=[]      // for the usual size of the card; a wide one gets more
  const stars=night&&cloud<.9?Array.from({length:Math.round(70*(1-cloud*.7))},()=>({x:rnd(),y:rnd()*.8,r:.4+rnd()*.9,w:rnd()*TAU})):[]
  const rings=[];let bolt=null,flash=0,next=1.2+rnd()*2,last=0,t=0
  function strike(w,h){
   // Down from the cloud, with side branches
   const lines=[],walk=(x,y,to,width)=>{const line=[[x,y]];while(y<to){x+=(rnd()-.5)*w*.055;y+=h*(.04+rnd()*.05);line.push([x,y]);if(width>1&&rnd()<.24)walk(x,y,Math.min(to,y+h*(.12+rnd()*.2)),width*.45)}lines.push([line,width])}
   walk(w*(.45+rnd()*.42),h*.16,h*.96,2.2);bolt={lines,age:0}
  }
  function paint(dt){
   const d=Math.min(2,devicePixelRatio||1),w=c.clientWidth,h=c.clientHeight;if(!w||!h)return
   if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}
   g.setTransform(d,0,0,d,0,0);g.imageSmoothingQuality='high';g.globalAlpha=1;t+=dt
   drops.length=Math.min(drops.length,Math.round(amount*Math.min(2.4,Math.max(.6,w/560))));while(drops.length<Math.round(amount*Math.min(2.4,Math.max(.6,w/560))))drops.push({x:rnd(),y:rnd(),d:.35+rnd()*.65,w:rnd()*TAU})
   const glow=noct.color,back=g.createLinearGradient(0,0,0,h),day=!night&&cloud<.9&&!wet
   back.addColorStop(0,night||storm?'#0a0914':'#151127');back.addColorStop(1,night||storm?'#151127':day?'#38305f':'#262040');g.fillStyle=back;g.fillRect(0,0,w,h)
   for(const s of stars){g.globalAlpha=.35+.45*Math.sin(t*.9+s.w)**2;g.fillStyle='#E8EAF4';g.beginPath();g.arc(s.x*w,s.y*h,s.r,0,TAU);g.fill()}
   g.globalAlpha=1
   const x=w*.74,y=h*.4,r=Math.min(w*.1,h*.2)
   if(cloud<.9&&!storm){
    const breath=1+.05*Math.sin(t*.8),dim=1-cloud*.45,halo=g.createRadialGradient(x,y,r*.4,x,y,r*(night?3.2:5)*breath)
    halo.addColorStop(0,`rgba(${night?'232,234,244':'255,185,138'},${(night?.22:.6)*dim})`);halo.addColorStop(.35,`rgba(${glow},${(night?.14:.36)*dim})`);halo.addColorStop(1,`rgba(${glow},0)`);g.fillStyle=halo;g.fillRect(0,0,w,h)
    if(night){
     // A crescent: the edge of the disc, and the shadow that bites into it
     const m=r*.82,shine=g.createLinearGradient(-m*.2,0,m,0);shine.addColorStop(0,'#a9a5c9');shine.addColorStop(1,'#fff');g.save();g.translate(x,y);g.rotate(.45);g.fillStyle=shine;g.beginPath();g.arc(0,0,m,-Math.PI/2,Math.PI/2);g.bezierCurveTo(m*.62,m*.72,m*.62,-m*.72,0,-m);g.fill();g.restore()
    }else{
     // Rays that reach and draw back, like the threads of the core
     g.save();g.translate(x,y);g.lineCap='round'
     for(let i=0;i<26;i++){const a=i/26*TAU+t*.035,reach=r*(1.7+.75*Math.sin(t*.7+i*2.4)*Math.sin(i*1.7+t*.23)),ray=g.createLinearGradient(Math.cos(a)*r*1.1,Math.sin(a)*r*1.1,Math.cos(a)*reach,Math.sin(a)*reach);ray.addColorStop(0,`rgba(255,226,206,${.5*dim})`);ray.addColorStop(1,`rgba(${glow},0)`);g.strokeStyle=ray;g.lineWidth=1.3;g.beginPath();g.moveTo(Math.cos(a)*r*1.12,Math.sin(a)*r*1.12);g.lineTo(Math.cos(a)*reach,Math.sin(a)*reach);g.stroke()}
     const core=g.createRadialGradient(0,0,0,0,0,r);core.addColorStop(0,'#fff');core.addColorStop(.55,'#fff1e6');core.addColorStop(.86,'#ffcfae');core.addColorStop(1,'rgba(255,185,138,0)');g.fillStyle=core;g.beginPath();g.arc(0,0,r,0,TAU);g.fill();g.restore()
    }
   }
   for(const b of clouds){
    b.x+=dt*b.v*(1+blow*2.2);const z=b.z*w/620*(h>300?1.5:1.15),cw=360*z,ch=170*z;if(b.x*w>w+10)b.x=-cw/w
    g.globalAlpha=kind==='fog'?.35:cloud>=.9?.95:.85;g.drawImage(puffs[b.p],b.x*w,b.y*h+Math.sin(t*.25+b.p*2)*3,cw,ch)
   }
   g.globalAlpha=1
   if(kind==='fog')for(let i=0;i<9;i++){
    const fy=h*(.12+i*.11),fx=w*(.5+.32*Math.sin(t*(.05+i*.011)+i*1.9)),fw=w*(.75+.2*Math.sin(i*3)),fh=h*.13
    g.save();g.translate(fx,fy);g.scale(1,fh/fw);const f=g.createRadialGradient(0,0,0,0,0,fw);f.addColorStop(0,`rgba(214,212,236,${.2+.14*power})`);f.addColorStop(1,'rgba(214,212,236,0)');g.fillStyle=f;g.fillRect(-fw,-fw,fw*2,fw*2);g.restore()
   }
   if(wet){
    const slant=.05+blow*.22;g.lineCap='round'
    for(const p of drops){
     p.y+=dt*(1.15+p.d*1.25);p.x+=dt*slant*(.9+p.d)
     if(p.y>1){if(p.d>.75&&rings.length<40)rings.push({x:p.x,a:0});p.y=-.12-rnd()*.2;p.x=rnd()*(1+slant)-slant}
     const l=h*(.035+.075*p.d);g.globalAlpha=.14+.5*p.d;g.strokeStyle=p.d>.8?'#E8EAF4':`rgb(${glow})`;g.lineWidth=.6+p.d*.9;g.beginPath();g.moveTo(p.x*w,p.y*h);g.lineTo(p.x*w-l*slant*w/h*.6,p.y*h-l);g.stroke()
    }
    g.strokeStyle=`rgb(${glow})`;g.lineWidth=1
    for(const s of rings){s.a+=dt*2.6;g.globalAlpha=Math.max(0,.5*(1-s.a));g.beginPath();g.ellipse(s.x*w,h-4,2+s.a*9,1+s.a*2.2,0,0,TAU);g.stroke()}
    for(let i=rings.length;i--;)if(rings[i].a>=1)rings.splice(i,1)
   }
   if(kind==='snow'){
    g.fillStyle='#E8EAF4'
    for(const p of drops){p.y+=dt*(.05+p.d*.11);p.x+=dt*(blow*.1*p.d+.018*Math.sin(t*.9+p.w));if(p.y>1.03){p.y=-.04;p.x=rnd()}if(p.x>1.02)p.x=-.02;g.globalAlpha=.25+.65*p.d;g.beginPath();g.arc(p.x*w,p.y*h,.7+p.d*2.1,0,TAU);g.fill()}
   }
   if(storm){
    // One soft flash every few seconds, never a flicker. Without motion: a still bolt.
    next-=dt;if(next<=0){strike(w,h);flash=1;next=3.5+rnd()*4.5}
    if(bolt){
     bolt.age+=dt;const a=Math.max(0,1-bolt.age/.75);g.lineJoin='round'
     for(const [line,width] of bolt.lines)for(const [size,tone,k] of [[width*5,`rgb(${glow})`,.22],[width,'#fff',1]]){g.globalAlpha=a*k;g.strokeStyle=tone;g.lineWidth=size;g.beginPath();line.forEach(([a,b],i)=>i?g.lineTo(a,b):g.moveTo(a,b));g.stroke()}
     if(a<=0)bolt=null
    }
    if(flash>0){g.globalAlpha=.2*flash;g.fillStyle='#cdbfff';g.fillRect(0,0,w,h);flash-=dt*2.2}
   }
   g.globalAlpha=1
  }
  // Without motion: one still picture, drawn again when the card changes size
  if(calm){new ResizeObserver((_,o)=>{if(mine!==heaven||!c.isConnected)return o.disconnect();if(storm&&!bolt)strike(c.clientWidth,c.clientHeight);paint(0)}).observe(c);return}
  const step=now=>{
   if(mine!==heaven||!c.isConnected)return            // the card is closed, or shows another sky
   requestAnimationFrame(step)
   if(document.hidden||noct.ghost){last=0;return}
   if(now-last<(noct.quality==='low'?1000/12:1000/30)-3)return
   paint(last?Math.min(.1,(now-last)/1000):.016);last=now
  }
  requestAnimationFrame(step)
 }
 function weather(data){
  const el=wins.card,fresh=ids.card!==data.id||el.hidden,body=frame('card','Weather')
  tape?.pause();tape=null;ids.card=data.id;el.hidden=false;el.className='holo weather'+(data.loading?' loading':'')
  if(fresh){sizes.card='normal';el.style.animation='none';void el.offsetWidth;el.style.animation=''}
  size('card',sizes.card)
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  const box=add(body,'div'),c=add(box,'canvas'),over=add(box,'div'),part=(to,tag,text,cls)=>{const e=add(to,tag,text);e.className=cls;return e};box.className='sky';over.className='now'
  c.setAttribute('role','img');c.setAttribute('aria-label',data.loading?'The sky is being looked up':'Animated sky: '+data.words+(data.night?', at night':''))
  add(over,'h3',data.title);if(data.where)part(over,'p',data.where,'where')
  if(data.loading){part(over,'p','Looking at the sky…','words');sky(c,{sky:'clouds',cloud:.35});return}
  const deg=n=>(n<0?'−':'')+Math.abs(n)+'°'
  part(over,'div',deg(data.temp),'temp');part(over,'p',data.words[0].toUpperCase()+data.words.slice(1),'words')
  part(over,'p',(data.day==='tomorrow'?'Tomorrow, ':'')+deg(data.low)+' to '+deg(data.high)+(data.day==='tomorrow'?'':' today'),'span')
  const dl=add(body,'dl'),row=(name,value,unit)=>{if(value==null)return;const d=add(dl,'div');add(d,'dt',name);const v=add(d,'dd',String(value));add(v,'small',unit);return v}
  row('Humidity',data.humidity,'%')
  const wind=row('Wind',data.wind,'m/s');if(wind&&data.way!=null){const from=['north','north-east','east','south-east','south','south-west','west','north-west'][Math.round(data.way/45)%8],a=add(wind,'i','↓');a.style.transform=`rotate(${data.way}deg)`;a.title='From the '+from;a.setAttribute('role','img');a.setAttribute('aria-label','from the '+from)}
  row('Feels like',data.feels==null?null:deg(data.feels),'');row('Rain or snow',data.chance,'%')
  const foot=add(body,'div');foot.className='holoFoot'
  const other=data.day==='tomorrow'?'today':'tomorrow';button(foot,other==='today'?'Today':'Tomorrow',(other==='today'?'Today in ':'Tomorrow in ')+data.title,()=>send('question','Show me the weather there '+other))
  if(data.save){const b=button(foot,'Save to '+data.save,'Save this card as a note',()=>{b.disabled=true;send('visualizerSave',data.id)});b.dataset.save=data.id;b.dataset.text=b.textContent}
  const from=part(foot,'span',(data.at?data.at+' local time · ':'')+'Weather data by ','from');link(from,'https://open-meteo.com/','Open-Meteo.com')
  sky(c,data)
 }
 // ---- Pictures and videos that Maya makes ----
 // From plugins/image_studio.py. While the work goes on: a card with how far it is. When that card was closed, or another one is open, a small line at the side.
 // Then the picture, or the video on a loop: two players of the same file, so the end melts into the start.
 const clock=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
 let strip=null
 function line(data){
  if(!data){strip?.remove();strip=null;return}
  if(!strip){
   strip=add(document.body,'div');strip.id='renderLine';strip.setAttribute('role','progressbar');strip.setAttribute('aria-valuemin',0);strip.setAttribute('aria-valuemax',100)
   add(strip,'span').className='what';add(strip,'b');add(add(strip,'div'),'i').parentNode.className='share'
  }
  const n=Math.round(data.share*100),what=(data.kind==='video'?'Making a video':'Making a picture')
  strip.setAttribute('aria-label',what);strip.setAttribute('aria-valuenow',n);strip.querySelector('.what').textContent=what;strip.querySelector('b').textContent=n+'%';strip.querySelector('i').style.width=n+'%'
 }
 function still(){return noct.quality==='low'||matchMedia('(prefers-reduced-motion:reduce)').matches}
 function loop(box,src,title){
  const players=[0,1].map(n=>{const v=add(box,'video');v.muted=v.playsInline=true;v.preload='auto';v.disablePictureInPicture=true;v.src=src;if(n)v.setAttribute('aria-hidden','true');else v.setAttribute('aria-label','Video: '+title);return v})
  let on=0,busy=false,held=false;players[0].className='on';players[0].play().catch(()=>{})
  const swap=()=>{
   if(busy)return;busy=true;const from=players[on],to=players[on=1-on];to.currentTime=0
   to.play().then(()=>{to.className='on';from.className='';setTimeout(()=>{from.pause();busy=false;if(held)to.pause()},650)}).catch(()=>{on=1-on;busy=false;from.currentTime=0;from.play().catch(()=>{})})
  }
  // The end of a player is there too, for when the browser skips the moment before it
  for(const v of players)v.onended=()=>{if(v===players[on]){busy=false;swap()}}
  const watch=()=>{
   if(!box.isConnected){for(const v of players){v.pause();v.removeAttribute('src');v.load()}return}
   const v=players[on];if(!held&&!busy&&v.duration>2.5&&v.duration-v.currentTime<.6&&!still())swap()
   requestAnimationFrame(watch)
  }
  requestAnimationFrame(watch)
  return {hold(){held=!held;const v=players[on];held?players.forEach(p=>p.pause()):v.play().catch(()=>{});return held}}
 }
 function render(data){
  const el=wins.card,film=data.kind==='video'
  if(!data.open){line(data.loading?data:null);return}
  line(null)
  const fresh=ids.card!==data.id||el.hidden,n=Math.round(data.share*100)
  const words=data.text+(data.loading&&data.seconds?' · '+clock(data.seconds):'')
  // Only the figures change while he works, so nothing blinks
  if(!fresh&&data.loading&&el.classList.contains('render')&&el.querySelector('.share')){
   el.querySelector('.share i').style.width=n+'%';el.querySelector('.share').setAttribute('aria-valuenow',n);el.querySelector('.percent').textContent=n+'%';el.querySelector('.step').textContent=words;return
  }
  const body=frame('card',data.loading?(film?'Making a video':'Making a picture'):film?'Video':'Picture')
  tape?.pause();tape=null;ids.card=data.id;el.hidden=false;el.className='holo render'+(data.loading?' loading':'')
  if(fresh){sizes.card='normal';el.style.animation='none';void el.offsetWidth;el.style.animation=''}
  size('card',sizes.card)
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  const box=add(body,'div'),foot=()=>{const f=add(body,'div');f.className='holoFoot';return f};box.className='canvasBox'
  if(data.loading){
   box.classList.add('growing');const p=add(box,'p',n+'%');p.className='percent'
   const bar=add(body,'div');bar.className='share';bar.setAttribute('role','progressbar');bar.setAttribute('aria-label','Progress');bar.setAttribute('aria-valuemin',0);bar.setAttribute('aria-valuemax',100);bar.setAttribute('aria-valuenow',n);add(bar,'i').style.width=n+'%'
   add(body,'p',words).className='step';add(body,'p',data.title).className='wish'
   button(foot(),'Cancel',film?'Cancel this video':'Cancel this picture',()=>send('question',film?'Cancel the video':'Cancel the picture'));return
  }
  const src='/media/'+data.key,trouble=()=>{box.replaceChildren();add(box,'p','The page could not open this file. It is in the folder outputs.').className='step'}
  let play=null
  if(film){play=loop(box,src,data.title);box.querySelector('video').onerror=trouble}
  else{const img=add(box,'img');img.alt=data.title;img.onerror=trouble;img.src=src}
  add(body,'p',data.title).className='wish'
  const f=foot()
  if(play){const b=button(f,'Pause','Pause or go on',()=>{b.textContent=play.hold()?'Play':'Pause'})}
  else button(f,'Animate','Make a video that starts from this picture',()=>send('question','Animate the last image'))
  button(f,'Another one','Make another one with the same words',()=>send('question','Make another one'))
  const name=add(f,'span',data.file);name.className='from';name.title='In the folder outputs'
 }
 // ---- Video ideas to choose from ----
 // From plugins/video_factory.py. The card stays until an idea is picked or the card is closed. A click on an idea shows the two ways to build it.
 function ideas(data){
  const fresh=ids.card!==data.id||wins.card.hidden,el=wins.card,body=frame('card',data.title)
  tape?.pause();tape=null;ids.card=data.id;el.hidden=false;el.className='holo ideas'+(data.loading?' loading':'')
  if(fresh){sizes.card='normal';el.style.animation='none';void el.offsetWidth;el.style.animation=''}
  size('card',sizes.card)
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  if(data.loading){add(body,'p',data.text).className='step';return}
  const ol=add(body,'ol'),foot=add(el,'div');foot.className='holoFoot'
  const hint=add(foot,'p','Say “build number 3 with ComfyUI”, or click an idea.');hint.setAttribute('aria-live','polite')
  const ways=[['ComfyUI pictures','with ComfyUI'],['Stock videos','with stock videos']].map(([name,how])=>{const b=button(foot,name,'',()=>{ways.forEach(x=>x.disabled=true);send('question','Build idea number '+b.dataset.n+' '+how)});b.hidden=true;b.dataset.name=name;return b})
  data.rows.forEach((r,n)=>{
   const b=add(add(ol,'li'),'button');b.type='button';b.setAttribute('aria-pressed','false')
   add(b,'b',String(n+1));const words=add(b,'span');add(words,'strong',r.title);if(r.hook)add(words,'small',r.hook)
   b.onclick=()=>{
    ol.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));hint.textContent='Build number '+(n+1)+' with:'
    for(const w of ways){w.hidden=w.disabled=false;w.dataset.n=n+1;w.title='Build number '+(n+1)+' with '+w.dataset.name;w.setAttribute('aria-label',w.title)}
   }
  })
 }
 function show(data){
  if(!data)return close('card')
  if(data.mode==='skill')return skill(data)
  if(data.mode==='media')return media(data)
  if(data.mode==='weather')return weather(data)
  if(data.mode==='render')return render(data)
  if(data.mode==='ideas')return ideas(data)
  if(data.mode==='stream')return data.id?live(data):close('stream')
  const fresh=ids.card!==data.id||wins.card.hidden,el=wins.card,mode=data.mode
  const body=frame('card',{card:'Visualizer',compare:'Side by side',brief:'Briefing'}[mode]||'Visualizer')
  ids.card=data.id;el.hidden=false;el.className='holo '+(mode==='card'?'intel':mode)+(data.loading?' loading':'')
  if(fresh){sizes.card='normal';el.style.animation='none';void el.offsetWidth;el.style.animation=''}
  size('card',sizes.card)
  // A stream steps into the corner for a card, and comes back afterwards
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  const one=data.items?.[0]
  if(mode==='compare'){
   add(body,'h3',data.title);const grid=add(body,'div');grid.className='holoGrid'
   data.items.forEach((item,n)=>{
    const col=add(grid,'div');if(n===data.best)col.className='best'
    picture(col,item.picture,item.name);add(col,'h3',item.name);cost(col,item);list(col,item.specs);list(col,item.pros,'good');list(col,item.cons,'bad');link(col,item.url,item.source||'Source')
   })
   if(!data.loading){const v=add(body,'div');v.className='verdict';add(v,'b',"Maya's verdict");add(v,'span',(data.best!=null?data.items[data.best].name+'. ':'No clear winner. ')+(data.reason||''))}
  }else{
   if(one||mode==='card'||data.loading)picture(body,one?.picture,data.title)
   add(body,'h3',data.title)
   if(mode==='card'&&one){if(one.name!==data.title)add(body,'p',one.name);cost(body,one);list(body,one.specs);if(one.text)add(body,'p',one.text)}
   else if(one?.text)add(body,'p',one.text).className='by'
   if(data.text)add(body,'p',data.text)
   if(mode==='card'&&data.points?.length)add(body,'label','Also')
   list(body,data.points)
  }
  if(data.loading)add(body,'p','Scanning…')
  const foot=add(body,'div');foot.className='holoFoot'
  if(mode!=='compare')link(foot,data.url||one?.url,'Open '+((data.url?data.source:one?.source)||'source')+' ↗')
  else link(foot,data.url,'More about this at '+data.source+' ↗')
  if(data.save){const b=button(foot,'Save to '+data.save,'Save this card as a note',()=>{b.disabled=true;send('visualizerSave',data.id)});b.dataset.save=data.id;b.dataset.text=b.textContent}
 }
 // A recording: how far he is, and then the summary. A chapter jumps to that moment in the player.
 let tape=null
 function media(data){
  const el=wins.card,fresh=ids.card!==data.id||el.hidden
  // Only the words change while he works, so nothing blinks
  if(!fresh&&data.loading&&el.classList.contains('media')&&el.querySelector('.share')){
   el.querySelector('.share i').style.width=data.share*100+'%';el.querySelector('.share').setAttribute('aria-valuenow',Math.round(data.share*100));el.querySelector('.now').textContent=data.text;return
  }
  const from=tape&&!fresh?tape.currentTime:0,body=frame('card',data.loading?'Going through a recording':data.film?'Video coach':'Call coach')
  tape=null;ids.card=data.id;el.hidden=false;el.className='holo media'+(data.loading?' loading':'')
  if(fresh)sizes.card='normal';size('card',sizes.card)
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  add(body,'h3',data.title);if(data.facts)add(body,'p',data.facts).className='by'
  if(data.loading){
   const bar=add(body,'div');bar.className='share';bar.setAttribute('role','progressbar');bar.setAttribute('aria-label','Progress');bar.setAttribute('aria-valuemin',0);bar.setAttribute('aria-valuemax',100);bar.setAttribute('aria-valuenow',Math.round(data.share*100))
   add(bar,'i').style.width=data.share*100+'%';add(body,'p',data.text).className='now'
   const foot=add(body,'div');foot.className='holoFoot';button(foot,'Stop','Stop going through this recording',()=>send('mediaStop'));return
  }
  let me=null
  if(data.key){
   me=tape=add(body,data.film?'video':'audio');me.controls=true;me.preload='metadata';me.playsInline=true;me.src='/media/'+data.key;if(from)me.currentTime=from
   me.onerror=()=>{if(tape===me)tape=null;me.remove();me=null;const p=document.createElement('p');p.className='note';p.textContent='This browser cannot play this kind of file. A chapter shows what is said there.';body.querySelector('.by')?.after(p)}
  }
  add(body,'p',data.text)
  if(data.chapters.length){
   add(body,'label','Chapters');const ol=add(body,'ol');ol.className='chapters';const rows=[]
   for(const c of data.chapters){
    const li=add(ol,'li'),b=add(li,'button');b.type='button';add(b,'b',c.stamp);add(b,'span',c.title);const words=add(li,'p',c.text);words.hidden=true;rows.push([c.at,li])
    b.setAttribute('aria-expanded','false')
    b.onclick=()=>{
     const open=words.hidden||!!me;ol.querySelectorAll('p').forEach(p=>p.hidden=true);ol.querySelectorAll('button').forEach(x=>x.setAttribute('aria-expanded','false'))
     words.hidden=!open;b.setAttribute('aria-expanded',String(open));if(me){me.currentTime=c.at;me.play().catch(()=>{})}
    }
   }
   if(me)me.ontimeupdate=()=>{const here=rows.findLast(([at])=>at<=me.currentTime+.3);for(const [,li] of rows)li.classList.toggle('now',li===here?.[1])}
  }
  if(data.points.length){add(body,'label','To do');list(body,data.points)}
  if(data.pace.length){add(body,'label','How it sounds');const dl=add(body,'dl');for(const [k,v] of data.pace){add(dl,'dt',k);add(dl,'dd',v)}}
  if(data.coach){add(body,'label','Coaching');add(body,'p',data.coach).className='coach'}
  if(data.note)add(body,'p',data.note).className='note'
  const foot=add(body,'div'),ask=(text,q)=>button(foot,text,text,()=>send('question',q));foot.className='holoFoot'
  if(data.cloud)ask('Coach me with '+data.cloud,'How did I sound?')
  ask('15-second pitch','Turn this into a 15-second pitch')
  if(data.save){const b=button(foot,'Save to '+data.save,'Save this card as a note',()=>{b.disabled=true;send('visualizerSave',data.id)});b.dataset.save=data.id;b.dataset.text=b.textContent}
 }
 // A task that the user showed once: the steps, and how far it is
 function skill(data){
  const el=wins.card,fresh=ids.card!==data.id||el.hidden,body=frame('card',{watching:'● Watching you',learning:'Learning',learned:'Learned task',ready:'Ready',running:'Working',waiting:'Waiting for your yes',stopped:'Stopped',done:'Done'}[data.state]||'Task')
  ids.card=data.id;el.hidden=false;el.className='holo skill '+data.state+(data.loading?' loading':'')
  if(fresh)sizes.card='normal';size('card',sizes.card)
  add(body,'h3',data.title);if(data.text)add(body,'p',data.text)
  if(data.inputs.length){const box=add(body,'div');box.className='blanks';for(const i of data.inputs){const b=add(box,'span');add(b,'b',i.name);b.append(' '+i.value)}}
  if(data.steps.length){const ol=add(body,'ol');for(const s of data.steps){const li=add(ol,'li',s.text);li.className=s.state;if(s.final)add(li,'em','asks first')}}
  const now=body.querySelector('li.now');if(now)body.scrollTop=now.offsetTop-90
  const foot=add(body,'div'),say=(text,q)=>button(foot,text,text,()=>send('question',q));foot.className='holoFoot'
  if(data.state==='watching'){say('Got it','Got it');say('Throw away','Cancel')}
  if(data.state==='waiting'||data.state==='ready'){say('Yes','Yes');say('No','No')}
  if(data.state==='learned'||data.state==='done'){button(foot,'Your turn…','Do it with new details',()=>{const i=$('form input');i.value='Your turn, for ';i.focus()});say('Forget this task','Forget the '+data.title+' task')}
  if(data.state==='stopped')say('Continue','Continue the task')
  if(data.state==='running')button(foot,'Stop','Stop',()=>send('interrupt'))
 }
 function saved(data){
  const b=wins.card.querySelector(`[data-save="${Number(data.id)}"]`);if(!b)return
  const good=data.text.startsWith('Saved');b.textContent=data.text;b.disabled=good
  if(!good)setTimeout(()=>{b.textContent=b.dataset.text},5000)
 }
 // ---- saved creators ----
 function pills(to,inside){
  to.replaceChildren()
  for(const c of saved_){
   const b=add(to,'button',c.name);b.type='button';b.title='@'+c.user+(c.live?' is live':'');b.classList.toggle('live',!!c.live);b.classList.toggle('now',c.user===who)
   if(c.live)b.setAttribute('aria-label',c.name+', live');b.onclick=()=>send('question','Open @'+c.user+' TikTok live')
   // Two clicks, so a slip removes nobody
   const x=add(b.parentNode,'button','×');x.type='button';x.className='drop';x.title='Remove '+c.name;x.setAttribute('aria-label','Remove '+c.name)
   x.onclick=()=>{if(x.dataset.sure){send('question','Remove @'+c.user+' from my bookmarks');return}x.dataset.sure=1;x.textContent='Remove?';setTimeout(()=>{delete x.dataset.sure;x.textContent='×'},4000)}
   const pair=document.createElement('span');pair.className='pair';b.before(pair);pair.append(b,x)
  }
  if(saved_.length){const b=add(to,'button','Who is live?');b.type='button';b.className='ask';b.onclick=()=>send('question','Who is live on TikTok?')}
  if(inside&&who&&!saved_.some(c=>c.user===who)){const b=add(to,'button','+ Bookmark Creator');b.type='button';b.className='plus';b.onclick=()=>send('question','Bookmark this creator')}
  to.hidden=!to.children.length
 }
 function docks(){pills($('#dock'),false);const d=$('#stream .dock');if(d)pills(d,true)}
 function creators(data){saved_=data.creators||[];who=data.playing||'';docks()}
 // ---- chat of the live ----
 function chat(data){
  const box=$('#stream .chatLines');if(!box||data.id!==ids.stream)return
  const head=$('#stream .chatState');head.textContent=data.viewers!=null?'◉ '+data.viewers.toLocaleString('en-GB')+' watching':{connecting:'Connecting…',on:'Connected',unavailable:''}[data.state]||''
  $('#stream .chatBadge').hidden=data.state!=='unavailable'
  // Only follow the newest line when the user has not scrolled up to read
  const follow=box.scrollHeight-box.scrollTop-box.clientHeight<50
  for(const m of data.messages||[]){const p=add(box,'p');if(m.gift)p.className='gift';add(p,'b',m.name);p.append(' '+m.text)}
  while(box.children.length>80)box.firstChild.remove()
  if(follow)box.scrollTop=1e8
 }
 // ---- live ----
 function script(src){return new Promise((ok,bad)=>{if(document.querySelector(`script[src="${src}"]`)?.dataset.ready)return ok();const s=document.createElement('script');s.src=src;s.onload=()=>{s.dataset.ready=1;ok()};s.onerror=()=>{s.remove();bad(new Error('The player is missing. Run Video-Obsidian-Setup.cmd once.'))};document.head.append(s)})}
 function halt(){
  const old=player;player=null
  if(old)try{old.destroy()}catch{}
  if(video){video.pause();video.removeAttribute('src');video.load();video=null}
 }
 // While he listens or talks, the stream is much softer
 function duck(){if(video){const v=wanted*(record||playing?.12:1);if(Math.abs(video.volume-v)>.004)video.volume=v}
  if(tape){const v=record||playing?.12:1;if(Math.abs(tape.volume-v)>.004)tape.volume=v}}
 async function live(data){
  halt();ids.stream=data.id;page=data.url
  const el=wins.stream,body=frame('stream','LIVE · @'+data.creator);el.hidden=false;el.className='holo stream loading';size('stream','normal')
  const dock=document.createElement('div');dock.className='dock';body.before(dock);who=data.user||'';docks()
  const stage=add(body,'div');stage.className='stage'
  const me=video=add(stage,'video');video.playsInline=true;video.autoplay=true
  const note=add(stage,'div');note.className='liveNote';note.setAttribute('role','status');note.textContent='Connecting…'
  const side=add(body,'aside');side.className='chatSide';const top=add(side,'div');top.className='chatTop';add(top,'label','Live chat');add(top,'span','Connecting…').className='chatState'
  const badge=add(side,'div','Chat feed unavailable');badge.className='chatBadge';badge.hidden=true
  const lines=add(side,'div');lines.className='chatLines';lines.tabIndex=0;lines.setAttribute('aria-label','Live chat')
  const bar=add(el,'div');bar.className='liveBar';add(bar,'em','LIVE');add(bar,'span',data.title)
  const mute=button(bar,'🔊','Mute',()=>{me.muted=!me.muted;note.textContent='';if(me.paused)me.play().catch(()=>{})})
  const slide=add(bar,'input');slide.type='range';slide.min=0;slide.max=100;slide.value=wanted*100;slide.setAttribute('aria-label','Volume of the stream')
  slide.oninput=()=>{wanted=slide.value/100;me.muted=false;duck()}
  me.onvolumechange=()=>{mute.textContent=me.muted?'🔇':'🔊';mute.setAttribute('aria-label',me.muted?'Sound on':'Mute')}
  me.onplaying=()=>{el.classList.remove('loading');clearTimeout(guard);if(!me.muted)note.textContent=''}
  duck()
  let retried=false,guard=0
  // First the same source once more, then Maya looks for another one
  const lost=why=>{
   if(video!==me)return
   clearTimeout(guard);halt2();el.classList.add('loading')
   if(!retried&&me.currentTime>5){retried=true;note.textContent='Connection lost. Trying again…';setTimeout(()=>run(),1200);return}
   note.textContent='That did not work. Trying another way…';send('streamFailed',{id:data.id,why:String(why||'unknown')})
  }
  source=next=>{
   if(video!==me||next.id!==data.id)return
   if(next.kind){data.kind=next.kind;retried=false;run();return}
   el.classList.remove('loading');note.textContent='The live has ended, or TikTok does not send the video now. '
   button(note,'Try again','Look for this live again',()=>send('question','Open '+page))
  }
  const halt2=()=>{const old=player;player=null;if(old)try{old.destroy()}catch{}}
  const begin=()=>me.play().catch(e=>{
   if(e.name!=='NotAllowedError'||video!==me)return
   // Without a click on the page, the browser only plays without sound
   me.muted=true;note.textContent='Press the speaker once for sound.';me.play().catch(()=>{})
  })
  const start=async()=>{
   const flv=data.kind==='flv',root='/stream/'+data.id+'/'
   await script(flv?'/vendor/mpegts.js':'/vendor/hls.min.js')
   if(video!==me)return
   if(flv){
    player=mpegts.createPlayer({type:'flv',isLive:true,url:location.origin+root+'live.flv'},{enableWorker:false,liveBufferLatencyChasing:true,autoCleanupSourceBuffer:true})
    player.on(mpegts.Events.ERROR,(type,detail,info)=>lost('mpegts '+detail+' '+(info?.code??'')+' '+(info?.msg||'')));player.on(mpegts.Events.LOADING_COMPLETE,()=>lost('flv ended'));player.attachMediaElement(me);player.load()
   }else{
    if(!Hls.isSupported())throw new Error('This browser cannot play the stream.')
    player=new Hls({enableWorker:false,liveSyncDurationCount:3,backBufferLength:20});let healed=0
    player.on(Hls.Events.ERROR,(_,e)=>{if(!e.fatal)return;if(e.type===Hls.ErrorTypes.MEDIA_ERROR&&healed++<2)return player?.recoverMediaError();lost('hls '+e.details+' '+(e.response?.code??''))})
    player.on(Hls.Events.MANIFEST_PARSED,begin);player.loadSource(root+'index.m3u8');player.attachMedia(me);return
   }
   begin()
  }
  const run=async()=>{
   clearTimeout(guard);guard=setTimeout(()=>{if(video===me&&!(me.readyState>2&&me.currentTime>0))lost('no picture in 15 seconds')},15000)
   try{await start()}catch(e){lost(e.message)}
  }
  run()
 }
 setInterval(duck,60)
 document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement)for(const w in wins)if(sizes[w]==='fullscreen')size(w,'normal')})
 return {show,size,saved,source:data=>source(data),creators,chat,close,duck,get sizes(){return {...sizes}},get volume(){return video?.volume},get stream(){return !!video},get tape(){return tape}}
})()
// ---- Which part works ----
// Bookkeeping behind the living core below: every signal of Maya passes here first, and each part stays warm while it works.
// The small canvas under the core shows real sound: the microphone while he listens, his own voice while he speaks.
const canvas=$('#pulse'),ctx=canvas.getContext('2d'),tau=2*Math.PI
const orb=(()=>{
 // name, chatbots that belong to it, tools that belong to it
 const PARTS=[
  ['Memory',[],/^(?:remember|save_memory|suggest_memory|forget|recall|day_agent|switch_brain|which_brain)/],
  ['Vision',['vision'],/^(?:inspect_view|analyze_media|ask_about_last|stop_media|\w*webcam|what_am_i|keep_watching|gesture_mouse|gods_eye)/],
  ['Tasks',['gaming','pc'],/^(?:run_program|set_timer|set_reminder|add_reminder|ask_when|list_reminders|cancel_reminder|snooze|game_status|gaming_mode|play_game|which_game|application|system_stats|performance_agent|clipboard|macro|drag_item|build_simulation|modify_simulation|shell|local_time|obs_|start_watching_demo|stop_watching_demo|replay_learned_task|\w*learned_task)/],
  ['Files',['files'],/^(?:files|open_place|make_folder|organize_folder|undo_organize|obsidian_|save_note|change_file|workspace_agent)/],
  ['Voice',[],/^(?:media$|media_|volume|music|now_playing|play_music)/],
  ['Calendar',['calendar'],/^(?:calendar_|briefing)/],
  ['Mail',['mail'],/^(?:mail_|send_telegram)/],
  ['Web',['browser','research'],/^(?:web_search|browser|shop_prices|open_site|firefox|google_|weather|home_weather|show_picture|compare_items|price_card|brief_topic|video_summary|tiktok_|open_source|\w*web_agent|inspect_website|check_domain|osint)/]]
 const sats=PARTS.map(([name,bots,tools])=>({name,bots,tools,until:0,heat:0}))
 let sound=0,past=[],keep=0,debt=0,pulses=[],ripples=[],wait=0
 function mode(){
  if(ws.readyState>1)return 'offline'
  if(ticket)return 'idle'
  if(record)return 'listening'
  if(playing)return 'speaking'
  return state==='Standing by'?'idle':'thinking'
 }
 function fire(name,seconds=1.8){
  const s=sats.find(s=>s.name===name)
  if(s)s.until=Math.max(s.until,performance.now()+seconds*1000)
 }
 function tool(name){const s=sats.find(s=>s.tools.test(name));if(s)fire(s.name)}
 // It only looks, and changes nothing.
 function hear(kind,data){
  if(kind==='log'){
   const m=/^(?:Executing|Direct|Allowed by your setting|Local analysis) · (\w+)/.exec(data)
   if(m)tool(m[1]);else if(/^Task · /.test(data))fire('Tasks',3);else if(/^Web agent · /.test(data))fire('Web',4)
  }else if(kind==='look'&&data)fire('Vision',2.5)
  else if(kind==='visualizer'&&data?.mode==='media'&&data.loading){fire('Vision',4);if(data.share<.72)fire('Voice',4)}
  else if(kind==='reminder')fire('Tasks',4)
  else if(kind==='memories')fire('Memory')
  else if(kind==='task'&&data)fire('Tasks',2)
  else if(kind==='approval'&&data)tool(data.name)
 }
 const active=(s,ms)=>s.until>ms||s.bots.some(b=>busy.has(b))||s.name==='Voice'&&(record||playing)
 // Called for every picture. Returns the loudness that moves the core.
 function step(dt){
  const ms=performance.now(),which=mode()
  for(const s of sats){const on=active(s,ms);s.heat+=((on?1:0)-s.heat)*(1-Math.exp(-dt*(on?9:2.4)))}
  // Sound rises at once and falls softly
  const heard=which==='listening'||which==='speaking'?Math.min(1,level*1.7):0
  sound+=(heard-sound)*(1-Math.exp(-dt*(heard>sound?28:7)));level*=Math.exp(-dt*3.7)
  keep+=dt;while(keep>.03){keep-=.03;past.unshift(sound);past.length=Math.min(past.length,240)}
  debt=Math.min(3,debt+dt*({thinking:26,speaking:2,listening:2}[which]||0));while(debt>=1){debt--;pulses.push({u:Math.random()*.2,v:.5+Math.random()*.9,y:Math.random()-.5,way:Math.random()<.5?1:-1})}
  for(const p of pulses)p.u+=dt*p.v;pulses=pulses.filter(p=>p.u<1).slice(-90)
  wait+=dt;if(which==='listening'&&wait>.4-.2*sound){wait=0;ripples.push({u:0,power:.15+.85*sound})}
  for(const r of ripples)r.u+=dt*.75;ripples=ripples.filter(r=>r.u<1).slice(-8)
  draw(which);return sound
 }
 function fit(c,g){const d=Math.min(2,devicePixelRatio||1),w=c.clientWidth,h=c.clientHeight;if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h);return [w,h]}
 function draw(which){
  const [w,h]=fit(canvas,ctx);if(!w)return
  const c=noct.color,mid=h/2,back=ctx.createRadialGradient(w/2,mid,0,w/2,mid,w/2)
  back.addColorStop(0,`rgba(${c},${(.07+sound*.12).toFixed(3)})`);back.addColorStop(1,`rgba(${c},0)`);ctx.fillStyle=back;ctx.fillRect(0,0,w,h)
  ctx.fillStyle=`rgb(${c})`
  if(which==='listening'||which==='speaking'||sound>.02){
   // The newest sound is in the middle and runs to both sides
   const n=Math.floor(w/10);for(let i=0;i<n;i++){const z=Math.max(1.5,(past[i]||0)*h*.9);ctx.globalAlpha=(1-i/n)**1.4*.95;for(const x of i?[w/2+i*5,w/2-i*5]:[w/2])ctx.fillRect(x-1.25,mid-z/2,2.5,z)}
  }else for(const p of pulses){ctx.globalAlpha=Math.sin(Math.PI*p.u)*.8;ctx.beginPath();ctx.arc(w/2+p.way*p.u*w*.48,mid+p.y*h*.3*(1-p.u),1.6,0,tau);ctx.fill()}
  for(const r of ripples){ctx.globalAlpha=(1-r.u)**2*.6*r.power;for(const s of [1,-1])ctx.fillRect(w/2+s*r.u*w*.48,mid-h*.2,1,h*.4)}
  ctx.globalAlpha=1
 }
 function history(c){const g=c.getContext('2d'),[w,h]=fit(c,g);if(!w)return;g.fillStyle=`rgb(${noct.color})`;const n=Math.floor(w/3.6);for(let i=0;i<n;i++){const z=Math.max(1.5,(past[i]||0)*h*.92);g.globalAlpha=1-i/n*.85;g.fillRect(w-(i+1)*3.6,h/2-z/2,2,z)}g.globalAlpha=1}
 return {hear,mode,fire,sats,step,history,get sound(){return sound},get pulses(){return pulses.length},get ripples(){return ripples.length}}
})()
// ---- Drop a recording ----
// The file goes to Maya on this same PC, and nowhere else.
const drop=(()=>{
 const el=$('#drop'),what=$('#drop p'),bar=$('#drop .share'),KINDS=/\.(mp4|mkv|mov|webm|mp3|wav|m4a)$/i
 let depth=0,busy=null,timer=0
 const ours=e=>[...(e.dataTransfer?.types||[])].includes('Files')
 function view(kind,text){clearTimeout(timer);el.hidden=!kind;el.className=kind||'';what.textContent=text||'';bar.hidden=kind!=='sending'}
 function sorry(text){view('wrong',text);timer=setTimeout(()=>view(),4200)}
 function take(files){
  const file=files[0]
  if(!file)return view()
  if(busy)return
  if(files.length>1)return sorry('One file at a time, please.')
  if(!KINDS.test(file.name))return sorry('I can watch MP4, MKV, MOV and WebM, and listen to MP3, WAV and M4A.')
  view('sending','Bringing in '+file.name+'…');bar.firstElementChild.style.width='0'
  const ask=busy=new XMLHttpRequest()
  ask.open('POST','/media?name='+encodeURIComponent(file.name));ask.setRequestHeader('X-Jarvis','1')
  ask.upload.onprogress=e=>{if(e.lengthComputable)bar.firstElementChild.style.width=e.loaded/e.total*100+'%';orb.fire('Files',1.5)}
  ask.onload=()=>{busy=null;if(ask.status===200)return view();let text='';try{text=JSON.parse(ask.response).error}catch{}sorry(text||'That did not work. Reload the page and try again.')}
  ask.onerror=()=>{busy=null;sorry('The file did not arrive. Is Maya still running?')}
  ask.onabort=()=>{busy=null;view()}
  ask.send(file)
 }
 addEventListener('dragenter',e=>{if(!ours(e))return;e.preventDefault();depth++;if(!busy)view('ready','Drop your video or call here')})
 addEventListener('dragover',e=>{if(!ours(e))return;e.preventDefault();e.dataTransfer.dropEffect=busy?'none':'copy'})
 addEventListener('dragleave',e=>{if(!ours(e))return;depth=Math.max(0,depth-1);if(!depth&&!busy)view()})
 // Also next to the orb, because otherwise the browser would leave this page and open the file
 addEventListener('drop',e=>{if(!ours(e))return;e.preventDefault();depth=0;take([...e.dataTransfer.files])})
 $('#drop button').onclick=()=>busy?busy.abort():view()
 $('#pick').onclick=()=>$('#file').click()
 $('#file').onchange=e=>{take([...e.target.files]);e.target.value=''}
 return {take,view}
})()
const panel=$('#manager'),contents=$('#contents')
let catalog=[],mode=''
function renderPlugins(){
 const previous=contents.scrollTop
 contents.replaceChildren()
 add(contents,'button','← Tool armory').onclick=openArmory
 add(contents,'h3','Chatbot team')
 for(const bot of team){
  const row=add(contents,'div');row.className='card bot'
  const info=add(row,'div')
  add(info,'strong',bot.name)
  add(info,'p',bot.job)
  add(info,'small',bot.id==='jarvis'?'Hands out the work':'Tools: '+bot.tools.map(t=>t.replaceAll('_',' ')).join(', '))
  if(bot.id==='jarvis')continue
  if(bot.id==='gaming'){
   const auto=add(info,'button','Gaming mode when a game starts · '+(autoGaming?'On':'Off'))
   auto.setAttribute('aria-label','Automatic gaming mode')
   auto.onclick=()=>send('autoGaming',!autoGaming)
  }
  const btn=add(row,'button',bot.enabled?'On':'Off')
  btn.className=bot.enabled?'on':''
  btn.setAttribute('aria-label',bot.name+' chatbot')
  btn.setAttribute('aria-pressed',String(bot.enabled))
  btn.onclick=()=>send('teamSet',{id:bot.id,enabled:!bot.enabled})
 }
 for(const agent of [true,false]){
  add(contents,'h3',agent?'Local agents':'Tool permissions')
  for(const tool of catalog.filter(t=>t.name.endsWith('_agent')===agent)){
   const row=add(contents,'div');row.className='card'
   const info=add(row,'div')
   add(info,'strong',tool.name.replaceAll('_',' '))
   add(info,'small',tool.risk!=='high'?'DIRECT':tool.auto?'RUNS WITHOUT ASKING':'ASKS FIRST')
   add(info,'p',tool.description)
   if(agent){
    const run=add(info,'button','Run analysis')
    run.disabled=!tool.enabled
    run.onclick=()=>{panel.close();send('question','run '+tool.name.replaceAll('_',' '))}
   }
   if(tool.auto!==null&&tool.auto!==undefined){
    const ask=add(info,'button',tool.auto?'Ask me first':'Stop asking me')
    ask.setAttribute('aria-label',tool.name+(tool.auto?' ask first':' stop asking'))
    ask.disabled=!tool.enabled
    ask.onclick=()=>send('autoSet',{name:tool.name,auto:!tool.auto})
   }
   const btn=add(row,'button',tool.enabled?'On':'Off')
   btn.className=tool.enabled?'on':''
   btn.setAttribute('aria-label',tool.name)
   btn.setAttribute('aria-pressed',String(tool.enabled))
   btn.onclick=()=>send('catalogSet',{name:tool.name,enabled:!tool.enabled})
  }
 }
 contents.scrollTop=previous
}
function renderLogs(data){
 contents.replaceChildren()
 logControls()
 $('#panelNote').textContent='Latest 500 activity events. Open Conversations for commands, replies and tool details.'
 for(const [stamp,name,status,ms] of data){
  const row=add(contents,'div');row.className='entry'
  add(row,'small',stamp.slice(5,19).replace('T',' '))
  add(row,'strong',name)
  add(row,'span',status)
  add(row,'small',ms===null?'':ms+' ms')
 }
 if(!data.length)add(contents,'p','No recorded events yet.')
}
// ---- What each hand sign does ----
function openSigns(data){
 mode='signs';$('#panelTitle').textContent='Hand signs'
 $('#panelNote').textContent='Choose what each sign in front of the webcam does, and how long you hold it. Changes count at once. A sentence of your own works as if you typed it, for example “pause the music”.'
 contents.replaceChildren();if(!panel.open)panel.showModal();data?renderSigns(data):send('signsGet')
}
function renderSigns(data){
 const icons={palm:'✋',thumb:'👍',peace:'✌️',fist:'✊',point:'☝️',three:'3️⃣'},say=x=>send('signsSet',x)
 // What the user is typing stays, when the answer to another change comes in
 const held=document.activeElement?.dataset?.sign,draft=document.activeElement?.tagName==='INPUT'&&document.activeElement.type==='text'?document.activeElement.value:null
 contents.replaceChildren()
 if(!data.hands)add(contents,'p','The hand tracker is not installed yet. Close Maya and run Webcam-Setup.cmd once.')
 for(const r of data.rows){
  const row=add(contents,'div');row.className='card sign';row.classList.toggle('idle',r.action==='off')
  const icon=add(row,'span',icons[r.sign]||'');icon.className='signIcon';icon.setAttribute('aria-hidden','true')
  const info=add(row,'div');add(info,'strong',r.name)
  const pick=add(info,'select');pick.setAttribute('aria-label',r.name+' does');for(const a of data.actions){const o=add(pick,'option',a.name);o.value=a.id}pick.value=r.action
  const own=add(info,'input');own.type='text';own.maxLength=200;own.placeholder='For example: pause the music';own.value=r.text;own.hidden=r.action!=='say';own.dataset.sign=r.sign;own.setAttribute('aria-label',r.name+' says')
  const wrong=add(info,'p',data.sign===r.sign?data.wrong||'':'');wrong.className='wrong';wrong.setAttribute('role','alert')
  const time=add(row,'label'),shown=add(time,'span',r.hold.toFixed(1)+' s'),slide=add(time,'input');time.className='signTime';slide.type='range';slide.min=.3;slide.max=5;slide.step=.1;slide.value=r.hold;slide.setAttribute('aria-label',r.name+' seconds to hold');time.hidden=r.action==='off'
  slide.oninput=()=>shown.textContent=(+slide.value).toFixed(1)+' s';slide.onchange=()=>say({sign:r.sign,hold:+slide.value})
  pick.onchange=()=>{if(pick.value==='say'){own.hidden=time.hidden=false;own.focus()}else say({sign:r.sign,action:pick.value})}
  own.onchange=()=>{if(own.value.trim())say({sign:r.sign,action:'say',text:own.value.trim()})};own.onkeydown=e=>{if(e.key==='Enter')own.blur()}
  if(held===r.sign&&draft!==null&&draft!==r.text&&!data.wrong){own.hidden=false;own.value=draft}
 }
 const end=add(contents,'div');end.className='card sign';const text=add(end,'div');add(text,'strong','Pause between two signs');const time=add(end,'label'),shown=add(time,'span',data.rest.toFixed(1)+' s'),slide=add(time,'input');time.className='signTime'
 slide.type='range';slide.min=.5;slide.max=10;slide.step=.5;slide.value=data.rest;slide.setAttribute('aria-label','Seconds between two signs');slide.oninput=()=>shown.textContent=(+slide.value).toFixed(1)+' s';slide.onchange=()=>say({rest:+slide.value})
 const back=add(contents,'button','Back to how it was at first');back.onclick=()=>send('signsReset',true)
 add(contents,'p','A sign never buys, sends, deletes or goes live. In a game only the palm, the thumb, the peace sign, pointing and three fingers count, and only with OBS open.')
}
$('#signsBtn').onclick=()=>openSigns()
// ---- Tool armory: one card for each app ----
let armory=null,armoryTimer=0,armoryWanted=''
// Plain drawings of our own, 24 by 24
const GLYPHS={studio:['#58a6ff','M12 3l8 4.500v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9'],calendar:['#4b8dff','M5 6h14v13H5zM5 10h14M9 4v4M15 4v4M9 14h2M13 14h2'],mail:['#ff6b5e','M4 6h16v12H4zM4 7l8 6 8-6'],telegram:['#35b6f2','M21 4L3 11l6 2 2 6 3-4 4 3zM9 13l8-6'],spotify:['#3ddc84','M9 18V6l10-2v12M9 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0zM19 16a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0z'],
 obsidian:['#a78bfa','M6 3h10l3 3v15H6zM9 9h7M9 13h7M9 17h4'],obs:['#c3cad6','M12 12m-8 0a8 8 0 1 0 16 0 8 8 0 1 0-16 0M12 12m-3 0a3 3 0 1 0 6 0 3 3 0 1 0-6 0'],web_agent:['#ffb800','M4 5h16v14H4zM4 9h16M10 12l6 3-3 1-1 2z'],search:['#5eead4','M10.5 10.5m-6 0a6 6 0 1 0 12 0 6 6 0 1 0-12 0M15 15l5 5'],
 firefox:['#ff9f43','M12 12m-8 0a8 8 0 1 0 16 0 8 8 0 1 0-16 0M4 12h16M12 4c5 5 5 11 0 16M12 4c-5 5-5 11 0 16'],tiktok:['#ff5c8a','M4 8h16v9H4zM8 4l4 4 4-4M10 10.5v4l4-2z'],youtube:['#ff5a4d','M3 6h18v12H3zM10 9v6l5-3z'],coach:['#22d3ee','M4 12h2M8 8v8M12 5v14M16 8v8M20 12h-2'],
 vision:['#7dd3fc','M2 12c5-8 15-8 20 0-5 8-15 8-20 0zM12 12m-3 0a3 3 0 1 0 6 0 3 3 0 1 0-6 0'],webcam:['#f0abfc','M3 7h12v10H3zM15 11l6-3v8l-6-3'],godseye:['#60a5fa','M12 12m-5 0a5 5 0 1 0 10 0 5 5 0 1 0-10 0M3 15c-2 4 6 3 11-1S23 5 20 6'],inspector:['#a3e635','M12 3l7 3v6c0 5-4 8-7 9-3-1-7-4-7-9V6zM9 12l2 2 4-4'],
 teach:['#fbbf24','M12 4L2 9l10 5 10-5zM6 11v5c3 3 9 3 12 0v-5'],files:['#fcd34d','M3 6h6l2 2h10v11H3z'],windows:['#38bdf8','M4 5h7v6H4zM13 5h7v6h-7zM4 13h7v6H4zM13 13h7v6h-7z'],games:['#34d399','M7 8h10c4 0 5 9 2 9-2 0-2-3-4-3H9c-2 0-2 3-4 3-3 0-2-9 2-9zM8 10v3M6.500 11.500h3M16 11.500h.01'],
 reminders:['#fb923c','M12 13m-7 0a7 7 0 1 0 14 0 7 7 0 1 0-14 0M12 9v4l3 2M5 4L3 6M19 4l2 2'],weather:['#93c5fd','M7 18h10a4 4 0 0 0 0-8 6 6 0 0 0-11-1 4.500 4.500 0 0 0 1 9z'],phone:['#d4d4d8','M7 3h10v18H7zM11 18h2']}
function glyph(id){
 const [color,path]=GLYPHS[id]||['#ffb800','M5 5h14v14H5z'],box=document.createElement('span'),ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path')
 box.className='toolIcon';box.style.setProperty('--tint',color);box.setAttribute('aria-hidden','true');svg.setAttribute('viewBox','0 0 24 24');p.setAttribute('d',path);svg.append(p);box.append(svg);return box
}
function openArmory(){
 mode='armory';panel.classList.add('armory')
 const title=$('#panelTitle');title.textContent='Tool armory ';add(title,'span','').id='armoryCount'
 $('#panelNote').textContent='Everything Maya can reach — connect an app and it uses it mid-conversation.';$('#closePanel').textContent='✕ close'
 contents.replaceChildren();armoryWanted=''
 const form=add(contents,'div');form.className='toolSearch';form.setAttribute('role','search')
 const field=add(form,'input'),go=add(form,'button','search');field.type='search';field.placeholder='Search for new tools...';field.setAttribute('aria-label','Search for new tools');go.type='button'
 const look=()=>{armoryWanted=field.value.trim().toLowerCase();renderArmory()}
 field.oninput=look;field.onkeydown=e=>{if(e.key==='Enter')look()};go.onclick=()=>{look();field.focus()}
 add(contents,'label','CONNECT DIRECTLY').className='toolLabel'
 const grid=add(contents,'div');grid.className='toolGrid';grid.id='toolGrid'
 const more=add(contents,'button','Permissions and chatbots');more.className='toolMore';more.title='Switch single tools and chatbots, and choose what runs without asking';more.onclick=()=>openPanel('plugins')
 if(!panel.open)panel.showModal()
 contents.scrollTop=0;renderArmory();send('armoryGet');clearInterval(armoryTimer)
 // OBS, Telegram and a Google login can change while the panel is open
 armoryTimer=setInterval(()=>panel.open&&mode==='armory'?send('armoryGet'):clearInterval(armoryTimer),4000)
}
function renderArmory(){
 const grid=$('#toolGrid');if(!grid||!armory)return
 $('#armoryCount').textContent=armory.connected+' connected'
 const words=armoryWanted.split(/\s+/).filter(Boolean),rows=armory.rows.filter(r=>words.every(w=>(r.name+' '+r.text+' '+r.words).toLowerCase().includes(w)))
 const focus=document.activeElement?.dataset?.tool;grid.replaceChildren()
 for(const r of rows){
  const card=add(grid,'div');card.className='tool '+r.state;card.dataset.id=r.id;card.append(glyph(r.id))
  const info=add(card,'div');add(info,'strong',r.name);add(info,'p',r.text)
  const btn=add(card,'button',{on:'✓ connected',paused:'paused',again:'re-connect',off:'+'}[r.state]);btn.type='button';btn.dataset.tool=r.id;btn.className='pill'
  const does={on:'Pause ',paused:'Go on with ',again:'Re-connect ',off:'Connect '}[r.state]+r.name;btn.title=does;btn.setAttribute('aria-label',does)
  btn.onclick=()=>{
   btn.disabled=true;hints[r.id]=''
   if(r.state==='on'||r.state==='paused')send('armorySet',{id:r.id,on:r.state==='paused'})
   else if(r.id==='phone'){panel.close();$('#phoneBtn').click()}
   else send('armoryConnect',r.id)
  }
  if(hints[r.id]&&r.state!=='on'){const p=add(card,'p',hints[r.id]);p.className='toolHint';p.setAttribute('role','status')}
 }
 if(!rows.length)add(grid,'p','No tool matches “'+armoryWanted+'”. Maya can only connect what is on this list.').className='toolNone'
 if(focus)grid.querySelector('[data-tool="'+focus+'"]')?.focus({preventScroll:true})
}
const hints={}
panel.addEventListener('close',()=>{panel.classList.remove('armory');$('#closePanel').textContent='Close';clearInterval(armoryTimer)})
function openPanel(type){
 panel.classList.remove('armory');$('#closePanel').textContent='Close'
 mode=type
 const logs=type==='logs'
 $('#panelTitle').textContent=logs?'Activity history':'Permissions and chatbots'
 $('#panelNote').textContent=logs?'Latest 500 local events. Times include approval waits. No messages, URLs or tool arguments are saved here.':'Changes are saved on this PC. Turning a tool off prevents new calls. Turning a chatbot off stops the others from asking it. All of them share one local Ollama model.'
 contents.replaceChildren()
 if(!panel.open)panel.showModal()
 if(logs){journalTab='events';send('events')}else renderPlugins()
 contents.scrollTop=0
}
$('#pluginsBtn').onclick=openArmory
let planned=[]
const left=s=>{s=Math.max(0,Math.ceil(s));const h=Math.floor(s/3600),m=Math.floor(s%3600/60),p=n=>String(n).padStart(2,'0');return (h?h+':'+p(m):m)+':'+p(s%60)}
function countdown(){
 $('#timers').textContent=planned.filter(r=>r.kind==='timer').slice(0,3).map(r=>'⏱ '+(r.text||'Timer')+' '+left(r.due-Date.now()/1000)).join('   ')
}
setInterval(countdown,500)
function renderReminders(){
 contents.replaceChildren()
 if(!planned.length)add(contents,'p','Nothing planned. Say “Remind me at 6 to call Mom” or “Set a timer for 10 minutes”.')
 for(const r of planned){
  const row=add(contents,'div');row.className='card'
  const info=add(row,'div'),at=new Date(r.due*1000)
  add(info,'p',r.kind==='timer'?(r.text||'Timer'):r.kind==='alarm'?'Alarm':r.kind==='briefing'?'Morning briefing':r.text)
  const often=r.repeat==null?'':r.repeat==='daily'?' · every day':r.repeat==='weekdays'?' · every weekday':' · every week'
  add(info,'small',at.toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long'})+' '+at.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'})+often)
  const button=add(row,'button','Cancel');button.setAttribute('aria-label','Cancel '+(r.text||r.kind))
  button.onclick=()=>send('reminderDelete',r.id)
 }
}
$('#remindersBtn').onclick=()=>{
 mode='reminders'
 $('#panelTitle').textContent='Reminders'
 $('#panelNote').textContent='Timers, alarms and reminders on this PC. They need Maya to be running and the PC awake. Missed ones are read out when she starts again.'
 renderReminders();panel.showModal();send('reminderGet')
}
const opened=new Set()
function cover(row,p,key){
 const b=document.createElement('button'),set=()=>{const open=opened.has(key);p.classList.toggle('masked',!open);b.textContent=open?'Hide':'Open';b.setAttribute('aria-pressed',open)}
 b.type='button';b.className='peek';b.onclick=()=>{opened.has(key)?opened.delete(key):opened.add(key);set()};set();row.children[0].after(b)
}
function renderMemory({on,items,learned=[]}){
 contents.replaceChildren()
 const bar=add(contents,'div');bar.className='logcontrols'
 const use=add(bar,'button',on?'Memory · On':'Memory · Off')
 use.className=on?'on':'';use.setAttribute('aria-pressed',String(on));use.onclick=()=>send('memorySet',!on)
 if(items.length||learned.length){
  const wipe=add(bar,'button','Forget everything')
  wipe.onclick=()=>{if(confirm('Delete everything Maya remembers? This cannot be undone.'))send('memoryClear',true)}
 }
 if(!items.length&&!learned.length)add(contents,'p','Nothing yet. Say “Remember that my favourite truck is a Scania”, or “Open my notes folder”.')
 for(const item of [...items].reverse()){
  const row=add(contents,'div');row.className='card'
  const info=add(row,'div'),text=add(info,'p',item.text);add(info,'small',item.stamp.slice(0,10));cover(row,text,'m'+item.id)
  const button=add(row,'button','Delete');button.setAttribute('aria-label','Delete '+item.text)
  button.onclick=()=>send('memoryDelete',item.id)
 }
 for(const [category,title] of [['preferences','How you like it'],['rules','Which files go where'],['workflows','Your own commands'],['folders','Folders she knows'],['files','Files she knows']]){
  const part=learned.filter(r=>r.category===category).reverse()
  if(!part.length)continue
  add(contents,'h3',title)
  for(const r of part){
   const row=add(contents,'div');row.className='card'
   const info=add(row,'div'),text=add(info,'p',category==='preferences'?r.value:r.key+(r.value?' · '+r.value.replaceAll(' | ',', then '):''));add(info,'small',r.saved.slice(0,10));cover(row,text,category+r.key)
   const button=add(row,'button','Delete');button.setAttribute('aria-label','Delete '+r.key)
   button.onclick=()=>send('learnedDelete',{category:r.category,key:r.key})
  }
 }
}
$('#memoryBtn').onclick=()=>{
 mode='memory'
 $('#panelTitle').textContent='Memory'
 $('#panelNote').textContent='What you asked Maya to remember is encrypted for this Windows user. The folders, files and preferences she learned are in jarvis_memory.json, as plain text. Both stay on this PC. Off keeps the list but stops using it.'
 contents.replaceChildren();panel.showModal();send('memoryGet')
}
function renderPhone(data){
 contents.replaceChildren()
 const bar=add(contents,'div');bar.className='logcontrols'
 if(!data.setup){add(contents,'p','Run Phone-Setup.cmd in the setup folder once. Then start Maya again and come back here.');return}
 const use=add(bar,'button',data.on?'Phone access · On':'Phone access · Off')
 use.className=data.on?'on':'';use.setAttribute('aria-pressed',String(data.on));use.onclick=()=>send('phoneSet',!data.on)
 if(data.on){const pair=add(bar,'button','Pair a phone');pair.onclick=()=>send('phonePair')}
 if(data.code){
  const box=add(contents,'div');box.className='pair'
  if(data.picture){const img=add(box,'img');img.alt='Code for the phone camera';img.src='data:image/png;base64,'+data.picture}
  const info=add(box,'div')
  add(info,'p','Scan this with the phone camera. The phone must use the same Wi-Fi.')
  add(info,'p','Or open '+data.address+' on the phone and type:');add(info,'h3',data.code)
  add(info,'p','The phone warns once that it does not know the certificate. That is expected, because Maya made it on this PC. Its fingerprint starts with '+data.mark.match(/../g).join(':')+'. The code works once, for 5 minutes.')
 }
 add(contents,'h3','Your phones')
 if(!data.phones.length)add(contents,'p','None yet.')
 for(const p of data.phones){
  const row=add(contents,'div');row.className='card'
  const info=add(row,'div');add(info,'p',p.name);add(info,'small','Last used '+new Date(p.seen*1000).toLocaleString('en-GB'))
  const b=add(row,'button','Remove');b.setAttribute('aria-label','Remove '+p.name);b.onclick=()=>send('phoneRemove',p.id)
 }
}
$('#phoneBtn').onclick=()=>{
 mode='phone'
 $('#panelTitle').textContent='Phone'
 $('#panelNote').textContent='Talk to this same Maya from your own phone, only inside your home network and encrypted. Clicking, typing, files, programs and your screen only work at the PC.'
 contents.replaceChildren();panel.showModal();send('phoneGet')
}
$('#logsBtn').onclick=()=>openPanel('logs')
$('#closePanel').onclick=()=>panel.close()
$('#testVoice').onclick=()=>send('testVoice')
$('#gaming').onclick=e=>send('question',e.currentTarget.classList.contains('on')?'turn off gaming mode':'gaming mode')
window.addEventListener('message',event=>{
 if(event.source!==window||event.origin!==location.origin||typeof event.data!=='string')return
 try{
  const reply=JSON.parse(event.data).jarvisLinkReply
  if(!reply)return
  if(reply.state==='ready'){
   log('Firefox results helper connected')
   if(reply.site){
    $('#siteHelp').textContent='Firefox helper ready'
    $('#siteHelp').classList.add('on')
    log('Tab control ready. Click Maya Tab Control on the website to connect.')
   }
  }
  send('resultReply',reply)
 }catch{}
})
ws.addEventListener('open',()=>window.postMessage('jarvisLinkHello',location.origin))

$('#taskStop').onclick=()=>send('taskStop')
$('#fish').onclick=e=>{
 const b=e.currentTarget
 if(b.classList.contains('on')){send('fishSet',false);return}
 if(b.dataset.ready!=='true'){
  alert('Run Ryan-Setup.cmd in the setup folder first. It needs no account. Restart Maya afterwards.')
  return
 }
 if(confirm('Send spoken reply text to '+(b.dataset.company||'Fish Audio')+' to turn it into speech? Private answers follow your choice in the setup.'))send('fishSet',true)
}

$('#siteHelp').onclick=()=>{
 mode='help'
 $('#panelTitle').textContent='Firefox tab control'
 $('#panelNote').textContent='Use the same Firefox window for Maya and your website.'
 contents.replaceChildren()
 for(const [title,body] of [
  ['1. Load the helper','In Firefox, open about:debugging#/runtime/this-firefox. Remove the old Jarvis Google Results helper. Choose Load Temporary Add-on and select jarvis/firefox-helper/manifest.json in the installed folder. Repeat after a Firefox restart.'],
  ['2. Connect the website','Refresh this HUD. On the HTTPS site, open Firefox Extensions and click Maya Tab Control. Allow that site if prompted. ON means connected. Click again to disconnect. Right-click the button to allow all sites, so pages connect by themselves.'],
  ['3. Speak or type','Try List the menu, Click Shop, Open the clothing category, List products, Click the second product, Find the cheapest product, Scroll down or Go back.'],
  ['4. Search safely','On Google, say Search for red shoes, Click Wikipedia, or Type red shoes and then Search. Your open Google tab is reused and does not need connecting. On other sites, say Click the search bar and type Nike. Review the text and submit it yourself. Use Logs to diagnose missing or duplicate controls.']
 ]){
  add(contents,'h3',title);add(contents,'p',body)
 }
 panel.showModal()
 contents.scrollTop=0
}

let saveTurns=true,journalRows=[],journalTab='events'
function logControls(){
 const area=add(contents,'div')
 area.className='logcontrols'
 for(const [type,title] of [['events','Activity'],['turns','Conversations']]){
  const button=add(area,'button',title)
  button.classList.toggle('on',type===journalTab)
  button.onclick=()=>{
   journalTab=type
   if(type==='turns')send('journalGet')
   else send('events')
  }
 }
 const toggle=add(area,'button',saveTurns?'Recording text · On':'Recording text · Off')
 toggle.id='saveTurns'
 toggle.onclick=()=>{journalTab='turns';send('journalSet',!saveTurns)}
}
function renderTurns(rows){
 journalRows=rows
 contents.replaceChildren()
 logControls()
 $('#panelNote').textContent='Last 100 commands and replies, encrypted for this Windows user. No microphone audio. Turning off stops new entries.'
 const tools=add(contents,'div')
 tools.className='logcontrols'
 const filter=add(tools,'input')
 filter.type='search'
 filter.placeholder='Search words, tools or failures'
 filter.setAttribute('aria-label','Search conversations')
 const clear=add(tools,'button','Clear conversations')
 clear.onclick=()=>{if(confirm('Delete all saved conversation entries? Activity metadata and the current chat will remain.'))send('journalClear',true)}
 const list=add(contents,'div')
 function refresh(){
  list.replaceChildren()
  const q=filter.value.trim().toLowerCase()
  for(const item of journalRows){
   if(![item.command,item.reply,item.source,item.status,...item.trace].join(' ').toLowerCase().includes(q))continue
   const wrap=add(list,'details')
   wrap.className='turnRecord'
   const summary=add(wrap,'summary')
   add(summary,'small',item.stamp.slice(5,19).replace('T',' ')+' · '+item.source+' · '+item.status+' · '+item.ms+' ms')
   add(summary,'div',item.command)
   add(wrap,'p',item.reply||'No reply recorded.')
   for(const line of item.trace)add(wrap,'code',line)
  }
  if(!list.children.length)add(list,'p',q?'No matches.':'No conversations recorded yet.')
 }
 filter.oninput=refresh
 refresh()
 contents.scrollTop=0
}
/* Chakra Petch, Copyright 2018 The Chakra Petch Project Authors, SIL Open Font License 1.1 (font/OFL.txt next to the sources) */
for(const [weight,unicodeRange,data] of [[400, "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215", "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"], [400, "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C4,U+2113", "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"], [500, "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215", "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"], [500, "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C4,U+2113", "d09GMgABAAAAACNEAA4AAAAAXBwAACLrAAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAGoJqG6QEHIEOBmAAhwARCArdDMxrC4R+AAE2AiQDiXgEIAWEJgeVHhuEUCfGsRZxOwBUyV0bZiNq2DjAPHtZoyglbC7B//9/Tk7GkKHCNq3qh5ggameGKlTGdKrDrtNh4zopJFro27gdDkQ2ng6vopdLU21Ti0jTJF4iOVILf6kBRaFNHAQ1OknGNEQ96B+71v3v0g8v7i48oXPe4ZpRh22FW6glxZ9Bj/80z3eocIXPEsx7xS8keamlwT3vGA2NJCbP/zcO/ve582DF5yh/Au0nOEOsEFYn5+f5bf65jxQTdVFYMUWHgIUKzqECIq2iDx6KUdjL0rmKv7U616XofqzBvyp18St1FfBEf9De7gc8gwM5oMuaAMM45Ryav/+7pgV57RAO6Ce5n4McDZCEmaquna4csCMP5IDUhN6bsmt/kH7w6QESskyn0Wx+3RHjJEgB/AfAwLbd73s4gec49TN2VUIbXZCpaQY0pAlh7yzH2H5bxIF5hlSfmQbqBKxv7a16dkPVMwdoT4aEJLAf0jv9eQMEWkbfO+PuXrfXw7e2w8pYl4mK+REuguR4kW8o7L6CEqZ0Wu1urJ2TM/FMfMxP1Dt5xOq5JKhWuwKvNhvZkT2xLOfIl491aB8ClA9YHYJzD0jVNy1Q0RbPRd08/P+3rNmpuqRuYg0xSYzhrFJrZNO/e4aaN3lzD2QVcnIgsdm4pLB7EGqVwAiEJRdIYBP7b5pS+82Oe0XuKID/OYDWLAjqaVe6+tMrLpW5shMLDDx6DAWeTbL+nsLOLy2IBBEJYcheCfNbe0rLwJkh1na/a+/sh1QFT1jwhIX27v+Z/G9VgCUAI2DICU4wLKEJgyUqk2DhhAPB8FA4QZw5Q1x5QDyNgIwyDjKBPyRQCCRMFGSSSZAYMRAeASRZMkQoDSImhmSQQeTkEAUtJAcOMSmBlGmANJkOmWk+ZKElkGYtkFYrIKusgqyxHrLRZshWuyDt9kL2OwQ56hTkjLOQ885Dun0PueQS5AobpE8f5Ka7kPvuQx7qhwz6GfKrvyH/+gD55CsUQAMBhYYYgOKOmFC84gVlZMZACU4wUkIThpSocJAgYBi57Uibtsg0wP02NVog8KfMVA7eyID+bzAUdL09QkZjwDNROZ18bL0FMg7yBLg0COXK6hJxIwGFhGwZkiDISxk4dOqQozao4IJaAEF/pMyIXrWxvBvmhgvVje+F4utRFz501q0XQk3wOpSbE51Jrj4kON54OPIFI2QIdAYEhrwDQeEgS5xF7lzz60Vl57aoX7q/hQ8e7JZv+FKmu3e3XnvqvpsuO9sGA1uhisMllNGoMZF6b3eQa11hsw3OtY9OZZnFFgpPYGdcsx1qf4/3SIIeZhA4GXMkuw2hr3qvYf3tXNxfbQY+JzR4onviRyhNfV7vU+h7WV0236S11JhYN9SrqwjTjicDRxIDw0BAg7jKSiu0CiKq59NVKSQRmNZG4vFK5nG2ikzh+AURNQqWr9zxWHmbKzdIz8bIn3nL/4xHU3pVSgL8eV0/M2g+qlmXfAc75Vd0t97AmS7mDGlbt0pelk9mjOOgcVYBiunUU1WnxEdUpip+p0eDnAxS5S0FArsVPtG18Fy2K5jADgtjK6Px3OtCppLBbfaa9LG9Hv2b46z9vb10/aMH7RbxRkR3b663rTXX9Sdbf6xmr6yFkj0cNEukMOIawezUVkvCX2H/qLkZ5PbcJq8KkDdo+EgdPSlmXQawJWo5kgxX5v9GTcua9KDRNrYOb00A6nL9M5Fh/HYLeXXCyzHVPhJXJr4+7/jwFNtgRZKictCSWB5Jjjokmlr9LNOUezY7TdIqpOVaeiKNlUafzLNncK6b0moHds8kAJrZYWZ9Jmmn5UIh96PGwbSqdZbwDUCYC6B5fc3TYLXmNnhp9dhcGqAyMmzSstpapagUUOpWT0iAvvu8Va3tnLEcrbKIGvl4txSt8tp1yULm+QJDDyx6SAC0UT3awKz4ElO21DFAHaus6jtZTdWhoQOoP6q4o/5Ehg83Qj/QYIgZDfa1qe1NLwHQWp3WolpTVehUHjE7k4n3BmZ3DhhTPI2qxor00vetE+Yn/PzU/LSuN1cGsKYNYU0bw7TjWW4iS9Xq66hPNGDCEEB75pSWpkxZMzDTWmB5ZfmtegcsMGlZrZ9e7yXqmy6AgorBjZcxJggUJBhbFC6eBIlEMsjpGRQrV8miRoNp5lik2UqrrbHZFru02WOvw07pcsUNf1669Q3CJkehNrH4DJ0BcttTKpCB2F4phATgApvbM0BC+UMpK+uRAJk8TCxggRTIf+sVJJKHfMY/jx535BFmvDIyozI6Y9Agge0pMAs6vCQ/v0L7huj/NRwYOqw9x4DlETJoS6uECy/Q3x2Rhd58ckm/NS9q3Dhv+47PeZOitxePGR2TrXm6OehO3RyZA3QsUdimFCVRF+7oBpc0nCa9EPH9nnicewdJMwAV2txGxXnlAgkI5/M1C8uFZHmZ53/qswo5hekjZ8mzjXaCyg/3guWeHi2+K0MwewreGzwm9q45rmFOKqO2CACD4qhrN2LgDPPWUc67YBxrEya4NB+WK/r4uOmWEHfcFbY5TCQCjou/8xWhNz4Q7w9Ssr+thfH7UU5OF4qcLhHRrwmc5HRBwADDExJkKHPOljVyFZxxxhVXXOV6NcjldDDFvAhwxRUmbrjjARWPMzSYcTOINByS0GId5dROyC4gy2m9kMCgONKpK0iuNldSXNOHtGrIkCFDdbSMQPfblRS/+xt97TjhBAOnmvNESbZ7781l5x6PUmlvNsm20SGvHWnPM6rcF928hzf2aZJPH7DK5pY8Pc3n9uP8VneL8y0tm9g9XhptWyEWcOIqXjFukGx7xYkeN6a5hmaFTfiEcG/jtY9LeZww73TXZSvM7aMjenPvUm3deHO7RgfyizR3n4rHV2b03pwmh6zb2KMa474fDYAtz2ijsuNwZt7BNcUQuBPg5Facj7Omczt7cyUfr4z4tiCECYuTNIwVo3HfEPx8vAyZAknJBG+5Qr8JIIwox7+zmkCNBqkbTzrSnuoKwQUXEAg3EAgMEmQoUHGFBh0aNOjQoUMf2wP6/nTccYKBMwznKe+zLMbyZUIDgwQZMhSo0KBBg44TDJxxxgXXjtuvgtbLlBC3eHT5mP90191lvjD6nZ3lCx64FLYHvw66kzrl9KIq8Db7ugEBdyIYKirkOvrCuSHLZ/bSHxCyPEWe+x25JuY1CqhrKhfYqb+GHIaTcMAgn4yfAwZb0I0vqS98C+Y+8s+vHQz4pvw5WbQekJ/LCsxBAgoQJ6gQgdyq/rbjCFEEAyP5akt0lJmb1VmX9hxPf36LAxtXsaWsvLLWxbJ34CASmeRECphVzZorW7Ij98rTrCJWDWuJ1db7xk4ffFMv6mxfhzrZmbrq2evfYdxeQMujybwHj6Uvv+ZjjSb01tXdQGok+vwKrDmyKTM5kUdYelYVa75V1j0sHnZ73YnFF+5If3PM4pPx/7/T2e74/zJxxExy6gihIuy7R4N897uPF9/CN//PT39e28QSjZ/tdV/P6YDoHx6m12dAdok8ilhSm5kehkA8F0hSLpO8szhL05LWbEhHTqcrl3IFYC1q5xVRcQdr/TL/x5ZuOVdruFvHw3pu1vK0kZdNxtphlK3G2G6cnUbbxsduE7Tzs4evTsEOCrRflFMinRDuKLaTIoQ5bpKzYpx3AU+3WD34rOL0Evie0BWprhO55qop7GTuynCT1B0KD6k8pvRIjkF6L+R5LtczRX5X6Dcmv2rwQa23yvyr3ns13qjzzlSfzQzAxRaGBovjBItCB4nbLF6jajHRMZluKfefaq9U+F+lIVWGsXRw+sbnL4bcffleMvsj/vFLXILik4D4JjDBmcTbN0bYzN9eIQ4JckC8ixJ8K9F3kl0y2Q1pbMT6qD2h8ZRWvwI/wf2s2F9K/G26r5p8Ms0Xs4NgSRgwNySYEwzmhQzzQ0Gj45WxGQFB3TEakDWAugS4Bwx+GgwbBTDsezDoDIACoLoQb/4csIze+KLJwmB97f1CwwRvVGDpRjQmNHq+HIsMTTcxT9OJB4wpjGOiywitFRXssFCgJJqm3k/yMenHhQktm0oy4UqPQmo4OjjygmSYdqoJ6SxgVi02ECR927CxQBjs7N7rUDuoyfOodbLKkCbfvi7DaZNk7Uav7fI409PLXWUXjFhl5kNgZNhME3WcN9nxlIDenRinR0tkHAY66xc/BKYHOFqfyw6GdAI/4itEqoNbBRTnmRV4jFWPR4Tq/avge6L+Vaj2uQ6Zo/G4x+g8Q0J8HFZoPP+MgyJ75U7yVIHSZjO0dFsUFutUBYv726R2LJ+dTEHRArA7EhRE2q7NqY8ThFF6WHiw2G0qtGQRA+8ZaAI2vCiSKNR+weo25qYy7I1paVyH1752uoweA55omRCvEQsTLzQ4DLV2tW88zo6uc6pj/i7PWPJ53Ci6LDxzTE7DU5Oht+7PYFzNLFbahYUdfU5avdkV+myhs5l1PTkOP+Fdc5jz9jVQMgPHUgXbc12WpUgqFpVjZ0keQxMuIOknxuI9jPPaQpOiczJLceZxZIyho9wvKC6UHPMEUy+SZBooUbwARxFVzZDPYMlzKFhOIqr2MS2zWB7j1IdRoMtS61AfGw84ot3vZXJ3nUA/R1ESTmYSCPGQWAc6IMXojjyOehEMKhoUXJOaecP3IzA1GnIYFyTS2j6S2FM+txPXjZoBYzKVkSoZF9p+JptnxypeUtrJplSklUcYOx6DmqVJWxKCnQ70YvdljuGMblYYnFs7h0i7FUs0VX5/EGN2awHCtZZlXYSApoF9rvPdgS5jVRhNMFvsak4mOkwwfRVB98PHhhG/Sgm3WJUHOkXFxt4+LlGsKRIVvY5jvlxCdg8IJjZaYc1jAn/BJfAzctDP5d0OdWPCrFG9kHW0QGch7Sc6pdJJ5YqGReHvwwSnIouGruXrTwDeyhAkNwQdXPFGouNh+XUxiZH30UoeSbtjmO54aY0xth/XcsGBWF4sV7nEGVTDc2mzfKulCQoikqKoU9r/uE10thhMfyQnvHFbTgcO+s8mVzVjUJ+72XFFPDdnsLOErC/S7s7wYRWgYR91zP2v8Uk8e3q5o0189LHYcE8ryRSigA0jSXV5qRb16BTahWMEjZnYZaX3hL1vCVpyYpKluPvYy/fwhpKuWB97if3h7LmNqscpe1DgWjj8JPXMxR2vXo1hSZISxYUrn/dfaTHL/c6tirBJ0EPLYmqZ3JL1IuEV++QTJHekFUey3eBMI0yVjdBCkYMHXOOCjKF18DmdQSidRiMCQ/TZiHNfkQ6khCu/UvSdQ9wReOb/ReyykTAZsqj+bgNNElYfR7/4QxyBgWQkCnIzjUM9FrUl9s5nZF6KN52JySciu86EKOqovtndf1uubSF4+TP5mPogPu32k06MSHq0aDtWu4VdbcH3o/+Zlvm8pLrS9bq5KeZ1J2j/5vUSNubBynV/zXVC5Xk2EbllcCA9MJiJJBqVlQkg+dhdW/uk9mZ3k/rrNdLbshnuMLxCK4zZ7bE2yX1W13S+GDnQsacHmqdnedt5L6faA1hJCH/OftlBb1+zTfORkjEBHpbgaXiElYjRxBDw+zvTew5WiUxiFmOabXjTtxmaOg1kd5eHgwl11XjWPzv3tKq8/A3IIdYc51ZcK3hoqOrhrIkhRNnlhervIVIlulFMybq1MxMRMDtbx/5vqY3piQN76jBZCxxYz7E06zHMUZAOqtdPwFiHWJ/3D3g332hcryq3mXJGn9RUbEkNZY4rAvuXjwWvLlfotJxNGgNXVbltydqw7YCxB2RUM6UD2PvyVLUOzjBbuvLe8wTHoMUrd095NKb6Ccue9hOXVLn/TSCsOwjiiUymSPC07bZ5QiIhM0Ye+sW6psuFMPUQBJsgsgzs7qfd87tdCMJeWMgHHlv+hE5lJzIVMdsSp4EvKg4ckzqNMPA2Qh3vmU73g0aTgYd5WHz3+W3WzrlHLhYRRH7+Ou38x0UgXAIv1ygVg7SzRCJ/yRI+O65ePU2jVrUubFWr4K+yu2qq+m45AdKyd/vl+wOJwJ3yne+EhwZJrZQIH3gyEE5Ia2u58CVLUfFGy6pVyK/aZ0sW+HebStikHWz1FjZmZptW2mBruN0YFr76vd5S1i3CaLgMdupPQIR2hidWq+zXrd/Amcpfga+ZpdFQNV27DwbhSQQxRBBrc1Ra5Zl9MjyP+9Q/0w8SjRyj8Wpmckpup1huuRWSk9N9QGEy7VFnrBx4PQD/PyW6OroC8RQjMSwlC7ijAa7F/7qSf03EmZyMj8ruju6Cu/EDx8FbINHANRg+GY3peJh9r/0tT4Th6XbZJ7sn8n2mcAx+I0+n1XYdVBCmdp2sdZ/WcpU8oTAq72HxyvSVclyuPBKyz55PmCDRELMDSt5ny4juU13+Bcm4gUY397SdsCnh07oYwy4R1zrojz8H8k/VRqNDpUwx+PcdsR1Sy847+2guKhVK8qEC/eKB1wMLjAUw5ToeazDsMJnW4I12U309G4cxq3k74+kz9Fl41ryMeR3lXBASnABeAB/JS4IP45A9tNOFRzpwudwux6uMxvUQ31xuYxFLb/vOyuWXS/f+dxyVbnpc8QSHKUPErSVLb1bvfn/yffWGvqU/EiC5jt/Agb25SKzCmaIzXdEUM+6v9LyqvHy9foZEkinZTRBr8UZ7sVBI6Ju6ZSUlCbhaz0KTaXsSPmPK4Tg36Z5v2YwN9ZH4cJ6JIHYtR4RhUMCQM6iwvbedWYeD9k8VWm16fyaMegO5+tyWtWfpFk894PmZmJEDbKnLzSqKUTxUC5G3ccPAuBM2N+rf+JM2T/LP0eqWKGtLSuNxiNAl40Eexz1SPR+q1fW5/UonOFOHR7Lnfa22sQpBRFM2nerhy1wsg27qq4B6w2S9oqAjv2ObclugzaLcDDfblmyTbVPzhjQa6vQy/VJFpUIu05e3fo2vViY1tQsQGtfhTTa8oaFEAxYVFm6HjZ/akQuY0xi1aEfuYMKQUTqbVD0716xer2q2ce6QoXQBqXaBET4OVRPG90plCh7Qv9fWYzRsX6aDEPWNEeCfHabCfHddp7iGD991OwxxmDwmd4BwhyPwmRruXB68hcgtAm/BR0jvCovWMutVyWY5uRWVldnhJVkXy6qnA8w3J64xJEZVKyhQe4oJy5XKLqtRsAOfdWJx9qHppc+4w5m2pAYv9bQ9KBJlgkZLLN+Zzvrj6bL9bPLeTx5eKlsKa0SjGr9V3k7m5ecfy27u5o/crjw8blV+/qnsVvgMkVsmvxpwqqyss2gtM72FM2FdcFKJ7OOVaex9aVvWQ6ZSRVsk1Y7BJXgsLsWX19c/LDZnGMIdi/+p/l/6f+z/kv/DMjX+kM6qOH36i1uRj7SIlU4VlXXHePooXwogHUi+a4+mz5mVDf/GmeP1V+M2xhfEm7PNXP2lmM3cAq75gnEjtkkvLy7cisHV3jyZySRgEhdxOX5sB0HI894JJ9m8Ug4KC7xsYHHwDhTmjdb0luNCnMfZ7ObwuLTb25TkA9dOy4U8YYog1Aua9L/j9yb3ovSihbCYpeZcs9yM70BzbJ40z9chv649LXm2ZHaaTKbI6Se+1+R/UQbYwhUSRZQtQBUOp9skOt0Ona491c8vzcwZpdNt0emu/954hillRq162pq2jJnOhDtt7cp2OGqAo/qdpxhg5VZ35goPPtLEzOWBtFEj1IDleun8Ni1IdHn2aMHIlvDmkYJo8NOObA5v2Zg9PRR4Xi9Z26aDy/qdeoh4SO1spyr6X+5g9CD3CGtm/5q5EK/kOLidD2uFrVTSpgW/AxbkybEV5bcpf2sr1LepIKxH07BOL9RQabUedvTccFRbDaxvSs2OgAyIyE6VStZAFZFnJ+z8cxPHL5vYwm6ZuAzCyrxhgpi3dcqrEQ7WFv6WKbBxaYQsAkJ1cvH4QY6DtY07vXF6arrIVw2aA+34O4SUSfw0AqYiZjsoVkqTUtUpkuASWep0iAnh2aPb9bh6paxpenTZTmerNSkKKn3UGssyxdQmvQjt6h+A1POb+eiPZkdkRNDXKXx3w1SW/8A8IAODw5PohnNX0fp3tsQVBF4vRuxIEZ2gs7ncZyTXaaGBi0aRg6I6BGcm7ktYbRHTwNRHngLJHDksQGHaT2eazwsfXwZ5FsUpJ+XjMAoF+v2AxHoSnQfosCZC0QuVfdHwG0JXufm1q6hg/W+V+AwI0PPoGdDjnJMgDdxVanatJ53Z4hgqEzbqWzEbYkWseL0YRZdV3XaUqScl0eIpzxBomNJ20/gCQNLbEYhamHr6o4mcjKIy+sgiZbZNMZgmhCQzLdIqFpNyK8rUdSPAy6ponKRIou5WhMKJMowHcRDFqz8hgfFZVTD10hVCl1HUbu3RXu1TZvy0h9CitOkm6Hnj6oZPqTpqk/gMGY5CbQvVs7ctSpqB0MOCmCZI0UAS+GHpvzxjUFR/O87RV/MRW9P41TE+9VdG12ku+Wq1YxTVIQw2XACfK7S/Jc+NoAxTbIl5fBQV1F+PU4i2mCdAUZ1Y1tGEiPtg33aSkPJ58D6ITSgmj4xU+OUesHc4fLfT8Ad8HH4fnwp9eIMzM89r9XN7hxHedcWuzoSXoWvOjV9QzFkA1asDX4oZm+O9+7kiLiJfLako9doxpP7D6XDMLz8HJoO6893rawEMSidrBFgTh/FvAio8BT/GPH6KyujjHml4EOkHiyOV8FxvWozPR9H6eyVIfaAaDg7ceq9OHMa5CREK/+WLIurDL397yZltH3RA1MoU/8Q8LEXt1h7t1T5l6sdxLjRd3AMfY5piddQmgSN24mvh9eCI/49IpLwN0CB4jxGVmHqjqACxOjgSVNgbFhT8dRgA/3+sNoX/jQ4Z4+8h9YvxwX/RtIdH3v02L2f445Mv1uQv7y72dL3pndswvMv25synGbPeDX75GchgBcBoUMeRFoJagHKQzq8WzMpxyWuBAdpFpE0gAqj9Ka0laAFp+HAwskPhx6xS5WkAam5biFqQhSnjQX6lQRE8VCWkRf7aZ8SQheStSWPGG99aAVAfyo6/5UyQHS/9mQXEsudkx5/+TAI+UXfj8C9vYmsCFvDgvtKvfVhxvTsyf2zdDdjlPnKlFDoUhY5f6VxWpYgrcXFYjTis3jIot4gwrIsIFLGTUS1qQZswfd36s9paa+U17Cpqvcgab4g6F/U9AajVOVVDWhS1+DEMFEA+GwOYja183/jLKvVhNHyVZA5x5OMLj6QSGBDom2D48fYetEl9/C1THfouu0kAaOvjmqIWq6oPGP7aRwVVAYvcFfGygjaJOwSbRLLxqKAWnIeR0AvEVuf7ngf1guZBxi8zw1p4ru6nbS87AcjvlNbLO9db793e4BSkytOACnYe9aJO0CyP70fDLCgnzlNKbxFpbADrPHMz8YIi7IYMoqRlfsESfZ6/8vF1vg9BZlYv0eycrnN9CTKxmo0f3y3gyptQh3ouxkLjhxPfvnLGbpCCNNJRy87WML8fcJydQ2vhlpyObKJN4tHKAaQIEOfRXNAwMUjH7KJAXdtoSsdgNWJmZ0715ZXIGopAIdBA9s6bee5Ro2gNu8j6klv3ir99Cl0TpwD32zX3/qDBI0E+r52QXvn2GTHQaU/hk70ITq/LWNpU1gb05MktDaKEaKbb04pA/qrzUm+g6WekFokdLzugWdGq8RkW8U7OewgL1ANlR71WR7+1aFY+aYBO+TbFM4wWCzR69iEBIC+jKeoFnfIUeWVYNLsDSRWVZw703nLsRMK+X+b2Sea9hHtgw2LBXrJpfggIePJJDT/cXfAbnUb6HfDxL3HfvvA/dvpy5Tdg3oBHwGAYQMBflIYfDcksD/nk5FlTWfTK/mtvss7l3rTtw7jxmkdUr420q423NytybtgGInYw5n7hbTXpLAB7nHFNAo4NGEVhC3AFZ/del4tFvUZS5CdMoIn1/PqvrVMxGpNwZXqg0WEi8TcqPrcbtp70hlcTsF3Rx+8SUeOM4YYdJp2Fof4Gj1kAN78GjOsWimwUJXY5PYEfO/O58bIIoBT+B/OR9ILFWbHRiTJwKnHzUaxGE1+IgMLf18lh3vpyX/qNH3EVF8f1ODmu0KxjiUFSU69I7azVevy0hoUU9snZEo/RsogDFbq3RTEelghLgFiGSoFniywjhskwXkq8h3u/dIhsmlXG2A1Gx6L3Vy2FiFlZzopvYHGDREQ3mpcCmngsmkfZrl/ANTCwjqAmrF3OlOG0Uk9zSODdfrg771U4+Q2lyMBxR5Qh4vxNBiYCekXPEwgQgDnIggTkISaEoQRCEBT8DMxAs7BH24DpxJ0OkB9CZhgNgayRhiYFxasX1mDAECVI0AAnAM+E7nVAgr3sgHFzrwNJgq3TkrUDxeVT3ztQAzeZm+ON4MQ3ber9lZ05bnXtNbjsWGkZdZmMvdd3p9dHCgoL9+i5WrrBTIfqFW3N7sjEa8urjXsQj84VELwy9Q6a3vFsN7H89lzSOzq+0tk/mAE+ejKUOr3VaePZXcl44COqB0VgEklQwfVVtuuw5wTiJEKy+8ehHDmH4EmKXBWQu7NecOF2rtSaTkgxl1O1wtnm9Mh8DVeGaZeIWAYZGJyGyRSOF8bdfeDWBKqcPFPeMC27XcnuSz2cgOR6fuTLYcN12yiF995O4xfGvkNN1KpNu44idJIpffSi0YtkxGYWxUIOw7EYp5f8okUUiMT+Atn/wMUkcPHwxYprT3yxBIkEkiRLKSHs5z4RSTVZminExUqXIZOElKw4WeSyKSipqGlo6eTILUEevXwFCeB1MzAimBSWpKhfHSguTYlSZcpVqKxNVeK+AtUspauBcoa6MtRr0KjJVNOSxPIDBAqDI5IiUWhMsh6GxeEJRFJZZEpyKq1sOoPJYnO4/UTBS8kXSEhKScvIppKTV1BUql05rYqqmrqGZjqtfvFZW0dXrxx9A0MjYxPTcs3MLSytrG1s7ewdHNM7Obu4VuDm7oFFTl4hXLHflJRjrm4qqmrq7XVLUwsChcERyBZ6jNbW0dXTNzA0MjYxNTO3sLSytrG1s3cwZNirXrh44613PXNH5C/X1yxJLXYxCkav0lxRUgG3ZKKEJBksWonVRgIPHqPkhJ6/ffQLjep/OHKmdZSRT8n3rerOjjn8gSKxqgAPW722cdLuhhN7+KTKla2T8fHoxLJ0YrMzzXnaZ9bUEGuYn2eTVfMZxnaeDmnM5cbrfCqVPYL+XVyyi0QbnOhCXFh+iBdelxm2L9PicB05ltQ3Tdq32nVGnuCqRqOURk9luDURehtX0xI69PX/EyN5yybc+TvsoutOkTVTCvt7kmBDVULw0V0MifadO2NOORKPz+NaLDKP26DRTG14mssZPUUdZ0ok7riSONa36afP055TsOzZHtGlENqAHPh0LykJoVGgjsq16yXlki/iZb6kF9xKKtJmL7MWY2+nkLftm2+Zxj+CAZcaSwvdGX6gIpabTp9N+FDV2GJ7cHfh0/yCWp94W68zAJbU0vRloxt4K6BrQqAIMJSHcF+mtYlYdOoAtouEIYhQQi2QVAfZNqXL65SnvAY1dd31UssZ6BkcDP90HmmCtE+rYWxY4pW3jxvv4tukaf8EphRnJU4lbTkis5W9xGBnrQuYTluW326t+MZqhcz0FZ22Hf94rgOt80VKJEvBimWwuDYOuNaOnfRKmu8j8ZRQiz0qOxPeCKm4DkwOn/Rrv0KqGkIooOonhBBCz/ame6HXesBzbgsG3NnYg2HLYY58DQeOrWPZ538Fkn6cftHxpx1MZGSkyh/cSm3hOBj0D8OhRvdVYqeBC/0pUXmf1iShFmf3kvshvokPwolcEnwcj7hv/9U//WaiJafS8aLJnPTH41H4mxMv6kcRFZAS8OdORv5bDd44PGWnGcyw3wl9Z63/F9YNdqq3GySFf3+G5NoAAA=="], [600, "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215", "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"], [600, "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C4,U+2113", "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"]])try{const f=new FontFace('Chakra Petch',Uint8Array.from(atob(data),c=>c.charCodeAt(0)).buffer,{weight:String(weight),unicodeRange});document.fonts.add(f);f.load().catch(()=>{})}catch{}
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
// ---- The health log ----
// plugins/seizure_tracker.py keeps the time and the entries. The page shows a clock while a timer runs. Everything else comes only
// after the user opens the log, and is gone from the page when he closes it. Nothing here blinks or flashes, on purpose.
const care=(()=>{
 const el=(to,tag,text='',cls='')=>{const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;to.append(e);return e}
 const ask=(tracker,more={})=>send('reminderGet',{tracker,...more})
 const span=s=>{s=Math.max(0,Math.floor(s));return s>=3600?Math.floor(s/3600)+':'+String(Math.floor(s/60)%60).padStart(2,'0')+':'+String(s%60).padStart(2,'0'):Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
 const hour=t=>new Date(t*1000).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'})
 const day=t=>new Date(t*1000).toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short',...(new Date(t*1000).getFullYear()===new Date().getFullYear()?{}:{year:'numeric'})})
 let timer=null,full=null,said='',step='day',editing=null,on=false,days=0
 const button=(to,text,run,cls='')=>{const b=el(to,'button',text,cls);b.type='button';b.onclick=run;return b}
 const pill=$('#clockCard'),box=$('#care')
 function tick(){
  const late=timer&&Date.now()/1000-timer.start>=timer.limit,text=timer?span(Date.now()/1000-timer.start):''
  pill.hidden=!timer;pill.classList.toggle('late',!!late);$('#carePill').classList.toggle('run',!!timer);$('#careBtn').textContent=timer?text:'Health log';$('#careGo').textContent=timer?'Stop':'Start timer'
  for(const e of document.querySelectorAll('.careTime'))if(e.textContent!==text)e.textContent=text
  const note=timer?late&&!timer.called?'Time to call 113':'Since '+hour(timer.start)+(timer.called?', 113 called':''):''
  for(const e of document.querySelectorAll('.careNote'))if(e.textContent!==note)e.textContent=note
 }
 setInterval(tick,250)
 $('#careGo').onclick=()=>ask(timer?'end':'start');
 $('#clockStop').onclick=()=>ask('end');$('#clockOpen').onclick=()=>open()
 $('#careBtn').onclick=()=>on?noct.closeRail():open()
 function open(){noct.openRail('care',true)}
 // Called by the panel at the side when it opens and closes
 function shown(yes){if(on===yes)return;on=yes;$('#careBtn').setAttribute('aria-pressed',yes);editing=null;said='';if(yes){ask('get');setTimeout(()=>{if(on&&!full)box.replaceChildren(),el(box,'p','No answer from the log. Restart Maya with Start.cmd to switch it on.','careWarn')},3000)}else{full=null;box.replaceChildren()}}
 function hear(d){
  timer=d.timer||null
  if(d.close&&on)noct.closeRail()
  if(d.open)open()
  if(d.say)noct.caption(d.say)
  if(d.full)full=d.full;else if(d.changed&&on)ask('get')
  if(d.answer&&on)said=d.answer
  if(on&&!busy1())draw();tick()
 }
 // Do not take away what he is typing
 const busy1=()=>editing!=null||box.contains(document.activeElement)&&/^(?:INPUT|TEXTAREA)$/.test(document.activeElement.tagName)&&document.activeElement.value&&!document.activeElement.dataset.sent
 function draw(){
  if(!full)return
  const at=box.parentNode.scrollTop;box.replaceChildren()
  const top=el(box,'div','','careTop')
  if(timer){el(top,'b','','careTime');el(top,'p','','careNote');const r=el(top,'div','','acts');button(r,'It is over',()=>ask('end'),'main');line(top,active(),'What do you see?')}
  else button(top,'Start the timer now',()=>ask('start'),'main start')
  if(full.trouble)el(box,'p','The disk did not take the last change. Maya keeps trying. Write the time down too.','careWarn')
  if(said)el(box,'p',said,'careSaid').setAttribute('role','status')
  if(full.report){const r=el(box,'div','','acts');button(r,'Open the PDF',()=>ask('openReport'))}
  const c=el(box,'div','','careCounts');for(const [k,n] of [['today','Today'],['this week','This week'],['this month','This month']]){const d=el(c,'div');el(d,'b',String(full.counts[k]));el(d,'span',n)}
  chart()
  const list=el(box,'div','','careList'),done=full.rows.filter(r=>!r.running)
  if(full.gone!=null){const r=el(list,'div','','careGone');el(r,'span','One entry was deleted.');button(r,'Bring it back',()=>ask('restore',{id:full.gone}))}
  if(!done.length)el(list,'p','Nothing in the log yet. Say “She has a seizure” to start the timer, or press the button above.','note')
  for(const r of done)entry(list,r)
  if(full.total>full.rows.length)el(list,'p','The newest '+full.rows.length+' of '+full.total+'. The PDF has them all.','note')
  paper();plan();box.parentNode.scrollTop=at;tick()
 }
 const active=()=>full.rows.find(r=>r.running)
 function line(to,row,hint){
  const f=el(to,'form','','careLine'),i=el(f,'input');i.type='text';i.maxLength=2000;i.placeholder=hint;i.setAttribute('aria-label',hint);el(f,'button','Add')
  f.onsubmit=e=>{e.preventDefault();if(!i.value.trim())return;ask('note',{id:row?.id,text:i.value});i.value='';i.dataset.sent=1}
 }
 function chart(){
  const rows=full.bars[step],most=Math.max(1,...rows.map(r=>r.n)),head=el(box,'div','','careHead');el(head,'h3',{day:'Last 14 days',week:'Last 12 weeks',month:'Last 12 months'}[step])
  const seg=el(head,'div','','seg');for(const k of ['day','week','month']){const b=button(seg,k[0].toUpperCase()+k.slice(1),()=>{step=k;draw()});b.setAttribute('aria-pressed',k===step)}
  const g=el(box,'div','','careBars');g.setAttribute('role','img');g.setAttribute('aria-label','Seizures per '+step+': '+rows.filter(r=>r.n).map(r=>r.label+', '+r.n).join('; '))
  rows.forEach((r,n)=>{
   const c=el(g,'div'),text=(step==='week'?'Week of ':'')+r.label+': '+r.n;c.title=text
   el(c,'b',r.n?String(r.n):'');const i=el(c,'i');i.style.height=r.n?Math.max(6,r.n/most*64)+'px':'2px';if(!r.n)i.className='none'
   el(c,'small',step==='month'?r.label.slice(0,3):n%({day:4,week:4}[step])===(rows.length-1)%4?r.label:'')
  })
 }
 function entry(to,r){
  const d=el(to,'div','','careRow'),h=el(d,'div','','careRowTop'),w=el(h,'div');el(w,'b',day(r.start)+', '+hour(r.start));el(w,'span',r.end==null?'length not known':span(r.end-r.start)+(r.end-r.start>=3600?'':' min'))
  if(editing===r.id)return edit(d,r)
  button(h,'Edit',()=>{editing=r.id;draw()});const x=button(h,'Delete',()=>{if(x.dataset.sure)return ask('delete',{id:r.id});x.dataset.sure=1;x.textContent='Sure?';setTimeout(()=>{delete x.dataset.sure;x.textContent='Delete'},4000)})
  for(const n of r.notes){const p=el(d,'p');el(p,'time',hour(n.at));p.append(n.text)}
 }
 function edit(d,r){
  const f=el(d,'form','','careEdit'),local=t=>{const x=new Date(t*1000);return new Date(x-x.getTimezoneOffset()*60000).toISOString().slice(0,19)}
  const put=(name,type,value,to=f)=>{const l=el(to,'label',name),i=document.createElement(type==='area'?'textarea':'input');if(type!=='area')i.type=type;i.value=value;l.append(i);return i}
  const a=put('Started','datetime-local',local(r.start));a.step=1
  const two=el(f,'div','','two'),m=put('Minutes','number',r.end==null?'':Math.floor((r.end-r.start)/60),two),s=put('Seconds','number',r.end==null?'':Math.floor(r.end-r.start)%60,two);m.min=s.min=0;m.max=1440;s.max=59
  const notes=[...r.notes.map(n=>n.text),''].map((t,n)=>put(n<r.notes.length?'Note, '+hour(r.notes[n].at):'New note','area',t))
  const b=el(f,'div','','acts');el(b,'button','Save').className='main';button(b,'Cancel',()=>{editing=null;draw()})
  f.onsubmit=e=>{
   e.preventDefault();let start=new Date(a.value).getTime()/1000;if(!start)return
   if(a.value===local(r.start))start=r.start            // keeps the part of a second
   const none=m.value===''&&s.value===''
   editing=null;ask('edit',{id:r.id,start,end:none?null:start+(+m.value||0)*60+(+s.value||0),notes:notes.map(n=>n.value)})
  }
 }
 function paper(){
  el(box,'h3','For the doctor');const r=el(box,'div','','carePaper'),s=el(r,'select');s.setAttribute('aria-label','Period of the report')
  for(const [n,t] of [[0,'Everything'],[31,'Last month'],[92,'Last 3 months'],[366,'Last year']]){const o=el(s,'option',t);o.value=n}
  s.value=days;s.onchange=()=>{days=+s.value};button(r,'Make a PDF',()=>ask('report',days?{days}:{}))
  el(box,'p','The log is encrypted on this PC. A PDF is not, so only make one when you need it.','note')
 }
 function plan(){
  el(box,'h3','Reminder to call 113');const r=el(box,'div','','carePaper'),i=el(r,'input');i.type='number';i.min=1;i.max=30;i.step=.5;i.value=full.limit;i.setAttribute('aria-label','Minutes until the reminder');el(r,'span','minutes after the start')
  i.onchange=()=>{if(+i.value>=1&&+i.value<=30){i.dataset.sent=1;ask('limit',{minutes:+i.value})}}
  el(box,'p','Usual first aid advice is 5 minutes, or at once when another seizure follows and she does not wake up in between, when she is hurt or breathes badly, or when you are in doubt. A plan from her own doctor goes first. Maya never calls anyone.','note')
 }
 return {hear,shown,draw}
})()
// ---- The page ----
// The star map, the eight functions, the modes and the cards under Maya. Everything here follows the signals of Maya: nothing is made up.
const backend=()=>state          // the same word is used for something else below
const listed=()=>panel.open?mode:''  // the list that is open: memory, reminders, armory ...
const noct=(()=>{
const $=i=>document.getElementById(i),TAU=2*Math.PI,clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),lerp=(a,b,k)=>a+(b-a)*k
const calm=matchMedia('(prefers-reduced-motion:reduce)').matches,root=document.documentElement,B=document.body
let sd=77;const rnd=()=>{sd=sd+0x6D2B79F5|0;let t=Math.imul(sd^sd>>>15,1|sd);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}
const gau=()=>(rnd()+rnd()+rnd()+rnd()-2)*.87
/* What each state asks of the core */
const S={ //      pull   spread turbulence fire  pulse   spin  breath light voice dust  error
 idle:     {n:'Idle',     pull:1,   spread:1,   turb:.10,fire:.22,pulse:.16,spin:.05,breath:.85,light:.8, voice:0,dust:.02,err:0},
 listening:{n:'Listening',pull:.56, spread:.93, turb:.05,fire:.62,pulse:-.75,spin:.03,breath:1.5,light:1,  voice:.35,dust:-.3,err:0},
 thinking: {n:'Thinking', pull:.94, spread:1,   turb:.16,fire:1,  pulse:.85,spin:.17,breath:1.1,light:1.05,voice:0,dust:.05,err:0},
 speaking: {n:'Speaking', pull:1,   spread:.96, turb:.09,fire:.35,pulse:.3, spin:.06,breath:.9, light:.95,voice:1,dust:.05,err:0},
 executing:{n:'Executing',pull:.88, spread:.94, turb:.10,fire:.75,pulse:.9, spin:.09,breath:1.2,light:.95,voice:0,dust:.1,err:0},
 searching:{n:'Searching',pull:1.38,spread:1.06,turb:.20,fire:.85,pulse:1.15,spin:.12,breath:1.2,light:1,  voice:0,dust:.34,err:0},
 error:    {n:'Error',    pull:.98, spread:1,   turb:.28,fire:.4, pulse:.2, spin:.0, breath:3,  light:1,  voice:0,dust:0,err:1},
 offline:  {n:'Offline',  pull:.9,  spread:.96, turb:.03,fire:0,  pulse:.05,spin:.01,breath:.4, light:.28,voice:0,dust:0,err:0}}
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255)
const TONE={std:['#FF7A1A','#7A2A06','#FFC48A','#65FFD5'],beast:['#B04DFF','#5210D8','#FF6FD0','#C08CFF'],local:['#37E6B0','#0F6A5A','#C8FFE9','#9875FF'],error:['#FFB020','#7A2A06','#FFE0A0','#FF5E2E']}
const TONE0=TONE.std
for(const k in TONE)TONE[k]=TONE[k].map(hex)
const QL={low:1,medium:1,high:1,ultra:1}
/* key, id of the button, place in a wide and in a tall window, depth, chatbots, tools */
const NODES=[
 ['memory','memoryBtn',[-.60,-.70],[-.66,-.80],.3,[],/^(?:remember|save_memory|suggest_memory|forget|recall|day_agent|obsidian_|save_note)/],
 ['vision','n-vision',[-.92,-.20],[-.80,-.36],-.3,['vision'],/^(?:inspect_view|find_and_click|guide_|stop_guide|analyze_media|ask_about_last|stop_media|\w*webcam|what_am_i|keep_watching|toggle_continuous|gods_eye|generate_image|generate_video|show_generated)/],
 ['voice','n-voice',[-.80,.38],[-.80,.22],.4,[],/^(?:media$|media_|volume|music|now_playing|play_music)/],
 ['automation','n-automation',[-.50,.80],[-.60,.74],-.2,[],/^(?:macro|\w*web_agent|start_watching_demo|stop_watching_demo|\w*learned_task|set_timer|\w*reminder|snooze|ask_when|set_hand_sign|hand_signs|gesture_mouse)/],
 ['plugins','pluginsBtn',[.52,.78],[.60,.76],.3,['calendar','mail'],/^(?:calendar_|mail_|briefing|obs_|send_telegram|build_|modify_|change_blender|open_in_blender|blender|play_game|which_game|game_status)/],
 ['system','n-system',[.82,.34],[.78,.24],-.3,['pc','files','gaming'],/^(?:application|system_stats|performance_agent|clipboard|shell|drag_item|run_program|local_time|gaming_mode|switch_brain|which_brain|files|change_file|open_place|make_folder|organize_folder|undo_organize|workspace_agent)/],
 ['research','n-research',[.90,-.24],[.78,-.34],.35,['browser','research'],/^(?:web_search|browser|shop_prices|open_site|firefox|google_|weather|home_weather|show_picture|compare_items|price_card|brief_topic|video_summary|tiktok_|open_source|inspect_website|check_domain|osint)/],
 ['tasks','n-tasks',[.58,-.72],[.62,-.80],-.2,[],/^$/]]
const NI=Object.fromEntries(NODES.map((n,i)=>[n[0],i])),nb=NODES.map(n=>$(n[1])),LOOKUP=/^(?:web_search|shop_prices|show_picture|compare_items|price_card|brief_topic|inspect_website|check_domain|osint)/
const act=new Float32Array(8),actT=new Float32Array(8),until=new Float64Array(8)
const el=(to,tag,text='',cls='')=>{const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;to.append(e);return e}
const now=()=>performance.now()

/* ---- what was chosen on this page stays in this browser ---- */
let kept={};try{kept=JSON.parse(localStorage.noctilux||'{}')||{}}catch{}
const save=(k,v)=>{kept[k]=v;try{localStorage.noctilux=JSON.stringify(kept)}catch{}}
let st='idle',tone=kept.local?'local':'std',ghost=false,nodesOut=kept.nodes!==false,talk=kept.talk??innerWidth>=1200,rail=null,gaming=false,known=false
let errT=0,running=new Map(),taskOn=false,reply='',capT=0,searches=[],cardT=0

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
/* ---- the state comes from JARVIS alone ---- */
const looking=()=>searches.some(s=>s.live&&now()-s.at<45000)||[...running.keys()].some(k=>LOOKUP.test(k))
function mode(){
 const b=backend()
 if(now()<errT)return 'error'
 if(ws.readyState>1)return 'offline'
 if(ticket)return 'idle'
 if(record)return 'listening'
 if(playing)return 'speaking'
 if(looking())return 'searching'
 if(running.size||b==='Working'||b==='Looking')return 'executing'
 if(b!=='Standing by')return 'thinking'
 return taskOn?'executing':'idle'
}
function light1(name,ms=1800){const i=NODES.findIndex(n=>n[6].test(name));if(i>=0)until[i]=Math.max(until[i],now()+ms)}
function wrong(text){errT=now()+2400;caption(text.slice(0,180),'err')}
/* What he looks for, points at or clicks. The card goes away by itself, except while a guide waits. */
let aimT=0
function aim(d){
 clearTimeout(aimT);$('aim').hidden=!d;if(!d)return
 $('aim').dataset.s=d.state;$('aimTitle').textContent=d.title;$('aimLine').textContent=(d.step&&d.state==='guide'?'Step '+d.step+' · ':'')+d.line
 $('aimStop').textContent=d.state==='guide'?'Stop guide':d.state==='yours'?'Close':'Stop'
 until[1]=now()+3000;if(d.state==='yours')aimT=setTimeout(()=>aim(null),9000);if(d.state==='asking')aimT=setTimeout(()=>aim(null),95000)
}
$('aimStop').onclick=()=>{if($('aim').dataset.s==='yours')return aim(null);send('interrupt');aim(null)}
function hear(kind,data){
 if(kind==='log'){
  const text=String(data),m=/^(Executing|Completed) · (\w+)/.exec(text)
  if(m){if(m[1]==='Executing'){if(!m[2].startsWith('noctilux'))running.set(m[2],now());light1(m[2])}else{running.delete(m[2]);light1(m[2])}}
  else if(/^Web agent · /.test(text))until[3]=now()+4000
  else if(/^Hand sign · /.test(text))until[3]=now()+2500
  else if(/^Allowed by your setting · /.test(text))light1(text.split(' · ')[1])
  if(/^(?:Tool failed: |Request failed · |Task · step failed)/.test(text)){running.clear();wrong(text.replace(/^(?:Tool failed: |Request failed · |Task · step failed · )/,'That did not work. '))}
  if(/^Request declined/.test(text))running.clear()
 }
 else if(kind==='state'){if(data==='Standing by'){running.clear();for(const s of searches)s.live=false;if(cardT===Infinity)cardT=now()+9000}else if(data!=='Working'&&data!=='Looking'&&!busy.size)running.clear()}
 else if(kind==='user'){reply='';caption(data,'you')}
 else if(kind==='start')reply=''
 else if(kind==='token'){reply+=data;caption(reply)}
 else if(kind==='reminder'){caption(data);until[3]=now()+4000}
 else if(kind==='memories')until[0]=now()+1500
 else if(kind==='look'&&data)until[1]=now()+2500
 else if(kind==='visualizer'&&data?.loading)until[data.mode==='media'||data.mode==='render'?1:6]=now()+3000
 else if(kind==='approval'&&data)light1(data.name,60000)
 else if(kind==='approval')until.fill(0)
 else if(kind==='task'){taskOn=data?.state==='running';const n=data?.steps?.length||0,done=n&&data.steps.filter(s=>/done|partly|failed|skipped/.test(s.state)).length;document.querySelector('#task .bar i').style.width=(n?done/n*100:0)+'%';if(taskOn&&!looking())$('search').hidden=true;draw('tasks')}
 else if(kind==='search')search(data)
 else if(kind==='tracker')care.hear(data)
 else if(kind==='computer')aim(data)
 else if(kind==='mode')command(data)
 else if(kind==='theme')wear(data)
 else if(kind==='brain'){
  if(data.profile==='heavy')setTone('beast');else if(tone==='beast')setTone(kept.local?'local':'std')
 }
 else if(kind==='stats'){vitals(data);if(!!data.gaming!==gaming){gaming=!!data.gaming;setQ(gaming?'low':kept.quality||auto0)}}
 if(['webcam','mic','talkKey','provider','reminders','autoGaming','team','catalog'].includes(kind))draw(rail)
 step()
}

/* ---- themes: hud_theme.py makes the colours and the picture, and measures that text on them can be read ---- */
let theme='',doing='',painted=null,wallOn=false,wearing=0
function wear(d){
 if('share' in d){painted=d.share;doing=d.what||'Painting the background';return}
 const c=d.tone||TONE0,mine=++wearing;theme=d.name||'';TONE.std=c.map(hex)
 root.style.setProperty('--mint',c[3])
 if(!d.wall){wallOn=false;$('gl').style.backgroundImage='';return}
 const i=new Image();i.onload=()=>{
  if(mine!==wearing)return
  if(dead){$('gl').style.background=`center/cover url(${d.wall})`;return}
  m.wall?.drop();m.wall=Star.wall(i);wallOn=true
 };i.src=d.wall
}

/* ---- modes ---- */
function setTone(t){tone=t;save('local',t==='local');sync()}
function setGhost(on){ghost=on;B.classList.toggle('ghost',on);if(on)closeRail();sync();layout()}
function command({mode:m,on}){
 // Another look: the page loads itself again, but only after she has finished talking
 if(m==='look'){const from=performance.now();let calm=from;const wait=setInterval(()=>{const t=performance.now();if(st!=='idle'&&st!=='offline')calm=t;if(t-from>2500&&t-calm>1500||t-from>20000){clearInterval(wait);location.reload()}},200);return}
 if(m==='ghost')return setGhost(!!on)
 if(m==='beast'||m==='local')return setTone(m)
 if(m==='standard'){kept.local=false;return setTone('std')}
 if(m==='network'){closeRail();show('nodes',true)}
 if(m==='memory')$('memoryBtn').click()
 if(m==='minimize'){closeRail();show('nodes',false);show('talk',false)}
 if(m==='visualizer')holo.size(document.querySelector('#visualizer[hidden]')?'stream':'card','fullscreen')
}
function show(what,on){if(what==='nodes')nodesOut=on;else talk=on;save(what,on);sync();layout()}

/* ---- words under the core. The conversation holds the real text, so these are drawn by the style sheet and not read twice. ---- */
function caption(text,kind=''){
 text=String(text||'').replace(/\s+/g,' ').trim()
 if(text.length>230){const tail=text.slice(-230),cut=tail.search(/[.!?] /);text=cut>=0&&cut<120?tail.slice(cut+2):'…'+tail.slice(tail.indexOf(' ')+1)}
 const c=$('cap');c.dataset.t=text;c.className=kind;capT=text?now()+9000:0
}
function vitals(d){
 const p=x=>x==null?'N/A':Math.round(x)+'%',rows=[['Processor',p(d.cpu)],['Graphics',p(d.gpu)+(d.temp!=null?' '+d.temp+'°C':'')],['Memory',p(d.ram)]]
 if(d.vram!=null)rows.push(['Graphics memory',(+d.vram).toFixed(1)+(d.vram_total?' / '+Math.round(d.vram_total):'')+' GB'])
 const box=$('vitals');rows.forEach(([a,b],i)=>{const r=box.children[i]||(()=>{const r=el(box,'span');el(r,'small');el(r,'b');return r})();r.children[0].textContent=a;r.children[1].textContent=b})
 while(box.children.length>rows.length)box.lastChild.remove()
 box.title=d.card||''
}

/* ---- web searches: plugins/web_search_feed.py tells each step ---- */
const web=u=>{try{const x=new URL(u);return /^https?:$/.test(x.protocol)?x.href:''}catch{return ''}}
function search(d){
 let s=searches[0]
 // A page that is read belongs to the search before it
 if(d.query){s=searches.find(s=>s.id===d.id);if(!s){if(searches[0])searches[0].live=false;s={id:d.id,query:d.query,steps:[],sources:[],read:new Set()};searches.unshift(s);searches.length=Math.min(searches.length,8)}}
 else if(!s||!s.live&&now()-s.at>60000){s={id:d.id,query:d.site||'A web page',steps:[],sources:[],read:new Set()};searches.unshift(s)}
 s.at=now()
 const step=s.steps.find(x=>x.id===d.id)
 if(d.state==='searching'){s.live=true;s.steps.push({id:d.id,text:'Searching the web',is:'now'})}
 else if(d.state==='reading'){s.live=true;s.steps.push({id:d.id,text:'Reading '+(d.site||'the page'),is:'now',site:d.site});if(d.url&&!s.sources.some(x=>x.url===d.url))s.sources.push({title:d.site,site:d.site,url:d.url,text:''})}
 else if(step){
  step.is=d.state==='failed'?'bad':'did'
  if(d.state==='found'){s.sources=[...(d.sources||[])];step.text=s.sources.length?'Found '+s.sources.length+(s.sources.length===1?' source':' sources'):'No sources in this answer'}
  if(d.state==='read'){step.text='Read '+(d.site||'the page');s.read.add(d.site)}
  if(d.state==='failed')step.text=step.site?'Could not read '+step.site:'The search did not work'
  s.live=s.steps.some(x=>x.is==='now')
 }
 cardT=backend()==='Standing by'?now()+9000:Infinity
 card(s);draw('research')
}
function badges1(to,s){
 const seen=new Set(),row=el(to,'div','','sites')
 for(const r of s.sources){if(!r.site||seen.has(r.site)||seen.size>5)continue;seen.add(r.site);const url=web(r.url),b=el(row,url?'a':'span',r.site,s.steps.some(x=>x.is==='now'&&x.site===r.site)?'now':s.read.has(r.site)?'did':'');if(url){b.href=url;b.target='_blank';b.rel='noopener noreferrer'}}
 if(!seen.size)row.remove()
}
function results(to,s,n){for(const r of s.sources.slice(0,n)){const url=web(r.url),d=el(to,'div','','hit'),a=el(d,url?'a':'span',r.title||r.site);if(url){a.href=url;a.target='_blank';a.rel='noopener noreferrer'}if(r.text&&n>3)el(d,'p',r.text);if(n>3)el(d,'small',r.site)}}
function card(s){
 const c=$('search');c.replaceChildren();c.hidden=false
 const top=el(c,'div','','top');el(top,'h2',s.query);const more=el(top,'button','All results');more.type='button';more.onclick=()=>openRail('research',true)
 const ol=el(c,'ol');for(const x of s.steps.slice(-3))el(ol,'li',x.text,x.is)
 badges1(c,s);if(s.sources.length>1)results(c,s,3)
}

/* ---- nodes and the panel at the side ---- */
const TITLES={vision:'Vision',voice:'Voice',automation:'Automation',system:'System Control',research:'Internet Research',tasks:'Active Tasks',display:'Display',care:'Health log'}
function openRail(k,stay){if(rail===k&&!stay)return closeRail();rail=k;$('railTitle').textContent=TITLES[k];for(const s of document.querySelectorAll('#railBody>section'))s.hidden=s.dataset.p!==k;const r=$('rail');r.hidden=false;r.style.animation='none';void r.offsetWidth;r.style.animation='';$('railBody').scrollTop=0;care.shown(k==='care');draw(k);sync();layout()}
function closeRail(){if(!rail)return;rail=null;care.shown(false);$('rail').hidden=true;sync();layout()}
const DRAW={
 vision(){const on=cam.on;$('visionNote').textContent=on?cam.note||'The webcam is open. You see what Maya sees in the small window.':'The webcam is closed, and Maya only looks at your screen when you ask.';const b=$('camBtn');b.textContent=on?'Close the webcam':'Open the webcam';b.dataset.ask=on?'Close the webcam':'Open the webcam';const d=$('deskBtn');d.textContent=on&&cam.desk?'Stop watching my desk':'Watch my desk';d.dataset.ask=d.textContent;d.classList.toggle('on',!!(on&&cam.desk))},
 voice(){const on=$('mic').classList.contains('on');$('voiceNote').textContent=(on?'The microphone is on. ':'The microphone is off. Press '+talkKey+' to talk. ')+'This is real sound: your microphone while she listens, her voice while she speaks.';$('fishNote').textContent=$('fish').title},
 automation(){const box=$('planned');box.replaceChildren();if(!planned.length)el(box,'p','Nothing planned. Say “Remind me at 6 to call Mom” or “Set a timer for 10 minutes”.','note');for(const r of planned.slice(0,5)){const row=el(box,'div','','row'),d=el(row,'div',r.kind==='timer'?r.text||'Timer':r.kind==='alarm'?'Alarm':r.kind==='briefing'?'Morning briefing':r.text);el(d,'small',new Date(r.due*1000).toLocaleString('en-GB',{weekday:'short',hour:'2-digit',minute:'2-digit'}))}const a=$('autoBtn');a.textContent=autoGaming?'On':'Off';a.classList.toggle('on',autoGaming);a.setAttribute('aria-pressed',autoGaming)},
 research(){const box=$('found');box.replaceChildren();if(!searches.length)el(box,'p','No searches yet in this session. Ask something Maya has to look up, and the steps, sources and results appear here.','note');for(const s of searches){const d=el(box,'div','','found');el(d,'h3',s.query);const ol=el(d,'ol');for(const x of s.steps)el(ol,'li',x.text,x.is);results(d,s,8)}},
 tasks(){const t=$('taskTitle').textContent,open=!$('task').hidden;$('taskNote').textContent=open?t:running.size?'Working now: '+[...running.keys()].map(k=>k.replaceAll('_',' ')).join(', '):'Nothing is running. For something with several steps, just describe the whole job.'},
 display(){for(const b of $('quality').children)b.setAttribute('aria-pressed',b.dataset.k===quality);$('dens').value=dens*100;$('capf').value=fpsCap}}
function draw(k){if(k&&k===rail)DRAW[k]?.()}
function step(){const s=mode();if(s!==st){st=s;layout()}sync()}
function sync(){
 const t=now(),b=B.classList
 for(const p of $('states').children)p.classList.toggle('on',p.dataset.s===st)
 for(const m of document.querySelectorAll('#modes [data-m]')){const on=m.dataset.m==='ghost'?ghost:tone===m.dataset.m;m.setAttribute('aria-pressed',on)}
 $('modeName').textContent=(tone==='beast'?'Beast Mode':tone==='local'?'Local Mode':theme?theme[0].toUpperCase()+theme.slice(1):'Star map')+(painted!=null?', '+doing[0].toLowerCase()+doing.slice(1)+', '+Math.round(painted*100)+'%':'')+(gaming?', gaming':'')
 $('nodesBtn').setAttribute('aria-pressed',nodesOut);$('talkBtn').setAttribute('aria-pressed',talk);$('displayBtn').setAttribute('aria-pressed',rail==='display')
 b.toggle('withdrawn',!nodesOut||gaming);b.toggle('railed',!!rail);b.toggle('talking',talk&&!rail);b.toggle('partial',!!partial||record)
 if(capT&&t>capT&&st==='idle'){capT=0;$('cap').dataset.t=''}
 if(t>cardT){cardT=0;const c=$('search');if(c.matches(':hover')||c.contains(document.activeElement))cardT=t+3000;else c.hidden=true}
 NODES.forEach((n,i)=>{
  const k=n[0],team1=n[5].some(b=>busy.has(b)),tool=[...running.keys()].some(r=>n[6].test(r));let a=0,w=''
  if(tool||team1||until[i]>t){a=1;w='Working'}
  if(k==='voice'&&(st==='listening'||st==='speaking')){a=.8;w=st==='listening'?'Hearing you':'Speaking'}
  if(k==='vision'&&cam.on){a=Math.max(a,.6);w=w||'Webcam open'}
  if(k==='research'&&looking()){a=1;w='Searching'}
  if(k==='tasks'&&(taskOn||running.size)){a=1;w='Working'}
  if(k==='memory'&&st==='thinking')a=Math.max(a,.35)
  if(tone==='beast')a=Math.max(a,.55)
  if(rail===k)a=Math.max(a,.7)
  if(st==='offline'){a=0;w=''}
  actT[i]=a;const e=nb[i],s=e.querySelector('small');e.classList.toggle('on',a>0);e.setAttribute('aria-expanded',rail===k);if(s.textContent!==w)s.textContent=w})
}
setInterval(()=>{step();draw(rail==='tasks'&&'tasks')},250)
/* ---- loop ---- */
let auto=!kept.quality,auto0=innerWidth<900?'medium':'high',dead=false,last=0,slow=0,cnt=0,ft=0,shown=0,due=0
function noGL(m){dead=true;$('fail').hidden=false;$('fail').textContent=m;$('gl').classList.add('flat');layout()
 }
const place=()=>NODES.forEach((n,i)=>{const a=n[stage.tall?3:2],s=nb[i].style;s.transform=`translate(${stage.cx+a[0]*(stage.w/2-90)-32}px,${stage.cy+a[1]*(stage.h/2-60)-50}px)`;s.width=s.height='64px';nb[i].firstElementChild.className='lab c';nb[i].firstElementChild.style.transform='translate(32px,70px) translateX(-50%)'})
function loop(t){
 requestAnimationFrame(loop);if(document.hidden){last=0;return}
 const rest=st==='idle'&&m.foc<0&&now()-seen>12000&&!m.orbs.some(o=>o.tk),limit=gaming||ghost?20:soft?12:rest?Math.min(fpsCap||30,30):fpsCap                       // while a game runs the page leaves the graphics card to the game
 if(limit){if(t<due-1.5)return;due=Math.max(due+1000/limit,t-1000/limit)}
 const raw=last?t-last:16;last=t;const dt=Math.min(.05,raw/1000)
 ft+=raw;cnt++;if(ft>700){const fps=Math.round(cnt*1000/ft);ft=cnt=0;$('fps').textContent=dead?'The star map is off.':`Measured now: ${fps} fps with ${points()} points of light, quality ${quality}.`
  if(auto&&!gaming&&++shown>3){slow=fps<Math.min(limit||60,60)*.55?slow+1:0;if(slow>2&&quality!=='low'){const q=Object.keys(QL);setQ(q[q.indexOf(quality)-1]);auto0=quality;slow=shown=0;draw('display')}}}
 const amp=orb.step(dt);if(!dead)frameGL(dt,amp);else{$('gl').style.setProperty('--amp',1+amp*.25);place()}
 if(rail==='voice')orb.history($('wave'))
}
function start(){
 $('states').replaceChildren();for(const k in S)if(k!=='offline')el($('states'),'span',S[k].n).dataset.s=k
 for(const k in QL){const b=el($('quality'),'button',k[0].toUpperCase()+k.slice(1));b.type='button';b.dataset.k=k;b.onclick=()=>{auto=false;save('quality',k);if(!gaming)setQ(k);else quality=k;draw('display')}}
 for(const [i,n] of NODES.entries())if(!['memory','plugins'].includes(n[0]))nb[i].onclick=()=>openRail(n[0])
 for(const b of document.querySelectorAll('#modes [data-m]'))b.onclick=()=>{const m=b.dataset.m,on=b.getAttribute('aria-pressed')==='true';if(m==='ghost'&&ghost&&ws.readyState>1)return setGhost(false);send('question',(on?'Exit ':'Activate ')+b.textContent)}
 $('wisp').firstElementChild.onclick=()=>{setGhost(false);send('question','Exit Ghost Mode')}
 $('railClose').onclick=closeRail;$('displayBtn').onclick=()=>openRail('display');$('nodesBtn').onclick=()=>show('nodes',!nodesOut)
 $('talkBtn').onclick=()=>{const on=!talk||!!rail;closeRail();show('talk',on)};$('talkClose').onclick=()=>show('talk',false)
 $('camBtn').onclick=$('deskBtn').onclick=e=>send('question',e.currentTarget.dataset.ask);$('pick2').onclick=()=>$('file').click();$('autoBtn').onclick=()=>send('autoGaming',!autoGaming)
 $('dens').oninput=e=>{dens=e.target.value/100;save('dens',dens)};$('capf').onchange=e=>{fpsCap=+e.target.value;due=0;save('fps',fpsCap)}
 // A click beside a panel closes it
 $('manager').addEventListener('click',e=>{if(e.target!==$('manager'))return;const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()})
 addEventListener('pointerup',()=>{drag=null});$('sun').onclick=()=>send('push');new ResizeObserver(()=>{for(const o of m.orbs)o.lw=0}).observe(nb[0].firstElementChild)
 try{
  init3D()
  const card=Star.card
  // Without a real graphics card the processor would have to draw everything
  if(/swiftshader|llvmpipe|basic render|software/i.test(card)){auto0='low';soft=true;setQ(auto?'low':quality)}
 }catch(e){console.warn(e);noGL('The star map needs WebGL 2. Turn on hardware acceleration in Firefox and reload. Everything else works.')}
 new MutationObserver(()=>{if(B.dataset.holo)closeRail();layout()}).observe(B,{attributes:true,attributeFilter:['data-holo']})
 const again=new ResizeObserver(()=>layout());for(const i of ['bar','say','top'])again.observe($(i))
 addEventListener('resize',layout)
 ws.addEventListener('close',()=>{errT=now()+1800;step()})
 sync();layout();requestAnimationFrame(loop)
}
return {hear,start,get color(){return color1},get state(){return st},get tone(){return tone},get ghost(){return ghost},get quality(){return quality},get searches(){return searches},get map(){return m},openRail,closeRail,caption}
})()
noct.start()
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
/* ---- while OBS streams or records, others can see this window: then the clock has no words. Start and Stop stay one click ---- */
const veil=(()=>{
 const inner=ws.onmessage,care=$('#careBtn'),stop=$('#clockStop'),open=$('#clockOpen'),card=$('#clockCard'),go=document.createElement('button')
 const NAMES=/health|seizure|epilep|\b113\b/i
 let air=false,told=false,on=false
 go.type='button';go.id='coverGo';go.textContent='Start';go.hidden=true;go.setAttribute('aria-label','Start the clock');go.onclick=()=>send('reminderGet',{tracker:'start'})
 const pill=document.querySelector('#carePill')||care;pill.after(go)
 const give=(kind,data)=>inner.call(ws,{data:JSON.stringify({kind,data})})
 function set(){
  const now=air||told;if(now===on)return;on=now
  document.body.classList.toggle('covered',on);stop.textContent=on?'Stop':'Stop timer';card.setAttribute('aria-label',on?'Clock':'Running timer');go.hidden=!on
  if(!on)return
  const panel=document.querySelector('#railBody>section[data-p=care]');if(panel&&!panel.hidden)noct.closeRail()
  noct.caption('');give('partial','');for(const line of [...$('#log').children])if(NAMES.test(line.textContent))line.remove()
 }
 ws.onmessage=e=>{
  let p;try{p=JSON.parse(e.data)}catch{return inner.call(ws,e)}
  // A lost line to OBS during a stream is no proof that the stream ended, so then it stays covered until OBS answers again
  if(p.kind==='obs'){air=!!(p.data?.live||p.data?.recording||!p.data?.on&&air);set()}
  if(p.kind==='cover'){told=!!p.data;return set()}
  if(on&&p.kind==='tracker')return give('tracker',{timer:p.data?.timer||null})
  if(on&&(p.kind==='partial'||p.kind==='log'&&NAMES.test(String(p.data))))return p.kind==='partial'?give('partial',''):undefined
  inner.call(ws,e)
 }
 return {get on(){return on}}
})()
