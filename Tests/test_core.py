import tempfile
import asyncio
import sys
import unittest
from unittest.mock import patch,AsyncMock
from pathlib import Path
from jsonschema import ValidationError
import agent,registry,main,activity

registry.discover()

class Core(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db = patch.object(activity,'DB',Path(directory.name)/'test.db')
        db.start()
        self.addCleanup(db.stop)

    async def test_one_shot(self):
        gate = main.Gate(AsyncMock())
        task = asyncio.create_task(gate.ask('shell',{}))
        await asyncio.sleep(0)
        ticket,future = gate.pending
        gate.resolve('wrong',True)
        self.assertFalse(future.done())
        gate.resolve(ticket,False)
        gate.resolve(ticket,True)
        self.assertFalse(await task)
        self.assertIsNone(gate.pending)

    async def test_bad_argument(self):
        approve = AsyncMock()
        with self.assertRaises(ValidationError):
            await registry.execute(dict(name='shell',arguments=dict(command='unknown')),approve,AsyncMock())
        approve.assert_not_called()

    async def test_paths(self):
        files = sys.modules['jarvis_plugin_files']
        with tempfile.TemporaryDirectory() as folder,patch.object(files,'ROOTS',[Path(folder).resolve()]):
            with self.assertRaises((ValueError,PermissionError)):
                files.checked('../other')
            for name in ('a.txt','b.txt'):
                files.checked(name).write_text('Test')
            with self.assertRaises(FileExistsError):
                files.change('rename','a.txt','b.txt')
            self.assertEqual(files.files('read','a.txt'),'Test')
            call = dict(name='change_file',arguments=dict(action='mkdir',path='Demo'))
            with self.assertRaises(registry.Declined):
                await registry.execute(call,AsyncMock(return_value=False),AsyncMock())
            self.assertFalse(files.checked('Demo').exists())
            await registry.execute(call,AsyncMock(return_value=True),AsyncMock())
            self.assertTrue(files.checked('Demo').is_dir())

    async def test_stream(self):
        spoken = []
        async def fake(payload):
            if payload['messages'][-1]['role']=='user':
                yield {'tool_calls':[{'function':dict(name='local_time',arguments={})}]}
            else:
                self.assertEqual(payload['messages'][-1]['tool_name'],'local_time')
                yield {'content':'Good morning.'}
                self.assertEqual(spoken,['Good morning.'])
                yield {'content':' Sir'}
        with patch.object(agent,'chat',fake):
            await agent.answer('Time?',[],AsyncMock(),lambda text:spoken.append(text.strip()) if text.strip() else None,AsyncMock())
        self.assertEqual(spoken,['Good morning.','Sir'])

if __name__=='__main__':
    unittest.main()
