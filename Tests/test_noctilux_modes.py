"""Beast, Local and Ghost Mode: which sentences switch them, and what they really change."""
import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import patch
import registry
registry.discover()
import agent,brains,visual
modes = sys.modules['jarvis_plugin_noctilux_modes']

def test_sentences():
    for text,mode,on in (('Maya, activate Beast Mode.','beast',True),('Hey Maya, return to Local Mode','local',True),('exit ghost mode','ghost',False),('beast mode off','beast',False),('standard mode','standard',True)):
        assert agent.direct(text)==('noctilux_mode',dict(mode=mode,on=on)),text
    assert agent.direct('Maya, show your memory.')==('noctilux_page',dict(show='memory'))
    assert agent.direct('Maya, enter gaming mode.')==('gaming_mode',dict(on=True))
    for text in ('what is ghost mode in rainbow six','open youtube','tell me about beast mode energy drinks'):
        found = agent.direct(text)
        assert not found or not found[0].startswith('noctilux'),text

def test_not_from_the_phone():
    token = registry.device.set('phone')
    try:
        found = agent.direct('activate beast mode')
        assert not found or not found[0].startswith('noctilux')
    finally:
        registry.device.reset(token)

def run(*calls,works=True):
    seen = []
    async def emit(kind,data): seen.append((kind,data))
    async def switch(name):
        if name=='heavy' and not works: return 'The heavy brain is not on this PC yet.'
        brains.active = name,name+':1'
        return f'My {name} brain is online.'
    async def go():
        visual.out.set(emit)
        return [await modes.noctilux_mode(*c) for c in calls]
    old = brains.active;modes.before.clear()
    brains.active = 'fast','small:1'
    try:
        with patch.object(brains,'switch',switch),patch.object(modes,'session',lambda:None):
            said = asyncio.run(go())
        return said,seen,brains.active[0]
    finally:
        brains.active = old

def test_beast_and_back():
    said,seen,brain = run(('beast',True),('beast',False))
    assert said[0].startswith('Beast Mode.') and [d['mode'] for k,d in seen]==['beast','standard'] and brain=='fast'

def test_beast_without_that_brain():
    said,seen,brain = run(('beast',True),works=False)
    assert 'not on this PC' in said[0] and not seen and brain=='fast'

def test_local_turns_the_cloud_voice_off_and_back():
    asked = []
    class Here:
        voice = SimpleNamespace(fish=True,fast=lambda:False)
        async def receive(self,kind,data): asked.append((kind,data))
    async def emit(kind,data): pass
    async def go():
        visual.out.set(emit)
        await modes.noctilux_mode('local',True);await modes.noctilux_mode('local',False)
    modes.before.clear()
    with patch.object(modes,'session',lambda:Here()):
        asyncio.run(go())
    assert asked==[('fishSet',False),('fishSet',True)]

def test_ghost_light():
    ghost = modes.Ghost();started = []
    class Program:
        def __init__(self,*a,**k):
            self.stdin = SimpleNamespace(write=started.append,flush=lambda:None,close=lambda:started.append('closed'))
        def poll(self): return None
    ghost.hear('state','Thinking')
    with patch.object(modes.subprocess,'Popen',Program),patch.object(modes,'session',lambda:True),patch.object(ghost,'page',lambda away:None):
        ghost.start();ghost.hear('level',.5);ghost.hear('token','private words');ghost.stop()
        import time
        for _ in range(50):
            if 'closed' in started: break
            time.sleep(.02)
    assert started==['["state", "Thinking"]\n','["level", 0.5]\n','closed']
