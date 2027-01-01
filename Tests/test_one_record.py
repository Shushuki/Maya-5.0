"""One health log for all versions, without a change in its plugin and without opening it. The records in here are invented."""
import hashlib
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import activity,config,one_record,places,registry
registry.discover()
plugin = sys.modules['jarvis_plugin_seizure_tracker']
MAIN = Path(places.__file__).resolve().parents[2]

class Record(unittest.TestCase):
    def test_the_plugin_is_byte_for_byte_the_same(self):
        self.assertEqual(hashlib.sha256(Path(plugin.__file__).read_bytes()).hexdigest(),(Path(__file__).parent/'health_plugin.sha256').read_text().strip())
    def test_the_real_setting_names_one_file(self):
        named = json.loads((MAIN/'Config'/'places.json').read_text('utf-8')).get('health_file')
        self.assertTrue(named)
        path = (MAIN/os.path.expandvars(named)).resolve()
        self.assertEqual(path.name,'seizures.dpapi')
        self.assertNotIn(MAIN,path.parents)                      # not a second record inside this version
    def test_the_program_uses_that_file(self):
        with patch.object(activity,'DB',config.DATA/'assistant.sqlite3'):
            self.assertEqual(Path(plugin.file()),Path(places.HEALTH))
    def test_a_test_database_never_leads_there(self):
        with patch.object(activity,'DB',Path('C:/somewhere/else/x.db')):
            self.assertEqual(Path(plugin.file()).parent,Path('C:/somewhere/else'))

if __name__=='__main__':
    unittest.main()
