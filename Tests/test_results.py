import asyncio
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock,Mock,patch
from pathlib import Path
import tempfile
import activity,agent,registry,result_link,routing

registry.discover()

class Results(IsolatedAsyncioTestCase):
    def setUp(self):
        # What stands in front on this PC decides nothing here, and nothing here may click on the real screen
        import eyes
        front=patch.object(eyes,'windows',lambda:[])
        front.start()
        self.addCleanup(front.stop)
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db=patch.object(activity,'DB',Path(tmp.name)/'events.sqlite3')
        db.start()
        self.addCleanup(db.stop)

    def test_phrases(self):
        for i,text in [(1,'Click the first link on the Google search.'),(1,'click on the top result'),
                       (1,'Now click on the first one, please.'),(2,'open result number two'),
                       (3,'Go to the 3rd Google result'),(4,'click link 4'),(10,'select the tenth result')]:
            self.assertEqual(routing.direct(text),('google_result',{'position':i}))
        self.assertIsNone(routing.direct('Do not click the first link'))
        self.assertEqual(routing.direct('open the eleventh link')[1]['position'],0)

    async def test_no_second_search(self):
        for status in ['opened','absent','unavailable','timeout','changed']:
            with patch('result_link.native',AsyncMock(return_value=status)) as native,patch('agent.chat') as model,patch('firefox.subprocess.Popen') as spawn:
                emit=AsyncMock()
                history=[{'role':'user','content':'search for something on Google'}]
                token=result_link.session.set(result_link.ResultBridge(emit))
                try:
                    await agent.answer('Click the first link on the Google search',history,emit,Mock(),AsyncMock())
                finally:
                    result_link.session.reset(token)
                native.assert_awaited_once_with(1)
                model.assert_not_called()
                spawn.assert_not_called()
                self.assertEqual(len(history),3 if status=='opened' else 1)

    async def test_helper(self):
        async def emit(kind,data):
            self.assertEqual(data['position'],2)
            bridge.receive({'id':'wrong','state':'absent'})
            bridge.receive({'id':data['id'],'state':'opened'})
        bridge=result_link.ResultBridge(emit)
        bridge.receive({'state':'ready'})
        self.assertEqual(await bridge.choose(2),'opened')
