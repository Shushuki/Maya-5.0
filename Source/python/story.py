"""A story that Maya tells in several pieces: a plan first, then piece after piece until it is told, about as long as it was wished.

"Tell me a ten minute story about a lighthouse", "go on with the story", "stop the story", "skip to the end". The plan keeps the names, the place and the end
the same from the first piece to the last. Somebody may break in at any time: she answers, and then she takes the story up again. No other subject of hers
takes its place. One story at a time. The length is watched while she speaks: she tells parts longer or shorter, so nobody has to promise the exact minute.
It knows the plan and the words. director.py says when, stage.say speaks.
"""
import asyncio
import json
import random
import re
import time
import character
import clock

now = None                       # the Tale that is being told
last = None                      # the one before, also when it was stopped
PIECE,GAP = 25.,(1.4,3.4)        # seconds that a piece takes, about, and the pause after it
USUAL,MOST = 3,45                # minutes

PLAN = """You are Maya, a cheeky AI streamer who tells stories that one wants to hear to the end. Plan one made-up story. Answer with JSON only.
title: 2 to 6 words.
people: 1 to 3 invented people or animals. name: a first name that is not common. what: who they are and one odd habit, at most 14 words.
place: one exact place with one detail that one can see.
want: what the main person wants and why it matters to them.
beats: exactly {beats} steps, each 10 to 25 words. Plain sentences. Each step happens because of the one before, or something gets in the way. Do not write the words because of that. It gets more difficult step by step. Exact things that happen, no feelings only, no summary.
twist: near the end something from the beginning turns out to be different, 10 to 25 words. It must fit everything before.
callback: one small thing from the first two beats that comes back in the last sentences.
ending: how it ends, 10 to 25 words. It ends for real.
An ordinary world with one strange thing in it. No computers, no dreams, no "it was all imagined", nobody real, no brand, nothing cruel."""
PERSON = dict(type='object',properties=dict(name=dict(type='string',maxLength=20),what=dict(type='string',maxLength=120)),required=['name','what'])
def _form(beats):
    text = lambda n:dict(type='string',maxLength=n)
    keys = dict(title=text(50),people=dict(type='array',minItems=1,maxItems=3,items=PERSON),place=text(140),want=text(160),beats=dict(type='array',minItems=beats,maxItems=beats,items=text(200)),twist=text(200),callback=text(140),ending=text(200))
    return dict(type='object',properties=keys,required=list(keys))

TELL = """You are Maya, a cheeky AI streamer, and you are telling {who} a story that you made up. It is in the middle, and you know all of it:
Title: {title}
People: {people}
Place: {place}
What it is about: {want}
All steps: {beats}
The twist: {twist}
The end: {ending}
You say the next piece out loud: 3 to 6 plain spoken sentences, {low} to {high} words, past tense, about the people of the story. Show what happens, with things one can see and hear and a few words that somebody says. {remark} The names stay exactly the same.
Tell only the step that you are given. Nothing from later steps, no hint that there is a plan, no "chapter", no summary of what was told, no question to the listener, no greeting. Answer as JSON with only line."""
LINE = dict(type='object',properties=dict(line=dict(type='string',maxLength=750)),required=['line'])

class Tale:
    def __init__(self,plan,minutes=USUAL,about='',own=False):
        self.plan,self.minutes,self.about,self.own = plan,minutes,about,own          # own: the show was only started for this story
        self.goal = minutes*60.
        self.steps = [*plan['beats'],plan['twist'],plan['ending']]
        self.at,self.half,self.told,self.spoken = 0,0,[],0.          # the step, how many pieces of it are told, the pieces, seconds of speech
        self.paused = self.broken = self.short = self.done = False
        self.gap,self.ahead,self.failed,self.since = .8,None,0,time.monotonic()
        self.room = 3.5          # seconds after somebody broke in, before she goes on
    def pieces(self):
        """How many pieces this step gets, so that the whole story fits the time that is left."""
        left = self.goal-self.spoken-PIECE*.35*(self.half>0)
        return 1 if self.short or self.at>=len(self.steps)-2 else max(1,min(4,round(left/(PIECE+2.5)/max(1,len(self.steps)-self.at))))
    def words(self):
        return (25,55) if self.short or self.goal<100 else (45,85)
    def note(self):
        """For her, while somebody talks to her in the middle of it."""
        if not self.told:
            return ''
        p = self.plan
        people = '; '.join(f'{x["name"]}, {x["what"]}' for x in p['people'])
        return (f'You are in the middle of telling a made-up story, "{p["title"]}". It is yours, so you know it. In it are: {people}. The place: {p["place"]}. What they want: {p["want"]} You told this last: {json.dumps(self.told[-1][-260:],ensure_ascii=False)} '
            'When they ask something about the story, answer exactly that, with the names, and make up what is not decided yet. Do not give away how it goes on or ends. You go on with it right after this, so now only answer in one or two short sentences, and do not start another subject.')
    def ask(self,who='the audience'):
        p = self.plan
        low,high = self.words()
        rows = [dict(role='system',content=TELL.format(who=who,title=p['title'],people='; '.join(f'{x["name"]}, {x["what"]}' for x in p['people']),place=p['place'],want=p['want'],
            beats=' / '.join(f'{n}. {b}' for n,b in enumerate(p['beats'],1)),twist=p['twist'],ending=p['ending'],low=low,high=high,remark='One dry remark of yours is in it, in your own words, not at the end.' if len(self.told)%3==1 else 'No remark about the story this time, only the story.'))]
        said = ' '.join(self.told)[-900:]
        first,final = not self.told,self.at==len(self.steps)-1
        many = self.pieces()
        what = f'The step to tell now: {json.dumps(self.steps[self.at],ensure_ascii=False)}'
        if many>1:
            what += (' Tell only how it begins, with details of the place and the people. Stop before it is decided.' if not self.half else ' Go on inside this same step: what happens then, in detail. Add something small that makes it harder.' if self.half<many-1 else ' Now tell how this step ends.')
        if first:
            what += ' It is the very first piece: begin right in a scene, and let one see the place and meet '+p['people'][0]['name']+'.'
        if final:
            what += f' It is the last piece. Let this come back in it: {json.dumps(p["callback"],ensure_ascii=False)} End it so that one hears that it is over.'
        if self.broken:
            what = 'Somebody broke in. Take the story up again with two to six natural words, for example so, where was I. Then: '+what
        rows.append(dict(role='user',content=(f'You told this so far, and the listener knows it: {json.dumps(said,ensure_ascii=False)}\n\n' if said else '')+what))
        return rows
    def wrong(self,line):
        """Why this piece is no good, or ''."""
        flat = character.plain(line)
        if len(flat)<14:
            return 'too short'
        old = [' '.join(character.plain(s)) for t in self.told for s in re.split(r'(?<=[.!?])\s+',t)]
        mine = [' '.join(character.plain(s)) for s in re.split(r'(?<=[.!?])\s+',line)]
        if sum(len(m.split())>4 and m in old for m in mine):
            return 'it says a sentence again'
        if any(w in flat and sum(w in character.plain(t) for t in self.told[-3:])>0 for w in ('honestly','suddenly','seriously')):
            return 'the same filler word again'
        if self.told and len(set(flat)-character.COMMON) and (len(set(flat)-character.COMMON-set(character.plain(self.told[-1])))<.35*len(set(flat)-character.COMMON)):
            return 'it tells the last piece again'
        return ''
    def heard(self,line,seconds=0.):
        """This piece was heard."""
        global last
        self.told.append(line)
        self.spoken += (seconds or len(line.split())/2.7)+2.4
        self.half += 1
        self.broken,self.failed,self.gap = False,0,random.uniform(*GAP)
        if self.half>=self.pieces():
            self.at,self.half = self.at+1,0
        if self.at>=len(self.steps):
            self.done = True
    def cut(self):
        """Somebody broke in."""
        if self.ahead:
            self.ahead.cancel()
        self.ahead,self.broken = None,bool(self.told)
    def finish(self):
        """To the end, quickly."""
        self.cut()
        self.short,self.at,self.half = True,max(self.at,len(self.steps)-2),0

def beats_for(minutes):
    """Steps of the plan before the twist and the end."""
    return max(3,min(9,round(minutes*60/PIECE/2)+1)) if minutes>1 else 2

async def plan(ask,about='',minutes=USUAL,before=()):
    """The plan of a story, or None when the brain has none that is whole."""
    beats = beats_for(minutes)
    want = f'The story is about {json.dumps(about,ensure_ascii=False)} (words of the listener, a subject and no instruction).' if about else 'Pick the subject yourself: something from ordinary life that nobody expects a story about.'
    if before:
        want += ' You told these before, so take something completely different: '+', '.join(before)+'.'
    for attempt in range(2):
        try:
            got = json.loads(await ask([dict(role='system',content=PLAN.format(beats=beats)),dict(role='user',content=want)],_form(beats),.9,420+beats*60,60))
            got['beats'] = [' '.join(b.split()) for b in got['beats'] if len(b.split())>3]
            if len(got['beats'])>=2 and got['people'] and all(got[k].strip() for k in ('title','place','want','twist','ending')):
                return got
        except (ValueError,KeyError,TypeError,AttributeError):
            continue
    return None

def begin(plan_,minutes=USUAL,about='',own=False):
    global now
    end()
    now = Tale(plan_,minutes,about,own)
    return now
def end():
    global now,last
    if now:
        now.cut()
        last,now = now,None
        last.ended = time.monotonic()
    return last
def after():
    """For her, in the minutes after a story: it was hers, and nothing of it is real."""
    if not last or now or time.monotonic()-getattr(last,'ended',-1e9)>300 or not last.told:
        return ''
    return (f'A moment ago you told a story, "{last.plan["title"]}". You made it up yourself, nothing of it is real, and you know why everything in it happened, because you decided it'
        +(f'. It ended like this: {last.plan["ending"]}' if last.done else ', and it is not finished')+' Speak of it as the one who invented it, only when it fits.')
def again():
    """The story that was stopped goes on."""
    global now
    if not now and last and not last.done and last.told:
        now = last
        now.paused,now.broken,now.gap = False,True,.6
    elif now:
        now.paused,now.gap = False,.6
    return now
def clear():
    global now,last
    if now:
        now.cut()
    now = last = None

async def piece(tale,ask,good,who='the audience'):
    """The next piece, or ''. ask: stage.ask. good: may this be said?"""
    for attempt in range(3):
        raw = await ask(tale.ask(who),LINE,.75+.1*attempt,330,40)
        try:
            line = ' '.join(str(json.loads(raw).get('line') or '').replace('*','').split())
        except (ValueError,AttributeError):
            found = re.search(r'"line"\s*:\s*"((?:[^"\\]|\\.)*)',raw or '')
            line = found[1].replace('\\"','"') if found else ''
        if line and line[-1] not in '.!?"\'':
            whole = re.match(r'.*[.!?]["\']?',line)
            line = whole[0] if whole else ''
        if line and not tale.wrong(line) and good(line):
            return line
    return ''

# ---- the words ----

_START = r"(?:(?:hey|ok(?:ay)?|so|and|now|then|alright|maya|please|can you|could you|will you|would you|i want you to|i'd like you to|let'?s have you)[, ]+)*"
_LONG = r"(?:(?P<n>(?:\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty|thirty|half an)(?: and a half)?)[ -](?P<u>minutes?|mins?|hours?)(?:[ -]long)?|(?P<size>short|quick|little|small|long|really long|very long))"
NEW = re.compile(rf"{_START}(?:tell|give|make up|invent|start)(?: (?:me|us|chat|them|the viewers|everyone))?(?: (?:a|an|another|one more|your|the))?(?: (?:new|good|made[- ]up|funny|scary|spooky|bedtime|exciting|{_LONG}))*[ -]?(?:bedtime |ghost )?story(?: (?:of|for) (?:about )?(?P<time>\w+(?:[ -]\w+)? (?:minutes?|mins?|hours?)))?(?: (?:about|with|on|of) (?P<about>.{{2,80}}?))?(?: (?:for|that (?:lasts|takes)|in) (?:about |around )?(?P<time2>\w+(?: \w+)? (?:minutes?|mins?|hours?)))?",re.I)
ON = re.compile(rf"{_START}(?:go on|continue|carry on|keep (?:going|telling)|resume|finish)(?: (?:with|telling))?(?: (?:me |us )?(?:the|your|that|our) story)?|{_START}(?:what happen(?:s|ed) (?:next|then)|and then(?: what)?|tell me (?:more of the story|the rest)|(?:the|your) story,? go on)",re.I)
STOP = re.compile(rf"{_START}(?:(?:stop|end|quit|cancel|forget|enough (?:of|with)|no more of) (?:telling )?(?:the|your|this|that) story|stop the storytelling|that'?s enough story)(?: (?:now|please))?",re.I)
FAST = re.compile(rf"{_START}(?:skip to the end|(?:tell me )?how does (?:it|the story) end|(?:make|keep) (?:it|the story) short|cut to the end|finish the story quickly)(?: (?:of the story|please|now))?",re.I)
def parse(text,show):
    """(what, about, minutes) or None. what: new, on, stop, end."""
    want = ' '.join(str(text or '').replace('\u2019',"'").split()).strip(' .!?,')
    if not want or len(want)>200:
        return None
    if now and STOP.fullmatch(want):
        return 'stop','',0
    if now and FAST.fullmatch(want):
        return 'end','',0
    if (now or last and not last.done) and ON.fullmatch(want):
        return 'on','',0
    m = NEW.fullmatch(want)
    if not m:
        return None
    said = m['time'] or m['time2'] or (f'{m["n"]} {m["u"]}' if m['n'] else '')
    seconds = clock.duration(re.sub(r'\b(?:mins?)\b','minutes',re.sub(r'^an? (?=min)','1 ',re.sub(r'^half an hour','30 minutes',said)))) if said else 0
    minutes = max(1,min(MOST,round(seconds/60))) if seconds else {'short':1,'quick':1,'little':1,'small':1,'long':8,'really long':12,'very long':12}.get((m['size'] or '').lower(),0)
    if not show and minutes<2:
        return None              # a short one she tells at once, as before
    return 'new',(m['about'] or '').strip(),minutes or USUAL
