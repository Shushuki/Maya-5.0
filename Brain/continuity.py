"""Her sense of time: how long you two are at it, how long Robin was away, what she asked already, and what somebody wanted to come back to.

Only the clock of this PC and what was really said count. Between two sessions there is nothing, and she says so when somebody asks.
What Robin wants to come back to is kept with a time ("I try the new wheel tomorrow"). When that time is over, she may ask about it once, in a quiet moment. When Robin
spoke about it already, or when it is too late, it is gone without a word.
"""
import json
import re
import time
from datetime import datetime,timedelta
import Brain
from Brain import memory

HOUR,DAY = 3600,86400
LEFT = 1500                      # seconds without a word of Robin's: then it counts as being away
began = time.time()              # of this start of the program
_talk = None                     # when this stretch of talk began
_last = None                     # when Robin said something last
_away = 0.                       # how long Robin was away before this stretch of talk
_told = False                    # was that already said in this stretch?

def _now():
    return time.time()
def heard(text=''):
    """Robin said or wrote something to her. Not called for the health log."""
    global _talk,_last,_away,_told
    if not Brain.on('continuity'):
        return
    now = _now()
    before = _last or memory.state('last')
    if _talk is None or now-(_last or 0)>LEFT:
        _talk,_told = now,False
        _away = max(0.,now-before) if before else 0.
    if _last is None:
        memory.tidy()
    if _last is None or now-(memory.state('last') or 0)>30:
        memory.state('last',now)
    _last = now
def spell(seconds):
    """'about two hours', the way one says it."""
    m = max(0,seconds)/60
    if m<1.5:
        return 'about a minute' if m>.7 else 'less than a minute'
    if m<50:
        n = round(m) if m<10 else round(m/5)*5
        return f'about {n} minutes'
    if m<80:
        return 'about an hour'
    if m<105:
        return 'about an hour and a half'
    h = m/60
    if h<22:
        return f'about {round(h)} hours'
    d = h/24
    return 'about a day' if d<1.5 else f'about {round(d)} days' if d<13 else f'about {round(d/7)} weeks' if d<60 else f'about {round(d/30)} months'
def _clock(at):
    import retell
    return retell.clock(datetime.fromtimestamp(at).astimezone(),datetime.fromtimestamp(_now()).astimezone())
def lasted():
    """Seconds of this stretch of talk."""
    return _now()-_talk if _talk else 0.

# ---- questions about time: the program knows, she says it ----

_PRE = r"^\W*(?:(?:hey|hi|so|ok(?:ay)?|and|well|maya|tell me|do you know|can you tell me|remember)\W+)*"
ASKS = dict(
    long=re.compile(_PRE+r"how long (?:have|has|did|are|were) (?:we|i|you|this (?:talk|session|stream|show|conversation)|the (?:stream|show))(?: two)?(?: been)?(?: (?:already|now))?(?: (?:talk\w*|chat\w*|going|on(?:line)?|live|stream\w*|awake|running|at (?:it|this)|here|play\w*|practi\w*|together|last\w*|up|doing this))*(?: (?:already|now|so far|for|today|together|with (?:me|you)))*\W*$",re.I),
    away=re.compile(_PRE+r"(?:how long (?:was i|have i been|did i stay|were you) (?:gone|away|off|out|alone|asleep|waiting)|how long (?:has it been|is it|was it) since (?:we (?:last )?(?:talked|spoke|chatted)(?: last)?|i was (?:here|gone)(?: last)?|(?:our|the) last (?:talk|chat|session))|when (?:did we|have we|was the last time we|did i) (?:last )?(?:talk\w*|speak|spoke\w*|chat\w*|see each other|talk to you)(?: last)?|when was i (?:last )?here(?: last)?|when was (?:our|the) last (?:talk|chat|session|conversation))(?: for| already| now)*\W*$",re.I),
    between=re.compile(_PRE+r"what (?:did you do|have you (?:been doing|done)|were you doing|was it like)(?: all (?:day|night|this time))? (?:while|when|as) (?:i|we) (?:was|were) (?:gone|away|asleep|sleeping|off|out|not here|at work)\W*$",re.I),
    asked=re.compile(_PRE+r"(?:did(?: ?n'?t)?|have(?: ?n'?t)?) you (?:not )?(?:already |just )?ask(?:ed)? (?:me )?(?:that|this)(?: (?:already|before|earlier|yesterday|last time))*\W*$|"+_PRE+r"you (?:already |just )?asked (?:me )?(?:that|this)(?: (?:already|before|earlier|yesterday|last time))*\W*$",re.I),
    left=re.compile(_PRE+r"(?:what(?:'s| is| was| were| did| do)(?: we| i| there)?(?: still)? (?:unfinished|(?:left )?open|not finish(?:ed)?|leave open|want(?:ed)? to (?:come back to|do next|finish))|(?:is|was) there (?:something|anything) (?:unfinished|left open|(?:we|i) (?:did(?: ?n'?t| not) finish|wanted to come back to))|what did i (?:want|promise)(?:ed)? to (?:tell you|come back to|do)(?: (?:today|later|yesterday))?)\W*$",re.I))

class Known:
    """What is true, what the brain is told, and whether her answer has it."""
    def __init__(self,kind,truth,need,said,bans='',or_=()):
        self.kind,self.truth,self.need,self.said,self.bans,self.or_ = kind,truth,need,said,bans,or_          # or_: other words that say the same
    @property
    def note(self):
        return f'\n(The clock of the program knows this: {self.truth} Say exactly this in your own way, and no other time or number. Do not make up anything that happened in between.)'
    def right(self,answer):
        from sums import digits
        low = digits(answer).lower()
        extra = {n for n in re.findall(r'\d+(?:[.:]\d+)?',low)}-{n for n in re.findall(r'\d+(?:[.:]\d+)?',digits(self.truth).lower())}
        return any(rule and all(re.search(n,low) for n in rule) for rule in (self.need,self.or_)) and not extra and not (self.bans and re.search(self.bans,low))
def _need(span):
    """Which words must be in the answer, for 'about 25 minutes'."""
    from sums import digits
    words = digits(span.replace('about ','').replace('less than ','')).lower()
    found = re.findall(r'\d+|minute|hour|day|week|month',words)
    return [rf'\b{w}' for w in found] or [r'\b(?:just|only|moment|minute)']

DREAM = r"\bi (?:was |have been |had |kept |spent |did |watched|thought|read|played|counted|waited|dreamt|dreamed|listened|slept|sorted|practi\w+)"
def answer(question,live=False):
    """Known, or None when this is no question about time."""
    if not Brain.on('continuity'):
        return None
    s = ' '.join(str(question).replace('\u2019',"'").split())
    kind = next((k for k,rule in ASKS.items() if rule.match(s)),'') if len(s)<140 else ''
    if kind=='long':
        import stage
        show = stage.showing()
        if show and re.search(r'stream|show|live|practi|we|this',s,re.I) and (since := _show_began()):
            span = spell(_now()-since)
            return Known(kind,f'this show has been running for {span}.',_need(span),f'{span[0].upper()+span[1:]} now.')
        if re.search(r'\b(?:have|are|were|has) you\b(?! two)',s,re.I) or re.search(r'awake|running|up\W*$',s,re.I):
            span = spell(_now()-began)
            return Known(kind,f'you were started {span} ago.',_need(span),f'I have been awake for {span}.')
        span = spell(lasted())
        return Known(kind,f'you two have been talking for {span} this time.',_need(span),f'{span[0].upper()+span[1:]}, this time.')
    if kind=='away':
        if live:
            return None
        if not _away:
            return Known(kind,'you do not know about an earlier talk, this is the first one that you have a time for.',[r"\b(?:first|n't|not|no)\b"],'This is the first talk I have a time for.',r'\d')
        span = spell(_away)
        return Known(kind,f'your last talk before this one ended {span} ago, {_clock(_now()-_away-lasted())}.',_need(span),f'{span[0].upper()+span[1:]}. The last time was {_clock(_now()-_away-lasted())}.',
            or_=[re.escape(w) for w in re.findall(r'yesterday|today|this morning|last night|(?:mon|tues|wednes|thurs|fri|satur|sun)day',_clock(_now()-_away-lasted()))[:1]])
    if kind=='between':
        return Known(kind,'nothing. While Robin is not there or the program is closed, you do nothing, see nothing and feel no time. You only go on when Robin is back.',
            [r"\bnothing\b|\bnot a thing\b|\b(?:was|did)(?: not|n't)\b|\b(?:turned|switched|was|were|am) off\b|\bpaused?\b|\bblank\b|\bno (?:time|clock)\b|\b(?:not|n't) (?:there|running|awake)\b"],'Nothing. For me there is only the moment when you left and the moment when you came back.',DREAM)
    if kind=='asked':
        last = _question
        rows = [r for r in memory.find('asked') if last and r['id']==last[0]]
        if not rows or len(rows[0].get('times',()))<2:
            return None
        at = _clock(rows[0]['times'][-2])
        return Known(kind,f'yes, you asked that already {at}.',[r"\b(?:yes|yeah|already|did|right|again|before|twice)\b"],f'You are right, I asked that {at}.')
    if kind=='left':
        rows = [r for r in memory.find('promise') if not r.get('closed')][-3:]
        if not rows:
            return Known(kind,'there is nothing open that you know of.',[r"\b(?:nothing|n't|not|no)\b"],'Nothing that I know of.')
        what = '; '.join(f'{_clock(r["at"])} Robin said {json.dumps(r["text"],ensure_ascii=False)}' for r in rows)
        key = max(re.findall(r'[a-z]{4,}',rows[-1]['about'].lower()) or ['open'],key=len)
        return Known(kind,f'this is still open: {what}. "I" in it is Robin.',[re.escape(key[:5])],'This is still open. '+' '.join(f'You said: {r["text"].rstrip(".")}.' for r in rows))
    return None
def _show_began():
    import stage
    row = getattr(stage,'_show',None)
    return _now()-(time.monotonic()-row.since) if row else None

# ---- coming back to something ----

_NUM = r"(?:\d{1,2}|an?|one|two|three|four|five|six|ten|fifteen|twenty|thirty|half an|a couple of|a few)"
_WHEN = rf"(?:later(?: (?:today|tonight|on))?|tonight|this (?:evening|afternoon|weekend)|tomorrow(?: (?:morning|afternoon|evening|night))?|(?:on |next |this )?(?:mon|tues|wednes|thurs|fri|satur|sun)day(?: (?:morning|afternoon|evening|night))?|next (?:week|time|month)|in {_NUM} (?:minutes?|hours?|days?|weeks?)|soon|after(?:wards| that| this| the stream| dinner| work))"
WHEN = re.compile(rf"\b{_WHEN}\b",re.I)
_PLAN = rf"(?:i|we)(?:'ll| will|'m going to|'re going to| am going to| are going to| want to| have to|'m gonna| gonna| plan to| might| try to)"
WANTS = (                        # (rule, what it is about)
    re.compile(rf"\b(?:i'll|i will|i) (?:tell|show) you (?:about |more about |how |the (?:rest|end) of )?(?P<a>.{{0,80}}?)\s*(?P<w>{_WHEN})\b",re.I),
    re.compile(rf"\b(?:ask|remind) me (?P<w>{_WHEN})?\s*(?:again |then )?(?:about |how |if |whether |what )?(?P<a>.{{3,80}})",re.I),
    re.compile(rf"\b(?P<w>{_WHEN}),? {_PLAN} (?P<a>.{{4,90}})",re.I),
    re.compile(rf"\b{_PLAN} (?P<a>.{{4,90}}?),? (?P<w>{_WHEN})\b",re.I),
    re.compile(rf"\bwish me luck (?:with|for|on) (?P<a>.{{3,60}}?)(?:,? (?P<w>{_WHEN}))?\W*$",re.I))
NEVER = re.compile(r"\b(?:not|n't|never|no longer|if|unless|would|could|should|die|kill|sleep|bed|bathroom|toilet|see you|talk to you|be back|go now|remind(?:er)?|alarm|timer|call me)\b",re.I)
QUIET = 1.5*HOUR                 # so long after the time she waits at least
def due(when,now=None):
    """When she may come back to it (seconds), and until when that makes sense."""
    now = datetime.fromtimestamp(now or _now())
    w = (when or 'later').lower()
    day = now.replace(hour=0,minute=0,second=0,microsecond=0)
    part = 11 if 'morning' in w else 17 if 'afternoon' in w else 21 if 'evening' in w or 'night' in w else 18
    if m := re.search(rf"in ({_NUM}) (minute|hour|day|week)",w):
        n = dict(a=1,an=1,one=1,two=2,three=3,four=4,five=5,six=6,ten=10,fifteen=15,twenty=20,thirty=30).get(m[1],int(m[1]) if m[1].isdigit() else .5 if 'half' in m[1] else 3)
        size = dict(minute=60,hour=HOUR,day=DAY,week=7*DAY)[m[2]]
        at = now+timedelta(seconds=n*size)
        return at.timestamp(),(at+timedelta(seconds=max(DAY,n*size))).timestamp()
    if 'tomorrow' in w:
        at = day+timedelta(days=1,hours=part)
    elif 'weekend' in w:
        at = day+timedelta(days=(6-now.weekday())%7 or 7,hours=18)
    elif m := re.search(r'(mon|tues|wednes|thurs|fri|satur|sun)day',w):
        n = ('mon','tues','wednes','thurs','fri','satur','sun').index(m[1])
        at = day+timedelta(days=(n-now.weekday())%7 or 7,hours=part)
    elif 'next week' in w:
        at = day+timedelta(days=7,hours=18)
    elif 'next month' in w:
        at = day+timedelta(days=30,hours=18)
    elif 'tonight' in w or 'evening' in w or 'afternoon' in w:
        at = max(day+timedelta(hours=part+1),now+timedelta(hours=1))
    else:                        # later, soon, next time, after dinner
        at = now+timedelta(hours=3)
    return at.timestamp(),(at+timedelta(days=3)).timestamp()
def wanted(text):
    """(what it is about, when) of something that Robin wants to come back to, or None."""
    s = ' '.join(str(text).replace('\u2019',"'").split())
    if len(s)>240 or '?' in s:
        return None
    for part in re.split(r'(?<=[.!])\s+',s):
        for rule in WANTS:
            m = rule.search(part)
            if not m or NEVER.search(part):
                continue
            about = WHEN.sub(' ',m['a'] or '').strip(' ,.!')
            words = [w for w in re.findall(r"[a-z']{3,}",about.lower()) if w not in ('that','this','the','you','about','some','what','more','and','try','it','goes','went','all')]
            if words:
                return ' '.join(about.split())[:90],(m['w'] or 'later').lower(),part
    return None
def note(text):
    """After a sentence of Robin's: is there something to come back to, or is something settled by it?"""
    if not Brain.on('continuity'):
        return None
    import memory as facts
    said = facts.words(text)
    now = _now()
    found = wanted(text)
    for row in memory.find('promise'):
        want = facts.words(row['about'])
        if not row.get('closed') and now>row['due'] and want and len(want&said)>=min(2,len(want)) and not found:
            memory.change(row,closed=now)            # Robin told it already
    if not found:
        return None
    about,when,part = found
    want = facts.words(about)
    for row in memory.find('promise'):               # the same plan, said again
        old = facts.words(row['about'])
        if not row.get('closed') and want and len(want&old)*2>=len(want|old):
            memory.delete(row['id'])
    at,until = due(when,now)
    return memory.keep('promise',part,who='Robin',until=until,about=about,due=at,when=when)
def follow():
    """The thing she may ask about now, or None. Never something personal by herself: Robin decides when that is spoken of."""
    if not Brain.on('continuity'):
        return None
    now = _now()
    rows = [r for r in memory.find('promise') if not r.get('closed') and not r['used'] and not r['personal'] and r['due']<=now]
    return min(rows,key=lambda r:r['due'],default=None)
def follow_task(row):
    return (f'{_clock(row["at"])[0].upper()+_clock(row["at"])[1:]} Robin said to you: {json.dumps(row["text"],ensure_ascii=False)} That time is over now. Ask Robin in one short sentence how it went or whether it happened. '
        'Name the thing itself. You do not know how it went, so do not guess, and do not blame Robin when it did not happen.')
def fits(line,row):
    """Does her line really ask about this?"""
    import memory as facts
    want = facts.words(row['about'])
    return line.rstrip().endswith('?') and any(w[:5] in line.lower() for w in want)

# ---- what she asked already ----

_question = None                 # (id, when) of the question that she asked last
AGAIN = 14*DAY
def _core(text):
    import conversation
    import memory as facts
    q = conversation.asks(text)
    return q,facts.words(q)-{'you','your','robin','maya','think','really','ever','just','like','would','could'}
def _same(a,b):
    return bool(a and b) and len(a&b)>=max(1,round(.6*max(len(a),len(b))))
def asked(line):
    """She said this, and it was heard. A question in it is remembered, so that she does not ask it again next week."""
    global _question
    if not Brain.on('continuity'):
        return
    q,core = _core(line)
    if len(core)<2:
        return
    now = _now()
    row = next((r for r in memory.find('asked') if _same(core,set(r['core']))),None)
    if row:
        memory.change(row,times=[*row['times'],now][-6:],until=None)
    else:
        row = memory.keep('asked',q[:200],who='Maya',origin='said',core=sorted(core),times=[now])
    _question = (row['id'],now) if row else None
def asked_before(line,within=AGAIN):
    """Did she ask this in the last two weeks? Then the row of it."""
    if not Brain.on('continuity'):
        return None
    q,core = _core(line)
    return next((r for r in memory.find('asked') if len(core)>1 and _same(core,set(r['core'])) and _now()-r['times'][-1]<within),None)

# ---- what she knows without being asked ----

HELLO = re.compile(r"^\W*(?:(?:hi|hey|hello|yo|good (?:morning|evening|afternoon)|morning|i(?:'m| am) back|back again|there|maya|again|sup|what'?s up|how are you|it'?s me)\W*)+$",re.I)
def notes(text,live=False):
    """For her answer to Robin. One time after a longer absence, and only when it is no sad moment."""
    global _told
    if not Brain.on('continuity') or live:
        return []
    out = []
    if HELLO.match(text) and (row := follow()):
        memory.used(row)
        out.append(follow_task(row)+' Do that right after a very short greeting.')
    if _told or _away<4*HOUR:
        return out
    _told = True
    if not HELLO.match(text):         # Robin came with a subject already. "Welcome back" in front of it sounds as if she did not listen
        return out
    return out+[f'Robin is back after {spell(_away)}. You may notice that in a few words when it fits, for example in a greeting. You did nothing and saw nothing in that time, so tell nothing about it.']
