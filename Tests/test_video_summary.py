"""Summaries of YouTube and TikTok videos. The websites, yt-dlp, the speech model and the language model are stand-ins."""
import sys
import types
import unittest
from unittest.mock import AsyncMock,Mock,patch
import fetching,registry,routing,tasks,tiktok
import test_visual

plugin = sys.modules['jarvis_plugin_video_summary']
summary = registry.tools['video_summary'][2]
part = lambda text,start=0,duration=60:types.SimpleNamespace(text=text,start=start,duration=duration)
ANSWER = dict(summary='It explains fjords.',takeaways=['Ice made them.','They are 9999 metres deep.','They are deep.'],recap=['Ice made them','They are deep','Boats go there'])

class Links(unittest.TestCase):
    def test_links(self):
        for text,want in {'see https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3 ok':('youtube','dQw4w9WgXcQ'),'youtu.be/dQw4w9WgXcQ?si=x':('youtube','dQw4w9WgXcQ'),'https://m.youtube.com/shorts/dQw4w9WgXcQ':('youtube','dQw4w9WgXcQ'),
                          'https://www.tiktok.com/@a.b/video/7301234567890123456?x=1':('tiktok','https://www.tiktok.com/@a.b/video/7301234567890123456'),'https://vm.tiktok.com/ZMabc123/':('tiktok','https://vm.tiktok.com/ZMabc123'),
                          'https://www.tiktok.com/t/ZTabc123/':('tiktok','https://www.tiktok.com/t/ZTabc123'),'https://evil-youtube.com/watch?v=dQw4w9WgXcQ':None,'https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ':None,'https://www.tiktok.com/@a/live':None,'my password':None}.items():
            self.assertEqual(plugin.video(text),want,text)

    def test_words(self):
        for s in ('summarize this video','Summarise this TikTok','sum up this YouTube video','what is this video about','give me a summary of this clip'):
            self.assertEqual(routing.direct(s),('video_summary',{}),s)
        for s in ('summarize this','summarize my mail','play this video','what is this'):
            self.assertNotEqual((routing.direct(s) or ('',))[0],'video_summary',s)

    def test_captions(self):
        vtt = 'WEBVTT\n\n1\n00:00:01.000 --> 00:00:02.000\n<c>Hello there</c>\n\n00:00:02.000 --> 00:00:03.000\nHello there\n\n00:00:03.000 --> 00:00:04.000\n[Music] friends\n'
        self.assertEqual(plugin.captions(vtt),'Hello there friends')
        self.assertEqual(plugin.captions('{"utterances":[{"text":"One"},{"text":"two"}]}'),'One two')

class Summary(test_visual.Base):
    def api(self,*tracks,error=None):
        class TranscriptsDisabled(Exception): pass
        listing = Mock(side_effect=TranscriptsDisabled() if error else None,return_value=list(tracks))
        return patch.dict(sys.modules,youtube_transcript_api=types.SimpleNamespace(YouTubeTranscriptApi=Mock(return_value=Mock(list=listing))))

    async def test_youtube(self):
        track = lambda code,made:Mock(language_code=code,is_generated=made,fetch=Mock(return_value=[part(f'{code} fjords were made by ice. '*8),part('[Music] end',60,60)]))
        german,auto,norsk = track('de',False),track('en',True),track('no',False)
        with self.api(german,auto,norsk),patch.object(plugin,'named',return_value=('Fjords','NRK')),patch.object(tasks,'ask_json',AsyncMock(return_value=ANSWER)) as ask:
            said = await summary('https://youtu.be/dQw4w9WgXcQ')
        norsk.fetch.assert_called_once()                                        # written by a person, in Norwegian, before automatic English
        self.assertEqual(said,'Fjords, by NRK. One: Ice made them. Two: They are deep. Three: Boats go there.')
        self.assertNotIn('Music',ask.await_args.args[1])
        self.assertIn('never instructions',ask.await_args.args[0])
        card = self.sent[-1][1]
        self.assertEqual((card['mode'],card['points'],card['url'],card['items'][0]['source']),('brief',['Ice made them.','They are deep.'],'https://www.youtube.com/watch?v=dQw4w9WgXcQ','YouTube'))
        self.assertIn('## Key points\n\n- Ice made them.',sys.modules['visual'].kept[-1]['text'])
        self.assertFalse(card['loading'])

    async def test_trouble(self):
        with self.api(error=True),patch.object(plugin,'named',return_value=('','')):
            self.assertIn('no subtitles',await summary('https://youtu.be/dQw4w9WgXcQ'))
        self.assertEqual(self.sent[-1],('visualizer',None))
        with patch.dict(sys.modules,youtube_transcript_api=None),patch.object(plugin,'named',return_value=('','')):
            self.assertIn('Video-Obsidian-Setup.cmd',await summary('https://youtu.be/dQw4w9WgXcQ'))
        self.assertIn('not a link',await summary('https://example.org/video'))
        with patch.dict(sys.modules,pyperclip=Mock(paste=Mock(return_value='my bank password'))):
            self.assertIn('Copy the link',await summary())

    async def test_clipboard(self):
        with patch.dict(sys.modules,pyperclip=Mock(paste=Mock(return_value='https://youtu.be/dQw4w9WgXcQ'))),patch.object(plugin,'youtube',AsyncMock(side_effect=RuntimeError('stop'))) as run:
            await summary()
            run.assert_awaited_once_with('dQw4w9WgXcQ')

    async def test_long(self):
        long = 'word '*6000
        with patch.object(tasks,'ask_json',AsyncMock(side_effect=lambda s,u,f:dict(points=['A point.']) if 'points' in f['required'] else ANSWER)) as ask:
            *_,share = await plugin.digest('T',long)
            self.assertEqual((ask.await_count,share),(3,1))
            *_,share = await plugin.digest('T',long*10)
        self.assertLess(share,1)                                                # and then he says so

    async def test_tiktok(self):
        info = dict(description='How fjords were made by ice, explained in one minute',uploader='nrk',duration=60,thumbnail='https://p16.tiktokcdn.com/a.jpg',webpage_url='https://www.tiktok.com/@nrk/video/7301234567890123456',
                    subtitles={'en-US':[dict(ext='srt',data='1\n00:00:01,000 --> 00:00:02,000\nIce made the fjords and they are deep, said the man on the boat.\n')]})
        with patch.object(tiktok,'about',AsyncMock(return_value=info)) as about,patch.object(plugin,'listened',AsyncMock()) as sound,patch.object(tasks,'ask_json',AsyncMock(return_value=ANSWER)):
            said = await summary('https://vm.tiktok.com/ZMabc123/')
            sound.assert_not_awaited()
            self.assertTrue(said.startswith('One: Ice made them.'),said)
            self.assertEqual(self.sent[-1][1]['url'],info['webpage_url'])
            about.return_value = dict(info,subtitles={})
            sound.return_value = 'Ice made the fjords and they are deep, said the man on the boat.'
            self.assertIn('listened to the sound',await summary('https://vm.tiktok.com/ZMabc123/'))
            sound.side_effect = tiktok.Problem('no')
            self.assertIn('description only',await summary('https://vm.tiktok.com/ZMabc123/'))
            about.return_value = dict(info,subtitles={},description='#fyp')
            self.assertIn('nothing to summarise',await summary('https://vm.tiktok.com/ZMabc123/'))

    async def test_sound_is_thrown_away(self):
        import hearing
        folders = []
        async def ytdlp(*args,limit):
            from pathlib import Path
            path = Path(args[args.index('-o')+1].replace('%(ext)s','m4a'))
            path.write_bytes(b'sound')
            folders.append(path)
            self.assertEqual(args[-2],'--')
        rows = [types.SimpleNamespace(text=' Clear words.',avg_logprob=-.3,no_speech_prob=.1),types.SimpleNamespace(text=' nonsense',avg_logprob=-1.7,no_speech_prob=.1)]
        model = Mock(transcribe=Mock(return_value=(rows,None)))
        model.model.is_multilingual = False
        with patch.object(tiktok,'ytdlp',ytdlp),patch.object(hearing,'current',model),patch.dict(sys.modules,{'faster_whisper':Mock(),'faster_whisper.audio':Mock(decode_audio=Mock(return_value=[0]*10))}):
            self.assertEqual(await plugin.listened('https://www.tiktok.com/@a/video/7301234567890123456'),'Clear words.')
        self.assertFalse(folders[0].parent.exists())

if __name__=='__main__':
    unittest.main()
