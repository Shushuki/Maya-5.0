import asyncio
import os
import tempfile
import qwen_tts;qwen_tts.URL=''       # these tests are about the other voices
import unittest
import threading
from pathlib import Path
from unittest.mock import patch,MagicMock,AsyncMock
from types import SimpleNamespace
import fish_tts,fish_key,voice,activity,main

class Chunks:
    async def iter_chunked(self,n):
        for part in [b'1',b'234',b'56']:
            yield part

class StreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_wrong_provider(self):
        client=MagicMock()
        key='gsk_'+'dummy'*8
        with patch.object(fish_key,'_configured',return_value=key):
            self.assertEqual(fish_key.read_key(),'')
        with self.assertRaises(ValueError):
            fish_key.save_key(key)
        with self.assertRaises(fish_tts.FishError):
            await fish_tts.stream(client,key,'test',None)
        client.post.assert_not_called()

    async def test_pcm(self):
        client=MagicMock()
        client.post.return_value.__aenter__.return_value=SimpleNamespace(status=200,content_type='audio/pcm',content=Chunks())
        blocks=[]
        await fish_tts.stream(client,'dummy','Testing',lambda b:blocks.append(b) or True)
        self.assertEqual(b''.join(blocks),b'123456')
        self.assertTrue(all(len(b)%2==0 for b in blocks))
        req=client.post.call_args.kwargs
        self.assertEqual(req['json']['reference_id'],'14129c3e320149449d6bada6862f7338')
        self.assertEqual(req['json']['sample_rate'],24000)
        self.assertFalse(req['allow_redirects'])
        self.assertEqual(req['headers']['Authorization'],'Bearer dummy')

    async def test_no_error_body_disclosure(self):
        client=MagicMock()
        client.post.return_value.__aenter__.return_value=SimpleNamespace(status=401)
        with self.assertRaisesRegex(fish_tts.FishError,'HTTP 401') as err:
            await fish_tts.stream(client,'secret-test','private content',None)
        self.assertNotIn('secret-test',str(err.exception))

    async def test_cancel_pending_response(self):
        started=asyncio.Event()
        async def pending(*a):
            started.set()
            await asyncio.sleep(60)
        with patch.object(fish_tts,'stream',pending):
            await asyncio.wait_for(fish_tts.play('dummy','hello',None,started.is_set),1)

    async def test_switch(self):
        with tempfile.TemporaryDirectory() as d,patch.object(activity,'DB',Path(d)/'test.db'),patch.object(voice,'read_key',return_value='dummy'):
            ws=MagicMock(closed=False,send_json=AsyncMock())
            s=main.Session(ws)
            await s.receive('fishSet',True)
            self.assertTrue(s.voice.fish)
            await s.receive('fishSet',False)
            self.assertFalse(s.voice.fish)
            self.assertNotIn('dummy',str(ws.send_json.call_args_list))
            s.voice.close()

class OutputTests(unittest.TestCase):
    @unittest.skipUnless(os.name=='nt','Windows DPAPI')
    def test_key(self):
        with tempfile.TemporaryDirectory() as d,patch.object(fish_key,'KEY_PATH',Path(d)/'key'):
            fish_key.save_key('dummy-key-for-unit-tests')
            self.assertNotIn(b'dummy-key',fish_key.KEY_PATH.read_bytes())
            self.assertEqual(fish_key.read_key(),'dummy-key-for-unit-tests')

    def test_fallback_and_no_repeat(self):
        for partial in (False,True):
            finished=threading.Event()
            events=[]
            def post(k,v):
                events.append((k,v))
                if k=='playing' and not v:
                    finished.set()
            async def fail(key,text,write,stopped):
                if partial:
                    write(bytes(2048))
                raise fish_tts.FishError('simulated')
            model=MagicMock()
            model.config.sample_rate=22050
            model.synthesize.return_value=[SimpleNamespace(audio_int16_bytes=bytes(1024))]
            with patch.object(voice,'read_key',return_value='dummy'),patch.object(fish_tts,'play',fail),patch('piper.PiperVoice.load',return_value=model),patch('sounddevice.RawOutputStream') as out:
                v=voice.Voice(post)
                v.fish=v.output=True
                v.speak('Test')
                self.assertTrue(finished.wait(4))
                self.assertIn(('fishFallback','simulated'),events)
                self.assertFalse(v.fish)
                self.assertEqual(model.synthesize.call_count,int(not partial))
                out.return_value.write.assert_called_once()
                v.close()

if __name__=='__main__':
    unittest.main()
