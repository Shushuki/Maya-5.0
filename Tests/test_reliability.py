import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,MagicMock,patch
import activity,journal,main,registry,routing

registry.discover()

class Reliability(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        tmp=Path(directory.name)/'activity.db'
        db=patch.object(activity,'DB',tmp)
        db.start()
        self.addCleanup(db.stop)
        self.s=main.Session(MagicMock(closed=False,send_json=AsyncMock()))
        self.addCleanup(self.s.voice.close)
        self.s.voice.output=False

    def test_variations(self):
        for phrase in ('Please click on the Shop button','Could you hit the link that says Shop?',
                       'Maya, can you press on Shop in the main menu','On this page, click on Shop',
                       'Trykk på Shop','I want you to navigate to Shop'):
            self.assertEqual(routing.direct(phrase),('firefox_page',{'action':'click','text':'shop'}),phrase)
        self.assertEqual(routing.direct('Maya, would you open up Note Pad for me?'),
                         ('application',{'action':'open','app':'notepad'}))
        self.assertEqual(routing.direct('Turn the volume down three steps')[1]['steps'],3)
        self.assertEqual(routing.direct('open Firefox and go to Gmail')[0],'open_site')
        self.assertIsNone(routing.direct('Do not open calculator'))
        self.assertIsNone(routing.direct('Do not press Shop'))

    async def test_gate_survives_voice(self):
        original=registry.tools['application']
        run=AsyncMock(return_value='done')
        with patch.dict(registry.tools,application=(original[0],original[1],run)):
            await self.s.receive('question','Open Notepad')
            for _ in range(100):
                if self.s.gate.pending:break
                await asyncio.sleep(.01)
            ticket=self.s.gate.pending[0]
            version=self.s.voice.input_version
            await self.s.receive('barge',version)
            await self.s.receive('speech',(version,'yes'))
            await self.s.receive('question','Open calculator')
            self.assertEqual(self.s.gate.pending[0],ticket)
            self.assertTrue(self.s.voice.protected.is_set())
            run.assert_not_called()
            await self.s.receive('decision',dict(id=ticket,allow=True))
            await asyncio.wait_for(self.s.task,2)
            run.assert_awaited_once_with(action='open',app='notepad')
            self.assertFalse(self.s.voice.protected.is_set())
            row=journal.recent()[0]
            self.assertEqual(row['status'],'finished')
            self.assertTrue(any('approved' in s for s in row['trace']))
            self.assertEqual(row['command'],'Open Notepad')

    async def test_no_cancel_on_sound(self):
        with patch.object(main,'answer',AsyncMock(side_effect=lambda *a:None)):
            self.s.task=asyncio.create_task(asyncio.sleep(10))
            await self.s.receive('barge',0)
            self.assertFalse(self.s.task.done())
            self.assertTrue(self.s.voice.quiet)
            await self.s.receive('interrupt',None)
            self.assertTrue(self.s.task.cancelled())

    async def test_private_journal(self):
        await self.s.receive('speech',(0,'Click on Spectacular'))
        await self.s.task
        row=journal.recent()[0]
        self.assertEqual(row['status'],'failed')
        self.assertEqual(row['source'],'voice')
        self.assertIn('Spectacular',row['command'])
        self.assertNotIn(b'Spectacular',activity.DB.read_bytes())
        self.assertNotIn('Spectacular',str(activity.recent()))
        await self.s.receive('journalSet',False)
        await self.s.receive('question','Click on Silent')
        await self.s.task
        self.assertEqual(len(journal.recent()),1)
        await self.s.receive('journalClear',True)
        self.assertEqual(journal.recent(),[])
        self.assertFalse(activity.preferences()['transcripts'])

    def test_redactions(self):
        for command in ['My password is dummy','my API key is SECRET','tell me my PIN','Read my clipboard']:
            row=journal.Record(command,'voice')
            row.reply='private detail'
            row.save(100)
            data=journal.recent()[0]
            self.assertEqual(data['reply'],'')
            self.assertEqual(data['command'],'[sensitive turn omitted]')
        self.assertEqual(journal.clean('a@example.com https://example.com/a'), '[email] [URL]')

    async def test_no_false_success(self):
        async def fake(payload):
            yield {'content':'Done.'}
        with patch('agent.chat',fake),patch('agent.direct',return_value=None):
            await self.s.receive('question','Please launch mystery')
            await self.s.task
            self.assertIn('No action ran',journal.recent()[0]['reply'])

    def test_limit(self):
        for i in range(102):
            journal.Record('test '+str(i),'typed').save(0)
        records=journal.recent()
        self.assertEqual(len(records),100)
        self.assertEqual(records[-1]['command'],'test 2')

if __name__=='__main__':
    unittest.main()
