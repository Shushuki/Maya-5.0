import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/python'))
import avatar_import as wizard


class Import(unittest.TestCase):
    def test_copy_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'source'
            src.mkdir()
            path=src/'test.model3.json'
            path.write_text(json.dumps(dict(FileReferences=dict(Moc='a.moc3',Textures=['a.png']),
                Groups=[dict(Name='LipSync',Target='Parameter',Ids=['CustomMouth'])])))
            original=path.read_bytes()
            self.assertEqual(wizard.scan([src]),[path])
            self.assertEqual(len(wizard.inspect_model(path)['missing']),2)
            for name in ['a.moc3','a.png']:
                (src/name).write_bytes(b'fixture')
            live=root/'openllm'
            live.mkdir()
            for name in ['runtime','sdk']:
                (live/name).mkdir()
            (live/'sdk/src').mkdir()
            (live/'sdk/src/lappmodel.mjs').write_text('mayaRig')
            (live/'revision.txt').write_text(wizard.setup.LOCK['commit'])
            (live/'OPEN-LLM-LICENSE.txt').touch()
            info=wizard.inspect_model(path)
            self.assertEqual(info['mapping'],{'mouth':'CustomMouth'})
            wizard.install(path,live,info['mapping'])
            self.assertIn('CustomMouth',(live/'expressions.json').read_text())
            self.assertEqual(path.read_bytes(),original)
            wizard.setup.rollback(live)
            self.assertFalse((live/'model').exists())

    def test_large_rig_can_select_last_id(self):
        w=wizard.Wizard()
        w.info=dict(params=[str(i) for i in range(98)],missing=[],mapping={})
        for _ in range(2):
            w.action('rig.next',None,None)
        self.assertIn(('97','97'),w.card()['rows'][0]['control']['choices'])
        w.action('rig.map.mouth','97',None)
        self.assertEqual(w.info['mapping']['mouth'],'97')
