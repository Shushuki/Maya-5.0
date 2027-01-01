"""Send ordinary links to the user's installed Firefox via Windows process arguments."""
from pathlib import Path
from urllib.parse import urlsplit
import os
import subprocess
from config import env

def executable():
    custom = env('FIREFOX_PATH','').strip()
    paths = [Path(custom)] if custom else [
        Path(os.environ[key])/'Mozilla Firefox'/'firefox.exe'
        for key in ('ProgramFiles','ProgramFiles(x86)') if key in os.environ]
    paths += [] if custom else [Path.home()/'AppData/Local/Mozilla Firefox/firefox.exe']
    for path in paths:
        if path.is_absolute() and path.name.lower()=='firefox.exe' and path.is_file():
            return str(path)
    raise FileNotFoundError('Firefox unavailable. Set FIREFOX_PATH in .env. No other browser was opened.')

def open_window(url):
    """In a window of its own, so it can stand next to JARVIS."""
    return open_tab(url,'-new-window')

def open_tab(url=None,how='-new-tab'):
    args = [executable()]
    if url:
        u = urlsplit(url)
        if (u.scheme not in ('http','https') or not u.hostname or u.username is not None
                or '\\' in url or any(ord(c)<=32 for c in url)):
            raise ValueError('Expected HTTP(S) address without credentials or spaces')
        args.extend([how,url])
    subprocess.Popen(args,shell=False)
    return 'Sent to your installed Firefox.'
