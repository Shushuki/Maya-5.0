/* One public display slot. Only the caller supplies data. */
(() => {
  "use strict";
  const types = new Map([
    ["follow", ["New follower","M16 27 5 16C-2 6 11 1 16 10 21 1 34 6 27 16Z"]],
    ["follower_goal", ["Follower goal","M18 11a5 5 0 1 1-10 0 5 5 0 1 1 10 0M3 26c0-11 20-11 20 0M25 10v8M21 14h8"]],
    ["subscriber_goal", ["Subscriber goal","M16 3l4 8 9 1-6.5 6.5L24 28l-8-4-8 4 1.5-9.5L3 12l9-1Z"]],
    ["stream_goal", ["Stream goal","M7 28V5c6-5 11 5 19 0v14c-8 5-13-5-19 0"]]
  ]);
  function node(parent,cls,tag="div",attrs=null) {
    const el=attrs ? document.createElementNS("http://www.w3.org/2000/svg",tag) : document.createElement(tag);
    if(cls) el.setAttribute("class",cls);
    if(attrs) for(const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
    parent.appendChild(el);
    return el;
  }
  const root=node(document.body,"");
  root.id="maya5-public";
  root.hidden=true;
  const panel=node(root,"m5panel");
  const wave=node(panel,"m5wave","svg",{viewBox:"0 0 500 40",preserveAspectRatio:"none","aria-hidden":true});
  for(let i=0;i<17;i++){
    node(wave,"","path",{d:"M0 42 Q130 "+(50-i*2)+" 240 33 T500 "+(2+i*2),
      opacity:i===8?.55:.14,"stroke-width":.8});
  }
  const badge=node(panel,"m5badge");
  const icon=node(node(badge,"","svg",{viewBox:"0 0 32 32","aria-hidden":true}),"","path",{});
  const info=node(panel,"m5info");
  const head=node(info,"m5head");
  const category=node(head,"","span");
  const mark=node(head,"m5test","span");
  mark.textContent="TEST";
  const count=node(head,"m5count","span");
  const title=node(info,"m5title","bdi");
  const track=node(info,"m5track");
  const bar=node(track,"m5bar");
  const clean=value=>{
    if(typeof value!=="string") return "";
    const chars=Array.from(value.slice(0,512).replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g," ").trim());
    return chars.length>120 ? chars.slice(0,119).join("")+"…" : chars.join("");
  };
  const valid=n=>Number.isInteger(n)&&n>=0&&n<=9999999;
  let pending=null, timer=0, last=-Infinity;
  function render(){
    const data=pending;
    pending=null;
    timer=0;
    last=performance.now();
    const [label,path]=types.get(data.kind);
    const goal=data.kind!=="follow";
    icon.setAttribute("d",path);
    category.textContent=label;
    mark.hidden=!data.test;
    title.textContent=data.text;
    title.style.fontSize=data.text.length>42?"1.24em":data.text.length>24?"1.55em":"2em";
    track.hidden=count.hidden=!goal;
    count.textContent=goal ? data.current+" / "+data.target : "";
    bar.style.width=goal?Math.min(100,100*data.current/data.target)+"%":"0%";
    root.hidden=false;
    root.getBoundingClientRect();
    root.classList.add("visible");
  }
  function show(d){
    if(!d || !types.has(d.kind)) return false;
    const goal=d.kind!=="follow";
    if(goal&&(!valid(d.current)||!valid(d.target)||!d.target)) return false;
    const text=goal?(clean(d.label)||({follower_goal:"Followers", subscriber_goal:"Subscribers",stream_goal:"Stream progress"})[d.kind]):clean(d.name);
    if(!text) return false;
    pending={kind:d.kind,text,current:d.current,target:d.target,test:d.test===true};
    const wait=1800-(performance.now()-last);
    if(!timer){
      if(wait>0) timer=setTimeout(render,wait);
      else render();
    }
    return true;
  }
  function clear(){
    clearTimeout(timer);
    pending=null;
    timer=0;
    root.hidden=true;
    root.classList.remove("visible");
    title.textContent=count.textContent="";
    bar.style.width="0%";
  }
  window.MayaCards=Object.freeze({show,clear});
})();
