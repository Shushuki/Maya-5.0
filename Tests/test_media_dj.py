"""Music, exact volume, Spotify and the readings of the graphics card. Every device and account is a stand-in."""
import ctypes
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import gpu,main,music,phrases,registry,routing,team

registry.discover()
tool = lambda name:registry.tools[name][2]
dj = sys.modules['jarvis_plugin_media_dj']
stats = sys.modules['jarvis_plugin_system_stats']
GB = 2**30

class Words(unittest.TestCase):
    def test_controls(self):
        for s,want in {'Pause the music':('music',dict(action='pause')),'pause':('music',dict(action='pause')),'stop the music':('music',dict(action='pause')),'resume music':('music',dict(action='play')),
                       'play music':('music',dict(action='play')),'Play some music':('music',dict(action='play')),'next track':('music',dict(action='next')),'Skip this song':('music',dict(action='next')),'play the next song':('music',dict(action='next')),
                       'previous song':('music',dict(action='previous')),"What's playing?":('now_playing',{}),'whats playing':('now_playing',{}),'What song is this?':('now_playing',{}),'who sings this':('now_playing',{}),
                       'Set the volume to 30 percent':('volume',dict(level=30)),'volume 45%':('volume',dict(level=45)),'turn the volume down to twenty':('volume',dict(level=20)),'volume to half':('volume',dict(level=50)),
                       'full volume':None,'mute':('volume',dict(mute=True)),'mute volume':('volume',dict(mute=True)),'unmute the sound':('volume',dict(mute=False)),"what's the volume":('volume',{}),
                       'volume up':('media',dict(key='volumeup',steps=1)),'turn the volume up by three':('media',dict(key='volumeup',steps=3))}.items():
            if want:
                self.assertEqual(routing.direct(s),want,s)
        self.assertNotEqual((routing.direct('set the volume to 300 percent') or ('',))[0],'volume')

    def test_songs(self):
        with patch.object(music,'connected',return_value=False):
            for s,want in {'Play Take On Me by A-ha':dict(query='Take On Me by A-ha',kind='song'),'play some jazz':dict(query='jazz',kind='playlist'),'Play something relaxing':dict(query='relaxing',kind='playlist'),
                           'play songs by Kygo':dict(query='Kygo',kind='artist'),'play the album Hunting High and Low':dict(query='Hunting High and Low',kind='album'),'play my workout playlist':dict(query='workout',kind='playlist'),
                           'play Bohemian Rhapsody on Spotify':dict(query='Bohemian Rhapsody'),'queue Faded by Alan Walker':dict(query='Faded by Alan Walker',kind='song',queue=True)}.items():
                self.assertEqual(routing.direct(s),('play_music',want),s)
            for s in ('play Bohemian Rhapsody','play this video','play the first one','play chess with me','add milk to my shopping list','play Euro Truck Simulator 2','play a YouTube video','what am I playing','put on the kettle for tea'):
                self.assertNotIn((routing.direct(s) or ('',))[0],('play_music','music'),s)
        with patch.object(music,'connected',return_value=True):
            self.assertEqual(routing.direct('play Bohemian Rhapsody'),('play_music',dict(query='Bohemian Rhapsody')))
            for s in ('play the first one','play this video','play ETS 2'):
                self.assertNotEqual((routing.direct(s) or ('',))[0],'play_music',s)

    def test_registered(self):
        for name in ('volume','music','now_playing','play_music','system_stats'):
            self.assertEqual(registry.tools[name][1],'low',name)            # no question before it
            self.assertIn(name,team.BOTS['pc'].tools)

class Play(unittest.IsolatedAsyncioTestCase):
    async def test_controls_speak(self):
        song = dict(session=True,done=True,title='Take On Me',artist='A-ha',app='SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify',playing=True)
        with patch.object(music,'session',AsyncMock(return_value=song)):
            self.assertEqual(await tool('now_playing')(),'This is Take On Me by A-ha, in Spotify.')
            self.assertEqual(await tool('music')('next'),'Next one.')
        with patch.object(music,'session',AsyncMock(return_value=dict(session=False))):
            self.assertIn('Nothing is playing',await tool('music')('pause'))
            self.assertIn('Nothing is playing',await tool('now_playing')())
        with patch.object(music,'session',AsyncMock(return_value=dict(song,done=False,app='firefox.exe'))):
            self.assertEqual(await tool('music')('next'),'Firefox does not allow that now.')
        with patch.object(music,'session',AsyncMock(side_effect=music.Problem('x'))),patch.dict(registry.tools,media=(*registry.tools['media'][:2],Mock())):
            self.assertEqual(await tool('music')('next'),'Done.')
            registry.tools['media'][2].assert_called_once_with('nexttrack')

    async def test_windows_session(self):
        now = Mock(source_app_user_model_id='308046B0AF4A39CB',try_pause_async=AsyncMock(return_value=True),try_get_media_properties_async=AsyncMock(return_value=Mock(title='A',artist='B')))
        now.get_playback_info.return_value.playback_status = 5
        control = types.SimpleNamespace(GlobalSystemMediaTransportControlsSessionManager=Mock(request_async=AsyncMock(return_value=Mock(get_current_session=Mock(return_value=now)))))
        with patch.dict(sys.modules,{'winrt':Mock(),'winrt.windows':Mock(),'winrt.windows.media':Mock(),'winrt.windows.media.control':control}):
            got = await music.session('pause')
        now.try_pause_async.assert_awaited_once()
        self.assertEqual(music.words(got),'Paused: A by B, in Firefox.')

    async def test_volume(self):
        for old in (False,True):
            knob = Mock(GetMasterVolumeLevelScalar=Mock(return_value=.299999),GetMute=Mock(return_value=0))
            box = Mock(spec=['Activate']) if old else Mock(EndpointVolume=knob)
            if old:
                box.Activate.return_value.QueryInterface.return_value = knob
            with patch.dict(sys.modules,{'comtypes':Mock(),'pycaw':Mock(),'pycaw.pycaw':Mock(AudioUtilities=Mock(GetSpeakers=Mock(return_value=box)))}):
                self.assertEqual(await tool('volume')(30),'Volume at 30 percent.')
                knob.SetMasterVolumeLevelScalar.assert_called_once_with(.3,None)
                knob.GetMute.return_value = 1
                self.assertEqual(await tool('volume')(mute=True),'The sound is off.')
        with patch.object(music,'endpoint',side_effect=ImportError),patch.object(music,'script',AsyncMock(return_value=dict(level=10,muted=False))) as script:
            self.assertEqual(await tool('volume')(10),'Volume at 10 percent.')
            script.assert_awaited_once_with('volume',10)

    async def test_without_an_account(self):
        with patch.object(music,'connected',return_value=False),patch.object(music,'installed',return_value=True),patch('os.startfile',create=True) as start:
            self.assertIn('Press play',await tool('play_music')('Take On Me & more'))
            start.assert_called_once_with('spotify:search:Take%20On%20Me%20%26%20more')
        with patch.object(music,'connected',return_value=False),patch.object(music,'installed',return_value=False),patch('firefox.open_tab') as tab:
            self.assertIn('not installed',await tool('play_music')('jazz'))
            tab.assert_called_once_with('https://open.spotify.com/search/jazz')
        seat = registry.device.set('phone')
        try:
            with patch.object(music,'connected',return_value=False),self.assertRaises(registry.AtThePC):
                await tool('play_music')('jazz')
        finally:
            registry.device.reset(seat)

    async def test_spotify(self):
        class Refused(Exception):
            def __init__(self,status):
                self.http_status = status
        fakes = {'spotipy':Mock(),'spotipy.exceptions':Mock(SpotifyException=Refused),'spotipy.oauth2':Mock(SpotifyOauthError=type('E',(Exception,),{})),'requests':Mock(RequestException=OSError)}
        sp = Mock()
        sp.search.return_value = dict(tracks=dict(items=[dict(name='Faded',uri='spotify:track:1',artists=[dict(name='Alan Walker')])]),artists=dict(items=[dict(name='Kygo',uri='spotify:artist:2')]),playlists=dict(items=[None,dict(name='Calm',uri='spotify:playlist:3')]))
        sp.devices.return_value = dict(devices=[dict(id='tv',type='TV',is_active=False),dict(id='pc',type='Computer',is_active=False)])
        with patch.dict(sys.modules,fakes),patch.object(music,'connected',return_value=True),patch.object(music,'account',return_value=(sp,None)),patch.object(music,'installed',return_value=False):
            self.assertEqual(await tool('play_music')('Faded'),'Playing Faded by Alan Walker.')
            sp.start_playback.assert_called_with(device_id='pc',uris=['spotify:track:1'])
            self.assertEqual(await tool('play_music')('Kygo'),'Playing Kygo.')
            sp.start_playback.assert_called_with(device_id='pc',context_uri='spotify:artist:2')
            self.assertEqual(await tool('play_music')('relaxing','playlist'),'Playing the playlist Calm.')
            self.assertLessEqual(sp.search.call_args.kwargs['limit'],10)
            self.assertIn('Next in the queue: Faded',await tool('play_music')('Faded',queue=True))
            sp.add_to_queue.assert_called_once_with('spotify:track:1',device_id='pc')
            sp.start_playback.side_effect = Refused(403)
            with self.assertRaisesRegex(music.Problem,'Premium'):
                await tool('play_music')('Faded')
            sp.devices.return_value = dict(devices=[])
            with self.assertRaisesRegex(music.Problem,'Open Spotify'):
                await tool('play_music')('Faded')

    async def test_the_login_is_encrypted(self):
        class Cache: pass
        fakes = {'spotipy':Mock(),'spotipy.cache_handler':Mock(CacheHandler=Cache),'spotipy.oauth2':Mock()}
        with tempfile.TemporaryDirectory() as folder,patch.dict(sys.modules,fakes),patch.object(music,'KEY',Path(folder)/'k'),patch.object(music,'protect',lambda b,on:b[::-1]):
            values = dict(SPOTIFY_CLIENT_ID='abc')
            with patch.object(music,'env',lambda k,d='':values.get(k,d)):
                music.account()
                login = fakes['spotipy.oauth2'].SpotifyPKCE.call_args.kwargs           # no secret needed
                self.assertEqual(login['redirect_uri'],'http://127.0.0.1:8888/callback')
                self.assertFalse(login['open_browser'])
                login['cache_handler'].save_token_to_cache(dict(access_token='secret'))
                self.assertNotIn(b'secret',music.KEY.read_bytes())
                self.assertEqual(login['cache_handler'].get_cached_token(),dict(access_token='secret'))
                values.update(SPOTIFY_REDIRECT_URI='http://localhost:8888/callback')
                with self.assertRaises(music.Problem):
                    music.account()

class Driver:
    """AMD's library with a processor and a card, as ctypes sees it."""
    def __init__(self,**values):
        self.values,self.code = values,0
    def ADL2_Main_Control_Create(self,malloc,only,context): return 0
    def ADL2_Adapter_NumberOfAdapters_Get(self,context,count):
        count._obj.value = 3
        return 0
    def ADL2_Adapter_AdapterInfo_Get(self,context,rows,size):
        for n,(bus,name) in enumerate(((20,b'AMD Radeon(TM) Graphics'),(3,b'AMD Radeon RX 7800 XT'),(3,b'AMD Radeon RX 7800 XT'))):
            rows[n].index,rows[n].bus,rows[n].vendor,rows[n].exist,rows[n].name = n,bus,1002,1,name
        return 0
    def ADL2_Adapter_MemoryInfo2_Get(self,context,index,memory):
        memory._obj.size = 16*GB if index else GB//2
        return 0
    def ADL2_New_QueryPMLogData_Get(self,context,index,log):
        assert index==1
        for n,value in ((19,97),(8,self.values.get('temp',64)),(27,80),(1,2430),(73,210)):
            log[1+2*n],log[2+2*n] = 1,value
        return self.code

class Card(unittest.TestCase):
    def reading(self,driver,vram=9.2,**kw):
        with patch.object(gpu,'_card',gpu.Radeon(driver,object()) if driver else False),patch.object(gpu,'used',return_value=vram and int(vram*GB)),patch.object(gpu,'gpu_load',return_value=kw.get('load')),patch.object(gpu,'total',return_value=kw.get('total')):
            return gpu.reading()

    def test_layout(self):
        self.assertEqual(ctypes.sizeof(gpu.Adapter),1572)
        self.assertEqual(ctypes.sizeof(gpu.Memory),296)

    def test_reading(self):
        now = self.reading(Driver())
        self.assertEqual({k:now[k] for k in ('gpu','temp','hot','clock','power','vram','vram_total','card')},dict(gpu=97,temp=64,hot=80,clock=2430,power=210,vram=9.2,vram_total=16.0,card='AMD Radeon RX 7800 XT'))
        self.assertEqual(stats.graphics(now),'The graphics card is working at 97 percent and at 64 degrees. It uses 9.2 of 16 gigabytes of memory. The clock runs at 2.4 gigahertz.')

    def test_fallbacks(self):
        self.assertIsNone(self.reading(Driver(temp=0))['temp'])             # nonsense is not a temperature
        broken = Driver()
        broken.code = -1
        self.assertEqual(self.reading(broken,load=40)['gpu'],40)
        plain = self.reading(None,load=12,total=16*GB)
        self.assertEqual((plain['gpu'],plain['temp'],plain['vram_total']),(12,None,16.0))
        self.assertEqual(stats.graphics(plain),'The graphics card is working at 12 percent. It uses 9.2 of 16 gigabytes of memory.')
        self.assertEqual(stats.graphics(self.reading(None,vram=None)),'I cannot read the graphics card.')

    def test_warnings(self):
        self.assertEqual(stats.warnings(dict(temp=85,vram=14.5)),{})
        for s in ('why is my graphics card nearly full?','Why is my graphic card full','what is using my VRAM'):
            self.assertEqual(__import__('routing').direct(s),('system_stats',dict(about='gpu')),s)
        with patch.object(stats,'mine',[('a',6.9),('b',4.5)]):
            self.assertIn('11.4 gigabytes of that are my own models',stats.warnings(dict(vram=15))['vram'])
            self.assertEqual(stats.graphics(dict(vram=15,vram_total=16)).count('my own'),0)      # the warning after it says so
            self.assertIn('my own models',stats.graphics(dict(vram=12)))
        self.assertEqual(set(stats.warnings(dict(temp=86,vram=14.6))),{'temp','vram'})
        watch,hot = stats.Watch(),dict(temp=90)
        self.assertEqual(watch.check(hot,0),[])
        self.assertEqual([k for k,_ in watch.check(hot,2)],['temp'])
        self.assertEqual(watch.check(hot,4),[])
        self.assertEqual(watch.check(dict(temp=60),6),[])
        self.assertEqual(watch.check(hot,1900),[])
        self.assertEqual(len(watch.check(hot,1902)),1)

    def test_spoken(self):
        with patch.object(gpu,'reading',return_value=self.reading(Driver(temp=91))):
            self.assertIn('warmer than it should be',tool('system_stats')('gpu'))
            text = tool('system_stats')()
        for part in ('The processor is at','degrees','gigabytes free'):
            self.assertIn(part,text)
        self.assertNotRegex(text,r'[{}%_]')
        self.assertTrue(tool('system_stats')('processes').startswith(('The busiest programs are','I cannot')))
        for s,about in {'How hot is my GPU?':'gpu','how much VRAM am I using':'gpu','what is using the most memory':'processes','show me the top three processes':'processes','how much disk space do I have left':'disk'}.items():
            self.assertEqual(routing.direct(s),('system_stats',dict(about=about)),s)
        self.assertEqual(routing.direct('system status'),('system_stats',{}))

if __name__=='__main__':
    unittest.main()
