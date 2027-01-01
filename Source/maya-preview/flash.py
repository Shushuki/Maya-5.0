"""Looks for flashing in the whole page, window and text included. python flash.py <maya.html> <look a..f> <group 1..4>
Every picture the browser puts on screen is split in 144 fields. Counted per field: opposing changes of brightness (10% or more,
darker side under 0.8) and of red (20 of 320 or more, counted even when the red is not saturated, so stricter than the rule), in the worst second. The WCAG limit is 3 flashes, so 6 opposing changes."""
import sys,io,base64,numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
page_,look,group=sys.argv[1:4]
kind=lambda k,n:[(f"maya.open('{k}')",7000)]+[(f"maya.pick({i})",2200) for i in range(1,n)]
moods=[(f"maya.setState('{s}')",1900) for s in('listening','thinking','speaking','executing','searching','error','idle')]
G={'1':kind('search',3)+kind('weather',3)+kind('pictures',3)+[("maya.shut()",1500)],
 '2':kind('ideas',3)+kind('video',3)+kind('paper',2)+[("maya.setFull(true)",1300),("maya.setFull(false)",1300),("maya.room(5)",4500),("maya.room(2)",4500),("maya.shut()",1500)],
 '3':moods+[("maya.setMode('beast')",1200)]+moods+[("maya.setMode('local')",1200)]+moods[:6]+[("maya.setMode('ghost')",1800),("maya.setMode('gaming')",1800),("maya.setMode('standard')",1800)],
 '4':kind('weather',1)+[("window.I=setInterval(()=>document.querySelector('#next').click(),250)",6000),("clearInterval(I);window.I=setInterval(()=>maya.setState(['idle','thinking','error','speaking'][Math.random()*4|0]),200)",5000),
  ("clearInterval(I);window.n=0;window.I=setInterval(()=>maya.setMode(['beast','local','standard'][n++%3]),250)",5000),("clearInterval(I);maya.setMode('standard');window.n=0;window.I=setInterval(()=>maya.setLook('abcdef'[n++%6]),250)",8000),
  ("clearInterval(I);window.n=0;window.I=setInterval(()=>document.querySelector('#fn'+(n++%8)).click(),400)",7000),("clearInterval(I)",3000),("window.I=setInterval(()=>maya.vis?maya.shut():maya.open('pictures'),900)",7000),("clearInterval(I)",1500)]}[group]
def worst(v,step,dark):
    hi=lo=v[0][1];up=None;fl=[]
    for t,x in v:
        hi=max(hi,x);lo=min(lo,x)
        if up is not True and x-lo>=step and lo<dark:fl.append(t);up=True;hi=x
        elif up is not False and hi-x>=step and x<dark:fl.append(t);up=False;lo=x
        if up is True and x>=hi:lo=x
        if up is False and x<=lo:hi=x
    return max([(sum(1 for u in fl if t<=u<t+1),t) for t in fl] or [(0,0)])
F=[];done=[]
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--mute-audio']);g=b.new_page(viewport={'width':1280,'height':720})
    g.on('console',lambda m:print('CON',m.text[:600]) if m.type=='error' else None);g.on('pageerror',lambda e:print('ERR',e))
    g.goto('file:///'+page_);g.evaluate(f"maya.setLook('{look}')");g.wait_for_timeout(3000)
    c=g.context.new_cdp_session(g)
    def got(e):
        F.append((e['metadata']['timestamp'],e['data']))
        if not done:c.send('Page.screencastFrameAck',{'sessionId':e['sessionId']})
    c.on('Page.screencastFrame',got);c.send('Page.startScreencast',{'format':'jpeg','quality':85,'maxWidth':320,'maxHeight':180,'everyNthFrame':1})
    M=[]
    for js,ms in G:M.append((g.evaluate('()=>{'+js+';return Date.now()/1000}'),js));g.wait_for_timeout(ms)
    done.append(1);c.send('Page.stopScreencast');g.wait_for_timeout(200);b.close()
L=[]
for t,d in F:
    a=(np.asarray(Image.open(io.BytesIO(base64.b64decode(d))).convert('RGB').resize((320,180)),dtype=np.float32)/255)**2.2
    L.append((t,a.reshape(9,20,16,20,3).mean((1,3))))
per={}
for y in range(9):
    for x in range(16):
        r=[(t,o[y,x]) for t,o in L];lum=worst([(t,.2126*v[0]+.7152*v[1]+.0722*v[2]) for t,v in r],.1,.8)
        red=worst([(t,max(0,v[0]-v[1]-v[2])) for t,v in r],20/320,9)
        for n,(k,t) in(('light',lum),('red',red)):per[n]=max(per.get(n,(0,)),(k,([j for t0,j in M if t0<=t] or ['start'])[-1][-60:],x,y))
gap=np.diff([t for t,_ in F]);print(look,group,'pictures',len(F),'a second',round(1/np.median(gap)),per)
