"""Test Maya Phone.bat: tries the real server, the real speech detector and the real hearing on this PC. No phone, no Tailscale, no microphone, no brain, and nothing of Robin's is opened.
It writes companion-check.txt next to the .bat, with numbers only."""
import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
if home := os.environ.get('MAYA_PROGRAM'):           # the rest of the program, when this is tried outside of it
    sys.path.append(str(Path(home)/'Source'/'python'))
    sys.path.append(home)
lines = []
def say(name,good,more=''):
    lines.append(f'{"good " if good else "WRONG"}  {name}{"  "+str(more) if more!="" else ""}')
    print(lines[-1],flush=True)
    return good
async def main():
    import numpy as np
    import companion as c
    import companion_ears as ce
    c.FILE,c.PORT = Path(tempfile.mkdtemp())/'x',18768
    c.activity.event = lambda *a,**k:None
    c.INTERFACE = HERE.parent/'interface'
    host = 'check.example.ts.net:8768'
    c._store = dict(host=host,on=True,phones=[],profile='kitchen',sensitive=0,end=0)
    c.save()
    c._store = None
    say('protected file',c.store()['host']==host)
    say('door',not (why := await c.open_door()),why)
    import aiohttp
    base,good = 'http://127.0.0.1:18768',{'Host':host,'Origin':'https://'+host}
    async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar(),timeout=aiohttp.ClientTimeout(total=10)) as s:
        async def post(path,data=None,head=good,cookie=''):
            async with s.post(base+path,json=data or {},headers={**head,**({'Cookie':c.COOKIE+'='+cookie} if cookie else {})}) as r:
                return r.status,(await r.json() if r.content_type=='application/json' else {}),r.cookies.get(c.COOKIE)
        for name in c.FILES:
            async with s.get(base+'/'+name,headers=good) as r:
                body = await r.read()
                say('page '+(name or 'start'),r.status==200 and len(body)>100 and r.headers['Cache-Control']=='no-store',len(body))
        async with s.get(base+'/../companion.py',headers=good) as r:
            say('no other file',r.status==404,r.status)
        async with s.get(base+'/') as r:
            say('another address is refused',r.status==403,r.status)
        say('another page is refused',(await post('/me',head={'Host':host,'Origin':'https://evil.example'}))[0]==403)
        say('not paired yet',(await post('/me'))[1].get('paired') is False)
        say('wrong code',(c.new_code() and await post('/pair',dict(code='??????')))[0]==403)
        got = await post('/pair',dict(code=c.code['code'],name='iPhone'))
        ticket = got[1].get('ticket')
        say('waits for the yes',(await post('/wait',dict(ticket=ticket)))[1].get('state')=='wait')
        c.decide(True)
        status,data,cookie = await post('/wait',dict(ticket=ticket))
        token = cookie.value if cookie else ''
        say('paired',data.get('state')=='yes' and bool(token) and bool(cookie['httponly']) and bool(cookie['secure']))
        say('known again',(await post('/me',cookie=token))[1].get('paired') is True)
        try:
            await s.ws_connect(base+'/line',headers=good)
            say('line without pairing is refused',False)
        except aiohttp.WSServerHandshakeError as exc:
            say('line without pairing is refused',exc.status==401,exc.status)
        ws = await s.ws_connect(base+'/line',headers={**good,'Cookie':c.COOKIE+'='+token})
        say('line',(await ws.receive_json(timeout=5)).get('t')=='hi')
        began = time.perf_counter()
        await ws.send_json(dict(t='ping',n=1))
        say('answer on the line',(await ws.receive_json(timeout=5)).get('t')=='pong',f'{(time.perf_counter()-began)*1000:.1f} ms')
        c.remove(c.store()['phones'][0]['id'])
        m = await ws.receive(timeout=5)
        say('a removed phone is cut off',m.type in (aiohttp.WSMsgType.CLOSE,aiohttp.WSMsgType.CLOSED) and (await post('/me',cookie=token))[1].get('paired') is False)
        await ws.close()
    await c.close_door()
    say('door closed',c.runner is None)
    try:
        say('TikTok LIVE Studio can be seen',c._studio() in (True,False))
    except Exception as exc:
        say('TikTok LIVE Studio can be seen',False,type(exc).__name__)
    net = ce.Silero()
    x = np.random.default_rng(1).normal(0,.01,ce.STEP*300).astype('float32')
    began = time.perf_counter()
    most = max(net(x[i:i+ce.STEP]) for i in range(0,len(x),ce.STEP))
    say('speech detector',most<.5,f'{(time.perf_counter()-began)/300*1000:.2f} ms for each 32 ms')
    import hearing
    began = time.perf_counter()
    name,model = hearing.load()
    say('hearing',True,f'{name}, loaded in {time.perf_counter()-began:.1f} s')
    for what,quick,long in (('reading 1 s',True,1),('reading 3 s',False,3)):
        began = time.perf_counter()
        text,sure = ce.read(model,x[:16000*long] if len(x)>=16000*long else np.resize(x,16000*long),quick)
        say(what+', only noise',ce.junk(text,sure),f'{time.perf_counter()-began:.2f} s, sure {sure:.2f}')
    for phrase,sound in hearing.recordings(('Maya, stop.','Hold on, where is the big spoon?')):
        began = time.perf_counter()
        text,sure = ce.read(model,sound,True)
        say('reading "'+phrase+'"',ce.stops(text),f'{time.perf_counter()-began:.2f} s, "{text}", sure {sure:.2f}')
    import cv2
    c._store['host'] = host
    say('square for the camera',c.picture().startswith('data:image/png;base64,'))
    p = c.page()
    say('page in the window',len(p['cards'])>=2,len(p['cards']))
if __name__=='__main__':
    try:
        asyncio.run(main())
    except Exception as exc:
        import traceback
        say('it broke off',False,type(exc).__name__+': '+str(exc)[:200])
        lines += [l.strip() for l in traceback.format_exc().splitlines() if 'companion' in l][-4:]
    Path(os.environ.get('CHECK_OUT') or HERE.parents[1]/'companion-check.txt').write_text('\n'.join(lines)+'\n','utf-8')
