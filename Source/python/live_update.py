"""Updates while Maya runs. The Live Control Center shows what stands here. Made on 2 January 2027.

Where an update comes from
- the folder Updates: one folder for each, with update.json and the new files in files/. update.json is written last, with the fingerprint of each file, so a half copied update is never taken.
- files that somebody changed right in the program folder (Claude did it like that until now).
- the branch on GitHub that Robin allowed. It is fetched into a copy of its own and put into Updates. Nothing is pulled into the program folder.

What happens with it
found -> checked (Python, names, packages, a trial in a program of its own) -> ready -> she ends her sentence -> the old files are kept -> files and memory change together -> looked at again -> done.
When one step fails, everything is as before. live_patch.py changes the running program, and says what it can not change. That waits for the next start, and nothing of such an update is done before.
Nobody but Robin comes near this: no word of a viewer and no line of Maya gets here, see plugins/live_control.py.
"""
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import types
import zlib
from pathlib import Path
import live_patch
import places

VERSION = '6.2'
ROOT = places.BASE.parent                        # the program. places.ROOT is where her memory is
HOME = places.DATA/'live'
INBOX = ROOT/'Updates'
NEXT,POINTS,JOURNAL,HISTORY,SETTINGS,BUILD = HOME/'next',HOME/'points',HOME/'switching.json',HOME/'history.json',HOME/'settings.json',HOME/'installed.json'
KEEP = 12                                        # so many ways back
WATCH = 180                                      # seconds after an update in which new faults in its files take it back
MAY = re.compile(r"(?:(?:Source/(?:python|plugins|setup|singer|docs|interface|interface-src|sounds)|Brain|Tests)/[\w .\-/()]+\.(?:py|js|css|html|md|json|txt|bat|cmd|ps1|mjs)|[\w .\-()]+\.(?:md|bat))")
START = {'Source/python/main.py':'it holds the whole program together','Source/python/places.py':'every file asked it for the folders at the start','Source/python/config.py':'every file asked it for the settings at the start','Source/python/startup.py':'it only works at the start',
    'Source/python/keeper.py':'it stands outside and starts her','Source/python/registry.py':'every tool is registered in it'}
CARE = ('Source/python/journal.py','Source/python/one_record.py','Source/python/quiet_answer.py','Source/python/calm_day.py','Source/plugins/seizure_tracker.py')        # the health log and the journal: never by itself
PARTS = (('maker',('play_maker.py','play_test.py','play_memes.py')),('boxes',('play_server.py',)),('finder',('play_find.py',)),('discord',('play_discord.py',)),('avatar',('maya_vtuber.py',)),('tiktok',('maya_tiktok_host.py','tiktok_feed.py','live_care.py')),('twitch',('twitch_reader.py','twitch_chat.py')),('obs',('obs_tools.py',)),('voice',('lumi_voice.py','kokoro_voice.py','speech_gate.py')),('ears',('live.py','hearing.py','realtime.py','voice.py')),
    ('learning',('maya_self_learning.py','learn.py','training.py','growth.py','experience.py')),('show',('director.py','show_plan.py','life.py','play.py','hosting.py','activities.py','conversation.py','maya_dialogue.py','flow.py')),('personality',('six.py','persona.py','personality.py','cheek.py','character.py','mood.py','banter.py')),('window',('app.js','style.css','index.html','window.py')))
MODES = dict(
    manual=('I decide','Shows what is there. Nothing happens before you click.',dict(detect=True,local=True,check=True,apply=False,parts=False)),
    safe=('Safe ones by itself','Checks an update and takes it when she is between two sentences.',dict(detect=True,local=False,check=True,apply=True,parts=True)),
    idle=('By itself when it is quiet','Only when no show runs and nobody talks with her.',dict(detect=True,local=False,check=True,apply=True,parts=True)),
    stream=('Live stream','Like safe, but nothing that interrupts a part while you are live.',dict(detect=True,local=False,check=True,apply=True,parts=False)),
    dev=('Development','Also takes files that are changed right in the program folder.',dict(detect=True,local=True,check=True,apply=True,parts=True)))
USUAL = dict(mode='manual',detect=True,local=True,github=False,check=True,apply=False,parts=False,defer=True,back=True,heal=True,tell=True,reopen=False,repo='Shushuki/Maya-5.0',branch='claude/maya-6.2')

def rel_ok(rel):
    return bool(MAY.fullmatch(rel)) and '..' not in rel and not rel.startswith(('/','\\'))
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def _read(path,usual):
    try:
        got = json.loads(path.read_text('utf-8'))
        return got if isinstance(got,type(usual)) else usual
    except (OSError,ValueError):
        return usual
def _write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    part = path.with_name(path.name+'.part')
    part.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf-8')
    os.replace(part,path)
def settings():
    have = _read(SETTINGS,{})
    return {k:have[k] if type(have.get(k)) is type(v) else v for k,v in USUAL.items()}
def choose(key,value):
    now = settings()
    if key=='mode' and value in MODES:
        now.update(MODES[value][2],mode=value)
    elif key in USUAL and key!='mode' and type(value) is type(USUAL[key]):
        if key=='branch' and not re.fullmatch(r'[\w./\-]{1,80}',value) or key=='repo':
            return False
        now[key] = value
    else:
        return False
    _write(SETTINGS,now)
    return True

# ---- what runs ----

base = {}                        # {file: its text when she took it, packed}. What is on the disk may be newer
began = time.time()
def _files():
    for folder in ('Source/python','Source/plugins','Brain'):
        for p in (ROOT/folder).glob('*.py'):
            yield f'{folder}/{p.name}',p
    for name in ('app.js','style.css','index.html'):
        yield f'Source/interface/maya4/{name}',ROOT/'Source'/'interface'/'maya4'/name
def remember():
    """Once, right after the start: these texts are the ones that run."""
    new = {}
    for rel,p in _files():
        try:
            new[rel] = zlib.compress(p.read_bytes(),3)
        except OSError:
            pass
    base.update(new)                 # all at once: a half of it would make the rest look changed
def text_of(rel):
    return zlib.decompress(base[rel]).decode('utf-8-sig') if rel in base else ''
def loaded():
    """{file: module} of the program."""
    out = {}
    for m in list(sys.modules.values()):
        f = getattr(m,'__file__',None)
        if f:
            try:
                out[Path(f).resolve().relative_to(ROOT.resolve()).as_posix()] = m
            except (ValueError,OSError):
                pass
    return out

# ---- an update ----

class Update:
    def __init__(self,id,title='',why='',by='',source='folder',files=None,folder=None,base_=None,commit='',restart=False):
        self.id,self.title,self.why,self.by,self.source,self.files,self.folder,self.base,self.commit,self.restart = id,title,why,by,source,files or {},folder,base_ or {},commit,restart
        self.state,self.level,self.reason,self.parts,self.notes,self.waits,self.at = 'found',0,'',[],[],[],time.time()
        self.plan = None
    def row(self):
        kinds = {1:'At once. She does not notice it.',2:'Between two of her sentences.',3:'Between two of her sentences.',4:'One part begins again: '+', '.join(self.parts)+'.',6:'Maya has to start again for this one.'}
        live = self.level in (1,2,3,4)
        return dict(id=self.id,title=self.title or 'Update',why=self.why,by=self.by,source=self.source,files=sorted(self.files),count=len(self.files),state=self.state,level=self.level,how=kinds.get(self.level,''),reason=self.reason,parts=self.parts,notes=self.notes[:6],waits=self.waits,
            speaks=live,platforms=live and not {'twitch','tiktok'}&set(self.parts if self.level==4 else ()),restart=self.level==6,back=True,commit=self.commit[:10],care=any(f in CARE for f in self.files))
def _parts(files):
    names = {f.rsplit('/',1)[-1] for f in files}
    return [p for p,rows in PARTS if names&set(rows)]

waiting = {}                     # {id: Update}
_bad = {}                        # {folder: why it is not taken}
def _folder(p):
    """The update in this folder, None while it is not complete, or a sentence that says what is wrong."""
    card = p/'update.json'
    if not card.is_file():
        return None
    try:
        row = json.loads(card.read_text('utf-8-sig'))
        files = row['files']
        assert isinstance(files,dict) and files and len(files)<=400
    except (OSError,ValueError,KeyError,AssertionError,TypeError):
        return 'update.json can not be read.' if time.time()-card.stat().st_mtime>10 else None
    out = {}
    for rel,mark in files.items():
        if not isinstance(rel,str) or not rel_ok(rel):
            return f'The file {str(rel)[:80]} is none that an update may change.'
        try:
            raw = (p/'files'/rel).read_bytes()
        except OSError:
            return None if time.time()-card.stat().st_mtime<60 else f'{rel} is missing in the update.'
        if sha(raw)!=mark:
            return None if time.time()-card.stat().st_mtime<60 else f'{rel} is not the file that was meant. It was copied only in part, or changed afterwards.'
        out[rel] = raw
    word = lambda k,n:' '.join(str(row.get(k) or '').split())[:n]
    return Update(re.sub(r'[^\w\-.]','-',p.name)[:60],word('title',90),word('why',400),word('by',40),'github' if row.get('source')=='github' else 'folder',out,p,row.get('base') if isinstance(row.get('base'),dict) else {},word('commit',40),row.get('restart') is True)
def scan(local=True):
    """Looks for updates. Cheap enough for every few seconds: only names and times, and the files of a new one."""
    done = {r['id'] for r in history() if r.get('state') in ('done','next')}
    if INBOX.is_dir():
        for p in sorted(INBOX.iterdir()):
            if not p.is_dir() or p.name.startswith('.') or p.name in done or p.name in waiting:
                continue
            got = _folder(p)
            if isinstance(got,Update):
                waiting[got.id] = got
                _bad.pop(p.name,None)
            elif got:
                _bad[p.name] = got
        for id in [u.id for u in waiting.values() if u.folder and not u.folder.is_dir() and u.state not in ('busy',)]:
            waiting.pop(id)
    if local and base:
        new = {}
        for rel,p in _files():
            try:
                raw = p.read_bytes() if _moved(rel,p) else None
            except OSError:
                continue
            if raw is not None and (rel not in base or zlib.decompress(base[rel])!=raw):
                new[rel] = raw
        old = waiting.get('local')
        if new and _settled=={k:sha(v) for k,v in new.items()}:
            new = {}                     # they wait for the next start, and Robin knows that
        if not new:
            if old and old.state!='busy':
                waiting.pop('local')
        elif not old or {k:sha(v) for k,v in old.files.items()}!={k:sha(v) for k,v in new.items()}:
            fresh = max((ROOT/rel).stat().st_mtime for rel in new)
            if time.time()-fresh>6:              # somebody may still be copying
                waiting['local'] = Update('local','Files changed in the program folder','They are on the disk already, and she still runs the ones from before.','','local',new)
    return waiting
_times,_settled = {},{}
def _moved(rel,p):
    """Was this file written since we looked last, or is it known to be different?"""
    at = p.stat().st_mtime_ns,p.stat().st_size
    if rel in base and _times.get(rel)==at:
        return False
    if rel in base and zlib.decompress(base[rel])==p.read_bytes():
        _times[rel] = at
        return False
    return True

# ---- is it good ----

def judge(u,trial=True):
    """Looks at everything and changes nothing. Afterwards u.state is ready, next, refused or conflict. Takes some seconds, so it runs in a thread."""
    u.state,u.reason,u.notes,u.parts,u.waits,u.plan = 'checking','',[],_parts(u.files),[],None
    try:
        if not u.files or any(not rel_ok(r) for r in u.files):
            raise live_patch.Refused('It has a file that an update may not change.')
        size = sum(map(len,u.files.values()))
        if shutil.disk_usage(HOME.parent).free<max(50*2**20,6*size):
            raise live_patch.Refused('There is too little room on the disk to keep the old files. Nothing was changed.')
        if u.source!='local':
            for rel,mark in u.base.items():
                here = ROOT/rel
                have = sha(here.read_bytes()) if here.is_file() else None
                if rel in u.files and have!=mark and have!=sha(u.files[rel]):
                    u.state,u.reason = 'conflict',f'{rel} was changed on this PC and is not the file that this update was made for. I do not write over your change.'
                    return u
        for rel,raw in u.files.items():
            if rel.endswith('.py'):
                try:
                    compile(raw.decode('utf-8-sig'),rel,'exec')
                except (SyntaxError,ValueError) as exc:
                    raise live_patch.Refused(f'{rel}: line {getattr(exc,"lineno","?")} is no valid Python.')
            elif rel.endswith('.json'):
                try:
                    json.loads(raw.decode('utf-8-sig'))
                except ValueError:
                    raise live_patch.Refused(f'{rel} is no valid JSON.')
        if trial and (why := _trial(u)):
            raise live_patch.Refused(why)
        first = next((f'{rel.rsplit("/",1)[-1]}: {START[rel]}' for rel in u.files if rel in START and (rel not in base or zlib.decompress(base[rel])!=u.files[rel])),'')
        if u.restart or first:
            u.level,u.state,u.reason = 6,'next',first or 'The one who made it says so.'
            return u
        try:
            plan = make(u)
        except live_patch.Refused as exc:
            word = str(exc)
            if any(w in word for w in ('while she starts','living object','alive','at the start','while she runs')):       # fine, only not now
                u.level,u.state,u.reason = 6,'next',word
                return u
            raise
        u.plan,u.notes = plan,list(plan.notes)
        codes = {}
        for f in plan.files:
            for p in f.changed:
                for live in _live(f.module,p):
                    codes[live.__code__] = f'{live.__qualname__} ({f.path.rsplit("/",1)[-1]})'
        u.waits = sorted(live_patch.still(codes))
        page = {'Source/interface/maya4/app.js','Source/interface/maya4/index.html'}&set(u.files)
        u.level = 4 if page or u.waits else plan.level if plan.files else 1
        u.parts = (['window'] if page else [])+[p for p in _parts([w.rsplit('(',1)[-1].rstrip(')') for w in u.waits]) if p!='window'] if u.level==4 else u.parts
        u.state = 'ready'
    except live_patch.Refused as exc:
        u.state,u.reason = 'refused',str(exc)[:400]
    except Exception as exc:
        u.state,u.reason = 'refused',f'I could not check it: {type(exc).__name__}: {str(exc)[:160]}'
    return u
def _live(module,p):
    """The functions behind a changed statement."""
    got = vars(module).get(p.names[0]) if p.names else None
    rows = [got] if p.kind=='def' else [*vars(got).values()] if isinstance(got,type) else []
    for f in rows:
        f = getattr(f,'__func__',f)
        while hasattr(f,'__wrapped__'):
            f = f.__wrapped__
        if isinstance(f,types.FunctionType):
            yield f
def make(u):
    """The plan for the running program."""
    here = loaded()
    files,others = [],[]
    for rel,m in here.items():
        if rel in u.files and rel in base and rel.endswith('.py'):
            files.append(live_patch.File(m.__name__,rel,text_of(rel),u.files[rel].decode('utf-8-sig'),m))
        elif rel in base and rel not in START and rel.endswith('.py'):
            others.append((m,text_of(rel)))
    import registry
    return live_patch.Patch(files,registry.tools,others if files else ()).plan()
def _trial(u):
    """Loads the files in a program of its own. '' when that went well."""
    py = {r for r in u.files if r.endswith('.py') and r.startswith(('Source/python/','Source/plugins/','Brain/'))}
    if not py:
        return ''
    place = HOME/'trial'
    shutil.rmtree(place,ignore_errors=True)
    try:
        rows = {}
        for rel,raw in u.files.items():
            if rel in py:
                to = place/rel
                to.parent.mkdir(parents=True,exist_ok=True)
                to.write_bytes(raw)
                rows[rel] = str(to)
        card = place/'job.json'
        card.write_text(json.dumps(dict(root=str(ROOT),files=rows,leave=['main','keeper','live_check','learn','maya6_test','personality_test','realtime_worker'])),'utf-8')
        out = subprocess.run([sys.executable,'-B',str(ROOT/'Source'/'python'/'live_check.py'),str(card)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120,cwd=str(place),
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
        last = (out.stdout.strip().splitlines() or [''])[-1]
        return '' if out.returncode==0 and last=='ok' else 'The trial did not work. '+(last or 'It ended without a word.')[:300]
    except subprocess.TimeoutExpired:
        return 'The trial did not end within two minutes.'
    except OSError as exc:
        return f'The trial could not begin: {type(exc).__name__}.'
    finally:
        shutil.rmtree(place,ignore_errors=True)

# ---- the right moment ----

def busy():
    """Why it is not a good moment, or ''."""
    import speech_gate
    import stage
    if speech_gate.now is not None:
        return 'she is speaking'
    if live_patch.still({stage.ask.__code__:'ask'}):
        return 'she is thinking'
    sess = stage.session()
    if sess and getattr(sess,'busy',False):
        return 'she is busy with something you asked for'
    return ''
LONG = 240                       # seconds that an update waits for a quiet moment

# ---- doing it ----

_one = asyncio.Lock()
last = None                      # (Update, Patch, when) of the last one, while it can still be taken back in the running program
tell = None                      # shows something on the page of Robin, and only there
def say(text,kind='ok'):
    if tell and settings()['tell']:
        tell(str(text)[:300],kind)
def history():
    return _read(HISTORY,[])
def _note(u,state,text='',**more):
    rows = [r for r in history() if not (r['id']==more.get('id',u.id) and r['state']==state and state=='next')]
    rows.append(dict(id=u.id,title=u.title or 'Update',why=u.why,by=u.by,source=u.source,files=sorted(u.files),at=time.time(),state=state,text=text,level=u.level,commit=u.commit[:10],**more))
    _write(HISTORY,rows[-100:])
def _point(u):
    """Keeps the files that are replaced. The name of the folder."""
    place = POINTS/(time.strftime('%Y%m%d-%H%M%S-')+u.id)[:90]
    n = 1
    while place.exists():
        n += 1
        place = place.with_name(place.name.rsplit('~',1)[0]+f'~{n}')
    rows = {}
    for rel in u.files:
        old = zlib.decompress(base[rel]) if u.source=='local' and rel in base else (ROOT/rel).read_bytes() if (ROOT/rel).is_file() else None
        rows[rel] = sha(old) if old is not None else None
        if old is not None:
            to = place/'files'/rel
            to.parent.mkdir(parents=True,exist_ok=True)
            to.write_bytes(old)
    _write(place/'point.json',dict(id=u.id,title=u.title,at=time.time(),before=rows,after={r:sha(v) for r,v in u.files.items()}))
    for p in sorted(POINTS.iterdir())[:-KEEP]:
        shutil.rmtree(p,ignore_errors=True)
    return place
def put(files):
    """All of these files or none. {file: bytes, or None to take it away}."""
    made = []
    try:
        for rel,raw in files.items():
            if raw is not None:
                to = ROOT/rel
                to.parent.mkdir(parents=True,exist_ok=True)
                part = to.with_name(to.name+'.new~')
                made.append(part)
                part.write_bytes(raw)
        for rel,raw in files.items():
            to = ROOT/rel
            if raw is None:
                to.unlink(missing_ok=True)
            else:
                for n in range(6):
                    try:
                        os.replace(to.with_name(to.name+'.new~'),to)
                        break
                    except PermissionError:      # a virus scanner holds it for a moment
                        if n==5:
                            raise
                        time.sleep(.15)
    finally:
        for part in made:
            part.unlink(missing_ok=True)
def _old(place):
    card = _read(place/'point.json',{})
    return {rel:(place/'files'/rel).read_bytes() if mark else None for rel,mark in card.get('before',{}).items()}
async def apply(id,asked=False,wait=None):
    """Takes an update. Returns a sentence for Robin. asked: he clicked, so it may also begin a part again."""
    global last
    u = waiting.get(id)
    if not u:
        return 'This update is not there any more.'
    if _one.locked():
        return 'Another update is being done. This one waits.'
    async with _one:
        if u.state not in ('ready','next') or u.state=='ready' and not u.plan:
            await asyncio.to_thread(judge,u)
        if u.state=='next':
            return await asyncio.to_thread(later,u)
        if u.state!='ready':
            return u.reason or 'It can not be taken.'
        u.state = 'waiting'
        end = time.monotonic()+(LONG if wait is None else wait)
        if u.level>1:
            told = False
            while why := busy():
                if not told:
                    told = True
                    say(f'The update waits, because {why}.','wait')
                if time.monotonic()>end:
                    u.state,u.plan = 'found',None
                    return 'There was no quiet moment. I try it again later.'
                await asyncio.sleep(.1)
        u.state = 'busy'
        place = None
        try:
            place = await asyncio.to_thread(_point,u)
            _write(JOURNAL,dict(point=place.name,id=u.id))           # when the power goes now, keeper.py puts the old files back
            if u.source!='local':
                await asyncio.to_thread(put,u.files)
            new = [r for r in u.files if r.startswith('Source/plugins/') and r.endswith('.py') and 'jarvis_plugin_'+Path(r).stem not in sys.modules]
            try:
                patch = await asyncio.to_thread(make,u)              # once more: the world may have moved while she was speaking
                patch.apply()                                        # no waiting in here, so nobody sees a half of it
                if new:
                    import registry
                    registry.discover()
            except BaseException:
                if u.source!='local':
                    await asyncio.to_thread(put,_old(place))
                raise
            for rel,raw in u.files.items():
                if rel in base or rel in new or rel.startswith(('Source/python/','Brain/')):
                    base[rel] = zlib.compress(raw,3)
            JOURNAL.unlink(missing_ok=True)
        except Exception as exc:
            JOURNAL.unlink(missing_ok=True)
            u.state,u.plan,u.reason = 'refused',None,f'{type(exc).__name__}: {str(exc)[:200]}'
            _note(u,'failed',u.reason)
            say('The update failed. Everything is as before.','bad')
            return 'The update failed, and everything is as before. '+u.reason
        last = u,patch,time.time(),place
        _faults.clear()
        waiting.pop(id,None)
        if u.commit:
            _write(BUILD,dict(commit=u.commit,at=time.time(),branch=settings()['branch'] if u.source=='github' else _read(BUILD,{}).get('branch','')))
        u.waits = sorted(patch.running())
        if u.waits and (asked or settings()['parts']):           # a loop that never ends takes the new code when its line is made anew
            import live_parts
            for part in {p for p in _parts([codes_file(w,patch) for w in u.waits])}&{'avatar','tiktok'}:
                await live_parts.again(part,False)
            for _ in range(20):
                u.waits = sorted(patch.running())
                if not u.waits:
                    break
                await asyncio.sleep(.2)
        u.state = 'done'
        seen = verify(u,patch)
        _note(u,'done','' if not seen else seen,point=place.name,waits=u.waits,active=len(patch.done))
        pages(u.files)
        text = 'Update applied. Maya is still running.'+(f' {len(u.waits)} part of it begins with the next round: {", ".join(u.waits)[:160]}.' if u.waits else '')
        say(text)
        return text
def codes_file(name,patch):
    """The file in which the function of this name stands."""
    return next((os.path.basename(c.co_filename.replace('\\','/')) for c,n in patch.old.items() if n==name),'')
def verify(u,patch):
    """Is the new code really the one that runs? '' or what is not as it should be."""
    here = loaded()
    for rel,raw in u.files.items():
        if rel not in here or not rel.endswith('.py') or rel in START:
            continue
        code = compile(raw.decode('utf-8-sig'),rel,'exec')
        want = {c.co_name:c for c in code.co_consts if isinstance(c,types.CodeType)}
        for name,c in want.items():
            f = vars(here[rel]).get(name)
            while hasattr(f,'__wrapped__'):
                f = f.__wrapped__
            if isinstance(f,types.FunctionType) and f.__module__==here[rel].__name__ and f.__code__.co_code!=c.co_code:
                return f'{rel}: {name} still runs in the old way.'
    return ''
page_at = 0.                     # when the window was told to load itself again, so the talk goes on in it
def pages(files):
    """The window takes its new clothes by itself."""
    names = {f.rsplit('/',1)[-1] for f in files if f.startswith('Source/interface/maya4/')}
    global page_at
    if tell and names:
        if names-{'style.css'}:
            page_at = time.time()
        tell('','page' if names-{'style.css'} else 'style')
def later(u):
    """Puts an update down for the next start of Maya. keeper.py takes it from there, before she begins."""
    if u.source=='local':
        _settled.clear()
        _settled.update({r:sha(v) for r,v in u.files.items()})
        u.state = 'put'
        waiting.pop(u.id,None)
        _note(u,'next',u.reason)
        return 'These files are on the disk already. They count from the next start of Maya. '+u.reason
    to = NEXT/u.id
    shutil.rmtree(to,ignore_errors=True)
    for rel,raw in u.files.items():
        p = to/'files'/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(raw)
    _write(to/'update.json',dict(id=u.id,title=u.title,why=u.why,by=u.by,commit=u.commit,source=u.source,files={r:sha(v) for r,v in u.files.items()},at=time.time()))
    u.state = 'put'
    waiting.pop(u.id,None)
    _note(u,'next',u.reason)
    say('This update needs a start of Maya. It waits for the next one.','wait')
    return 'It waits for the next start of Maya. Until then nothing changes. '+u.reason
async def undo(point=''):
    """Back to how it was before the last update, or before this one and all after it."""
    global last
    async with _one:
        rows = [r for r in history() if r['state']=='done' and r.get('point') and (POINTS/r['point']/'point.json').is_file()]
        rows = [r for r in rows if not any(h['state']=='back' and h.get('point')==r['point'] for h in history())]
        if not rows:
            return 'There is nothing to take back.'
        row = next((r for r in rows if r['point']==point),None) if point else rows[-1]
        if row is not rows[-1]:
            return 'Take the newer ones back first, one after the other.'
        place = POINTS/row['point']
        card,old = _read(place/'point.json',{}),await asyncio.to_thread(_old,place)
        moved = [rel for rel,mark in card['after'].items() if (ROOT/rel).is_file() and sha((ROOT/rel).read_bytes())!=mark]
        if moved:
            return f'{moved[0]} was changed again since then, so I do not touch it.'
        for _ in range(600):
            if not busy():
                break
            await asyncio.sleep(.1)
        back = Update(row['id'],row['title'],source='back',files={r:v for r,v in old.items() if v is not None})
        try:
            _write(JOURNAL,dict(point=place.name,id=row['id'],to='after'))
            if last and last[3]==place:
                await asyncio.to_thread(put,old)
                last[1].undo()                   # the exact way back
                patch = None
            else:
                patch = await asyncio.to_thread(make,back)
                await asyncio.to_thread(put,old)
                patch.apply()
        except live_patch.Refused as exc:
            JOURNAL.unlink(missing_ok=True)
            back.reason = str(exc)
            return await asyncio.to_thread(later,Update(row['id']+'-back','Back: '+row['title'],files=back.files))
        except Exception as exc:
            JOURNAL.unlink(missing_ok=True)
            return f'That did not work: {type(exc).__name__}. She goes on as she is, and the old files are in {place.name}.'
        JOURNAL.unlink(missing_ok=True)
        for rel,raw in old.items():
            if raw is None:
                base.pop(rel,None)
            elif rel in base:
                base[rel] = zlib.compress(raw,3)
        last = None
        _note(back,'back','',point=row['point'])
        pages(old)
        text = f'"{row["title"]}" is taken back. Maya is still running.'
        say(text)
        return text

# ---- faults after an update ----

_faults = []
def problem(exc):
    """stage.problem tells every fault. Three in the files of a new update within three minutes, and it goes back by itself."""
    if not last or time.time()-last[2]>WATCH or exc is None:
        return False
    names = {f.rsplit('/',1)[-1] for f in last[0].files}
    rows = traceback.extract_tb(getattr(exc,'__traceback__',None))
    if rows and os.path.basename(rows[-1].filename) in names and not isinstance(exc,(asyncio.CancelledError,asyncio.TimeoutError,OSError)):
        _faults.append(type(exc).__name__)
        if len(_faults)==3 and settings()['back']:
            try:
                asyncio.get_running_loop().create_task(_take_back())
                return True
            except RuntimeError:
                pass
    return False
async def _take_back():
    say('The update makes faults, so I take it back.','bad')
    return await undo()

# ---- GitHub ----

GIT = HOME/'github.git'
def _git(*args,limit=120):
    env = dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never')
    return subprocess.run(['git',*args],capture_output=True,timeout=limit,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
def blob(raw):
    return hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()
def github():
    """Fetches the branch that Robin allowed into a copy of its own, and makes an update of what is new. Returns a sentence."""
    now = settings()
    branch,url = now['branch'],f'https://github.com/{now["repo"]}.git'
    if not shutil.which('git'):
        return 'Git is not installed on this PC, so I can not look at GitHub. Updates from the folder still work.'
    try:
        if not (GIT/'HEAD').is_file():
            HOME.mkdir(parents=True,exist_ok=True)
            _git('init','--bare','-q',str(GIT))
        got = _git('--git-dir',str(GIT),'fetch','-q','--depth','60','--no-tags',url,f'+refs/heads/{branch}:refs/heads/{branch}')
        if got.returncode:
            return 'GitHub did not answer, or this branch is not there.'
        commit = _git('--git-dir',str(GIT),'rev-parse',branch).stdout.decode().strip()
        mine = _read(BUILD,{}).get('commit','')
        if commit==mine:
            return 'You have the newest version of '+branch+'.'
        def tree(at):
            out = _git('--git-dir',str(GIT),'ls-tree','-r','-z',at)
            return {r.split('\t',1)[1]:r.split()[2] for r in out.stdout.decode('utf-8','replace').split('\0') if r} if not out.returncode else {}
        new,old = tree(commit),tree(mine) if mine else {}
        files,own = {},[]
        for rel,mark in new.items():
            if not rel_ok(rel):
                continue
            here = ROOT/rel
            raw = here.read_bytes() if here.is_file() else None
            have = blob(raw) if raw is not None else None
            if have==mark:
                continue
            if raw is not None and rel in old and have!=old[rel]:
                own.append(rel)                  # changed on this PC since it was installed
            if rel in old and old[rel]==mark:
                continue                         # not new there either, so the change is Robin's
            files[rel] = mark
        if not files:
            return 'Nothing in it is new for this PC.'
        clash = [r for r in own if r in files]
        if clash:
            return f'{clash[0]} was changed here and there. I do not write over your change.'
        id = f'github-{commit[:10]}'
        to = INBOX/id
        shutil.rmtree(to,ignore_errors=True)
        marks,before = {},{}
        for rel in files:
            raw = _git('--git-dir',str(GIT),'show',f'{commit}:{rel}').stdout
            p = to/'files'/rel
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(raw)
            marks[rel] = sha(raw)
            before[rel] = sha((ROOT/rel).read_bytes()) if (ROOT/rel).is_file() else None
        word = _git('--git-dir',str(GIT),'log','-1','--format=%s',commit).stdout.decode('utf-8','replace').strip()
        _write(to/'update.json',dict(title=word[:90],why=f'From {branch} on GitHub.',by='GitHub',commit=commit,source='github',files=marks,base=before))
        scan(False)
        return f'There is an update on GitHub: {word[:90]}. {len(files)} file{"" if len(files)==1 else "s"}.'
    except (OSError,subprocess.TimeoutExpired) as exc:
        return f'Looking at GitHub did not work: {type(exc).__name__}.'

# ---- going on by itself ----

again = None                     # 'now' or 'stream': Maya shall start again
quiet_since = None
async def turn(step=0):
    """Every few seconds. What the switches allow, and nothing else."""
    global quiet_since
    now = settings()
    import stage
    live = stage.live()
    free = not live and not busy() and not stage.showing()
    quiet_since = (quiet_since or time.monotonic()) if free else None
    calm = quiet_since is not None and time.monotonic()-quiet_since>20
    if again=='stream' and calm and time.monotonic()-quiet_since>60:
        leave()
        return
    if now['detect']:
        before = set(waiting)
        await asyncio.to_thread(scan,now['local'])
        for id in set(waiting)-before:
            say(f'Update available: {len(waiting[id].files)} file{"" if len(waiting[id].files)==1 else "s"} changed.','new')
    if now['github'] and step%240==0:
        text = await asyncio.to_thread(github)
        if text.startswith('There is'):
            say(text,'new')
    for u in list(waiting.values()):
        if u.state=='found' and now['check'] and not _one.locked():
            await asyncio.to_thread(judge,u)
        if u.state=='ready' and now['apply'] and not any(f in CARE for f in u.files) and not _one.locked() and not stage.hushed():
            if u.level==4 and (not now['parts'] or now['defer'] and live) or now['mode']=='idle' and not calm:
                continue
            await apply(u.id)
_job = None
async def _run():
    step = 0
    while True:
        try:
            await turn(step)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            _own(exc)
        step += 1
        await asyncio.sleep(5)
def _own(exc):
    import activity
    activity.event('live update',type(exc).__name__)
def start():
    """With every page that connects. It begins once."""
    global _job
    if _job is None or _job.done():
        live_patch.loop = asyncio.get_running_loop()
        _job = live_patch.loop.create_task(_run())
def begin():
    """Right after her files are loaded."""
    threading.Thread(target=remember,daemon=True,name='live-files').start() if not base else None
    HOME.mkdir(parents=True,exist_ok=True)

# ---- starting again, only when Robin says so ----

AGAIN = 75                       # the word between main.py and keeper.py
def can_again():
    return os.environ.get('MAYA_KEEPER')=='1'
def leave():
    """Ends her like closing the window does, in good order. keeper.py starts her again."""
    global again
    again = 'now'
    from aiohttp import web
    def go():
        raise web.GracefulExit()
    asyncio.get_running_loop().call_later(.6,go)
def code():
    return AGAIN if again=='now' else 0
