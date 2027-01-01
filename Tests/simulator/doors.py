"""Where do sentences go during a show? The whole program with every tool, and a pretend brain that would always take a tool. Prints what each one did."""
import asyncio,json,sys
import two,sandbox
def ask(sentences,show=True):
    import argparse
    args = argparse.Namespace(brain='pretend',engine='3')
    loop,main = two.load(args,'doors')
    import agent,stage,banter,engine
    engine._three = True
    stage.live = lambda:show
    agent.longterm.relevant = lambda q,*a,**k:['x']            # the worst case: every sentence touches a saved memory
    async def tool(*a,**k): raise RuntimeError('TOOLS')
    agent.collect = tool
    out = {}
    async def one(text):
        got = []
        async def emit(kind,data=None): got.append((kind,data))
        async def yes(*a): got.append(('approve',a)); return False
        say = lambda *a,**k:None
        try: await asyncio.wait_for(agent.answer(text,[],emit,say,yes,say,{}),20)
        except Exception as exc: return 'tools' if 'TOOLS' in str(exc) else repr(exc)
        return 'talk' if any(k=='token' for k,_ in got) and not any(k in ('approve','tool') for k,_ in got) else str(got)[:120]
    with sandbox.works():
        for s in sentences: out[s] = loop.run_until_complete(one(s))
    return out
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for k,v in ask(json.loads(sys.argv[1])).items(): print(v,'|',k)
    sys.stdout.flush();import os;os._exit(0)
