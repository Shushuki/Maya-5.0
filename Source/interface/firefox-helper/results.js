function findResult({position,expected}){
  if(expected!==location.href || location.pathname!=='/search')return {state:'changed'}
  if(!Number.isInteger(position)||position<1||position>10)return {state:'absent'}
  const seen=new Set()
  const scope=document.querySelector('#rso')||document.querySelector('#search')||document.querySelector('main,[role="main"]')
  if(!scope)return {state:'missing'}
  for(const heading of scope.querySelectorAll('h3,[role="heading"][aria-level="3"]')){
    const link=heading.closest('a[href]')||heading.querySelector('a[href]')
    if(!link || !heading.textContent.trim() || !heading.getClientRects().length ||
       getComputedStyle(heading).visibility!=='visible')continue
    if(link.closest('[hidden],[aria-hidden="true"],[data-text-ad],[data-ad-slot],[data-ta-slot],#tads,#tadsb,[data-ad-client],aside,nav'))continue
    let u
    try{
      u=new URL(link.href)
      if(/^(www\.)?google\.(com|no)$/.test(u.hostname) && u.pathname==='/url'){
        u=new URL(u.searchParams.get('q')||u.searchParams.get('url'))
      }
    }catch{continue}
    if(!['http:','https:'].includes(u.protocol)||u.username||u.password||
       /(^|\.)(googleadservices\.com|doubleclick\.net)$/.test(u.hostname)||
       /^\/(?:aclk|pagead)(\/|$)/.test(u.pathname)||
       (/^(www\.)?google\.(com|no)$/.test(u.hostname)&&['/search','/url'].includes(u.pathname)))continue
    if(seen.has(u.href))continue
    seen.add(u.href)
    if(seen.size===position)return {state:'ok',url:u.href}
  }
  return {state:'absent'}
}
browser.runtime.onMessage.addListener(request=>request.siteAction?undefined:Promise.resolve(findResult(request)))
