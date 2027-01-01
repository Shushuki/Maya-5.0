"""Maya 5.0: the counted report after a show. Invented viewers, a folder that is thrown away."""
import tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
import conftest
import registry
registry.discover()
import agent,director,places,practice
from Brain import show_report as r,studio
from twitch_chat import Event as E
class Report(unittest.TestCase):
    def setUp(self):
        director._known.clear(); f = tempfile.TemporaryDirectory(); self.addCleanup(f.cleanup); self.enterContext(patch.object(places,'DATA',Path(f.name))); self.addCleanup(setattr,r,'now',None); studio.begin()
    def show(self):
        r.begin('cohost')
        for e in (E('chat','Moth','secret words',id='1a'),E('chat','Moth','secret words',id='1a'),E('chat','Bo','hi there',id='2a'),E('raid','Newt',amount=14,id='3a'),E('gift','Bo',amount=5,id='4a'),E('chat','Robin','hello',owner=True,id='5a'),E('gone','Bo')): director.twice(e)
        studio.delivered('A line of hers.'); studio.mark('Raid'); r.lost(); r.now['at'] -= 1800; return r.end()
    def test_numbers(self):
        row = self.show(); self.assertEqual({k:row[k] for k in ('people','messages','raids','gifts','lines','lost','minutes')},dict(people=3,messages=2,raids=1,gifts=5,lines=1,lost=1,minutes=30))
        self.assertEqual(r.tell(),'30 minutes. 3 people wrote 2 messages, and there were 5 gifted subs, 1 raid. I said 1 line. The line to the chat broke 1 time and came back.')
        kept = (places.DATA/r.FILE).read_text('utf-8'); [self.assertNotIn(w,kept) for w in ('Moth','secret','hers')]; self.assertIn('Raid',r.page()[0]['marks'][0])
    def test_not_kept(self):
        r.begin('cohost'); self.assertIsNone(r.end()); r.begin('talk'); self.assertIsNone(r.now)
        with patch.object(practice,'now',object()): r.begin('cohost'); self.assertIsNone(r.now)
        self.assertIn('no report yet',r.tell()); (places.DATA/r.FILE).write_text('{broken'); self.assertEqual(r.rows(),[]); self.show(); self.assertEqual(len(r.rows()),1)
    def test_words(self):
        for s in ('how was the stream','show me the stream report','how many people wrote in the last show'): self.assertEqual(agent.direct(s),('show_report',{}),s)
        for s in ('how was the film','how is the show going on tv'): self.assertNotEqual((agent.direct(s) or ('',))[0],'show_report',s)
if __name__=='__main__': unittest.main()
