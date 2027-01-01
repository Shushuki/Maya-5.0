"""What was said, and when. For "what did we talk about today", "what did I tell you about ..." and "forget today", also after a restart.

Two places on this PC, both encrypted for this Windows user, and nothing else:
- conversations (journal.py): each sentence of Robin with her answer, as before.
- talks (here): what Robin and Maya said in a show or a practice that is kept, when a practice was, and a short digest of older days.

Three spaces that never mix. private: at home. practice: thrown away, unless Robin says "remember practice sessions" or "keep this from practice".
public: a real stream was on. While viewers can hear her, only public rows are read.
What viewers write is not kept here. Health, passwords and similar are never kept by themselves. This file only keeps and finds. It says nothing and starts nothing.
"""
import atexit
import json
import re
import sqlite3
import threading
import time
from datetime import datetime,timedelta
import activity
import journal
import practice
from Brain import memory as _brain

PRIVATE,PRACTICE,PUBLIC = 'private','practice','public'
on = False                       # only the real program opens it (main.py). A test that forgets to use its own database reads and writes nothing
LIMIT = 6000                     # rows in talks
LATER = 3                        # seconds before a line is written, so that a line that is taken back at once never gets there
AFTER = 3600                     # seconds in which "keep this from practice" still works when it is over
KEEP = 'keep_practice'           # the setting

HEALTH = re.compile(r"\b(?:sei[sz]ures?|epilep\w*|convuls\w*|suicid\w*|self[- ]harm\w*|diagnosed|diagnosis|medications?|meds|antidepress\w*|insulin|chemo\w*|miscarriage|pregnan\w+|abortion|overdos\w*|psychiatr\w*|(?:my|her|his|their) (?:doctor|therapist|symptoms?|illness|disease|blood (?:test|pressure|sugar)))\b",re.I)
def sensitive(text):
    """Never kept by itself."""
    return bool(HEALTH.search(text) or journal.sensitive.search(text))

# ---- where are we? ----

def on_air():
    """Can strangers hear her at this moment? What is not known counts as yes."""
    import stage
    show = stage.showing()
    if show in ('twitch','youtube','tiktok'):        # TikTok LIVE Studio streams without OBS, so OBS can't tell
        return True
    studio = stage.find('obs_tools')
    return bool(studio and studio.on_air())
def where():
    import stage
    return PRACTICE if practice.now else PUBLIC if on_air() else PRIVATE
def at_home():
    """Nobody but Robin hears her, although a show may run: practice without viewers, or co-hosting while OBS does not stream."""
    return not on_air() and not (practice.now and practice.now.viewers)
def readable():
    """The spaces that may be read now."""
    if on_air():
        return {PUBLIC}
    if practice.now and practice.now.viewers:
        return {PRACTICE,PUBLIC}
    import discreet
    return {PRIVATE,PRACTICE,PUBLIC} if discreet.alone() else {PUBLIC}        # a co-host before the stream, or OBS records: strangers may hear it later

def show():
    """The number of the show that runs, 0 without one."""
    return _show['id'] if _show else 0

def keeps_practice():
    return bool(activity.preferences().get(KEEP,False))
def keep_practice(on):
    activity.save(KEEP,on)
def kept():
    """Is what is said now written down? Only a practice can say no."""
    p = practice.now
    return not p or bool(getattr(p,'keep',False)) or keeps_practice()

# ---- what kind of sentence ----

_FICTION = re.compile(r"\b(?:imagine|pretend|let'?s (?:invent|say|play)|once upon a time|in (?:our|this|the) (?:story|adventure|game)|make up a story|tell me a story|our (?:ship|spaceship|submarine|airship) is called)\b",re.I)
_BACK = re.compile(r"\b(?:end (?:the|our) story|stop pretending|back to reality|the end)\b",re.I)
_FIX = re.compile(r"^(?:(?:no|nope|wrong|actually|sorry|well|but)[,.! ]+)*(?:that'?s (?:wrong|not (?:right|true|what))|i (?:said|meant|never said|didn'?t say)|it (?:was|is) (?:actually|not)|not \w+, (?:but )?)",re.I)
_IF = re.compile(r"^(?:\W*(?:and|but|so|well|ok(?:ay)?)\b)?\W*(?:what if|if (?:i|we|you)|suppose|let'?s assume|would you)\b|\bhypothetically\b",re.I)
_GUESS = re.compile(r"\b(?:maybe|probably|i (?:think|guess|suppose|assume)|might be|not sure)\b",re.I)
_LAUGH = re.compile(r"\b(?:(?:ha|he){2,}h?|l+o+l+|lmao|rofl)\b|[\U0001F602\U0001F923]",re.I)
# Asking whether she remembers something says nothing about whether it was ever there
ASKED = re.compile(r"^\W*(?:(?:hey|hi|ok(?:ay)?|so|and|but|well|maya|now|yes|no|wait)\W+)*(?:(?:(?:do|did|can|don'?t|didn'?t) you )?(?:still |even |also )*(?:remember|recall)\b(?! (?:to|that|this|it)\b(?! (?:time|day|we|i)\b))|(?:have|did) (?:i|we) (?:ever |already |also )*(?:tell|told|talk|talked|mention|mentioned|say|said)\b|(?:what|when|where) (?:do|did) you (?:remember|recall|know) (?:about|of|from))",re.I)
def kind(who,text,story=False):
    """told, question, correction, guess, hypothetical or fiction for Robin. own or fiction for Maya."""
    if who=='Robin' and ASKED.search(text) and not re.match(r'\W*remember\W+(?:that )?(?:i|my|our|we)\b',text,re.I):
        return 'question'
    if story or _FICTION.search(text):
        return 'fiction'
    if who=='Maya':
        return 'own'
    if _FIX.search(text):
        return 'correction'
    if _IF.search(text):
        return 'hypothetical'
    if text.rstrip().endswith('?'):
        return 'question'
    return 'guess' if _GUESS.search(text) else 'told'

# ---- writing ----

_lock = threading.RLock()
_new = []                        # rows of a show that are not on the disk yet
_show = None                     # dict(id, space, since, story, rows): the show that runs, also when it is not kept
last_practice = None             # the rows of the last practice, for "keep this from practice". In memory only
_timer = None

def _table():
    activity.query('CREATE TABLE IF NOT EXISTS talks(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')
def _write(rows):
    if not rows:
        return
    _table()
    for r in rows:
        r['id'] = _insert({k:v for k,v in r.items() if k!='id'})
    activity.query('DELETE FROM talks WHERE id NOT IN (SELECT id FROM talks ORDER BY id DESC LIMIT ?)',LIMIT)
def _insert(payload):
    blob = journal.protect(json.dumps(payload,ensure_ascii=False).encode('utf8'),True)
    activity.query('INSERT INTO talks(payload) VALUES (?)',blob)
    return activity.query('SELECT max(id) FROM talks')[0][0]

def _iso(at):
    return datetime.fromtimestamp(at).astimezone().isoformat(timespec='seconds')

def begin():
    """A show begins."""
    global _show
    end()
    with _lock:
        _show = dict(id=int(time.time()),since=time.time(),story=False,rows=[],space=PRACTICE if practice.now else '')
def heard(who,text,at=0.):
    """A line in a show, from conversation.py. at: monotonic."""
    global _timer
    if not on or who not in ('Robin','Maya') or not text:
        return
    if not _show:
        begin()
    if sensitive(text):
        return
    with _lock:
        s = _show
        if who=='Robin':
            s['story'] = not _BACK.search(text) and (s['story'] or bool(_FICTION.search(text)))
        now = time.time()-(time.monotonic()-at if at else 0)
        row = dict(at=_iso(now),who=who,text=text[:400],kind=kind(who,text,s['story']),space=where(),show=s['id'])
        if who=='Robin' and _LAUGH.search(text) and s['rows'] and s['rows'][-1]['who']=='Maya':
            s['rows'][-1]['joke'] = True
        s['rows'].append(row)
        del s['rows'][:-2000]
        if _allowed(row):
            _new.append(row)
            if not _timer:
                _timer = threading.Timer(LATER,flush)
                _timer.daemon = True
                _timer.start()
_before = False
def telling(on_):
    """She tells a story of her own now, so what she says is no fact."""
    global _before
    if _show:
        if on_:
            _before = _show['story']
        _show['story'] = True if on_ else _before
def _allowed(row):
    """The switch in the page for saving conversations counts here too."""
    try:
        return activity.preferences().get('transcripts',True) and (row['space']!=PRACTICE or kept())
    except sqlite3.Error:
        return False
def longer(text):
    """Her last line went on, so the row gets the whole of it."""
    with _lock:
        if _show and _show['rows'] and _show['rows'][-1]['who']=='Maya' and not sensitive(text):
            row = _show['rows'][-1]
            row['text'] = text[:400]
            if row.get('id'):
                _replace(row)
def _replace(row):
    activity.query('UPDATE talks SET payload=? WHERE id=?',journal.protect(json.dumps({k:v for k,v in row.items() if k!='id'},ensure_ascii=False).encode('utf8'),True),row['id'])
def flush():
    global _timer
    with _lock:
        _timer = None
        rows,_new[:] = list(_new),[]
        try:
            _write(rows)
        except (OSError,sqlite3.Error):
            activity.event('memory','could not write the talk')
def gone(who,text=''):
    """Taken back or removed. Then it was never said."""
    with _lock:
        if not _show:
            return
        off = [r for r in _show['rows'] if r['who'].lower()==who.lower() and (not text or r['text']==text[:400])]
        for r in off:
            _show['rows'].remove(r)
            if r in _new:
                _new.remove(r)
            if r.get('id'):
                activity.query('DELETE FROM talks WHERE id=?',r['id'])
def end():
    """The show is over."""
    global _show,last_practice
    with _lock:
        s,_show = _show,None
        if not s:
            return
        flush()
        if on and s['space']==PRACTICE and s['rows']:
            was = bool(s['rows'][0].get('id'))
            last_practice = dict(rows=s['rows'],until=time.time()+AFTER,kept=was,id=s['id'])
            try:
                if activity.preferences().get('transcripts',True):         # only the times, so that she can say why she knows nothing about it
                    _table()
                    _insert(dict(at=_iso(s['since']),until=_iso(time.time()),who='',text='',kind='session',space=PRACTICE,show=s['id'],kept=was,lines=len(s['rows'])))
            except (OSError,sqlite3.Error):
                pass
atexit.register(flush)

def keep_now():
    """"Keep this from practice". (how many lines are on the disk now, from, until), or None when there is nothing."""
    with _lock:
        if practice.now and _show:
            practice.now.keep = True
            rows,s = _show['rows'],None
        elif last_practice and time.time()<last_practice['until']:
            rows,s = last_practice['rows'],last_practice
        else:
            return None
        if not rows:
            return None
        flush()
        _write([r for r in rows if not r.get('id')])
        if s:
            s['kept'] = True
            for key,p in _raw():
                if p.get('kind')=='session' and p.get('show')==s['id']:
                    p['kept'] = True
                    _replace(dict(p,id=key))
        there = {key for key,_ in _raw()}
        return len([r for r in rows if r.get('id') in there]),rows[0]['at'],rows[-1]['at']

# ---- reading ----

class Row:
    """One thing that was said. at: a datetime of this PC."""
    __slots__ = 'at','who','text','kind','space','show','source','key','joke','unmarked'
    def __init__(self,at,who,text,kind,space,show=0,source='',key=None,joke=False,unmarked=False):
        self.unmarked = unmarked        # an old row that does not say where it was said. With others there it counts as private, whatever it looks like
        self.at,self.who,self.text,self.kind,self.space,self.show,self.source,self.key,self.joke = at,who,text,kind,space,show,source,key,joke

def _raw():
    _table()
    out = []
    for key,blob in activity.query('SELECT id,payload FROM talks ORDER BY id'):
        try:
            out.append((key,json.loads(journal.protect(blob,False))))
        except (OSError,ValueError,TypeError):
            continue
    return out

_BEGUN = re.compile(r"^\W*(?:(?:hey|ok(?:ay)?|maya|please|now)\W+)*(?:start|begin|open|turn on|switch on|enter)(?: the| a)? practi[cs]e\b",re.I)
_ENDED = re.compile(r"^\W*(?:(?:hey|ok(?:ay)?|maya|please|now)\W+)*(?:(?:stop|end|quit|close|leave|exit|turn off)(?: the)? practi[cs]e\b|(?:start|begin|go)(?: the)? (?:co-?host\w*|stream\w*|live)\b)",re.I)
_seen = None,[]                  # what the tables looked like, and the rows
def _all():
    """Everything that is kept, the oldest first."""
    global _seen
    journal.init()
    _table()
    flush()
    mark = str(activity.DB),_show and len(_show['rows']),tuple(activity.query('SELECT count(*),max(id),sum(length(payload)) FROM conversations')[0]),tuple(activity.query('SELECT count(*),max(id),sum(length(payload)) FROM talks')[0])
    if _seen[0]==mark:
        return _seen[1]
    rows,story = [],False
    shows = {(r['show'],r['text'][:200]) for r in (_show['rows'] if _show else ())}
    for key,p in _raw():
        if p.get('kind') in ('session','digest'):
            rows.append((p,key))
            continue
        shows.add((p.get('show'),p['text'][:200]))
        rows.append(Row(datetime.fromisoformat(p['at']),p['who'],p['text'],p.get('kind','told'),p.get('space',PRIVATE),p.get('show',0),p.get('source',''),('talks',key),p.get('joke',False),not p.get('space')))
    before,rehearsal = None,None
    for key,p in journal.everything():
        text = p.get('command') or ''
        # Rows from before 3.1 do not say where they were said. Between "start practice" and its end it was practice
        said_at = datetime.fromisoformat(p['stamp'])
        if rehearsal and (_ENDED.search(text) or (said_at-rehearsal).total_seconds()>=GAP):
            rehearsal = None
        elif _BEGUN.search(text) or rehearsal:
            rehearsal = said_at
        space = p.get('space') or (PRACTICE if rehearsal else PRIVATE)
        if text.startswith('[') or sensitive(text):
            continue
        if p.get('show') and any((p['show'],' '.join(t.split())[:200]) in shows for t in (text,p.get('reply') or '-')):
            continue             # what was said in a show stands in talks already
        at = datetime.fromisoformat(p['stamp'])
        story = not _BACK.search(text) and (story and before and (at-before).total_seconds()<1200 or bool(_FICTION.search(text)))
        before = at
        trace = ' '.join(p.get('trace') or ())
        order = ' · direct' in trace or ' · completed' in trace
        rows.append(Row(at,'Robin',text,'command' if order and not story else kind('Robin',text,story),space,0,'',('conversations',key),unmarked=not p.get('space')))
        reply = p.get('reply') or ''
        if reply and not reply.startswith('[') and not order and not sensitive(reply):
            rows.append(Row(at+timedelta(milliseconds=p.get('ms') or 0),'Maya',reply,kind('Maya',reply,story),space,0,'',('conversations',key),unmarked=not p.get('space')))
    _seen = mark,rows
    return rows

def rows(since=None,until=None,spaces=None,sessions=False):
    """What was said in this time, in order, from the spaces that may be read now."""
    import memory
    if not memory.on or not on:
        return []
    allowed = readable() if spaces is None else set(spaces)&readable()
    if sessions:
        return [p for p,_ in (r for r in _all() if isinstance(r,tuple)) if p['kind']=='session' and _within(datetime.fromisoformat(p['at']),since,until)]
    with _lock:                  # the show that runs now, as far as it is not on the disk
        now = [Row(datetime.fromisoformat(r['at']),r['who'],r['text'],r['kind'],r['space'],r['show'],'',None,r.get('joke',False)) for r in (_show['rows'] if _show else ()) if not r.get('id')]
    found = sorted((r for r in [*_all(),*now] if isinstance(r,Row) and r.space in allowed),key=lambda r:r.at)
    import discreet
    if not discreet.alone():     # others listen, or OBS records: what is personal does not exist now
        marks = discreet.mark(found)
        found = [r for r in found if marks[id(r)] is False and r.space!=PRIVATE and not r.unmarked]
    return [r for r in found if _within(r.at,since,until)]
def digests(since=None,until=None):
    import discreet
    import memory
    if not memory.on or not on or not discreet.alone():
        return []
    return [p for p,_ in (r for r in _all() if isinstance(r,tuple)) if p['kind']=='digest' and _within(datetime.fromisoformat(p['at']),since,until)]
def _within(at,since,until):
    return (since is None or at>=since) and (until is None or at<until)

GAP = 25*60                      # seconds without a word: then it was another talk
def blocks(found):
    """The rows as talks: a long pause, or another show, begins a new one."""
    out = []
    for r in found:
        if out and (r.at-out[-1][-1].at).total_seconds()<GAP and r.show==out[-1][-1].show:
            out[-1].append(r)
        else:
            out.append([r])
    return out

def oldest():
    found = rows()
    return found[0].at if found else None

# ---- older days, before the list of conversations runs full ----

def digest():
    """Each finished day gets one short row: when we talked, and what Robin said in the longest sentences. In their own words, no brain is asked."""
    if not on or not activity.preferences().get('transcripts',True):
        return 0
    today = datetime.now().astimezone().date()
    have = {p['at'][:10] for p,_ in (r for r in _all() if isinstance(r,tuple)) if p['kind']=='digest'}
    days = {}
    for r in _all():
        if isinstance(r,Row) and r.at.date()<today and r.at.date().isoformat() not in have and r.space!=PRACTICE:
            days.setdefault(r.at.date().isoformat(),[]).append(r)
    for day,found in days.items():
        parts = []
        for b in blocks(sorted(found,key=lambda r:r.at)):
            told = sorted({r.text[:160]:r for r in b if r.who=='Robin' and r.kind not in ('command','question') and len(r.text.split())>3}.values(),key=lambda r:-len(r.text))[:4]
            if told:
                parts.append(dict(at=b[0].at.isoformat(timespec='seconds'),told=[[r.at.isoformat(timespec='seconds'),r.text[:160],r.kind] for r in sorted(told,key=lambda r:r.at)]))
        if parts:
            _insert(dict(at=parts[0]['at'],who='',text='',kind='digest',space=PRIVATE,parts=parts[:12]))
    return len(days)

# ---- forgetting ----

def _drop(keys):
    """The rows with these keys leave the disk. Returns how many of them are really gone."""
    for table,key in keys:
        activity.query(f'DELETE FROM {"talks" if table=="talks" else "conversations"} WHERE id=?',key)
    there = {('talks',k) for k, in activity.query('SELECT id FROM talks')}|{('conversations',k) for k, in activity.query('SELECT id FROM conversations')}
    return len([k for k in keys if k not in there])
def count(since,until=None):
    return len({r.key for r in _all() if isinstance(r,Row) and _within(r.at,since,until)})
def forget(since,until=None):
    """Everything that was said in this time, in every space, with the digest of a day that lies in it."""
    global last_practice
    if not on:
        return 0
    _brain.forget(since,until)
    with _lock:
        flush()
        keys = {r.key for r in _all() if isinstance(r,Row) and _within(r.at,since,until)}
        extra = {('talks',key) for p,key in (r for r in _all() if isinstance(r,tuple)) if _within(datetime.fromisoformat(p['at']),since,until)}
        journal_rows = {('conversations',key) for key,p in journal.everything() if _within(datetime.fromisoformat(p['stamp']),since,until)}
        gone_ = _drop(keys|journal_rows)
        _drop(extra)
        if _show:
            _show['rows'].clear()
        last_practice = None
        import recollect
        recollect.clear()
        return gone_
def last_exchange(within=1800):
    """The keys and the start of what was said last, for "forget that"."""
    found = [r for r in rows() if r.who=='Robin']
    if not found or (datetime.now().astimezone()-found[-1].at).total_seconds()>within:
        return None
    return found[-1]
def with_words(text):
    """The rows in which all of these words stand."""
    import discreet
    import memory
    want = memory.words(text)
    return [r for r in _all() if discreet.alone() and on and want and isinstance(r,Row) and want<=memory.words(r.text)]
def clear():
    """Everything that is kept here. The list of conversations belongs to journal.py."""
    global last_practice
    _brain.clear()
    with _lock:
        _new.clear()
        _table()
        activity.query('DELETE FROM talks')
        if _show:
            _show['rows'].clear()
        last_practice = None
def forget_words(text,least=2):
    """The sentences that told exactly this. Otherwise a fact that was forgotten comes back from the talk in which it was said."""
    import memory
    want = memory.words(text)
    if not on or len(want)<least:
        return 0
    _brain.forget_words(want)
    with _lock:
        keys = {r.key for r in _all() if isinstance(r,Row) and want<=memory.words(r.text)}
        if _show:
            _show['rows'][:] = [r for r in _show['rows'] if not want<=memory.words(r['text'])]
        import recollect
        recollect.drop_words(want)
        return _drop(keys)
