import asyncio, json, math, os, random, re, socket, sys, threading, time
from pathlib import Path
import psutil
import activities
import character
import chat_commands
import live_care
import director
import engine
import practice
import places
import obs_text
import speech_gate
from config import DATA
import solo_show
import stage
import team
import twitch_chat
from registry import jarvis_tool, schema, STRING

VTS_WS_URL = "ws://127.0.0.1:8001"
TOKEN_FILE = places.SECRETS/'vts_token.txt'
VIEWERS_FILE = places.STATE/'twitch_regulars.json'
TWITCH_CHANNEL = "shadowghostytv"

_THREAD_STARTED = False
_TWITCH_TASK = None
_TWITCH_RUNNING = False
_CHAT_MUTED = False
_CHAT_BUFFER = director.Lineup()   # who waits for an answer, see python/director.py
_TARGET_MOOD = "happy"
_MOOD_UNTIL = 0.0
_ACTIVE_GESTURE = ""
_GESTURE_UNTIL = 0.0
_IS_SPEAKING = False

MOOD_PRESETS = {
    "happy":    {"FaceAngleZ": 12.0,  "FaceAngleY": 8.0,   "EyeOpen": 1.05, "MouthSmile": 1.0,  "Brows": 0.7,  "FaceAngry": 0.0},
    "laughing": {"FaceAngleZ": 16.0,  "FaceAngleY": 14.0,  "EyeOpen": 0.25, "MouthSmile": 1.0,  "Brows": 0.9,  "FaceAngry": 0.0, "MouthOpen": 0.85},
    "smug":     {"FaceAngleZ": -20.0, "FaceAngleX": 18.0,  "EyeOpen": 0.45, "MouthSmile": 0.95, "Brows": -0.4, "FaceAngry": 0.0},
    "shocked":  {"FaceAngleY": 18.0,  "FaceAngleZ": 0.0,   "EyeOpen": 1.45, "MouthSmile": 0.0,  "Brows": 1.0,  "FaceAngry": 0.0, "MouthOpen": 0.75},
    "angry":    {"FaceAngleY": -14.0, "FaceAngleX": -15.0, "EyeOpen": 0.7,  "MouthSmile": 0.0,  "Brows": -1.0, "FaceAngry": 1.0},
    "blush":    {"FaceAngleZ": 20.0,  "FaceAngleY": -10.0, "EyeOpen": 0.65, "MouthSmile": 0.85, "Brows": 0.5,  "FaceAngry": 0.0},
    "thinking": {"FaceAngleZ": -14.0, "FaceAngleY": 12.0,  "EyeOpen": 0.85, "MouthSmile": 0.3,  "Brows": 0.4,  "FaceAngry": 0.0, "EyeX": 0.65, "EyeY": 0.55},
    "sad":      {"FaceAngleZ": 8.0,   "FaceAngleY": -16.0, "EyeOpen": 0.55, "MouthSmile": 0.0,  "Brows": -0.3, "FaceAngry": 0.0, "EyeY": -0.4},
}

def _load_viewers() -> dict:
    if not VIEWERS_FILE.exists():
        return {}
    try:
        return json.loads(VIEWERS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _save_viewers(db: dict):
    VIEWERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    VIEWERS_FILE.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")

def _infer_mood(text: str) -> str:
    t = (text or "").lower()
    if any(w in t for w in ("haha", "lol", "lmao", "funny", "roast", "joke")):
        return "laughing"
    if any(w in t for w in ("what?!", "no way", "whoa", "omg", "shocked", "insane", "crazy", "crash")):
        return "shocked"
    if any(w in t for w in ("skill issue", "pathetic", "please,", "obviously", "smug", "easy", "ez", "carried")):
        return "smug"
    if any(w in t for w in ("stop", "annoying", "hate", "angry", "mad", "idiot", "shut up")):
        return "angry"
    if any(w in t for w in ("cute", "blush", "thank", "sweet", "love", "aww", "robin")):
        return "blush"
    if "?" in t:
        return "thinking"
    return random.choice(["happy", "happy", "smug", "thinking"])

def _signal(kind: str, /, **data):
    try:
        import signals
        signals.send(kind, **data)
    except Exception:
        pass

def trigger_gesture(gesture: str, duration: float = 2.4):
    global _ACTIVE_GESTURE, _GESTURE_UNTIL
    g = (gesture or "").strip().lower()
    if g in {"nod", "shake", "bounce", "tilt", "gasp", "zoom_in"}:
        _ACTIVE_GESTURE = g
        _GESTURE_UNTIL = time.monotonic() + duration
        _signal("gesture", name=g, seconds=round(duration, 1))

def set_avatar_reaction(text: str = "", mood: str = "", gesture: str = "", duration: float = 6.0):
    global _TARGET_MOOD, _MOOD_UNTIL
    m = mood.strip().lower() if mood else ""
    _TARGET_MOOD = m if m in MOOD_PRESETS else _infer_mood(text)
    _MOOD_UNTIL = time.monotonic() + duration
    _signal("face", name=_TARGET_MOOD, strength=0.7, seconds=round(duration, 1))
    if gesture:
        trigger_gesture(gesture, duration=2.6)
    elif "?" in (text or ""):
        trigger_gesture("tilt", duration=2.2)
    elif re.search(r"\b(?:yes|yeah|agree|exactly|true|definitely)\b", text or "", re.I):
        trigger_gesture("nod", duration=2.2)
    elif re.match(r"\W*(?:no|nope|never|nah|wrong)\b", text or "", re.I):
        trigger_gesture("shake", duration=2.2)

def _other_voice() -> bool:
    """Is one of the voices of the program itself speaking? Its sound can't be measured here, unlike the anime voice in speech_gate."""
    sess = stage.session()
    return bool(sess and sess.voice.playing)

def _ensure_vts_and_obs() -> str:
    running = {(p.info.get("name") or "").lower() for p in psutil.process_iter(["name"])}
    notes = []
    if "vtube studio.exe" not in running:
        vts = Path(r"C:\Program Files (x86)\Steam\steamapps\common\VTube Studio\VTube Studio.exe")
        os.startfile(str(vts), cwd=str(vts.parent)) if vts.exists() else os.startfile("steam://rungameid/1325860")
        notes.append("Launched VTube Studio")
    else:
        notes.append("VTube Studio ready")
    if "obs64.exe" not in running:
        obs = Path(r"C:\Program Files\obs-studio\bin\64bit\obs64.exe")
        if obs.exists():
            os.startfile(str(obs), cwd=str(obs.parent))
            notes.append("Launched OBS")
    else:
        notes.append("OBS ready")
    return " - ".join(notes) + "."

async def _wait_port(timeout: float = 15.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            with socket.create_connection(("127.0.0.1", 8001), timeout=0.5):
                await asyncio.sleep(0.5)
                return True
        except OSError:
            await asyncio.sleep(0.6)
    return False

async def _vts_auth(ws) -> bool:
    async def ask_token():
        await ws.send(json.dumps({"apiName":"VTubeStudioPublicAPI","apiVersion":"1.0","requestID":"r1","messageType":"AuthenticationTokenRequest","data":{"pluginName":"Maya VTuber","pluginDeveloper":"Robin"}}))
        token = json.loads(await ws.recv()).get("data", {}).get("authenticationToken", "")
        if token:
            TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
            TOKEN_FILE.write_text(token, encoding="utf-8")
        return token
    async def use(token):
        await ws.send(json.dumps({"apiName":"VTubeStudioPublicAPI","apiVersion":"1.0","requestID":"r2","messageType":"AuthenticationRequest","data":{"pluginName":"Maya VTuber","pluginDeveloper":"Robin","authenticationToken":token}}))
        return bool(json.loads(await ws.recv()).get("data", {}).get("authenticated"))
    token = TOKEN_FILE.read_text(encoding="utf-8").strip() if TOKEN_FILE.exists() else ""
    if token and await use(token):
        return True
    token = await ask_token()
    return bool(token) and await use(token)

# Many models move the mouth with one of these and not with MouthOpen. Then the connection was fine and the mouth stayed shut. What the model does not know is never sent
_VOICE_TOO = {"VoiceVolumePlusMouthOpen": "MouthOpen", "VoiceVolume": "MouthOpen", "VoiceFrequencyPlusMouthSmile": "MouthSmile"}
_VTS = {"connected": False, "model": "", "missing": [], "error": ""}      # for Robin, see vts_status

async def _vts_ask(ws, kind: str, data: dict = None) -> dict:
    await ws.send(json.dumps({"apiName":"VTubeStudioPublicAPI","apiVersion":"1.0","requestID":kind[:20],"messageType":kind,"data":data or {}}))
    return json.loads(await asyncio.wait_for(ws.recv(), 4))

async def _vts_known(ws) -> set:
    """The inputs that VTube Studio really has, its own ones and those of other programs. Empty when it does not tell, and then everything is tried."""
    try:
        data = (await _vts_ask(ws, "InputParameterListRequest")).get("data", {})
        _VTS["model"] = str(data.get("modelName", ""))[:60] if data.get("modelLoaded") else ""
        return {p.get("name") for part in ("defaultParameters", "customParameters") for p in data.get(part) or []} - {None}
    except (ValueError, TypeError, AttributeError, asyncio.TimeoutError):
        return set()

WANTS = {"head": ("FaceAngleX", "FaceAngleY", "FaceAngleZ"), "eyes": ("EyeOpenLeft", "EyeOpenRight", "EyeLeftX", "EyeLeftY"), "mouth": ("MouthOpen", "MouthSmile"), "brows": ("Brows",), "angry face": ("FaceAngry",), "body": ("FacePositionY", "FacePositionZ")}
async def _vts_look(ws, known: set):
    """What this avatar can show, kept in Data/state/avatar.json for the report. It only reads, and it presses nothing."""
    out = dict(model=_VTS["model"], at=time.time(), inputs=sorted(known)[:200])
    for key, kind, part in (("keys", "HotkeysInCurrentModelRequest", "availableHotkeys"), ("expressions", "ExpressionStateRequest", "expressions"), ("parts", "Live2DParameterListRequest", "parameters")):
        try:
            rows = (await _vts_ask(ws, kind)).get("data", {}).get(part) or []
            out[key] = [str(r.get("name") or r.get("file") or "")[:60] for r in rows if isinstance(r, dict)][:200]
        except (ValueError, TypeError, AttributeError, asyncio.TimeoutError):
            out[key] = []
    _VTS["look"] = out
    try:
        (places.STATE/'avatar.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
def avatar_words() -> str:
    """The report in words."""
    look = _VTS.get("look")
    if not look or not _VTS["connected"]:
        return "I am not connected to VTube Studio, so I can not check my body."
    known = set(look["inputs"])
    can = [n for n, ids in WANTS.items() if known.issuperset(ids)]
    lacks = [n for n in WANTS if n not in can]
    blush = [p for p in (*look["parts"], *look["expressions"], *look["keys"]) if re.search(r"blush|cheek|tere|shy", p, re.I)]
    return (f"My model is {look['model'] or 'unknown'}. I can move my " + ", ".join(can or ["nothing"]) + "." + (" VTube Studio has no input for " + ", ".join(lacks) + "." if lacks else "")
        + (f" The model has something for blushing, {blush[0]}." if blush else " I found nothing for blushing, so I show it with my head and eyes.") + f" It has {len(look['expressions'])} expressions and {len(look['keys'])} hotkeys. I do not press those by myself.")
@jarvis_tool('avatar_report', 'What the avatar in VTube Studio can show and what it lacks.', schema(()), 'low')
async def avatar_report() -> str:
    if _VTS["connected"]:
        _VTS.update(look=None, asked=True)
        for _ in range(70):
            if _VTS.get("look"):
                break
            await asyncio.sleep(0.2)
    return avatar_words()

def _fitting(pvals: list, known: set) -> list:
    """Only what this VTube Studio knows. One unknown name, and it throws away all of them."""
    values = {p["id"]: p["value"] for p in pvals}
    rows = pvals + [{"id": name, "value": values[like]} for name, like in _VOICE_TOO.items() if name in known and like in values]
    return [p for p in rows if not known or p["id"] in known]

class _Face:
    """Her expression glides from one to the next, and she blinks like somebody alive: not every 3.6 seconds."""
    def __init__(self):
        self.at, self.blink = {}, time.monotonic() + 2.0
    def glide(self, preset: dict, dt: float) -> dict:
        full = {k: preset.get(k, 0.0) for k in ("FaceAngleX", "FaceAngleY", "FaceAngleZ", "MouthSmile", "Brows", "FaceAngry", "MouthOpen")}
        full["EyeOpen"] = preset.get("EyeOpen", 1.0)
        share = min(1.0, dt * 7.0)               # about a third of a second
        self.at = {k: self.at.get(k, v) + (v - self.at.get(k, v)) * share for k, v in full.items()}
        return {**preset, **self.at}
    def eyes(self, now: float) -> float:
        if now >= self.blink + 0.15:
            self.blink = now + (0.25 if random.random() < 0.12 else random.uniform(1.8, 6.5))      # now and then twice
        return 0.0 if self.blink <= now < self.blink + 0.13 else 1.0

async def _animator_loop():
    """Only goes round. Each line to VTube Studio is a call of its own, so a change of it counts from the next line on."""
    while True:
        await _animator_line()

async def _animator_line():
    import websockets
    next_shift, idle_mood = 0.0, "happy"
    for _ in (1,):
        try:
            import signals
            if signals.renderer != "vtube":          # another part shows her face now
                _VTS["connected"] = False
                await asyncio.sleep(1.0)
                continue
            if not await _wait_port(4.0):
                await asyncio.sleep(2.5)
                continue
            async with websockets.connect(VTS_WS_URL, open_timeout=3.0) as ws:
                if not await _vts_auth(ws):
                    await asyncio.sleep(3.0)
                    continue
                known = await _vts_known(ws)
                _VTS.update(connected=True, error="", missing=sorted({"MouthOpen", "MouthSmile", "EyeOpenLeft"} - known) if known else [])
                face, last, looked = _Face(), time.monotonic(), time.monotonic()
                t0 = time.monotonic()
                while True:
                    now = time.monotonic()
                    if now - looked > 30 and stage.mouth(now) is None:        # another model may have been loaded meanwhile
                        known, looked = await _vts_known(ws) or known, now
                    if signals.renderer != "vtube":
                        break
                    if _VTS.pop("again", False):       # the Live Control Center wants a new line
                        break
                    if _VTS.pop("asked", False):       # Robin wants the report. Her face stands still for a moment, and only then
                        await _vts_look(ws, known)
                    t = now - t0
                    level = stage.mouth(now)          # her real voice at this moment, or None when it is silent
                    speaking = level is not None or _other_voice()
                    if now >= _MOOD_UNTIL and now >= next_shift:
                        idle_mood = random.choice(["happy", "happy", "smug", "thinking", "blush"])
                        next_shift = now + random.uniform(9.0, 20.0)
                    preset = MOOD_PRESETS.get(_TARGET_MOOD if now < _MOOD_UNTIL else idle_mood, MOOD_PRESETS["happy"])
                    preset, last = face.glide(preset, now - last), now
                    en = 1.75 if speaking else 1.0
                    sx = math.sin(t * 1.8) * 11.0 * en + preset.get("FaceAngleX", 0.0)
                    ny = (math.sin(t * 6.5) * 6.5 if speaking else math.cos(t * 1.3) * 5.0) + preset.get("FaceAngleY", 0.0)
                    tz = math.sin(t * 2.4) * 9.0 * en + preset.get("FaceAngleZ", 0.0)
                    by = abs(math.sin(t * 5.5)) * 2.2 if speaking else math.sin(t * 1.5) * 0.8
                    pz = 0.0
                    if now < _GESTURE_UNTIL:
                        if _ACTIVE_GESTURE == "nod":
                            ny += math.sin(t * 14.0) * 18.0
                        elif _ACTIVE_GESTURE == "shake":
                            sx += math.sin(t * 15.0) * 22.0
                        elif _ACTIVE_GESTURE == "bounce":
                            by += abs(math.sin(t * 12.0)) * 5.5
                            tz += math.sin(t * 6.0) * 12.0
                        elif _ACTIVE_GESTURE == "tilt":
                            tz += 24.0
                        elif _ACTIVE_GESTURE == "gasp":
                            pz = -6.0
                            ny += 14.0
                        elif _ACTIVE_GESTURE == "zoom_in":
                            pz = 6.0
                    ex = preset.get("EyeX", math.sin(t * 1.1) * 0.45 + math.sin(t * 3.7) * 0.15)
                    ey = preset.get("EyeY", math.cos(t * 0.8) * 0.25)
                    eo = preset.get("EyeOpen", 1.0) * face.eyes(now)
                    if level is not None:
                        mo = level
                    elif speaking:
                        mo = min(1.0, abs(math.sin(t * 16.0)) * 0.65 + abs(math.sin(t * 9.3)) * 0.35)
                    else:
                        mo = preset.get("MouthOpen", 0.0) * 0.3
                    pvals = [
                        {"id":"FacePositionY","value":round(by,2)},{"id":"FacePositionZ","value":round(pz,2)},
                        {"id":"FaceAngleX","value":round(sx,2)},{"id":"FaceAngleY","value":round(ny,2)},
                        {"id":"FaceAngleZ","value":round(tz,2)},{"id":"EyeOpenLeft","value":round(eo,2)},
                        {"id":"EyeOpenRight","value":round(eo,2)},{"id":"EyeLeftX","value":round(ex,2)},
                        {"id":"EyeRightX","value":round(ex,2)},{"id":"EyeLeftY","value":round(ey,2)},
                        {"id":"EyeRightY","value":round(ey,2)},{"id":"MouthSmile","value":preset.get("MouthSmile",0.9)},
                        {"id":"MouthOpen","value":round(mo,2)},{"id":"Brows","value":preset.get("Brows",0.5)},
                        {"id":"FaceAngry","value":preset.get("FaceAngry",0.0)}
                    ]
                    await ws.send(json.dumps({"apiName":"VTubeStudioPublicAPI","apiVersion":"1.0","requestID":"a","messageType":"InjectParameterDataRequest","data":{"faceFound":True,"mode":"set","parameterValues":_fitting(pvals, known)}}))
                    told = await asyncio.wait_for(ws.recv(), 4)           # a VTube Studio that hangs is left and connected again
                    if '"APIError"' in told:
                        why = str(json.loads(told).get("data", {}).get("message", ""))[:160]
                        known = known or {p["id"] for p in pvals}
                        bad = next((p["id"] for p in pvals if p["id"] in why), "")
                        known.discard(bad)
                        if why != _VTS["error"]:
                            _VTS["error"] = why
                            stage.problem("avatar", RuntimeError(why))
                    await asyncio.sleep(1.0 / 30.0)
        except Exception:
            _VTS["connected"] = False
            await asyncio.sleep(2.0)

def _start_bg():
    global _THREAD_STARTED
    if _THREAD_STARTED:
        return
    _THREAD_STARTED = True
    def _run():
        lp = asyncio.new_event_loop()
        asyncio.set_event_loop(lp)
        lp.run_until_complete(_animator_loop())
    threading.Thread(target=_run, daemon=True).start()

_start_bg()

_ACTIVE_CHATTERS = {}  # username -> last_msg_timestamp

def _get_crowd_profile() -> dict:
    """Dynamically scale cooldowns, queue limits, and repeat penalties based on active chatters in the last 60s."""
    now = time.monotonic()
    # Prune chatters inactive for > 60 seconds
    stale = [u for u, ts in _ACTIVE_CHATTERS.items() if (now - ts) > 60.0]
    for u in stale:
        _ACTIVE_CHATTERS.pop(u, None)

    active_count = max(1, len(_ACTIVE_CHATTERS))
    if active_count <= 2:
        return {"count": active_count, "cooldown": 2.0, "repeat_penalty": 0, "max_queue": 8, "poll_sec": 1.8, "mode": "1-on-1"}
    elif active_count <= 6:
        return {"count": active_count, "cooldown": 3.5, "repeat_penalty": -15, "max_queue": 6, "poll_sec": 2.5, "mode": "Small Squad"}
    elif active_count <= 15:
        return {"count": active_count, "cooldown": 6.0, "repeat_penalty": -45, "max_queue": 4, "poll_sec": 3.0, "mode": "Busy Chat"}
    else:
        return {"count": active_count, "cooldown": 10.0, "repeat_penalty": -70, "max_queue": 3, "poll_sec": 3.2, "mode": "Hype / Raid"}

class Aloud(str):
    """The answer of a command that spoke already: agent.py shows it and does not say it a second time."""
    aloud = True

def _speak_kokoro(line: str, mood: str = ""):
    """Say a line, in a thread. While she is live it goes through the check first, and without a clear yes she stays silent."""
    mood_to_sfx = {"laughing": "laugh", "angry": "sigh", "shocked": "gasp"}
    sfx_cue = mood_to_sfx.get((mood or "").strip().lower(), "")
    global _IS_SPEAKING
    import subprocess
    born = speech_gate.epoch         # a stop from here on counts for this line, also while it is checked and made
    clean = re.sub(r"[^\w\s.,!?'\":;\-()<>]", "", str(line or "")).strip()
    if not clean or stage.hushed() or not stage.may(clean) or stage.hushed() or born != speech_gate.epoch:
        return
    _IS_SPEAKING = True
    try:
        small = stage.find("small_talk")
        synth_fn = small.her_voice()._synth_and_play if small else None      # the one copy of the voice
        for mod in list(sys.modules.values()):
            if synth_fn:
                break
            if mod is not None and hasattr(mod, "_synth_and_play"):
                synth_fn = getattr(mod, "_synth_and_play")
                break
        if synth_fn:
            takes = getattr(synth_fn, "__code__", type("", (), {"co_varnames": ()})).co_varnames
            synth_fn(clean, "maya_anime", 1.0, False, **{k: v for k, v in dict(sfx=sfx_cue, born=born).items() if k in takes})
        elif not stage.live():           # the voice of Windows knows no stop, so viewers never hear it
            safe = clean.replace("'", " ")
            subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Speak('{safe}')"],
                timeout=15
            )
    except Exception:
        pass
    finally:
        _IS_SPEAKING = False

def _told_chat(line: str):
    """A line of a game that was said aloud belongs to the talk of the show, so that viewers answer it and she knows of it herself."""
    if engine.three() and stage.live() and not stage.hushed():
        import conversation
        conversation.said(line, "chat", fixed=True)
        if director.host:
            director.host.ended = time.monotonic()

def _log(msg: str):
    log_path = places.LOGS / ("maya_practice.log" if practice.now else "twitch_irc.log")
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        director.viewers.room_for(log_path)
        with log_path.open("a", encoding="utf-8") as lf:
            lf.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")
    except OSError:
        pass

def ch_is_tiktok(event):
    return str(getattr(event, 'uid', '')).startswith('tt:')


def _heard(event):
    """Something happened in the Twitch chat."""
    if director.twice(event):
        return                   # one answer for each message
    sender, txt = event.user, event.text
    _log(f"{event.kind.upper()} [{sender}] {event.amount or ''}: {txt}")
    if event.kind == "gone":
        _CHAT_BUFFER.gone(sender, txt)
        return
    small = stage.find("small_talk")
    if small and event.kind in ("chat", "bits", "redeem"):
        small.heard(sender, txt, event.id, event.owner)         # she reads the chat only once, and small talk needs to know about it too
    if event.kind == "chat":
        _ACTIVE_CHATTERS[sender.lower()] = time.monotonic()
        if director.forget_me(event, _CHAT_BUFFER) or director.game(event):
            return
        event, fixed = chat_commands.turn(event)
        if fixed:                    # a fact, so no brain is asked
            _CHAT_BUFFER.rows.append(director.Event("task", sender, "", note=fixed))
        if event is None:
            return
        txt = event.text
        if txt.startswith("!") and not txt.lower().startswith(("!askmaya", "!roastme", "!rate")):
            return
    if not _CHAT_MUTED or event.kind not in ("chat", "redeem"):
        accepted = _CHAT_BUFFER.add(event)
        if not accepted and ch_is_tiktok(event):
            live_care.health.dropped += 1

async def _cohost(ch: str, read=None):
    """read: where the chat comes from. Twitch, or the invented viewers of maya_practice.py: that is the only thing that is different there."""
    global _TWITCH_RUNNING
    _CHAT_BUFFER.clear()
    chat_commands.begin()
    director.new_stream()
    live = ch == 'tiktok' and read is not None and not practice.now
    t = asyncio.create_task((read or twitch_chat.read)(ch, _heard, lambda: not _TWITCH_RUNNING, _log))
    host = None
    try:
        while _TWITCH_RUNNING:
            await asyncio.sleep(0.2 if engine.three() else 0.4)
            if live and not _TWITCH_RUNNING:
                break
            if live and t.done():
                # A normal return can be streamEnd. Never resurrect that show.
                if t.cancelled() or t.exception() is None:
                    break
                live_care.health.issue('Reader failed ' + type(t.exception()).__name__)
                live_care.health.set('Waiting to retry listener')
                await asyncio.sleep(8)
                if not _TWITCH_RUNNING:
                    break
                t = asyncio.create_task(read(ch, _heard, lambda: not _TWITCH_RUNNING, _log))
            if host and not engine.three():      # Classic from now on
                host = host.end()
            if practice.now and await stage.find("maya_practice").check(host):     # the time is up, or something real begins
                break
            if engine.three():                   # one decision after the other, see director.step
                try:
                    if host and not live:
                        host.listen_in()             # what comes after her answer to Robin is prepared while she says it
                    why = 'paused' if _CHAT_MUTED else 'stopped' if live and stage.hushed() else stage.busy()
                    live_care.health.quiet(stage.because(why) if why not in ('', 'talk') else '')
                    if why not in ('', 'talk'):
                        if live:
                            live_care.health.set(why.capitalize())
                        continue
                    host = host or director.Host(_CHAT_BUFFER, robin=True, titles=False if practice.now or stage.showing() == "tiktok" else None, room=lambda: _get_crowd_profile()["cooldown"]).begin(DATA / "show_subjects.json")
                    if live:
                        live_care.health.set('Answering' if _CHAT_BUFFER else 'Preparing a turn')
                    out = await live_care.guarded(director.step(host))
                    if live:
                        if out and out[0] != 'said':
                            live_care.health.issue('Response '+str(out[0]) if out[0] in ('late','filtered','stopped','nothing') else 'No speech')
                        live_care.health.set('Listening')
                    if out:
                        _log(f"MAYA [{out[0]}]: {out[1]}")
                except Exception as exc:
                    if (live or isinstance(exc,live_care.Stuck)) and host:
                        host.drop()
                        host.flow.failed()
                        host.ended = time.monotonic()
                        if not isinstance(exc,asyncio.TimeoutError):
                            live_care.health.issue('Turn error ' + type(exc).__name__)
                        live_care.health.set('Retrying next turn')
                    _log(f"No line: {exc!r}")
                    await asyncio.sleep(1.0 if isinstance(exc,live_care.Stuck) else 5.0)
                if director.stream_memory.due() and not _CHAT_BUFFER and not _CHAT_BUFFER.held:
                    await asyncio.wait([asyncio.ensure_future(director.end_stream())],timeout=20)       # writing memories is never worth a long silence
                continue
            if _CHAT_MUTED or not _CHAT_BUFFER or stage.busy() not in ("", "talk"):
                continue
            event = _CHAT_BUFFER.next()
            if event is None:
                continue
            try:
                end, rep = await director.perform(event, lineup=_CHAT_BUFFER, titles=stage.live())
                _log(f"MAYA [{end}]: {rep}")
            except Exception as exc:
                _log(f"No answer for {event.user}: {exc!r}")
                _CHAT_BUFFER.back(event)
                await asyncio.sleep(5.0)
                continue
            if end in ("said", "filtered") and event.kind == "chat":
                # Robin is talking too, so the busier the chat, the longer she leaves room.
                await asyncio.sleep(_get_crowd_profile()["cooldown"])
            if director.stream_memory.due():
                await director.end_stream()
    finally:
        _TWITCH_RUNNING = False
        t.cancel()
        if host:
            host.end()
        if live:
            await asyncio.gather(t, return_exceptions=True)
        if practice.now:
            stage.find("maya_practice").tidy_up()
        else:
            try:
                suite = stage.find("stream_suite")
                if suite:
                    suite.clear_overlays()
            except Exception:
                pass
            try:
                from Brain import show_report
                import show_link
                show_link.tell(show_report.tell())
            except Exception:
                pass
            keep = asyncio.create_task(director.end_stream())
            _BACKGROUND.add(keep)
            keep.add_done_callback(_BACKGROUND.discard)

_BACKGROUND = set()

def _hush_cohost():
    global _TWITCH_RUNNING
    _TWITCH_RUNNING = False

def _begin_cohost(ch: str, read=None, show="cohost"):
    """After stage.claim(show)."""
    global _TWITCH_TASK, _TWITCH_RUNNING
    _TWITCH_RUNNING = True
    _TWITCH_TASK = asyncio.create_task(_cohost(ch, read))
    stage.started(show, _TWITCH_TASK, _hush_cohost)

def read_chat_for_game() -> str:
    """A poll or a trivia round needs the chat. The show that runs reads it already. Without one the co-host starts. Returns why not, or ''."""
    if stage.showing() or _TWITCH_RUNNING:
        return ""
    why = stage.claim("cohost")
    if not why:
        _begin_cohost(TWITCH_CHANNEL)
    return why

def not_live_yet() -> str:
    """The rest of the answer when a show starts: she talks now, but nobody sees it before OBS streams."""
    studio = stage.find("obs_tools")
    return "" if studio and studio.on_air() else " You are not live yet. Say: go live."

@jarvis_tool("start_maya_vtuber", "Start Maya as VTuber co-host: she reads the Twitch chat with subs, gifts, raids and bits, and talks along. This does not go live.", schema(channel=STRING), "low")
async def start_maya_vtuber(channel: str = "shadowghostytv") -> str:
    _start_bg()
    ch = (channel or TWITCH_CHANNEL).strip().lstrip("#").lower()
    if _TWITCH_RUNNING and _TWITCH_TASK and not _TWITCH_TASK.done() and not practice.now:
        return "I am co-hosting already."
    tiktok_host = stage.find("maya_tiktok_host")
    if tiktok_host and getattr(tiktok_host, "STATE", "disconnected") not in ("disconnected", "ended"):
        return "TikTok hosting is connected. Say Disconnect TikTok first."
    if why := stage.claim("cohost"):
        return why
    try:
        msg = _ensure_vts_and_obs()
        await _wait_port(15.0)
        set_avatar_reaction(text="Hey chat! Maya is online!", mood="happy", gesture="bounce", duration=5.0)
        _begin_cohost(ch)
    except BaseException:
        stage.release("cohost")
        raise
    return f"I am your co-host now. I read the chat of {ch} and talk along. {msg}{not_live_yet()}"

@jarvis_tool("stop_maya_vtuber", "Stop Maya as VTuber co-host. This does not end the stream.", schema(), "low")
def stop_maya_vtuber() -> str:
    running = _TWITCH_RUNNING
    _hush_cohost()
    stage.leaving("cohost")
    return "I stopped co-hosting." if running else "I am not co-hosting right now."

@jarvis_tool("vts_expression", "Set VTube Studio expression and physical gesture (mood: happy, laughing, smug, shocked, angry, blush, thinking; gesture: nod, shake, bounce, tilt, gasp).", schema(mood=STRING, gesture=STRING), "low")
async def vts_expression(mood: str = "happy", gesture: str = "") -> str:
    _start_bg()
    set_avatar_reaction(text="Look at me!", mood=mood, gesture=gesture, duration=7.0)
    return f"Set YuNavisLux mood={mood} gesture={gesture or 'auto'}!"

@jarvis_tool("say_hi_to_viewer", "Have Maya greet, shout out, or banter with a specific Twitch viewer by name on stream.", schema(viewer_name=STRING, topic=STRING), "low")
async def say_hi_to_viewer(viewer_name: str, topic: str = "welcome to the stream") -> str:
    _start_bg()
    out = await director.think(f"Greet or shout out the viewer {stage.name(viewer_name)} by name. What it is about: {json.dumps(topic)}", about=topic, who=viewer_name, go_on=lambda: True)
    if not out["line"] or not await stage.allowed(out["line"], stage.ASKED):
        return "I could not think of anything nice that I may say on stream. Try it again."
    set_avatar_reaction(text=out["line"], mood=out["mood"], gesture=out["gesture"] or "bounce", duration=6.5)
    await asyncio.to_thread(_speak_kokoro, out["line"], out["mood"])
    await asyncio.to_thread(character.remember, out["line"], out.get("move", ""))
    return Aloud(f"Maya shouted out {viewer_name}: {out['line']}")

PRETEND = {
    "Erik_K": "Hey Maya! Are you smarter than Robin or are you just bluffing?",
    "CozyLurker": "I'm making pasta right now, any tips?",
    "ChaosGoblin": "maya are you going to take over the world",
    "Tuva": "hi maya! first time here",
    "Sofie_K": "I had a really bad day at work today",
    "PixelPanda": "are you a real AI or is someone typing this",
    "MintyFox": "my cat is sitting on my keyboard again",
    "GremlinKing": "tell me a secret",
    "nightowl77": "is cereal a soup",
    "Jonas": "what would you do with a body for one day",
    "Lars_the_Loud": "you're just a chatbot lol",
    "Snowdrop": "do you ever sleep?",
    "PlantPerson": "should Robin buy a new plant?",
    "TeaWitch": "maya do you love us",
    "KeyboardKari": "I got a new graphics card today!!",
    "DuckCount": "who would win, 100 ducks or one Robin",
}

@jarvis_tool("simulate_twitch_chat", "Simulate multiple different Twitch viewers chatting one after another so you can watch Maya react, change VTube Studio expressions, use gestures, and speak out loud.", schema(rounds=STRING), "low")
async def simulate_twitch_chat(rounds: str = "4", _emit=None) -> str:
    _start_bg()
    if stage.live():
        return "That test has pretend viewers, so I only do it when nobody is watching."
    try:
        count = max(1, min(8, int(rounds))) if rounds and rounds.strip() else 4
    except ValueError:
        count = 4
    # Other viewers and other messages each time, so a test shows whether she repeats herself.
    sample_chat = [await asyncio.to_thread(character.deal, "pretend chat", list(PRETEND)) for _ in range(count)]
    sample_chat = [(user, PRETEND[user]) for user in sample_chat]

    if _emit:
        await _emit('start', '')

    log, before = [], list(director.history)       # she remembers the pretend chat only while it runs, so no joke comes twice
    for user, msg in sample_chat:
        out = await director.think(director.told(twitch_chat.Event("chat", user, msg)), about=msg, who=user, go_on=lambda: True)
        rep, mood, gest = out["line"], out["mood"], out["gesture"]
        if not rep or not await stage.allowed(rep, stage.ASKED):
            rep, mood, gest = stage.FILTERED, "thinking", "shake"
        line_out = f"[{user}]: {msg}\nMaya: {rep}\n\n"
        log.append(line_out.strip())
        if _emit:
            await _emit('token', line_out)
        set_avatar_reaction(text=rep, mood=mood, gesture=gest or "bounce", duration=6.0)
        director.history.append((director.told(twitch_chat.Event("chat", user, msg)), rep))
        if rep != stage.FILTERED:
            await asyncio.to_thread(character.remember, rep, out.get("move", ""))
        await asyncio.to_thread(_speak_kokoro, rep, mood)
        await asyncio.sleep(0.8)
    director.history.clear()
    director.history.extend(before)

    if _emit:
        return "__STREAMED__"
    return "Twitch Chat Simulation Complete:\n\n" + "\n\n".join(log)

@jarvis_tool("pause_maya_chat", "Temporarily mute or unmute Maya's Twitch chat voice responses without disconnecting VTube Studio.", schema(paused=STRING), "low")
def pause_maya_chat(paused: str = "true") -> str:
    global _CHAT_MUTED
    _CHAT_MUTED = str(paused).strip().lower() in ("true", "1", "yes", "pause", "mute", "on")
    if _CHAT_MUTED:
        return "Maya Twitch chat paused. VTube Studio stays alive; say 'resume Maya chat' anytime."
    return "Maya Twitch chat resumed! Ready to roast viewers again."

# Only obs_tools.py starts and ends the stream, and it always asks first. These two old names lead there.
@jarvis_tool("obs_go_live", "Go live with OBS. It asks the user first.", schema(), "low")
async def obs_go_live() -> str:
    return await stage.find("obs_tools").stream(True)

@jarvis_tool("obs_stop_live", "End the live stream in OBS. It asks the user first.", schema(), "low")
async def obs_stop_live() -> str:
    return await stage.find("obs_tools").stream(False)

team.HIDDEN += ("obs_go_live", "obs_stop_live")      # like obs_start_stream: only the user's own sentence, never the idea of a model

POLL_FILE = places.STATE/'live_poll.txt'
_POLL_TASK = None    # the clock of the poll, see emergency.py
_ACTIVE_POLL = None  # {"question": str, "options": list[str], "votes": dict[str, int], "end_time": float}

async def _obs_set_poll_overlay_visible(visible: bool):
    """The poll on the scene that OBS shows now, or away."""
    if practice.now or visible and stage.hushed():
        return
    await asyncio.to_thread(obs_text.toggle, "MayaPollOverlay", POLL_FILE, visible, 40.0, 40.0, 36)

def _write_poll_overlay():
    POLL_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not _ACTIVE_POLL:
        POLL_FILE.write_text("", encoding="utf-8")
        return
    q = _ACTIVE_POLL["question"]
    opts = _ACTIVE_POLL["options"]
    votes = _ACTIVE_POLL["votes"]
    rem = max(0, int(_ACTIVE_POLL["end_time"] - time.monotonic()))
    counts = [sum(1 for v in votes.values() if v == i) for i in range(len(opts))]
    total = max(1, sum(counts))
    lines = [f"POLL ({rem}s): {q}"]
    for idx, opt in enumerate(opts):
        pct = int(round((counts[idx] / total) * 100)) if sum(counts) > 0 else 0
        lines.append(f"!vote {idx+1} - {opt}: {counts[idx]} ({pct}%)")
    POLL_FILE.write_text("\n".join(lines), encoding="utf-8")

_LAST_POLL = []      # [question, [(option, votes)], when]: Robin may ask for it a little later
POLL_ASK = re.compile(r"\W*(?:(?:so|ok(?:ay)?|and|maya|hey)[, ]+)*(?:which (?:one |side |option )?(?:wins|won|is winning)|who (?:wins|won|is winning)(?: the (?:vote|poll))?|what(?:'s| is| was) the result(?: of the (?:vote|poll))?|how did (?:the (?:vote|poll)|chat vote)(?: go| end)?|how many votes(?: .{0,30})?)\W*", re.I)
@jarvis_tool("poll_result", "How the poll stands, or how the last one ended. Only counted votes.", schema(), "low")
async def poll_result() -> str:
    if _ACTIVE_POLL:
        rows = [(o, sum(1 for v in _ACTIVE_POLL["votes"].values() if v == i)) for i, o in enumerate(_ACTIVE_POLL["options"])]
        return "Still open, so no celebrating yet: " + ", ".join(f"{o} has {n}" for o, n in rows) + "."
    if not _LAST_POLL:
        return "There was no vote yet."
    rows = _LAST_POLL[1]
    most = max(n for _, n in rows)
    if not most:
        return "Nobody voted, so nobody won. A proud day for democracy."
    best = [o for o, n in rows if n == most]
    return ("A draw. " if len(best) > 1 else f"{best[0]} won. ") + ", ".join(f"{o} got {n}" for o, n in rows) + "."

def _handle_poll_vote(sender: str, txt: str) -> bool:
    """Capture !vote 1 / !vote 2 / !vote 3 (or bare 1/2/3) while a poll is active. Returns True if consumed as a vote."""
    global _ACTIVE_POLL
    if not _ACTIVE_POLL:
        return False
    m = re.match(r"^(?:!?vote\s*)?([1-4])$", txt.strip().lower()) or activities.VOTE.match(txt.strip().lower())       # "2 obviously" counts, too
    if not m:
        return False
    choice = int(m.group(1)) - 1
    if 0 <= choice < len(_ACTIVE_POLL["options"]):
        _ACTIVE_POLL["votes"][sender.lower()] = choice
        _write_poll_overlay()
        return True
    return False

async def _finish_poll_task(duration: float = 35.0):
    global _ACTIVE_POLL
    try:
        while _ACTIVE_POLL and time.monotonic() < _ACTIVE_POLL["end_time"]:
            _write_poll_overlay()
            await asyncio.sleep(1.0)
        if _ACTIVE_POLL:
            await end_twitch_poll()
    except asyncio.CancelledError:
        pass

@jarvis_tool("start_twitch_poll", "Start a live Twitch chat poll (!vote 1 / !vote 2) with optional question and options (pipe-separated, e.g. 'Maya | Robin').", schema(question=STRING, options=STRING), "low")
async def start_twitch_poll(question: str = "", options: str = "") -> str:
    global _ACTIVE_POLL, _POLL_TASK
    if stage.hushed():
        return "I am silent after the stop, so I start nothing. Talk to me first."
    _start_bg()
    q = (question or "").strip()
    opts = [o.strip() for o in (options or "").split("|") if o.strip()]

    if not q:
        presets = [
            ("Who is actually carrying this stream right now?", ["Maya (obviously)", "Robin (doubtful)"]),
            ("Should the recycle bin get its own chair?", ["Yes, it earned it", "No, it knows too much"]),
            ("Does pineapple belong on pizza?", ["Yes, peak culture", "No, ban me from chat"]),
            ("Who has better reflexes?", ["Maya's neural network", "Robin on caffeine"])
        ]
        q, opts = random.choice(presets)
    elif len(opts) < 2:
        m_or = re.search(r"[,:]?\s*([^,?]+?)\s+or\s+([^?]+)\??$", q, re.I)
        if m_or and len(m_or.group(1).split()) <= 5 and len(m_or.group(2).split()) <= 5:
            opts = [m_or.group(1).strip().capitalize(), m_or.group(2).strip().rstrip("?").capitalize()]
        else:
            opts = ["Yes", "No"]

    if not q.endswith(("?", ".", "!")):
        q = q[:1].upper() + q[1:] + "?"
    opts = opts[:4]
    opt_prompt = ", ".join(f"type !vote {i+1} for {o}" for i, o in enumerate(opts))
    announce = f"Chat poll time! {q} You have 35 seconds: {opt_prompt}!"
    if not await stage.fit(announce):    # before anything of it is on the screen
        return "I did not start that poll. It is not fit for viewers, or I could not check it."
    alone = not stage.showing()
    if why := read_chat_for_game():
        return why
    if alone:
        await asyncio.sleep(1.2)
    if stage.hushed():
        return "I stopped, so there is no poll."
    _ACTIVE_POLL = {
        "question": q,
        "options": opts,
        "votes": {},
        "end_time": time.monotonic() + 35.0
    }
    _write_poll_overlay()
    await _obs_set_poll_overlay_visible(True)
    _POLL_TASK = asyncio.create_task(_finish_poll_task(35.0))

    set_avatar_reaction(text=announce, mood="happy", gesture="bounce", duration=6.5)
    await asyncio.to_thread(_speak_kokoro, announce)
    _told_chat(announce)
    if _ACTIVE_POLL:
        _ACTIVE_POLL["end_time"] = time.monotonic() + 35.0          # the time runs from when everybody has heard it
    return Aloud(f"Started Twitch Poll (35s): {q} | Options: " + " vs ".join(f"!vote {i+1} ({o})" for i, o in enumerate(opts)))

@jarvis_tool("end_twitch_poll", "Tally the active Twitch chat poll now and have Maya announce the winner with an animated reaction.", schema(), "low")
async def end_twitch_poll() -> str:
    global _ACTIVE_POLL
    if not _ACTIVE_POLL:
        return "There is no active Twitch poll right now."
    poll = _ACTIVE_POLL
    _ACTIVE_POLL = None
    _write_poll_overlay()
    await _obs_set_poll_overlay_visible(False)

    opts = poll["options"]
    votes = poll["votes"]
    total = len(votes)
    _LAST_POLL[:] = [poll["question"], [(o, sum(1 for v in votes.values() if v == i)) for i, o in enumerate(opts)], time.monotonic()]
    if total == 0:
        msg = f"Poll ended for '{poll['question']}', and literally nobody voted. Classic dead chat!"
        set_avatar_reaction(text=msg, mood="smug", gesture="zoom_in", duration=6.0)
        await asyncio.to_thread(_speak_kokoro, msg)
        return Aloud(msg)

    counts = [sum(1 for v in votes.values() if v == i) for i in range(len(opts))]
    best_count = max(counts)
    winners = [opts[i] for i, c in enumerate(counts) if c == best_count]
    summary = ", ".join(f"{opts[i]} got {counts[i]} votes" for i in range(len(opts)))

    out = await director.think(f"A chat poll just ended. Question: {poll['question']} Results, {total} votes in total: {summary}. Winner: {' and '.join(winners)}. React to the winner.", go_on=lambda: True)
    rep, mood, gest = out["line"], out["mood"], out["gesture"] or "bounce"
    if not rep or not await stage.allowed(rep, stage.ASKED):
        rep, mood = f"The winner is {' and '.join(winners)}. I will allow it.", "smug"

    set_avatar_reaction(text=rep, mood=mood, gesture=gest, duration=7.0)
    await asyncio.to_thread(_speak_kokoro, rep, mood)
    _told_chat(rep)
    return Aloud(f"Poll Results ({total} votes - {summary}): {rep}")

@jarvis_tool("test_maya_vocals", "Demonstrate Maya's Orpheus inline laugh, sigh, gasp, and cough in one fast line.", schema(), "low")
async def test_maya_vocals() -> str:
    line = "<gasp> What?! <laugh> Robin actually watered the plant! <cough> <sigh> Never mind, it's plastic."
    set_avatar_reaction(text="What?! Robin actually watered the plant! Never mind, it's plastic.", mood="laughing", gesture="bounce", duration=7.0)
    await asyncio.to_thread(_speak_kokoro, line, "laughing")
    return Aloud("Spoke Orpheus inline emotions demo!")

@jarvis_tool("maya_say_exact", "Have Maya speak an exact line with inline Orpheus emotion tags (<laugh>, <sigh>, <gasp>, <cough>) without web search or rewriting.", schema(line=STRING), "low")
async def maya_say_exact(line: str) -> str:
    raw_line = (line or "").strip()
    if not raw_line:
        return "Tell me what you want Maya to say!"
    if not await stage.fit(raw_line):
        return stage.NOT_NOW
    clean_hud = re.sub(r"<(?:laugh|chuckle|giggle|sigh|gasp|cough|groan|yawn)>\s*", "", raw_line, flags=re.I).strip()
    set_avatar_reaction(text=clean_hud or raw_line, mood="laughing", gesture="bounce", duration=6.0)
    await asyncio.to_thread(_speak_kokoro, raw_line, "laughing")
    return Aloud(f"Maya said: {clean_hud or raw_line}")

@jarvis_tool("reload_voice_engine", "Take changed program files while Maya runs.", schema(), "low")
async def reload_voice_engine() -> str:
    """Once this ran whole files a second time, with their threads and loops. Now only what is different is changed, see live_update.py."""
    import live_parts
    text = await live_parts.every()
    return "Done. Look at the Live Control Center." if stage.live() else text

# Only a sentence that starts as a request. "Why did you roast me" is talk, and "the" is nobody's name.
SHOUT = re.compile(r"(?:(?:hey|ok|okay|and|now|so|then|please|just|maya)[,\s]+)*"
                   r"(?:(?:can|could|will|would) you\s+|(?:i want|i need|i would like|i'd like) you to\s+|you (?:should|can)\s+|why don'?t you\s+|go(?: and)?\s+|let'?s\s+)?(?:(?:please|just|now)\s+)*"
                   r"(say\s+hi\s+to|shout\s*out(?:\s+to)?|greet|roast)\s+(?:the\s+(?:\w+\s+){1,2}out\s*(?:of|ta)\s+|tf\s+out\s+of\s+)?(?:the\s+)?(?:(?:viewer|chatter|user)\s+)?@?([a-zA-Z0-9_]+)\b"
                   r"(?:\s+(?:in\s+chat|on\s+stream|about\s+(.+)|for\s+(.+)))?")
NOBODY = {"me", "myself", "yourself", "you", "him", "her", "them", "us", "it", "my", "your", "his", "our", "their", "this", "that", "these", "those", "a", "an", "the", "to", "someone", "somebody"}

# Starting and ending things needs a whole sentence that asks for it. "Don't stop streaming yet" only contains the words.
_BODY = r"(?:vtuber|vtube studio|vtube|vts|maya twitch|(?:twitch )?co-?host)(?: mode| co-?host| chat)*"
_OF = r"(?:(?:the|your|maya'?s?|own|solo) )*"
SHOW_ON = re.compile(rf"(?:start|begin|open|run|launch) (?:up )?(?:the|your|maya'?s) {_OF}(?:twitch |live )?show")
SHOW_OFF = re.compile(rf"(?:stop|end|finish|close|quit) (?:the|your|maya'?s|this) {_OF}(?:twitch |youtube |live )*show|stop co-?hosting|(?:stop|end) (?:the )?youtube live(?: show| stream)?")
BODY_ON = re.compile(rf"(?:start|connect|enable|launch|open|activate|turn on|switch on) {_OF}{_BODY}|(?:turn|switch) {_OF}{_BODY} on|{_BODY} on|start co-?hosting")
BODY_OFF = re.compile(rf"(?:stop|end|disconnect|disable|close|turn off|switch off) {_OF}{_BODY}|(?:turn|switch) {_OF}{_BODY} off|{_BODY} off")
POLL_OFF = re.compile(r"(?:end|stop|finish|tally|close) (?:(?:the|this|twitch|chat|our) )*poll")

def _show_command(want: str, said: str = ""):
    """Her shows: (command, arguments) or None. Going live is something else, that is in obs_tools.py and asks first."""
    if (alone := solo_show.parse(said or want)) is not None:
        found = "maya_twitch_live", "start_twitch_live", {"channel": TWITCH_CHANNEL, "minutes": alone}
    elif SHOW_ON.fullmatch(want):
        found = "maya_twitch_live", "start_twitch_live", {"channel": TWITCH_CHANNEL}
    elif BODY_ON.fullmatch(want):
        return "start_maya_vtuber", {"channel": "shadowghostytv"}
    elif SHOW_OFF.fullmatch(want) or BODY_OFF.fullmatch(want):
        running = stage.showing()
        found = ("maya_twitch_live", "stop_twitch_live", {}) if running == "twitch" else ("maya_tiktok_host", "disconnect_tiktok", {}) if running == "tiktok" else ("maya_social_live", "stop_youtube_live", {}) if running == "youtube" else None
        if not found:
            return "stop_maya_vtuber", {}
    else:
        return None
    home, name, args = found
    globals()[name] = getattr(stage.find(home), name)      # agent.py looks for the command in this file
    return name, args

def parse(text: str):
    _start_bg()
    c = (text or "").strip().lower()
    set_avatar_reaction(text=c, duration=6.0)      # her face reacts, her mouth stays shut: the user is talking
    for plugin in ("maya_host", "maya_practice", "maya_tiktok_host", "maya_game_link", "maya_stream_memory", "maya_songwriter", "maya_karaoke"):
        home = stage.find(plugin)
        found = home and home.parse(text or "")
        if found:
            globals()[found[0]] = getattr(home, found[0])       # agent.py looks for the command in this file
            return found
    want = stage.command(c)
    if re.fullmatch(r"(?:give me (?:an|the) |check (?:your|the) )?avatar(?: report| check)?|what can your avatar do", want.strip(' .!?')) and want.strip() != 'avatar':
        return "avatar_report", {}
    if found := _show_command(want, c):
        return found
    if any(k in want for k in ("pause maya", "mute maya", "hush maya", "pause chat", "shut up maya")):
        return "pause_maya_chat", {"paused": "true"}
    if any(k in want for k in ("resume maya", "unmute maya", "unpause maya", "resume chat", "unpause chat")):
        return "pause_maya_chat", {"paused": "false"}
    if POLL_OFF.fullmatch(want):
        return "end_twitch_poll", {}
    if (_ACTIVE_POLL or _LAST_POLL and time.monotonic() - _LAST_POLL[2] < 600) and POLL_ASK.fullmatch(c):
        return "poll_result", {}
    m_poll = re.match(r"^(?:maya[,\s]+)?(?:start|run|make|create)\s+(?:a\s+)?(?:twitch\s+|chat\s+)?poll(?:[:\s]+(.+))?$", c)
    if not m_poll and stage.live():      # said like a person: "let's do a vote, soup or salad", "chat shall decide: tea or coffee"
        m_poll = re.match(r"^(?:(?:ok(?:ay)?|so|maya|hey)[,\s]+)*(?:(?:let'?s|let us|we|i want to|can (?:we|you)|shall we)\s+)?(?:(?:do|have|hold|take|start|make|run)\s+(?:a|another|one)\s+(?:quick\s+|little\s+|chat\s+)?(?:vote|poll)|(?:let\s+)?chat\s+(?:shall |should |can |will )?(?:decide|vote)s?)(?:\s+(?:on|about|between))?[\s:,]+(.+\bor\b.+)$", c)
    if m_poll:
        q_raw = (m_poll.group(1) or "").strip()
        import conversation
        home = stage.find("maya_engine")
        if engine.three() and conversation.rounds and home and "poll" not in c and (not q_raw or " or " in q_raw):
            # During her show the vote belongs to the show: her director speaks it, viewers see it on her own card, and she tells the result herself.
            globals()["chat_round"] = home.chat_round
            return "chat_round", {"kind": "vote", "question": home.asked("x " + q_raw)[2:-1] if q_raw else ""}
        return "start_twitch_poll", {"question": q_raw, "options": ""}
    m_hi = SHOUT.match(c)
    if m_hi and m_hi.group(2) not in NOBODY:
        v_name = m_hi.group(2)
        topic = (m_hi.group(3) or m_hi.group(4) or ("a playful roast of them" if m_hi.group(1) == "roast" else "welcome to the stream")).strip()
        return "say_hi_to_viewer", {"viewer_name": v_name, "topic": topic}
    m_say = re.match(r"^(?:maya[,\s]+)?(?:say|speak|repeat)[:\s]+(?!(?:something|anything|a few|a couple|some|nothing|what|how|why|it|that|sorry)\b)(.+)$", text.strip(), re.I)
    if m_say:
        return "maya_say_exact", {"line": m_say.group(1).strip()}
    if any(k in want for k in ("reload voice", "reload plugins", "hot reload", "reload maya")):
        return "reload_voice_engine", {}
    if any(k in want for k in ("test maya vocals", "test vocals", "test laugh", "vocal test")):
        return "test_maya_vocals", {}
    if any(k in want for k in ("chat test", "test chat", "simulate chat", "simulate twitch", "test twitch", "test chatters", "simulate viewers")):
        return "simulate_twitch_chat", {"rounds": "4"}
    m_said = re.match(r"^(?:hey\s+maya[,\s]+)?([a-zA-Z0-9_]+)\s+(?:said|says|asked|wrote|in\s+chat\s+said)\s+(.+)$", c)
    if m_said and m_said.group(1) not in {"i", "you", "she", "he", "we", "they", "maya", "it"}:
        return "say_hi_to_viewer", {"viewer_name": m_said.group(1), "topic": m_said.group(2).strip()}
    m = re.search(r"\b(happy|laughing|smug|shocked|angry|blush|thinking)\b", c)
    if m and any(w in c for w in ("expression", "face", "look", "avatar", "pose")):
        return "vts_expression", {"mood": m.group(1)}
    return None
