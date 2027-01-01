"""For all tests: where the program is, and a place of their own for what is learned and logged."""
import json
import os
import sys
import tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent/'Source'
# Folders of their own: no test sees the settings, the memory or the logs of the real Maya. Her models are only read.
if not os.environ.get('MAYA_HOME'):
    home = Path(tempfile.mkdtemp(prefix='maya-test-'))
    (home/'Config'/'secrets').mkdir(parents=True)
    real = json.loads((HERE.parent/'Config'/'places.json').read_text('utf-8'))
    (home/'Config'/'places.json').write_text(json.dumps(dict(version=real['version'],shared=str((HERE.parent/real['shared']).resolve()),media=str(home/'media'))),'utf-8')
    os.environ['MAYA_HOME'] = str(home)
for p in (HERE,SOURCE/'setup',SOURCE/'python'):
    if str(p) not in sys.path:
        sys.path.insert(0,str(p))

# These four open a real browser and are started directly, for example: python python/tests/test_hud.py
collect_ignore = ['test_hud.py','test_phone.py','test_browser.py','test_results_dom.py']

# Tests never touch what he really learned.
import activity
import learned
import organizer
_own = Path(tempfile.mkdtemp())
activity.DB = _own/'assistant.sqlite3'
learned.FILE = _own/'jarvis_memory.json'
organizer.LOG = _own/'organized.json'
