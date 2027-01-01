"""OBS and webcam recordings. OBS, the camera and the video file are stand-ins, one test makes a real file."""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import numpy as np
import activity,agent,eyes,main,recorder,registry,routing,team,tiktok
import obs_setup
import test_webcam_vision
import webcam_vision as webcam

registry.discover()
obs = sys.modules['jarvis_plugin_obs_tools']

class RequestError(Exception):
    def __init__(self,code):
        super().__init__(f'request failed with code {code}')
        self.code = code

class Studio:
    """OBS with its WebSocket server."""
    def __init__(self):
        self.up,self.buffer_ready,self.wrong = True,True,False
        self.live = self.recording = self.paused = self.buffer = False
        self.scene,self.scenes = 'Starting Soon',['Ending','Just Chatting','Gaming - Main','Starting Soon']     # the lowest first, as OBS does
        self.muted = {'Mic/Aux':False,'Desktop Audio':False,'Spotify':False,'Discord':True}
        self.special = dict(desktop1='Desktop Audio',desktop2=None,mic1='Mic/Aux',mic2=None)
        self.asked,self.made = [],[]
    def client(self,**kw):
        self.made.append(kw)
        if not self.up:
            raise ConnectionRefusedError('refused')
        if self.wrong:
            raise RuntimeError('failed to identify client with the server, please check connection settings')
        return types.SimpleNamespace(send=self.send,disconnect=Mock())
    def send(self,what,data=None,raw=False):
        if not self.up:
            raise BrokenPipeError('gone')
        assert raw
        if not what.startswith('Get'):
            self.asked.append((what,data))
        data = data or {}
        name = data.get('inputName')
        if name and name not in self.muted:
            raise RequestError(600)
        if 'ReplayBuffer' in what and not self.buffer_ready:
            raise RequestError(604)
        if what in ('StartStream','StopStream'): self.live = what=='StartStream'
        if what in ('StartRecord','StopRecord'): self.recording,self.paused = what=='StartRecord',False
        if what in ('PauseRecord','ResumeRecord'): self.paused = what=='PauseRecord'
        if what in ('StartReplayBuffer','StopReplayBuffer'): self.buffer = what=='StartReplayBuffer'
        if what=='SetCurrentProgramScene': self.scene = data['sceneName']
        if what=='SetInputMute': self.muted[name] = data['inputMuted']
        return dict(GetStreamStatus=dict(outputActive=self.live),GetRecordStatus=dict(outputActive=self.recording,outputPaused=self.paused),GetReplayBufferStatus=dict(outputActive=self.buffer),
            GetSceneList=dict(currentProgramSceneName=self.scene,scenes=[dict(sceneName=s,sceneIndex=i) for i,s in enumerate(self.scenes)]),GetInputList=dict(inputs=[dict(inputName=n) for n in [*self.muted,'Webcam']]),
            GetSpecialInputs=self.special,GetInputMute=dict(inputMuted=self.muted.get(name)),StopRecord=dict(outputPath='C:/Videos/2026-12-23 21-10-00.mkv')).get(what)

class Own(test_webcam_vision.Open):
    """The set-up of the webcam tests without its tests."""
for _n in [n for n in dir(test_webcam_vision.Open) if n.startswith('test_')]:
    setattr(Own,_n,None)

class Again(unittest.TestCase):
    def test_only_her_own_picture_is_loaded_again(self):
        page,done = f'http://127.0.0.1:{obs.config.PORT}/?view=obs&y=.4',[]
        urls = {'Maya':page,'Alerts':'https://example.com/?view=obs','Her window':f'http://127.0.0.1:{obs.config.PORT}/','Motion':None}
        def ask(what,**d):
            if what=='GetInputList':
                self.assertEqual(d,dict(inputKind='browser_source')); return dict(inputs=[dict(inputName=n) for n in urls])
            if what=='GetInputSettings': return dict(inputSettings=dict(url=urls[d['inputName']]))
            done.append((what,d))
        with patch.object(obs,'ask',ask): obs.draw_again()
        self.assertEqual(done,[('PressInputPropertiesButton',dict(inputName='Maya',propertyName='refreshnocache'))])
    def test_once_and_a_fault_does_not_hide_obs(self):
        with patch.multiple(obs,_drawn=False,status=dict(on=False),_seen_live=False,_seen_recording=False,_screen=None,emit=None,look=lambda:dict(on=True)),patch.object(obs,'draw_again',Mock(side_effect=RuntimeError)) as again:
            self.assertTrue(asyncio.run(obs.refresh())['on']); self.assertTrue(asyncio.run(obs.refresh())['on'])
        self.assertEqual(again.call_count,1)

class Obs(Own):
    def setUp(self):
        super().setUp()
        self.studio,self.badges = Studio(),[]
        async def emit(kind,data): self.badges.append(data)
        for p in (patch.dict(sys.modules,obsws_python=types.SimpleNamespace(ReqClient=self.studio.client)),patch.object(obs,'find_spec',lambda n:True),patch.multiple(obs,status=dict(on=False),emit=emit,scenes=[],inputs=[],_client=None),
                  patch.object(tiktok,'current',None),patch.dict('os.environ',OBS_PASSWORD='secret',OBS_HOST='',OBS_PORT='')):
            p.start();self.addCleanup(p.stop)

    async def test_recording(self):
        self.assertEqual(await self.say('Maya, start OBS recording'),'OBS is recording.')
        self.assertTrue(self.badges[-1]['recording'])
        self.assertIn('already',await self.say('start recording in OBS'))
        self.assertEqual(await self.say('pause the recording'),'Recording paused.')
        self.assertTrue(self.badges[-1]['paused'])
        self.assertEqual(await self.say('resume recording'),'Recording goes on.')
        self.assertEqual(await self.say('stop OBS recording'),'OBS stopped recording. The file is 2026-12-23 21-10-00.mkv.')
        self.assertEqual([a for a,_ in self.studio.asked],['StartRecord','PauseRecord','ResumeRecord','StopRecord'])
        self.assertEqual(self.studio.made,[dict(host='127.0.0.1',port=4455,password='secret',timeout=3)])      # one line, used again

    async def test_going_live_asks_first(self):
        for start,ask,done in (('Maya, go live','Shall I go live now, with the scene Starting Soon?','You are going live.'),('stop the stream','You are live. Shall I end the stream?','The stream has ended.')):
            before = self.studio.live
            self.assertEqual(await self.say(start),ask)
            self.assertEqual(self.studio.live,before)
            await self.say('no')
            self.assertEqual(self.studio.live,before)
            await self.say(start)
            self.assertEqual(await self.say('yes'),done)
            self.assertEqual((self.studio.live,self.badges[-1]['live']),(not before,not before))
        self.assertIn('not live',await self.say('stop streaming'))
        self.studio.muted['Mic/Aux'] = True
        self.assertIn('Your microphone is muted. Shall I go live',await self.say('go live'))
        self.assertTrue(main.Session.CLICK.search('Shall I go live now?') and main.Session.CLICK.search('Shall I end the stream?'))      # a thumb is not enough
        self.assertEqual([n for n in ('obs_start_stream','obs_stop_stream') if n not in team.HIDDEN],[])

    async def test_scenes(self):
        for said,want in (('switch OBS to Gaming','Gaming - Main'),('switch OBS to just chatting','Just Chatting'),('switch to the starting soon scene','Starting Soon'),('change the scene to just chatin','Just Chatting'),('switch OBS to game in main','Gaming - Main')):
            self.assertEqual(await self.say(said),f'OBS shows {want}.',said)
            self.assertEqual((self.studio.scene,self.badges[-1]['scene']),(want,want))
        self.assertIn('I see no scene like bananas. You have Starting Soon, Gaming - Main, Just Chatting and Ending.',await self.say('switch OBS to bananas'))
        self.studio.scenes += ['Gaming - Small']
        self.assertEqual(await self.say('switch OBS to gaming'),'Do you mean Gaming - Main or Gaming - Small? Say the whole name.' if obs.scenes.index('Gaming - Main')<obs.scenes.index('Gaming - Small') else 'Do you mean Gaming - Small or Gaming - Main? Say the whole name.')
        self.assertIn('Now Gaming - Main is on',await self.say('which scenes do I have in OBS'))

    async def test_replays(self):
        self.assertIn('buffer is off',await self.say('Maya, clip that'))
        self.assertIn('is on',await self.say('start the replay buffer'))
        self.assertEqual(await self.say('clip that'),'Clipped.')
        self.assertEqual(await self.say('save replay'),'Clipped.')
        self.assertEqual([a for a,_ in self.studio.asked],['StartReplayBuffer','SaveReplayBuffer','SaveReplayBuffer'])
        self.assertIn('is off',await self.say('stop the replay buffer'))
        self.studio.buffer_ready = False
        self.assertIn('Settings, Output, Replay Buffer',await self.say('save the replay'))

    async def test_thumb_clips(self):
        """A thumb up with nothing to answer saves the moment, only while he plays or streams with OBS open."""
        s = main.Session.__new__(main.Session)
        s.emit,s.receive,s.busy,s.asked,s.gate = AsyncMock(),AsyncMock(),False,(0,''),types.SimpleNamespace(pending=None)
        clips = lambda:[a for a,_ in self.studio.asked if a=='SaveReplayBuffer']
        self.studio.buffer = True
        await s.sign('approve',.8)
        self.assertEqual(clips(),[])
        obs.status = dict(on=True,live=False)
        await s.sign('approve',.8)
        self.assertEqual(clips(),[])                                             # not playing and not live
        with patch.object(team,'game',('Euro Truck Simulator 2',1)):
            eyes.propose('Shall I press it?',None)
            await s.sign('approve',1e9)                                          # an old thumb, and a question that waits
            self.assertEqual(clips(),[])
            eyes.pending = None
            await s.sign('approve',.8)
            await s.sign('approve',.8)
            self.assertEqual(clips(),['SaveReplayBuffer'])                       # once, not for every nod of the thumb
            s.clipped,self.studio.buffer = -99,False
            await s.sign('approve',.8)
            self.assertIn('replay buffer is off',s.emit.await_args.args[1])
        s.receive.assert_not_awaited()

    async def test_hands_during_a_game(self):
        await self.say('open the webcam')
        wide = 1280/720
        show = lambda hand:setattr(self,'points',[(1-x/wide,y) for x,y in hand])
        with patch.object(team,'game',('Game',1)):
            obs.status = dict(on=True,live=False)
            show(test_webcam_vision.FIST)
            await asyncio.sleep(2.2)
            self.assertEqual(self.signs,[])                                      # no other signs reach into a game
            show(test_webcam_vision.PALM)
            await self.until(lambda:self.signs)
            self.assertEqual(self.signs,['interrupt'])

    async def test_mute(self):
        for said,name,muted in (('mute my mic','Mic/Aux',True),('unmute microphone','Mic/Aux',False),('mute desktop audio','Desktop Audio',True),('unmute Discord','Discord',False),('mute spotify in OBS','Spotify',True),('un-mute spotifi in obs','Spotify',False)):
            self.assertIn('is '+('muted' if muted else 'on'),await self.say(said),said)
            self.assertIs(self.studio.muted[name],muted,said)
            self.assertEqual(self.badges[-1]['muted'],self.studio.muted['Mic/Aux'])
        self.assertIn('already on',await self.say('unmute my mic'))
        self.assertIn('no sound source like toaster',await self.say('mute the toaster in OBS'))
        self.assertIn('has no sound',await self.say('mute the webcam in OBS'))

    async def test_not_connected(self):
        self.studio.up = False
        for s in ('start OBS recording','go live','clip that in OBS','switch OBS to Gaming','mute my mic','which scenes do I have in OBS'):
            self.assertEqual(await self.say(s),obs.NOT_THERE,s)
        self.assertIsNone(eyes.pending)
        with patch.object(obs,'find_spec',lambda n:None):
            self.assertEqual(await self.say('start OBS recording'),obs.SETUP)
        self.studio.up,self.studio.wrong = True,True
        said = await self.say('start OBS recording')
        self.assertIn('does not accept my password',said)
        self.assertNotIn('secret',said)

    async def test_obs_was_restarted(self):
        await self.say('which scenes do I have in OBS')
        obs._client.send = Mock(side_effect=BrokenPipeError('gone'))
        self.assertEqual(await self.say('switch OBS to Gaming'),'OBS shows Gaming - Main.')
        self.assertEqual(len(self.studio.made),2)
        self.studio.up = False
        await obs.refresh()
        self.assertEqual(self.badges[-1],dict(on=False))

    async def test_watch(self):
        with patch.object(obs,'there',lambda:False),patch.object(obs.asyncio,'sleep',AsyncMock(side_effect=asyncio.CancelledError)):
            with self.assertRaises(asyncio.CancelledError):
                await obs.watch()
        self.assertEqual(self.studio.made,[])                                    # OBS is closed: nothing knocks
        with patch.object(obs,'there',lambda:True),patch.object(obs.asyncio,'sleep',AsyncMock(side_effect=asyncio.CancelledError)):
            with self.assertRaises(asyncio.CancelledError):
                await obs.watch()
        self.assertTrue(self.badges[-1]['on'])

    async def test_other_sentences(self):
        await obs.refresh()
        for s in ('mute','mute the sound','unmute','stop','switch to the next song','switch your brain to fast','start a timer for 5 minutes','set the volume to 30 percent','pause','resume the music','mute the music','save that as a note','switch the light off','go to youtube','turn off my mic'):
            self.assertFalse((routing.direct(s) or ('',))[0].startswith('obs_'),s)
        self.assertEqual(routing.direct('switch to just chatting'),('obs_switch_scene',dict(name='just chatting')))
        with patch.object(tiktok,'current',dict(user='x')):                      # a TikTok live is open: a bare sentence is about that one
            self.assertNotEqual((routing.direct('stop the stream') or ('',))[0],'obs_stop_stream')
            self.assertEqual(routing.direct('stop my stream')[0],'obs_stop_stream')

    def test_password_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/'.env'
            f.write_text('MODEL=a\nOBS_PASSWORD=old\nPORT=1\n')
            obs_setup.write("p#a'ss $x",f)
            self.assertEqual(f.read_text().splitlines()[0::2],['MODEL=a','PORT=1'])
            try:
                from dotenv import dotenv_values
                self.assertEqual(dotenv_values(f,interpolate=False).get('OBS_PASSWORD'),"p#a'ss $x")
            except (ImportError,TypeError):
                pass

class Film:
    """cv2.VideoWriter."""
    made,opens = [],True
    def __init__(self,path,code,fps,size):
        self.path,self.fps,self.size,self.n = path,fps,size,0
        Film.made.append(self)
    def isOpened(self): return Film.opens
    def write(self,f):
        assert (f.shape[1],f.shape[0])==self.size
        self.n += 1
        Path(self.path).write_bytes(b'film')
    def release(self): pass

class Recording(Own):
    def setUp(self):
        super().setUp()
        Film.made,Film.opens = [],True
        d = tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.folder = Path(d.name)/'recordings'
        for p in (patch('cv2.VideoWriter',Film),patch.object(recorder,'folder',lambda:self.folder),patch.object(recorder.shutil,'which',lambda n:None),patch.object(recorder.shutil,'disk_usage',lambda p:types.SimpleNamespace(free=50e9)),
                  patch.multiple(obs,status=dict(on=False),_client=None),patch.object(webcam,'_opened',False)):
            p.start();self.addCleanup(p.stop)
    def files(self): return [p.name for p in self.folder.iterdir()]

    async def test_record_and_stop(self):
        said = await self.say('Maya, record webcam')
        self.assertIn('Recording.',said)
        self.assertIn('ffmpeg is not installed',said)
        self.assertIsNotNone(self.heard[-1][1]['rec'])
        self.assertIn('already',await self.say('start recording video'))
        await asyncio.sleep(1)
        said = await self.say('Maya, stop recording')
        self.assertRegex(said,r'^Saved \d seconds? of video in the recordings folder, as Webcam \d{4}-\d\d-\d\d \d+\.\d\d\. The camera is off again\.$')
        self.assertRegex(' '.join(self.files()),r'^Webcam [\d -]+\.mp4$')
        film = Film.made[0]
        self.assertEqual(film.size,(1280,720))
        self.assertAlmostEqual(film.n/film.fps,1,delta=.5)                       # as long as it took
        self.assertTrue(any(k=='log' and 'Saved' in str(d) and '.mp4' in str(d) for k,d in self.heard))      # the whole path is in the log
        self.assertFalse(webcam.on())

    async def test_an_open_camera_stays_open(self):
        await self.say('open the webcam')
        await self.say('start recording')
        self.assertTrue(webcam.recording())
        await asyncio.sleep(.3)
        self.assertNotIn('camera is off',await self.say('stop recording'))
        self.assertTrue(webcam.on())
        self.assertIn('not recording',await self.say('stop the webcam recording'))

    async def test_closing_saves(self):
        await self.say('record the webcam')
        await asyncio.sleep(.3)
        await self.say('close the webcam')
        self.assertEqual(len(self.files()),1)

    async def test_trouble(self):
        Film.opens = False
        self.assertIn('did not let me make the video file',await self.say('record the webcam'))
        self.assertFalse(webcam.on())
        with patch.object(recorder.shutil,'disk_usage',lambda p:types.SimpleNamespace(free=5)):
            self.assertIn('disk is almost full',await self.say('record the webcam'))

    async def test_a_slow_disk_holds_up_nobody(self):
        with patch.object(Film,'write',lambda s,f:time.sleep(.2)):
            film = recorder.Recorder((720,1280,3),30)
            began = time.monotonic()
            for n in range(200):
                film.frame(began+n/30,np.zeros((720,1280,3),np.uint8))
            self.assertLess(time.monotonic()-began,.5)
            self.assertGreater(film.lost,50)
            film.done.set()
            film.row.queue.clear()
            film.thread.join(3)

    def test_time_is_kept(self):
        """A camera that gives 10 pictures a second in a file of 30."""
        film = recorder.Recorder((720,1280,3),30)
        for n in range(21):
            film.frame(100+n/10,np.zeros((720,1280,3),np.uint8))
        _,seconds,_ = film.stop()
        self.assertAlmostEqual(seconds,2,delta=.1)

    def test_sentences(self):
        for s in ('record webcam','start recording video','record a video of me','start recording the webcam','film me','record me','start webcam recording','start recording'):
            self.assertEqual(routing.direct(s),('start_webcam_recording',{}),s)
        for s in ('stop recording','stop the webcam recording','stop recording video'):
            self.assertEqual(routing.direct(s),('stop_webcam_recording',{}),s)
        with patch.multiple(obs,status=dict(on=True)):
            self.assertEqual(routing.direct('start recording')[0],'obs_start_recording')
            self.assertEqual(routing.direct('record my webcam')[0],'start_webcam_recording')
        for s in ('what is the world record','play a record','stop the music'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('start_webcam_recording','stop_webcam_recording'),s)

class RealFile(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'needs ffmpeg')
    def test_a_real_file_with_sound(self):
        import math,wave
        with tempfile.TemporaryDirectory() as d,patch.object(recorder,'folder',lambda:Path(d)):
            def listen(self):
                with wave.open(str(self.wav),'wb') as w:
                    w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000)
                    w.writeframes(b''.join(int(8000*math.sin(i/20)).to_bytes(2,'little',signed=True) for i in range(96000)))
                self.sound_at,self.ears = 100,lambda:None
            with patch.object(recorder.Recorder,'listen',listen):
                film = recorder.Recorder((360,640,3),25,True)
                for n in range(51):
                    film.frame(100+n/25,np.full((360,640,3),n*4,np.uint8))
                path,seconds,sound = film.stop()
            self.assertTrue(sound)
            about = subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type:format=duration','-of','csv=p=0',str(path)],capture_output=True,text=True).stdout
            self.assertIn('video',about);self.assertIn('audio',about)
            self.assertAlmostEqual(float(about.split()[-1]),2,delta=.2)
            self.assertEqual([p.name for p in Path(d).iterdir()],[path.name])

del Own

if __name__=='__main__':
    unittest.main()
