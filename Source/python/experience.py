"""The private record of one show: what came in, what she said, how long it took and how people reacted. review.py reads it when the show is over.

- Only public chat and her own lines. What Robin says stands in here as "Robin spoke", without a word of it. Nothing of a private talk, the health log or the PC.
- No names. A viewer is a mark that is made from the number of the account, and only this PC can make the same mark again. Other names in a text become "somebody".
- What is sad, private, a link or a slur is not written down at all, only that a message came.
- Encrypted for this Windows user, in Data/learning/shows. It is deleted after KEEP days, or at once when a viewer says "forget me".
- Practice is marked as practice and never mixed with real viewers.
Writing down must never disturb a show, so every door in here swallows its own errors.
"""
import functools
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from Brain import growth

KINDS = ('cohost','twitch','youtube','tiktok','practice')
MOST = 6000                      # rows of one show
SAVE = 60                        # seconds between two saves
now = None                       # the show that is being written down
_lock = threading.RLock()

def quietly(f):
    @functools.wraps(f)
    def go(*a,**k):
        try:
            return f(*a,**k)
        except Exception as exc:
            try:
                import activity
                activity.event('learning',f'{f.__name__} / {type(exc).__name__}')
            except Exception:
                pass
    return go

def keep_days():
    import activity
    try:
        return max(1,min(365,int(dict(activity.query('SELECT key,val FROM prefs WHERE key=?','learning_days')).get('learning_days',30))))
    except Exception:
        return 30
def recording():
    import activity
    try:
        return bool(activity.preferences().get('learning_record',True))
    except Exception:
        return True

def shows():
    return growth.folder()/'shows'
def _salt():
    path = growth.folder()/'salt.key'
    try:
        return bytes.fromhex(path.read_text('ascii').strip())
    except (OSError,ValueError):
        new = secrets.token_bytes(32)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(new.hex(),'ascii')
        return new
def mark(platform,uid):
    """The same person gets the same mark, on one platform only. Without an account number there is no mark, because names can be the same."""
    uid = str(uid or '')
    if uid in ('','tt:'):
        return ''
    return hmac.new(_salt(),f'{platform}:{uid}'.encode(),hashlib.sha256).hexdigest()[:16]

# ---- what may be written down ----

NUMBER = re.compile(r'(?:\+?\d[\d .-]{6,}\d)')
HANDLE = re.compile(r'@[\w.]{2,}')
def fit(text):
    """The words of a viewer without anything that points to a person, or '' when they are not for a file."""
    import character
    import journal
    import stage
    from Brain import memory
    text = ' '.join(str(text or '').split())[:300]
    if not text or stage.bad(text) or character.hard(text) or character.sad(text) or journal.sensitive.search(text) or stage.LINK.search(text):
        return ''
    text = NUMBER.sub('a number',HANDLE.sub('somebody',journal.clean(text)))
    return text
def nameless(text,names):
    """Her own line, or theirs, without the names of the people in this show."""
    import stars
    return stars.bare(text,[n for n in names if n and len(n)>2]) if text else ''

# ---- while the show runs ----

@quietly
def begin(name,real=True):
    """A show starts. A second Host in the same show goes on with the same record."""
    global now
    import practice
    if name not in KINDS or not recording():
        return
    with _lock:
        if now and now['name']==name:
            return
        if now:
            end('changed')
        pretend = practice.now is not None or not real
        if practice.now and not practice.now.viewers:
            return               # a talk at home with Robin is private
        now = dict(id=time.strftime('%Y-%m-%d-%H%M%S'),name=name,practice=pretend,at=time.time(),began=time.monotonic(),brain=_brain(),preset=_preset(),learned=growth.state()['version'],over='',rows=[],people={},names=set(),forgot=set(),ids={},saved=time.monotonic(),dirty=False,why='')
def _brain():
    import stage
    try:
        return stage.model()[0]
    except Exception:
        return ''
def _preset():
    from Brain import personality
    return personality.preset()

def _row(kind,**more):
    if not now or len(now['rows'])>=MOST:
        return None
    row = dict(n=len(now['rows']),t=round(time.monotonic()-now['began'],1),kind=kind,**{k:v for k,v in more.items() if v not in ('',None,[])})
    now['rows'].append(row)
    now['dirty'] = True
    if time.monotonic()-now['saved']>SAVE:
        save()
    return row
def who(event):
    """The mark of this person, and for somebody without an account number a mark for this show only."""
    from twitch_chat import Event
    uid,name = getattr(event,'uid',''),getattr(event,'user','')
    made = mark(now['name'],uid)
    if not made:
        made = now['people'].setdefault(name.casefold(),f'guest{len(now["people"])+1}')
    if name:
        now['names'].add(name)
    return made

@quietly
def came(event):
    """A message or a gift arrived, before anybody decides about it."""
    if not now or event.kind not in ('chat','gift','present','sub','raid','bits','follow'):
        return
    with _lock:
        if getattr(event,'owner',False):
            return _row('robin')
        person = who(event)
        if person in now['forgot'] or event.user.lower() in now['forgot']:
            return
        if event.kind!='chat':
            return _row('gift',who=person,what=event.kind)
        import humour_words
        text = fit(event.text)
        row = _row('chat',who=person,text=nameless(text,now['names']),hidden=not text or None,sign=humour_words.sign(event.text) or None,direct=humour_words.direct(event.text) or None)
        if row and event.id:
            now['ids'][event.id] = row['n']
            if len(now['ids'])>2000:
                del now['ids'][next(iter(now['ids']))]

@quietly
def robin():
    """Robin said something to her on the show. Only that it happened."""
    if now and not (now['rows'] and now['rows'][-1]['kind']=='robin'):
        with _lock:
            _row('robin')

@quietly
def said(line,end,to='chat',event=None,way='',mood='',ready=0.,done=0.,own=False):
    """She wanted to say this. end: said, late, stopped, filtered or nothing. ready and done: when the line was there and when it was over, in the clock of time.monotonic."""
    if not now:
        return
    with _lock:
        person,question,text = '',None,''
        if event is not None and event.kind!='task' and not event.owner:
            person = who(event)
            if person in now['forgot'] or event.user.lower() in now['forgot']:
                return
            question = now['ids'].get(event.id)
            text = nameless(fit(event.text),now['names'])
            if question is not None and end=='said':
                now['rows'][question]['answered'] = True
            for other in getattr(event,'also',()):
                seen = now['people'].get(other.casefold())
                for r in reversed(now['rows'][-60:]):
                    if r['kind']=='chat' and seen and r['who']==seen:
                        r['answered'] = True
                        break
        if to=='Robin' or event is not None and event.owner:
            import chronicle
            person = 'Robin'
            if now['practice']:
                return
            line = line if chronicle.on_air() else ''        # the co-host also runs when nobody can hear it, and then it is a private talk
        _row('line' if end=='said' else 'fail',line=nameless(line,now['names']) if end=='said' and line else '',end='' if end=='said' else end,to=person,about=text,re=question,way=way,mood=mood,own=own or None,
            wait=round(max(0.,ready-event.at),1) if event is not None and ready else None,talk=round(done-ready,1) if done and ready else None,words=len(line.split()) if line else None)

@quietly
def happened(what,seconds=0):
    """Something technical, in the fixed words of the program: 'chat lost', 'voice / TimeoutError', 'pause'."""
    if now:
        with _lock:
            what = re.sub(r'[^\w /.:-]','',str(what))[:60]
            last = now['rows'][-1] if now['rows'] else {}
            if not (last.get('kind')=='note' and last.get('what')==what):
                _row('note',what=what,seconds=seconds or None)

# ---- the end ----

def _write(path,data):
    import journal
    path.parent.mkdir(parents=True,exist_ok=True)
    new = path.with_suffix('.new')
    new.write_bytes(journal.protect(json.dumps(data,ensure_ascii=False).encode(),True))
    new.replace(path)
def load(path):
    import journal
    return json.loads(journal.protect(path.read_bytes(),False))
def _out(row):
    return {k:row[k] for k in ('id','name','practice','at','brain','preset','learned','over','rows','why')}|dict(seconds=round(time.monotonic()-row['began']))
@quietly
def save():
    if now and now['dirty']:
        _write(shows()/f'{now["id"]}.bin',_out(now))
        now['saved'],now['dirty'] = time.monotonic(),False
@quietly
def because(why):
    """Why the show is going to end: 'ended' (the platform said so), 'stopped' (Robin), 'emergency', 'lost'. The first reason counts."""
    if now and not now['why']:
        now['why'] = why
last = None                      # dict(id, why, practice, lines, at) of the show that ended last, until plugins/maya_learning.py takes it
@quietly
def end(why=''):
    """The show is over. One with fewer than three lines was only a try, and its file goes."""
    global now,last
    with _lock:
        if not now:
            return
        row,now_ = now,None
        lines = sum(r['kind']=='line' for r in row['rows'])
        row['over'],row['dirty'] = row['why'] or why or 'over',True
        path = shows()/f'{row["id"]}.bin'
        if lines<3:
            path.unlink(missing_ok=True)
        else:
            _write(path,_out(row))
            last = dict(id=row['id'],why=row['over'],practice=row['practice'],name=row['name'],lines=lines,at=time.time())
        now = None

def rows():
    """The shows that are kept, the newest first: (path, when it was written)."""
    try:
        return sorted(((p,p.stat().st_mtime) for p in shows().glob('*.bin')),key=lambda x:-x[1])
    except OSError:
        return []
@quietly
def tidy():
    """What is too old goes. A show that Maya never finished, because she was closed in the middle of it, is marked as such."""
    limit = time.time()-keep_days()*86400
    for path,at in rows():
        if at<limit:
            path.unlink(missing_ok=True)
        elif not (now and path.stem==now['id']):
            try:
                show = load(path)
            except (OSError,ValueError):
                continue
            if not show.get('over'):
                _write(path,dict(show,over='closed'))
                os.utime(path,(at,at))

def forget(platforms,uid,name=''):
    """Everything of this person: rows, answers to them, and what was learned from it."""
    gone = 0
    marks = {m for p in platforms if (m := mark(p,uid))}
    with _lock:
        if now:
            marks |= {m for m in (now['people'].get(name.casefold()),) if m}
            now['forgot'] |= {*marks,name.lower()}
            gone += _without(now['rows'],marks)
            now['dirty'] = True
            save()
    for path,at in rows():
        if now and path.stem==now['id']:
            continue
        try:
            show = load(path)
        except (OSError,ValueError):
            continue
        n = _without(show['rows'],{m for m in marks if not m.startswith('guest')})
        if n:
            gone += n
            _write(path,show)
            os.utime(path,(at,at))
            import stage
            if learning := stage.find('maya_self_learning'):
                learning._bare_report(path.stem,again=True)
    for m in marks:
        if not m.startswith('guest'):
            gone += growth.forget(m)
            import stage
            if learning := stage.find('maya_self_learning'):
                gone += learning._forget_pairs(m)
    wishes = growth.read(growth.folder()/'wishes.json',{})
    if any(wishes.pop(m,None) for m in marks):
        growth.write(growth.folder()/'wishes.json',wishes)
        gone += 1
    return gone
def _without(rows_,marks):
    """The numbers of the rows stay, because others point at them. Only the content goes."""
    n = 0
    for r in rows_:
        if r.get('who') in marks or r.get('to') in marks:
            keep = {k:r[k] for k in ('n','t')}
            r.clear()
            r.update(keep,kind='gone')
            n += 1
    return n

# ---- does this person like to be roasted? Only their own words decide, and it is asked again after two months ----

@quietly
def wish(event,likes):
    platform = now['name'] if now else ''
    m = mark(platform,getattr(event,'uid','')) if platform and not now['practice'] else ''
    if not m or m in now['forgot'] or event.user.lower() in now['forgot']:
        return
    path = growth.folder()/'wishes.json'
    all_ = growth.read(path,{}) or {}
    all_[m] = dict(roast=bool(likes),at=time.time())
    growth.write(path,dict(sorted(all_.items(),key=lambda x:-x[1]['at'])[:2000]))
def gentle(event):
    """Did they ask her lately to stop the insults?"""
    try:
        m = mark(now['name'],getattr(event,'uid','')) if now and not now['practice'] else ''
        row = (growth.read(growth.folder()/'wishes.json',{}) or {}).get(m) if m else None
        return bool(row and not row['roast'] and time.time()-row['at']<60*86400)
    except Exception:
        return False
