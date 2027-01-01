"""Starts the real program of a version, in place, with folders of its own for data, and talks to it like the page does.

    python start_check.py Maya-3.1 fresh|again "sentence|wait 3|sentence"  [--brain gemma|qwen] [--window]
No microphone, no sound, no key, no other program, no internet; port 8799; the brain is the real one. Every file that is opened is noted: at the end stands
which of them lie in the old installation or in C:\\Jarvis.
"""
import faulthandler; faulthandler.dump_traceback_later(112 if '--window' not in __import__('sys').argv else 900,exit=True)
import asyncio,json,os,re,shutil,sys,time
WINDOW = '--window' in sys.argv
from pathlib import Path
MAYA = Path(__file__).resolve().parents[1]; V = MAYA/sys.argv[1]; SAY = sys.argv[3].split('|') if len(sys.argv)>3 else []
BOX = MAYA/'Tools'/'try'/sys.argv[1]; BRAIN = 'qwen3:8b' if 'qwen' in sys.argv[4:] else 'hf.co/unsloth/gemma-4-12b-it-GGUF:Q4_K_M'
if sys.argv[2]=='fresh':
    if BOX.exists(): shutil.rmtree(BOX)
    (BOX/'Config/secrets').mkdir(parents=True)
    real = json.loads((V/'Config/places.json').read_text('utf-8'))
    (BOX/'Config/places.json').write_text(json.dumps(dict(version=real['version'],shared=str((V/real['shared']).resolve()),media=str(BOX/'media'))),'utf-8')
    (BOX/'Config/.env').write_text('# a start check has no settings\n','utf-8')
for k in [k for k in os.environ if re.search(r'TOKEN|KEY|PASSWORD|SECRET|TWITCH|TELEGRAM|OBS_|OBSIDIAN|CITY|MAYA_|USER_TITLE|PYTHONPATH',k)]: os.environ.pop(k)
os.environ.update(MAYA_HOME=str(BOX),PORT='8799',MODEL=BRAIN,OLLAMA_URL='http://127.0.0.1:11434',PYTHONDONTWRITEBYTECODE='1',DEFAULT_BRAIN='standard' if 'qwen' in sys.argv[4:] else 'gemma')
(BOX/'tmp').mkdir(exist_ok=True); os.environ.update(TEMP=str(BOX/'tmp'),TMP=str(BOX/'tmp'))
sys.dont_write_bytecode = True; opened = set()
sys.path.insert(0,str(V/'Tests/simulator')); import sandbox
sandbox.HERE = BOX; old = sandbox._guard
def guard(event,args):
    if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)): opened.add(os.path.normcase(os.path.abspath(os.fsdecode(args[0]))))
    if event=='socket.bind' and args[1] in (('127.0.0.1',8799),('127.0.0.1',0)): return
    if event=='socket.connect' and isinstance(args[1],tuple) and args[1][0]=='127.0.0.1' and (args[1][1]>=49152 or args[1][1]==8799): return
    return old(event,args)
sandbox._guard = guard; os.chdir(V); sys.argv = ['main.py','--no-open','--no-hotkeys','--no-watch']; sys.path[:0] = [str(V/'Source/python')]
sandbox.arm()
from unittest.mock import MagicMock
def refuse(*a,**k): raise ConnectionRefusedError('not in this check')
for n in sandbox.NO_IMPORT: m = MagicMock(name=n); m.__spec__ = None; sys.modules[n] = m
sys.modules['websockets'].connect = refuse; sys.modules['obsws_python'].ReqClient = refuse
t0 = time.time(); import main,activity,brains,stage,config
if 'qwen' not in BRAIN: brains.model = lambda *a,**k:BRAIN; stage.model = lambda:(BRAIN,{})
if WINDOW: exec(open(MAYA/'Tools/window_side.py',encoding='utf-8').read())
app = main.build(); print(f'BUILT in {time.time()-t0:.1f} s | program {Path(main.__file__).relative_to(MAYA)} | data {activity.DB.relative_to(MAYA)} | python {Path(sys.prefix).relative_to(MAYA) if Path(sys.prefix).is_relative_to(MAYA) else sys.prefix}')
async def go():
    from aiohttp import web,ClientSession
    app.on_startup[:] = [s for s in app.on_startup if s.__name__!='warm_whisper']
    side = asyncio.create_task(obey()) if WINDOW else None
    r = web.AppRunner(app); await r.setup(); await web.TCPSite(r,'127.0.0.1',8799).start()
    async with ClientSession() as c:
        for f in (('','style.css','app.js','classic/','classic/hud.js') if (V/'Source/interface/maya4').is_dir() else ('','style.css','hud.js')):
            async with c.get('http://127.0.0.1:8799/'+f) as g: body = await g.text(); print('page',f or 'index.html',g.status,len(body),'mayaVersion' in body)
        if SAY and SAY[0].startswith('serve '): await asyncio.sleep(float(SAY[0][6:])); SAY.clear()
        async with c.ws_connect('http://127.0.0.1:8799/ws',headers={'Origin':'http://127.0.0.1:8799'},timeout=20) as ws:
            async def hear(sec,until=None):
                seen,end = [],time.monotonic()+sec
                while time.monotonic()<end:
                    try: m = await ws.receive(timeout=max(.05,min(.5,end-time.monotonic())))
                    except asyncio.TimeoutError:
                        if until and any(s[0]=='state' and s[1] in('Standing by','idle') for s in seen): break
                        continue
                    if m.type.name!='TEXT': break
                    d = json.loads(m.data); seen.append((d.get('kind'),d.get('data')))
                    if d.get('kind')=='approval' and isinstance(d.get('data'),dict):
                        print('   ASKED FIRST:',d['data']['name']); await ws.send_json(dict(kind='decision',data=dict(id=d['data']['id'],allow=True)))
                return seen
            await hear(1.5)
            for text in SAY:
                if text.startswith('wait '): await hear(float(text[5:])); continue
                t = time.time(); await ws.send_json(dict(kind='question',data=text)); seen = await hear(40,True); k = max([n for n,s in enumerate(seen) if s[0]=='start'] or [0])
                print(f'  ROBIN {text}\n  MAYA [{time.time()-t:.1f} s]',''.join(str(s[1]['text'] if isinstance(s[1],dict) else s[1]) for s in seen[k:] if s[0]=='token')[:900] or [s for s in seen if s[0] in('log','state')][-4:],flush=True)
    if side: side.cancel()
    await asyncio.wait_for(r.cleanup(),20); print('CLOSED cleanly')
try: asyncio.run(asyncio.wait_for(go(),105 if not WINDOW else 880))
except BaseException:
    import traceback; traceback.print_exc(limit=-6)
finally:
    o = [p for p in opened if 'jarvis-2.1-results' in p or 'maya-3-work' in p]; j = [p for p in opened if p.startswith('c:\\jarvis')]; r = [p for p in opened if os.path.normcase(str(V/'Data')) in p or os.path.normcase(str(V/'Config/.env')) in p]
    print(f'files opened {len(opened)} | in the old installation: {len(o)} {o[:5]} | in C:\\Jarvis: {len(j)} {j[:5]} | real data of this version: {len(r)}'); print('stopped by the guard:',sorted(set(sandbox.blocked))[:8]); sys.stdout.flush(); os._exit(0)
