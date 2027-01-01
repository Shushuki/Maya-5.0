"""A timer and a log for epileptic seizures: "She has a seizure", "Attack still ongoing", "Attack is finished, she fell asleep".

It is used in an emergency, so these sentences are taken before everything else: before a question that is open, a task that runs,
or a model that thinks. No model, no internet and no graphics card is needed. The start is on the disk before he says a word.

It is somebody's health. The sentences never become a turn: they are not in Logs, not in the conversation, not in the memory and not
in what a model reads. What is stored is encrypted for this Windows user in learned_data/seizures.dpapi, and his voice for it is always
one of this PC. The page gets only a clock until the user opens the log. There is no tool here on purpose, so no model can read it.

He keeps the time and the notes. He never says what kind of seizure it is, gives no advice about medicine, and calls nobody."""
import asyncio
import contextlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from datetime import date,datetime,timedelta
from pathlib import Path
from types import SimpleNamespace
import activity
import clock
import hearing
import journal
import phone
import phrases
import reminders
import sfx

LIMIT = 5                # minutes. Usual first aid advice: call 113 when a seizure lasts longer than this
AGAIN = 120              # seconds between the calls after that
NOBODY = 3600            # after this long somebody forgot to stop the timer
CLOSE = 1800             # a next one this soon after the last gets a remark

# ---- what is kept ----

def file():
    return activity.DB.parent/'seizures.dpapi'

_rows = None
_place = None
_lock = threading.RLock()
trouble = False          # the disk did not take the last change
settings = {}

@contextlib.contextmanager
def base():
    db = sqlite3.connect(file(),timeout=2)
    try:
        db.execute('PRAGMA synchronous=FULL')       # really on the disk, also when the power goes
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS attacks(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')
            yield db
    finally:
        db.close()

def seal(data):
    return journal.protect(json.dumps(data,ensure_ascii=False).encode('utf8'),True)

def rows():
    """Everything, oldest start first, also what was deleted in the last month."""
    global _rows,_place
    with _lock:
        if _rows is None or _place!=file():
            found = []
            settings.clear()
            if file().is_file():
                with base() as db:
                    kept = db.execute('SELECT id,payload FROM attacks').fetchall()
                    chosen = db.execute('SELECT payload FROM settings WHERE id=1').fetchone()
                for key,blob in kept:
                    try:
                        found.append(dict(json.loads(journal.protect(blob,False)),id=key))
                    except (OSError,ValueError,TypeError):
                        continue                 # of another Windows user: left as it is
                if chosen:
                    with contextlib.suppress(OSError,ValueError,TypeError):
                        settings.update(json.loads(journal.protect(chosen[0],False)))
                if kept:
                    with contextlib.suppress(OSError):
                        shutil.copy2(file(),file().with_name('seizures-copy.dpapi'))
            _rows,_place = found,file()
            for row in [r for r in found if r.get('deleted') and time.time()-r['deleted']>30*86400]:
                erase(row)
        return sorted(_rows,key=lambda r:r['start'])

def store(row):
    """Write one row now. When the disk refuses, it stays in memory and is tried again every few seconds."""
    global trouble
    with _lock:
        rows()
        if row not in _rows:
            _rows.append(row)
        try:
            with base() as db:
                blob = seal({k:v for k,v in row.items() if k not in ('id','waits')})
                if row.get('id'):
                    db.execute('INSERT OR REPLACE INTO attacks VALUES (?,?)',(row['id'],blob))
                else:
                    row['id'] = db.execute('INSERT INTO attacks(payload) VALUES (?)',(blob,)).lastrowid
            row.pop('waits',None)
            trouble = False
        except (OSError,sqlite3.Error) as exc:
            row['waits'] = trouble = True
            print('Seizure log: could not write,',type(exc).__name__)
        return row

def erase(row):
    with _lock:
        _rows[:] = [r for r in _rows if r is not row]
        with contextlib.suppress(OSError,sqlite3.Error):
            with base() as db:
                db.execute('DELETE FROM attacks WHERE id=?',(row['id'],))

def limit():
    rows()
    return settings.get('limit',LIMIT)

def set_limit(minutes):
    rows()
    settings['limit'] = minutes
    with _lock,base() as db:
        db.execute('INSERT OR REPLACE INTO settings VALUES (1,?)',(seal(settings),))

def log():
    return [r for r in rows() if not r.get('deleted')]

def active():
    return next((r for r in reversed(log()) if r.get('running')),None)

def last():
    """The newest one that is over."""
    return next((r for r in reversed(log()) if not r.get('running')),None)

def by(key):
    return next((r for r in rows() if r.get('id')==key),None)

# ---- words ----

ADJ = r"(?:(?:epileptic|epilepsy|grand mal|tonic[- ]clonic|focal|absence|partial|another|new|next|big|huge|small|little|bad|severe|strong|second|third|real|full) )*"
SURE = r"(?:sei[zs]ures?|si?e[iz]+ures?|seizers?|seisures?|[cs]ea?[sz]ures?|convulsions?)"
WORD = rf"(?:{ADJ}(?:{SURE}|attacks?|fits?)\b)"
# How Whisper writes it down now and then. Only after "she has a", never by itself.
HEARD = rf"(?:{ADJ}(?:c[ae]+sars?|ceasers?|scissors?|caesuras?|caesures?|seasons?|leisures?|c-sures?|seas? ?ure)\b)"
OTHER = re.compile(r"\b(?:heart|panic|asthma|anxiety|migraine|terror\w*|cyber|shark|air|gall\w*|boss|enemy|hissy) (?:attack|fit)s?\b",re.I)
AN = r"(?:(?:a|an|another|her|one|the|this|some|like) )*"
WHO = r"(?:she|he|they|my \w+|[a-z]+)"
HAS = rf"(?:is|'s|s|was|has|have|had|having|been|be|just|got|gets|getting|now|started|starts|starting|begun|in|again|currently)"

NOW = re.compile(rf"\b(?:has|have|having|got|gets|getting|started|starts|starting|in)(?: got| just| been| again| now| started| having)* {AN}(?:{WORD}|{HEARD})|"
                 rf"\b(?:is|'s|are|'re|started|starts|been)(?: just| now| again)* (?:seizing|convulsing|fitting)\b",re.I)
BEGAN = re.compile(rf"(?:{AN}{WORD}|epilepsy)(?: has| is| just| now| again)* (?:started|starting|starts|began|beginning|happening|coming|now|again)\b|"
                   rf"^(?:start|begin|new|run|there(?:'s| is)|it(?:'s| is)|we have|help) (?:up )?{AN}(?:timer (?:for|of) )?{AN}{WORD}(?: timer| clock| now| again)*",re.I)
HAD = re.compile(rf"\bhad(?: just)? {AN}(?:{WORD}|{HEARD})",re.I)
BARE = re.compile(rf"(?:{AN}{WORD})(?: timer| now| here| or an attack)*",re.I)
# In front of the words above, these make it a question, a condition or a general remark
NOT = re.compile(r"\b(?:if|when|whenever|how|why|who|which|where|what if|often|usually|sometimes|never|not|no|don'?t|doesn'?t|didn'?t|isn'?t|hasn'?t|haven'?t|won'?t|would|might|could|may|will|once|until|before|after|every time|search|google|youtube|wikipedia|look up|about|remind|says?|said|called|named|does|did|is she|is he|has she|has he|show|open|list|count|find|play)\b",re.I)
KIND = re.compile(r"^\W*(?:diary|log|tracker|history|list|overview|medicine|medication|meds|disorder|plan|doctor|specialist|dog|alarm|watch|every|often|sometimes|a lot|when|in the past|report|video|movie|game|on (?:my|the) (?:boss|enemy|base))\b",re.I)

ANY = re.compile(rf"\b(?:{SURE}|attacks?|epilep\w+)\b",re.I)
IT = rf"(?:(?:the |her |his |this |that |our )?(?:(?:last|latest|current) )?(?:{WORD}|timer)|it|that)"
GOING = re.compile(rf"\bstill (?:is )?(?:ongoing|on ?going|on|going(?: on)?|having|has|happening|active|running|seizing|shaking|convulsing|fitting|in|an? |the )(?: (?:on|{AN}{WORD}))?|"
                   rf"\b(?:is|has|it's|she's|he's|does|did|are)(?: not|n'?t) (?:\w+ )?(?:over|finished|done|stopp?(?:ed|ing)?|ended|ending|gone)(?: yet| seizing| shaking| the (?:attack|seizure))*|"
                   rf"\bnot (?:over|finished|done|stopping) ?(?:yet)?|\bkeeps (?:going|seizing|shaking)(?: on)?|(?:{IT}) (?:continues|is continuing|goes on)|^(?:ongoing|on ?going|still going)\b",re.I)
SHUT = r"(?:finished|finish|finishes|over|done|ended|ends|stopped|stops|gone|complete|completed|passed)"
OVER = re.compile(rf"(?:^|\b){IT}(?: timer)?(?:'s| is| has| was| just| now| finally| all| been| completely)* {SHUT}\b(?: now| again)?",re.I)
STOP = re.compile(rf"^(?:finish|stop|end|close)(?: the| her| this| that)? (?:{WORD}(?: timer| clock)?|timer)(?: now)?|"
                  rf"\b(?:she|he)(?:'s| has| is| just| now| finally)* (?:stopped|finished|done|ended|over|out of)(?: with)? (?:(?:having )?{AN}{WORD}|seizing|convulsing|fitting)",re.I)
FALSE = re.compile(rf"(?:(?:it|that|this)(?:'s| is| was) )?(?:just )?(?:a )?(?:(?:false|force|fault|falls) (?:alarm|start)|mistake)(?: .{{0,30}})?|(?:it|that|this)(?:'s| is| was)(?: not|n'?t) (?:really )?{AN}{WORD}|(?:she|he)(?:'s| is| was| did|has)(?: not|n'?t) (?:having|have|had) {AN}{WORD}",re.I)
DROP = re.compile(rf"(?:please )?(?:delete|remove|cancel|discard|erase|scrap|throw away|forget)(?: the| that| this| my| her)?(?: (?:last|latest|current|wrong|false|running))* (?:{WORD})(?: timer| entry| start| from .{{3,30}})?",re.I)
ALL = re.compile(rf"(?:delete|remove|erase|clear)(?: all| every)(?: of)?(?: the| my| her)? {WORD}.*|(?:delete|clear|erase|empty) (?:the |her |my )?(?:{WORD}|epilepsy) (?:log|tracker|history|list)",re.I)
BACK = re.compile(rf"(?:bring|put|get) (?:it|that|the (?:last )?{WORD}|the timer) back|(?:restore|undelete|recover) (?:it|that|(?:the )?(?:last |deleted )*{WORD})",re.I)
LONG = r"(?P<long>(?:\d|an? |half|a couple|a few|"+'|'.join(clock.ONES[1:]+list(clock.TENS))+r").*?(?:seconds?|secs?|minutes?|mins?|hours?)(?:(?: and)? (?:a half|[\w-]+(?: [\w-]+)? seconds?))?)"
LASTED = re.compile(rf"^{IT} (?:only |actually |really |just )*(?:lasted|took|was)(?: for)?(?: only)?(?: about| around| roughly| just)? {LONG}(?: long)?(?P<rest>\W.*)?$",re.I)
STARTED = re.compile(rf"^(?P<it>{IT}) (?:actually |really |just |has )*(?:started|began)(?: about| around| roughly)? (?P<when>.+)$",re.I)
NOTE = re.compile(rf"^(?:please )?(?:(?:add|make|take|write|save)(?: down)? (?:a |an |this |another )?(?:note|update)|note(?: down)?|notes|update|write down|add)(?P<to> (?:to|for|on|about) (?:the |her |this )?(?:last |latest |current )?(?:{WORD}|epilepsy)(?: (?:log|tracker|entry|timer))?)?(?: that\b)?[\s:,.-]+(?P<text>.+)$",re.I|re.S)
PERSON = re.compile(r"^(?:and |now |but )*(?:she|her|he|his|they|there(?:'s| is)|i(?:'ve| have|'m| am)? (?:just )?(?:gave|give|given|giving|called|call|calling|phoned|put|moved|turned|rolled|placed)|(?:the )?ambulance|we(?:'ve| have)? (?:called|gave|put|moved|turned))\b",re.I)
CALLED = re.compile(r"\b(?:called|calling|phoned|phoning|rang|ringing|on the (?:phone|line) with)\b.{0,25}\b(?:113|1[- ]1[- ]3|one[- ]one[- ]three|one thirteen|112|ambulance|emergency)|\bambulance(?:'s| is| has)? (?:on (?:its|the) way|coming|here|arrived|called)",re.I)
UNCALLED = re.compile(r"\b(?:not|n'?t|never|should i|shall i|nobody|no one)\b",re.I)
ASKS = re.compile(r"^(?:is|has|did|does|do|was|are|will|can|could|should|shall|how|what|when|why|who|where|which)\b",re.I)
ORDER = re.compile(r"^(?:play|open|search|google|set|turn|mute|volume|pause|show|close|launch|remind|start|find|call up|look|switch|activate|read|give me|tell me|click|scroll|build|send|download|next|skip|previous|stop|cancel|good (?:morning|night))\b",re.I)
NOTHING = re.compile(r"(?:no(?:pe|thing)?|nothing(?: (?:else|more|special|really))?|no thanks?|no thank you|that'?s (?:all|it)|skip(?: it)?|never ?mind|not now|later|i don'?t know|no more|done|finished)",re.I)

ABOUT = rf"(?:{WORD}|epilepsy)"
SEE = re.compile(rf"(?:please )?(?:show|open|display|pull up|bring up|let me see|see|view)(?: me)?(?: up)?(?: the| her| my| all| all the)* {ABOUT}(?: (?:tracker|log|logs|history|diary|list|overview|notes|stats|statistics|page|panel|timer|data|calendar))*(?: (?:from |for |of )?(?:today|yesterday|this \w+|last \w+))?|(?:show|open)(?: me)?(?: the| my| her)? health log",re.I)
HIDE = re.compile(rf"(?:close|hide|put away)(?: the| her| my)* (?:{ABOUT}(?: (?:tracker|log|history|diary|list|overview|page|panel))|health log)",re.I)
MANY = re.compile(rf"\b(?:how many|how often|number of|count(?: of)?|total(?: of)?)\b.*\b{ABOUT}|\b{ABOUT} (?:count|statistics|stats|summary|total|numbers)\b|\b(?:did|has) (?:she|he) (?:have|had) (?:any|an?) {WORD}",re.I)
RECENT = re.compile(rf"(?:when|how long|what time)\b.*\b(?:last|latest|previous|most recent) {WORD}|when (?:did|has) (?:she|he) last (?:have|had) {AN}{WORD}|(?:tell me about|read(?: me)?|what happened (?:in|during|with|at)) (?:the |her )?(?:last|latest) {WORD}",re.I)
HOWLONG = re.compile(r"(?:how long|how much time|how many minutes|what(?:'s| is) the time|time|what time (?:did it|is it at)|how far)\b.{0,60}|(?:is|has) (?:the |her |it |she |he |this )*(?:attack|seizure|timer|it)?.{0,40}",re.I)
PAPER = re.compile(rf"(?:please )?(?:export|print|make|create|prepare|save|write|give me|generate|get)\b(?=.*\b{ABOUT})(?=.*\b(?:report|pdf|export|print|file|document|doctor|neurologist|hospital)).*|(?:export|print)\b.*\b{ABOUT}.*",re.I)
ALERT = re.compile(rf"(?:please )?(?:set|change|make|move|put) (?:the |my |her )?(?:(?:{ABOUT}|113|emergency|ambulance|five[- ]minute) )+(?:reminder|warning|limit|alarm|alert|call)(?: time)? (?:to|at|after|for) (?P<n>.+?)(?: minutes?| mins?)?|"
                   rf"(?:remind|warn|alert|tell) me (?:to call (?:113|an ambulance|the ambulance) )?(?:after|at) (?P<m>.+?) minutes? (?:in|into|of|during|when)\b.*\b{WORD}.*",re.I)

def tidy(text):
    """The words after the name, still as they were said."""
    s = re.sub(r'[\u2018\u2019]',"'",re.sub(r'\s+',' ',text)).strip()
    s = phrases.WAKE.sub('',hearing.command(s)).strip()
    # "Maya", or the old name out of habit, as Whisper hears it in a hurry. Only in front of the words that count here
    s = re.sub(r"^(?:hey|hi|ok|okay|yo|please|quick(?:ly)?|now|oh(?: my god| no| god)?|shit|fuck|damn)\b[,.! ]+",'',s,flags=re.I)
    s = re.sub(r"^(?:maya|maia|maja|maiya|mayah|mya|meyer|mayer|amaya|jarvis|jervis|jarvus|javis|travis|garvis|charvis|service|jars)\b[,.!? ]+",'',s,flags=re.I)
    return s.strip(' \t"')

def flat(s):
    """Without the signs, so that "a seizure, or an attack" and "attack: finished" fit the patterns. Same length as before."""
    return re.sub(r'[,;:!?.](?=\s|$)',' ',s)

def words_after(s,end):
    """What was said after the command, without "and then"."""
    rest = s[end:].strip(' ,.;:!?-')
    rest = re.sub(r"^(?:(?:(?:or|and) (?:an? )?(?:attack|seizure)(?=\W|$)|and|but|so|then|because|with|just now|now|again)\b[ ,]*)+",'',rest,flags=re.I)
    rest = re.sub(r"^(?:what happened(?: was| is)?(?: that)?|this happened|here is what happened|the note is|note(?: that)?)\b[ ,:.]*",'',rest,flags=re.I)
    return rest[:1].upper()+rest[1:] if rest else ''

DATE = re.compile(r'(?:on )?(?:the )?(\d{1,2})(?:st|nd|rd|th)?(?: of)? ('+'|'.join(clock.MONTHS)+r')|('+'|'.join(clock.MONTHS)+r') (?:the )?(\d{1,2})(?:st|nd|rd|th)?\b')
def before(text,now=None):
    """The moment in the past that is meant with "10 minutes ago", "at 14:30" or "yesterday at half past nine in the evening", else None."""
    now = now or datetime.now()
    s = clock.clean(re.sub(r'\b(?:about|around|roughly|maybe|like|approximately)\b ?','',re.sub(r'(?<=\d),(?= |$)',' ',text)))
    m = re.search(r"((?:\d|an? |half|a couple|a few)[\w ]*?) ago\b",s)
    if m:
        for start in range(m.start(1),m.end(1)):
            seconds = clock.duration(s[start:m.end(1)])
            if seconds and (start==0 or not s[start-1].isalnum()):
                return now-timedelta(seconds=seconds)
    day,found = None,DATE.search(s)
    if found:
        with contextlib.suppress(ValueError):
            day = date(now.year,clock.MONTHS.index(found[2] or found[3])+1,int(found[1] or found[4]))
            if day>now.date():
                day = day.replace(year=day.year-1)
            s = s[:found.start()]+' '+s[found.end():]
    elif re.search(r'\b(?:yesterday|last night)\b',s):
        day = now.date()-timedelta(days=1)
    elif re.search(r'\b(?:today|this (?:morning|afternoon|evening)|tonight)\b',s):
        day = now.date()
    else:
        week = re.search(r'\b('+'|'.join(clock.DAYS)+r')\b',s)
        if week:
            day = now.date()-timedelta(days=(now.weekday()-clock.DAYS.index(week[1]))%7 or 7)
    part = re.search(r'\b(morning|afternoon|evening|night)\b',s)
    m = re.search(r"\b(?:at|since|from) (?=\d|noon|mid|half|quarter)",s) or re.search(r"\b(?=\d{1,2}[:.]\d\d\b)",s) or re.match(r"(?=\d|half|quarter|noon|mid)",s)
    found = clock._time(s[m.end():])[0] if m else None
    if not found:
        return None
    hour,minute,half,exact = found
    half = half or part and not exact and ('am' if part[1]=='morning' or part[1]=='night' and hour in (12,1,2,3,4,5) else 'pm')
    hours = [hour%12+(12 if half=='pm' else 0)] if half else [hour] if exact else [hour%12+12,hour%12]
    for back in (0,1) if day is None else (0,):
        for h in hours:
            at = datetime.combine(day or now.date()-timedelta(days=back),datetime.min.time()).replace(hour=h,minute=minute)
            if day and s.find('last night')>=0 and h<6:
                at += timedelta(days=1)
            if at<=now:
                return at
    return None

def span(text):
    """Seconds in "it took about two and a half minutes" or "for 90 seconds", else None."""
    m = re.search(LONG+r"\b(?! ago| earlier| later| before)",text,re.I)
    return clock.duration(re.sub(r'\b(\w+) and a half (minutes?)',r'\1 \2 and 30 seconds',m['long'],flags=re.I)) if m else None

def parse(text,here=True):
    """(what, details) when this sentence is for the tracker, else None. here: it may also be a sentence that only makes sense while
    the timer runs."""
    said = tidy(text)
    if not said or len(said)>4000:
        return None
    s = flat(said)
    bare = re.sub(r'\s+',' ',s).strip()
    run,old = active() if here else None,last()
    near = old and time.time()-max(old['end'] or old['start'],old.get('told',0))<3600
    asking = bool(waiting) and time.time()<waiting['until']
    about = bool(ANY.search(s)) and not (OTHER.search(s) and not re.search(SURE,s,re.I))
    start = begin(said,s)
    if start and not (asking and not start.get('sure')):
        return 'start',start
    if FALSE.fullmatch(bare) and (run or near):
        return 'drop',{}
    if about and ALL.fullmatch(bare):
        return 'dropall',{}
    if about and DROP.fullmatch(bare):
        return 'drop',{}
    if BACK.fullmatch(bare) and (about or any(time.time()-(r.get('deleted') or 0)<3600 for r in rows())):
        return 'back',{}
    if asking:
        m = LASTED.match(s)
        if m and clock.duration(m['long']):
            return 'lasted',dict(seconds=clock.duration(m['long']),note=words_after(s,m.start('rest')) if m['rest'] else '')
        if NOTHING.fullmatch(bare):
            return 'nothing',{}
        m = NOTE.match(said)
        if m:
            return 'note',dict(text=words_after(m['text'],0),more=True)
        if not (ORDER.match(bare) or ASKS.match(bare)):
            return 'note',dict(text=words_after(said,0),more=True)
    if about or bare.lower().endswith('health log'):
        if SEE.fullmatch(bare):
            return 'see',{}
        if HIDE.fullmatch(bare):
            return 'hide',{}
        m = ALERT.fullmatch(bare)
        if m:
            n = clock.digits((m['n'] or m['m'] or '').lower())
            return 'limit',dict(minutes=float(n) if re.fullmatch(r'\d+(?:\.\d+)?',n) else None)
        if PAPER.fullmatch(bare):
            return 'report',dict(days=period(bare,90 if '90 days' in bare else None))
        if RECENT.fullmatch(bare):
            return 'recent',{}
        if MANY.search(bare) and not re.search(r'\b(?:people|world|children|norway|on average do)\b',bare,re.I):
            return 'count',dict(when=which(bare))
    if run and HOWLONG.fullmatch(bare) and not re.search(r'\b(?:weather|movie|video|song|game|raining)\b',bare,re.I) and (about or len(bare.split())<8):
        return 'status',{}
    # "It started two minutes earlier" and "it lasted 3 minutes" set the times right
    m = LASTED.match(s)
    if m and (about or run or near) and clock.duration(m['long']):
        return 'lasted',dict(seconds=clock.duration(m['long']),note=words_after(said,m.start('rest')) if m['rest'] else '')
    m = STARTED.match(s)
    if m and (about or run or near):
        shift = re.match(r"(.+?) (earlier|sooner|before that|later)\b",m['when'].strip(),re.I)
        seconds = shift and clock.duration(shift[1])
        if seconds:
            return 'started',dict(by=seconds if shift[2].lower()=='later' else -seconds)
        at = before(m['when'])
        if at:
            return 'started',dict(at=at.timestamp(),last=bool(re.search(r'\b(?:last|latest)\b',m['it'],re.I)),ago=' ago' in s)
    question = bool(ASKS.match(bare))
    m = GOING.search(s)
    if m and not question and (run or about) and not NOT.search(re.sub(GOING,'',s[:m.start()])):
        return 'going',dict(note=words_after(said,m.end()))
    # "Attack is finished and she bit her tongue"
    m = STOP.search(s) or OVER.search(s)
    if m and not question and not re.search(r"\b(?:if|when|until|not|n't|never|before|almost|nearly)\b",s[:m.end()],re.I):
        sure = bool(ANY.search(m[0])) or re.search(r'\b(?:seizing|convulsing|fits?)\b',m[0],re.I)
        timer = 'timer' in m[0].lower()
        if run and not (timer and not sure and any(r['kind']=='timer' for r in reminders.items())) and (sure or m.start()<4) or sure and not run and len(s[:m.start()].split())<3:
            tail = s[m.end():]
            timed = re.match(r"\s*(?:about |around |just )?(?P<t>(?:[\w-]+ ){1,5}ago\b|at \d{1,2}(?:[:.]\d\d)?(?: ?[ap]m)?\b)",tail,re.I)
            at = before(timed['t']) if timed else None
            return 'end',dict(at=at.timestamp() if at else None,note=words_after(said,m.end()+(timed.end() if at else 0)),last=bool(re.search(r'\blast\b',m[0],re.I)))
    m = NOTE.match(said)
    if m and (run or m['to'] or old and time.time()-(old['end'] or 0)<900 and PERSON.match(m['text'])):
        return 'note',dict(text=words_after(m['text'],0))
    if run and not question and PERSON.match(bare):
        return 'note',dict(text=words_after(said,0),loose=True)
    if run and not question and CALLED.search(bare):
        return 'note',dict(text=words_after(said,0))
    return None

def begin(said,s):
    """Is this the start of one? Details, else None."""
    if OTHER.search(s) and not re.search(SURE,s,re.I):
        return None
    bare = re.sub(r'\s+',' ',s).strip()
    if BARE.fullmatch(bare) and not re.search(r'\b(?:last|the attacks|seizures|attacks|fits)\b',bare,re.I):
        return dict(sure=True,note='',back=0)
    for pattern,sure in ((HAD,False),(NOW,True),(BEGAN,True)):
        m = pattern.search(s)
        if not m:
            continue
        front,after = s[:m.start()],s[m.end():]
        if re.match(r"\s*(?:what (?:do|should|can) (?:i|we) do|help(?: me)?)\b",front,re.I) and not re.search(r"\b(?:if|when|whenever)\b",front,re.I):
            front = ''
        front = re.sub(r"^\s*(?:can|could|will|would) you(?: please)?\b",'',front,flags=re.I)
        if re.search(HEARD+r'\W*$',m[0],re.I) and not re.fullmatch(r"\s*(?:(?:now|again|and|or|please|she|it|help|i)\b.*)?",after,re.I):
            continue                                     # "she has a season ticket"
        if NOT.search(front) or KIND.search(after) or ASKS.match(front) or re.search(r'\bstill\b',s[:m.end()],re.I):
            continue
        if pattern is BEGAN and re.match(r"\s*(?:about |around |roughly )?(?:\d|at |an? |"+'|'.join(clock.ONES)+r"|half|earlier)",after,re.I) and before(after):
            return None                                  # "the attack started 2 minutes ago" is handled with the corrections
        if pattern is NOW and re.search(r'\bhad\b',s[:m.end()],re.I) and not re.search(r"\b(?:is|'s|having)\b",m[0],re.I):
            continue
        many = re.search(r'\b(?:seizures|attacks|fits|convulsions)\b',m[0],re.I) and not re.search(r'\bhaving\b',m[0],re.I)
        if many and re.search(r'\b(?:every|often|sometimes|at night|because|and (?:takes|needs))\b',after,re.I):
            continue
        # "for 3 minutes" and "that lasted 3 minutes" are a length, "3 minutes ago" and "at 14:30" a moment
        took = re.search(r"\b(?:for|lasted|lasting|took)(?: about| around| almost| over| only| just| roughly)* (?=\d|\w)(.+)",after,re.I)
        when,length = before(after),span(took[1]) if took else None
        if pattern is HAD:
            finished = re.search(r"\b(?:earlier|yesterday|this morning|last night|today|over now|is over|it'?s over|fine now|okay now|ok now|stopped|finished|"+'|'.join(clock.DAYS)+r")\b",after,re.I)
            if when or length:
                return dict(sure=True,past=True,at=when.timestamp() if when else None,seconds=length,note=detail(said[m.end():]))
            if finished:
                return dict(sure=False,past=True,at=None,seconds=None,note='')
            return dict(sure=False,note=words_after(said,m.end()),back=0)       # "she had a" is how "she has a" is often heard
        back = time.time()-when.timestamp() if when else length or 0
        return dict(sure=True,note=detail(said[m.end():]) if back else words_after(said,m.end()),back=back if 0<=back<NOBODY else 0)
    return None

def detail(text):
    """The note in "at 14:30 for two minutes, she fell in the kitchen": what comes after the times."""
    parts = re.split(r'[,.;]\s+|\s+and (?=she|her|he|then|i )',text,maxsplit=6)
    while parts and (not parts[0].strip() or before(parts[0]) or span(parts[0]) or re.fullmatch(r"\W*(?:yesterday|today|this \w+|last night|now|ago|or an? \w+)\W*",parts[0],re.I)):
        parts.pop(0)
    if not parts:
        return ''
    at = text.find(parts[0])
    return words_after(text,at)

def which(s):
    low = clock.digits(s.lower())
    m = re.search(r'\b(today|yesterday|(?:this|last|past|previous) (?:week|month|year))\b',low)
    if m:
        return m[1].replace('past','last').replace('previous','last')
    m = re.search(r'\b(?:last|past) (\d{1,3}) (day|week|month)s?\b',low)
    if m:
        return f"{int(m[1])*dict(day=1,week=7,month=30)[m[2]]} days"
    return 'total' if re.search(r'\b(?:in total|altogether|ever|all time|so far)\b',low) else ''

def period(s,otherwise=None):
    """Days back for the report. None: everything."""
    w = which(s)
    return int(w.split()[0]) if w.endswith(' days') else {'today':1,'this week':7,'last week':14,'this month':31,'last month':62,'this year':366}.get(w,otherwise)

# ---- what he answers ----

waiting = {}             # after the end: the row whose "what happened" he waits for
def spell(seconds):
    return clock.length(seconds) if seconds>=1 else 'less than a second'

def at_clock(t):
    d = datetime.fromtimestamp(t)
    today = datetime.now().date()
    return d.strftime('%H:%M') if d.date()==today else f"{'yesterday' if (today-d.date()).days==1 else f'{clock.DAYS[d.weekday()].title()} {d.day} {clock.MONTHS[d.month-1].title()}'} at {d:%H:%M}"

def day_start(d):
    return datetime.combine(d,datetime.min.time()).timestamp()

def bounds(when,now=None):
    """(from, to) of "this week" and so on. A week starts on Monday."""
    today = (now or datetime.now()).date()
    week,month = today-timedelta(days=today.weekday()),today.replace(day=1)
    before_ = (month-timedelta(days=1)).replace(day=1)
    start,end = {'today':(today,None),'yesterday':(today-timedelta(days=1),today),'this week':(week,None),'last week':(week-timedelta(days=7),week),
        'this month':(month,None),'last month':(before_,month),'this year':(today.replace(month=1,day=1),None),'last year':(today.replace(year=today.year-1,month=1,day=1),today.replace(month=1,day=1))
        }.get(when) or ((today-timedelta(days=int(when.split()[0])-1),None) if when.endswith(' days') else (date(1971,1,1),None))
    return day_start(start),day_start(end) if end else float('inf')

def within(when,now=None):
    a,b = bounds(when,now)
    return [r for r in log() if a<=r['start']<b]

def length(row):
    return row['end']-row['start'] if row.get('end') else None

ORDINAL = 'first second third fourth fifth sixth seventh eighth ninth tenth'.split()
def tally():
    n = len(within('today'))
    return f" That is number {n} today." if n>10 else f" That is the {ORDINAL[n-1]} today." if n>1 else ''

def note_in(row,text,at=None):
    text = text.strip()
    if text:
        row['notes'].append(dict(at=at or time.time(),text=text[:2000]))
        if CALLED.search(text) and not UNCALLED.search(text):
            row['called'] = time.time()

def new(start,running=True,end=None):
    return dict(start=start,end=end,running=running,notes=[],called=None,deleted=None)

UNSAVED = ' But I could not write it to the disk, so write the time down too.'
def act(what,d):
    """Do it. Returns (what he says, what the page may show without being asked, extra)."""
    now,run = time.time(),active()
    old = last()
    if what=='start' and d.get('past'):
        start,seconds = d.get('at'),d.get('seconds')
        if not start and not seconds:
            return 'When did it start, and how long was it? For example: she had a seizure at 14:30 for 2 minutes.','Say when it was',{}
        start = start or now-seconds
        if start+(seconds or 0)>now+60:
            return 'That would end in the future. Say the time again, for example: she had a seizure at 14:30 for 2 minutes.','Say the time again',{}
        row = new(start,False,start+seconds if seconds else None)
        note_in(row,d['note'],start)
        store(row)
        return f"Added: {at_clock(start)}, "+(spell(seconds) if seconds else 'length unknown')+'.'+(UNSAVED if row.get('waits') else ''),'Added to the log',{}
    if what=='start':
        if run:                                   # said twice, or heard twice
            if d['note']:
                note_in(run,d['note'])
                store(run)
            return f"The timer is running. {spell(now-run['start'])} now.",'Timer is running',{}
        row = new(now-d['back'])
        note_in(row,d['note'])
        store(row)
        said = f"Timer started{', from '+datetime.fromtimestamp(row['start']).strftime('%H:%M') if d['back'] else ' at '+datetime.fromtimestamp(now).strftime('%H:%M')}."
        if old and old.get('end') and 0<=row['start']-old['end']<CLOSE:
            said += f" The last one ended {spell(max(60,round((row['start']-old['end'])/60)*60))} before. If she did not recover in between, call 1 1 3."
        return said+(UNSAVED if row.get('waits') else ''),'Timer started',{'began':True}
    if what=='going' and not run:
        row = new(now)
        note_in(row,d['note'])
        store(row)
        return f"No timer was running, so I started one now, at {datetime.fromtimestamp(now):%H:%M}. If it began earlier, tell me how long ago."+(UNSAVED if row.get('waits') else ''),'Timer started',{'began':True}
    if what=='going':
        note_in(run,d['note'] or 'Still ongoing')
        store(run)
        return f"Noted. {spell(now-run['start'])} now.",'Noted',{}
    if what=='status':
        return f"{spell(now-run['start'])}, since {at_clock(run['start'])}.",'Timer is running',{}
    if what=='end':
        at = min(d['at'] or now,now)
        row = run
        if not row:
            if not old or not d['last'] and (now-(old['end'] or old['start'])>3600 or old.get('end') and not d['at']):
                return 'No timer is running. If there was one, say for example: she had a seizure at 14:30 for 2 minutes.','No timer is running',{}
            row = old
        if at<row['start']:
            return f"That is before it started, at {at_clock(row['start'])}. Tell me how long it lasted.",'Say the time again',{}
        fresh = row.get('running')
        row.update(end=at,running=False)
        note_in(row,d['note'])
        store(row)
        waiting.clear()
        if fresh and not d['note']:
            waiting.update(id=row['id'],until=now+75)
        return (f"{'Finished' if fresh else 'Corrected: ended'} at {datetime.fromtimestamp(at):%H:%M}. It lasted {spell(at-row['start'])}."+(tally() if fresh else '')+
                (UNSAVED if row.get('waits') else ' What happened?' if waiting else ' Saved with your note.' if d['note'] else ' Saved.')),'Timer stopped, '+short(at-row['start']),{'ask':bool(waiting)}
    if what=='nothing':
        waiting.clear()
        return 'All right. It is saved.','Saved',{}
    if what=='note':
        row = by(waiting['id']) if waiting and now<waiting['until'] else run or old
        if not row:
            return 'There is nothing in the log yet.','The log is empty',{}
        mine = row.get('running')
        called = row.get('called')
        note_in(row,d['text'],None if mine or now-(row['end'] or 0)<3600 else row['end'] or row['start'])
        store(row)
        if row.get('waits'):
            return 'Noted.'+UNSAVED,'Noted',{}
        if d.get('more'):
            waiting.update(id=row['id'],until=now+60)
            return 'Noted. Anything more?','Noted',{'ask':True}
        return ('Noted, with the time of your call.' if row.get('called')!=called else f"Noted at {spell(now-row['start'])}." if mine else f"Added to the one of {at_clock(row['start'])}."),'Noted',{}
    if what=='lasted':
        row = run or old
        if not row:
            return 'There is nothing in the log yet.','The log is empty',{}
        end = row['start']+d['seconds']
        if end>now+5:
            # Longer than the timer says: then it began earlier
            row['start'],end = (row['end'] or now)-d['seconds'],row['end'] or now
        row.update(end=min(end,now),running=False)
        note_in(row,d['note'])
        store(row)
        return f"Corrected. {at_clock(row['start'])}, it lasted {spell(d['seconds'])}."+(UNSAVED if row.get('waits') else ''),'Corrected',{}
    if what=='started':
        row = run or (old if d.get('last') or old and now-(old['end'] or old['start'])<3600 and not d.get('ago') else None)
        if not row:
            if not d.get('at'):
                return 'No timer is running.','No timer is running',{}
            if now-d['at']>=NOBODY:
                return 'How long was it? For example: she had a seizure at 14:30 for 2 minutes.','Say when it was',{}
            return act('start',dict(back=now-d['at'],note=''))
        start = d['at'] if d.get('at') else row['start']+d['by']
        if start>(row['end'] or now):
            return 'That is after it ended. The start stays '+at_clock(row['start'])+'.','Not changed',{}
        row['start'] = start
        store(row)
        return f"Corrected. It started at {at_clock(start)}"+(f", so {spell(now-start)} now." if row.get('running') else f" and lasted {spell(length(row))}." if row.get('end') else '.')+(UNSAVED if row.get('waits') else ''),'Corrected',{}
    if what=='drop':
        row = run or old
        if not row:
            return 'There is nothing in the log to delete.','The log is empty',{}
        waiting.clear()
        row.update(deleted=now)
        store(row)
        return f"{'Timer stopped and deleted' if row.get('running') else 'Deleted: '+at_clock(row['start'])}. Say bring it back if that was wrong.",'Deleted',{}
    if what=='dropall':
        return 'I do not delete them all by voice. Open the log and delete them there one by one.','Not deleted',{}
    if what=='back':
        gone = max((r for r in rows() if r.get('deleted')),key=lambda r:r['deleted'],default=None)
        if not gone:
            return 'There is nothing to bring back.','Nothing to bring back',{}
        if gone.get('running') and run:
            gone.update(running=False)
        gone['deleted'] = None
        store(gone)
        return ('It is back, and the timer runs. '+spell(now-gone['start'])+' now.' if gone.get('running') else f"It is back: {at_clock(gone['start'])}."),'It is back',{}
    if what=='count':
        return count(d['when']),'Answered',{'show':True}
    if what=='recent':
        if not old:
            return 'There is nothing in the log yet.','The log is empty',{}
        return (f"The last one was {at_clock(old['start'])}, "+(f"and lasted {spell(length(old))}." if old.get('end') else 'length unknown.')+
                (' Your notes: '+' '.join(n['text'].rstrip('.')+'.' for n in old['notes'][:6]) if old['notes'] else '')),'Answered',{'show':True}
    if what=='limit':
        n = d['minutes']
        if not n or not 1<=n<=30:
            return 'Choose a time from 1 to 30 minutes.','Not changed',{}
        set_limit(n)
        return f"I will remind you to call 1 1 3 after {clock.length(n*60)}.",'Changed',{}
    if what=='see':
        return 'Here is the log.','',{'open':True}
    if what=='hide':
        return 'Closed.','',{'close':True}

def short(seconds):
    return f'{int(seconds)//60}:{int(seconds)%60:02d}'

def count(when):
    found = within(when) if when else []
    number = lambda n:'none' if not n else 'one' if n==1 else str(n)
    if not when:
        return f"{number(len(within('today'))).capitalize()} today, {number(len(within('this week')))} this week and {number(len(within('this month')))} this month."
    name = 'in total' if when=='total' else 'in the last '+when if when.endswith(' days') else when
    if not found:
        return f'None {name}.'
    lengths = [length(r) for r in found if length(r)]
    more = f" The longest lasted {spell(max(lengths))}." if len(lengths)>1 else f" It lasted {spell(lengths[0])}." if lengths and len(found)==1 else ''
    return f"{number(len(found)).capitalize()} {name}.{more}"

# ---- for the page ----

def bars(now=None):
    """How many in each of the last days, weeks and months, oldest first."""
    today = (now or datetime.now()).date()
    week,month = today-timedelta(days=today.weekday()),today.replace(day=1)
    months = [month]
    while len(months)<12:
        months.insert(0,(months[0]-timedelta(days=1)).replace(day=1))
    sets = dict(day=[today-timedelta(days=n) for n in range(13,-1,-1)],week=[week-timedelta(days=7*n) for n in range(11,-1,-1)],month=months)
    starts = [r['start'] for r in log()]
    out = {}
    for name,days in sets.items():
        edges = [day_start(d) for d in days]+[float('inf')]
        out[name] = [dict(label=f'{d.day} {clock.MONTHS[d.month-1][:3].title()}' if name!='month' else clock.MONTHS[d.month-1][:3].title()+(f' {d.year}' if d.year!=today.year else ''),
                          n=sum(a<=s<b for s in starts)) for d,a,b in zip(days,edges,edges[1:])]
    return out

def timer():
    run = active()
    return dict(start=run['start'],limit=limit()*60,called=bool(run.get('called'))) if run else None

report_file = None
def everything(**more):
    shown = [{k:r.get(k) for k in ('id','start','end','running','notes','called')} for r in reversed(log())]
    gone = max((r for r in rows() if r.get('deleted')),key=lambda r:r['deleted'],default=None)
    return dict(timer=timer(),rows=shown[:200],total=len(shown),counts={k:len(within(k)) for k in ('today','this week','this month')},bars=bars(),limit=limit(),
                gone=gone['id'] if gone and time.time()-gone['deleted']<600 else None,trouble=trouble,report=str(report_file) if report_file else '',**more)

def change(d):
    """What the page asks for. Returns a sentence for the page, or None."""
    kind,row = d.get('tracker'),by(d.get('id')) if type(d.get('id')) is int else None
    now = time.time()
    good = lambda t:type(t) in (int,float) and 946684800<t<=now+5
    if kind=='start':
        return act('start',dict(back=0,note=''))[0]
    if kind=='end' and active():
        return act('end',dict(at=None,note='',last=False))[0].replace(' What happened?',' Add what happened below.')
    if kind=='note' and isinstance(d.get('text'),str) and d['text'].strip() and (row or active()):
        row = row or active()
        note_in(row,d['text'],None if row.get('running') or now-(row['end'] or 0)<3600 else row['end'] or row['start'])
        store(row)
        return 'Noted.'
    if kind=='edit' and row:
        start,end = d.get('start'),d.get('end')
        notes = d.get('notes')
        if not good(start) or end is not None and (not good(end) or end<start) or not isinstance(notes,list) or len(notes)>100 or not all(isinstance(t,str) for t in notes):
            return 'Those times do not fit. The end has to come after the start, and neither can be in the future.'
        # A note keeps its own time. An emptied one is removed.
        kept = [dict(n,text=t.strip()[:2000]) for n,t in zip(row['notes'],notes) if t.strip()]
        kept += [dict(at=end or start,text=t.strip()[:2000]) for t in notes[len(row['notes']):] if t.strip()]
        row.update(start=start,notes=kept)
        if not row.get('running'):
            row['end'] = end
        store(row)
        return 'Changed.'
    if kind=='delete' and row:
        row['deleted'] = now
        if waiting.get('id')==row['id']:
            waiting.clear()
        store(row)
        return 'Deleted.'
    if kind=='restore' and row:
        if active():
            row['running'] = False
        row['deleted'] = None
        store(row)
        return 'It is back.'
    if kind=='limit' and type(d.get('minutes')) in (int,float) and 1<=d['minutes']<=30:
        set_limit(d['minutes'])
        return 'Changed.'

# ---- the paper for the doctor ----

def reports():
    """Outside the folders that Jarvis and his models may read, and not in a folder that goes to the cloud."""
    try:
        import ctypes
        text = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None,5,None,0,text)
        place = Path(text.value) if text.value else Path.home()/'Documents'
    except (OSError,AttributeError):
        place = Path.home()/'Documents'
    if re.search(r'onedrive|dropbox|google ?drive|icloud',str(place),re.I):
        place = Path.home()/'Documents' if not re.search(r'onedrive|dropbox|google ?drive|icloud',str(Path.home()/'Documents'),re.I) and (Path.home()/'Documents').is_dir() else activity.DB.parent
    return place/'Seizure log'

def make_report(days=None):
    """A PDF to print or to show. Only when the user asks for it, because a PDF is not encrypted."""
    global report_file
    import textwrap
    import matplotlib
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure
    first = day_start(datetime.now().date()-timedelta(days=days-1)) if days else 0
    found = [r for r in log() if r['start']>=first and not r.get('running')]
    if not found:
        raise ValueError('There is nothing in the log for that time.')
    now = datetime.now()
    say = lambda t,f='%d.%m.%Y':datetime.fromtimestamp(t).strftime(f)
    lengths = [length(r) for r in found if length(r) is not None]
    start = datetime.fromtimestamp(first or found[0]['start']).date()
    weeks = max(1,((now.date()-start).days+1)/7)
    folder = reports()
    folder.mkdir(parents=True,exist_ok=True)
    path = folder/f'Seizure log {now:%Y-%m-%d %H.%M}.pdf'
    ink,soft,line = '#1b1a24','#5d5b6d','#d9d8e2'
    with matplotlib.rc_context({'font.family':['Segoe UI','DejaVu Sans'],'pdf.fonttype':42}),PdfPages(path,metadata=dict(Title='Seizure log',Creator='Maya')) as pdf:
        page = None
        def fresh():
            nonlocal page
            if page:
                pdf.savefig(page)
            page = Figure(figsize=(8.27,11.69))
            return .94
        def put(x,y,text,size=10,color=ink,**kw):
            page.text(x,y,text.replace('$',r'\$'),fontsize=size,color=color,va='top',**kw)
        def rule(y,color=line):
            from matplotlib.lines import Line2D
            page.add_artist(Line2D([.09,.91],[y,y],color=color,lw=.8,transform=page.transFigure))
        y = fresh()
        put(.09,y,'Seizure log',22)
        put(.09,y-.04,f'{start:%d.%m.%Y} to {now:%d.%m.%Y}. Made on {now:%d.%m.%Y}.',10,soft)
        put(.09,y-.065,'Name: ______________________________     Date of birth: ________________',10,soft)
        facts = [('Seizures',str(len(found))),('Per week, on average',f'{len(found)/weeks:.1f}'),('Average length',short(sum(lengths)/len(lengths)) if lengths else '-'),
                 ('Longest',short(max(lengths)) if lengths else '-'),('5 minutes or longer',str(sum(n>=300 for n in lengths)))]
        for n,(name,value) in enumerate(facts):
            put(.09+n*.166,y-.105,value,17)
            put(.09+n*.166,y-.132,name,8.5,soft)
        # One bar for each week, or for each month when it is a long time
        steps,name = [],'week'
        d = start-timedelta(days=start.weekday())
        while d<=now.date():
            steps.append(d)
            d += timedelta(days=7)
        if len(steps)>26:
            steps,d,name = [],start.replace(day=1),'month'
            while d<=now.date():
                steps.append(d)
                d = (d+timedelta(days=32)).replace(day=1)
        steps = steps[-36:]
        edges = [day_start(d) for d in steps]+[float('inf')]
        counts = [sum(a<=r['start']<b for r in found) for a,b in zip(edges,edges[1:])]
        chart = page.add_axes([.09,y-.31,.82,.12])
        chart.bar(range(len(steps)),counts,width=min(.7,.05*len(steps)+.1),color='#6b46d6')
        chart.set_title(f'Seizures per {name}'+(', by the Monday it starts' if name=='week' else ''),fontsize=9.5,color=ink,loc='left')
        chart.set_xlim(-.6,max(len(steps)-.4,5))
        top = max(counts)
        chart.set_ylim(0,top*1.18 or 1)
        chart.set_yticks([])
        gap = max(1,-(-len(steps)//12))
        chart.set_xticks(range(0,len(steps),gap),[f'{d.day}.{d.month}.' if name=='week' else f'{d.month}/{d:%y}' for d in steps[::gap]],fontsize=8,color=soft)
        for x,n in enumerate(counts):
            if n:
                chart.text(x,n,str(n),ha='center',va='bottom',fontsize=8,color=ink)
        for side in ('top','right','left'):
            chart.spines[side].set_visible(False)
        chart.spines['bottom'].set_color(line)
        chart.tick_params(length=0)
        def head(y):
            for x,text in ((.09,'Date'),(.22,'Start'),(.31,'Length'),(.41,'Notes')):
                put(x,y,text,9,soft)
            rule(y-.018)
            return y-.026
        y = head(y-.365)
        for r in reversed(found):
            told = [part for n in r['notes'] for part in textwrap.wrap(say(n['at'],'%H:%M')+'  '+' '.join(n['text'].split()),68,subsequent_indent='          ')] or ['']
            while told:
                room = int((y-.07)/.0165)
                if room<min(len(told),4):
                    y = head(fresh())
                    room = int((y-.07)/.0165)
                put(.09,y,say(r['start']),9.5)
                put(.22,y,say(r['start'],'%H:%M'),9.5)
                put(.31,y,short(length(r)) if length(r) is not None else 'not known',9.5)
                for text in told[:room]:
                    put(.41,y,text,9.5)
                    y -= .0165
                told = told[room:]
            y -= .004
            rule(y)
            y -= .009
        if y<.1:
            y = fresh()
        put(.09,.055,'Lengths are in minutes and seconds. Times and notes were kept by a relative with a timer, not by a medical device.',8,soft)
        pdf.savefig(page)
    report_file = path
    return path

# ---- his voice, the page and the phone ----

mine = SimpleNamespace(service='',key=None,fish=False,private=False)        # a voice that never leaves this PC

def session():
    for name in ('__main__','main'):
        found = sys.modules.get(name)
        if getattr(found,'Session',None):
            return found.present or found.quiet

def speak(here,text):
    """The usual voice of this PC, never the cloud one, and before anything else he was saying."""
    voice = here.voice
    if here.task and not here.task.done():
        voice.quiet = True                       # the rest of the other answer is not spoken any more
    voice.interrupt_speech()
    if voice.output:
        voice.audio.put((voice.epoch,text,False,'en'))
        return True

SAY = '''Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Volume=100
$s.Speak($env:JARVIS_SAY)'''
def windows_voice(text):
    """The voice that Windows has itself. Only for the call after some minutes, when his own voice is off or does not come."""
    if os.name!='nt':
        return
    exe = os.path.join(os.environ['SystemRoot'],'System32','WindowsPowerShell','v1.0','powershell.exe')
    subprocess.Popen([exe,'-NoProfile','-NonInteractive','-Command',SAY],env=dict(os.environ,JARVIS_SAY=text),
                     creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

async def page(here,**data):
    """Straight to the page of this PC: not through emit, which also fills the phone, Telegram and the last lines."""
    with contextlib.suppress(ConnectionError,RuntimeError):
        if not here.ws.closed:
            await here.ws.send_json(dict(kind='tracker',data=dict(timer=timer(),trouble=trouble,**data)))

def signal():
    if not sfx.play('done') and os.name=='nt':
        import winsound
        threading.Thread(target=winsound.Beep,args=(988,220),daemon=True).start()

unsaid = {}              # started on the first words, before the sentence was complete: when, and the row
async def hear(here,text,source='voice'):
    """True when the sentence was for the tracker."""
    global unsaid
    early,unsaid = unsaid,{}
    found = parse(text)
    if early and source=='voice' and time.time()-early['at']<40:
        row = by(early['id'])
        if found and found[0]=='start' and not found[1].get('past') and row and row.get('running'):
            if found[1]['back']:
                row['start'] -= found[1]['back']
            note_in(row,found[1]['note'])
            store(row)
            await answer(here,early['said'],'Timer started',{},source)
            return True
        if found and row and (found[0]!='start' or found[1].get('past')) and found[0] not in ('going','end','note','status'):
            erase(row)                                   # it was another sentence after all
        elif not found:
            await answer(here,early['said'],'Timer started',{},source)
            return True                                  # the start counts, whatever came after it
    if not found:
        return False
    what,d = found
    if what=='report':
        await answer(here,'I am making it.','Making the report',{},source)
        try:
            path = await asyncio.to_thread(make_report,d['days'])
            said = f'The report is in your Documents, in the folder {path.parent.name}. It is not encrypted, so keep it safe.'
        except ValueError as exc:
            said = str(exc)
        except Exception as exc:
            print('Seizure log: no report,',type(exc).__name__)
            said = 'I could not make the report.'
        await answer(here,said,'Report ready' if report_file else 'No report',{},source)
        return True
    if source=='telegram' and what in ('count','recent','see','status','hide') :
        await answer(here,'That stays on the PC. Open the log there.','',{},source)
        return True
    result = act(what,d)
    if source=='telegram' and result[2].get('began'):
        active()['far'] = True
    if source in ('phone','telegram') and what in ('see','hide'):
        result = 'The log is on the page at the PC.','',{}
    await answer(here,*result,source)
    return True

async def answer(here,said,shown,extra,source):
    if extra.get('began'):
        signal()
    plain = re.sub(r'\b1 1 3\b','113',said)
    if source=='telegram':
        # Telegram keeps what is written there, so nothing but the fact that it worked
        if here_far.get(here):
            await here_far[here].event('token',shown+'.' if shown else plain)
    elif source=='phone':
        for kind,data in (('start',''),('token',plain),('state','Standing by')):
            phone.mirror(kind,data,'phone')
        phone.mouth.hush()
        phone.mouth.say(mine,said,True)
    else:
        aloud = speak(here,said)
        if extra.get('ask') and source=='voice' and here.voice.enabled:
            here.voice.expect()
        if not aloud and extra.get('show'):
            extra = dict(extra,open=True)                # nobody hears the answer, and he asked for it
    await page(here,say=shown,answer=plain,changed=True,open=bool(extra.get('open')),close=bool(extra.get('close')),
               **({'full':everything()} if extra.get('open') else {}))
here_far = {}

def early(here,words):
    """The first words are enough: with noise in the room a sentence can take long to end."""
    global unsaid
    if unsaid or not words or active():
        return
    found = parse(words)
    # Only "she has" and "she is having". A past time or a condition may still follow the other words.
    if found and found[0]=='start' and found[1].get('sure') and not found[1].get('past') and NOW.search(flat(tidy(words))):
        said = act('start',dict(found[1],note='',back=0))[0]
        unsaid = dict(at=time.time(),id=active()['id'] if active() else None,said=said)
        signal()

async def later(here):
    """The recording is over and no sentence came out of it. He still says that the timer runs."""
    global unsaid
    now = unsaid
    await asyncio.sleep(5)
    if now and unsaid is now:
        unsaid = {}
        await answer(here,now['said'],'Timer started',{},'voice')

# ---- the call after five minutes ----

told = {}                # id of the row: seconds up to which he spoke
def due(row,now=None):
    """What to say at this moment, or None."""
    gone = (now or time.time())-row['start']
    first = limit()*60
    marks = ([] if row.get('called') else [first+n*AGAIN for n in range(11)])+[NOBODY/2,NOBODY]
    ready = [m for m in marks if m<=gone]
    if not ready or told.get(row['id'],0)>=max(ready) or gone>NOBODY+60:
        return None
    told[row['id']] = max(ready)
    minutes = clock.length(round(gone/60)*60 if gone>=60 else gone)
    if gone>=NOBODY/2:
        return f'The timer has been running for {minutes}. Is it over? Then tell me how long it lasted.'
    if gone<first+AGAIN:
        return f'{minutes}. '+('The usual advice is to call 1 1 3 now.' if limit()==5 else 'This is the time you set for calling 1 1 3.')
    return f'{minutes}. If nobody called 1 1 3 yet, do it now.'

def call(text,row):
    here = session()
    plain = text.replace('1 1 3','113')
    with contextlib.suppress(Exception):
        reminders.notify(plain)
    if here:
        spoken = speak(here,text)
        loop = getattr(here,'_tracker_loop',None)
        if loop and not loop.is_closed():
            asyncio.run_coroutine_threadsafe(page(here,say=plain,answer=plain),loop)
            if row.get('far'):
                # He started it from Telegram, so he is not at the PC. Only the time goes there.
                import telegram_bot
                asyncio.run_coroutine_threadsafe(telegram_bot.alert('\u23f0 '+clock.length(round((time.time()-row['start'])/60)*60)+' on your timer.'),loop)
            if phone.lines:
                def also():
                    phone.mirror('reminder',plain,'phone')
                    phone.mouth.say(mine,text,True)
                loop.call_soon_threadsafe(also)
        if spoken:
            for _ in range(80):
                if here.voice.playing:
                    return
                time.sleep(.1)
            here.voice.interrupt_speech()                # it did not come, so it must not come later through the other voice
    windows_voice(text)

def watch():
    """In a thread of its own, so a busy Jarvis cannot hold it up."""
    n = 0
    while True:
        time.sleep(.5)
        n += 1
        try:
            if trouble and n%10==0:
                for row in [r for r in rows() if r.get('waits')]:
                    store(row)
            row = active()
            text = due(row) if row else None
            if text:
                call(text,row)
        except Exception as exc:
            if n%120==1:
                print('Seizure log: the watch had a problem,',type(exc).__name__)

# ---- in front of everything else ----

class Open(threading.Event):
    """While he did something, the microphone was deaf. Now it stays open, because this one sentence must always get through.
    Every other sentence still hears "Finish the current action or use Stop first"."""
    def __init__(self,voice):
        super().__init__()
        self.voice = voice
    def is_set(self):
        return super().is_set() and threading.current_thread() is not self.voice.reader

def open_ears(voice):
    voice.protected = Open(voice)
    def push():                                  # the talk key too
        voice.mic(True)
        voice.trigger.set()
    voice.push = push

_watching = None
def join(main):
    global _watching
    Session = main.Session
    if getattr(Session,'_tracker',False):
        return
    Session._tracker = True
    _init,_receive,_phone,_restore,_protect = Session.__init__,Session.receive,Session.from_phone,Session.restore,Session.protect_action
    def __init__(self,ws):
        global _watching
        _init(self,ws)
        self._tracker_loop = asyncio.get_running_loop()
        open_ears(self.voice)
        if _watching is None and '--no-watch' not in sys.argv:
            _watching = threading.Thread(target=watch,daemon=True)
            _watching.start()
    def protect_action(self,value):
        if value and self.recording:             # somebody is talking right now: let him finish
            self.busy = True
            return
        _protect(self,value)
    async def receive(self,kind,data):
        try:
            if kind in ('speech','question'):
                text = data[1] if kind=='speech' else data
                if isinstance(text,str) and await hear(self,text,'voice' if kind=='speech' else 'typed'):
                    return
            elif kind=='partial':
                early(self,data)
                if unsaid and time.time()-unsaid['at']<1:
                    await page(self,say='Timer started')
            elif kind=='record' and not data and unsaid:
                asyncio.create_task(later(self))
            elif kind=='reminderGet' and isinstance(data,dict) and 'tracker' in data:
                return await asked(self,data)
        except Exception as exc:
            print('Seizure log: a problem,',type(exc).__name__)
            if kind=='reminderGet' or kind in ('speech','question') and isinstance(text,str) and ANY.search(text):
                await self.emit('log','The health log had a problem: '+type(exc).__name__)
                if active():
                    speak(self,'The timer is running.')
                return
        await _receive(self,kind,data)
    async def from_phone(self,text,picture=None,far=None):
        try:
            if not picture and isinstance(text,str) and parse(text):
                if far:
                    here_far[self] = far
                else:
                    phone.mirror('user',text,'phone')
                try:
                    if await hear(self,text,'telegram' if far else 'phone'):
                        return asyncio.create_task(asyncio.sleep(0))
                finally:
                    here_far.pop(self,None)
        except Exception as exc:
            print('Seizure log: a problem,',type(exc).__name__)
        return await _phone(self,text,picture,far)
    async def restore(self,prefs_only=False):
        await _restore(self,prefs_only)
        with contextlib.suppress(Exception):
            if active():
                await page(self,say='The timer is still running')
    Session.__init__,Session.receive,Session.from_phone,Session.restore,Session.protect_action = __init__,receive,from_phone,restore,protect_action

async def asked(here,d):
    """The buttons of the page."""
    kind = d.get('tracker')
    if kind=='report':
        days = d.get('days')
        try:
            path = await asyncio.to_thread(make_report,days if type(days) is int and 1<=days<=3700 else None)
            text = f'Saved: {path}. This file is not encrypted, so keep it safe.'
        except ValueError as exc:
            text = str(exc)
        except Exception as exc:
            print('Seizure log: no report,',type(exc).__name__)
            text = 'I could not make the report.'
        return await page(here,answer=text,full=everything())
    if kind=='openReport':
        if report_file and report_file.is_file() and os.name=='nt':
            os.startfile(report_file)
        return
    if kind=='start':
        signal()
    was = active()
    text = re.sub(r'\b1 1 3\b','113',change(d) or '')
    say = 'Timer started' if active() and not was else 'Timer stopped' if was and not active() else ''
    await page(here,full=everything(),**({'answer':text} if text else {}),**({'say':say} if say else {}))

for _name in ('__main__','main'):
    _found = sys.modules.get(_name)
    if getattr(_found,'Session',None) and getattr(_found,'Gate',None):
        join(_found)
