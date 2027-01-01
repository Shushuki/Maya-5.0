"""Job 14 step 4: Twitch follow, sub, gift, raid, bits, a double message, a dropped line, and an expired sign-in.

The stand-in is local. Nothing here talks to the real Twitch, and no real token is used.
"""
import asyncio
import ssl
import unittest
from unittest.mock import patch
import conftest
import twitch_chat
import twitch_reader
from twitch_standin import CLIENT, EXPIRED, ROBIN, TOKEN, StandIn


def line(tags, command, text=''):
    body = f'@{tags} :tmi.twitch.tv {command} #shadowghostytv'
    return body + (f' :{text}' if text else '')


CHAT = line('display-name=Ann;login=ann;user-id=1;id=chat-1', 'PRIVMSG', 'hello')
BITS = line('display-name=Ann;login=ann;user-id=1;id=bits-1;bits=100', 'PRIVMSG', 'cheer')
SUB = line('display-name=Ann;login=ann;user-id=1;id=sub-1;msg-id=sub;msg-param-cumulative-months=2', 'USERNOTICE')
GIFT = line('display-name=Ann;login=ann;user-id=1;id=gift-1;msg-id=submysterygift;msg-param-mass-gift-count=5', 'USERNOTICE')
RAID = line('display-name=Ann;login=ann;user-id=1;id=raid-1;msg-id=raid;msg-param-displayName=Ann;msg-param-viewerCount=12', 'USERNOTICE')


class Local(twitch_reader.Reader):
    def __init__(self, stand):
        super().__init__(CLIENT, ROBIN)
        self.api = stand.origin
        self.validate = stand.origin + '/validate'
        self.socket = stand.socket
        self.stand = stand

    def redirect(self, target):
        return target

    async def pause(self, n):
        await asyncio.sleep(0.01)


class TwitchStandIn(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.stand = await StandIn().start()
        self.addAsyncCleanup(self.stand.stop)

    async def test_follow_and_a_double_eventsub_message(self):
        reader = Local(self.stand)
        queue = asyncio.Queue()
        task = asyncio.create_task(reader.run(TOKEN, queue))
        try:
            first = await asyncio.wait_for(queue.get(), 3)
            self.assertEqual(first.kind, twitch_reader.FOLLOW)
            self.assertEqual(first.name, 'Ann')
            await asyncio.sleep(0.2)
            self.assertTrue(queue.empty(), 'the same EventSub message was taken twice')
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

    async def test_expired_sign_in_is_refused(self):
        reader = Local(self.stand)
        with self.assertRaises(twitch_reader.ReaderError):
            await reader.run(EXPIRED, asyncio.Queue())

    async def test_a_dropped_eventsub_line_connects_again(self):
        self.stand.drop_next = True
        reader = Local(self.stand)
        queue = asyncio.Queue()
        task = asyncio.create_task(reader.run(TOKEN, queue))
        try:
            first = await asyncio.wait_for(queue.get(), 3)
            self.assertEqual(first.name, 'Ann')
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

    async def _hear_chat(self, lines, drop_after=None):
        heard = []
        stop = asyncio.Event()

        async def take(event):
            heard.append(event)
            if drop_after and len(heard) == drop_after:
                await self.stand.drop_chat()
            if any(e.id == 'bits-1' for e in heard) or len(heard) >= len({line for line in lines}):
                stop.set()

        self.stand.chat = list(lines[:drop_after] if drop_after else lines)
        real_open = asyncio.open_connection

        async def open_plain(host, port, ssl=None):
            return await real_open('127.0.0.1', self.stand.irc_port)

        with patch.object(twitch_chat, 'HOST', '127.0.0.1'), patch.object(twitch_chat, 'PORT', self.stand.irc_port), patch.object(twitch_chat.asyncio, 'open_connection', open_plain), patch.object(twitch_chat.ssl, 'create_default_context', lambda: None):
            task = asyncio.create_task(twitch_chat.read('shadowghostytv', take, stop.is_set, lambda t: None))
            try:
                if drop_after:
                    await asyncio.sleep(0.2)
                    self.stand.chat = list(lines[drop_after:])
                    # the reader waits, then joins again and gets the rest
                    for raw in lines[drop_after:]:
                        await self.stand.send_chat(raw)
                await asyncio.wait_for(stop.wait(), 8)
            finally:
                stop.set()
                if not task.done():
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                else:
                    await task
        return heard

    async def test_sub_gift_raid_and_bits(self):
        heard = await self._hear_chat([SUB, GIFT, RAID, BITS])
        self.assertEqual([e.kind for e in heard], ['sub', 'gift', 'raid', 'bits'])
        self.assertEqual(heard[0].amount, 2)
        self.assertEqual(heard[1].amount, 5)
        self.assertEqual(heard[2].amount, 12)
        self.assertEqual(heard[3].amount, 100)

    async def test_a_double_chat_message_is_taken_once(self):
        heard = await self._hear_chat([CHAT, CHAT, BITS])
        ids = [e.id for e in heard]
        self.assertEqual(ids, ['chat-1', 'bits-1'])

    async def test_a_dropped_chat_line_connects_again(self):
        heard = await self._hear_chat([CHAT, BITS], drop_after=1)
        self.assertEqual([e.kind for e in heard], ['chat', 'bits'])


if __name__ == '__main__':
    unittest.main()
