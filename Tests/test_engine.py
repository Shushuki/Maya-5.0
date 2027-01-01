"""The switch between Maya Classic and Maya 3: the words for it, what is stored, and that Classic is as it was."""
import asyncio
import unittest
from unittest.mock import AsyncMock,patch
import conftest
import test_conversation as talk
import activity,agent,banter,conversation,director,engine,stage,team
from test_stream_safety import P,small
from test_conversation import E

SAID = dict(three=['switch to Maya 3','Switch to Maya three.','switch to maya 3.0','hey maya, switch to Maya 3','Maya, go back to Maya 3','change to maya three point oh','use Maya 3','activate the new Maya 3','please switch to maya version 3','switch back to maya 3 now'],
    classic=['switch to Maya Classic','Switch to classic Maya.','go back to Maya Classic please','use Maya Classic','switch to the old Maya','Maya, switch to classic mode','bring back Maya Classic'],
    ask=['Which Maya are you?','which maya is on','what maya are you right now','Hey Maya, which version are you?','are you Maya 3?','are you Maya Classic'])
NOT = ['switch to gemma','switch the brain to qwen 3','switch to three','play some classical music','switch to beast mode','who are you','turn to page 3','are you free','Maya 3 is better than Maya Classic','what is the capital of Maya','switch the light off','which brain are you using','use three words',
    'I will switch to Maya 3 tomorrow','why did you switch to Maya Classic','go to classic fm']

class Words(unittest.TestCase):
    def test_said(self):
        for want,lines in SAID.items():
            for s in lines:
                with self.subTest(s): self.assertEqual(agent.direct(s),('switch_maya',dict(which=want)))
    def test_not(self):
        for s in NOT:
            with self.subTest(s): self.assertNotEqual((agent.direct(s) or ('',))[0],'switch_maya')
    def test_no_brain_can_choose_it(self):
        self.assertIn('switch_maya',team.HIDDEN)

class Choice(unittest.TestCase):
    def setUp(self):
        p = patch.object(engine,'_three',None);p.start();self.addCleanup(p.stop)
        self.addCleanup(activity.save,'maya_3',engine.DEFAULT)
    def test_stored(self):
        self.assertEqual(engine.three(),engine.DEFAULT)
        for new in (True,False,True):
            engine.use(new);engine._three = None
            self.assertIs(engine.three(),new)
        n = engine.changed
        self.assertIn('already',engine.use(True));self.assertEqual(engine.changed,n)
        self.assertIn('Maya 3',engine.tell());engine.use(False);self.assertIn('Maya Classic',engine.tell());self.assertEqual(engine.changed,n+1)
    def test_no_database(self):
        with patch.object(activity,'preferences',side_effect=OSError): self.assertEqual(engine.three(),engine.DEFAULT)
    def test_the_tool(self):
        self.assertIn('Maya 3',P('maya_engine').switch_maya('three'));self.assertTrue(engine.three())
        self.assertIn('Maya 3',P('maya_engine').switch_maya('ask'))

class Classic(talk.Talk):
    """With Classic on nothing of the conversation part gets into what the brain reads."""
    __test__ = True
    async def asyncSetUp(self):
        await super().asyncSetUp()
        p = patch.object(engine,'_three',False);p.start();self.addCleanup(p.stop)
    async def test_nothing_new_in_it(self):
        await self.viewer('Alex','I think pineapple belongs on every pizza','Pineapple is a fruit with a parking ticket.')
        await self.robin('what do you think about what Alex said?','Alex put fruit on bread.')
        self.assertNotIn('Alex wrote this a moment ago',self.shown())
        await self.viewer('Kari','do you agree with him?','Agreeing costs extra on Tuesdays.')
        self.assertNotIn('a moment ago',self.shown())
        self.assertEqual({r.who for r in conversation.lines},{'Alex','Kari','Robin','Maya'})       # it does listen, so that Maya 3 knows what was said
    async def test_quiet_moments(self):
        self.assertEqual(conversation.quiet(),'');self.assertIsNone(conversation.item());self.assertFalse(conversation.more())
    async def test_talking_on_is_for_3(self):
        self.assertIn('Maya 3',P('convo_lock').set_conversation_mode('on'))
    async def test_from_the_next_line_on(self):
        await self.viewer('Alex','my cat hates mondays','The cat has a point.')
        engine._three = True
        await self.robin('what do you think about what Alex said?','Alex has a cat with opinions.')
        self.assertIn('Alex wrote this a moment ago',self.shown())
if __name__=='__main__':
    unittest.main()
