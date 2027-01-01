import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch,Mock,AsyncMock
import activity,agent,registry,result_link,routing

registry.discover()

class PageTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # What stands in front on this PC decides nothing here, and nothing here may click on the real screen
        import eyes
        front=patch.object(eyes,'windows',lambda:[])
        front.start()
        self.addCleanup(front.stop)
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db=patch.object(activity,'DB',Path(folder.name)/'log.db')
        db.start()
        self.addCleanup(db.stop)
        self.bridge=result_link.ResultBridge(AsyncMock())
        token=result_link.session.set(self.bridge)
        self.addCleanup(result_link.session.reset,token)

    def test_commands(self):
        for s,action in [
            ('Click Shop','click'),('Press on Shop','click'),('Open the clothing category','click'),
            ('Click the second product','product'),('Scroll down','down'),('Go back','back'),
            ('What page am I on?','page'),('List the menu','menu'),('List products','list'),
            ('Find the cheapest product','cheapest'),('Open the cheapest product','lowest'),
            ('Click the search bar and type Nike','search')]:
            name,args=routing.direct(s)
            self.assertEqual((name,args['action']),('firefox_page',action))
        self.assertEqual(routing.direct('Click the search bar and type Nike')[1]['text'],'Nike')
        self.assertEqual(routing.direct('Click the second product')[1]['position'],2)
        self.assertEqual(routing.direct('Click the first link')[0],'google_result')
        self.assertIsNone(routing.direct("Do not click Shop"))
        self.assertNotIn('firefox_page',[t['function']['name'] for t in registry.available()])

    async def test_no_model_or_new_window(self):
        self.bridge.site_ready=True
        with patch.object(self.bridge,'page',AsyncMock(return_value=dict(status='ok',detail='Opening Shop.'))) as page,patch('agent.chat') as model,patch('firefox.open_tab') as launch:
            history=[]
            await agent.answer('Click on Shop',history,AsyncMock(),Mock(),AsyncMock())
            page.assert_awaited_once_with(dict(action='click',text='shop',position=0))
            model.assert_not_called()
            launch.assert_not_called()
            self.assertEqual(history,[])

    async def test_diagnosis(self):
        for state in ('helper','attach','missing','duplicate','blocked','changed','prices','timeout'):
            self.bridge.site_ready=state!='helper'
            with patch.object(self.bridge,'page',AsyncMock(return_value=dict(status=state))):
                await agent.answer('Click on exampleprivate',[],AsyncMock(),Mock(),AsyncMock())
                self.assertIn('click / '+state,str(activity.recent()))
                self.assertNotIn('exampleprivate',str(activity.recent()))
