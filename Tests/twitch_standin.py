"""Local stand-in for Twitch sign-in, EventSub and chat. Loopback only. No real Twitch, no real token."""
import asyncio
from aiohttp import web

TOKEN = 'stand-in-token'
EXPIRED = 'expired-token'
CLIENT = 'demo'
ROBIN = '12'
SCOPES = ['moderator:read:followers', 'channel:read:redemptions', 'channel:read:polls']


class StandIn:
    def __init__(self):
        self.http = None
        self.irc = None
        self.origin = ''
        self.socket = ''
        self.irc_port = 0
        self.posts = []
        self.checks = []
        self.chat = []
        self.drop_next = False
        self._chat_writers = []

    async def start(self):
        app = web.Application()
        app.router.add_get('/validate', self._validate)
        app.router.add_get('/channels', self._channels)
        app.router.add_post('/eventsub/subscriptions', self._register)
        app.router.add_get('/ws', self._socket)
        app.router.add_get('/next', self._socket)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, '127.0.0.1', 0)
        await site.start()
        self.http = runner
        port = runner.addresses[0][1]
        self.origin = f'http://127.0.0.1:{port}'
        self.socket = f'ws://127.0.0.1:{port}/ws'
        self.irc = await asyncio.start_server(self._irc, '127.0.0.1', 0)
        self.irc_port = self.irc.sockets[0].getsockname()[1]
        return self

    async def stop(self):
        if self.irc:
            self.irc.close()
            await self.irc.wait_closed()
        if self.http:
            await self.http.cleanup()

    def _token(self, request):
        auth = request.headers.get('Authorization', '')
        return auth.split(' ')[-1]

    async def _validate(self, request):
        token = self._token(request)
        self.checks.append(token == TOKEN)
        if token == EXPIRED:
            raise web.HTTPUnauthorized()
        if token != TOKEN:
            raise web.HTTPForbidden()
        return web.json_response(dict(user_id=ROBIN, client_id=CLIENT, scopes=SCOPES))

    async def _channels(self, request):
        if self._token(request) != TOKEN:
            raise web.HTTPForbidden()
        return web.json_response(dict(data=[dict(title='A show', game_name='Talk')]))

    async def _register(self, request):
        if self._token(request) != TOKEN:
            raise web.HTTPForbidden()
        self.posts.append(await request.json())
        return web.json_response({}, status=202)

    async def _socket(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_json(dict(metadata=dict(message_type='session_welcome', message_id='welcome'),
                                payload=dict(session=dict(id='s1', keepalive_timeout_seconds=2))))
        if self.drop_next:
            self.drop_next = False
            await ws.close()
            return ws
        await ws.send_json(dict(
            metadata=dict(message_type='notification', message_id='follow-1'),
            payload=dict(subscription=dict(type='channel.follow'),
                         event=dict(broadcaster_user_id=ROBIN, user_name='Ann'))))
        await ws.send_json(dict(
            metadata=dict(message_type='notification', message_id='follow-1'),
            payload=dict(subscription=dict(type='channel.follow'),
                         event=dict(broadcaster_user_id=ROBIN, user_name='Ann'))))
        async for _ in ws:
            pass
        return ws

    async def _irc(self, reader, writer):
        self._chat_writers.append(writer)
        try:
            while True:
                line = await reader.readline()
                if not line:
                    break
                text = line.decode('utf-8', 'replace')
                if text.startswith('JOIN'):
                    writer.write(b':stand!stand@stand 366 justinfan #shadowghostytv :End of /NAMES list\r\n')
                    await writer.drain()
                    for raw in self.chat:
                        writer.write((raw + '\r\n').encode())
                    await writer.drain()
                elif text.startswith('PING'):
                    writer.write(('PONG' + text[4:]).encode())
                    await writer.drain()
        finally:
            if writer in self._chat_writers:
                self._chat_writers.remove(writer)
            writer.close()

    async def send_chat(self, line):
        self.chat.append(line)
        for writer in list(self._chat_writers):
            writer.write((line + '\r\n').encode())
            await writer.drain()

    async def drop_chat(self):
        for writer in list(self._chat_writers):
            writer.close()
        self._chat_writers.clear()
