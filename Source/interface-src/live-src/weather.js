 // ---- Weather ----
 // The sky of a place, drawn on one small canvas from what plugins/weather_visualizer.py sends: sky, cloud, power, wind and day or night.
 // At most 30 pictures a second, fewer in Gaming mode, and none while the page is away. The accent is the colour of the core.
 let heaven=0
 function puff(tint,seed){
  // One soft cloud, made once and then only moved
  let s=seed;const r=()=>(s=(s*16807)%2147483647)/2147483647,c=document.createElement('canvas');c.width=720;c.height=340;const g=c.getContext('2d');g.scale(2,2)
  for(let i=0;i<34;i++){
   const x=180+(r()+r()-1)*125,hill=1-Math.abs(x-180)/150,y=112-r()*62*hill,z=22+r()*36*hill,f=g.createRadialGradient(x,y-z*.25,0,x,y,z)
   f.addColorStop(0,`rgba(${tint},.2)`);f.addColorStop(1,`rgba(${tint},0)`);g.fillStyle=f;g.fillRect(x-z,y-z,z*2,z*2)
  }
  return c
 }
 function sky(c,data){
  const mine=++heaven,g=c.getContext('2d'),calm=matchMedia('(prefers-reduced-motion:reduce)').matches,TAU=Math.PI*2
  const {sky:kind,cloud=0,power=0,night=false}=data,blow=Math.min(1.6,(data.wind||0)/9),storm=kind==='storm',wet=kind==='rain'||storm
  const light=noct.quality==='low',few=light?.45:1,rnd=Math.random
  const tints=storm?['92,82,138','62,56,98']:wet||kind==='snow'?['150,144,188','98,92,140']:night?['128,120,178','84,78,128']:['214,212,236','152,146,196']
  const puffs=[puff(tints[0],7),puff(tints[1],41),puff(tints[0],977)]
  const clouds=Array.from({length:kind==='fog'?4:Math.round(cloud*9)},(_,i)=>({x:(i*.37+.1)%1.3-.15,y:cloud>=.9?(i%3)*.13-.12:.02+(i*.29%1)*.36,z:.75+(i*.53%1)*.75,v:.006+(i%3)*.004,p:i%3}))
  const amount=(wet?70+power*190:kind==='snow'?50+power*130:0)*few,drops=[]      // for the usual size of the card; a wide one gets more
  const stars=night&&cloud<.9?Array.from({length:Math.round(70*(1-cloud*.7))},()=>({x:rnd(),y:rnd()*.8,r:.4+rnd()*.9,w:rnd()*TAU})):[]
  const rings=[];let bolt=null,flash=0,next=1.2+rnd()*2,last=0,t=0
  function strike(w,h){
   // Down from the cloud, with side branches
   const lines=[],walk=(x,y,to,width)=>{const line=[[x,y]];while(y<to){x+=(rnd()-.5)*w*.055;y+=h*(.04+rnd()*.05);line.push([x,y]);if(width>1&&rnd()<.24)walk(x,y,Math.min(to,y+h*(.12+rnd()*.2)),width*.45)}lines.push([line,width])}
   walk(w*(.45+rnd()*.42),h*.16,h*.96,2.2);bolt={lines,age:0}
  }
  function paint(dt){
   const d=Math.min(2,devicePixelRatio||1),w=c.clientWidth,h=c.clientHeight;if(!w||!h)return
   if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}
   g.setTransform(d,0,0,d,0,0);g.imageSmoothingQuality='high';g.globalAlpha=1;t+=dt
   drops.length=Math.min(drops.length,Math.round(amount*Math.min(2.4,Math.max(.6,w/560))));while(drops.length<Math.round(amount*Math.min(2.4,Math.max(.6,w/560))))drops.push({x:rnd(),y:rnd(),d:.35+rnd()*.65,w:rnd()*TAU})
   const glow=noct.color,back=g.createLinearGradient(0,0,0,h),day=!night&&cloud<.9&&!wet
   back.addColorStop(0,night||storm?'#0a0914':'#151127');back.addColorStop(1,night||storm?'#151127':day?'#38305f':'#262040');g.fillStyle=back;g.fillRect(0,0,w,h)
   for(const s of stars){g.globalAlpha=.35+.45*Math.sin(t*.9+s.w)**2;g.fillStyle='#E8EAF4';g.beginPath();g.arc(s.x*w,s.y*h,s.r,0,TAU);g.fill()}
   g.globalAlpha=1
   const x=w*.74,y=h*.4,r=Math.min(w*.1,h*.2)
   if(cloud<.9&&!storm){
    const breath=1+.05*Math.sin(t*.8),dim=1-cloud*.45,halo=g.createRadialGradient(x,y,r*.4,x,y,r*(night?3.2:5)*breath)
    halo.addColorStop(0,`rgba(${night?'232,234,244':'255,185,138'},${(night?.22:.6)*dim})`);halo.addColorStop(.35,`rgba(${glow},${(night?.14:.36)*dim})`);halo.addColorStop(1,`rgba(${glow},0)`);g.fillStyle=halo;g.fillRect(0,0,w,h)
    if(night){
     // A crescent: the edge of the disc, and the shadow that bites into it
     const m=r*.82,shine=g.createLinearGradient(-m*.2,0,m,0);shine.addColorStop(0,'#a9a5c9');shine.addColorStop(1,'#fff');g.save();g.translate(x,y);g.rotate(.45);g.fillStyle=shine;g.beginPath();g.arc(0,0,m,-Math.PI/2,Math.PI/2);g.bezierCurveTo(m*.62,m*.72,m*.62,-m*.72,0,-m);g.fill();g.restore()
    }else{
     // Rays that reach and draw back, like the threads of the core
     g.save();g.translate(x,y);g.lineCap='round'
     for(let i=0;i<26;i++){const a=i/26*TAU+t*.035,reach=r*(1.7+.75*Math.sin(t*.7+i*2.4)*Math.sin(i*1.7+t*.23)),ray=g.createLinearGradient(Math.cos(a)*r*1.1,Math.sin(a)*r*1.1,Math.cos(a)*reach,Math.sin(a)*reach);ray.addColorStop(0,`rgba(255,226,206,${.5*dim})`);ray.addColorStop(1,`rgba(${glow},0)`);g.strokeStyle=ray;g.lineWidth=1.3;g.beginPath();g.moveTo(Math.cos(a)*r*1.12,Math.sin(a)*r*1.12);g.lineTo(Math.cos(a)*reach,Math.sin(a)*reach);g.stroke()}
     const core=g.createRadialGradient(0,0,0,0,0,r);core.addColorStop(0,'#fff');core.addColorStop(.55,'#fff1e6');core.addColorStop(.86,'#ffcfae');core.addColorStop(1,'rgba(255,185,138,0)');g.fillStyle=core;g.beginPath();g.arc(0,0,r,0,TAU);g.fill();g.restore()
    }
   }
   for(const b of clouds){
    b.x+=dt*b.v*(1+blow*2.2);const z=b.z*w/620*(h>300?1.5:1.15),cw=360*z,ch=170*z;if(b.x*w>w+10)b.x=-cw/w
    g.globalAlpha=kind==='fog'?.35:cloud>=.9?.95:.85;g.drawImage(puffs[b.p],b.x*w,b.y*h+Math.sin(t*.25+b.p*2)*3,cw,ch)
   }
   g.globalAlpha=1
   if(kind==='fog')for(let i=0;i<9;i++){
    const fy=h*(.12+i*.11),fx=w*(.5+.32*Math.sin(t*(.05+i*.011)+i*1.9)),fw=w*(.75+.2*Math.sin(i*3)),fh=h*.13
    g.save();g.translate(fx,fy);g.scale(1,fh/fw);const f=g.createRadialGradient(0,0,0,0,0,fw);f.addColorStop(0,`rgba(214,212,236,${.2+.14*power})`);f.addColorStop(1,'rgba(214,212,236,0)');g.fillStyle=f;g.fillRect(-fw,-fw,fw*2,fw*2);g.restore()
   }
   if(wet){
    const slant=.05+blow*.22;g.lineCap='round'
    for(const p of drops){
     p.y+=dt*(1.15+p.d*1.25);p.x+=dt*slant*(.9+p.d)
     if(p.y>1){if(p.d>.75&&rings.length<40)rings.push({x:p.x,a:0});p.y=-.12-rnd()*.2;p.x=rnd()*(1+slant)-slant}
     const l=h*(.035+.075*p.d);g.globalAlpha=.14+.5*p.d;g.strokeStyle=p.d>.8?'#E8EAF4':`rgb(${glow})`;g.lineWidth=.6+p.d*.9;g.beginPath();g.moveTo(p.x*w,p.y*h);g.lineTo(p.x*w-l*slant*w/h*.6,p.y*h-l);g.stroke()
    }
    g.strokeStyle=`rgb(${glow})`;g.lineWidth=1
    for(const s of rings){s.a+=dt*2.6;g.globalAlpha=Math.max(0,.5*(1-s.a));g.beginPath();g.ellipse(s.x*w,h-4,2+s.a*9,1+s.a*2.2,0,0,TAU);g.stroke()}
    for(let i=rings.length;i--;)if(rings[i].a>=1)rings.splice(i,1)
   }
   if(kind==='snow'){
    g.fillStyle='#E8EAF4'
    for(const p of drops){p.y+=dt*(.05+p.d*.11);p.x+=dt*(blow*.1*p.d+.018*Math.sin(t*.9+p.w));if(p.y>1.03){p.y=-.04;p.x=rnd()}if(p.x>1.02)p.x=-.02;g.globalAlpha=.25+.65*p.d;g.beginPath();g.arc(p.x*w,p.y*h,.7+p.d*2.1,0,TAU);g.fill()}
   }
   if(storm){
    // One soft flash every few seconds, never a flicker. Without motion: a still bolt.
    next-=dt;if(next<=0){strike(w,h);flash=1;next=3.5+rnd()*4.5}
    if(bolt){
     bolt.age+=dt;const a=Math.max(0,1-bolt.age/.75);g.lineJoin='round'
     for(const [line,width] of bolt.lines)for(const [size,tone,k] of [[width*5,`rgb(${glow})`,.22],[width,'#fff',1]]){g.globalAlpha=a*k;g.strokeStyle=tone;g.lineWidth=size;g.beginPath();line.forEach(([a,b],i)=>i?g.lineTo(a,b):g.moveTo(a,b));g.stroke()}
     if(a<=0)bolt=null
    }
    if(flash>0){g.globalAlpha=.2*flash;g.fillStyle='#cdbfff';g.fillRect(0,0,w,h);flash-=dt*2.2}
   }
   g.globalAlpha=1
  }
  // Without motion: one still picture, drawn again when the card changes size
  if(calm){new ResizeObserver((_,o)=>{if(mine!==heaven||!c.isConnected)return o.disconnect();if(storm&&!bolt)strike(c.clientWidth,c.clientHeight);paint(0)}).observe(c);return}
  const step=now=>{
   if(mine!==heaven||!c.isConnected)return            // the card is closed, or shows another sky
   requestAnimationFrame(step)
   if(document.hidden||noct.ghost){last=0;return}
   if(now-last<(noct.quality==='low'?1000/12:1000/30)-3)return
   paint(last?Math.min(.1,(now-last)/1000):.016);last=now
  }
  requestAnimationFrame(step)
 }
 function weather(data){
  const el=wins.card,fresh=ids.card!==data.id||el.hidden,body=frame('card','Weather')
  tape?.pause();tape=null;ids.card=data.id;el.hidden=false;el.className='holo weather'+(data.loading?' loading':'')
  if(fresh){sizes.card='normal';el.style.animation='none';void el.offsetWidth;el.style.animation=''}
  size('card',sizes.card)
  if(fresh&&!wins.stream.hidden&&sizes.stream==='normal'){aside=true;size('stream','small')}
  const box=add(body,'div'),c=add(box,'canvas'),over=add(box,'div'),part=(to,tag,text,cls)=>{const e=add(to,tag,text);e.className=cls;return e};box.className='sky';over.className='now'
  c.setAttribute('role','img');c.setAttribute('aria-label',data.loading?'The sky is being looked up':'Animated sky: '+data.words+(data.night?', at night':''))
  add(over,'h3',data.title);if(data.where)part(over,'p',data.where,'where')
  if(data.loading){part(over,'p','Looking at the sky…','words');sky(c,{sky:'clouds',cloud:.35});return}
  const deg=n=>(n<0?'−':'')+Math.abs(n)+'°'
  part(over,'div',deg(data.temp),'temp');part(over,'p',data.words[0].toUpperCase()+data.words.slice(1),'words')
  part(over,'p',(data.day==='tomorrow'?'Tomorrow, ':'')+deg(data.low)+' to '+deg(data.high)+(data.day==='tomorrow'?'':' today'),'span')
  const dl=add(body,'dl'),row=(name,value,unit)=>{if(value==null)return;const d=add(dl,'div');add(d,'dt',name);const v=add(d,'dd',String(value));add(v,'small',unit);return v}
  row('Humidity',data.humidity,'%')
  const wind=row('Wind',data.wind,'m/s');if(wind&&data.way!=null){const from=['north','north-east','east','south-east','south','south-west','west','north-west'][Math.round(data.way/45)%8],a=add(wind,'i','↓');a.style.transform=`rotate(${data.way}deg)`;a.title='From the '+from;a.setAttribute('role','img');a.setAttribute('aria-label','from the '+from)}
  row('Feels like',data.feels==null?null:deg(data.feels),'');row('Rain or snow',data.chance,'%')
  const foot=add(body,'div');foot.className='holoFoot'
  const other=data.day==='tomorrow'?'today':'tomorrow';button(foot,other==='today'?'Today':'Tomorrow',(other==='today'?'Today in ':'Tomorrow in ')+data.title,()=>send('question','Show me the weather there '+other))
  if(data.save){const b=button(foot,'Save to '+data.save,'Save this card as a note',()=>{b.disabled=true;send('visualizerSave',data.id)});b.dataset.save=data.id;b.dataset.text=b.textContent}
  const from=part(foot,'span',(data.at?data.at+' local time · ':'')+'Weather data by ','from');link(from,'https://open-meteo.com/','Open-Meteo.com')
  sky(c,data)
 }
