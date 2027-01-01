if(location.origin==='http://127.0.0.1:8766' && location.pathname==='/'){
  const reply = data=>window.postMessage(JSON.stringify({jarvisLinkReply:data}),location.origin)
  window.addEventListener('message',async e=>{
    if(e.source!==window || e.origin!==location.origin || typeof e.data!=='string')return
    if(e.data==='jarvisLinkHello'){reply({state:'ready',site:true,google:true,search:true,shop:true,page:true});return}
    let req
    try{req=JSON.parse(e.data).jarvisLinkRequest}catch{return}
    if(!req || !/^[a-f0-9]{32}$/.test(req.id) || (!req.page&&!Number.isInteger(req.position)))return
    try{
      const state=await browser.runtime.sendMessage(req.page?{page:req.page}:{position:req.position})
      reply({state,id:req.id})
    }catch{reply({state:'unavailable',id:req.id})}
  })
  // Announce at once, so a HUD that is already open needs no refresh.
  reply({state:'ready',site:true,google:true,search:true,shop:true,page:true})
}
