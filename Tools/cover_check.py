"""The clock of the health log in the window of 3.1 while others can see it. start_check.py Dev-3.1 fresh "serve 300" --brain qwen --window must run.
python cover_check.py <version> <folder with the hud files> <pictures>     Only an invented entry in the test folder."""
import asyncio,sys,time
from pathlib import Path
from playwright.async_api import async_playwright
BOX = Path(__file__).parent/'try'/sys.argv[1]; HUD = Path(sys.argv[2]); PIC = Path(sys.argv[3]); good,bad = 0,[]
def ok(x,what,more=''):
    global good
    good += bool(x)
    if not x: bad.append(what)
    print('  ok  ' if x else '  BAD ',what,'' if x else str(more)[:300],flush=True)
async def do(code):
    (BOX/'did.txt').unlink(missing_ok=True); (BOX/'do.tmp').write_text(code,'utf-8'); (BOX/'do.tmp').replace(BOX/'do.py')
    for _ in range(200):
        await asyncio.sleep(.1)
        if (BOX/'did.txt').exists(): assert (BOX/'did.txt').read_text('utf-8')=='ok',(BOX/'did.txt').read_text('utf-8'); return
    raise TimeoutError
def answer(body,kind):
    async def give(route): await route.fulfill(body=body,content_type=kind+'; charset=utf-8')
    return give
obs = lambda **s:do(f"asyncio.create_task(main.present.emit('obs',{s!r}))")
# what a viewer can read: only text that is really drawn, and the words that a style sheet draws
SEEN = """()=>{const out=[],w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);while(w.nextNode()){const t=w.currentNode,e=t.parentElement,r=document.createRange();r.selectNode(t);const b=r.getBoundingClientRect();
 if(t.data.trim()&&b.width&&b.height&&e.checkVisibility({opacityProperty:true,visibilityProperty:true})&&!['SCRIPT','STYLE'].includes(e.tagName))out.push(t.data.trim())}out.push(document.querySelector('#cap')?.dataset.t||'');return out.join(' | ')}"""
WORDS = ('health','seizure','113','since ','timer','reminder','epilep')
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome',headless=True,args=['--use-angle=d3d11','--enable-gpu','--mute-audio','--disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests']); c = await b.new_context(viewport=dict(width=1440,height=860)); errs = []
        for look in ('noctilux','star'):
            print(look); g = await c.new_page(); g.on('pageerror',lambda e:errs.append(str(e)[:200])); d = HUD/'looks'/look
            for name,kind in (('','text/html'),('hud.js','text/javascript'),('style.css','text/css')):
                body = (d/(name or 'index.html')).read_text('utf-8')
                await g.route('http://127.0.0.1:8799/'+name,answer(body,kind))
            g.on('console',lambda m:print('  page:',m.text[:200]) if m.type=='error' else None); await g.goto('http://127.0.0.1:8799/'); await g.wait_for_function("document.querySelector('#log').innerText.includes('chatbots')",timeout=15000); await g.wait_for_timeout(1500)
            async def until(x,t=6):
                end = time.time()+t
                while time.time()<end:
                    if await g.evaluate(x): return True
                    await asyncio.sleep(.05)
                return False
            async def words(): s = (await g.evaluate(SEEN)).lower(); return [w for w in WORDS if w in s]
            say = lambda t:g.evaluate("t=>send('question',t)",t)
            card = "!document.querySelector('#clockCard').hidden"
            await obs(on=True,live=False,recording=False); await g.wait_for_timeout(400)
            ok('health' in await words(),'alone: the button has its name'); await say('she has a seizure'); ok(await until(card),'alone: a sentence starts it'); ok('since ' in await words() or look=='star','alone: words as before',await words())
            await g.evaluate("noct.openRail('care',true)"); await g.wait_for_timeout(900)
            await obs(on=True,live=True,recording=False); await g.wait_for_timeout(900); ok(not await words(),'live: a clock without a word, panel closed',await words()); await g.screenshot(path=str(PIC/f'cover_{look}.png'))
            ok(await g.locator('#clockStop').is_visible(),'live: Stop is there')
            try: await g.click('#clockStop',timeout=2500); ok(await until('!('+card+')',3),'live: one click stops it')
            except Exception as e: ok(False,'live: one click stops it',e)
            await g.wait_for_timeout(700); ok(not await words(),'live: no word about it',await words())
            try: await g.click('#coverGo',timeout=2500); ok(await until(card,3),'live: one click starts it')
            except Exception as e: ok(False,'live: one click starts it',e)
            await do("sys.modules['jarvis_plugin_seizure_tracker'].waiting.clear()"); await say('the seizure is over'); ok(await until('!('+card+')'),'live: a sentence stops it'); await say('she has a seizure'); ok(await until(card),'live: a sentence starts it')
            await do("asyncio.create_task(main.present.emit('log','The health log had a problem: OSError'));asyncio.create_task(main.present.emit('partial','she has a seizure'))"); await g.wait_for_timeout(500); ok(not await words(),'live: nothing in the lines below',await words())
            await say('open the health log'); await g.wait_for_timeout(1200); ok(not await words(),'live: asked for by voice it stays closed',await words())
            await obs(on=False); await g.wait_for_timeout(500); ok(not await words(),'the line to OBS breaks: still covered',await words())
            await obs(on=True,live=False,recording=True); await g.wait_for_timeout(500); ok(not await words(),'recording: covered',await words())
            await obs(on=True,live=False,recording=False); await g.wait_for_timeout(500); ok(('timer' if look=='star' else 'health') in await words(),'over: the names are back',await words())
            await g.click('#clockStop' if look=='noctilux' else '#careGo'); ok(await until('!('+card+')'),'over: Stop'); await g.close(); await asyncio.sleep(1.5)
        ok(not errs,'no errors in the page',errs); await b.close(); print(f'{good} good, {len(bad)} bad',bad)
asyncio.run(main())
