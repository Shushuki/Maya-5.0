"""Run directly on Windows with Maya closed. Only synthetic colors and local output."""
import asyncio
from pathlib import Path
import struct
import sys
import time
import zlib


def color(rgb):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))+
            chunk(b'IDAT',zlib.compress(b'\0'+rgb))+chunk(b'IEND',b''))


async def check():
    import tempfile
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/python'))
    import avatar_output
    import signals
    signals.state=lambda:dict(n=0)
    signals.speech=lambda:dict(line=1,public=True,level=int(time.monotonic()*2)%2)
    out=avatar_output.Output()
    with tempfile.TemporaryDirectory() as name:
        folder=Path(name)
        (folder/'closed.png').write_bytes(color(b'\x25\x5c\xb9'))
        (folder/'open.png').write_bytes(color(b'\xf4\x75\x5c'))
        try:
            url=await out.start(folder)
            await asyncio.to_thread(avatar_output.launch,url)
            for _ in range(45):
                if out.frames:
                    break
                await asyncio.sleep(1)
            if not out.frames:
                raise RuntimeError('No draw acknowledgement. Check Edge and the output window.')
            print('Keep the alternating blue and orange window visible for 10 seconds.')
            for label,seconds in [('Visible',10),('Covered',30)]:
                if label=='Covered':
                    print('Now cover the whole output with a game window. Do not minimize it.')
                    print('Watch the colors in your private capture preview. You have 10 seconds to cover it.')
                    await asyncio.sleep(10)
                rates=[]
                for _ in range(seconds):
                    await asyncio.sleep(1)
                    now=time.monotonic()
                    rates.append(sum(t>now-1 for t in list(out.frames)))
                print(label,'acknowledgements per second, min / mean:',min(rates),round(sum(rates)/len(rates),1))
                if not min(rates):
                    raise RuntimeError('Drawing stalled. Keep VTube Studio selected until investigated.')
            print('Check preview motion separately. Acknowledgements alone cannot verify capture.')
        finally:
            await out.stop()
            print('Close the test window.')

if __name__=='__main__':
    if sys.platform!='win32':
        raise SystemExit('This private check needs Windows and Edge.')
    asyncio.run(check())
