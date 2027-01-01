"""Documents. Everything is made up here; the models are stand-ins, and no folder of the user is looked at."""
import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image,ImageDraw
import main
import agent
import doc_reader as reader
import eyes
import presence
import visual
main.discover()
suite = sys.modules['jarvis_plugin_comfy_automations']

def pdf(path,pages,title=''):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_pdf import PdfPages
    with matplotlib.rc_context({'pdf.fonttype':42}),PdfPages(path,metadata=dict(Title=title or 'Test')) as out:
        for text in pages:
            f = Figure((8.3,11.7))
            f.text(.1,.5,text,fontsize=11)
            out.savefig(f)
    return path

def scan(path,pages=1):
    images = []
    for _ in range(pages):
        im = Image.new('RGB',(600,800),'white')
        ImageDraw.Draw(im).text((50,50),'scanned words',fill='black')
        images.append(im)
    images[0].save(path,save_all=True,append_images=images[1:])
    return path

class Files(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.down,self.desk = self.folder/'Downloads',self.folder/'Desktop'
        self.down.mkdir(); self.desk.mkdir()
        self.asked,self.seen = [],[]
        async def think(prompt,form,most=700):
            self.asked.append(prompt)
            if 'facts' in form['properties']:
                return dict(facts=['A fact on page 1.'])
            if 'found' in form['properties']:
                return self.reply
            return dict(title='Power bill',summary='You must pay **450 kroner**.',points=['Due 3 January.','Sent by Test Power.'])
        async def see(image):
            self.seen.append(image.size)
            return 'words from the picture model'
        self.reply = dict(found=True,answer='It is due on 3 January.')
        reader.forget()
        for p in (patch.object(reader,'places',lambda:[self.down,self.desk]),patch.object(reader,'think',think),patch.object(reader,'see',see),
                patch.object(reader.learned,'standard',lambda n:dict(downloads=self.down,desktop=self.desk)[n]),
                patch.object(reader.learned,'find',lambda t,files=False:([p for f in (self.down,self.desk) for p in f.iterdir() if t.lower() in p.name.lower()],3))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(reader.forget)
    async def test_pdf(self):
        path = pdf(self.down/'bill.pdf',['Total 450 kroner to pay for November to Test Power','Due on 3 January by bank transfer to the account'])
        doc = await reader.read(path)
        self.assertEqual((len(doc.pages),doc.looked,self.seen),(2,[],[]))
        self.assertIn('450 kroner',doc.pages[0])
        got = await reader.summary(doc)
        self.assertEqual(got['summary'],'You must pay 450 kroner.')
        self.assertIn('[page 2]',self.asked[0])
        self.assertEqual(await reader.answer(doc,'when is it due'),'It is due on 3 January. That is on page 2.')
        self.reply = dict(found=True,answer='It is 450 kroner.')
        self.assertEqual(await reader.answer(doc,'what is the total'),'It is 450 kroner. That is on page 1.')
        self.reply = dict(found=True,answer='Yes.')
        self.assertEqual(await reader.answer(doc,'x'),'Yes.')                      # no page when that is not clear
        self.reply = dict(found=False,answer='Maybe 5')
        self.assertIn('did not find',await reader.answer(doc,'x'))
    async def test_scan(self):
        doc = await reader.read(scan(self.down/'scan.pdf',14))
        self.assertEqual((len(self.seen),doc.left),(reader.LOOKS,2))
        got = await reader.summary(doc)
        self.assertIn('2 pages I did not read',got['note'])
        self.assertIn('check numbers',got['note'])
    async def test_other_kinds(self):
        from docx import Document
        d = Document()
        d.add_paragraph('Hello from Word')
        t = d.add_table(1,2)
        t.cell(0,0).text,t.cell(0,1).text = 'Rent','9000'
        d.save(self.down/'a.docx')
        self.assertIn('Rent | 9000',(await reader.read(self.down/'a.docx')).pages[0])
        (self.down/'n.txt').write_text('æøå here',encoding='utf-8')
        self.assertEqual((await reader.read(self.down/'n.txt')).pages,['æøå here'])
        Image.new('RGB',(3000,900)).save(self.down/'p.png')
        self.assertEqual((await reader.read(self.down/'p.png')).looked,[1])
        for name,data in (('bad.pdf',b'nothing'),('bad.png',b'nothing'),('bad.docx',b'nothing'),('empty.txt',b'  '),('run.exe',b'MZ')):
            (self.down/name).write_bytes(data)
            with self.assertRaises(reader.Problem,msg=name):
                await reader.read(self.down/name)
    async def test_password(self):
        from pypdf import PdfReader,PdfWriter
        w = PdfWriter(clone_from=PdfReader(pdf(self.down/'x.pdf',['Some words here'])))
        w.encrypt('made-up',algorithm='RC4-128')
        w.write(self.down/'locked.pdf')
        with self.assertRaisesRegex(reader.Problem,'password'):
            await reader.read(self.down/'locked.pdf')
    async def test_seizure_log_stays_out(self):
        by_name = pdf(self.down/'Seizure log 2026-01-01 10.00.pdf',['made up'],'Seizure log')
        renamed = pdf(self.down/'for the doctor.pdf',['made up'],'Seizure log')
        for p in (by_name,renamed):
            with self.assertRaisesRegex(reader.Problem,'seizure log'):
                await reader.read(p)
        self.assertIsNone(reader.newest())
        self.assertEqual((self.asked,self.seen),([],[]))
    def test_newest(self):
        for n,(folder,name) in enumerate(((self.down,'old.pdf'),(self.desk,'photo.png'),(self.down,'setup.exe'))):
            (folder/name).write_bytes(b'x')
            os.utime(folder/name,(time.time()+n*100,)*2)
        self.assertEqual(reader.newest().name,'photo.png')
        self.assertEqual(reader.newest(reader.PDF).name,'old.pdf')
        self.assertEqual(reader.newest(where=self.down).name,'old.pdf')
    def test_long(self):
        doc = reader.Doc('long.pdf',[f'Page about topic{n} and nothing else. '*40 for n in range(120)])
        self.assertEqual(len(reader.spread(reader.pieces(doc),reader.PARTS)),reader.PARTS)
        got = reader.about(doc,'what about topic77')
        self.assertIn('topic77 ','\n'.join(got))
        self.assertLess(sum(map(len,got)),reader.PART*1.5)
        self.assertIn('[page 33]','\n'.join(reader.about(doc,'what is on page 33')))
    async def test_long_summary(self):
        doc = reader.Doc('long.pdf',['Words. '*1500 for _ in range(20)])
        got = await reader.summary(doc)
        self.assertEqual(len(self.asked),reader.PARTS+1)
        self.assertIn('It is long',got['note'])

    # ---- the tools ----
    def listen(self):
        self.said,self.cards = [],[]
        async def announce(text,private=True):
            self.said.append((text,private))
        async def send_json(d):
            pass
        async def emit(kind,data):
            self.cards.append((kind,data))
        here = SimpleNamespace(ws=SimpleNamespace(closed=False,send_json=send_json),task=None,announce=announce)
        p = patch.object(suite,'session',lambda:here)
        p.start()
        self.addCleanup(p.stop)
        token = visual.out.set(emit)
        self.addCleanup(lambda:(visual.out.reset(token),setattr(visual,'current',None),setattr(eyes,'pending',None)))
    async def settle(self):
        while suite.reading:
            with __import__('contextlib').suppress(asyncio.CancelledError):
                await suite.reading
            await asyncio.sleep(0)
    async def test_asks_first(self):
        self.listen()
        pdf(self.down/'bill.pdf',['Total 450 kroner to pay for November to Test Power'])
        for tool in (lambda:suite.open_document('newest',kind='pdf'),lambda:suite.read_document(),lambda:suite.read_document('bill'),lambda:suite.open_document('named',name='bill')):
            self.said.clear()
            await tool()
            await self.settle()
            self.assertEqual(self.said,[('Shall I read bill.pdf in Downloads?',True)])
            self.assertEqual((self.asked,reader.now_open()),([],None))            # nothing was read
            self.assertEqual(eyes.pending['question'],self.said[0][0])
        self.said.clear()
        self.assertEqual(await eyes.pending['run'](None),'I am reading it.')
        await self.settle()
        self.assertIn('450 kroner',self.said[0][0])
        self.assertTrue(all(private for _,private in self.said))                  # never through a voice on the internet
        card = next(d for k,d in self.cards if k=='visualizer')
        self.assertEqual((card['title'],len(card['points'])),('Power bill',2))
        self.assertTrue(card['items'][0]['picture'].startswith('/9j/'))             # the first page
        self.said.clear()
        self.assertNotIn('January',await suite.ask_document('when is it due'))
        await self.settle()
        self.assertIn('3 January',self.said[0][0])
        self.assertIn('put the document away',await suite.close_document())
        self.assertIn('no document open',await suite.ask_document('when is it due'))
    async def test_own_path(self):
        self.listen()
        path = pdf(self.down/'bill.pdf',['Total 450 kroner to pay for November to Test Power'])
        self.assertEqual(await suite.open_document('path',name=str(path)),'I am reading it.')
        await self.settle()
        self.assertIsNotNone(reader.now_open())
    async def test_not_now(self):
        self.listen()
        with patch.object(presence,'timing',lambda:True):
            self.assertIn('timer',await suite.open_document('newest'))
        self.assertIsNone(suite.reading)
    async def test_stop(self):
        self.listen()
        async def slow(*a):
            await asyncio.sleep(30)
        with patch.object(reader,'read',slow):
            await suite.open_document('path',name='C:\\x.pdf')
            await asyncio.sleep(.02)
            self.assertIn('stopped',await suite.close_document())
        self.assertEqual((suite.reading,self.said),(None,[]))

class Words(unittest.TestCase):
    def tearDown(self):
        reader.forget()
    def test_closed(self):
        reader.forget()
        for text,want in (('Read the newest PDF','newest'),('Read this document','newest'),('Read my latest download','newest'),('Summarize the PDF I just downloaded','newest'),('Read the document on my desktop','newest'),
                ('Summarise the newest picture in Downloads','newest'),('Hey Maya, read me the latest invoice please','newest'),('Read the file called power bill','named'),('Read power bill.pdf','named'),
                ('Summarize C:\\Users\\x\\Downloads\\a b.pdf','path')):
            got = agent.direct(text)
            self.assertEqual((got[0],got[1]['what']) if got else None,('open_document',want),text)
        self.assertEqual(agent.direct('Close the document')[0],'close_document')
        for text in ('Read this page','Read my mail','Read the news','What does the letter say','What is in the picture','Read my newest mail','What does it say about the price','Read this','Summarize this video','Summarize the page',
                'Read the chat','What is on page 2','Close the webcam','Explain the plan','Stop','Read the seizure log'):
            self.assertNotIn((suite.parse(text) or ('',))[0],suite.DOCS,text)
    def test_open(self):
        reader.open_doc = reader.Doc('a.pdf',['x'],when=time.monotonic())
        for text in ('What does the document say about the price?','When is the invoice due?','In the document, who signed it?','Ask the PDF what the total is','What does it say about the price?','What is on page 2?','Is there a deadline in that letter?'):
            self.assertEqual((agent.direct(text) or ('',))[0],'ask_document',text)
        for text in ('What time is it','What is the weather','Pause the music','She has a seizure','Set a timer for 5 minutes','Open the document folder','What is on my screen','When is my next meeting'):
            self.assertNotEqual((suite.parse(text) or ('',))[0],'ask_document',text)
        reader.open_doc.when -= reader.KEEP+1
        self.assertIsNone(suite.parse('When is the invoice due?'))
        self.assertIsNone(reader.open_doc)

if __name__=='__main__':
    unittest.main()
