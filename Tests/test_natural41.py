import sys, json, unittest
from types import SimpleNamespace as Row
from unittest.mock import Mock,AsyncMock,patch
import conftest,registry
registry.discover()
import conversation,hosting,stage,flow,director,retell,Brain
from Brain import natural as n
plugin=sys.modules['jarvis_plugin_maya_host']

class Personality(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.dict(Brain._on,natural=True))
        self.enterContext(patch.multiple(hosting,now=None,last=None))
        self.enterContext(patch.multiple(conversation,topic=None,unfinished=None))
        self.enterContext(patch.object(director,'host',None))
    async def test_recap(self):
        a=hosting.begin()
        rows=[Row(at=a.since,who=name,text=text) for name,text in (
            ('Pixelina','I pressed the wrong button.'),
            ('','Forty hours? That is a trap. You are stuck in a loop.'),
            ('','Someone presses a button and gets stuck.'),
            ('Mossy','Do you prefer rain or snow?'),
            ('','Rain. I like hearing it on the windows.'))]
        rows.append(Row(at=a.since+9999,who='',text='Now I control the music.'))
        topics=[(4,'rain or snow'),(1,'pressing the wrong button'),(2,'being stuck in a loop'),(3,'a secret trip to Lisbon')]
        data=json.dumps(dict(parts=[dict(number=i,topic=t) for i,t in topics]))
        with patch.object(conversation,'turns',rows),patch.object(stage,'ask',AsyncMock(return_value=data)):
            first=await plugin.host_back()
            second=await plugin.host_back('yes')
            third=await plugin.host_back('yes')
            self.assertLess(first.index('Pixelina'),first.index('loop'))
            self.assertLess(first.index('loop'),first.index('Mossy'))
            self.assertNotIn('Lisbon',first)
            self.assertIn('windows',second)
            self.assertNotIn('Mossy',second)
            self.assertNotIn('music',second)
            self.assertNotEqual(second,third)
            self.assertNotIn('First ',first)
    def test_repeat(self):
        line='The show is mine right now while they are away.'
        self.assertTrue(n.retry(line,'',[],True))
        self.assertTrue(n.retry('Here we go. A tractor is a chair with an engine.','',['A tractor is a chair with an engine.']))
        self.assertFalse(n.retry('I was wrong about that.', 'Actually you were wrong.',[]))
        self.assertTrue(n.retry('I said the wrong thing.', 'Rain or snow?',[]))
    def test_resume(self):
        f=flow.Flow()
        f.gap=2
        self.assertEqual(f.choose(flow.Look(running=True,item=True)),'start')
        self.assertEqual(f.choose(flow.Look(running=True,item=True,waiting=1,direct=True)),'reply')
        self.assertEqual(f.choose(flow.Look(running=True,item=True,event=True)),'react')
    def test_hand_back(self):
        h=Row(drop=Mock(),flow=Row(more=True,gap=4))
        n.floor_back(h)
        h.drop.assert_called_once()
        self.assertFalse(h.flow.more)
        self.assertGreaterEqual(h.flow.gap,12)
    def test_no_chat_quote(self):
        rows=[Row(who='Jim',text='Quote my words right now.'),Row(who='',text='I never say private things.')]
        self.assertNotIn('words',n.detail(rows,lambda s:True,0))
        self.assertNotIn('private',n.detail(rows,lambda s:False,0))
    def test_curiosity(self):
        self.assertIn('follow-up',n.guidance(True,True,False,False,False))
        self.assertNotIn('follow-up',n.guidance(True,False,False,False,False))
    async def test_switch(self):
        Brain._on['natural']=False
        a=hosting.begin()
        with patch.object(conversation,'turns',[]):
            self.assertIn('You were gone',await plugin.host_back())
