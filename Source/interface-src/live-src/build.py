"""Puts the live HUD script together: the existing HUD code, the star map (star.js draws it, map.js moves it) and the parts of the page."""
import re,sys
from pathlib import Path
project,src,out = map(Path,sys.argv[1:4])
old = (project/'interface/hud/hud.js.bak').read_text('utf-8').replace('\r\n','\n')
def swap(s,a,b,n=1):
    assert s.count(a)==n,(s.count(a),a[:90]);return s.replace(a,b)
# --- the HUD that was there ---
a,b = old.index('// ---- Neural orb ----'),old.index('// ---- Drop a recording ----')
old = old[:a]+(src/'orb.js').read_text('utf-8')+old[b:]
a,b = old.index("const meters=["),old.index("ws.onopen=")
old = old[:a]+'''const meters=[['cpu','Processor','cpu'],['gpu','Graphics','gpu'],['ram','System memory','ram'],['vram','Graphics memory']].map(([key,name,share])=>{
 const row=add($('#meters'),'div');row.className='row';add(row,'span',name)
 const value=add(row,'span','—'),track=add($('#meters'),'div');track.className='bar'
 const bar=add(track,'i');bar.style.width='0'
 return data=>{
  const part=share?data[share]:data.vram!=null&&data.vram_total?data.vram/data.vram_total*100:null
  let text=part==null&&data[key]==null?'N/A':share?Math.round(data[share])+'%':data.vram+(data.vram_total?' of '+data.vram_total:'')+' GB'
  if(key==='gpu')text+=[data.temp!=null&&data.temp+'°C',data.power!=null&&Math.round(data.power)+' W'].filter(Boolean).map(x=>' · '+x).join('')
  value.textContent=text;value.classList.toggle('hot',key==='gpu'&&data.temp>85||key==='vram'&&data.vram>14.5);bar.style.width=(part||0)+'%'
 }
})
'''+old[b:]
old = swap(old,"ws.onopen=()=>$('#link').textContent='● CONNECTED'","ws.onopen=()=>{$('#link').textContent='Connected';$('#link').classList.add('ok')}")
old = swap(old,"$('#link').textContent='OFFLINE'","$('#link').textContent='Offline';$('#link').classList.remove('ok')")
old = swap(old,"$('#mic').classList.contains('on')?'Microphone enabled · '+talkKey+' to talk':'Type a command or press '+talkKey\n","$('#mic').classList.contains('on')?'Microphone enabled · '+talkKey+' to talk':'Type a command or press '+talkKey\n noct.hear(kind,data)\n")
# Memories stay covered until they are opened
old = swap(old,"function renderMemory({on,items,learned=[]}){","""const opened=new Set()
function cover(row,p,key){
 const b=document.createElement('button'),set=()=>{const open=opened.has(key);p.classList.toggle('masked',!open);b.textContent=open?'Hide':'Open';b.setAttribute('aria-pressed',open)}
 b.type='button';b.className='peek';b.onclick=()=>{opened.has(key)?opened.delete(key):opened.add(key);set()};set();row.children[0].after(b)
}
function renderMemory({on,items,learned=[]}){""")
old = swap(old,"const info=add(row,'div');add(info,'p',item.text);add(info,'small',item.stamp.slice(0,10))","const info=add(row,'div'),text=add(info,'p',item.text);add(info,'small',item.stamp.slice(0,10));cover(row,text,'m'+item.id)")
old = swap(old,"const info=add(row,'div');add(info,'p',category==='preferences'?r.value:r.key);add(info,'small',(category==='preferences'?'':r.value.replaceAll(' | ', ', then ')+' · ')+r.saved.slice(0,10))",
 "const info=add(row,'div'),text=add(info,'p',category==='preferences'?r.value:r.key+(r.value?' · '+r.value.replaceAll(' | ',', then '):''));add(info,'small',r.saved.slice(0,10));cover(row,text,category+r.key)")
old = swap(old,"function message(text,user=false,who='J.A.R.V.I.S.'){","function message(text,user=false,who='Maya'){")
old = swap(old,"add(el,'label',user?'YOU':who)","add(el,'label',user?'You':who)")
old = swap(old,"speaker=data?data.toUpperCase():undefined","speaker=data||undefined")
for a,b in (("'ACTIVITY HISTORY':'PERMISSIONS & CHATBOTS'","'Activity history':'Permissions and chatbots'"),("='REMINDERS'","='Reminders'"),("='MEMORY'","='Memory'"),("='PHONE'","='Phone'"),("='HAND SIGNS'","='Hand signs'"),("='FIREFOX TAB CONTROL'","='Firefox tab control'")):
    old = swap(old,a,b)
old = swap(old,"{question:'NEEDS AN ANSWER',plan:'READY',running:'WORKING',done:'DONE',stopped:'STOPPED',failed:'FAILED'}","{question:'Needs an answer',plan:'Ready',running:'Working',done:'Done',stopped:'Stopped',failed:'Failed'}")
old = swap(old,"{card:'HOLOGRAPHIC INTEL',compare:'SIDE BY SIDE',brief:'BRIEFING'}[mode]||'INTEL'","{card:'Visualizer',compare:'Side by side',brief:'Briefing'}[mode]||'Visualizer'")
old = swap(old,"{watching:'● WATCHING YOU',learning:'LEARNING',learned:'LEARNED TASK',ready:'READY',running:'WORKING',waiting:'WAITING FOR YOUR YES',stopped:'STOPPED',done:'DONE'}[data.state]||'TASK'","{watching:'● Watching you',learning:'Learning',learned:'Learned task',ready:'Ready',running:'Working',waiting:'Waiting for your yes',stopped:'Stopped',done:'Done'}[data.state]||'Task'")
old = swap(old,"'GOING THROUGH A RECORDING':data.film?'VIDEO COACH':'CALL COACH'","'Going through a recording':data.film?'Video coach':'Call coach'")
for a in ('ALSO','CHAPTERS','TO DO','HOW IT SOUNDS','COACHING'): old = swap(old,f"'label','{a}'",f"'label','{a.capitalize()}'")
old = swap(old,"'LIVE CHAT // TELEMETRY'","'Live chat'")
# The weather card
old = swap(old," function show(data){\n",(src/'weather.js').read_text('utf-8').replace('\r\n','\n')+" function show(data){\n")
old = swap(old,"  if(data.mode==='media')return media(data)\n","  if(data.mode==='media')return media(data)\n  if(data.mode==='weather')return weather(data)\n")
# The desk check, in the title of the small webcam picture
old = swap(old,":'● CAM ON';",":cam.desk?'● CAM ON, '+(cam.desk==='away'?'AWAY':'HERE'):'● CAM ON';")
# The card for pictures and videos that he makes
old = swap(old," function show(data){\n",(src/'render.js').read_text('utf-8').replace('\r\n','\n')+" function show(data){\n")
old = swap(old,"  if(data.mode==='weather')return weather(data)\n","  if(data.mode==='weather')return weather(data)\n  if(data.mode==='render')return render(data)\n")
# The list of video ideas
old = swap(old," function show(data){\n",(src/'ideas.js').read_text('utf-8').replace('\r\n','\n')+" function show(data){\n")
old = swap(old,"  if(data.mode==='render')return render(data)\n","  if(data.mode==='render')return render(data)\n  if(data.mode==='ideas')return ideas(data)\n")
# Her name. 'X-Jarvis', jarvisLink and jarvis_memory.json are names in the code and on the disk, and stay
old = swap(old,"'JARVIS VERDICT'","\"Maya's verdict\"")
for a,b in (("read out when he starts again","read out when she starts again"),("Folders he knows","Folders she knows"),("Files he knows","Files she knows"),("preferences he learned","preferences she learned")):
    old = swap(old,a,b)
old = re.sub(r"J\.A\.R\.V\.I\.S\.|(?<![\w-])(?:JARVIS|Jarvis)(?!\w| Google Results)",'Maya',old)
# --- the star map ---
read = lambda name:(src/name).read_text('utf-8').replace('\r\n','\n')
one = (src/'tracker.js').read_text('utf-8').replace('\r\n','\n')+(src/'noct1.js').read_text('utf-8');two = (src/'noct2.js').read_text('utf-8')
i = one.index('/* ---- the state comes from JARVIS alone ---- */')
body,end = two.split('\nnoct.start()')
# --- the font: inside the script, because the page may load nothing else. Without it the page keeps Bahnschrift of Windows ---
import base64
RANGE = {'latin':'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215',
         'latin-ext':'U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C4,U+2113'}
faces = [[w,RANGE[part],base64.b64encode((src/'font'/f'chakra-petch-{w}-{part}.woff2').read_bytes()).decode()] for w in (400,500,600) for part in RANGE]
font = """/* Chakra Petch, Copyright 2018 The Chakra Petch Project Authors, SIL Open Font License 1.1 (font/OFL.txt next to the sources) */
for(const [weight,unicodeRange,data] of """+repr(faces).replace("'",'"')+""")try{const f=new FontFace('Chakra Petch',Uint8Array.from(atob(data),c=>c.charCodeAt(0)).buffer,{weight:String(weight),unicodeRange});document.fonts.add(f);f.load().catch(()=>{})}catch{}
"""
js = old.rstrip()+'\n'+font+read('star.js')+one[:i]+read('map.js')+one[i:]+body.strip('\n')+'\nnoct.start()\n'
(out/'hud.js').write_text(js,'utf-8',newline='\n')
print(len(js))
# cover.js and cover.css: run put_cover.py afterwards. It puts them into the window and into both looks
