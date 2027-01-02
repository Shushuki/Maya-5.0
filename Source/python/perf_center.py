"""Owner-only controls. Use the existing telemetry beat, never poll hardware from a page."""
import asyncio
import json
import time

import sys

import brains
import perf_games
import perf_simulator
from perf_history import History

import sections
import signals
import team

history=History()
MODES = {'auto':'Follow game detection', 'maximum':'Maximum intelligence',
         'gaming':'Gaming', 'heavy':'Heavy gaming'}
CAP = {'maximum':30, 'gaming':24, 'heavy':20}
selected = 'auto'
current = ''
pressure = False
hot = cool = 0
last = None


def profile_file():
    from config import DATA
    return DATA/'state'/'gaming-profiles.json'


def read_profiles():
    result = dict.fromkeys(CAP,'')
    try:
        saved = json.loads(profile_file().read_text('utf-8'))
        known = brains.profiles()
        for key in result:
            value = saved.get(key)
            if isinstance(value,str) and value!='uncensored' and known.get(value):
                result[key] = value
    except (OSError,ValueError,AttributeError):
        pass
    return result


def save_profiles(values):
    path = profile_file()
    path.parent.mkdir(parents=True,exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(values),'utf-8')
    temp.replace(path)


targets = read_profiles()
titles = perf_games.Profiles(profile_file().with_name('game-titles.json'),brains.profiles())
policy = {}
fps = 30
before = None
revision = 0
overridden = False
saving = asyncio.Lock()
notice = 'Saved game profiles ready.' if any(targets.values()) else 'Choose a gaming profile to opt in.'
attempt = None
retry_at = None
job = None


def tick(info):
    global pressure, hot, cool, last
    now = time.monotonic()
    if last is not None and now-last < 1:
        return
    last = now
    history.add(info,now)
    used, total = info.get('vram'), info.get('vram_total')
    # A full model cache and a burst of inference are normal. Require sustained
    # RAM pressure or both dedicated saturation and significant shared use.
    shared = info.get('gpu_shared')
    busy = ((info.get('ram') or 0) >= int(policy.get('ram',93)) or
            (used is not None and total and used/total >= .96 and (shared or 0) >= float(policy.get('shared',1))))
    hot, cool = (hot+1, 0) if busy else (0, cool+1)
    if hot >= 3:
        pressure = True
    elif cool >= 8:
        pressure = False
    signals.send('resources', cpu=info.get('cpu'), ram=info.get('ram'),
                 gpu=info.get('gpu'), vram_used=used, vram_total=total,
                 temp=info.get('temp'), gpu_shared=shared, pressure=pressure)
    apply()
    sections.refresh()


def apply():
    global current, attempt, revision, policy, fps
    gaming = team.gaming or titles.manual
    mode = ('gaming' if gaming else 'maximum') if selected == 'auto' else selected
    if mode != current:
        if mode != 'maximum' and current in ('','maximum') and before is None:
            revision = brains.manual_revision
        current, attempt = mode, None
    policy = titles.policy(team.game) if mode!='maximum' else {}
    resources=sys.modules.get('Brain.resources')
    if resources:
        resources.pause_background_vision=policy.get('vision')=='Pause background'
    fps = min(CAP[mode],int(policy.get('fps',30)),20 if pressure else 30)
    reason = 'Sustained load' if pressure else MODES[selected]
    if policy.get('work')=='Pause builds':
        reason+=' · builds paused'
    if signals.mode['name'] != mode or signals.mode['why'] != reason:
        limits = dict(ideas=False, learning=False) if mode != 'maximum' else {}
        if mode == 'heavy' or pressure or policy.get('work')=='Pause builds':
            limits['build'] = False
        signals.limit('performance', limits or None, mode, reason)
    schedule(mode)
    return fps


def desired(mode):
    if mode == 'maximum':
        return (targets['maximum'] or before) if before else None
    return policy.get('brain') or targets[mode] or targets['gaming']


def schedule(mode):
    global attempt, retry_at, job, notice, before, overridden
    if job and not job.done():
        return
    if (before or mode != 'maximum') and revision != brains.manual_revision:
        before, overridden = None, True
    if overridden:
        notice = 'Keeping your manual brain choice.'
        if mode == 'maximum':
            overridden = False
        return
    target = desired(mode)
    if not target:
        if mode == 'maximum' and notice.startswith('Live show'):
            notice = 'Game ended. Current brain retained.'
        return
    if attempt == (mode,target) and (retry_at is None or time.monotonic() < retry_at):
        return
    import stage
    if stage.live():
        notice = 'Live show · keeping the current brain until the show ends.'
        return
    if pressure and mode == 'maximum':
        notice = 'Waiting for memory pressure to ease before restoring the brain.'
        return
    if stage.asking or stage.busy():
        notice = 'Waiting for an idle, off-air moment.'
        return
    retry_at = None
    attempt = mode,target
    job = asyncio.create_task(change(mode,target,brains.manual_revision))


async def change(mode,target,started):
    global notice, before, revision, attempt, retry_at
    def allowed():
        return current == mode and desired(mode) == target and started == brains.manual_revision
    try:
        if allowed():
            old = brains.active
            result = await brains.for_game(mode != 'maximum', target, allowed)
            notice = result or 'Current brain retained.'
            if isinstance(result,brains.Confirmed):
                if mode == 'maximum':
                    before = None
                elif before is None:
                    before, revision = old, started
            else:
                import stage
                if not allowed() or (mode != 'maximum' and (stage.live() or stage.asking or stage.busy())):
                    attempt = None
    except Exception as exc:
        notice = 'Switch stopped · '+type(exc).__name__
    finally:
        # Let the normal scheduler recheck manual choices, pressure and live state.
        if mode == 'maximum' and before and allowed():
            retry_at = time.monotonic()+30
            notice += ' Retrying in 30 seconds when idle.'
        sections.refresh()


def performance():
    return dict(sub='Session settings · Gemma and Lumi defaults stay unchanged', cards=[
        dict(title=MODES.get(current,'Waiting for telemetry'), text=notice,
             facts=[['Brain',brains.model()], ['Load','High' if pressure else 'Normal' if last is not None else 'Waiting'],
                    ['Avatar cap',str(fps)+' FPS']],
             rows=[dict(title='Mode',control=dict(kind='choice',act='mode',value=selected,
                        choices=list(MODES.items())))]),
        dict(title='Background work',facts=[[w,'Allowed' if signals.may(w) else 'Deferred']
                                            for w in signals.WORK]),perf_simulator.card()])


async def gaming():
    try:
        names = await asyncio.wait_for(brains.installed(),2) or []
    except TimeoutError:
        names = []
    choices = [(k,k+' · '+v) for k,v in brains.profiles().items()
               if k!='uncensored' and brains.has(v,names)]
    defaults = dict(maximum='Previous brain',gaming='Keep current brain',heavy='Use gaming choice')
    return dict(sub='Saved on this PC · switches wait while live',cards=[
        dict(title='Switch only while idle and off air',text=notice,rows=[
            dict(title=MODES[k],control=dict(kind='choice',act=k,value=v,choices=[('',defaults[k])]+choices))
            for k,v in targets.items()]),
        dict(title='Returning from a game', text='Maximum selects the return profile. Leave it blank to resume your previous brain. A manual brain choice during a game wins.',
             buttons=[dict(text='Disable all changes',act='clear')]),titles.card(team.game,choices)])


async def act(key, value):
    global selected, attempt, notice, before, overridden
    if key.startswith('sim.'):
        return await perf_simulator.act(key,value)
    async with saving:
        if key.startswith('title.'):
            known=['']
            if key=='title.brain' and value:
                names=await brains.installed() or []
                known.extend(k for k,v in brains.profiles().items() if brains.has(v,names))
            if not await asyncio.to_thread(titles.update,key[6:],value,team.game,known):
                return 'Invalid game setting.'
            apply()
            sections.refresh()
            return 'Game settings updated.'
        if key == 'mode' and isinstance(value,str) and value in MODES:
            selected = value
        else:
            values = targets.copy()
            if key == 'clear':
                values = dict.fromkeys(CAP,'')
                cleared={k:{**v,'brain':''} for k,v in titles.saved.items()}
                if cleared:
                    import perf_benchmark
                    await asyncio.to_thread(perf_benchmark.save,titles.path,cleared)
                    titles.saved=cleared
            elif key in targets and isinstance(value,str) and (not value or
                    (value!='uncensored' and brains.has(brains.profiles().get(value),await brains.installed() or []))):
                values[key] = value
            else:
                return 'Invalid mode or unavailable profile.'
            try:
                await asyncio.to_thread(save_profiles,values)
            except OSError:
                return 'Could not save game profiles. Previous settings retained.'
            targets.update(values)
            if key == 'clear':
                before = None
            overridden = False
            notice = 'Automatic changes disabled.' if key=='clear' else 'Game profiles saved.'
        attempt = None
        apply()
        sections.refresh()
        return 'Mode updated.' if key=='mode' else notice


def hardware():
    r = signals.resources.copy()
    bars = [dict(name=label,value=r[k],of=top,text=str(r[k])+unit)
            for k,label,top,unit in [('gpu','GPU',100,'%'),('cpu','CPU',100,'%'),
                ('ram','System RAM',100,'%'),('vram_used','Dedicated VRAM',r.get('vram_total'),' GiB')]
            if r.get(k) is not None and top]
    age = time.monotonic()-last if last is not None else None
    return dict(sub='Existing Windows sensors · unavailable readings omitted',cards=[
        dict(title='Hardware',text='Waiting for fresh readings' if age is None or age>10 else 'Receiving samples',
             facts=[['Shared GPU memory',str(r['gpu_shared'])+' GiB' if r.get('gpu_shared') is not None else 'Unavailable'],
                    ['GPU temperature',str(r['temp'])+' °C' if r.get('temp') is not None else 'Unavailable']],bars=bars),history.card()]+(
        [dict(title='Sustained memory pressure',text='Background builds deferred until eight cooler samples. Chat stays on.')] if pressure else []))


async def diagnostic(key,value):
    if key=='diagnostics' and history.rows:
        from config import DATA
        await asyncio.to_thread(history.export,DATA/'diagnostics/session.json')
        return 'Saved Data/diagnostics/session.json with numeric samples only.'
    return 'Waiting for measurements.'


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
    import perf_benchmark as bench
    return dict(sub=bench.read(bench.folder()/'status.json').get('status','Offline results'),cards=bench.cards()+cards+[
        dict(title='Compare installed brains',text='Close Maya and run Test Her Brain.bat. Reopen this page afterwards. Review humor separately in the local report. No model is selected automatically.')])


def register():
    sections.register('performance',performance,act)
    sections.register('gaming',gaming,act)
    sections.register('hardware',hardware,diagnostic)
    import perf_benchmark
    sections.register('benchmark',benchmark,perf_benchmark.act)
