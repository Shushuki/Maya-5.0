import functools
import inspect
from datetime import datetime,timedelta
import activity
import appointments as ap
import gcal
from registry import jarvis_tool,schema,choice

TEXT = dict(type='string',minLength=1,maxLength=150)
WHEN = dict(type='string',minLength=1,maxLength=150,description="The user's own words, such as friday at 14:00, tomorrow from 2 to 4, this week")

def calm(fn):
    """Problems the user can solve are an answer, not a crash."""
    @functools.wraps(fn)
    async def run(*args,**kw):
        try:
            return await fn(*args,**kw)
        except gcal.Problem as exc:
            activity.event('calendar','problem / '+str(exc)[:70])     # fixed sentences, nothing from the calendar
            return str(exc)
    run.__signature__ = inspect.signature(fn)
    return run

@jarvis_tool('calendar_login','Connect or disconnect Google Calendar.',schema(['on'],on=dict(type='boolean')),'low')
@calm
async def calendar_login(on):
    if not on:
        import asyncio
        return await asyncio.to_thread(gcal.disconnect)
    await gcal.connect()
    return "Google's page opens in Firefox. Approve it there, and I will tell you when it works."

@jarvis_tool('calendar_events','Read the appointments of a day or period.',schema(when=WHEN),'low')
@calm
async def calendar_events(when='today'):
    found = ap.period(when)
    if not found:
        return await calendar_free(when) if ap.plan(when) else 'I need a day or period, such as Friday, this week or 3 January.'
    start,end,words = found
    rows = await gcal.events(start,end)
    if not rows:
        return f'Nothing {words} in your calendar.'
    gcal.last = rows[0] if len(rows)==1 else gcal.last
    return f"{len(rows)} appointment{'s' if len(rows)!=1 else ''} {words}. "+ap.listing(rows,(end-start).days>1 or start.date()!=(end-timedelta(seconds=1)).date())

@jarvis_tool('calendar_next','Find the next appointment, or when a certain one is.',schema(about=TEXT),'low')
@calm
async def calendar_next(about=''):
    now = datetime.now()
    rows = await gcal.events(now,now+timedelta(days=365))
    rows = ap.match(rows,about,None) if ap.names(about) else [e for e in rows if e['start']>=now and not e['allday']] or rows
    if not rows:
        return f'I found no {about} in your calendar for the coming year.' if about else 'Your calendar is empty for the coming year.'
    e = gcal.last = rows[0]
    return f"{e['title']} is {ap.on(e['start'])}, {ap.hours(e)}."

@jarvis_tool('calendar_free','Check if the user is free at a time or on a day.',schema(['when'],when=WHEN),'low')
@calm
async def calendar_free(when):
    found = ap.period(when)
    if found:
        start,end,words = found
    else:
        slot = ap.plan(when)
        if not slot:
            return 'I need a day or time, such as Friday or tomorrow at 14:00.'
        start,end = slot['start'],slot['end']
        words = f"{ap.on(start)}, {ap.hours(slot)}"
    rows = await gcal.events(start,end)
    return f'You are free {words}.' if not rows else f"{'You have' if len(rows)==1 else f'You have {len(rows)} things'} {words}: "+ap.listing(rows,(end-start).days>1)

async def ask_add(event):
    # Looking at that day first also shows a login problem before the user says yes.
    day = event['start'].replace(hour=0,minute=0)
    rows = await gcal.events(day,max(day+timedelta(days=1),event['end']))
    clash = [e for e in rows if not e['allday'] and not event['allday'] and e['start']<event['end'] and e['end']>event['start']]
    note = ''
    if any(ap.names(e['title'])==ap.names(event['title']) and e['start']==event['start'] and e['allday']==event['allday'] for e in rows):
        note = ' That is already in your calendar.'
    elif clash:
        note = f" You already have {clash[0]['title']} at {clash[0]['start']:%H:%M}."
    return gcal.propose(do='add',event=event,question=ap.say(event)+'.'+note+' Shall I add it?')

@jarvis_tool('calendar_add','Propose a new appointment. The user hears it and must say yes before it is saved.',schema(['title'],title=dict(type='string',minLength=1,maxLength=80),when=WHEN),'low')
@calm
async def calendar_add(title,when=''):
    slot = ap.plan(when) if when else None
    if not slot:
        event = dict(title=title)
        return gcal.propose(do='when',title=title,event=event,question=f'When is {title}?' if not when else f'I need an exact day and time for {title}. When is it?')
    slot.pop('timed')
    return await ask_add(dict(slot,title=title,repeat=None if slot['repeat'] is None else str(slot['repeat']),series=None,guests=False))

async def find(which):
    """One appointment, or a sentence that explains why not."""
    if ap.re.fullmatch(r'(?:it|that|this|that one|this one)(?: (?:appointment|meeting|event))?',which.strip(),ap.re.I) and gcal.last:
        return gcal.last
    if ap.re.match(r'(?:everything|all|every)\b',which.strip(),ap.re.I) or ap.re.fullmatch(r'appointments|meetings|events',which.strip(),ap.re.I):
        return 'I only change one appointment at a time. Which one?'
    now = datetime.now()
    about,when = ap.split(which)
    coming = await gcal.events(now,now+timedelta(days=365))
    rows = ap.match(coming,about,when)
    if ap.re.search(r'\bnext\b',about,ap.re.I) and rows:
        rows = [e for e in rows if not e['allday']][:1] or rows[:1]
    if not rows:
        return 'I found no appointment like that in the coming year.'
    if len(rows)>1:
        return 'Which one? '+ap.listing(rows,True,4)+' Say it again with the name and the day.'
    return rows[0]

def extra(e):
    return (' It repeats, and I only change this one.' if e['series'] else '')+(' Other people are invited, and Google will tell them.' if e['guests'] else '')

@jarvis_tool('calendar_delete','Propose to delete one appointment. The user must say yes first.',schema(['which'],which=dict(TEXT,description='Name of the appointment, and the day if known')),'low')
@calm
async def calendar_delete(which):
    e = await find(which)
    if isinstance(e,str):
        return e
    return gcal.propose(do='delete',event=e,question=ap.say(e)+'.'+extra(e)+' Shall I delete it?')

def ask_move(e,new):
    if new['start']<datetime.now()-timedelta(minutes=1) and not new['allday']:
        return 'That time has already passed.'
    after = dict(e,**new)
    return gcal.propose(do='move',old=e,event=after,question=f"Move {e['title']} from {ap.date(e['start'])}, {ap.hours(e)}, to {ap.date(after['start'])}, {ap.hours(after)}."+extra(e)+' Shall I move it?')

@jarvis_tool('calendar_move','Propose a new time for one appointment. Give the new time in "to", or a shift in minutes. The user must say yes first.',
             schema(['which'],which=dict(TEXT,description='Name of the appointment, and its day if known'),to=WHEN,minutes=dict(type='integer',minimum=-525600,maximum=525600)),'low')
@calm
async def calendar_move(which,to='',minutes=0):
    if not to and not minutes:
        return 'Where should I move it to? Say it again with the new day or time.'
    e = await find(which)
    if isinstance(e,str):
        return e
    if minutes:
        shift = timedelta(minutes=minutes)
        if e['allday'] and minutes%1440:
            return 'That one lasts all day. Give me a new day instead.'
        new = dict(start=e['start']+shift,end=e['end']+shift,allday=e['allday'])
    else:
        new = ap.moved(e,to) or ap.moved(e,'at '+to)
    return ask_move(e,new) if new else 'I need the new day or time, such as Friday at 14:00.'

@jarvis_tool('calendar_answer','The answer to a calendar question.',schema(['answer'],answer=choice('yes','no','change','again'),to=TEXT,title=TEXT),'low')
@calm
async def calendar_answer(answer,to='',title=''):
    ask = gcal.waiting()
    if not ask:
        return 'There is nothing to confirm.'
    if answer=='again':
        gcal.propose(**{k:v for k,v in ask.items() if k not in ('turn','until')})
        return 'Please say yes or no. '+ask['question'] if ask['do']!='when' else ask['question']
    gcal.drop()        # one yes, one change
    if ask['do']=='google':
        try:
            await gcal.approve(ask['call'],answer=='yes')
        except gcal.Approval as more:
            return google(more,ask['done'],ask['event'])
        except gcal.Problem as exc:
            return str(exc) if answer=='yes' else 'All right, nothing was changed.'
        return ask['done'] if answer=='yes' else 'All right, nothing was changed.'
    if answer=='no':
        return 'All right, nothing was changed.'
    e = ask['event']
    if answer=='change':
        if title:
            return await ask_add(dict(e,title=title))
        new = ap.moved(e,to)
        if not new:
            return 'I did not understand the new time. Nothing was changed.'
        return ask_move(ask['old'],new) if ask['do']=='move' else await ask_add(dict(e,**new))
    if ask['do']=='move' and ask['old']['allday']!=e['allday']:
        return 'I cannot change between all day and a fixed time. Do that one in Google Calendar.'
    done = dict(add='Added',move='Moved',delete='Deleted')[ask['do']]+f": {ap.say(e)}."
    gcal.last = None
    try:
        if ask['do']=='add':
            new = dict(await gcal.add(e),repeat=None)
            gcal.last = new if new['id'] and e['repeat'] is None else None
        elif ask['do']=='move':
            gcal.last = await gcal.move(ask['old'],e['start'],e['end'])
        else:
            await gcal.delete(e)
    except gcal.Approval as more:
        return google(more,done,e)
    return done

def google(more,done,event):
    """Google asks for its own approval too. Pass the question on, never answer it for the user."""
    if not more.possible:
        return 'Google wants an approval I cannot give here. Do this one in Google Calendar.'
    return gcal.propose(do='google',call=more.call,done=done,event=event,question='Google also asks: '+(more.message or done).rstrip('. ')+'. Shall I allow it?')

@jarvis_tool('calendar_help','Explain how to give an appointment.',schema(),'low')
def calendar_help():
    return 'Tell me what and when, such as: put dentist on my calendar Friday at 14:00, or move the dentist appointment to Monday at 10.'

def parse(text: str):
    return None

