"""Game detection, play time, automatic gaming mode and the Gaming chatbot."""
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,games,main,registry,reminders,routing,team
import test_team
from test_team import ask,use

registry.discover()
ETS='Euro Truck Simulator 2'

class Gaming(unittest.IsolatedAsyncioTestCase):
    run_team=test_team.Team.run_team
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db=patch.object(activity,'DB',Path(folder.name)/'log.db')
        db.start()
        self.addCleanup(db.stop)
        self.addCleanup(setattr,team,'gaming',False)
        self.addCleanup(setattr,team,'game',None)
        self.addCleanup(registry.auto.clear)

    def test_phrases(self):
        for s,game in {'Start Euro Truck Simulator 2':ETS,'Hey Maya, play ETS 2':ETS,'launch euro truck':ETS,'play ets two':ETS,'open American Truck Simulator':'American Truck Simulator',
                       'start ATS':'American Truck Simulator','Play World of Warcraft':'World of Warcraft','start wow':'World of Warcraft','start Live for Speed':'Live for Speed'}.items():
            self.assertEqual(routing.direct(s),('play_game',{'game':game}),s)
        for s,what in {'What game am I playing?':'now','What game is this?':'now','what am I playing right now':'now','How long have I been playing?':'now','how long have I played today':'today','How much did I play this week?':'week'}.items():
            self.assertEqual(routing.direct(s),('game_status',{'what':what}),s)
        self.assertEqual(routing.direct('open Notepad')[0],'application')
        self.assertEqual(routing.direct('Gaming mode')[0],'gaming_mode')
        self.assertNotEqual((routing.direct('play music') or ('',))[0],'play_game')
        self.assertEqual(team.addressed('ask Gaming how to park a trailer'),('gaming','how to park a trailer'))
        self.assertEqual(team.addressed('Gaming, what is the best starter truck?'),('gaming','what is the best starter truck?'))
        self.assertIsNone(team.addressed('Gaming mode'))

    async def test_nothing_opens_over_the_game(self):
        web = sys.modules['jarvis_plugin_web_search']
        for playing,window_on,hidden in (((ETS,1),'1',True),(None,'1',False),(None,'0',True)):
            launch = AsyncMock()
            driver = types.SimpleNamespace(async_playwright=lambda:Mock(start=AsyncMock(return_value=Mock(firefox=Mock(launch=launch),stop=AsyncMock()))))
            launch.return_value = Mock(new_page=AsyncMock(return_value=Mock()),is_connected=Mock(return_value=False),close=AsyncMock())
            with patch.object(web,'env',lambda k,d='':window_on),patch.object(team,'game',playing),patch.dict(sys.modules,{'playwright.async_api':driver}),patch.multiple(web,driver=None,browser=None,page=None):
                await web.current()
            launch.assert_awaited_once_with(headless=hidden)
            with patch.object(team,'game',playing),patch('reminders.os',Mock(environ=dict(SystemRoot='C:'),path=__import__('os').path)) as system,patch('reminders.threading.Thread') as ring,patch('reminders.subprocess.Popen') as window,patch('reminders.subprocess.CREATE_NO_WINDOW',0,create=True):
                system.name = 'nt'
                reminders.notify('Tea')
            ring.assert_called_once()                       # the sound stays
            self.assertEqual(window.called,not playing)

    def test_misheard_names(self):
        for s in ('start ETS2.','Start E-T-S 2','start E.T.S. two','start ATS 2','Play Etsy 2','start eats two','launch Euro Truck Simulator Two','start Euro Truck Stimulator 2','play your truck simulator 2','start the game ETS 2'):
            self.assertEqual(routing.direct(s),('play_game',{'game':ETS}),s)
        self.assertEqual(routing.direct('start American track simulator')[1]['game'],'American Truck Simulator')
        self.assertEqual(routing.direct('play World of Warcrafts')[1]['game'],'World of Warcraft')
        self.assertEqual(routing.direct('start life for speed')[1]['game'],'Live for Speed')
        self.assertEqual(routing.direct('start my game')[0],'which_game')
        for s in ('play some music','start the timer','start it','play the next song','start calculator','run performance agent','start a new project','open Etsy'):
            self.assertNotEqual((routing.direct(s) or ('',))[0],'play_game',s)

    def test_detection(self):
        def p(name,start):return types.SimpleNamespace(info=dict(name=name,create_time=start))
        with patch('games.psutil.process_iter',return_value=[p('explorer.exe',1),p(None,2),p('eurotrucks2.exe',50),p('MyGame.exe',70)]):
            self.assertEqual(games.running(),(ETS,50))
            with patch.object(games,'env',lambda k,d='':'mygame.exe:My Game;bad;../x.exe:No'):
                self.assertEqual(games.running(),('My Game',70))
                self.assertNotIn('../x.exe',games.table())
        with patch('games.psutil.process_iter',return_value=[p('firefox.exe',1)]):
            self.assertIsNone(games.running())

    def test_play_time(self):
        now=time.time()
        games.save(ETS,now-7200,now-3600)
        games.save(ETS,now-7200,now-1800)   # same run, longer
        games.save(ETS,now-30,now)          # too short to count
        self.assertAlmostEqual(games.total(None,now-86400),5400,delta=2)
        self.assertAlmostEqual(games.total(ETS,now-3600),1800,delta=2)
        self.assertEqual([games.length(s) for s in (60,3600,5400,0,7260)],['1 minute','1 hour','1 hour and 30 minutes','0 minutes','2 hours and 1 minute'])

    async def test_automatic_mode(self):
        s=main.Session(Mock(closed=False,send_json=AsyncMock()))
        self.addCleanup(s.voice.close)
        with patch.object(sys.modules['jarvis_plugin_gaming_mode'],'unload',AsyncMock()) as unload:
            start=time.time()-600
            await s.watch_game((ETS,start))
            await s.watch_game((ETS,start))
            unload.assert_awaited_once()
            self.assertTrue(team.gaming)
            await s.watch_game(None)
            self.assertFalse(team.gaming)
            self.assertIsNone(team.game)
            self.assertAlmostEqual(games.total(None,0),600,delta=5)
            # Switched on by hand: stays on when the game closes
            team.gaming=True
            await s.watch_game((ETS,start))
            await s.watch_game(None)
            self.assertTrue(team.gaming)
            # Automatic part switched off
            team.gaming=False
            await s.receive('autoGaming',False)
            await s.watch_game((ETS,start))
            self.assertFalse(team.gaming)
            unload.assert_awaited_once()

    async def test_start_game(self):
        plugin=sys.modules['jarvis_plugin_gaming']
        with patch.object(plugin.os,'startfile',create=True) as start:
            self.assertIn('Starting',await self.run_team('Start ETS 2',[]))
            start.assert_called_once_with('steam://rungameid/227300')
            self.approve.assert_not_awaited()
            self.assertIn('not installed',await self.run_team('Start Live for Speed',[]))
            start.reset_mock()
            with patch.object(plugin.Path,'is_file',return_value=True):
                self.assertIn('Starting',await self.run_team('Start Live for Speed',[]))
            start.assert_called_once_with('C:/LFS/LFS.exe',cwd=str(plugin.Path('C:/LFS')))
        self.assertNotIn('play_game',team.tools_for(team.BOTS['gaming']))
        self.assertNotIn('macro',team.BOTS['gaming'].tools)

    async def test_direct_answer_is_checked(self):
        team.game=(ETS,time.time())
        registry.auto.add('web_search')
        async def found(query):return 'Press T to attach the trailer. Speed limit 90 km/h.'
        original=registry.tools['web_search']
        with patch.dict(registry.tools,web_search=(original[0],original[1],found)):
            said=await self.run_team('Gaming, what is the speed limit?',[('gaming','It is 130.'),('gaming',use('web_search',query=ETS+' speed limit')),('gaming','It is 90 km/h, Sir.')])
        self.assertEqual(said,'It is 90 km/h, Sir.')
        self.assertIn('Running now: '+ETS,self.payloads[0]['messages'][0]['content'])
        self.assertEqual(self.payloads[0]['messages'][-1]['content'],'what is the speed limit')
        self.assertIn('130',self.payloads[1]['messages'][-1]['content'])
        await self.run_team('Help me park the truck',[('jarvis',ask('gaming','Parking in ETS2')),('gaming','Slowly.'),('jarvis','Slowly, Sir.')])

if __name__=='__main__':
    unittest.main()
