"""Owner-only controls. Use the existing telemetry beat, never poll hardware from a page."""
import asyncio
import json
import time

import brains
import sections
import signals
import team

MODES = {'auto':'Follow game detection', 'maximum':'Maximum intelligence',
         'gaming':'Gaming', 'heavy':'Heavy gaming'}
CAP = {'maximum':30, 'gaming':24, 'heavy':20}
selected = 'auto'
current = ''
pressure = False
hot = cool = 0
last = None
targets = dict.fromkeys(CAP, '')
notice = 'Model changes are off. Choose a tested profile for each mode to opt in.'
attempt = None
job = None


def tick(info):
    global pressure, hot, cool, last
    now = time.monotonic()
    if last is not None and now-last < 1:
        return
    last = now
    used, total = info.get('vram'), info.get('vram_total')
    busy = ((info.get('gpu') or 0) >= 96 or
            (used is not None and total and used/total >= .93) or
            (info.get('ram') or 0) >= 93)
    hot, cool = (hot+1, 0) if busy else (0, cool+1)
    if hot >= 3:
        pressure = True
    elif cool >= 8:
        pressure = False
    signals.send('resources', cpu=info.get('cpu'), ram=info.get('ram'),
                 gpu=info.get('gpu'), vram_used=used, vram_total=total,
                 temp=info.get('temp'), pressure=pressure)
    apply()
    sections.refresh()


def apply():
    global current, attempt, job, notice
    gaming = team.gaming
    mode = ('gaming' if gaming else 'maximum') if selected == 'auto' else selected
    if mode != current:
        current, attempt = mode, None
    fps = min(CAP[mode], 20 if pressure else 30)
    reason = 'Sustained load' if pressure else MODES[selected]
    if signals.mode['name'] != mode or signals.mode['why'] != reason:
        limits = dict(ideas=False, build=False, learning=False) if mode != 'maximum' else None
        signals.limit('performance', limits, mode, reason)
    target = targets[mode]
    if not target or attempt == (mode,target) or (job and not job.done()):
        return fps
    import stage
    if stage.live() or stage.asking or stage.busy() or (pressure and mode == 'maximum'):
        notice = 'Waiting for an idle, off-air moment.'
        return fps
    attempt = mode,target
    job = asyncio.create_task(change(mode,target))
    return fps


async def change(mode, target):
    global notice
    try:
        if current == mode and targets[mode] == target:
            notice = await brains.for_game(mode != 'maximum', target,
                       lambda: current == mode and targets[mode] == target) or 'Current brain retained.'
    except Exception as exc:
        notice = 'Switch stopped · '+type(exc).__name__
    finally:
        sections.refresh()


def performance():
    return dict(sub='Session settings · Gemma and Lumi defaults stay unchanged', cards=[
        dict(title=MODES.get(current,'Waiting for telemetry'), text=notice,
             facts=[['Brain',brains.model()], ['Load','High' if pressure else 'Normal' if last is not None else 'Waiting'],
                    ['Avatar cap',str(20 if pressure else CAP.get(current,30))+' FPS']],
             rows=[dict(title='Mode',control=dict(kind='choice',act='mode',value=selected,
                        choices=list(MODES.items())))]),
        dict(title='Background work',facts=[[w,'Allowed' if signals.may(w) else 'Deferred']
                                            for w in signals.WORK])])


async def gaming():
    try:
        names = await asyncio.wait_for(brains.installed(),2) or []
    except TimeoutError:
        names = []
    choices = [('', 'Keep current brain')] + [(k,k+' · '+v) for k,v in brains.profiles().items()
               if k!='uncensored' and brains.has(v,names)]
    return dict(sub='Optional automatic profile changes for this session',cards=[
        dict(title='Switch only while idle and off air',text=notice,rows=[
            dict(title=MODES[k],control=dict(kind='choice',act=k,value=v,choices=choices))
            for k,v in targets.items()]),
        dict(title='Returning from a game', text='Choose a maximum profile to return to it. An empty selection keeps the active brain. Test larger models privately before using them.',
             buttons=[dict(text='Disable all changes',act='clear')])])


async def act(key, value):
    global selected, attempt, notice
    if key == 'clear':
        targets.update(dict.fromkeys(CAP,''))
        notice = 'Automatic changes disabled.'
    elif key == 'mode' and isinstance(value,str) and value in MODES:
        selected = value
    elif key in targets and isinstance(value,str) and (not value or
            (value!='uncensored' and brains.has(brains.profiles().get(value),await brains.installed() or []))):
        targets[key] = value
        notice = 'Profile selection updated.'
    else:
        return 'Invalid mode or unavailable profile.'
    attempt = None
    apply()
    sections.refresh()
    return 'Session settings updated.'


def hardware():
    r = signals.resources.copy()
    bars = [dict(name=label,value=r[k],of=top,text=str(r[k])+unit)
            for k,label,top,unit in [('gpu','GPU',100,'%'),('cpu','CPU',100,'%'),
                ('ram','System RAM',100,'%'),('vram_used','Dedicated VRAM',r.get('vram_total'),' GiB')]
            if r.get(k) is not None and top]
    age = time.monotonic()-last if last is not None else None
    return dict(sub='Existing Windows sensors · unavailable readings omitted',cards=[
        dict(title='Hardware',text='Waiting for fresh readings' if age is None or age>10 else 'Receiving samples',
             facts=[['GPU temperature',str(r['temp'])+' °C' if r.get('temp') is not None else 'Unavailable']],bars=bars)])


def report():
    from config import DATA
    try:
        data = json.loads((DATA/'brain-test'/'numbers.json').read_text('utf-8'))
        cards = []
        for name,row in data['table'].items():
            cards.append(dict(title=name, facts=[
                ['Median',str(row['middle_seconds'])+' s'], ['Slow (p90)',str(row['slow_seconds'])+' s'],
                ['Wrong or missing',str(row['wrong']+row['nothing'])+' / '+str(row['answers'])],
                ['Model on GPU',str(row['card'])+' GiB']]))
        return cards
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


async def benchmark():
    cards = await asyncio.to_thread(report)
    return dict(sub='Offline results · text only',cards=cards+[
        dict(title='Compare installed brains',text='Close Maya and run Test Her Brain.bat. Reopen this page afterwards. Review humor separately in the local report. No model is selected automatically.')])


def register():
    sections.register('performance',performance,act)
    sections.register('gaming',gaming,act)
    sections.register('hardware',hardware)
    sections.register('benchmark',benchmark)
