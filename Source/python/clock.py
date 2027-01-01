"""Understand spoken times and lengths of time. No model involved, so a reminder never lands on a guessed time."""
import re
from datetime import datetime,timedelta

ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = dict(twenty=20,thirty=30,forty=40,fifty=50,sixty=60,seventy=70,eighty=80,ninety=90)
DAYS = 'monday tuesday wednesday thursday friday saturday sunday'.split()
MONTHS = 'january february march april may june july august september october november december'.split()
UNITS = dict(second=1,sec=1,minute=60,min=60,hour=3600,hr=3600,day=86400,week=604800)

def digits(s):
    """'twenty five' -> '25'"""
    s = re.sub(r'\b('+'|'.join(TENS)+r')(?:[ -]('+'|'.join(ONES[1:10])+r'))?\b',lambda m:str(TENS[m[1]]+(ONES.index(m[2]) if m[2] else 0)),s)
    return re.sub(r'\b('+'|'.join(ONES)+r')\b',lambda m:str(ONES.index(m[1])),s)

def clean(s):
    s = re.sub(r'\s+',' ',s.lower()).strip(' ,.!?')
    s = re.sub(r'\b([ap])\. ?m\b\.?',r'\1m',s)
    s = re.sub(r'\b(?:every ?day|each day|daily|every),? (?:(?:at|on|of) )?(?:the |a |each |every )?(?:weekdays?|work ?days?)\b','every weekday',s)
    s = re.sub(r'\beach (?=day|weekday|morning|evening|night|'+'|'.join(DAYS)+')','every ',s)
    return digits(s)

def duration(text):
    """Seconds in '10 minutes', 'half an hour', '1 hour and 20 minutes', 'an hour and a half', else None."""
    s = re.sub(r'[- ]',' ',clean(text))
    unit = r'(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)'
    total,first = 0,True
    while s:
        m = re.match((r'' if first else r'(?:,? ?and |, ?| )')+r'(?:(\d+(?:[.,]\d+)?)|(half an?|half)|(an?)|(a couple of|a few))( and a half)? ?'+unit+r'( and a half)?(?=$|[ ,])',s)
        if not m:
            return None
        n = float(m[1].replace(',','.')) if m[1] else .5 if m[2] else 1 if m[3] else 2 if 'couple' in m[4] else 3
        n += .5 if m[5] or m[7] else 0
        total += n*UNITS[m[6].rstrip('s') if m[6].rstrip('s') in UNITS else m[6]]
        s,first = s[m.end():],False
    return round(total) if 1<=total<=366*86400 else None

def _time(s):
    """(hour, minute, 'am'/'pm'/None, exact) from the start of s, and the rest."""
    m = re.match(r'(noon|midday|midnight)\b',s)
    if m:
        return (0 if m[1]=='midnight' else 12,0,None,True),s[m.end():]
    m = re.match(r'(?:(half|quarter|\d{1,2})(?: minutes?)? (past|to)) (\d{1,2})(?: ?(am|pm))?\b',s)
    if m:
        minute = 30 if m[1]=='half' else 15 if m[1]=='quarter' else int(m[1])
        hour = int(m[3])
        if m[1]=='half' and m[2]=='to' or minute>59 or not 1<=hour<=12:
            return None,s
        if m[2]=='to':
            hour,minute = (hour-1 or 12),60-minute
        return (hour,minute,m[4],False),s[m.end():]
    m = re.match(r"(\d{1,2})(?:[:.h ]([0-5]\d))?(?: ?(am|pm)\b)?(?: ?o'?clock)?(?: ?(am|pm)\b)?(?![\d:])",s) or re.match(r'([01]\d|2[0-3])([0-5]\d)()()\b',s)
    if not m or int(m[1])>24:
        return None,s
    hour,half = int(m[1]),m[3] or m[4] or None
    if half and not 1<=hour<=12:
        return None,s
    return (hour%24,int(m[2] or 0),half,hour>12 or hour==0 or m[1].startswith('0')),s[m.end():]

def when(text,now=None,alarm=False):
    """(datetime, repeat) for 'at 6', 'tomorrow at 18:30', 'in 10 minutes', 'every weekday at 7', else None.
    repeat is None, 'daily', 'weekdays' or 0-6 for one weekday."""
    now = now or datetime.now()
    s = clean(text)
    m = re.fullmatch(r'(?:in|after) (.+?)(?: from now)?|(.+) from now',s)
    if m:
        seconds = duration(m[1] or m[2])
        return (now+timedelta(seconds=seconds),None) if seconds else None
    repeat = day = time = part = None
    named = weekday = False
    s += ' '
    while s.strip():
        s = s.strip(' ,')
        m = re.match(r'(?:every (day|morning|evening|night|weekday|'+'|'.join(DAYS)+r')s?|(daily)|(weekdays))\b',s)
        if m and repeat is None:
            word = m[1] or ('weekday' if m[3] else 'day')
            repeat = 'weekdays' if word=='weekday' else DAYS.index(word) if word in DAYS else 'daily'
            part = part or (word if word in ('morning','evening','night') else None)
            s = s[m.end():]
            continue
        m = re.match(r'(?:(day after tomorrow|the day after tomorrow)|(today|tonight|tomorrow)|(?:on |next |this |this coming )?('+'|'.join(DAYS)+r'))\b',s)
        if m and day is None:
            named = True
            if m[3]:
                weekday = True
                ahead = (DAYS.index(m[3])-now.weekday())%7
                day = now.date()+timedelta(days=ahead)
            else:
                day = now.date()+timedelta(days=2 if m[1] else m[2]=='tomorrow')
                part = 'night' if m[2]=='tonight' else part
            s = s[m.end():]
            continue
        date = re.match(r'(?:on )?(?:the )?(\d{1,2})(?:st|nd|rd|th)?(?: of)? ('+'|'.join(MONTHS)+r')\b|(?:on )?('+'|'.join(MONTHS)+r') (?:the )?(\d{1,2})(?:st|nd|rd|th)?\b(?!:)',s)
        if date and day is None:
            try:
                month,number = MONTHS.index(date[2] or date[3])+1,int(date[1] or date[4])
                day = now.date().replace(month=month,day=number)
                if day<now.date():
                    day = day.replace(year=day.year+1)
            except ValueError:
                return None
            named = True
            s = s[date.end():]
            continue
        m = re.match(r'(?:in the |this |at )?(morning|afternoon|evening|night)\b',s)
        if m and part is None:
            part = m[1]
            s = s[m.end():]
            continue
        m = re.match(r'(?:(?:at|around|for|by) (?:about )?)?(?=\d|noon|mid|half|quarter)',s)
        if m and time is None:
            time,rest = _time(s[m.end():])
            if not time:
                return None
            s = rest
            continue
        return None
    if not (time or named or part or repeat is not None):
        return None
    if time:
        hour,minute,half,exact = time
        if half or part and not exact:
            half = half or ('am' if part=='morning' else 'pm')
            options = [hour%12+(12 if half=='pm' else 0)]
            if part=='night' and hour in (12,1,2,3,4):
                options = [hour%12]
        elif exact:
            options = [hour]
        elif weekday or named and day!=now.date() or repeat is not None:
            options = [hour if alarm or hour>=7 else hour+12]
        else:
            options = sorted((hour%12,hour%12+12))
    else:
        options,minute = [dict(morning=8,afternoon=14,evening=18,night=20).get(part,7 if alarm else 9)],0
    def on(date,hour):
        return datetime(date.year,date.month,date.day,hour,minute)
    if repeat is not None:
        at = on(now.date(),options[0])
        while at<=now or not fits(at,repeat):
            at += timedelta(days=1)
        return at,repeat
    for hour in options:
        at = on(day or now.date(),hour)
        if part=='night' and hour<5:
            at += timedelta(days=1)
        if at>now:
            return at,None
    if day is None:
        return on(now.date()+timedelta(days=1),options[0]),None
    if day==now.date() and weekday:
        return on(day+timedelta(days=7),options[0]),None
    return None

def fits(at,repeat):
    return repeat=='daily' or repeat=='weekdays' and at.weekday()<5 or repeat==at.weekday()

def following(at,repeat,now=None):
    """Next time of a repeating reminder. Keeps the clock time across summer and winter time."""
    now = now or datetime.now()
    at += timedelta(days=1)
    while at<=now or not fits(at,repeat):
        at += timedelta(days=1)
    return at

def length(seconds):
    seconds = max(0,round(seconds))
    days,rest = divmod(seconds,86400)
    hours,rest = divmod(rest,3600)
    minutes,secs = divmod(rest,60)
    if days or hours:
        secs = 0
    parts = [f"{n} {name}{'s' if n!=1 else ''}" for n,name in ((days,'day'),(hours,'hour'),(minutes,'minute'),(secs,'second')) if n]
    return ' and '.join([', '.join(parts[:-1]),parts[-1]] if len(parts)>1 else parts) or 'no time'

def say(at,now=None,repeat=None):
    """'tomorrow at 18:00'"""
    now = now or datetime.now()
    clock = at.strftime('%H:%M')
    if repeat is not None:
        return ('every day' if repeat=='daily' else 'every weekday' if repeat=='weekdays' else 'every '+DAYS[repeat].title())+' at '+clock
    days = (at.date()-now.date()).days
    if days==0:
        return 'today at '+clock
    if days==1:
        return 'tomorrow at '+clock
    if 1<days<7:
        return 'on '+DAYS[at.weekday()].title()+' at '+clock
    return f'on {at.day} {MONTHS[at.month-1].title()} at '+clock
