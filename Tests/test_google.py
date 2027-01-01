"""Google tab commands: phrases, handoff to the model, and helper behaviour with several tabs."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,agent,registry,result_link,routing

registry.discover()

class GooglePhrases(unittest.TestCase):
    def check(self,action,text,where,*phrases):
        want=dict(action=action,where=where,**(dict(text=text) if text else {}))
        for s in phrases:
            self.assertEqual(routing.direct(s),('firefox_page',want),s)

    def test_search(self):
        self.check('google','red shoes','page','Search for red shoes','Hey Maya, search for red shoes please')
        self.check('google','red shoes','web','Search the web for red shoes')
        self.check('google','red shoes','any','Google red shoes','Search Google for red shoes','Search on Google for red shoes','Search red shoes on Google',
            'Can you search for red shoes on Google?','Go to Google and search for red shoes','Open Google and type red shoes and press enter',
            'Type red shoes in Google and hit enter','Type red shoes into the Google search bar, then press enter',
            'Open Firefox, go to Google and search for red shoes','Google, search for red shoes','Look up red shoes on Google',
            'Click on the Google search bar and type red shoes and press search','Search for red shoes in the current tab')
        self.check('google','red shoes','maybe','Search red shoes','Look up red shoes','Type red shoes and press enter')
        self.check('google','the one piece','any','Go to Google and search for the one piece')
        self.check('google','Nike','here','Click the search bar and type Nike and press enter')

    def test_logged_phrases(self):
        self.check('google','Wikipedia','here','search for Wikipedia in this search bar.')
        self.check('google','red shoes','page','Hey, Maya, search for red shoes.','Maya. Search for red shoes')
        self.check('google','red shoes','any','Hey Jairus, google red shoes')
        for s in ('Hey, Maya, press English category.','Hey Jairus, touch English.','press English.','press the English tab.','Press English tab.'):
            self.assertEqual(routing.direct(s),('firefox_page',{'action':'click','text':'english'}),s)
        self.check('google_submit','','maybe','Press Enter','Hey, Maya, hit enter','press the enter key')
        self.assertEqual(routing.direct('Type Nike in this search bar'),('firefox_page',{'action':'search','text':'Nike'}))
        self.assertEqual(routing.direct('Hey, Maya, open Gmail'),('open_site',{'site':'gmail'}))
        self.assertEqual(routing.direct('Hey, Maya, what time is it?'),('local_time',{}))

    def test_more_logged_phrases(self):
        for s in ('Hey, Joris, press the English tab.','press English category','press English on this website.'):
            self.assertEqual(routing.direct(s),('firefox_page',{'action':'click','text':'english'}),s)
        self.assertEqual(routing.direct('press English category on Wikipedia.')[1],{'action':'click','text':'english category on wikipedia'})
        self.assertEqual(routing.direct('Open Wikipedia.')[1],{'action':'google_open','text':'wikipedia','where':'maybe'})
        self.check('google','Wikipedia','any','Search for Wikipedia on Google.')
        for s in ("Hey, don't press Shop","Hey Maya, do not press Shop",'Hey, never open Gmail'):
            self.assertIsNone(routing.direct(s),s)

    def test_misheard_and_back(self):
        for s in ('hem my, go back','Hey, Mia, go back a page.','Hey, Emma, go back a bit.','go back','Go back to the previous page','back','go back one step'):
            self.assertEqual(routing.direct(s),('firefox_page',{'action':'back'}),s)
        for s in ('hey my a press English','press the English category.'):
            self.assertEqual(routing.direct(s),('firefox_page',{'action':'click','text':'english'}),s)
        self.assertEqual(routing.direct('Hey man press command stub.')[1]['action'],'click')
        self.assertEqual(routing.direct('press wiki data.')[1]['text'],'wiki data')
        for s in ('How do I press olives','He said go back','I should not go back','Tell me how to press flowers','Do not go back','Hem my, open Notepad','Head your wrist, go back','Maybe go back','He may go back'):
            self.assertIsNone(routing.direct(s),s)

    def test_products(self):
        for s,place in {'Press the first image':1,'Click on the second picture.':2,'Hey Maya, open image 3':3,'press the first product image':1}.items():
            self.assertEqual(routing.direct(s),('firefox_page',{'action':'product','position':place,'text':'image'}),s)
        self.assertEqual(routing.direct('Open the third item on this page'),('firefox_page',{'action':'product','position':3}))
        for s,price in {'Press the 5.99 one':'5.99','press the £5.99 one':'5.99','Open the one for 5.99':'5.99','click the 5,99 product':'5.99','press the $5.99':'5.99',
                        'click on the one that costs 3 pounds':'3','Press the five.99 one':None,'open the 24 98 one':'24.98','press the 8 pounds one':'8'}.items():
            got=routing.direct(s)
            if price:self.assertEqual(got,('firefox_page',{'action':'price','text':price}),s)
        self.assertEqual(routing.direct('Click on the first one')[0],'google_result')
        self.assertEqual(routing.direct('open result 3'),('google_result',{'position':3}))
        self.assertEqual(routing.direct('click link 4'),('google_result',{'position':4}))

    def test_site_search(self):
        for s in ('Search for coils on this website','search coils on the website','Search the website for coils','Hey Maya, search on this site for coils',
                  'Search for coils here','On this website, search for coils','Look for coils in this shop','Find coils on this page',
                  "Search for coils in the website's search bar",'Type coils on this website and press enter','Search on the website for coils.',
                  'Search for coils in the website search bar'):
            self.assertEqual(routing.direct(s),('firefox_page',{'action':'site_search','text':'coils'}),s)
        self.check('google','coils','here','Search for coils in the search bar')
        self.assertEqual(routing.direct('Type coils on this website')[1]['action'],'search')
        self.check('google','coils','page','Search for coils')
        self.check('google','coils','any','Search for coils on Google')
        self.check('google','coils on Red Juice','page','Search for coils on Red Juice')
        self.assertEqual(routing.direct('Find the cheapest product on this page')[1]['action'],'cheapest')

    def test_type(self):
        self.check('google_type','red shoes','any','Type red shoes in Google','Enter red shoes in the Google search box',
            'On Google, type red shoes','Go to Google and type in red shoes')
        self.check('google_type','red shoes','maybe','Type red shoes')
        self.check('google_submit','','front','Search','Google it','Submit the search')

    def test_left_alone(self):
        for s in ('Do not search for red shoes','Write a poem about cats','Search my files for invoice','Search for a file named notes',
                  'Search for cats on YouTube','Search the web for fjords and summarise it','What does Google do?','Open Google Maps','Google Maps',
                  'Type hello in Notepad','Find my keys'):
            self.assertIsNone(routing.direct(s),s)
        self.assertEqual(routing.direct('Open Google'),('open_site',{'site':'google'}))
        self.assertEqual(routing.direct('Click the first link on Google'),('google_result',{'position':1}))
        self.assertEqual(routing.direct('Click the search bar and type Nike'),('firefox_page',{'action':'search','text':'Nike'}))
        self.assertEqual(routing.direct('Search this site for Nike'),('firefox_page',{'action':'site_search','text':'Nike'}))
        self.assertEqual(routing.direct('Search for cats and click the first link')[1],{'action':'clarify'})

class GoogleFlow(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db=patch.object(activity,'DB',Path(folder.name)/'log.db')
        db.start()
        self.addCleanup(db.stop)
        self.bridge=result_link.ResultBridge(AsyncMock())
        token=result_link.session.set(self.bridge)
        self.addCleanup(result_link.session.reset,token)

    async def say(self,text,reply):
        asked=[]
        async def model(payload):
            asked.append(payload)
            yield {'content':'From the model.'}
        emit=AsyncMock()
        with patch.object(self.bridge,'page',AsyncMock(return_value=reply)) as page,patch('agent.chat',model),patch('firefox.open_tab') as launch:
            await agent.answer(text,[],emit,Mock(),AsyncMock(return_value=True))
            launch.assert_not_called()
        said=''.join(c.args[1] for c in emit.await_args_list if c.args[0]=='token')
        return page,bool(asked),said

    async def test_direct_search(self):
        self.bridge.receive(dict(state='ready',site=True,google=True))
        page,model,said=await self.say('Search for private words',dict(status='ok',detail='Searching Google.'))
        page.assert_awaited_once_with(dict(action='google',text='private words',position=0,where='any'))
        self.assertFalse(model)
        self.assertEqual(said,'Searching Google.')
        self.assertNotIn('private words',str(activity.recent()))

    async def test_old_helper_is_named(self):
        self.bridge.receive(dict(state='ready',site=True))
        page,model,said=await self.say('Search for cats',{})
        page.assert_not_awaited()
        self.assertFalse(model)
        self.assertIn('helper',said)

    async def test_first_one_on_a_shop(self):
        self.bridge.receive(dict(state='ready',site=True,google=True,search=True,shop=True))
        with patch.object(self.bridge,'choose',AsyncMock(return_value='missing')):
            page,_,said=await self.say('Press the first one',dict(status='ok',detail='Opening Cookie Dough.'))
        self.assertEqual(page.await_args.args[0]['action'],'product')
        self.assertEqual(said,'Opening Cookie Dough.')

    async def test_site_search_needs_new_helper(self):
        self.bridge.receive(dict(state='ready',site=True,google=True))
        page,model,said=await self.say('Search for coils on this website',{})
        page.assert_not_awaited()
        self.assertFalse(model)
        self.assertIn('2.10',said)

    async def test_handoff(self):
        self.bridge.receive(dict(state='ready',site=True,google=True))
        _,model,said=await self.say('Type hello there',dict(status='not_google'))
        self.assertTrue(model)
        self.assertEqual(said,'From the model.')

    async def test_open_wikipedia(self):
        self.bridge.receive(dict(state='ready',site=True,google=True))
        with patch('jarvis_plugin_navigation.open_tab',return_value='Sent') as launch:
            _,model,said=await self.say('Open Wikipedia',dict(status='ok',detail='Opening Wikipedia.'))
            launch.assert_not_called()
            _,model,said=await self.say('Open Wikipedia',dict(status='not_google'))
            launch.assert_called_once_with('https://www.wikipedia.org/')
        self.assertFalse(model)
        self.assertIn('Wikipedia',said)
        _,model,_=await self.say('Open Discord',dict(status='missing'))
        self.assertTrue(model)

    async def test_model_url_reuses_tab(self):
        self.bridge.google_ready=True
        run=registry.tools['firefox_url'][2]
        with patch.object(self.bridge,'page',AsyncMock(return_value=dict(status='ok',detail='Searching.'))) as page,\
             patch('jarvis_plugin_navigation.open_tab',return_value='Sent') as launch:
            self.assertEqual(await run('https://www.google.com/search?q=cute+cats'),'Searching.')
            self.assertEqual(page.await_args.args[0]['text'],'cute cats')
            launch.assert_not_called()
            self.assertEqual(await run('https://example.org/'),'Sent')

if __name__=='__main__':
    unittest.main()
