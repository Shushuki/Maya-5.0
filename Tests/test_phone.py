"""The phone: encryption, pairing, one conversation on both, and what stays at the PC. A real browser plays the phone. No microphone and no model."""
import asyncio
import io
import json
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import AsyncMock,patch
from playwright.async_api import async_playwright
import activity,agent,eyes,gcal,hearing,journal,learned,main,mind,phone,registry,team

async def fake(payload):
    yield {'content':'Fine, thank you, Sir.'}

def ask(path,body=None,**headers):
    """A visitor without the page."""
    context = ssl.create_default_context();context.check_hostname = False;context.verify_mode = ssl.CERT_NONE
    r = urllib.request.Request(f'https://{phone.place}{path}',data=body,headers={k.replace('_','-'):v for k,v in headers.items()})
    try:
        with urllib.request.urlopen(r,context=context,timeout=5) as a:
            return a.status,a.read(3000)
    except urllib.error.HTTPError as e:
        return e.code,e.read()

async def test():
    registry.discover()
    with tempfile.TemporaryDirectory() as folder,patch.object(activity,'DB',Path(folder)/'t.db'),patch.object(learned,'FILE',Path(folder)/'m.json'),patch.object(phone,'FILE',Path(folder)/'p'),patch.object(journal,'protect',lambda b,on:b),\
         patch.object(phone,'address',lambda:'127.0.0.1'),patch.object(phone,'PORT',18767),patch.object(agent,'chat',fake),patch.object(__import__('banter'),'reply',AsyncMock(return_value='Fine, thank you, Sir.')),patch.object(sys.modules['jarvis_plugin_files'],'ROOTS',[Path(folder).resolve()]):
        phone._store = None;phone.get_session = main.for_phone
        activity.save('output',False)
        assert await phone.open_door()=='',phone.place
        assert 'BEGIN RSA' not in str(phone.status())
        home = 'https://'+phone.place
        go = lambda *a,**k:asyncio.to_thread(ask,*a,**k)
        J = dict(Origin=home,X_Jarvis='1',Content_Type='application/json')
        # Strangers
        assert (await go('/events'))[0]==401 and (await go('/clip/x'))[0]==401
        assert (await go('/say',b'{"text":"hi"}',**J))[0]==401
        assert (await go('/',Host='evil.example'))[0]==403
        assert (await go('/.phone.dpapi'))[0]==404 and (await go('/../main.py'))[0]==404
        code = phone.pair_code()
        assert (await go('/pair',json.dumps(dict(code=code)).encode(),Origin='https://evil.example',X_Jarvis='1'))[0]==403
        assert (await go('/pair',json.dumps(dict(code=code)).encode(),Origin=home))[0]==403
        for _ in range(5): assert (await go('/pair',b'{"code":"AAAA AAAA"}',**J))[0]==403
        assert (await go('/pair',json.dumps(dict(code=code)).encode(),**J))[0]==403          # five wrong tries: the right code is dead too
        code = phone.pair_code();phone.pairing['until'] = time.time()-1
        assert (await go('/pair',json.dumps(dict(code=code)).encode(),**J))[0]==403
        with patch.object(phone,'place','192.168.1.50:8767'):
            assert [phone.neighbour(x) for x in ('192.168.1.77','192.168.2.9','8.8.8.8','10.0.0.4','203.0.113.9','::1','x')]==[True,True,False,False,False,False,False]
        spoken = [];waited = []
        def sound(self,epoch,voice,text,private,lang): spoken.append((text,private));return bytes(4800),24000
        async with async_playwright() as p:
            b = await p.chromium.launch(args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required'])
            c = await b.new_context(viewport=dict(width=390,height=800),device_scale_factor=2,ignore_https_errors=True,permissions=['microphone'],user_agent='Mozilla/5.0 (Linux; Android 15) Chrome')
            page = await c.new_page();page.set_default_timeout(8000);errors = []
            page.on('pageerror',lambda e:errors.append(str(e)))
            await page.goto(home);await page.get_by_text('Pair this phone').wait_for()
            if '--preview' in sys.argv: await page.screenshot(path='phone1.png')
            with patch.object(phone.Mouth,'sound',sound):
                data = phone.status(True);assert len(data['code'])==9 and data['picture']
                code = data['code'].replace(' ','')
                await page.goto('about:blank');await page.goto(home+'/#'+code)                 # what the camera opens
                await page.get_by_text('At home').wait_for();assert page.url==home+'/'           # the code is gone from the address
                assert (await go('/pair',json.dumps(dict(code=code)).encode(),**J))[0]==403     # used once
                cookie = (await c.cookies())[0];assert cookie['httpOnly'] and cookie['secure'] and cookie['sameSite']=='Strict'
                assert cookie['value'] not in phone.FILE.read_text()
                session = main.quiet;assert session and not session.voice.enabled               # no page open: the PC microphone stays off
                session.voice.key = '';clips = []
                page.on('response',lambda r:clips.append(r.status) if '/clip/' in r.url else None)
                # Typing
                await page.fill('#text','How are you feeling about whales?');await page.click('#send')
                await page.get_by_text('Fine, thank you, Sir.').wait_for();await page.wait_for_timeout(500)
                assert spoken and 200 in clips,(spoken,clips)
                # Stays at the PC
                for s in ('Open YouTube','What is on my screen?','Click save in this window','Mute volume' if False else 'Open notepad'):
                    await page.fill('#text',s);await page.click('#send');await page.wait_for_timeout(400)
                    assert 'only works at the PC' in await page.locator('#chat div').last.inner_text(),s
                registry.device.set('phone');assert not [t for t in registry.available() if t['function']['name'] in registry.PC_ONLY];registry.device.set('pc')
                # A yes on the phone never presses what was asked about at the PC
                pressed = AsyncMock(return_value='Pressed.')
                eyes.propose('Shall I press it?',pressed);await page.fill('#text','yes');await page.click('#send');await page.wait_for_timeout(500);pressed.assert_not_awaited()
                # Voice
                with patch.object(phone,'listen',lambda raw:waited.append(len(raw)) or 'What time is it?'):
                    await page.click('#mic');await page.get_by_text('Listening').wait_for();await page.wait_for_timeout(2500)
                    if '--preview' in sys.argv: await page.screenshot(path='phone3.png')
                    if await page.locator('#mic.live').count(): await page.click('#mic')
                    await page.locator('#chat').get_by_text('It is ',exact=False).wait_for()
                assert waited and waited[0]>500
                # A picture, and a question about it
                from PIL import Image
                out = io.BytesIO();Image.new('RGB',(3000,2000),'#aa3344').save(out,'JPEG')
                seen = AsyncMock(return_value='A red mug.')
                with patch.object(eyes,'ask',seen):
                    await page.fill('#text','What colour is it?');await page.set_input_files('#photo',dict(name='x.jpg',mimeType='image/jpeg',buffer=out.getvalue()))
                    await page.get_by_text('A red mug.').wait_for()
                assert 'What colour is it' in seen.await_args.args[0] and eyes.fresh('camera').image.width==2000
                # A question with buttons, and one conversation when the PC page opens
                await page.fill('#text','Remember that');await page.click('#send');await page.locator('#ask button').first.wait_for()
                if '--preview' in sys.argv: await page.screenshot(path='phone2.png')
                await page.get_by_role('button',name='No',exact=True).click();await page.wait_for_timeout(300)
                main.leave(session);desk = main.Session(main.Nobody());main.carry(desk);assert desk.memory is session.memory and 'What colour is it?' in str(desk.scroll)
                # An approval is asked for and answered on the phone
                wait = asyncio.create_task(session.gate.ask('weather',dict(place='Hamar')));await page.get_by_role('button',name='Allow once').click();assert await wait is True
                session.where = 'pc';phone.mirror('approval',dict(id='x',name='macro',args={}),'pc');await page.wait_for_timeout(200);assert not await page.locator('dialog[open]').count()     # not the PC's
                # Removed: locked out at once
                phone.remove(phone.store()['phones'][0]['id']);await page.get_by_text('Not paired').wait_for()
            assert not errors,errors
            await b.close()
        await phone.close_door();assert phone.runner is None and not phone.lines
        main.quiet.voice.close();desk.voice.close();main.quiet = main.kept = None;gcal.tell = main.tasks.tell = main.tasks.show = None
    print('Phone: strangers, pairing, chat, voice, picture, PC only, approval and removal passed')

if __name__=='__main__':
    asyncio.run(test())
