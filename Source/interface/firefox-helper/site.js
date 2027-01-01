// Runs in the extension's isolated world, only on a connected page.
(()=>{
 if(globalThis.jarvisSiteInstalled)return
 globalThis.jarvisSiteInstalled=true
 const ok=detail=>({status:'ok',detail}), fail=status=>({status})
 const norm=s=>String(s||'').normalize('NFKC').replace(/\s+/g,' ').trim()
 const fold=s=>norm(s).toLowerCase().replace(/[\s›»▾▼⌄→]+$/g,'')
 const visible=e=>{
  if(!e||!e.getClientRects().length||e.closest('[hidden],[inert],[aria-hidden=true],template'))return false
  const style=getComputedStyle(e),r=e.getBoundingClientRect()
  return style.visibility==='visible'&&style.opacity!=='0'&&r.width>0&&r.height>0&&r.right>0&&r.left<innerWidth
 }
 const all=(q,root=document)=>Array.from(root.querySelectorAll(q)).filter(visible)
 const name=e=>norm(e.innerText||e.getAttribute('aria-label')||e.title||e.querySelector('img')?.alt).slice(0,120)
 const nav='nav,header,[role=navigation],[role=menu],[role=menubar],.menu,.navbar'
 const controls='a[href],button,summary,[role=link],[role=button],[role=menuitem],[role=tab]'
 const risky=/(?:^|[^a-zæøå])(?:checkout|check out|pay|purchase|buy|order|delete|remove|submit|send|confirm|logout|log out|sign out|subscribe|unsubscribe|accept|reject|download|add to (?:bag|cart|basket)|add-to-cart|betaling|kjøp|betal|slett|bekreft|bestill|logg ut|legg i handlekurv|kassen)(?:$|[^a-zæøå])/i
 // Product links must stay on the site. A link the user names may lead elsewhere.
 const site=h=>{
  const p=h.split('.')
  return p.slice(p.length>2&&p.at(-1).length===2&&p.at(-2).length<=3?-3:-2).join('.')
 }
 function href(e,anywhere=false){
  if(!e.matches('a[href]')||e.hasAttribute('download'))return null
  try{
   const u=new URL(e.href)
   if(u.protocol!=='https:'||(!anywhere&&u.origin!==location.origin&&(u.port||site(u.hostname)!==site(location.hostname)))||u.username||u.password||risky.test(decodeURIComponent(u.pathname+u.search)))return null
   return u.href
  }catch{return null}
 }
 function choose(e,title){
  if(!visible(e)||e.matches(':disabled,[aria-disabled=true]')||risky.test([title,name(e),e.getAttribute('aria-label'),e.title].join(' ')))return fail('blocked')
  const url=href(e,true)
  if(url&&url.split('#')[0]!==location.href.split('#')[0])return {status:'navigate',url,detail:title}
  if(e.matches('a')&&!url)return fail('blocked')
  const spot=url&&decodeURIComponent(new URL(url).hash.slice(1))
  if(spot&&document.getElementById(spot)){e.click();return ok('Opening '+title+'.')}
  if(e.closest('form')||e.matches('input,[type=submit],[type=reset]'))return fail('blocked')
  if(!e.matches('summary,[aria-expanded],[aria-haspopup],[role=tab],[role=menuitem]')&&!e.closest(nav))return fail('blocked')
  e.scrollIntoView({block:'nearest'})
  e.click()
  return ok('Selected '+title+'.')
 }
const words=s=>fold(s).normalize('NFKD').replace(/\p{M}/gu,'').replace(/['’]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim()
 const groups=[
  ['shop','store','butikk','nettbutikk','webshop','online store','shop now','shop all'],
  ['products','all products','produkter'],['clothing','clothes','apparel','klær'],
  ['about','about us','om oss'],['contact','contact us','kontakt','kontakt oss'],
  ['support','help','kundeservice'],['menu','main menu','open menu','navigation menu','meny'],
  ['home','homepage','home page','hjem','forside'],['search','open search','søk']
 ].map(g=>g.map(words))
 function typo(a,b){
  if(Math.min(a.length,b.length)<5||a[0]!==b[0]||Math.abs(a.length-b.length)>1||/\d/.test(a+b))return false
  let i=0
  while(i<a.length&&a[i]===b[i])i++
  if(a.length===b.length)return a.slice(i+1)===b.slice(i+1)||
    (a[i]===b[i+1]&&a[i+1]===b[i]&&a.slice(i+2)===b.slice(i+2))
  return a.length>b.length?a.slice(i+1)===b.slice(i):b.slice(i+1)===a.slice(i)
 }
 // Speech recognition slips such as "command" for "Commons". Links only, and only a single best match.
 function near(a,b){
  if(Math.min(a.length,b.length)<5||a[0]!==b[0]||/\d/.test(a+b))return false
  let row=Array.from({length:b.length+1},(_,i)=>i)
  for(let i=1;i<=a.length;i++){
   const next=[i]
   for(let j=1;j<=b.length;j++)next[j]=Math.min(row[j]+1,next[j-1]+1,row[j-1]+(a[i-1]!==b[j-1]))
   row=next
  }
  return 1-row[b.length]/Math.max(a.length,b.length)>=.7
 }
 function rank(key,label,menu,link){
  if(!label)return 0
  if(label===key||label.replace(/ /g,'')===key.replace(/ /g,''))return 5
  if(risky.test(key)||risky.test(label))return 0
  if(groups.some(g=>g.includes(key)&&g.includes(label)))return 4
  if(!(menu||link)||label.length>(menu?55:90))return 0
  if(key.length>=4&&(' '+label+' ').includes(' '+key+' '))return 3
  if(typo(key,label))return 2
  if(link&&near(key,label))return 1
  return 0
 }
 function click(text){
  // "English category on Wikipedia": drop the site name when it is this site.
  const at=/^(.+?)(?: (?:category|tab|button|link|menu))? on (?:the )?([\p{L}\d.-]+)(?: (?:website|web page|page|site))?$/iu.exec(text)
  if(at&&location.hostname.split('.').concat(location.hostname).includes(at[2].toLowerCase()))text=at[1]
  const key=words(text)
  if(!key)return fail('missing')
  if(risky.test(key))return fail('blocked')
  const available=all(controls).filter(e=>!e.matches(':disabled,[aria-disabled=true]'))
  const ranked=available.map(e=>{
   const menu=!!e.closest(nav)
   const labels=[name(e),norm((e.innerText||'').trim().split('\n')[0]),e.getAttribute('aria-label'),e.title,e.querySelector('img')?.alt]
   const score=Math.max(...labels.filter(Boolean).map(n=>rank(key,words(n),menu,!!href(e,true))),0)
   return {e,score:score?score*2+Number(menu):0}
  })
  const high=ranked.reduce((v,r)=>Math.max(v,r.score),0)
  let items=ranked.filter(r=>high&&r.score===high).map(r=>r.e)
  if(items.length>1){
   const near=items.filter(e=>{const r=e.getBoundingClientRect();return r.bottom>0&&r.top<innerHeight})
   if(near.length)items=near
  }
  const options=els=>[...new Set(els.map(name).filter(n=>n&&!risky.test(n)&&n.length<=48))].slice(0,4)
  if(!items.length)return {status:'missing',options:options(available.filter(e=>e.closest(nav)))}
  if(items.length>1){
   const dest=href(items[0],true)
   if(!dest||items.some(e=>href(e,true)!==dest))return {status:'duplicate',options:options(items)}
  }
  const e=items[0]
  if(high<8&&!href(e,true)&&!e.matches('[aria-expanded],[aria-haspopup],summary,[role=tab]'))return fail('blocked')
  return choose(e,name(e)||text)
 }
 function searchBox(){
  const fields=all('input').filter(e=>!e.disabled&&!e.readOnly&&['text','search'].includes(e.type)&&
   (e.type==='search'||e.matches('[role=searchbox]')||e.closest('[role=search],search')||e.name==='q'||
    /(?:\bsearch|\bsøk|^q$|^query$)/i.test([e.name,e.id,e.placeholder,e.getAttribute('aria-label')].filter(Boolean).join(' '))))
  // Shops often have a second box for phones or for filtering a list. Prefer the main one at the top.
  const score=e=>{
   const r=e.getBoundingClientRect()
   return Number(r.bottom>0&&r.top<innerHeight)*4+Number(!!e.closest('header,[role=banner],[role=search],search'))*2+Math.min(r.width,1000)/1000
  }
  return fields.sort((a,b)=>score(b)-score(a))[0]
 }
 function fill(input,text){
  input.focus()
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,text)
  input.dispatchEvent(new Event('input',{bubbles:true}))
  input.dispatchEvent(new Event('change',{bubbles:true}))
 }
 // Run the site's own search. Only for a form that is nothing but a search form.
 function submit(text){
  const input=searchBox()
  if(!input)return fail('no_search')
  if(text&&text.length>200)return fail('blocked')
  if(text)fill(input,text)
  const query=norm(input.value)
  if(!query)return fail('no_text')
  const said='Searching '+location.hostname.replace(/^www\./,'')+' for '+query+'.'
  const form=input.form
  if(form){
   const others=Array.from(form.elements).filter(e=>e!==input&&visible(e)&&!e.matches('button,fieldset,output,select,[type=submit],[type=button],[type=image],[type=reset],[type=hidden],[type=checkbox],[type=radio]'))
   if(others.length||form.querySelector('[type=password],[type=email],[type=tel],[autocomplete^=cc-]'))return fail('blocked')
   let dest
   try{dest=new URL(form.getAttribute('action')||location.href,document.baseURI)}catch{return fail('blocked')}
   if(risky.test(dest.pathname))return fail('blocked')
   const button=form.querySelector('[type=submit],button:not([type]),[type=image]')
   if((form.getAttribute('method')||'get').toLowerCase()==='get'&&dest.protocol==='https:'&&input.name){
    const params=new URLSearchParams()
    for(const [k,v] of new FormData(form))if(typeof v==='string')params.append(k,v)
    if(button?.name&&button.type!=='image')params.append(button.name,button.value)
    dest.search=params
    dest.hash=''
    return {status:'navigate',url:dest.href,detail:query,said}
   }
   form.requestSubmit(button&&button.type!=='image'?button:undefined)
   return ok(said)
  }
  for(const type of ['keydown','keypress','keyup'])
   input.dispatchEvent(new KeyboardEvent(type,{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true,cancelable:true}))
  return ok(said)
 }
 function search(action,text){
  const input=searchBox()
  if(!input)return fail('no_search')
  input.focus()
  if(action==='focus')return ok('Search field selected.')
  if(!text||text.length>200)return fail('blocked')
  fill(input,text)
  return ok('Search text entered.')
 }
 function amount(card){
  const nodes=all('[itemprop=price],[data-price],.price,[class*="price" i],ins',card)
  const amounts=new Map()
  for(const e of nodes.length?nodes:[card]){
   if(e.closest('s,del,strike,[class*="old-price"],[class*="compare-at"]'))continue
   const copy=e.cloneNode(true)
   copy.querySelectorAll('s,del,strike,[hidden],[aria-hidden=true]').forEach(n=>n.remove())
   const s=norm(copy.textContent).replace(/(\d)\s+(?=\d{3}\b)/g,'$1')
   if(/\b(from|fra|monthly|month|per month|mnd)\b/i.test(s)||/\d\s*[-\u2013]\s*\d/.test(s))return null
   const money=/(NOK|SEK|DKK|USD|EUR|GBP|kr\.?|\$|€|£)\s*(\d[\d.,]*)|(\d[\d.,]*)\s*(NOK|SEK|DKK|USD|EUR|GBP|kr\.?|\$|€|£)/gi
   for(const m of s.matchAll(money)){
    let unit=(m[1]||m[4]).toUpperCase().replace('.','')
    unit=({'€':'EUR','£':'GBP'})[unit]||unit
    let n=(m[2]||m[3]).replace(/[.,]+$/,'')
    if(/[.,]\d{1,2}$/.test(n)){const i=Math.max(n.lastIndexOf('.'),n.lastIndexOf(','));n=n.slice(0,i).replace(/[.,]/g,'')+'.'+n.slice(i+1)}
    else n=n.replace(/[.,]/g,'')
    if(Number.isFinite(+n))amounts.set(unit+' '+n,{value:+n,unit,display:m[0]})
   }
  }
  return amounts.size===1?[...amounts.values()][0]:null
 }
 const MONEY=/(NOK|SEK|DKK|USD|EUR|GBP|kr\.?|\$|€|£)\s*(\d[\d.,]*)|(\d[\d.,]*)\s*(NOK|SEK|DKK|USD|EUR|GBP|kr\.?|\$|€|£)/i
 const number=raw=>{
  let n=raw.replace(/[.,]+$/,'')
  if(/[.,]\d{1,2}$/.test(n)){const i=Math.max(n.lastIndexOf('.'),n.lastIndexOf(','));return +(n.slice(0,i).replace(/[.,]/g,'')+'.'+n.slice(i+1))}
  return +n.replace(/[.,]/g,'')
 }
 // Styles are slow to read on big pages, so every element is looked at once per command.
 let crossed=new WeakMap()
 const struck=e=>{
  if(!e||e===document.body)return false
  if(!crossed.has(e))crossed.set(e,struck(e.parentElement)||
   e.matches('s,del,strike,[class*="strike" i],[class*="old-price" i],[class*="list-price" i],[class*="compare-at" i],[class*="was-price" i]')||
   getComputedStyle(e).textDecorationLine.includes('line-through'))
  return crossed.get(e)
 }
 // Text without crossed-out prices, also when old and new price share one element.
 function liveText(e){
  const walk=document.createTreeWalker(e,NodeFilter.SHOW_TEXT)
  let text=''
  while(walk.nextNode())if(!struck(walk.currentNode.parentElement))text+=walk.currentNode.data
  return norm(text)
 }
 // Smallest elements that hold one whole price, also when "£" and "5.99" are separate elements.
 function priceTags(){
  const found=[]
  const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT)
  const seen=new Set(),done=new Set()
  // Cheap first look: a price is short and has its currency within a few levels.
  const nearMoney=e=>{
   for(let up=0;up<5&&e;up++,e=e.parentElement){
    const raw=e.textContent
    if(raw.length>400)return false
    if(MONEY.test(raw.replace(/\s+/g,' ')))return true
   }
   return false
  }
  while(walk.nextNode()&&found.length<400){
   if(!/\d/.test(walk.currentNode.data))continue
   let e=walk.currentNode.parentElement
   if(!e||e.closest('script,style,noscript,select,nav,footer')||done.has(e))continue
   done.add(e)
   if(!nearMoney(e)||struck(e))continue
   for(let up=0;up<4&&e&&e.textContent.length<=400&&!MONEY.test(liveText(e));up++)e=e.parentElement
   if(!e||seen.has(e)||e.textContent.length>400||!visible(e))continue
   seen.add(e)
   const text=liveText(e).replace(/(\d)\s+(?=\d{3}\b)/g,'$1').replace(/(\d)\s*([.,])\s*(?=\d{2}\b)/g,'$1$2')
   // Bundle offers, savings and prices without tax are not what the product costs.
   if(text.length>40||/\b\d+\s*(?:for|x|stk|pk)\b|\b(?:each|save|saving|excl|ex\.? ?vat|ex\.? ?tax|eks|spar|from|fra|rrp|was|før|per|month|mnd)\b/i.test(text)||
      /\b(?:save|spar|rrp|was|før)\b/i.test(liveText(e.parentElement).slice(0,40).split(m0(text))[0]))continue
   const m=MONEY.exec(text)
   if(!m)continue
   let unit=(m[1]||m[4]).toUpperCase().replace('.','')
   unit=({'€':'EUR','£':'GBP'})[unit]||unit
   const value=number(m[2]||m[3])
   if(Number.isFinite(value))found.push({e,value,unit,display:m[0].trim(),plain:text===m[0].trim()})
  }
  return found
 }
 function m0(text){const m=MONEY.exec(text);return m?m[0]:text}
 // A product is the nearest box around a price that also holds a link. This needs no knowledge of the shop.
 function priced(){
  const boxes=new Map()
  // Note the links of every box once, instead of searching each box again.
  const inside=new Map(),target=new Map(),here=location.href.split('#')[0]
  for(const a of document.querySelectorAll('a[href]')){
   if(a.closest('header,nav,footer,[role=navigation]'))continue
   const to=href(a)
   if(!to||to.split('#')[0]===here)continue
   target.set(a,to)
   for(let n=a;n&&n!==document.body;n=n.parentElement)inside.has(n)?inside.get(n).push(a):inside.set(n,[a])
  }
  const usable=new Map()
  const use=a=>{if(!usable.has(a))usable.set(a,visible(a)&&!!(a.textContent.trim()||a.querySelector('img,picture')||name(a)));return usable.get(a)}
  const linksIn=box=>{const list=inside.get(box)||[];return list.length>60?list:list.filter(use)}
  for(const tag of priceTags()){
   let box=tag.e,links=[]
   for(let up=0;up<9&&box&&box!==document.body;up++){
    links=linksIn(box)
    if(links.length)break
    box=box.parentElement
   }
   if(!links.length||!box||box===document.body)continue
   // Grow while the box still holds the same product, so the picture and the title come along.
   const same=l=>new Set(l.map(a=>target.get(a).split(/[?#]/)[0])).size
   while(box.parentElement&&box.parentElement!==document.body){
    const wider=linksIn(box.parentElement)
    if(same(wider)>Math.max(1,same(links)))break
    box=box.parentElement;links=wider
   }
   if(box.closest('header,nav,footer'))continue
   if(!boxes.has(box))boxes.set(box,{links,tags:[]})
   boxes.get(box).tags.push(tag)
  }
  const rows=new Map()
  for(const [card,{links,tags}] of boxes){
   const count=a=>links.filter(b=>target.get(b).split(/[?#]/)[0]===target.get(a).split(/[?#]/)[0]).length+(a.querySelector('img,picture')?1:0)
   const link=links.reduce((a,b)=>count(b)>count(a)?b:a)
   const twins=links.filter(a=>target.get(a).split(/[?#]/)[0]===target.get(link).split(/[?#]/)[0])
   const title=twins.map(name).concat(twins.map(a=>norm(a.title||a.querySelector('img')?.alt))).filter(t=>t&&!/^\W*\d/.test(t)).sort((a,b)=>b.length-a.length)[0]
   if(!title||rows.has(target.get(link)))continue
   const live=tags.filter(t=>!struck(t.e))
   // The shop's own price is the largest one. Offers such as "3 for £9" and prices without tax are smaller.
   const size=t=>parseFloat(getComputedStyle(t.e).fontSize)+(t.plain?1:0)
   const main=live.length?live.reduce((a,b)=>size(b)>size(a)?b:a):null
   rows.set(target.get(link),{link,title:title.slice(0,90),card,price:main&&{value:main.value,unit:main.unit,display:main.display},prices:live.map(t=>t.value)})
  }
  // Shops show a picture of every product. Priced links without one are filters or adverts.
  const pictured=[...rows].filter(([,p])=>p.card.querySelector('img,picture'))
  return pictured.length?new Map(pictured):rows
 }
 // Hidden parts of a slider lie outside their frame.
 function clipped(e){
  const r=e.getBoundingClientRect(),x=(r.left+r.right)/2
  for(let n=e.parentElement;n&&n!==document.body;n=n.parentElement){
   if(getComputedStyle(n).overflowX==='visible')continue
   const f=n.getBoundingClientRect()
   if(x<f.left||x>f.right)return true
  }
  return false
 }
 const onScreen=e=>{const r=e.getBoundingClientRect();return Math.min(r.bottom,innerHeight)-Math.max(r.top,0)>Math.min(r.height,innerHeight)*.35}
 // Counting starts at the first product on the screen.
 function shelf(){
  const rows=products().filter(p=>!clipped(p.card)).sort((a,b)=>a.card.compareDocumentPosition(b.card)&Node.DOCUMENT_POSITION_FOLLOWING?-1:1)
  const from=rows.findIndex(p=>onScreen(p.card))
  return from>0?rows.slice(from):rows
 }
 function products(){
  const found=priced(),known=found.size>1?new Set([...found.values()].map(p=>p.card)):new Set()
  const cards=all('[itemtype*="schema.org/Product"],[data-product-id],[data-product-card],.product,.product-card,.product-item,.product-tile,product-card,li[class*="product" i],article,main [class*="productCard"]')
  const rows=new Map(found.size>1?found:[])
  for(const card of cards){
   if([...known].some(k=>k===card||k.contains(card)||card.contains(k)))continue
   if(card.closest('nav,footer,header,[role=navigation]'))continue
   const links=all('a[href]',card).filter(a=>href(a)&&!risky.test(name(a)))
   const head=all('[itemprop=name],.product-title,.product-name,h2,h3,h4',card)[0]
   const link=links.find(a=>head&&(head.contains(a)||a.contains(head)))||links.find(a=>/\/(products?|p|produkt)\//i.test(a.pathname))||links[0]
   if(!link||rows.has(href(link)))continue
   const title=(head?name(head):name(link)).slice(0,90)
   if(!title)continue
   const price=amount(card)
   if(!price&&card.matches('article')&&!/product|produkt/i.test(card.className+link.pathname))continue
   rows.set(href(link),{link,title,price,card,prices:price?[price.value]:[]})
   if(rows.size>150)break
  }
  return [...rows.values()]
 }
 function run({action,text,position}){
  crossed=new WeakMap()
  if(action==='page')return ok(norm(document.title).slice(0,140)+' on '+location.hostname)
  if(action==='click')return click(text)
  if(action==='menu'){
   const labels=[...new Set(all(controls).filter(e=>e.closest(nav)).map(name).filter(Boolean))]
   return labels.length?ok(labels.slice(0,14).join(', ')):fail('missing')
  }
  if(action==='search'||action==='focus')return search(action,text)
  if(action==='submit')return submit(text)
  if(['up','down','top','bottom'].includes(action)){
   const y=scrollY
   if(action==='top'||action==='bottom')window.scrollTo(0,action==='top'?0:document.documentElement.scrollHeight)
   else window.scrollBy(0,Math.round(innerHeight*.8)*(action==='down'?1:-1))
   return ok(y===scrollY?'No further movement detected.':'Scrolled '+action+'.')
  }
  if(!['list','product','price','cheapest','lowest'].includes(action))return fail('blocked')
  const rows=['list','product','price'].includes(action)?shelf():products()
  if(action==='product'&&!rows.length&&text==='image'){
   const pictures=all('a[href] img').filter(i=>i.width>=90&&i.height>=60&&onScreen(i)&&!clipped(i)&&!i.closest('header,nav,footer'))
   const picture=pictures[position-1]
   return picture?choose(picture.closest('a'),norm(picture.alt)||'picture '+position):fail('no_products')
  }
  if(!rows.length)return fail('no_products')
  if(action==='price'){
   const want=Number(text)
   if(!Number.isFinite(want))return fail('no_price')
   const near=v=>Math.abs(v-want)<.005||Number.isInteger(want)&&Math.floor(v)===want
   for(const test of [p=>p.price&&Math.abs(p.price.value-want)<.005,p=>p.prices.some(v=>Math.abs(v-want)<.005),p=>p.price&&near(p.price.value)]){
    let hits=rows.filter(test)
    if(hits.length>1){const seen=hits.filter(p=>onScreen(p.card));if(seen.length)hits=seen}
    if(hits.length===1)return choose(hits[0].link,hits[0].title)
    if(hits.length)return {status:'same_price',options:hits.slice(0,4).map(p=>(rows.indexOf(p)+1)+'. '+p.title.slice(0,40))}
   }
   return fail('no_price')
  }
  if(action==='list')return ok(rows.slice(0,10).map((r,i)=>(i+1)+'. '+r.title+' '+(r.price?.display||'')).join('; '))
  if(action==='product'){
   const r=rows[position-1]
   return r?choose(r.link,r.title):fail('no_products')
  }
  if(rows.length>150||rows.some(r=>!r.price)||new Set(rows.map(r=>r.price.unit)).size!==1)return fail('prices')
  const best=rows.reduce((a,b)=>b.price.value<a.price.value?b:a)
  if(action==='lowest')return choose(best.link,best.title)
  best.card.scrollIntoView({block:'center'})
  best.card.animate?.([{outline:'3px solid #00b5cf'},{outline:'3px solid transparent'}],{duration:3500})
  return ok('Lowest of '+rows.length+' detected products: '+best.title+', '+best.price.display+'.')
 }
 browser.runtime.onMessage.addListener(msg=>{
  if(!msg?.siteAction)return
  if(location.href!==msg.expected||document.visibilityState==='hidden')return Promise.resolve(fail('changed'))
  return Promise.resolve(run(msg.siteAction))
 })
})()
