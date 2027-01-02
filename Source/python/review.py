"""What a finished show was like, from its private record. Everything in here is counted by the program: no model is asked, so it is ready at once.

learn.py adds the opinion of a second brain later. The report always says which of the two it is, and what is only a guess: that people laughed after a line does not prove that they laughed about it.
"""
import difflib
import re
import time
import experience
from Brain import growth

NEAR = 25                        # seconds after her line in which a reaction may belong to it
GOOD,BAD = ('laugh','good','more'),('wrong','dull','hurt')
WORTH = dict(laugh=1.,good=1.,more=1.,wrong=-1.5,dull=-1.,hurt=-2.)

def reactions(rows):
    """{n of her line: dict(signs, people, back)}: who wrote a sign before her next line, or soon after this one. back: the person she spoke to went on talking."""
    out,last = {},None
    for r in rows:
        if r['kind']=='line':
            last = r
            out[r['n']] = dict(signs=[],people=set(),back=False)
        elif last and r['kind']=='chat' and r['t']-last['t']<=NEAR:
            box = out[last['n']]
            if s := r.get('sign'):
                if (r['who'],s) not in box['signs']:
                    box['signs'].append((r['who'],s))
                    box['people'].add(r['who'])
            if r['who']==last.get('to') and not r.get('hidden'):
                box['back'] = True
    return out
def value(box,marks=()):
    """One number for how a line went. Robin's word counts three times as much as a sign in chat."""
    seen = {}
    for who,s in box['signs']:
        seen[who] = min(seen.get(who,9),WORTH[s]) if s in BAD else max(seen.get(who,-9),WORTH[s])          # one person counts once
    return sum(seen.values())+.3*box['back']+sum(3. if m in ('good','keep','best') else -3. for m in marks if m in ('good','keep','best','bad','dull','long','again','misread','roast','harsh','person','info'))

def _same(a,b):
    a,b = re.findall(r"\w+",a.lower()),re.findall(r"\w+",b.lower())
    return len(a)>4 and len(b)>4 and difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()>=.8
def middle(values):
    values = sorted(values)
    return values[len(values)//2] if values else 0

EXPLAINS = re.compile(r"\b(?:because|which means|in other words|the (?:joke|point) is|what i mean)\b",re.I)
def faults(row,lines,question=None):
    """What a program can see in one line of hers: names from growth.NOTES."""
    import persona
    import cheek
    text,out = row.get('line',''),[]
    if len(text.split())>(38 if row.get('about') else 60):
        out.append('too_long')
    if persona.MIST.search(text):
        out.append('wise')
    if cheek.polite(text) or len(EXPLAINS.findall(text))>1:
        out.append('explains')
    if any(_same(text,b) for b in lines[-40:]):
        out.append('repeats')
    if row.get('alone'):
        import training
        out += training.alone_faults(text)
    return out

def numbers(show):
    """What can be counted."""
    rows = show['rows']
    chat,lines = [r for r in rows if r['kind']=='chat'],[r for r in rows if r['kind']=='line']
    react = reactions(rows)
    notes = [r['what'] for r in rows if r['kind']=='note']
    told,found = [],{}
    for r in lines:
        for f in faults(r,told):
            found[f] = found.get(f,0)+1
        told.append(r.get('line',''))
    waits = sorted(r['wait'] for r in lines if r.get('wait') is not None)
    # Silence: nothing of hers for a while, although nobody paused her
    gaps,at = 0,0.
    for r in rows:
        if r['kind'] in ('line','robin') or r['kind']=='note' and r['what'].startswith(('pause','quiet')):
            gaps += r['t']-at-(r.get('talk') or 0)>60
            at = r['t']
    asked = [r for r in chat if r.get('direct')]
    return dict(minutes=round(show['seconds']/60),messages=len(chat),answered=sum(bool(r.get('answered')) for r in chat),people=len({r['who'] for r in chat if r.get('who')}),gifts=sum(r['kind']=='gift' for r in rows),
        lines=len(lines),own=sum(r.get('to')=='chat' for r in lines),wait=middle(waits),slow=waits[int(len(waits)*.9)] if waits else 0,words=middle([r.get('words') or 0 for r in lines]),
        missed=sum(not r.get('answered') for r in asked),asked=len(asked),repeats=found.get('repeats',0),faults=found,liked=sum(any(s in GOOD for _,s in b['signs']) for b in react.values()),
        complaints=sum(any(s in BAD for _,s in b['signs']) for b in react.values()),back=sum(r.get('way')=='callback' for r in lines),questions=sum(r.get('line','').endswith('?') for r in lines),
        lost=sum(n.startswith('chat lost') for n in notes),trouble=sum(not n.startswith(('pause','quiet','chat lost')) for n in notes),failed=sum(r['kind']=='fail' for r in rows),silences=gaps)

def ways(shows,marks=()):
    """How each way of answering did with real people: {way: dict(lines, sum, people, shows)}. marks: {(show, n): [what Robin said]}."""
    out = {}
    for show in shows:
        if show.get('practice'):
            continue
        react = reactions(show['rows'])
        for r in show['rows']:
            if r['kind']!='line' or not r.get('way') or r.get('to')=='Robin':
                continue
            box,told = react[r['n']],dict(marks).get((show['id'],r['n']),())
            row = out.setdefault(r['way'],dict(lines=0,sum=0.,people=set(),shows=set(),robin=0))
            row['lines'] += 1
            row['sum'] += max(-3.,min(3.,value(box,told)))
            row['people'] |= box['people']
            row['robin'] += len(told)
            row['shows'].add(show['id'])
    return out
ENOUGH = dict(lines=12,shows=2,people=4)
def drift(table):
    """Which ways should come a little more or less often: {way: step}, and the reasons. Only what several shows and several people agree on."""
    fit = {w:r for w,r in table.items() if r['lines']>=ENOUGH['lines'] and len(r['shows'])>=ENOUGH['shows']}
    total = sum(r['lines'] for r in table.values())
    if not total:
        return {},[]
    usual = sum(r['sum'] for r in table.values())/total
    out,why = {},[]
    for w,r in fit.items():
        if len(r['people'])<ENOUGH['people'] and r['robin']<2:
            continue
        mine = (r['sum']+6*usual)/(r['lines']+6)
        if abs(mine-usual)<.12:
            continue
        out[w] = growth.STEP if mine>usual else -growth.STEP
        why.append(f'{w}: {r["lines"]} lines in {len(r["shows"])} shows, {len(r["people"])} people reacted, {mine:.2f} against {usual:.2f} on average')
    return out,why

def moments(show,marks=(),most=5):
    """(the best, the weakest) lines by what people and Robin did after them, with the reason. Nothing is guessed here."""
    react,given = reactions(show['rows']),dict(marks)
    rows = []
    for r in show['rows']:
        if r['kind']!='line' or not r.get('line'):
            continue
        box,told = react[r['n']],given.get((show['id'],r['n']),())
        v = value(box,told)
        signs = {s for _,s in box['signs']}
        why = [f'Robin: {", ".join(told)}'] if told else []
        for name,text in (('laugh','laughed'),('good','liked it'),('more','wanted more'),('wrong','said it was wrong'),('dull','found it dull'),('hurt','felt hurt')):
            if name in signs:
                n = sum(s==name for _,s in box['signs'])
                why.append(f'{n} {"person" if n==1 else "people"} {text}')
        rows.append((v,r,', '.join(why)))
    told = lambda x:dict(n=x[1]['n'],line=x[1]['line'],about=x[1].get('about',''),way=x[1].get('way',''),why=x[2],t=x[1]['t'])
    best = [told(x) for x in sorted(rows,key=lambda x:-x[0]) if x[0]>=1][:most]
    weak = [told(x) for x in sorted(rows,key=lambda x:x[0]) if x[0]<=-1][:most]
    return best,weak

FAULTS = dict(repeats='She repeated herself',too_long='Answers that were too long',explains='Explaining, or talk like an assistant',missed='Questions without an answer',invents='Made up something about somebody',cold='Missed a feeling',wise='Wise nonsense',questions='Too many questions at the end',jumps='Jumped to another subject',lonely='Complained about an empty chat',pretends='Said that somebody wrote, and nobody did',dull='Flat, no joke',identity='Mixed up viewers')
def report(show,marks=()):
    """Everything that is known at once."""
    best,weak = moments(show,marks)
    n = numbers(show)
    weakest = [f'{FAULTS[k]}: {v}' for k,v in sorted(n['faults'].items(),key=lambda x:-x[1]) if v]
    if n['missed']:
        weakest.append(f'{FAULTS["missed"]}: {n["missed"]} of {n["asked"]}')
    if n['silences']:
        weakest.append(f'More than a minute without a word: {n["silences"]} times')
    return dict(id=show['id'],name=show['name'],practice=show['practice'],at=show['at'],over=show.get('over',''),brain=show.get('brain',''),learned=show.get('learned',0),numbers=n,best=best,weak=weak,weakest=weakest[:6],model=None,made=time.time())
def compared(new,old):
    """This show against the one before, in words."""
    if not old:
        return []
    a,b = new['numbers'],old['numbers']
    share = lambda n,k,of:n[k]/n[of] if n[of] else 0
    rows = (('Answers ready after',a['wait'],b['wait'],' s',-1),('Questions missed',round(100*share(a,'missed','asked')),round(100*share(b,'missed','asked')),' %',-1),('Lines that people liked',round(100*share(a,'liked','lines')),round(100*share(b,'liked','lines')),' %',1),
        ('Complaints',round(100*share(a,'complaints','lines')),round(100*share(b,'complaints','lines')),' %',-1),('Repeated lines',round(100*share(a,'repeats','lines')),round(100*share(b,'repeats','lines')),' %',-1))
    return [dict(what=w,now=f'{x}{u}',before=f'{y}{u}',better=None if x==y else (x>y)==(s>0)) for w,x,y,u,s in rows]
