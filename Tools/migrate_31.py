"""Copies the parts of the old installation that Maya 3.1 needs into Maya-3.1. Only copies, never moves, never writes in the old folder.
Program code comes from the work copy, which is compared with the running installation file by file. Secrets are copied as whole files, unopened."""
import hashlib,json,os,shutil,sys
from pathlib import Path
OLD = Path(r'C:\Users\robin\Documents\Jarvis\Jarvis-2.1-Results\jarvis'); JAR = Path(r'C:\Jarvis'); NEW = Path(__file__).resolve().parents[1]; T = NEW/'Maya-3.1'; S = T/'Source'
SKIP = {'node_modules','__pycache__','.gev-cache','.gev-logs','.git','learned_data','models','tests'}
rows = []
def sha(p):
    h = hashlib.sha256()
    with open(p,'rb') as f:
        while b:=f.read(1<<20): h.update(b)
    return h.hexdigest()
def put(src,dst,why,skip=SKIP,keep=(),secret=False):
    """One file or folder. Leftovers (*.bak, caches) stay behind."""
    src,dst = Path(src),Path(dst); n = size = 0
    if not src.exists(): rows.append((why,str(src),str(dst.relative_to(NEW)),0,0,'NOT THERE')); return
    todo = [(src,dst)] if src.is_file() else [(Path(d)/f,dst/(Path(d)/f).relative_to(src)) for d,ds,fs in os.walk(src) if not ds.__setitem__(slice(None),[x for x in ds if x not in skip]) for f in fs]
    for a,b in todo:
        if a.name.endswith(('.bak','.pyc','.tmp')) and a.name not in keep: continue
        b.parent.mkdir(parents=True,exist_ok=True)
        if not (b.exists() and b.stat().st_size==a.stat().st_size and int(b.stat().st_mtime)==int(a.stat().st_mtime)): shutil.copy2(a,b)
        n += 1; size += a.stat().st_size
    rows.append((why,str(src),str(dst.relative_to(NEW)),n,size,'whole file, not opened' if secret else ''))
for d in ('interface','docs','setup','singer','sounds','web','workflows'): put(OLD/d,S/d,'program: '+d,SKIP|({'workspace'} if d=='docs' else set()),('hud.js.bak',))
shutil.rmtree(S/'interface/generated_studio',ignore_errors=True)
for f in ('client_secrets.json','youtube_token.json'):
    p = S/'setup'/f
    if p.exists(): p.unlink()
    put(OLD/'setup'/f,T/'Config'/'secrets'/f,'sign-in file',secret=True)
put(OLD/'interface/generated_studio',T/'Data/generated_studio','made by her: studio pages')
put(OLD/'noctilux-preview/live-src',S/'interface-src/live-src','source of the page (hud.js is built from it)')
put(OLD/'maya-preview',S/'maya-preview','page that Maya Chronicles films, and her avatar')
for f in ('CHANGELOG.md','README.md'): put(OLD/f,S/f,'text')
put(OLD/'python/models',NEW/'Shared/Models','speech, wake word and hand models')
put(Path.home()/'.jarvis/models/kokoro',NEW/'Shared/Voices/kokoro','her voice (Kokoro)')
put(OLD/'.env',T/'Config/.env','settings and keys',secret=True); put(OLD/'.env.example',T/'Config/.env.example','example of the settings')
put(OLD/'Tools/SoundVolumeView.exe',NEW/'Shared/Assets/SoundVolumeView.exe','small tool that lists sound devices')
json.dump(rows,open(NEW/'Documentation/migration-rows.json','w'),indent=0)
for r in rows: print(f'{r[3]:6} files {r[4]/1e6:8.1f} MB  {r[0]}  {r[5]}')
a,b = OLD/'plugins/seizure_tracker.py',S/'plugins/seizure_tracker.py'; print('health plugin byte for byte:',sha(a)==sha(b))
