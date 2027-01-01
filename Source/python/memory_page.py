"""The page "Memory" of the window: look at what is kept, search it, correct it, delete it. Everything stays on this PC.

Nothing is sent before the user opens it, and nothing at all while a show runs, OBS records or the privacy mode is on. It only calls what the spoken commands call as well.
The health log is no part of it: its records are not read here and not counted.
"""
import json
import re
from datetime import datetime
import discreet
import memory

KINDS = ('fact','learned','viewer','talk')
MOST = 60

def closed():
    """Why the page stays shut now, or ''."""
    import guard
    import stage
    if guard.on:
        return 'The privacy mode is on.'
    if stage.showing():
        return 'A show is running, so my memories stay closed.'
    return '' if discreet.alone() else 'OBS is recording or streaming, so my memories stay closed.'

def change(key,text):
    """Correct one fact in its place. What it said before stays with it, as when it is corrected by voice."""
    import activity
    import journal
    text = ' '.join(str(text).split()).strip(' .!')[:300]
    if len(text)<3:
        raise ValueError('That is too short.')
    if journal.sensitive.search(text):
        raise ValueError('I do not store passwords, PINs, keys or card numbers.')
    row = next((r for r in memory.everything() if r['id']==key),None)
    if not row:
        raise ValueError('That memory is not there any more.')
    if row['text']==text:
        return
    now = datetime.now().astimezone().isoformat(timespec='seconds')
    new = {k:v for k,v in row.items() if k!='id'}
    new.update(text=text,stamp=now,kind='correction',was=[*(row.get('was') or []),dict(text=row['text'],until=now)][-5:])
    activity.query('UPDATE facts SET payload=? WHERE id=?',journal.protect(json.dumps(new,ensure_ascii=False).encode('utf8'),True),key)
    if not any(r['id']==key and r['text']==text for r in memory.everything()):
        raise OSError('I could not write that down.')

def _day(at):
    try:
        return (datetime.fromisoformat(at) if isinstance(at,str) else at if isinstance(at,datetime) else datetime.fromtimestamp(at)).strftime('%d %B %Y').lstrip('0')
    except (TypeError,ValueError,OSError):
        return ''

def rows(kind,search=''):
    import chronicle
    import learned
    import stream_memory
    want = memory.words(search)
    hit = lambda text:want<=memory.words(text) or search.lower() in text.lower()
    if kind=='fact':
        out = [dict(id=r['id'],text=r['text'],day=_day(r.get('stamp')),was=[w['text'] for w in r.get('was') or []][-1:]) for r in memory.everything()]
    elif kind=='learned':
        out = [dict(id=[r['category'],r['key']],text=f'{r["key"]}: {r["value"]}',day=_day(r.get('saved')),was=[r['category']]) for r in learned.rows()]
    elif kind=='viewer':
        out = [dict(id=r['id'],text=r['text'],day=_day(r.get('at')),who=r['who']) for r in stream_memory.everything()]
    else:
        if not want:             # a whole diary at once helps nobody
            return []
        out = [dict(id=0,text=r.text,day=_day(r.at),who=r.who or 'Maya') for r in chronicle.with_words(search)]
    return [r for r in out if not search or hit(r['text']+' '+r.get('who',''))][::-1]

def counts():
    import chronicle
    import learned
    import stream_memory
    return dict(fact=len(memory.everything()),learned=len(learned.rows()),viewer=len(stream_memory.everything()),talk=chronicle.count(datetime(2000,1,1).astimezone()))

def panel(data):
    """One wish of the page, answered with everything it has to show."""
    import learned
    import stream_memory
    import viewers
    why,data = closed(),data if isinstance(data,dict) else {}
    if why:
        return dict(closed=why)
    kind,search = data.get('kind') if data.get('kind') in KINDS else '',str(data.get('search') or '')[:80].strip()
    said,do,key = '',data.get('do'),data.get('id')
    try:
        if do=='edit' and kind=='fact' and type(key) is int:
            change(key,data.get('text') or '')
            said = 'Corrected.'
        elif do=='delete' and kind=='fact' and type(key) is int:
            memory.delete(key)
            said = 'Deleted.'
        elif do=='delete' and kind=='learned' and isinstance(key,list) and len(key)==2:
            learned.drop(str(key[0]),str(key[1]))
            said = 'Deleted.'
        elif do=='forget' and kind=='viewer' and re.fullmatch(r'\S.{0,60}',str(data.get('who') or '')):
            count,_ = viewers.forget(data['who'])
            said = f'{count} notes about {data["who"]} are deleted.'
        elif do=='on' and type(data.get('on')) is bool:
            import activity
            memory.on = data['on']
            activity.save('memory',memory.on)
    except (ValueError,OSError) as exc:
        said = str(exc) if isinstance(exc,ValueError) or str(exc).startswith('I could') else 'That did not work.'
    found = rows(kind,search) if kind else []
    return dict(on=memory.on,counts=counts(),kind=kind,search=search,rows=found[:MOST],more=max(0,len(found)-MOST),said=said)
