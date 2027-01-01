"""Receive-only EventSub client. No connection on import. Python 3.11+."""
import asyncio
from collections import OrderedDict
from dataclasses import dataclass
import re
import time
import unicodedata
from urllib.parse import urlsplit

import aiohttp
from yarl import URL  # aiohttp dependency

FOLLOW = "channel.follow"
CUSTOM = "channel.channel_points_custom_reward_redemption.add"
AUTO = "channel.channel_points_automatic_reward_redemption.add"
VERSIONS = {FOLLOW:"2", CUSTOM:"1", AUTO:"2", "channel.poll.begin":"1",
            "channel.poll.progress":"1", "channel.poll.end":"1",
            "stream.online":"1", "stream.offline":"1"}
SCOPES = {"moderator:read:followers", "channel:read:redemptions", "channel:read:polls"}


class ReaderError(Exception):
    """A permanent failure. Never includes a credential or remote message."""


@dataclass(frozen=True, slots=True)
class Display:
    kind: str
    name: str = ""
    title: str = ""
    text: str = ""
    category: str = ""
    choices: tuple[tuple[str,int], ...] = ()
    status: str = ""


def plain(value, limit=100):
    if not isinstance(value,str):
        return ""
    text = "".join(c if not unicodedata.category(c).startswith("C") else " "
                   for c in value[:limit*4])
    return " ".join(text.split())[:limit]


def display(kind, e):
    if kind == FOLLOW:
        return Display(kind,name=plain(e.get("user_name"),40))
    if kind in (AUTO,CUSTOM):
        reward=e.get("reward") or {}
        message=e.get("message") or {}
        return Display(kind,name=plain(e.get("user_name"),40),
                       title=plain(reward.get("title") or reward.get("type")),
                       text=plain(e.get("user_input") or message.get("text"),180))
    if kind.startswith("channel.poll."):
        choices=tuple((plain(c.get("title"),60), min(10**10,max(0,int(c.get("votes",0)))))
                      for c in e.get("choices",[])[:5])
        return Display(kind,title=plain(e.get("title"),120),choices=choices,
                       status=plain(e.get("status"),30))
    return Display(kind)


class Reader:
    api="https://api.twitch.tv/helix"
    validate="https://id.twitch.tv/oauth2/validate"
    socket="wss://eventsub.wss.twitch.tv/ws"
    clock=staticmethod(time.monotonic)
    pause=staticmethod(asyncio.sleep)

    def __init__(self, client_id, broadcaster_id):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+",client_id) or not re.fullmatch(r"[0-9]+",broadcaster_id):
            raise ValueError("Check client and broadcaster IDs")
        self.client=client_id
        self.owner=broadcaster_id
        self.seen=OrderedDict()

    def redirect(self, target):
        u=urlsplit(target)
        if u.scheme!="wss" or u.netloc not in ("eventsub.wss.twitch.tv","eventsub.wss.twitch.tv:443") or u.fragment:
            raise ReaderError("Unexpected handoff address")
        return target

    async def _http(self,session,token,operation,body=None):
        endpoint={"validate":self.validate,"channel":self.api+"/channels",
                  "register":self.api+"/eventsub/subscriptions"}[operation]
        validate=operation=="validate"
        headers={"Authorization":("OAuth " if validate else "Bearer ")+token}
        if not validate:
            headers["Client-Id"]=self.client
        params={"broadcaster_id":self.owner} if operation=="channel" else None
        async with session.request("POST" if operation=="register" else "GET",endpoint,
                                   headers=headers,allow_redirects=False,params=params,
                                   json=body,timeout=aiohttp.ClientTimeout(total=8)) as r:
            if r.status==429 or r.status>=500:
                raise ConnectionError()
            if r.status!=(202 if operation=="register" else 200):
                raise ReaderError(f"{operation} refused ({r.status})")
            return await r.json() if operation!="register" else None

    async def _check(self,s,token):
        info=await self._http(s,token,"validate")
        if (info.get("client_id")!=self.client or info.get("user_id")!=self.owner
                or not SCOPES.issubset(info.get("scopes") or [])):
            raise ReaderError("Check broadcaster, client and read scopes")

    async def channel(self,token):
        """Read title and game/category. This GET alone needs no event scopes."""
        try:
            async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as s:
                row=(await self._http(s,token,"channel"))["data"][0]
                return Display("channel",title=plain(row["title"],140),
                               category=plain(row["game_name"],80))
        except Exception:
            pass
        raise ReaderError("Cannot read channel")

    async def _register(self,s,token,sid):
        for kind,version in VERSIONS.items():
            condition={"broadcaster_user_id":self.owner}
            if kind==FOLLOW:
                condition["moderator_user_id"]=self.owner
            await self._http(s,token,"register",dict(type=kind,version=version,
                condition=condition,transport=dict(method="websocket",session_id=sid)))

    async def _open(self,s,target):
        async with asyncio.timeout(10):
            ws=await s.ws_connect(URL(target,encoded=True),autoping=True,max_msg_size=262144)
            try:
                data=await ws.receive_json()
                if data["metadata"]["message_type"]!="session_welcome":
                    raise ConnectionError()
                info=data["payload"]["session"]
                return ws,info["id"],float(info.get("keepalive_timeout_seconds") or 10)
            except BaseException:
                await ws.close()
                raise

    def _notification(self,data,queue):
        mid=data["metadata"]["message_id"]
        if not isinstance(mid,str) or not 1<=len(mid)<=128 or mid in self.seen:
            return
        payload=data["payload"]
        kind=payload["subscription"]["type"]
        event=payload["event"]
        if kind not in VERSIONS or event.get("broadcaster_user_id")!=self.owner:
            return
        item=display(kind,event)
        self.seen[mid]=True
        if len(self.seen)>8192:
            self.seen.popitem(last=False)
        if queue.full():
            queue.get_nowait()          # nobody took it, so the oldest one goes. The reader itself goes on
        queue.put_nowait(item)

    async def _drain(self,old,queue):
        # The old socket can still deliver events until the next welcome.
        async for msg in old:
            if msg.type!=aiohttp.WSMsgType.TEXT:
                continue
            data=msg.json()
            kind=data["metadata"]["message_type"]
            if kind=="notification":
                self._notification(data,queue)
            if kind=="revocation":
                raise ReaderError("Subscription revoked")

    async def _listen(self,s,token,queue):
        await self._check(s,token)
        validate_at=self.clock()+3500
        ws,sid,timeout=await self._open(s,self.socket)
        try:
            await self._register(s,token,sid)
            while True:
                if self.clock()>=validate_at:
                    await self._check(s,token)
                    validate_at=self.clock()+3500
                async with asyncio.timeout(timeout+1):
                    msg=await ws.receive()
                if msg.type!=aiohttp.WSMsgType.TEXT:
                    raise ConnectionError()
                data=msg.json()
                kind=data["metadata"]["message_type"]
                if kind=="session_keepalive":
                    continue
                if kind=="revocation":
                    raise ReaderError("Subscription revoked")
                if kind=="session_reconnect":
                    target=self.redirect(data["payload"]["session"]["reconnect_url"])
                    old=ws
                    drain=asyncio.create_task(self._drain(old,queue))
                    try:
                        ws,_,timeout=await self._open(s,target)
                    finally:
                        drain.cancel()
                        result,=await asyncio.gather(drain,return_exceptions=True)
                        await old.close()
                        if isinstance(result,ReaderError):
                            raise result
                elif kind=="notification":
                    self._notification(data,queue)
        finally:
            await ws.close()

    async def run(self,token,queue):
        """Supply an asyncio.Queue for display only. Cancel the task to stop."""
        delay=1
        async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as s:
            while True:
                start=self.clock()
                try:
                    await self._listen(s,token,queue)
                except ReaderError:
                    raise
                except (aiohttp.ClientError,TimeoutError,ConnectionError,ValueError,
                        KeyError,TypeError,IndexError,AttributeError,OverflowError):
                    if self.clock()-start>=90:
                        delay=1
                    await self.pause(delay)
                    delay=min(60,2*delay)
