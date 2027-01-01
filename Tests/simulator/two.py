"""Practice evenings with Robin and Maya alone, through the same doors that Robin uses: the real main.Session, "start co-hosting", typed and spoken sentences.

    python python/tests/simulator/two.py --brain pretend --seeds 40            how long she is silent, and why
    python python/tests/simulator/two.py --brain gemma --talk lamp --minutes 5       a whole talk, for reading
Nobody hears anything: the sound is only as long as it would be, Twitch, OBS and VTube Studio are pretend, and the clock jumps over waiting.
Only Maya's own thinking counts as it is. What Robin says comes from the same brain (or from a list), and the time for that does not count.
"""
import argparse
import asyncio
import contextlib
import json
import os
import random
import re
import shutil
import statistics
import sys
import threading
import time
import types
from pathlib import Path
HOME = Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import run
import sandbox
import talks

# name: (who Robin is tonight, how Robin talks, seconds until an answer (low, high), how often Robin answers a line that asked nothing, first words)
TALKS = dict(
    lamp=('You bought an ugly second-hand lamp today and you are amused by it. You had a normal day.','You are in the mood to talk. One or two casual sentences, sometimes a question back.',(3,9),.75,'i bought a really ugly lamp today'),
    busy=('You are repairing a bicycle wheel at your desk and only half listening.','Very short answers of one to four words, often without interest.',(6,20),.25,'hey, im fixing a wheel'),
    curious=('You wonder what she thinks about things, and you like to disagree.','You ask her for reasons, and you disagree politely now and then.',(3,8),.85,'do you think it is weird to eat breakfast for dinner?'),
    tired=('It was a long day at work, a colleague was annoying, and you are tired but fine.','Calm, a little slow, one sentence at a time.',(8,25),.45,'long day today. my colleague talked for two hours about printers'),
    plans=('You are planning a small trip to the coast by train and can not decide on the day.','You think out loud and change your mind.',(4,12),.7,'im thinking about a trip to the coast by train, but i dont know which day'),
    away=('You said hello, and then you walk away from the desk for a long time.','You write two short messages in all.',(4,8),.0,'hi maya, i just sat down with some tea'))
FORM = dict(type='object',properties=dict(message=dict(type='string',maxLength=160)),required=['message'])
LIST = ['i bought a really ugly lamp today','it looks like a pineapple with a job','why do you think that?','ok','it was four euros at a flea market and the seller told me its whole life story','haha fair','do you like lamps at all?','i might put it in the hallway']

class Page:
    """The connection to the page. Keeps what it is told."""
    closed = False
    def __init__(self): self.rows = []
    async def send_json(self,d): self.rows.append((sandbox.clock.now,d['kind'],d.get('data')))

NET = None                       # rehearsal.py: takes the log, and puts a pretend Twitch behind the real reader
BEFORE = ()                      # what Robin says to her in private, before the show
def words(text): return len(re.sub(r'<[^>]*>','',str(text)).split())
def seconds(text): return .5+words(text)/2.7

async def evening(args,seed,name,log):
    import main,stage,speech_gate,director,conversation,twitch_chat,engine,brains
    body = sys.modules['jarvis_plugin_maya_vtuber']
    small = sys.modules['jarvis_plugin_small_talk']
    random.seed(seed)
    rng = random.Random(seed*7+1)
    page = Page()
    clock = sandbox.clock
    main.present = sess = main.Session(page)
    sess.voice.output,sess.voice.enabled = True,True
    sess.save_turns = False
    speaking = asyncio.Queue()
    waiting = [0]
    async def play(text,length,born):
        """What speech_gate.play does, on the clock of the practice evening."""
        speech_gate.now = [0.]*10,10,time.monotonic()
        try:
            end = clock.now+length
            while end-clock.now>.002:
                if born!=speech_gate.epoch: return False
                await asyncio.sleep(min(.1,end-clock.now))
            return born==speech_gate.epoch
        finally: speech_gate.now = None
    async def worker():          # the same steps as main._maya_speech_worker, which has a thread and a clock of its own
        while True:
            text,born,how = await speaking.get()
            try:
                if born!=speech_gate.epoch: continue
                if not how['own'] and stage.live() and (how['private'] or not await stage.fit(text,lambda:born==speech_gate.epoch)):
                    log.append(dict(at=clock.now,kind='only shown',text=text)); continue
                body._IS_SPEAKING = True
                sess.voice.post('playing',True)
                live = stage.live() and not how['private'] and not how['own']
                if live and hasattr(director,'answers_robin'): director.answers_robin(text)
                began = clock.now
                whole = await play(text,seconds(text),born)
                log.append(dict(at=clock.now,start=began,kind='answer',text=text,whole=whole))
                if live and born==speech_gate.epoch: director.told_robin(text)
            finally:
                body._IS_SPEAKING = False
                waiting[0] -= 1
                sess.voice.post('playing',False)
    def aloud(text,fallback,private=False,own=False,only=False):
        if text and text.strip():
            waiting[0] += 1
            speaking.put_nowait((text,speech_gate.epoch,dict(private=private,own=own,only=only)))
    main._speak_maya_anime_async = aloud
    small.talking = lambda:bool(speech_gate.now or waiting[0] or body._IS_SPEAKING)
    real_say = stage.say if not hasattr(stage.say,'real') else stage.say.real
    class Sound:
        def __init__(self,text): self.text = text
        def __len__(self): return int(seconds(self.text)*24000)
    small.her_voice = lambda:types.SimpleNamespace(prepare=lambda *a:None,sound=lambda text:(Sound(text),24000))
    async def to_thread(fn,*a,**k):
        if fn is speech_gate.play:
            began = clock.now
            whole = await play(a[0].text,seconds(a[0].text),a[2])
            log.append(dict(at=clock.now,start=began,kind='own',text=stage.tidy(a[0].text),whole=whole))
            return whole
        return fn(*a,**k)
    asyncio.to_thread = to_thread
    hush = getattr(speech_gate.stop,'real',speech_gate.stop)
    def stop():
        if speech_gate.now: log.append(dict(at=clock.now,kind='silent at once'))
        hush()
    stop.real = hush
    speech_gate.stop = stop
    async def read(channel,heard,stopped=lambda:False,log_=None): await asyncio.sleep(1e6)
    if NET: NET(log)
    else: twitch_chat.read = read
    body._ensure_vts_and_obs = lambda:'ready.'
    body._wait_port = lambda *a:asyncio.sleep(0,True)
    engine._three = args.engine=='3'
    speech_gate.now = None
    w = asyncio.ensure_future(worker())
    async def says(text,how='question'):
        log.append(dict(at=clock.now,kind='robin',text=text,cut=bool(speech_gate.now)))
        sess.voice.talked = -99
        await sess.receive(how,(sess.voice.input_version,text) if how=='speech' else text)
        for _ in range(600):
            # Her turn may wait for things besides the brain (searching her memory for example), so the clock is real until she has an answer
            with (sandbox.works() if args.brain!='pretend' and sess.task and not sess.task.done() else contextlib.nullcontext()):
                await asyncio.sleep(.1)
            if sess.free(): break
        else:
            log.append(dict(at=clock.now,kind='NO ANSWER',text=str([(k,str(d)[:160]) for at,k,d in page.rows if k not in ('playing',)][-6:])))
            if args.brain!='pretend':
                import io
                f = io.StringIO()
                for x in asyncio.all_tasks(): x.print_stack(file=f,limit=6)
                (HOME/'stuck.txt').write_text(f.getvalue(),'utf-8')
            await sess.interrupt()
    kept = files()
    for text in BEFORE:
        await says(text)
        while speech_gate.now or waiting[0] or not sess.free(): await asyncio.sleep(.1)
    await sess.receive('question',args.start)
    for _ in range(400):
        await asyncio.sleep(.1)
        if stage.showing(): break
    else: raise SystemExit('The co-host did not start: '+str([r[1:] for r in page.rows][-12:])[:1500])
    began = clock.now
    end = began+args.minutes*60
    async def quiet(limit):
        """Until she finished a line and nothing is on its way."""
        while clock.now<limit and (speech_gate.now or waiting[0] or not sess.free()): await asyncio.sleep(.1)
    await quiet(end)
    me,style,(low,high),often,first = TALKS[name]
    sent = 0
    async def line():
        if args.brain=='pretend': return LIST[sent%len(LIST)]
        said = '\n'.join(('Maya: ' if r['kind'] in ('own','answer') else 'You: ')+r['text'] for r in log if r['kind'] in ('own','answer','robin'))[-1500:]
        with sandbox.frozen():
            raw = await run_ask([dict(role='system',content=f'You are Robin, an ordinary person who talks with Maya, an AI companion, at a desk in the evening. {me} {style} You write like people type: lower case, no emojis. Answer what she said last, or go on with your own subject. Never repeat yourself. Answer as JSON.'),dict(role='user',content=f'The talk so far:\n{said}\n\nWrite the next message of Robin.')],FORM,.9,70,go_on=lambda:True)
        return str(json.loads(raw).get('message') or '')[:160]
    for part in (args.script.split('|') if args.script else ()):          # "3:take over|200:i'm back": seconds after the start, and what Robin says then. ~ in front: also when she is speaking
        at,text = part.split(':',1)
        while clock.now<began+float(at) and stage.showing(): await asyncio.sleep(.2)
        if not text.startswith('~'): await quiet(clock.now+40)
        await says(text.lstrip('~'))
        if text.startswith('start'): 
            while not stage.showing(): await asyncio.sleep(.1)
    if args.script: sent,first = 10**6,''
    else:
        await asyncio.sleep(rng.uniform(2,5))
        await says(first); sent = 1
    seen = len(log)
    stops = args.stop or (3 if args.brain=='pretend' else 2 if name=='away' else 10**6)
    while clock.now<end and stage.showing():
        await asyncio.sleep(.2)
        if args.script: continue
        mine = [r for r in log[seen:] if r['kind'] in ('own','answer')]
        if not mine or sent>=stops: continue
        seen = len(log)
        last = mine[-1]
        if not last.get('whole',True): continue
        if last['kind']=='answer' or '?' in last['text'] or rng.random()<often:
            if last['kind']=='own' and '?' not in last['text'] and rng.random()>often: continue
            await asyncio.sleep(rng.uniform(low,high))
            if speech_gate.now and rng.random()<.6: await quiet(end)          # Robin mostly lets her finish
            if any(r['kind'] in ('own','answer') for r in log[seen:]) and rng.random()<.5: seen = len(log)-1
            try: text = await line()
            except Exception as exc: print('robin has no line',repr(exc)); text = 'hm'
            await says(text); sent += 1
            seen = next((n for n in range(len(log)-1,-1,-1) if log[n]['kind']=='robin'),len(log)-1)+1
    if args.over:                # Robin talks into a line of hers
        while not speech_gate.now: await asyncio.sleep(.05)
        await asyncio.sleep(.6)
        at = clock.now
        await says('wait, i have a better idea')
        log.append(dict(at=at,kind='broke in'))
        await asyncio.sleep(40)
    over = clock.now
    if stage.showing():
        await sess.interrupt('new command')
        await sess.receive('question','stop practice' if 'co-host' not in args.start else 'stop co-hosting')
    for n in range(200):
        if not stage.showing(): break
        await asyncio.sleep(.1)
    log.append(dict(at=clock.now,kind='over',text=f'over {clock.now-over:.1f} s after the end or the word stop'))
    await asyncio.sleep(20)
    w.cancel()
    log.extend(dict(at=at,kind='viewer',text=str(d)[16:]) for at,k,d in page.rows if k=='log' and str(d).startswith('Practice viewer '))
    log.append(dict(at=clock.now,kind='files',text='changed on disk: '+str([k for k,v in files().items() if kept.get(k)!=v])))
    return dict(page=page.rows,began=began,end=end)

def files():
    """Everything that this copy of the program keeps: name and checksum."""
    import hashlib
    return {str(f.relative_to(run.HERE)).replace('\\','/'):hashlib.sha1(f.read_bytes()).hexdigest() for d in (run.HERE/'own',run.SHOW) if d.exists() for f in d.rglob('*') if f.is_file() and '__pycache__' not in str(f)}

def measure(log,info,pace):
    """Silences between the end of a sound of hers and the beginning of the next thing, and what the page showed."""
    rows = sorted((r for r in log if r['kind'] in ('own','answer','robin')),key=lambda r:r.get('start',r['at']))
    gaps = []
    for a,b in zip(rows,rows[1:]):
        if a['kind']!='robin' and b['kind']=='own' and info['began']<=a['at']<info['end']:
            gaps.append(dict(gap=b['start']-a['at'],after=a['kind'],at=a['at']))
    shown = [(at,k,d) for at,k,d in info['page'] if k in ('state','playing')]
    own = [r for r in log if r['kind']=='own']
    right = sum(any(k=='playing' and d and abs(at-r['start'])<.3 for at,k,d in shown) and any(k=='playing' and not d and abs(at-r['at'])<.5 for at,k,d in shown) for r in own)
    return gaps,right,len(own)

def load(args,name):
    talks.run.prepare(name)
    for d in ('interface','web'):
        if (run.APP/d).exists(): shutil.copytree(run.APP/d,run.SHOW/d,ignore=lambda f,names:[n for n in names if n=='node_modules'])
    sandbox.set_clock()
    loop = asyncio.SelectorEventLoop(sandbox.Jump())
    asyncio.set_event_loop(loop)
    talks.load(args.brain)
    from unittest.mock import MagicMock
    sandbox.arm()
    for n in sandbox.NO_IMPORT:
        fake = MagicMock(name=n); fake.__spec__ = None; sys.modules[n] = fake
    old = sys.argv
    sys.argv = ['main.py','--no-open','--no-hotkeys','--no-watch']
    import main
    sys.argv = old
    import registry,stage
    registry.discover()
    import voice
    voice.threading = types.SimpleNamespace(Thread=lambda *a,**k:types.SimpleNamespace(start=lambda:None,is_alive=lambda:True),Event=threading.Event)       # no worker of its own: it would use the real clock
    global run_ask
    if args.brain=='pretend':
        n = [0]
        async def pretend(messages,form=None,*a,**k):
            keys = (form or {}).get('properties',{})
            if 'line' not in keys: return await run.pretend(messages,form)
            out = json.loads(await run.pretend(messages,form)); n[0] += 1
            r = random.Random(n[0])
            out['line'] = out['line'][:-1]+r.choice(['.','.','?'])
            then = r.choice(['done','done','more','more']) if '?' not in out['line'] else 'waits'
            if args.brain and 'then' in keys: out.update(then=then,next='zebra crossing paint' if then=='more' else '',worth=r.choice([1,2,2,3]))
            return json.dumps(out)
        run_ask,stage.ask = pretend,pretend
        import banter
        async def think(*a,**k): return json.dumps(dict(about='x',idea='y',line='Fine, a small answer.'))
    else:
        real,one = stage.ask,asyncio.Lock()
        async def ask(*a,**k):
            with sandbox.works():
                async with one: return await real(*a,**k)
        async def theirs(*a,**k):
            async with one: return await real(*a,**k)
        run_ask,stage.ask = theirs,ask
        stage.model = lambda:(run.BRAINS[args.brain],{})
        import brains
        brains.active = '',run.BRAINS[args.brain]
    return loop,main

def main_(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--brain',choices=list(run.BRAINS),default='pretend'); p.add_argument('--engine',choices=['classic','3'],default='3'); p.add_argument('--seeds',type=int,default=1); p.add_argument('--seed',type=int,default=1)
    p.add_argument('--talk',default='lamp'); p.add_argument('--minutes',type=float,default=3.); p.add_argument('--stop',type=int,default=0); p.add_argument('--out',default='two'); p.add_argument('--over',action='store_true'); p.add_argument('--read',action='store_true')
    p.add_argument('--script',default='')
    p.add_argument('--start',default='start co-hosting',help='what Robin says to begin, for example: start practice mode with viewers')
    args = p.parse_args(argv)
    if args.brain!='pretend' and talks.running(): sys.exit('Maya is running. Close her first.')
    loop,_ = load(args,re.sub(r'\W','',args.out))
    import importlib
    try: import pace
    except ImportError: pace = None
    out = run.HERE/'reports'; out.mkdir(exist_ok=True)
    gaps,right,own,whole = [],0,0,[]
    for name in args.talk.split(','):
        for seed in range(args.seed,args.seed+args.seeds):
            log = []
            if pace: pace._said.clear()
            zero = sandbox.clock.now
            info = loop.run_until_complete(evening(args,seed,name,log))
            g,r,o = measure(log,info,pace)
            gaps += [dict(x,talk=name,seed=seed) for x in g]; right += r; own += o
            rows = [*log,*(dict(at=at-1000,kind='pace',text=t) for at,t in (pace._said if pace else ()))]
            rows.sort(key=lambda r:r.get('start',r['at']))
            whole.append(dict(talk=name,seed=seed,rows=rows))
            if args.brain!='pretend' or args.read:
                print(f'\n== {name}, seed {seed}, {args.brain}')
                for r in rows:
                    t = r.get('start',r['at'])-info['began']
                    print(f"{int(t)//60:3}:{int(t)%60:02} "+(f"ROBIN {r['text']}" if r['kind']=='robin' else f"  MAYA {'~ ' if r['kind']=='own' else ''}{r['text']}{'' if r.get('whole',True) else ' [broken off]'}" if r['kind'] in ('own','answer') else f"         . {r['kind'] if r['kind']!='pace' else ''} {r.get('text','')}"),flush=True)
    (out/(args.out+'.json')).write_text(json.dumps(whole,ensure_ascii=False),'utf-8')
    if gaps:
        s = sorted(x['gap'] for x in gaps)
        q = lambda f:round(s[min(len(s)-1,int(len(s)*f))],1)
        print(f'\nsilences before a line of her own: {len(s)} | shortest {q(0)} | a quarter under {q(.25)} | half under {q(.5)} | 90% under {q(.9)} | longest {s[-1]:.1f} s')
        first = sorted(x['gap'] for x in gaps if x['after']=='answer')
        if first: print(f'after an answer to Robin: {len(first)} | under 5 s: {sum(x<5 for x in first)} | half under {first[len(first)//2]:.1f} | longest {first[-1]:.1f} s')
    print(f'own lines {own}, page showed that she speaks: {right} | tried to get out:',sorted(set(sandbox.blocked))[:6])
    return whole,gaps
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main_()
    sys.stdout.flush()
    os._exit(0)
