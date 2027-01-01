"""Timers, alarms and reminders. Encrypted, kept across restarts, checked twice a second while JARVIS runs."""
import json
import os
import re
import subprocess
import threading
import time
from datetime import datetime,timedelta
import activity
import clock
from config import env,title
import journal

LIMIT = 100
_items = None          # kept in memory, loaded once per database
_loaded = None
last = None            # what went off last, for snooze
waiting = None         # (text, until) after "remind me to ..." without a time

def items():
    global _items,_loaded
    if _items is None or _loaded!=activity.DB:
        activity.query('CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')
        _items,_loaded = [],activity.DB
        for key,blob in activity.query('SELECT id,payload FROM reminders'):
            try:
                _items.append(dict(json.loads(journal.protect(blob,False)),id=key))
            except (OSError,ValueError,TypeError):
                continue
    return sorted(_items,key=lambda r:r['due'])

def add(kind,text,due,repeat=None,seconds=None):
    if len(items())>=LIMIT:
        raise ValueError('There are already 100 reminders. Cancel some first.')
    row = dict(kind=kind,text=' '.join(text.split())[:200],due=due.timestamp() if isinstance(due,datetime) else due,repeat=repeat,seconds=seconds)
    blob = journal.protect(json.dumps(row,ensure_ascii=False).encode('utf8'),True)
    activity.query('INSERT INTO reminders(payload) VALUES (?)',blob)
    row['id'] = activity.query('SELECT max(id) FROM reminders')[0][0]
    _items.append(row)
    return row

def remove(key):
    items()
    activity.query('DELETE FROM reminders WHERE id=?',int(key))
    _items[:] = [r for r in _items if r['id']!=key]

def take_due(now=None):
    """Everything that must go off now. One-off items leave the list, repeating ones move on."""
    global last
    now = now or time.time()
    found = [r for r in items() if r['due']<=now]
    for row in found:
        remove(row['id'])
        if row['repeat'] is not None:
            add(row['kind'],row['text'],clock.following(datetime.fromtimestamp(row['due']),row['repeat'],datetime.fromtimestamp(now)),row['repeat'])
        last = row
    return found

def message(row,now=None):
    now = now or time.time()
    late = now-row['due']>90
    at = datetime.fromtimestamp(row['due'])
    if row['kind']=='timer':
        name = f"Your {row['text']} timer" if row['text'] else f"Your timer of {clock.length(row['seconds'])}"
        text = name+(' ran out ' if late else ' is done')
    elif row['kind']=='briefing':
        return 'Your briefing is ready. Say good morning to hear it.'
    elif row['kind']=='alarm':
        text = 'Your alarm was set for ' if late else f"It is {at.strftime('%H:%M')}, {title()}. Your alarm"
    else:
        text = 'Reminder: '+row['text']
    if late:
        when = clock.say(at,datetime.fromtimestamp(now)) if at.date()==datetime.fromtimestamp(now).date() else f'on {at.day} {clock.MONTHS[at.month-1].title()} at '+at.strftime('%H:%M')
        text += when.replace('today ','') if row['kind']!='reminder' else f'. This was for {when}, but I was not running'
    return text+'.'

TOAST = '''Add-Type -AssemblyName System.Windows.Forms
$n=New-Object System.Windows.Forms.NotifyIcon
$n.Icon=[System.Drawing.SystemIcons]::Information
$n.Visible=$true
$n.ShowBalloonTip(9000,'Maya',$env:JARVIS_REMINDER,'Info')
Start-Sleep 10
$n.Dispose()'''

async def to_telegram(row,text=None):
    """The same reminder on the user's phone, also when he is not at home."""
    import telegram_bot
    if not telegram_bot.on() or env('TELEGRAM_REMINDERS','1').strip()=='0':
        return
    if text is None:
        import briefing
        fresh = row['kind']=='briefing' and time.time()-row['due']<1800
        text = await briefing.text() if fresh else message(row)
    await telegram_bot.alert(('\u23f0 ' if row['kind']!='briefing' else '')+text)

def notify(text,urgent=True):
    """A sound and a Windows notification, also when the browser page is closed."""
    if os.name!='nt':
        return
    def ring():
        import winsound
        for _ in range(3 if urgent else 1):
            for tone,ms in ((880,140),(1175,140),(1568,240)):
                winsound.Beep(tone,ms)
            time.sleep(.35)
    threading.Thread(target=ring,daemon=True).start()
    import team
    if team.gaming or team.game:
        return          # a sound and his voice, but nothing over the game
    # The text travels as an environment variable, never as part of the script.
    exe = os.path.join(os.environ['SystemRoot'],'System32','WindowsPowerShell','v1.0','powershell.exe')
    subprocess.Popen([exe,'-NoProfile','-NonInteractive','-Command',TOAST],env=dict(os.environ,JARVIS_REMINDER=text[:200]),
                     creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

# ---- what the user can say ----

def _split(rest,alarm=False):
    """Separate 'to call Mom at 6' or 'at 6 to call Mom' into the text and the time."""
    now = datetime.now()
    for m in re.finditer(r'(?:^|(?<= ))(?:to|about|that) ',rest,re.I):
        found = clock.when(rest[:m.start()],now,alarm) if m.start() else None
        if found:
            return rest[m.end():],found
    body = re.sub(r'^(?:to|about|that|of) ','',rest,flags=re.I)
    for m in re.finditer(r'(?:^|(?<=[ ,]))(?=(?:in|after|at|on|today|tonight|tomorrow|the day after|every|daily|this|next|around|by|'+'|'.join(clock.DAYS)+r')\b)',body,re.I):
        found = clock.when(body[m.start():],now,alarm)
        if found:
            return body[:m.start()].strip(' ,'),found
    return body,None

def asked_now():
    """True just after the missing time was asked for."""
    return bool(waiting) and waiting[1]-time.time()>50

def parse(s):
    """(tool, arguments) for timers, alarms and reminders, else None."""
    global waiting
    low = s.lower()
    if waiting and time.time()<waiting[1]:
        found = clock.when(s) or clock.when('in '+s) or clock.when('at '+s)
        if found:
            text,waiting = waiting[0],None
            return _set('reminder',text,found)
    # timers
    m = re.fullmatch(r'(?:(?:set|start|create|make|give me|put on)(?: me)? )?(?:a |an |another |the |my )?(.*?) ?timer(?:(?: for| of|:)? (.+?))?(?: (?:called|named|for (?:the |my )?)(.+))?',s,re.I)
    if m:
        for length,name in ((m[2],m[3] or m[1]),(m[1],m[3] or (m[2] or '')),((m[2] or '')+(' for '+m[3] if m[3] else ''),m[1])):
            seconds = clock.duration(length) if length else None
            if seconds:
                name = re.sub(r'^(?:for )?(?:the |my |a )?','',(name or '').strip(),flags=re.I)
                return 'set_timer',dict(seconds=seconds,**(dict(name=name[:60]) if name else {}))
    m = re.fullmatch(r'(?:time|count down|countdown)(?: from| for)? (.+)',s,re.I)
    if m and clock.duration(m[1]):
        return 'set_timer',dict(seconds=clock.duration(m[1]))
    # alarms
    m = re.fullmatch(r'(?:(?:set|create|make)(?: me)? (?:an? |the |my )?alarm(?: clock)?|wake me(?: up)?|alarm)(?: for)? (.+)',s,re.I)
    if m:
        found = clock.when(m[1],alarm=True) or clock.when('at '+m[1],alarm=True)
        return _set('alarm','',found) if found else ('reminder_help',{})
    # reminders
    m = re.fullmatch(r"(remind me|(?:set|create|make|add)(?: me)? (?:a |another )?reminder|remember|don'?t (?:let me )?forget)(?: for)? (.+)",s,re.I)
    if m:
        seconds = clock.duration(re.sub(r'^(?:in|after) ','',m[2],flags=re.I))
        if seconds:            # a time and nothing to remember is a timer
            return 'set_timer',dict(seconds=seconds)
        text,found = _split(m[2])
        asked = m[1].lower()
        if found and text:
            return _set('reminder',text,found)
        if asked.startswith('remind') or 'reminder' in asked:
            if text and not found and not re.match(r'(?:when|if|once|as soon as)\b',text,re.I) and not re.search(r'\b(?:when i|when we|once i|as soon as)\b',text,re.I):
                return 'ask_when',dict(text=text[:200])
            return 'reminder_help',{}
    m = re.fullmatch(r"(?:(?:set|create|make|give me)(?: me)? )?(?:an? )?(.+?) reminder (?:for|to|about|that) (.+)",s,re.I)
    seconds = m and clock.duration(m[1])
    if seconds:
        return _set('reminder',m[2],(datetime.now()+timedelta(seconds=seconds),None))
    # looking and cancelling
    if re.fullmatch(r'(?:what|which|show|list|read|tell me|do i have)(?: me)?(?: are)?(?: all)?(?: any)?(?: my| the)? (?:reminders|timers|alarms|reminders and timers|timers and reminders)(?: (?:do i have|are (?:there|set|running|active)|have i set|set))?',low):
        return 'list_reminders',{}
    if re.fullmatch(r"(?:how (?:long|much time|much longer)(?: is| do i have)? (?:left|remaining|to go)?(?: (?:is )?(?:left )?(?:on|for|in) (?:the|my) (?:.+ )?timer)?|(?:time left|when is (?:the|my) timer done))",low) and ('left' in low or 'timer' in low or 'remaining' in low):
        return 'list_reminders',dict(kind='timer')
    m = re.fullmatch(r'(?:cancel|delete|remove|stop|clear|turn off|forget) (?:all|every)(?: of)?(?: my| the)? (reminders?|timers?|alarms?)',low)
    if m:
        return 'cancel_reminder',dict(which='all '+m[1].rstrip('s'))
    m = re.fullmatch(r'(?:cancel|delete|remove|stop|clear|turn off|forget)(?: the| my| that| this)? ?(.*?) ?(reminder|timer|alarm)(?: (?:to|about|for|at|called) (.+))?',low)
    if m:
        return 'cancel_reminder',dict(which=(m[2]+' '+' '.join(filter(None,(m[1],m[3])))).strip()[:200])
    m = re.fullmatch(r'(?:snooze|remind me again|again)(?: (?:it|that|this|the (?:alarm|reminder)))?(?: (?:for|in) (.+))?',low)
    if m and last and time.time()-last['due']<3600:
        seconds = clock.duration(m[1]) if m[1] else 600
        if seconds:
            return 'snooze',dict(seconds=seconds)
    return None

def _set(kind,text,found):
    at,repeat = found
    args = dict(kind=kind,due=at.timestamp())
    if text:
        args['text'] = text[:200]
    if repeat is not None:
        args['repeat'] = str(repeat)
    return 'set_reminder',args
