import memory
import learned
import journal
import chronicle
import discreet
import config
import retell
import re
import time
from datetime import datetime,timedelta
from registry import jarvis_tool,schema,choice
from plugins_text import aloud,you

TEXT = dict(type='string',minLength=1,maxLength=300)

@jarvis_tool('remember','Remember one thing the user just said, on his own direct request.',schema(['text'],text=TEXT),'low')
def remember(text):
    saved,old = memory.add(text)
    memory.shown([saved],[r for r in memory.everything() if r['text']==saved])
    if old and discreet.alone():
        return f'Noted: {you(saved)}. That replaces: {you(old)}.'
    return f'I will remember that {you(saved)}.'

@jarvis_tool('suggest_memory','Save one lasting fact, only when the user asked you to remember it. The user confirms the exact text.',schema(['text'],text=TEXT))
def suggest_memory(text):
    return remember(text)

@jarvis_tool('forget','Forget one remembered thing.',schema(['about'],about=TEXT),'low')
def forget(about):
    rows = memory.relevant(about)
    places = learned.matching(re.sub(r'^(?:where |that )?(?:my |the )?(.+?)(?: is| are)?$',r'\1',about,flags=re.I))
    if places and (len(places)==1 or not rows):
        if len(places)>1:
            return 'Several things match: '+'; '.join(r['key'] for r in places[:4])+'. Be more specific, or delete one in the Memory panel.'
        learned.drop(places[0]['category'],places[0]['key'])
        if places[0]['category']=='preferences':
            return f"Forgotten: {places[0]['value']}."
        if places[0]['category']=='rules':
            return f"Forgotten. {places[0]['key'].split(':')[-1]} files no longer go in {places[0]['value']}."
        if places[0]['category']=='workflows':
            return f"Forgotten. {places[0]['key']} does nothing special any more."
        return f"I forgot where {places[0]['key']} is. The place itself is still there."
    if not rows:
        found = chronicle.with_words(about)
        if found:
            return f'You never asked me to remember that, but it stands in {len(found)} sentence{"s" if len(found)>1 else ""} of our saved talks. To delete them, say: delete our talks about {about}.'
        return 'I looked, and I have nothing about that.'
    asked = memory.words(about)
    best = [r for r in rows if len(asked&memory.words(r['text']))==len(asked&memory.words(rows[0]['text']))]
    if len(best)>1 and not discreet.alone():
        return f'{len(best)} things match. Be more specific, or delete one on the Memory page when nobody else listens.'
    if len(best)>1:
        return 'Several things match: '+'; '.join(you(r['text']) for r in best[:4])+'. Be more specific, or delete one in the Memory panel.'
    return _gone(best[0])

def _gone(row):
    """One fact, the sentences in our talks that told it, and what it said before it was corrected."""
    memory.delete(row['id'])
    if any(r['id']==row['id'] for r in memory.everything()):
        raise OSError('I could not delete that.')
    more = sum(chronicle.forget_words(t) for t in {row['text'],*(w['text'] for w in row.get('was') or ())})
    memory.last.clear()
    return (f"Forgotten: {you(row['text'])}." if discreet.alone() else 'Forgotten.')+(f' It also stood in our saved talks, so I deleted it there too.' if more else '')+_notes()

def _notes():
    return ' Your day log in Obsidian may still have it. I do not change that one.' if config.vault() and config.env('OBSIDIAN_JOURNAL','0').strip()=='1' else ''

@jarvis_tool('forget_everything','Delete all remembered things. This cannot be undone.',schema())
def forget_everything():
    memory.clear()
    learned.clear()
    memory.last.clear()
    left = chronicle.count(None)
    return 'Everything you asked me to remember is gone.'+(' Our saved talks are still there. To delete those too, say: delete all our talks.' if left else '')

@jarvis_tool('forget_that','Forget what was said or remembered just now.',schema(),'low')
def forget_that():
    fresh = memory.last and time.monotonic()-memory.last['at']<300
    if fresh and len(memory.last.get('facts') or ())==1:
        return _gone(memory.last['facts'][0])
    if fresh and len(memory.last.get('facts') or ())>1:
        return 'Which one? Say: forget, and what it is about.'
    row = chronicle.last_exchange()
    if not row:
        return 'There is nothing from just now that I could forget.'
    chronicle.forget(row.at)
    memory.last.clear()
    return 'Forgotten, what you said last and my answer to it.'+_notes()

@jarvis_tool('forget_talks','Delete saved conversations: of a day, about a subject, or all. This cannot be undone.',schema(when=TEXT,about=TEXT))
def forget_talks(when='',about=''):
    memory.last.clear()
    if about:
        n = chronicle.forget_words(about,1)
        return (f'I deleted {n} saved sentence{"s" if n!=1 else ""} about that.' if n else 'I found no saved talk about that, so nothing was deleted.')+(_notes() if n else '')
    if when=='all':
        n = chronicle.forget(None)
        journal.clear()
        chronicle.clear()
        return f'All our saved talks are deleted. What you asked me to remember is still there.'+_notes()
    span = retell.when(when)
    if not span or len(span)!=3:
        return 'Tell me which day, for example: forget today.'
    n = chronicle.forget(span[0],span[1])
    kept = [r for r in memory.everything() if span[0]<=datetime.fromisoformat(r['stamp'])<span[1]]
    if not n:
        return f'There was nothing saved from {span[2]}.'
    return f'Done. Our talks from {span[2]} are deleted.'+(f' {len(kept)} thing{"s" if len(kept)>1 else ""} that you asked me to remember then {"are" if len(kept)>1 else "is"} still there.' if kept else '')+_notes()

@jarvis_tool('correct_memory','Correct what was just told from memory.',schema(['text'],text=TEXT,was=TEXT),'low')
def correct_memory(text,was=''):
    saved,old = memory.add(text,was)
    memory.shown([saved],[r for r in memory.everything() if r['text']==saved])
    return f'You are right, I had that wrong. Now I have: {you(saved)}.'+(f' Before it was: {you(old or was)}.' if discreet.alone() else '')

@jarvis_tool('our_talks','What Robin and Maya talked about, in order and with times, from the saved conversations.',schema(['text'],text=TEXT),'low')
async def our_talks(text):
    if re.search(r'\bjokes?\b',text,re.I):
        found = retell.search(text)
        return retell.said(found) if found else retell.nothing()
    return await retell.overview(text)

@jarvis_tool('keep_practice','Keep what is said in practice, or not.',schema(['way'],way=choice('this','always','never')),'low')
def keep_practice(way):
    if way=='this':
        if not memory.on:
            return 'My memory is switched off, so I keep nothing.'
        got = chronicle.keep_now()
        if not got:
            return 'There is no practice from the last hour that I could keep.'
        n,a,b = got
        return f'Kept: {n} lines from practice, {a[11:16]} to {b[11:16]}.' if n else 'That did not work. Nothing was kept.'
    chronicle.keep_practice(way=='always')
    if chronicle.keeps_practice()!=(way=='always'):
        return 'I could not save that setting.'
    if way=='always':
        if chronicle.show():
            chronicle.keep_now()
        return 'From now on I keep what we say in practice. Invented viewers are never kept.'
    return 'From now on practice is thrown away when it ends. What I kept before is still there.'

KINDS = 'all','more','commands','places','wishes','rules','tasks'
FACTS,WORDS = 3,55                # so much in one answer. For the rest he asks

def _list(items):
    items = [i for i in items if i]
    return items[0] if len(items)==1 else ', '.join(items[:-1])+' and '+items[-1] if items else ''
def _sentence(text):
    text = text.strip(' .,;')
    return text[:1].upper()+text[1:]+'.'
def _fact(text):
    return aloud(you(' '.join(text.split()))).strip(' .')
_SIDE = re.compile(r"(?:it'?s?|its|that'?s?|this|they|he|she|you(?:'re| are|r)|i'?m|i am|just|like|even|lol|ha(?:ha)*|please|thanks?|thank you|maya|and (?:it|that|its)|but (?:it|that|its))\b",re.I)
def _core(text):
    """The wish itself, without the reason or the remark that came with it."""
    s = re.split(r"[,;. ]+(?:because|cause|cuz|coz|since|as it'?s?|so that i|otherwise|or else)\b",text,maxsplit=1,flags=re.I)[0]
    parts = [p.strip() for p in re.split(r"\s*[,;.!?()]+(?:\s+|$)|\s+-+\s+",s) if p.strip()]
    if not parts:
        return text
    first = ', '.join(parts[:2]) if re.match(r"(?:when|if|whenever|every ?time|after|before|in|for|during)\b",parts[0],re.I) and len(parts)>1 else parts[0]
    first = re.split(r"\s+(?:it'?s|its|that'?s) (?=\w+ing\b|so |just |too |really |very |not )",first,maxsplit=1,flags=re.I)[0]
    return re.sub(r"^((?:stop|quit|don'?t|do not|avoid)\b.+?) all the time$",r"\1 so often",first,flags=re.I)
def _wish(text):
    """"stop saying funnier" as she says it: you want me to stop saying funnier."""
    s = re.sub(r"^(?:please |maya,? |and |but |also |from now on,? )+",'',' '.join(text.split()).strip(' .!'),flags=re.I)
    s = _core(s)
    if m := re.match(r"((?:when|if|whenever|every ?time|after|before)\b[^,]+), (.+)",s,re.I):      # "when i say hello, answer in rhymes": the wish first
        s = m[2]+' '+m[1][:1].lower()+m[1][1:]
    if re.match(r"(?:i|my)\b",s,re.I):
        s = re.sub(r"\byou\b",'me',re.sub(r"\byour\b",'my',re.sub(r"\b(?:my|i|me|i'm|i'd)\b",lambda m:'\0'+m[0].lower(),s,flags=re.I),flags=re.I),flags=re.I)
        return aloud(re.sub('\0(my|i\'m|i\'d|i|me)',lambda m:{'my':'your','me':'you','i':'you',"i'm":'you are',"i'd":'you would'}[m[1]],s))
    swap = {'my':'your','me':'you','i':'you','your':'my','you':'me','mine':'yours','yourself':'myself',"i'm":'you are'}
    s = re.sub(r"[A-Za-z']+",lambda m:swap.get(m[0].lower(),m[0]),s)
    s = aloud(re.sub(r"\bme (are|have|do|can|will)\b",lambda m:'I '+('am' if m[1]=='are' else m[1]),s))
    if m := re.match(r"(?:don'?t|do not)(?: ever)? (.+)",s,re.I):
        return "you don't want me to "+m[1]
    if m := re.match(r"never (.+)",s,re.I):
        return 'you never want me to '+m[1]
    return ('you want ' if re.match(r"(?:short|long|brief|simple|quick|detailed|no more)",s,re.I) else 'you want me to ')+s[:1].lower()+s[1:]

def _things(kind,rows):
    """What he asked for by name: commands, folders, wishes, rules or tasks. Names only, never an address."""
    def few(names,most=6):
        return _list([aloud(n) for n in names[-most:]][::-1]),len(names)-most
    if kind=='commands':
        rows = [r for r in rows if r['category']=='workflows']
        if not rows:
            return 'You have not taught me a command of your own yet.'
        said = [f'"{r["key"]}", which does {len(steps)} things' if len(steps:=r['value'].split(' | '))>1 else f'"{r["key"]}", which means {aloud(steps[0])}' for r in rows[-4:]][::-1]
        more = len(rows)-4
        return f'You taught me {_list(said)}.'+(f' And {more} more in the Memory panel.' if more>0 else '')
    if kind=='places':
        names,more = few([r['key'] for r in rows if r['category'] in ('folders','files')])
        return f'I know where these are: {names}.'+(f' And {more} more in the Memory panel.' if more>0 else '') if names else 'I have not saved any folder or file yet.'
    if kind=='rules':
        rows = [r for r in rows if r['category']=='rules'][-6:]
        return 'For organising: '+_list([r['key'].split(':')[-1]+' files go in '+aloud(r['value']) for r in rows])+'.' if rows else 'You have not given me a rule for files yet.'
    if kind=='tasks':
        import tasks
        names,more = few([s['title'] for s in tasks.skills()] if tasks.has_skills() else [])
        return f'You showed me {names}.'+(f' And {more} more.' if more>0 else '') if names else 'You have not shown me a task yet.'
    wishes = learned.standing_wishes()[::-1]
    return ' '.join(_sentence(_wish(w)) for w in wishes[:4])+(f' And {len(wishes)-4} more in the Memory panel.' if len(wishes)>4 else '') if wishes else 'You have not given me a lasting wish yet.'

PERSONAL = 'And you told me something personal.'
def _about_robin(more=False):
    """What she knows about him, in a few sentences: facts first, the newest first, then how he wants her to be."""
    facts = [r for r in reversed(memory.open_now()) if learned.is_fact(r['text'])]
    hidden = [r for r in facts if discreet.personal(r['text']) is not False]
    facts = [r for r in facts if r not in hidden]
    hint = bool(hidden) and discreet.alone()
    facts.sort(key=lambda r:not re.match(r"(?:i|my|our|we)\b",r['text'].strip(),re.I))          # what is about himself comes before the rest
    left = [('fact',r['text'],r) for r in facts]+[('wish',w,None) for w in learned.standing_wishes()[::-1] if discreet.may(w)]
    if more:
        left = [i for i in memory.last.get('left') or left[FACTS+1:] if i[0]!='fact' and discreet.personal(i[1]) is False or discreet.alone()]
        if not left:
            return 'That was all of it. Tell me more and I know more.'
    if not left:
        return PERSONAL if hint else ''
    now,used,counts = [],0,dict(fact=0,wish=0)
    for item in left:
        size = len(item[1].split())
        if counts[item[0]]>=(FACTS if item[0]=='fact' else 1 if counts['fact'] else 2) or now and used+size>WORDS:
            continue
        now.append(item); used += size; counts[item[0]] += 1
    rest = [i for i in left if i not in now]
    parts,n = [],0
    for what,text,_ in now:
        if what=='wish':
            parts.append(_sentence(('And ' if parts else '')+_wish(text)))
            continue
        fact = _fact(text)
        own = bool(re.match(r"(?:you|your)\b",fact,re.I))
        parts.append(_sentence(fact if own and n!=1 else ('You also told me that ' if n else 'You told me that ')+fact[:1].lower()+fact[1:]))
        n += 1
    memory.shown([r['text'] for k,_,r in now if k=='fact'],[r for k,_,r in now if k=='fact'])
    memory.last['left'] = rest
    retell.left = None
    return ' '.join(parts)+(' '+PERSONAL if hint and not more else '')+(retell.offer() if rest else '')

@jarvis_tool('recall','Tell the user what is remembered, all or about one subject.',schema(about=TEXT,kind=choice(*KINDS)),'low')
async def recall(about='',kind='all'):
    if not memory.on:
        return 'My memory is switched off. You can turn it on in the Memory panel.'
    if kind in KINDS[2:]:
        return _things(kind,learned.rows())
    if not about:
        await discreet.judge([r['text'] for r in memory.everything()[-12:]])
        if said := _about_robin(kind=='more'):
            return said
        if not discreet.alone():
            return 'What you told me stays between us. Ask me again when nobody else listens.'         # also when there is nothing
        taught = learned.rows()
        commands,places = sum(r['category']=='workflows' for r in taught),sum(r['category'] in ('folders','files') for r in taught)
        if commands or places:
            some = _list([f'you taught me {commands} command{"s" if commands>1 else ""}' if commands else '',f'I know where {places} of your folders and files are' if places>1 else 'I know where one of your folders is' if places else ''])
            return f'About you I have nothing saved yet. But {some}. Ask me which ones.'
        return 'You have not asked me to remember anything yet.'+(' But our talks are saved. Ask me: what did we talk about today?' if chronicle.on and chronicle.rows() else '')
    may = memory.open_now()
    rows = [r for r in memory.relevant(about) if learned.is_fact(r['text']) and r in may]
    learnt = learned.matching(about)
    wishes = [r['value'] for r in learnt if r['category']=='preferences' and learned.standing(r['value']) and discreet.may(r['value'])]
    places = [r['key'] for r in learnt if r['category'] in ('folders','files')]
    extra = [_sentence(_wish(w)) for w in wishes[-2:]]+([f'I know where {_list(places[-3:])} {"are" if len(places)>1 else "is"}.'] if places else [])
    extra += [f'"{r["key"]}" is a command you taught me.' for r in learnt if r['category']=='workflows'][:1]
    memory.shown([r['text'] for r in rows[:FACTS]],rows[:FACTS])
    if len(rows)<2:                              # nothing that he asked her to keep, or just one thing: what did he say in our talks?
        found = [r for r in retell.search(about) if not rows or r.text.lower() not in rows[0]['text'].lower() and rows[0]['text'].lower() not in r.text.lower()]
        if not rows and found:
            memory.shown([r.text for r in found if r.kind!='fiction'])
            return ' '.join([retell.said(found),*extra])
        if not rows and not extra:
            return retell.nothing(want=you(about))
    parts = [_sentence(('You also told me that ' if n else 'I remember that ')+_fact(r['text'])) for n,r in enumerate(rows[:FACTS])]
    if len(rows)==1 and rows[0].get('was'):
        was = rows[0]['was'][-1]
        parts.append(f"You corrected that {retell.clock(datetime.fromisoformat(was['until']))}. Before it was: {_fact(was['text'])}.")
    more = len(rows)-FACTS
    return ' '.join(parts+extra)+(f' And {more} more in the Memory panel.' if more>0 else '')

@jarvis_tool('day_agent','Summarise what you asked Maya today or yesterday, from the saved conversations.',schema(day=choice('today','yesterday')),'low')
def day_agent(day='today'):
    date = (datetime.now().astimezone()-timedelta(days=day=='yesterday')).date().isoformat()
    rows = [r for r in journal.day(date) if discreet.alone() or r.get('space')=='public' and discreet.may(r['command'])]
    return dict(day=day,count=len(rows),requests=[r['stamp'][11:16]+' '+r['command'][:120]+(' (failed)' if r['status']!='finished' else '') for r in rows[-60:]])

def parse(text: str):
    return None

