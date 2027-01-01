"""clip_film.py <folder>: films Maya's page in a hidden browser, for plugins/visualizer_clip.py. A program of its own, so the work never makes her voice stutter.

The folder holds job.json: {page, view, messages, ffmpeg, out}. The page comes from the files in 'page' and hears only 'messages', so nothing of the
real page can be in the picture: no conversation, no reminders, no health log. The browser reaches no website and no server. Prints one line of JSON."""
import base64
import json
import subprocess
import sys
import time
from pathlib import Path

KINDS = dict(html='text/html',css='text/css',js='text/javascript',svg='image/svg+xml',png='image/png',jpg='image/jpeg',woff2='font/woff2')
HOME = 'http://127.0.0.1:8799/'         # never opened: every request is answered below
LINE = """(()=>{window.WebSocket=class extends EventTarget{constructor(){super();this.readyState=0;window.clipLine=this;setTimeout(()=>{this.readyState=1;this.onopen?.({});this.dispatchEvent(new Event('open'))},30)}send(){}close(){}};
window.clipSay=(kind,data)=>clipLine.onmessage({data:JSON.stringify({kind,data})})})()"""
# The health log is private, so its buttons are not in a video that others may see
HIDE = '#carePill,#careBtn,#clockCard{display:none!important}'
HAND = """(()=>{const c=document.createElement('div');Object.assign(c.style,{position:'fixed',zIndex:99,width:'26px',height:'26px',borderRadius:'50%',border:'3px solid #fff',boxShadow:'0 0 10px #000',pointerEvents:'none',left:'-50px',top:0,transform:'translate(-50%,-50%)'});document.body.append(c);
addEventListener('pointermove',e=>{c.style.left=e.clientX+'px';c.style.top=e.clientY+'px'},true);addEventListener('pointerdown',()=>c.style.background='rgba(255,255,255,.6)',true);addEventListener('pointerup',()=>c.style.background='none',true)})()"""
FIND = """()=>{const at=e=>{const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2,r.width,r.height]};const big=(e,n)=>e.getBoundingClientRect().width>n;const card=[...document.querySelectorAll('.holo')].find(e=>big(e,200)&&!e.hidden);const pic=card&&[...card.querySelectorAll('.holoPic')].find(e=>big(e,60));
return {loose:[...document.querySelectorAll('.loose')].map(at),main:pic?at(pic):null,card:card?at(card):null}}"""

def film(job,folder):
    from playwright.sync_api import sync_playwright
    page,(w,h) = Path(job['page']),job['view']
    frames,wrong = [],[]
    with sync_playwright() as p:
        browser = None
        for kind in ('chrome','msedge'):
            try:
                browser = p.chromium.launch(channel=kind,headless=True,args=['--use-angle=d3d11','--enable-gpu','--ignore-gpu-blocklist','--mute-audio'])
                break
            except Exception:
                continue
        if not browser:
            raise RuntimeError('I found no Chrome or Edge to film with.')
        try:
            g = browser.new_page(viewport=dict(width=w,height=h))
            g.on('pageerror',lambda e:wrong.append(str(e)[:200]))
            def serve(route):
                url = route.request.url
                name = url[len(HOME):].split('?')[0] or 'index.html' if url.startswith(HOME) else ''
                file = (page/name).resolve()
                if not name or not file.is_relative_to(page.resolve()) or not file.is_file() or file.suffix[1:] not in KINDS:
                    return route.fulfill(status=204)
                route.fulfill(body=file.read_bytes(),content_type=KINDS[file.suffix[1:]])
            g.route('**/*',serve)
            g.add_init_script(LINE)
            g.goto(HOME)
            g.add_style_tag(content=HIDE)
            g.wait_for_timeout(1500)
            say = lambda m:g.evaluate('([k,d])=>clipSay(k,d)',[m['kind'],m['data']])
            for m in job['messages']:
                if m.get('first'):
                    say(m)
            g.wait_for_timeout(600)
            g.evaluate(HAND)
            line = g.context.new_cdp_session(g)
            def got(e):
                file = folder/f'{len(frames):05}.jpg'
                file.write_bytes(base64.b64decode(e['data']))
                frames.append((e['metadata']['timestamp'],file.name))
                line.send('Page.screencastFrameAck',dict(sessionId=e['sessionId']))
            line.on('Page.screencastFrame',got)
            line.send('Page.startScreencast',dict(format='jpeg',quality=88,maxWidth=w,maxHeight=h,everyNthFrame=2))
            for m in job['messages']:
                if not m.get('first'):
                    say(m)
                    g.wait_for_timeout(m.get('wait',0))
            g.wait_for_timeout(2300)
            act(g,w,h)
            g.wait_for_timeout(900)
            line.send('Page.stopScreencast')
        finally:
            browser.close()
    return frames,wrong

def act(g,w,h):
    """What the hand does: pulls the main picture out of the card, turns it, throws another one and moves the card."""
    spot = [w*.47,h*.83]
    g.mouse.move(*spot)
    def go(x,y,ms):
        n,a = max(2,ms//25),spot[:]
        x,y = min(w-20,max(20,x)),min(h-20,max(20,y))
        for i in range(1,n+1):
            k = i/n
            k = k*k*(3-2*k)
            g.mouse.move(a[0]+(x-a[0])*k,a[1]+(y-a[1])*k)
            g.wait_for_timeout(12)
        spot[:] = [x,y]
    see = g.evaluate(FIND)
    cx,cy = w*.4,h*.44                      # where the picture is shown
    if see['main']:
        x,y = see['main'][:2]
        go(x,y,500)
        g.mouse.down()
        go(cx,cy,900)
        g.wait_for_timeout(200)
        g.mouse.up()
        g.wait_for_timeout(500)
        g.mouse.down(button='right')
        go(cx+w*.13,cy-h*.04,800)
        go(cx-w*.1,cy+h*.05,900)
        go(cx,cy,500)
        g.mouse.up(button='right')
        g.wait_for_timeout(400)
    # The one that is thrown lies free: not below the picture in the middle
    others = [r for r in g.evaluate(FIND)['loose'] if abs(r[0]-cx)>w*.14 or abs(r[1]-cy)>h*.26]
    if others:
        x,y = min(others,key=lambda r:r[0])[:2]
        go(x,y,400)
        g.mouse.down()
        go(x+w*.03,y+h*.05,250)
        go(x+w*.42,h*.8,330)
        g.mouse.up()
        g.wait_for_timeout(900)
    card = g.evaluate(FIND)['card']
    if card:
        x,y = card[0]-card[2]*.2,card[1]-card[3]/2+34          # its title bar
        go(x,y,500)
        g.mouse.down()
        go(x-w*.125,y+h*.18,800)
        g.wait_for_timeout(250)
        go(x,y+h*.02,600)
        g.mouse.up()
        g.wait_for_timeout(300)

def join(job,folder,frames):
    rows = []
    for n,(when,name) in enumerate(frames):
        rows.append(f"file '{name}'\nduration {max(.001,(frames[n+1][0]-when) if n+1<len(frames) else .04):.4f}")
    (folder/'list.txt').write_text('ffconcat version 1.0\n'+'\n'.join(rows)+'\n','utf-8')
    done = subprocess.run([job['ffmpeg'],'-hide_banner','-nostdin','-loglevel','error','-y','-f','concat','-safe','0','-i','list.txt','-an','-vf',
        'fps=30,scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709',
        '-c:v','libx264','-preset','veryfast','-crf','18','-movflags','+faststart','clip.mp4'],cwd=folder,capture_output=True,text=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if done.returncode or not (folder/'clip.mp4').is_file():
        raise RuntimeError('FFmpeg could not make the video: '+done.stderr.strip()[-200:])

if __name__=='__main__':
    folder = Path(sys.argv[1]).resolve()
    job = json.loads((folder/'job.json').read_text('utf-8'))
    began = time.monotonic()
    try:
        frames,wrong = film(job,folder)
        if len(frames)<60:
            raise RuntimeError('The page did not move, so there is nothing to see.')
        join(job,folder,frames)
        print(json.dumps(dict(ok=True,frames=len(frames),seconds=round(frames[-1][0]-frames[0][0],1),took=round(time.monotonic()-began,1),wrong=wrong[:3])))
    except Exception as exc:
        print(json.dumps(dict(ok=False,why=str(exc)[:300] or type(exc).__name__)))
