"""Her own unfinished business: a question she wants to know the answer of, a made-up story that goes on, a debate she prepares, a small thing for Robin to beat.

It is a list with an order, and an entry can only lead to one of two things: talking about it, or a public search that research.py checks as always. There is no way from here to a purchase,
an account, a file or a message, because nothing in here can call a tool.
- Where an entry comes from: something that was wondered about in a talk, Robin says "you should find out why ...", or once a day at most one call to the brain about her favourite subjects.
- An entry moves on only when she was heard. Its steps are counted, and what she said last is kept in her own words. A made-up story is marked as made up.
- After three tries that led nowhere, or five weeks without a step, she lets it go.
Personal things never become an interest: memory.py holds the door.
"""
import json
import re
import time
import Brain
from Brain import memory

HOUR,DAY = 3600,86400
SORTS = dict(question=3.,story=2.6,debate=2.2,challenge=2.)          # how much each sort pulls
REST = 20*HOUR                   # she comes back to the same thing on another day
MOST = 6                         # open ones at a time
END = dict(question=2,story=7,debate=2,challenge=2)                  # so many steps, and it is done
LONG = 35*DAY

def rows(everything=False):
    return [r for r in memory.find('interest',everything=everything) if not r.get('done')] if Brain.on('interests') else []
def _like(a,b):
    from Brain.character import NOT,words
    a,b = words(a)-NOT,words(b)-NOT
    return bool(a and b) and len(a&b)>=.6*min(len(a),len(b))
def add(sort,text,who='',origin='said',wish=False,**more):
    """A new one, or None: the door refused it, or she has it already. The weakest one makes room."""
    text = ' '.join(str(text).split()).strip(' "')[:220]
    if not Brain.on('interests') or sort not in SORTS or not 3<=len(text.split())<=40 or any(_like(text,r['text']) for r in memory.find('interest')):
        return None
    import stage
    if stage.bad(text):
        return None
    row = memory.keep('interest',text,who=who,origin=origin,sort=sort,step=0,last='',tries=0,wish=wish,**more)
    open_ = rows()
    if row and len(open_)>MOST:
        weak = min((r for r in open_ if r['id']!=row['id']),key=weight)
        memory.change(weak,done='dropped')
    return row

# ---- where they come from ----

WONDER = re.compile(r"\b(?:i (?:always |sometimes |really )?wonder(?:ed)?|i(?:'ve| have) always wondered|i(?:'d| would) (?:love|like) to know|nobody knows|does anybody know|do you know|no idea)\b,? (?P<q>(?:why|how|what|where|who|when|whether|if)\b[^.?!\"]{8,120})",re.I)
WISH = re.compile(r"^\W*(?:(?:hey|ok(?:ay)?|maya|so|and)\W+)*(?:you (?:should|could|can|have to)|please|can you|i want you to)?,? ?(?:find out|look into|think about|figure out)(?: (?:for me|sometime|some day|one day|when you have time|on (?:the|your) (?:next )?stream))*,? (?P<q>(?:why|how|what|where|who|when|whether|if)\b[^.?!\"]{8,120})",re.I)
LATER = re.compile(r"\b(?:sometime|some day|one day|when you have time|on (?:the|your) (?:next )?stream|you should|you could)\b",re.I)
ABOUT_US = re.compile(r"\b(?:i|me|my|you|your|we|us|our|robin|maya|chat|he|she|him|her|his|it|this|that|these|those|they|them|here|today|tonight)\b",re.I)
def noticed(who,text):
    """An open question in what somebody said. Only one that stands alone and is about the world, not about the people here."""
    if not Brain.on('interests'):
        return None
    m,wish = WISH.search(text),True
    if m and (who!='Robin' or not LATER.search(text)):
        return None              # "find out why ..." now is a job, and agent.py does it at once
    if not m:
        m,wish = WONDER.search(text),False
    if not m or ABOUT_US.search(m['q']):
        return None
    return add('question',m['q'],who=who or 'Maya',origin='heard' if who else 'said',wish=wish)
FORM = dict(type='object',properties=dict(question=dict(type='string',maxLength=140),story=dict(type='string',maxLength=200),debate=dict(type='string',maxLength=140)),required=['question','story','debate'])
async def refill(go_on=None,force=False):
    """Once a day at most, in a quiet moment: something new to be curious about. Returns how many."""
    if not Brain.on('interests') or not force and time.time()-(memory.state('interests') or 0)<DAY or len(rows())>=4:
        return 0
    import random
    import stage
    from Brain import character
    memory.state('interests',time.time())
    likes = [o.text for o in character.every() if o.level>0 and o.group in ('topic','animal','game','habit','amusing','ambition')] or ['small things that people do every day']
    old = [r['text'] for r in memory.find('interest')][-12:]
    try:
        got = json.loads(await stage.ask([dict(role='system',content='You think of things that a curious, funny AI character could be busy with for some weeks. She likes: '+'; '.join(random.sample(likes,min(4,len(likes))))+'. Answer with JSON only. '
            '"question": a real question about the world that one can look up and that has a surprising answer, about something concrete. "story": the first sentence of a silly made-up story that can go on for many evenings, with a thing or an animal as the hero, never a real person. '
            '"debate": a bold opinion about something small and ordinary that people really argue about. Nothing about politics, religion, health, love or real people.'),
            dict(role='user',content='New ones please.'+(' Not these again: '+' / '.join(old) if old else ''))],FORM,1.,220,20,**(dict(go_on=go_on) if go_on else {})))
    except Exception as exc:
        import activity
        activity.event('brain 4','interests / '+type(exc).__name__)
        return 0
    if not isinstance(got,dict) or go_on and not go_on():
        return 0
    have = {r['sort'] for r in rows()}
    return sum(bool(add(s,got.get(s) or '',who='Maya')) for s in ('question','story','debate') if isinstance(got.get(s),str) and (s not in have or s=='question'))

# ---- which one, and what comes next ----

def weight(row,now=None):
    """The place in the order: the sort, whether Robin wished for it, whether it has begun, how fresh it is, and how often it led nowhere."""
    now = now or time.time()
    return SORTS[row['sort']]+(2.5 if row.get('wish') else 0)+(1. if 0<row['step'] else 0)-min(2.,(now-row['at'])/LONG*2)-row.get('tries',0)*.8
def order():
    return sorted(rows(),key=lambda r:-weight(r))
def due(alone_with_robin=False):
    """The one she could go on with now, or None."""
    import practice
    now = time.time()
    for r in order():
        if now-(r['used'] or [r['at']])[-1]>LONG or r.get('tries',0)>=3:
            if not practice.now:
                memory.change(r,done='dropped')
        elif not r['used'] or now-r['used'][-1]>REST:
            return r
    return None
def task(row,pair=False):
    """What the brain is told."""
    q = json.dumps(row['text'],ensure_ascii=False)
    you = 'Robin' if pair else 'chat'
    since = f' {row["who"]} brought it up.' if row['who'] not in ('','Maya') and row['step']==0 else ''
    if row['sort']=='question':
        if row.get('fact'):
            return f'Some time ago you wanted to know {q} You found out: {json.dumps(row["fact"],ensure_ascii=False)} Tell {you} what you found, with exactly this fact, and what you make of it. It was only a small matter, but you are proud of it.'
        if row['step']:
            return f'You still do not know {q} It does not let you go. Tell {you} your own guess, make clear that it is a guess, and ask what they think. No fact and no number.'
        return f'Something has been on your mind: {q}{since} You do not know the answer, and you say so. Tell {you} why you want to know it. No guess that sounds like a fact, and no number.'
    if row['sort']=='story':
        if not row['step']:
            return f'You begin a story that you make up yourself and that goes on for many evenings. It begins like this: {q} Say that this is your own story, then tell the beginning in your words, two to four short sentences, and stop where one wants to know more.'
        end = 'Bring it to an end now, a small one that nobody expects.' if row['step']>=END['story']-1 else 'Tell only the next small piece, two to four short sentences: one new thing happens. Stop where one wants to know more.'
        return f'Your own made-up story goes on, part {row["step"]+1}. It began: {q} The last part was: {json.dumps(row["last"][-300:],ensure_ascii=False)} Say in a few words where the story stood, so that somebody new can follow. {end}'
    if row['sort']=='debate':
        return (f'You prepared something to argue about: {q} Say it as your firm opinion, with one good reason, and dare {you} to take the other side.' if not row['step'] else
            f'Some days ago you claimed this: {q} Your words were: {json.dumps(row["last"][-240:],ensure_ascii=False)} Come back to it with one new reason, or admit a weak spot in it.')
    return f'You have a small challenge for Robin: {q} Say it so that Robin wants to prove you wrong. Friendly, short, and invent no result from before.' if not row['step'] else f'Some days ago you dared Robin to do this: {q} Ask how it went. You do not know it.'
def moved(row,line):
    """She said this step, and it was heard."""
    if memory.one(row['id']) is None:
        return
    step = row['step']+1
    new = dict(step=step,used=[*row['used'],time.time()][-20:])
    if step>=END[row['sort']] and not (row['sort']=='question' and not row.get('fact') and step<4):
        new['done'] = 'finished'
    memory.change(row,**new)
    from Brain.memory import Refused
    try:
        import chronicle
        import discreet
        if discreet.personal(line) is False and not chronicle.sensitive(line):
            memory.change(row,last=' '.join(line.split())[:320])
    except (Refused,OSError):
        pass
def failed(row):
    """No good line came of it."""
    if memory.one(row['id']):
        memory.change(row,tries=row.get('tries',0)+1)
def learned(question,fact):
    """research.py found something out. When it was one of hers, she knows it now."""
    import practice, chronicle
    if practice.now or not question or not fact or memory.refuses('interest',str(fact),'heard'):
        return
    row = next((r for r in rows() if r['space']==chronicle.where() and r['sort']=='question' and _like(question,r['text'])),None)
    if row and fact and memory.one(row['id']):
        memory.change(row,fact=' '.join(str(fact).split())[:260])
        return row
def holds(row,line):
    """Is this line really about it? And a question that she does not know gets no made-up number."""
    if not _near(row,line):
        return False
    return not (row['sort']=='question' and not row.get('fact') and re.search(r'\d',line) and not re.search(r'\d',row['text']))
def _near(row,line):
    from Brain.character import NOT,words
    known = ' '.join([row['text'],row.get('last',''),row.get('fact','')])
    return bool((words(known)-NOT)&(words(line)-NOT))
def told():
    """For Robin: the list in words."""
    open_ = order()
    if not open_:
        return 'There is nothing on my list right now.'
    names = dict(question='I want to know',story='my own story',debate='something to argue about',challenge='a dare for you')
    return 'On my mind, the strongest first: '+'; '.join(f'{names[r["sort"]]}: {r["text"].rstrip(".?!")}'+(f', part {r["step"]} is told' if r['sort']=='story' and r['step'] else '') for r in open_[:4])+'.'
