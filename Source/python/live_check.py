"""Loads the files of an update once, in a program of its own, before Maya takes them. It is started by live_update.py and never by hand.

It has an empty home, so no memory, no settings and no key of Robin is there. Threads, other programs and the internet are switched off in here. It says "ok", or what went wrong in one line.
"""
import importlib
import importlib.abc
import importlib.util
import json
import sys
import tempfile
import threading
from pathlib import Path

def main():
    job = json.loads(Path(sys.argv[1]).read_text('utf-8'))
    root = Path(job['root'])
    import os
    os.environ['MAYA_HOME'] = tempfile.mkdtemp(prefix='maya-check-')
    os.environ['OLLAMA_URL'] = 'http://127.0.0.1:9'
    for key in [k for k in os.environ if k.endswith(('_KEY','_TOKEN','_PASSWORD'))]:
        del os.environ[key]
    import socket
    import subprocess
    def no(*a,**k):
        raise OSError('an update is only looked at in here')
    threading.Thread.start = lambda self:None
    subprocess.Popen.__init__ = no
    socket.socket.connect = no
    sys.path.insert(0,str(root/'Source'/'python'))
    sys.path.append(str(root))
    staged = {}
    for rel,path in job['files'].items():
        p = Path(rel)
        if p.suffix=='.py' and p.parts[0]=='Brain':
            staged['Brain.'+p.stem] = path
        elif p.suffix=='.py' and p.parts[:2]==('Source','python'):
            staged[p.stem] = path
    class Find(importlib.abc.MetaPathFinder):
        def find_spec(self,name,path=None,target=None):
            return importlib.util.spec_from_file_location(name,staged[name]) if name in staged else None
    sys.meta_path.insert(0,Find())
    for name in staged:
        if name not in job.get('leave',()):
            importlib.import_module(name)
    for rel,path in job['files'].items():
        p = Path(rel)
        if p.suffix=='.py' and p.parts[:2]==('Source','plugins'):
            key = 'jarvis_plugin_'+p.stem
            spec = importlib.util.spec_from_file_location(key,path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[key] = module
            spec.loader.exec_module(module)
    print('ok')

if __name__=='__main__':
    home = None
    try:
        main()
        code = 0
    except ModuleNotFoundError as exc:
        print(f'It needs "{exc.name}", and that is not there.')
        code = 1
    except BaseException as exc:
        import traceback
        rows = traceback.extract_tb(exc.__traceback__)
        print(f'{type(exc).__name__}: {str(exc)[:200]}'+(f' ({Path(rows[-1].filename).name}, line {rows[-1].lineno})' if rows else ''))
        code = 1
    import os
    import shutil
    if 'maya-check-' in os.environ.get('MAYA_HOME',''):
        shutil.rmtree(os.environ['MAYA_HOME'],ignore_errors=True)
    sys.stdout.flush()
    os._exit(code)
