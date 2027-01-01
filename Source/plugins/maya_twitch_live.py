import sys
from pathlib import Path
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import asyncio
import json
import random
import time
from collections import deque

import character
import chat_commands
import conversation
import director
import engine
import solo_show
import stage
import twitch_chat
import places
from config import DATA, env
from registry import jarvis_tool, schema, STRING

_LIVE_TASK: asyncio.Task | None = None
_STOP_EVENT: asyncio.Event | None = None
_STATS = {"started_at": "", "channel": "", "messages_answered": 0}

IDLE_TIMEOUT_SEC = 18

def _small_talk():
    """What she says when nobody writes comes from small_talk.py: every two to six minutes, or nothing when it is switched off."""
    return sys.modules.get("jarvis_plugin_small_talk")

def _suite():
    """The overlays, bingo and lore of stream_suite.py."""
    return sys.modules.get("stream_suite") or stage.find("stream_suite")

def _muted() -> bool:
    """"Pause Maya's chat" counts here too."""
    return bool(getattr(stage.find("maya_vtuber"), "_CHAT_MUTED", False))

def _ask_ollama(prompt: str, go_on=None) -> dict:
    """One line of her own, about a subject. For use in a thread."""
    out = asyncio.run(director.think(prompt, solo=True, about=prompt, go_on=go_on))
    return {"picked_user": "Chat", "picked_msg": "", "emotion": out["mood"], "gesture": out["gesture"], "reply": out["line"]}

async def _speak_line(obs_client, header: str, reply: str, keep_bingo: bool = False, said: str = "", mood: str = "", gesture: str = "", own: bool = False, asked: bool = False) -> str:
    """Say one line on the show, through the check in stage.py. own: a fixed line of the program."""
    return await stage.say(reply, mood, gesture, header, said=said, titles=True, client=obs_client, keep=["maya_bingo_board"] if keep_bingo else [], patience=30, answer=False, own=own, asked=asked)

async def _run_twitch_live(channel: str, stop_event: asyncio.Event, guard=None):
    """She reads the chat and talks. It never starts or ends the stream itself: only obs_tools.py does that, and it asks first."""
    obs_client = None        # every overlay opens its own short connection, so two at once never get in each other's way

    try:
        import audio_switcher
        await asyncio.to_thread(audio_switcher.switch_speaker, "stream")
    except Exception:
        pass

    guard = guard or solo_show.Guard("twitch")
    lineup = director.Lineup()
    director.new_stream()
    active_poll = {"active": False, "votes": {}}       # viewer -> "1" or "2", so everybody counts once
    host = None                                        # Maya 3, from the moment she is on
    last_spoken = time.time()

    _BINGO_USER_CD: dict[str, float] = {}
    _BINGO_GLOBAL_CD = 0.0
    _LORE_CD = 0.0
    _REACTION_CD = 0.0
    _ARG_CD = 0.0
    _MSG_TIMESTAMPS = deque(maxlen=60)
    jobs = set()

    def _later(work):
        """Something slow for the overlays. The chat is read on in the meantime."""
        job = asyncio.create_task(work)
        jobs.add(job)
        job.add_done_callback(jobs.discard)

    def _votes():
        given = list(active_poll["votes"].values())
        return given.count("1"), given.count("2")

    async def _poll_bar():
        bar = _suite().render_live_poll_bar(active_poll.get("q", "Chat Poll"), *_votes())
        await asyncio.to_thread(_suite().set_obs_overlay_state, ["chat_highlight_text"], {"chat_highlight_text": bar}, obs_client)

    def _about(user, text):
        """One of her show segments, started by a viewer."""
        lineup.rows.append(director.task(text, user))

    async def _meme(user, topic):
        line = await asyncio.to_thread(_suite().generate_stream_meme, user, topic, obs_client)
        _about(user, f"{stage.name(user)} asked for a meme and this came out: {json.dumps(line)} Read it out and laugh about it.")

    async def _heard(event):
        nonlocal _BINGO_GLOBAL_CD, _LORE_CD, _REACTION_CD, _ARG_CD
        if director.twice(event):
            return                       # one answer for each message
        user, msg = event.user, event.text
        if guard.ignored.look(event):    # abused her or chat too often in this show
            if event.kind in ("chat", "redeem"):
                lineup.gone(user)
                return
            event.text = msg = ""        # a gift still gets its thanks, the words do not count
        if event.kind == "gone":
            lineup.gone(user, msg)
            return
        if _small_talk() and event.kind in ("chat", "bits", "redeem"):
            _small_talk().heard(user, msg, event.id, event.owner)
        if event.kind != "chat":
            lineup.add(event)
            return
        if active_poll["active"] and msg in {"1", "2"}:
            active_poll["votes"][user.lower()] = msg
            if _suite():
                _later(_poll_bar())
            return
        if director.forget_me(event, lineup):
            return
        if director.game(event):         # the poll or the trivia round that the user started
            return
        event, fixed = chat_commands.turn(event)
        if fixed:                        # a fact, so no brain is asked
            lineup.rows.append(director.Event('task', user, '', note=fixed))
        if event is None:
            return
        msg = event.text
        if not director.welcome(event):
            return
        suite, now_m, low_m, who = _suite(), time.time(), msg.lower(), stage.name(user)
        _MSG_TIMESTAMPS.append(now_m)
        if suite:
            try:
                await suite.viewership_bingo("join", user)
                suite.update_animation_intensity(sum(1 for ts in _MSG_TIMESTAMPS if now_m - ts <= 60.0))
                if now_m - _LORE_CD >= 25.0 and suite.process_lore_reactor(user, msg, obs_client):
                    _LORE_CD = now_m
                if now_m - _ARG_CD >= 20.0 and suite.track_stream_argument(user, msg, obs_client):
                    _ARG_CD = now_m
                suite.log_chat_memory(user, msg)
                word = low_m.split()[0]
                if word in {"!dance", "!hype", "!bonk", "!cry"}:
                    if now_m - _REACTION_CD >= 15.0:
                        _REACTION_CD = now_m
                        suite.trigger_chat_reaction(user, word, obs_client)
                        _about(user, f"{who} used the command {word} on you, and your body did it. React to that.")
                    return
                if word == "!meme":
                    _later(_meme(user, msg[5:].strip() or f"{user}'s chat energy"))
                    return
                if word == "!bingo":
                    if now_m - _BINGO_USER_CD.get(user.lower(), 0.0) < 30.0:
                        return
                    _BINGO_USER_CD[user.lower()] = now_m
                    for old in [u for u, at in _BINGO_USER_CD.items() if now_m - at > 60.0]:
                        del _BINGO_USER_CD[old]
                    arg = msg[6:].strip()
                    if arg:
                        await suite.viewership_bingo("mark", arg)
                    if now_m - _BINGO_GLOBAL_CD >= 15.0:
                        _BINGO_GLOBAL_CD = now_m
                        suite.push_bingo_to_obs(obs_client)
                        _about(user, f"{who} marked something on the bingo card of the stream: {json.dumps(arg)} Say something about their chances.")
                    return
                if word == "!highlight":
                    note = msg[10:].strip() or f"Funny moment clipped by {user}"
                    await suite.highlight_roulette("log", f"{user}: {note}")
                    _about(user, f"{who} saved this as a highlight of the stream: {json.dumps(note)} React to it.")
                    return
                if word == "!roulette":
                    _about(user, f"{who} spun the wheel of old highlights, and this came up: {json.dumps(str(await suite.highlight_roulette('spin', '')))} React to it.")
                    return
            except Exception as exc:
                stage.problem("overlays", exc)
        if low_m.startswith("!poll ") and conversation.voting():
            return                       # one vote at a time
        if low_m.startswith("!poll "):
            _about(user, f"{who} wants a poll about this: {json.dumps(msg[6:].strip())} Ask chat the question, and tell them to type 1 or 2 for the two answers.")
        elif low_m.startswith("!chain"):
            _about(user, f"{who} wants you to judge this in three steps, a question, a roast and a score out of ten: {json.dumps(msg[6:].strip() or user)}")
        elif not msg.startswith("!") or low_m.startswith(("!ask", "!roastme", "!rate")):
            lineup.add(event)

    chat_commands.begin()
    irc_task = asyncio.create_task(twitch_chat.read(channel, _heard, stop_event.is_set))

    try:
        await _suite().viewership_bingo("reset", "")
        await asyncio.to_thread(_suite().push_bingo_to_obs, obs_client, 15.0)
    except Exception:
        pass
    await _speak_line(
        obs_client,
        f"MAYA AI // LIVE ON TWITCH ({channel})",
        character.deal("open", character.OPEN),
        own=True
    )
    last_spoken = time.time()

    async def _hold_poll(question):
        """Chat types 1 or 2 for eighteen seconds, then she tells who won."""
        active_poll.update(active=True, q=question[:80], votes={})
        try:
            if _suite():
                await _poll_bar()
            await asyncio.sleep(18)
        finally:
            active_poll["active"] = False
        v1, v2 = _votes()
        verdict = await asyncio.to_thread(_ask_ollama, f"Your poll in chat ended. You asked: {json.dumps(question)} Answer 1 got {v1} votes and answer 2 got {v2} votes. Tell who won, and tease the losing side.")
        if verdict["reply"] and await _speak_line(obs_client, f"POLL RESULT: 1 ({v1}) vs 2 ({v2})", verdict["reply"], mood=verdict["emotion"], gesture=verdict["gesture"]) == "said":
            await asyncio.to_thread(character.remember, verdict["reply"])

    try:
        while not stop_event.is_set():
            try:
                guard.step()
                if host and not engine.three():      # Classic from now on
                    host = host.end()
                if _muted():
                    pass

                elif soon := guard.warning():
                    guard.warned = await _speak_line(obs_client, "MAYA // LAST MINUTES", soon, own=True) == "said"

                elif engine.three():             # one decision after the other, see director.step
                    host = host or director.Host(lineup, solo=True, client=obs_client, titles=True).begin(DATA / "show_subjects.json")
                    if out := await director.step(host):
                        end, line, event = out
                        guard.result(end)
                        last_spoken = time.time()
                        if event is not None and end in ("said", "filtered"):
                            _STATS["messages_answered"] += 1
                        if end == "said" and "type 1" in line.lower() and not conversation.voting():
                            host.drop()
                            await _hold_poll(line)
                            host.ended = time.monotonic()
                    if director.stream_memory.due() and not lineup:
                        _later(director.end_stream())
                    await asyncio.sleep(0.15)
                    continue

                elif lineup:
                    event = lineup.next()
                    if event is not None:
                        end, line = await director.perform(event, solo=True, lineup=lineup, client=obs_client)
                        guard.result(end)
                        if end in ("said", "filtered"):
                            _STATS["messages_answered"] += 1
                            last_spoken = time.time()
                            if event.kind == "task" and "type 1" in line.lower() and not conversation.voting():
                                await _hold_poll(line)
                                last_spoken = time.time()
                        if director.stream_memory.due():
                            _later(director.end_stream())

                elif _small_talk() and (conversation.more() or not (_small_talk().chatted() and random.random() < 0.5)):
                    talk = await _small_talk().on_air(last_spoken)
                    if talk and talk.kind == "play":
                        if not lineup and await _small_talk().play(talk):
                            last_spoken = time.time()
                    elif talk and not lineup:
                        with _small_talk().aloud(_small_talk().session()):
                            end = await _speak_line(obs_client, "MAYA // TWITCH THOUGHT", talk.shown, said=talk.said, mood=talk.mood, gesture=talk.gesture)
                        guard.result(end)
                        if end == "said":
                            conversation.spoken(talk.item, talk.shown)
                        await _small_talk().keep_line(talk)
                        await asyncio.to_thread(character.remember, talk.shown)
                        last_spoken = time.time()

                elif _small_talk().ready(last_spoken) if _small_talk() else time.time() - last_spoken > IDLE_TIMEOUT_SEC:
                    topic = await asyncio.to_thread(character.deal, "idle", character.IDLE)      # a subject rests until all others had their turn

                    out = await asyncio.to_thread(_ask_ollama, topic)
                    end = "nothing"
                    if out["reply"]:
                        end = await _speak_line(obs_client, "MAYA // TWITCH THOUGHT", out["reply"], mood=out["emotion"], gesture=out["gesture"])
                        guard.result(end)
                        if end == "said":
                            await asyncio.to_thread(director.keep, director.task(topic), out["reply"], out["emotion"])
                    last_spoken = time.time()
                    if _small_talk():
                        _small_talk().touch()

                    if end != "filtered" and "type 1" in out["reply"].lower() and not conversation.voting():
                        await _hold_poll(out["reply"])
                        last_spoken = time.time()
            except Exception:
                import traceback as _tb_l
                try:
                    (places.LOGS/'twitch_live_err.log').write_text(_tb_l.format_exc(), encoding="utf-8")
                except OSError:
                    pass
                guard.fail()                 # three in a row end the show
                await guard.rest()
            await asyncio.sleep(0.5)
    finally:
        stage.leaving("twitch")
        if host:
            host.end()
        chat_commands.end()
        irc_task.cancel()
        for job in list(jobs):
            job.cancel()
        await _speak_line(obs_client, "MAYA AI // OFFLINE", guard.farewell(), own=True, asked=True)
        stage.release("twitch")
        try:
            await asyncio.to_thread(_suite().set_obs_overlay_state, [], None, obs_client)
        except Exception:
            pass
        try:
            from Brain import show_report
            import show_link
            show_link.tell(show_report.tell())
        except Exception:
            pass
        try:
            import audio_switcher
            await asyncio.to_thread(audio_switcher.switch_speaker, "headset")
        except Exception:
            pass
        await director.end_stream()        # last: writing her memories may take a moment, and nobody has to wait for it

@jarvis_tool(
    "start_twitch_live",
    "Start Maya's own Twitch show: she reads the chat and talks by herself. This does not go live. Pass the Twitch channel username, and how many minutes.",
    schema(channel=STRING, minutes=dict(type="integer", minimum=1, maximum=100000)),
    "low"
)
async def start_twitch_live(channel: str = "shadowghostytv", minutes: int = solo_show.USUAL) -> str:
    global _LIVE_TASK, _STOP_EVENT
    ch = (channel or env("TWITCH_CHANNEL", "shadowghostytv") or "shadowghostytv").strip().lstrip("#").split("/")[-1]
    if not ch:
        return "Provide your Twitch channel name (or set TWITCH_CHANNEL in .env)."
    if _LIVE_TASK and not _LIVE_TASK.done():
        return "My Twitch show is running already."
    if why := stage.claim("twitch"):
        return why
    _STOP_EVENT = asyncio.Event()
    _STATS.update({"started_at": time.strftime("%H:%M:%S"), "channel": ch, "messages_answered": 0})
    long, note = solo_show.minutes(minutes)
    guard = solo_show.begin("twitch", long)
    _LIVE_TASK = asyncio.create_task(_run_twitch_live(ch, _STOP_EVENT, guard))
    stage.started("twitch", _LIVE_TASK, _STOP_EVENT.set)
    guard.start(stage._show, _STOP_EVENT.set)
    body = stage.find("maya_vtuber")
    studio = stage.find("obs_tools")
    ask = f" Without a yes, the stream stays on when I stop. {studio.ask_for_later(stage._show)}" if studio else ""
    return f"My show is on for {solo_show.length(long)}.{note} I read the chat of {ch} and talk by myself.{body.not_live_yet() if body else ''}{ask}"

@jarvis_tool(
    "stop_twitch_live",
    "End Maya's own Twitch show with a goodbye, and switch audio back to headset. This does not end the stream in OBS.",
    schema(),
    "low"
)
async def stop_twitch_live() -> str:
    global _LIVE_TASK, _STOP_EVENT
    if not _LIVE_TASK or _LIVE_TASK.done():
        return "My Twitch show is not running."
    _STOP_EVENT.set()
    if stage.showing() == "twitch":
        await stage.close_show()         # until the goodbye is said
    body = stage.find("maya_vtuber")
    live = body and not body.not_live_yet()
    return f"My show is over. I answered {_STATS['messages_answered']} messages.{' You are still live in OBS. Say: end the stream.' if live else ''}"

def parse(text: str):
    return None



@jarvis_tool(
    "simulate_twitch_stream",
    "Run an offline Twitch stream simulation that automatically toggles OBS overlays (Bingo board, Poll banner, Subtitles) and tests all 4 stream features.",
    schema(),
    "low"
)
async def simulate_twitch_stream() -> str:
    if stage.live():
        return "That is only a rehearsal, so I do it when nobody is watching."
    try:
        obs_client = None
        try:
            import obsws_python, config
            obs_client = await asyncio.to_thread(lambda: obsws_python.ReqClient(host=config.obs()[0], port=config.obs()[1], password=config.obs()[2], timeout=3))
        except Exception:
            obs_client = None

        _ss = _suite()

        # 1. Start clean: turn OFF all overlays
        await asyncio.to_thread(_ss.set_obs_overlay_state, [], None, obs_client)
        await asyncio.sleep(0.5)

        # 2. Segment 1: Viewership Bingo (turns ON maya_bingo_board + subtitles, then hides bingo after)
        await _ss.viewership_bingo("reset", "")
        await _ss.viewership_bingo("join", "shadowghostytv")
        await _ss.viewership_bingo("join", "NightViewer99")
        await _ss.viewership_bingo("mark", "Maya laughs")
        board_txt = _ss.render_bingo_overlay()
        await asyncio.to_thread(_ss.set_obs_overlay_state, ["maya_bingo_board"], {"maya_bingo_board": board_txt}, obs_client)
        out1 = await asyncio.to_thread(_ask_ollama, f"Simulated Twitch chat from NightViewer99 (!bingo Maya laughs): Call out chat's bingo progress enthusiastically! Board:\n{board_txt}", stage.ASKED)
        await _speak_line(obs_client, "@NightViewer99: !bingo Maya laughs", out1["reply"], keep_bingo=True, asked=True)
        await asyncio.sleep(1.0)

        # 3. Segment 2: Chat Poll Buster (turns OFF bingo, turns ON highlight + subtitles for poll, then turns OFF)
        out2 = await asyncio.to_thread(_ask_ollama, "Simulated Twitch Poll ended: 8 votes YES vs 2 votes NO on 'Should Maya take over Robin's PC?'. Deliver a 10-second comedic Neuro-sama victory monologue!", stage.ASKED)
        await _speak_line(obs_client, "POLL RESULT: YES (8) vs NO (2)", out2["reply"], keep_bingo=False, asked=True)
        await asyncio.sleep(0.6)

        # 4. Segment 3: Highlight Replay Roulette (shows highlight banner + subtitles, then turns OFF)
        bomb = await _ss.highlight_roulette("spin", "")
        out3 = await asyncio.to_thread(_ask_ollama, f"Highlight Replay Roulette spun: {bomb}. React with dramatic nostalgia!", stage.ASKED)
        await _speak_line(obs_client, "HIGHLIGHT REPLAY ROULETTE", out3["reply"], keep_bingo=False, asked=True)
        await asyncio.sleep(0.6)

        # 5. Segment 4: Command Chain Challenge (shows challenge banner + subtitles, then cleans ALL overlays OFF!)
        out4 = await asyncio.to_thread(_ask_ollama, "Command Chain Challenge (!ask -> !roastme -> !rate) on Robin's cooking skills: run all 3 escalating steps in 2 punchy sentences!", stage.ASKED)
        await _speak_line(obs_client, "COMMAND CHAIN: !ask -> !roastme -> !rate", out4["reply"], keep_bingo=False, asked=True)

        await asyncio.to_thread(_ss.set_obs_overlay_state, [], None, obs_client)
        if obs_client is not None:
            try:
                await asyncio.to_thread(obs_client.disconnect)
            except Exception:
                pass
        return "Completed full Twitch stream simulation: toggled Bingo overlay, Poll banner, Highlight Roulette, and Command Chain, then turned all overlays OFF cleanly!"
    except Exception as exc:
        import traceback
        (places.LOGS/'sim_err.log').write_text(traceback.format_exc(), encoding="utf-8")
        return f"Simulation hit error ({type(exc).__name__}: {exc})"
