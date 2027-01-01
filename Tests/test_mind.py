"""One mind: what "that" means across mail, camera, screen, notes, calendar, reminders and memory, and follow-up questions."""
import asyncio
import json
import sys
import tempfile
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,agent,eyes,gcal,journal,memory as facts,mind,registry,reminders,routing,tasks,team
import test_eyes

registry.discover()
class Mind(test_eyes.Base):
    def setUp(self):
        super().setUp()
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        registry.auto.update(('save_note','web_search'))
        for p in (patch.object(sys.modules['jarvis_plugin_files'],'ROOTS',[self.root]),patch.object(journal,'protect',lambda b,on:b),patch.object(facts,'on',True),patch.object(eyes,'recent',None),patch.object(reminders,'waiting',None),
                  patch.object(eyes,'camera',lambda:eyes.Shot(self.image,source='camera'))): p.start();self.addCleanup(p.stop)
        self.memory={'#mind':True};mind.forget();self.addCleanup(mind.forget)
    def past(self,said,answer,kind='talk',private=False,secret=False): mind.note(kind,said,answer,private,secret)
    def notes(self): return {p.name:p.read_text() for p in (self.root/'Notes').glob('*')} if (self.root/'Notes').exists() else {}

    async def test_save_what_was_said_or_seen(self):
        self.past('How tall is Galdhøpiggen?','It is 2469 metres.')
        self.assertIn('Saved in your notes as',await self.say('Save that'));self.assertIn('It is 2469 metres.',list(self.notes().values())[0])
        self.found=[];await self.say('What does this error mean?','The disk is full.')
        await self.say('Save what you saw as a note called Disk');self.assertIn('The disk is full.',self.notes()['Disk.md'])
        mind.forget();self.assertFalse(await mind.hear('save that',AsyncMock(),AsyncMock(),None,{},None))     # nothing to point at
    async def test_remember_and_remind(self):
        self.past('My truck in ETS is a blue Scania','Noted, Sir.')
        said=await self.say('Remember that');self.assertIn('“My truck in ETS is a blue Scania”',said);self.assertEqual(facts.everything(),[])
        self.assertIn('I will remember',await self.say('yes'));self.assertEqual(facts.everything()[0]['text'],'My truck in ETS is a blue Scania')
        self.past('What does this window say?','Your licence ends on Friday. Renew it soon.','eyes',True)
        self.assertIn('I will remind you tomorrow',await self.say('Remind me about that tomorrow at 9'));self.assertEqual(reminders.items()[0]['text'],'Your licence ends on Friday.')
        self.assertIn('When',await self.say('Remind me about that'))
    async def test_seen_to_calendar(self):
        soon=datetime.now()+timedelta(days=20);day=f'{soon.day} {soon:%B}'
        self.past('Read this letter',f'It says: Dentist appointment on {day} at 14:00.','eyes',True)
        with patch.object(gcal,'events',AsyncMock(return_value=[])):
            said=await self.say('Put that on my calendar',dict(found=True,title='Dentist appointment',when=f'{day} at 14:00'))
            self.assertIn('Dentist appointment',said);self.assertIn('Shall I add it?',said);self.assertTrue(gcal.asked_now());self.assertEqual(gcal.pending['event']['start'].hour,14)
            gcal.drop();said=await self.say('Put it in my calendar',dict(found=True,title='Dentist appointment',when=f'{day} at 17:30'))
            self.assertIn('When is Dentist appointment?',said)                  # the model made up a time
            gcal.drop();self.assertIn('Friday' if False else 'Shall I add it?',await self.say('Put that on my calendar tomorrow at 10',dict(found=True,title='Dentist appointment',when='')))
    async def test_camera_to_price(self):
        asked=[]
        async def find(q): asked.append(q);return [dict(name='Logitech G29 ratt',spec='PS5',price=2990,stock=True,url='x'),dict(name='Logitech mus',spec='',price=199,stock=True,url='y')]
        with patch.object(sys.modules['jarvis_plugin_shop'],'find',find):
            self.assertIn('Shall I look through the camera?',await self.say('What am I holding and what does it cost?'))
            said=await self.say('yes',dict(what='A Logitech G29 steering wheel',words='Logitech G29'));self.assertIn('Shall I look for the price of “Logitech G29”?',said);self.assertEqual(asked,[])
            self.assertEqual(await self.say('yes'),'At Komplett: Logitech G29 ratt, 2990 kroner.');self.assertEqual(asked,['Logitech G29'])
    async def test_screen_to_search(self):
        said=await self.say('Look up the error on my screen',dict(what='A blue screen',words='0x0000007E'));self.assertIn('“0x0000007E”',said)
        work=AsyncMock(return_value='A driver problem.')
        with patch.object(agent.Turn,'work',work): self.assertEqual(await self.say('yes'),'A driver problem.')
        self.assertIn('0x0000007E',work.await_args.args[1]);self.assertNotIn('blue',work.await_args.args[1])
        self.assertIn('not sure enough',await self.say("Look up what's on my screen",dict(what='A blurry window',words='')));self.assertIsNone(eyes.pending)
        self.past('Read my last mail','From Bob: the car is ready.','mail',True,True)
        self.assertIn('Shall I look up “car”?',await self.say('Look that up',dict(words='car')))       # private: the words are read out first
    async def test_follow_up_is_completed(self):
        self.past('What is the weather in Hamar tomorrow?','Snow, minus four.')
        run=AsyncMock()
        with patch.object(agent,'run',run):
            await self.say('And in Oslo?',dict(sentence='What is the weather in Oslo tomorrow?'));self.assertEqual(run.await_args.args[0],'What is the weather in Oslo tomorrow?')
            await self.say('And in Oslo?',dict(sentence='Transfer 500 dollars to Bob in Oslo'));self.assertEqual(run.await_args.args[0],'And in Oslo?')      # invented words are refused
            await self.say('Tell me about whales');self.assertEqual(run.await_args.args[0],'Tell me about whales')
            mind.forget();await self.say('And in Oslo?');self.assertEqual(run.await_args.args[0],'And in Oslo?')
    async def test_looking_back(self):
        self.past('How tall is Galdhøpiggen?','It is 2469 metres.')
        self.assertEqual(await self.say('Say that again'),'It is 2469 metres.')
        self.assertIn('How tall is Galdhøpiggen',await self.say('What were we talking about?'))
        self.assertIn('cannot take that back',await self.say('Undo that'))
        self.past('Read my mail','Secret things.','mail',True,True);self.assertNotIn('Secret',await self.say('What were we talking about?'))
        self.assertNotIn('Secret',mind.situation());self.assertIn('read mail',mind.situation())
        self.assertIn('Notepad',await self.say("What's going on?"));self.assertNotIn('notes.txt',mind.situation())
    async def test_do_it_again(self):
        self.found=[test_eyes.item('Save')];await self.say('Click save');await self.say('yes')
        self.assertIn('Shall I press it?',await self.say('Do it again'));self.assertEqual(len(self.pressed),1)       # again with its own question
        await self.say('yes');self.assertEqual(len(self.pressed),2)
    async def test_stop_everything(self):
        self.found=[test_eyes.item('Save')];await self.say('Click save');self.assertIn('Everything is stopped',await self.say('Stop everything'));self.assertIsNone(eyes.pending)
    async def test_question_is_kept_open(self):
        self.found=[test_eyes.item('Save')];await self.say('Click save')
        self.assertIn('did not catch that. I found Save',await self.say('banana'));self.assertEqual(await self.say('yes'),'Pressed Save.')
    async def test_click_goes_to_the_program_in_use(self):
        ff=eyes.Window(3,'Shop — Mozilla Firefox','firefox.exe',(0,0,900,900));self.found=[test_eyes.item('File','MenuItem')]
        await self.say('Where is the file menu?');self.open=[self.jarvis,self.w]
        self.assertIn('I found File',await self.say('Open the file menu'))                 # talking to my page, but meaning Notepad
        eyes.pending=None;self.open=[ff,self.w]
        with patch.dict(registry.tools,firefox_page=(registry.tools['firefox_page'][0],'low',AsyncMock(side_effect=RuntimeError('I could not find that')))) as _:
            f=registry.tools['firefox_page'][2]
            def sig(action,text=None,position=None,where=None):pass
            f.__signature__=__import__('inspect').signature(sig)
            self.assertIn('I found File',await self.say('Click file'))                     # not on the website, so in Notepad
            eyes.recent=None;eyes.pending=None;self.assertIn('of Mozilla Firefox',await self.say('Click file'))     # else on the page in front

    async def test_page_things_the_helper_does_not_know(self):
        ff=eyes.Window(3,'Jacket — Mozilla Firefox','firefox.exe',self.w.rect);self.open=[ff,self.jarvis]
        def sig(action,text=None,position=None,where=None):pass
        f=AsyncMock(side_effect=RuntimeError('I could not find that on the page. Visible options: Shop.'));f.__signature__=__import__('inspect').signature(sig)
        with patch.dict(registry.tools,firefox_page=(registry.tools['firefox_page'][0],'low',f)):
            self.found=[test_eyes.item('Large','RadioButton')]
            self.assertIn('I found Large',await self.say('Click large'));self.assertEqual(self.pressed,[]);self.assertEqual(await self.say('yes'),'Pressed Large.')
            self.found=[test_eyes.item('Add to basket')];self.assertIn('yours to press',await self.say('Click add to basket'))
            self.found=[];self.assertIn('Visible options: Shop',await self.say('Click banana',dict(found=False,label='',x1=0,y1=0,x2=0,y2=0)))
            f.side_effect=RuntimeError('I left that control alone.');self.assertIn('left that control alone',await self.say('Click large'))      # a refusal stays a refusal
    async def test_logs(self):
        for s in ('Check logs','check the logs','Show me the logs','save logs'):
            self.assertIn('on the page',await self.say(s),s);self.assertIn(('panel','logs'),[c.args for c in self.emit.await_args_list])
        self.assertEqual(self.notes(),{})
        self.assertIsNone(agent.SAVES.search('Check logs'));self.assertTrue(agent.SAVES.search('Write a shopping list'))

    def test_what_is_a_follow_up(self):
        for s in ('And in Oslo?','What about tomorrow?','How about a red one','Why?','Which one is cheaper?','How much does it weigh','Who made it?','Is it any good?','The same for Sweden','When was that?'): self.assertTrue(mind.follows(s),s)
        for s in ('What time is it?','Is it raining?','Read a.txt and look it up','Tell me about whales','Open YouTube','Is there a pharmacy in Brumunddal','I think that you are right','Find the tallest waterfall in Norway','How tall is Mount Everest','Could we squeeze the car wash in somewhere that morning'): self.assertFalse(mind.follows(s),s)

class Watch(unittest.TestCase):
    def test_performance_while_a_game_is_watched(self):
        import games,psutil
        real=psutil.process_iter
        def shared(attrs):
            for p in list(real(attrs)):
                yield p
                p.info={'name':p.info.get('name'),'create_time':1}       # what the game watcher does at the same moment
        with patch.object(psutil,'process_iter',shared): self.assertIn('by_memory',registry.tools['performance_agent'][2]())

if __name__=='__main__':
    unittest.main()
