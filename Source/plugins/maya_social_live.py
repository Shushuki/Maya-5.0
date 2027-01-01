import asyncio
import json
import time

import character
import chat_commands
import conversation
import director
import engine
import stage
from config import DATA, env
from registry import jarvis_tool, schema, STRING

_LIVE_TASK: asyncio.Task | None = None
_STOP_EVENT: asyncio.Event | None = None
_STATS = {"started_at": "", "video_id": "", "messages_answered": 0, "superchats": 0}

IDLE_TIMEOUT_SEC = 18

async def _speak_line(header: str, reply: str, mood: str = "", gesture: str = "", own: bool = False, asked: bool = False) -> str:
    """Say one line on the show, through the check in stage.py, with the same voice as everywhere."""
    return await stage.say(reply, mood, gesture, header, titles=True, patience=30, answer=False, own=own, label="YouTube", asked=asked)

async def _segment(topic: str) -> str:
    small = stage.find("small_talk")
    talk = await small.subject(lambda: True) if small else None         # what they were just talking about comes before something new
    if talk and talk.kind == "play":
        return "" if await small.play(talk) else await _segment_new(topic)
    if talk:
        if await _speak_line("MAYA // LIVE THOUGHT", talk.shown, talk.mood, talk.gesture) == "said":
            conversation.spoken(talk.item, talk.shown)
            await asyncio.to_thread(character.remember, talk.shown)
        return ""
    return await _segment_new(topic)

async def _segment_new(topic: str) -> str:
    out = await director.think(topic, solo=True, about=topic)
    end = await _speak_line("MAYA // LIVE THOUGHT", out["line"], out["mood"], out["gesture"]) if out["line"] else "filtered"
    if end == "said":
        await asyncio.to_thread(director.keep, director.task(topic), out["line"], out["mood"])
    return out["line"] if end != "filtered" else ""

async def _run_youtube_live(video_id: str, stop_event: asyncio.Event):
    """She reads the chat and talks. It never starts or ends the stream itself: only obs_tools.py does that, and it asks first."""
    import pytchat

    try:
        import audio_switcher
        await asyncio.to_thread(audio_switcher.switch_speaker, "stream")
    except Exception:
        pass

    lineup = director.Lineup()
    director.new_stream()
    active_poll = {"active": False, "votes": {}}       # viewer -> "1" or "2", so everybody counts once
    host = None                                        # Maya 3, from the moment she is on
    last_spoken = time.time()

    async def _chat_reader():
        while not stop_event.is_set():
            try:
                # interruptable=False: it must not touch how the program itself is stopped
                chat = await asyncio.to_thread(pytchat.create, video_id=video_id, interruptable=False)
                while chat.is_alive() and not stop_event.is_set():
                    for c in (await asyncio.to_thread(chat.get)).sync_items():
                        user, msg = c.author.name, " ".join(c.message.split())
                        paid = c.type in ("superChat", "superSticker")
                        event = director.Event("superchat" if paid else "chat", user, msg, note=str(getattr(c, "amountString", "")) if paid else "", owner=not paid and bool(getattr(c.author, "isChatOwner", False)), id=str(getattr(c, "id", "") or ""))
                        director.viewers.seen(user, "", ("yt:" + str(getattr(c.author, "channelId", ""))) if getattr(c.author, "channelId", "") else "")
                        if director.twice(event):
                            continue             # one answer for each message, also after the line was opened again
                        small = stage.find("small_talk")
                        if small:
                            small.heard(user, msg, event.id, event.owner)
                        if active_poll["active"] and msg in {"1", "2"}:
                            active_poll["votes"][user.lower()] = msg
                        elif paid:
                            _STATS["superchats"] += 1
                            lineup.add(event)
                        elif not director.forget_me(event, lineup) and not director.game(event):       # a vote or a guess in what the user started
                            event, fixed = chat_commands.turn(event)
                            if fixed:
                                lineup.rows.append(director.Event("task", user, "", note=fixed))
                            if event is not None:
                                lineup.add(event)
                    await asyncio.sleep(1.0)
            except Exception as exc:
                stage.problem("youtube chat", exc)
            await asyncio.sleep(10.0)

    async def _hold_poll(question):
        active_poll.update(active=True, votes={})
        try:
            await asyncio.sleep(18)
        finally:
            active_poll["active"] = False
        given = list(active_poll["votes"].values())
        v1, v2 = given.count("1"), given.count("2")
        out = await director.think(f"Your poll in chat ended. You asked: {json.dumps(question)} Answer 1 got {v1} votes and answer 2 got {v2} votes. Tell who won, and tease the losing side.", solo=True)
        if await _speak_line(f"POLL RESULT: 1 ({v1}) vs 2 ({v2})", out["line"], out["mood"], out["gesture"]) == "said":
            await asyncio.to_thread(character.remember, out["line"])

    chat_commands.begin()
    reader_task = asyncio.create_task(_chat_reader())

    await _speak_line(
        "MAYA AI // LIVE",
        character.deal("open", character.OPEN),
        "happy",
        own=True
    )
    last_spoken = time.time()

    try:
        while not stop_event.is_set():
            try:
                if host and not engine.three():      # Classic from now on
                    host = host.end()
                if getattr(stage.find("maya_vtuber"), "_CHAT_MUTED", False):
                    pass

                elif engine.three():             # one decision after the other, see director.step
                    host = host or director.Host(lineup, solo=True, label="YouTube", titles=True).begin(DATA / "show_subjects.json")
                    if out := await director.step(host):
                        end, line, event = out
                        last_spoken = time.time()
                        if event is not None and end in ("said", "filtered"):
                            _STATS["messages_answered"] += 1
                        if end == "said" and "type 1" in line.lower() and not conversation.voting():
                            host.drop()
                            await _hold_poll(line)
                            host.ended = time.monotonic()
                    if director.stream_memory.due() and not lineup:
                        await director.end_stream()
                    await asyncio.sleep(0.15)
                    continue

                elif lineup:
                    event = lineup.next()
                    if event is not None:
                        end, _ = await director.perform(event, solo=True, lineup=lineup, label="YouTube")
                        if end in ("said", "filtered"):
                            _STATS["messages_answered"] += 1
                            last_spoken = time.time()
                        if director.stream_memory.due():
                            await director.end_stream()

                elif time.time() - last_spoken > IDLE_TIMEOUT_SEC:
                    topic = await asyncio.to_thread(character.deal, "idle", character.IDLE)      # a subject rests until all others had their turn
                    line = await _segment(topic)
                    last_spoken = time.time()
                    if "type 1" in line.lower() and not conversation.voting():
                        await _hold_poll(line)
                        last_spoken = time.time()

            except Exception as exc:
                stage.problem("youtube show", exc)
                await asyncio.sleep(1.5)

            await asyncio.sleep(0.5)
    finally:
        stage.leaving("youtube")
        if host:
            host.end()
        reader_task.cancel()
        await _speak_line("MAYA AI // OFFLINE", character.deal("close", character.CLOSE), "happy", own=True, asked=True)
        stage.release("youtube")
        try:
            import audio_switcher
            await asyncio.to_thread(audio_switcher.switch_speaker, "headset")
        except Exception:
            pass
        await director.end_stream()

@jarvis_tool(
    "start_youtube_live",
    "Start Maya's own YouTube show: she reads the live chat and talks by herself. This does not go live. Pass the YouTube live video_id or URL.",
    schema(video_id=STRING),
    "high"
)
async def start_youtube_live(video_id: str = "") -> str:
    global _LIVE_TASK, _STOP_EVENT
    vid = (video_id or env("YT_LIVE_VIDEO_ID", "")).strip()
    if "v=" in vid:
        vid = vid.split("v=")[-1].split("&")[0]
    elif "youtu.be/" in vid:
        vid = vid.split("youtu.be/")[-1].split("?")[0]
    elif "/live/" in vid:
        vid = vid.split("/live/")[-1].split("?")[0]

    if not vid:
        return "Provide the YouTube Live video_id or URL (or set YT_LIVE_VIDEO_ID in .env)."
    if _LIVE_TASK and not _LIVE_TASK.done():
        return f"My YouTube show is running already (video_id={_STATS['video_id']})."
    try:
        import pytchat  # noqa: F401
    except ImportError:
        return "The package that reads YouTube chat, pytchat, is missing, so I did not start."
    if why := stage.claim("youtube"):
        return why
    _STOP_EVENT = asyncio.Event()
    _STATS.update({"started_at": time.strftime("%H:%M:%S"), "video_id": vid, "messages_answered": 0, "superchats": 0})
    _LIVE_TASK = asyncio.create_task(_run_youtube_live(vid, _STOP_EVENT))
    stage.started("youtube", _LIVE_TASK, _STOP_EVENT.set)
    body = stage.find("maya_vtuber")
    return f"My YouTube show is on. I read the chat of {vid} and talk by myself. Say: end your show, when I should stop.{body.not_live_yet() if body else ''}"

@jarvis_tool(
    "stop_youtube_live",
    "End Maya's own YouTube show with a goodbye, and switch audio back to headset. This does not end the stream in OBS.",
    schema(),
    "low"
)
async def stop_youtube_live() -> str:
    global _LIVE_TASK, _STOP_EVENT
    if not _LIVE_TASK or _LIVE_TASK.done():
        return "My YouTube show is not running."
    _STOP_EVENT.set()
    if stage.showing() == "youtube":
        await stage.close_show()         # until the goodbye is said
    return f"My YouTube show is over. I answered {_STATS['messages_answered']} messages and {_STATS['superchats']} SuperChats."

@jarvis_tool(
    "youtube_live_status",
    "Check whether Maya's solo YouTube Live stream is currently active and how many chat messages she answered.",
    schema(),
    "low"
)
def youtube_live_status() -> str:
    active = bool(_LIVE_TASK and not _LIVE_TASK.done())
    return json.dumps({"active": active, **_STATS}, indent=2)

def parse(text: str):
    return None

