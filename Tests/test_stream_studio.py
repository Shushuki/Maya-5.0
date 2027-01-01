"""Maya 5.0: the scene collection, the pages behind the scenes, the subtitles that viewers may read, and the sentences for them."""
import asyncio
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
import conftest
import registry
registry.discover()
import agent
import stage
import window
HERE = Path(__file__).resolve().parent.parent/'OBS'
studio = sys.modules['jarvis_plugin_stream_studio']

class Collection(unittest.TestCase):
    def setUp(self): self.c = json.loads((HERE/'Maya 5.0.json').read_text('utf-8')); self.by = {s['name']:s for s in self.c['sources']}
    def test_the_twelve_scenes(self):
        self.assertEqual([s['name'] for s in self.c['scene_order']],['Starting Soon','Just Chatting','Maya Solo','Robin and Maya','Gameplay','Watching Content','Community Games','Be Right Back','Intermission','Technical Difficulties','Ending Soon','Privacy'])
        ids = {s['uuid']:s['name'] for s in self.c['sources']};self.assertEqual(len(ids),len(self.c['sources']))
        for s in self.c['sources']:
            for i in s['settings'].get('items',[]): self.assertEqual(ids[i['source_uuid']],i['name'])
    def test_nothing_shows_the_desktop(self):
        self.assertFalse([s for s in self.c['sources'] if s['id'] in ('monitor_capture','window_capture','dshow_input')])
    def test_privacy_needs_nothing(self):
        self.assertEqual([i['name'] for i in self.by['Privacy']['settings']['items']],['Picture privacy']);self.assertEqual(self.by['Privacy']['private_settings']['transition'],'Cut')
        self.assertTrue(any('127.0.0.1' in s['settings'].get('url','') for s in self.c['sources']))
        for n in ('Privacy','Technical Difficulties','Be Right Back'): self.assertNotIn('127.0.0.1',str([self.by[i['name']]['settings'] for i in self.by[n]['settings']['items']]))
    def test_the_files_are_there(self):
        for s in self.c['sources']:
            for k in ('file','local_file'):
                if k in s['settings']: self.assertTrue((HERE/'pages'/Path(s['settings'][k]).name).is_file(),s['name'])
        for f in (HERE/'pages').glob('*.html'): t = f.read_text('utf-8');self.assertNotIn('http',t);self.assertNotIn('{TITLE}',t)
    def test_no_account_in_it(self):
        self.assertNotRegex((HERE/'Maya 5.0.json').read_text('utf-8').lower(),r'password|token|stream_?key|"key"')
class Words(unittest.TestCase):
    def test_scenes(self):
        for s,k in (('put up the BRB screen','brb'),('Maya, show the starting soon screen','starting'),('switch to gameplay','gameplay'),('show the countdown','starting'),('switch to the just chatting scene please','chatting'),('go to the technical difficulties screen','technical'),('show the ending screen','ending')):
            self.assertEqual(agent.direct(s),('stream_scene',dict(scene=k)),s)
        for s,k in (('be right back screen','brb'),('show just chatting','chatting'),('the ending soon screen','ending'),('technical difficulties screen','technical'),('show the maya solo scene','solo'),('switch to the robin and maya scene','together'),('put up the watching content scene','watching'),('show the community games screen','community'),('go to the intermission screen','intermission')):
            self.assertEqual(agent.direct(s),('stream_scene',dict(scene=k)),s)
        self.assertEqual(agent.direct('save that replay'),('obs_save_replay',{}))
        for s in ('save that','save this for later','show the chat','what is on my screen','show me the ending'):
            self.assertNotIn((agent.direct(s) or ('',))[0],('stream_scene','obs_save_replay'),s)
    def test_each_finds_its_own(self):
        names = [s['name'] for s in json.loads((HERE/'Maya 5.0.json').read_text('utf-8'))['scene_order']]
        for k,(ours,_) in studio.SCENES.items(): self.assertEqual(studio.pick(k,names),ours); self.assertNotEqual(studio.pick(k,[n for n in names if n!=ours]),'Privacy')
        self.assertIsNone(studio.pick('gameplay',['Community Games','Privacy'])); self.assertEqual(studio.pick('gameplay',['Community Games','My game']),'My game'); self.assertEqual(studio.pick('gameplay',['Game']),'Game')
    def test_picture(self):
        for s,w,o in (('turn subtitles off','subtitles',False),('turn on the subtitles on stream','subtitles',True),('hide yourself on the stream','lines',False),('show yourself in obs','lines',True)): self.assertEqual(studio.parse(s),('stream_picture',dict(what=w,on=o)),s)
    def test_not_meant(self):
        for s in ('show me the game','what is a starting screen','go to the end of the story','the game is on a break',"don't turn the subtitles off",'hide yourself','switch to gameplay videos on youtube','end the stream','start the stream'): self.assertIsNone(studio.parse(s),s)
    def test_own_names(self):
        self.assertEqual(studio.pick('brb',['Main','Pause screen']),'Pause screen');self.assertEqual(studio.pick('ending',['Weekend','Ending Soon']),'Ending Soon');self.assertIsNone(studio.pick('gameplay',['Main']))
class Subtitles(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ws = AsyncMock();self.enterContext(patch.multiple(window,watchers={self.ws},_loop=asyncio.get_running_loop(),overlay=dict(subs=True,lines=True)));self.enterContext(patch.multiple(stage,private=False,_silent=0.))
    async def got(self,text,secret=False,public=True):
        self.ws.send_json.reset_mock();window._sentence(True,text,secret,public,False)
        for _ in range(100):
            await asyncio.sleep(.01)
            if self.ws.send_json.await_count: break
        return [c.args[0]['data'].get('text') for c in self.ws.send_json.await_args_list if c.args[0]['kind']=='subtitle'][-1]
    async def test_only_what_viewers_hear(self):
        self.assertEqual(await self.got('Pigeons run this town.'),'Pigeons run this town.')
        self.assertIsNone(await self.got('CANARY-771 is your code.',secret=True,public=False));self.assertIsNone(await self.got('CANARY-771',public=False));self.assertIsNone(await self.got('Your doctor called about the hospital appointment.'))
    async def test_privacy_and_off(self):
        with patch.object(stage,'private',True): self.assertIsNone(await self.got('Pigeons run this town.'))
        await window.show_overlay(subs=False);self.assertIsNone(await self.got('Pigeons run this town.'));self.assertFalse(window.subtitles())
    async def test_the_open_question(self):
        import conversation,practice
        rounds = types.SimpleNamespace(board=lambda turns:dict(title='Vote: type 1 or 2',text=self.q,count='1 : 0')); self.q = 'A spoon or a fork'
        with patch.object(conversation,'rounds',rounds):
            self.assertEqual(window.board()['text'],self.q)
            with patch.object(stage,'private',True): self.assertIsNone(window.board())
            with patch.object(stage,'hushed',lambda:True): self.assertIsNone(window.board())
            with patch.object(practice,'now',object()): self.assertIsNone(window.board())
            self.q = 'Your doctor called about the hospital appointment'; self.assertIsNone(window.board()); self.q = 'A spoon or a fork'
            await window._show_board(); await window._show_board(); rows = [c.args[0] for c in self.ws.send_json.await_args_list if c.args[0]['kind']=='board']; self.assertEqual(len(rows),1); self.assertEqual(rows[0]['data']['text'],self.q)
            with patch.object(stage,'private',True): await window._show_board()
            self.assertEqual(self.ws.send_json.await_args.args[0],dict(kind='board',data=dict(on=False)))
            await window.show_overlay(board=False); self.assertIsNone(window.board()); self.assertFalse(window.sample())
        window.overlay['board'] = True
    async def test_cards(self):
        import practice
        from twitch_chat import Event as E
        async def shown(e,**k):
            self.ws.send_json.reset_mock();sent = window.card(e,**k)
            for _ in range(100):
                await asyncio.sleep(.01)
                if self.ws.send_json.await_count or not sent: break
            rows = [c.args[0]['data'] for c in self.ws.send_json.await_args_list if c.args[0]['kind']=='card'];self.assertEqual(sent,bool(rows));return rows[0]['name']+' '+rows[0]['text'] if rows else ''
        for e,want in ((E('raid','Newt',amount=14),'Newt brings 14 people'),(E('sub','Moth'),'Moth subscribed'),(E('gift','Bo',amount=5),'Bo gives 5 subs'),(E('gift','Bo',amount=1),'Bo gives a sub'),(E('bits','Bo',amount=100),'Bo cheers 100 bits'),(E('chat','Bo','hi'),'')): self.assertEqual(await shown(e),want)
        with patch.object(stage,'bad',lambda t:'x' if 'rude' in t.lower() else ''): self.assertEqual(await shown(E('sub','Rude_name')),'Someone subscribed')
        with patch.object(stage,'private',True): self.assertEqual(await shown(E('sub','Moth')),'')
        with patch.object(practice,'now',object()): self.assertEqual(await shown(E('sub','Moth')),'');self.assertEqual(await shown(E('raid','Test viewer',amount=12),test=True),'Test viewer brings 12 people')
        await window.show_overlay(cards=False);self.assertEqual(await shown(E('sub','Moth')),'')
    async def test_no_second_subtitle(self):
        rows = []
        class Suite:
            def set_obs_overlay_state(self,names,texts,client): rows.append(names)
        with patch.object(stage,'find',lambda n:Suite() if n=='stream_suite' else sys.modules.get('jarvis_plugin_'+n)):
            stage.show('Mia: hi','Hello.');window.watchers.clear();stage.show('Mia: hi','Hello.')
        self.assertNotIn('maya_subtitle_text',rows[0]);self.assertIn('maya_subtitle_text',rows[1])
if __name__=='__main__': unittest.main()
