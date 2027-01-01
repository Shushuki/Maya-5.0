"""Tidying folders: moved into subfolders, never lost, and back again."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,patch
import activity,agent,config,eyes,learned,memory,organizer,recorder,registry,routing

registry.discover()

class Organizer(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.top = Path(d.name).resolve()
        self.base,self.home = self.top/'app/jarvis',self.top/'home'
        self.work,self.films = self.base/'docs/workspace',self.base/'docs/recordings'
        for p in (self.work/'Notes',self.films,*(self.base/n for n in organizer.CORE),*(self.home/n for n in ('Desktop','Downloads','Documents','Pictures','Videos','Music'))):
            p.mkdir(parents=True,exist_ok=True)
        for n in ('python/main.py','python/voice.py','plugins/a.py','Start.cmd','docs/README.md','.env','.env.example'):
            (self.base/n).write_text(n)
        self.shown = []
        self.flags = {}
        def flag(p,on):
            old = self.flags.get(p.name,False)
            self.flags[p.name] = on
            return old!=on
        for p in (patch.object(config,'BASE',self.base),patch.object(config,'CODE',self.base/'python'),patch.object(config,'DOCS',self.base/'docs'),patch.object(config,'ROOTS',[self.work]),patch.object(config,'vault',lambda:None),patch.object(recorder,'folder',lambda:self.films),
                  patch.object(learned,'FILE',self.top/'m.json'),patch.object(learned,'standard',lambda n:self.home/learned.STANDARD[n][1]),patch.object(learned,'show',lambda p:self.shown.append(Path(p)) or True),patch.multiple(learned,recent=None,recent_at=0.),
                  patch.object(organizer,'LOG',self.top/'organized.json'),patch.object(organizer,'flag',flag),patch.object(activity,'DB',self.top/'log.db'),patch.object(Path,'home',classmethod(lambda c:self.home))):
            p.start()
            self.addCleanup(p.stop)
        eyes.pending = None

    def put(self,folder,*names,days=1):
        for n in names:
            (folder/n).write_text(n)
            os.utime(folder/n,(time.time()-days*86400,)*2)

    def files(self,folder):
        return {p.relative_to(folder).as_posix():p.read_text() for p in folder.rglob('*') if p.is_file()}

    async def tool(self,tool,**args):
        return await registry.execute(dict(name=tool,arguments=args),AsyncMock(return_value=False),AsyncMock())

    async def test_own_folders_at_once_and_back(self):
        self.put(self.work,'a.PNG','b.jpg','report.pdf','idea.md','odd.xyz','sum.xlsx')
        self.put(self.work/'Notes','old plan.md',days=70)
        self.put(self.work/'Notes','new plan.md',days=3)
        self.put(self.work/'Notes','2026-01-02.md',days=90)
        self.put(self.films,'Webcam 2026-11-02 10-00-00.mp4','holiday.mp4')
        (self.work/'images').mkdir()
        self.put(self.work/'images','a.PNG')
        learned.put('files','report',str(self.work/'report.pdf'))
        before = self.files(self.base)
        said = await self.tool('organize_folder')
        self.assertIn('All tidy. I sorted 8 files',said)
        now = self.files(self.work)
        for n in ('images/a (1).PNG','images/b.jpg','images/a.PNG','Documents/report.pdf','Notes/idea.md','Misc/odd.xyz','Documents/sum.xlsx','Notes/new plan.md','Notes/2026-01-02.md'):
            self.assertIn(n,now)
        self.assertEqual(sum(n.endswith('old plan.md') and n.count('/')==2 for n in now),1)
        self.assertEqual(sorted(now.values()),sorted(v for k,v in before.items() if k.startswith('docs/workspace')))
        self.assertTrue((self.films/'holiday.mp4').exists())
        self.assertFalse((self.films/'Webcam 2026-11-02 10-00-00.mp4').exists())
        self.assertEqual(learned.load()['files']['report']['value'],str(self.work/'Documents/report.pdf'))
        self.assertTrue((self.base/'python/main.py').is_file())               # the program did not move
        self.assertIn('tidy already',await self.tool('organize_folder'))
        self.assertIn('8 files are back',await self.tool('undo_organize'))
        self.assertEqual(self.files(self.base),before)
        self.assertFalse((self.work/'Documents').exists())
        self.assertEqual(learned.load()['files']['report']['value'],str(self.work/'report.pdf'))
        self.assertIn('not organised anything',await self.tool('undo_organize'))

    async def test_program_files_are_only_hidden(self):
        with patch.object(organizer.os,'name','nt'),patch.object(organizer,'hidden',lambda p:self.flags.get(p.name,False)):
            (self.base/'.venv').mkdir()
            self.assertEqual([p.name for p in organizer.program()],['.venv'])        # nothing of the six folders, and no file
            self.assertEqual(organizer.veil(True),1)
            (self.base/'.venv-realtime').mkdir()
            organizer.again()
            self.assertTrue(self.flags['.venv-realtime'])
            self.assertEqual(organizer.veil(False),2)

    async def test_other_folders_ask_once(self):
        d = self.home/'Downloads'
        self.put(d,'setup.exe','cat.jpg','film.mkv','x.crdownload','link.lnk')
        (d/'fresh.pdf').write_text('still loading')
        said = await self.tool('organize_folder',where='downloads')
        self.assertIn('3 files',said)
        self.assertIn('Shall I?',said)
        self.assertTrue((d/'cat.jpg').exists())
        self.assertIn('Downloads is tidy',await eyes.waiting()['run'](AsyncMock()))
        self.assertEqual(set(self.files(d)),{'Installers/setup.exe','Images/cat.jpg','Videos/film.mkv','x.crdownload','link.lnk','fresh.pdf'})
        self.put(self.home/'Desktop','game.exe','note.txt')
        self.assertIn('1 file:',await self.tool('organize_folder',where='desktop'))
        # A folder that he made himself needs no question.
        await registry.execute(dict(name='make_folder',arguments=dict(name='Trips',where='documents')),AsyncMock(return_value=True),AsyncMock())
        self.put(self.home/'Documents/Trips','map.png')
        self.assertIn('Trips is tidy, and open. I sorted 1 file',await self.tool('organize_folder',where='it'))

    async def test_left_alone(self):
        for bad in (self.home,Path(self.home.anchor),*(self.base/n for n in organizer.CORE),self.base.parent):
            self.assertTrue(organizer.refuse(bad),bad)
        project = self.home/'Documents/My mod'
        (project/'.git').mkdir(parents=True)
        self.put(project,'a.png')
        self.assertIn('project',await self.tool('organize_folder',where='my mod'))
        with patch.object(config,'vault',lambda:self.home/'Documents'):
            self.assertIn('Obsidian',organizer.refuse(self.home/'Documents/Trips x'.replace(' x','')))
        self.assertTrue((project/'a.png').exists())
        out = self.top/'outside.png'
        out.write_text('x')
        os.symlink(out,self.work/'link.png')
        self.assertEqual(organizer.plan(self.work,'type',True),[])

    async def test_a_locked_file_stays_and_the_rest_can_go_back(self):
        self.put(self.work,'a.png','b.png','c.png')
        real = Path.rename
        def rename(p,to):
            if p.name=='b.png':
                raise PermissionError
            return real(p,to)
        with patch.object(Path,'rename',rename):
            self.assertIn('1 file stayed',await self.tool('organize_folder',where='workspace'))
        self.assertEqual(set(self.files(self.work)),{'Images/a.png','b.png','Images/c.png'})
        await self.tool('undo_organize')
        self.assertEqual(set(self.files(self.work)),{'a.png','b.png','c.png'})

    async def said(self,text,*more):
        """The whole way, without a model."""
        out = []
        async def emit(kind,data):
            if kind=='token':
                out.append(data)
        memo = {}
        with patch.object(agent,'chat',side_effect=AssertionError('the model was asked')):
            for t in (text,*more):
                await agent.answer(t,[],emit,lambda *a,**k:None,AsyncMock(return_value=True),lambda *a,**k:None,memo)
        return out

    async def test_the_main_folder(self):
        self.put(self.base,'cat.jpg','todo.txt','odd.zzz')
        (self.base/'My things').mkdir()
        out = await self.said("open your main folder and create separate folders for what's inside")
        self.assertIn('those stay as they are',out[0])
        self.assertIn('I sorted 3 files',out[0])
        self.assertEqual({p.name for p in self.base.iterdir()},{*organizer.CORE,'Start.cmd','.env','.env.example','My things'})
        self.assertTrue((self.work/'Images/cat.jpg').is_file())
        self.assertEqual(self.shown,[self.base])
        (self.base/'python/main.py').unlink()                      # not in six folders yet
        self.put(self.base,'main.py')
        self.assertEqual(organizer.strays(),[])

    async def test_named_by_the_user_is_done_and_opened(self):
        d = self.top/'My Folder'
        d.mkdir()
        self.put(d,'part.stl','song.mp3','a.zip','run.py','x.exe','q.docx','v.mkv','w.weird','i.png')
        out = await self.said(f'sort everything inside {d} and open it')
        self.assertIn('My Folder is tidy, and open. I sorted 9 files',out[0])
        self.assertEqual({p.name for p in d.iterdir()},set(organizer.KINDS)|{'Misc'})
        self.assertEqual(self.shown,[d])
        self.put(self.home/'Downloads','a.png')
        out = await self.said('organize my Downloads folder into separate folders')
        self.assertIn('Downloads is tidy',out[0])
        self.assertIn('no folder at',(await self.said('organize D:\\Nowhere'))[0])
        self.put(self.home/'Pictures','a.png','b.pdf')
        await self.said('organize my pictures folder')
        self.assertEqual(set(self.files(self.home/'Pictures')),{'a.png','Documents/b.pdf'})

    async def test_what_he_was_taught_goes_first(self):
        out = await self.said('Actually put .stl files in 3D_Prints instead','next time put files with invoice in the name in Bills','put videos in Clips from now on','remember to put dot psd files in Artwork')
        self.assertIn('.stl files go in 3D_Prints',out[0])
        d = self.home/'Downloads'
        self.put(d,'a.stl','b.obj','Invoice 12.pdf','c.pdf','m.mp4','e.psd')
        await self.said('organize my downloads')
        self.assertEqual(set(self.files(d)),{'3D_Prints/a.stl','3D_Models/b.obj','Bills/Invoice 12.pdf','Documents/c.pdf','Clips/m.mp4','Artwork/e.psd'})
        self.assertIn('.stl',(self.top/'m.json').read_text())
        out = await self.said('what have you learned?','forget the .stl rule','what have you learned?')
        self.assertIn('.stl files go in 3D_Prints',out[0])
        self.assertIn('no longer go in 3D_Prints',out[1])
        self.assertNotIn('3D_Prints',out[2])
        for bad in ('..','C:\\Windows','CON','\\\\server\\x'):
            with self.assertRaises(ValueError,msg=bad):
                learned.folder_name(bad)

    def test_sentences(self):
        for s in ('Organize your folders','organize your own folders so it looks clean and nice and tidy','Hey Maya, tidy up your files','clean up your workspace','can you organize your folder please','organise the folders you made','tidy yourself up','sort out your stuff','clean up the jarvis folder'):
            self.assertEqual(routing.direct(s),('organize_folder',{}),s)
        for s,want in {'organize my downloads':dict(where='downloads'),'tidy up my desktop':dict(where='desktop'),'clean up my invoices folder':dict(where='invoices'),'sort my pictures by date':dict(where='pictures',by='month'),'organize it':dict(where='it'),'tidy it up':dict(where='it'),
                       'organize the files in my downloads folder':dict(where='downloads'),'hide your program files':dict(where='program'),"open your main folder and create separate folders for what's inside":dict(where='main'),'organize the jarvis main folder':dict(where='main'),'organize my Downloads folder into separate folders':dict(where='Downloads'),
                       r'sort everything inside D:\MyFolder and open it':dict(where=r'D:\MyFolder'),'open my desktop and organize everything by type':dict(where='desktop'),'tidy up D colon backslash games stuff':dict(where=r'D:\games stuff')}.items():
            self.assertEqual(routing.direct(s),('organize_folder',want),s)
        for s in ('undo the tidying','put the files back','undo that clean up'):
            self.assertEqual(routing.direct(s),('undo_organize',{}),s)
        self.assertEqual(routing.direct('show your program files'),('undo_organize',dict(what='program')))
        for s in ('organize my calendar','clean up my inbox','organize my day','sort by price','clean the picture','organize a meeting tomorrow','tidy up my mail folder','clear your memory','sort the results by price','arrange a call with Tom','open firefox and make a note','open the calendar and add a meeting'):
            self.assertNotIn((routing.direct(s) or ('',))[0],('organize_folder','undo_organize'),s)

    async def test_whole_sentence(self):
        self.put(self.work,'a.png')
        out = []
        async def emit(kind,data):
            if kind=='token':
                out.append(data)
        with patch.object(agent,'chat',side_effect=AssertionError('the model was asked')):
            for s in ('Organize your own folders','Undo the tidying','open my documents','organize it'):
                await agent.answer(s,[],emit,lambda *a,**k:None,AsyncMock(return_value=False),lambda *a,**k:None,{})
        self.assertIn('All tidy',out[0])
        self.assertIn('back where it was',out[1])
        self.assertIn('Documents is tidy already',out[3])
