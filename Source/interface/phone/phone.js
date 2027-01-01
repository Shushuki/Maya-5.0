'use strict'
const $=s=>document.querySelector(s)
let state='Standing by',line=null,listening=false,speaking=false,level=0,sound=true,ticket=null,stream=null
const post=(path,body,headers={})=>fetch(path,{method:'POST',credentials:'same-origin',headers:{'X-Jarvis':'1',...headers},body})
const json=(path,data)=>post(path,JSON.stringify(data),{'Content-Type':'application/json'})
function bubble(text,user){
 const el=document.createElement('div');if(user)el.className='user';el.textContent=text;$('#chat').append(el)
 while($('#chat').children.length>60)$('#chat').firstChild.remove()
 $('#chat').scrollTop=1e8;return el
}
function show(){
 const busy=!/^Standing by$/.test(state)
 $('#state').textContent=listening?'Listening':speaking?'Speaking':busy?state:'Standing by'
 $('#stop').hidden=!(busy||speaking)||listening
}
// ---- voice from Jarvis: short sound files, played one after the other ----
const player=$('#player'),waiting=[]
let context,analyser,unlocked=false
function unlock(){
 // Phones only allow sound after a touch
 if(unlocked)return
 unlocked=true
 player.src='data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';player.play().catch(()=>{unlocked=false})
}
addEventListener('pointerdown',unlock)
let activeNode=null;
async function next(){
 if(!waiting.length){speaking=false;show();return}
 speaking=true;show();
 const clipId=waiting.shift();
 try{
  if(!context)context=new (window.AudioContext||window.webkitAudioContext)();
  if(context.state==='suspended')await context.resume();
  const r=await fetch('/clip/'+clipId,{credentials:'same-origin'});
  const ab=await r.arrayBuffer();
  const buf=await context.decodeAudioData(ab);
  const src=context.createBufferSource();
  src.buffer=buf;src.connect(context.destination);
  activeNode=src;
  src.onended=()=>{activeNode=null;if(speaking)next();};
  src.start(0);
  return;
 }catch(err){
  $('#state').textContent='Play err: '+(err&&err.message||err);
  speaking=false;show();
 }
}
player.onended=()=>{if(speaking)next()};player.onerror=()=>{if(speaking)next()}
function hush(){waiting.length=0;try{if(activeSource)activeSource.stop()}catch(e){$('#state').textContent='Audio err: '+(e&&e.message||e);}if(speaking){player.pause();speaking=false}show()}
$('#sound').onclick=async e=>{
 sound=!sound;
 e.currentTarget.textContent=sound?'Voice on':'Voice off';
 e.currentTarget.classList.toggle('on',sound);
 e.currentTarget.setAttribute('aria-pressed',sound);
 if(!sound){hush();return;}
 try{
  if(!context)context=new (window.AudioContext||window.webkitAudioContext)();
  if(context.state==='suspended')await context.resume();
  const osc=context.createOscillator(),g=context.createGain();
  osc.frequency.value=587.33;g.gain.value=0.08;
  osc.connect(g);g.connect(context.destination);
  osc.start();osc.stop(context.currentTime+0.12);
 }catch(err){}
}
// ---- messages ----
function hear({kind,data}){
 switch(kind){
 case 'user':bubble(data,true);$('#ask').hidden=true;break
 case 'start':line=null;break
 case 'token':if(!line)line=bubble('');line.textContent+=data;$('#chat').scrollTop=1e8;break
 case 'reminder':bubble(data);break
 case 'state':state=data;break
 case 'ask':$('#ask').hidden=!data;break
 case 'hush':hush();break
 case 'clip':if(sound){waiting.push(data);if(!speaking)next()}break
 case 'approval':
  ticket=data?.id;if(!data){$('dialog').close();break}
  $('#what').textContent=data.name.replaceAll('_',' ');$('pre').textContent=data.name==='run_program'?data.args.purpose+'\n\n'+data.args.code:JSON.stringify(data.args,null,2);$('dialog').showModal();break
 }
 show()
}
function connect(){
 stream=new EventSource('/events')
 stream.onopen=()=>{$('#pair').hidden=true;$('#talk').hidden=false;$('#link').textContent='At home';$('#link').className='on';$('#chat').replaceChildren()}
 stream.onmessage=e=>hear(JSON.parse(e.data))
 stream.onerror=async()=>{
  $('#link').textContent='Not connected';$('#link').className=''
  if(stream.readyState!==2)return
  // Closed for good: not paired, removed, or Jarvis is restarting
  const answer=await fetch('/clip/x',{credentials:'same-origin'}).catch(()=>null)
  if(answer?.status===401){$('#talk').hidden=true;$('#pair').hidden=false;$('#link').textContent='Not paired'}
  else setTimeout(connect,3000)
 }
}
async function pair(code){
 $('#pairError').textContent=''
 try{
  const answer=await json('/pair',{code}),data=await answer.json()
  if(data.ok)connect();else $('#pairError').textContent=data.error
 }catch{$('#pairError').textContent='I cannot reach the PC. Is the phone on the same Wi-Fi?'}
}
$('#pairForm').onsubmit=e=>{e.preventDefault();pair($('#code').value)}
// The newest line stays in view when buttons or the keyboard take room
new ResizeObserver(()=>$('#chat').scrollTop=1e8).observe($('#chat'))
// ---- text and buttons ----
const lost=()=>bubble('I cannot reach the PC right now.')
const say=text=>{hush();json('/say',{text}).then(r=>{if(!r.ok)lost()}).catch(lost)}
$('#text').oninput=()=>$('#bar').classList.toggle('typing',!!$('#text').value.trim())
$('#bar').onsubmit=e=>{e.preventDefault();const t=$('#text').value.trim();if(t)say(t);$('#text').value='';$('#text').oninput()}
document.querySelectorAll('[data-say]').forEach(b=>b.onclick=()=>{$('#ask').hidden=true;say(b.dataset.say)})
$('#stop').onclick=()=>{hush();json('/act',{kind:'stop'}).catch(lost)}
$('#allow').onclick=()=>json('/act',{kind:'decision',id:ticket,allow:true})
$('#deny').onclick=()=>json('/act',{kind:'decision',id:ticket,allow:false})
$('dialog').oncancel=e=>{e.preventDefault();$('#deny').click()}
// ---- a picture ----
$('#photo').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return
 const question=$('#text').value.trim();$('#text').value='';$('#text').oninput()
 let blob=file
 try{
  // Smaller, and without the place and time that phones write into pictures
  const map=await createImageBitmap(file,{imageOrientation:'from-image'}),k=Math.min(1,2000/Math.max(map.width,map.height)),c=document.createElement('canvas')
  c.width=map.width*k;c.height=map.height*k;c.getContext('2d').drawImage(map,0,0,c.width,c.height)
  blob=await new Promise(done=>c.toBlob(done,'image/jpeg',.88))||file
 }catch{}
 const img=document.createElement('img');img.alt='Your picture';img.onload=()=>$('#chat').scrollTop=1e8;img.src=URL.createObjectURL(blob);$('#chat').append(img);hush()
 post('/photo',blob,{'X-Question':encodeURIComponent(question),'Content-Type':'image/jpeg'}).then(async r=>{if(!r.ok)bubble((await r.json()).error||'That did not work.')}).catch(lost)
}
// ---- voice to Jarvis: tap, talk, and it stops when you are silent ----
let recorder
$('#mic').onclick=async()=>{
 if(recorder){recorder.stop();return}
 hush()
 let input
 try{input=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}})}
 catch{bubble('I may not use the microphone. Allow it for this page in the browser, or use the microphone on your keyboard.');return}
 context=context||new (window.AudioContext||window.webkitAudioContext)();await context.resume()
 analyser=context.createAnalyser();analyser.fftSize=1024;const source=context.createMediaStreamSource(input);source.connect(analyser)
 const parts=[],type=['audio/webm;codecs=opus','audio/mp4','audio/ogg'].find(t=>MediaRecorder.isTypeSupported(t))
 recorder=new MediaRecorder(input,type?{mimeType:type}:{});listening=true;$('#mic').classList.add('live');show()
 const wave=new Float32Array(1024),begun=performance.now();let spoke=0,quiet=0,floor=.01
 const watch=setInterval(()=>{
  analyser.getFloatTimeDomainData(wave)
  const loud=Math.sqrt(wave.reduce((s,v)=>s+v*v,0)/wave.length);level=Math.min(1,loud*9);$('#mic').style.setProperty('--v',level)
  floor=Math.min(floor*1.01,Math.max(.004,loud*.9+.002))
  if(loud>Math.max(.012,floor*2.4)){spoke++;quiet=0}else quiet++
  if((spoke>2&&quiet>36)||performance.now()-begun>15000)recorder?.stop()
 },50)
 recorder.ondataavailable=e=>{if(e.data.size)parts.push(e.data)}
 recorder.onstop=async()=>{
  clearInterval(watch);input.getTracks().forEach(t=>t.stop());source.disconnect()
  const blob=new Blob(parts,{type:recorder.mimeType});recorder=null;listening=false;level=0;$('#mic').classList.remove('live')
  if(spoke<=3){show();return}
  state='Understanding';show()
  try{
   const r=await post('/audio',blob,{'Content-Type':blob.type||'application/octet-stream'}),d=await r.json()
   if(d.error||!d.text){state='Standing by';bubble(d.error||'I did not catch that.')}
  }catch{state='Standing by';lost()}
  show()
 }
 recorder.start()
}
// ---- the core, a small relative of the one on the PC ----
const canvas=$('canvas'),ctx=canvas.getContext('2d'),nodes=[],edges=[],calm=matchMedia('(prefers-reduced-motion: reduce)')
for(let i=0;i<110;i++){const y=1-2*(i+.5)/110,r=Math.sqrt(1-y*y),a=i*2.399963;nodes.push([r*Math.cos(a),y,r*Math.sin(a),0,0,0])}
for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++)if(Math.hypot(nodes[i][0]-nodes[j][0],nodes[i][1]-nodes[j][1],nodes[i][2]-nodes[j][2])<.37)edges.push([i,j])
let spin=0,last=0,size=1,loud=0,color=[84,216,255]
function draw(ms){
 requestAnimationFrame(draw)
 if(ms-last<30)return
 const dt=Math.min(.1,(ms-last)/1000);last=ms
 const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return
 const d=Math.min(devicePixelRatio||1,2);if(canvas.width!==Math.round(w*d)||canvas.height!==Math.round(h*d)){canvas.width=Math.round(w*d);canvas.height=Math.round(h*d)}
 const busy=state!=='Standing by',t=ms/1000,aim=listening?[64,255,214]:speaking?[150,240,255]:busy?[80,150,255]:[84,216,255]
 color=color.map((v,i)=>v+(aim[i]-v)*dt*5);const beat=speaking?.35+.3*Math.sin(t*9)*Math.sin(t*3.7):listening?level:0
 loud+=(beat-loud)*Math.min(1,dt*14);size+=((listening?1.1:1)-size)*dt*4;spin+=dt*(busy?1:.22)*(calm.matches?.25:1)
 ctx.setTransform(d,0,0,d,w*d/2,(h/2-12)*d);ctx.clearRect(-w,-h,2*w,2*h);ctx.globalCompositeOperation='lighter'
 const R=Math.min(w,h-50)*.32*size*(1+loud*.2+.02*Math.sin(t*1.2)),c=a=>`rgba(${color.map(v=>v|0)},${a})`
 const g=ctx.createRadialGradient(0,0,0,0,0,R*1.5);g.addColorStop(0,c(.38+loud*.3));g.addColorStop(1,c(0));ctx.fillStyle=g;ctx.fillRect(-R*1.5,-R*1.5,R*3,R*3)
 for(const n of nodes){const x=n[0]*Math.cos(spin)+n[2]*Math.sin(spin),z=n[2]*Math.cos(spin)-n[0]*Math.sin(spin),y=n[1]*.93-z*.37,q=n[1]*.37+z*.93,p=4/(4-q);n[3]=x*R*p;n[4]=y*R*p;n[5]=q}
 for(const near of [0,1]){ctx.beginPath();for(const [a,b] of edges)if((nodes[a][5]+nodes[b][5]>0)===!!near){ctx.moveTo(nodes[a][3],nodes[a][4]);ctx.lineTo(nodes[b][3],nodes[b][4])}ctx.strokeStyle=c(near?.42+loud*.3:.13);ctx.lineWidth=near?1:.7;ctx.stroke()}
 for(const n of nodes){ctx.beginPath();ctx.arc(n[3],n[4],1+.9*(n[5]+1),0,7);ctx.fillStyle=c(.3+.35*(n[5]+1));ctx.fill()}
 for(const [k,lean,way] of [[1.22,1.1,1],[1.38,-.9,-1]]){ctx.beginPath();ctx.ellipse(0,0,R*k*(1+loud*.12),R*k*.34,lean+way*spin*.6,0,7);ctx.strokeStyle=c(.5);ctx.lineWidth=1.1;ctx.stroke()}
 ctx.globalCompositeOperation='source-over'
}
requestAnimationFrame(draw)
const code=decodeURIComponent(location.hash.slice(1));history.replaceState(null,'','/')
if(code){$('#pair').hidden=false;$('#code').value=code;pair(code)}else connect()
