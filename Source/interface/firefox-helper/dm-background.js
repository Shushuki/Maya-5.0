// The open conversation on Instagram or Messenger: read it, put an approved reply in its box, send it. Only when Maya's own page asks.
// Uses the same permission as every other site: the button of the helper, or "Allow Maya on all sites".
const isDm=url=>{
  const u=hostOf(url||'')
  if(!u)return false
  const host=u.hostname.replace(/^www\./,'')
  return host==='instagram.com'||host==='messenger.com'||host==='facebook.com'&&u.pathname.startsWith('/messages')
}
// The page in front. From the HUD: the conversation that was used last. Firefox hides the address of sites that are not allowed.
async function dmTab(sender){
  const front=await frontTab(sender)
  if(front&&front.id!==sender.tab.id)return isDm(front.url)?front:null
  return (await browser.tabs.query({})).filter(t=>isDm(t.url)&&!!t.incognito===!!sender.tab.incognito)
    .sort((a,b)=>(b.lastAccessed||0)-(a.lastAccessed||0))[0]||null
}
async function dmAction(page,sender){
  try{
    const reading=page.action==='dm_read'
    const tab=reading?await dmTab(sender):await browser.tabs.get(page.tab)
    if(!tab||!isDm(tab.url)||off.get(tab.id)===new URL(tab.url).origin||!(await allowed(tab.url)))return {status:reading?'not_dm':'changed'}
    if(tab.status==='loading')return {status:'loading'}
    // Reading leaves the tabs as they are. A reply is only filled in where the user can see it.
    if(!reading&&!tab.active)await browser.tabs.update(tab.id,{active:true})
    await browser.tabs.executeScript(tab.id,{file:'/dm.js',frameId:0,runAt:'document_idle'})
    const result=await browser.tabs.sendMessage(tab.id,{dmAction:{action:page.action,thread:page.thread,text:page.text}},{frameId:0})
    return result?{...result,tab:tab.id}:{status:'unavailable'}
  }catch{return {status:page.action==='dm_send'?'unsure':'unavailable'}}
}
