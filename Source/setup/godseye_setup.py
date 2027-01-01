"""Second part of Gods-Eye-Setup.cmd: fetches God's Eye View from GitHub and prepares it as its maker describes.

It is always the one version that JARVIS was made for. A newer one: put its commit number in GODSEYE_COMMIT in .env and run this again."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import io
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from config import env

COMMIT = '80e203496bdd224ce8849c638108e85e17312185'
KEEP = ('.env','.env.local','cache','.cache')

def node_ok(text):
    m = re.match(r'v(\d+)\.(\d+)',text or '')
    return bool(m) and ((int(m[1])==24 and int(m[2])>=14) or int(m[1])>=26)

def version(node):
    try:
        return subprocess.run([node,'--version'],capture_output=True,text=True,timeout=20).stdout.strip()
    except (OSError,subprocess.SubprocessError):
        return ''

def unpack(data,target):
    """The files of the ZIP without its own top folder. Nothing can end up outside the target."""
    target = target.resolve()
    with zipfile.ZipFile(data) as z:
        for info in z.infolist():
            inside = info.filename.split('/',1)[1] if '/' in info.filename else ''
            if not inside or info.is_dir():
                continue
            place = (target/inside).resolve()
            if target not in place.parents or (info.external_attr>>16)&0o170000==0o120000:
                continue
            place.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as a,open(place,'wb') as b:
                shutil.copyfileobj(a,b)

def main():
    import godseye
    node = shutil.which('node')
    have = version(node) if node else ''
    if not node_ok(have):
        print(f"God's Eye needs Node.js 24.14 or newer (24 or 26). You have {have or 'none'}.")
        return 2
    commit = env('GODSEYE_COMMIT','').strip() or COMMIT
    if not re.fullmatch(r'[0-9a-f]{40}',commit):
        print('GODSEYE_COMMIT is not a commit number.')
        return 1
    place = godseye.folder()
    mark = place/'.jarvis-version'
    if not (mark.is_file() and mark.read_text().strip()==commit):
        print("Fetching God's Eye View from github.com/bilawalsidhu/gods-eye-view. This is a big download, wait a few minutes.")
        fresh = place.with_name(place.name+'-new')
        shutil.rmtree(fresh,ignore_errors=True)
        pack = place.with_name(place.name+'.zip')
        try:
            with urllib.request.urlopen(f'https://codeload.github.com/bilawalsidhu/gods-eye-view/zip/{commit}',timeout=60) as r,open(pack,'wb') as f:
                shutil.copyfileobj(r,f)
            unpack(pack,fresh)
        finally:
            pack.unlink(missing_ok=True)
        if not (fresh/'package-lock.json').is_file():
            raise OSError('The download is not complete.')
        old = place.with_name(place.name+'-old')
        shutil.rmtree(old,ignore_errors=True)
        if place.exists():
            for name in KEEP:                    # your keys and what it already fetched
                if (place/name).exists():
                    shutil.move(str(place/name),str(fresh/name))
            place.rename(old)
        fresh.rename(place)
        shutil.rmtree(old,ignore_errors=True)
        mark.write_text(commit)
    print('Installing what it needs. This also takes a few minutes.')
    npm = shutil.which('npm')
    if not npm:
        print('npm was not found. Install Node.js again.')
        return 2
    # Its own installer leaves out the extra browser for tests in the same way.
    if subprocess.run([npm,'ci','--no-audit','--no-fund'],cwd=place,env=dict(godseye.surroundings(),PUPPETEER_SKIP_DOWNLOAD='1')).returncode:
        print('The installation of its parts failed. Check the internet and run this again.')
        return 1
    if not godseye.installed():
        print("Something is missing in God's Eye. Run this again.")
        return 1
    print("\nGod's Eye is ready. Start Maya and say: enable God's Eye.")
    return 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print("God's Eye is not ready:",str(exc)[:300])
        sys.exit(1)
