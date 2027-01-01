"""Browser integration exercise. Uses temporary files, simulated model and no microphone."""
import asyncio
import sys
import time
import tempfile
from pathlib import Path
from unittest.mock import patch
from aiohttp import web,ClientSession,WSServerHandshakeError
from playwright.async_api import async_playwright
import main,agent,activity
from config import PORT,ORIGIN

async def fake(payload):
    last=payload['messages'][-1]
    tools=[t['function']['name'] for t in payload['tools']]
    if last['role']=='user' and 'change_file' not in tools:
        yield {'tool_calls':[{'function':dict(name='ask_teammate',arguments=dict(teammate='files',task='Create a folder named Example'))}]}
    elif last['role']=='user':
        yield {'tool_calls':[{'function':dict(name='change_file',arguments=dict(action='mkdir',path='Example'))}]}
    else:
        yield {'content':'Folder created, Sir.'}

async def test():
    sys.argv.append('--no-hotkeys')
    import learned
    learned.FILE = Path(tempfile.mkdtemp())/'jarvis_memory.json'
    runner = web.AppRunner(main.build())
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',PORT).start()
    try:
        async with ClientSession() as client:
            try:
                await client.ws_connect(ORIGIN+'/ws',origin='https://invalid.example')
                raise AssertionError('Unexpected connection')
            except WSServerHandshakeError as exc:
                assert exc.status==403
        files = sys.modules['jarvis_plugin_files']
        with tempfile.TemporaryDirectory() as folder,patch.object(files,'ROOTS',[Path(folder).resolve()]),patch.object(agent,'chat',fake),patch.object(activity,'DB',Path(folder)/'test.db'):
            activity.save('output',False)
            async with async_playwright() as p:
                b = await p.chromium.launch()
                page = await b.new_page(viewport={'width':1400,'height':850})
                errors = []
                page.on('pageerror',lambda e: errors.append(str(e)))
                helper=(Path(__file__).resolve().parents[1]/'Source'/'interface/firefox-helper'/'hud.js').read_text(encoding='utf-8-sig').replace('http://127.0.0.1:8766',ORIGIN)
                await page.add_init_script("window.browser={runtime:{sendMessage:async req=>req.page?.text==='shop'?{status:'ok',detail:'Opening Shop.'}:req.position===1?'opened':'absent'}};"+helper)
                await page.goto(ORIGIN)
                page.set_default_timeout(6000)
                await page.get_by_text('tools registered',exact=False).wait_for()
                await page.get_by_text('Firefox results helper connected',exact=False).wait_for()
                await page.get_by_text('Firefox helper ready').wait_for()
                # The neural orb follows the ordinary messages: state, sound and the part that works
                async def tell(kind,data): await page.evaluate("([kind,data])=>ws.onmessage({data:JSON.stringify({kind,data})})",[kind,data])
                assert await page.evaluate("orb.sats.map(s=>s.name).join()")=='Memory,Vision,Tasks,Files,Voice,Calendar,Mail,Web'
                assert await page.evaluate('orb.mode()')=='idle'
                await tell('brain',dict(profile='heavy',model='qwen2.5:14b',state='online'))
                assert await page.evaluate("[...document.querySelectorAll('#model,#engine')].map(e=>e.textContent)")==['heavyqwen2.5:14b','Online']
                assert await page.evaluate("document.querySelector('#model').scrollWidth<=document.querySelector('#model').clientWidth")
                await tell('record',True)
                for _ in range(12):
                    await tell('level',.6)
                    await page.wait_for_timeout(40)
                assert await page.evaluate('[orb.mode(),orb.sound>.1,orb.ripples>0]')==['listening',True,True]
                await tell('record',False)
                await tell('state','Thinking')
                await tell('bot',dict(id='mail',busy=True))
                await tell('log','Executing · save_note')
                for _ in range(40):
                    if await page.evaluate("orb.pulses>5&&['Mail','Files'].every(n=>orb.sats.find(s=>s.name===n).heat>.6)"):
                        break
                    await page.wait_for_timeout(100)
                else:
                    raise AssertionError('The orbs did not light up')
                assert await page.evaluate('orb.mode()')=='thinking'
                await tell('bot',dict(id='mail',busy=False))
                await tell('state','Standing by')
                await tell('playing',True)
                assert await page.evaluate('orb.mode()')=='speaking'
                await tell('playing',False)
                assert await page.evaluate('canvas.width>100&&ctx.getImageData(canvas.width/2,canvas.height*.4,1,1).data[3]>0')
                # Holographic windows. Texts from websites stay texts.
                pixel='/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAAA//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AN//Z'
                thing=lambda name,**kw:dict(dict(name=name,price='5 990 kr',stock=True,specs=['16 GB'],text='',url='https://www.komplett.no/product/1',source='Komplett.no',picture='',pros=[],cons=[]),**kw)
                card=dict(id=1,mode='card',title='RX 7800 XT',items=[thing('<img src=x onerror=window.hacked=1>',picture=pixel)],points=[],text='',best=None,reason='',url='',source='',loading=False,save='Obsidian')
                await tell('visualizer',card)
                box=page.locator('#visualizer')
                await box.get_by_text('<img src=x onerror',exact=False).wait_for()
                assert await page.evaluate('window.hacked===undefined')
                assert await box.locator('a').get_attribute('rel')=='noopener noreferrer'
                await tell('visualizer',dict(card,items=[thing('Bad link',url='javascript:alert(1)',picture='broken')]))
                await box.locator('.holoPic svg').wait_for()                     # a picture that fails gets the drawing instead
                assert await box.locator('a').count()==0
                assert await page.evaluate('holo.sizes.card')=='normal'
                for size in ('small','fullscreen','normal'):
                    await tell('visualizer_size',dict(size=size,window='card'))
                    assert await page.evaluate('holo.sizes.card')==size
                    wide=await box.evaluate('e=>e.getBoundingClientRect().width/innerWidth')
                    assert {'small':wide<.3,'fullscreen':wide>.99,'normal':.3<wide<.6}[size],(size,wide)
                await box.get_by_role('button',name='Small').click()
                assert await page.evaluate('holo.sizes.card')=='small'
                await tell('visualizer',dict(card,id=2,mode='compare',title='A vs B',items=[thing('A',pros=['Fast']),thing('B',cons=['Loud'])],best=1,reason='It is cheaper.'))
                await box.get_by_text("Maya's verdict").wait_for()
                assert await box.locator('.best h3').inner_text()=='B'
                assert await page.evaluate("document.querySelector('.holoBody').scrollWidth<=document.querySelector('.holoBody').clientWidth+1")
                import visual,config
                visual.kept[:]=[dict(id=3,title='A video',text='# A video',when=0)]
                await tell('visualizer',dict(card,id=3,mode='brief',title='A video',items=[],points=['One','Two']))
                with patch.object(config,'vault',lambda:None),patch.object(sys.modules['vault'].config,'ROOTS',[Path(folder).resolve()]):
                    await box.get_by_role('button',name='Save this card as a note').click()
                    await box.get_by_text('Saved in Notes: A video').wait_for()
                assert (Path(folder)/'Notes/A video.md').read_text()=='# A video'
                # A live stream in its own window, with a stand-in for the player
                await page.evaluate('''()=>{window.Hls=class{constructor(){this.f={};window.last=this}static isSupported(){return true}on(e,f){this.f[e]=f}loadSource(s){window.loaded=s}attachMedia(){this.f.m?.()}destroy(){window.ended=(window.ended||0)+1}recoverMediaError(){}};
                  Hls.Events={ERROR:'e',MANIFEST_PARSED:'m'};Hls.ErrorTypes={MEDIA_ERROR:'x'};const s=document.createElement('script');s.setAttribute('src','/vendor/hls.min.js');s.dataset.ready=1;document.head.append(s)}''')
                await tell('tiktok_creators',dict(creators=[dict(name='alex',user='alex_tech',live=True),dict(name='kai',user='kai_gaming',live=False)],playing='new_one'))
                await page.locator('#dock .live').get_by_text('alex').wait_for()
                await tell('visualizer',dict(id='abc',mode='stream',title='Building a PC',creator='new_one',user='new_one',kind='hls',source='TikTok',url='https://www.tiktok.com/@new_one/live'))
                live=page.locator('#stream')
                await live.get_by_text('+ Bookmark Creator').wait_for()
                await page.wait_for_timeout(150)
                assert await page.evaluate('window.loaded')=='/stream/abc/index.m3u8'
                # A source that does not play: the page asks for another one, and goes on with it
                await page.evaluate("()=>{window.asked=[];const old=ws.send.bind(ws);ws.send=t=>{asked.push(JSON.parse(t));old(t)};window.last.f.e(0,{fatal:true,type:'net',details:'manifestLoadError',response:{code:404}})}")
                assert (await page.evaluate("asked.find(x=>x.kind==='streamFailed').data"))==dict(id='abc',why='hls manifestLoadError 404')
                await page.evaluate("window.loaded=null")
                await tell('stream_source',dict(id='abc',kind='hls'))
                await page.wait_for_timeout(100)
                assert await page.evaluate('window.loaded')=='/stream/abc/index.m3u8'
                loud=await page.evaluate('holo.volume')
                await tell('playing',True)
                await page.wait_for_timeout(200)
                assert await page.evaluate('holo.volume')<loud/4                 # softer while he talks
                await tell('playing',False)
                await page.wait_for_timeout(200)
                assert abs(await page.evaluate('holo.volume')-loud)<.01
                await tell('tiktok_chat',dict(id='abc',state='on',viewers=1234,messages=[dict(name='Bob',text='<i>Nice</i>',gift=False),dict(name='Eva',text='sent Rose × 5',gift=True)]))
                await live.get_by_text('<i>Nice</i>',exact=False).wait_for()
                await live.get_by_text('1,234 watching',exact=False).wait_for()
                assert await live.locator('.gift').count()==1
                await tell('tiktok_chat',dict(id='other',state='on',viewers=1,messages=[dict(name='X',text='late',gift=False)]))
                assert await live.get_by_text('late').count()==0                 # from a stream that is closed
                await tell('tiktok_chat',dict(id='abc',state='unavailable',viewers=None,messages=[]))
                await live.get_by_text('Chat feed unavailable').wait_for()
                if '--preview' in sys.argv:
                    await tell('visualizer',None)
                    await page.wait_for_timeout(500)
                    await page.screenshot(path='preview-live.png')
                await tell('visualizer_size',dict(size='normal',window='stream'))
                await tell('visualizer',dict(card,id=8))
                assert await page.evaluate('holo.sizes.stream')=='small'           # it makes room for the card
                await tell('visualizer',None)
                assert await page.evaluate('holo.sizes.stream')=='normal'
                await tell('visualizer_size',dict(size='small',window='stream'))
                assert not await live.locator('.chatSide').is_visible()
                await tell('visualizer',card)                                     # a price next to the stream
                assert await box.is_visible() and await live.is_visible()
                await tell('visualizer',dict(mode='stream',id=None))
                assert not await live.is_visible() and await page.evaluate('window.ended>0&&!holo.stream')
                await box.get_by_role('button',name='Close').click()
                assert not await box.is_visible()
                cross=page.locator('#dock .pair').filter(has_text='kai').locator('.drop')
                await page.evaluate("window.asked=[];ws.send=s=>asked.push(JSON.parse(s));0")
                await cross.click();got=(await cross.text_content(),await page.evaluate('asked'));assert got==('Remove?',[]),got
                await cross.click();assert (await page.evaluate('asked[0].data'))=='Remove @kai_gaming from my bookmarks'
                await page.evaluate("delete ws.send")
                # The webcam: opens by asking, shows moving pictures, and closes with one click
                import cv2,numpy as np,webcam_vision
                class Cam:
                    n=0
                    def __init__(self,*a): pass
                    def set(self,*a): pass
                    def release(self): pass
                    def read(self):
                        Cam.n+=1;time.sleep(.03);f=np.full((720,1280,3),40,np.uint8);cv2.circle(f,(200+Cam.n*7%900,300),120,(60,90,220),-1);return True,f
                P=[(.5,.8),(.45,.74),(.41,.68),(.36,.6),(.31,.55),(.45,.55),(.43,.45),(.42,.39),(.41,.33),(.5,.54),(.5,.42),(.5,.36),(.5,.3),(.55,.55),(.56,.44),(.57,.38),(.58,.33),(.59,.58),(.62,.5),(.64,.45),(.66,.41)]
                with patch.object(cv2,'VideoCapture',Cam),patch.object(webcam_vision,'tracker',lambda:lambda frame,stamp:P):
                    await page.locator('input[aria-label=Command]').fill('open the webcam');await page.keyboard.press('Enter')
                    await page.locator('#cam').wait_for();await page.wait_for_timeout(900);assert await page.evaluate("(()=>{const c=document.querySelector('#cam canvas');return c.width===480&&c.getContext('2d').getImageData(240,20,1,1).data[0]>20})()")
                    assert await page.locator('#cam [data-k=mouse]').is_enabled()
                    await page.wait_for_timeout(700)
                    if '--preview' in sys.argv: await page.screenshot(path='preview_cam.png')
                    bar=await page.locator('#cam .camBar').evaluate('e=>e.scrollWidth<=e.clientWidth');assert bar
                    other=await page.context.request.get(ORIGIN+'/webcam/'+'0'*32);assert other.status==404
                    import recorder
                    with patch.object(recorder,'folder',lambda:Path(folder)/'recordings'):
                        await page.locator('input[aria-label=Command]').fill('start recording video');await page.keyboard.press('Enter')
                        await page.locator('#badges .rec').get_by_text('REC 0:01').wait_for()
                        await tell('obs',dict(on=True,live=True,recording=True,paused=False,muted=True,scene='Just <b>Chatting'))
                        assert (await page.locator('#badges span').all_inner_texts())[1:]==['● LIVE','● OBS REC','MIC MUTED','OBS · Just <b>Chatting']
                        if '--preview' in sys.argv: await page.screenshot(path='preview_rec.png')
                        await tell('obs',dict(on=False))
                        await page.locator('input[aria-label=Command]').fill('stop recording');await page.keyboard.press('Enter')
                        await page.locator('#badges').wait_for(state='hidden')
                        assert len(list((Path(folder)/'recordings').glob('*.mp4')))==1
                    n=webcam_vision.camera.shown;await page.wait_for_timeout(1000);print('Webcam on the page:',webcam_vision.camera.shown-n,'a second of',Cam.n)
                    assert webcam_vision.camera.shown-n>8
                    await page.locator('#cam [data-k=close]').click();await page.locator('#cam').wait_for(state='hidden')
                    assert not webcam_vision.on()
                await tell('tiktok_creators',dict(creators=[],playing=''))
                # A recording that is dropped on the page: overlay, upload, progress, and chapters that jump in the player
                import subprocess,shutil,hearing,tasks,memory,recorder,gcal
                coach=sys.modules['jarvis_plugin_video_coach']
                sample=Path(folder)/'sales.webm'
                if shutil.which('ffmpeg'):
                    subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','testsrc=s=320x180:r=10:d=12','-f','lavfi','-i','sine=f=300:d=12','-c:v','libvpx','-c:a','libopus',str(sample)],check=True)
                else: sample.write_bytes(b'x'*5000)
                over="(kind,name,bytes)=>{const d=new DataTransfer();d.items.add(new File([Uint8Array.from(atob(bytes),c=>c.charCodeAt(0))],name));for(const k of kind)document.querySelector('canvas').parentElement.dispatchEvent(new DragEvent(k,{bubbles:true,cancelable:true,dataTransfer:d}))}"
                drag=lambda kinds,name,data=b'x':page.evaluate("([k,n,b])=>("+over+")(k,n,b)",[kinds,name,__import__('base64').b64encode(data).decode()])
                await drag(['dragenter'],'sales.webm')
                await page.get_by_text('Drop your video or call here').wait_for()
                if '--preview' in sys.argv: await page.wait_for_timeout(500);await page.screenshot(path='preview_drop.png')
                await drag(['dragleave'],'sales.webm')
                assert not await page.locator('#drop').is_visible()
                await drag(['dragenter','drop'],'virus.exe')
                await page.get_by_text('I can watch MP4',exact=False).wait_for()
                for bad in (dict(headers={'Origin':'https://evil.example','X-Jarvis':'1'}),dict(headers={'Origin':ORIGIN})):
                    assert (await page.context.request.post(ORIGIN+'/media?name=a.mp4',data=b'x'*50,**bad)).status==403
                go=asyncio.Event()
                def timed(samples,heard,stopped):
                    heard(6)
                    while not go.is_set(): time.sleep(.02)
                    return [(0,4,'Welcome everybody, let us look at <b>the plan</b> for this quarter.'),(5,8,'The price is ninety dollars a month.'),(9,12,'Bob will send the contract on Friday.')],True
                async def form(system,user,shape):
                    return dict(summary='They discuss the plan and the price.',chapters=[dict(at='00:00',title='The <i>plan</i>'),dict(at='00:05',title='Pricing')],actions=['Bob sends the contract'])
                async def nobody(*a): pass
                with patch.object(hearing,'timed',timed),patch.object(tasks,'ask_json',form),patch.object(coach,'sound',lambda p,f:np.zeros(12*16000,np.int16)),patch.object(coach,'watch',lambda *a:asyncio.sleep(0,[])),patch.object(gcal,'tell',nobody):
                    await drag(['dragenter','drop'],'sales.webm',sample.read_bytes())
                    await box.get_by_text('Listening… 00:06 of 00:12').wait_for()
                    assert await page.evaluate("[document.querySelector('#drop').hidden,holo.sizes.card].join()")=='true,normal'
                    for _ in range(30):
                        if await page.evaluate("orb.sats.find(s=>s.name==='Vision').heat>.5"): break
                        await page.wait_for_timeout(60)
                    else: raise AssertionError('Vision did not light up')
                    if '--preview' in sys.argv: await page.screenshot(path='preview_media1.png')
                    go.set()
                    await box.get_by_text('The <i>plan</i>',exact=True).wait_for()
                assert memory.media['name']=='sales.webm' and coach.served['path'].read_bytes()==sample.read_bytes()
                await box.get_by_role('button',name='00:05').click()
                assert await box.locator('.chapters p').nth(1).is_visible() and not await box.locator('.chapters p').nth(0).is_visible()
                if shutil.which('ffmpeg'):
                    await page.wait_for_function("()=>holo.tape&&holo.tape.currentTime>=5&&holo.tape.currentTime<7") if False else await page.wait_for_timeout(500)
                    assert 5<=await page.evaluate('holo.tape.currentTime')<7
                    assert 'Pricing' in await box.locator('.chapters .now').inner_text()
                if '--preview' in sys.argv: await page.wait_for_timeout(500);await page.screenshot(path='preview_media2.png')
                assert (await page.context.request.get(ORIGIN+'/media/'+'0'*32)).status==404
                gone=coach.served['path']
                await tell('visualizer',None)
                assert await page.evaluate('holo.tape===null')
                await coach.close();assert not gone.exists();memory.media=None
                # What the hand signs do: chosen on the page, used at once, and refused when it is risky
                with patch.object(webcam_vision,'CHOSEN',Path(folder)/'gestures.json'):
                    await page.click('#signsBtn')
                    fist=page.locator('.sign').filter(has_text='Fist')
                    await fist.locator('select').select_option('say')
                    await fist.locator('input[type=text]').fill('delete my files');await page.keyboard.press('Enter')
                    await fist.get_by_text('Not with a hand sign').wait_for()
                    await fist.locator('select').select_option('say')
                    await fist.locator('input[type=text]').fill('pause the music');await page.keyboard.press('Enter')
                    for _ in range(40):
                        if webcam_vision.settings()['fist'][0]=='say:pause the music': break
                        await page.wait_for_timeout(50)
                    await page.locator('.sign').filter(has_text='Three fingers').locator('select').select_option('clip')
                    slide=page.locator('.sign').filter(has_text='Open palm').locator('input[type=range]')
                    await slide.evaluate("e=>{e.value=2;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))}")
                    for _ in range(40):
                        if webcam_vision.settings()['palm'][1]==2: break
                        await page.wait_for_timeout(50)
                    got=webcam_vision.settings();assert (got['fist'],got['three'],got['palm'])==(('say:pause the music',1.5),('clip',1.0),('interrupt',2.0)),got
                    await page.wait_for_timeout(200)
                    if '--preview' in sys.argv: await page.screenshot(path='preview_signs.png')
                    await page.get_by_role('button',name='Back to how it was at first').click();await page.wait_for_timeout(200)
                    assert webcam_vision.settings()==webcam_vision.DEFAULT and await fist.locator('select').input_value()=='mic'
                    await page.click('#closePanel')
                # Watch me once: always visible while he watches, and the steps afterwards
                await tell('teaching',True)
                assert await page.locator('#watching').is_visible()
                assert (await page.title()).startswith('Maya •')            # by this he knows his own page
                lesson=dict(id=-7,mode='skill',state='waiting',title='Create an invoice',steps=[dict(text='Click <b>New</b>',final=False,state='done'),dict(text='Click Save in Books',final=True,state='now')],inputs=[dict(name='client name',value='North Side Dental')],text='Shall I press it?',loading=False,items=[],points=[],save='',url='')
                await tell('visualizer',lesson)
                await box.get_by_text('Click <b>New</b>',exact=True).wait_for()
                assert await box.locator('em').count()==1
                await box.get_by_role('button',name='Yes').wait_for()
                await tell('teaching',False)
                assert not await page.locator('#watching').is_visible()
                await tell('visualizer',None)
                await page.click('#siteHelp')
                await page.get_by_text('2. Connect the website').wait_for()
                await page.click('#closePanel')
                await page.fill('input','Click Shop')
                await page.press('input','Enter')
                await page.get_by_text('Opening Shop.').wait_for()
                await page.fill('input','Click on the first link on Google')
                await page.press('input','Enter')
                await page.get_by_text('Opening result 1.').wait_for()
                # What he learned is in the Memory panel, and can be deleted there
                import learned
                learned.FILE=Path(folder)/'jarvis_memory.json';learned.put('folders','invoices',folder);learned.put('preferences','short','keep your answers short')
                await page.click('#memoryBtn');await page.get_by_text('Folders she knows').wait_for();await page.get_by_text('keep your answers short').wait_for()
                if '--preview' in sys.argv: await page.wait_for_timeout(200);await page.screenshot(path='preview_memory.png')
                await page.get_by_role('button',name='Delete invoices').click();await page.get_by_text('Folders she knows').wait_for(state='detached')
                assert [r['key'] for r in learned.rows()]==['short'];learned.clear()
                await page.click('#closePanel')
                # A page of the studio is sealed off, and nothing else in that folder can be read
                studio=sys.modules['jarvis_plugin_simulation_studio'];studio.FOLDER=Path(folder)/'studio';studio.put('simulation',studio.page('simulation','studio({title:"Test",build(){}})'))
                got=await page.request.get(ORIGIN+'/studio/jarvis_simulation.html');assert got.status==200 and got.headers['content-security-policy'].startswith('sandbox allow-scripts allow-downloads;') and 'studio({title' in await got.text()
                got=await page.request.get(ORIGIN+'/studio/beat/'+studio.key_in(studio.path('simulation').read_text('utf-8'))+'.js?ok=1&seen=1');assert got.status==200 and 'studioVersion' in await got.text() and studio.alive('simulation',True)
                for bad in ('/studio/.env','/studio/jarvis_3d_bench.html','/studio/beat/abc.js'): assert (await page.request.get(ORIGIN+bad)).status==404,bad
                studio.seen.clear()
                # Tool armory: one card for each app, never the small actions
                import armory,registry
                await page.click('#pluginsBtn')
                await page.get_by_text('Tool armory',exact=False).first.wait_for()
                grid=page.locator('#toolGrid');await grid.locator('.tool').first.wait_for()
                shown=await grid.inner_text()
                assert await grid.locator('.tool').count()==len(armory.CARDS) and shown.count('Google Calendar')==1
                for hidden in ('calendar events','Switch Brain','Stop Web Agent','calendar_','local time'): assert hidden.lower() not in shown.lower(),hidden
                assert await page.evaluate("getComputedStyle(document.querySelector('#toolGrid')).gridTemplateColumns.split(' ').length")==3
                assert await page.locator('#armoryCount').inner_text()==f"{armory.show()['connected']} connected"
                if '--preview' in sys.argv: await page.wait_for_timeout(200);await page.screenshot(path='preview_armory.png')
                weather=grid.locator('[data-id=weather] .pill');assert await weather.inner_text()=='✓ connected'
                await weather.click();await grid.locator('.tool.paused[data-id=weather]').wait_for()
                assert {'weather','home_weather'}<=registry.disabled and await weather.inner_text()=='paused'
                await weather.click();await grid.locator('.tool.on[data-id=weather]').wait_for();assert not {'weather','home_weather'}&registry.disabled
                await grid.locator('[data-id=calendar] .pill').click();await grid.get_by_text('Run Google-Setup.cmd',exact=False).wait_for()
                await page.locator('.toolSearch input').fill('appointments');assert await grid.locator('.tool').count()==1
                await page.locator('.toolSearch input').fill('zzz');await grid.get_by_text('No tool matches').wait_for()
                await page.get_by_role('button',name='Permissions and chatbots').click()
                toggle=page.locator('[aria-label="open_site"]')
                await toggle.click()
                await page.locator('[aria-label="open_site"][aria-pressed="false"]').wait_for()
                await page.click('#closePanel')
                await page.fill('input','Open Gmail')
                await page.press('input','Enter')
                await page.locator('#chat').get_by_text('open_site is disabled',exact=False).wait_for()
                await page.click('#pluginsBtn');await page.get_by_role('button',name='Permissions and chatbots').click()
                await toggle.click()
                await page.locator('[aria-label="open_site"][aria-pressed="true"]').wait_for()
                await page.click('#closePanel')
                await page.click('#logsBtn')
                await page.locator('#contents').get_by_text('direct / Firefox').wait_for()
                await page.get_by_role('button',name='Conversations').click()
                await page.locator('#contents summary').get_by_text('Click Shop',exact=True).click()
                await page.locator('#contents').get_by_text('Opening Shop.',exact=True).wait_for()
                await page.fill('#contents input','Shop')
                assert await page.locator('#contents details').count()==1
                await page.click('#saveTurns')
                await page.get_by_text('Recording text · Off',exact=True).wait_for()
                await page.click('#closePanel')
                await page.wait_for_timeout(400)
                if '--preview' in sys.argv:
                    await page.screenshot(path='preview.png')
                for button in ('deny','allow'):
                    await page.fill('input','I would like a new folder named Example, for testing.')
                    await page.press('input','Enter')
                    await page.click('#'+button)
                    await page.locator('dialog').first.wait_for(state='hidden')
                    if button=='deny':
                        await page.get_by_text('Request declined',exact=False).wait_for()
                        assert not (Path(folder)/'Example').exists()
                    else:
                        await page.get_by_text('Folder created, Sir.').wait_for()
                        assert (Path(folder)/'Example').is_dir()
                assert not errors,errors
                await page.evaluate("()=>new Promise(resolve=>{ws.addEventListener('close',()=>resolve(),{once:true});ws.close()})")
                await page.close()
                await b.close()
                print('Origin rejection, HUD, decline, allow, transcript passed')
    finally:
        await runner.cleanup()

if __name__=='__main__':
    asyncio.run(test())
