"""Maya 5.0: the memory of 3.1 comes over without anything twice. Both memories are invented."""
import json,sqlite3,tempfile,unittest
from contextlib import closing
from pathlib import Path
import journal,merge_memory as m
def make(path,**tables):
    with closing(sqlite3.connect(path)) as db, db:
        for t,rows in tables.items():
            db.execute(f'CREATE TABLE {t}(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)')
            db.executemany(f'INSERT INTO {t}(payload) VALUES (?)',[(r if isinstance(r,bytes) else journal.protect(json.dumps(r).encode(),True),) for r in rows])
def read(path,t):
    with closing(sqlite3.connect(path)) as db: return [json.loads(journal.protect(b,False)) for b, in db.execute(f'SELECT payload FROM {t} ORDER BY id')]
class Merge(unittest.TestCase):
    def setUp(self):
        f = tempfile.TemporaryDirectory(); self.addCleanup(f.cleanup); self.a,self.b,self.k = (Path(f.name)/n for n in ('old.db','new.db','kept.db'))
        said = dict(at='2026-12-01T10:00:00+01:00',who='Robin',text='hello there',space='private',kind='talk')
        self.said,self.play = said,dict(said,text='only a rehearsal',space='practice')
        make(self.a,facts=[dict(text='My bike is green'),dict(text='i like plums'),dict(text='my favourite colour is red'),b'broken'],talks=[said,self.play],stream_memory=[dict(who='Moth',text='paints')],attacks=[dict(text='never touch')])
        make(self.b,facts=[dict(text='my bike is  green'),dict(text='my favourite colour is blue')],talks=[said])
    def test_only_what_is_missing(self):
        before = self.a.read_bytes(); got = m.merge(self.a,self.b,self.k)
        self.assertEqual({t:(len(n),*r) for t,(n,*r) in got.items()},dict(facts=(1,1,1,1),talks=(1,1,0,0),conversations=(0,0,0,0),stream_memory=(1,0,0,0)))
        self.assertEqual([r['text'] for r in read(self.b,'facts')],['my bike is  green','my favourite colour is blue','i like plums']); self.assertEqual(read(self.b,'talks'),[self.said,self.play])
        self.assertEqual(self.a.read_bytes(),before,'the other version is only read'); self.assertEqual(len(read(self.k,'facts')),2)
        with closing(sqlite3.connect(self.b)) as db: self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='attacks'").fetchone(),'the health log stays where it is')
        self.assertEqual([len(n) for n,*_ in m.merge(self.a,self.b,self.k.with_name('k2.db')).values()],[0,0,0,0],'a second time brings nothing')
if __name__=='__main__': unittest.main()
