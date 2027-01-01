"""The weather card: what it shows, the sentences for it, and what happens when something goes wrong. No internet: Open-Meteo is a stand-in."""
import asyncio
import sys
import unittest
from unittest.mock import AsyncMock,patch
import aiohttp
import agent
import briefing
import journal
import mind
import registry
import visual

registry.discover()
plugin = sys.modules['jarvis_plugin_weather_visualizer']
PLACES = {'Moss':dict(name='Moss',country_code='NO',country='Norway',admin1='Østfold',latitude=59.4,longitude=10.7),'London':dict(name='London',country_code='GB',country='United Kingdom',admin1='England',latitude=51.5,longitude=-.1,population=9_000_000)}
def weather(code=63,**now):
    return dict(current=dict(dict(time='2026-12-24T23:00',temperature_2m=4.4,relative_humidity_2m=94,apparent_temperature=1.2,is_day=0,weather_code=code,wind_speed_10m=6.24,wind_direction_10m=225),**now),
        daily=dict(weather_code=[code,71],temperature_2m_max=[5.6,-1],temperature_2m_min=[-2.4,-6],precipitation_probability_max=[80,40],precipitation_sum=[3,1],wind_gusts_10m_max=[9,9],relative_humidity_2m_mean=[90,85],wind_speed_10m_max=[7,3],wind_direction_10m_dominant=[200,10]))

class Card(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.said,self.answer = [],weather()
        async def emit(kind,data): self.said.append((kind,data))
        async def get(url,params):
            if isinstance(self.answer,BaseException): raise self.answer
            if 'geocoding' not in url: return self.answer
            return dict(results=[PLACES[params['name']]]) if params['name'] in PLACES else {}
        visual.current,visual.kept[:] = None,[]
        visual.out.set(emit)
        self.addCleanup(lambda:(visual.out.set(None),setattr(visual,'current',None)))
        for p in (patch.object(briefing,'_get',get),patch.object(briefing,'_place',{}),patch.object(plugin.sfx,'play')):
            p.start();self.addCleanup(p.stop)

    async def test_the_figures(self):
        text = await registry.tools['home_weather'][2]('today','Moss')
        self.assertTrue(text.startswith('In Moss it is 4 degrees and raining.'),text)
        self.assertNotIn('umidity',text)
        (_,first),(_,last) = self.said
        self.assertEqual((first['mode'],first['loading'],last['id'],last['loading']),('weather',True,first['id'],False))
        self.assertEqual({k:last[k] for k in ('title','where','sky','code','night','temp','feels','low','high','humidity','wind','way','chance','at')},
            dict(title='Moss',where='Østfold, Norway',sky='rain',code=63,night=True,temp=4,feels=1,low=-2,high=6,humidity=94,wind=6.2,way=225,chance=80,at='23:00'))
        self.assertIn('- Humidity: 94 %',visual.kept[-1]['text'])

    async def test_a_second_city_changes_the_same_card(self):
        await briefing.weather(0,'Moss')
        await briefing.weather(1,'London, UK')
        self.assertEqual([(d['title'],d['loading']) for _,d in self.said],[('Moss',True),('Moss',False),('London',False)])
        last = self.said[-1][1]
        self.assertEqual((last['id'],last['day'],last['sky'],last['temp'],last['humidity'],last['feels'],last['night']),(self.said[0][1]['id'],'tomorrow','snow',-1,85,None,False))
        self.assertEqual(agent.direct('Update the weather'),('home_weather',dict(day='tomorrow',city='London, UK')))
        self.assertEqual(agent.direct('Show me the weather there today'),('home_weather',dict(day='today',city='London, UK')))
        self.assertEqual(agent.direct('Close the weather'),('close_visualizer',{}))

    async def test_humidity_and_wind_are_spoken_when_asked(self):
        token = journal.current.set(journal.Record('What is the humidity in Moss?','typed'))
        self.addCleanup(lambda:journal.current.set(None))
        self.assertIn('Humidity 94 percent, wind 6.2 metres per second.',await briefing.weather(0,'Moss'))

    async def test_when_it_goes_wrong(self):
        self.assertIn('do not know a place called Nowhere',await briefing.weather(0,'Nowhere'))
        for error in (aiohttp.ClientError(),asyncio.TimeoutError(),KeyError('current')):
            self.answer = error
            self.assertEqual(await briefing.weather(0,'Moss'),'I could not get the weather.')
            self.assertEqual((self.said[-1],visual.current),(('visualizer',None),None))
        self.answer = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await briefing.weather(0,'Moss')
        self.assertIsNone(visual.current)
        # The card that was open stays as it was
        self.answer = weather();await briefing.weather(0,'Moss');before = visual.current
        self.answer = asyncio.TimeoutError();await briefing.weather(0,'London')
        self.assertIs(visual.current,before)

    async def test_what_a_model_fills_in_never_fails(self):
        with patch.object(briefing,'weather',AsyncMock(return_value='fine')) as weather:
            async def use(**args): return await registry.execute(dict(name='home_weather',arguments=args),AsyncMock(),AsyncMock())
            for args in ({},dict(city=''),dict(city=None,day=None),dict(day='now',city=' '),dict(day='Today',city='home'),dict(city='your city'),dict(city='current location')):
                await use(**args);self.assertEqual(weather.await_args.args,(False,None),args)
            await use(day='tomorrow',city='Oslo');self.assertEqual(weather.await_args.args,(True,'Oslo'))
            weather.reset_mock();self.assertIn('today and tomorrow',str(await use(day='Friday',city='Oslo')));weather.assert_not_awaited()

    async def test_no_card_without_a_page_on_the_phone_or_in_the_briefing(self):
        seat = registry.device.set('phone')
        self.assertIn('In Moss it is',await briefing.weather(0,'Moss'))
        registry.device.reset(seat)
        await briefing.text()
        visual.out.set(None)
        self.assertIn('In Moss it is',await briefing.weather(0,'Moss'))
        self.assertEqual(self.said,[])

    async def test_closed_in_the_meantime(self):
        real = plugin.look
        async def slow(city):
            visual.current = None
            return await real(city)
        with patch.object(plugin,'look',slow):
            self.assertIn('In Moss',await briefing.weather(0,'Moss'))
        self.assertEqual(len(self.said),1)
        self.assertIsNone(visual.current)

    def test_every_code_has_a_sky(self):
        self.assertEqual(set(plugin.SCENE),set(briefing.SKY))
        self.assertEqual({s for s,_,_ in plugin.SCENE.values()},{'clear','clouds','fog','rain','snow','storm'})

class Sentences(unittest.TestCase):
    def test_which_open_the_card(self):
        visual.current = None
        for s,day,city in (('Show me the weather in Tokyo','today','Tokyo'),('Show me the weather in Tokyo in the visualizer','today','Tokyo'),('Give me a weather report for London','today','London'),
                ('Hey Maya, pull up the weather for Bergen','today','Bergen'),('Tell me the weather in Rome tomorrow','tomorrow','Rome'),("What's the humidity in Oslo?",'today','Oslo'),('How windy is it in Bergen?','today','Bergen'),
                ('What is the weather in Paris, Texas?','today','Paris, Texas')):
            self.assertEqual(agent.direct(s),('home_weather',dict(day=day,city=city)),s)
        for s in ('Show me the weather','Open the weather','Weather forecast'):
            self.assertEqual(agent.direct(s),('home_weather',dict(day='today')),s)
    def test_a_short_brief_is_the_weather_at_home(self):
        visual.current = None
        mind.past.clear()
        for s in ('can you tell me a quick brief of the weather','Can you give me a quick weather update?','Weather brief','quick weather','Tell me about the weather',"How's the weather looking today"):
            self.assertEqual(agent.direct(s),('home_weather',dict(day='today')),s)
        self.assertEqual(agent.direct('a short summary of the weather in Oslo tomorrow'),('home_weather',dict(day='tomorrow',city='Oslo')))
        self.assertEqual(agent.direct('Give me a brief'),('briefing',dict(day='today')))
        self.assertEqual(agent.direct('Give me a brief about cats'),('brief_topic',dict(topic='cats')))
    def test_a_bare_city_answers_her_question(self):
        visual.current = None
        def she(said='what is the weather like for a walk',answer='Sure! Which city are you in?',**more):
            mind.past.clear();mind.note('talk',said,answer,**more)
        self.addCleanup(mind.past.clear)
        for s,args in (('brumunddal',dict(day='today',city='Brumunddal')),('in Oslo.',dict(day='today',city='Oslo')),('New York',dict(day='today',city='New York')),('Mo i Rana',dict(day='today',city='Mo I Rana')),
                ('oslo tomorrow',dict(day='tomorrow',city='Oslo')),('Bergen, Norway',dict(day='today',city='Bergen, Norway')),('home',dict(day='today')),('my city',dict(day='today'))):
            she();self.assertEqual(agent.direct(s),('home_weather',args),s)
        she('will it be cold tomorrow');self.assertEqual(agent.direct('Hamar'),('home_weather',dict(day='tomorrow',city='Hamar')))
        she('weather in Hammmar','I do not know a place called Hammmar.');self.assertEqual(agent.direct('Hamar'),('home_weather',dict(day='today',city='Hamar')))
        for s in ('yes','never mind','stop','nothing','I had a seizure','seizure','she has an attack','false alarm','just tell me','tell me a joke','shut up','small talk now','what time is it','I live here and it is lovely'):
            she();self.assertNotEqual((agent.direct(s) or ('',))[0],'home_weather',s)
        for more in (dict(answer='It is sunny.'),dict(said='what is your favourite thing',answer='The moon. Where would you go?'),dict(secret=True),dict(private=True)):
            she(**more);self.assertIsNone(agent.direct('brumunddal'),more)
        she();mind.past[-1].when -= 200;self.assertIsNone(agent.direct('brumunddal'))
        she();mind.note('talk','hi','Hello.');self.assertIsNone(agent.direct('brumunddal'))
    def test_which_do_not(self):
        visual.current = None
        for s in ('What is the weather on Friday in Oslo','Show me the weather radar','What about tomorrow?','Close the weather','Show me a picture of rain','What is the temperature of my graphics card'):
            self.assertNotEqual((agent.direct(s) or ('',))[0],'home_weather',s)

if __name__=='__main__':
    unittest.main()
