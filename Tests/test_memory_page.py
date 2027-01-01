"""Maya 5.0: the page "Memory". All memories are invented and live in a folder that is thrown away."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import activity,chronicle,discreet,guard,learned,memory,stage,stream_memory
import memory_page as p
class Page(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup)
        self.home = True
        for x in (patch.object(activity,'DB',Path(folder.name)/'log.db'),patch.object(stream_memory,'_rows',None),patch.object(discreet,'alone',lambda:self.home),patch.object(stage,'showing',lambda:''),patch.object(chronicle,'_seen',(None,[]))): x.start(); self.addCleanup(x.stop)
        learned.clear(); self.addCleanup(learned.clear); self.addCleanup(setattr,memory,'on',True)
        memory.add('my bicycle is green'); memory.add('i like plum cake')
        stream_memory._add('Pixel_Moth','Pixel_Moth paints mushrooms',[0.]); stream_memory._add('TeaGoblin','TeaGoblin hates lighthouses',[0.])
    def test_nothing_until_it_is_opened(self):
        d = p.panel({}); self.assertEqual((d['counts']['fact'],d['counts']['viewer'],d['rows']),(2,2,[])); self.assertNotIn('plum',str(d))
        self.assertEqual([r['text'] for r in p.panel(dict(kind='fact'))['rows']],['i like plum cake','my bicycle is green'])
        self.assertEqual([r['text'] for r in p.panel(dict(kind='fact',search='bicycle'))['rows']],['my bicycle is green'])
        self.assertEqual(p.panel(dict(kind='talk'))['rows'],[])
    def test_correct_and_delete(self):
        key = p.rows('fact','bicycle')[0]['id']; d = p.panel(dict(kind='fact',do='edit',id=key,text='my bicycle is blue'))
        self.assertEqual(d['said'],'Corrected.'); r = p.rows('fact','bicycle')[0]; self.assertEqual((r['id'],r['text'],r['was']),(key,'my bicycle is blue',['my bicycle is green']))
        self.assertEqual(len(memory.everything()),2); self.assertIn('passwords',p.panel(dict(kind='fact',do='edit',id=key,text='my password is hunter2'))['said']); self.assertEqual(p.rows('fact','bicycle')[0]['text'],'my bicycle is blue')
        p.panel(dict(kind='fact',do='delete',id=key)); self.assertEqual([r['text'] for r in memory.everything()],['i like plum cake'])
        self.assertIn('not there',p.panel(dict(kind='fact',do='edit',id=key,text='my bicycle is red'))['said'])
    def test_a_viewer_is_forgotten(self):
        with patch('viewers.uid',lambda u:''): d = p.panel(dict(kind='viewer',do='forget',who='Pixel_Moth'))
        self.assertIn('deleted',d['said']); self.assertEqual([r['who'] for r in d['rows']],['TeaGoblin'])
    def test_closed_when_others_may_see_it(self):
        self.home = False; self.assertEqual(set(p.panel(dict(kind='fact'))),{'closed'}); self.home = True
        with patch.object(guard,'on',True): self.assertEqual(set(p.panel(dict(kind='fact',do='delete',id=1))),{'closed'})
        with patch.object(stage,'showing',lambda:'cohost'): self.assertIn('closed',p.panel(dict(kind='viewer')))
        self.assertEqual(len(memory.everything()),2)
    def test_odd_wishes(self):
        for d in (None,'x',dict(kind='health'),dict(kind='fact',do='delete',id='1'),dict(kind='talk',do='delete',id=1),dict(do='on',on='yes')): self.assertIn('counts',p.panel(d),d)
        self.assertEqual(len(memory.everything()),2)
if __name__=='__main__': unittest.main()
