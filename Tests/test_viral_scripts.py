"""Scripts from a few words, ideas by number and the sound effects, with a stand-in for the local model. ffmpeg is the real one. Nothing is fetched."""
import asyncio
import json
import shutil
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import AsyncMock,patch
import numpy as np
import activity,agent,armory,learned,registry,team
registry.discover()
P = lambda name:sys.modules['jarvis_plugin_'+name]
factory,comfy,subs,assets = P('video_factory'),P('comfy_tools'),P('subtitle_tools'),P('asset_downloader')

LINES = ['Your stomach is trying to eat you.','It holds acid that strips paint off steel.','Right now that acid touches living flesh.','So your body does something desperate.','It builds a brand new wall inside.',
         'Every few days the old one melts.','But the acid is not the real danger.','The danger is the day the wall stops.','A tiny germ digs straight through it.','Doctors blamed stress for that for decades.',
         'One man did not believe a word.','So he drank the germ himself.','He got sick, and he was right.','The hole in you was alive.']
def scene(text,beat='build',sfx='whoosh'):
    return dict(beat=beat,narration_segment=text,comfy_prompt='a vivid picture',pexels_query='stomach',sfx=sfx)
def script(lines=LINES,**more):
    cues = list(factory.CUES)
    rows = [scene(t,'hook' if not n else 'payoff' if n==len(lines)-1 else 'twist' if n==len(lines)//2-1 else 'build',cues[n%6]) for n,t in enumerate(lines)]
    return dict(title='Your stomach eats itself',caption='It never stops.',hashtags=['body','science','facts'],scenes=rows,**more)

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.asked,self.answers,self.side,self.small = [],[],[],{}
        def fetch(url,limit):
            raise OSError('no internet in a test')
        self.fetch = patch.object(factory.fetching,'fetch',fetch)
        async def chat(payload):
            form = payload['format']['properties']
            side = next((k for k in ('fits','article','number','hook_fact','phrases') if k in form),None)
            if side:
                self.side.append((side,payload['messages'][1]['content']))
                given = self.small.get(side,{})
                text = json.dumps(given.pop(0) if isinstance(given,list) else given)
            else:
                self.asked.append(payload)
                text = json.dumps(self.answers.pop(0))
            for n in range(0,len(text),50):
                yield dict(content=text[n:n+50])
        for p in (self.fetch,patch.object(factory.time,'sleep',lambda s:None),patch.object(activity,'event',lambda *a:None),patch.object(comfy,'tell',AsyncMock()),patch.object(agent,'chat',chat),patch.object(comfy,'HOME',self.temp),patch.object(learned,'choices',None),
                  patch.multiple(factory,last={},written=-9e9,ideas={},LAST=self.temp/'last.json',IDEAS=self.temp/'ideas.json',SFX=self.temp/'Assets'/'SFX',PIXABAY_KEY='',job=False)):
            p.start()
            self.addCleanup(p.stop)
    async def run_tool(self,tool,**args):
        async def ask(name,args): self.fail('asked')
        async def log(text): pass
        return await registry.execute(dict(name=tool,arguments=args),ask,log)

class Rules(Case):
    async def test_a_good_script_is_taken_at_once(self):
        self.answers = [script()]
        got = json.loads(await self.run_tool('generate_video_script',topic='stomach acid'))
        self.assertEqual(len(self.asked),1)
        self.assertEqual([s['narration_segment'] for s in got['scenes']],LINES)
        self.assertEqual(set(got['scenes'][0]),{'narration_segment','comfy_prompt','pexels_query','sfx'})
        self.assertEqual(got,factory.newest())
        system,ask = (m['content'] for m in self.asked[0]['messages'])
        for rule in ('Did you know','In today\'s video','Hey guys','TWIST','like and subscribe','9:16'):
            self.assertIn(rule,system)
        self.assertIn('14 scenes',ask)
        rows = self.asked[0]['format']['properties']['scenes']
        self.assertEqual((rows['minItems'],rows['maxItems']),(11,14))

    async def test_a_broken_rule_is_asked_again_and_named(self):
        bad = script(['Did you know that your stomach eats itself?']+LINES[1:6]+['word '*30]+LINES[7:-1]+['Like and subscribe for more!'])
        for s in bad['scenes']:
            s['beat'],s['sfx'] = 'build','whoosh'
        self.answers = [bad,script()]
        got = await factory.write('stomach acid',45,'fast')
        self.assertEqual(got['scenes'][0]['narration_segment'],LINES[0])
        more = self.asked[1]['messages'][1]['content']
        for why in ('cliché','too long: 7','like and subscribe','exactly one twist, in scene 8'):
            self.assertIn(why,more)

    async def test_too_short_is_said(self):
        self.answers = [script(LINES[:5]),script()]
        await factory.write('x y',45,'fast')
        self.assertIn('longer',self.asked[1]['messages'][1]['content'])

    async def test_what_the_model_keeps_doing_wrong_is_cut_out(self):
        bad = script(['Hey guys, welcome back!','Did you know that your stomach eats itself?',*LINES[1:],LINES[3],'The hole was alive. Follow me for more!','Thanks for watching!'])
        self.answers = [bad]*factory.TRIES
        got = await factory.write('stomach acid',45,'fast')
        texts = [s['narration_segment'] for s in got['scenes']]
        self.assertEqual((len(self.asked),texts[0],texts[-1]),(3,'Your stomach eats itself.','The hole was alive.'))
        self.assertEqual(len(texts),len(set(texts)))
        self.assertEqual(got['full_narration'],' '.join(texts))

    async def test_one_sound_is_not_everywhere(self):
        bad = script()
        for n,s in enumerate(bad['scenes']):
            s['sfx'] = 'ding' if n==4 else 'whoosh'
        self.answers = [bad]
        cues = [s['sfx'] for s in (await factory.write('x y',45,'fast'))['scenes']]
        self.assertEqual(cues[4],'ding')
        self.assertTrue(all(a!=b for a,b in zip(cues,cues[1:])),cues)
        self.assertLessEqual(max(map(cues.count,cues)),3)

    async def test_every_picture_has_the_same_look(self):
        self.answers = [script(look='a thin sailor with a red beard, on a raft.')]
        got = await factory.write('raft',45,'fast')
        self.assertEqual({s['comfy_prompt'] for s in got['scenes']},{'a vivid picture. In every picture the same: a thin sailor with a red beard, on a raft. Vertical 9:16.'})

    def test_captions_stay_in_their_scene_when_the_hearing_misses_a_stretch(self):
        rows = [scene('He drank it all.'),scene('He made a hook.'),scene('Then he slept.')]
        heard = [(0,.4,'He'),(.4,.8,'drank'),(.8,1,'it'),(1,1.5,'all.'),(6.1,6.4,'Then'),(6.4,6.6,'he'),(6.6,7,'slept.')]
        got = factory.captions_of(heard,rows,[0,3,6],8)
        self.assertEqual(' '.join(w for _,_,w in got),'He drank it all. He made a hook. Then he slept.')
        self.assertTrue(all(3<=a<b<=3 -factory.PAUSE+3+.01 for a,b,_ in got[4:8]),got)
        self.assertLessEqual(got[3][1],1.6)
        self.assertEqual(got[8][:2],(6.1,6.4))
        self.assertEqual(len(factory.captions_of([],rows,[0,3,6],8)),11)

    async def test_nothing_usable(self):
        self.answers = [{},dict(scenes='x'),dict(scenes=[])]
        with self.assertRaisesRegex(RuntimeError,'usable'):
            await factory.write('x y',45,'fast')

    def test_openers(self):
        for text,want in {'Did you know that bees dance? They do.':'Bees dance. They do.','Did you know? Bees dance.':'Bees dance.','In today\'s video, we look at bees. Bees dance.':'Bees dance.','Hey everyone! Bees dance.':'Bees dance.',
                          'Visste du at bier danser?':'Bier danser.','Hi-fi sound is a lie.':'Hi-fi sound is a lie.','Hello Kitty has no mouth.':'Hello Kitty has no mouth.','Today is the day the sun dies.':'Today is the day the sun dies.'}.items():
            self.assertEqual(factory.opened(text),want)
        for fine in ('Sharks like and need cold water.','They follow the light.','Nobody will let you know the truth.','You subscribe and forget it.'):
            self.assertIsNone(factory.FLUFF.search(fine),fine)

    def test_every_length_has_scenes_of_about_three_seconds(self):
        for seconds in (10,30,45,60,90,180):
            count = max(4,min(factory.SCENES-4,round(seconds/factory.CUT)))
            self.assertTrue(2.4<=seconds/count<=3.6,(seconds,count))
            self.assertLessEqual(800+150*count,9400)

FACTS = [f'Fact {c} is strange.' for c in 'abcdefgh']
class Facts(Case):
    def pages(self,articles,seen):
        """A Wikipedia with these articles: {title: text}"""
        from urllib.parse import parse_qs,urlsplit
        def fetch(url,limit):
            q = {k:v[0] for k,v in parse_qs(urlsplit(url).query).items()}
            seen.append((urlsplit(url).hostname,q.get('srsearch') or q.get('titles') or q.get('gsrsearch')))
            if q.get('list')=='search':
                data = dict(search=[dict(title=t,snippet=f'a <span class="x">{t}</span> &amp; more') for t in articles])
            elif 'gsrsearch' in q:
                data = dict(pages=[dict(title=t,index=n,extract=x) for n,(t,x) in enumerate(articles.items())])
            else:
                data = dict(pages=[dict(extract=articles[q['titles']])])
            return json.dumps(dict(query=data)).encode(),'application/json',url
        return patch.object(factory.fetching,'fetch',fetch)

    async def test_the_facts_come_from_the_article(self):
        seen = []
        self.small = dict(article=dict(article='Gastric acid'),number=dict(number=2),fits=dict(fits=True,facts=FACTS),hook_fact=dict(hook_fact=1,hook='Your stomach eats metal.',twist_fact=2,twist='But it is also alive.',payoff_fact=3,payoff='It ate its own discoverer.'))
        self.answers = [script()]
        with self.pages({'Acid':'x','Gastric acid':'The acid is strong. '*20},seen):
            got = json.loads(await self.run_tool('generate_video_script',topic='stomach acid. A possible first line: Acid lives in you.'))
        self.assertEqual(seen,[('en.wikipedia.org','Gastric acid'),('en.wikipedia.org','stomach acid'),('en.wikipedia.org','Gastric acid')])
        self.assertIn('The acid is strong.',dict(self.side)['fits'])
        self.assertIn('a Acid & more',dict(self.side)['number'])
        ask = self.asked[0]['messages'][1]['content']
        self.assertIn('- Fact a is strange.',ask)
        self.assertIn('Scene 8: But it is also alive.',ask)
        texts = [s['narration_segment'] for s in got['scenes']]
        self.assertEqual((texts[0],texts[7],texts[-1]),('Your stomach eats metal.','But it is also alive.','It ate its own discoverer.'))       # fixed, whatever the model wrote
        self.assertEqual(got['source'],'Wikipedia: Gastric acid')
        self.assertEqual(factory.clean(got)['source'],got['source'])

    async def test_an_article_about_something_else_is_left_out(self):
        seen = []
        self.small = dict(article=dict(article='x'),number=dict(number=1),fits=[dict(fits=False,facts=['A glass planet.']),dict(fits=False,facts=FACTS)])
        with self.pages({'Globus':'An art project. '*20},seen):
            self.assertEqual(await factory.research('glass rain'),(FACTS,''))
        self.assertIn('no article',self.side[-1][1])
        self.small['fits'],self.small['number'] = dict(fits=False,facts=FACTS),dict(number=0)
        with self.pages({'Globus':'An art project. '*20},seen):
            self.assertEqual((await factory.research('glass rain'))[1],'')
        with patch.object(registry,'disabled',{'web_search'}),self.pages({'Globus':'x'},seen):
            seen.clear()
            await factory.research('glass rain')
            self.assertEqual(seen,[])                   # Web Search is switched off, so nothing leaves the PC

    async def test_the_three_lines_keep_the_rules(self):
        good = dict(hook_fact=1,hook='Bees can count.',twist_fact=2,twist='But they forget at night.',payoff_fact=3,payoff='One of them learned zero.')
        self.small = dict(hook_fact=[dict(good,hook='Did you ever see a bee that counts all the flowers in a field? It can.',payoff='What do you think?',twist_fact=1),good])
        self.assertEqual(await factory.spine('bees',FACTS),dict(hook='Bees can count.',twist='But they forget at night.',payoff='One of them learned zero.'))
        self.assertEqual(len(self.side),2)
        for why in ('hook has','payoff is a question','same fact'):
            self.assertIn(why,self.side[1][1])
        long = 'one of them learned what zero is after many weeks in a very small room'
        self.small = dict(hook_fact=dict(good,payoff=long))
        self.assertEqual(set(await factory.spine('bees',FACTS)),{'hook','twist'})
        self.small = {}
        self.assertEqual(await factory.spine('bees',FACTS),{})
        got = factory.mended(factory.clean(script(['Bees can count.','He caught a shark and drank its blood quickly.','A bee is small.','But he caught a shark and drank its blood.','One learned zero.'])),dict(twist='But he caught a shark and drank its blood.'))
        self.assertEqual([s['narration_segment'] for s in got['scenes']][1:3],['A bee is small.','But he caught a shark and drank its blood.'])

    async def test_one_fact_told_ten_times(self):
        same = ['Its skin is broken.']+[f'The skin {w} never heals again.' for w in 'one two six ten red big old new low hot far sad'.split()]
        wrong = ' '.join(factory.faults(script(same),factory.clean(script(same)),60,'octopus'))
        self.assertIn('repeat what another scene said',wrong)
        self.assertIn('Too many scenes are about',wrong)

    async def test_ideas_are_about_real_articles(self):
        seen,long = [],'It began on a cold night, and nobody has found out why until this day. '*4
        names = ['Lake Natron','Glass (film)','List of lakes','Disappearance of Ann','Ghost lake','Boiling Lake']
        self.small = dict(phrases=dict(phrases=['deadly lake']))
        rows = lambda *n:dict(ideas=[dict(article=k,title=f'{w} water',hook='It kills.') for k,w in n])
        self.answers = [rows((1,'Stone'),(1,'Same'),(9,'Invented'),(2,'Haunted')),rows((3,'Hot'))]
        with self.pages({n:long for n in names},seen):
            got = await factory.brainstorm('lakes',3)
        self.assertEqual([(r['title'],r['about']) for r in got],[('Stone water','Lake Natron'),('Haunted water','Ghost lake'),('Hot water','Boiling Lake')])
        self.assertEqual(factory.chosen(1),'Stone water (Lake Natron). A possible first line: It kills.')
        self.assertEqual({h for h,_ in seen},{'en.wikipedia.org'})

class Ideas(Case):
    def rows(self,*titles):
        return dict(ideas=[dict(title=t,hook='Did you know that '+t.lower()+'?') for t in titles])

    async def test_ideas_and_then_one_by_its_number(self):
        self.answers = [self.rows('1. Glass rain','Glass rain','A dead star'),self.rows('Black ice')]
        said = await self.run_tool('say_video_ideas',niche='space',count=3)
        self.assertEqual(said.splitlines()[1:4],['1. Glass rain','2. A dead star','3. Black ice'])
        self.assertIn('exactly 1 ideas',self.asked[1]['messages'][1]['content'])
        self.assertIn('- Glass rain',self.asked[1]['messages'][1]['content'])
        self.assertEqual(agent.direct('Number two.'),('make_video_idea',dict(number=2)))
        factory.ideas = {}                      # as after a restart
        self.assertIsNone(factory.picked('number 2'))
        self.assertEqual(factory.picked('build idea number 2'),('make_video_idea',dict(number=2)))
        with patch.object(factory,'write',AsyncMock(return_value=factory.clean(script()))) as write,patch.object(factory,'ready'),\
             patch.object(factory,'make',AsyncMock(return_value=dict(file=str(self.temp/'v.mp4'),seconds=44.0))) as make:
            said = await self.run_tool('make_video_idea',number=2,source='own')
        self.assertEqual(write.call_args.args[0],'A dead star')
        self.assertEqual(make.call_args.args[2],'own')
        self.assertIn('Your video is ready, 44 seconds',said)
        self.assertIn('not looked up',said)
        self.assertIn('1 to 3',await self.run_tool('make_video_idea',number=9))

    async def test_the_tool_for_the_model(self):
        self.answers = [self.rows(*(f'{c} idea' for c in 'abcdefghij'))]
        got = json.loads(await self.run_tool('brainstorm_viral_topics',niche='space'))
        self.assertEqual([r['number'] for r in got['ideas']],list(range(1,11)))
        self.answers = [self.rows('k idea')]
        await factory.brainstorm('Space',1)                 # the same niche again: not the same ideas
        self.assertIn('- a idea',self.asked[-1]['messages'][1]['content'])

    def page(self,away=False):
        sent = []
        async def emit(kind,data): sent.append(data)
        factory.visual.current,factory.visual.kept[:] = None,[]
        for p in (patch.object(factory.sfx,'play'),patch.object(registry,'away',lambda *a:away)):
            p.start();self.addCleanup(p.stop)
        factory.visual.out.set(emit)
        self.addCleanup(lambda:(factory.visual.out.set(None),setattr(factory.visual,'current',None)))
        return sent

    async def test_the_list_on_the_page(self):
        sent = self.page()
        self.answers = [self.rows('Glass rain','Black ice','A dead star')]
        said = await self.run_tool('say_video_ideas',niche='space',count=3)
        self.assertEqual([(d['mode'],d['loading'],len(d['rows'])) for d in sent],[('ideas',True,0),('ideas',False,3)])
        self.assertEqual(sent[0]['id'],sent[1]['id'])
        self.assertEqual([r['title'] for r in sent[1]['rows']],['Glass rain','Black ice','A dead star'])
        self.assertIn('on the screen',said)
        self.assertNotIn('Glass rain',said)
        self.assertIn('2. Black ice',factory.visual.kept[-1]['text'])
        factory.ideas['at'] -= 9999         # still on the page, so a number is about it
        self.assertEqual(agent.direct('Number three'),('make_video_idea',dict(number=3)))
        self.assertEqual(agent.direct('Close the ideas'),('close_visualizer',{}))
        with patch.object(factory,'produce',AsyncMock(return_value='made')) as produce,patch.object(factory,'ready',side_effect=RuntimeError('No key.')) as ready:
            self.assertIn('from 1 to 3',await self.run_tool('make_video_idea',number=9))
            self.assertEqual(await self.run_tool('make_video_idea',number=3),'No key.')
            self.assertEqual(len(sent),2)                   # the list is still there to pick from
            ready.side_effect = None
            self.assertEqual(await self.run_tool('make_video_idea',number=3),'made')
        self.assertIsNone(sent[-1])
        self.assertEqual(produce.call_args.args[0].split(' (')[0].split('.')[0],'A dead star')
        for said in ('Show me the ideas again','show the video ideas','Show the ideas in the visualizer','bring back the ideas'):
            self.assertEqual(agent.direct(said),('show_video_ideas',{}),said)
        self.assertNotEqual((agent.direct('Give me video ideas') or ('',))[0],'show_video_ideas')
        self.assertIn('on the screen',await self.run_tool('show_video_ideas'))
        self.assertEqual(len(sent[-1]['rows']),3)

    async def test_the_list_goes_away_when_it_fails_and_stays_closed(self):
        sent = self.page()
        self.answers = [{}]*3
        self.assertIn('could not think',await self.run_tool('say_video_ideas',niche='space'))
        self.assertIsNone(sent[-1])
        async def closed(*a):
            factory.visual.current = None
            return [dict(title='Glass rain',hook='',about='')]
        with patch.object(factory,'brainstorm',closed):
            self.assertIn('1. Glass rain',await self.run_tool('say_video_ideas',niche='space'))
        self.assertTrue(sent[-1]['loading'])

    async def test_no_card_on_the_phone(self):
        sent = self.page(away=True)
        self.answers = [self.rows('Glass rain')]
        self.assertIn('1. Glass rain',await registry.tools['say_video_ideas'][2]('space',1))
        self.assertEqual(sent,[])

    async def test_no_list_and_no_ideas(self):
        self.assertIn('no list of ideas',await self.run_tool('make_video_idea',number=1))
        self.answers = [{}]*3
        self.assertIn('could not think',await self.run_tool('say_video_ideas',niche='space'))

    async def test_what_is_missing_is_said_before_the_script(self):
        with patch.object(factory,'write',AsyncMock()) as write,patch.object(factory,'OWN',self.temp/'own'):
            self.assertIn('Put your own clips',await self.run_tool('video_from_topic',topic='bees',source='own'))
        write.assert_not_called()

class Sentences(Case):
    def test_ideas(self):
        for said,want in {'Maya, give me 10 viral video ideas for space.':dict(niche='space',count=10),'Give me ten viral video ideas for horror stories':dict(niche='horror stories',count=10),
                          'brainstorm viral topics about football':dict(niche='football'),'Give me some TikTok ideas for the gaming niche':dict(niche='gaming'),
                          'Suggest 5 new YouTube Shorts ideas about history':dict(niche='history',count=5),'I need video ideas for my cooking channel':dict(niche='cooking')}.items():
            self.assertEqual(agent.direct(said),('say_video_ideas',want),said)
        for said in ('Give me 10 video ideas','Give me ideas for dinner','Give me a topic','What are good gift ideas for my mother'):
            self.assertNotEqual((agent.direct(said) or ('',))[0],'say_video_ideas',said)

    def test_numbers(self):
        factory.ideas = dict(niche='space',rows=[dict(title=str(n),hook='') for n in range(10)],at=time.monotonic())
        for said,want in {'Build number 3':dict(number=3),'number three':dict(number=3),'3':dict(number=3),"I'll take the third one":dict(number=3),'Make video number 10 with ComfyUI':dict(number=10,source='comfyui'),
                          'the first one':dict(number=1),'Make idea 4 using stock footage':dict(number=4,source='pixabay'),'Go with number 7':dict(number=7),'Do the second idea':dict(number=2)}.items():
            self.assertEqual(agent.direct(said),('make_video_idea',want),said)
        for said in ('Make 3 videos','Take 5','Give me 3','Set a timer for 3 minutes','Open number 3','Read the second one','Volume 3','Build number 3 with my sister'):
            self.assertNotEqual((agent.direct(said) or ('',))[0],'make_video_idea',said)
        self.assertEqual(agent.direct('Give me 5 more video ideas'),('say_video_ideas',dict(niche='space',count=5)))
        with patch.object(learned,'choices',dict(until=time.time()+60,found=[],name='x')):
            self.assertNotEqual((agent.direct('number two') or ('',))[0],'make_video_idea')         # an answer to "Which one?"
        factory.ideas['at'] -= factory.JUST+1
        self.assertNotEqual((agent.direct('3') or ('',))[0],'make_video_idea')
        self.assertEqual(agent.direct('Build number 3')[0],'make_video_idea')
        factory.ideas['at'] -= factory.FRESH
        self.assertNotEqual((agent.direct('Build number 3') or ('',))[0],'make_video_idea')
        self.assertEqual(agent.direct('Build idea 3')[0],'make_video_idea')

    def test_a_topic_is_enough(self):
        for said,want in {'Make a video about cats':dict(topic='cats'),'Make me a 30 second TikTok about black holes with ComfyUI':dict(topic='black holes',seconds=30,source='comfyui'),
                          'Create a funny YouTube Short about people with bad luck':dict(topic='people with bad luck',style='funny'),'make a one-minute video about the Titanic using my own clips':dict(topic='the Titanic',seconds=60,source='own')}.items():
            self.assertEqual(agent.direct(said),('video_from_topic',want),said)
        self.assertEqual(agent.direct('Write a viral script about bees'),('write_video_script',dict(topic='bees',style='viral')))
        for said in ('Make a video about it','Make a Blender video about cats','Make a video of a wolf running','Make a video call','Write a Python script for renaming files','Make a meme about cats'):
            self.assertNotEqual((agent.direct(said) or ('',))[0],'video_from_topic',said)

    def test_registered(self):
        self.assertIn('brainstorm_viral_topics',armory.BY['video_factory'].tools)
        names = team.tools_for(team.BOTS['jarvis'])
        self.assertIn('brainstorm_viral_topics',names)
        for name in factory.INNER:
            self.assertNotIn(name,names)

@unittest.skipUnless(shutil.which('ffmpeg'),'needs ffmpeg')
class Sounds(Case):
    async def beep(self,cue,name,credit='CC0, no credit needed',hz=900):
        folder = factory.SFX/assets.slug(factory.CUES[cue])
        folder.mkdir(parents=True,exist_ok=True)
        await subs.run('-f','lavfi','-i',f'sine={hz}:duration=0.5','-af','adelay=300','-y',folder/name)
        with (folder/'credits.txt').open('a',encoding='utf-8') as f:
            f.write(f'{name} | "x" by Bo on Freesound | {credit} | https://freesound.org/s/1/\n')

    def voice(self,seconds):
        with wave.open(str(self.temp/'voice.wav'),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(factory.RATE)
            f.writeframes((np.sin(np.arange(int(seconds*factory.RATE))*.05)*8000).astype(np.int16).tobytes())

    async def test_each_sound_at_the_start_of_its_scene_and_softer_than_the_voice(self):
        await self.beep('whoosh','01_a.mp3')
        await self.beep('whoosh','02_b.mp3','CREDIT NEEDED, https://creativecommons.org/licenses/by/4.0/')
        await self.beep('deep boom','01_c.mp3','CREDIT NEEDED, https://creativecommons.org/licenses/by/4.0/')
        self.voice(9)
        rows = [scene('a',sfx='whoosh'),scene('b',sfx='deep boom'),scene('c',sfx='heartbeat'),scene('d',sfx='')]
        with patch.object(assets,'KEY',''):
            path,used,credits = await factory.noises(rows,[0,2,4,6],9,self.temp,comfy.tell)
        self.assertEqual(used,['whoosh','deep boom'])
        self.assertEqual(len(credits),1)                    # the free file was taken for the whoosh
        self.assertTrue(credits[0].startswith('Sound: "x" by Bo'),credits)
        with wave.open(str(path)) as f:
            x = np.abs(np.frombuffer(f.readframes(f.getnframes()),np.int16).astype(float))
        at = lambda a,b:x[int(a*factory.NOISE):int(b*factory.NOISE)].max()
        self.assertGreater(at(0,.1),500)                    # the silence in front of it is gone
        self.assertEqual(at(1,1.85),0)
        self.assertGreater(at(1.9,2.05),500)
        self.assertEqual(at(3,9),0)
        self.assertLess(x.max(),8000*.75)
        self.assertAlmostEqual(len(x)/factory.NOISE,9,delta=.01)

    async def test_missing_sounds_are_fetched_once_and_never_stop_the_video(self):
        self.voice(3)
        calls = []
        def sounds(stop,words,count,low,high,root,what,rules):
            calls.append((words,count))
            if words=='glitch':
                raise RuntimeError('Freesound has no glitch')
            folder = assets.place(root,words)
            shutil.copy(self.temp/'voice.wav',folder/'01_x.wav')
        rows = [scene('a',sfx='riser'),scene('b',sfx='glitch'),scene('c',sfx='riser')]
        with patch.object(assets,'KEY','k'),patch.object(assets,'sounds',sounds):
            for _ in range(2):
                path,used,credits = await factory.noises(rows,[0,1,2],3,self.temp,comfy.tell)
                self.assertEqual((used,credits),(['riser','riser'],[]))
        self.assertEqual(sorted(calls),[('glitch',3),('glitch',3),('riser',3)])
        (factory.SFX/'riser'/'01_x.wav').write_text('broken')
        with patch.object(assets,'KEY',''):
            self.assertEqual(await factory.noises(rows,[0,1,2],3,self.temp,comfy.tell),(None,[],[]))
            self.assertEqual(await factory.noises([dict(narration_segment='old script')],[0],3,self.temp,comfy.tell),(None,[],[]))

    async def test_every_mix_works(self):
        self.voice(3)
        tone = self.temp/'tone.wav'
        shutil.copy(self.temp/'voice.wav',tone)
        async def one(n,music,fx):
            extra = [a for x in (fx,music) if x for a in ('-i',tone)]
            await subs.run('-f','lavfi','-i','color=red:size=64x64:duration=3','-i',tone,*extra,'-filter_complex',factory.mix(3,music,fx),'-map','[sound]','-t','3','-y',self.temp/f'o{n}.wav')
            return (await subs.probe(self.temp/f'o{n}.wav'))[0]
        for length in await asyncio.gather(*(one(n,m,f) for n,(m,f) in enumerate(((None,None),(tone,None),(None,tone),(tone,tone))))):
            self.assertAlmostEqual(length,3,delta=.1)

    async def test_a_scene_that_nobody_filmed_does_not_stop_the_video(self):
        rows = [dict(scene('a'),pexels_query=q) for q in ('bees','nothing','flowers')]
        async def search(c,site,words,length,used):
            return None if words=='nothing' or words in used else (words,'https://cdn.pixabay.com/x.mp4','by '+words)
        class Answer:
            status = 200
            async def __aenter__(self): return self
            async def __aexit__(self,*a): pass
            @property
            def content(self): return self
            async def iter_chunked(self,n): yield b'x'
        with patch.object(factory,'search',search),patch.object(factory.aiohttp.ClientSession,'get',lambda *a,**k:Answer()):
            files,credits = await factory.stock(rows,self.temp,[3]*3,comfy.tell,'pixabay')
        self.assertEqual((len(files),credits),(3,['by bees','by flowers']))

if __name__=='__main__':
    unittest.main()
