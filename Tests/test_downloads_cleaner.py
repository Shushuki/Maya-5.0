"""Sorting Downloads, in a made-up folder and never in the real one."""
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import activity,agent,eyes,learned,organizer,registry
registry.discover()
cleaner = sys.modules['jarvis_plugin_downloads_cleaner']

class Case(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.folder = self.temp/'Downloads'
        self.folder.mkdir()
        for p in (patch.object(learned,'standard',lambda name:self.folder),patch.object(organizer,'LOG',self.temp/'organized.json'),patch.object(activity,'event',lambda *a:None)):
            p.start()
            self.addCleanup(p.stop)
        token = learned.said.set('Clean my downloads folder')
        self.addCleanup(learned.said.set,'')
    def make(self,*names,age=3600,text='x'):
        for name in names:
            p = self.folder/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(text or name)
            os.utime(p,(time.time()-age,)*2)
    def there(self):
        return sorted(p.relative_to(self.folder).as_posix() for p in self.folder.rglob('*') if p.is_file())
    async def clean(self):
        async def ask(*a): self.fail('asked')
        async def log(text): pass
        name,args = agent.direct('Maya, clean my downloads folder')
        self.assertEqual(name,'clean_downloads_folder')
        return await registry.execute(dict(name=name,arguments=args),ask,log)
    async def test_six_kinds(self):
        self.make('a.JPG','b.mp4','c.mp3','d.exe','e.msi','f.zip','g.pdf','old/inside.png')
        said = await self.clean()
        self.assertEqual(self.there(),['Archives/f.zip','Audio/c.mp3','Documents/g.pdf','Images/a.JPG','Installers/d.exe','Installers/e.msi','Videos/b.mp4','old/inside.png'])
        self.assertIn('I moved 7 files in Downloads: 2 to Installers',said)
        self.assertIn('undo the tidying',said)
    async def test_what_stays(self):
        self.make('desktop.ini','film.mkv.part','x.crdownload','y.tmp','page.html','thing.stl','short.lnk')
        self.make('new.png',age=5)
        self.make('film.mkv',text='')
        (self.folder/'film.mkv').write_text('')
        os.utime(self.folder/'film.mkv',(time.time()-3600,)*2)
        before = self.there()
        said = await self.clean()
        self.assertEqual(self.there(),before)
        self.assertEqual(said,'There was nothing to sort in Downloads. I left 5 files alone that are still downloading or only just arrived. 2 files of another kind stayed where they were.')
    async def test_never_overwrites(self):
        self.make('Images/cat.png',text='old')
        self.make('Images/cat (1).png',text='older')
        self.make('cat.png',text='new')
        await self.clean()
        self.assertEqual({n:(self.folder/n).read_text() for n in self.there()},{'Images/cat.png':'old','Images/cat (1).png':'older','Images/cat (2).png':'new'})
    async def test_folder_names_in_other_letters_and_a_file_in_the_way(self):
        self.make('images/a.png','b.png','Videos','c.mp4')
        said = await self.clean()
        self.assertIn('images/b.png',self.there())
        self.assertIn('c.mp4',self.there())
        self.assertIn('1 file stayed, because it is in use',said)
    async def test_open_file(self):
        self.make('a.pdf','b.pdf')
        with open(self.folder/'a.pdf'):
            said = await self.clean()
        if os.name=='nt':
            self.assertEqual(self.there(),['Documents/b.pdf','a.pdf'])
            self.assertIn('in use',said)
    async def test_undo(self):
        self.make('a.png','b.zip')
        await self.clean()
        organizer.undo()
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()),['a.png','b.zip'])
    async def test_a_model_has_to_ask(self):
        self.make('a.png')
        learned.said.set('My PC is a mess')
        with patch.object(eyes,'pending',None):
            said = await self.clean()
            self.assertIn('Shall I?',said)
            self.assertEqual(self.there(),['a.png'])
            await eyes.pending['run'](None)
        self.assertEqual(self.there(),['Images/a.png'])
    async def test_nothing_there(self):
        self.assertEqual(await self.clean(),'There was nothing to sort in Downloads.')
        shutil.rmtree(self.folder)
        self.assertIn('cannot find',await self.clean())
    def test_sentences(self):
        for said in ('Clean up my downloads','Sort my Downloads folder into folders','Tidy the downloads folder','Organize my downloads'):
            self.assertEqual(agent.direct(said),('clean_downloads_folder',{}),said)
        self.assertEqual(agent.direct('Sort my downloads by month')[0],'organize_folder')
        self.assertEqual(agent.direct('Organize my desktop')[0],'organize_folder')

if __name__=='__main__':
    unittest.main()
