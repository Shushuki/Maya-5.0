"""The six folders: everything is where the program looks for it, and nothing lies loose beside them."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import config

BASE = Path(__file__).resolve().parents[1]/'Source'
SIX = {'setup','python','plugins','interface','docs','sounds'}

class Layout(unittest.TestCase):
    def test_only_six_folders(self):
        self.assertEqual(config.BASE,BASE)
        folders = {p.name for p in BASE.iterdir() if p.is_dir() and not p.name.startswith(('.','__'))}
        self.assertLessEqual(SIX,folders)
        self.assertFalse({n for n in ('hud','phone','firefox-helper','models','workspace','generated_studio')}&folders)
        self.assertFalse([p.name for p in BASE.glob('*.py')]+[p.name for p in BASE.glob('*-Setup.cmd')])

    def test_every_file_the_program_opens_is_there(self):
        for folder,names in {config.CODE:('main.py','pointer.py','screen_elements.ps1','media.ps1','teach_watch.ps1','firefox_results.ps1','godseye_bridge.mjs','godseye_page.js','live.py','realtime_worker.py'),
                             config.INTERFACE:('hud/index.html','hud/hud.js','hud/style.css','phone/index.html','phone/phone.js','firefox-helper/manifest.json','studio_shell.html'),
                             config.SETUP:('requirements.txt','Setup.cmd','prepare.py','studio_setup.py'),config.DOCS:('README.md',),BASE.parent:('Start Maya 5.0.bat','Config/.env.example','Config/places.json')}.items():
            for n in names:
                self.assertTrue((folder/n).is_file(),folder/n)

    def test_the_scripts_start_files_that_exist(self):
        for script in (BASE/'setup').glob('*.cmd'):
            text = script.read_text('utf-8')
            self.assertIn('cd /d "%~dp0'+'.."',text,script.name)
            for name in re.findall(r'\b((?:python|setup|docs|interface|plugins)\\[\w\\.-]+)',text):
                self.assertTrue((BASE/name.rstrip('.').replace('\\','/')).exists(),f'{script.name}: {name}')
            self.assertFalse(re.findall(r'python\.exe (?:-B )?\w+\.py',text),script.name)

    def test_every_module_is_found(self):
        # As Start.cmd and the setup scripts do it: from the main folder, with nothing on the path
        code = 'import sys,runpy;sys.path[:]=[p for p in sys.path if p and "Source" not in p];sys.path.insert(0,sys.argv[1]);import config;import activity,organizer,learned;print(config.BASE)'
        out = subprocess.run([sys.executable,'-B','-c',code,str(BASE/'python')],cwd=BASE,capture_output=True,text=True)
        self.assertEqual(out.stdout.strip(),str(BASE),out.stderr[-600:])

    def test_the_workspace_and_what_is_learned(self):
        self.assertEqual(config.ROOTS[0],config.DATA/'workspace')
        for file in (BASE/'python').glob('*.py'):
            text = file.read_text('utf-8')
            self.assertNotRegex(text,r"BASE/'(?:models|hud|phone|sounds|workspace|assistant\.sqlite3|\.\w+\.dpapi|jarvis_memory\.json)",file.name)
