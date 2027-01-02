"""No downloads, credentials, stream, real model or Windows APIs."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/avatar'))
import setup_openllm as setup


class Setup(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.path=self.root/'test.model3.json'
        self.output=self.root/'out'
        self.output.mkdir()
        self.refs=dict(Moc='maya.moc3',Textures=['textures/t.png'],
                       Expressions=[dict(Name='Grin',File='Grin.exp3.json')],
                       Motions=dict(Idle=[dict(File='idle.motion3.json',Sound='private.wav')]))
        self.path.write_text(json.dumps(dict(FileReferences=self.refs)))
        for name in ['maya.moc3','textures/t.png','Grin.exp3.json','idle.motion3.json','private.wav','secret.json']:
            (self.root/name).parent.mkdir(exist_ok=True)
            (self.root/name).write_bytes(b'test')

    def test_import_and_expression(self):
        mapping=self.root/'model_dict.json'
        mapping.write_text(json.dumps([dict(url='/models/test.model3.json',emotionMap={'joy':0})]))
        setup.import_model(self.path,self.output,mapping)
        self.assertEqual(json.loads((self.output/'expressions.json').read_text())['happy'],'Grin')
        self.assertFalse((self.output/'model/private.wav').exists())
        self.assertFalse((self.output/'model/secret.json').exists())
        self.assertNotIn('Sound',(self.output/'model/model.model3.json').read_text())
        self.assertIn('Sound',self.path.read_text())

    def test_local_paths(self):
        for name in ('../x.json','https://example.org/x.json','/x.json','missing.json','test%2fsecret.json'):
            with self.assertRaises(ValueError):
                setup.asset(self.root,name)

    def test_strip_only_node_uses_verified_temporary_compiler(self):
        import hashlib
        import io
        import zipfile
        from subprocess import CompletedProcess
        name='node-v24.24.0-win-x64'
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as archive:
            archive.writestr(name+'/node.exe',b'test compiler')
        raw=data.getvalue()
        sums=(hashlib.sha256(raw).hexdigest()+'  '+name+'.zip').encode()
        with patch.object(setup.sys,'platform','win32'), patch.object(setup.shutil,'which',return_value='node26'), \
             patch.object(setup,'download',side_effect=[sums,raw]), \
             patch.object(setup.subprocess,'run',side_effect=[CompletedProcess([],1),CompletedProcess([],0)]) as run:
            binary=setup.node_binary(self.root)
        self.assertEqual(Path(binary).read_bytes(),b'test compiler')
        first,second=[c.args[0] for c in run.call_args_list]
        self.assertIn("mode:'transform'",first[-1])
        self.assertEqual(second,[binary,'-e',first[-1]])

    def test_corrupt_sdk_stops_before_compiler(self):
        with patch.object(setup,'download',return_value=b'tampered'), patch.object(setup,'node_binary') as compiler:
            with self.assertRaisesRegex(ValueError,'checksum mismatch'):
                setup.build(self.root,self.output)
            compiler.assert_not_called()

    def test_rollback(self):
        live=self.root/'live'
        live.mkdir()
        (live/'keep').touch()
        setup.activate(self.output,live)
        self.assertFalse((live/'keep').exists())
        setup.rollback(live)
        self.assertTrue((live/'keep').exists())

    def test_failed_activation(self):
        live=self.root/'live'
        live.mkdir()
        (live/'keep').touch()
        with self.assertRaises(FileNotFoundError):
            setup.activate(self.root/'missing',live)
        self.assertTrue((live/'keep').exists())

    def test_private_complete_setup(self):
        import os
        import subprocess
        source=os.environ.get('MAYA_TEST_WEBSDK')
        if not source:
            self.skipTest('Set MAYA_TEST_WEBSDK to a pinned WebSDK checkout for the integration test')
        core=self.root/'live2dcubismcore.min.js'
        core.write_text('/* Live2DCubismCore placeholder for setup only */')
        args=['setup','--model',str(self.path),'--core',str(core),'--sdk-source',source]
        with patch.object(setup,'ROOT',self.root),patch.object(sys,'argv',args):
            setup.main()
        live=self.root/'Data/avatar/openllm'
        self.assertEqual(len(list((live/'sdk').rglob('*.mjs'))),55)
        self.assertEqual((live/'revision.txt').read_text(),setup.LOCK['commit'])
        from shutil import copyfile
        copyfile(setup.HERE/'openllm.mjs',live/'openllm.mjs')
        subprocess.run(['node',str(Path(__file__).with_name('avatar_sdk_check.cjs')),str(live)],check=True,timeout=20)
        setup.rollback(live)
        self.assertFalse(live.exists())

    def test_zip_core(self):
        file=self.root/'fake.zip'
        with setup.zipfile.ZipFile(file,'w') as z:
            z.writestr('sdk/Core/live2dcubismcore.min.js',b'/* Live2DCubismCore placeholder */')
        setup.import_core(file,self.output)
        self.assertTrue((self.output/'runtime/live2dcubismcore.min.js').exists())


if __name__=='__main__':
    unittest.main()
