"""Maya 5.0: what cannot be taken back, or leaves this PC, always asks first."""
import time,json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import conftest
import registry
registry.discover()
import team,stage
class Ask(unittest.TestCase):
    def test_no_way_back(self):
        for name in ('clean_temp_junk','upload_jarvis_to_github','sync_github_update','create_github_release'): self.assertEqual(registry.tools[name][1],'high',name)
        self.assertFalse({'clean_temp_junk','upload_jarvis_to_github','sync_github_update','create_github_release'}&set(registry.CAN_RUN))
    def test_no_brain_goes_live(self):
        for name in ('obs_go_live','obs_stop_live','obs_start_stream','obs_stop_stream'): self.assertIn(name,team.HIDDEN,name)
class Wire:
    """OBS, as obs_text.py talks to it."""
    def __init__(self,scene): self.scene,self.said = scene,[]
    def send(self,what,data=None,raw=False):
        self.said.append(what); return dict(currentProgramSceneName=self.scene,sceneItemId=4)
    def disconnect(self): pass
class PrivacyScreen(unittest.IsolatedAsyncioTestCase):
    async def asked(self,scene,private=False):
        import guard
        out = []
        for plugin,go in (('maya_vtuber',lambda m:m._obs_set_poll_overlay_visible(True)),('maya_games_and_highlights',lambda m:m._obs_toggle_text_source('MayaTriviaOverlay',Path('x.txt'),True))):
            wire = Wire(scene)
            with patch.object(guard,'_obs',lambda:wire),patch.object(stage,'private',private): await go(sys.modules['jarvis_plugin_'+plugin])
            out.append(wire.said)
        return out
    async def test_nothing_on_it(self):
        for scene in ('Privacy','Hidden','My private one'): self.assertEqual(await self.asked(scene),[['GetCurrentProgramScene']]*2)
        self.assertEqual(await self.asked('Gameplay',True),[[],[]]); self.assertEqual(await self.asked('Be Right Back',True),[[],[]])
        for said in await self.asked('Gameplay'): self.assertGreater(len(said),1)
    async def test_nothing_after_a_stop(self):
        with patch.object(stage,'_silent',time.monotonic()+60): self.assertEqual(await self.asked('Gameplay'),[[],[]])
if __name__=='__main__': unittest.main()
