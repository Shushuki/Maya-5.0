"""Optional local Chromium integration. Uses generated pixels, never an owner rig."""
import asyncio
import shutil
import subprocess
import struct
import unittest
import zlib
from unittest.mock import patch
from Tests import test_avatar_performance as fixtures

try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None


def pixel():
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(b'\0\xff\0\0\xff'))+chunk(b'IEND',b''))


@unittest.skipUnless(async_playwright and shutil.which('chromium'),'optional Chromium and Playwright')
class Browser(unittest.IsolatedAsyncioTestCase):
    setUp = fixtures.Extension.setUp

    async def test_dual_and_reconnect(self):
        folder=self.data/'avatar'
        folder.mkdir()
        for name in ('closed.png','open.png'):
            (folder/name).write_bytes(pixel())
        a=self.avatar_output
        out=a.Output()
        out.key='transparent'
        self.addAsyncCleanup(out.stop)
        async with async_playwright() as pw:
            if subprocess.run([shutil.which("chromium"),"--version"],capture_output=True).returncode:
                self.skipTest("Chromium launcher has no working binary")
            browser=await pw.chromium.launch(executable_path=shutil.which('chromium'))
            try:
                with patch.object(a,'OBS_PORT',0),patch.object(a,'launch') as launch:
                    await out.act('both',None)
                    for url,width in [(launch.call_args.args[0],720),(out.link(),1280)]:
                        page=await browser.new_page()
                        await page.goto(url)
                        await page.wait_for_function("document.body.style.background==='transparent'")
                        self.assertEqual(await page.eval_on_selector('canvas','c=>c.width'),width)
                        self.assertEqual(await page.eval_on_selector('canvas',
                            "c=>[...c.getContext('2d').getImageData(c.width/2,c.height/2,1,1).data]"),[255,0,0,255])
                    first=out.socket
                    await first.close()
                    async with asyncio.timeout(6):
                        while out.socket is first or len(a.DRAWING)!=2:
                            await asyncio.sleep(.05)
                    await out.stop()
                    self.assertEqual(self.signals.renderer,'vtube')
            finally:
                await browser.close()
