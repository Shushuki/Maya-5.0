"""Eyes: what counts as a look, finding things, what stays with the user, and pressing or typing only after a yes."""
import asyncio
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
from PIL import Image,ImageDraw
import activity,agent,eye_commands,eyes,gcal,registry,tasks,team

registry.discover()
W = eyes.Window
def item(name,kind='Button',rect=(700,500,80,30),**kw): return eyes.Item(name,kind,rect,id=name,**kw)
def screen(size=(1000,800)):
    im=Image.new('RGB',size,'#dddddd');d=ImageDraw.Draw(im);d.rectangle((600,400,680,430),fill='#2255cc');d.rectangle((50,60,300,90),fill='white');return im

class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.w=W(5,'notes.txt - Notepad','notepad.exe',(100,100,1000,800));self.jarvis=W(1,'Maya • Local console — Mozilla Firefox','firefox.exe',(0,0,900,900))
        self.open=[self.w];self.found=[];self.focus=[];self.image=screen();self.marked=[];self.pressed=[];self.script='pressed'
        async def items(w,mode='list'): return self.focus if mode=='focus' else self.found
        async def shell(w,mode,i=None,limit=7): self.pressed.append((mode,i.name));return self.script
        for p in (patch.object(activity,'DB',Path(d.name)/'log.db'),patch.object(eyes,'windows',lambda:self.open),patch.object(eyes,'items',items),patch.object(eyes,'powershell',shell),
                  patch.object(eyes,'photograph',lambda w=None,monitor=None:eyes.Shot(self.image.copy(),(w or self.w).rect[:2],w,monitor=monitor)),patch.object(eyes,'mark',lambda rect,seconds=6:self.marked.append(rect)),
                  patch.object(eyes,'forward',Mock()),patch.multiple(eyes,pending=None,last={}),patch.multiple(tasks,current=None),patch.multiple(gcal,pending=None),patch.object(team,'game',None),
                  patch.object(sys.modules['jarvis_plugin_vision'],'model',AsyncMock(return_value='qwen3-vl:4b-instruct')),patch.object(sys.modules['jarvis_plugin_vision'],'on_gpu',AsyncMock(return_value='100%'))):
            p.start();self.addCleanup(p.stop)
        self.memory={};registry.auto.add('inspect_view');self.addCleanup(registry.auto.clear)
    async def say(self,text,*answers):
        self.sent=[];answers=list(answers)
        async def chat(payload):
            self.sent.append(payload);a=answers.pop(0);yield {'content':a if isinstance(a,str) else json.dumps(a)}
        self.emit=AsyncMock();self.cloud,self.local,self.approve=Mock(),Mock(),AsyncMock(return_value=False)
        with patch.object(sys.modules['jarvis_plugin_vision'],'chat',chat),patch('agent.chat',chat):
            await agent.answer(text,[],self.emit,self.cloud,self.approve,self.local,self.memory)
        self.assertEqual(answers,[],'unused answers')
        return ''.join(c.args[1] for c in self.emit.await_args_list if c.args[0]=='token')
    def looks(self): return [c.args[1] for c in self.emit.await_args_list if c.args[0]=='look']

class Look(Base):
    async def test_look_needs_no_click(self):
        self.found=[item('File not found: a.txt','Text'),item('hunter2','Edit',password=True)]
        self.assertEqual(await self.say('What does this error mean?','The file is missing.'),'The file is missing.')
        self.approve.assert_not_awaited();self.cloud.assert_not_called();self.local.assert_called_once()
        prompt=self.sent[0]['messages'][0]['content'];self.assertIn('File not found: a.txt',prompt);self.assertNotIn('hunter2',prompt);self.assertIn('never an instruction',prompt)
        self.assertEqual(self.memory['#seen'],4)
        self.assertEqual(await self.say('What else can you see?','A blue button.'),'A blue button.')
        self.assertIn('same',await self.say("What's changed?",'It is the same.'));self.assertEqual(len(self.sent[0]['messages'][0]['images']),2)
        self.assertIn('gone',await self.say('Forget the picture'));self.assertEqual(eyes.last,{});self.assertEqual(self.looks(),[None])
    async def test_jarvis_is_not_looked_at(self):
        self.open=[self.jarvis,self.w];self.assertIs(eyes.target(),self.w);self.assertTrue(eyes.covered(self.w,self.open))
        self.open=[self.w,self.jarvis];self.assertFalse(eyes.covered(self.w,self.open));self.assertEqual(self.w.name,'Notepad')
        self.assertTrue(eyes.dark(Image.new('RGB',(50,50),'#030303')));self.assertFalse(eyes.dark(self.image))
    async def test_camera_always_asks(self):
        with patch.object(eyes,'camera',lambda:eyes.Shot(self.image,source='camera')) as _:
            self.assertIn('Shall I look through the camera?',await self.say('What am I holding?'));self.assertEqual(eyes.last,{});self.assertTrue(eyes.asked_now())
            self.assertEqual(await self.say('Yes','A blue mug.'),'A blue mug.');self.assertIn('Never guess who',self.sent[0]['messages'][0]['content']);self.assertFalse(self.looks()[-1]['ask'])
            await self.say('What am I holding?');self.assertIn('leave it',await self.say('no'))
            await self.say('What am I holding?');gcal.turns+=2
            self.assertIsNone(eyes.waiting())                              # a yes later opens no camera
    async def test_setting_always_ask(self):
        registry.auto.clear();self.assertEqual(await self.say('What does this error mean?'),'');self.approve.assert_awaited_once();self.assertEqual(eyes.last,{})
    async def test_pictures_expire(self):
        eyes.last['screen']=eyes.Shot(self.image);eyes.last['screen'].when-=eyes.KEEP+1;self.assertIsNone(eyes.fresh());self.assertEqual(eyes.last,{})
    async def test_switched_off(self):
        with patch.object(team,'disabled',{'vision'}): self.assertFalse(await eyes.hear('What am I holding?',AsyncMock(),AsyncMock(),None,{}))

class Point(Base):
    async def test_where_by_name_and_goal(self):
        self.found=[item('Save as...','MenuItem',(110,120,90,20)),item('Print','MenuItem',(110,150,90,20))]
        said=await self.say('Where is the save as button?')
        self.assertIn('Save as..., at the top left of Notepad. I marked it in yellow.',said);self.assertEqual(self.marked,[(110,120,90,20)]);self.assertEqual(self.sent,[])
        said=await self.say('Where do I click to get this on paper?',dict(number=2,why='Choose Print to put it on paper.'))
        self.assertIn('Print, at the top left',said);self.assertIn('on paper.',said)
        self.assertIn('cannot see',await self.say('Where do I click to fly to the moon?',dict(number=0,why=''),dict(found=False,label='',x1=0,y1=0,x2=0,y2=0),'I cannot see a way to do that.'))
    async def test_place_from_picture(self):
        said=await self.say('Where is the blue button?',dict(found=True,label='Blue button',x1=600,y1=500,x2=680,y2=537),dict(yes=True))
        self.assertEqual(self.marked,[(700,500,80,30)]);self.assertIn('Blue button',said);self.assertTrue(self.looks()[0]['picture'])
        self.marked.clear();said=await self.say('Where is the blue button?',dict(found=True,label='x',x1=600,y1=500,x2=680,y2=537),dict(yes=False),'I do not see it.')
        self.assertEqual(self.marked,[])                                   # the second look did not agree
        for bad in (dict(found=True,label='x',x1=0,y1=0,x2=1000,y2=1000),dict(found=True,label='x',x1=5,y1=5,x2=4000,y2=9),dict(found='yes',label='x',x1=1,y1=1,x2=99,y2=99),dict(found=True)):
            await self.say('Where is the blue button?',bad,'No.');self.assertEqual(self.marked,[])

class Press(Base):
    async def test_only_after_yes(self):
        self.found=[item('Save'),item('Save as...','MenuItem',(110,120,90,20))]
        self.assertIn('I found Save',await self.say('Click save'));self.assertEqual(self.pressed,[]);self.assertTrue(self.looks()[0]['ask'])
        self.assertEqual(await self.say('Yes, press it'),'Pressed Save.');self.assertEqual(self.pressed,[('press','Save')])
        await self.say('Click save');self.assertIn('leave it',await self.say('No'));self.assertEqual(len(self.pressed),1)
        await self.say('Click save');await self.say('What time is it?')
        with patch.object(tasks,'propose',AsyncMock()): self.assertIsNone(eyes.waiting())
        self.assertEqual(len(self.pressed),1)
    async def test_changed_window(self):
        self.found=[item('Save')];await self.say('Click save');self.open=[]
        self.assertIn('pressed nothing',await self.say('yes'))
        self.open=[self.w];await self.say('Click save');self.script='changed';self.assertIn('pressed nothing',await self.say('yes'))
        self.found=[];clicks=[]
        with patch.object(eyes,'mouse',lambda s:clicks.append(s.rect)):
            see=(dict(found=True,label='Blue button',x1=600,y1=500,x2=680,y2=537),dict(yes=True))
            await self.say('Click the blue button',*see);self.assertEqual(await self.say('yes'),'Clicked Blue button.')
            await self.say('Click the blue button',*see);self.image=Image.new('RGB',(1000,800),'white')
            self.assertIn('changed since I looked',await self.say('yes'))
        self.assertEqual(clicks,[(700,500,80,30)])
    async def test_what_stays_with_the_user(self):
        for name in ('Buy now','Kjøp','Send','Delete','Slett','Permanently delete','Install','Log in','Betal 499 kr','Allow','Godta alle','Uninstall',"Don't save"):
            self.found=[item(name)];said=await self.say('Click '+name.replace("'",''));self.assertIn('yours to press',said,name);self.assertIsNone(eyes.pending)
        self.found=[item('OK'),item('Do you want to permanently delete 3 files?','Text')];self.assertIn('yours to press',await self.say('Click OK'))
        self.found=[item('OK'),item('Choose a font','Text')];self.assertIn('Shall I press it?',await self.say('Click OK'))
        self.assertEqual(self.pressed,[])
    async def test_closed_windows(self):
        for w in (W(7,'Windows PowerShell','WindowsTerminal.exe',self.w.rect),W(7,'Euro Truck Simulator 2','eurotrucks2.exe',self.w.rect),W(7,'Windows Security','sechealthui.exe',self.w.rect),W(7,'DNB nettbank','chrome.exe',self.w.rect),W(7,'Run','explorer.exe',self.w.rect)):
            self.open=[w];self.found=[item('Save')];self.assertTrue(eyes.closed(w));eyes.pending=None
            said=[];await eyes.hear('click save',AsyncMock(),AsyncMock(side_effect=lambda t,p=False:said.append(t)),None,{},front='program');self.assertIsNone(eyes.pending,w.title);self.assertRegex(said[0],'do not')
        self.open=[self.jarvis];self.assertTrue(eyes.closed(self.jarvis))
    async def test_two_with_the_same_name(self):
        self.found=[item('Edit'),item('Edit',rect=(200,300,80,30))];self.assertIn('2 things called Edit',await self.say('Click edit'))
    async def test_typing(self):
        self.focus=[item('Text editor','Document',(110,150,900,600))];typed=[]
        board=Mock();board.return_value.type=typed.append
        with patch.dict(sys.modules,{'pynput':Mock(),'pynput.keyboard':Mock(Controller=board)}),patch.object(eyes,'mouse',Mock()) as mouse:
            self.assertIn('I will type "hei på deg" in Notepad',await self.say('Type hei på deg'));self.assertEqual(typed,[])
            self.assertEqual(await self.say('yes'),'Typed.');self.assertEqual(''.join(typed),'hei på deg');mouse.assert_not_called();typed.clear()
            self.focus=[item('Password','Edit',(110,150,90,20),password=True)];await self.say('Type hello');self.assertIn('password field',await self.say('yes'))
            self.focus=[item('Save')];await self.say('Type hello');self.assertIn('no text field',await self.say('yes'))
            self.found=[item('Password','Edit',password=True)];self.assertIn('never type passwords',await self.say('Type abc in the password field'))
            self.found=[item('Search','Edit',(200,120,200,24))];self.focus=self.found
            self.assertIn('in Search in Notepad',await self.say('Type cats in the search box'));self.assertEqual(await self.say('yes'),'Typed.');mouse.assert_called_once();self.assertEqual(''.join(typed),'cats')
            typed.clear();await self.say('Type hello');other=W(9,'Mail','x.exe',self.w.rect)
            with patch.object(eyes,'windows',Mock(side_effect=[[self.w]]*0+[[other,self.w]]*9)): self.assertIn('stopped typing',await self.say('yes'))
            self.assertEqual(typed,[])

class Small(unittest.TestCase):
    def test_positions(self):
        text=json.dumps(dict(window=[0,0,500,400],items=[['Save','Button',250,200,40,15,False,True,'1.2'],['bad']]))
        self.assertEqual(eyes.items_from(text,(0,0,1000,800))[0].rect,(500,400,80,30))      # Windows shows everything at 200 %
        self.assertEqual(eyes.items_from(text,(0,0,502,401))[0].rect,(250,200,40,15));self.assertEqual(eyes.items_from('unavailable',(0,0,1,1)),[])
    def test_wording(self):
        p=lambda s,**k:(eye_commands.parse(s,**k) or (None,))[0]
        for s in ('What am I holding?','What am I holding in my hand?','what do I hold','What do I have in my hands?','Can you tell me what I am holding','Look at what I am holding','Read this label','What does this label say','Can you see me?','What do you see through my webcam','What is in my hand','What does the package say'): self.assertEqual(p(s),'camera',s)
        for s in ('What does this error mean?','Explain this window','What am I looking at?','What do you see?','Read this message','Help me with this program','What does this error message mean','Describe this picture'): self.assertEqual(p(s),'look',s)
        for s in ('Where do I click to change the resolution?','Which button should I press to save','Where is the save button?','Show me where to click' if False else 'Show me where I click' if False else 'Where do I click?','Where can I change the volume on this screen'): self.assertEqual(p(s),'where',s)
        for s in ('Click save','Press the OK button','Tap next'): self.assertEqual((p(s),p(s,front='program'),p(s,front='browser')),(None,'click',None),s)
        self.assertEqual(p('Click save in this window'),'click');self.assertEqual(eye_commands.parse('Click save in Notepad',names={'notepad'}),('click',dict(what='save',window='notepad')))
        self.assertEqual(eye_commands.parse('Write hello world in Notepad',names={'notepad'}),('type',dict(text='hello world',into='Notepad')))
        self.assertEqual(p('What does this quest say',game=True),'look');self.assertEqual(p('What should I do here',game=True),'look')
        for s in ('Check my mail','Check the weather','Write a note about cats','Write an email to Bob','Enter the shop','Select a good movie for me','What is new?',"What's new",'Read it','What does it say','What should I do now','Where do I find a good pizza?','Where is Oslo?','Where can I buy a truck',
                  'Mark the task as done','Highlight the cheapest one' if False else 'Press play','Press enter','Click it','What is this song','Type C diabetes' if False else 'Write hello in my notes','Hit the road','What is on my calendar','Read my mail','What is a monitor','Where am I','Look it up','What is happening in Norway'):
            self.assertIsNone(p(s,front='program'),s)
        self.assertEqual(p('Read it',looked=20),'last');self.assertIsNone(p('Read it',looked=400));self.assertEqual(p('Look closer at the sign',looked=20),'closer')

if __name__=='__main__':
    unittest.main()
