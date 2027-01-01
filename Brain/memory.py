"""What makes her the same person tomorrow: promises, questions she asked, jokes, tastes, interests, viewers, moments. One small database of its own.

What Robin tells her to remember stays in python/memory.py, and what was said stays in python/chronicle.py, as in 3.1. Here is only what those two have no place for.

Each entry knows: kind, who, where it comes from (origin), how sure it is, when it was, where it was said (space), how often it was used, and until when it counts.
The door is here and nowhere else. add() refuses, whoever asks:
- health, passwords and the like: always.
- what is personal: for everything that shapes her or that others may hear. What nobody could judge counts as personal.
- what happened in a practice, unless Robin keeps practices. Then it is marked, and it is never told as real.
While others listen, only entries that were public from the beginning come out. Encrypted for this Windows user, never sent anywhere.
"""
import json
import sqlite3
import threading
import time
import activity
import journal
import Brain

# kind: (most entries, days that one stays without being used, may it be personal?)
KINDS = dict(promise=(60,21,True),asked=(300,120,True),joke=(80,365,False),taste=(120,None,False),interest=(40,180,False),viewer=(4000,365,False),
    moment=(300,60,False),game=(300,180,False),part=(80,None,False),state=(40,None,True))
ORIGINS = ('heard','said','seen','counted','set')        # set: written by the program or by Robin in the window, nobody's words
PRIVATE,PRACTICE,PUBLIC = 'private','practice','public'
_lock = threading.RLock()
_kept = {}                       # path -> rows, so that a prompt never waits for the disk

class Refused(ValueError):
    """This may not be kept, and why."""

def file():
    return activity.DB.with_name('maya-brain.sqlite3')
def _db():
    con = sqlite3.connect(file(),timeout=5)
    con.execute('CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, payload BLOB NOT NULL)')
    return con
def _query(sql,*args):
    con = _db()
    try:
        with con:
            cur = con.execute(sql,args)
            return cur.lastrowid if sql.startswith('INSERT') else cur.fetchall()
    finally:
        con.close()
def _pack(row):
    return journal.protect(json.dumps({k:v for k,v in row.items() if k not in ('id','kind')},ensure_ascii=False).encode('utf8'),True)
def _all():
    with _lock:
        if file() not in _kept:
            rows = []
            if file().is_file():
                for key,kind,blob in _query('SELECT id,kind,payload FROM items ORDER BY id'):
                    try:
                        rows.append(dict(json.loads(journal.protect(blob,False)),id=key,kind=kind))
                    except (OSError,ValueError,TypeError):
                        continue
            _kept.clear()
            _kept[file()] = rows
        return _kept[file()]

# ---- the door ----

def _wanted(origin,space):
    """The switches of Robin: memory off, and conversations not saved."""
    if origin=='set':
        return True
    import chronicle
    import memory
    if not memory.on or space==PRACTICE and not chronicle.kept():
        return False
    try:
        return activity.preferences().get('transcripts',True) or origin in ('counted','seen')
    except sqlite3.Error:
        return False
def refuses(kind,text,origin='heard',space=None):
    """Why this may not be kept, or ''."""
    import chronicle
    import discreet
    if kind not in KINDS or origin not in ORIGINS:
        return 'unknown kind'
    if not Brain.on('memory'):
        return 'switched off'
    space = space or chronicle.where()
    if chronicle.sensitive(text):
        return 'health or secret'
    if not _wanted(origin,space):
        return 'Robin does not want this kept'
    if not KINDS[kind][2] and origin!='set' and discreet.personal(text) is not False:
        return 'personal'
    return ''
def add(kind,text,who='',origin='heard',space=None,sure=1.,until=None,**more):
    """Keep one thing. Returns its row. Refused says why not."""
    import chronicle
    import discreet
    text = ' '.join(str(text).split())[:400]
    space = space or chronicle.where()
    if why := refuses(kind,' '.join([text,*(str(v) for v in more.values() if isinstance(v,str))]),origin,space):
        raise Refused(why)
    row = dict(more,kind=kind,text=text,who=who,origin=origin,space=space,sure=round(min(1.,max(0.,sure)),2),at=time.time(),until=until,used=[],
        personal=origin!='set' and discreet.personal(text) is not False)
    with _lock:
        rows = _all()
        row['id'] = _query('INSERT INTO items(kind,payload) VALUES (?,?)',kind,_pack(row))
        rows.append(row)
        same = [r for r in rows if r['kind']==kind]
        for old in sorted(same,key=lambda r:(max([r['at'],*r['used']]),r['id']))[:max(0,len(same)-KINDS[kind][0])]:
            delete(old['id'])
    return row
def put(row):
    """An entry from a copy, as it was. It passed the door when it was made, and what can never be kept is refused here too."""
    import chronicle
    if row['kind'] not in KINDS or chronicle.sensitive(' '.join(v for v in row.values() if isinstance(v,str))):
        return None
    kept = dict(row)
    if 'personal' not in kept:
        kept['personal'] = True          # a copy without that mark stays shut while others can hear
    with _lock:
        rows = _all()
        rows.append(dict(kept,id=_query('INSERT INTO items(kind,payload) VALUES (?,?)',kept['kind'],_pack(kept))))
        return rows[-1]
def keep(kind,text,**more):
    """add(), for places where a refusal is nothing special: the row or None."""
    try:
        return add(kind,text,**more)
    except Refused:
        return None
    except (sqlite3.Error,OSError) as exc:
        activity.event('brain 4','memory / '+type(exc).__name__)
        return None

# ---- reading ----

def spaces():
    import chronicle
    return chronicle.readable()
def find(kind,who=None,everything=False):
    """The entries that may be used now. everything: for Robin's own window, and for looking after them."""
    if not everything and not Brain.on('memory'):
        return []
    now = time.time()
    with _lock:
        rows = [r for r in _all() if r['kind']==kind and (who is None or r['who'].lower()==who.lower())]
        for r in rows:
            if 'personal' not in r:
                r['personal'] = True     # missing counts as personal, so a restored copy cannot crash the door
    if everything:
        return rows
    import discreet
    seen,alone = spaces(),discreet.alone()
    return [r for r in rows if (not r['until'] or r['until']>now) and (r['origin']=='set' or r['space'] in seen) and (alone or not r['personal'])]
def one(key):
    with _lock:
        return next((r for r in _all() if r['id']==key),None)
def change(row,**new):
    """New values for an entry. New words go through the door again."""
    if 'text' in new and (why := refuses(row['kind'],new['text'],row['origin'],row['space'])):
        raise Refused(why)
    with _lock:
        if one(row['id']) is None:
            return None
        row.update(new)
        _query('UPDATE items SET payload=? WHERE id=?',_pack(row),row['id'])
        return row
def used(row):
    return change(row,used=[*row['used'],time.time()][-30:])

# ---- forgetting ----

def delete(key):
    with _lock:
        rows = _all()
        _query('DELETE FROM items WHERE id=?',int(key))
        rows[:] = [r for r in rows if r['id']!=key]
def _drop(test):
    with _lock:
        gone = [r['id'] for r in _all() if r['origin']!='set' and test(r)]
        for key in gone:
            delete(key)
    return len(gone)
def forget(since=None,until=None):
    """Everything from this time (datetimes), in every space."""
    a,b = (since.timestamp() if since else 0),(until.timestamp() if until else float('inf'))
    return _drop(lambda r:a<=r['at']<=b)
def forget_words(want):
    """What tells exactly this. want: the words, as python/memory.py cuts them."""
    import memory
    return _drop(lambda r:bool(want) and want<=memory.words(' '.join([r['text'],*(str(v) for v in r.values() if isinstance(v,str))])))
def forget_person(who):
    return _drop(lambda r:r['who'].lower()==who.lower())
def clear(kind=None):
    """All of it, or one kind. What the program set itself goes too, and begins anew."""
    with _lock:
        _all()
        if kind:
            _query('DELETE FROM items WHERE kind=?',kind)
        elif file().is_file():
            _query('DELETE FROM items')
        _kept[file()] = [r for r in _kept[file()] if kind and r['kind']!=kind]
def tidy():
    """Once at the start: what is over, and what nobody used for a long time."""
    now = time.time()
    with _lock:
        for r in list(_all()):
            days = KINDS.get(r['kind'],(0,1,True))[1]
            if r['until'] and r['until']<now-86400*3 or days and max([r['at'],*r['used']])<now-86400*days:
                delete(r['id'])

# ---- small numbers that are no memories, such as when Robin was here last ----

def state(name,new=None):
    row = next((r for r in find('state',everything=True) if r['who']==name),None)
    if new is None:
        return row['value'] if row else None
    try:
        if row:
            change(row,value=new)
        else:
            add('state','',who=name,origin='set',space=PRIVATE,value=new)
    except (Refused,sqlite3.Error,OSError):
        pass
