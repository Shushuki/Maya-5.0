"""Opens a page that Maya built in a browser nobody sees, before Robin looks at it: does it load, does it make faults, does it hang, is it empty? And it takes the small picture.

try_(raw) is for play_maker. The rest runs in a program of its own (python play_test.py FOLDER), so a page that never ends can be stopped from outside.
"""
import contextlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LIMIT = 45
def try_(raw,limit=LIMIT,stop=lambda:False):
    """dict(ok, errors, png, hung, tested). tested False: there is no browser for it on this PC."""
    import time
    import play_server
    with tempfile.TemporaryDirectory(prefix='maya-play-') as folder:
        folder = Path(folder)
        (folder/'page.html').write_bytes(play_server.boxed(raw))
        (folder/'csp.txt').write_text(play_server.BOX.format("'none'").replace('sandbox allow-scripts; ',''),'utf-8')
        try:
            job = subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),str(folder)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,env={k:v for k,v in os.environ.items() if not k.upper().endswith(('_KEY','_TOKEN','_PASSWORD','_SECRET'))},
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
        except OSError:
            return dict(ok=True,errors=[],png=None,hung=False,tested=False)
        end,late = time.monotonic()+limit,False
        while job.poll() is None:
            if time.monotonic()>end or stop() or (folder/'hung').is_file():
                late = time.monotonic()>end or (folder/'hung').is_file()
                break
            time.sleep(.1)
        _kill(job)
        try:
            got = json.loads((folder/'result.json').read_text('utf-8'))
        except (OSError,ValueError):
            got = {}
        png = folder/'small.png'
        errors = got.get('errors',[])
        begun = (folder/'begun').is_file()
        late = late or begun and not stop() and not got.get('done')
        if late and begun:
            errors = ['The page never stops working: there is a loop without an end.']+errors
        return dict(ok=not errors,errors=errors[:8],png=png.read_bytes() if png.is_file() else None,hung=late and begun,tested=bool(begun))
def _kill(job):
    try:
        import psutil
        for p in psutil.Process(job.pid).children(recursive=True):
            try:
                p.kill()
            except psutil.Error:
                pass
    except Exception:
        pass
    with contextlib.suppress(OSError):
        job.kill()
    job.wait()

def main(folder):
    from playwright.sync_api import sync_playwright
    raw,csp = (folder/'page.html').read_bytes(),(folder/'csp.txt').read_text('utf-8')
    errors,out = [],{}
    def add(text):
        text = ' '.join(str(text).split())[:200]
        if text and text not in errors:
            errors.append(text)
    def keep(done=False):
        (folder/'result.json').write_text(json.dumps(dict(errors=errors,done=done)),'utf-8')
    with sync_playwright() as p:
        browser = None
        for kind in ('chrome','msedge'):
            try:
                browser = p.chromium.launch(channel=kind,headless=True,args=['--mute-audio','--disable-gpu','--disable-extensions'],proxy=dict(server='http://127.0.0.1:9'))
                break
            except Exception:
                continue
        if not browser:
            return
        g = browser.new_page(viewport=dict(width=1280,height=720),service_workers='block')
        g.set_default_timeout(8000)
        g.on('pageerror',lambda e:add(e))
        g.on('dialog',lambda d:d.dismiss())
        def serve(route):
            if route.request.url=='http://maya.test/' and route.request.is_navigation_request():
                return route.fulfill(body=raw,headers={'content-type':'text/html; charset=utf-8','content-security-policy':csp})
            if not route.request.url.startswith(('data:','blob:')) and not route.request.url.endswith('favicon.ico'):
                add('It wants something from the internet: '+route.request.url[:80])
            route.abort()
        g.route('**/*',serve)
        g.add_init_script("window.__bad=[];addEventListener('securitypolicyviolation',e=>__bad.push('It wants something that is not allowed: '+e.violatedDirective+' '+String(e.blockedURI).slice(0,60)))")
        (folder/'begun').write_text('1')
        try:
            g.goto('http://maya.test/',wait_until='load')
        except Exception:
            (folder/'hung').write_text('1')
            __import__('time').sleep(60) # try_() ends this program and the browser
        g.wait_for_timeout(900)
        seen = g.evaluate("()=>{const t=(document.body?.innerText||'').trim().length,c=[...document.querySelectorAll('canvas,svg,img,button,input')].filter(e=>{const r=e.getBoundingClientRect();return r.width>8&&r.height>8}).length;return{t,c,wide:document.documentElement.scrollWidth}}")
        if seen['t']<3 and not seen['c']:
            add('The page is empty: nothing can be seen.')
        g.screenshot(path=str(folder/'small.png'),timeout=8000)
        keep()
        # a few clicks and keys, because many faults only come then
        for b in g.query_selector_all('button')[:4]:
            try:
                b.click(timeout=700,no_wait_after=True)
            except Exception:
                pass
            g.wait_for_timeout(120)
        for k in ('ArrowLeft','ArrowRight','Space','ArrowUp','Enter'):
            g.keyboard.press(k)
            g.wait_for_timeout(60)
        g.wait_for_timeout(500)
        g.evaluate('1')
        if g.url!='http://maya.test/':
            add('It tries to lead to another address.')
        for t in g.evaluate('()=>window.__bad||[]')[:4]:
            add(t)
        g.screenshot(path=str(folder/'small.png'),timeout=8000)
        keep(True)
        browser.close()

if __name__=='__main__':
    main(Path(sys.argv[1]))
