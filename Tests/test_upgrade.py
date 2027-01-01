import tempfile
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
from unittest import IsolatedAsyncioTestCase
import registry,activity,agent,firefox,routing,main

registry.discover()

class Upgrade(IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = patch.object(activity,'DB',Path(folder.name)/'audit.db')
        db.start()
        self.addCleanup(db.stop)
        self.addCleanup(registry.disabled.clear)

    async def test_firefox_only(self):
        for s in ('Open Firefox and go to Gmail.', 'Open Firefox, then go to G mail.',
                  'Maya, open Gmail in Firefox', 'open my Gmail inbox','Go to gmail.com'):
            self.assertEqual(routing.direct(s),('open_site',{'site':'gmail'}))
        self.assertIsNone(routing.direct('Do not open Gmail'))
        self.assertIsNone(routing.direct('Open Gmail and send a message'))
        with patch('firefox.executable',return_value='firefox.exe'),patch('firefox.subprocess.Popen') as launch,patch('agent.chat') as llm:
            await agent.answer('Open Firefox and go to Gmail',[],AsyncMock(),Mock(),AsyncMock())
            launch.assert_called_once_with(['firefox.exe','-new-tab','https://mail.google.com/'],shell=False)
            llm.assert_not_called()
        self.assertNotIn('mail.google.com',str(activity.recent()))

    async def test_disabled(self):
        registry.disabled.add('open_site')
        self.assertFalse(any(t['function']['name']=='open_site' for t in registry.available()))
        with patch('firefox.subprocess.Popen') as launch:
            await agent.answer('Open Gmail',[],AsyncMock(),Mock(),AsyncMock())
            launch.assert_not_called()

    async def test_settings(self):
        ws=Mock(closed=False,send_json=AsyncMock())
        s=main.Session(ws)
        await s.receive('outputSet',False)
        await s.receive('catalogSet',{'name':'web_search','enabled':False})
        s.voice.close()
        again=main.Session(ws)
        await again.restore()
        self.assertFalse(again.voice.output)
        self.assertIn('web_search',registry.disabled)
        again.voice.close()

    async def test_agents(self):
        async def fake(payload):
            self.assertEqual(payload['tools'],[])
            self.assertIn('untrusted',payload['messages'][0]['content'])
            yield {'content':'Report ready.'}
        for name in ('performance','workspace'):
            with patch('agent.chat',fake):
                history=[]
                await agent.answer('Run '+name+' agent',history,AsyncMock(),Mock(),AsyncMock())
                self.assertEqual(history[-1]['content'],'Report ready.')

    def test_retention(self):
        for i in range(504):
            activity.event('turn','finished',i)
        self.assertEqual(len(activity.recent()),500)
        self.assertEqual(activity.recent()[-1][-1],4)
