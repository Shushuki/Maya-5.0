"""The Tool armory: every tool has a place, the states are right, and pausing really stops things."""
import asyncio
import collections
import sys
import types
import unittest
from unittest.mock import AsyncMock,Mock,patch
import armory,gcal,main,registry,telegram_bot
registry.discover()

class Cards(unittest.TestCase):
    def test_every_tool_has_one_place(self):
        """A new tool must be put on a card, or be named as a part of Maya himself."""
        count = collections.Counter(t for c in armory.CARDS for t in c.tools)
        self.assertEqual([t for t,n in count.items() if n>1],[])
        self.assertEqual(set(count)|armory.INSIDE,set(registry.tools))
        self.assertFalse(set(count)&armory.INSIDE)
        self.assertEqual(len({c.id for c in armory.CARDS}),len(armory.CARDS))

    def test_only_apps_are_shown(self):
        with patch.object(registry,'disabled',set()):
            data = armory.show()
        names = [r['name'] for r in data['rows']]
        self.assertEqual(names.count('Google Calendar'),1)
        for small in ('Switch Brain','Which Brain','Stop Web Agent','Continue Web Agent','Calendar Next','Calendar Add'):
            self.assertNotIn(small,names)
        self.assertEqual(data['connected'],sum(r['state']=='on' for r in data['rows']))
        self.assertTrue(all(len(r['text'])<=52 for r in data['rows']))

    def test_states(self):
        card = armory.BY['calendar']
        with patch.object(registry,'disabled',set()),patch.object(gcal,'expired',set()),patch.object(gcal,'ready',lambda k:k=='calendar'):
            self.assertEqual((armory.state(card),armory.state(armory.BY['mail'])),('on','off'))
            gcal.expired.add('calendar')
            self.assertEqual(armory.state(card),'again')
            registry.disabled.update(card.tools[1:])
            self.assertEqual(armory.state(card),'again')                         # one is still on
            registry.disabled.update(card.tools)
            self.assertEqual(armory.state(card),'paused')
            registry.disabled.update(armory.BY['mail'].tools)
            self.assertEqual(armory.state(armory.BY['mail']),'off')              # what was never connected is not paused
        with patch.object(gcal,'ready',Mock(side_effect=OSError)):
            self.assertEqual(armory.state(card),'off')                           # one broken card does not hide the others
        with patch.multiple(telegram_bot,app=None,TOKEN='x',USER=1):
            self.assertEqual(armory.state(armory.BY['telegram']),'again')

    def test_google_wants_a_new_login(self):
        with patch.object(gcal,'expired',set()),patch.object(gcal,'_tokens',{}),patch.object(gcal,'load',lambda:dict(client='c',secret='s',**{gcal.SERVICES['calendar'][1]:'r'})):
            with patch.object(gcal,'_http',lambda *a,**k:(400,dict(error='invalid_grant'))),self.assertRaises(gcal.Problem):
                gcal._refresh('calendar')
            self.assertEqual(gcal.expired,{'calendar'})

class Pausing(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.s = main.Session.__new__(main.Session)
        self.s.emit = AsyncMock()
        self.saved = {}
        for p in (patch.object(main.activity,'save',self.saved.__setitem__),patch.object(main.activity,'event'),patch.object(registry,'disabled',set())):
            p.start();self.addCleanup(p.stop)
    def card(self,name):
        return next(r for r in self.s.emit.await_args.args[1]['rows'] if r['id']==name)

    async def test_all_of_an_app(self):
        await self.s.receive('armorySet',dict(id='weather',on=False))
        self.assertEqual(registry.disabled,{'weather','home_weather'})
        self.assertEqual((self.saved['plugin:weather'],self.card('weather')['state']),(False,'paused'))
        with self.assertRaises(PermissionError):
            await registry.execute(dict(name='weather',arguments={}),AsyncMock(),AsyncMock())
        await self.s.receive('armorySet',dict(id='weather',on=True))
        self.assertEqual((registry.disabled,self.card('weather')['state']),(set(),'on'))
        for bad in (dict(id='nothing',on=True),dict(id='weather',on='yes'),'weather'):
            self.s.emit.reset_mock()
            await self.s.receive('armorySet',bad)
            self.s.emit.assert_not_awaited()

    async def test_what_runs_stops_too(self):
        """Paused Telegram answers nobody, and a paused webcam is closed."""
        with patch.object(telegram_bot,'stop',AsyncMock()) as stop,patch.object(telegram_bot,'start') as start,patch.object(telegram_bot,'on',lambda:True):
            await self.s.receive('armorySet',dict(id='telegram',on=False))
            stop.assert_awaited_once();start.assert_not_called()
            await self.s.receive('armorySet',dict(id='telegram',on=True))
            start.assert_called_once()
        with patch.object(main.webcam_vision,'close_camera',AsyncMock()) as close:
            await self.s.receive('armorySet',dict(id='webcam',on=False))
            close.assert_awaited_once()

    async def test_connecting(self):
        with patch.object(gcal,'connect',AsyncMock()) as go:
            await self.s.receive('armoryConnect','mail')
            go.assert_awaited_once_with('mail')
        self.assertIn('Approve it there',self.s.emit.await_args.args[1]['hint']['text'])
        with patch.object(gcal,'connect',AsyncMock(side_effect=gcal.Problem('Run Google-Setup.cmd in the setup folder first.'))):
            await self.s.receive('armoryConnect','calendar')
        self.assertEqual(self.s.emit.await_args.args[1]['hint'],dict(id='calendar',text='Run Google-Setup.cmd in the setup folder first.'))
        await self.s.receive('armoryConnect','godseye')
        self.assertIn('Gods-Eye-Setup.cmd',self.s.emit.await_args.args[1]['hint']['text'])

if __name__=='__main__':
    unittest.main()
