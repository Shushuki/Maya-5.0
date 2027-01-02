// Pages of parts that somebody else builds (Avatar Studio, Performance Center, Gaming Mode, Brain Benchmark, Hardware Monitor). python/sections.py says which of them are there. What is not there is not in the menu.
import {h,btn,row,card,dialog,page,fill} from '../ui/kit.js'
const OWN={},NAME={avatar:'Avatar Studio',performance:'Performance Center',gaming:'Gaming Mode',benchmark:'Brain Benchmark',hardware:'Hardware Monitor',companion:'Mobile Companion'}
/** A page with a drawing of its own: section('avatar', hub => ({el, open, left, data})). Files for that go into pages/ext/ */
export const section=(id,make)=>{OWN[id]=make}
const lamp=(c,t)=>h('span.lamp',{class:c},h('i'),t)
function plain(hub,id){
 const el=h('div.ctl'),act=(a,v)=>hub.send({do:'section',id,act:a,value:v}),button=b=>btn(b.text,{class:(b.main?'main ':'')+(b.danger?'danger ':'')+'small',disabled:b.off,on:()=>b.sure?dialog(b.text+'?',h('p',b.sure),[['Cancel','quiet'],[b.text,b.danger?'danger':'main',()=>{act(b.act,b.value)}]]):act(b.act,b.value)})
 const ctl=(c,name)=>{if(!c)return null;if(c.kind==='button')return button(c);if(c.kind==='lamp')return lamp(c.color,c.text);if(c.kind==='switch')return h('button.sw',{type:'button',role:'switch','aria-label':name,'aria-checked':String(c.on),onclick:()=>act(c.act,!c.on)},h('i'))
  if(c.kind==='choice')return h('div.pick',h('select',{'aria-label':name,onchange:e=>act(c.act,e.target.value)},c.choices.map(([k,t])=>{const o=h('option',{value:k},t);if(k===c.value)o.selected=true;return o})))
  const out=h('output',c.value+c.unit),r=h('input',{type:'range',min:c.low,max:c.high,step:c.step,'aria-label':name});r.value=c.value;const p=()=>r.style.setProperty('--p',100*(r.value-c.low)/(c.high-c.low||1)+'%');p();r.oninput=()=>{out.textContent=r.value+c.unit;p()};r.onchange=()=>act(c.act,+r.value);return h('div.slide',r,out)}
 const draw=d=>{const f=el.ownerDocument.activeElement;if(el.contains(f)&&f.matches('input,select'))return
  fill(el,d.sub?h('p.sub',d.sub):null,d.cards.map(c=>card(c.title,{sub:c.sub,right:c.lamp?lamp(c.lamp.color,c.lamp.text):null},c.text?h('p',c.text):null,c.picture?h('img.code',{src:c.picture,alt:'Square for the camera of the phone'}):null,c.facts.length?h('div.facts',c.facts.map(([a,b])=>h('div',h('small',a),h('b',b||'–')))):null,
   ...c.bars.map(b=>row(b.name,b.text,h('div.meter',h('i',{style:{width:(b.value==null?0:Math.max(0,Math.min(100,100*b.value/b.of)))+'%'}})))),...c.rows.map(r=>row(r.title,r.text,ctl(r.control,r.title))),c.buttons.length?h('div.acts',c.buttons.map(button)):null,c.log.length?h('pre.recap',c.log.join('\n')):null)))}
 return{el,open:()=>hub.send({do:'section',id}),left:()=>hub.send({do:'section',id:''}),data:draw}
}
/** The pages for live-app.js. The menu gets a button for each part that is there, and loses it when the part goes away. */
export function sections(hub,box,button,shown){
 const made={},get=id=>made[id]||=(OWN[id]||(h2=>plain(h2,id)))(hub),P={};let was='',now=''
 for(const id in NAME)P['x_'+id]=()=>{const m=get(id);now=id;setTimeout(()=>m.open(),0);return page(NAME[id],'',m.el)}
 hub.on('section',d=>{if(d&&made[d.id])made[d.id].data?.(d)})
 hub.on('doing',()=>{if(now&&shown()!=='x_'+now){made[now]?.left?.();now=''}const L=hub.doing.sections||[],k=L.map(x=>x.id).join();if(k===was)return;was=k;fill(box,L.map(x=>button(['x_'+x.id,x.name,x.icon])));const b=box.querySelector('[data-k='+shown()+']');b?.classList.add('on')})
 return P
}
