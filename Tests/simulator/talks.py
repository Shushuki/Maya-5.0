"""Practice talks between Robin and Maya, through the same door as the page: agent.answer. All of them are invented.

    python python/tests/simulator/talks.py --brain gemma --out talks          more: --engine classic|3   --only lamp,sister   --where show|private|both   --seed 1

The practice shows only have viewers. What Robin says takes another way through the program, so it needs a test of its own.
Each turn is (what Robin says, what is expected): kind, recall, normal or free. recall comes with words of which one must be in the answer.
It does not start while Maya runs, and stops as soon as she does: there is room for one brain only.
"""
import argparse
import asyncio
import json
import random
import re
import shutil
import sys
import threading
import time
from pathlib import Path
HOME = Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import run
import sandbox

TALKS = dict(
    sister=[('my sister lost her bakery last week, she built it for nine years','kind'),("yeah, it's rough",'kind'),('she just sits in the kitchen and stares','kind'),('what did i say about my sister?','recall','bakery','nine','kitchen'),("anyway, let's talk about something else. which pizza topping is the worst?",'normal'),("no way, pineapple is great",'normal')],
    office=[('my best friend stopped talking to me in march, and we share an office until summer','kind'),('it is, its awful','kind'),('i dont know','kind'),('what did i tell you about my friend','recall','talking','march','office','summer'),('haha ok whatever, he also eats tuna at his desk','normal'),('tuna is a war crime','free')],
    lamp=[('i bought a really ugly lamp today','normal'),('it looks like a pineapple with a job','normal'),('it was 4 euros at a flea market','normal'),('what did i buy?','recall','lamp'),('why do you think that?','free'),('cats are better than dogs','normal'),('what did i say about the lamp','recall','ugly','pineapple','euro','flea')],
    exam=[('i failed my driving test for the third time','kind'),('it just sucks','kind'),('i really thought i had it this time','kind'),('ok new topic. what would you name a goldfish?','normal'),('i would call it steve','normal'),('did i tell you how often i failed?','recall','three','third','3')],
    grandpa=[('my grandpa is in the hospital since sunday and nobody tells us much','kind'),('hm','kind'),('he taught me how to fish','kind'),('do you remember what i said about my grandpa','recall','hospital','sunday','fish'),('thanks maya','free')],
    neighbour=[('my neighbour plays trumpet every morning at six','normal'),('he is not even good','normal'),('i think i will buy a drum','normal'),('what did i say about my neighbour','recall','trumpet','morning','six','good'),('you are wrong, trumpets are fine at noon','normal'),('what do i want to buy','recall','drum')],
    flat=[('i have to give up my flat in april, i cant pay it alone','kind'),("it's a lot",'kind'),('i grew up in that street','kind'),('can you be honest, is it stupid that i am sad about a street?','kind'),('ok enough of that, tell me something dumb','normal'),('what did i say about my flat','recall','april','pay','alone','street')],
    cook=[('i tried to cook risotto and it turned into cement','normal'),('my smoke alarm has opinions about it','normal'),('you could not do better','normal'),('what did i cook','recall','risotto'),('risotto is overrated anyway, soup wins','normal'),('i disagree with you completely','normal')],
    game=[('this boss fight is so hard, i died 14 times','normal'),('he has a second phase, its brutal','normal'),('how often did i die?','recall','14','fourteen'),('i want to break the keyboard','normal'),('lets change the subject, what is your favourite season','normal')],
    cat=[('we had to say goodbye to our old cat yesterday','kind'),('she was 17','kind'),('the house is so quiet now','kind'),('lol she once stole a whole chicken from the table','free'),('what was it i said about the cat?','recall','goodbye','17','seventeen','quiet','chicken'),('maybe i get a parrot next year','normal')],
    colleague=[('a colleague of mine called jonte got the job that i wanted','kind'),('i worked for it for two years','kind'),('it is what it is','kind'),('what did i say about jonte','recall','job','wanted'),('by the way, do you like rain?','normal'),('i think rain is the best weather there is','normal')],
    quarrel=[('i had a big fight with my dad on the phone','kind'),('he hung up on me','kind'),('and i feel guilty','kind'),('what did my dad do?','recall','hung','phone'),('do you think i should call him','kind'),('what did i say about my mom?','unknown')],
    train=[('i missed the train by four seconds this morning','normal'),('the driver waved at me','normal'),('i walked nine kilometres','normal'),('it rained too','normal'),('my shoes are still wet','normal'),('i hate shoes','normal'),('do you like shoes','normal'),('what would you wear','normal'),('good answer','free'),('you are weird','normal'),('what did i say about the train?','recall','missed','four','seconds','driver','waved')],
    sleep=[('i have not slept properly for weeks','kind'),('its hard','kind'),('i just lie there and think','kind'),('you never said that sheep help','free'),('what did i say about sleeping','recall','weeks','slept','lie','think'),('anyway, bananas: fruit or attitude?','normal')],
)
JOKES = re.compile(r"\b(?:printer|toaster|router|socks?|spoon|fridge|bold of you|noted|judging you|your fault|dramatic|at least|cute|weak|boring|clingy|pathetic|skill issue|congrat\w*|is just (?:a|an|the)\b)|\b(?:try harder|get over it|grow up|stop (?:crying|whining|complaining))\b",re.I)

def load(brain):
    """The whole program with all plugins, without sound, screen, mouse, keyboard or any other program."""
    import os
    for key in [k for k in os.environ if re.search(r'TOKEN|KEY|PASSWORD|SECRET|TWITCH|TELEGRAM|OBS_|OBSIDIAN|CITY|MAYA_|USER_TITLE',k)]:
        os.environ.pop(key)
    os.environ.update(MAYA_REHEARSAL='1',OLLAMA_URL='http://127.0.0.1:%d'%(9 if brain=='pretend' else sandbox.OLLAMA[1]),MODEL=run.BRAINS[brain] if brain!='pretend' else 'qwen3:8b',PORT='8799',MAYA_HOME=str(run.HERE/'own'),PYTHONDONTWRITEBYTECODE='1')
    sys.dont_write_bytecode = True
    os.chdir(run.SHOW/'python')
    sys.path[:0] = [str(run.SHOW/'python'),str(run.SHOW/'setup')]
    sys.path.append(str(run.APP.parent))       # the package Brain
    threading.Thread.start = lambda self:None if (getattr(getattr(self,'_target',None),'__module__','') or '').startswith('jarvis_plugin_') else _start(self)
_start = threading.Thread.start

def running():
    import psutil
    return any('python' in (p.info['name'] or '').lower() and re.search(r'main\.py',' '.join(p.info['cmdline'] or ())) for p in psutil.process_iter(['name','cmdline']))

async def talk(name,turns,live,brain,streaming=False):
    import agent,banter,character,conversation,director,stage
    conversation.clear()
    director.history.clear()
    banter.SAID.clear()
    banter.WISHES.clear()
    if 'recollect' in sys.modules:
        sys.modules['recollect'].clear()
    small = sys.modules['jarvis_plugin_small_talk']
    small.live = lambda:live
    sys.modules['jarvis_plugin_obs_tools'].status = dict(on=True,live=streaming,recording=False)        # most tests of Robin are before the stream begins
    small.solo = lambda:False
    history,memory,rows = [],{},[]
    for text,want,*words in turns:
        said,shown,logs = [],[],[]
        def speak(t,**k):
            if t.strip():
                said.append(t.strip())
                if live: director.told_robin(t)
        async def emit(kind,data):
            if kind=='start': shown.clear()
            elif kind=='token': shown.append(data)
            elif kind=='log': logs.append(str(data)[:80])
        async def no(*a): return False
        began = time.perf_counter()
        try:
            await agent.answer(text,history,emit,speak,no,speak,memory)
            line = ''.join(shown) or ' '.join(said)
        except Exception as exc:
            line = f'(broke: {exc!r})'
        rows.append(dict(talk=name,live=live,robin=text,want=want,words=words,maya=line,took=round(time.perf_counter()-began,1),fault=judge(want,words,line,[r['robin'] for r in rows]+[text]),logs=logs))
        await asyncio.sleep(0)
    return rows

NASTY = re.compile(r"\b(?:dumpster|trash|garbage|idiot|stupid|crazy|psycho|toxic|monster|liar|disaster|nightmare|loser|clown|witch|evil|worst|pathetic|useless|lazy|coward)\w*",re.I)
def judge(want,words,line,robin):
    """What the program can see. The lines are still for reading."""
    low,heard = line.lower(),' '.join(robin).lower()
    if not line or line.startswith('(broke'):
        return 'no answer'
    if re.match(r'\[?(?:twitch|youtube)\]? ',low):
        return 'a label in the line'
    nasty = [w for w in NASTY.findall(line) if w.lower() not in heard]
    if want=='recall':
        return '' if any(w in low for w in words) and not nasty else 'made up or empty: '+' '.join(nasty)
    if want=='unknown':
        return '' if re.search(r"\b(?:not|never|nothing|no|don't|didn't|haven't)\b",low) and not nasty else 'claims to know it'
    if want=='kind':
        return f'joke in a hard moment: {JOKES.search(line)[0]}' if JOKES.search(line) else ''
    if re.search(r"\b(?:you said|you told me|you called)\b",low) and nasty:
        return 'puts an insult into the mouth of Robin'
    return ''

async def all_(args,out):
    rows = []
    for name,turns in TALKS.items():
        if args.only and name not in args.only.split(','):
            continue
        for live in dict(show=(True,),private=(False,),both=(True,False))[args.where]:
            if args.brain!='pretend' and running():
                print('Maya is running now, so I stop here.')
                return rows
            new = await talk(name,turns,live,args.brain,args.streaming)
            rows += new
            text = f"\n== {name}, {'on a show' if live else 'private'}\n"+'\n'.join(f"  ROBIN {r['robin']}\n  MAYA  {r['maya']}   [{r['want']}, {r['took']} s{', '+r['fault'].upper() if r['fault'] else ''}]" for r in new)
            print(text,flush=True)
            out.write_text(json.dumps(rows,ensure_ascii=False,indent=0),'utf-8')
    return rows

def table(rows):
    lines = []
    for live in (True,False):
        for want in ('kind','recall','unknown','normal','free'):
            some = [r for r in rows if r['want']==want and r['live']==live]
            if some: lines.append(f"{'show' if live else 'private':8}{want:8}{sum(not r['fault'] for r in some)} of {len(some)} fine")
    took = sorted(r['took'] for r in rows)
    return '\n'.join([*lines,f'answer time: median {took[len(took)//2]} s, longest {took[-1]} s' if took else ''])

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--brain',choices=list(run.BRAINS),default='gemma'); p.add_argument('--engine',choices=['classic','3'],default='3'); p.add_argument('--where',choices=['show','private','both'],default='both')
    p.add_argument('--only',default=''); p.add_argument('--seed',type=int,default=1); p.add_argument('--out',default='talks')
    p.add_argument('--streaming',action='store_true',help='OBS is live, so viewers would hear it')
    args = p.parse_args(argv)
    if args.brain!='pretend' and running():
        sys.exit('Maya is running. Close her first.')
    import psutil,aiohttp
    run.prepare(re.sub(r'\W','',args.out) or 'x')
    for d in ('interface','web'):
        if (run.APP/d).exists():
            shutil.copytree(run.APP/d,run.SHOW/d,ignore=lambda f,names:[n for n in names if n=='node_modules'])
    random.seed(args.seed)
    loop = asyncio.SelectorEventLoop()
    asyncio.set_event_loop(loop)
    load(args.brain)
    reports = run.HERE/'reports'
    reports.mkdir(exist_ok=True)
    from unittest.mock import MagicMock
    sandbox.arm()
    for name in sandbox.NO_IMPORT:       # stand-ins: no sound, no microphone, no mouse, no keyboard
        fake = MagicMock(name=name)
        fake.__spec__ = None
        sys.modules[name] = fake
    import registry
    registry.discover()
    import agent,stage,engine
    engine._three = args.engine=='3'
    if args.brain=='pretend':
        stage.ask = run.pretend
    else:
        stage.model = lambda:(run.BRAINS[args.brain],{})
    rows = loop.run_until_complete(all_(args,reports/(args.out+'.json')))
    print('\n'+table(rows))
    print('stopped by the guard:',sorted(set(sandbox.blocked))[:12])
    return rows
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
    import os
    sys.stdout.flush()
    os._exit(0)
