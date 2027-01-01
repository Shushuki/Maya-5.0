"""A finished video to the user's own phone: which video, how large, the caption, and what is said when it goes wrong. Without Telegram."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
import activity,agent,registry
import telegram_bot as bot
registry.discover()
P = lambda name:sys.modules['jarvis_plugin_'+name]
phone,comfy = P('phone_video'),P('comfy_tools')
LOOK = dict(picture=True,seconds=21.8,size=(1080,1920))

class TimedOut(Exception):
    pass

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.line = types.SimpleNamespace(send_video=AsyncMock(),send_message=AsyncMock())
        self.said = ''
        for p in (patch.object(activity,'event',lambda *a:None),patch.dict(os.environ,VIDEO_OUTPUT_DIR=str(self.temp)),
                  patch.multiple(bot,USER=4711,TOKEN='x',app=types.SimpleNamespace(bot=self.line),recent=lambda:self.said),
                  patch.object(comfy,'playing',lambda:''),patch.object(P('meme_editor'),'look',AsyncMock(return_value=LOOK))):
            p.start()
            self.addCleanup(p.stop)
    def video(self,name,age=0,about=True,raw=b'video',**more):
        path = self.temp/(name+'.mp4')
        path.write_bytes(raw)
        os.utime(path,(1_800_000_000-age,)*2)
        if about:
            path.with_suffix('.json').write_text(json.dumps(dict(dict(file=str(path),title=name.title(),visuals='pixabay',credits=[],post=dict(content='Three hearts & more.\n\n#octopus')),**more)),encoding='utf-8')
        return path
    async def send(self,**args):
        async def ask(name,args): self.fail('asked')
        async def log(text): pass
        return await registry.execute(dict(name='send_video_to_phone',arguments=args),ask,log)

class Sentences(Case):
    def test_that_video(self):
        for said in ('Send that video to my phone.','Hey Maya, send the video to my phone please','Send the last video to my Telegram','Send me that video on Telegram','Put the new TikTok video on my phone',
                     'Send my phone the video','Send that video to my phone so I can post it on TikTok','Send the finished video to my phone on Telegram'):
            self.assertEqual(agent.direct(said),('send_video_to_phone',{}),said)
    def test_named(self):
        self.video('octopus-three-hearts')
        self.assertEqual(agent.direct('Send the octopus video to my phone'),('send_video_to_phone',dict(which='octopus')))
        self.assertEqual(agent.direct('Send the video about octopuses to my phone'),('send_video_to_phone',dict(which='octopuses')))
        self.assertNotEqual((agent.direct('Send the YouTube video to my phone') or ('',))[0],'send_video_to_phone')
    def test_it(self):
        self.said = 'Your video is ready, 30 seconds long. It is Cats.mp4 in C:\\Jarvis\\Video_Output.'
        self.assertEqual(agent.direct('Send it to my phone'),('send_video_to_phone',{}))
        self.said = 'It is raining.'
        self.assertEqual(agent.direct('Send it to my phone'),('send_telegram_alert',dict(message='It is raining.')))
    def test_something_else(self):
        for said in ('Send that video to my sister','Send that video to TikTok','Save that video as a YouTube draft in Postiz','Send a screenshot to my phone','Send me that video','Summarise that video'):
            self.assertNotEqual((agent.direct(said) or ('',))[0],'send_video_to_phone',said)
    def test_from_the_phone(self):
        token = registry.device.set('phone')
        self.addCleanup(registry.device.reset,token)
        self.assertEqual(agent.direct('Send me that video'),('send_video_to_phone',{}))

class Sending(Case):
    async def test_newest_with_its_caption(self):
        self.video('old',age=500)
        self.video('new',raw=b'newest')
        self.video('later.part',age=-50,about=False)            # still being written
        self.assertIn('Tap the caption',await self.send())
        sent = self.line.send_video.await_args
        self.assertEqual(sent.args,(4711,b'newest'))
        self.assertEqual((sent.kwargs['filename'],sent.kwargs['width'],sent.kwargs['height'],sent.kwargs['duration']),('new.mp4',1080,1920,22))
        self.assertNotIn('AI-generated',sent.kwargs['caption'])
        text = self.line.send_message.await_args
        self.assertEqual(text.args,(4711,'<code>Three hearts &amp; more.\n\n#octopus</code>'))
        self.assertEqual(text.kwargs['parse_mode'],'HTML')
    async def test_named(self):
        self.video('octopus',age=500,raw=b'o')
        self.video('cats')
        await self.send(which='octopuses')
        self.assertEqual(self.line.send_video.await_args.args[1],b'o')
        self.assertIn('no finished video about whales',await self.send(which='whales'))
    async def test_what_must_be_named(self):
        """A song that asks for its maker, and pictures that were made by AI."""
        self.video('new',visuals='comfyui',credits=['Music: "Drums" by Ann on Freesound | https://creativecommons.org/licenses/by/4.0/','Video by Bo on Pixabay: x'])
        await self.send()
        self.assertIn('AI-generated content',self.line.send_video.await_args.kwargs['caption'])
        text = self.line.send_message.await_args.args[1]
        self.assertIn('"Drums" by Ann',text)
        self.assertNotIn('Pixabay',text)
        self.assertNotIn('AI-generated',text)
    async def test_meme(self):
        """The caption of the video under it, and none for a video that has nothing written about it."""
        self.video('octopus',age=500)
        self.video('octopus_meme (2)',about=False)
        await self.send()
        self.assertIn('Three hearts',self.line.send_message.await_args.args[1])
        self.line.send_message.reset_mock()
        self.video('holiday',age=-10,about=False)
        self.assertIn('no caption',await self.send())
        self.line.send_message.assert_not_awaited()
    async def test_what_is_wrong_is_said(self):
        self.assertIn('no finished video yet',await self.send())
        self.video('new')
        with patch.object(bot,'app',None):
            self.assertIn('no connection',await self.send())
        self.line.send_video.side_effect = ValueError('https://api.telegram.org/botSECRET/sendVideo')
        said = await self.send()
        self.assertIn('did not take',said)
        self.assertNotIn('SECRET',said)
        self.line.send_video.side_effect = TimedOut()
        self.line.send_video.reset_mock()
        self.assertIn('Look on your phone',await self.send())
        self.assertEqual(self.line.send_video.await_count,1)    # never twice by itself
        self.line.send_video.side_effect = None
        self.line.send_message.side_effect = TimedOut()
        self.assertIn('caption did not get through',await self.send())

    async def test_too_large(self):
        path = self.video('big')
        small = self.temp/'small'
        small.write_bytes(b'small')
        with patch.object(phone,'LIMIT',3),patch.object(phone,'smaller',AsyncMock(return_value=small)) as smaller:
            self.assertIn('smaller copy',await self.send())
            self.assertEqual(self.line.send_video.await_args.args[1],b'small')
            smaller.reset_mock()
            with patch.object(comfy,'playing',lambda:'ETS2 is running'):
                self.assertIn('while ETS2 is running',await self.send())
            smaller.assert_not_awaited()
        self.assertEqual(path.read_bytes(),b'video')
        with self.assertRaisesRegex(RuntimeError,'too much for Telegram'):
            await phone.smaller(path,3600,(1080,1920),self.temp/'out.mp4')

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'needs ffmpeg')
    async def test_a_real_copy(self):
        source,out = self.temp/'noise.mp4',self.temp/'out.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','nullsrc=s=540x960:r=30,geq=random(1)*255:128:128','-f','lavfi','-i','sine','-t','4','-c:v','libx264','-preset','ultrafast','-crf','10','-pix_fmt','yuv420p','-c:a','aac','-y',source],check=True)
        with patch.multiple(phone,LIMIT=2_000_000,AIM=1_600_000):
            self.assertGreater(source.stat().st_size,phone.LIMIT)
            await phone.smaller(source,4,(540,960),out)
            self.assertLessEqual(out.stat().st_size,phone.LIMIT)
        seconds,picture,sound = await P('subtitle_tools').probe(out)
        self.assertTrue(3.8<seconds<4.3 and picture and sound)

if __name__=='__main__':
    unittest.main()
