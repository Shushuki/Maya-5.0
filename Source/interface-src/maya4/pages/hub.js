// What the playground, the Request Center, Discord and the dashboard share: one line to python/playground.py, and the last thing it said. Nothing in here decides what is allowed, the program does.
import {toast,store} from '../ui/kit.js'
export const long=s=>{s=Math.max(0,Math.round(s));return s<90?s+' s':s<5400?Math.round(s/60)+' min':s<172800?Math.floor(s/3600)+' h '+Math.floor(s%3600/60)+' min':Math.floor(s/86400)+' days'}
export const ago=t=>t?long(Date.now()/1000-t)+' ago':''
export const short=n=>String(n||'').split('/').pop().replace(/-GGUF|:latest$/g,'')
export class Hub{
 constructor(link){this.link=link;this.d=null;this.w=null;this.doing={pending:0,notes:[],seen:{}};this.ears={};this.open=new Set
  link.on('play',d=>{this.d=d;this.tell('play')}).on('wishes',d=>{if(d.rows)this.w=d;this.tell('wishes')}).on('doing',d=>{this.doing=d;this.tell('doing')}).on('source',d=>this.tell('source',d)).on('pictures',d=>this.tell('pictures',d)).on('blank',()=>this.tell('blank')).on('section',d=>this.tell('section',d))
   .on('played',d=>{if(d?.said)toast(d.said,{stay:6000})}).on('note',d=>{if(!d)return;if(d.how==='go'){this.go(d.go);return}toast(d.text,{icon:d.how==='bad'?'warn':d.how==='new'?'bell':undefined,stay:7000,act:d.go?['Look',()=>this.go(d.go)]:undefined})}).on('hello',()=>this.watch())}
 on(k,f){(this.ears[k]||=[]).push(f);return this} tell(k,x){for(const f of this.ears[k]||[])f(x)}
 send(x){if(!this.link.send('playground',x))toast('Connect to Maya first.')}
 /** 'play:studio:ID', 'wishes', 'discord': a page, its tab, and what to choose there */
 go(t){const[p,tab,id]=String(t||'').split(':');if(!p)return;this.want={tab,id};store.set('page',p);this.tell('want');if(this.outside?.(p))this.tell('front',p)}
 look(p,on){on?this.open.add(p):this.open.delete(p);this.watch()}
 watch(){if(this.link.online)this.link.send('playground',{do:'watch',pages:[...this.open]})}
}
/* The closed box for a page that she built. It has another address than this window, so it runs in a process of its own. When it stops breathing, it is taken away. */
export function boxOf(h,url,o={}){const f=h('iframe.boxed',{title:o.title||'Preview',referrerPolicy:'no-referrer'});f.setAttribute('sandbox','allow-scripts');f.setAttribute('allow','');const e=h('div.boxwrap',f);let beat=0,dead=false,faults=[]
 const hear=x=>{if(x.source!==f.contentWindow||!x.data)return;if(x.data.maya==='beat')beat=Date.now();if(x.data.maya==='fault'&&faults.length<8){faults.push(String(x.data.d).slice(0,200));o.fault?.(faults)}if(x.data.maya==='score')o.score?.(x.data.d)}
 const wins=new Set,listen=()=>{const w=e.ownerDocument.defaultView;if(w&&!wins.has(w)){wins.add(w);w.addEventListener('message',hear)}}
 const t=setInterval(()=>{if(!e.isConnected){if(e.was)end();return}e.was=true;listen();if(beat&&Date.now()-beat>6000)end('This page hung, so it was closed. Maya goes on.')},1000)
 const end=why=>{if(dead)return;dead=true;clearInterval(t);for(const w of wins)w.removeEventListener('message',hear);f.remove();if(why){e.append(h('p.sub',why));o.hung?.()}}
 addEventListener('message',hear);wins.add(window);f.src=url;e.stop=()=>end('Closed.');return e}
