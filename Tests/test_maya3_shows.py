"""The three show loops with Maya 3 on: the real loops of the plugins, with a pretend decision step."""
import asyncio
import time
import types
import unittest
from unittest.mock import AsyncMock,Mock,patch
import conftest
import test_stream_safety as safe
import conversation,director,engine,stage
from test_stream_safety import P,body,show
yt = P('maya_social_live')
E = director.Event

class Loops(safe.Show):
    async def run_loop(self,start,stop,three=True,switch=None):
        steps = []
        async def step(host):
            steps.append(host)
            if switch and len(steps)==3: switch()
            if len(steps)==2: return 'said','Which one, type 1 or 2.',E('chat','Alex','hi')
            await asyncio.sleep(.01)
        performed = AsyncMock(return_value=('said','A line.'))
        p = patch.object(engine,'_three',three)
        with p,patch.object(director,'step',step),patch.object(director,'perform',performed),patch.object(director,'end_stream',AsyncMock()),patch.object(director.Host,'begin',lambda self,*a:self),patch.object(director.Host,'end',lambda self:steps.append('end')):
            await start();await asyncio.sleep(1.2);await stop()
        return steps,performed
    async def test_cohost(self):
        async def read(*a): await asyncio.sleep(60)
        body._TWITCH_RUNNING = True
        body._CHAT_BUFFER.clear()
        async def start(): self.task = asyncio.create_task(body._cohost('x'))
        async def stop():
            body._TWITCH_RUNNING = False
            await asyncio.wait([self.task],timeout=5)
        with patch.object(body.twitch_chat,'read',read),patch.object(body,'_log',lambda *a:None),patch.object(stage,'busy',lambda *a:''),patch.object(body,'_CHAT_MUTED',False):
            steps,performed = await self.run_loop(start,stop)
        self.assertGreater(len(steps),3);self.assertEqual(steps[-1],'end');self.assertTrue(steps[0].robin);self.assertFalse(steps[0].solo)
        performed.assert_not_awaited()
    async def test_solo_and_youtube(self):
        for name in ('twitch','youtube'):
            with self.subTest(name):
                async def read(*a): await asyncio.sleep(60)
                stopper = asyncio.Event()
                async def start():
                    self.task = asyncio.create_task(show._run_twitch_live('x',stopper) if name=='twitch' else yt._run_youtube_live('x',stopper))
                async def stop():
                    stopper.set();await asyncio.wait([self.task],timeout=8)
                spoken = AsyncMock(return_value='said');mod = show if name=='twitch' else yt
                real = asyncio.sleep
                quick = types.SimpleNamespace(**{k:getattr(asyncio,k) for k in ('to_thread','create_task','Event','wait','CancelledError')},sleep=lambda n:real(min(n,.05)))
                with patch.object(show.twitch_chat,'read',read),patch.object(mod,'_speak_line',spoken),patch.object(show,'_ask_ollama',lambda *a:dict(reply='The first one won.',emotion='happy',gesture='')),patch.object(mod,'asyncio',quick),patch.dict('sys.modules',{'pytchat':types.SimpleNamespace(create=Mock(side_effect=OSError)),'audio_switcher':types.SimpleNamespace(switch_speaker=lambda x:None)}),patch.object(body,'_CHAT_MUTED',False):
                    steps,performed = await self.run_loop(start,stop)
                self.assertTrue(self.task.done())
                self.assertGreater(len(steps),2,steps);self.assertEqual(steps[-1],'end');self.assertTrue(steps[0].solo)
                performed.assert_not_awaited()
                self.assertTrue(any('POLL RESULT' in str(c) for c in spoken.await_args_list))      # "type 1" held a vote
    async def test_back_to_classic_in_the_middle(self):
        async def read(*a): await asyncio.sleep(60)
        body._TWITCH_RUNNING = True
        body._CHAT_BUFFER.clear()
        async def start(): self.task = asyncio.create_task(body._cohost('x'))
        async def stop():
            body._TWITCH_RUNNING = False
            await asyncio.wait([self.task],timeout=5)
        def switch():
            engine._three = False
            body._CHAT_BUFFER.add(E('chat','Alex','maya hello there'))
        with patch.object(body.twitch_chat,'read',read),patch.object(body,'_log',lambda *a:None),patch.object(stage,'busy',lambda *a:''),patch.object(body,'_CHAT_MUTED',False):
            steps,performed = await self.run_loop(start,stop,switch=switch)
        self.assertEqual(len(steps),4);self.assertEqual(steps[-1],'end');performed.assert_awaited_once()
if __name__=='__main__':
    unittest.main()
