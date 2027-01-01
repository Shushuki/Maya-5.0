"""Understand and say appointments. Times come from clock.py, never from the model."""
import re
from datetime import datetime,timedelta
import clock
import memory

T = r'(?:\d{1,2}(?:[:.]\d\d)?|noon|midnight|'+'|'.join(clock.ONES[1:13])+r')(?: ?o\'?clock)?(?: ?[ap]\.?m\.?)?'
DAYWORD = r'\b(?:today|tonight|tomorrow|'+'|'.join(clock.DAYS)+r'|'+'|'.join(clock.MONTHS)+r'|\d+(?:st|nd|rd|th)|in \w+ (?:days?|weeks?))\b'
STARTS = r'(?:in|after|at|on|today|tonight|tomorrow|the day after|day after|every|daily|weekdays|this|next|from|between|for|around|all day|the \d|\d|'+'|'.join((*clock.DAYS,*clock.MONTHS))+r')\b'

def _date_only(s,now):
    """The day when s names a day and no time of day. Without a time, clock.when answers 9, or 7 for alarms."""
    start = now.replace(hour=0,minute=0,second=0,microsecond=0)
    a,b = clock.when(s,start),clock.when(s,start,alarm=True)
    if a and b and (a[0].hour,b[0].hour)==(9,7):
        return a[0].replace(hour=0),a[1]
    return None

def plan(text,now=None):
    """dict(start, end, allday, repeat, timed) for 'friday from 2 to 4' or 'tomorrow at 10 for 2 hours', else None"""
    now = now or datetime.now()
    s = ' '+re.sub(r'\s+',' ',text.strip(' ,.!?'))+' '
    # "in 2 days at 10" becomes a date, because clock.py reads "in 2 days" as this same moment
    m = re.search(r' in (\S+(?: couple of)?) (days?|weeks?) ',s,re.I)
    ahead = m and clock.duration(m[1]+' '+m[2])
    if ahead:
        far = now+timedelta(seconds=ahead)
        s = f"{s[:m.start()]} on {far.day} {clock.MONTHS[far.month-1]} {s[m.end():]}"
    m = re.fullmatch(r' (?:from|between) (.+?) (?:to|until|till|through|and) (.+?) ',s,re.I)
    first = m and _date_only(m[1],now)
    final = first and _date_only(m[2],first[0])
    if final and first[1] is None and final[1] is None and first[0]<final[0]<first[0]+timedelta(days=100):
        return dict(start=first[0],end=final[0]+timedelta(days=1),allday=True,repeat=None,timed=False)
    length = until = None
    for m in re.finditer(r' for (?=((?:\S+ ){1,6}))',s):
        words = m[1].split()
        for n in range(len(words),0,-1):
            seconds = clock.duration(' '.join(words[:n]))
            if seconds:
                length = seconds
                s = s[:m.start()]+' '+s[m.end()+len(' '.join(words[:n])):]
                break
        if length:
            break
    whole = re.search(r' (?:for )?(?:all|the whole) day ',s,re.I)
    if whole:
        s = s[:whole.start()]+' '+s[whole.end():]
    m = re.search(r' (?:from|between) ('+T+r') (?:to|until|till|and) ('+T+r')(?= )',s,re.I) or re.search(r' (?:at )?('+T+r') (?:until|till) ('+T+r')(?= )',s,re.I)
    if m:
        until = m[2]
        first = m[1]
        half = re.search(r'([ap])\.?m',clock.clean(until))
        # "from 2 to 4 pm" means both
        if half and not re.search(r'[ap]\.?m|noon|midnight',first.lower()) and not re.search(r'1[3-9]|2\d',first):
            a,b = (re.match(r'\d+',clock.clean(x)) for x in (first,until))
            if a and b and int(a[0])%12<int(b[0])%12:
                first += ' '+half[1]+'m'
        s = s[:m.start()]+' at '+first+s[m.end():]
    s = ' '.join(s.split())
    if not s:
        return None
    day = _date_only(s,now)
    if day:
        if until:
            return None
        at,repeat = day
        return dict(start=at,end=at+timedelta(days=1),allday=True,repeat=repeat,timed=False)
    found = clock.when(s,now) or (clock.when('at '+s,now) if re.match(r'[\dnm]|'+'|'.join(clock.ONES[1:13]),s.lower()) else None)
    if not found or whole:
        return None
    at,repeat = found
    at = at.replace(second=0,microsecond=0)
    end = at+timedelta(seconds=length or 3600)
    if until:
        close = clock._time(clock.clean(until))[0]
        if not close:
            return None
        hour,minute,half,exact = close
        hours = [hour%12+(12 if half=='pm' else 0)] if half else [hour] if exact else [hour%12,hour%12+12]
        options = [at.replace(hour=h,minute=minute)+timedelta(days=d) for d in (0,1) for h in hours]
        end = min(t for t in options if t>at)
    return dict(start=at,end=end,allday=False,repeat=repeat,timed=True)

def split(body,now=None):
    """('Dentist', 'on friday at 2') from 'dentist on friday at 2' or 'on friday at 2 dentist'. The time is None when missing."""
    body = re.sub(r'\s+',' ',body).strip(' ,.!?')
    for m in re.finditer(r'(?:^|(?<=[ ,]))(?='+STARTS+')',body,re.I):
        if plan(body[m.start():],now):
            return body[:m.start()].strip(' ,'),body[m.start():]
    if re.match(STARTS,body,re.I):
        for m in reversed(list(re.finditer(' ',body))):
            if plan(body[:m.start()],now):
                return body[m.end():],body[:m.start()]
    return body,None

NOUN = r'(?:appointments?|meetings?|events?)'
def title(text):
    s = text.strip(' ,.:"\'“”')
    s = re.sub(r'^(?:to|that|about|for|and|i have|called|named) ','',s,flags=re.I)
    s = re.sub(r'^(?:(?:a|an|the|my|our)(?: new)? )','',s,flags=re.I)
    s = re.sub(r'^(?:appointment|event|meeting)s? (?:called|named|about|for|to) (?:(?:a|an|the|my) )?','',s,flags=re.I)
    s = re.sub(r'^(?:(?:calendar )?event|calendar (?:entry|appointment)) (?:(?:for|called|about) )?','',s,flags=re.I)
    s = re.sub(r'(?: (?:for|on|at|in|to|from|and|is))+$','',s,flags=re.I).strip(' ,.:')
    return (s[:1].upper()+s[1:])[:80]

def period(text,now=None):
    """(first moment, last moment, words) for 'friday', 'this week', 'the weekend', else None"""
    now = now or datetime.now()
    today = now.replace(hour=0,minute=0,second=0,microsecond=0)
    s = re.sub(r'^(?:for|on|in) ','',clock.clean(text))
    days = lambda n:timedelta(days=n)
    if s in ('today','now','the rest of the day'):
        return now,today+days(1),'today'
    if s in ('this evening','tonight','this afternoon','this morning'):
        first,last = dict(evening=(17,24),tonight=(17,24),afternoon=(12,18),morning=(0,12))[s.split()[-1]]
        return today+timedelta(hours=first),today+timedelta(hours=last),s
    if s in ('this week','week','the week'):
        return now,today+days(7-now.weekday()),'this week'
    if s=='next week':
        return today+days(7-now.weekday()),today+days(14-now.weekday()),s
    if s in ('this weekend','the weekend','weekend'):
        first = today if now.weekday()>4 else today+days(5-now.weekday())
        return first,today+days(7-now.weekday()),'this weekend'
    if s in ('this month','next month'):
        first = today.replace(day=1)
        following = (first+days(32)).replace(day=1)
        return (now,following,s) if s[0]=='t' else (following,(following+days(32)).replace(day=1),s)
    m = re.fullmatch(r'(?:the )?next (\d+) (days|weeks)',s)
    if m and 0<int(m[1])*(7 if m[2]=='weeks' else 1)<=92:
        n = int(m[1])*(7 if m[2]=='weeks' else 1)
        return now,today+days(n+1),f'in the next {m[1]} {m[2]}'
    day = _date_only(s,now)
    if day and day[1] is None:
        return max(day[0],now) if day[0].date()==now.date() else day[0],day[0]+days(1),on(day[0],now)
    return None

# ---- saying it ----

def on(at,now=None):
    now = now or datetime.now()
    n = (at.date()-now.date()).days
    return 'today' if n==0 else 'tomorrow' if n==1 else f"on {date(at,now)}"

def date(at,now=None):
    now = now or datetime.now()
    return f"{clock.DAYS[at.weekday()].title()} {at.day} {clock.MONTHS[at.month-1].title()}"+(f' {at.year}' if at.year!=now.year and (at-now).days>300 else '')

def hours(e):
    if e['allday']:
        last = e['end']-timedelta(days=1)
        return 'all day' if last.date()<=e['start'].date() else 'until '+date(last)
    return f"{e['start']:%H:%M} to {e['end']:%H:%M}"+('' if e['end'].date()==e['start'].date() or e['end']-e['start']<=timedelta(hours=12) else ' on '+date(e['end']))

def say(e,now=None):
    """'Dentist, Friday 25 December, 14:00 to 15:00'"""
    repeat = e.get('repeat')
    if repeat is not None:
        every = 'every day' if repeat=='daily' else 'every weekday' if repeat=='weekdays' else 'every '+clock.DAYS[int(repeat)].title()
        return f"{e['title']}, {every}, {hours(e)}, starting {date(e['start'],now)}"
    return f"{e['title']}, {date(e['start'],now)}, {hours(e)}"

def listing(rows,days=False,limit=8):
    now,out,day = datetime.now(),[],None
    for e in rows[:limit]:
        part = f"{e['title']}, all day" if e['allday'] else f"{e['start']:%H:%M}, {e['title']}"
        if e['start'].date()<now.date():
            part = f"{e['title']}, {'until '+date(e['end']-timedelta(days=1)) if e['allday'] else 'until '+format(e['end'],'%H:%M')}"
        elif days and e['start'].date()!=day:
            day = e['start'].date()
            part = f"{'Today' if day==now.date() else date(e['start'],now)}: {part}"
        out.append(part)
    return '; '.join(out)+'.'+(f' And {len(rows)-limit} more.' if len(rows)>limit else '')

# ---- finding one ----

GENERIC = memory.words('appointment meeting event calendar next my the this that one with at on for')
def names(text):
    return memory.words(text)-GENERIC

def match(rows,about,when,now=None):
    """Appointments that fit the words and the time. A repeating one counts once."""
    asked,time = names(about),plan(when,now) if when else None
    if time and (not time['timed'] or re.search(DAYWORD,clock.clean(when))):
        rows = [e for e in rows if e['start'].date()==time['start'].date() or e['start']<=time['start']<e['end']]
    if time and time['timed']:
        rows = [e for e in rows if not e['allday'] and (e['start'].hour%12,e['start'].minute)==(time['start'].hour%12,time['start'].minute)]
    if asked:
        full = [e for e in rows if asked<=names(e['title'])]
        rows = full or [e for e in rows if asked&names(e['title'])]
    seen,out = set(),[]
    for e in rows:
        if e['series'] and e['series'] in seen:
            continue
        seen.add(e['series'])
        out.append(e)
    return out

def moved(e,text,now=None):
    """New start and end after 'friday', 'at 4' or 'friday at 4'. What is not mentioned stays."""
    now = now or datetime.now()
    size = e['end']-e['start']
    has_day = re.search(DAYWORD,clock.clean(text)) or re.search(r'^in ',clock.clean(text))
    if not has_day:
        # The time belongs to the day of the appointment, not to the next few hours.
        text = f"{text} on {e['start'].day} {clock.MONTHS[e['start'].month-1]}"
    new = plan(text,now)
    if not new or new['repeat'] is not None:
        return None
    if not has_day:
        shift = new['start'].replace(year=e['start'].year)-new['start']
        new['start'],new['end'] = new['start']+shift,new['end']+shift
    if new['allday'] and not e['allday']:
        start = datetime.combine(new['start'].date(),e['start'].time())
        return dict(start=start,end=start+size,allday=False)
    ranged = re.search(r'\b(?:until|till|between)\b|\bfrom .+ to\b|\bfor \S+ (?:minutes?|hours?)\b|\bhalf an? hour\b',text,re.I)
    if new['allday'] and e['allday'] and new['end']-new['start']==timedelta(days=1):
        return dict(start=new['start'],end=new['start']+size,allday=True)
    if new['allday'] or e['allday'] or ranged:
        return dict(start=new['start'],end=new['end'],allday=new['allday'])
    return dict(start=new['start'],end=new['start']+size,allday=False)
