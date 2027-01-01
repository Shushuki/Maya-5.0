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
