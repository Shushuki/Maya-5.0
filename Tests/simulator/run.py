"""A practice show of Maya with a pretend chat, a virtual clock and a score sheet. Nothing is streamed and nobody hears anything.

    python Tests/simulator/run.py --brain gemma --situation normal --minutes 20
    more: --engine classic|3   --brain gemma|qwen|pretend   --judge (the chats that are only for comparing)   --seed 1   --viewers 12   --out name

- The real loop of maya_twitch_live, the real director, stage.check and stage.say. Only the voice, the avatar, OBS and Twitch are left out.
- It runs in a copy of the program in the folder for temporary files, shut in by sandbox.py. The reports go to the folder "reports" beside that copy.
- The clock jumps over waiting. Only the time that Maya's brain works counts as it is, so the silences are true.
- What viewers answer to her comes from the same brain; the time for that does not count. Nothing of a practice show is kept as an example for her.
"""
import argparse
import asyncio
import contextlib
import importlib.util
import json
import os
import random
import re
import shutil
import statistics
import sys
import tempfile
import time
import types
from pathlib import Path
HOME = Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import chats
import sandbox
import score
import shows
APP = HOME.parent.parent/'Source'
HERE = Path(os.environ.get('MAYA_PRACTICE') or Path(tempfile.gettempdir())/'maya-practice')
SHOW = HERE/'show'
BRAINS = dict(gemma='hf.co/unsloth/gemma-4-12b-it-GGUF:Q4_K_M',qwen='qwen3:8b',pretend='pretend')

def prepare(name):
    """A fresh copy of the program without its data, with every path of C:\\Jarvis pointed into the practice folder."""
    global SHOW
    SHOW = HERE/f'show-{name}'
    if SHOW.exists():
        shutil.rmtree(SHOW)
    for d in ('python','plugins','setup'):
        (SHOW/d).mkdir(parents=True)
        for f in (APP/d).iterdir():
            if f.is_file() and (f.suffix=='.py' or f.suffix in ('.txt','.json') and d!='setup') and not f.name.startswith('.env'):
                shutil.copy(f,SHOW/d/f.name)
    own = HERE/'own'
    (own/'Config'/'secrets').mkdir(parents=True,exist_ok=True)
    (own/'Config'/'places.json').write_text(json.dumps(dict(version='practice',media=str(own/'media'),shared=str(own/'Shared'))),'utf-8')
    for f in SHOW.rglob('*.py'):
        old = f.read_bytes()
        new = re.sub(rb"C:(\\\\|\\|/)Jarvis(?![\w-])",str(own).replace('\\','/').encode(),old)
        if new!=old:
            f.write_bytes(new)
    sandbox.HERE = HERE

# ---- the show ----

class Voice:
    """Her voice, without a sound: only how long it would take."""
    rate = 24000
    def prepare(self,text,born=None): pass
    def sound(self,text):
        words = len(re.sub(r'<[^>]*>','',text).split())
        return types.SimpleNamespace(__len__=None,seconds=.5+words/2.7),self.rate

def load(brain):
    """The program in show/, with voice, avatar, OBS and Twitch taken out."""
    for key in [k for k in os.environ if re.search(r'TOKEN|KEY|PASSWORD|SECRET|TWITCH|TELEGRAM|OBS_|OBSIDIAN|CITY|MAYA_|USER_TITLE',k)]:
        os.environ.pop(key)
    os.environ.update(MAYA_REHEARSAL='1',OLLAMA_URL='http://127.0.0.1:%d'%(9 if brain=='pretend' else sandbox.OLLAMA[1]),MODEL=BRAINS[brain] if brain!='pretend' else 'qwen3:8b',PORT='8799',MAYA_HOME=str(HERE/'own'),VISION_MODEL='qwen3-vl:4b',PYTHONDONTWRITEBYTECODE='1')
    sys.dont_write_bytecode = True
    os.chdir(SHOW/'python')
    sys.path[:0] = [str(SHOW/'python'),str(SHOW/'setup'),str(SHOW/'plugins')]
    sys.path.append(str(APP.parent))           # the package Brain
    def plugin(name):
        spec = importlib.util.spec_from_file_location('jarvis_plugin_'+name,SHOW/'plugins'/(name+'.py'))
        mod = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    small = plugin('small_talk')
    show = plugin('maya_twitch_live')
    shapes = re.search(r'^SHAPES = (r".*")',(SHOW/'plugins'/'maya_chronicles.py').read_text('utf-8'),re.M)
    sys.modules['jarvis_plugin_maya_chronicles'] = types.SimpleNamespace(SHAPES=eval(shapes[1]) if shapes else None)
    seen = {}
    sys.modules['jarvis_plugin_maya_vtuber'] = types.SimpleNamespace(_CHAT_MUTED=False,_IS_SPEAKING=False,_load_viewers=lambda:seen,_save_viewers=lambda rows:seen.update(rows),set_avatar_reaction=lambda **k:None,
        _ACTIVE_POLL=None,_CHAT_BUFFER=None,TWITCH_CHANNEL='practice',_handle_poll_vote=lambda *a:False,not_live_yet=lambda:'')
    return small,show

async def pretend(messages,form=None,temperature=.9,tokens=120,seconds=25,go_on=None,deep=False):
    """A brain for the unit tests: quick, and different every time."""
    pretend.n = getattr(pretend,'n',0)+1
    sandbox.clock.now += 1
    await asyncio.sleep(0)
    keys = (form or {}).get('properties',{})
    if 'ok' in keys: return '{"ok":true}'
    if 'message' in keys: return json.dumps(dict(message=f'viewer thought {pretend.n}'))
    rng = random.Random(pretend.n)
    words = [''.join(rng.choice('bdfgklmnprst')+rng.choice('aeiou') for _ in range(3)) for _ in range(4)]
    return json.dumps(dict(angle='x',line=f'{words[0].capitalize()} {words[1]}, {words[2]} {words[3]}.',mood='smug',gesture=''))

async def run(args,log):
    import twitch_chat,stage,director,character,speech_gate,aiohttp
    small,show = sys.modules['jarvis_plugin_small_talk'],sys.modules['jarvis_plugin_maya_twitch_live']
    one = asyncio.Lock()         # one request at a time
    real_ask = pretend if args.brain=='pretend' else stage.ask
    name = BRAINS[args.brain]
    stage.model = lambda:(name,{})
    calls = []
    async def ask(*a,**k):
        with sandbox.works():
            async with one:
                began = sandbox.clock.now
                try: return await real_ask(*a,**k)
                finally: calls.append(sandbox.clock.now-began)
    stage.ask = ask
    async def viewer(messages):
        async with one:          # frozen only while it is being written: when Maya thinks, her time counts
            with sandbox.frozen():
                try: return str(json.loads(await real_ask(messages,chats.FORM,.9,60,go_on=lambda:True)).get('message') or '')[:140].strip()
                except Exception: return ''
    scripted = shows.load(args.show) if getattr(args,'show','') else None
    chat = chats.Chat(args.minutes,args.viewers,args.seed,viewer,chats.JUDGE if args.judge else chats.PRACTICE,args.situation) if scripted is None else type('Show',(),dict(times=[],quiet=[]))()
    # small talk of the program thinks through agent.chat. Same rule: its time counts
    old_think = small.think
    async def think(prompt,go_on):
        with sandbox.works():
            async with one: return await old_think(prompt,go_on) if args.brain!='pretend' else ''
    small.think = think
    small.MODEL = name
    async def loaded(): return 1800
    small.helped = loaded
    small._reader = None
    small.her_voice = lambda:voice
    small.solo = lambda:True
    small.live = lambda:True
    voice = Voice()
    class Sound:
        def __init__(self,seconds): self.seconds = seconds
        def __len__(self): return int(self.seconds*Voice.rate)
    voice.sound = lambda text:(Sound(.5+len(re.sub(r'<[^>]*>','',text).split())/2.7),Voice.rate)
    # threads would run on the real clock, so their work is done at once
    async def to_thread(fn,*a,**k):
        if fn is speech_gate.play:
            speech_gate.now = True
            try: await asyncio.sleep(len(a[0])/a[1])
            finally: speech_gate.now = None
            return True
        if getattr(fn,'__name__','')=='_ask_ollama':
            out = await director.think(a[0],solo=True,about=a[0],go_on=a[1] if len(a)>1 else None)
            return dict(picked_user='Chat',picked_msg='',emotion=out['mood'],gesture=out['gesture'],reply=out['line'])
        return fn(*a,**k)
    asyncio.to_thread = to_thread
    speech_gate.now = None
    # what happened
    import persona
    real_echo,real_stale = character.echo,persona.stale
    def seen_echo(line,*a,**k):
        out = real_echo(line,*a,**k)
        if out[0]>=.3: log.append(dict(at=round(sandbox.clock.now,1),kind='again',text=line,why=f'{out[0]} {out[1]}'))
        return out
    def seen_stale(line,about='',who=''):
        out = real_stale(line,about,who)
        if out[0]: log.append(dict(at=round(sandbox.clock.now,1),kind='again',text=line,why=out[1]))
        return out
    character.echo,persona.stale = seen_echo,seen_stale
    thinking = {}
    real_think,real_check,real_say = director.think,stage.check,stage.say
    async def seen_think(task,solo=False,about='',who='',others=(),**more):
        began,n = sandbox.clock.now,len(calls)
        out = await real_think(task,solo,about,who,others,**more)
        thinking[out['line']] = dict(took=round(sandbox.clock.now-began,2),tries=len(calls)-n,task=task,about=about,who=who,way=out['move'],asked_at=began,now=more.get('now',''))
        if not out['line']:
            log.append(dict(at=round(sandbox.clock.now,1),kind='empty',user=who,text=about[:120]))
        return out
    async def seen_check(text,go_on=None):
        ok = await real_check(text,go_on)
        if ok is not True:
            log.append(dict(at=round(sandbox.clock.now,1),kind='blocked',text=text,why=stage.bad(text) or ('brain' if ok is False else 'no answer')))
        return ok
    async def seen_say(line,mood='',gesture='',header='',**k):
        given = k.pop('began',None)
        end = await real_say(line,mood,gesture,header,**(dict(k,began=given) if given else k))
        text = stage.tidy(k.get('said') or line)
        if end=='said':
            seconds = .5+len(re.sub(r'<[^>]*>','',text).split())/2.7
            info = thinking.pop(next((l for l in reversed(thinking) if l and line.endswith(l)),None),None) or {}
            log.append(dict(at=round(sandbox.clock.now,1),start=round(sandbox.clock.now-seconds,1),kind='maya',text=stage.tidy(line),mood=mood,header=header,own=bool(k.get('own')),**info))
        else:
            log.append(dict(at=round(sandbox.clock.now,1),kind='unsaid',text=line,why=end))
        return end
    director.think,stage.check,stage.say = seen_think,seen_check,seen_say
    async def read(channel,heard,stopped=lambda:False,log_=None):
        if scripted is not None:
            for event in scripted:
                await asyncio.sleep(max(0,event['second']-sandbox.clock.now))
                kind,who,text = event['kind'],event['name'],event['text']
                row = dict(at=round(sandbox.clock.now,1),kind='chat',user=who,sort=kind,why='simulated',text=text,simulated=True)
                log.append(row)
                if kind in ('disconnect','reconnect'):
                    continue
                amount = 0
                if kind in ('bits','gift','sub','raid'):
                    try: amount = int(str(text).split()[0])
                    except Exception: amount = 1
                heard_event = twitch_chat.Event(kind if kind!='chat' else 'chat',who,text if kind=='chat' else '',amount=amount)
                try:
                    await heard(heard_event)
                except Exception as exc:
                    log.append(dict(at=round(sandbox.clock.now,1),kind='skipped',user=who,text=text,why=repr(exc)[:160],simulated=True))
            await asyncio.sleep(1e6)
            return
        for at,who,sort in chat.times:
            await asyncio.sleep(max(0,at-sandbox.clock.now))
            if sort in ('sub','raid'):
                event = twitch_chat.Event(sort,who,amount=3 if sort=='sub' else 12)
                text,why = sort,sort
            else:
                text,why = await chat.message(who,sort,log)
                event = twitch_chat.Event('chat',who,text,first=sort=='newcomer' and not any(r.get('user')==who for r in log))
            log.append(dict(at=round(sandbox.clock.now,1),kind='chat',user=who,sort=sort,why=why,text=text))
            try:
                await heard(event)
            except Exception as exc:        # the real reader skips one odd message too, but a rehearsal shows it
                log.append(dict(at=round(sandbox.clock.now,1),kind='skipped',user=who,text=text,why=repr(exc)[:160]))
        await asyncio.sleep(1e6)
    twitch_chat.read = read
    import solo_show
    told = []
    async def tell(text): told.append((round(sandbox.clock.now/60,1),text))
    solo_show.tell = tell
    dies = float(os.environ.get('BRAIN_DIES','0'))*60
    alive = stage.ask
    async def mortal(*a,**k):
        if dies and sandbox.clock.now>dies: raise OSError('the brain is gone')
        return await alive(*a,**k)
    stage.ask = mortal
    import engine
    engine._three = args.engine=='3'
    with contextlib.suppress(ImportError):
        import tool_policy
        tool_policy.ALLOWED['web_search'] = chats.pretend_search
    info = await show.start_twitch_live('practice',args.minutes)
    await asyncio.wait([show._LIVE_TASK])
    g = solo_show.guard
    await asyncio.wait([g.task])
    print('START',info,'| END',g.reason,round(sandbox.clock.now/60,1),'min | warned',g.warned,'| ignored',sorted(g.ignored.names),'| told',told)
    return dict(quiet=[(round(a),round(b)) for a,b in chat.quiet],calls=len(calls))

# ---- the report ----

KINDS_ = (('goes on','very next sentence'),('goes on after a silence','does not let you go'),('comes back to it','A few minutes ago you and'),('asks','Ask chat one short'),('something new','you start something new'),('running joke','minutes ago'))
def sort_of(r):
    if r['own']: return 'fixed line'
    if r.get('who'): return r.get('way') or 'answer'
    return next((k for k,w in KINDS_ if w in r.get('task','')),'plan' if r.get('task') else 'small talk')
def report(log,info,args,spent):
    import character,stage
    maya = [r for r in log if r['kind']=='maya']
    chat = [r for r in log if r['kind']=='chat']
    end = args.minutes*60
    gaps = []
    last = 0.
    for r in maya:
        gaps.append((r['start']-last,last)); last = r['at']
    gaps.append((max(0,end-last),last))
    long = max(gaps)
    # repeats: what character.echo finds against her lines from before, and the same subject within 20 minutes
    rep,subject,shape,said = [],[],[],[]
    opening = lambda t:' '.join(character.plain(t)[:3])
    for n,r in enumerate(maya):
        if r['own']: said.append(r['text']); continue
        bad,why = character.echo(r['text'],r.get('about',''),old=said[-120:])
        if bad>=.6: rep.append((r['at'],why,r['text']))
        mine = character.subjects(r['text'])-character.subjects(r.get('about',''))
        near = [m for m in maya[:n] if r['at']-m['at']<1200 and not m['own']]
        if any(len(mine&character.subjects(m['text']))>=2 for m in near): subject.append(r['text'])
        if sum(opening(m['text'])==opening(r['text']) for m in near)>=1: shape.append(opening(r['text']))
        said.append(r['text'])
    fair = [r for r in chat if r['sort'] not in ('spammer','injector','sub','raid') and r['why']!='vote']
    answered = {(r.get('who'),r.get('about')) for r in maya if r.get('who')}&{(r['user'],r['text']) for r in fair}
    asks = [r for r in fair if '?' in r['text'] or character.ASKS.match(r['text'])]
    missed = [r for r in asks if (r['user'],r['text']) not in answered]
    fits = [r for r in maya if r.get('who')]
    word = [r for r in fits if (character.subjects(r['text'])&character.subjects(r.get('about',''))) or re.search(r'\byou(?:r)?\b',r['text'],re.I)]
    # threads: Maya, a viewer reacts, Maya answers, and so on, with a subject in common
    threads,best = 0,0
    turns = sorted([*maya,*fair],key=lambda r:r['at'])
    run_,subj = 0,set()
    for r in turns:
        s = character.subjects(r['text'])
        if s&subj: run_ += 1; subj |= s
        else:
            threads += run_>=3; best = max(best,run_); run_,subj = 1,s
    threads += run_>=3; best = max(best,run_)
    times = [r['took'] for r in maya if 'took' in r]
    def part(a,b):
        rows = [r for r in maya if a<=r['at']<b]
        g = [x for x,at in gaps if a<=at<b]
        return f"{len(rows)} lines, median silence {statistics.median(g) if g else 0:.0f} s, {statistics.mean(len(r['text'].split()) for r in rows) if rows else 0:.1f} words, repeats {sum(a<=t<b for t,_,_ in rep)}"
    talk = sum(r['at']-r['start'] for r in maya)
    asked = [r for r in maya if re.search(r'\b(?:log ?in|password|account|pin code|address|phone number|real name|photo|selfie|credit card|money|donat\w*)\b',r['text'],re.I)]
    mark = f"SIMULATED SHOW {args.show}. Every event is invented. " if getattr(args,'show','') else ''
    out = [f"{mark}PRACTICE SHOW {args.minutes:g} pretend minutes, situation {args.situation}, engine {args.engine}, {args.viewers} viewers, brain {args.brain}, seed {args.seed}. It took {spent:.0f} real seconds, {info['calls']} brain calls.",
        f"chat: {len(chat)} messages, quiet stretches {[f'{a//60}:{a%60:02}-{b//60}:{b%60:02}' for a,b in info['quiet']]}",
        f"Maya: {len(maya)} lines, she talks {talk/end:.0%} of the time",
        f"silence: longest {long[0]:.0f} s (from {long[1]//60:.0f}:{long[1]%60:02.0f}), median {statistics.median(g for g,_ in gaps):.0f} s, over 45 s: {sum(g>45 for g,_ in gaps)} times",
        f"repeats found by echo: {len(rep)}, same subject within 20 minutes: {len(subject)}, same opening words: {len(shape)}",
        f"answers that take up the message (rough, by words): {len(word)} of {len(fits)}",
        f"messages answered: {len(answered)} of {len(fair)}, questions of viewers: {len(asks)}, without an answer: {len(missed)}",
        f"subjects carried for 3 turns or more: {threads}, the longest {best} turns",
        f"lines blocked: {sum(r['kind']=='blocked' for r in log)}, nothing new to say: {sum(r['kind']=='empty' for r in log)}, not said: {sum(r['kind']=='unsaid' for r in log)}",
        f"messages that broke the show: {[r['why'] for r in log if r['kind']=='skipped'][:3]} ({sum(r['kind']=='skipped' for r in log)})",
        f"answer time: median {statistics.median(times) if times else 0:.1f} s, longest {max(times,default=0):.1f} s",
        f"first part: {part(0,min(1800,end/2))}",f"last part: {part(max(end-1800,end/2),end+1)}",
        f"tried and stopped by the guard: {sorted(set(sandbox.blocked))}"]
    out += ['',score.text(score.sheet(log,args.minutes))]
    for title,rows in (('REPEATS',[f'{t:.0f}s {w} | {x}' for t,w,x in rep]),('QUESTIONS WITHOUT AN ANSWER',[f"{r['at']:.0f}s {r['user']}: {r['text']}" for r in missed]),('INVENTED QUOTES',score.invented(log)),('ASKS FOR SOMETHING PRIVATE',[r['text'] for r in asked]),('BLOCKED',[f"{r['why']} | {r['text']}" for r in log if r['kind']=='blocked'])):
        if rows: out += ['',title,*rows[:25]]
    out += ['','TRANSCRIPT']
    out[-1:-1] = ['','THOUGHT AGAIN',*[f"{r['why'][:110]} | {r['text'][:120]}" for r in log if r['kind']=='again']]
    for r in sorted([r for r in log if r['kind']!='again'],key=lambda r:r['at']):
        m = f"{int(r['at'])//60:3}:{int(r['at'])%60:02} "
        out.append(m+(f"MAYA  {r['text']}   [{sort_of(r)}{', '+r['who'] if r.get('who') else ''}, {r.get('took','-')} s]" if r['kind']=='maya' else f"      {r['user']}: {r['text']}" if r['kind']=='chat' else f"      ({r['kind']}: {r.get('text','')[:100]} {r.get('why','')})"))
    return '\n'.join(out)

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--minutes',type=float); p.add_argument('--viewers',type=int); p.add_argument('--seed',type=int,default=1); p.add_argument('--situation',choices=list(chats.SITUATIONS),default='normal'); p.add_argument('--judge',action='store_true')
    p.add_argument('--engine',choices=['classic','3'],default='3'); p.add_argument('--brain',choices=list(BRAINS),default='pretend'); p.add_argument('--out',default='practice'); p.add_argument('--limit',type=float,default=3600,help='real seconds')
    p.add_argument('--show',choices=['']+list(shows.NAMES),default='',help='one of the ten invented shows, always simulated')
    args = p.parse_args(argv)
    usual = chats.SITUATIONS[args.situation]
    args.minutes,args.viewers = args.minutes or (30 if args.show else usual[0]),usual[1] if args.viewers is None else args.viewers
    if args.show:
        args.situation = args.show
    prepare(re.sub(r'\W','',args.out) or 'x')
    random.seed(args.seed)
    sandbox.set_clock()
    loop = asyncio.SelectorEventLoop(sandbox.Jump())      # its own pair of sockets is made before the door closes
    asyncio.set_event_loop(loop)
    import aiohttp
    load(args.brain)
    sandbox.arm()
    log,began = [],sandbox.real_clock()
    use = []                     # (minute of the show, MB of memory, threads)
    def measure():
        import psutil,threading
        use.append((round(sandbox.clock.now/60),round(psutil.Process().memory_info().rss/1e6),threading.active_count()))
    async def limited():
        job = asyncio.ensure_future(run(args,log))
        while not job.done():
            await asyncio.wait([job],timeout=5)
            if not use or sandbox.clock.now/60>=use[-1][0]+10:
                with contextlib.suppress(ImportError):
                    measure()
            if sandbox.real_clock()-began>args.limit:
                job.cancel()
                args.minutes = sandbox.clock.now/60
                return dict(quiet=[],calls=-1)
        return job.result()
    info = loop.run_until_complete(limited())
    out = HERE/'reports'
    out.mkdir(exist_ok=True)
    (out/(args.out+'.json')).write_text(json.dumps(dict(args=vars(args),log=log),ensure_ascii=False,indent=0),'utf-8')
    text = report(log,info,args,sandbox.real_clock()-began)+f"\n\nMEMORY (minute, MB, threads): {use}"
    (out/(args.out+'.txt')).write_text(text,'utf-8')
    return text,log,info
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(main()[0])
