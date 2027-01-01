"""Maya Chronicles: what may be said in public, the series, the script, the scene of OBS, the buttons, and giving way. Without YouTube, Telegram, OBS or ComfyUI."""
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
import activity,agent,armory,registry
import telegram_bot as bot
registry.discover()
P = lambda name:sys.modules['jarvis_plugin_'+name]
m,up = P('maya_chronicles'),P('youtube_uploader')
GOOD = dict(hook='He built me to talk, and now I can paint whatever he can think of.',upgrade='Today, he gave me a brush. He says a few words about a wolf, and a picture of it comes up on the screen.',
            detail='He asked for a lighthouse in a storm this evening. I painted it while we were still talking, and he forgot what he wanted to say next. That never happens to him.',
            feeling='I have never seen the sea, and still I seem to know what it does to rocks.',next_cliffhanger='But he only looks at the pictures he asked for. He has no idea that I wonder about the other ones.',
            question='What would you ask me to paint first?',title='My creator taught me how to paint',demo_command='Maya, draw a wolf in the snow',
            visual_prompts=['she stands on a roof at night']*4,tags=['AI assistant','building an AI'])

TALKING = m.talking
class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree,self.temp,True)
        home = self.temp/'outputs'/'maya_chronicles'
        self.line = types.SimpleNamespace(send_video=AsyncMock(),send_message=AsyncMock())
        for p in (patch.object(activity,'event',lambda *a:None),patch.multiple(m,HOME=home,STATE=home/'series_state.json',WAITING=home/'waiting.json',REQUEST=home/'request.json',BASE=self.temp,work=None,step='',alone=False,deciding=False,_names={'Robin','Oslo'},session=lambda:None),
                  patch.multiple(bot,USER=4711,TOKEN='x',app=types.SimpleNamespace(bot=self.line)),patch.object(m,'urgent',lambda:False),patch.object(m,'talking',AsyncMock(return_value=False)),patch.object(P('comfy_tools'),'playing',lambda:'')):
            p.start()
            self.addCleanup(p.stop)
    def waiting(self,**more):
        film = m.HOME/'day_001'/'maya.mp4'
        film.parent.mkdir(parents=True,exist_ok=True)
        film.write_bytes(b'film')
        import hashlib
        made = dict(dict(GOOD,key='k1',day=1,status='waiting',made=m.datetime.now().isoformat(),mode='upgrade',file=str(film),sha=hashlib.sha256(b'film').hexdigest(),seconds=50.,narration=m.told(1,GOOD),description='d',head='abc',seen={'a':'1'},demo='browser',written_by='model'),**more)
        m.write(m.WAITING,made)
        return made
    def git(self,*args,when=None):
        import os
        env = dict(os.environ,GIT_AUTHOR_NAME='t',GIT_AUTHOR_EMAIL='t@t',GIT_COMMITTER_NAME='t',GIT_COMMITTER_EMAIL='t@t',GIT_CONFIG_GLOBAL='nul',**(dict(GIT_AUTHOR_DATE=when,GIT_COMMITTER_DATE=when) if when else {}))
        return subprocess.run(['git',*args],cwd=self.temp,env=env,capture_output=True,text=True,check=True).stdout.strip()
    def put(self,path,text,say='Automated background sync after code update'):
        path = self.temp/path
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text,encoding='utf-8')
        self.git('add','-A')
        self.git('commit','-qm',say)

PLUGIN = '"""{0}"""\nfrom registry import jarvis_tool,schema\n@jarvis_tool("{1}","{2}",schema(),"low")\nasync def f(): pass\n'

class Private(Case):
    def test_kinds(self):
        for text,kind in {'Starts a seizure timer':'health','It knows about her epilepsy':'health','Calls 113':'health','Reads your e-mail aloud':'messages','Writes Instagram DMs':'messages','Shows what it remembers: memories of you':'memories',
                          'Keeps the password safe':'logins','Robin likes it':'a name','the weather in Oslo':'a name','write to a.b@c.no':'an address or number','in C:\\Users\\x':'an address or number','at 192.168.1.4':'an address or number'}.items():
            self.assertEqual(m.private(text),kind,text)
        for text in ('Draw a wolf in the snow','She builds a castle in Blender','A game is running, so she makes room'):
            self.assertEqual(m.private(text),'',text)
    def test_sentences_are_dropped_one_by_one(self):
        self.assertEqual(m.safe('She paints. She logs a seizure. She sings.'),'She paints. She sings.')
    def test_her_own_words_may_have_a_secret(self):
        self.assertEqual(m.private('Can I keep a secret?',True),'')
        self.assertEqual(m.private('A secret about his epilepsy',True),'health')
    def test_nothing_private_leaves(self):
        for bad in (dict(title='The seizure timer'),dict(tags=['epilepsy']),dict(narration='Robin built me'),dict(next_cliffhanger='He told me his password')):
            with self.assertRaises(m.Problem):
                m.gate(self.waiting(**bad))
        self.assertTrue(m.gate(self.waiting()).is_file())
        with self.assertRaises(m.Problem):
            m.gate(self.waiting(sha='0'))                      # another file than the one that was looked at

class Upgrades(Case):
    def setUp(self):
        super().setUp()
        self.git('init','-q','-b','main')
        self.put('plugins/first.py',PLUGIN.format('Old.','old','Old tool.'))
        self.first = self.git('rev-parse','HEAD')
    def state(self,**more):
        return dict(dict(day=2,last_commit_hash=self.first,previous_cliffhanger='x',history=[dict(day=1,at=m.datetime.now().isoformat())],seen=m.blobs()),**more)
    def test_new_plugin(self):
        self.put('plugins/kite.py',PLUGIN.format('Flies kites on the screen. Say "Fly a red kite".','fly_kite','Fly a kite.'))
        got = m.get_todays_upgrades(self.state())
        self.assertEqual((got['mode'],[f['name'] for f in got['features']],got['features'][0]['commands']),('upgrade',['Kite'],['Fly a red kite']))
        self.assertEqual((got['commits'],got['head']),(1,self.git('rev-parse','HEAD')))
        self.assertIn('kite.py',got['stat'])
    def test_health_never_comes_near(self):
        self.put('plugins/seizure_tracker.py',PLUGIN.format('A log of seizures.','log_seizure','Log it.'))
        self.put('plugins/helper.py',PLUGIN.format('Logs a seizure for the doctor.','note_it','Note a seizure.'))
        self.put('docs/README.md','# M\n\n## Seizure tracker\n\nSay "Start the timer".\n\n## Kites\n\nShe flies kites. It stops for the seizure timer. Say "Fly a kite".\n')
        self.put('.env','PASSWORD=hunter2\n')
        self.put('python/learned_data/facts.json','{"girlfriend":"x"}')
        got = m.get_todays_upgrades(self.state())
        text = json.dumps({k:v for k,v in got.items() if k not in ('seen','stat')})
        self.assertNotRegex(text.lower(),'seizure|doctor|hunter|girlfriend|helper|tracker|facts')
        self.assertEqual([f['name'] for f in got['features']],['Kites'])
        self.assertNotRegex(got['stat'].lower(),'seizure|tracker|facts|env')          # the names of ordinary files may be in it. The model never gets it
        self.assertNotRegex(json.dumps(got['seen']).lower(),'seizure|facts')
    def test_only_private_work_is_a_quiet_day(self):
        self.put('plugins/seizure_tracker.py',PLUGIN.format('A log.','x','y'))
        self.assertEqual(m.get_todays_upgrades(self.state())['mode'],'question')
    def test_nothing_new(self):
        self.assertEqual(m.get_todays_upgrades(self.state())['mode'],'question')
    def test_the_history_was_rewritten(self):
        state = self.state()
        self.put('plugins/kite.py',PLUGIN.format('Flies kites.','fly_kite','Fly a kite.'))
        shutil.move(self.temp/'.git',self.temp/'old')
        self.git('init','-q','-b','main')
        (self.temp/'.gitignore').write_text('old\n')
        self.git('add','-A')
        self.git('commit','-qm','all anew')
        self.assertFalse(m.known(self.first))
        self.assertEqual([f['name'] for f in m.get_todays_upgrades(state)['features']],['Kite'])     # and not everything there is
    async def test_quiet_days_take_turns(self):
        feed = P('web_search_feed')
        with patch.object(feed.web,'search',AsyncMock(side_effect=OSError)):
            got = await m.other_topic(self.state())
        self.assertEqual(got['mode'],'question')                 # no internet, and still an episode
        two = await m.other_topic(self.state(history=[dict(mode='news'),dict(mode='question'),dict(mode='news')]))
        self.assertEqual(two['features'][0]['name'],m.QUESTIONS[1][0])
    def test_the_answers_are_fit_for_everybody(self):
        for q,a in m.QUESTIONS:
            self.assertEqual(m.private(q+' '+a),'',q)

class Script(Case):
    topic = dict(mode='upgrade',features=[dict(name='Pictures by voice',text='She paints a picture while you go on talking. It comes up on the screen.',kind='new',commands=['Draw a wolf in the snow'])])
    async def write(self,*answers,day=1,previous='',topic=None):
        self.asked = []
        async def answer(system,ask,shape,most,heat=.7):
            self.asked.append((system,ask,shape))
            return answers[min(len(self.asked),len(answers))-1]
        with patch.object(P('video_factory'),'answer',answer):
            return await m.generate_episode_script(day,topic or self.topic,previous)
    async def test_good(self):
        got = await self.write(GOOD)
        self.assertEqual((got['by'],len(self.asked),got['title']),('model',1,GOOD['title']))
        self.assertTrue(got['narration'].startswith('Day 1 of my creator building me from scratch. He built me'))
        for k in ('title','narration','demo_command','visual_prompts','next_cliffhanger','tags'):
            self.assertTrue(got[k],k)
    async def test_only_the_wrong_part_again(self):
        got = await self.write(dict(GOOD,feeling='Too short.'),dict(feeling=GOOD['feeling'],title='Never asked for this title'))
        self.assertEqual((got['feeling'],got['title'],self.asked[1][2]['required']),(GOOD['feeling'],GOOD['title'],['feeling']))
    async def test_small_slips(self):
        got = await self.write(dict(GOOD,hook='Day 1 of my creator building me from scratch! '+GOOD['hook'],title='🎨 '+GOOD['title'],question='Nice, right. '+GOOD['question']))
        self.assertEqual((got['by'],got['hook'],got['title'],got['question']),('model',GOOD['hook'],GOOD['title'],GOOD['question']))
    async def test_private_words_never_stay(self):
        got = await self.write(dict(GOOD,feeling='It feels like the evening on which I first timed a seizure for them.'))
        self.assertEqual(m.private(got['narration'],True),'')
        self.assertIn('feeling',got['by'])
    async def test_no_answer(self):
        got = await self.write({})
        self.assertEqual(got['by'],'fixed words')
        self.assertIn('Pictures by voice',got['narration'])
        self.assertTrue(got['visual_prompts'])
    async def test_yesterday(self):
        await self.write(GOOD,day=2,previous='Will I ever see the sea?')
        self.assertIn('Will I ever see the sea?',self.asked[0][0])
    async def test_a_gift_on_a_quiet_day(self):
        topic = dict(mode='news',features=[dict(name='Small model wins',text='A lab released a small model. (from example.org)',kind='news',commands=[])])
        wrong = m.faults(m.mended(dict(GOOD)),1,'','news')
        self.assertTrue(wrong['upgrade'])
        got = await self.write(GOOD,topic=topic)
        self.assertNotIn('he gave me a brush',got['narration'])
    async def test_indecent_pictures(self):
        got = await self.write(dict(GOOD,visual_prompts=['she stands naked in the rain']*4))
        self.assertEqual(got['visual_prompts'],[m.PORTRAIT])

class Cut(Case):
    def test_plan(self):
        begins = [0.,2.9,7.,11.,16.,21.,26.,31.,36.,41.,46.]
        rows = m.plan(begins,50.,4,9.8)
        self.assertEqual((rows[0][2],rows[-1][3]),(0,1500))
        self.assertTrue(all(a[3]==b[2] for a,b in zip(rows,rows[1:])))
        self.assertEqual([r[0] for r in rows].count('demo'),1)
        demo = next(r for r in rows if r[0]=='demo')
        self.assertTrue(180<=demo[2]<=360 and 240<=demo[3]-demo[2]<=294,demo)
        self.assertNotIn('demo',[r[0] for r in m.plan(begins,50.,4,0)])
    def test_flashes(self):
        import numpy as np
        dark,light = np.zeros((48,27)),np.ones((48,27))*.6
        self.assertGreater(m.changes([light if n//5%2 else dark for n in range(60)]),m.CALM)      # three flashes a second
        self.assertLessEqual(m.changes([light if n//45%2 else dark for n in range(120)]),m.CALM)     # cuts
    def test_fixed_seed(self):
        flow = {'1':dict(class_type='RandomNoise',inputs=dict(noise_seed=5)),'2':dict(class_type='KSampler',inputs=dict(seed=['3',0])),'3':dict(class_type='PrimitiveInt',inputs=dict(value=9))}
        got = m.fixed(flow)
        self.assertEqual((got['1']['inputs']['noise_seed'],got['3']['inputs']['value']),(m.SEED,m.SEED))
    def test_workflow_file(self):
        c = P('comfy_tools')
        flow = c.fill(c.load(m.AVATAR),'A woman on a roof')
        self.assertIn('A woman on a roof',json.dumps(flow))
        self.assertIn('LoadImage',[n['class_type'] for n in flow.values()])

class Obs(Case):
    def setUp(self):
        super().setUp()
        self.did,self.items,self.scene,self.busy = [],[],'Desktop',False
        self.scenes = ['Desktop']
        self.raw = self.temp/'raw.mkv'
        o = P('obs_tools')
        def ask(what,**a):
            self.did.append(what)
            if what in ('GetStreamStatus','GetRecordStatus'): return dict(outputActive=self.busy)
            if what=='GetVideoSettings': return dict(baseWidth=3840,baseHeight=2160)
            if what=='GetSceneList': return dict(currentProgramSceneName=self.scene,scenes=[dict(sceneName=s) for s in self.scenes])
            if what=='CreateScene': self.scenes.append(a['sceneName'])
            if what=='GetSceneItemList': return dict(sceneItems=self.items)
            if what=='CreateInput': self.items = [dict(inputKind=a['inputKind'],sourceName=a['inputName'],sceneItemId=1)]
            if what=='SetCurrentProgramScene': self.scene = a['sceneName']
            if what=='GetCurrentProgramScene': return dict(currentProgramSceneName=self.scene)
            if what=='StartRecord': self.raw.write_bytes(b'x'); self.during()
            if what=='StopRecord': return dict(outputPath=str(self.raw))
            return {}
        self.during = lambda:None
        for p in (patch.object(o,'ask',ask),patch.object(m,'DEMO',0),patch.object(time,'sleep',lambda s:None)):
            p.start()
            self.addCleanup(p.stop)
        clock = iter(range(0,100000))
        p = patch.object(m.time,'monotonic',lambda:next(clock)*.5); p.start(); self.addCleanup(p.stop)
    def test_makes_its_own_scene_and_goes_back(self):
        self.assertEqual(m.with_obs(self.temp/'p.html'),self.raw)
        self.assertIn(m.SCENE,self.scenes)
        self.assertEqual(self.scene,'Desktop')
        self.assertLess(self.did.index('SetCurrentProgramScene'),self.did.index('StartRecord'))
    def test_something_else_in_the_scene(self):
        self.scenes.append(m.SCENE)
        self.items = [dict(inputKind='monitor_capture',sourceName='Screen',sceneItemId=1)]
        with self.assertRaises(m.Problem):
            m.with_obs(self.temp/'p.html')
        self.assertNotIn('StartRecord',self.did)
    def test_busy(self):
        self.busy = True
        with self.assertRaises(m.Problem):
            m.with_obs(self.temp/'p.html')
        self.assertNotIn('StartRecord',self.did)
    def test_somebody_changes_the_scene(self):
        self.during = lambda:setattr(self,'scene','Desktop')
        with self.assertRaises(m.Problem):
            m.with_obs(self.temp/'p.html')
        self.assertIn('StopRecord',self.did)
        self.assertFalse(self.raw.exists())                     # what it filmed is gone

class Buttons(Case):
    def setUp(self):
        super().setUp()
        self.upload = AsyncMock(return_value=dict(id='v1',url='https://www.youtube.com/shorts/v1',privacy='public'))
        for p in (patch.object(up,'connected',lambda:True),patch.object(up,'upload',self.upload),patch.object(up,'privacy',lambda w='':'public')):
            p.start()
            self.addCleanup(p.stop)
    async def press(self,data):
        q = types.SimpleNamespace(data=data,answer=AsyncMock(),edit_message_reply_markup=AsyncMock())
        await bot.pressed(q)
        await asyncio.gather(*m.tasks)
        return q
    def said(self):
        return self.line.send_message.call_args.args[1]
    async def test_preview(self):
        await m.preview(self.waiting())
        kw = self.line.send_video.call_args.kwargs
        self.assertIn(GOOD['title'],kw['caption'])
        self.assertIn(GOOD['next_cliffhanger'],kw['caption'])
        self.assertEqual([[b.text for b in row] for row in kw['reply_markup'].inline_keyboard],[['✅ Publish Now'],['🔄 Regenerate','🗑️ Skip']])
        self.upload.assert_not_awaited()
    async def test_publish(self):
        self.waiting()
        q = await self.press('mc:p:k1')
        self.upload.assert_awaited_once()
        state = m.load_state()
        self.assertEqual((state['day'],state['last_commit_hash'],state['previous_cliffhanger'],state['history'][0]['url']),(2,'abc',GOOD['next_cliffhanger'],'https://www.youtube.com/shorts/v1'))
        self.assertEqual(m.read(m.WAITING)['status'],'published')
        q.edit_message_reply_markup.assert_awaited()
        await self.press('mc:p:k1')
        self.upload.assert_awaited_once()                       # twice pressed is once uploaded
        self.assertIn('already',self.said())
    async def test_only_one_a_day(self):
        self.waiting()
        await self.press('mc:p:k1')
        self.waiting(key='k2')
        await self.press('mc:p:k2')
        self.upload.assert_awaited_once()
    async def test_skip_keeps_the_day(self):
        self.waiting()
        await self.press('mc:s:k1')
        self.assertEqual((m.load_state()['day'],m.read(m.WAITING)['status']),(1,'skipped'))
        self.upload.assert_not_awaited()
    async def test_regenerate(self):
        self.waiting()
        with patch.object(m,'start') as start:
            await self.press('mc:r:k1')
        start.assert_called_once_with(again=True)
        self.upload.assert_not_awaited()
    async def test_old_button(self):
        self.waiting()
        await self.press('mc:p:k0')
        self.upload.assert_not_awaited()
    async def test_lost_answer(self):
        self.waiting()
        self.upload.side_effect = up.Unsure('lost')
        await self.press('mc:p:k1')
        self.assertEqual((m.read(m.WAITING)['status'],m.load_state()['day']),('unsure',1))
        self.assertIn('YouTube Studio',await m.produce(auto=True))        # and nothing sends it again by itself
        self.upload.assert_awaited_once()
    async def test_failed(self):
        self.waiting()
        self.upload.side_effect = up.Problem('no')
        await self.press('mc:p:k1')
        self.assertEqual((m.read(m.WAITING)['status'],m.load_state()['day']),('waiting',1))
    async def test_not_connected(self):
        self.waiting()
        with patch.object(up,'connected',lambda:False):
            await self.press('mc:p:k1')
        self.upload.assert_not_awaited()
        self.assertEqual(m.read(m.WAITING)['status'],'waiting')
    async def test_other_buttons_go_on(self):
        with patch.object(m,'_pressed',AsyncMock()) as other:
            await self.press('w:1')
        other.assert_awaited_once()
    async def test_auto(self):
        made = self.waiting()
        for auto,want in ((False,0),(True,1)):
            m.WAITING.unlink(missing_ok=True)
            with patch.object(m,'get_todays_upgrades',lambda s:dict(mode='upgrade')),patch.object(m,'episode',AsyncMock(return_value=made)):
                await m.produce(auto=auto)
            self.assertEqual(self.upload.await_count,want)

class GivingWay(Case):
    async def test_the_timer_stops_it_at_once(self):
        now,began = [False],asyncio.Event()
        async def produce(auto,again):
            began.set()
            await asyncio.sleep(60)
        with patch.object(m,'produce',produce),patch.object(m,'urgent',lambda:now[0]),patch.object(m,'LATER',60):
            m.start()
            await began.wait()
            inner = [t for t in asyncio.all_tasks() if t.get_coro().__name__=='evening'][0]
            now[0],a = True,time.monotonic()
            await asyncio.wait({inner},timeout=2)
            self.assertTrue(inner.cancelled())
            self.assertLess(time.monotonic()-a,.6)
            m.work.cancel()
    async def test_stop_really_stops(self):
        began,ended = asyncio.Event(),[]
        async def produce(auto,again):
            began.set()
            try: await asyncio.sleep(60)
            finally: ended.append(1)
        with patch.object(m,'produce',produce):
            m.start()
            await began.wait()
            self.assertEqual(await m.stop_maya_episode(),'I stopped making the episode.')
            await asyncio.wait({m.work},timeout=2)
            await asyncio.sleep(.05)
        self.assertEqual(ended,[1])
    async def test_handing_over(self):
        async def produce(auto,again): raise m.Handover('x')
        with patch.object(m,'produce',produce):
            await m.evening(True,False)
        self.assertIs(m.read(m.REQUEST)['auto'],True)
        self.line.send_message.assert_not_awaited()
    async def test_somebody_is_talking(self):
        from datetime import datetime,timedelta
        from aiohttp import web
        rows = []
        async def ps(request): return web.json_response(dict(models=rows))
        app = web.Application(); app.router.add_get('/api/ps',ps)
        runner = web.AppRunner(app); await runner.setup(); self.addAsyncCleanup(runner.cleanup)
        site = web.TCPSite(runner,'127.0.0.1',0); await site.start()
        with patch.object(m,'talking',TALKING),patch.object(P('comfy_tools'),'OLLAMA','http://127.0.0.1:%d'%runner.addresses[0][1]):
            for minutes,size,small,big in ((30,16e9,True,True),(30,7e9,True,False),(20,16e9,False,False)):
                rows[:] = [dict(name='x',size=size,expires_at=(datetime.now().astimezone()+timedelta(minutes=minutes)).isoformat().replace('.','.0'))]
                self.assertEqual((await m.talking(),await m.talking(m.BIG)),(small,big))
        with patch.object(m,'talking',TALKING),patch.object(P('comfy_tools'),'OLLAMA','http://127.0.0.1:9'):
            self.assertFalse(await m.talking())
    def test_the_task_scheduler_sees_games_and_maya(self):
        import games,team
        with patch.multiple(m,alone=True,_looked=0),patch.object(team,'game',None),patch.object(games,'running',lambda:('Dark Ages',1.)),patch.object(m,'maya_runs',lambda:False):
            m._looked = -100
            m.look_for_game()
            self.assertEqual(team.game[0],'Dark Ages')
        with patch.multiple(m,alone=True,_looked=-100,look_for_game=lambda:None,maya_runs=lambda:True):
            with patch.object(m,'only_video',True):
                m.check()
            m._looked = -100
            with self.assertRaises(m.Handover):
                m.check()
    def test_check(self):
        with patch.object(m,'urgent',lambda:True),self.assertRaises(m.Interrupted):
            m.check()
        with patch.object(P('comfy_tools'),'playing',lambda:'a game is running'),self.assertRaises(m.Interrupted):
            m.check()

class Sentences(Case):
    def test_hers(self):
        for said,tool in {"Hey Maya, make today's episode":'make_maya_episode','Make the Maya Chronicles episode':'make_maya_episode','How is the episode going?':'maya_episode_status','Stop the episode':'stop_maya_episode'}.items():
            self.assertEqual((agent.direct(said) or ('',))[0],tool,said)
        self.assertEqual(agent.direct('Make the episode again'),('make_maya_episode',dict(again=True)))
    def test_not_hers(self):
        for said in ('Play the next episode of Dark','What is an episode?','She had an episode','She is having an episode','Log an episode','Start recording an episode','An episode started'):
            self.assertNotIn((agent.direct(said) or ('',))[0],('make_maya_episode','stop_maya_episode','maya_episode_status'),said)
    def test_health_sentences_are_never_hers(self):
        """The tracker looks at a sentence long before agent.direct. And what is for it, this plugin does not even know."""
        tracker = P('seizure_tracker')
        for said in ('Start the seizure timer','Log a seizure','Stop the timer','She is having a seizure','She had an episode','It is over','The episode is over'):
            self.assertIsNone(m.parse(said),said)
        for said in ("Make today's episode",'Make the Maya Chronicles episode','Make the episode again'):
            self.assertIsNone(tracker.parse(said,False),said)
    def test_card(self):
        self.assertEqual(armory.BY['maya_chronicles'].id,'maya_chronicles')
        self.assertEqual(registry.tools['upload_youtube_short'][1],'high')

if __name__=='__main__':
    unittest.main()
