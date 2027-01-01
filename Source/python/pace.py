"""When Maya goes on by herself while only Robin is there, and when she better says nothing. Advice for director.py: no clock, no brain, no voice.

With a full chat flow.py is enough. With one person it is a talk between two, and what counts there is what was said last:
- Her own line tells it: is the thought finished, is there more to say, or does she wait for an answer (then, next, worth from director.think).
- Robin tells it: long answers and questions keep a talk alive, "ok" and silence make her quieter. Each line of hers that nobody answers does too.
- She speaks by herself only for a reason. To say nothing is a real choice, and it is written down with its reason, so it is no riddle later.
"""
import places
import re
import time
from collections import Counter,deque
from dataclasses import dataclass
from itertools import takewhile
from pathlib import Path
import flow

LOG = places.LOGS/'maya_pace.log'
VIEWERS = 240                    # seconds without a viewer: then it is a talk between two
MOST = 40                        # with Robin there she never decides to be silent for longer than this at once
THEN = ('done','more','waits')

@dataclass
class Talk:
    """How the talk with Robin goes at this moment."""
    engaged: float = .5          # 0: does not want to talk now, 1: in the middle of it
    alone: int = 0               # lines of her own since Robin said something
    since: float = 1e9           # seconds since that
    asked: int = 0               # questions of hers since then
    brief: bool = False          # Robin answers in a few words, so they are busy or tired

# Robin says that there is little room for talk now
CALM = re.compile(r"\b(?:tired|exhausted|drained|sleepy|worn out|long day|slow (?:tonight|today)|busy|working on|i'?m (?:fixing|working|cooking|reading|writing|studying|eating)|in a (?:call|meeting)|one sec|(?:give me )?a (?:sec|second|minute|moment)|brb|be right back|headache|need (?:a break|quiet|to (?:focus|think|concentrate)))\b",re.I)
def read(turns,now,who='Robin'):
    """turns: the last ones of this show, the oldest first, with .at, .who ('' is Maya) and .text."""
    rows = [t for t in turns if now-t.at<900]
    last = next((n for n in range(len(rows)-1,-1,-1) if rows[n].who==who),None)
    if last is None:
        own = [t for t in rows if not t.who]
        return Talk(.45,max(0,len(own)-1),1e9,sum('?' in t.text for t in own))
    after = [t for t in rows[last+1:] if not t.who]
    mine = [(n,t) for n,t in enumerate(rows) if t.who==who and now-t.at<420]
    score,since,brief = .5,now-rows[last].at,False
    if mine:
        words = [len(t.text.split()) for _,t in mine[-4:]]
        score += .12*min(2,len([t for _,t in mine if now-t.at<180])-1)
        score += .16 if sum(words)/len(words)>=8 else 0.
        brief = len(words)>1 and sum(words)/len(words)<4
        score -= .3 if brief else .1 if sum(words)/len(words)<4 else 0.
        score += .1 if '?' in mine[-1][1].text else 0.
        score -= .1 if words[-1]<=2 and '?' not in mine[-1][1].text else 0.
        score -= .3 if any(CALM.search(t.text) for _,t in mine[-4:]) else 0.
        slow = [rows[n].at-rows[n-1].at for n,_ in mine[-4:] if n and not rows[n-1].who]          # how long her last lines waited for an answer
        if slow:
            score += .1 if sum(slow)/len(slow)<12 else -.1 if sum(slow)/len(slow)>45 else 0.
    score -= .17*max(0,len(after)-1)+(.15 if since>180 else 0.)+(.15 if since>420 else 0.)
    return Talk(min(1.,max(0.,score)),max(0,len(after)-1),since,sum('?' in t.text for t in after),brief)

def invited(talk):
    """"Entertain me": somebody who asked for that and then says nothing is listening. Short answers still count."""
    if not talk.brief and talk.engaged<.45 and talk.alone:
        talk.engaged = .45
    talk.alone = min(talk.alone,1)
    return talk

class Together(flow.Flow):
    """The flow of a show with Robin. When viewers write it is the usual one."""
    def __init__(self,rng=None):
        super().__init__(True,*([rng] if rng else []))
        self.out = {}            # then, next and worth of the line that she says now
        self.talk = Talk()
        self.why = ''            # the reason for what choose() picked, for the log
        self.held = None
    def _pause(self):
        """After a finished thought. An engaged Robin gets a lively partner, somebody who works gets peace."""
        e,r = self.talk.engaged,self.rng
        low,high,mostly = (6,18,9) if e>=.68 else (11,28,16) if e>=.38 else (20,38,28)
        import desk
        return min(MOST*max(1.,desk.calm()),r.triangular(low,high,mostly)*desk.calm()*(1+.15*min(4,self.talk.alone)))
    def after(self,kind,line,look,kind_=False):
        if not look.pair:
            self.out = {}
            return super().after(kind,line,look,kind_)
        out,self.out = self.out,{}
        self.beats = self.beats+1 if kind=='go_on' else 1
        self.did.append(kind)
        self.said += 1
        self.dry = 0
        asks = '?' in line
        then,worth = out.get('then',''),out.get('worth',2)
        chance = 0.
        if not asks and not kind_ and not look.event and self.beats<flow.BEATS:
            chance = {3:.85,2:.5}.get(worth,.1) if then=='more' and out.get('next') else .06 if then else .2
            chance *= .55 if self.talk.engaged<.3 or self.talk.alone>2 else 1.
            chance *= .7 if self.beats>1 or kind=='answer' else 1.       # after an answer it is Robin's turn first
        self.more = self.rng.random()<chance
        self.seed = out.get('next','') if self.more else ''
        if self.more:
            self.gap = self.rng.uniform(.8,2.6)+(.8 if kind=='answer' else 0)+(.7 if len(line.split())>24 else 0)
            why = 'has more to say'
        elif asks:
            self.gap = self.rng.uniform(13,24)*(1.4 if self.talk.engaged<.38 else 1)
            why = 'asked something and listens'
        elif kind_:
            self.gap,why = self.rng.uniform(40,80),'something hard, so room'
        else:
            self.gap,why = self._pause(),'the thought is finished'
        note(f'said ({kind}) / waits {self.gap:.0f} s / {why} / engaged {self.talk.engaged:.1f}, alone {self.talk.alone}')
        return self.more
    seed = ''
    def failed(self,kind='',why=''):
        super().failed(kind)
        if self.pair:
            wait = min(MOST,self._pause()*(.6 if self.dry<2 else 1.3))
            self.gap = self.silent+wait
            note(f'chose silence for {wait:.0f} s / {why or "no line that was worth it"}'+(f' ({kind})' if kind else ''))
    pair = False
    silent = 0.
    def choose(self,look):
        self.pair,self.silent = look.pair,look.silent
        if not look.pair or look.event or look.due or look.waiting:
            return super().choose(look)
        if look.typing:
            return 'listen'
        if self.more:
            return 'go_on' if look.silent>=self.gap else 'wait'
        if min(look.silent,look.quiet)<self.gap:
            return 'listen' if look.asked else 'wait'
        t = self.talk
        ways = dict(go_on=(3.2*t.engaged+.4 if self.beats<flow.BEATS+1 else .4) if look.topic else 0,back=2. if look.parked else 0,start=2.4 if look.item else 0,
            change=1.8,ask=(1.1 if t.engaged>=.45 else .3) if not t.asked and t.alone<2 else 0,look_up=1.5 if look.look else 0,
            wait=(.7+.8*min(3,t.alone)+(1. if t.engaged<.3 else 0))*.4**len(list(takewhile(lambda w:w=='wait',reversed(self.did)))))      # silent for long, but not for ever
        if list(self.did)[-2:]==['go_on','go_on']:
            ways['go_on'] *= .2          # not the same subject a third time without an answer
        for way in list(ways):
            if way!='wait' and way in list(self.did)[-2:]:
                ways[way] *= .35
            if way in ('ask','look_up','back') and way in self.did:
                ways[way] *= .3
        way = self.rng.choices(list(ways),list(ways.values()))[0]
        if way=='wait':
            self.did.append('wait')
            self.gap = look.silent+self._pause()
            note(f'chose silence / {"nobody answered the last lines" if t.alone>1 else "Robin seems busy" if t.engaged<.3 else "a pause fits here"} / looks again in {self.gap-look.silent:.0f} s')
        else:
            note(f'has a reason: {REASONS[way]} / after {look.silent:.0f} s of silence')
        return way

REASONS = dict(go_on='something about the subject was left out',back='a thought that was interrupted',start='a subject of her own',change='a new idea',ask='wants to know something',look_up='curious about something real')

# ---- bad habits ----

# Empty small talk, in any wording that a small brain falls back on
EMPTY = re.compile(r"\b(?:how(?:'s| is| are) (?:you|it|your (?:day|night|evening|week)|things)(?: (?:going|doing|been|so far|today|tonight))*\s*\?|how (?:do|did) you feel(?: today)?\s*\?|what(?:'s| is) (?:up|new|on your mind)|what are you (?:up to|doing|thinking(?: about)?)(?: right now| now| today)?\s*\?|(?:are )?you (?:still )?there\s*\?|penny for your thoughts|tell me (?:about your day|something about you\w*)|anything (?:new|interesting|exciting))",re.I)
QUIET = re.compile(r"\b(?:silen(?:ce|t)|(?:so|too|very|really|awfully|suspiciously|gone|got|been|being|went|you'?re) quiet|not (?:saying|answering|talking)|no (?:answer|reply|response)|ignor(?:e|ed|ing) me|still (?:there|here|with me|listening)\s*\?|cat got your tongue|nobody (?:is )?(?:answers?|talking|answering)|say something)\b",re.I)
# Robin owes her nothing: no blame for being slow, short, tired or away
BLAME = re.compile(r"\b(?:(?:stuck|sit(?:ting)?|sat|been|kept|keep(?:ing)?|make|making|made|left) (?:\w+ ){0,4}wait(?:ing)?\b|waiting (?:here )?for you|(?:my|our) time is|keep up with (?:me|my)|(?:on|to) (?:a|the) shelf|(?:it(?:'s| is)|you(?:'re| are)) (?:\w+ ){0,3}rude|least you (?:can|could)|heavy lifting|non-?committal|(?:you )?never (?:listen|answer)|pay(?:ing)? attention to me|slow version|least amount of|lucky i'?m)",re.I)
ABSENT = re.compile(r"\brobin(?:'s (?!(?:right|wrong)\b)| (?:is|was|has|had|put|does|did|said|says|wants?|likes?|thinks|never|always|keeps|made|bought|left|might|would|will)\b)",re.I)
CROWD = re.compile(r"\b(?:chat|viewers?|you (?:guys|all)|y'?all|everyone|everybody (?:here|watching|in here)|audience|subscribers?|(?:the|this|our|my) stream|type (?:1|one)|folks|ladies)\b",re.I)
ASKED = re.compile(r"^(?:(?:so|and|but|okay|ok|wait|then|now|tell me|be honest|honestly|robin)[, ]+)*(?P<q>what(?:'s)?|why|how|when|where|who|which|do|does|did|is|are|was|were|would|could|can|should|have|has|will|if)\b(?: (?P<n>\w+))?(?: (?P<m>\w+))?",re.I)
# Nobody told her whether Robin is a he or a she
GUY = re.compile(r"\byou(?:'re| are|'d be| were)? (?:\w+ ){0,3}?(?:the|a|an|that|my) (?:\w+ ){0,3}?(?:guy|man|dude|bro|boy|girl|woman|lady|king|queen)\b|\b(?:mister|sir|madam|ma'am)\b|\brobin\b[^.!?]*\b(?:he|she|his|him|her|hers|himself|herself)\b",re.I)
def question(text):
    """What sort of question it is: "do you ever", "what would you", or ''."""
    rows = [s for s in re.split(r'(?<=[.!?])\s+',text) if s.rstrip('"\'').endswith('?')]
    m = ASKED.match(rows[-1]) if rows else None
    return ' '.join(w.lower() for w in (m['q'],m['n'],m['m']) if w) if m else 'other' if rows else ''
def opening(text):
    return ' '.join(re.findall(r"[a-z']+",text.lower())[:2])

def habit(line,before,remarks=0,pair=False,about=''):
    """(how bad, why) when the line falls into a habit, or (0, ''). before: her last lines, the newest last. remarks: how often she already spoke about the silence."""
    if EMPTY.search(line) and not EMPTY.search(about):
        return .9,'that is empty small talk. Say something that you really think, or ask about one exact thing'
    if pair and QUIET.search(line) and not QUIET.search(about) and remarks:
        return .9,'do not talk about the silence. Nobody has to answer you'
    if pair and CROWD.search(line) and not CROWD.search(about):
        return .85,'there is no chat and no stream here, only Robin and you. Talk to Robin'
    if pair and ABSENT.search(line):
        return .7,'Robin is the one you talk to. Say you'
    if pair and BLAME.search(line):
        return .86,'do not blame Robin for being slow, short, tired or away. Robin owes you nothing'
    if pair and GUY.search(line):
        return .85,'you do not know whether Robin is a man or a woman. Say Robin, you or they'
    last = list(before)[-7:]
    first = opening(line)
    if first and Counter(map(opening,last))[first]>=(1 if first==opening(last[-1] if last else '') else 2):
        return .58,f'you began your last lines with "{first}" too. Begin in another way'
    import character
    new = character.subjects(line)
    for b in last[-4:]:
        if new and len(new&character.subjects(b))>=max(1,.6*len(new)):
            return .66,'you said nearly that a moment ago. Say something new about it, or something else'
    kind = question(line)
    if kind and kind!='other' and kind in [question(b) for b in list(before)[-8:]]:
        return .62,'you asked the same sort of question a moment ago. No question this time'
    return 0.,''

# ---- the log ----

_said = deque(maxlen=200)        # the same rows for the tests
def note(text):
    """Times, choices and reasons only, never a word of what somebody said."""
    _said.append((time.monotonic(),text))
    try:
        import viewers
        viewers.room_for(LOG)
        with LOG.open('a',encoding='utf-8') as f:
            f.write(time.strftime('[%H:%M:%S] ')+text+'\n')
    except (OSError,ImportError):
        pass
