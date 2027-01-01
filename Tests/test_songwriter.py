"""Maya writes songs: what she understands, whether the words and the tune can be sung, and that a game, a stop or a fault ends well. Makes no sound, and needs no brain and no singer."""
import asyncio
import json
import random
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import songwriter as w
import team
import test_live_show as t
from test_live_show import P,stage,body
new,sing = P('maya_songwriter'),P('maya_karaoke')
stage_find = stage.find
sys.path.append(str(Path(__file__).resolve().parents[1]/'Source'/'singer'))
import band as music

ROW = dict(w.SAMPLE[1])
SONG = dict(title='Pray for Rain',mood='silly',verse=ROW['e_verse_one'],chorus=ROW['f_chorus'],second=ROW['g_verse_two'])
FAKE = """import sys,json,time,pathlib
f=pathlib.Path(sys.argv[1]);mode=(f.parent/'mode').read_text()
with open(f.parent/'starts','a') as x: x.write('x')
print(json.dumps(dict(step='part',name='verse',done=1,of=3)),flush=True)
if mode=='slow': time.sleep(30)
if mode=='broken': print(json.dumps(dict(step='error',what='Boom')),flush=True);sys.exit(1)
import numpy as np,soundfile as sf
for n in ('song.wav','vocals.wav'): sf.write(f/n,np.zeros(2400,'float32'),24000)
print(json.dumps(dict(step='ready')),flush=True)
"""

class Words(unittest.IsolatedAsyncioTestCase):
    def test_sounds(self):
        for word,count in (('cat',1),('Maya',2),('machine',2),("don't",1),('glitchy',2),('streamers',2),("dancin'",2),('blorp',1),('zzz',1),('spaghetti',3),('fire',2)):
            self.assertEqual(len(w.syllables(word)),count,word)
        self.assertEqual((w.rhyme('on my tail','lazy trail'),w.rhyme('a cat','the cat'),w.rhyme('my house','the moon')),(2,0,0))
        phones = json.loads((Path(new.SINGER)/'phones.json').read_text()) if (Path(new.SINGER)/'phones.json').is_file() else None
        said = {'en_'+x for word in ('blorptastic','quizzy','xylo','wrought','thingamajig','yowza') for x in w.sounds(word)[0]}
        self.assertFalse(phones and said-set(phones))
    def test_clean(self):
        self.assertEqual(w.clean('“Hello” — it’s [loud] 24/7!'),"Hello , it's loud !".replace(' ,',' ,'))
        self.assertEqual((w.wrong('go now'),w.wrong('a very long line that nobody could ever sing in one breath'),w.wrong('I will go where puddles go')),('too short','too long',''))
    async def test_write(self):
        asked = []
        good = json.dumps(ROW)
        long = json.dumps(dict(ROW,e_verse_one=['I have been standing here by the very old wooden door']+ROW['e_verse_one'][1:]))
        async def ask(messages,form,temperature,tokens):
            asked.append(form)
            return 'nonsense' if len(asked)==1 else long if form is w.FORM else json.dumps(dict(line="I've been standing by the door"))
        song = await w.write('an old umbrella',ask)
        self.assertEqual(song['verse'][0],"I've been standing by the door")
        async def never(text):
            return False
        with self.assertRaises(ValueError):
            await w.write('an old umbrella',ask,never)
        async def same(*a):
            return good
        with self.assertRaises(ValueError):
            await w.write('x',same,taken={'pray for rain'})
    async def test_reads_her_own_words_again(self):
        asked = []
        bad = "I eat the whole thing in a floor"
        draft = json.dumps(dict(ROW,g_verse_two=['Now the clouds are turning black','everybody runs inside',bad,'and I open up with pride']))
        async def ask(messages,form,temperature,tokens):
            last = messages[-1]['content']
            asked.append((form,last))
            if form is w.FORM:
                return draft
            if form is w.JUDGED:
                return json.dumps(dict(a_means='',b_fault='in a floor',c_good=last.split('Line: ')[1] not in (bad,'I eat a pizza in a roof')))
            return json.dumps(dict(lines=['no','I eat a pizza in a roof','You are bringing me right back','Pray for rain','x']))
        song = await w.write('an old umbrella',ask,drafts=1)
        self.assertEqual(song['second'][2],'You are bringing me right back')

    def test_rhymes_and_night(self):
        self.assertIn('same',w.rhymes('blame')[:8])     # the first eight are what she is offered
        self.assertNotIn('blame',w.rhymes('blame'))
        self.assertEqual((stage.bad('Good night chat'),stage.bad('I shine through the night')),('',''))

    def test_tunes(self):
        for seed in range(40):
            sheet = w.compose(dict(SONG,mood=w.MOODS[seed%6]),seed)
            self.assertEqual(json.loads(json.dumps(sheet))['title'],'Pray for Rain')
            self.assertEqual(len(sheet['chords']),sheet['bars'])
            self.assertEqual([l['at'] for l in sheet['lyrics']],sorted(l['at'] for l in sheet['lyrics']))
            for part in sheet['parts']:
                s = {k:part['score'][k].split() for k in ('duration','phoneme','note_pitch','note_type')}
                self.assertEqual(len({len(v) for v in s.values()}),1)
                notes = [int(p) for p,x in zip(s['note_pitch'],s['phoneme']) if x!='<SP>']
                self.assertTrue(all(57<=p<=70 for p in notes) and max(abs(a-b) for a,b in zip(notes,notes[1:]))<=9,(seed,part['name'],notes))
                self.assertGreater(min(map(float,s['duration'])),.02)
                self.assertGreater(len(set(notes)),3)
                self.assertLess(abs(sum(map(float,s['duration']))-(part['last']+.4-part['offset'])),.05)
    def test_music(self):
        for n,mood in enumerate(w.MOODS):
            sheet = w.compose(dict(SONG,mood=mood),n)
            sung = {}
            for part in sheet['parts']:
                at = np.arange(int((part['last']+.4-part['offset'])*24000))/24000
                sung[part['name']] = .3*np.sin(at*2000)*(at>1.2)
            song,voice = music.mix(sheet,sung)
            self.assertEqual((song.shape,len(voice)),((len(voice),2),len(song)))
            self.assertTrue(np.isfinite(song).all() and .5<np.abs(song).max()<=.9)
            first = sheet['lyrics'][0]['at']
            self.assertLess(np.abs(voice[:int((first-.3)*24000)]).max(),.05)
            self.assertGreater(np.abs(voice[int(first*24000):int((first+1)*24000)]).max(),.2)

    def test_quality(self):
        part = w.compose(dict(SONG),3)['parts'][0]
        x = np.zeros(int((part['last']+.4-part['offset'])*24000)+24000)
        for at,d,p in music.notes(part):
            if p:
                k = np.arange(int(d*24000))/24000
                x[int(at*24000):int(at*24000)+len(k)] = sum(.3/n*np.sin(2*np.pi*music.hz(p)*n*k) for n in (1,2,3))
        good = music.quality(part,x)
        self.assertGreater(good,.9)
        self.assertLess(music.quality(part,x[::-1]),.5)
        self.assertLess(music.quality(part,x+.2*np.random.default_rng(1).normal(size=len(x))),good)
        self.assertEqual(music.quality(part,x*0),0)

class Plugin(t.Base):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.home,self.said,self.live,self.sung,self.asked = Path(tempfile.mkdtemp()),[],False,[],[]
        (self.home/'fake').mkdir();(self.home/'fake'/'sing.py').write_text(FAKE);(self.home/'model.pt').write_text('x');(self.home/'songs').mkdir()
        (self.home/'engine.json').write_text(json.dumps(dict(cpu=[sys.executable])))
        self.mode('good')
        async def say(line,*a,**k):
            self.said.append(line);return 'said'
        async def perform(song):
            self.sung.append(song['title']);return 'said'
        async def ask(messages,form,*a,**k):
            self.asked.append(messages[-1]['content']);return json.dumps(dict(ROW))
        async def yes(text,*a):
            return True
        for p in (patch.object(new,'HOME',self.home),patch.object(new.places,'STATE',self.home),patch.object(new,'SINGER',self.home/'fake'),patch.object(new,'WAIT',.05),patch.object(sing,'FOLDERS',[self.home/'songs']),patch.object(sing,'perform',perform),
                  patch.object(stage,'say',say),patch.object(stage,'ask',ask),patch.object(stage,'allowed',yes),patch.object(stage,'called',lambda:False),patch.object(stage,'live',lambda:self.live),patch.object(team,'game',None),patch.object(team,'gaming',False)):
            p.start();self.addCleanup(p.stop)
        new.now = None
    def mode(self,name):
        (self.home/'songs'/'mode').write_text(name)
    async def done(self):
        if new.now:
            await asyncio.wait_for(asyncio.wait([new.now['job']]),20)

    async def test_sentences(self):
        for text,about,mood in (('Maya, write a song about cats','cats',''),('write me a sad song about Mondays','Mondays','sad'),('can you make a funny song about my cat for the stream','my cat','silly'),
                ('hey Maya, write your own song',' '.strip(),''),('make up a new song about losing in a video game and sing it','losing in a video game',''),('write a rock song','','angry'),('Maya write a song','',''),
                ('compose a song about pizza please','pizza',''),('write a love song about robots','robots, as a love song','sad')):
            self.assertEqual(body.parse(text),('maya_write_song',dict(about=about,mood=mood)),text)
        for text,name in (('is your song ready','maya_song_status'),("how's the song going",'maya_song_status'),('sing your new song','maya_sing_own'),('sing the song about cats','maya_sing_own'),('sing your newest song please','maya_sing_own')):
            self.assertEqual((body.parse(text) or ('',))[0],name,text)
        self.assertEqual(body.parse('Maya, sing')[0],'maya_sing')
        for text in ('play a song about cats','write a note about the song','what is that song','make a video about cats','write an email about a song','stop','stop the song','find me a song about rain','who wrote the song','write a story about a singer'):
            self.assertFalse(str((new.parse(text) or ('',))[0]).startswith('maya'),text)
        new.now = dict(step='x')
        self.assertEqual(new.parse('stop writing the song')[0],'maya_stop_writing')
        new.now = None
    async def test_sing_a_song_that_is_not_there(self):
        for text,about,mood in (('Sing a cute song about why robin is a good guy','why robin is a good guy','happy'),('Maya, sing me a sad song about Mondays','Mondays','sad'),
                ('can you sing something about rain for us','rain',''),('sing about pizza','pizza',''),('sing us a song about toasters please','toasters','')):
            self.assertEqual(body.parse(text),('maya_write_song',dict(about=about,mood=mood)),text)
        await new.maya_write_song('old umbrellas')
        await self.done()
        for text in ('sing a song about umbrellas','sing me a cute song about old umbrellas'):
            self.assertEqual(body.parse(text)[0],'maya_sing_own',text)
        self.assertEqual(body.parse('sing a new song about umbrellas')[0],'maya_write_song')
        self.assertEqual(body.parse('sing a song about old cars')[0],'maya_write_song')
        for text in ('Maya, sing','sing a song','sing for us','sing something','sing Pray for Rain','sing it again'):
            self.assertEqual(body.parse(text)[0],'maya_sing',text)

    async def test_agent_finds_the_commands(self):
        for text in ('write a song about cats','is your song ready','sing your new song'):
            self.assertTrue(asyncio.iscoroutinefunction(getattr(body,body.parse(text)[0],None)),text)
    async def test_whole_way(self):
        self.assertIn('about umbrellas',await new.maya_write_song('umbrellas'))
        self.assertIn('One masterpiece',await new.maya_write_song('dogs'))
        self.assertIn('Not yet',await new.maya_song_status())
        await self.done()
        self.assertIsNone(new.now)
        self.assertEqual(self.sung,['Pray for Rain'])
        self.assertIn('is ready',self.said[0])
        song = sing.songs()['pray for rain']
        self.assertEqual((song['rights'],len(song['lyrics']),song['about']),('own',16,'umbrellas'))
        self.assertEqual(new.newest('an umbrella')['title'],'Pray for Rain')
        self.assertIsNone(new.newest('dogs'))
        self.assertFalse(list(song['home'].glob('part-*')))
        self.assertEqual(new.parse('forget the song pray for rain')[0],'maya_forget_song')
        self.assertIn('never sing',await new.maya_forget_song('Pray for Rain'))
        self.assertFalse(sing.songs())
        self.assertIsNone(new.parse('forget the song pray for rain'))
    async def test_live_she_only_tells(self):
        self.live = True
        await new.maya_write_song('umbrellas')
        await self.done()
        self.assertEqual((len(self.said),self.sung),(1,[]))
    async def test_game_stops_the_singer_and_it_goes_on(self):
        self.mode('slow')
        await new.maya_write_song('umbrellas')
        for _ in range(200):
            await asyncio.sleep(.05)
            if 'parts are done' in new.now['step']:
                break
        team.game = ('Game',1)
        await asyncio.sleep(1.2)
        self.assertIn('game',new.now['step'])
        self.mode('good')
        team.game = None
        await self.done()
        self.assertEqual((self.sung,(self.home/'songs'/'starts').read_text()),(['Pray for Rain'],'xx'))
    async def test_card_without_room(self):
        (self.home/'engine.json').write_text(json.dumps(dict(cpu=[sys.executable],card=[sys.executable,'-c','import sys;sys.exit(3)'])))
        await new.maya_write_song('umbrellas')
        await self.done()
        self.assertEqual((self.sung,(self.home/'songs'/'starts').read_text()),(['Pray for Rain'],'x'))
    async def test_stop(self):
        self.mode('slow')
        await new.maya_write_song('umbrellas')
        await asyncio.sleep(1)
        job = new.now['job']
        self.assertIn('stopped',await new.maya_stop_writing())
        await asyncio.wait([job],timeout=9)
        self.assertTrue(job.done() and not self.said and not self.sung and not sing.songs())
    async def test_fault(self):
        self.mode('broken')
        await new.maya_write_song('umbrellas')
        await self.done()
        self.assertIn('fell apart',self.said[0])
        self.assertFalse(sing.songs())
        self.assertIsNone(new.now)
    async def test_no_engine_and_bad_subject(self):
        with patch.object(stage,'bad',lambda text:'word'):
            self.assertIn('another subject',await new.maya_write_song('something foul'))
        (self.home/'engine.json').unlink()
        self.assertIn('not installed',await new.maya_write_song('cats'))
        self.assertIsNone(new.now)

if __name__=='__main__':
    unittest.main()
