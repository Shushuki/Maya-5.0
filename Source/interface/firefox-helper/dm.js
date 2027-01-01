// Runs in the extension's isolated world, only in a conversation on Instagram or Messenger, and only after a command.
// The class names of these sites change all the time, so this looks at roles and at where things are on the page.
(()=>{
 if(globalThis.mayaDmInstalled)return
 globalThis.mayaDmInstalled=true
 const norm=s=>String(s||'').normalize('NFC').replace(/[\u200b\u200c\ufeff]/g,'').replace(/\s+/g,' ').trim()
 const wait=ms=>new Promise(done=>setTimeout(done,ms))
 const shown=e=>{
  const r=e.getBoundingClientRect(),style=getComputedStyle(e)
  return r.width>2&&r.height>2&&style.visibility==='visible'&&style.opacity!=='0'
 }
 // The address of one conversation. Without it only the list is open.
 const thread=()=>(/^\/direct\/t\/[^/]+|^\/messages\/(?:e2ee\/)?t\/[^/]+|^\/(?:e2ee\/)?t\/[^/]+/.exec(location.pathname)||[''])[0]
 // Emoji are often pictures
 function words(e){
  if(e.nodeType===3)return e.data
  if(e.nodeType!==1)return ''
  if(e.tagName==='IMG')return e.alt||''
  if(e.tagName==='BR')return ' '
  return Array.from(e.childNodes,words).join('')
 }
 function field(){
  const boxes=[...document.querySelectorAll('[contenteditable=true][role=textbox],[contenteditable=true][data-lexical-editor]')].filter(shown)
  const main=boxes.filter(e=>e.closest('[role=main],main'))
  return (main.length?main:boxes).sort((a,b)=>b.getBoundingClientRect().bottom-a.getBoundingClientRect().bottom)[0]
 }
 // The part with the messages, and the pane around it with the name on top
 function place(box){
  for(let pane=box.parentElement;pane&&pane!==document.documentElement;pane=pane.parentElement){
   const lists=[...pane.querySelectorAll('*')].filter(e=>{
    if(e.contains(box)||e.clientHeight<120)return false
    return e.matches('[role=grid],[role=log]')||/^(?:auto|scroll|overlay)$/.test(getComputedStyle(e).overflowY)
   })
   // The first one that stands above the box. The list with all chats stands beside it.
   const b=box.getBoundingClientRect()
   const list=lists.find(e=>{const r=e.getBoundingClientRect();return r.left<b.right&&r.right>b.left&&r.top<b.top})
   if(list)return {pane,list}
  }
  return null
 }
 const leaves=root=>[...root.querySelectorAll('[dir=auto]')].filter(e=>!e.querySelector('[dir=auto]')&&norm(words(e))&&shown(e))
 const NOTE=/^(?:seen(?: by .*| .*ago| just now)?|sent(?: .*ago| just now)?|delivered|edited|sett(?: av .*)?|sendt(?: for .*)?|levert|redigert|you (?:sent|replied|unsent).*|du (?:sendte|svarte).*|enter|unread messages?)$/i
 function read(){
  const at=thread()
  if(!at)return {status:'no_chat'}
  const box=field(),found=box&&place(box)
  if(!found)return {status:'unreadable'}
  const {pane,list}=found,frame=list.getBoundingClientRect(),rows=[]
  for(const e of leaves(list)){
   if(box.contains(e))continue
   const text=norm(words(e)).slice(0,1500),r=e.getBoundingClientRect()
   const left=r.left-frame.left,right=frame.right-r.right
   // Times and notices stand in the middle
   if(NOTE.test(text)||Math.abs(left-right)<frame.width*.06&&text.length<60)continue
   rows.push({me:right<left,text,top:r.top})
  }
  if(!rows.length)return {status:'unreadable'}
  // Some lists are built from the bottom up
  rows.sort((a,b)=>a.top-b.top)
  const label=[list,...list.querySelectorAll('[aria-label]')].map(e=>/(?:conversation|chat|samtale\w*)(?: titled)? (?:with|med) (.+)/i.exec(e.getAttribute('aria-label')||'')).find(Boolean)
  const head=leaves(pane).find(e=>e.getBoundingClientRect().bottom<=frame.top+2)
  return {status:'ok',thread:at,who:norm(label?label[1]:head?words(head):'').slice(0,60),rows:rows.slice(-30).map(({me,text})=>({me,text}))}
 }
 async function settled(box,text){
  for(let n=0;n<8;n++){await wait(60);if(norm(words(box))===text)return !/^\s*\n/.test(box.innerText)}
  return false
 }
 async function put(text){
  const box=field()
  if(!box)return {status:'no_box'}
  const now=norm(words(box))
  if(now===text)return {status:'ok'}
  if(now)return {status:'box_full'}          // something the user is writing
  box.focus()
  const range=document.createRange(),chosen=getSelection()
  range.selectNodeContents(box.querySelector('p')||box);range.collapse(false)
  chosen.removeAllRanges();chosen.addRange(range)
  await wait(30)
  document.execCommand('insertText',false,text)
  return {status:await settled(box,text)?'ok':'not_inserted'}
 }
 const SEND=/^(?:send|send message|press enter to send|send melding|trykk (?:på )?enter for å sende)$/i
 async function send(text){
  const box=field()
  if(!box||norm(words(box))!==text)return {status:'changed'}
  let button
  for(let area=box.parentElement,up=0;area&&up<10&&!button;area=area.parentElement,up++){
   const hits=[...area.querySelectorAll('button,[role=button]')].filter(e=>shown(e)&&!e.matches(':disabled,[aria-disabled=true]')&&
    [e.getAttribute('aria-label'),words(e),e.querySelector('[aria-label]')?.getAttribute('aria-label'),e.querySelector('title')?.textContent].some(n=>SEND.test(norm(n))))
   if(hits.length>1)return {status:'no_send'}
   button=hits[0]
  }
  if(!button)return {status:'no_send'}
  button.click()
  for(let n=0;n<25;n++){await wait(100);const left=field();if(left&&!norm(words(left)))return {status:'ok'}}
  return {status:'unsure'}
 }
 browser.runtime.onMessage.addListener(msg=>{
  const ask=msg?.dmAction
  if(!ask)return
  if(ask.action==='dm_read')return Promise.resolve(read())
  const text=ask.text
  if(typeof text!=='string'||!text||text.length>1000||text!==norm(text))return Promise.resolve({status:'blocked'})
  if(!ask.thread||ask.thread!==thread())return Promise.resolve({status:'changed'})
  return ask.action==='dm_put'?put(text):ask.action==='dm_send'?send(text):Promise.resolve({status:'blocked'})
 })
})()
