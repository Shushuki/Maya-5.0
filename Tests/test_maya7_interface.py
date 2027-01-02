"""The real window of Maya 7 with the real playground behind it, in a browser that nobody sees. Her brain, Twitch, TikTok, OBS and Discord are stand-ins, and nothing goes online.

"Test Maya 7 Interface.bat" runs this file. Close Maya first: the test needs the address of her window (127.0.0.1:8766).
"""
import asyncio, http.server, json, os, re, sys, threading, time, unittest
from pathlib import Path
import test_playground as T
from test_playground import D, F, HERE, M, P, PAGE, R, S, W, store, stage
UI = HERE / 'Source' / 'interface' / 'maya4'; PORT = 8766
src = (HERE / 'Source/python/main.py').read_text('utf-8-sig'); BOXES = ' '.join(f'http://localhost:{n}' for n in range(21320, 21326)) + ' ' + ' '.join(f'http://127.0.0.1:{n}' for n in range(21320, 21326))
CSP = f"default-src 'self'; connect-src 'self' ws://127.0.0.1:{PORT}; frame-ancestors 'none'; object-src 'none'; img-src 'self' data: {BOXES}; frame-src {BOXES}; media-src 'self' blob:"
class Files(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        name = self.path.split('?')[0].strip('/') or 'index.html'; kind = dict(html='text/html', js='text/javascript', css='text/css').get(name.rsplit('.', 1)[-1])
        raw = (UI / name).read_bytes() if kind and '/' not in name and (UI / name).is_file() else b''; self.send_response(200 if raw else 404)
        for k, v in (('Content-Type', kind or 'text/plain'), ('Content-Length', str(len(raw))), ('Content-Security-Policy', CSP), ('Cache-Control', 'no-store')): self.send_header(k, v)
        self.end_headers(); self.wfile.write(raw)
DESK = dict(state='idle', mic='usual', deaf=False, private=False, mute=False, paused=False, away=False, show='twitch', showname='my own Twitch show', hushed=False, robin=dict(known=True, muted=False), twitch=True, tiktok='disconnected', obs=dict(on=True, scene='Gaming', live=False, recording=False, scenes=['Gaming'], sounds=[], frames={}), spoken=[], taught=[], ears='careful', says='', next='', drafts=[], line=[], trail=[dict(n=1, who='SockCaptain', text='hello', kind='chat', where='twitch', state='answered', why='', at=0, ago=6)], robinsaid=[], talk=[], clock={}, counts=dict(received=1, answered=1, skipped=0), silence=1, pc=dict(cpu=23, ram=51, gpu=38), quiet=dict(window=False, model='gemma'), set={}, keys=dict(on=True, taken=[], clash={}, talk={}), faces=['happy'], can=dict(finish=True))
SOCKET = "if(location.port==='%d'&&!window.opener){window.WebSocket=class{constructor(){this.readyState=1;window.__ws=this;setTimeout(()=>{this.onopen&&this.onopen();this.onmessage({data:JSON.stringify({kind:'hello',data:{user:'Robin',version:'5.0',pages:[],mic:true,sound:true,mode:{name:'host'},modes:['companion']}})})},60)}send(t){window.pySend(t)}close(){}}}" % PORT
class Window(T.Base):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        try: from playwright.async_api import async_playwright
        except ImportError: self.skipTest('Playwright is not installed.')
        try: self.web = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), Files)
        except OSError: self.skipTest('Close Maya first. The test needs the address of her window.')
        threading.Thread(target=self.web.serve_forever, daemon=True).start(); S.close(); S.open_(f'http://127.0.0.1:{PORT}'); self.play = await async_playwright().start(); self.b = None
        for kind in ('chrome', 'msedge'):
            try: self.b = await self.play.chromium.launch(channel=kind, headless=True, args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--disable-popup-blocking', '--mute-audio']); break
            except Exception: pass
        if not self.b: self.skipTest('There is no Chrome or Edge.')
        self.errors, self.sent = [], []; self.cx = await self.b.new_context(viewport=dict(width=1600, height=1000)); self.pg = await self.cx.new_page(); self.pg.on('pageerror', lambda e: self.errors.append(str(e)) if 'app.js' in str(getattr(e, 'stack', '')) else None)
        P.tell = lambda k, d: asyncio.ensure_future(self.put(k, d)); P._loop = asyncio.get_running_loop(); self.show = 'twitch'; stage.live = lambda: False
        for o in (W, M, F, D): o.changed = P.push
        S.score = P.score; R.put('show', 'review'); P.examples(); await self.cx.expose_function('pySend', self.got); await self.cx.add_init_script(SOCKET); await self.pg.goto(f'http://127.0.0.1:{PORT}/'); await self.pg.wait_for_selector('.dash')
    async def asyncTearDown(self):
        if getattr(self, 'b', None): await self.b.close()
        if getattr(self, 'play', None): await self.play.stop()
        if getattr(self, 'web', None): await asyncio.to_thread(self.web.shutdown); self.web.server_close()
        S.close(); await super().asyncTearDown()
    async def put(self, kind, data):
        try: await self.pg.evaluate('([k,d])=>window.__ws&&window.__ws.onmessage({data:JSON.stringify({kind:k,data:d})})', [kind, json.loads(json.dumps(data, default=str))])
        except Exception: pass
    async def got(self, text):
        m = json.loads(text); self.sent.append((m['kind'], m['data']))
        if m['kind'] == 'playground': asyncio.ensure_future(self.run_(m['data']))
    async def run_(self, d): await self.put('played', await P.panel(d))
    async def nav(self, k): await self.pg.click(f'.nav[data-k={k}]'); await self.pg.wait_for_timeout(350)
    async def tab(self, t): await self.pg.click(f'.ctltabs >> text="{t}"'); await self.pg.wait_for_timeout(350)

    async def test_1_every_page_opens_at_every_size(self):
        for size in ((1280, 720), (1366, 768), (1920, 1080), (2560, 1440)):
            await self.pg.set_viewport_size(dict(width=size[0], height=size[1]))
            for k in ('dash', 'home', 'wishes', 'play', 'discord', 'mind', 'know', 'lab', 'control', 'settings'):
                await self.nav(k); r = await self.pg.evaluate("()=>{const q=s=>document.querySelector(s),m=q('.pagebox'),b=s=>q(s).getBoundingClientRect();return{wide:m.scrollWidth-m.clientWidth,hit:b('.top .talkb').right>b('.estop').left,chips:b('.status').right>b('.top .vsep').left+2,side:q('.side').scrollHeight-q('.side').clientHeight}}"); self.assertLessEqual(r['wide'], 1, (size, k)); self.assertFalse(r['hit'] or r['chips'], (size, k, r)); self.assertLessEqual(r['side'], 1, (size, k))
        for t in ('Overview', 'Coding Studio', 'Game Creator', 'Meme Studio', 'Discovery', 'My Creations', 'Idea Board', 'Presentation', 'Permissions'): await self.nav('play'); await self.tab(t)
        self.assertEqual(self.errors, [])
    async def test_2_from_a_wish_to_the_stream(self):
        self.brain(PAGE, slow=.01); P.wished(T.ev('!website sell invisible socks')); self.assertEqual(self.bodies, []); await self.nav('wishes'); await self.pg.wait_for_selector('.wish'); self.assertEqual(await self.pg.get_attribute('.nav[data-k=wishes]', 'data-n'), '1'); await self.pg.click('text=Edit and approve'); await self.pg.fill('textarea.order', 'sell invisible socks to pigeons'); await self.pg.click('text=Allow this order'); await self.pg.wait_for_timeout(300); self.assertTrue(self.bodies); await self.done(); c = next(c for c in store.rows() if c['title'] == 'Invisible Socks')
        await self.nav('play'); await self.tab('Coding Studio'); await self.pg.wait_for_timeout(1500); box = [f for f in self.pg.frames if 'localhost' in f.url]; self.assertEqual(len(box), 1); await box[0].click('button'); self.assertEqual(await box[0].inner_text('button'), 'Sold'); self.assertEqual(await box[0].evaluate("()=>{try{return String(parent.document)}catch(e){return 'closed'}}"), 'closed'); self.assertFalse(S.now['on'])
        o = await self.cx.new_page(); await o.goto(S.links()['wide']); await o.wait_for_timeout(500); self.assertEqual(await o.locator('#frame.on').count(), 0); await self.pg.click('.studiofoot >> text=Show on stream'); await self.pg.click('.dlg >> text="Show it"'); await o.wait_for_selector('#frame.on'); self.assertEqual(S.now['version'], 1)
        store.save(c['id'], PAGE.replace('Invisible', 'Other')); await o.wait_for_timeout(300); f = next(f for f in o.frames if 'localhost' in f.url); self.assertIn('Invisible', await f.inner_text('h1')); await self.pg.click('.estop'); began = time.monotonic(); await o.wait_for_selector('#frame:not(.on)', state='attached'); self.assertLess(time.monotonic() - began, 1.5); self.assertIn(('guardSet', 'emergency'), self.sent); self.assertEqual(self.errors, [])
    async def test_3_chat_plays(self):
        c = next(c for c in store.rows() if c['title'] == 'Cone Panic'); P.present(c['id'], 1, c['versions'][0]['sha']); o = await self.cx.new_page(); await o.goto(S.links()['wide']); await o.wait_for_timeout(900); P.played(T.ev('!jump')); await o.wait_for_timeout(600); f = next(f for f in o.frames if 'localhost' in f.url); self.assertTrue(await f.evaluate('on')); was = await f.evaluate('to'); P.played(T.ev('!left', 'Bo', '8')); await o.wait_for_timeout(500); self.assertLess(await f.evaluate('to'), was)
    async def test_4_a_page_that_hangs(self):
        c = store.new('website', 'Hang'); store.save(c['id'], '<h1>wait</h1><script>setTimeout(()=>{for(;;);},1200)</script>'); P.tell('note', dict(text='', how='go', go='play:studio:' + c['id'])); await self.pg.evaluate("()=>{window.__g=0;let l=performance.now();setInterval(()=>{const n=performance.now();window.__g=Math.max(window.__g,n-l);l=n},50)}"); await self.pg.wait_for_selector('text=This page hung', timeout=20000); self.assertLess(await self.pg.evaluate('window.__g'), 1500, 'her own window went on')
    async def test_5_a_window_of_its_own(self):
        await self.nav('wishes'); self.submit('a shop for clouds'); P.push(); await self.pg.click('[aria-label="Windows of their own"]')
        async with self.cx.expect_page() as got: await self.pg.click('.dlg .row:has-text("Request Center") >> text=Open')
        w = await got.value; await w.wait_for_selector('.wish'); self.assertEqual(await w.title(), 'Maya window: wishes'); self.assertEqual(await self.pg.locator('.wish').count(), 0); await w.click('.wish >> text="Reject"'); await w.wait_for_timeout(300); self.assertEqual(W.rows[-1]['state'], 'rejected'); await w.close(); await self.pg.bring_to_front(); await self.pg.wait_for_selector('.ctltabs[aria-label="Request Center"]')
    async def test_6_the_old_menu(self): await self.nav('settings'); await self.pg.click('[aria-label="The Maya 7 menu"]'); await self.pg.wait_for_timeout(1800); self.assertEqual(await self.pg.locator('.navcap').count(), 0); self.assertEqual(await self.pg.locator('.estop:visible').count(), 0); await self.pg.click('.nav[data-k=home]')
    async def test_7_how_light_it_is(self):
        m = await self.pg.evaluate("()=>({nodes:document.querySelectorAll('*').length,load:Math.round(performance.getEntriesByType('navigation')[0].loadEventEnd),heap:Math.round((performance.memory?.usedJSHeapSize||0)/1e5)/10})"); self.assertLess(m['nodes'], 1500); self.assertEqual(await self.pg.locator('iframe').count(), 0, 'no preview before it is opened'); print('\nThe window:', m)
    def test_8_the_same_rules_as_in_the_program(self): self.assertIn('range(21320,21326)', src); self.assertIn("frame-ancestors 'none'", src)
    async def test_9_a_page_of_another_part(self):
        import sections; n = lambda q: self.pg.locator(q).count(); self.addCleanup(lambda: [sections.unregister(i) for i in list(sections.rows)]); sections.changed = P.push; clicks = []
        self.assertEqual(await n('.nav[data-k^=x_]'), 0); on = dict(v=True)
        def act(name, value): clicks.append((name, value)); on['v'] = value if name == 'watch' else on['v']; sections.refresh(); return ''
        sections.register('hardware', lambda: dict(sub='A test page.', cards=[dict(title='Graphics card', lamp=dict(color='green', text='Good'), facts=[('Memory', '11 of 16 GB'), ('<b>x</b>', 1)], bars=[dict(name='Memory', value=11, of=16, text='11 GB')], rows=[dict(title='Watch', text='Every second', control=dict(kind='switch', act='watch', on=on['v'])), dict(title='Limit', control=dict(kind='slider', act='limit', value=50, low=0, high=100, unit=' %'))], buttons=[dict(text='Clean up', act='clean', sure='Really?')])]), act)
        await self.pg.wait_for_selector('.nav[data-k=x_hardware]'); await self.nav('x_hardware'); await self.pg.wait_for_selector('text=Graphics card'); self.assertEqual(await n('.pagebox .facts b >> text=11 of 16 GB'), 1); self.assertEqual(await n('.facts small b'), 0)
        await self.pg.click('.pagebox button.sw'); await self.pg.wait_for_selector('.pagebox button.sw[aria-checked=false]'); self.assertEqual(clicks, [('watch', False)]); await self.pg.click('.pagebox >> text="Clean up"'); self.assertEqual(len(clicks), 1, 'it asks first')
        if os.environ.get('MAYA_SHOT'): await self.pg.screenshot(path=os.environ['MAYA_SHOT'])
        await self.pg.click('dialog[open] >> text="Clean up", .modal >> text="Clean up"') if await n('dialog[open]') else None
        sections.unregister('hardware'); await self.pg.wait_for_selector('.nav[data-k=x_hardware]', state='detached'); self.assertEqual(self.errors, [])
if __name__ == '__main__': unittest.main(defaultTest=['Window'])
