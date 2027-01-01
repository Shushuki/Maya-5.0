"""The briefing: wording, weather text, reminders of the day and automatic briefings."""
import tempfile
import time
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,briefing,main,registry,reminders,routing
import test_team

registry.discover()
def data(**k):
    d=dict(weather_code=[73,3],temperature_2m_max=[-2.2,1.4],temperature_2m_min=[-8.6,-3.1],precipitation_probability_max=[80,10],precipitation_sum=[3.1,0],wind_gusts_10m_max=[17,5])
    d.update(k)
    return 'Brumunddal',dict(current=dict(temperature_2m=-4.4,weather_code=71,wind_speed_10m=3),daily=d)

class Briefing(unittest.IsolatedAsyncioTestCase):
    run_team=test_team.Team.run_team
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db=patch.object(activity,'DB',Path(folder.name)/'log.db')
        db.start()
        self.addCleanup(db.stop)
        reminders.waiting=reminders.last=None

    async def test_a_town_in_norway_comes_first(self):
        no,us,big=dict(name='Moss',country_code='NO',country='Norway',latitude=59,longitude=10),dict(name='Moss',country_code='US',country='United States',latitude=1,longitude=1,population=9),dict(name='Paris',country_code='FR',country='France',latitude=48,longitude=2,population=2_000_000)
        self.assertIs(briefing.best([us,no],'moss'),no);self.assertIs(briefing.best([big,dict(no,name='Paris')],'Paris'),big)
        async def get(url,params):
            return dict(results=dict(Moss=[us,no],Paris=[big]).get(params['name'])) if 'geocoding' in url else (self.assertEqual(params['wind_speed_unit'],'ms'),data()[1])[1]
        with patch.object(briefing,'_get',get),patch.object(briefing,'_place',{}):
            self.assertIn('In Moss it is',await briefing.weather(0,'Moss'));self.assertIn('In Paris, France it is',await briefing.weather(0,'Paris'))
            self.assertIn('do not know a place called Nowhere',await briefing.weather(0,'Nowhere'))

    def test_phrases(self):
        for s in ('Good morning, Maya.','Good morning','Hey Maya, good morning','brief me','Give me my briefing','give me my morning briefing',"What's my day like?",'What do I have today?'):
            self.assertEqual(routing.direct(s),('briefing',{'day':'today'}),s)
        for s in ('What does tomorrow look like?','what do I have tomorrow','give me a briefing for tomorrow'):
            self.assertEqual(routing.direct(s),('briefing',{'day':'tomorrow'}),s)
        for s,day in {"What's the weather?":'today','what is the weather like tomorrow':'tomorrow','Will it rain tomorrow?':'tomorrow','is it cold outside':'today'}.items():
            self.assertEqual(routing.direct(s),('home_weather',{'day':day}),s)
        for s,repeat in {'Brief me every weekday at 7':'weekdays','give me my briefing every day at 8':'daily','morning briefing every Monday at 9':'0'}.items():
            name,args=routing.direct(s)
            self.assertEqual((name,args['kind'],args['repeat']),('set_reminder','briefing',repeat),s)
        self.assertEqual(routing.direct('Cancel my morning briefing'),('cancel_reminder',{'which':'all briefing'}))
        for s,day,city in (("What's the weather in Oslo?",'today','Oslo'),('What is the weather in Hamar tomorrow?','tomorrow','Hamar'),('Will it rain tomorrow in Bergen?','tomorrow','Bergen'),
                           ('how cold is it in Tromsø right now','today','Tromsø'),('weather for New York','today','New York')):
            self.assertEqual(routing.direct(s),('home_weather',dict(day=day,city=city)),s)
        for s in ('what is the weather in the weekend','what was the weather in Oslo in 1990','weather in general','what is the weather on Friday in Oslo'):
            self.assertNotEqual((routing.direct(s) or ('',))[0],'home_weather',s)
        self.assertEqual(routing.direct('What reminders do I have?')[0],'list_reminders')

    def test_weather_words(self):
        self.assertEqual(briefing.weather_words(*data()),'In Brumunddal it is minus 4 degrees and snowing lightly. Today between minus 9 and minus 2 degrees. 80 percent chance of snow. Strong gusts, up to 17 metres per second. It may be slippery.')
        self.assertEqual(briefing.weather_words(*data(),1),'Tomorrow in Brumunddal: cloudy, between minus 3 and 1 degrees.')
        self.assertIn('Brumunddal: rain, between',briefing.weather_words(*data(weather_code=[0,63]),1))
        self.assertNotIn('chance',briefing.weather_words(*data(precipitation_probability_max=[None,None])))

    async def test_whole(self):
        now=datetime.now()
        later=now.replace(hour=23,minute=59,second=30)
        reminders.add('reminder','call my Mom',later)
        reminders.add('reminder','dentist',now+timedelta(days=1))
        reminders.add('timer','pizza',later)
        with patch.object(briefing,'forecast',AsyncMock(return_value=data())):
            text=await briefing.text(now=now.replace(hour=8,minute=5))
            tomorrow=await briefing.text(1)
        self.assertTrue(text.startswith('Good morning, Sir. It is '),text)
        self.assertIn('08:05. In Brumunddal',text)
        self.assertIn('1 reminder left today: 23:59, call your Mom.',text)
        self.assertIn('dentist',tomorrow)
        self.assertNotIn('Mom',tomorrow)
        for broken in (ValueError('x'),TimeoutError(),KeyError('daily')):
            with patch.object(briefing,'forecast',AsyncMock(side_effect=broken)):
                self.assertIn('could not get the weather. 1 reminder',await briefing.text())

    async def test_by_voice(self):
        with patch.object(briefing,'forecast',AsyncMock(return_value=data())):
            said=await self.run_team('Good morning, Maya',[])
        self.assertIn('Brumunddal',said)
        self.approve.assert_not_awaited()
        self.cloud.assert_not_called()

    async def test_automatic(self):
        s=main.Session(Mock(closed=False,send_json=AsyncMock()))
        self.addCleanup(s.voice.close)
        s.voice.speak_local=Mock()
        self.assertIn('every weekday at 07:00',await self.run_team('Brief me every weekday at 7',[]))
        with patch.object(briefing,'forecast',AsyncMock(return_value=data())):
            await s.remind(dict(kind='briefing',text='',due=time.time()-2,repeat='weekdays'))
            self.assertIn('Brumunddal',s.voice.speak_local.call_args.args[0])
            await s.remind(dict(kind='briefing',text='',due=time.time()-9000,repeat='weekdays'))
            self.assertIn('is ready',s.voice.speak_local.call_args.args[0])
        self.assertIn('Cancelled 1 briefing',await self.run_team('Cancel my briefing',[]))

if __name__=='__main__':
    unittest.main()
