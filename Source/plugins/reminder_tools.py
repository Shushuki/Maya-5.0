import re
import time
from datetime import datetime
import clock
import reminders
import team
from registry import jarvis_tool,schema,choice
from plugins_text import you

WORDS = dict(type='string',minLength=1,maxLength=200)

@jarvis_tool('set_timer','Start a countdown.',schema(['seconds'],seconds=dict(type='integer',minimum=1,maximum=366*86400),name=dict(type='string',maxLength=60)),'low')
def set_timer(seconds,name=''):
    reminders.add('timer',name,time.time()+seconds,seconds=seconds)
    return f"{name[:1].upper()+name[1:]+' timer' if name else 'Timer'} set for {clock.length(seconds)}."

@jarvis_tool('set_reminder','Save an alarm or reminder at an exact time.',schema(['kind','due'],kind=choice('alarm','reminder','briefing'),due=dict(type='number'),
             text=WORDS,repeat=choice('daily','weekdays',*'0123456')),'low')
def set_reminder(kind,due,text='',repeat=None):
    repeat = int(repeat) if repeat and repeat.isdigit() else repeat
    at = datetime.fromtimestamp(due)
    reminders.add(kind,text,at,repeat)
    when = clock.say(at,repeat=repeat)
    near = due-time.time()
    extra = f', in {clock.length(round(near/60)*60)}' if repeat is None and 60<=near<6*3600 else ''
    if kind=='briefing':
        return f'I will brief you {when}.'
    return f'Alarm set for {when}{extra}.' if kind=='alarm' else f'I will remind you {when}{extra}: {you(text)}.'

@jarvis_tool('add_reminder','Set a reminder. Give the text and the time in the user\'s own words, such as "tomorrow at 18:00", "in 20 minutes" or "every weekday at 7".',
             schema(['text','when'],text=WORDS,when=WORDS),'low')
def add_reminder(text,when):
    found = clock.when(when) or clock.when('at '+when)
    if not found or found[0]<=datetime.now():
        # The model passed on no usable time. Ask for it instead of failing.
        raise team.Asked(ask_when(text),'Reminder')
    kind = 'briefing' if re.match(r'(?:(?:give|read)(?: me)? )?(?:my |the |a )?(?:morning |daily )?brief(?:ing)?\b(?: me)?',text,re.I) else 'reminder'
    return set_reminder(kind,found[0].timestamp(),text,None if found[1] is None else str(found[1]))

@jarvis_tool('ask_when','Ask for the missing time of a reminder.',schema(['text'],text=WORDS),'low')
def ask_when(text):
    reminders.waiting = text,time.time()+60
    return 'When should I remind you?'

@jarvis_tool('reminder_help','Explain how to give a time.',schema(),'low')
def reminder_help():
    return 'I need a time I can check, such as in 20 minutes, at 18:30, tomorrow at 8 or every weekday at 7.'

def describe(row):
    if row['kind']=='timer':
        return f"{row['text']+' timer' if row['text'] else 'timer'} with {clock.length(row['due']-time.time())} left"
    when = clock.say(datetime.fromtimestamp(row['due']),repeat=row['repeat'])
    if row['kind']=='briefing':
        return f'briefing {when}'
    return f'alarm {when}' if row['kind']=='alarm' else f"{you(row['text'])}, {when}"

@jarvis_tool('list_reminders','Read out timers, alarms and reminders.',schema(kind=choice('timer','alarm','reminder')),'low')
def list_reminders(kind=None):
    rows = [r for r in reminders.items() if kind in (None,r['kind'])]
    if not rows:
        return 'No timer is running.' if kind=='timer' else 'You have no timers, alarms or reminders.'
    more = f' And {len(rows)-6} more.' if len(rows)>6 else ''
    text = '; '.join(describe(r) for r in rows[:6])
    return text[:1].upper()+text[1:]+'.'+more

@jarvis_tool('cancel_reminder','Cancel a timer, alarm or reminder.',schema(['which'],which=WORDS),'low')
def cancel_reminder(which):
    import memory
    every,_,rest = which.partition(' ') if which.startswith('all ') else ('','',which)
    kind,_,about = rest.partition(' ')
    rows = [r for r in reminders.items() if r['kind']==kind]
    if not rows:
        return f'There is no {kind} to cancel.'
    if every:
        for row in rows:
            reminders.remove(row['id'])
        return f"Cancelled {len(rows)} {kind}{'s' if len(rows)!=1 else ''}."
    if about:
        seconds,found = clock.duration(about),clock.when('at '+about) or clock.when(about)
        asked = memory.words(about)
        rows = [r for r in rows if asked&memory.words(r['text']) or seconds and r['seconds']==seconds
                or found and datetime.fromtimestamp(r['due']).strftime('%H:%M')==found[0].strftime('%H:%M')]
        if not rows:
            return f'I found no {kind} like that.'
    if len(rows)>1:
        return 'Which one? '+'; '.join(describe(r) for r in rows[:4])+'.'
    reminders.remove(rows[0]['id'])
    return 'Cancelled: '+describe(rows[0]).replace(' with ',', ')+'.'

@jarvis_tool('snooze','Repeat what went off last after a while.',schema(['seconds'],seconds=dict(type='integer',minimum=10,maximum=86400)),'low')
def snooze(seconds):
    row = reminders.last
    if not row:
        return 'There is nothing to snooze.'
    if row['kind']=='timer':
        reminders.add('timer',row['text'],time.time()+seconds,seconds=seconds)
    else:
        reminders.add(row['kind'],row['text'],time.time()+seconds)
    return f'I will tell you again in {clock.length(seconds)}.'

def parse(text: str):
    return None

