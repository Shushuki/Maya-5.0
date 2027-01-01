"""The window of 4.0 on the real program (start_check.py Maya-4.0 fresh "serve 600" --window must run): python window_page.py [folder for pictures] [part ...]
Silent and hidden. The sentences are invented, the data are those of the test folder."""
import asyncio,sys,time
from pathlib import Path
from playwright.async_api import async_playwright
import os; N = os.environ.get('MAYA_V','Maya-5.0'); BOX = Path(__file__).parent/'try'/N; PIC = Path(sys.argv[1]) if len(sys.argv)>1 else BOX; PARTS = sys.argv[2:]; good = 0; bad = []
def ok(x,what,more=''):
    global good
    if x: good += 1
    else: bad.append(what)
    print('  ok  ' if x else '  BAD ',what,'' if x else str(more)[:300],flush=True)
async def do(code):
    (BOX/'did.txt').unlink(missing_ok=True); (BOX/'do.tmp').write_text(code,'utf-8'); (BOX/'do.tmp').replace(BOX/'do.py')
    for _ in range(300):
        await asyncio.sleep(.1)
        if (BOX/'did.txt').exists(): r = (BOX/'did.txt').read_text('utf-8'); assert r=='ok',r; return
    raise TimeoutError(code)
SPY = '''()=>{const L=maya.link;window.saw=[];window.loud=[];window.subsaw=[];L.on('state',s=>saw.push(s));const t=L.take.bind(L);L.take=(k,d)=>{if(k==='level')loud.push(d);if(k==='sentence')subsaw.push(d);if(k==='done')saw.push('done');return t(k,d)}}'''
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--mute-audio']); c = await b.new_context(viewport=dict(width=1440,height=860)); errs = []
        g = await c.new_page(); g.on('pageerror',lambda e:errs.append(str(e)[:300])); g.on('console',lambda m:errs.append(m.text[:200]) if m.type=='error' else None)
        J = lambda x:g.evaluate(x); txt = lambda s:g.evaluate('s=>document.querySelector(s)?.innerText??""',s)
        async def until(x,t=30):
            end = time.time()+t
            while time.time()<end:
                if await J(x): return True
                await asyncio.sleep(.05)
            return False
        async def shot(n): await g.screenshot(path=str(PIC/f'real_{n}.png'))
        async def say(t): await J('saw.length=loud.length=subsaw.length=0'); await g.fill('.bar input',t); await g.keyboard.press('Enter')
        calm = lambda t=60:until("maya.link.state==='idle'",t)
        async def start():
            await g.goto('http://127.0.0.1:8799/'); assert await until('window.maya&&maya.link.online',20); await J(SPY); await g.wait_for_timeout(2600)
        want = lambda n:not PARTS or n in PARTS
        await start(); t = await txt('.top'); ok(N.replace('-',' ') in t and 'Connected' in t and 'Personal Companion' in t,'top: name, version, connected, mode',t); ok(await g.title()==N.replace('-',' '),'title'); await shot('home')
        ok(await J("[...document.querySelectorAll('.side .nav[data-k]')].filter(e=>e.offsetParent).map(e=>e.dataset.k).join()")=='home,care,settings','only pages that work')
        await J("maya.store.set('talk',true)")
        if want('talk'):
            await say('Tell me in five short sentences what a lighthouse keeper does all day.'); ok(await until("saw.includes('thinking')"),'thinking'); ok(await until("maya.link.state==='speaking'",40),'speaking'); await g.wait_for_timeout(1500); await shot('speaking')
            L = await J('loud'); ok(len(L)>20 and max(L)>.15 and len({round(x,2) for x in L})>8,'level follows her voice',L[:20]); ok(await J("subsaw.some(s=>s.on&&s.text)") and await txt('.subs')!='','subtitle',await J('subsaw'))
            n = await J("performance.now()"); await g.keyboard.press('Escape'); ok(await until("saw.includes('interrupted')",3),'Stop: interrupted',await J('saw')); d = await J('performance.now()')-n; ok(d<400,f'Stop shows after {d:.0f} ms'); ok(await until("maya.link.state==='idle'",5),'and rests'); m = await J('loud.length'); await g.wait_for_timeout(1500); ok(await J('loud.length')-m<4,'silent after Stop'); ok(await J("subsaw.at(-1).cut===true"),'sentence was cut')
            await say('What is seven times eight?'); await until("maya.link.state==='speaking'",40); ok(await calm(),'an answer to its end',await J('saw')); t = await txt('.log'); ok('56' in t or 'ifty' in t,'answer stands there',t[-300:]); ok(await J("!saw.includes('interrupted')"),'no false interruption'); r = await J('subsaw'); ok(sum(s['on'] for s in r)==sum(not s['on'] for s in r)>0,'each sentence begins and ends',r)
        if want('ears'):
            await J("document.querySelector('.top .st:last-of-type')"); await g.click('.top button.st'); ok(await until("document.querySelector('.top').innerText.includes('Microphone on')",10),'microphone on'); await g.wait_for_timeout(9000)
            await J('saw.length=loud.length=0'); await do("await asyncio.to_thread(hear,'Hey Maya! What time is it?')" if 0 else "hear('Hey Maya. What time is it?')")
            ok(await until("saw.includes('listening')",25),'she hears her name',await J('saw')); await g.wait_for_timeout(500); await shot('listening'); ok(await until("saw.includes('speaking')",40),'and answers',await J('saw')); ok(await J('loud.some(x=>x>.05)'),'microphone level'); t = await txt('.log'); ok('time' in t.lower(),'what was heard stands there',t[-200:]); await calm()
            n = await txt('.log'); await J('saw.length=0'); await g.click('.bar .big'); ok(await until("saw.includes('listening')",8),'talk button listens'); await do("hear('What is two plus three?')"); ok(await until("saw.includes('speaking')",40),'answers after the button',await J('saw')); await calm(); ok('5' in (await txt('.log'))[len(n):] or 'ive' in (await txt('.log'))[len(n):],'right answer',(await txt('.log'))[len(n):])
            await g.click('.top button.st'); ok(await until("document.querySelector('.top').innerText.includes('Microphone off')",5),'microphone off')
        if want('ask'):
            await say('forget everything you know about me'); await g.wait_for_selector('.dlg',timeout=40000); await shot('ask'); t = await txt('.dlg'); print('     ',t.replace('\n',' | ')); await g.click('.dlg footer .btn:has-text("No")'); ok(await until("!document.querySelector('.dlg')",3),'question closes'); await calm(); ok('done' not in await J('saw'),'nothing was done')
        if want('private'):
            await say('remember that my favourite tea is Zanzibar mint'); await until("saw.includes('thinking')||saw.includes('executing')||saw.includes('speaking')",20); await g.wait_for_timeout(1500)
            if await J("!!document.querySelector('.dlg')"): await g.click('.dlg footer .btn:has-text("Yes")')
            await calm(); await say('what do you remember about me'); await until("saw.includes('speaking')",40); await calm(); ok(await J("document.querySelectorAll('.log button.priv').length")>0,'what she remembers is behind a click',(await txt('.log'))[-300:])
            await shot('private'); await J("[...document.querySelectorAll('.log button.priv')].at(-1).click()"); t = await txt('.log'); ok('anzibar' in t,'a click opens it',t[-300:])
            await do("sys.modules['jarvis_plugin_obs_tools']._seen_live = True"); ok(await until("document.querySelector('.banner').innerText.includes('live')",5),'live is shown'); ok(not await J("document.body.innerHTML.includes('anzibar')"),'live: nothing private in the window'); ok(await J("document.querySelectorAll('.log button.priv').length")==0,'live: no way to open it'); await shot('live')
            await say('My invented secret is purple walrus.'); await g.wait_for_timeout(3000); await until("maya.link.state==='idle'",60); ok(not await J("document.querySelector('.log').innerHTML.includes('walrus')"),"live: new words are hidden in the conversation"); await shot('live2')
            await do("sys.modules['jarvis_plugin_obs_tools']._seen_live = False"); ok(await until("document.querySelector('.banner').innerText===''",5),'live is over')
        if want('modes'):
            for name,shows in (('Quiet Mode','quiet'),('Practice Mode','practice'),('Personal Companion','companion')):
                await calm(); await g.click('.modeb'); await g.click(f'.mi:has-text("{name}")'); ok(await until(f"document.querySelector('.modeb').innerText.includes('{name}')",40),'mode '+shows,await txt('.top')); await g.wait_for_timeout(800)
                if shows=='practice': await g.wait_for_timeout(9000); await shot('practice')
            await calm(90)
        if want('care'):
            await say('she has a seizure'); ok(await until("!document.querySelector('.carepill').hidden",4),'timer at once'); await shot('timer'); ok(not 'seizure' in (await txt('.log')).lower(),'not in the conversation',await txt('.log')); await g.click('.side .nav[data-k=care]'); ok(await until("!!document.querySelector('.carecounts')",5),'health page opens'); await g.wait_for_timeout(500); await shot('care')
            await do("sys.modules['jarvis_plugin_obs_tools']._seen_live = True"); await until("document.querySelector('.banner').innerText.includes('live')",5); ok(not await J("!!document.querySelector('.carecounts')||document.body.innerText.includes('Health log')") and (await txt('.caretime.big'))!='','live: entries gone, timer stays'); await shot('care_live')
            NAMES = "/health|seizure|113|since|timer|reminder|log\\b/i.test(document.body.innerText.replace(document.querySelector('.log')?.innerText||'',''))"
            ok(not await J(NAMES),'live: a clock without any word'); await g.click('.side .nav[data-k=home]'); await g.wait_for_timeout(400); ok(not await J(NAMES) and await txt('.carepill .caretime')!='','live: the same on the other pages'); await shot('pill_live')
            await g.click('.carepill .btn'); ok(await until("document.querySelector('.carepill').hidden",3),'live: one click stops it'); ok((await txt('.toasts')).strip()=='','live: no word about it'); await say('she has a seizure'); ok(await until("!document.querySelector('.carepill').hidden",4),'live: a sentence starts it'); ok(not await J(NAMES),'live: still no word')
            await J("location.assign('/classic/')"); await g.wait_for_selector('#clockCard:not([hidden])',timeout=15000); await g.wait_for_timeout(1500); ok(not await J("/health|seizure|113|since|timer/i.test(document.body.innerText)"),'classic window, live: only a clock',await J("document.querySelector('#clockCard').innerText")); await shot('classic_live'); await g.click('#clockStop'); ok(await until("document.querySelector('#clockCard').hidden",4),'classic window: Stop'); ok(not await J("/health|seizure|113|timer/i.test(document.body.innerText)"),'classic window: no word after it'); await start(); await do("sys.modules['jarvis_plugin_obs_tools']._seen_live = False"); await until("document.querySelector('.banner').innerText===''",5); await g.click('.top [data-tip^="Hide private"]'); ok(await until("document.querySelector('.banner').innerText.includes('hidden')",4) and not await J(NAMES),'a click hides it too, for a call'); await g.click('.top [data-tip^="Hide private"]'); await until("document.querySelector('.banner').innerText===''",5); await say('she has a seizure'); await until("!document.querySelector('.carepill').hidden",4)
            await do("sys.modules['jarvis_plugin_obs_tools']._seen_live = False"); await until("document.querySelector('.banner').innerText===''",5)
            REACH = "(()=>{const b=[...document.querySelectorAll('.carepill .btn,.caretop .btn')].find(b=>/^(Stop|It is over)$/.test(b.textContent)&&b.offsetParent);if(!b)return false;const r=b.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===b})()"
            for k in ('home','settings','care'):
                await g.click(f'.side .nav[data-k={k}]'); await g.wait_for_timeout(700); ok(await J(REACH),f'Stop can be pressed on: {k}')
                await J("(()=>{const x=document.createElement('div');x.style.height='3000px';x.id='tall';(document.querySelector('.care')||document.querySelector('.pagebox')).append(x);document.querySelector('.pagebox').scrollTop=1500})()"); await g.wait_for_timeout(300); ok(await J(REACH),f'and scrolled down on: {k}'); await J("document.querySelector('#tall').remove()")
                if k!='care': await J("(()=>{const v=document.createElement('div');v.className='veil';v.id='v';document.body.append(v)})()"); ok(await J(REACH),f'and over an open dialog on: {k}'); await J("document.querySelector('#v').remove()")
            await g.click('.side .nav[data-k=home]'); await g.wait_for_timeout(400); ok(not await J("document.querySelector('.carepill').hidden"),'timer stands on every page'); await g.click('.carepill .btn:has-text("Stop")'); ok(await until("document.querySelector('.carepill').hidden",5),'timer stops'); ok(not await J("!!document.querySelector('.carecounts')"),'entries leave with the page')
        if want('flash'):
            # every picture that is drawn while she listens, thinks, speaks and is stopped, as 32 x 20 fields; how often does one field get 10 % brighter and darker again within a second
            await J("""()=>{const a=maya.spirit,d=a.draw.bind(a),k=new OffscreenCanvas(640,400),x=k.getContext('2d',{willReadFrequently:true}),lin=v=>(v/=255)<=.04045?v/12.92:((v+.055)/1.055)**2.4;const L=Float32Array.from({length:256},(_,i)=>lin(i));window.film=[];a.draw=()=>{d();x.fillStyle='#070a16';x.fillRect(0,0,640,400);x.drawImage(a.canvas,0,0,640,400);const p=x.getImageData(0,0,640,400).data,r=new Array(641).fill(0);r[0]=performance.now();for(let i=0,n=0;i<p.length;i+=4,n++)r[1+Math.floor(n/640/20)*32+Math.floor(n%640/20)]+=(.2126*L[p[i]]+.7152*L[p[i+1]]+.0722*L[p[i+2]])/400;film.push(r)}}""")
            await say('Tell me a story in six long sentences about a snail that wants to win a race.'); await until("maya.link.state==='speaking'",40); await g.wait_for_timeout(9000); await g.keyboard.press('Escape'); await g.wait_for_timeout(1500); await say('And one sentence about its shoes.'); await until("maya.link.state==='speaking'",40); await calm()
            film = await J('film'); worst = 0; times = [r[0] for r in film]
            for i in range(1,641):
                lo = hi = film[0][i]; way = 0; at = []
                for r in film:
                    v = r[i]
                    if way>=0:
                        hi = max(hi,v)
                        if hi-v>=.1: at.append(r[0]); way = -1; lo = v; continue
                    if way<=0:
                        lo = min(lo,v)
                        if v-lo>=.1 and lo<.8: at.append(r[0]); way = 1; hi = v
                worst = max([worst]+[sum(1 for b in at[n:] if b-a<=1000)/2 for n,a in enumerate(at)])
            gap = sorted(b-a for a,b in zip(times,times[1:])); ok(worst<=2,f'{len(film)} pictures, middle distance {gap[len(gap)//2]:.0f} ms: at most {worst:g} flashes a second in any spot')
        if want('obs'):
            o = await c.new_page(); await o.goto('http://127.0.0.1:8799/?view=obs'); await o.wait_for_timeout(1500); await o.evaluate("()=>{window.saw=[];maya.link.on('state',s=>saw.push(s))}"); await g.bring_to_front(); await say('Say hello to the camera.'); await until("saw.includes('speaking')",40); await calm(); s = await o.evaluate('saw'); ok('speaking' in s and s[-1]=='idle','the picture for OBS follows',s); ok((await o.evaluate('document.body.innerText')).strip()=='','and has no text'); await o.close()
        if want('classic'):
            await g.click('.side .nav[data-k=settings]'); await g.wait_for_timeout(500); await shot('settings'); await g.click('.card .btn:has-text("Open")'); await g.wait_for_timeout(5000); ok('/classic/' in g.url and await txt('#link')!='Offline','classic window works',await txt('#link')); await shot('classic'); await g.click('#mayaVersion a'); ok(await until('window.maya&&maya.link.online',15),'and back'); await J(SPY); await J("maya.store.set('page','home')"); await g.wait_for_timeout(1500)
        if want('line'):
            await do("asyncio.ensure_future(sys.modules['window'].page.ws.close())"); ok(await until('!maya.link.online',5),'break is shown'); ok(await until('maya.link.online',15),'and it connects again'); ok('Maya 4.0' in await txt('.top'),'top is filled again')
        ok(not [e for e in errs if '409' not in e and 'WebSocket' not in e],'no errors in the page',errs); print(good,'good,',len(bad),'bad',bad); await b.close()
asyncio.run(main())
