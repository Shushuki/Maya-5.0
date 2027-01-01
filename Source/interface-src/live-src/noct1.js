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
