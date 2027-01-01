"""What a show was like, in numbers: how long, how many people wrote, what came in, how much she said, how often the line broke, and the marked moments.

Counted from what really happened. No names, no messages and no lines are kept, a practice does not count, and the file stays on this PC.
"""
import json
import time
import places

FILE = 'show_reports.json'
MOST = 30
NAMES = dict(cohost='Co-host',twitch='Maya alone on Twitch',youtube='YouTube')
now = None

def begin(name):
    global now
    import practice
    now = None if practice.now or name not in NAMES else dict(name=name,at=time.time(),people=set(),messages=0,subs=0,gifts=0,bits=0,raids=0,redeems=0,lines=0,words=0,lost=0)

def event(e):
    if now and e.kind!='gone' and not getattr(e,'owner',False):
        now['people'].add(e.uid or e.user.casefold())
        if e.kind=='chat':
            now['messages'] += 1
        elif e.kind in ('sub','raid','redeem'):
            now[e.kind+'s'] += 1
        elif e.kind=='gift':
            now['gifts'] += max(1,e.amount)
        elif e.kind=='bits':
            now['bits'] += e.amount
def line(text):
    if now:
        now['lines'] += 1
        now['words'] += len(str(text).split())
def lost():
    if now:
        now['lost'] += 1

def _file():
    return places.DATA/FILE
def rows():
    """The newest first."""
    try:
        got = json.loads(_file().read_text('utf-8'))
        return [r for r in got if isinstance(r,dict) and 'at' in r] if isinstance(got,list) else []
    except (OSError,ValueError):
        return []

def end():
    """The show is over. One that did not last two minutes was only a try."""
    global now
    row,now = now,None
    if not row or time.time()-row['at']<120:
        return None
    from Brain import studio
    row.update(people=len(row['people']),minutes=round((time.time()-row['at'])/60),marks=[' '.join(m.split()) for m in studio.marks][::-1])
    path = _file()
    fresh = path.with_suffix('.new')
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        fresh.write_text(json.dumps([row,*rows()][:MOST]),'utf-8')
        fresh.replace(path)
    except OSError as exc:
        import activity
        activity.event('brain 4','show report / '+type(exc).__name__)
    return row

def tell(row=None):
    """For the page and for her voice."""
    row = row or next(iter(rows()),None)
    if not row:
        return 'I have no report yet. It comes after the first show of more than two minutes.'
    many = lambda n,one,more='':f'{n} {one if n==1 else more or one+"s"}'
    came = [many(row[k],one,more) for k,one,more in (('subs','sub',''),('gifts','gifted sub',''),('raids','raid',''),('redeems','reward',''),('bits','bit','')) if row.get(k)]
    return (f'{many(row["minutes"],"minute")}. {many(row["people"],"person","people")} wrote {many(row["messages"],"message")}'+(f', and there were {", ".join(came)}' if came else '')+
        f'. I said {many(row["lines"],"line")}.'+(f' The line to the chat broke {many(row["lost"],"time")} and came back.' if row.get('lost') else ''))
def page():
    return [dict(day=time.strftime('%d.%m. %H:%M',time.localtime(r['at'])),name=NAMES.get(r.get('name'),'Show'),text=tell(r),marks=[str(m)[:60] for m in r.get('marks') or []][:12]) for r in rows()[:5]]
