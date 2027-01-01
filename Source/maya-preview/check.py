"""Clicks through the preview like a person. python check.py <maya.html> <look a..f> [firefox]"""
import sys
from playwright.sync_api import sync_playwright
page_,look,*ff=sys.argv[1:];bad=[];n=0
with sync_playwright() as p:
    b=p.firefox.launch(firefox_user_prefs={'webgl.force-enabled':True}) if ff else p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--mute-audio'])
    g=b.new_page(viewport={'width':1600,'height':900});g.set_default_timeout(9000)
    g.on('console',lambda m:bad.append('console '+m.text[:400]) if m.type=='error' else None);g.on('pageerror',lambda e:bad.append('page '+str(e)))
    g.goto('file:///'+page_);g.wait_for_timeout(1200)
    def ok(name,js,ms=9000):
        global n
        n+=1
        try:g.wait_for_function(js,timeout=ms)
        except Exception:bad.append(name+' | '+str(g.evaluate("[document.querySelector('#title').textContent,document.querySelector('#state').textContent,document.body.className]")))
    T=lambda t:f"document.querySelector('#title').textContent==={t!r}&&maya.vis&&maya.vis.go===1&&!document.querySelector('#dlg').hidden"
    g.click(f"#looks button[data-k={look}]");ok('look',f"document.body.dataset.look==='{look}'&&!document.body.classList.contains('swap')",5000);g.wait_for_timeout(1500)
    g.click('#fn6 .lab' if look=='c' else '#fn6 .hit');ok('orb Look up',T('James Webb Space Telescope'));ok('picture drawn',"maya.s.view.J.has&&maya.s.view.a===1&&document.body.classList.contains('told')")
    g.click('#next');ok('next',"document.querySelector('#title').textContent==='Far away and long ago'");g.click('#tabs button:nth-child(3)');ok('third',"document.querySelector('#title').textContent==='It travels along with Earth'")
    g.click('#full');ok('full',"document.body.classList.contains('full')");g.keyboard.press('Escape');ok('smaller',"!document.body.classList.contains('full')")
    g.click('#careGo');ok('health timer with a window open',"document.querySelector('#care').classList.contains('run')");g.click('#careGo');ok('timer stopped',"!document.querySelector('#care').classList.contains('run')")
    g.click('#close');ok('close',"!maya.vis&&document.querySelector('#dlg').hidden")
    g.fill('#cmd','what is the weather in Tokyo');g.press('#cmd','Enter');ok('typed weather',T('Tokyo, today'));ok('she finished',"document.querySelector('#state').textContent==='Idle'")
    g.fill('#cmd','play the video');g.press('#cmd','Enter');ok('typed video',T('Ocean flight'));g.click('#play');ok('pause',"document.querySelector('#play').textContent==='Play'");g.click('.beats button:nth-child(2)');ok('chapter',"document.querySelector('#at').textContent.startsWith('0:0')")
    g.fill('#cmd','system');g.press('#cmd','Enter');ok('system',T('Your PC is calm'));g.keyboard.press('Escape');ok('escape',"!maya.vis")
    g.evaluate("maya.room(0)");ok('memory',T('What I know about you'));g.click('.opt button');ok('memory opened',"document.querySelector('.opt span').className===''");g.click('#close');ok('closed',"!maya.vis")
    g.click('#talk');ok('talk',"document.querySelector('#state').textContent==='Listening'");g.click('#stop');ok('stop',"document.querySelector('#state').textContent==='Idle'")
    g.fill('#cmd','beast mode');g.press('#cmd','Enter');ok('beast',"document.querySelector('#mode').textContent==='Beast Mode'")
    g.fill('#cmd','ghost mode');g.press('#cmd','Enter');ok('ghost',"document.body.classList.contains('ghost')");g.click('#careGo');ok('timer in ghost',"document.querySelector('#care').classList.contains('run')");g.click('#careGo');g.click('#unghost');ok('back',"!document.body.classList.contains('ghost')")
    g.fill('#cmd','send the mail');g.press('#cmd','Enter');ok('question',"document.querySelector('#permit').open");g.click('#permit [value=no]');ok('answered',"!document.querySelector('#permit').open")
    g.click('#speedB');ok('speed',"/pictures a second/.test(document.querySelector('#speed')?.textContent)");print(look,*ff,g.evaluate("document.querySelector('#speed').textContent"));g.click('#sideClose');ok('nothing cut off',"document.documentElement.scrollWidth<=innerWidth")
    b.close()
print(look,*ff,n-len(bad),'of',n,'ok',*bad,sep='\n  ' if bad else ' ')
