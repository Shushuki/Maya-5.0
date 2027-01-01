"""Maya starts ComfyUI himself when it is installed and off."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock,Mock,patch
import registry
registry.discover()
comfy = sys.modules['jarvis_plugin_comfy_tools']

class Start(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree,self.temp,True)
        self.place = self.temp/'ComfyUI'/'ComfyUI_windows_portable'
        for f in ('python_embeded/python.exe','ComfyUI/main.py'):
            (self.place/f).parent.mkdir(parents=True)
            (self.place/f).touch()
        self.proc = Mock(poll=Mock(return_value=None))
        for p in (patch.multiple(comfy,HOME=self.temp,URL='http://127.0.0.1:8188'),patch.object(comfy.subprocess,'Popen',Mock(return_value=self.proc)),patch.object(comfy.asyncio,'sleep',AsyncMock())):
            p.start()
            self.addCleanup(p.stop)

    async def test_it_waits_until_comfyui_answers(self):
        with patch.object(comfy,'up',AsyncMock(side_effect=[False,False,True])):
            await comfy.answers()
        args = comfy.subprocess.Popen.call_args[0][0]
        self.assertEqual(args[0],str(self.place/'python_embeded'/'python.exe'))
        self.assertEqual(args[args.index('--listen')+1],'127.0.0.1')
        comfy.subprocess.Popen.assert_called_once()
        self.assertEqual(comfy.state(),'on')

    async def test_one_that_runs_is_left_alone(self):
        with patch.object(comfy,'up',AsyncMock(return_value=True)):
            await comfy.answers()
        comfy.subprocess.Popen.assert_not_called()

    async def test_a_crash_is_told(self):
        self.proc.poll.return_value = 1
        with patch.object(comfy,'up',AsyncMock(return_value=False)),self.assertRaisesRegex(comfy.Trouble,'run_amd_gpu.bat'):
            await comfy.answers()

    async def test_never_for_another_pc_or_when_it_is_missing(self):
        with patch.object(comfy,'up',AsyncMock(return_value=False)):
            with patch.object(comfy,'URL','http://192.168.1.9:8188'),self.assertRaisesRegex(comfy.Trouble,'does not answer'):
                await comfy.answers()
            shutil.rmtree(self.place)
            with self.assertRaisesRegex(comfy.Trouble,'does not answer'):
                await comfy.answers()
        comfy.subprocess.Popen.assert_not_called()

if __name__=='__main__':
    unittest.main()
