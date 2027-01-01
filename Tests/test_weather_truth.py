"""Weather questions survive typing mistakes, and Maya never says what the weather is when nobody looked it up. No internet, no model."""
import sys
import unittest
from unittest.mock import AsyncMock,patch
import agent
import briefing
import mind
import registry
import visual
import weather_truth as w

registry.discover()
MADE_UP = "Sure! It's currently sunny with a gentle breeze - perfect for flying around. How do you feel about that?"

class Words(unittest.TestCase):
    def setUp(self):
        visual.current = None
        mind.past.clear()
        self.addCleanup(mind.past.clear)
    def test_typing_mistakes(self):
        for s,args in (('can you tell me a quick brief of the weathe',dict(day='today')),('waht is teh wether',dict(day='today')),('whats the weater in Oslo',dict(day='today',city='Oslo')),
                ('quikc brief of teh weahter tomorow',dict(day='tomorrow')),('tell em the weathr',dict(day='today')),('give me the forcast for Bergen',dict(day='today',city='Bergen')),('what is the whether today',dict(day='today'))):
            self.assertEqual(agent.direct(s),('home_weather',args),s)
    def test_other_words_stay(self):
        for s in ('tell me wether you like it','tell me whether it works','what is the water','show me the leather','i like the weather','tell me a story about the weather','why is the weather bad','what is the weathe on friday',
                  'remind me to ask about the wether report'):
            self.assertNotEqual((agent.direct(s) or ('',))[0],'home_weather',s)
        for s in ('tell me wether you like it','wether or not','the leather is wetter','remind me of the feather'):
            self.assertEqual(w.spelled(s),s)
    def test_made_up_weather_goes(self):
        q = 'can you tell me a quick brief of the weathe on friday'
        self.assertEqual(w.honest(MADE_UP,q),w.NOT_LOOKED_UP)
        self.assertEqual(w.honest(MADE_UP,q,failed=True),w.FAILED)
        self.assertEqual(w.honest(MADE_UP,q,looked=True),MADE_UP)
        for s in ('Looks like rain, darling.','A crisp 12 degrees out there.','Minus five and snowing.','Today is mild and cloudy.'):
            self.assertEqual(w.honest(s,q),w.NOT_LOOKED_UP,s)
        for s in ("I can't see the weather from in here.",'Which city are you in?',"I don't know if it's raining, I have no windows."):
            self.assertEqual(w.honest(s,q),s)
        self.assertEqual(w.honest("Hey Robin! It's sunny outside. What are we playing?",'hi there'),'Hey Robin! What are we playing?')
        self.assertEqual(w.honest("It's snowing and you are gaming, iconic.",'its snowing here lol'),"It's snowing and you are gaming, iconic.")
    def test_ordinary_talk_stays(self):
        for s in ("Your sarcasm is cold, Robin.","That's a hot take.","If it's raining, stay in.","It's raining men, hallelujah.","My circuits are sunny.","It's usually rainy in Bergen.","The drift went 90 degrees sideways.","Your GPU is at 70 degrees.","Winter is coming."):
            self.assertEqual(w.honest(s,'what do you think'),s)
    def test_the_sentences_themselves_are_no_weather(self):
        for s in (w.NOT_LOOKED_UP,w.FAILED,w.ON_AIR):
            self.assertEqual(w.honest(s,'what is the weather on friday'),s)
    def test_viewers(self):
        said = w.on_air("It's a cozy minus 3 degrees and snowing here!",'whats the weather there')
        self.assertEqual(said,w.ON_AIR);self.assertNotIn('Brumunddal',said)
        self.assertEqual(w.on_air('Snow in Texas? Iconic.','its snowing in texas'),'Snow in Texas? Iconic.')

class Talk(unittest.IsolatedAsyncioTestCase):
    """The whole way of a sentence, with a stand-in for the model."""
    def setUp(self):
        visual.current = None
        mind.past.clear()
        self.addCleanup(mind.past.clear)
    async def ask(self,text,*replies):
        shown,spoken,replies = '',[],list(replies)
        self.calls = 0
        async def chat(payload):
            self.calls += 1
            r = replies.pop(0) if len(replies)>1 else replies[0]
            yield dict(content=r) if isinstance(r,str) else r
            yield dict(done_reason='stop',tokens=5)
        async def emit(kind,data):
            nonlocal shown
            if kind=='start': shown = ''
            if kind=='token': shown += data
        with patch.object(agent,'chat',chat):
            await agent.answer(text,[],emit,lambda t,**k:spoken.append(t),AsyncMock(return_value=True),lambda t,**k:spoken.append(t),{})
        return shown,' '.join(spoken)
    async def test_the_sentence_of_shadow(self):
        with patch.object(briefing,'weather',AsyncMock(return_value='In Brumunddal it is 0 degrees and cloudy.')):
            shown,spoken = await self.ask('can you tell me a quick brief of the weathe',MADE_UP)
        self.assertEqual((shown,spoken,self.calls),('In Brumunddal it is 0 degrees and cloudy.',)*2+(0,))
    async def test_not_looked_up(self):
        import json
        for q in ('what is the weathe like on friday','do i need a jaket or an umbrela, and is it cold on saturday'):
            for reply in (json.dumps(dict(reply=MADE_UP)),MADE_UP):
                shown,spoken = await self.ask(q,reply)
                self.assertNotIn('sunny',shown+spoken,q);self.assertIn("won't guess",shown,q);self.assertIn("won't guess",spoken,q)
    async def test_questions_that_the_weather_answers(self):
        with patch.object(briefing,'weather',AsyncMock(return_value='Rain.')) as weather:
            for q,day in (('should i take an umbrella to the shop',False),('will it be cold tomorow',True),('do i need a jacket today',False)):
                self.assertEqual(await self.ask(q,MADE_UP),('Rain.','Rain.'),q);self.assertEqual((self.calls,weather.await_args.args[0]),(0,day),q)
        for s in ('the weather is nice today','it is raining here lol','what a lovely weather','do you like rain','tell me a joke about the weather','is it raining in the game','is my coffee cold','is it warmer in Oslo or Bergen','what is the temperature of my graphics card','is it cold on Friday'):
            self.assertIsNone(w.simple(s),s)
        for s in ('the weather is nice today','it is raining here lol'):
            self.assertFalse(w.asks(s),s)
        self.assertEqual(w.honest(MADE_UP,'is it cold on Friday',failed='I only have the weather for today and tomorrow.'),'I only have the weather for today and tomorrow.')
    async def test_small_talk(self):
        shown,spoken = await self.ask('haha you are so silly today lol',"You wish. It's sunny outside and you sit here. Go on then.")
        self.assertEqual(shown,'You wish. Go on then.');self.assertNotIn('sunny',spoken);self.assertIn('Go on then',spoken)
        shown,spoken = await self.ask('haha you are so silly today lol','That is a hot take, Robin.')
        self.assertEqual((shown,spoken),('That is a hot take, Robin.',)*2)

if __name__=='__main__':
    unittest.main()
