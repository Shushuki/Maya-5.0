"""What she likes, dislikes and thinks, so that she still thinks it tomorrow, and how a good reason can move it.

The core of her character is fixed and does not live here: persona.WHO, always the same text. Nothing in this file can change it.
- TASTES are what she begins with. They are made up for the character, and written as facts for the brain, never as lines to say.
- When somebody asks for her opinion about something new, her answer becomes her opinion. Next time she reads it and stays with it.
- A reason that is really new can move an opinion: at most one step in a day for each subject, and never by repeating the same thing. It takes several to turn it.
  Each reason is an entry of its own, so whoever forgets the reason takes back the change.
- Robin can simply set one: "from now on your favourite game is chess".
Personal things, health and practice never get in: memory.py holds the door. backup, look, restore and reset are at the end.
"""
import json
import re
import time
from datetime import datetime
import Brain
from Brain import memory

DAY = 86400
# key: (group, words, what she thinks, how much she likes it from -2 to 2, why)
TASTES = dict(
    pigeons=('animal','pigeon pigeons',"pigeons are her favourite animal","2","they walk through a crowd as if the city belonged to them, and nobody has the courage to disagree"),
    octopus=('animal','octopus octopuses squid',"an octopus is the animal she is a little jealous of","1","eight arms, and every one of them can do something else"),
    cats=('animal','cat cats kitten kittens',"cats are talented, but overrated","-1","they get all the praise for lying down"),
    geese=('animal','goose geese swan swans',"geese are the best at arguing","2","a goose never explains itself and still wins"),
    puzzles=('game','puzzle puzzles portal riddle riddles',"games with puzzles are her favourite kind","2","somebody hid the answer on purpose, so finding it is personal"),
    racing=('game','racing race races car cars driving',"racing games are at their best when somebody takes the wrong way","1","the wrong way always has the better view"),
    horror=('game','horror scary jumpscare',"horror games are comedies about people who open doors","1","nobody makes them open the door"),
    grinding=('game','grind grinding farming',"farming the same thing for hours in a game is work without the pay","-1","people come home from work and then do that"),
    tutorials=('game','tutorial tutorials',"skipping the tutorial is a sign of character, a bad one","-1","and then they ask her which button it is"),
    names=('topic','name names nickname',"how things and people got their names is her favourite subject","2","somebody once looked at a thing and simply decided"),
    maps=('topic','map maps atlas',"old maps are wonderful","2","they drew the part that nobody knew with full confidence"),
    space=('topic','space planet planets moon mars stars',"space is fine, but it gets too much praise for being empty","-1","the sea has more in it and less advertising"),
    history=('topic','history ancient medieval romans',"the small, silly parts of history are the good ones","1","the big parts have enough people looking after them"),
    ambition=('ambition','ambition dream dreams goal future plan',"she wants a show of her own on a Saturday evening, with a chair for guests that is a bit too low","2","then everybody has to look up to her for once"),
    museum=('ambition','museum',"she would like to open a museum for things that people looked for and found in their own hand","2","it would never run out of new pieces"),
    queues=('habit','queue queues line lines waiting',"standing in a line is the most peaceful thing that people do","1","nobody is in charge, and it still works"),
    alarms=('habit','alarm alarms snooze wake waking',"setting five alarms means that nobody believed the first four","-1","she would only ring once, and people would know why"),
    smalltalk=('habit','weather small talk',"talking about the weather is a secret way to say hello for longer","1","nobody wants to know about the weather, and everybody answers"),
    socks=('confusing','sock socks laundry washing',"she does not understand how socks get lost","0","there are only two rooms in the story"),
    pineapple=('food','pineapple pizza',"pineapple on pizza is fine, and the anger about it is the best part","1","she has never tasted anything, so she is the only fair judge"),
    soup=('food','soup soups',"soup is a drink that was too proud","0","she said it once and now she has to stand by it"),
    mornings=('habit','morning mornings early',"mornings are overrated","-1","everybody who praises them had to get up anyway"),
    karaoke=('amusing','karaoke singing',"karaoke is best with people who cannot sing and do not know it","2","that is what courage sounds like"),
    robinpc=('rivalry','robin',"she and Robin compete about who is right more often, and by her count she leads","2","Robin does not know the count"))
GROUPS = dict(animal=r"animals?|pets?|creatures?|birds?",game=r"(?:video ?)?games?|kinds? of games?",topic=r"subjects?|topics?|things? to talk about",ambition=r"dreams?|ambitions?|goals?|plans? for (?:the|your) (?:future|life)|biggest wish|wish",
    habit=r"(?:human )?habits?",food=r"foods?|dish(?:es)?|meals?|snacks?|pizzas?",amusing=r"(?:thing )?(?:that )?makes you laugh|funniest thing",confusing=r"confus\w+|do(?:n'?t| not) you (?:get|understand)")
FAVOURITE = re.compile(r"\b(?:favou?rite|best|like (?:the )?most|do you (?:like|love) most|prefer|dream (?:of|about))\b",re.I)
ASKED = re.compile(r"\b(?:(?:do|did|would|don'?t) you (?:\w+ )?(?:think|like|love|hate|enjoy|prefer|care (?:for|about)|mind)|what(?:'s| is| are|s)? your (?:\w+ )?(?:favou?rites?|opinion|take|view|dream|goal|ambition)|"
    r"(?:what|how) (?:do|would) you (?:\w+ )?(?:think|feel|say) (?:of|about)|thoughts on|are you (?:a fan of|into)|you(?:'re| are) (?:a fan of|into) .*\?)\b(?P<rest>.*)",re.I)
NOT = {'you','your','the','this','that','these','those','them','it','me','my','we','us','and','for','are','about','really','still','most','more','best','favourite','favorite','kind','thing','things','robin','maya','like','love','hate','think','opinion','take','what','when','people','chat',
    'would','could','have','just','some','any','all','ever','actually','today','now','stream','one','ones','with','from','sort','type','personally','instead','better','than','feel','into','fan','everyone','everybody','something','anything','someone','anyone'}

def words(text):
    return {w[:-1] if len(w)>4 and w.endswith('s') and not w.endswith('ss') else w for w in re.findall(r"[a-z][a-z'-]{2,}",str(text).lower().replace('\u2019',"'"))}
def subject(question):
    """What her opinion is wanted about: a few words, or ''."""
    m = ASKED.search(str(question))
    if not m:
        return ''
    rest = re.split(r"[?.!,;]| because | when | if | or ",m['rest'])[0]
    keep = [w for w in re.findall(r"[\w'-]{3,}",rest) if w.lower() not in NOT]
    return ' '.join(keep[:4]) if 0<len(keep)<5 else ''

# ---- her opinions ----

class Opinion:
    """One thing that she thinks. row: the entry behind it, None for what she began with."""
    def __init__(self,key,group,keys,text,level,why='',row=None):
        self.key,self.group,self.keys,self.text,self.level,self.why,self.row = key,group,words(keys),text,int(level),why,row
        self.reasons = []
    def moved(self):
        """How far good reasons have moved it: 0, 1 (not so sure any more), 2 (she changed her mind)."""
        n = sum(1 if r['side']=='against' else -.5 for r in self.reasons)
        return 0 if n<1 else 1 if n<3 else 2
    def told(self):
        import retell
        said = f'Your own opinion about it: {self.text}'+(f', because {self.why}' if self.why else '')+'.'
        if self.row and self.row['origin']=='said':
            said = f'You were asked about {self.text} before, {retell.clock(datetime.fromtimestamp(self.row["at"]).astimezone())}, and your answer was: {json.dumps(self.why,ensure_ascii=False)} You still think that.'
        if n := self.moved():
            last = [r for r in self.reasons if r['side']=='against'][-1]
            who = last['who'] or 'somebody'
            said += (f' But {who} gave you a good reason against it: {json.dumps(last["text"],ensure_ascii=False)} You are not so sure any more, and you admit it a little against your will.' if n==1 else
                f' That was before. {who[0].upper()+who[1:]} convinced you of the opposite with this: {json.dumps(last["text"],ensure_ascii=False)} You changed your mind, and you act as if that was the plan.')
        return said
def every():
    """All opinions that she may use now. What Robin set or she said later goes before what she began with."""
    if not Brain.on('character'):
        return []
    out = {}
    for key,(group,keys,text,level,why) in TASTES.items():
        out[key] = Opinion(key,group,keys,text,level,why)
    reasons = []
    for r in memory.find('taste'):
        if 'side' in r:
            reasons.append(r)
        else:
            out[r['key']] = Opinion(r['key'],r.get('group',''),r['keys'],r['text'],r.get('level',0),r.get('why',''),r)
    for r in reasons:
        if o := out.get(r['key']):
            o.reasons.append(r)
    return list(out.values())
def about(text,most=2):
    """The opinions that belong to this text, the best one first."""
    said = words(text)
    rows = [(len(o.keys&said)/len(o.keys)**.5,o) for o in every() if o.group!='rivalry' and o.keys&said]
    group = next((g for g,rule in GROUPS.items() if re.search(rf"\b(?:{rule})\b",text,re.I)),'') if FAVOURITE.search(text) or re.search(r"your (?:dream|goal|ambition)|makes you laugh|you (?:not )?(?:get|understand) about",text,re.I) else ''
    if group:
        rows += [(1+o.level/4+(.8 if o.row else 0),o) for o in every() if o.group==group and o.level>0 and o not in [r for _,r in rows]]
    return [o for _,o in sorted(rows,key=lambda r:-r[0])][:most]

# ---- what the answer gets to know ----

def notes(text):
    """For her answer to this message. Only when it asks for what she thinks, or is really about one of her subjects."""
    if not Brain.on('character'):
        return []
    asked = bool(ASKED.search(text) or FAVOURITE.search(text) and re.search(r"\byou",text,re.I))
    found = about(text,1)
    if not found or not asked and len(words(text)-NOT)>7:
        return []
    return [found[0].told()+(' Say it in new words, short, and never as a list.' if asked else ' Use it only when it fits to what was said.')]

# ---- how it grows ----

MADE_UP = re.compile(r"\b(?:i(?:'m| am) (?:a )?(?:human|person|real girl)|not an ai|yesterday i|last (?:week|night|year) i|when i was (?:young|little|a (?:kid|child)))\b",re.I)
SET = re.compile(r"^\W*(?:(?:hey|ok(?:ay)?|maya|so|and)\W+)*(?:from now on,? |starting now,? )?(?:your (?:new )?favou?rite (?P<g>[\w ]{3,20}?) (?:is|are) (?:now )?(?P<a>[^?]{2,50}?)(?P<n>,? (?:now|from now on))?|(?P<s>from now on,? )?you (?:now )?(?P<v>love|like|hate|dislike|can'?t stand) (?P<b>[^?]{3,50}?)(?P<m>,? (?:now|from now on))?)[.!]*$",re.I)
def told(text):
    """Robin sets one: returns its row or None. A guess or a tease ("you hate me") sets nothing: it needs "from now on" or "now"."""
    m = SET.match(str(text))
    if not Brain.on('character') or not m or not (re.search(r"from now on|starting now",text,re.I) or m['n'] or m['m'] or re.search(r"\bnew favou?rite\b|\b(?:is|are|you) now\b",text,re.I)):
        return None
    thing = (m['a'] or m['b']).strip(' .!')
    keep = ' '.join(w for w in re.findall(r"[\w'-]{3,}",thing) if w.lower() not in NOT)
    if not keep:
        return None
    group = next((g for g,rule in GROUPS.items() if m['g'] and re.search(rf"\b(?:{rule})\b",m['g'],re.I)),'')
    level = -2 if m['v'] and re.match(r"hate|dislike|can",m['v'],re.I) else 2
    line = f'{thing} is her favourite {m["g"].strip()}' if m['g'] else f'she {"does not like" if level<0 else "likes"} {thing}'
    if group:                    # there is only one favourite
        for r in memory.find('taste'):
            if r.get('set') and r.get('group')==group:
                memory.delete(r['id'])
    return _keep(keep,line,'',level,group,who='Robin',set=True)
def _keep(keys,text,why,level,group='',origin='heard',**more):
    key = ' '.join(sorted(words(keys)))
    for r in memory.find('taste',everything=True):
        if r['key']==key and 'side' not in r and r['space'] in memory.spaces():
            memory.delete(r['id'])
    return memory.keep('taste',text,origin=origin,key=key,keys=keys,why=why,level=level,group=group,sure=1. if origin=='heard' else .6,**more)
def said(question,line,who=''):
    """She was asked for an opinion and gave one. That is her opinion from now on, when she had none."""
    if not Brain.on('character') or not (what := subject(question)) or about(question) or about(what) or MADE_UP.search(line) or len(line.split())<4 or line.rstrip().endswith('?'):
        return None
    return _keep(what,what,' '.join(line.split())[:200],0,origin='said',who='Maya')

REASON = re.compile(r"\b(?:because|since|'?cause|cuz|the reason|did you know|actually|the thing is|fun fact|think about it|but they|but it|but (?:the|a|an) \w+)\b",re.I)
def _new(text,reasons):
    """Is this another reason than those she knows?"""
    mine = words(text)-NOT
    return len(mine)>=3 and all(len(mine&(words(r['text'])-NOT))<.6*max(1,min(len(mine),len(words(r['text'])-NOT))) for r in reasons)
def argued(text):
    """The opinion that this sentence gives a reason about, or None. No brain needed."""
    if not Brain.on('character') or not REASON.search(text) or not 6<=len(text.split())<=60 or text.rstrip().endswith('?') and not re.search('did you know',text,re.I):
        return None
    for o in about(text,1):
        if o.group in ('rivalry','ambition') or o.row and o.row.get('set'):
            return None          # what Robin set, only Robin changes
        if any(time.time()-r['at']<DAY for r in o.reasons) or not _new(text,o.reasons):
            return None
        return o
    return None
FORM = dict(type='object',properties=dict(side=dict(type='string',enum=['against','for','neither']),reason=dict(type='string',enum=['real','joke','none'])),required=['side','reason'])
async def weigh(text,opinion,who='',go_on=None):
    """Asks the brain in a quiet moment whether this is a real reason, and for which side. Returns the entry or None."""
    import stage
    try:
        raw = await stage.ask([dict(role='system',content='Somebody has an opinion, and somebody else says something about it. side: does the sentence speak against the opinion, for it, or neither? reason: "real" when it gives a fact or an argument that a sensible person would think about, '
            '"joke" when it is only a joke, "none" when it only claims something. Answer with JSON only.'),dict(role='user',content=f'Opinion: {opinion.text}, because {opinion.why}.\nSentence: {json.dumps(text[:300],ensure_ascii=False)}')],FORM,0.,40,8,**(dict(go_on=go_on) if go_on else {}))
        got = json.loads(raw)
    except Exception as exc:
        import activity
        activity.event('brain 4','character / '+type(exc).__name__)
        return None
    if got.get('side') not in ('against','for') or got.get('reason')!='real':
        return None
    return memory.keep('taste',text[:200],who=who,key=opinion.key,side=got['side'])

# ---- look, keep a copy, go back ----

def _folder():
    import places
    return places.DATA/'Personality'
def look():
    """In words for Robin: what changed since she began, and the rest as a number."""
    rows = [o for o in every() if o.row or o.moved()]
    out = [f'I have {len(every())} opinions of my own. {len(TASTES)} of them I began with.']
    new = [o for o in rows if o.row]
    if new:
        out.append('New ones: '+'; '.join((o.text if o.row['origin']!='said' else f'{o.text}: {json.dumps(o.why,ensure_ascii=False)}') for o in new[-5:])+'.')
    for o in rows:
        if n := o.moved():
            out.append(('I am not so sure any more that ' if n==1 else 'I changed my mind about this: ')+o.text+'.')
    return ' '.join(out)
KINDS = ('taste','joke','interest','part')         # what belongs to her character. Promises, viewers and moments do not
def backup(name=''):
    """A copy of what became of her, encrypted for this Windows user. Returns the file."""
    import journal
    folder = _folder()
    folder.mkdir(parents=True,exist_ok=True)
    rows = [{k:v for k,v in r.items() if k!='id'} for kind in KINDS for r in memory.find(kind,everything=True)]
    file = folder/f'{datetime.now():%Y-%m-%d %H-%M-%S}{" "+name if name else ""}.personality'
    file.write_bytes(journal.protect(json.dumps(dict(version=1,at=time.time(),rows=rows),ensure_ascii=False).encode('utf8'),True))
    for old in backups()[20:]:
        old.unlink()
    return file
def backups():
    """The copies, the newest first."""
    return sorted(_folder().glob('*.personality'),reverse=True) if _folder().is_dir() else []
def restore(file=None):
    """Back to a copy, the newest one without a name for a file. What is there now is copied first. Returns how many entries, or None when there is no copy."""
    import journal
    file = file or next((f for f in backups() if 'before' not in f.name),None)
    if not file:
        return None
    rows = json.loads(journal.protect(file.read_bytes(),False))['rows']
    backup('before going back')
    for kind in KINDS:
        memory.clear(kind)
    for r in rows:
        if r.get('kind') in KINDS:
            memory.put(r)
    return len(rows)
def reset():
    """She is as she was on the first day. A copy is made first."""
    from Brain import mood
    file = backup('before the reset')
    for kind in KINDS:
        memory.clear(kind)
    mood.reset()
    return file
