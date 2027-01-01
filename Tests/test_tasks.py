"""Tasks: the plan, one yes, the work in the background, checking, another way, the result, and the sealed program box."""
import asyncio
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import activity,agent,facts,gcal,main,registry,sandbox,tasks,team
import test_team
import pcbuild

registry.discover()
def plan(*steps,question='',title='Headsets'):
    return json.dumps(dict(title=title,question=question,steps=[dict(do=d,who=w,done='ok') for d,w in steps]))
OK='{"ok":true,"missing":""}'
def result(answer='Take the A.',rows=(),details='Because.'):
    return json.dumps(dict(answer=answer,details=details,rows=[dict(zip(('part','name','why','price'),r)) for r in rows]))

class Tasks(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.root=Path(d.name).resolve()
        for p in (patch.object(activity,'DB',self.root/'log.db'),patch.object(sys.modules['jarvis_plugin_files'],'ROOTS',[self.root]),
                  patch.multiple(tasks,current=None,show=AsyncMock(),later=[]),patch.multiple(gcal,pending=None)):
            p.start();self.addCleanup(p.stop)
        self.told=[]
        async def tell(text,private=True): self.told.append((text,private))
        p=patch.object(tasks,'tell',tell);p.start();self.addCleanup(p.stop)
        self.addCleanup(registry.auto.clear);registry.auto.add('web_search')
        self.memory={};self.seen=[]
    async def say(self,text,*answers,approve=True):
        """answers: strings for every model call, in order. A dict is a tool call."""
        if answers: self.answers=list(answers)
        async def model(payload):
            self.seen.append(payload)
            a=self.answers.pop(0)
            yield a if isinstance(a,dict) else {'content':a}
        self.emit=AsyncMock();self.cloud=Mock();self.local=Mock();self.approve=approve if callable(approve) else AsyncMock(return_value=approve)
        p=patch('agent.chat',model);p.start();self.addCleanup(p.stop)
        await agent.answer(text,[],self.emit,self.cloud,self.approve,self.local,self.memory)
        return ''.join(c.args[1] for c in self.emit.await_args_list if c.args[0]=='token')
    async def finish(self):
        await asyncio.wait_for(asyncio.shield(tasks.current.job),20)
    def web(self,text):
        async def found(query): self.queries.append(query);return text
        self.queries=[];o=registry.tools['web_search'];p=patch.dict(registry.tools,web_search=(o[0],o[1],found));p.start();self.addCleanup(p.stop)

    async def test_whole_task(self):
        self.web('Headset A costs 1290 kr at https://shop.no/a . Headset B costs 990 kr.')
        said=await self.say('Compare three gaming headsets under 1500 kr',plan(('Find three headsets with prices','research'),('Choose the best','think')))
        self.assertIn('Here is my plan. First, find three headsets with prices. Finally, choose the best. I save the result as a note. Shall I start?',said)
        self.assertEqual(self.queries,[]);self.assertTrue(tasks.asked_now())
        said=await self.say('Yes, start',test_team.use('web_search',query='headset'),'A is 1290 kr https://shop.no/a, B is 990 kr.',OK,'A is best.',OK,
            result('Take the A for 1290 kroner.',[('headset','A','good microphone',1290),('headset','B','cheap',990),('headset','C','new',777)]))
        self.assertIn("I'm on it",said)
        await self.finish()
        self.assertEqual(tasks.current.state,'done');self.assertEqual(self.answers,[])
        text=self.told[-1][0]
        self.assertIn('The task is done: Headsets. Take the A for 1290 kroner.',text);self.assertIn('add up to 2 280 kroner',text)      # 777 was in no source
        note=(self.root/'Notes/Task Headsets.md').read_text()
        self.assertIn('| headset | A | good microphone | 1 290 kr |',note);self.assertIn('No price found for: C.',note);self.assertIn('https://shop.no/a',note);self.assertNotIn('777',note)
        self.approve.assert_not_awaited();self.assertFalse(self.told[-1][1])
        self.assertIn('Take the A',await self.say("what's the result"))
        self.assertIn('done',await self.say("how's the task going"))
        self.assertNotIn('headset',str(activity.recent()).lower())

    async def test_build_a_pc(self):
        said=await self.say('build a pc','never used')
        self.assertIn('What is your budget',said);self.assertEqual(self.seen,[]);self.assertTrue(tasks.asked_now())
        said=await self.say('Fifteen thousand kroner, for sim racing and World of Warcraft, and I have a screen')
        self.assertEqual((tasks.current.budget,len(tasks.current.steps)),(15000,3));self.assertIn('Shall I start?',said)
        self.assertIn('sim racing',tasks.current.steps[2]['do'])
        for s in tasks.current.steps: s.update(state='done',report='Ryzen 5 9600X 2490 kr. RX 9060 XT 4490 kr. B850 board 1790 kr.')
        self.answers=[result('A strong build.',[('Processor','Ryzen 5 9600X','fast',2490),('Graphics card','RX 9060 XT','good',4490),('Motherboard','B850','fits',1790)])]
        await tasks.finish(tasks.current)
        text=tasks.current.result
        self.assertIn('In total it is 8 770 kroner, 6 230 under your budget.',text);self.assertIn('Still missing: cooler, memory, storage, power supply, case.',text)

    async def test_natural_answers(self):
        async def stay(*a): await asyncio.sleep(0)
        p=patch.object(tasks,'run',stay);p.start();self.addCleanup(p.stop)
        for s in ('yes start the task','Start task','yes, you can start','You can start','go for it','Yes, do that','start building','yes build the pc','continue','yes start with the plan','I said yes','that sounds good','please start the task','Can you start?','Just start.','okay go ahead'):
            await self.say('build a gaming pc for 15000 kr','x');self.assertEqual(tasks.current.state,'plan')
            self.assertIn("I'm on it",await self.say(s),s);self.assertEqual(tasks.current.state,'running',s);await self.finish();tasks.current.state='done'
        for s in ("don't start",'do you like it','can i do that','yes what time is it','yes but cheaper','stop the task','is that good','not good','skip step 2','build a pc'):
            self.assertFalse(tasks.agrees(s),s)
        await self.say('build a gaming pc for 15000 kr','x')
        said=await self.say('the banana went home');self.assertIn('Shall I start?',said);self.assertTrue(tasks.asked_now())      # asks again, no small talk
        self.assertIn('It is ',await self.say('what time is it'));gcal.turns+=3
        self.assertIn('not started yet',await self.say('did you start'));self.assertTrue(tasks.asked_now())
        gcal.turns+=5;self.assertIn("I'm on it",await self.say('start the task'));await self.finish()

    async def test_yes_is_not_a_budget(self):
        await self.say('build a pc','x');said=await self.say('yes')
        self.assertIn('What is your budget',said);self.assertEqual(tasks.current.state,'question')
        self.assertIn('What is your budget',await self.say('how is the task going'))
        self.assertIn('for 15000 kroner',await self.say('fifteen thousand for gaming'))
        self.assertIn('First,',await self.say('read the plan'));self.assertIn("I'm on it",await self.say('yes',plan(('a','think'))));await tasks.stop('x')

    async def test_no_yes_no_work(self):
        p=plan(('Search','research'),('Think','think'))
        await self.say('plan my weekend',p);self.assertIn('dropped',await self.say('no thanks'));self.assertEqual(tasks.current.state,'stopped')
        await self.say('plan my weekend',p);await self.say('what time is it')
        gcal.turns+=1
        await self.say('yes',plan(('x','think')),'Yes?');self.assertNotEqual(tasks.current.state,'running')       # a yes too late starts nothing
        await self.say('plan my weekend',p)
        self.assertNotIn('Think',await self.say('skip step 2'));self.assertEqual(len(tasks.current.steps),1)
        said=await self.say('also check the weather',plan(('Check the weather','research'),('Decide','think')))
        self.assertIn('check the weather',said);self.assertIn('also check the weather',str(self.seen[-1]))

    async def test_retry_and_another_way(self):
        await self.say('investigate cheap ferries and recommend one',plan(('Find ferries','research'),('Compare','think')))
        await self.say('yes',RuntimeError and '', '', '',                       # research gives nothing at all
            plan(('Use the results','think')),'The ferry A leaves daily.',OK,result('Take ferry A.'))
        await self.finish()
        self.assertEqual([s['state'] for s in tasks.current.steps],['failed','done']);self.assertEqual(tasks.current.state,'done')
        self.assertIn('Not fully done',(self.root/'Notes/Task Headsets.md').read_text())
        await self.say('investigate cheap ferries and recommend one',plan(('Think hard','think'),))
        await self.say('yes','Short.','{"ok":false,"missing":"a price"}','Longer answer, 200 kr.',OK,result())
        await self.finish()
        self.assertEqual(tasks.current.steps[0]['report'],'Longer answer, 200 kr.');self.assertIn('Missing: a price',str(self.seen))

    async def test_program_needs_a_click(self):
        code='function run(input){return "total "+(2+40)}'
        made=json.dumps(dict(purpose='Add numbers',code=code))
        async def box(c,data,seconds=10): self.ran=(c,data);return 'total 42'
        with patch.object(sandbox,'run',box):
            await self.say('take care of adding my numbers 2 and 40',plan(('Add them','program')))
            await self.say('yes',made,OK,result('It is 42.'));await self.finish()
            self.assertEqual(self.approve.await_args.args[0],'run_program');self.assertEqual(self.approve.await_args.args[1]['code'],code);self.assertEqual(self.ran[0],code)
            self.assertIn('approval',self.told[0][0]);self.assertIn('42',tasks.current.result)
            self.ran=None
            await self.say('take care of adding my numbers 2 and 40',plan(('Add them','program')))
            await self.say('yes',made,approve=False);await self.finish()
            self.assertIsNone(self.ran);self.assertEqual((tasks.current.steps[0]['state'],tasks.current.state),('skipped','failed'))
        for bot in team.BOTS.values(): self.assertNotIn('run_program',team.tools_for(bot))

    async def test_private_things_do_not_leak(self):
        self.web('nothing');(self.root/'a.txt').write_text('x')
        await self.say('organize my workspace and look up what the files are',plan(('List files','files'),('Look them up','research')))
        await self.say('yes',test_team.use('files',action='list',path='.'),'There is a.txt.',OK,test_team.use('web_search',query='a.txt'),'Unknown.',OK,result('There is one file.'))
        await self.finish()
        self.assertEqual([c.args[0] for c in self.approve.await_args_list],['web_search'])      # normally automatic, but not after reading files
        self.assertTrue(self.told[-1][1])                                                      # spoken as a private answer

    async def test_stop_and_free_microphone(self):
        started=asyncio.Event()
        async def slow(order): started.set();self.assertIsNone(registry.busy_callback.get());await asyncio.sleep(60)
        await self.say('plan our summer trip',plan(('One','think'),('Two','think')))
        with patch.object(tasks,'think',slow):
            token=registry.busy_callback.set(lambda v:None)
            try: await self.say('yes','unused')
            finally: registry.busy_callback.reset(token)
            await asyncio.wait_for(started.wait(),5)
            self.assertIn('0 of 2 steps are done. Now: One.',await self.say('how is the task going'))
            self.assertIn('It is ',await self.say('what time is it'))             # he still listens while working
            self.assertIn('still working',await self.say('compare two different trucks for me'))
            self.assertIn('stopped',await self.say('stop the task'))
        self.assertTrue(tasks.current.job.done());self.assertEqual(tasks.current.state,'stopped')

    async def test_proposed_appointment_ends_the_task(self):
        async def ask(self_,bot,chain,call): gcal.propose(do='add',event={},question='Dentist, Friday. Shall I add it?');raise team.Asked('Dentist, Friday. Shall I add it?')
        await self.say('plan my week around the dentist',plan(('Propose a time','calendar')))
        with patch.object(agent.Turn,'use',ask):
            await self.say('yes',{'tool_calls':[{'function':dict(name='calendar_add',arguments={})}]},result('Friday is free.'));await self.finish()
        self.assertTrue(self.told[-1][0].endswith('Shall I add it?'));self.assertTrue(gcal.asked_now())

    def test_wording(self):
        for s in ('build a pc','Build me a new gaming PC for 15000 kr','help me build a computer','compare the Logitech G29 and G923','plan my weekend','plan a trip to Oslo','find me the best headset under 1000 kr','organize my workspace',
                  'start a task: collect facts about otters','research electric cars and recommend one','take care of my backup plan'):
            self.assertTrue(tasks.fits(s),s)
        for s in ('build trust','what is a pc','my pc is slow','find the tallest waterfall in Norway and save it as a note','open youtube','compare','plan dentist on friday at 2','sort by price','make a pc slow','find my phone','search for headsets','how do I build a pc'):
            self.assertFalse(tasks.fits(s),s)
        for s,n in {'15000 kr':15000,'15 000 kroner':15000,'about 15k':15000,'fifteen thousand':15000,'under 12.500':12500,'in 2026':None,'for 2 people':None,'20 thousand':20000}.items():
            self.assertEqual(tasks.amount(s),n,s)

@unittest.skipUnless(os.environ.get('SANDBOX','1')=='1','needs Chromium')
class Box(unittest.IsolatedAsyncioTestCase):
    async def test_sealed(self):
        try: self.assertEqual(await sandbox.run('function run(i){return "sum "+i.a.reduce((x,y)=>x+y)}',dict(a=[1,41])),'sum 42')
        except Exception as exc:
            if 'xecutable' in str(exc): self.skipTest('Chromium is not installed')
            raise
        out=await sandbox.run('async function run(i){const r=[];for(const u of ["http://example.com","http://127.0.0.1:8766/","file:///etc/passwd"]){try{await fetch(u);r.push("OPEN")}catch(e){r.push("no")}}return r.join()+typeof WebSocket+typeof RTCPeerConnection}',{})
        self.assertEqual(out,'no,no,noundefinedundefined')
        with self.assertRaisesRegex(RuntimeError,'stopped after'): await sandbox.run('function run(i){while(true);}',{},1.5)
        with self.assertRaisesRegex(RuntimeError,'failed'): await sandbox.run('function run(i){throw new Error("x")}',{})

if __name__=='__main__':
    unittest.main()
