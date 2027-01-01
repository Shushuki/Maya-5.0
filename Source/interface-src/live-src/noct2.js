
/* ---- loop ---- */
let auto=!kept.quality,auto0=innerWidth<900?'medium':'high',dead=false,last=0,slow=0,cnt=0,ft=0,shown=0,due=0
function noGL(m){dead=true;$('fail').hidden=false;$('fail').textContent=m;$('gl').classList.add('flat');layout()
 }
const place=()=>NODES.forEach((n,i)=>{const a=n[stage.tall?3:2],s=nb[i].style;s.transform=`translate(${stage.cx+a[0]*(stage.w/2-90)-32}px,${stage.cy+a[1]*(stage.h/2-60)-50}px)`;s.width=s.height='64px';nb[i].firstElementChild.className='lab c';nb[i].firstElementChild.style.transform='translate(32px,70px) translateX(-50%)'})
function loop(t){
 requestAnimationFrame(loop);if(document.hidden){last=0;return}
 const rest=st==='idle'&&m.foc<0&&now()-seen>12000&&!m.orbs.some(o=>o.tk),limit=gaming||ghost?20:soft?12:rest?Math.min(fpsCap||30,30):fpsCap                       // while a game runs the page leaves the graphics card to the game
 if(limit){if(t<due-1.5)return;due=Math.max(due+1000/limit,t-1000/limit)}
 const raw=last?t-last:16;last=t;const dt=Math.min(.05,raw/1000)
 ft+=raw;cnt++;if(ft>700){const fps=Math.round(cnt*1000/ft);ft=cnt=0;$('fps').textContent=dead?'The star map is off.':`Measured now: ${fps} fps with ${points()} points of light, quality ${quality}.`
  if(auto&&!gaming&&++shown>3){slow=fps<Math.min(limit||60,60)*.55?slow+1:0;if(slow>2&&quality!=='low'){const q=Object.keys(QL);setQ(q[q.indexOf(quality)-1]);auto0=quality;slow=shown=0;draw('display')}}}
 const amp=orb.step(dt);if(!dead)frameGL(dt,amp);else{$('gl').style.setProperty('--amp',1+amp*.25);place()}
 if(rail==='voice')orb.history($('wave'))
}
function start(){
 $('states').replaceChildren();for(const k in S)if(k!=='offline')el($('states'),'span',S[k].n).dataset.s=k
 for(const k in QL){const b=el($('quality'),'button',k[0].toUpperCase()+k.slice(1));b.type='button';b.dataset.k=k;b.onclick=()=>{auto=false;save('quality',k);if(!gaming)setQ(k);else quality=k;draw('display')}}
 for(const [i,n] of NODES.entries())if(!['memory','plugins'].includes(n[0]))nb[i].onclick=()=>openRail(n[0])
 for(const b of document.querySelectorAll('#modes [data-m]'))b.onclick=()=>{const m=b.dataset.m,on=b.getAttribute('aria-pressed')==='true';if(m==='ghost'&&ghost&&ws.readyState>1)return setGhost(false);send('question',(on?'Exit ':'Activate ')+b.textContent)}
 $('wisp').firstElementChild.onclick=()=>{setGhost(false);send('question','Exit Ghost Mode')}
 $('railClose').onclick=closeRail;$('displayBtn').onclick=()=>openRail('display');$('nodesBtn').onclick=()=>show('nodes',!nodesOut)
 $('talkBtn').onclick=()=>{const on=!talk||!!rail;closeRail();show('talk',on)};$('talkClose').onclick=()=>show('talk',false)
 $('camBtn').onclick=$('deskBtn').onclick=e=>send('question',e.currentTarget.dataset.ask);$('pick2').onclick=()=>$('file').click();$('autoBtn').onclick=()=>send('autoGaming',!autoGaming)
 $('dens').oninput=e=>{dens=e.target.value/100;save('dens',dens)};$('capf').onchange=e=>{fpsCap=+e.target.value;due=0;save('fps',fpsCap)}
 // A click beside a panel closes it
 $('manager').addEventListener('click',e=>{if(e.target!==$('manager'))return;const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()})
 addEventListener('pointerup',()=>{drag=null});$('sun').onclick=()=>send('push');new ResizeObserver(()=>{for(const o of m.orbs)o.lw=0}).observe(nb[0].firstElementChild)
 try{
  init3D()
  const card=Star.card
  // Without a real graphics card the processor would have to draw everything
  if(/swiftshader|llvmpipe|basic render|software/i.test(card)){auto0='low';soft=true;setQ(auto?'low':quality)}
 }catch(e){console.warn(e);noGL('The star map needs WebGL 2. Turn on hardware acceleration in Firefox and reload. Everything else works.')}
 new MutationObserver(()=>{if(B.dataset.holo)closeRail();layout()}).observe(B,{attributes:true,attributeFilter:['data-holo']})
 const again=new ResizeObserver(()=>layout());for(const i of ['bar','say','top'])again.observe($(i))
 addEventListener('resize',layout)
 ws.addEventListener('close',()=>{errT=now()+1800;step()})
 sync();layout();requestAnimationFrame(loop)
}
return {hear,start,get color(){return color1},get state(){return st},get tone(){return tone},get ghost(){return ghost},get quality(){return quality},get searches(){return searches},get map(){return m},openRail,closeRail,caption}
})()
noct.start()
