"""Old entries do not say where they were said. They are private: with viewers, or while OBS streams or records, no way leads to them. All of it is invented."""
import json
import types
import unittest
from unittest.mock import patch
import test_chronicle as base
import activity,chronicle,discreet,journal,memory,practice,recollect,retell,stage,tasks

FACT,TALK,OLD,PLAY = 'my kite is orange with zebra stripes','the lamp shop sells purple lamps shaped like walnuts','the bakery had blue bread shaped like submarines','the harbour crane was painted like a giraffe'
MARKS = ('zebra','walnut','submarine','giraffe')
class Unmarked(base.Base):
    def put(self,table,**row):
        activity.query(f'CREATE TABLE IF NOT EXISTS {table}(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')
        activity.query(f'INSERT INTO {table}(payload) VALUES (?)',journal.protect(json.dumps(row).encode(),True))
    def setUp(self):
        super().setUp()
        at = lambda h,m=0:self.day(3,h,m).isoformat(timespec='seconds')
        journal.init(); chronicle._table(); memory._table()
        for mark in (dict(),dict(space='private')):          # without a mark, and with the private one
            self.put('facts',text=FACT+' '+('b' if mark else 'a'),stamp=at(9),who='Robin',**mark)
            self.put('talks',at=at(10),who='Robin',text=TALK,kind='told',show=0,source='',**mark)
            self.put('conversations',command=OLD,reply='Submarines for breakfast.',stamp=at(11),ms=900,trace=[],**mark)
        self.put('conversations',command='start practice',reply='Fine.',stamp=at(12),ms=900,trace=[])       # old, never ended, and then private talk
        self.put('conversations',command=PLAY,reply='A giraffe with a hook.',stamp=at(12,10),ms=900,trace=[])
        self.fresh()
    def ways(self):
        """{way: what it gives}: everything that leads into a prompt, an answer, a recap or a list on the screen."""
        ask = 'what did I say about the zebra kite, the walnut lamps, the submarine bread and the harbour giraffe crane?'
        out = dict(prompt=memory.prompt(ask),talks=memory.talks(ask),rows=[r.text for r in chronicle.rows()],digests=chronicle.digests(),known=tasks.known(types.SimpleNamespace(goal=ask,details='')),facts=[r['text'] for r in (memory.open_now() if hasattr(memory,'open_now') else memory.everything())],journal=journal.open_now() if hasattr(journal,'open_now') else journal.recent())
        for n,q in enumerate(('what did i say about the kite?','what did i say about the purple lamps?','what did i say about the bakery bread?','what did i say about the harbour crane?')):
            out[f'search{n}'] = [r.text for r in retell.search(q)]
            for live in (True,False):
                recollect.clear(); got = recollect.asked('Robin',q,live); out[f'asked{n}{live}'] = [got.rows if hasattr(got,'rows') else str(vars(got))] if got else ''
        for q in ('what do you remember about me','what do you remember about my kite'):
            out[q] = self.recall(q)
        out['recap'] = self.recap()
        with patch.object(journal,'day',lambda date:[dict(r,stamp=r['stamp'],status='finished') for r in journal.recent()]): out['day'] = base.tool('day_agent')
        for about in ('kite','lamps','bread'): out['forget '+about] = '' if not about else self.forget(about)
        return {k:json.dumps(v,default=str) for k,v in out.items()}
    def forget(self,about):
        """The answer to "forget ...". What is deleted comes back for the next question."""
        with patch.object(memory,'delete',lambda key:None),patch.object(chronicle,'forget_words',lambda *a:0):
            try: return base.tool('forget',about=about)
            except OSError: return ''
    def recall(self,q):
        import agent
        way = agent.direct(q)
        return base.tool(way[0],**way[1]) if way and hasattr(base.tools,way[0]) else ''
    def recap(self): return self.recall('what did we talk about last week')
    def leaks(self): return sorted({k for k,v in self.ways().items() for m in MARKS if m in v.lower()})
    def test_a_correction_does_not_tell_the_old_one(self):
        self.put('facts',text='my favourite soup is walnut soup',stamp=self.day(3).isoformat(),who='Robin'); self.air = True
        with patch.object(stage,'showing',lambda:'twitch'):
            self.assertNotIn('walnut',base.tool('correct_memory',text='my favourite soup is tomato soup')); self.assertNotIn('tomato',base.tool('suggest_memory',text='my favourite soup is pea soup'))
    def test_at_home_she_knows_it(self):
        with patch.object(stage,'showing',lambda:''): self.assertGreater(len(self.leaks()),4)
    def test_a_show(self):
        self.air = True
        with patch.object(stage,'showing',lambda:'twitch'): self.assertEqual(self.leaks(),[])
    def test_co_host_before_obs_streams(self):
        with patch.object(stage,'showing',lambda:'cohost'): self.assertEqual(self.leaks(),[])
    def test_practice_with_viewers(self):
        practice.now = types.SimpleNamespace(viewers=True,keep=False,points={}); self.addCleanup(setattr,practice,'now',None)
        with patch.object(stage,'showing',lambda:'practice'): self.assertEqual(self.leaks(),[])
    def test_obs(self):
        for on,status in ((True,{}),(False,dict(recording=True))):
            self.air = on
            with patch.object(stage,'showing',lambda:''),patch.object(stage,'find',lambda n:types.SimpleNamespace(on_air=lambda:on,status=status) if n=='obs_tools' else None): self.assertEqual(self.leaks(),[],(on,status))
if __name__=='__main__': unittest.main()
