"""Maya learns from her shows. This file decides when, starts and stops the work, keeps what Robin says about her lines, and tells what came out.

The thinking itself is in python/learn.py, which runs as a program of its own. It is ended at once when a show begins, when Robin talks to her, or when a game starts.
Only Robin's own sentences and his page reach anything in here, never a viewer and never a model.
"""
import asyncio
import json
import random
import re
import subprocess
import sys
import time
import activity
import agent
import armory
import conversation
import engine
import experience
import humour_words
import phrases
import places
import practice
import review
import stage
import stars
import team
from Brain import growth,personality
from registry import STRING,choice,jarvis_tool,schema

GRACE = dict(ended=300,stopped=300,over=900,lost=900,closed=900,changed=900,emergency=None)        # seconds after a show until she looks at it. After an emergency stop never by herself
REST = 600                       # so long Robin has not talked to her, for what she begins by herself
LIMITS = dict(minutes=(10,480,120),talks=(12,240,48),calls=(100,6000,2500),disk=(50,2000,300),temp=(60,95,83),days=(1,365,30))         # (least, most, usual)
_loop = _proc = None
_job = None                      # what runs or waits: the dict of job.json
_state = ''                      # why it waits, in words
_marks = None

def folder():
    return growth.folder()/'job'
def setting(name):
    low,high,usual = LIMITS[name]
    try:
        return max(low,min(high,int(dict(activity.query('SELECT key,val FROM prefs WHERE key=?','learning_'+name)).get('learning_'+name,usual))))
    except Exception:
        return usual
def auto():
    return bool(activity.preferences().get('learning_auto',True))
def asks_first():
    return bool(activity.preferences().get('learning_ask',False))
async def _page(text):
    sess = stage.session()
    if sess and hasattr(sess,'emit'):
        try:
            await sess.emit('log',text)
        except Exception:
            pass

# ---- may she work now? ----

def _talked():
    """Seconds since Robin said something to her."""
    small = stage.find('small_talk')
    return time.monotonic()-(getattr(small,'user_at',-1e9) or -1e9)
def in_the_way(asked_at=0.):
    """Why she can not learn now, or ''. asked_at: when Robin asked for it. Then only what he said after that counts."""
    if stage.showing() or stage.live():
        return 'a show is on'
    if practice.now:
        return 'we are practising'
    if team.gaming or team.game:
        return 'you are playing'
    quiet = _talked()
    if asked_at and time.time()-asked_at<quiet+20:
        quiet = REST
    if quiet<REST:
        return 'you are talking with me'
    for name,busy in (('songwriter','singing'),('resolve_side','busy')):
        mod = sys.modules.get(name)
        flag = getattr(mod,busy,None)
        if flag and not callable(flag):
            return 'something else needs the graphics card'
    return ''
def _card_busy():
    """Before the start: does another program use the card now? While she works herself, nobody can tell them apart."""
    try:
        import gpu
        row = gpu.reading()
        return (row.get('gpu') or 0)>55 or (row.get('temp') or 0)>=setting('temp')
    except Exception:
        return False
def _size():
    return sum(p.stat().st_size for p in growth.folder().rglob('*') if p.is_file())/2**20

# ---- one job ----

def _marks_file():
    return growth.folder()/'marks.json'
def marks():
    """[[show, n], [what Robin said]]: his words about single lines."""
    global _marks
    if _marks is None:
        _marks = growth.read(_marks_file(),{})
        if not isinstance(_marks,dict):
            _marks = {}
    return [((k.rsplit(':',1)[0],int(k.rsplit(':',1)[1])),v) for k,v in _marks.items() if k.rsplit(':',1)[-1].isdigit()]

def plan(kind,show='',minutes=0,asked=False,talks=0):
    """Put a job in the line. It starts when nothing is in the way."""
    global _job
    name,extra = stage.model()
    _job = dict(id=time.strftime('%Y%m%d%H%M%S')+f'-{random.randrange(1000):03d}',kind=kind,show=show,minutes=max(LIMITS['minutes'][0],min(LIMITS['minutes'][1],minutes or (45 if kind=='show' else setting('minutes')))),talks=talks or setting('talks'),calls=setting('calls'),temp=setting('temp'),
        brain=name,extra=extra,preset=personality.preset(),state=growth.state(),marks=marks(),asked=time.time() if asked else 0,made=time.time(),unload=True)
    growth.write(folder()/'job.json',_job)
    return _job
def _forget_job():
    global _job
    _job = None
    for name in ('job.json','work.bin','result.bin','status.json'):
        (folder()/name).unlink(missing_ok=True)
def running():
    return _proc is not None and _proc.poll() is None
def _start():
    global _proc
    (folder()/'result.bin').unlink(missing_ok=True)
    flags = dict(creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS) if sys.platform=='win32' else {}
    exe = str(places.ROOT/'.venv'/'Scripts'/'python.exe') if (places.ROOT/'.venv'/'Scripts'/'python.exe').is_file() else sys.executable
    with (places.LOGS/'maya_learning.log').open('w',encoding='utf-8') as log:
        _proc = subprocess.Popen([exe,'-B',str(places.BASE/'python'/'learn.py'),str(folder()/'job.json')],stdin=subprocess.DEVNULL,stdout=log,stderr=log,cwd=str(places.BASE),**flags)
async def halt():
    """End the work at once. What is ready is kept, so it can go on later. The judge leaves the card, so that Maya's own brain has room."""
    global _proc
    proc,_proc = _proc,None
    if proc is None or proc.poll() is not None:
        return False
    proc.terminate()
    try:
        await asyncio.to_thread(proc.wait,5)
    except subprocess.TimeoutExpired:
        proc.kill()
    import brain_test
    judge = (growth.read(growth.folder()/'judges.json',{}) or {}).get('rows',{})
    for name in judge:
        if name!=stage.model()[0]:
            try:
                await asyncio.wait_for(brain_test.card(stage.URL,name,True),5)
            except Exception:
                pass
    _sweep()
    if stage.session():
        stage.warm()
    return True
def _sweep():
    """The home of a run that was ended in the middle."""
    import shutil
    import tempfile
    from pathlib import Path
    for p in Path(tempfile.gettempdir()).glob('maya-brain-*'):
        if p.is_dir() and time.time()-p.stat().st_mtime<86400*3:
            shutil.rmtree(p,ignore_errors=True)

# ---- what came out ----

def reports():
    rows = [r for p in (growth.folder()/'reports').glob('*.json') if isinstance(r := growth.read(p),dict) and 'numbers' in r]
    return sorted(rows,key=lambda r:-r['at'])
def _report_file(name):
    return growth.folder()/'reports'/f'{re.sub(r"[^0-9A-Za-z-]","",name)}.json'
def write_report(ident):
    """The numbers of a show, at once after it."""
    show = experience.load(experience.shows()/f'{ident}.bin')
    row = review.report(show,{tuple(k):v for k,v in marks()})
    before = growth.read(_report_file(ident),{}) or {}
    row['model'] = before.get('model')
    row['compared'] = review.compared(row,next((r for r in reports() if r['id']!=ident and r['at']<row['at'] and r['practice']==row['practice'] and r['numbers']['lines']>=8),None))
    growth.write(_report_file(ident),row)
    for old in sorted((growth.folder()/'reports').glob('*.json'))[:-60]:
        old.unlink(missing_ok=True)
    return row

def _bare_report(ident,again=False):
    """Only the numbers stay: after the days that a show is kept, or when somebody in it wants to be forgotten. again: count once more what is left."""
    path = _report_file(ident)
    row = growth.read(path)
    if not isinstance(row,dict) or not (row['best'] or row['weak'] or row.get('model')) and not again:
        return
    model = row.get('model') and dict(row['model'],rounds=[dict(r,funny=[],better=[],test=dict(r['test'],rows=[]) if r.get('test') else None) for r in row['model']['rounds']])
    growth.write(path,dict(row,best=[],weak=[],model=model))
    if again:
        write_report(ident)
def _old_reports():
    for r in reports():
        if time.time()-r['at']>experience.keep_days()*86400:
            _bare_report(r['id'])
def _told(out):
    """The part of the second brain, for the report: numbers, her own lines, and why something was taken or not."""
    rounds = []
    for r in out['rounds']:
        t,o = r.get('test'),[v for v in (r.get('opinions') or {}).values() if v]
        tricks,faults = {},{}
        for v in o:
            if v.get('trick') and v.get('funny',0)>=2:
                tricks[v['trick']] = tricks.get(v['trick'],0)+1
            for f in v.get('faults',()):
                faults[f] = faults.get(f,0)+1
        best = sorted([(int((r['opinions'].get(str(x['n'])) or {}).get('funny',0)),n,x) for n,x in enumerate(r.get('rows') or [])],key=lambda y:(-y[0],y[1]))[:5]
        rounds.append(dict(looked=len(o),few=r.get('few'),tricks=tricks,faults=faults,funny=[dict(line=x['line'],about=x['about'],points=p) for p,_,x in best if p>=2],
            better=[dict(about=w['about'],was=w['was'],now=w['now'],trick=w['trick']) for w in r.get('won',()) if w['now']][:12],tried=len(r.get('won',())),changes=r.get('changes',[]),why=r.get('why',[]),scenes=r.get('scenes',{}),numbers=r.get('numbers'),
            test=dict(won=t['won'],lost=t['lost'],same=t['same'],fine=t['fine'],why=t['why'],seconds=t['seconds'],faults=t['faults'],rows=[dict(text=x['text'],old=x['old']['line'],new=x['new']['line'],better=x.get('better','')) for x in t['rows']]) if t else None))
    return dict(at=time.time(),judge=out['judge'],judges=out['judges'],stopped=out['stopped'],calls=out['calls'],minutes=out['minutes'],rounds=rounds,changes=out['changes'],applied=0)
def _take(out):
    """The result of the work: into the report, and when it won, into her."""
    job = _job or {}
    told = _told(out)
    now = growth.state()
    new = growth.clean(out['state'])
    if now['version']!=out['base']:              # Robin changed something in the meantime, and his word stays
        new.update(banned=now['banned'],traits=now['traits'],length=now['length'])
    changes = growth.difference(now,new) if out['changes'] else []
    proof = [f'{r["test"]["won"]} better, {r["test"]["lost"]} worse, {r["test"]["same"]} the same in new messages' for r in told['rounds'] if r['test'] and r['test']['fine']]+[w for r in told['rounds'] for w in r['why']][:6]
    if changes and asks_first():
        growth.write(folder().parent/'waiting.json',dict(state=new,changes=changes,proof=proof,at=time.time(),show=job.get('show','')))
        told['waiting'] = True
    elif changes:
        told['applied'] = growth.apply(new,'Learned from '+('a show' if out['kind']=='show' else 'practice at night')+': '+', '.join(changes)[:140],proof)
    if out['kind']=='show':
        path = _report_file(job.get('show',''))
        row = growth.read(path) or write_report(job.get('show',''))
        if row:
            growth.write(path,dict(row,model=told))
    else:
        first = next((r['numbers'] for r in told['rounds'] if r.get('numbers')),None)
        if first:
            growth.write(_report_file('practice-'+out['id']),dict(id='practice-'+out['id'],name='practice',practice=True,at=time.time(),over='over',brain=job.get('brain',''),learned=now['version'],numbers=first,best=[],weak=[],weakest=[],compared=[],model=told,made=time.time()))
    _examples_for_later(out)
    return told
def approve(yes):
    path = growth.folder()/'waiting.json'
    row = growth.read(path)
    path.unlink(missing_ok=True)
    if not row:
        return 'Nothing is waiting for you.'
    if not yes:
        return 'Good, I stay as I am.'
    now,new = growth.state(),growth.clean(row['state'])
    new.update(banned=now['banned'],traits=now['traits'])
    growth.apply(new,'You said yes: '+', '.join(row['changes'])[:160],row['proof'])
    return 'Done. That is a part of me now.'

# ---- a collection for training a real model one day. Nothing is trained here ----

def _later():
    return growth.folder()/'pairs.jsonl'
def _examples_for_later(out):
    """Only pairs that the judge decided twice, without names and with the mark whether people were real."""
    import viewers
    rows,left = [],growth.gone_marks()
    for r in out['rounds']:
        for w in r.get('won',()):
            if w['now'] and w['who'] not in left:
                o = next((v for k,v in (r.get('opinions') or {}).items() if v and any(str(x['n'])==k and x['line']==w['was'] for x in r.get('rows',()))),{})
                rows.append(dict(about=w['about'],rejected=w['was'],chosen=w['now'],trick=w['trick'],faults=o.get('faults',[]),source='stream' if out['kind']=='show' else 'synthetic',judge=out['judge'],approved=False,by=[w['who']] if out['kind']=='show' else [],at=round(time.time())))
    if rows:
        _later().parent.mkdir(parents=True,exist_ok=True)
        viewers.room_for(_later(),5_000_000)
        with _later().open('a',encoding='utf-8') as f:
            f.writelines(json.dumps(r,ensure_ascii=False)+'\n' for r in rows)
def export():
    """Two files in the usual form: sft.jsonl (messages) and preference.jsonl (prompt, chosen, rejected). (how many pairs, how many from real shows)."""
    import persona
    rows = []
    for path in (_later().with_name('pairs.old.jsonl'),_later()):
        try:
            for line in path.read_text('utf-8').splitlines():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        except OSError:
            continue
    told = {(r['about'],r['chosen']):r for r in rows if isinstance(r,dict) and r.get('about') and r.get('chosen')}
    who = persona.WHO.format(where=' and hosts a live stream')
    place = growth.folder()/'export'
    place.mkdir(parents=True,exist_ok=True)
    def write(name,make):
        with (place/name).open('w',encoding='utf-8') as f:
            f.writelines(json.dumps(make(r),ensure_ascii=False)+'\n' for r in told.values())
    extra = lambda r:dict(source=r['source'],trick=r['trick'],faults=r['faults'],judge=r['judge'],human_approved=r['approved'])
    write('sft.jsonl',lambda r:dict(messages=[dict(role='system',content=who),dict(role='user',content=r['about']),dict(role='assistant',content=r['chosen'])],metadata=extra(r)))
    write('preference.jsonl',lambda r:dict(prompt=[dict(role='system',content=who),dict(role='user',content=r['about'])],chosen=[dict(role='assistant',content=r['chosen'])],rejected=[dict(role='assistant',content=r['rejected'])],metadata=extra(r)))
    return len(told),sum(r['source']=='stream' for r in told.values())
def _forget_pairs(mark):
    import viewers
    return sum(viewers._without(p,lambda r:mark in (r.get('by') or ())) for p in (_later(),_later().with_name('pairs.old.jsonl')))

# ---- Robin says what he thinks of a line ----

_last_mark = ['',0.]
def heard(text):
    """A verdict of Robin about her last line. The answer of hers to it, '' when the normal talk should go on, or None when it was no verdict."""
    found = humour_words.teaches(text)
    if not found:
        return None
    kind,loud = found
    row = next((r for r in reversed(conversation.lines) if r.who=='Maya'),None)
    line = row.text if row else ''
    near = row is not None and time.monotonic()-row.at<180
    if not near:                                     # a private talk: the last thing she said there
        sess = stage.session()
        line = next((t for who,t in reversed(getattr(sess,'scroll',()) or ()) if who=='jarvis' and str(t).strip()),'')
    if not line:
        return 'I have not said anything that you could mean.' if loud else ''
    if _last_mark[0]==kind+line and time.monotonic()-_last_mark[1]<20:       # the program looks at a sentence more than once
        return _SAY.get(kind,'') if loud else ''
    _last_mark[:] = kind+line,time.monotonic()
    return judge_line(kind,line,loud,near)
_SAY = dict(again='Fine. That one is buried.',keep='Saved. I will not repeat it, I will only be this good again.',best='Noted. More of exactly that.',misread='You are right, I missed what they meant. Noted.',long='Shorter. Got it.',roast='I was being polite. Never again.')
def judge_line(kind,line,loud=True,show=True):
    global _marks
    place = None
    if show and experience.now:
        bare = experience.nameless(line,experience.now['names'])
        place = next((f'{experience.now["id"]}:{r["n"]}' for r in reversed(experience.now['rows']) if r.get('line') and (r['line']==bare or bare.endswith(r['line']) or r['line'].endswith(bare))),None)
    marks()
    if place:
        _mark(place,kind)
    now = growth.state()
    if kind=='again':
        growth.apply(dict(now,banned=[*[b for b in now['banned'] if b!=line],line],examples=[e for e in now['examples'] if e['line']!=line]),'You said: do not repeat that joke',['Robin said it'])
    elif kind in ('keep','best'):
        stars.add(line,(),'reply')
    count = _count(kind)
    if kind=='roast' and count%2==0:                 # a wish of his own, so it needs no test. But one remark alone moves nothing
        growth.apply(growth.moved(growth.state(),traits=dict(roasting=2)),'You said twice that I should have roasted somebody',['Robin said it'])
    elif kind=='long' and count%2==0:
        growth.apply(dict(growth.state(),length=-1),'You said twice that I was too long',['Robin said it'])
    return _SAY.get(kind,'') if loud else ''
def _mark(place,kind):
    got = [k for k in _marks.get(place,[]) if k!=kind]+[kind]
    _marks[place] = got[-3:]
    while len(_marks)>600:
        del _marks[next(iter(_marks))]
    growth.write(_marks_file(),_marks)
def _count(kind):
    """How often he said this."""
    path = growth.folder()/'said.json'
    row = growth.read(path,{}) or {}
    row[kind] = int(row.get(kind,0))+1
    growth.write(path,row)
    return row[kind]
def forget_last():
    """"Forget that interaction": the last thing that was said on a show goes out of everything."""
    import stream_memory
    row = next((r for r in reversed(conversation.lines) if r.who=='Maya'),None)
    gone = 0
    if stream_memory.talked:
        stream_memory.talked.pop()
        gone += 1
    if experience.now:
        for r in reversed(experience.now['rows']):
            if r['kind']=='line':
                asked = r.get('re')
                keep = dict(n=r['n'],t=r['t'],kind='gone')
                r.clear(); r.update(keep)
                if asked is not None:
                    q = experience.now['rows'][asked]
                    keep = dict(n=q['n'],t=q['t'],kind='gone')
                    q.clear(); q.update(keep)
                experience.now['dirty'] = True
                experience.save()
                gone += 1
                break
    if row in conversation.lines:
        conversation.lines.remove(row)
    return 'Forgotten.' if gone else 'There is nothing from a show that I could forget just now.'

# ---- telling about it. Only what stands in a report ----

NAMES_OF = dict(cohost='co-host',twitch='Twitch',youtube='YouTube',tiktok='TikTok',practice='practice')
def _many(n,one,more=''):
    return f'{n} {one if n==1 else more or one+"s"}'
def _which(r):
    import stream_memory
    return f'the {NAMES_OF.get(r["name"],"last")} {"talk" if r["practice"] else "show"} from {stream_memory.when(r["at"])}'
def tell(what):
    """Short, to be said aloud."""
    rows = [r for r in reports() if not r['practice']] or reports()
    if not rows:
        return 'I have no finished show with a report yet, so there is nothing that I learned. It comes after the next one.'
    r,n = rows[0],rows[0]['numbers']
    m = r.get('model') or {}
    if what=='how':
        better = [c for c in r.get('compared',[]) if c['better'] is not None]
        return (f'In {_which(r)} I said {_many(n["lines"],"line")} and answered {n["answered"]} of {_many(n["messages"],"message")}. People liked {n["liked"]} of my lines'+(f', and {n["complaints"]} got a complaint' if n['complaints'] else '')+'.'
            +(f' Compared with the show before, {better[0]["what"][:1].lower()+better[0]["what"][1:]}: {better[0]["now"]} instead of {better[0]["before"]}.' if better else ''))
    if what=='best':
        if r['best']:
            b = r['best'][0]
            return f'This one: {b["line"]} {b["why"][:1].upper()+b["why"][1:]}.'
        funny = [f for x in m.get('rounds',[]) for f in x['funny']]
        return f'Nobody laughed in writing, so I only know what the second brain liked: {funny[0]["line"]}' if funny else f'In {_which(r)} nobody wrote a laugh, so I can not say which one was the funniest.'
    if what=='wrong':
        if not r['weakest'] and not r['weak']:
            return f'In {_which(r)} the program found no mistakes. That does not mean that there were none.'
        return 'What went wrong in '+_which(r)+'. '+'. '.join(r['weakest'][:3])+('. ' if r['weakest'] else '')+(f'And somebody did not like this: {r["weak"][0]["line"]}' if r['weak'] else '')
    if what=='improve':
        active = growth.state()['notes']
        return ('I am working on this: '+', '.join(review.FAULTS.get(k,k).lower() for k in active)+'.' if active else 'The biggest thing was: '+r['weakest'][0]+'.' if r['weakest'] else 'Nothing stands out in the numbers. Read the weak lines on the Learning page and tell me what you think.')
    if what=='progress':
        past = [x for x in rows[:6]]
        like = [f'{round(100*x["numbers"]["liked"]/max(1,x["numbers"]["lines"]))} percent' for x in reversed(past)]
        return f'I have {_many(len(rows),"report")} and I am at version {growth.state()["version"]} of what I learned. '+(f'The share of my lines that people liked, from old to new: {", ".join(like)}.' if len(past)>1 else 'With one show there is nothing to compare yet.')
    # learned
    if running() or _job:
        return 'I am not finished yet. '+now_doing()
    if not m:
        return f'I have the numbers of {_which(r)}, but I did not learn from it yet.'
    fine = [x['test'] for x in m['rounds'] if x['test']]
    if m.get('waiting'):
        return 'I have a change ready, and it waits for your yes on the Learning page: '+', '.join(m['changes'])+'.'
    if m.get('applied'):
        t = next(t for t in fine if t['fine'])
        return f'I changed this: {", ".join(m["changes"])}. In a test with new messages it was better {t["won"]} times and worse {t["lost"]} times.'
    if fine:
        return f'I tried a change and threw it away, because {fine[0]["why"]}. So I am the same as before.'
    return 'I looked at it and found nothing that was worth a change'+(f', and I had to stop early: {m["stopped"]}' if m.get('stopped') else '')+'.'
def now_doing():
    if running():
        s = growth.read(folder()/'status.json',{}) or {}
        return f'{s.get("what","Getting ready")}, {round(s.get("minutes",0))} minutes so far.'
    return f'I wait, because {_state}.' if _job and _state else 'I begin in a moment.' if _job else ''

# ---- the page ----

def panel(change=None):
    """For the window of Robin. change: one wish of his."""
    said = ''
    if change is not None:
        if not isinstance(change,dict) or len(change)!=1:
            raise ValueError('Invalid control')
        key,value = next(iter(change.items()))
        if key in ('auto','record','use','ask') and type(value) is bool:
            activity.save('learning_'+key,value)
            if key=='auto' and not value and _job and not _job['asked']:
                _wish.append('stop')
        elif key in LIMITS and type(value) is int:
            low,high,_ = LIMITS[key]
            activity.save('learning_'+key,max(low,min(high,value)))
        elif key=='do' and value=='practice':
            said = begin('practice')
        elif key=='do' and value=='review':
            said = begin('show')
        elif key=='do' and value=='stop':
            _wish.append('stop')
            said = 'I stop.'
        elif key=='do' and value=='export':
            n,real = export()
            said = f'{_many(n,"pair")} written, {real} from real shows. The files are in Data, learning, export.'
        elif key=='do' and value in ('yes','no'):
            said = approve(value=='yes')
        elif key=='restore' and type(value) is int:
            back = growth.restore(value)
            said = f'I am back at version {back}.' if back is not None else 'That version is not there any more.'
        elif key=='mark' and isinstance(value,dict) and value.get('kind') in ('good','bad','long','again','roast','best') and isinstance(value.get('show'),str) and type(value.get('n')) is int:
            path = experience.shows()/f'{re.sub(r"[^0-9-]","",value["show"])}.bin'
            row = next((r for r in experience.load(path)['rows'] if r['n']==value['n'] and r.get('line')),None) if path.exists() else None
            if row:
                marks()
                _mark(f'{value["show"]}:{value["n"]}',value['kind'])
                if value['kind'] in ('again','best'):
                    judge_line(value['kind'],row['line'],show=False)
                write_report(value['show'])
                said = 'Noted.'
        else:
            raise ValueError('Unknown setting')
    rows = reports()
    wait = growth.read(growth.folder()/'waiting.json')
    return dict(said=said,auto=auto(),record=experience.recording(),use=growth.on(),ask=asks_first(),limits={k:dict(value=setting(k),low=v[0],high=v[1]) for k,v in LIMITS.items()},now=now_doing(),busy=bool(_job),version=growth.state()['version'],
        state=dict(ways=growth.state()['ways'],traits=growth.state()['traits'],notes=growth.state()['notes'],examples=len(growth.state()['examples']),banned=len(growth.state()['banned'])),waiting=dict(changes=wait['changes'],proof=wait['proof']) if wait else None,
        history=[dict(version=h['version'],when=time.strftime('%d.%m. %H:%M',time.localtime(h['at'])) if h['at'] else '',why=h['why'],proof=h['proof']) for h in growth.history()[:12]],
        reports=[dict(r,when=time.strftime('%d.%m.%Y %H:%M',time.localtime(r['at'])),title=NAMES_OF.get(r['name'],r['name'])) for r in rows[:6]],faults=review.FAULTS,size=round(_size(),1))

# ---- Robin asks for it ----

_wish = []
def begin(kind,minutes=0,talks=0):
    """Practice or a review, because Robin asked. Returns what she says."""
    if not engine.three():
        return 'That needs Maya 3. Say: switch to Maya 3. Then ask me again.'
    if _job and (running() or _job['asked']):
        return 'I am at it already. '+now_doing()
    if kind=='show':
        found = [p for p,_ in experience.rows() if not (experience.now and p.stem==experience.now['id'])]
        if not found:
            return 'There is no finished show that I wrote down, so there is nothing to look at yet.'
        ident = next((p.stem for p in found if not experience.load(p)['practice']),found[0].stem)
        row = write_report(ident)
        if row['numbers']['lines']<8:
            return f'{_which(row)[:1].upper()+_which(row)[1:]} was too short to learn from, only {_many(row["numbers"]["lines"],"line")}. The numbers are on the Learning page.'
        plan('show',ident,asked=True)
        return 'I look at the last show again. The numbers are on the Learning page now, and the rest takes a while. I stop as soon as you need me.'
    plan('practice',minutes=minutes,asked=True,talks=talks)
    m = _job['minutes']
    return f'Good. I practise by myself for at most {f"{m//60} hours" if m>=120 and m%60==0 else f"{m} minutes"}, silent and without the internet. I begin when you leave me alone, and I stop as soon as you talk to me, play or go live. Keep the PC on.'

async def _round():
    """One look, every few seconds."""
    global _state,_job,_proc
    if _wish:
        _wish.clear()
        was = running()
        await halt()
        _forget_job()
        if was:
            await _page('Learning stopped.')
    if experience.last:                          # a show ended
        row,experience.last = experience.last,None
        report = await asyncio.to_thread(write_report,row['id'])
        await _page(f'The report of this show is on the Learning page: {report["numbers"]["lines"]} lines, {report["numbers"]["messages"]} messages.')
        wait = GRACE.get(row['why'],900)
        if auto() and wait is not None and not row['practice'] and report['numbers']['lines']>=8 and not _job:
            plan('show',row['id'])
            _job['not_before'] = time.time()+wait
            growth.write(folder()/'job.json',_job)
    if not _job:
        return
    why = in_the_way(_job['asked'])
    if running():
        if why:
            await halt()
            _state = why
            await _page(f'Learning paused, because {why}. It goes on later.')
        return
    result = folder()/'result.bin'
    if _proc is not None:                        # it ended by itself
        _proc = None
        try:
            out = experience.load(result)
            if out['id']!=_job['id']:
                raise ValueError
            told = await asyncio.to_thread(_take,out)
            await _page('Learning is finished. '+('I changed: '+', '.join(told['changes']) if told['applied'] else 'A change waits for your yes.' if told.get('waiting') else 'Nothing was good enough to change me.')+' See the Learning page.')
            _forget_job()
        except (OSError,ValueError,KeyError) as exc:
            activity.event('learning','no result / '+type(exc).__name__)
            _job['failed'] = _job.get('failed',0)+1
            if _job['failed']>=2:
                _forget_job()
                await _page('Learning did not work. The reason is in Logs, maya_learning.log. Nothing was changed.')
            else:
                _job['not_before'] = time.time()+120
        return
    if time.time()<_job.get('not_before',0):
        _state = 'the show only just ended'
        return
    if why:
        _state = why
        return
    if time.time()-_job['made']>2*86400 or await asyncio.to_thread(_size)>setting('disk'):
        await _page('I dropped the learning job: it was too old, or the folder is full.')
        _forget_job()
        return
    if await asyncio.to_thread(_card_busy):
        _state = 'the graphics card is busy'
        return
    _state = ''
    await asyncio.to_thread(_start)
    await _page('I begin to learn now, silent in the background.')
async def _watch():
    global _job
    await asyncio.to_thread(experience.tidy)
    await asyncio.to_thread(_old_reports)
    await asyncio.to_thread(_sweep)
    old = growth.read(folder()/'job.json')
    if isinstance(old,dict) and old.get('id') and _job is None and (old.get('asked') or auto()):
        _job = old                               # Maya was closed in the middle of it
        if old.get('asked'):
            _job['asked'] = time.time()
    day = time.time()
    while True:
        await asyncio.sleep(1 if running() else 3)
        try:
            await _round()
            if time.time()-day>6*3600:
                day = time.time()
                await asyncio.to_thread(experience.tidy)
                await asyncio.to_thread(_old_reports)
        except Exception as exc:
            activity.event('learning',type(exc).__name__)
            await asyncio.sleep(30)
def watch():
    """From main.py, when the window is there."""
    global _loop
    if _loop is None or _loop.done():
        _loop = asyncio.ensure_future(_watch())
def close():
    """Maya is closed: the work ends with her. What was ready is kept."""
    if running():
        _proc.terminate()

# ---- the words ----

@jarvis_tool('self_learning','Maya learns from her own shows, practises alone without sound, or tells what came out.',schema(('do',),do=choice('practice','review','stop','on','off','restore','forget','learned','how','best','wrong','improve','progress'),minutes=dict(type='integer',minimum=0,maximum=480)),'low')
def self_learning(do='learned',minutes=0):
    if do=='practice':
        return begin('practice',int(minutes or 0))
    if do=='review':
        return begin('show')
    if do=='stop':
        if not _job:
            return 'I am not learning at the moment.'
        _wish.append('stop')
        return 'I stop. What I did not finish is not used.'
    if do in ('on','off'):
        activity.save('learning_auto',do=='on')
        if do=='off' and _job and not _job['asked']:
            _wish.append('stop')
        return 'From now on I learn after each show, when you do not need me.' if do=='on' else 'I do not learn by myself any more. The numbers of a show still come.'
    if stage.live() and do!='forget':
        return 'Not in front of everybody. Ask me after the show.'
    if do=='restore':
        back = growth.restore()
        return 'I have not learned anything yet, so there is nothing to go back to.' if back is None else f'Done. I am the one from before again, version {back}. Say it again to go back one more.'
    if do=='forget':
        return forget_last()
    return tell(do)
@jarvis_tool('teach_maya_line','Robin judges the last line of Maya.',schema(('text',),text=STRING),'low')
def teach_maya_line(text=''):
    return heard(text) or 'Okay.'

_TIME = r"(?:,? (?:for|up to)(?: (?:the next|about|at most))? (?P<time>.{3,30}?))?"
SAYS = (('practice',re.compile(rf"(?:practi[cs]e|train)(?: (?:by |on )?(?:your ?self|yourself|alone))? (?:tonight|over ?night|while (?:i'?m|i am|i) .{{3,30}}|when i .{{3,30}}){_TIME}",re.I)),
    ('practice',re.compile(rf"(?:improve|train|teach|practi[cs]e) (?:your ?self|yourself|your personality|your (?:jokes|humou?r|comedy))(?: (?:tonight|over ?night|now|a bit|while (?:i'?m|i am|i) .{{3,30}}))?{_TIME}",re.I)),
    ('practice',re.compile(rf"(?:start|begin|do)(?: an?| the| your| some)? (?:offline|silent|night|self) (?:practi[cs]e|training)(?: now| tonight)?{_TIME}",re.I)),
    ('practice',re.compile(r"(?:practi[cs]e|train) for (?P<time>(?:an|one|two|three|four|five|six|seven|eight|\d) hours?)",re.I)),
    ('stop',re.compile(r"(?:stop|end|cancel|quit) (?:the |your |with )?(?:training|learning|offline practi[cs]e|night practi[cs]e|self[ -]?training)(?: now)?|stop (?:improving|training) yourself",re.I)),
    ('on',re.compile(r"(?:enable|turn on|switch on|activate|start) (?:the |your )?(?:automatic|auto)[ -]?(?:learning|training)|(?:automatic|auto)[ -]?learning on|learn from (?:your|our) (?:streams|shows)",re.I)),
    ('off',re.compile(r"(?:disable|turn off|switch off|deactivate|stop) (?:the |your )?(?:automatic|auto)[ -]?(?:learning|training)|(?:automatic|auto)[ -]?learning off",re.I)),
    ('review',re.compile(r"(?:review|analy[sz]e|go over|look at|learn from|study) (?:the |your |our |today'?s? |yesterday'?s? |this |my )*(?:last |latest )?(?:live ?stream|stream|show|live)(?: (?:again|now|today|from today))?",re.I)),
    ('restore',re.compile(r"(?:restore|bring back|go back to|load) (?:your |the )(?:previous|last|old|earlier) (?:personality|version|self)|(?:undo|roll back|take back) (?:what you learned|your (?:learning|last change)|the last (?:lesson|change))",re.I)),
    ('forget',re.compile(r"forget (?:that|this|the last) (?:interaction|conversation|exchange|talk with (?:them|him|her))",re.I)),
    ('learned',re.compile(r"what (?:did|have) you learn(?:ed|t)?(?: (?:today|from (?:the|your|our) (?:last )?(?:stream|show|live)|yesterday|tonight|lately|so far|last night))?",re.I)),
    ('how',re.compile(r"how did (?:you|we) (?:perform|do)(?: (?:today|(?:in|on|during) (?:the|your|our) (?:last )?(?:stream|show|live)|tonight|last night))?|how was (?:your|the) performance",re.I)),
    ('best',re.compile(r"what (?:was|is) (?:your|the) (?:funniest|best) (?:moment|line|joke)(?: (?:today|tonight|(?:of|in|from) (?:the|your) (?:last )?(?:stream|show|live)))?",re.I)),
    ('wrong',re.compile(r"what mistakes did you make(?: .{3,30})?|what (?:went wrong|did you do wrong)(?: (?:today|tonight|(?:in|on) (?:the|your) (?:last )?(?:stream|show|live)))",re.I)),
    ('improve',re.compile(r"what (?:should|can|could|must) (?:we|you) (?:improve|do better|work on)",re.I)),
    ('progress',re.compile(r"(?:show(?: me)?|tell me(?: about)?|what is|what'?s|how is) your (?:learning )?progress(?: going)?|how (?:is|'?s) (?:your|the) (?:learning|training)(?: going)?",re.I)))
def parse(text):
    """(tool, arguments), else None."""
    said = re.sub(r'^(?:(?:hey |ok(?:ay)? )?maya[,.! ]+)','',' '.join(str(text or '').replace('\u2019',"'").split()),flags=re.I)
    for s in dict.fromkeys((said,phrases.tidy(text))):
        s = re.sub(r'^(?:please |can you |could you |i want you to )+','',s.strip(' .!?'),flags=re.I)
        for do,rule in SAYS:
            if m := rule.fullmatch(s):
                args = dict(do=do)
                if do=='practice' and (t := m.groupdict().get('time')):
                    args['minutes'] = _minutes(t)
                return 'self_learning',args
    found = humour_words.teaches(text)
    if found and found[1]:
        return 'teach_maya_line',dict(text=str(text)[:120])
    return None
_WORDS = dict(a=1,an=1,one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,half=.5)
def _minutes(text):
    m = re.search(r'(\d+|an?|one|two|three|four|five|six|seven|eight|half(?: an?)?) (hour|minute)',text,re.I)
    if not m:
        return 0
    n = float(m[1]) if m[1].isdigit() else _WORDS.get(m[1].lower().split()[0],1)
    return int(n*(60 if m[2].lower()=='hour' else 1))

NAMES = ('self_learning','teach_maya_line')
armory.INSIDE |= set(NAMES)                # a part of Maya herself, so no card in the Tool armory
team.HIDDEN += NAMES                       # only Robin's own sentence, never a model and never a viewer
_direct = agent.direct
def direct(text):
    if isinstance(text,str) and len(text)<140:
        if found := parse(text):
            return found
        heard(text)                        # "that was funny" counts, and the talk goes on as always
    return _direct(text)
agent.direct = direct
