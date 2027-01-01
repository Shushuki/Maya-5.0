"""Presses the real start file, with folders of its own for data, no keys, no window and port 8799. Then it stops exactly what it started."""
import json,os,re,subprocess,sys,time,urllib.request
from pathlib import Path
import psutil
MAYA = Path(__file__).resolve().parents[1]; N = (sys.argv+['Maya-3.1'])[1]; V = MAYA/N; BOX = MAYA/'Tools'/'try'/('bat_'+N)
(BOX/'Config/secrets').mkdir(parents=True,exist_ok=True)
real = json.loads((V/'Config/places.json').read_text('utf-8'))
(BOX/'Config/places.json').write_text(json.dumps(dict(version=real['version'],shared=str((V/real['shared']).resolve()),media=str(BOX/'media'))),'utf-8')
(BOX/'Config/.env').write_text('SEIZURE_HOTKEY=\n','utf-8')
env = {k:v for k,v in os.environ.items() if not re.search(r'TOKEN|KEY|PASSWORD|SECRET|TWITCH|TELEGRAM|OBS_|OBSIDIAN|CITY|MAYA_|USER_TITLE|PYTHONPATH',k)}
env.update(MAYA_HOME=str(BOX),PORT='8799',PYTHONIOENCODING='utf-8',GITHUB_TOKEN='')
def press(log): return subprocess.Popen(['cmd','/c',str(V/f'Start {N.replace("-"," ")}.bat'),'--no-open','--no-hotkeys','--no-ask'],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,cwd='C:\\',creationflags=subprocess.CREATE_NO_WINDOW)
def page():
    try:
        with urllib.request.urlopen('http://127.0.0.1:8799/',timeout=2) as r: return r.read().decode()
    except OSError: return ''
def end(p):
    try: every = [*psutil.Process(p.pid).children(recursive=True),psutil.Process(p.pid)]
    except psutil.Error: return
    for q in every:
        try: q.kill()
        except psutil.Error: pass
with open(BOX/'one.txt','w') as f:
    began = time.time(); a = press(f)
    try:
        while time.time()-began<40 and not page(): time.sleep(.3)
        text = page(); print(f'page after {time.time()-began:.1f} s:',re.findall(r'<title>.*?</title>|>Maya [\d.]+<',text)); time.sleep(12)
        me = [q for q in psutil.Process(a.pid).children(recursive=True) if q.name().lower().startswith('python')]
        files = {f.path.lower() for q in me for f in q.open_files()}|{m.path.lower() for q in me for m in q.memory_maps()}
        print('python processes',len(me),'| memory',sum(q.memory_info().rss for q in me)//1_000_000,'MB | files in the old installation:',[f for f in files if 'jarvis-2.1-results' in f][:5],'| in C:\\Jarvis:',[f for f in files if f.startswith('c:\\jarvis')][:5])
        for port,what in ((None,'second start'),('8766','start beside another version')):
            if port: env['PORT'] = port
            with open(BOX/'two.txt','w') as g:
                b = press(g)
                try: b.wait(25); print(what,'ended by itself')
                except subprocess.TimeoutExpired: print(what,'DID NOT END'); end(b)
            print('   ',' '.join((BOX/'two.txt').read_text('utf-8','replace').split())[:420])
    finally: end(a)
print('--- window text ---'); print((BOX/'one.txt').read_text('utf-8','replace')[-900:]); time.sleep(1); print('still there afterwards:',bool(page()))
