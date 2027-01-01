"""Before she starts: is another Maya running, and is everything there that she needs? In plain words, and without stopping anything by itself."""
import re
import sys
import time
from pathlib import Path
import places

LABEL = 'Maya '+places.VERSION
def others():
    """[(process, name of that version)] of every other Maya on this PC."""
    import psutil
    mine = {psutil.Process().pid,*(p.pid for p in psutil.Process().parents())}
    found = []
    for p in psutil.process_iter(['pid','name','cmdline']):
        try:
            line = p.info['cmdline'] or []
            if p.pid in mine or not (p.info['name'] or '').lower().startswith('python') or not any(re.fullmatch(r'(?:.*[\\/])?main\.py',a) for a in line[1:3]):
                continue
            script = next(a for a in line[1:3] if a.endswith('main.py'))
            path = Path(script) if Path(script).is_absolute() else Path(p.cwd())/script
            base = path.resolve().parent.parent
            if not (base/'plugins'/'maya_vtuber.py').is_file():
                continue                     # another program with a main.py
            found.append((p,'Maya '+base.parent.name.removeprefix('Maya-') if base.name=='Source' else 'the old Maya'))
        except (psutil.Error,OSError,StopIteration):
            continue
    ids = {p.pid for p,_ in found}
    return [(p,n) for p,n in found if p.ppid() not in ids]      # the .venv starts a second process for each

def tell(text,window=True):
    """Her start window is minimised, so what goes wrong also gets a small window of its own."""
    print(text)
    if window:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,text,LABEL,0x30|0x40000)
def broken(exc,window=True):
    """She could not start or stopped by a fault: one plain sentence for Robin, the rest in a file."""
    import traceback
    file = places.LOGS/'last-crash.txt'
    try:
        file.write_text(time.strftime('%Y-%m-%d %H:%M:%S')+'\n'+''.join(traceback.format_exception(exc)),'utf-8')
    except OSError:
        pass
    why = 'Another program already uses the address that she needs.' if isinstance(exc,OSError) and {getattr(exc,'winerror',None),exc.errno}&{10048,10013,98} else 'Something went wrong inside her program.'
    tell(f'{LABEL} stopped. {why}\n\nThe details are in {file}. Nothing was deleted.',window)

def ask(names):
    """A window of Windows with Yes and No."""
    import ctypes
    text = (f'{names} is still running, perhaps without a window, because it starts together with Windows.\n\nOnly one Maya can run at a time: they share the microphone, the keys and the graphics card.\n\n'
            f'Close {names} and start {LABEL}?')
    return ctypes.windll.user32.MessageBoxW(None,text,LABEL,0x4|0x20|0x40000)==6
def close(found):
    import psutil
    every = []
    for p,_ in found:
        try:
            every += [*p.children(recursive=True),p]
        except psutil.Error:
            continue
    mine = [p for p in every if p.name().lower().startswith('python')]
    for p in mine:
        try:
            p.terminate()
        except psutil.Error:
            pass
    psutil.wait_procs(mine,timeout=8)

def missing():
    """What is not there, in words that say what to do. Empty when all is well."""
    out = []
    if not (places.CONFIG/'.env').is_file():
        out.append(f'The settings are missing: {places.CONFIG/".env"}.')
    if not places.MODELS.is_dir():
        out.append(f'The folder with her speech models is missing: {places.MODELS}.')
    if not (places.VOICES/'kokoro'/'kokoro-v1.0.onnx').is_file():
        out.append(f'Her voice is missing: {places.VOICES/"kokoro"}.')
    return out
def ears():
    """Small models that the package for her wake word wants beside itself. A new environment does not have them, so they come from Shared."""
    import importlib.util
    import shutil
    spec = importlib.util.find_spec('openwakeword')
    have = places.MODELS/'openwakeword'
    if not spec or not spec.origin or not have.is_dir():
        return
    to = Path(spec.origin).parent/'resources'/'models'
    for f in have.iterdir():
        if not (to/f.name).is_file():
            to.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(f,to/f.name)
def ollama(url,wait=0):
    """Does the brain program answer?"""
    import urllib.request
    end = time.monotonic()+wait
    while True:
        try:
            with urllib.request.urlopen(url+'/api/version',timeout=2):
                return True
        except OSError:
            if time.monotonic()>=end:
                return False
            time.sleep(1)

def check(url,asks=True):
    """True: go on. Otherwise it has said why not."""
    if bad := missing():
        tell('\n'.join(bad)+f'\n\n{LABEL} can not start like this.',asks)
        return False
    try:
        ears()
    except OSError as exc:
        print('Her wake word may not work: '+str(exc))
    found = others()
    if found:
        names = ' and '.join(dict.fromkeys(n for _,n in found))
        if not asks or not ask(names):
            print(f'{names[:1].upper()+names[1:]} is running. Close it first, then start {LABEL} again. Nothing was changed.')
            return False
        close(found)
        if others():
            tell(f'{names[:1].upper()+names[1:]} did not close. Close it yourself, then start {LABEL} again.',asks)
            return False
    if not ollama(url):
        print('Ollama, the program with her brain, does not answer yet. I start it and wait.')
        import os,subprocess
        app = Path(os.environ.get('LOCALAPPDATA',''))/'Programs'/'Ollama'/'ollama app.exe'
        if app.is_file():
            subprocess.Popen([str(app)],creationflags=getattr(subprocess,'DETACHED_PROCESS',0))
        if not ollama(url,25):
            tell('Ollama, the program with her brain, does not answer. She starts, but she can not think before Ollama runs. Open Ollama from the start menu.',asks)
    return True
