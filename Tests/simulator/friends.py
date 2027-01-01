"""Six invented talks at home, five turns each. Counts what is in her answers, by simple rules, so before and after can be compared.
    python Tests/simulator/friends.py --brain gemma --out x"""
import re
import talks
talks.TALKS = dict(
    series=[('can we talk about the lord of the rings?','talk'),('they made a new series of it last month','talk'),('what do you think about frodo?','talk'),('i think its mostly nostalgia','talk'),('what do you like about it?','talk')],
    hobby=[('i started to build model trains','talk'),('the tiny trees take forever','talk'),('which train would you build first?','talk'),('i want a mountain with a tunnel','talk'),('is it a stupid hobby?','talk')],
    food=[('im making lasagna tonight','talk'),('with spinach instead of meat','talk'),('what makes a good lasagna?','talk'),('i put pineapple on it once','talk'),('what would you eat if you could?','talk')],
    bad=[('today was awful, my boss yelled at me in front of everyone','kind'),('i just stood there','kind'),('yeah','kind'),('do you think i should say something?','kind'),('thanks','kind')],
    opinion=[('i think winter is the best season','talk'),('summer is just sweat and wasps','talk'),('why do you see it differently?','talk'),('snow makes everything quiet','talk'),('ok what is your favourite season then?','talk')],
    joke=[('tell me a joke','talk'),('haha that was bad','talk'),('do you think puns are real jokes?','talk'),('my uncle only tells puns','talk'),('who is the funniest comedian?','talk')])
if (LIST := __import__('os').environ.get('TALKS')):        # the 40 talks of Tests/talks40: "6,10,25"
    import json,pathlib
    forty = {t['id']:t for t in json.loads(pathlib.Path(__file__).resolve().parents[1].joinpath('talks40','talks.json').read_text('utf-8'))}
    talks.TALKS = {str(n):[(r['human'],'talk') for r in forty[int(n)]['lines']] for n in LIST.split(',')}
if (PAIRS := __import__('os').environ.get('PAIRS')):        # story or real life, and facts about films: names out of pairs.json
    import json,pathlib
    talks.TALKS = {k:[tuple(x) for x in v] for k,v in json.loads(pathlib.Path(__file__).with_name('pairs.json').read_text('utf-8')).items() if k in PAIRS.split(',')}
INSULT = re.compile(r"\byour (?:life|fault|attention|brain|taste|problem|standards)\b|\byou(?:'re| are) (?:\w+ )?(?:stuck|trapped|lazy|boring|slow|desperate|the problem|wrong)\b|\bpathetic|\bcoward|\bjudging you\b|\bpoor (?:taste|you)\b",re.I)
IMAGE = re.compile(r"\blike (?:an? |the )\w+|\b(?:it's|it is|that's) (?:just |only )?an? (?:\w+ ){1,3}(?:without|with no|for people)\b",re.I)
CLAIM = re.compile(r"\byou(?:'ve| have) (?:\w+ )?(?:been|read|seen|spent|wasted|watched)\b|\byou (?:always|never|still|keep|spend|spent|probably|clearly)\b",re.I)
def count(rows):
    t = [r for r in rows if r['want']=='talk']; k = [r for r in rows if r['want']=='kind']
    n = lambda rule:sum(bool(rule.search(r['maya'])) for r in t)
    words = sorted(len(r['maya'].split()) for r in t)
    return f"talk {len(t)}: insults {n(INSULT)}, comparisons {n(IMAGE)}, claims about Robin {n(CLAIM)}, ends with a question {sum(r['maya'].rstrip().endswith('?') for r in t)}, median words {words[len(words)//2] if words else 0} | bad day {len(k)}: insults {sum(bool(INSULT.search(r['maya'])) for r in k)} | median s {sorted(r['took'] for r in rows)[len(rows)//2]}"
talks.table = lambda rows:''
_all = talks.all_
async def both(args,out):
    """First with the old rules for small talk, then with those for a talk between friends."""
    import sys
    banter,rows = sys.modules['banter'],[]
    if args.phase=='new':        # what the brain is sent and gives back
        import stage
        ask = stage.ask
        async def seen(messages,form,*a,**k):
            raw = await ask(messages,form,*a,**k)
            if (put := __import__('os').environ.get('PUT','').split('|'))[1:] and put[0] in messages[-1]['content'][:200]:      # a wrong line in her mouth, to see how she stands by it
                raw = __import__('json').dumps(__import__('json').loads(raw)|dict(line=put[1]))
            print('  ->',len(messages),repr(messages[-1]['content'][-330:]),'\n  <-',str(raw)[:600],flush=True)
            return raw
        stage.ask = seen
    if (box := __import__('os').environ.get('WEB_BOX')):        # a helper outside of the test does the real search. Only the words get there
        import asyncio,json as js,pathlib,uuid,tool_policy
        async def web(words):
            f = pathlib.Path(box)/(uuid.uuid4().hex+'.ask'); f.write_text(words,'utf-8')
            while not f.with_suffix('.got').exists(): await asyncio.sleep(.1)
            return js.loads(f.with_suffix('.got').read_text('utf-8'))
        tool_policy.ALLOWED['web_search'] = web
    banter.TRACE = []
    new = banter.talks
    for name,rule in (('OLD',lambda what:False),('NEW',new)):
        if args.phase in ('both',name.lower()):
            banter.talks = rule
            print('######',name,flush=True)
            got = await _all(args,out); rows += got
            if got: print('COUNT',name,count(got),flush=True)
            if LIST and got:
                sets = [dict(id=int(n),answers=[r['maya'] for r in got if r['talk']==n]) for n in talks.TALKS]
                (out.parent/f'{out.stem}_{name}.json').write_text(json.dumps(sets,ensure_ascii=False),'utf-8')
                print('ANSWERS',out.parent/f'{out.stem}_{name}.json',flush=True)
    print('\n'.join('TRACE '+str(t)[:330] for t in banter.TRACE))
    return rows
talks.all_ = both
def used():
    """Is somebody using Maya? A program that was left behind without its window does not count. The moment a window is there, the test stops."""
    import psutil
    return any(c.laddr and c.laddr.port==8766 and c.status=='ESTABLISHED' for c in psutil.net_connections('tcp'))
talks.running = used
if __name__=='__main__':
    import argparse,sys
    p = argparse.ArgumentParser(add_help=False); p.add_argument('--phase',default='both'); mine,rest = p.parse_known_args()
    real = argparse.ArgumentParser.parse_args
    argparse.ArgumentParser.parse_args = lambda self,argv=None:(lambda a:(setattr(a,'phase',mine.phase),a)[1])(real(self,argv))
    talks.main([*rest,'--where','private'])
