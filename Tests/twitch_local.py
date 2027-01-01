"""Fake service, loopback only. No credentials or Twitch connections."""
import asyncio
import secrets
from aiohttp import web
from twitch_reader import Reader, SCOPES, VERSIONS, FOLLOW, AUTO, CUSTOM, ReaderError


async def main():
    marker=secrets.token_hex(12)
    posts=[]
    waits=[]
    visits=[]
    checks=[]
    state={"deny":False}

    async def http(request):
        auth=request.headers.get("Authorization","")
        if auth.split(" ")[-1]!=marker:
            raise web.HTTPForbidden()
        if request.path=="/validate":
            checks.append(True)
            return web.json_response(dict(user_id="12",client_id="demo",
                                          scopes=[] if state["deny"] else list(SCOPES)))
        if request.path=="/channels":
            assert request.query["broadcaster_id"]=="12"
            return web.json_response(dict(data=[dict(title="A\nshow",game_name="Talk")]))
        posts.append(await request.json())
        return web.json_response({},status=202)

    async def socket(request):
        assert "Authorization" not in request.headers
        ws=web.WebSocketResponse()
        await ws.prepare(request)
        index=len(visits)
        visits.append(request.path)
        async def send(kind,payload,mid="abc"):
            await ws.send_json(dict(metadata=dict(message_type=kind,message_id=mid),payload=payload))
        if index==1:
            await asyncio.sleep(.08)
        await send("session_welcome",dict(session=dict(id=str(index),keepalive_timeout_seconds=.05)))
        if index==0:
            await send("session_keepalive",{})
            await send("session_reconnect",dict(session=dict(reconnect_url=base+"/next?x=1")))
            await send("notification",dict(subscription=dict(type=FOLLOW),
                event=dict(broadcaster_user_id="12",user_name="Handoff")),"during")
        elif index==1:
            assert request.query["x"]=="1"
            for i,kind in enumerate(VERSIONS):
                event=dict(broadcaster_user_id="12",user_name="!stop\n"+("x"*100),
                           title="Vote",choices=[dict(title="Yes",votes=3)],
                           reward=dict(title="Tune"),user_input="!run"+"a"*400)
                if kind==AUTO:
                    event.update(reward=dict(type="send_highlighted_message"),user_input=None,
                                 message=dict(text="<b>test</b>"))
                await send("notification",dict(subscription=dict(type=kind),event=event),str(i))
            await ws.close()
            return ws
        elif index==2:
            # Deliberately miss a keepalive.
            pass
        else:
            await send("notification",dict(subscription=dict(type=FOLLOW),
                                            event=dict(broadcaster_user_id="12",user_name="Again")),"0")
            await send("revocation",{})
        async for _ in ws:
            pass
        return ws

    app=web.Application()
    app.router.add_get("/validate",http)
    app.router.add_get("/channels",http)
    app.router.add_post("/eventsub/subscriptions",http)
    for path in ("/ws","/next"):
        app.router.add_get(path,socket)
    runner=web.AppRunner(app,access_log=None)
    await runner.setup()
    site=web.TCPSite(runner,"127.0.0.1",0)
    await site.start()
    origin="http://127.0.0.1:"+str(runner.addresses[0][1])
    base="ws"+origin[4:]
    class Local(Reader):
        api=origin
        validate=origin+"/validate"
        socket=base+"/ws"

        def redirect(self,target):
            assert target==base+"/next?x=1"
            return target

        async def pause(self,n):
            waits.append(n)
            await asyncio.sleep(.01)

    reader=Local("demo","12")
    q=asyncio.Queue(32)
    try:
        channel=await reader.channel(marker)
        assert (channel.title,channel.category)==("A show","Talk")
        try:
            await asyncio.wait_for(reader.run(marker,q),6)
        except ReaderError as error:
            assert str(error)=="Subscription revoked"
        else:
            raise AssertionError()
        assert visits==["/ws","/next","/ws","/ws"] and waits==[1,2]
        assert len(checks)==3 and len(posts)==24
        assert {p["transport"]["session_id"] for p in posts}=={"0","2","3"}
        assert posts[0]["condition"]==dict(broadcaster_user_id="12",moderator_user_id="12")
        assert {p["type"]:p["version"] for p in posts}==VERSIONS
        assert q.qsize()==9 and q.get_nowait().name=="Handoff"
        events={x.kind:x for x in [q.get_nowait() for _ in range(8)]}
        assert len(events[FOLLOW].name)==40 and "\n" not in events[FOLLOW].name
        assert len(events[CUSTOM].text)==180 and events[AUTO].text=="<b>test</b>"
        assert events["channel.poll.end"].choices==(("Yes",3),)
        assert marker not in repr(events)+repr(vars(reader))+repr(posts)
        state["deny"]=True
        try:
            await reader.run(marker,q)
        except ReaderError as error:
            assert "scopes" in str(error)
        else:
            raise AssertionError()
        assert len(visits)==4
        print("PASS 8 events, scopes, channel, limits, duplicates, handoff, timeout, retries and revocation")
    finally:
        await runner.cleanup()


if __name__=="__main__":
    asyncio.run(main())
