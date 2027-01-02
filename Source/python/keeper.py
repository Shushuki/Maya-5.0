"""Starts Maya, and stands outside of her while she runs. Only Python itself, so a fault in her files can not hurt it. It sleeps until she ends: no graphics card, next to no work.

- Before she starts: updates that wait for a start are put in place, and when an update was cut off in the middle (the power went), the old files come back.
- She ended by herself or Robin closed her: that is the end. Nothing opens her again.
- She ended to start again, because Robin wanted that: she starts again.
- A new update is in, and she falls over within a minute: the files from before come back, and she starts once more.
- She crashed: only when the switch "Open her again after a crash" is on, and at most three times in ten minutes. She never begins a stream by herself, so nothing goes online.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HOME = Path(os.environ.get('MAYA_HOME') or ROOT)/'Data'/'live'
AGAIN = 75
sha = lambda raw:hashlib.sha256(raw).hexdigest()

def read(path,usual):
    try:
        got = json.loads(path.read_text('utf-8'))
        return got if isinstance(got,type(usual)) else usual
    except (OSError,ValueError):
        return usual
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    part = path.with_name(path.name+'.part')
    part.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf-8')
    os.replace(part,path)
def inside(rel):
    """A file of the program, and no way out of it."""
    return isinstance(rel,str) and not rel.startswith(('/','\\')) and ':' not in rel and '..' not in rel.replace('\\','/').split('/') and rel.split('/')[0] in ('Source','Brain','Tests') or isinstance(rel,str) and '/' not in rel and '\\' not in rel and rel.endswith(('.md','.bat'))
def note(**row):
    rows = read(HOME/'history.json',[])
    rows.append(dict(at=time.time(),**row))
    write(HOME/'history.json',rows[-100:])
def back(name,why):
    """Puts the files of this point in place again."""
    place = HOME/'points'/name
    card = read(place/'point.json',{})
    if not card:
        return False
    good = True
    for rel,mark in card.get('before',{}).items():
        if not inside(rel):
            continue
        to = ROOT/rel
        try:
            if mark is None:
                to.unlink(missing_ok=True)
                continue
            raw = (place/'files'/rel).read_bytes()
            if sha(raw)!=mark:
                good = False
                continue
            to.parent.mkdir(parents=True,exist_ok=True)
            part = to.with_name(to.name+'.new~')
            part.write_bytes(raw)
            os.replace(part,to)
        except OSError:
            good = False
    note(id=card.get('id',''),title=card.get('title','Update'),why=why,by='',source='back',files=sorted(card.get('before',{})),state='back' if good else 'failed',text=why,level=6,commit='',point=name)
    return good
def unfinished():
    """An update that was cut off in the middle."""
    row = read(HOME/'switching.json',{})
    if row.get('point') and back(Path(row['point']).name,'The update was cut off in the middle, so the files from before are back.'):
        print('An update was cut off. The files from before are back.')
    (HOME/'switching.json').unlink(missing_ok=True)
def install():
    """What waits for a start. Returns the name of the last point, or ''."""
    last,box = '',HOME/'next'
    rows = sorted((p for p in box.iterdir() if (p/'update.json').is_file()),key=lambda p:read(p/'update.json',{}).get('at',0)) if box.is_dir() else []
    for p in rows:
        card = read(p/'update.json',{})
        files = card.get('files') or {}
        try:
            new = {rel:(p/'files'/rel).read_bytes() for rel in files}
            if not new or not all(map(inside,files)) or any(sha(raw)!=files[rel] for rel,raw in new.items()):
                raise ValueError('a file is not the one that was meant')
            for rel,raw in new.items():
                if rel.endswith('.py'):
                    compile(raw.decode('utf-8-sig'),rel,'exec')
            name = time.strftime('%Y%m%d-%H%M%S-')+p.name[:60]
            place,before = HOME/'points'/name,{}
            for rel in new:
                here = ROOT/rel
                old = here.read_bytes() if here.is_file() else None
                before[rel] = sha(old) if old is not None else None
                if old is not None:
                    to = place/'files'/rel
                    to.parent.mkdir(parents=True,exist_ok=True)
                    to.write_bytes(old)
            write(place/'point.json',dict(id=card.get('id',p.name),title=card.get('title','Update'),at=time.time(),before=before,after=files))
            write(HOME/'switching.json',dict(point=name,id=p.name))
            for rel,raw in new.items():
                to = ROOT/rel
                to.parent.mkdir(parents=True,exist_ok=True)
                part = to.with_name(to.name+'.new~')
                part.write_bytes(raw)
                os.replace(part,to)
            (HOME/'switching.json').unlink(missing_ok=True)
            note(id=card.get('id',p.name),title=card.get('title','Update'),why=card.get('why',''),by=card.get('by',''),source=card.get('source',''),files=sorted(files),state='done',text='Put in place at the start.',level=6,commit=str(card.get('commit',''))[:10],point=name,waits=[],active=0)
            if card.get('commit'):
                write(HOME/'installed.json',dict(read(HOME/'installed.json',{}),commit=card['commit'],at=time.time()))
            print('Update:',card.get('title','')[:90])
            last = name
        except (OSError,ValueError,SyntaxError) as exc:
            if (HOME/'switching.json').is_file():
                unfinished()
            note(id=card.get('id',p.name),title=card.get('title','Update'),why='',by='',source='',files=sorted(files),state='failed',text=f'It could not be put in place: {type(exc).__name__}.',level=6,commit='')
            print('An update could not be put in place. She starts as she was.')
        shutil.rmtree(p,ignore_errors=True)
    return last

def run(args,launch=None):
    """launch: for the tests. Returns the code with which she ended."""
    launch = launch or (lambda args:subprocess.call([sys.executable,'-B',str(ROOT/'Source'/'python'/'main.py'),*args],env=dict(os.environ,MAYA_KEEPER='1')))
    crashes = []
    try:
        unfinished()
    except OSError:
        pass
    while True:
        try:
            fresh = install()
        except OSError:
            fresh = ''
        began = time.monotonic()
        try:
            code = launch(args)
        except KeyboardInterrupt:
            return 0
        if code==AGAIN:
            args = [*(a for a in args if a!='--no-open'),'--no-open']           # her window is still there and finds her by itself
            continue
        if code in (0,3,15,0xC000013A) or code<0:        # closed, ended by another Maya that starts, or Ctrl+C
            return 0 if code!=3 else 3
        if fresh and time.monotonic()-began<60:
            print('She fell over right after the update. I put the files from before back and start her once more.')
            back(fresh,'She fell over right after this update, so the files from before are back.')
            fresh = ''
            continue
        crashes = [t for t in crashes if time.monotonic()-t<600]+[time.monotonic()]
        if read(HOME/'settings.json',{}).get('reopen') is True and len(crashes)<=3:
            print(f'She crashed. I open her again ({len(crashes)} of 3). She starts no stream by herself.')
            time.sleep(3*len(crashes))
            continue
        return code

if __name__=='__main__':
    sys.exit(run(sys.argv[1:]))
