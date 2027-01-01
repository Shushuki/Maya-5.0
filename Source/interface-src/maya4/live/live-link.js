// The line between the window and Maya's program. One WebSocket, every message is {kind,data}, both ways. The list of kinds is in CONNECT.md.
// It also understands the words of Maya 3.1 (state as free text, playing, record), so the program can move to the new kinds one by one.
export const STATES=['idle','listening','thinking','speaking','researching','executing','error','interrupted','sleeping']
const OLD={'standing by':'idle',ready:'idle',thinking:'thinking',planning:'thinking',writing:'thinking',translating:'thinking',working:'executing',looking:'researching',searching:'researching',listening:'listening',speaking:'speaking'}
/* moods of Shadow's list for 4.0 that the lines have no own movement for */
const MOOD={playful:'amused',mischievous:'sarcastic',thoughtful:'serious',relaxed:'empathetic',excited:'competitive',confident:'smile',happy:'smile',kind:'empathetic'}
const KNOWN=['neutral','smile','sarcastic','amused','curious','annoyed','surprised','competitive','serious','bored','empathetic']
const num=(x,d=0)=>{x=Number(x);return Number.isFinite(x)?Math.min(1,Math.max(0,x)):d}
export class LiveLink{
 constructor(spirit,url){this.spirit=spirit;this.url=url;this.ears={};this.base='idle';this.state='idle';this.online=false;this.lv=0;this.at=0;this.tries=0}
 on(k,f){(this.ears[k]||=[]).push(f);return this} tell(k,...a){for(const f of this.ears[k]||[])f(...a)}
 open(){
  clearTimeout(this.again);let w;try{w=this.ws=new WebSocket(this.url)}catch{return this.lost()}
  w.onmessage=e=>{if(w!==this.ws)return;let p;try{p=JSON.parse(e.data)}catch{return}if(!this.online){this.online=true;this.tries=0;this.tell('online',true)}if(p&&typeof p.kind==='string')this.take(p.kind,p.data)}
  w.onopen=()=>{if(w===this.ws&&!this.online){this.online=true;this.tries=0;this.tell('online',true)}};w.onclose=()=>{if(w===this.ws)this.lost()}
 }
 lost(){const was=this.online;this.online=false;this.ws=null;this.playing=this.record=false;this.base='idle';this.show();if(was||!this.tries)this.tell('online',false);this.again=setTimeout(()=>this.open(),Math.min(8000,1000*2**this.tries++))}
 send(kind,data=null){if(this.ws?.readyState!==1)return false;this.ws.send(JSON.stringify({kind,data}));return true}
 /** loudness now; if the program stops sending, the lines come to rest by themselves */
 loud(){return performance.now()-this.at<500?this.lv:0}
 show(){
  const s=this.playing?'speaking':this.record?'listening':this.base;if(s===this.state)return;const was=this.state;this.state=s;clearTimeout(this.cool);const a=this.spirit
  if(!a){this.tell('state',s);return}
  if(was==='sleeping')a.wake()
  if(s==='sleeping'){a.set('idle');a.sleep()}else if(s==='interrupted')a.hush('idle');else if(s==='error')a.fail();else a.set(s)
  a.words=s==='speaking'||s==='listening'?{clock:()=>0,level:()=>this.loud(),end:1}:null
  if(s==='interrupted'||s==='error')this.cool=setTimeout(()=>{if(this.state===s){this.base='idle';this.show()}},s==='error'?2600:1100)
  this.tell('state',s)
 }
 mood(m){let n=m,f=.85;if(m&&typeof m==='object'){n=m.name;f=num(m.strength,.85)}n=String(n||'neutral').toLowerCase();n=MOOD[n]||n;if(!KNOWN.includes(n))n='neutral';if(this.spirit)this.spirit.feel(n,f)}
 take(k,d){
  if(k==='state'){const t=String(d||'').toLowerCase();this.base=STATES.includes(t)?t:OLD[t]||(t?'thinking':'idle');if(STATES.includes(t)&&t!=='speaking')this.playing=false;return this.show()}
  if(k==='playing'||k==='record'){this[k]=!!d;return this.show()}
  if(k==='level'){this.lv=num(d);this.at=performance.now();return}
  if(k==='mood')return this.mood(d)
  if(k==='done')return this.spirit&&this.spirit.done()
  if(k==='hello'&&d&&typeof d==='object'){if(d.mood)this.mood(d.mood);if(d.state)this.take('state',d.state)}
  this.tell(k,d)
 }
}
