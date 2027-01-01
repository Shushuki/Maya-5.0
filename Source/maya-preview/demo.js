/* The live demonstration for Maya Chronicles. plugins/maya_chronicles.py puts this behind the preview, together with TODAY:
   {command, title, line, points: [text], planet: 0..7, scene, foc: [x, y], day}
   It is the Star map with one window about what was really built today. Nothing in it comes from the running Maya. */
{
const hide=document.createElement('style')
hide.textContent=`header,#care,#looks,#dock,#side,#unghost,#work,#keys,#tabs,#info small{display:none!important}
 .tall #dlg{inset:250px 16px 290px!important;grid:auto minmax(150px,38%) 1fr/1fr!important}.tall #title{font-size:29px!important;line-height:1.1!important}.tall #info{font-size:18px!important}
 #say{inset:104px 170px auto 24px!important;transform:none!important;width:auto!important;max-width:none!important;text-align:left!important}#ask,#cap{text-align:left!important;margin:0!important}#ask{font-size:22px!important}
 #about{position:fixed;left:0;right:0;bottom:10px;margin:0;text-align:center;font:500 12px 'Chakra Petch',Bahnschrift,sans-serif;opacity:.65;z-index:9}`
document.head.append(hide)
for(const i of ['careName','careGo'])document.getElementById(i).textContent=''          /* the health button of the preview never comes into a video */
const about=document.createElement('p');about.id='about';about.textContent='Preview of Maya’s Star map';document.body.append(about)
DATA.today={ask:TODAY.command,to:TODAY.planet,where:'what is new',state:'executing',steps:['Opening what is new'],say:'',items:[
 {n:'New today',scene:TODAY.scene,arg:0,foc:TODAY.foc,t:TODAY.title,l:TODAY.line,mod:TODAY.points.length?{k:'list',h:'What I can do now',r:TODAY.points}:null}]}
const later=(ms,f)=>setTimeout(f,ms)
window.begin=()=>{maya.setState('listening');document.getElementById('ask').textContent=TODAY.command;later(900,()=>maya.open('today',TODAY.command))}
if(!location.hash.includes('wait'))later(1500,begin)
}
