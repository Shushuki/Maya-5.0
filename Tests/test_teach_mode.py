"""Watch me once: what is recorded, what never is, the blanks, the storage and the pauses. No real mouse, keyboard or screen."""
import asyncio
import json
import sys
import types
import unittest
from unittest.mock import AsyncMock,Mock,patch
import eyes,fish_key,gcal,journal,registry,routing,tasks,team,teach_mode as teach,visual
import test_eyes
from test_eyes import W,item

registry.discover()
FORM = dict(hwnd=5,exe='books.exe',title='Invoice - Books',name='Books')
F = teach.Field
def field(name,value='',**kw):
    return F(name,kw.pop('kind','Edit'),(0,0,50,20),id=name,value=value,**kw)

class Show:
    """Plays a demonstration: Windows answers ten times a second."""
    def __init__(self,window=FORM):
        self.log,self.t,self.window,self.focus,self.under = teach.Log(),100.0,window,None,None
    def wait(self,seconds=.5):
        end = self.t+seconds
        while self.t<end:
            self.t += .1
            self.log.info(self.t,self.focus,self.under)
        return self
    def on(self,f):
        self.focus = f
        return self
    def type(self,text,value=None):
        for c in text:
            self.log.key(self.t,self.window,c)
            self.t += .05
            if value is None and self.focus:
                self.focus = F(self.focus.name,self.focus.kind,self.focus.rect,self.focus.password,self.focus.id,(self.focus.value or '')+c)
            self.log.info(self.t,self.focus,self.under)
        return self
    def key(self,name):
        self.log.key(self.t,self.window,name)
        return self
    def click(self,name,kind='Button',**kw):
        self.under = F(name,kind,(10,10,80,30)) if name else None
        self.wait(.1)
        self.log.click(self.t,self.window,40,20,**kw)
        return self
    def done(self):
        self.wait(.5)
        self.log.settle()
        return self.log.actions

class Recording(unittest.TestCase):
    def test_what_is_seen(self):
        s = Show()
        s.click('New invoice').wait(1).on(field('Client')).wait().type('Bright Smile Dental').wait(.1).key('tab').on(field('Amount')).wait().type('1250.00').wait().click('Save')
        rows = teach.tidy(teach.trim(s.done()))
        self.assertEqual([(a['kind'],a['label'],a.get('text')) for a in rows],[('click','New invoice',None),('type','Client','Bright Smile Dental'),('type','Amount','1250.00'),('click','Save',None)])

    def test_passwords_are_never_kept(self):
        for f in (field('Password',password=True),field('PIN'),field('Passord'),None,field('page',kind='Document'),field('x',kind='Pane')):
            s = Show()
            s.on(field('Name')).wait().type('Bob').key('tab').on(f).wait(.05).type('hunter2').wait().key('tab').on(field('City')).wait().type('Oslo')
            every = json.dumps(s.done())
            self.assertNotIn('hunter2',every)
            for n in range(3,7):
                self.assertNotIn('hunter2'[:n],every)
            self.assertIn('Oslo',every)
            self.assertIn('"secret": true',every)
            self.assertEqual(s.log.pending,[])

    def test_fast_after_tab(self):
        """The password is typed before Windows has said which field it is."""
        s = Show().on(field('Name')).wait().type('Bob')
        s.key('tab')
        s.type('hunter2')               # Windows still names the old field
        s.on(field('Password',password=True)).key('tab')
        self.assertNotIn('hu',json.dumps(s.done()))

    def test_card_numbers(self):
        s = Show().on(field('Note')).wait().type('4111 1111 1111 1111')
        self.assertNotIn('4111',json.dumps(s.done()))

    def test_corrections_and_suggestions(self):
        s = Show().on(field('Client')).wait().type('Brx').key('backspace').wait()
        s.on(field('Client','Bright Smile Dental')).wait()
        self.assertEqual(s.done()[0]['text'],'Bright Smile Dental')

    def test_double_click_and_big_areas(self):
        s = Show()
        s.click('Report','ListItem')
        s.t += .1
        s.log.click(s.t,FORM,41,21)
        s.wait(1).click('Books','Window')
        rows = s.done()
        self.assertEqual([(a['times'],a['label']) for a in rows],[(2,'Report'),(1,'')])

    def test_trimming(self):
        a = lambda t,kind='click':dict(kind=kind,t=t,window=FORM,label='x')
        rows = teach.trim([dict(kind='idle',t=0),a(40),a(41.5,'key'),a(100),dict(kind='idle',t=400)])
        self.assertEqual([r['t'] for r in rows],[1.0,2.5,5.5])             # nothing before, nothing after, and long thinking is three seconds
        self.assertEqual(teach.trim([dict(kind='idle',t=0)]),[])

    def test_keys(self):
        k = lambda char=None,name=None,vk=None:types.SimpleNamespace(char=char,name=name,vk=vk)
        for key,held,want in ((k('a'),set(),'a'),(k('\x13',vk=83),{'ctrl_l'},'ctrl+s'),(k('@',vk=50),{'ctrl_l','alt_gr'},'@'),(k(name='enter'),set(),'enter'),(k(name='space'),set(),' '),(k('l',vk=76),{'cmd'},''),(k(name='f8'),set(),''),(k('S',vk=83),{'ctrl_l','shift'},'ctrl+shift+s')):
            self.assertEqual(teach.spell(key,held),want,(key,held))

    def test_places_he_does_not_learn_from(self):
        r = teach.Recorder('',AsyncMock())
        for w in (W(1,'Maya • Local console — Firefox','firefox.exe',(0,0,900,900)),W(2,'Nettbank — Firefox','firefox.exe',(0,0,900,900)),W(3,'x','keepass.exe',(0,0,900,900))):
            with patch.object(eyes,'windows',return_value=[w]),patch.object(eyes,'root_at',return_value=w.hwnd):
                r.handle('key',1,'a')
                r.handle('click',1,5,5,'left')
        self.assertEqual((r.log.actions,r.log.pending),([],[]))
        self.assertEqual(len(r.closed),2)

class Blanks(unittest.TestCase):
    def actions(self,*rows):
        return [dict(kind='type',t=n,window=FORM,label=l,text=t,secret=False) if l is not None else dict(kind='click',t=n,window=FORM,label=t,times=1,button='left') for n,(l,t) in enumerate(rows)]

    def test_found(self):
        inputs,rows = teach.blanks(self.actions(('Client name','Bright Smile Dental'),('E-mail','anna@bright.no'),('Amount','1250.00'),('Due date','2027-01-15'),(None,'Bright Smile Dental'),('Message','Dear Anna, you owe $1,250.00 before 15 January 2027.'),('Type','Invoice')),fixed=['Invoice'])
        self.assertEqual(inputs,dict(client_name='Bright Smile Dental',e_mail='anna@bright.no',amount='1250.00',due_date='2027-01-15',amount_2='$1,250.00',date='15 January 2027'))
        self.assertEqual([r.get('text') or r['label'] for r in rows],['{client_name}','{e_mail}','{amount}','{due_date}','{client_name}','Dear Anna, you owe {amount_2} before {date}.','Invoice'])

    def test_names_from_the_model(self):
        inputs,rows = teach.blanks(self.actions(('','Invoice for Bright Smile')),named=[('Bright Smile','Client name'),('Not typed','x')])
        self.assertEqual((inputs,rows[0]['text']),(dict(client_name='Bright Smile'),'Invoice for {client_name}'))

    def test_written_the_same_way(self):
        for new,old,want in (('$3,000','1250.00','3000.00'),('$3,000','$1,250.00','$3,000.00'),('3000 kroner','1 250 kr','3 000 kr'),('$3,000.50','1250','3000.50'),('$75','1,250.00','75.00'),('2027-02-01','15.01.2027','01.02.2027'),('1 February 2027','2027-01-15','2027-02-01'),('1 February 2027','01/15/2027','02/01/2027'),('Bob','Eva','Bob')):
            self.assertEqual(teach.fit(new,old),want,(new,old))

    def test_what_asks_first(self):
        click = lambda label:dict(kind='click',label=label)
        for label in ('Save','Send invoice','Submit','Delete row','Pay now','Lagre','Slett','Bekreft betaling','Save as draft'):
            self.assertTrue(teach.final(click(label)),label)
        for label in ('New invoice','Client','Next page','Address'):
            self.assertFalse(teach.final(click(label)),label)
        self.assertTrue(teach.final(click('Client'),True))                       # the last step always asks
        key = lambda k:dict(kind='key',key=k,label='')
        self.assertTrue(teach.final(key('ctrl+s')) and teach.final(key('enter')) and teach.final(key('enter'),found=[item('Submit')]))
        self.assertFalse(teach.final(key('enter'),found=[item('Search')]) or teach.final(key('ctrl+a')))
        self.assertTrue(teach.final(click('Go'),label='Send'))                   # what is really there counts too

class Base(test_eyes.Base):
    def setUp(self):
        super().setUp()
        self.w.exe,self.w.title = 'books.exe','Invoice - Books'
        self.out,self.typed,self.struck = [],[],[]
        async def emit(kind,data):
            json.dumps(data)
            self.out.append((kind,data))
        token = visual.out.set(emit)
        self.addCleanup(visual.out.reset,token)
        async def type_in(spot,w,text):
            self.typed.append((spot and spot.label,text))
        async def now(*a):
            pass
        for p in (patch.object(journal,'protect',lambda b,on:b[::-1]),patch.multiple(teach,recorder=None,replay=None),patch.object(visual,'current',None),patch.object(eyes,'type_in',type_in),
                  patch.object(teach,'strike',lambda w,k:self.struck.append(k)),patch.object(teach.asyncio,'sleep',now),patch.object(tasks,'tell',None),patch.object(teach.sfx,'play')):
            p.start()
            self.addCleanup(p.stop)
        self.found = [item('New invoice'),item('Client','Edit',(700,300,80,30)),item('Amount','Edit',(700,340,80,30)),item('Save',rect=(700,600,80,30))]
        rows = [dict(kind='click',label='New invoice',times=1,button='left',of='Button'),dict(kind='type',label='Client',text='Bright Smile Dental',secret=False),dict(kind='type',label='Amount',text='1250.00',secret=False),dict(kind='click',label='Save',times=1,button='left',of='Button')]
        self.skill = teach.build('create an invoice',[dict(r,window=FORM) for r in rows])
        self.addCleanup(eyes.last.clear)
    def cards(self):
        return [d for k,d in self.out if k=='visualizer' and d]

class Storage(Base):
    def test_saved_in_tasks(self):
        self.assertFalse(tasks.has_skills())
        tasks.save_skill(self.skill)
        kept = tasks.skill('the invoice')
        self.assertEqual((kept['title'],kept['inputs']),('Create an invoice',dict(client='Bright Smile Dental',amount='1250.00')))
        self.assertEqual([s['say'] for s in kept['steps']],['Click New invoice in Books','Type {client} in Client, in Books','Type {amount} in Amount, in Books','Click Save in Books'])
        self.assertEqual([s['final'] for s in kept['steps']],[False,False,False,True])
        blob = teach.activity.query('SELECT payload FROM skills')[0][0]
        self.assertNotIn(b'Bright',blob)                                         # not readable on the disk
        tasks.save_skill(self.skill)
        self.assertEqual(len(tasks.skills()),1)                                  # shown again: the new one replaces the old one
        tasks.delete_skill(tasks.skill()['id'])
        self.assertIsNone(tasks.skill())

    async def test_learning(self):
        class Stand:
            closed,title = set(),''
            def __init__(self,title,emit): self.emit = emit
            async def start(self): pass
            async def end(self):
                return Show().click('New invoice').wait(1).on(field('Client')).wait().type('Bright Smile Dental').wait().click('Save').done()
        see = AsyncMock(return_value=dict(title='Create an invoice',inputs=[dict(value='Bright Smile Dental',name='client name')],fixed=[]))
        with patch.object(teach,'Recorder',Stand),patch.object(eyes,'ask',see):
            tool = lambda n:registry.tools[n][2]
            self.assertIn('I am watching',await tool('start_watching_demo')())
            self.assertIn(('teaching',True),self.out)
            self.assertEqual(self.cards()[-1]['state'],'watching')
            self.assertEqual(routing.direct('Got it'),('stop_watching_demo',{}))
            said = await tool('stop_watching_demo')()
        self.assertEqual(said,'I learned Create an invoice, in 3 steps. What can change: client. Say: your turn, for, and the new details.')
        self.assertIn(('teaching',False),self.out)
        self.assertEqual([(s['text'],s['final']) for s in self.cards()[-1]['steps']],[('Click New invoice in Books',False),('Type {client} in Client, in Books',False),('Click Save in Books',True)])
        self.assertIsNone(teach.recorder)
        self.assertIsNone(routing.direct('Got it'))

    async def test_limits(self):
        with patch.object(team,'game',('World of Warcraft',1)):
            self.assertIn('do not play for you',await teach.begin())
        visual.out.set(None)
        self.assertIn('Open my page',await teach.begin())
        self.assertFalse(await teach.cancel())

class Again(Base):
    async def start(self,said='Your turn, do the same thing for North Side Dental for $3,000'):
        tasks.save_skill(self.skill)
        with patch.object(tasks,'ask_json',AsyncMock(return_value=dict(client='North Side Dental'))):
            name,args = routing.direct(said)
            return await registry.tools[name][2](**args)
    async def yes(self):
        question,eyes.pending = eyes.pending,None
        return await question['run'](AsyncMock())

    async def test_pause_before_save(self):
        question = await self.start()
        self.assertEqual(question,'Create an invoice, with amount 3000.00 and client North Side Dental. Shall I start?')
        self.assertEqual((self.pressed,self.typed),([],[]))
        question = await self.yes()
        self.assertEqual(question,'Next I press Save in Books. Check the screen. Shall I press it?')
        self.assertEqual([n for _,n in self.pressed],['New invoice'])            # Save is not pressed
        self.assertEqual(self.typed,[('Client','North Side Dental'),('Amount','3000.00')])
        self.assertEqual((self.cards()[-1]['state'],self.cards()[-1]['steps'][-1]['state']),('waiting','now'))
        self.assertEqual(await self.yes(),'Create an invoice is done.')
        self.assertEqual([n for _,n in self.pressed],['New invoice','Save'])
        self.assertEqual(len(self.typed),2)                                      # and nothing is typed twice

    async def test_no_means_no(self):
        await self.start()
        await self.yes()
        self.assertIn('leave',(await self.say('No')).lower())
        self.assertEqual([n for _,n in self.pressed],['New invoice'])

    async def test_the_yes_was_for_another_button(self):
        await self.start()
        await self.yes()
        self.found[-1] = item('Save and send',rect=(700,600,80,30))
        self.assertIn('Save and send',await self.yes())                          # it asks again for what is there now
        self.assertEqual([n for _,n in self.pressed],['New invoice'])

    async def test_a_changed_program_stops_it(self):
        await self.start()
        self.found = [i for i in self.found if i.name!='Client']
        with patch.object(eyes,'locate',AsyncMock(return_value=None)):
            said = await self.yes()
        self.assertIn('I stopped at step 2. I cannot find Client in Books.',said)
        self.assertEqual(self.typed,[])
        self.assertEqual(routing.direct('continue the task'),('replay_learned_task',dict(resume=True)))
        self.assertIn('step 2',await teach.resume())

    async def test_windows_he_stays_out_of(self):
        await self.start()
        self.w.title = 'Betaling - Books'
        self.assertIn('money or passwords',await self.yes())
        self.assertEqual(self.pressed,[])

    async def test_password_step_is_yours(self):
        self.skill['steps'].insert(1,dict(kind='type',label='Password',text='',secret=True,window=FORM,say='You type this yourself',final=False))
        await self.start()
        self.assertIn('This one is yours',await self.yes())
        self.assertEqual(self.typed,[])
        self.assertIn('Save',await self.yes())

    async def test_nothing_is_made_up(self):
        tasks.save_skill(self.skill)
        with patch.object(tasks,'ask_json',AsyncMock(return_value=dict(client='Somebody Else',amount='999'))):
            self.assertEqual(await teach.details_for(self.skill,'for North Side Dental'),{})
            self.assertIn('What are the new details?',await teach.again('for North Side Dental'))
            self.assertIn('What are the new details?',await teach.again())

    async def test_only_here(self):
        seat = registry.device.set('phone')
        try:
            for run in (teach.again,teach.begin):
                with self.assertRaises(registry.AtThePC):
                    await run()
        finally:
            registry.device.reset(seat)
        for name in ('start_watching_demo','stop_watching_demo','replay_learned_task','forget_learned_task'):
            self.assertIn(name,team.HIDDEN)                                      # no model can start any of this

if __name__=='__main__':
    unittest.main()
