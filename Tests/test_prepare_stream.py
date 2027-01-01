"""Maya 5.0: "Prepare for stream". OBS, Twitch and the brain are small stand-ins."""
import asyncio
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
import conftest
import registry
registry.discover()
import agent
import guard
import prepare_stream as p
import stage
import twitch_chat
obs = sys.modules['jarvis_plugin_obs_tools']

def tools(scenes=p.NEED,mic=False,desk=False,size=1080,live=False):
    answers = dict(GetVideoSettings=dict(outputWidth=size*16//9,outputHeight=size,fpsNumerator=60,fpsDenominator=1),GetStats=dict(availableDiskSpace=500*1024),GetSpecialInputs=dict(desktop1='Desktop Audio',mic1='Mic/Aux',mic2=None))
    asked = []
    def ask(what,**k):
        asked.append(what)
        return dict(inputMuted=desk if k['inputName']=='Desktop Audio' else mic) if what=='GetInputMute' else answers[what]
    return SimpleNamespace(look=lambda:dict(on=True,live=live,scene=(scenes or [''])[0]),scenes=list(scenes),ask=ask,Problem=obs.Problem,asked=asked)
class Obs(unittest.IsolatedAsyncioTestCase):
    async def states(self,**k):
        self.t = tools(**k)
        with patch.object(p,'_obs',lambda:self.t): return {r['name']:r['state'] for r in await p.obs()}
    async def test_all_well(self):
        self.assertEqual(set((await self.states()).values()),{'green'})
        self.assertFalse([a for a in self.t.asked if a.startswith(('Start','Stop','Set')) or 'Service' in a],'only looks, and never asks for the stream key')
    async def test_what_is_wrong(self):
        s = await self.states(scenes=('Main',));self.assertEqual(s['Privacy scene'],'red')
        s = await self.states(desk=True,mic=True,size=2160);self.assertEqual((s['My voice in OBS'],s['Your voice in OBS'],s['Picture size']),('red','yellow','yellow'))
        self.assertEqual((await self.states(live=True))['OBS'],'yellow')
    async def test_closed(self):
        def look(): raise obs.Problem('OBS is not connected.')
        with patch.object(p,'_obs',lambda:SimpleNamespace(look=look,Problem=obs.Problem)): rows = await p.obs()
        self.assertEqual([r['state'] for r in rows],['red'])
class Others(unittest.IsolatedAsyncioTestCase):
    async def test_twitch(self):
        async def good(name,heard,stopped,log): log('Joined #x');await asyncio.sleep(9)
        async def dead(name,heard,stopped,log): await asyncio.sleep(9)
        with patch.object(stage,'find',lambda n:SimpleNamespace(TWITCH_CHANNEL='x')):
            with patch.object(twitch_chat,'read',good): self.assertEqual((await p.twitch())['state'],'green')
            real = asyncio.wait_for
            with patch.object(twitch_chat,'read',dead),patch.object(p.asyncio,'wait_for',lambda c,t:real(c,.05)): self.assertEqual((await p.twitch())['state'],'red')
    async def test_privacy_left_on(self):
        with patch.object(guard,'on',True): r = await p.safety()
        self.assertEqual((r['state'],r['fix']),('red','privacyOff'))
    async def test_brain(self):
        with patch.object(stage,'ask',AsyncMock(return_value='ready')): self.assertEqual((await p.brain())['state'],'green')
        with patch.object(stage,'ask',AsyncMock(side_effect=asyncio.TimeoutError)): out = await p.run(dict(Brain=p.brain))
        self.assertEqual((out['state'],out['rows'][0]['fix']),('red','brain'))
    async def test_a_broken_check_is_never_green(self):
        async def bad(): raise KeyError('x')
        out = await p.run(dict(Card=bad));self.assertEqual(out['state'],'yellow');self.assertIn('look yourself',out['rows'][0]['text'])
    async def test_private_windows_without_their_titles(self):
        import eyes
        with patch.object(eyes,'windows',lambda:[SimpleNamespace(own=False,exe='firefox.exe',title='CANARY-5 - Inbox - Gmail'),SimpleNamespace(own=False,exe='lfs.exe',title='Live for Speed')]): r = await p.windows()
        self.assertEqual(r['state'],'yellow');self.assertNotIn('CANARY',r['text']);self.assertNotIn('lfs',r['text'])
    async def test_words(self):
        row = lambda s,n:p.row(n,s,'Text one. Text two.')
        self.assertIn('Not ready',p.say(dict(rows=[row('red','OBS'),row('green','x')])));self.assertIn('worth a look',p.say(dict(rows=[row('yellow','Card')])));self.assertIn('yourself',p.say(dict(rows=[row('green','x')])))
        for s in ('prepare for stream','Maya, get ready for the stream','are we ready to go live','check everything before the stream','stream check'): self.assertEqual(agent.direct(s),('prepare_for_stream',{}),s)
        for s in ('prepare for the exam','are you ready','get ready','start the stream'): self.assertNotEqual((agent.direct(s) or ('',))[0],'prepare_for_stream',s)
if __name__=='__main__': unittest.main()
