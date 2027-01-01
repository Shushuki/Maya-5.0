"""python shot.py <page> <outdir> <w> <h> <plan>...   plan item = name|js|wait_ms   (name - takes no picture)"""
import sys
from playwright.sync_api import sync_playwright
page_,out,w,h,*plan=sys.argv[1:]
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--mute-audio'])
    g=b.new_page(viewport={'width':int(w),'height':int(h)})
    g.on('console',lambda m:print('CON',m.type,m.text[:1500]) if m.type in('error','warning') else None)
    g.on('pageerror',lambda e:print('ERR',e))
    g.goto('file:///'+page_.replace('\\','/'));g.wait_for_timeout(2500)
    print(g.evaluate('[Eng.card,Eng.pending.join(),maya.fps]'))
    for it in plan:
        n,js,ms=it.split('|')
        if js:g.evaluate('()=>{'+js+'}')
        g.wait_for_timeout(int(ms))
        if n!='-':g.screenshot(path=f'{out}/{n}.png');print(n,g.evaluate('[maya.fps,Eng.pending.join()]'))
    b.close()
