"""The clipboard and the dropzone. ComfyUI and the clipboard are stand-ins; nothing of the user is read or changed."""
import asyncio
import io
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from PIL import Image,ImageDraw
import main
import agent
import cutout
import presence
import sfx
main.discover()
suite = sys.modules['jarvis_plugin_comfy_automations']

def person(size=(300,200)):
    image = Image.new('RGB',size,'red')
    ImageDraw.Draw(image).ellipse((100,50,200,150),fill='blue')
    return image

class Pictures(unittest.TestCase):
    def test_ready(self):
        glass = Image.new('RGBA',(40,40),(0,0,0,0))
        self.assertEqual(cutout.ready(glass).getpixel((5,5)),(255,255,255))
        self.assertEqual(max(cutout.ready(Image.new('RGB',(9000,300))).size),cutout.LARGEST)
        with self.assertRaises(ValueError):
            cutout.ready(Image.new('RGB',(5,300)))
        turned = Image.new('RGB',(40,20))
        exif = Image.Exif()
        exif[0x0112] = 6
        out = io.BytesIO()
        turned.save(out,'JPEG',exif=exif)
        self.assertEqual(cutout.ready(Image.open(out)).size,(20,40))
    def test_join(self):
        mask = Image.new('L',(100,100),0)
        ImageDraw.Draw(mask).rectangle((0,0,49,99),fill=255)
        out,share = cutout.join(Image.new('RGB',(400,400),'blue'),mask)
        self.assertEqual((out.size,out.mode),((400,400),'RGBA'))
        self.assertAlmostEqual(share,.5,delta=.02)
        self.assertEqual((out.getpixel((10,10))[3],out.getpixel((390,10))[3]),(255,0))
    def test_flow(self):
        large,plain = cutout.flow(True),cutout.flow(False)
        self.assertNotIn('ImageUpscaleWithModel',[n['class_type'] for n in plain.values()])
        for flow in (large,plain):
            self.assertNotIn('SaveImage',[n['class_type'] for n in flow.values()])          # nothing stays behind in ComfyUI
            for node in flow.values():
                for v in node['inputs'].values():
                    if isinstance(v,list):
                        self.assertIn(v[0],flow)

class Dropzone(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        for p in (patch.object(cutout,'FOLDER',self.folder),patch.object(cutout,'DONE',self.folder/'done')):
            p.start()
            self.addCleanup(p.stop)
    def test_waiting(self):
        for name in ('a.png','a.jpg','b.JPG','note.txt'):
            (self.folder/name).write_bytes(b'x')
        self.assertEqual({p.name for p in cutout.waiting()},{'a.png','a.jpg','b.JPG'})
        self.assertNotEqual(cutout.result(self.folder/'a.png'),cutout.result(self.folder/'a.jpg'))
        cutout.keep(Image.new('RGBA',(9,9)),cutout.result(self.folder/'a.png'))
        self.assertEqual({p.name for p in cutout.waiting()},{'a.jpg','b.JPG'})
        self.assertEqual((self.folder/'a.png').read_bytes(),b'x')               # the original is as it was
        self.assertFalse(list((self.folder/'done').glob('*.part')))

class Tools(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.said,self.sent,self.back,self.copied = [],[],[],[]
        async def send_json(d):
            self.sent.append(d['data'])
        async def announce(text,private=True):
            self.said.append(text)
        here = SimpleNamespace(ws=SimpleNamespace(closed=False,send_json=send_json),task=None,announce=announce)
        async def nothing():
            self.back.append(1)
        self.kept = .4
        async def cut(images,tell,check,save):
            for n,image in enumerate(images):
                await tell(.5,'')
                await asyncio.sleep(.01)
                out = image.resize((image.width*4,image.height*4)).convert('RGBA')
                await save(n,out,self.kept)
        def give(image,number=None):
            if number!=7:
                return False
            self.copied.append(image)
            return True
        self.number = 7
        import comfy_hub
        for p in (patch.object(cutout,'FOLDER',self.folder),patch.object(cutout,'DONE',self.folder/'done'),patch.object(suite,'session',lambda:here),patch.object(suite.comfy(),'give_back',nothing),
                patch.object(cutout,'cut',cut),patch.object(cutout,'give',give),patch.object(cutout,'look',lambda:(self.clip,self.number)),patch.object(suite,'left',lambda:50),patch.object(sfx,'play',lambda n:None),
                patch.object(comfy_hub,'missing',lambda f:[]),patch.object(suite.learned,'show',lambda p:self.sent.append(dict(opened=p.name)))):
            p.start()
            self.addCleanup(p.stop)
        self.clip = person()
    async def done(self):
        if suite.cutting:
            await suite.cutting
        self.assertIsNone(suite.cutting)
        self.assertEqual(self.sent[-1]['share'],None)          # the line on the page goes away
        self.assertTrue(self.back)
    async def test_clipboard(self):
        self.assertIn('cutting out',await suite.process_clipboard())
        self.assertIn('still working',await suite.process_clipboard())
        await self.done()
        self.assertEqual(self.copied[0].size,(1200,800))
        self.assertIn('four times larger',self.said[0])
    async def test_copied_something_else(self):
        self.number = 8
        await suite.process_clipboard()
        await self.done()
        self.assertEqual(self.copied,[])
        self.assertTrue((self.folder/'done'/'clipboard.png').is_file())
    async def test_nothing_to_cut(self):
        self.kept = 0
        await suite.process_clipboard()
        await self.done()
        self.assertEqual(self.copied,[])
        self.assertIn('as it was',self.said[0])
    async def test_empty(self):
        self.clip = None
        self.assertIn('no picture',await suite.process_clipboard())
        self.assertIn('nothing new',await suite.clean_dropzone())
        self.assertIsNone(suite.cutting)
    async def test_dropzone(self):
        person().save(self.folder/'one.png')
        person().save(self.folder/'two.jpg')
        (self.folder/'broken.png').write_bytes(b'no')
        self.assertIn('3 pictures',await suite.clean_dropzone())
        await self.done()
        self.assertEqual({p.name for p in (self.folder/'done').iterdir()},{'one.png','two.jpg.png'})
        self.assertIn('2 pictures are ready',self.said[0])
        self.assertIn('could not open broken.png',self.said[0])
    async def test_stop(self):
        async def slow(*a):
            await asyncio.sleep(30)
        with patch.object(cutout,'cut',slow):
            await suite.process_clipboard()
            await asyncio.sleep(.02)
            self.assertIn('stopped',await suite.stop_cutout())
        self.assertIsNone(suite.cutting)
        self.assertEqual(self.said,[])
    async def test_not_now(self):
        with patch.object(presence,'timing',lambda:True):
            self.assertIn('timer',await suite.process_clipboard())
        with patch.object(suite,'left',lambda:3):
            self.assertIn('memory',await suite.process_clipboard())
    def test_sentences(self):
        for text,tool in (('Process my clipboard','process_clipboard'),('Clean my clipboard','process_clipboard'),('Remove the background from my clipboard','process_clipboard'),('Remove the background','process_clipboard'),
                ('Remove the background of the picture I copied','process_clipboard'),('Cut out the picture on my clipboard','process_clipboard'),('Make my clipboard transparent','process_clipboard'),
                ('Clean the dropzone','clean_dropzone'),('Clean up the drop zone','clean_dropzone'),('Process my dropzone','clean_dropzone'),('Remove the backgrounds of the pictures in the dropzone','clean_dropzone'),
                ('Open the dropzone','open_dropzone'),('Stop the cutout','stop_cutout'),('Cancel the dropzone','stop_cutout')):
            self.assertEqual((agent.direct(text) or ('',))[0],tool,text)
        for text in ('Cut him out','Cut out the car','Mask out the car','Clean my desktop','Cut dead air','Stop','What is on my clipboard?','Remove the theme','Copy that','Clean the photos folder'):
            self.assertNotIn((suite.parse(text) or ('',))[0],suite.CUTS,text)

if __name__=='__main__':
    unittest.main()
