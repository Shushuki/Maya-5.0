const isResults = url=>/^https:\/\/(?:www\.)?google\.(?:com|no)\/search\?/.test(url||'')
async function choose({position,page},sender){
  if(page && sender.url==='http://127.0.0.1:8766/' && sender.tab && sender.frameId===0){
    if(['dm_read','dm_put','dm_send'].includes(page.action))return dmAction(page,sender)
    if(!['click','menu','page','list','back','top','bottom','down','up','cheapest','lowest','product','price','focus','search','google','google_type','google_submit','google_open','site_search'].includes(page.action))return {status:'blocked'}
    if(page.action==='site_search'||page.action==='google'&&['any','page'].includes(page.where)){
      // "Search for coils on Red Juice" means that shop when it is the page in front.
      const tab=await targetTab(sender)
      let text=page.text
      if(!isGoogle(tab?.url)){
        const named=/^(.+) (?:on|at|in) (?:the )?([\p{L}\d .-]{3,40}?)(?: (?:website|site|shop|store))?$/iu.exec(text||'')
        const host=hostOf(tab?.url||'')?.hostname.replace(/^www\./,'').replace(/[^a-z0-9]/g,'')
        const is=named&&host?.startsWith(named[2].toLowerCase().replace(/[^a-z0-9]/g,''))
        if(is)text=named[1]
        if(is||page.action==='site_search')return siteAction({action:'submit',text},sender)
      }else if(page.action==='site_search')return googleAction({action:'google',text},sender)
    }
    if(['google','google_type'].includes(page.action)&&['page','maybe'].includes(page.where)){
      // The page in front comes first when it has a search box of its own.
      const front=await frontTab(sender),tab=await targetTab(sender)
      const ready=page.where==='page'||front&&(await browser.windows.get(front.windowId)).focused
      if(ready&&tab&&!isGoogle(tab.url)){
        const done=await siteAction({action:page.action==='google'?'submit':'search',text:page.text},sender)
        if(done.status==='ok')return done
        // Say so, instead of letting the model try the keyboard on a page it cannot reach.
        if(page.where==='maybe'&&done.status==='attach'&&tab.id===front?.id)return done
      }
      page={...page,where:page.where==='page'?'any':'maybe'}
    }
    if(page.action==='google_submit'){
      const front=await frontTab(sender)
      if(front?.id!==sender.tab.id&&!isGoogle(front?.url)){
        const done=await siteAction({action:'submit',text:''},sender)
        return done.status==='ok'?done:{status:'not_google'}
      }
    }
    if(page.action==='google_open'){
      const front=await frontTab(sender)
      if(!front||front.id===sender.tab.id||!(await browser.windows.get(front.windowId)).focused)return {status:'not_google'}
      if(!isGoogle(front.url)){
        // "Open VooPoo coils" on a shop is a link there. Otherwise the request goes on as before.
        const done=await siteAction({action:'click',text:page.text},sender)
        return done.status==='ok'?done:{status:'not_google'}
      }
      return googleClick(front,page.text,sender)
    }
    if(page.action==='click'){
      const tab=await targetTab(sender)
      if(isGoogle(tab?.url))return googleClick(tab,page.text,sender)
    }
    if(page.where==='here'&&!(await searchBoxIsGoogle(sender))){
      return siteAction({action:'submit',text:page.text},sender)
    }
    if(page.action.startsWith('google'))return googleAction(page,sender)
    if(['focus','search'].includes(page.action)&&await searchBoxIsGoogle(sender))
      return googleAction({action:page.action==='search'?'google_type':'google_focus',text:page.text},sender)
    return siteAction(page,sender)
  }
  if(sender.url!=='http://127.0.0.1:8766/' || !sender.tab || sender.frameId!==0 ||
     !Number.isInteger(position) || position<1 || position>10)return 'unavailable'
  const selected=await frontTab(sender)
  if(!selected)return 'missing'
  const windowId=selected.windowId
  let tab=selected
  if(selected.id===sender.tab.id){
    tab=await pickGoogle(sender,selected,isResults)
    if(!tab)return 'missing'
  }
  if(!isResults(tab.url))return 'missing'
  try{
    const choice=await browser.tabs.sendMessage(tab.id,{position,expected:tab.url},{frameId:0})
    if(!choice || choice.state!=='ok')return choice?.state||'unavailable'
    const dest=new URL(choice.url)
    if(!['http:','https:'].includes(dest.protocol)||dest.username||dest.password)return 'absent'
    const latest=await browser.tabs.get(tab.id)
    const [active]=await browser.tabs.query({windowId,active:true})
    if(latest.url!==tab.url || active?.id!==selected.id)return 'changed'
    await browser.tabs.update(tab.id,{active:true,url:dest.href})
    return 'opened'
  }catch{return 'unavailable'}
}
// The visible page decides. From the HUD, a connected store keeps priority over a background Google tab.
async function searchBoxIsGoogle(sender){
  const front=await frontTab(sender)
  if(front?.id!==sender.tab.id)return isGoogle(front?.url)
  const link=connected.get(sender.tab.windowId)
  if(link)return isGoogle((await browser.tabs.get(link.id)).url)
  return !!(await pickGoogle(sender,front))
}
browser.runtime.onMessage.addListener(choose)
