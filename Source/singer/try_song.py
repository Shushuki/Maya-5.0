"""Makes one song from start to end without Maya's program, and without a sound: python singer\\try_song.py cats silly
Run it with the .venv of the program. It uses the real brain and the real singer, and puts the song in Data/output/Songs."""
import asyncio
import json
import sys
import time
from pathlib import Path
home = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(home/'python'),str(home/'python'/'tests')]
about,mood = (sys.argv[1:]+['',''])[:2]
sys.argv = sys.argv[:1]
from test_live_show import P
new = P('maya_songwriter')
P('maya_karaoke')

async def main():
    mine,since = dict(about=about,step='',since=time.time()),time.time()
    async def watch():
        old = ''
        while True:
            if mine['step']!=old:
                old = mine['step']
                print(round(time.time()-since),'s',old,mine.get('title',''),flush=True)
            await asyncio.sleep(.5)
    side = asyncio.ensure_future(watch())
    row = await new.make(about,mood,mine)
    side.cancel()
    print(round(time.time()-since),'s ready:',json.dumps({k:str(v) if k=='home' else v for k,v in row.items()},indent=1))

asyncio.run(main())
