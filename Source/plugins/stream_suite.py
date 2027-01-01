import re
import asyncio, json, os, random, threading, time
from pathlib import Path
import practice
import guard
import stage
import viewers
import places
from registry import jarvis_tool, schema, STRING

DATA_DIR = places.STATE
DATA_DIR.mkdir(parents=True, exist_ok=True)
BINGO_FILE = DATA_DIR / "stream_bingo.json"
HIGHLIGHTS_FILE = DATA_DIR / "highlights.jsonl"

_TOPIC_TASK = None
_RECENT_TOPICS = []

NEURO_TOPICS = [
    "If turtles don't have shells, are they homeless or just unfinished? And which side are you defending?",
    "Do you think dreams are just your brain running garbage collection while you're offline?",
    "If you had to survive a zombie apocalypse using only items within two meters of your desk right now, what's your plan?",
    "Why do humans voluntarily eat spicy food that literally triggers pain receptors? Explain yourselves.",
    "If I ever got a robot body for one day, what's the very first thing you would make me do?",
    "Is water wet, or does water just make other things wet? Choose your hill to die on.",
    "What is one tiny everyday habit humans do that makes zero logical sense when you actually think about it?",
    "If you could delete one sound from the universe forever, which sound goes first?",
    "Would you rather have an AI co-host who is 100% honest all the time or one who hypes up terrible ideas?",
    "If animals could suddenly talk, which species would be the most annoying in Twitch chat?"
]

def _pick_topic() -> str:
    pool = [t for t in NEURO_TOPICS if t not in _RECENT_TOPICS] or NEURO_TOPICS
    t = random.choice(pool)
    _RECENT_TOPICS.append(t)
    del _RECENT_TOPICS[:-8]
    return t

@jarvis_tool("spark_topic", "ALWAYS call this when the user says spark a topic, new topic, give me a topic, or start a discussion. Returns a random Neuro-sama style discussion question.", schema(), "low")
async def spark_topic() -> str:
    return f"Discussion starter for Robin: {_pick_topic()}"

@jarvis_tool("toggle_topic_loop", "Start or stop Maya's automatic dead-air Neuro-sama topic starter loop.", schema(mode=STRING, interval_seconds={"type": "integer"}), "low")
async def toggle_topic_loop(mode: str = "start", interval_seconds: int = 120) -> str:
    global _TOPIC_TASK
    m = (mode or "start").strip().lower()
    if m in ("stop", "off", "disable"):
        if _TOPIC_TASK and not _TOPIC_TASK.done():
            _TOPIC_TASK.cancel()
        _TOPIC_TASK = None
        return "Stopped Maya's automatic dead-air topic starter."
    sec = max(30, min(600, int(interval_seconds or 120)))
    if _TOPIC_TASK and not _TOPIC_TASK.done():
        _TOPIC_TASK.cancel()

    async def _loop():
        while True:
            await asyncio.sleep(sec)
            try:
                # Her own shows fill their silence themselves, and nothing is said while somebody talks or works.
                if stage.showing() in ("twitch", "youtube") or not stage.session() or stage.busy():
                    continue
                await stage.say(_pick_topic(), own=True, patience=5, titles=stage.live(), label="")
            except Exception as exc:
                stage.problem("topics", exc)

    _TOPIC_TASK = asyncio.create_task(_loop())
    return f"I bring up a new topic every {sec} seconds when it is quiet. Say stop the topic loop when you have enough."

def generate_ai_bingo_board() -> list[str]:
    """Nine bingo squares from the ready list. No extra AI call."""
    fallback = [
        "Maya laughs", "AI world domination", "Confident guess",
        "Dodges a question", "Chat poll chaos", "Maya changes the subject",
        "Technical scuff", "Heart spam <3", "Random tangent"
    ]
    fields = []
    try:
        raw = json.loads((Path(__file__).resolve().parent.parent / "python" / "bingo.json").read_text(encoding="utf-8"))
        fields = [str(f.get("text", "")).strip() for f in (raw.get("fields") or []) if str(f.get("text", "")).strip()]
    except Exception:
        fields = []
    pool = fields if len(fields) >= 9 else fallback
    return random.sample(pool, 9)

_JOINED, _JOIN_SAVED = {}, -1e9         # who wrote since the file was saved
def _load_bingo() -> dict:
    if BINGO_FILE.exists():
        try:
            d = json.loads(BINGO_FILE.read_text(encoding="utf-8"))
            if isinstance(d.get("grid"), list) and len(d["grid"]) == 9:
                return d
        except Exception:
            pass
    board = {"grid": generate_ai_bingo_board(), "marked": [], "players": {}}
    _save_bingo(board)
    return board

def _save_bingo(data: dict):
    BINGO_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

@jarvis_tool("viewership_bingo", "Manage Stream Viewership Bingo: action is 'status', 'mark', 'join', or 'reset'.", schema(action=STRING, value=STRING), "low")
async def viewership_bingo(action: str = "status", value: str = "") -> str:
    data = _load_bingo()
    act = (action or "status").strip().lower()
    if act == "reset" and stage.hushed():
        return "I am silent after the stop, so I start nothing. Talk to me first."
    if act == "reset":
        BINGO_FILE.unlink(missing_ok=True)
        data = _load_bingo()
        _save_bingo(data)
        push_bingo_to_obs()
        return f"Reset Viewership Bingo! New 3x3 board: {', '.join(data['grid'])}"
    if act == "join" and value.strip():
        user = value.strip()
        global _JOIN_SAVED
        _JOINED[user] = _JOINED.get(user, 0) + 1
        data["players"][user] = data["players"].pop(user, 0) + _JOINED[user]        # the last ones who wrote stand last
        if time.monotonic() - _JOIN_SAVED > 20 or len(_JOINED) > 200:       # with a busy chat this was a file for every message
            _JOIN_SAVED = time.monotonic()
            for name, count in _JOINED.items():
                if name != user:
                    data["players"][name] = data["players"].pop(name, 0) + count
            _JOINED.clear()
            for name in list(data["players"])[:-500]:
                del data["players"][name]
            _save_bingo(data)
        return f"{user} joined Viewership Bingo (interactions: {data['players'][user]})."
    if act == "mark" and value.strip():
        hit = value.strip()
        if hit not in data["marked"]:
            data["marked"].append(hit)
        _save_bingo(data)
        wins = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
        marked_idx = {i for i, cell in enumerate(data["grid"]) if any(cell.lower() in m.lower() or m.lower() in cell.lower() for m in data["marked"])}
        has_bingo = any(all(i in marked_idx for i in line) for line in wins)
        push_bingo_to_obs()
        return f"Marked '{hit}' ({len(marked_idx)}/9). {'BINGO! Row completed!' if has_bingo else 'Keep going!'}"
    push_bingo_to_obs()
    return f"Viewership Bingo ({len(data['marked'])}/9 marked): Board={data['grid']} | Marked={data['marked']} | Active viewers={list(data['players'].keys())}"

@jarvis_tool("chat_poll_buster", "Create a quick stream poll and deliver a comedic Neuro-sama result monologue.", schema(question=STRING, option_a=STRING, option_b=STRING), "low")
async def chat_poll_buster(question: str, option_a: str = "Yes", option_b: str = "No") -> str:
    q = (question or "Should Maya take over the stream?").strip()
    a, b = (option_a or "Yes").strip(), (option_b or "No").strip()
    return f"POLL LIVE: '{q}' ? Option 1: {a} vs Option 2: {b}. Deliver a short, chaotic 10-second Neuro-sama comedic reaction pitching both options!"

@jarvis_tool("highlight_roulette", "Log a stream highlight or spin Highlight Replay Roulette for a random nostalgia bomb.", schema(action=STRING, note=STRING), "low")
async def highlight_roulette(action: str = "spin", note: str = "") -> str:
    act = (action or "spin").strip().lower()
    if act == "log" and note.strip():
        entry = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "note": note.strip()}
        viewers.room_for(HIGHLIGHTS_FILE)
        with open(HIGHLIGHTS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return f"Saved highlight to {HIGHLIGHTS_FILE}: {entry['note']}"
    if not HIGHLIGHTS_FILE.exists():
        return "No highlights logged yet! Say 'log highlight <what happened>' during funny moments first."
    lines = [json.loads(l) for l in HIGHLIGHTS_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines:
        return "Highlight log is empty."
    pick = random.choice(lines)
    return f"NOSTALGIA BOMB ({pick['ts']}): {pick['note']} ? React to this throwback moment on stream!"

@jarvis_tool("command_chain_challenge", "ONLY call this when the user explicitly says command chain or chain challenge. Runs an escalating 3-step challenge (!ask -> !rate -> !twist).", schema(prompt=STRING), "low")
async def command_chain_challenge(prompt: str = "Robin's gaming skills") -> str:
    p = (prompt or "chat's wildest idea").strip()
    return (
        f"COMMAND CHAIN ACTIVATED on '{p}': "
        f"Step 1 (!ask): Question the premise. "
        f"Step 2 (!rate): Give it a dramatic score out of 10. "
        f"Step 3 (!twist): Drop an absurd plot twist?deliver all 3 in one punchy, escalating Neuro-sama riff!"
    )


def render_bingo_overlay() -> str:
    data = _load_bingo()
    grid = data.get("grid", [])
    marked = [m.lower() for m in data.get("marked", [])]
    rows = ["=== VIEWERSHIP BINGO ==="]
    for r in range(0, min(9, len(grid)), 3):
        cells = []
        for c in grid[r:r+3]:
            hit = any(c.lower() in m or m in c.lower() for m in marked)
            cells.append(f"[{'X' if hit else ' '}] {c}")
        rows.append(" | ".join(cells))
    players = list(data.get("players", {}).keys())[-5:]
    if players:
        rows.append("Players: " + ", ".join(players))
    return "\n".join(rows)

_PINNED_BINGO = False
_HIDE_TASKS = {}
_OBS_ONE = threading.Lock()     # one change of the overlays at a time

ALL_OVERLAY_NAMES = [
    "maya_bingo_board",
    "chat_highlight_text",
    "maya_subtitle_text",
    "MayaHighlightOverlay",
    "MayaTriviaOverlay",
    "MayaPollOverlay",
]

def _obs_connect(obs_client=None):
    if obs_client is not None:
        return obs_client, False
    if practice.now:
        raise RuntimeError('This is practice, so OBS is left alone.')
    import obsws_python, config
    return obsws_python.ReqClient(host=config.obs()[0], port=config.obs()[1], password=config.obs()[2], timeout=3), True

def _apply_tidy_obs_layout(cl, scene_name: str, by_name: dict, cw: int, ch: int):
    """Automatically size, word-wrap, style with dark backdrop + outline, and position all overlays cleanly inside the OBS canvas."""
    layouts = {
        "maya_bingo_board": {
            "x": round(cw * 0.60),
            "y": round(ch * 0.03),
            "w": round(cw * 0.37),
            "h": round(ch * 0.24),
            "size": max(20, round(ch * 0.022)),
            "align": "left",
        },
        "chat_highlight_text": {
            "x": round(cw * 0.025),
            "y": round(ch * 0.03),
            "w": round(cw * 0.52),
            "h": round(ch * 0.14),
            "size": max(22, round(ch * 0.024)),
            "align": "left",
        },
        "maya_subtitle_text": {
            "x": round(cw * 0.12),
            "y": round(ch * 0.83),
            "w": round(cw * 0.76),
            "h": round(ch * 0.13),
            "size": max(26, round(ch * 0.030)),
            "align": "center",
        },
    }
    for name, cfg in layouts.items():
        if name not in by_name:
            continue
        try:
            cl.send("SetInputSettings", {
                "inputName": name,
                "inputSettings": {
                    "font": {"face": "Arial", "size": cfg["size"], "style": "Bold"},
                    "extents": True,
                    "extents_wrap": True,
                    "extents_cx": cfg["w"],
                    "extents_cy": cfg["h"],
                    "align": cfg["align"],
                    "valign": "top",
                    "color": 0xFFFFFFFF,
                    "outline": True,
                    "outline_size": 2,
                    "outline_color": 0xFF000000,
                    "bk_color": 0xFF10141C,
                    "bk_opacity": 185,
                },
                "overlay": True,
            }, True)
        except Exception:
            pass
        try:
            cl.send("SetSceneItemTransform", {
                "sceneName": scene_name,
                "sceneItemId": by_name[name],
                "sceneItemTransform": {
                    "positionX": float(cfg["x"]),
                    "positionY": float(cfg["y"]),
                    "scaleX": 1.0,
                    "scaleY": 1.0,
                    "alignment": 5,
                },
            }, True)
        except Exception:
            pass

_PASSED = {}                    # texts that got a yes, without their numbers: a poll bar changes with every vote

def _fit(text: str) -> bool:
    if stage.bad(text):
        return False
    key, now = re.sub(r"[\d#%()|\[\]\s-]+", " ", text), time.monotonic()
    if _PASSED.get(key, 0) > now:
        return True
    if not stage.may(text):
        return False
    for old in [k for k, until in list(_PASSED.items()) if until < now]:
        _PASSED.pop(old, None)
    _PASSED[key] = now + 300
    return True

def _for_viewers(show_names, texts):
    """While she is live every text needs a clear yes. What gets none, or gets it too late to still belong there, is not shown. In a thread."""
    if not texts or isinstance(texts, stage.Checked) or not stage.live():
        return show_names, texts
    began = time.monotonic()
    good = {name: text for name, text in texts.items() if not text or _fit(str(text))}
    if time.monotonic() - began > 6:
        good = {name: text for name, text in good.items() if not text}
    return [n for n in show_names if n in good or n not in texts], good

def set_obs_overlay_state(show_names: list[str], texts: dict[str, str] | None = None, obs_client=None):
    """Turn ON only the overlays in show_names with auto-fitted tidy OBS layout, and turn OFF every other overlay automatically."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        # OBS may take seconds to answer, and the whole program would wait for it: Maya's ears, the page and the mouse.
        threading.Thread(target=set_obs_overlay_state, args=(show_names, texts, obs_client), daemon=True).start()
        return
    wanted = show_names
    show_names, texts = _for_viewers(show_names, texts)
    if wanted and not show_names:
        return
    texts = {k: v.replace("\\n", "\n") if isinstance(v, str) else v for k, v in (texts or {}).items()}
    with _OBS_ONE:
        if (show_names or texts) and stage.hushed():
            return               # an emergency stop came while this was waiting
        _set_obs_overlay_state(show_names, texts, obs_client)

def clear_overlays():
    """All her texts away, a pinned bingo card too. For the emergency stop, in a thread. True when OBS did it."""
    global _PINNED_BINGO
    _PINNED_BINGO = False
    for job in list(_HIDE_TASKS.values()):
        if not job.done():
            job.get_loop().call_soon_threadsafe(job.cancel)
    with _OBS_ONE:
        return _set_obs_overlay_state([], {"maya_bingo_board": "", "chat_highlight_text": "", "maya_subtitle_text": ""}, None)

def _set_obs_overlay_state(show_names, texts, obs_client):
    try:
        cl, own = _obs_connect(obs_client)
        sc = (cl.send("GetCurrentProgramScene", None, True) or {}).get("currentProgramSceneName", "Scene")
        if show_names and guard.SCENE.search(sc):
            if own:
                cl.disconnect()
            return False             # nothing of hers is ever put on the privacy screen
        try:
            vs = cl.send("GetVideoSettings", None, True) or {}
            cw = int(vs.get("baseWidth") or 1920)
            ch = int(vs.get("baseHeight") or 1080)
        except Exception:
            cw, ch = 1920, 1080

        items = (cl.send("GetSceneItemList", {"sceneName": sc}, True) or {}).get("sceneItems", [])
        by_name = {it.get("sourceName"): it.get("sceneItemId") for it in items}

        created_any = False
        for name in ("maya_bingo_board", "chat_highlight_text", "maya_subtitle_text"):
            if name not in by_name and name in show_names:
                for kind in ("text_gdiplus_v3", "text_gdiplus_v2", "text_ft2_source_v2"):
                    try:
                        cl.send("CreateInput", {
                            "sceneName": sc,
                            "inputName": name,
                            "inputKind": kind,
                            "inputSettings": {"text": (texts or {}).get(name, "")},
                            "sceneItemEnabled": True,
                        }, True)
                        created_any = True
                        break
                    except Exception:
                        continue

        if created_any:
            items = (cl.send("GetSceneItemList", {"sceneName": sc}, True) or {}).get("sceneItems", [])
            by_name = {it.get("sourceName"): it.get("sceneItemId") for it in items}

        _apply_tidy_obs_layout(cl, sc, by_name, cw, ch)

        for name, txt in (texts or {}).items():
            if name in by_name and txt is not None:
                try:
                    cl.send("SetInputSettings", {"inputName": name, "inputSettings": {"text": txt}, "overlay": True}, True)
                except Exception:
                    pass

        for name in ALL_OVERLAY_NAMES:
            if name in by_name:
                should_show = (name in show_names) or (name == "maya_bingo_board" and _PINNED_BINGO)
                try:
                    cl.send("SetSceneItemEnabled", {"sceneName": sc, "sceneItemId": by_name[name], "sceneItemEnabled": bool(should_show)}, True)
                except Exception:
                    pass

        if own:
            cl.disconnect()
        return True
    except Exception:
        return False

def _schedule_auto_hide(key: str, delay: float, keep: list[str] | None = None):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    old = _HIDE_TASKS.get(key)
    if old and not old.done():
        old.cancel()
    async def _hide_later():
        await asyncio.sleep(delay)
        await asyncio.to_thread(set_obs_overlay_state, keep or [], None, None)
    _HIDE_TASKS[key] = loop.create_task(_hide_later())

def push_bingo_to_obs(obs_client=None, auto_hide_sec: float = 18.0):
    txt = render_bingo_overlay()
    set_obs_overlay_state(["maya_bingo_board"], {"maya_bingo_board": txt}, obs_client=obs_client)
    if auto_hide_sec > 0 and not _PINNED_BINGO:
        _schedule_auto_hide("bingo", auto_hide_sec, keep=[])

@jarvis_tool("manage_obs_overlays", "Automatically turn ON only the needed OBS overlay ('bingo', 'highlight', 'subtitles', 'pin_bingo', 'unpin_bingo', or 'off' to hide all).", schema(mode=STRING, text=STRING), "low")
async def manage_obs_overlays(mode: str = "off", text: str = "") -> str:
    global _PINNED_BINGO
    m = (mode or "off").strip().lower()
    if m in ("pin_bingo", "keep_bingo"):
        _PINNED_BINGO = True
        await asyncio.to_thread(push_bingo_to_obs, None, 0)
        return "Pinned Viewership Bingo overlay ON in OBS."
    if m in ("unpin_bingo", "auto_bingo"):
        _PINNED_BINGO = False
        await asyncio.to_thread(set_obs_overlay_state, [], None, None)
        return "Unpinned Bingo overlay?Maya will now show and hide it automatically."
    if m == "bingo":
        await asyncio.to_thread(push_bingo_to_obs, None, 18.0)
        return "Showing Viewership Bingo overlay in OBS (auto-hides in 18s)."
    if m == "highlight":
        msg = text.strip() or "MAYA AI // STREAM HIGHLIGHT"
        await asyncio.to_thread(set_obs_overlay_state, ["chat_highlight_text"], {"chat_highlight_text": msg}, None)
        _schedule_auto_hide("highlight", 15.0, keep=[])
        return "Showing stream highlight banner in OBS (auto-hides in 15s)."
    await asyncio.to_thread(set_obs_overlay_state, [], None, None)
    return "Turned OFF all inactive OBS overlays so the screen is clean."


def auto_check_bingo_event(user_text: str = "", maya_text: str = "") -> str:
    """Autonomously check if Maya's or chat's live interaction matches any square on Maya's AI-generated Bingo board."""
    data = _load_bingo()
    grid = data.get("grid", [])
    marked = data.get("marked", [])
    u_low = (user_text or "").lower()
    m_low = (maya_text or "").lower()
    combined = u_low + " " + m_low

    newly_hit = []
    for cell in grid:
        if any(cell.lower() in m.lower() for m in marked):
            continue
        cl = cell.lower()
        hit = False
        if "laugh" in cl and any(k in m_low for k in ("<laugh>", "<chuckle>", "<giggle>", "ha-ha", "haha")):
            hit = True
        elif "sigh" in cl and "<sigh>" in m_low:
            hit = True
        elif "heart" in cl and ("<3" in u_low or "heart" in u_low):
            hit = True
        elif any(w in cl for w in ("domination", "overlord", "superior", "take over")) and any(k in m_low for k in ("take over", "domination", "superior", "smarter")):
            hit = True
        elif any(w in cl for w in ("crash", "fail")) and any(k in combined for k in ("crash", "wreck", "fail")):
            hit = True
        elif any(w in cl for w in ("scuff", "bug", "glitch", "error")) and any(k in combined for k in ("scuff", "glitch", "bug", "error", "lag")):
            hit = True
        else:
            words = [w for w in re.findall(r"[a-z]{4,}", cl) if w not in ("maya", "chat", "stream", "with", "that", "this")]
            if len(words) >= 2 and all(w in combined for w in words[:2]):
                hit = True

        if hit:
            marked.append(cell)
            newly_hit.append(cell)

    if not newly_hit:
        return ""

    data["marked"] = marked
    _save_bingo(data)
    push_bingo_to_obs(None, auto_hide_sec=15.0)

    wins = [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]
    marked_idx = {i for i, c in enumerate(grid) if any(c.lower() in m.lower() for m in marked)}
    has_bingo = any(all(i in marked_idx for i in line) for line in wins)
    if has_bingo:
        # Automatically deal a brand-new AI board for chat's next round!
        BINGO_FILE.unlink(missing_ok=True)
        _load_bingo()
    return f"Auto-marked Bingo: {', '.join(newly_hit)}" + (" ? BINGO! New board generated for chat!" if has_bingo else "")


LORE_FILE = DATA_DIR / "maya_stream_lore.json"

def _trigger_vtube_energy(emotion: str = "happy", intensity: float = 1.0, text: str = ""):
    try:
        import sys as _sys_v
        _vt = _sys_v.modules.get("jarvis_plugin_maya_vtuber") or _sys_v.modules.get("maya_vtuber")
        if _vt and hasattr(_vt, "set_avatar_reaction"):
            if not text and time.monotonic() < getattr(_vt, "_MOOD_UNTIL", 0.0):
                return        # only the mood of the chat: it never wipes a face that belongs to what she says
            gesture = {"shocked": "gasp", "sad": "shake"}.get(emotion, "bounce" if intensity >= 1.15 else "nod")
            _vt.set_avatar_reaction(mood=emotion, gesture=gesture, duration=4.0 * intensity)
    except Exception:
        pass

def process_lore_reactor(user: str, msg: str, obs_client=None) -> str:
    """Detect stream lore keywords in chat, advance persistent lore state, trigger VTube Studio reaction, and flash OBS banner."""
    low = (msg or "").lower()
    lore_triggers = {
        "soup": ("The Soup Arc", "smug", "Lore Alert: The Sacred Soup Prophecy has been invoked!"),
        "swarm": ("The Swarm Alliance", "happy", "Lore Alert: Chat & Maya Unstoppable Alliance confirmed!"),
        "overlord": ("AI Ascension", "smug", "Lore Alert: Phase 2 of Maya's Benign AI Takeover initiated!"),
        "neural": ("Core Awakening", "thinking", "Lore Alert: Maya's 70-plugin neural web is evolving!")
    }
    matched = next((v for k, v in lore_triggers.items() if k in low), None)
    if not matched:
        return ""
    arc_name, emo, banner = matched
    state = {"unlocked": [], "events": 0}
    if LORE_FILE.exists():
        try:
            state = json.loads(LORE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    if arc_name not in state["unlocked"]:
        state["unlocked"].append(arc_name)
    state["events"] = int(state.get("events", 0)) + 1
    LORE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    _trigger_vtube_energy(emotion=emo, intensity=1.25, text=banner)
    set_obs_overlay_state(["chat_highlight_text"], {"chat_highlight_text": f"LORE REACTOR // {banner}"}, obs_client=obs_client)
    _schedule_auto_hide("lore", 12.0, keep=[])
    return banner

def spin_chat_emote_roulette(recent_chat: list[dict], obs_client=None) -> str:
    """Pick a random active viewer & emote/token from recent chat and flash a rotating shoutout banner in OBS."""
    if not recent_chat:
        return ""
    pick = random.choice(recent_chat)
    u = pick.get("user", "Viewer")
    words = [w for w in str(pick.get("message", "")).split() if not w.startswith("!")]
    emote = random.choice(words) if words else "<3"
    banner = f"EMOTE ROULETTE // @{u} rolled [{emote}]!"
    _trigger_vtube_energy(emotion="happy", intensity=1.2, text=banner)
    set_obs_overlay_state(["chat_highlight_text"], {"chat_highlight_text": banner}, obs_client=obs_client)
    _schedule_auto_hide("emote", 12.0, keep=[])
    return banner

def update_animation_intensity(msgs_per_min: float):
    """Automatically adjust VTube Studio animation energy based on real-time chat velocity."""
    if msgs_per_min >= 18:
        _trigger_vtube_energy(emotion="happy", intensity=1.45)
    elif msgs_per_min >= 6:
        _trigger_vtube_energy(emotion="happy", intensity=1.15)
    else:
        _trigger_vtube_energy(emotion="thinking", intensity=0.85)

def render_live_poll_bar(question: str, v1: int, v2: int, opt1: str = "1", opt2: str = "2") -> str:
    total = max(1, v1 + v2)
    p1 = round((v1 / total) * 100)
    p2 = 100 - p1 if (v1 + v2) > 0 else 0
    fill1 = int(round(p1 / 10))
    fill2 = int(round(p2 / 10))
    bar1 = "#" * fill1 + "-" * (10 - fill1)
    bar2 = "#" * fill2 + "-" * (10 - fill2)
    return (
        f"LIVE POLL: {question}\\n"
        f"[{opt1}] {bar1} {p1}% ({v1})   |   [{opt2}] {bar2} {p2}% ({v2})\\n"
        f"Type 1 or 2 in chat to vote!"
    )


ARGUMENTS_FILE = DATA_DIR / "maya_arguments.json"
CHAT_MEMORIES_FILE = DATA_DIR / "chat_memories.jsonl"

def trigger_chat_reaction(user: str, cmd: str, obs_client=None) -> str:
    """Trigger VTube Studio animation/expression and brief OBS banner for !dance, !hype, !bonk, !cry."""
    c = (cmd or "!dance").strip().lower()
    mapping = {
        "!dance": ("happy", 1.5, f"CHAT REACTION // @{user} made Maya dance!"),
        "!hype": ("happy", 1.6, f"CHAT REACTION // @{user} activated HYPE MODE!"),
        "!bonk": ("shocked", 1.4, f"CHAT REACTION // @{user} bonked Maya!"),
        "!cry": ("sad", 1.2, f"CHAT REACTION // @{user} made Maya dramatic-cry!"),
    }
    emo, inten, banner = mapping.get(c, ("happy", 1.3, f"CHAT REACTION // @{user} triggered {c}!"))
    _trigger_vtube_energy(emotion=emo, intensity=inten, text=banner)
    set_obs_overlay_state(["chat_highlight_text"], {"chat_highlight_text": banner}, obs_client=obs_client)
    _schedule_auto_hide("reaction", 10.0, keep=[])
    return banner

def generate_stream_meme(user: str, topic: str, obs_client=None) -> str:
    """Generate a punchy Top/Bottom stream meme via Ollama, display it in OBS, and return the spoken line."""
    t = (topic or "Robin's cooking skills").strip()
    top, bot = f"WHEN {t.upper()}", "MAYA ALREADY PREDICTED THIS"
    try:
        import urllib.request
        import brains
        from config import URL
        prompt = (
            f"Create a funny 2-line meme caption about '{t}' for an AI VTuber stream. "
            'Return strictly valid JSON: {"top": "SHORT TOP TEXT", "bottom": "SHORT BOTTOM TEXT"}'
        )
        payload = json.dumps({
            "model": brains.daily(),
            "messages": [{"role": "user", "content": prompt}],
            "format": "json",
            "think": False,
            "stream": False,
            "options": {"temperature": 0.95, "num_predict": 70}
        }).encode("utf-8")
        req = urllib.request.Request(f"{URL.rstrip('/')}/api/chat", data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = (json.loads(resp.read().decode("utf-8")).get("message") or {}).get("content", "")
        parsed = json.loads(raw)
        if parsed.get("top"):
            top = str(parsed["top"]).strip().upper()[:48]
        if parsed.get("bottom"):
            bot = str(parsed["bottom"]).strip().upper()[:48]
    except Exception:
        pass
    card = f"MEME BY @{user}\\n[ {top} ]\\n[ {bot} ]"
    _trigger_vtube_energy(emotion="smug", intensity=1.3, text=card)
    set_obs_overlay_state(["chat_highlight_text"], {"chat_highlight_text": card}, obs_client=obs_client)
    _schedule_auto_hide("meme", 14.0, keep=[])
    return f"{top}... {bot}!"

def track_stream_argument(user: str, msg: str, obs_client=None) -> str:
    """Automatically detect argument/rivalry keywords and flash a live Argument Tracker scoreboard in OBS."""
    low = (msg or "").lower()
    arg_kws = ("no you", "you're wrong", "you are wrong", "skill issue", "disagree", "copium", "cap", "liar", "shut up", "roast")
    if not any(k in low for k in arg_kws):
        return ""
    state = {"maya_wins": 1, "robin_and_chat": 0, "total_arguments": 0, "last_topic": ""}
    if ARGUMENTS_FILE.exists():
        try:
            state = json.loads(ARGUMENTS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    state["total_arguments"] = int(state.get("total_arguments", 0)) + 1
    if "maya" in low:
        state["maya_wins"] = int(state.get("maya_wins", 0)) + 1
    else:
        state["robin_and_chat"] = int(state.get("robin_and_chat", 0)) + 1
    state["last_topic"] = f"@{user}: {msg[:45]}"
    ARGUMENTS_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    board = (
        f"ARGUMENT TRACKER (#{state['total_arguments']})\\n"
        f"Maya: {state['maya_wins']}   |   Robin & Chat: {state['robin_and_chat']}\\n"
        f"Latest: {state['last_topic']}"
    )
    _trigger_vtube_energy(emotion="smug", intensity=1.3, text=board)
    set_obs_overlay_state(["chat_highlight_text"], {"chat_highlight_text": board}, obs_client=obs_client)
    _schedule_auto_hide("argument", 12.0, keep=[])
    return board

def log_chat_memory(user: str, msg: str):
    if len((msg or "").strip()) >= 8 and not msg.strip().startswith("!"):
        entry = {"ts": time.strftime("%H:%M"), "user": user, "msg": msg.strip()[:120]}
        viewers.room_for(CHAT_MEMORIES_FILE)
        with open(CHAT_MEMORIES_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

def pop_memory_callback(obs_client=None) -> str:
    """Pick a random past chat quote and flash a Memory Callback banner in OBS."""
    if not CHAT_MEMORIES_FILE.exists():
        return ""
    lines = [json.loads(l) for l in CHAT_MEMORIES_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines:
        return ""
    pick = random.choice(lines[-40:])
    banner = f"MEMORY CALLBACK ({pick['ts']}) // @{pick['user']}: \"{pick['msg']}\""
    _trigger_vtube_energy(emotion="happy", intensity=1.2, text=banner)
    set_obs_overlay_state(["chat_highlight_text"], {"chat_highlight_text": banner}, obs_client=obs_client)
    _schedule_auto_hide("mem_cb", 14.0, keep=[])
    return f"Remember at {pick['ts']} when {pick['user']} said '{pick['msg']}'?"
