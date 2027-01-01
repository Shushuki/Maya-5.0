 // ---- Pictures and videos that Jarvis makes ----
 // From plugins/image_studio.py. While the work goes on: a card with how far it is. When that card was closed, or another one is open, a small line at the side.
 // Then the picture, or the video on a loop: two players of the same file, so the end melts into the start.
 const clock=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
 let strip=null
 function line(data){
  if(!data){strip?.remove();strip=null;return}
  if(!strip){
   strip=add(document.body,'div');strip.id='renderLine';strip.setAttribute('role','progressbar');strip.setAttribute('aria-valuemin',0);strip.setAttribute('aria-valuemax',100)
   add(strip,'span').className='what';add(strip,'b');add(add(strip,'div'),'i').parentNode.className='share'
  }
  const n=Math.round(data.share*100),what=(data.kind==='video'?'Making a video':'Making a picture')
  strip.setAttribute('aria-label',what);strip.setAttribute('aria-valuenow',n);strip.querySelector('.what').textContent=what;strip.querySelector('b').textContent=n+'%';strip.querySelector('i').style.width=n+'%'
 }
 function still(){return noct.quality==='low'||matchMedia('(prefers-reduced-motion:reduce)').matches}
 function loop(box,src,title){
  const players=[0,1].map(n=>{const v=add(box,'video');v.muted=v.playsInline=true;v.preload='auto';v.disablePictureInPicture=true;v.src=src;if(n)v.setAttribute('aria-hidden','true');else v.setAttribute('aria-label','Video: '+title);return v})
  let on=0,busy=false,held=false;players[0].className='on';players[0].play().catch(()=>{})
  const swap=()=>{
   if(busy)return;busy=true;const from=players[on],to=players[on=1-on];to.currentTime=0
   to.play().then(()=>{to.className='on';from.className='';setTimeout(()=>{from.pause();busy=false;if(held)to.pause()},650)}).catch(()=>{on=1-on;busy=false;from.currentTime=0;from.play().catch(()=>{})})
  }
  // The end of a player is there too, for when the browser skips the moment before it
  for(const v of players)v.onended=()=>{if(v===players[on]){busy=false;swap()}}
  const watch=()=>{
   if(!box.isConnected){for(const v of players){v.pause();v.removeAttribute('src');v.load()}return}
   const v=players[on];if(!held&&!busy&&v.duration>2.5&&v.duration-v.currentTime<.6&&!still())swap()
   requestAnimationFrame(watch)
  }
  requestAnimationFrame(watch)
  return {hold(){held=!held;const v=players[on];held?players.forEach(p=>p.pause()):v.play().catch(()=>{});return held}}
 }
 function render(data){
  const el=wins.card,film=data.kind==='video'
  if(!data.open){line(data.loading?data:null);return}
  line(null)
  const fresh=ids.card!==data.id||el.hidden,n=Math.round(data.share*100)
  const words=data.text+(data.loading&&data.seconds?' · '+clock(data.seconds):'')
  // Only the figures change while he works, so nothing blinks
  if(!fresh&&data.loading&&el.classList.contains('render')&&el.querySelector('.share')){
   el.querySelector('.share i').style.width=n+'%';el.querySelector('.share').setAttribute('aria-valuenow',n);el.querySelector('.percent').textContent=n+'%';el.querySelector('.step').textContent=words;return
  }
  const body=frame('card',data.loading?(film?'Making a video':'Making a picture'):film?'Video':'Picture')
  tape?.pause();tape=null;ids.card=data.id;el.hidden=false;el.className='holo render'+(data.loading?' loading':'')
  if(fresh){sizes.card='normal';el.style.animation='none';void el.offsetWidth;el.style.animation=''}
  size('card',sizes.card)
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  const box=add(body,'div'),foot=()=>{const f=add(body,'div');f.className='holoFoot';return f};box.className='canvasBox'
  if(data.loading){
   box.classList.add('growing');const p=add(box,'p',n+'%');p.className='percent'
   const bar=add(body,'div');bar.className='share';bar.setAttribute('role','progressbar');bar.setAttribute('aria-label','Progress');bar.setAttribute('aria-valuemin',0);bar.setAttribute('aria-valuemax',100);bar.setAttribute('aria-valuenow',n);add(bar,'i').style.width=n+'%'
   add(body,'p',words).className='step';add(body,'p',data.title).className='wish'
   button(foot(),'Cancel',film?'Cancel this video':'Cancel this picture',()=>send('question',film?'Cancel the video':'Cancel the picture'));return
  }
  const src='/media/'+data.key,trouble=()=>{box.replaceChildren();add(box,'p','The page could not open this file. It is in the folder outputs.').className='step'}
  let play=null
  if(film){play=loop(box,src,data.title);box.querySelector('video').onerror=trouble}
  else{const img=add(box,'img');img.alt=data.title;img.onerror=trouble;img.src=src}
  add(body,'p',data.title).className='wish'
  const f=foot()
  if(play){const b=button(f,'Pause','Pause or go on',()=>{b.textContent=play.hold()?'Play':'Pause'})}
  else button(f,'Animate','Make a video that starts from this picture',()=>send('question','Animate the last image'))
  button(f,'Another one','Make another one with the same words',()=>send('question','Make another one'))
  const name=add(f,'span',data.file);name.className='from';name.title='In the folder outputs'
 }
