"""3D pictures: depth from the model, more pictures, and what happens without them. No internet: Wikipedia is a stand-in."""
import asyncio
import base64
import io
import sys
import unittest
from unittest.mock import AsyncMock,patch
from PIL import Image,ImageDraw
import agent
import fetching
import registry
import team
import visual

registry.discover()
plugin = sys.modules['jarvis_plugin_picture_space']

def picture(back='white',size=(480,360)):
    image = Image.new('RGB',size,back)
    ImageDraw.Draw(image).ellipse((150,80,330,290),fill=(150,60,30))
    out = io.BytesIO()
    image.save(out,'JPEG')
    return base64.b64encode(out.getvalue()).decode()

class Space(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.said = []
        async def emit(kind,data): self.said.append((kind,data))
        visual.current = None
        visual.out.set(emit)
        plugin.loose = False
        self.addCleanup(lambda:(visual.out.set(None),setattr(visual,'current',None),setattr(plugin,'loose',False)))
        for p in (patch.object(visual.sfx,'play'),patch.dict('os.environ',SPACE_3D='1')):
            p.start();self.addCleanup(p.stop)

    async def ready(self):
        while plugin._jobs: await asyncio.sleep(.02)

    @unittest.skipUnless(plugin.MODEL.is_file(),'the depth model is not installed')
    def test_a_product_on_white_is_cut_out(self):
        found = plugin.relief(picture())
        self.assertTrue(found['front'] and found['cut'])
        shape = Image.open(io.BytesIO(base64.b64decode(found['map'])))
        self.assertEqual(shape.size,(400,300))
        self.assertGreater(shape.getpixel((200,155))[1],240)
        self.assertLess(shape.getpixel((20,20))[1],10)

    async def test_a_card_gets_depth_and_others_stay_as_they_were(self):
        with patch.object(plugin,'relief',return_value=dict(map='x',bg='y',front=True,cut=False)):
            number = await visual.show('card','Sample',[visual.item('Sample',picture=picture())])
            await self.ready()
            self.assertEqual([k for k,_ in self.said],['visualizer','space'])
            self.assertEqual((self.said[1][1]['id'],self.said[1][1]['n']),(number,0))
            self.said.clear()
            await visual.show('card','Words only',[visual.item('Words')])
            await visual.show('card','Loading',[visual.item('Later',picture=picture())],loading=True)
            await self.ready()
            self.assertEqual([k for k,_ in self.said],['visualizer']*2)

    async def test_nothing_during_a_game_or_after_an_error(self):
        with patch.object(team,'gaming',True),patch.object(plugin,'relief') as relief:
            await visual.show('card','Sample',[visual.item('Sample',picture=picture())])
            await self.ready()
            relief.assert_not_called()
        with patch.object(plugin,'relief',side_effect=RuntimeError('broken')):
            self.assertTrue(await visual.show('card','Sample',[visual.item('Sample',picture=picture())]))
            await self.ready()
        self.assertEqual([k for k,_ in self.said],['visualizer']*2)

    async def test_more_pictures(self):
        rows = [dict(title=f'Sample {i}',by='Someone, CC0',image=f'https://example.com/{i}.jpg') for i in range(8)]
        async def look(query): return dict(title='Red panda',text='An animal.',url='https://en.wikipedia.org/wiki/Red_panda',picture=picture())
        with patch.object(visual,'look_for',look),patch.object(plugin,'candidates',return_value=rows),patch.object(fetching,'picture',return_value=picture()),patch.object(plugin,'relief',return_value=None):
            self.assertIn('Red panda',await visual.picture_card('red panda'))
            await self.ready()
            sent = [d['pictures'][0] for k,d in self.said if k=='space' and 'pictures' in d]
            self.assertEqual([p['title'] for p in sent],[f'Sample {i}' for i in range(5)])
            self.assertEqual(agent.direct('Put the pictures away')[0],'put_pictures_away')
            await registry.tools['put_pictures_away'][2]()
            self.assertEqual(self.said[-1],('space',dict(clear=True)))
            self.assertNotEqual((agent.direct('Remove the pictures') or ('',))[0],'put_pictures_away')

    async def test_a_closed_card_gets_nothing(self):
        async def candidates(*a): return []
        with patch.object(plugin,'relief',side_effect=lambda d:setattr(visual,'current',None)):
            await visual.show('card','Sample',[visual.item('Sample',picture=picture())])
            await self.ready()
        self.assertEqual([k for k,_ in self.said],['visualizer'])

    def test_look_up(self):
        with patch.object(plugin,'saved',return_value=False):
            for text,query in (('look up nissan skyline gt-r','nissan skyline gt-r'),('look up dog pictures','dog'),('Find dog pictures.','dog'),('can you look up the Eiffel Tower for me','Eiffel Tower')):
                self.assertEqual(agent.direct(text),('look_up_3d',dict(query=query)),text)
            for text in ('look up pictures of dogs','find pictures of dogs'):
                self.assertEqual(agent.direct(text),('show_picture',dict(query='dogs')),text)
            for text in ('look up the weather','look up my emails','look up how to change a tire','look up nissan skyline on google','look up the price of rtx 5090','look up flights to oslo','look up it',
                         'find my dog pictures','find pictures in my downloads folder','show me the pictures','show me more pictures','look up cats on youtube','look up the latest news about cars'):
                self.assertNotEqual((agent.direct(text) or ('',))[0],'look_up_3d',text)
        with patch.object(plugin,'saved',return_value=True):
            self.assertNotEqual((agent.direct('look up Sample Person') or ('',))[0],'look_up_3d')

    async def test_the_page_is_fetched_once(self):
        asked = []
        async def wiki(query):
            asked.append(query)
            return dict(title='Red panda',text='A sample.',image='https://upload.wikimedia.org/a.jpg',url='https://en.wikipedia.org/wiki/Red_panda')
        async def gallery(*a): pass
        with patch.object(visual,'wiki',wiki),patch.object(plugin.fetching,'picture',side_effect=['',picture()]),patch.object(plugin,'gallery',gallery):
            await plugin.look_up_3d('red panda')
            await self.ready()
        self.assertEqual(asked,['red panda'])
        self.assertTrue([d for k,d in self.said if k=='visualizer'][-1]['items'][0]['picture'])

    async def test_what_wikipedia_does_not_know(self):
        async def card(query): return 'card '+query
        async def answer(query): return 'web '+query
        def page(title,image='https://upload.wikimedia.org/a.jpg'):
            async def wiki(query): return title and dict(title=title,text='',image=image,url='')
            return wiki
        spec = registry.tools['web_answer']
        with patch.object(visual,'picture_card',card),patch.dict(registry.tools,web_answer=(spec[0],spec[1],answer)):
            for title,image,said in (('Nissan Skyline GT-R','x','card Nissan Skyline GT-R'),('Prince Motor Company','x','web nissan skyline gt-r'),('Nissan Skyline GT-R','','web nissan skyline gt-r'),('','','web nissan skyline gt-r')):
                with patch.object(visual,'wiki',page(title,image)):
                    self.assertEqual(await plugin.look_up_3d('nissan skyline gt-r'),said)

    def test_which_pictures(self):
        def page(name,w=900,h=700,mime='image/jpeg'):
            return dict(title='File:'+name,imageinfo=[dict(width=w,height=h,mime=mime,thumburl='https://upload.wikimedia.org/'+name,extmetadata=dict(Artist=dict(value='<a href="x">Ann</a>'),LicenseShortName=dict(value='CC0')))])
        names = {'File:First.jpg':'','File:Range map.png':'Distribution','File:Drawing.jpg':'A drawing of a panda','File:Tree.jpg':'A panda in a tree','File:Tiny.jpg':'panda'}
        pages = [page('Drawing.jpg'),page('Tree.jpg'),page('Tiny.jpg',90,90)]
        with patch.object(plugin,'article',return_value=names),patch.object(plugin,'info',side_effect=lambda host,**k:pages if 'titles' in k else []):
            found = plugin.candidates('red panda','https://en.wikipedia.org/wiki/Red_panda')
        self.assertEqual([f['title'] for f in found],['A panda in a tree','A drawing of a panda'])
        self.assertEqual(found[0]['by'],'Ann, CC0')

if __name__=='__main__':
    unittest.main()
