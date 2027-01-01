// ---- Which part works ----
// Bookkeeping behind the living core below: every signal of JARVIS passes here first, and each part stays warm while it works.
// The small canvas under the core shows real sound: the microphone while he listens, his own voice while he speaks.
const canvas=$('#pulse'),ctx=canvas.getContext('2d'),tau=2*Math.PI
const orb=(()=>{
 // name, chatbots that belong to it, tools that belong to it
 const PARTS=[
  ['Memory',[],/^(?:remember|save_memory|suggest_memory|forget|recall|day_agent|switch_brain|which_brain)/],
  ['Vision',['vision'],/^(?:inspect_view|analyze_media|ask_about_last|stop_media|\w*webcam|what_am_i|keep_watching|gesture_mouse|gods_eye)/],
  ['Tasks',['gaming','pc'],/^(?:run_program|set_timer|set_reminder|add_reminder|ask_when|list_reminders|cancel_reminder|snooze|game_status|gaming_mode|play_game|which_game|application|system_stats|performance_agent|clipboard|macro|drag_item|build_simulation|modify_simulation|shell|local_time|obs_|start_watching_demo|stop_watching_demo|replay_learned_task|\w*learned_task)/],
  ['Files',['files'],/^(?:files|open_place|make_folder|organize_folder|undo_organize|obsidian_|save_note|change_file|workspace_agent)/],
  ['Voice',[],/^(?:media$|media_|volume|music|now_playing|play_music)/],
  ['Calendar',['calendar'],/^(?:calendar_|briefing)/],
  ['Mail',['mail'],/^(?:mail_|send_telegram)/],
  ['Web',['browser','research'],/^(?:web_search|browser|shop_prices|open_site|firefox|google_|weather|home_weather|show_picture|compare_items|price_card|brief_topic|video_summary|tiktok_|open_source|\w*web_agent|inspect_website|check_domain|osint)/]]
 const sats=PARTS.map(([name,bots,tools])=>({name,bots,tools,until:0,heat:0}))
 let sound=0,past=[],keep=0,debt=0,pulses=[],ripples=[],wait=0
 function mode(){
  if(ws.readyState>1)return 'offline'
  if(ticket)return 'idle'
  if(record)return 'listening'
  if(playing)return 'speaking'
  return state==='Standing by'?'idle':'thinking'
 }
 function fire(name,seconds=1.8){
  const s=sats.find(s=>s.name===name)
  if(s)s.until=Math.max(s.until,performance.now()+seconds*1000)
 }
 function tool(name){const s=sats.find(s=>s.tools.test(name));if(s)fire(s.name)}
 // It only looks, and changes nothing.
 function hear(kind,data){
  if(kind==='log'){
   const m=/^(?:Executing|Direct|Allowed by your setting|Local analysis) · (\w+)/.exec(data)
   if(m)tool(m[1]);else if(/^Task · /.test(data))fire('Tasks',3);else if(/^Web agent · /.test(data))fire('Web',4)
  }else if(kind==='look'&&data)fire('Vision',2.5)
  else if(kind==='visualizer'&&data?.mode==='media'&&data.loading){fire('Vision',4);if(data.share<.72)fire('Voice',4)}
  else if(kind==='reminder')fire('Tasks',4)
  else if(kind==='memories')fire('Memory')
  else if(kind==='task'&&data)fire('Tasks',2)
  else if(kind==='approval'&&data)tool(data.name)
 }
 const active=(s,ms)=>s.until>ms||s.bots.some(b=>busy.has(b))||s.name==='Voice'&&(record||playing)
 // Called for every picture. Returns the loudness that moves the core.
 function step(dt){
  const ms=performance.now(),which=mode()
  for(const s of sats){const on=active(s,ms);s.heat+=((on?1:0)-s.heat)*(1-Math.exp(-dt*(on?9:2.4)))}
  // Sound rises at once and falls softly
  const heard=which==='listening'||which==='speaking'?Math.min(1,level*1.7):0
  sound+=(heard-sound)*(1-Math.exp(-dt*(heard>sound?28:7)));level*=Math.exp(-dt*3.7)
  keep+=dt;while(keep>.03){keep-=.03;past.unshift(sound);past.length=Math.min(past.length,240)}
  debt=Math.min(3,debt+dt*({thinking:26,speaking:2,listening:2}[which]||0));while(debt>=1){debt--;pulses.push({u:Math.random()*.2,v:.5+Math.random()*.9,y:Math.random()-.5,way:Math.random()<.5?1:-1})}
  for(const p of pulses)p.u+=dt*p.v;pulses=pulses.filter(p=>p.u<1).slice(-90)
  wait+=dt;if(which==='listening'&&wait>.4-.2*sound){wait=0;ripples.push({u:0,power:.15+.85*sound})}
  for(const r of ripples)r.u+=dt*.75;ripples=ripples.filter(r=>r.u<1).slice(-8)
  draw(which);return sound
 }
 function fit(c,g){const d=Math.min(2,devicePixelRatio||1),w=c.clientWidth,h=c.clientHeight;if(c.width!==Math.round(w*d)||c.height!==Math.round(h*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h);return [w,h]}
 function draw(which){
  const [w,h]=fit(canvas,ctx);if(!w)return
  const c=noct.color,mid=h/2,back=ctx.createRadialGradient(w/2,mid,0,w/2,mid,w/2)
  back.addColorStop(0,`rgba(${c},${(.07+sound*.12).toFixed(3)})`);back.addColorStop(1,`rgba(${c},0)`);ctx.fillStyle=back;ctx.fillRect(0,0,w,h)
  ctx.fillStyle=`rgb(${c})`
  if(which==='listening'||which==='speaking'||sound>.02){
   // The newest sound is in the middle and runs to both sides
   const n=Math.floor(w/10);for(let i=0;i<n;i++){const z=Math.max(1.5,(past[i]||0)*h*.9);ctx.globalAlpha=(1-i/n)**1.4*.95;for(const x of i?[w/2+i*5,w/2-i*5]:[w/2])ctx.fillRect(x-1.25,mid-z/2,2.5,z)}
  }else for(const p of pulses){ctx.globalAlpha=Math.sin(Math.PI*p.u)*.8;ctx.beginPath();ctx.arc(w/2+p.way*p.u*w*.48,mid+p.y*h*.3*(1-p.u),1.6,0,tau);ctx.fill()}
  for(const r of ripples){ctx.globalAlpha=(1-r.u)**2*.6*r.power;for(const s of [1,-1])ctx.fillRect(w/2+s*r.u*w*.48,mid-h*.2,1,h*.4)}
  ctx.globalAlpha=1
 }
 function history(c){const g=c.getContext('2d'),[w,h]=fit(c,g);if(!w)return;g.fillStyle=`rgb(${noct.color})`;const n=Math.floor(w/3.6);for(let i=0;i<n;i++){const z=Math.max(1.5,(past[i]||0)*h*.92);g.globalAlpha=1-i/n*.85;g.fillRect(w-(i+1)*3.6,h/2-z/2,2,z)}g.globalAlpha=1}
 return {hear,mode,fire,sats,step,history,get sound(){return sound},get pulses(){return pulses.length},get ripples(){return ripples.length}}
})()
