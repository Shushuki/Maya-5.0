"""What Maya learned from her own shows, and how to get back. Made on 1 January 2027.

Who she is never stands in here: persona.py and personality.STREAM stay as they are. This is a small layer on top, with hard limits:
- ways: a way of answering comes a little more or less often, 0.75 to 1.35, and never more than one STEP at a time.
- traits: a few points up or down, at most 8. Only Robin's own marks move them.
- notes: at most two reminders, chosen from NOTES below. The learning picks a name, never the words. So nothing that a viewer wrote can get into her instructions.
- examples: lines of hers that worked, with the trick behind them. She reads at most two, and may never say them again.
- banned: jokes that Robin does not want to hear again.
Every change is a new version in Data/learning/versions, with the reason. "Restore your previous personality" goes back one.
"""
import json
import re
import threading
import time
import activity

STEP,LOW,HIGH = .08,.75,1.35
MOST_TRAIT,MOST_NOTES,MOST_EXAMPLES,MOST_BANNED,MOST_VERSIONS = 8,2,120,60,60
REST = 3*3600                    # seconds before the same example may help again
NOTES = dict(
    repeats='Lately you came back to the same words and pictures. Take a new one.',
    too_long='Lately your answers were too long. Stop right after the funny part.',
    explains='Never explain your joke or why you said something.',
    missed='First answer what they really asked, in a few words. Then be funny.',
    invents='About other people, say only what they wrote themselves.',
    cold='When somebody shows a feeling, react to that feeling first.',
    wise='No wisdom about life or people. Say something that one can see or touch.',
    questions='End fewer lines with a question.',
    lonely='Never speak about an empty or quiet chat, and never ask whether somebody is there.',
    pretends='When nobody wrote, never say that somebody wrote, asked or voted.',
    jumps='Stay with what they talk about for one more turn before you change the subject.')
# the trick behind a good line -> how to do it again with other words
TRICKS = dict(
    reversal='begin as if you agreed, and turn it around at the end',
    callback='take up a small thing that they said before',
    short='answer with very few words, completely flat',
    innocence='act far too innocent about it',
    confidence='be completely sure of something silly',
    rivalry='make a friendly competition out of it',
    misreading='understand it in a surprising second way',
    consequence='follow it to one absurd result',
    exact='use one detail that is far too exact',
    drama='treat something tiny as a catastrophe',
    warmth='let it show for a moment that you like them',
    curiosity='ask about the one odd detail, and mean it')
EMPTY = dict(version=0,at=0.,why='How she was made',ways={},traits={},length=0,notes=[],examples=[],banned=[])
_lock = threading.RLock()
_state = None
trial = False                    # learn.py compares two states in a process of its own and writes nothing

def folder():
    import places
    return places.DATA/'learning'
def _path():
    return folder()/'learned.json'
def write(path,data):
    """Whole or not at all."""
    path.parent.mkdir(parents=True,exist_ok=True)
    new = path.with_name(path.name+'.new')
    new.write_text(json.dumps(data,ensure_ascii=False,indent=1),'utf-8')
    new.replace(path)
def read(path,usual=None):
    try:
        return json.loads(path.read_text('utf-8'))
    except (OSError,ValueError):
        return usual

def _num(x,low,high,usual=0.):
    return max(low,min(high,float(x))) if isinstance(x,(int,float)) and not isinstance(x,bool) and x==x else usual
def clean(raw):
    """Whatever stands in the file, this comes out inside the limits."""
    from Brain import personality
    raw = raw if isinstance(raw,dict) else {}
    dicts = lambda k:raw.get(k) if isinstance(raw.get(k),dict) else {}
    lists = lambda k:raw.get(k) if isinstance(raw.get(k),list) else []
    out = dict(EMPTY,version=int(_num(raw.get('version'),0,10**6)),at=_num(raw.get('at'),0,1e11),why=str(raw.get('why') or ('' if raw.get('version') else EMPTY['why']))[:200])
    out['ways'] = {k:round(_num(v,LOW,HIGH,1.),3) for k,v in dicts('ways').items() if k in personality.LEANS}
    out['traits'] = {k:int(_num(v,-MOST_TRAIT,MOST_TRAIT)) for k,v in dicts('traits').items() if k in personality.STREAM}
    out['length'] = int(_num(raw.get('length'),-1,1))
    out['notes'] = [n for n in dict.fromkeys(x for x in lists('notes') if isinstance(x,str)) if n in NOTES][:MOST_NOTES]
    out['examples'] = [dict(r,line=' '.join(r['line'].split())[:260],words=[str(w)[:30] for w in r.get('words') or []][:24]) for r in lists('examples') if isinstance(r,dict) and isinstance(r.get('line'),str) and r['line'].strip() and r.get('trick') in TRICKS][-MOST_EXAMPLES:]
    out['banned'] = [str(x)[:260] for x in lists('banned') if isinstance(x,str) and x.strip()][-MOST_BANNED:]
    return out
def state():
    global _state
    with _lock:
        if _state is None:
            _state = clean(read(_path(),{}))
        return _state
def put(new):
    """For a comparison: take this state, and write nothing."""
    global _state
    with _lock:
        _state = clean(new)
def reload():
    global _state
    _state = None

def on():
    """Does she use what she learned? "off" is at once how she was made, and nothing is lost."""
    if trial:
        return True
    try:
        return bool(activity.preferences().get('learning_use',True))
    except Exception:
        return True

# ---- changing it ----

def history():
    """The versions that can be restored, the newest first: dict(version, at, why, proof)."""
    rows = []
    for p in folder().glob('versions/*.json'):
        row = read(p)
        if isinstance(row,dict) and isinstance(row.get('version'),int):
            rows.append(dict(version=row['version'],at=row.get('at') or 0,why=str(row.get('why') or ''),proof=row.get('proof') or []))
    return sorted(rows,key=lambda r:-r['version'])
def _keep(row):
    write(folder()/'versions'/f'{row["version"]:05d}.json',row)
    old = sorted(folder().glob('versions/*.json'))
    for p in old[1:max(1,len(old)-MOST_VERSIONS+1)]:         # the very first one stays for ever
        p.unlink(missing_ok=True)
def apply(new,why,proof=()):
    """Take over a new state as the next version. The one before is kept. Returns the number."""
    global _state
    with _lock:
        before = state()
        if not (folder()/'versions'/f'{before["version"]:05d}.json').exists():
            _keep(before)
        number = max([before['version'],*(r['version'] for r in history())])+1
        left = gone_marks()
        new = dict(new,examples=[e for e in new.get('examples',[]) if not left&set(e.get('by') or ())])       # a job that began before somebody said "forget me"
        row = dict(clean(new),version=number,at=time.time(),why=str(why)[:200])
        _keep(dict(row,proof=[str(p)[:200] for p in proof][:12]))
        write(_path(),row)
        _state = row
        return number
def restore(version=None):
    """Go back: to this version, or to the one before. What is there now stays a version too. The number that is used again, or None."""
    now = state()['version']
    rows = history()
    if version is None:
        was = re.fullmatch(r'Back to version (\d+)',state()['why'])
        limit = int(was[1]) if was else now
        version = next((r['version'] for r in rows if r['version']<limit),None)
    old = read(folder()/'versions'/f'{version:05d}.json') if version is not None else None
    if not isinstance(old,dict):
        return None
    apply(old,f'Back to version {version}',['Robin asked for it'])
    return version

def moved(before,ways=None,traits=None):
    """A copy with these wishes, each one cut to a small step."""
    out = json.loads(json.dumps(before))
    for k,v in (ways or {}).items():
        out['ways'][k] = out['ways'].get(k,1.)+max(-STEP,min(STEP,v))
    for k,v in (traits or {}).items():
        out['traits'][k] = out['traits'].get(k,0)+max(-2,min(2,v))
    return clean(out)
def difference(a,b):
    """What changed, in words for Robin. Numbers and names only."""
    out = []
    for k in sorted({*a['ways'],*b['ways']}):
        x,y = a['ways'].get(k,1.),b['ways'].get(k,1.)
        if abs(x-y)>.005:
            out.append(f'{k}: {"more" if y>x else "less"} often ({x:.2f} to {y:.2f})')
    for k in sorted({*a['traits'],*b['traits']}):
        x,y = a['traits'].get(k,0),b['traits'].get(k,0)
        if x!=y:
            out.append(f'{k}: {x:+d} to {y:+d}')
    if a['length']!=b['length']:
        out.append('shorter answers' if b['length']<a['length'] else 'longer answers')
    out += [f'reminder on: {n}' for n in b['notes'] if n not in a['notes']]+[f'reminder off: {n}' for n in a['notes'] if n not in b['notes']]
    old,new = {r['line'] for r in a['examples']},{r['line'] for r in b['examples']}
    if new-old:
        out.append(f'{len(new-old)} new example{"s" if len(new-old)>1 else ""}')
    if old-new:
        out.append(f'{len(old-new)} example{"s" if len(old-new)>1 else ""} gone')
    if set(b['banned'])-set(a['banned']):
        out.append(f'{len(set(b["banned"])-set(a["banned"]))} joke not to be told again')
    return out

# ---- using it, in the middle of an answer. Nothing here asks a model or reads a file twice ----

def way(name):
    return state()['ways'].get(name,1.) if on() else 1.
def traits():
    return state()['traits'] if on() else {}
def notes():
    if not on():
        return []
    s = state()
    return [NOTES[n] for n in s['notes']]+(['Keep it shorter than you first wanted.'] if s['length']<0 and 'too_long' not in s['notes'] else [])

_used = {}                       # line -> when it helped last
def words(text):
    import character
    return character.subjects(text)
def examples(about,near=None,most=2,now=None):
    """Lines that worked in a moment like this one: the same subject, or near in meaning. None when nothing fits, so most answers carry none."""
    if not on() or not about:
        return []
    now = time.monotonic() if now is None else now
    want,rows = words(about),[]
    for r in state()['examples']:
        if now-_used.get(r['line'],-1e9)<REST:
            continue
        shared = len(want&set(r['words']))
        score = .3*shared if shared>1 or shared and len(want)<=5 else 0.        # one word of a long message is chance
        if near and r.get('vec'):
            import stream_memory
            close = stream_memory.nearness(near,r)
            if close>=stream_memory.EMBEDS.get(stream_memory._embeds[1],(.5,))[0]+.08:       # a little nearer than a memory has to be, because nobody asked for this
                score = max(score,close)
        if score:
            rows.append((score+.05*_num(r.get('score'),0,3),r))
    return [r for _,r in sorted(rows,key=lambda x:-x[0])[:most]]
def helped(rows,now=None):
    for r in rows:
        _used[r['line']] = time.monotonic() if now is None else now
    while len(_used)>400:
        del _used[next(iter(_used))]
def told(rows):
    """For the brain: the trick first, because that is what she should take over."""
    return 'In moments like this one these tricks of yours worked: '+' / '.join(f'{TRICKS[r["trick"]]} (you once said {json.dumps(r["line"],ensure_ascii=False)})' for r in rows)+'. Use at most one of the tricks, with completely new words. Never say these lines or their jokes again.'
def banned():
    return state()['banned'] if on() else []
def gone_marks():
    """Who asked to be forgotten in the last month. Only the marks, so that nothing of them comes back out of work that was going on."""
    return {m for m,at in (read(folder()/'gone.json',{}) or {}).items() if time.time()-at<30*86400}
def forget(mark):
    """A viewer wants to be forgotten: what was learned from a talk with them goes, in every version."""
    gone = 0
    with _lock:
        write(folder()/'gone.json',{**{m:at for m,at in (read(folder()/'gone.json',{}) or {}).items() if time.time()-at<30*86400},mark:time.time()})
        waits = read(folder()/'waiting.json')
        if isinstance(waits,dict) and isinstance(waits.get('state'),dict):
            waits['state']['examples'] = [r for r in waits['state'].get('examples',[]) if mark not in (r.get('by') or ())]
            write(folder()/'waiting.json',waits)
        for p in [_path(),*folder().glob('versions/*.json')]:
            row = read(p)
            if isinstance(row,dict) and isinstance(row.get('examples'),list):
                kept = [r for r in row['examples'] if not (isinstance(r,dict) and mark in (r.get('by') or ()))]
                if len(kept)<len(row['examples']):
                    gone += len(row['examples'])-len(kept)
                    write(p,dict(row,examples=kept))
        reload()
    return gone
