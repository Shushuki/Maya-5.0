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
