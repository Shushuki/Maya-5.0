"""Second part of Video-Obsidian-Setup.cmd: fetches the two players for live video, once. They are kept here, so the page never
loads a script from the internet. Each file must match the checksum that the npm registry gives for exactly this version."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'python'))      # the program itself
import base64
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
from config import INTERFACE

FILES = (('hls.js','1.6.13','package/dist/hls.min.js','hls.min.js'),('mpegts.js','1.8.2','package/dist/mpegts.js','mpegts.js'))
FOLDER = INTERFACE/'hud/vendor'

def get(url):
    with urllib.request.urlopen(url,timeout=40) as r:
        return r.read(20_000_000)

def unpack(archive,integrity,inside):
    kind,_,want = integrity.partition('-')
    if kind!='sha512' or base64.b64encode(hashlib.sha512(archive).digest()).decode()!=want:
        raise ValueError('The checksum is wrong, so I did not use the file.')
    with tarfile.open(fileobj=io.BytesIO(archive),mode='r:gz') as tar:
        return tar.extractfile(inside).read()

def main():
    FOLDER.mkdir(exist_ok=True)
    for name,version,inside,file in FILES:
        about = json.loads(get(f'https://registry.npmjs.org/{name}/{version}'))
        data = unpack(get(f'https://registry.npmjs.org/{name}/-/{name}-{version}.tgz'),about['dist']['integrity'],inside)
        (FOLDER/file).write_bytes(data)
        print('Player ready:',name,version)

if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('The players for TikTok live are not ready:',str(exc)[:300],'\nEverything else works. Run this again later.')
        sys.exit(1)
