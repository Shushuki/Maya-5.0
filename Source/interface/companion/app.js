'use strict'
// The private call with Maya. What is said is only on this page and is gone when the call ends. Only settings are kept on the phone.
const $=s=>document.querySelector(s),body=document.body
const kept={get:(k,d)=>{try{const v=localStorage.getItem('maya-'+k);return v===null?d:JSON.parse(v)}catch{return d}},put:(k,v)=>{try{localStorage.setItem('maya-'+k,JSON.stringify(v))}catch{}}}
const at=p=>{body.dataset.at=p},link=(text,c)=>{$('#link').textContent=text;$('#link').className=c||''}
const ask=(path,data={})=>fetch(path,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
const app=navigator.standalone===true||matchMedia('(display-mode: standalone)').matches
let ws=null,tries=0,timer=0,calling=false,wanted=false,state='off',browserOk=false

// ---- the line to the PC ----
const say=(t,more={})=>{if(ws?.readyState===1)ws.send(JSON.stringify({t,...more}))}
async function look(){
 clearTimeout(timer)
 if(ws)return
 let me
 try{const r=await ask('/me');if(!r.ok)throw 0;me=await r.json()}catch{return lost()}
 tries=0
 if(!me.paired){wanted=calling=false;link('Not paired');at(app||browserOk?'pair':'install');return}
 settings(me);open()
}
function lost(){
 link(tries>2?'PC not found':'Connecting',tries>2?'bad':'')
 if(calling)doing('away')
 else if(body.dataset.at!=='wait'&&tries>1||tries>2){at('wait');$('#why').textContent='I can not reach your PC. Is it on, is Maya open, and is Tailscale connected on both?'}
 $('#again').hidden=tries<2
 timer=setTimeout(look,Math.min(8000,500*2**tries++))
}
function open(){
 const s=ws=new WebSocket('wss://'+location.host+'/line');s.binaryType='arraybuffer'
 s.onopen=()=>{tries=0;link('Connected','good');if(wanted)say('call');else at('home')}
 s.onmessage=e=>{if(s===ws)typeof e.data==='string'?heard(JSON.parse(e.data)):mouth.part(e.data)}
 s.onclose=()=>{if(s!==ws)return;ws=null;mouth.hush();lost()}
}
let beat=0,pong=Date.now()
setInterval(()=>{if(ws?.readyState!==1)return;if(Date.now()-pong>14000){pong=Date.now();const s=ws;ws=null;s.onclose=null;s.close();mouth.hush();return lost()}beat=performance.now();say('ping',{n:1})},4000)
function heard(m){
 pong=Date.now()
 switch(m.t){
 case 'pong':link(`Connected · ${Math.round(performance.now()-beat)} ms`,'good');break
 case 'hi':case 'settings':settings(m);break
 case 'state':if(!calling||state==='away'){say('cam',{on:eyes.on});say('mic',{on:ears.on})}calling=true;at('call');doing(m.state);break
 case 'hearing':if(state==='listening')doing('hearing');break
 case 'you':words('.you',m.text);words('.her','');break
 case 'line':mouth.line(m);break
 case 'lineEnd':mouth.whole(m.id);break
 case 'hush':mouth.hush();break
 case 'duck':mouth.duck(m.on);break
 case 'snap':eyes.snap();break
 case 'note':note(m.text);break
 case 'forgotten':words('.you','');words('.her','');note('Forgotten.');break
 case 'noise':test.got(m);break
 case 'over':over(m.why)
 }
}

// ---- her voice ----
let ctx=null,out=null
const mouth={
 rows:new Map(),next:0,low:false,vol:kept.get('vol',100),
 gain(){if(out)out.gain.setTargetAtTime(this.vol/100*(this.low?.35:1),ctx.currentTime,this.low?.03:.12)},
 duck(on){this.low=on;this.gain()},
 line(m){this.rows.set(m.id,{text:m.text,rate:m.rate,parts:[],src:null});if(!m.rate)words('.her',m.text)},
 part(raw){const id=new DataView(raw).getUint32(0,true);this.rows.get(id)?.parts.push(new Uint8Array(raw,4))},
 whole(id){
  const r=this.rows.get(id);if(!r||!ctx)return
  const n=r.parts.reduce((s,p)=>s+p.length,0),all=new Uint8Array(n);let k=0;for(const p of r.parts){all.set(p,k);k+=p.length}
  const pcm=new Int16Array(all.buffer,0,n>>1),b=ctx.createBuffer(1,Math.max(1,pcm.length),r.rate),d=b.getChannelData(0);for(let i=0;i<pcm.length;i++)d[i]=pcm[i]/32768
  r.parts=[];r.src=ctx.createBufferSource();r.src.buffer=b;r.src.connect(out)
  const when=Math.max(ctx.currentTime+.03,this.next);this.next=when+b.duration;r.src.start(when)
  r.wait=setTimeout(()=>{say('play',{id,on:true});words('.her',r.text)},Math.max(0,(when-ctx.currentTime)*1000))
  r.src.onended=()=>{if(this.rows.delete(id))say('play',{id,on:false})}
 },
 hush(){for(const r of this.rows.values()){clearTimeout(r.wait);if(r.src){r.src.onended=null;try{r.src.stop()}catch{}}}this.rows.clear();this.next=0;if(this.low)this.duck(false)}
}

// ---- his voice ----
const ears={stream:null,node:null,src:null,on:true,level:0,
 async open(){
  try{if(navigator.audioSession)navigator.audioSession.type='play-and-record'}catch{}
  this.close()
  this.stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1}})
  if(!ctx.maya){await ctx.audioWorklet.addModule('ears.js');ctx.maya=true}
  this.src=ctx.createMediaStreamSource(this.stream);this.node=new AudioWorkletNode(ctx,'maya-ears',{numberOfOutputs:0});this.src.connect(this.node)
  this.node.port.onmessage=e=>{this.level=e.data.peak;if(this.on&&calling&&ws?.readyState===1&&ws.bufferedAmount<64000)ws.send(e.data.sound)}
  this.stream.getAudioTracks()[0].onended=()=>{if(calling)note('The microphone stopped. Press Mic twice to get it back.')}
  this.set(this.on)
 },
 set(on){this.on=on;this.stream?.getAudioTracks().forEach(t=>t.enabled=on);$('#mic').setAttribute('aria-pressed',on);say('mic',{on});if(calling)doing(state)},
 close(){this.src?.disconnect();this.node?.port.close();this.stream?.getTracks().forEach(t=>{t.onended=null;t.stop()});this.stream=this.node=this.src=null}
}

// ---- the camera. Off until Robin presses it. One picture is sent when she needs it, never a film ----
const eyes={stream:null,facing:kept.get('facing','environment'),on:false,
 async open(){
  this.stream?.getTracks().forEach(t=>t.stop())
  this.stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:this.facing,width:{ideal:1280},height:{ideal:960}}})
  if(!calling)return this.close()
  const v=$('#view');v.srcObject=this.stream;await v.play().catch(()=>{});$('#me').classList.toggle('front',this.facing==='user');$('#me').hidden=false;this.on=true;$('#cam').setAttribute('aria-pressed',true);say('cam',{on:true})
  this.stream.getVideoTracks()[0].onended=()=>this.close()
 },
 close(){this.stream?.getTracks().forEach(t=>{t.onended=null;t.stop()});this.stream=null;this.on=false;$('#view').srcObject=null;$('#me').hidden=true;$('#me').classList.remove('large');body.classList.remove('large');$('#cam').setAttribute('aria-pressed',false);say('cam',{on:false})},
 // Small grey pictures are compared here on the phone, once a second. Only when something changed and the picture is calm again, one goes to her
 old:null,last:null,sent:0,pen:null,
 compare(){
  const v=$('#view');if(!this.on||!calling||!now.every||!v.videoWidth||document.hidden||state!=='listening')return
  const c=this.pen||=document.createElement('canvas');c.width=40;c.height=30;const g=c.getContext('2d',{willReadFrequently:true});g.drawImage(v,0,0,40,30)
  const d=g.getImageData(0,0,40,30).data,f=new Float32Array(1200);let mid=0;for(let i=0;i<1200;i++){f[i]=(d[i*4]*3+d[i*4+1]*6+d[i*4+2])/10;mid+=f[i]/1200}for(let i=0;i<1200;i++)f[i]-=mid          // a lamp or the automatic exposure is no change
  const far=(a,b)=>{let n=0;for(let i=0;i<1200;i++)if(Math.abs(a[i]-b[i])>22)n++;return n/1200},moves=this.last?far(f,this.last):1,fresh=this.old?far(f,this.old):1,wait=(performance.now()-this.sent)/1000;this.last=f
  if(wait<now.every||fresh<.035||moves>.25&&wait<now.every*3)return
  const p=this.shot(640,.7);if(p){this.old=f;this.sent=performance.now();say('seen',{data:p})}
 },
 shot(most,q){const v=$('#view'),k=Math.min(1,most/Math.max(v.videoWidth,v.videoHeight)),c=document.createElement('canvas');c.width=v.videoWidth*k;c.height=v.videoHeight*k;c.getContext('2d').drawImage(v,0,0,c.width,c.height);let d=c.toDataURL('image/jpeg',q);while(d.length>240000&&q>.3)d=c.toDataURL('image/jpeg',q-=.15);return d.split(',')[1]},
 snap(){
  const v=$('#view');if(!this.on||!v.videoWidth||document.hidden)return say('pic',{data:''})
  say('pic',{data:this.shot(768,.8)});$('#me').animate?.([{opacity:.55},{opacity:1}],260)
 }
}
setInterval(()=>eyes.compare(),1000)
const blind=e=>note(e?.name==='NotAllowedError'?'Maya may not use the camera. Allow it in the Settings of your iPhone.':'The camera did not start.')
$('#cam').onclick=()=>eyes.on?eyes.close():eyes.open().catch(blind)
$('#flip').onclick=e=>{e.stopPropagation();eyes.facing=eyes.facing==='user'?'environment':'user';kept.put('facing',eyes.facing);eyes.open().catch(blind)}
$('#look').onclick=e=>{e.stopPropagation();say('look')}
$('#me').onclick=()=>body.classList.toggle('large',$('#me').classList.toggle('large'))

// ---- the call ----
const NAMES={listening:'Listening',hearing:'I hear you',thinking:'Thinking',speaking:'Speaking',away:'Looking for the PC',off:''}
function doing(s){state=s;const shown=!ears.on&&(s==='listening'||s==='hearing')?'muted':s;body.dataset.state=shown;$('#doing').textContent=shown==='muted'?'Microphone is off':NAMES[s]||''}
function words(who,text){$('#caps '+who).textContent=text}
let noted=0
function note(text){$('#note').textContent=text;clearTimeout(noted);noted=setTimeout(()=>$('#note').textContent='',7000)}
let lock=null
async function awake(){try{if(calling&&kept.get('awake',true)&&document.visibilityState==='visible')lock=await navigator.wakeLock?.request('screen');else{await lock?.release();lock=null}}catch{}}
async function start(){
 $('#start').disabled=true;$('#last').textContent=''
 try{
  if(!ctx||ctx.state==='closed'){ctx=new(window.AudioContext||window.webkitAudioContext)({latencyHint:'interactive'});out=ctx.createGain();out.connect(ctx.destination)}
  await ctx.resume();mouth.gain();ears.on=true;await ears.open()
 }catch(e){
  $('#last').textContent=e?.name==='NotAllowedError'?'Maya may not use the microphone. Open Settings on your iPhone, search for Maya or Safari, and allow the microphone.':'The microphone did not start: '+(e?.name||e)
  $('#start').disabled=false;return
 }
 $('#start').disabled=false;wanted=calling=true;words('.you','');words('.her','');at('call');doing('thinking');say('call');awake()
}
function over(why){
 wanted=calling=false;mouth.hush();ears.close();eyes.close();words('.you','');words('.her','');$('#note').textContent='';if($('#test').open)$('#test').close();doing('off');awake()
 ctx?.suspend?.();$('#last').textContent=why||'The conversation is over. Nothing of it was saved.';at(ws?'home':'wait')
}
$('#start').onclick=start
$('#end').onclick=()=>{say('end');over('')}
$('#stop').onclick=()=>{mouth.hush();say('stop');doing('listening')}
$('#mic').onclick=async()=>{const dead=ears.stream?.getAudioTracks()[0]?.readyState!=='live';if(!ears.on&&dead)await ears.open().catch(()=>note('The microphone did not start.'));ears.set(!ears.on)}
$('#again').onclick=()=>{tries=0;look()}
$('#anyway').onclick=()=>{browserOk=true;at('pair')}
// The iPhone puts the app to sleep when it is not in front. It can not go on then, and it says so
let slept=0
document.addEventListener('visibilitychange',async()=>{
 if(document.visibilityState==='hidden'){slept=Date.now();mouth.hush();if(calling)say('stop');return}
 tries=0;if(!ws)look();if(!calling)return
 await ctx?.resume?.().catch(()=>{})
 if(ears.stream?.getAudioTracks()[0]?.readyState!=='live')await ears.open().catch(()=>note('Press Mic to switch the microphone on again.'))
 if(eyes.on&&eyes.stream?.getVideoTracks()[0]?.readyState!=='live')await eyes.open().catch(blind);$('#view').play?.().catch(()=>{})
 awake();if(Date.now()-slept>4000)note('The iPhone paused Maya while the app was not open. She hears you again now.')
})
addEventListener('pointerdown',()=>{if(calling&&ctx&&ctx.state!=='running')ctx.resume().catch(()=>{})})
;(function breathe(){
 let v=0
 if(calling&&!document.hidden){if(state==='speaking'){v=.45+.35*Math.sin(performance.now()/95)*Math.sin(performance.now()/370);if(mouth.low)v*=.35}else if(ears.on)v=Math.min(1,ears.level*2.5)}
 const o=$('#orb');o.style.setProperty('--v',(+(o.style.getPropertyValue('--v')||0)*.75+v*.25).toFixed(3));setTimeout(()=>requestAnimationFrame(breathe),45)
})()

// ---- pairing ----
$('#pair form').onsubmit=async e=>{
 e.preventDefault();const info=$('#pairNote'),b=e.target.querySelector('button');b.disabled=true;info.textContent='Asking your PC…'
 try{
  const r=await ask('/pair',{code:$('#code').value,name:/iPad/.test(navigator.userAgent)?'iPad':/iPhone/.test(navigator.userAgent)?'iPhone':'Phone'}),d=await r.json()
  if(!d.ticket){info.textContent=d.error;return}
  info.textContent='Now press "Yes, this is my phone" on your PC.'
  for(let i=0;i<120;i++){await new Promise(f=>setTimeout(f,1500));const s=(await(await ask('/wait',{ticket:d.ticket})).json()).state
   if(s==='yes'){info.textContent='';$('#code').value='';return look()}if(s==='no'){info.textContent='The PC said no. Make a new code and try again.';return}}
  info.textContent='Nobody pressed Yes on the PC. Make a new code and try again.'
 }catch{info.textContent='I can not reach the PC right now.'}finally{b.disabled=false}
}

// ---- settings ----
let now={profile:'normal',sensitive:0}
const group=(where,key,rows,on)=>$(where).replaceChildren(...(rows||[]).map(([k,t])=>{const b=document.createElement('button');b.type='button';b.textContent=t;b.setAttribute('role','radio');b.setAttribute('aria-checked',k===on);b.onclick=()=>say('set',{key,value:k});return b}))
function settings(m){
 if(!m.profiles)return;now=m
 group('#profiles','profile',m.profiles,m.profile)
 group('#watches','watch',m.watches,m.watch);group('#chats','chatty',m.chats,m.chatty);$('#rec').textContent=m.every?'She sees you':'Camera on'
 $('#sens').value=m.sensitive;$('#sensO').textContent=m.sensitive>0?'+'+m.sensitive:m.sensitive
}
$('#sens').onchange=e=>say('set',{key:'sensitive',value:+e.target.value});$('#sens').oninput=e=>$('#sensO').textContent=e.target.value
const vol=v=>{mouth.vol=v;$('#vol').value=v;$('#volO').textContent=v+' %';kept.put('vol',v);mouth.gain()};$('#vol').oninput=e=>vol(+e.target.value);vol(mouth.vol)
for(const [id,key,usual,does] of [['#kitchen','kitchen',false,on=>body.classList.toggle('kitchen',on)],['#words','words',true,on=>body.classList.toggle('nowords',!on)],['#awake','awake',true,awake]]){
 const b=$(id),put=on=>{b.setAttribute('aria-checked',on);kept.put(key,on);does(on)};put(kept.get(key,usual));b.onclick=()=>put(b.getAttribute('aria-checked')!=='true')}
$('#gear').onclick=()=>{$('#noise').hidden=$('#forget').hidden=!calling;$('#set').showModal()}
$('#forget').onclick=()=>{say('forget');$('#set').close()}

// ---- the noise test ----
const STEPS=[['quiet','Do nothing. Let her talk.',8],['stir','Stir in a pan or a pot, and scrape a little.',10],['tap','Tap and put down cutlery, open a cupboard.',10],['water','Let the tap run.',10],['stop','Say: "Maya, stop".',9],['talk','Just talk to her, for example: "I think the onions are done now".',10]]
const test={rows:[],wait:null,
 async run(){
  this.rows=[];$('#tList').replaceChildren();$('#tGo').hidden=true
  for(const [step,text,sec] of STEPS){
   $('#tText').textContent='Get ready. Next: '+text;$('#tBar').style.width='0';await new Promise(r=>setTimeout(r,3000));if(!$('#test').open||!calling)return
   $('#tText').textContent=text;say('noise',{step});const t=performance.now()
   while(performance.now()-t<sec*1000){$('#tBar').style.width=(performance.now()-t)/sec/10+'%';await new Promise(r=>setTimeout(r,100));if(!$('#test').open||!calling){say('noise',{step:null});return}}
   const got=await new Promise(r=>{this.wait=r;say('noise',{step:null});setTimeout(()=>r(null),4000)});if(!got)break
   const wish=step==='stop'||step==='talk'&&now.profile!=='finish',good=wish?got.stops>0:got.stops===0;this.rows.push({step,good,...got})
   const d=document.createElement('div'),b=document.createElement('b');d.textContent={quiet:'Silence',stir:'Stirring',tap:'Cutlery',water:'Water',stop:'"Maya, stop"',talk:'Talking to her'}[step]
   b.textContent=(wish?good?'She stopped':'She did NOT stop':good?'She went on':`She stopped ${got.stops} times`)+(got.ducks&&!wish?`, quieter ${got.ducks}×`:'');b.style.color=good?'#7fe0b0':'#ff9db3';d.append(b);$('#tList').append(d)
  }
  const wrong=this.rows.filter(r=>!r.good&&r.step!=='stop'&&r.step!=='talk').length,deaf=this.rows.filter(r=>!r.good&&(r.step==='stop'||r.step==='talk')).length
  $('#tText').textContent=this.rows.length<STEPS.length?'The test was cut off.':!wrong&&!deaf?'Perfect. This setting fits your kitchen.':wrong&&deaf?'Move the phone closer to you and further from the noise, and try again.':wrong?'Noise stopped her. Try "Kitchen" or "Noisy", or make her hear less easily.':'She did not hear you. Try "Normal", or make her hear you more easily.'
  $('#tGo').textContent='Again';$('#tGo').hidden=false
 },
 got(m){this.wait?.(m)}
}
$('#noise').onclick=()=>{$('#set').close();$('#tText').textContent='Maya talks for about a minute and a half, and you make the noises that I ask for. Only numbers are counted, no sound is kept.';$('#tList').replaceChildren();$('#tBar').style.width='0';$('#tGo').textContent='Begin';$('#tGo').hidden=false;$('#test').showModal()}
$('#tGo').onclick=()=>test.run();$('#tEnd').onclick=()=>$('#test').close()

navigator.serviceWorker?.register('sw.js').catch(()=>{})
look()
