// The real window of Maya 5.0. Everything it shows comes from the program. There is no sample data in it, and what the program does not send is not shown.
import {h,$,icon,store,btn,ibtn,toggle,slider,choice,toast,dialog,clear,time,scope,row,card,page} from '../ui/kit.js'
import {Aura} from '../aura/aura.js'
import {LiveLink} from './live-link.js'
import {Care} from './care.js'
import {MayaVoice} from '../pages/voice.js'
import {MayaHighlights} from '../pages/highlights.js'
import {MayaPerformance} from '../pages/performance.js'
import {desk} from '../pages/desk.js'
import {emptyState,takePage,voiceData,highlightsData,performanceData,voiceActions,highlightsActions} from '../pages/host.js'
const SAY={idle:'',listening:'Listening',thinking:'Thinking',speaking:'Speaking',researching:'Looking it up',executing:'Working on it',error:'Something went wrong',interrupted:'Go ahead',sleeping:'Asleep'}
const MODES={companion:['Personal Companion','Talks with you, helps on the PC, speaks up now and then.','heart'],gaming:['Gaming Companion','Short remarks while you play.','game'],cohost:['Stream Co-host','Talks with you and your chat while you lead the show.','users'],host:['Autonomous Host','Runs the show alone until you take it back.','studio'],practice:['Practice Mode','A private rehearsal. Nothing goes online.','flask'],quiet:['Quiet Mode','Only answers when you ask.','moon']}
const NAV=[['home','Home','home'],['desk','Maya Studio','monitor'],['studio','Stream','studio'],['voice','Voice','sound'],['highlights','Highlights','star'],['learning','Learning','flask'],['performance','Performance','sliders'],['memory','Memory','memory'],['care','Health log','clock'],['settings','Settings','settings']]
const DEF={page:'home',side:true,talk:false,talkFull:false,font:100,calm:matchMedia('(prefers-reduced-motion:reduce)').matches,stamps:true,subs:true,bright:false,preset:'high',fps:'0',density:100,savegame:true,fold:true,barx:-1,bary:-1,deskshut:'',desksmall:false}
const str=(x,n=8000)=>typeof x==='string'?x.slice(0,n):typeof x==='number'?String(x):''
export function boot(){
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
 top.append(h('div.ttl',name),modeB,h('div.sp'),con,micI,h('span.vsep'),ibtn('mini','Small window on top of others',()=>popOut()),ibtn('chat','Conversation (Ctrl+J)',()=>{if(store.get('page')!=='home'){store.set('talk',true);go('home')}else store.flip('talk')},'talkb'))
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
 setInterval(()=>{if(shown==='learning'&&link.online&&!document.hidden)learnSend()},15000);
 link.on('hello',()=>{if(shown==='learning')learnSend()});
 link.on('learning',d=>{
  if(!d||d.error){toast('Maya could not load or save this.');return}
  if(d.said)toast(d.said);learnAt=Date.now();learnData=d
  const focus=learnBox.contains(document.activeElement)?document.activeElement.getAttribute('aria-label'):null
  const sw=(k,title,sub)=>row(title,sub,h('button.sw',{type:'button',role:'switch','aria-label':title,'aria-checked':String(d[k]),onclick:()=>learnSend({[k]:!d[k]})},h('i')))
  const num=(k,title,sub,step,unit)=>{const l=d.limits[k],out=h('output',l.value+unit),r=h('input',{type:'range',min:l.low,max:l.high,step,value:l.value,'aria-label':title,oninput:()=>{out.textContent=r.value+unit;r.style.setProperty('--p',100*(r.value-l.low)/(l.high-l.low)+'%')},onchange:()=>learnSend({[k]:+r.value})});r.style.setProperty('--p',100*(l.value-l.low)/(l.high-l.low)+'%');return row(title,sub,h('div.slide',r,out))}
  const more=(key,title,...kids)=>{const el=h('details',{open:learnOpen.has(key)},h('summary',title),...kids);el.addEventListener('toggle',()=>el.open?learnOpen.add(key):learnOpen.delete(key));return el}
  const mark=(r,x)=>h('div.seg',[['good','Good'],['bad','Not funny'],['again','Never again']].map(([k,t])=>btn(t,{class:'small',on:()=>learnSend({mark:{show:r.id,n:x.n,kind:k}})})))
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
    t.past.length?more('tp','Trainings',...t.past.map(r=>row(r.when+' · '+r.about,[hours(Math.round(r.minutes)),r.talks?r.talks+' scenes':'',r.final?'final check '+r.final.won+' better, '+r.final.lost+' worse':'',r.exam?'exam against the first Maya: '+r.exam.won+' better, '+r.exam.lost+' worse, '+r.exam.same+' the same':'',r.applied?'kept: '+r.changes.join(', '):r.kind==='exam'?'':'nothing kept'].filter(Boolean).join(' · '),r.applied?h('b','version '+r.applied):null))):null)}
  clear(learnBox).append(
   trainCard(),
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
 const deskP=desk(link);link.on('performance',d=>saw('performance',d));
 const P={home:()=>'',desk:()=>{deskP.open();return deskP.el},voice:()=>{if(link.online)studioSend();MayaVoice.start(voiceBox,voiceData(pages),voiceActions(link));return voiceBox},highlights:()=>{if(link.online)studioSend();MayaHighlights.start(highBox,highlightsData(pages),{...highlightsActions(link),copyTime:async t=>{try{await navigator.clipboard.writeText(t)}catch{}}});return highBox},performance:()=>{MayaPerformance.start(perfBox,performanceData(pages),{});return perfBox},memory:()=>{memShut();if(link.online)memSend({});return page('Memory','It stays on this PC. The health log is separate and is not shown here.',memBox)},studio:()=>page('Stream','You start and end the stream yourself. TikTok hosting does not need OBS.',checkBox,tikBox,sceneBox,(drawPrac(),pracBox)),learning:()=>{if(link.online)learnSend();return page('Learning','What she learned from her shows. Only you see this.',learnBox)},care:()=>care.page(),settings:()=>page('Settings','Your preferences stay on this PC.',studioBox,
  card('Picture',{},row('Quality','High looks best. Low is for a busy PC.',choice('preset',[['low','Low'],['balanced','Balanced'],['high','High']],{label:'Quality'})),row('Lines of light','Fewer lines look calmer',slider('density',{label:'Lines of light',unit:' %'})),row('Save power while gaming','Uses almost nothing of the graphics card while you play',toggle('savegame','Save power while gaming')),row('Less movement','Slower and smaller waves',toggle('calm','Less movement'))),
  card('Text',{},row('Text size','',slider('font',{min:85,max:140,unit:' %',label:'Text size'})),row('Stronger contrast','Brighter text and lines',toggle('bright','Stronger contrast')),row('Subtitles','Shows what she says',toggle('subs','Subtitles')),row('Fold personal lines while I am live','Your talk is never hidden. Only a line that sounds personal waits for a click, in case you share this screen',toggle('fold','Fold personal lines while I am live')),row('Times in the conversation','',toggle('stamps','Times in the conversation'))),
  card('Classic window',{sub:'The window of Maya 3.1, with the visualizer, the tools, the armory and all other panels. They move over here one by one.'},row('Open it here','Only one of the two can be open at a time. The way back is at the bottom right.',btn('Open',{class:'small',on:()=>location.assign('/classic/')}))))}
 function box(){const W=innerWidth,H=innerHeight,z=+getComputedStyle(root).zoom||1,sd=(wide()?212:76)*z,home=store.get('page')==='home',tk=home&&store.get('talk')&&W>=760?(store.get('talkFull')?Math.min(860*z,W-sd-330*z):372*z):0,w=W-tk-sd;root.classList.toggle('tight',home?w<250*z:W-sd<860*z);return{mid:[(sd+w/2)/W,.56],size:[Math.min(w*.52,720*z),Math.min(H*.21,w*.24)],l:sd,w}}
 let pip=null;const stage=$('#stage')
 function place(now){if(pip)return;const p=box();spirit.place(p.mid,p.size,now||store.get('calm'));root.style.setProperty('--cx',(p.l+p.w/2)+'px');root.style.setProperty('--cw',Math.max(280,p.w-40)+'px');const off=store.get('page')!=='home';spirit.hidden=off;canvas.style.opacity=off?0:'';if(!off)spirit.kick()}
 let shown='home';store.on('page',p=>{if(!P[p])p='home';if(p==='settings'&&link.online)studioSend();if(p==='studio'&&link.online)link.send('streamSet',{look:true});if(shown==='care'&&p!=='care')care.left();if(shown==='desk'&&p!=='desk')deskP.left();if(shown==='memory'&&p!=='memory')memShut();shown=p;for(const b of side.querySelectorAll('.nav[data-k]')){const on=b.dataset.k===p;b.classList.toggle('on',on);on?b.setAttribute('aria-current','page'):b.removeAttribute('aria-current')}root.dataset.page=p;scope(()=>clear(main).append(P[p]()));if(p!=='studio')talk.append(pracBox);main.scrollTop=0;place()})
 store.on('talk',v=>{root.classList.toggle('notalk',!v);$('.talkb',top).setAttribute('aria-pressed',v);place();if(v)end()});store.on('side',()=>place(),false);addEventListener('resize',()=>{fold();place(true)})
 function quality(){const p=gaming&&store.get('savegame')?'gaming':store.get('preset');if(p!==spirit.presetName)spirit.preset(p);root.classList.toggle('light',p==='low'||p==='gaming');spirit.density(store.get('density')/100)}for(const k of['preset','density','savegame'])store.on(k,quality)
 store.on('font',v=>{root.style.setProperty('--fs',v/100);root.style.zoom=v/100;place()});store.on('calm',v=>{root.classList.toggle('calm',v);spirit.calm(v)});store.on('bright',v=>root.classList.toggle('bright',v))
 /* ---- small window that stays on top ---- */
 const popOut=async()=>{if(pip){pip.close();return}if(!window.documentPictureInPicture){toast('This browser cannot keep her on top. Chrome or Edge can.',{icon:'warn'});return}try{pip=await documentPictureInPicture.requestWindow({width:360,height:200});const s=pip.document.body.style;s.margin='0';s.background='#070a16';s.overflow='hidden';canvas.style.width='100vw';canvas.style.height='100vh';canvas.style.display='block';pip.document.body.append(canvas);const f=()=>spirit.place([.5,.5],[pip.innerWidth*.5,pip.innerHeight*.28],true);f();pip.addEventListener('resize',f);pip.addEventListener('pagehide',()=>{canvas.style.width=canvas.style.height=canvas.style.display='';pip=null;stage.append(canvas);place(true)});spirit.hidden=false;canvas.style.opacity='';spirit.kick()}catch{pip=null;toast('The small window could not be opened.',{icon:'warn'})}}
 addEventListener('keydown',e=>{const c=e.ctrlKey||e.metaKey,k=e.key.toLowerCase();if(c&&!e.altKey&&k==='j'){e.preventDefault();store.flip('talk')}else if(c&&k==='b'){e.preventDefault();store.flip('side')}else if(e.altKey&&!c&&(k==='1'||k==='2')){e.preventDefault();go(k==='1'?'home':'settings')}else if(e.key==='Escape'){if(openP)shutP();else link.send('interrupt')}else if(e.key==='/'&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)&&store.get('page')==='home'){e.preventDefault();inp.focus()}})
 drawTop();label();place(true);spirit.start();link.open()
}
