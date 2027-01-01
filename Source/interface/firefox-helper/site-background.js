// Bind one tab and one HTTPS origin per window. Never enumerate unrelated tab contents.
const connected=new Map()
const off=new Map() // tabs the user switched off by hand
const hostOf=url=>{
  try{const u=new URL(url);return u.protocol==='https:'&&!u.username&&!u.password&&!u.port?u:null}catch{return null}
}
async function allowed(url){
  const u=hostOf(url)
  return !!u&&await browser.permissions.contains({origins:['https://'+u.hostname+'/*']})
}
const badge=(tabId,text)=>browser.browserAction.setBadgeText({tabId,text}).catch(()=>{})
function release(win){
  const old=connected.get(win)
  connected.delete(win)
  if(old)badge(old.id,'')
}
browser.browserAction.onClicked.addListener(async tab=>{
  const win=tab.windowId,old=connected.get(win)
  let origin
  try{
    const url=new URL(tab.url)
    if(url.protocol!=='https:'||url.username||url.password)throw Error()
    origin=url.origin
    if(old?.id===tab.id&&old.origin===origin){off.set(tab.id,origin);release(win);return}
    off.delete(tab.id)
    const granted=await browser.permissions.request({origins:['https://'+url.hostname+'/*']})
    if(!granted)throw Error()
    const fresh=await browser.tabs.get(tab.id)
    if(fresh.url!==tab.url||fresh.windowId!==win||!fresh.active)throw Error()
    release(win)
    connected.set(win,{id:tab.id,origin})
    await badge(tab.id,'ON')
  }catch{await badge(tab.id,'!')}
})
if(browser.menus){
  browser.menus.create({id:'all',title:'Allow Maya on all sites',contexts:['browser_action']})
  browser.menus.create({id:'none',title:'Stop allowing all sites',contexts:['browser_action']})
  browser.menus.onClicked.addListener(info=>{
    const all={origins:['https://*/*']}
    if(info.menuItemId==='all')browser.permissions.request(all)
    else if(info.menuItemId==='none')browser.permissions.remove(all)
  })
}
// The page in front. From the HUD: the connected tab, or else the page used last in that window.
async function targetTab(sender){
  const front=await frontTab(sender)
  if(!front||front.id!==sender.tab.id)return front
  const link=connected.get(front.windowId)
  if(link)return browser.tabs.get(link.id)
  return (await browser.tabs.query({windowId:front.windowId})).filter(t=>t.id!==front.id)
    .sort((a,b)=>(b.lastAccessed||0)-(a.lastAccessed||0))[0]
}
// Connect without a click only where the user already allowed the site in Firefox.
async function connection(sender){
  const tab=await targetTab(sender)
  if(!tab)return null
  const win=tab.windowId,link=connected.get(win)
  if(link?.id===tab.id)return {win,link}
  const u=hostOf(tab.url)
  if(!u||off.get(tab.id)===u.origin||!(await allowed(tab.url)))return null
  release(win)
  connected.set(win,{id:tab.id,origin:u.origin})
  badge(tab.id,'ON')
  return {win,link:connected.get(win)}
}
browser.tabs.onRemoved.addListener(id=>{
  off.delete(id)
  for(const [w,t] of connected)if(t.id===id)release(w)
})
browser.tabs.onUpdated.addListener((id,change,tab)=>{
  const t=connected.get(tab.windowId)
  if(t?.id!==id)return
  if(change.url&&new URL(change.url).origin!==t.origin)release(tab.windowId)
  else if(change.status==='complete')badge(id,'ON')
})
async function siteAction(page,sender){
  try{
    // Going back reads nothing from the page, so it needs no site permission.
    if(page.action==='back'){
      const tab=await targetTab(sender)
      if(!tab)return {status:'attach'}
      if(!tab.active)await browser.tabs.update(tab.id,{active:true})
      try{await browser.tabs.goBack(tab.id);return {status:'ok',detail:'Going back.'}}
      catch{return {status:'back_failed'}}
    }
    const found=await connection(sender)
    if(!found)return {status:'attach'}
    const {win,link:t}=found
    const [front]=await browser.tabs.query({active:true,windowId:win})
    if(!front||![sender.tab.id,t.id].includes(front.id))return {status:'changed'}
    const tab=await browser.tabs.get(t.id)
    if(tab.windowId!==win||!tab.url||new URL(tab.url).origin!==t.origin)return {status:'attach'}
    if(tab.status==='loading'){
      for(let n=0;n<12;n++){
        await new Promise(resolve=>setTimeout(resolve,100))
        const fresh=await browser.tabs.get(t.id)
        if(connected.get(win)!==t||fresh.url!==tab.url)return {status:'changed'}
        if(fresh.status!=='loading')break
        if(n===11)return {status:'loading'}
      }
    }
    if(front.id!==t.id)await browser.tabs.update(t.id,{active:true})
    async function matches(){
      const check=await browser.tabs.get(t.id)
      return connected.get(win)===t&&check.windowId===win&&check.active&&check.url===tab.url&&check.status!=='loading'
    }
    if(!(await matches()))return {status:'changed'}
    await browser.tabs.executeScript(t.id,{file:'/site.js',frameId:0,runAt:'document_idle'})
    if(!(await matches()))return {status:'changed'}
    const result=await browser.tabs.sendMessage(t.id,{siteAction:page,expected:tab.url},{frameId:0})
    if(result?.status==='navigate'){
      const dest=new URL(result.url)
      if(dest.protocol!=='https:'||dest.port||dest.username||dest.password)return {status:'blocked'}
      if(!(await matches()))return {status:'changed'}
      await browser.tabs.update(t.id,{url:dest.href})
      return {status:'ok',detail:result.said||'Opening '+result.detail+'.'}
    }
    return result||{status:'unavailable'}
  }catch{return {status:'unavailable'}}
}
