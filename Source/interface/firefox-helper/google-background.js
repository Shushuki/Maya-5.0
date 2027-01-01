// Search or type in a Google tab that is already open. Uses only the Google host permissions.
function isGoogle(url){
  try{
    const u=new URL(url||'')
    return u.protocol==='https:'&&!u.port&&/^(?:www\.)?google\.(?:com|no)$/.test(u.hostname)&&
      ['/','/search','/webhp','/imghp'].includes(u.pathname)
  }catch{return false}
}
async function frontTab(sender){
  const [front]=await browser.tabs.query({active:true,lastFocusedWindow:true})
  if(front)return front
  return (await browser.tabs.query({active:true,windowId:sender.tab.windowId}))[0]
}
// Best match first: the page in front, then one showing in another window, then the latest used.
async function pickGoogle(sender,front,test=isGoogle){
  const tabs=(await browser.tabs.query({})).filter(t=>test(t.url)&&!!t.incognito===!!sender.tab.incognito)
  const score=t=>[Number(t.id===front?.id),Number(!!t.active),t.lastAccessed||0]
  return tabs.sort((a,b)=>{
    const x=score(a),y=score(b)
    return y[0]-x[0]||y[1]-x[1]||y[2]-x[2]
  })[0]
}
// Runs inside the Google page. text===null only reads the box.
function googleBox(text){
  const box=Array.from(document.querySelectorAll('textarea[name=q],input[name=q]')).find(e=>
    e.type!=='hidden'&&!e.disabled&&!e.readOnly&&e.getClientRects().length&&getComputedStyle(e).visibility==='visible')
  if(!box)return {status:'no_search'}
  if(text===null)return {status:'ok',text:box.value.trim()}
  box.focus()
  if(text){
    const proto=box.tagName==='TEXTAREA'?HTMLTextAreaElement:HTMLInputElement
    Object.getOwnPropertyDescriptor(proto.prototype,'value').set.call(box,text)
    box.setSelectionRange(text.length,text.length)
    box.dispatchEvent(new Event('input',{bubbles:true}))
  }
  return {status:'ok'}
}
async function inGoogle(id,text){
  const [result]=await browser.tabs.executeScript(id,{code:'('+googleBox+')('+JSON.stringify(text)+')',frameId:0,runAt:'document_idle'})
  return result||{status:'unavailable'}
}
async function googleAction({action,text='',where='any'},sender){
  try{
    if(typeof text!=='string'||text.length>200)return {status:'blocked'}
    const front=await frontTab(sender)
    if(where!=='any'&&where!=='here'){
      if(!isGoogle(front?.url)&&front?.id!==sender.tab.id)return {status:'not_google'}
      if(where==='maybe'&&!(await browser.windows.get(front.windowId)).focused)return {status:'not_google'}
    }
    const tab=await pickGoogle(sender,front)
    if(!tab&&(action!=='google'||where!=='any'))return {status:'not_google'}
    if(action==='google_type'||action==='google_focus'){
      if(!tab.active)await browser.tabs.update(tab.id,{active:true})
      const done=await inGoogle(tab.id,action==='google_type'?text:'')
      if(done.status!=='ok')return done
      return {status:'ok',detail:action==='google_type'?'Typed '+text+' into Google.':'Google search box selected.'}
    }
    if(action==='google_submit'){
      const box=await inGoogle(tab.id,null)
      if(box.status!=='ok')return box
      text=box.text
      if(!text)return {status:'no_text'}
    }
    if(!text)return {status:'no_text'}
    const dest=new URL('/search',tab?tab.url:'https://www.google.com/')
    dest.searchParams.set('q',text)
    if(!tab){
      await browser.tabs.create({url:dest.href,windowId:sender.tab.windowId})
      return {status:'ok',detail:'No Google tab was open, so I opened one for '+text+'.'}
    }
    // Stay on Images, News or Videos if that is what the tab shows.
    const old=new URL(tab.url).searchParams
    if(old.get('tbm'))dest.searchParams.set('tbm',old.get('tbm'))
    if(['2','7'].includes(old.get('udm')))dest.searchParams.set('udm',old.get('udm'))
    await browser.tabs.update(tab.id,{active:true,url:dest.href})
    return {status:'ok',detail:'Searching Google for '+text+'.'}
  }catch{return {status:'unavailable'}}
}

// Runs inside the Google page: find a result, or one of Google's own tabs, by its name.
function googleLinks(text){
  const plain=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/\p{M}/gu,'').replace(/['’]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim()
  const shown=e=>e.getClientRects().length&&getComputedStyle(e).visibility==='visible'&&!e.closest('[hidden],[aria-hidden="true"]')
  text=text.replace(/ on (?:the )?google(?: page| results?)?$/i,'')
  const key=plain(text)
  if(!key)return {status:'missing'}
  const groups=[['images','image','pictures','bilder'],['news','nyheter'],['videos','video','videoer'],['shopping','products','produkter'],['all','alle','web','nett'],['books','boker','bøker'].map(plain)]
  const same=groups.find(g=>g.includes(key))||[key]
  if(location.pathname==='/search')for(const a of document.querySelectorAll('[role=navigation] a[href],#hdtb a[href]')){
    const u=new URL(a.href)
    if(u.origin===location.origin&&u.pathname==='/search'&&shown(a)&&same.includes(plain(a.innerText)))return {status:'ok',url:u.href,title:a.innerText.trim()}
  }
  const scope=document.querySelector('#rso')||document.querySelector('#search')||document.querySelector('main,[role="main"]')
  const found=[]
  for(const h of scope?scope.querySelectorAll('h3,[role="heading"][aria-level="3"]'):[]){
    const a=h.closest('a[href]')||h.querySelector('a[href]')
    if(!a||!h.textContent.trim()||!shown(h)||a.closest('[data-text-ad],[data-ad-slot],[data-ta-slot],#tads,#tadsb,[data-ad-client],aside,nav'))continue
    let u
    try{
      u=new URL(a.href)
      if(u.hostname===location.hostname&&u.pathname==='/url')u=new URL(u.searchParams.get('q')||u.searchParams.get('url'))
    }catch{continue}
    if(!['http:','https:'].includes(u.protocol)||u.username||u.password||u.hostname===location.hostname||
       /(^|\.)(googleadservices\.com|doubleclick\.net)$/.test(u.hostname))continue
    const title=h.textContent.trim(),t=plain(title)
    // "red juice" is also RedJuice and redjuice.co.uk
    const joined=key.replace(/ /g,''),close=joined.length>=5
    const score=t===key?4:(' '+t+' ').includes(' '+key+' ')||close&&t.replace(/ /g,'').includes(joined)?3:plain(u.hostname).split(' ').includes(key)||close&&u.hostname.replace(/[^a-z0-9]/g,'').includes(joined)||u.hostname.replace(/^www\./,'')===text.toLowerCase().trim()?2:
      key.split(' ').length>1&&key.split(' ').every(w=>(' '+t+' ').includes(' '+w+' '))?1:0
    found.push({title,url:u.href,score})
  }
  const best=found.reduce((a,b)=>b.score>(a?.score||0)?b:a,null)
  return best?.score?{status:'ok',url:best.url,title:best.title}:{status:'missing',options:found.slice(0,4).map(f=>f.title.slice(0,48))}
}
async function googleClick(tab,text,sender){
  try{
    if(typeof text!=='string'||!text||text.length>200)return {status:'blocked'}
    if(/^(?:google )?(?:search|søk)$/i.test(text.trim()))return googleAction({action:'google_submit'},sender)
    const [hit]=await browser.tabs.executeScript(tab.id,{code:'('+googleLinks+')('+JSON.stringify(text)+')',frameId:0,runAt:'document_idle'})
    if(hit?.status!=='ok')return hit||{status:'unavailable'}
    const dest=new URL(hit.url),now=await browser.tabs.get(tab.id)
    if(!['http:','https:'].includes(dest.protocol)||dest.username||dest.password)return {status:'blocked'}
    if(now.url!==tab.url)return {status:'changed'}
    await browser.tabs.update(tab.id,{active:true,url:dest.href})
    return {status:'ok',detail:'Opening '+hit.title.slice(0,90)+'.'}
  }catch{return {status:'unavailable'}}
}
