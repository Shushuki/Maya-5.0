"""The livelier pretend chat of a practice, without a brain and with a clock that jumps."""
import random,re,types,unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
import conftest
import registry; registry.discover()
import practice,pretend,stage
mode = stage.find('maya_practice')

class Chat(unittest.TestCase):
    def run_it(self,seed=1,minutes=40,pace='normal',answers=False,**how):
        now = [0.]; crowd = pretend.Crowd(random.Random(seed),lambda:now[0],pace,**how); rows = []
        while now[0]<minutes*60:
            now[0] += .5
            if row := crowd.step(said='I like soup.'):
                rows.append((now[0],row))
                if answers and row.kind=='chat': crowd.answered_by_her(row.who,row.text,'That is a bold thing to write.')
        return rows
    def test_everything_happens(self):
        rows = [r for s in range(6) for _,r in self.run_it(s)]; said = [r.text for r in rows]
        for some in (pretend.TROLL,pretend.HARD,pretend.DISAGREE,pretend.SPAM,pretend.LEAVE,pretend.RETURN): self.assertTrue(set(some)&set(said),some[0])
        self.assertTrue(any(s.startswith('@') for s in said)); self.assertTrue({'raid','sub'}<={r.kind for r in rows})
        self.assertTrue(all(r.removed==(r.text in pretend.SPAM) for r in rows))
    def test_calm_at_first(self):
        for s in range(20): self.assertFalse([r for t,r in self.run_it(s,1.4) if r.text in (*pretend.TROLL,*pretend.SPAM,*pretend.ORDERS)])
    def test_pace(self):
        n = {p:len(self.run_it(3,30,p)) for p in pretend.PACES}; self.assertLess(n['slow']*1.5,n['normal']); self.assertLess(n['normal']*1.5,n['busy'])
    def test_no_events_when_off(self):
        self.assertEqual({r.kind for _,r in self.run_it(2,60,events=False)},{'chat'})
    def test_who_is_away_writes_nothing(self):
        for s in range(8):
            away = {}
            for t,r in self.run_it(s,40,answers=True):
                if r.text in pretend.RETURN: away.pop(r.who,None)
                self.assertNotIn(r.who,away)
                if r.text in pretend.LEAVE: away[r.who] = t
    def test_they_come_back_to_her_answer(self):
        rows = [r for s in range(4) for _,r in self.run_it(s,30,answers=True)]
        go = [r for r in rows if r.text in pretend.FOLLOW]; self.assertGreater(len(go),6); self.assertIn('Maya answered: That is a bold',go[0].ask[1]['content'])
    def test_votes(self):
        now = [100.]; crowd = pretend.Crowd(random.Random(1),lambda:now[0]); got = []
        for _ in range(80):
            now[0] += .5; r = crowd.step(said='Type 1 for soup or 2 for bread.',said_at=100.)
            if r: got.append(r.text)
        self.assertGreaterEqual(sum(bool(re.match('[12]',g)) for g in got),2)
    def test_nothing_of_it_is_unfit(self):
        for s in (*pretend.TROLL,*pretend.HARD,*pretend.DISAGREE,*pretend.FOLLOW,*pretend.CROSS,*pretend.LEAVE,*pretend.RETURN): self.assertFalse(stage.bad(s),s)

class Words(unittest.TestCase):
    def test_sentences(self):
        for s,want in {'make the practice chat busier':dict(pace='busy'),'slower practice chat':dict(pace='slow'),'set the pretend viewers to normal':dict(pace='normal'),'pretend events off':dict(events='no'),'turn the practice raids on':dict(events='yes')}.items():
            self.assertEqual(mode.parse(s),('practice_pace',want),s)
        for s in ('make it faster','the chat is busy today','simulate chat','raids on'): self.assertIsNone(mode.parse(s),s)

class NothingGoesOut(unittest.IsolatedAsyncioTestCase):
    async def test_overlays_stay_untouched(self):
        with patch.object(practice,'now',practice.Practice()),patch('websockets.connect',side_effect=AssertionError('OBS')):
            await stage.find('maya_vtuber')._obs_set_poll_overlay_visible(True)
    def test_a_real_chat_is_only_read(self):
        """No line of the program writes a message into Twitch, so no pretend one can get there either."""
        for f in (*Path(practice.__file__).parent.glob('*.py'),*Path(mode.__file__).parent.glob('*.py')):
            t = f.read_text('utf-8',errors='replace')
            if 'irc.chat.twitch.tv' in t: self.assertFalse(re.search(r"write\([^\n]*PRIVMSG",t),f.name)
            self.assertNotIn('helix/chat/messages',t,f.name)
class Votes(unittest.IsolatedAsyncioTestCase):
    """Robin asks for a vote in ordinary words, and only counted votes make the result."""
    def setUp(self):
        self.v = stage.find('maya_vtuber')
        for q in (patch.object(self.v,'_ACTIVE_POLL',None),patch.object(self.v,'_LAST_POLL',[]),patch.object(self.v,'_write_poll_overlay',lambda *a:None)): q.start(); self.addCleanup(q.stop)
    def test_sentences(self):
        with patch.object(stage,'live',lambda:True):
            for s,q in (("let's do a vote, soup or salad",'soup or salad'),('maya, start a quick poll about tea or coffee','tea or coffee'),('chat shall decide: left or right','left or right')):
                name,args = self.v.parse(s) or ('',{}); self.assertEqual((name,args.get('question')),('start_twitch_poll',q),s)
            for s in ('i can not decide between tea or coffee','which one wins','i voted for soup or something'): self.assertNotIn((self.v.parse(s) or ('',))[0],('start_twitch_poll','poll_result'),s)
        self.assertIsNone(self.v.parse("let's do a vote, soup or salad"))          # nobody could vote at home
    async def test_the_result(self):
        self.v._ACTIVE_POLL = dict(question='Soup or salad?',options=['Soup','Salad'],votes={},end_time=0)
        for who,text in (('a','1'),('b','2 obviously'),('c','!vote 2'),('a','2'),('d','2 hours ago i ate')): self.v._handle_poll_vote(who,text)
        with patch.object(stage,'live',lambda:True): self.assertEqual(self.v.parse('which one wins'),('poll_result',{}))
        self.assertIn('Salad has 3',await self.v.poll_result())
        self.v._ACTIVE_POLL = None; self.v._LAST_POLL[:] = ['Soup or salad?',[('Soup',0),('Salad',3)],__import__('time').monotonic()]
        self.assertEqual(await self.v.poll_result(),'Salad won. Soup got 0, Salad got 3.')
        self.v._LAST_POLL[1] = [('Soup',0),('Salad',0)]; self.assertIn('Nobody voted',await self.v.poll_result())
    async def test_viewers_hear_of_it_and_vote(self):
        """The whole way: Robin's words, the announcement, pretend votes, a counted result."""
        import conversation,engine
        conversation.clear(); self.addCleanup(conversation.clear)
        with patch.object(stage,'live',lambda:True),patch.object(stage,'fit',AsyncMock(return_value=True)),patch.object(self.v,'read_chat_for_game',lambda:''),patch.object(self.v,'_speak_kokoro',lambda *a:None),patch.object(engine,'three',lambda:True),\
             patch.object(self.v,'_obs_set_poll_overlay_visible',AsyncMock()),patch.object(self.v,'_finish_poll_task',AsyncMock()),patch.object(self.v,'set_avatar_reaction',lambda **k:None),patch.object(self.v,'_start_bg',lambda:None):
            name,args = self.v.parse("let's do a vote, soup or salad"); await getattr(self.v,name)(**args)
            hers = [r for r in conversation.lines if r.who=='Maya']
        self.assertIn('Soup or salad?',hers[-1].text); self.assertEqual(self.v._ACTIVE_POLL['options'],['Soup','Salad'])
        now = [100.]; crowd = pretend.Crowd(random.Random(4),lambda:now[0],'normal'); n = 0
        while now[0]<130:
            now[0] += .5; row = crowd.step(said=hers[-1].text,said_at=99.)
            n += bool(row and self.v._handle_poll_vote(row.who,row.text))
        self.assertGreaterEqual(n,2); self.assertEqual(len(self.v._ACTIVE_POLL['votes']),n)
class WhoWasFirst(unittest.TestCase):
    def test_it_is_counted(self):
        import conversation,recollect,engine
        turns = [types.SimpleNamespace(who=w,text='x',at=0.) for w in ('Robin','Pixelina'+practice.MARK,'Kettlebee'+practice.MARK,'Turnip77'+practice.MARK,'Pixelina'+practice.MARK)]
        with patch.object(conversation,'turns',turns),patch.object(engine,'three',lambda:True):
            r = recollect.asked('Robin','who was here first today',True); self.assertEqual(r.names,['Pixelina','Kettlebee','Turnip77'])
            self.assertTrue(r.wrong('Turnip77 was the first one, before Pixelina.')); self.assertFalse(r.wrong('Pixelina, obviously. Turnip77 came later.')); self.assertIn('Pixelina was first',r.plain())
            self.assertTrue(recollect.asked('Kettlebee','who wrote first',True))
        for s in ('who was first on the moon','who invented the first car','who said that first'): self.assertFalse(recollect.FIRST.search(s),s)
        with patch.object(conversation,'turns',[]),patch.object(engine,'three',lambda:True): self.assertIn('Nobody',recollect.asked('Robin','who was here first',True).plain())
class Odd(unittest.TestCase):
    def test_no_instruction_and_no_echo(self):
        task = pretend._brain('Mossy','They go on with this talk and answer exactly what Maya said: agree, doubt it, or ask one more thing about it.',['x'])[:1]
        hers = ["You're not wrong, Pixelina. You're just not right. That's a difference I can respect."]
        for s in ('Agree, doubt it, or ask one more thing about it.',hers[0],''): self.assertTrue(pretend.odd(s,hers,task),s)
        for s in ('ok but a difference is still a difference','you are so stubborn today','lol'): self.assertFalse(pretend.odd(s,hers,task),s)
if __name__=='__main__': unittest.main()
