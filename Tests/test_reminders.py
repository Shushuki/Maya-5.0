"""Spoken times, timers, alarms, reminders and what happens when they go off."""
import asyncio
import tempfile
import time
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,clock,main,memory,registry,reminders,routing,team
import test_team

registry.discover()
NOW=datetime(2026,12,23,13,51)     # a Wednesday

class Clock(unittest.TestCase):
    def test_lengths(self):
        for s,want in {'10 minutes':600,'ten minutes':600,'half an hour':1800,'an hour':3600,'an hour and a half':5400,'one and a half hours':5400,'1 hour and 20 minutes':4800,
                       'two hours, thirty minutes':9000,'90 seconds':90,'twenty five minutes':1500,'forty-five minutes':2700,'a couple of minutes':120,'2.5 hours':9000,'one hour 5 minutes':3900,
                       '10':None,'minutes':None,'ten minutes to midnight':None,'0 minutes':None}.items():
            self.assertEqual(clock.duration(s),want,s)

    def test_times(self):
        for s,want in {'at 6':'23 18:00','at 6 pm':'23 18:00','at 6 a.m.':'24 06:00','at 2':'23 14:00','at 1':'24 01:00','at 18:30':'23 18:30','at 18.30':'23 18:30','at 1830':'23 18:30','at 06:30':'24 06:30',
                       'tomorrow at 8':'24 08:00','tomorrow at 6':'24 18:00','tomorrow at 6 in the morning':'24 06:00','tomorrow morning':'24 08:00','tomorrow':'24 09:00','tonight':'23 20:00','tonight at 9':'23 21:00',
                       'this evening at 7':'23 19:00','in 10 minutes':'23 14:01','in an hour and a half':'23 15:21','20 minutes from now':'23 14:11','on Friday at 10':'25 10:00','Friday':'25 09:00',
                       'on Wednesday at 10':'30 10:00','next Monday at 14:00':'28 14:00','half past six':'23 18:30','at quarter to seven':'23 18:45','at ten past three':'23 15:10','at noon':'24 12:00','at midnight':'24 00:00',
                       'at 7 o\'clock tonight':'23 19:00','at 9 tomorrow':'24 09:00','on December 24th at 17:00':'24 17:00','24 december at 5 pm':'24 17:00','day after tomorrow at 12':'25 12:00','at eleven thirty tomorrow':'24 11:30'}.items():
            got=clock.when(s,NOW)
            self.assertIsNotNone(got,s)
            self.assertEqual((got[0].strftime('%d %H:%M'),got[1]),(want,None),s)
        self.assertEqual(clock.when('tomorrow at 6',NOW,alarm=True)[0].hour,6)
        for s in ('at 25','at 6:75','when I get home','later','today at 13:00','half seven','soon','at 6 or 7','at 13 pm','on 31 february','the mall'):
            self.assertIsNone(clock.when(s,NOW),s)

    def test_repeats(self):
        for s,(first,repeat) in {'every day at 8':('24 08:00','daily'),'every weekday at 7':('24 07:00','weekdays'),'every Monday at 18:00':('28 18:00',0),'at 22:00 every day':('23 22:00','daily'),'every morning':('24 08:00','daily')}.items():
            got=clock.when(s,NOW)
            self.assertEqual((got[0].strftime('%d %H:%M'),got[1]),(first,repeat),s)
        friday=datetime(2026,12,25,7,0)
        self.assertEqual(clock.following(friday,'weekdays',friday).strftime('%a %d %H:%M'),'Mon 28 07:00')
        self.assertEqual(clock.following(friday,4,friday+timedelta(days=20)).strftime('%d %b'),'15 Jan')
        self.assertEqual(clock.following(datetime(2027,3,27,8,0),'daily',datetime(2027,3,27,8,1)).hour,8)

    def test_reading_back(self):
        self.assertEqual(clock.say(datetime(2026,12,23,18,0),NOW),'today at 18:00')
        self.assertEqual(clock.say(datetime(2026,12,24,8,0),NOW),'tomorrow at 08:00')
        self.assertEqual(clock.say(datetime(2027,1,4,8,0),NOW),'on 4 January at 08:00')
        self.assertEqual(clock.length(5400),'1 hour and 30 minutes')

class Unclear(unittest.TestCase):
    def test_asks_for_the_time_instead_of_failing(self):
        add = registry.tools['add_reminder'][2]
        with patch.object(reminders,'waiting',None):
            for when in ('soon','when I get home'):
                with self.assertRaises(team.Asked) as asked:
                    add('call Mom',when)
                self.assertEqual(str(asked.exception),'When should I remind you?')
                self.assertTrue(reminders.asked_now())
            self.assertEqual(reminders.parse('in 10 minutes')[0],'set_reminder')
            self.assertFalse(reminders.asked_now())

class Reminders(unittest.IsolatedAsyncioTestCase):
    run_team=test_team.Team.run_team
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db=Path(folder.name)/'log.db'
        db=patch.object(activity,'DB',self.db)
        db.start()
        self.addCleanup(db.stop)
        reminders.waiting=reminders.last=None

    def test_phrases(self):
        for s,args in {'Set a timer for 10 minutes':dict(seconds=600),'set a ten minute timer':dict(seconds=600),'Timer 5 minutes':dict(seconds=300),'Hey Maya, set a pizza timer for 12 minutes.':dict(seconds=720,name='pizza'),
                       'set a timer for 12 minutes for the pizza':dict(seconds=720,name='pizza'),'start a 1 hour timer':dict(seconds=3600),'set a timer for 3 minutes called eggs':dict(seconds=180,name='eggs')}.items():
            self.assertEqual(routing.direct(s),('set_timer',args),s)
        for s,text in {'Remind me to call Mom at 18:00':'call Mom','remind me at 18:00 to call Mom':'call Mom','Remind me tomorrow at 8 to take out the trash':'take out the trash','remind me in 20 minutes to check the oven':'check the oven',
                       'remind me to check the oven in twenty minutes':'check the oven','remind me about the meeting on Friday at 10':'the meeting','set a reminder for tomorrow at 9 to pay the bill':'pay the bill',
                       'remind me to meet Ola at the station at 17:30':'meet Ola at the station','remember to buy milk tomorrow':'buy milk',"don't forget to call Per at 19:00":'call Per','remind me every weekday at 7 to take my vitamins':'take my vitamins'}.items():
            name,args=routing.direct(s)
            self.assertEqual((name,args.get('text')),('set_reminder',text),s)
        self.assertEqual(routing.direct('wake me up at 7')[1]['kind'],'alarm')
        self.assertEqual(datetime.fromtimestamp(routing.direct('set an alarm for tomorrow at 6')[1]['due']).hour,6)
        self.assertEqual(routing.direct('Remind me to call Mom')[0],'ask_when')
        self.assertEqual(routing.direct('remind me to call Mom when I get home')[0],'reminder_help')
        self.assertEqual(routing.direct('What reminders do I have?')[0],'list_reminders')
        self.assertEqual(routing.direct('how much time is left on the timer'),('list_reminders',{'kind':'timer'}))
        self.assertEqual(routing.direct('cancel the pizza timer'),('cancel_reminder',{'which':'timer pizza'}))
        self.assertEqual(routing.direct('cancel my reminder to call mom'),('cancel_reminder',{'which':'reminder call mom'}))
        self.assertEqual(routing.direct('delete all timers'),('cancel_reminder',{'which':'all timer'}))
        self.assertEqual(routing.direct('Remember that my favourite truck is a Scania')[0],'remember')
        self.assertEqual(routing.direct('Remember to buy milk')[0],'remember')
        for s in ('What time is it?','search for egg timer','play the next song','turn off gaming mode','stop','cancel','start ETS 2','set the volume to 5'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('set_timer','set_reminder','cancel_reminder','snooze','ask_when','reminder_help'),s)

    async def test_ask_when(self):
        self.assertIn('When',await self.run_team('Remind me to call Mom',[]))
        said=await self.run_team('In 10 minutes',[])
        self.assertIn('call Mom',said)
        self.assertEqual(reminders.items()[0]['text'],'call Mom')
        self.assertIsNone(reminders.waiting)
        self.assertNotIn(b'call Mom',self.db.read_bytes())
        self.assertNotIn('Mom',str(activity.recent()))

    async def test_cancel(self):
        await self.run_team('Set a pizza timer for 12 minutes',[])
        await self.run_team('Set a timer for 5 minutes',[])
        await self.run_team('Remind me to call Mom in 2 hours',[])
        self.assertIn('Which one',await self.run_team('Cancel the timer',[]))
        self.assertIn('Cancelled',await self.run_team('Cancel the pizza timer',[]))
        self.assertIn('Cancelled',await self.run_team('Cancel the 5 minute timer',[]))
        self.assertIn('no timer',await self.run_team('Cancel the timer',[]))
        self.assertIn('Call Mom',await self.run_team('What reminders do I have?',[]))
        await self.run_team('Cancel all reminders',[])
        self.assertEqual(reminders.items(),[])

    def test_going_off(self):
        now=time.time()
        reminders.add('timer','pizza',now-1,seconds=720)
        reminders.add('reminder','call Mom',now-7200)
        reminders.add('reminder','vitamins',now-5,'daily')
        reminders.add('reminder','later',now+500)
        reminders._items=None                           # as after a restart
        fired=reminders.take_due(now)
        self.assertEqual({reminders.message(r,now) for r in fired if r['kind']=='timer'},{'Your pizza timer is done.'})
        late=reminders.message(next(r for r in fired if r['text']=='call Mom'),now)
        self.assertIn('call Mom',late)
        self.assertIn('not running',late)
        left=reminders.items()
        self.assertEqual([r['text'] for r in left],['later','vitamins'])
        self.assertAlmostEqual(left[1]['due']-now,86400,delta=3700)
        self.assertEqual(reminders.take_due(now),[])

    async def test_ringing(self):
        s=main.Session(Mock(closed=False,send_json=AsyncMock()))
        self.addCleanup(s.voice.close)
        s.voice.speak_local=Mock()
        sent=lambda:[c.args[0] for c in s.ws.send_json.await_args_list]
        with patch.object(reminders,'notify') as notify,patch.object(main,'present',None),patch.object(main,'missed',[]):
            reminders.add('reminder','stretch',time.time()-1)
            task=asyncio.create_task(main.ring(None))
            await asyncio.sleep(.15)
            notify.assert_called_once()                 # Windows notification although no page is open
            self.assertEqual(len(main.missed),1)
            main.present=s
            reminders.add('timer','',time.time()+.2,seconds=60)
            await asyncio.sleep(1.2)
            task.cancel()
            self.assertIn(dict(kind='reminder',data='Your timer of 1 minute is done.'),sent())
            s.voice.speak_local.assert_called_once()
            self.assertTrue([m for m in sent() if m['kind']=='reminders'])
        self.assertEqual(routing.direct('snooze for 5 minutes'),('snooze',{'seconds':300}))
        self.assertIn('10 minutes',await self.run_team('Snooze',[]))
        self.assertEqual(len(reminders.items()),1)

    async def test_model_route(self):
        said=await self.run_team('Could you make sure I do not miss the bus, it goes at 17:40 tomorrow',[
            ('jarvis',test_team.use('add_reminder',text='the bus leaves',when='tomorrow at 17:40')),('jarvis','Done, Sir.')])
        self.assertEqual(said,'Done, Sir.')
        self.assertEqual(datetime.fromtimestamp(reminders.items()[0]['due']).strftime('%H:%M'),'17:40')

if __name__=='__main__':
    unittest.main()
