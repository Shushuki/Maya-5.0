"""Remembering, forgetting and using what the user said."""
import tempfile
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,journal,learned,main,memory,registry,routing,team
import test_team
from test_team import ask,use

registry.discover()

class Memory(unittest.IsolatedAsyncioTestCase):
    run_team=test_team.Team.run_team
    def setUp(self):
        learned.clear()
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db=Path(folder.name)/'log.db'
        db=patch.object(activity,'DB',self.db)
        db.start()
        self.addCleanup(db.stop)
        self.addCleanup(setattr,memory,'on',True)

    def test_phrases(self):
        for s,text in {'Remember that my favourite truck is a Scania':'my favourite truck is a Scania','Hey Maya, remember I live in Brumunddal.':'I live in Brumunddal',
                       "don't forget that my car needs new tyres":'my car needs new tyres','Remember to buy milk':'I want to buy milk','Remember this: the gate code word is blue':'the gate code word is blue'}.items():
            self.assertEqual(routing.direct(s),('remember',{'text':text}),s)
        for s,want in {'Forget about my truck':('forget',{'about':'my truck'}),'forget that I live in Brumunddal':('forget',{'about':'I live in Brumunddal'}),
                       'Forget everything':('forget_everything',{}),'forget everything you know about me':('forget_everything',{}),
                       'What do you remember about me?':('recall',{}),'What do you know about me':('recall',{}),'what do you remember about my truck?':('recall',{'about':'truck'}),
                       'What did I ask you yesterday?':('day_agent',{'day':'yesterday'}),'summarise my day':('day_agent',{'day':'today'})}.items():
            self.assertEqual(routing.direct(s),want,s)
        for s in ('Do you remember when we met','Remember when you failed?','forget it','Forget that','What do you know about black holes?','I remember my first car','What happened in 1905?'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('remember','forget','forget_everything','day_agent'),s)

    def test_store(self):
        memory.add('my favourite truck is a Scania')
        memory.add('I live in Brumunddal')
        self.assertEqual(memory.add('my favourite truck is a Volvo.'),('my favourite truck is a Volvo','my favourite truck is a Scania'))
        memory.add('MY favourite truck is a volvo')
        self.assertEqual([r['text'] for r in memory.everything()],['I live in Brumunddal','my favourite truck is a Volvo'])
        self.assertNotIn(b'Brumunddal',self.db.read_bytes())
        for bad in ('my password is hunter2','my pin is 1234','x'):
            with self.assertRaises(ValueError):
                memory.add(bad)
        self.assertEqual([r['text'] for r in memory.relevant('which trucks do I like')],['my favourite truck is a Volvo'])
        text=memory.prompt('hello')
        self.assertIn('Brumunddal',text)
        memory.on=False
        self.assertEqual(memory.prompt('hello'),'')

    def test_corrections(self):
        memory.add('my truck, my favourite truck is Canyon')
        for s in ('My favorite truck is Scania.','No, my favourite truck is Scania','I said my favorite truck is Scania'):
            got=routing.direct(s)
            self.assertEqual((got[0],got[1]['text'].lower().replace('favorite','favourite')),('remember','my favourite truck is scania'),s)
        memory.add('my favorite truck is Scania')
        self.assertEqual([r['text'] for r in memory.everything()],['my favorite truck is Scania'])
        for s in ('My PC is slow','My dog is called Balder','My favourite truck is not starting'):
            self.assertNotEqual((routing.direct(s) or ('',))[0],'remember',s)

    def test_room(self):
        for i in range(60):
            memory.add(f'fact number {i} '+'filler words '*5)
        memory.add('my dog Balder likes snow')
        for i in range(60,90):
            memory.add(f'fact number {i} '+'filler words '*5)
        text=memory.prompt('What does my dog like?')
        self.assertLess(len(text),memory.ROOM+500)
        self.assertIn('Balder',text)

    async def test_conversation(self):
        said=await self.run_team('Remember that my favourite truck is a Scania',[])
        self.assertEqual(said,'I will remember that your favourite truck is a Scania.')
        self.cloud.assert_not_called()
        self.assertNotIn('Scania',str(activity.recent()))
        await self.run_team('Which truck should I buy?',[('jarvis','A Scania, Sir.')])
        self.assertIn('my favourite truck is a Scania',self.payloads[0]['messages'][0]['content'])
        self.assertFalse([c for c in self.cloud.call_args_list if c.args[0].strip()])
        # Specialists that go online never see the list
        await self.run_team('Look up truck prices',[('jarvis',ask('research','truck prices')),('research','ok'),('jarvis','ok')])
        self.assertNotIn('Scania',str(self.payloads[1]))
        self.assertIn('Forgotten',await self.run_team('Forget about my truck',[]))
        self.assertEqual(memory.everything(),[])
        self.assertIn('not asked',await self.run_team('What do you remember about me?',[]))

    async def test_forget_carefully(self):
        memory.add('my brother likes football')
        memory.add('my brother has a red car')
        self.assertIn('Several',await self.run_team('Forget about my brother',[]))
        self.assertEqual(len(memory.everything()),2)
        self.assertEqual(await self.run_team('Forget everything',[],approve=False),'')
        self.assertEqual(len(memory.everything()),2)
        await self.run_team('Forget everything',[])
        self.assertEqual(memory.everything(),[])

    async def test_model_cannot_write_alone(self):
        import stage
        with patch.object(stage,'ask',AsyncMock(return_value='')):          # the small talk has no answer here, so the brain with the tools gets it
            await self.run_team('Entertain me with a joke',[('jarvis',use('suggest_memory',text='The user is rich'))],approve=False)
        self.approve.assert_awaited_once()
        self.assertEqual(memory.everything(),[])
        for bot in team.BOTS.values():
            self.assertFalse({'remember','forget','recall','day_agent'}&team.tools_for(bot),bot.id)

    async def test_day(self):
        yesterday=(datetime.now().astimezone()-timedelta(days=1)).isoformat(timespec='seconds')
        for stamp,text in ((yesterday,'Search for coils'),(None,'Start ETS 2')):
            row=journal.Record(text,'voice')
            row.stamp=stamp or row.stamp
            row.save(1)
        seen=[]
        async def model(payload):
            seen.append(payload)
            yield {'content':'You searched for coils.'}
        import agent
        emit=AsyncMock()
        with patch('agent.chat',model):
            await agent.answer('What did I ask you yesterday?',[],emit,Mock(),AsyncMock(),Mock(),{})
        self.assertIn('Search for coils',seen[0]['messages'][1]['content'])
        self.assertNotIn('ETS',str(seen[0]['messages']))
        self.assertEqual(seen[0]['tools'],[])

    async def test_panel(self):
        ws=Mock(closed=False,send_json=AsyncMock())
        s=main.Session(ws)
        self.addCleanup(s.voice.close)
        memory.add('one two three')
        key=memory.everything()[0]['id']
        await s.receive('memorySet',False)
        self.assertFalse(memory.on)
        await s.receive('memoryDelete','1 OR 1=1')
        self.assertEqual(len(memory.everything()),1)
        await s.receive('memoryDelete',key)
        self.assertEqual(ws.send_json.await_args.args[0],dict(kind='memories',data=dict(on=False,items=[],learned=[])))
        memory.on=True
        await s.restore()
        self.assertFalse(memory.on)

if __name__=='__main__':
    unittest.main()
