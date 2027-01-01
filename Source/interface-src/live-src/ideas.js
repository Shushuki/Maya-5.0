 // ---- Video ideas to choose from ----
 // From plugins/video_factory.py. The card stays until an idea is picked or the card is closed. A click on an idea shows the two ways to build it.
 function ideas(data){
  const fresh=ids.card!==data.id||wins.card.hidden,el=wins.card,body=frame('card',data.title)
  tape?.pause();tape=null;ids.card=data.id;el.hidden=false;el.className='holo ideas'+(data.loading?' loading':'')
  if(fresh){sizes.card='normal';el.style.animation='none';void el.offsetWidth;el.style.animation=''}
  size('card',sizes.card)
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  if(data.loading){add(body,'p',data.text).className='step';return}
  const ol=add(body,'ol'),foot=add(el,'div');foot.className='holoFoot'
  const hint=add(foot,'p','Say “build number 3 with ComfyUI”, or click an idea.');hint.setAttribute('aria-live','polite')
  const ways=[['ComfyUI pictures','with ComfyUI'],['Stock videos','with stock videos']].map(([name,how])=>{const b=button(foot,name,'',()=>{ways.forEach(x=>x.disabled=true);send('question','Build idea number '+b.dataset.n+' '+how)});b.hidden=true;b.dataset.name=name;return b})
  data.rows.forEach((r,n)=>{
   const b=add(add(ol,'li'),'button');b.type='button';b.setAttribute('aria-pressed','false')
   add(b,'b',String(n+1));const words=add(b,'span');add(words,'strong',r.title);if(r.hook)add(words,'small',r.hook)
   b.onclick=()=>{
    ol.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));hint.textContent='Build number '+(n+1)+' with:'
    for(const w of ways){w.hidden=w.disabled=false;w.dataset.n=n+1;w.title='Build number '+(n+1)+' with '+w.dataset.name;w.setAttribute('aria-label',w.title)}
   }
  })
 }
