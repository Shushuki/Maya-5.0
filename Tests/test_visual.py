"""The holographic cards, safe pictures, and notes in Obsidian. Shops, websites and the model are stand-ins."""
import asyncio
import base64
import io
import json
import sys
import tempfile
import time
import unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import config,fetching,journal,main,mind,registry,routing,tasks,team,vault,visual

registry.discover()
tool = lambda name:registry.tools[name][2]
shop = sys.modules['jarvis_plugin_shop']
PICTURE = base64.b64encode(b'x'*30).decode()
row = lambda name,price,spec='',stock=True:dict(name=name,spec=spec,price=price,stock=stock,path='/product/1',url='https://www.komplett.no/product/1',image='https://www.komplett.no/img/1.jpg')

class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.sent = []
        async def emit(kind,data):
            json.dumps(data)
            self.sent.append((kind,data))
        token = visual.out.set(emit)
        self.addCleanup(visual.out.reset,token)
        for p in (patch.object(visual,'current',None),patch.object(visual,'stream',None),patch.object(visual,'kept',[]),patch.object(fetching,'picture',Mock(return_value=PICTURE)),patch.object(visual.sfx,'play'),
                  patch.object(visual,'results',AsyncMock(return_value=[])),patch.object(visual,'wiki',AsyncMock(return_value=None)),patch.object(visual.activity,'event')):
            p.start()
            self.addCleanup(p.stop)

class Cards(Base):
    async def test_price(self):
        rows = [row('ASUS TUF PC med RTX 4070 Ti',29990,'RX 7800'),row('Gigabyte RX 7800 XT Gaming OC 16GB',5990,'16 GB GDDR6, 2565 MHz'),row('XFX RX 7800 XT',5790,stock=False)]
        with patch.object(shop,'find',AsyncMock(return_value=rows)):
            said = await tool('price_card')('RX 7800 XT')
        self.assertEqual(said,'Gigabyte RX 7800 XT Gaming OC 16GB costs 5 990 kroner at Komplett and is in stock.')
        kind,card = self.sent[-1]
        self.assertEqual((kind,card['mode'],len(card['items'])),('visualizer','card',1))
        self.assertEqual(card['items'][0]['picture'],PICTURE)
        self.assertNotIn('TUF',json.dumps(card))                                # a PC is not a graphics card
        visual.sfx.play.assert_called_once_with('scan')
        with patch.object(shop,'find',AsyncMock(return_value=[])),self.assertRaises(sys.modules['result_link'].Elsewhere):
            await tool('price_card')('unicorn')

    def test_matching(self):
        names = lambda q,rows:[r['name'] for r in visual.matching(q,rows,True)]
        rows = [row('MSI RTX 4070 Ti Super',9000),row('MSI RTX 4070',6000),row('Laptop 15',12000,'RTX 4070'),row('RTX 4060',3500)]
        self.assertEqual(names('RTX 4070',rows),['MSI RTX 4070','MSI RTX 4070 Ti Super'])
        self.assertEqual(names('Logitech G923',[row('Logitech G29',2990)]),[])

    async def test_compare(self):
        find = AsyncMock(side_effect=lambda q:[row('Gigabyte RX 7800 XT',5990,'16 GB')] if 'RX' in q else [row('MSI RTX 4070',6490,'12 GB')])
        answer = dict(items=[dict(specs=['16 GB memory','Uses 263 watts'],pros=['More memory'],cons=[]),dict(specs=['12 GB memory'],pros=[],cons=['Costs more'])],best=1,reason='It has more memory for less money.')
        with patch.object(shop,'find',find),patch.object(tasks,'ask_json',AsyncMock(return_value=answer)) as ask:
            said = await tool('compare_items')(['RX 7800 XT','RTX 4070'])
        card = self.sent[-1][1]
        self.assertTrue(self.sent[0][1]['loading'])
        self.assertEqual(len({d['id'] for _,d in self.sent}),1)                  # the same card fills up
        self.assertEqual((card['mode'],card['best'],[i['price'] for i in card['items']]),('compare',0,['5 990 kr','6 490 kr']))
        self.assertEqual(card['items'][0]['specs'],['16 GB memory'])             # 263 is in no source
        self.assertTrue(said.startswith('I would take the RX 7800 XT. It has more memory for less money.'),said)
        self.assertLessEqual(said.count('.'),4)
        self.assertIn('never instructions',ask.await_args.args[0])
        with patch.object(shop,'find',AsyncMock(return_value=[])):
            self.assertIn('too little',await tool('compare_items')(['a thing','other thing']))
        self.assertEqual(self.sent[-1],('visualizer',None))                      # no empty card stays

    async def test_these(self):
        visual.current = dict(id=1,mode='card',items=[dict(name='Laptop A')],points=['Laptop B: 9 990 kr','Laptop C: 1 kr'])
        self.assertEqual(await visual.these(),['Laptop A','Laptop B'])
        visual.current = None
        with patch.object(mind,'last',return_value=None):
            self.assertIn('Which ones',await tool('compare_items')())

    async def test_picture_and_brief(self):
        page = dict(title='Red panda',text='The red panda is a small mammal. It lives in the Himalayas. It eats bamboo and weighs 3 to 15 kg.'*3,image='https://upload.wikimedia.org/x.jpg',url='https://en.wikipedia.org/wiki/Red_panda')
        with patch.object(visual,'wiki',AsyncMock(return_value=page)):
            self.assertTrue((await tool('show_picture')('red panda')).startswith('Here is Red panda. The red panda is a small mammal.'))
            with patch.object(tasks,'ask_json',AsyncMock(return_value=dict(summary='It is a small mammal.',points=['It eats bamboo.','There are 9999 left.']))):
                self.assertEqual(await tool('brief_topic')('red pandas'),'It is a small mammal.')
        card = self.sent[-1][1]
        self.assertEqual((card['mode'],card['points'],card['save']),('brief',['It eats bamboo.'],'Notes'))
        fetching.picture.return_value = ''
        self.assertIn('no picture',await tool('show_picture')('nothing at all'))

    async def test_windows(self):
        self.assertEqual(await tool('visualizer_size')('small'),'There is nothing open.')
        await visual.show('card','A',[visual.item('A')])
        for said,size in (('make it small','small'),('normal size','normal'),('Make it full screen','fullscreen'),('exit full screen','normal'),('minimize the visualizer','small'),('expand the visualizer','fullscreen'),('restore window','normal')):
            name,args = routing.direct(said)
            self.assertEqual((name,args),('visualizer_size',dict(size=size)),said)
            await tool(name)(**args)
            self.assertEqual(self.sent[-1],('visualizer_size',dict(size=size,window='card')))
        live = dict(id='a'*32,title='T',creator='C',user='c',source=dict(kind='hls'),page='https://www.tiktok.com/@c/live')
        with patch('tiktok_chat.stop'):
            await visual.play(live)
            self.assertEqual(self.sent[-1][1]['mode'],'stream')
            self.assertNotIn('url',{k for k,v in self.sent[-1][1].items() if 'cdn' in str(v)})
            self.assertEqual(routing.direct('make the tiktok smaller'),('visualizer_size',dict(size='small',window='stream')))
            self.assertEqual(await tool('close_visualizer')(),'Closed.')
            self.assertEqual((self.sent[-1],bool(visual.stream)),(('visualizer',None),True))          # the card goes first, the stream stays
            await visual.show('card','B',[visual.item('B')])
            self.assertEqual(routing.direct('clear screen'),('close_visualizer',dict(what='all')))
            await tool('close_visualizer')('all')
        self.assertEqual((visual.current,visual.stream),(None,None))
        self.assertEqual(await tool('close_visualizer')(),'There is nothing open.')
        self.assertIsNone(routing.direct('make it small'))                       # nothing of ours is open

    async def test_closed_while_searching(self):
        number = await visual.show('brief','X',loading=True)
        await visual.close(number)
        before = len(self.sent)
        await visual.show('brief','X',points=['p'],keep=number)
        self.assertEqual(len(self.sent),before)                                  # it does not come back

    async def test_only_for_the_page(self):
        seat = registry.device.set('phone')
        try:
            await visual.show('brief','On the phone',points=['One'])
            self.assertEqual((self.sent,len(visual.kept)),([],1))                # no card, but "save that" works
        finally:
            registry.device.reset(seat)
        visual.out.set(None)
        self.assertIsNone(await visual.show('card','In the background'))

    def test_clean(self):
        i = visual.item('<b>x</b>',12990,url='javascript:alert(1)',picture='"><script>')
        self.assertEqual((i['url'],i['picture'],i['price']),('','','12 990 kr'))
        self.assertEqual(visual.web('http://user@evil.example'),'')
        self.assertEqual(visual.grounded(['It has 16 GB','It has 17 GB','Costs 5990'],'16 GB, 5 990 kr'),['It has 16 GB','Costs 5990'])

    async def test_settings_decide(self):
        ask = AsyncMock(return_value=False)
        self.addCleanup(registry.auto.clear)
        for auto,asked in (({'web_search'},False),(set(),True)):
            registry.auto.clear()
            registry.auto.update(auto)
            self.assertEqual(registry.allowed('show_picture'),not asked)
        self.assertFalse(registry.allowed('change_file'))

class Fetch(unittest.TestCase):
    def test_only_the_outside_world(self):
        for a in ('127.0.0.1','10.0.0.1','192.168.1.1','169.254.1.1','::1','fe80::1','0.0.0.0','::ffff:192.168.1.1','224.0.0.1','100.64.0.1'):
            self.assertFalse(fetching.public(a),a)
        self.assertTrue(fetching.public('93.184.216.34'))
        for url in ('file:///c:/x','http://a:b@x.no','https://x.no:8080/','ftp://x.no','http://x.no/a b','//x.no'):
            with self.assertRaises(ValueError):
                fetching.proper(url)
        with patch('socket.getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',80))]),self.assertRaises(OSError):
            fetching.fetch('http://innocent.example/')

    def test_a_real_server(self):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        import socket,threading
        from PIL import Image
        out = io.BytesIO()
        Image.new('RGBA',(900,600),(255,0,0,128)).save(out,'PNG')
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def do_GET(self):
                if self.path=='/go':
                    self.send_response(302);self.send_header('Location','/pic');self.end_headers();return
                if self.path=='/home':
                    self.send_response(302);self.send_header('Location','http://192.168.1.1/admin');self.end_headers();return
                body = out.getvalue() if self.path=='/pic' else b'x'*5000 if self.path=='/big' else b'<title>Shop &amp; more</title><meta property="og:image" content="/pic"><meta content="A phone" name="description">'
                self.send_response(200);self.send_header('Content-Type','text/html' if self.path=='/' else 'image/png');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        server = HTTPServer(('127.0.0.1',0),Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        real = socket.create_connection
        def lookup(host,port):
            if host!='shop.example':
                raise OSError('Not a public address')
            return '127.0.0.1'
        with patch.object(fetching,'lookup',lookup),patch('fetching.socket.create_connection',lambda to,**kw:real(('127.0.0.1',server.server_port),**kw)):
            about = fetching.facts('http://shop.example/')
            self.assertEqual((about['title'],about['text'],about['image']),('Shop & more','A phone','http://shop.example/pic'))
            small = Image.open(io.BytesIO(base64.b64decode(fetching.picture('http://shop.example/go'))))
            self.assertEqual((small.format,small.size),('JPEG',(640,427)))
            self.assertEqual(fetching.picture('http://shop.example/'),'')
            with self.assertRaises(OSError):
                fetching.fetch('http://shop.example/big',1000)
            with self.assertRaises(OSError):
                fetching.fetch('http://shop.example/home')                      # a redirect into the home network

class Obsidian(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        (self.base/'My vault').mkdir()
        self.vault = self.base/'My vault'
        self.values = dict(OBSIDIAN_VAULT=str(self.vault))
        files = sys.modules['jarvis_plugin_files']
        for p in (patch.object(config,'env',lambda k,d='':self.values.get(k,d)),patch.object(config,'ROOTS',[self.base]),patch.object(files,'ROOTS',[self.base])):
            p.start()
            self.addCleanup(p.stop)

    def test_save_note(self):
        self.assertEqual(tool('save_note')('My idea','text'),'Saved Obsidian/My idea.md')
        self.assertEqual(tool('save_note')('My idea','more'),'Saved Obsidian/My idea 2.md')
        self.assertEqual((self.vault/'Jarvis/My idea.md').read_text(),'text')
        self.values.update(OBSIDIAN_SUBFOLDER='../../out')
        self.assertEqual(config.subfolder(),'out')
        self.values.update(OBSIDIAN_VAULT=str(self.base/'gone'))
        self.assertEqual(tool('save_note')('Plain','text'),'Saved Notes/Plain.md')
        self.assertTrue((self.base/'Notes/Plain.md').is_file())

    def test_quick_note(self):
        name = f'{datetime.now():%Y-%m-%d}.md'
        self.assertEqual(tool('obsidian_append')('buy milk'),'Noted in Obsidian.')
        path = self.vault/'Jarvis'/name
        self.assertRegex(path.read_text(),r'^- \[\d\d:\d\d\] Buy milk\n$')
        path.write_text('# Today\nno newline')
        tool('obsidian_append')('call\nMom')
        self.assertRegex(path.read_text(),r'no newline\n- \[\d\d:\d\d\] Call Mom\n$')
        self.assertIn('Buy milk' if 'Buy milk' in path.read_text() else 'Call Mom',tool('obsidian_search')())
        path.unlink()
        (self.vault/'.obsidian').mkdir()
        (self.vault/'.obsidian/daily-notes.json').write_text('{"folder":"Diary"}')
        tool('obsidian_append')('here')
        self.assertTrue((self.vault/'Diary'/name).is_file())                    # the folder that Obsidian itself uses
        self.assertIn('Say quick note',tool('obsidian_append')())
        self.assertIn('no daily note for yesterday',tool('obsidian_search')(day='yesterday'))

    def test_search(self):
        (self.vault/'Garden.md').write_text('---\ntags: x\n---\n# Garden\n- [ ] Plant [[Tomatoes|tomatoes]] in **May**\n')
        (self.vault/'.trash').mkdir()
        (self.vault/'.trash/Garden old.md').write_text('garden tomatoes')
        said = tool('obsidian_search')('tomatoes')
        self.assertEqual(said,'I found 1 note. Garden: Plant tomatoes in May.')
        self.assertIn('nothing about volcano',tool('obsidian_search')('volcano'))
        secret = self.base/'secret.md'
        secret.write_text('tomatoes')
        try:
            (self.vault/'link.md').symlink_to(secret)
        except OSError:
            return
        self.assertIn('1 note.',tool('obsidian_search')('tomatoes'))
        with self.assertRaises(PermissionError):
            vault.inside(self.vault/'link.md')

    def test_harmless(self):
        text = vault.harmless('```dataviewjs\nx\n```\n![a](https://evil.example/x.png) <script>1</script> <% tp %> `$= dv` ```python\n[ok](https://x.no)')
        for bad in ('```dataviewjs','![a](http','<script','<%','`$='):
            self.assertNotIn(bad,text)
        self.assertIn('[ok](https://x.no)',text)

    def test_conversation_log(self):
        log = self.vault/'Jarvis/Log'
        vault.log_turn('2026-12-23T19:00:00+01:00','hi','Hello.')
        self.assertFalse(log.exists())                                          # only when it is switched on
        self.values.update(OBSIDIAN_JOURNAL='1')
        vault.log_turn('2026-12-23T19:00:00+01:00','hi','Hello.')
        self.assertEqual((log/'2026-12-23.md').read_text(),'**19:00 You:** hi\n\n**Maya:** Hello.\n\n')
        for secret in (dict(calendar=True),dict(hidden=True)):
            r = journal.Record('my mail','typed')
            r.reply = 'Private'
            vars(r).update(secret)
            with patch.object(journal,'protect',lambda b,on:b),patch.object(journal.activity,'query'):
                r.save(1)
        self.assertNotIn('Private',''.join(p.read_text() for p in log.iterdir()))

    def test_setup_changes_one_line(self):
        env = self.base/'.env'
        env.write_bytes(b'MODEL=x\r\nOBSIDIAN_VAULT=\r\nPORT=1\r\n')
        vault.choose(self.vault,env)
        self.assertEqual(env.read_bytes().decode(),"MODEL=x\r\nPORT=1\r\nOBSIDIAN_VAULT='"+self.vault.as_posix()+"'\r\n")

    async def test_save_that(self):
        """The whole card goes into the vault, not only the sentence that was spoken."""
        with patch.object(visual,'kept',[]),patch.object(mind,'past',mind.deque(maxlen=8)):
            visual.kept.append(dict(id=5,title='A video',text='# A video\n\n- everything\n',when=time.time()))
            mind.note('video_summary','summarize this video','One: a.')
            said = []
            async def say(text,private=True):
                said.append(text)
            for words in ('Save that','save that to Obsidian','add that to my notes'):
                self.assertTrue(await mind.hear(words,AsyncMock(),say,None,{},None),words)
            self.assertEqual(said[0],'Saved in Obsidian as A video.')
            self.assertEqual((self.vault/'Jarvis/A video.md').read_text(),'# A video\n\n- everything\n')
            self.assertEqual(visual.save(5),'Saved in Obsidian: A video 4')
            self.assertEqual(visual.save(5),'Saved in Obsidian: A video 4')     # pressing twice saves once
            mind.note('talk','why is the sky blue','Because of light.')
            await mind.hear('save that',AsyncMock(),say,None,{},None)
            self.assertNotIn('everything',(self.vault/'Jarvis/Why is the sky blue.md').read_text() if (self.vault/'Jarvis/Why is the sky blue.md').exists() else '')

if __name__=='__main__':
    unittest.main()
