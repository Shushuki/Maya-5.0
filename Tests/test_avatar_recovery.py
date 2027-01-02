import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Source/avatar'))
import recovery


class Recovery(unittest.TestCase):
    def test_personal_changes_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            old=root/'installed'
            new=root/'checkout'
            name='Source/python/main.py'
            extra='Source/python/avatar_extra.py'
            for path in (old,new):
                (path/name).parent.mkdir(parents=True)
            (old/name).write_text('old')
            (new/name).write_text('new')
            (new/extra).write_text('new')
            (old/'Data').mkdir()
            (old/'Data/owner').write_text('unchanged')
            files={f:[recovery.digest(old/f),recovery.digest(new/f)] for f in (name,extra)}
            with patch.object(recovery,'FILES',files),patch.object(recovery,'SOURCE',new):
                recovery.change(old)
                (old/name).write_text('my changes')
                with self.assertRaises(ValueError):
                    recovery.change(old,True)
                self.assertEqual((old/name).read_text(),'my changes')
                (old/name).write_text('new')
                recovery.change(old,True)
                self.assertEqual((old/name).read_text(),'old')
                self.assertFalse((old/extra).exists())
                self.assertEqual((old/'Data/owner').read_text(),'unchanged')
