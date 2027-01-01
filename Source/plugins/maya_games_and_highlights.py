import asyncio, json, random, re, sys, time, urllib.request
from pathlib import Path
import practice
import stage
import obs_text
import places
from config import MODEL, URL
from registry import jarvis_tool, schema, STRING

JARVIS_DIR = places.STATE
SCORES_FILE = JARVIS_DIR / "trivia_scores.json"
HIGHLIGHT_FILE = JARVIS_DIR / "chat_highlight.txt"
TRIVIA_FILE = JARVIS_DIR / "live_trivia.txt"

MOST_SCORES = 5000
_GAME_TASK = None     # the clock of the round, see emergency.py
_ACTIVE_GAME = None  # {"question": str, "answer": str, "aliases": list[str], "end_time": float, "started_by": str}
_LAST_CHAT_EXCHANGE = ("", "", "")

_PY = Path(__file__).resolve().parent.parent / "python"

def _read_json(name):
    try:
        return json.loads((_PY / name).read_text(encoding="utf-8"))
    except Exception:
        return {}

def _aliases(answer: str) -> list[str]:
    low = re.sub(r"\s+", " ", (answer or "").strip().lower())
    out = [low] if low else []
    bare = re.sub(r"^(?:a|an|the)\s+", "", low)
    if bare and bare not in out:
        out.append(bare)
    plain = low.replace("-", " ")
    if plain and plain not in out:
        out.append(plain)
    return out

def _trivia_rows() -> list[dict]:
    too = set(_read_json("too-easy.json") or [])
    rows = []
    for name in ("trivia.json", "trivia2.json"):
        for q in (_read_json(name).get("questions") or []):
            if q.get("id") in too:
                continue
            question, correct = (q.get("question") or "").strip(), (q.get("correct") or "").strip()
            if question and correct and len(question) < 140:
                rows.append({"q": question, "a": correct.lower(), "aliases": _aliases(correct), "id": q.get("id", ""), "kind": "trivia"})
    return rows

def _riddle_rows() -> list[dict]:
    rows = []
    for r in (_read_json("riddles.json").get("riddles") or []):
        hints = [str(h).strip() for h in (r.get("hints") or []) if str(h).strip()]
        answer = (r.get("answer") or "").strip()
        if not hints or not answer:
            continue
        question = "Riddle: " + hints[0]
        if len(question) < 140:
            rows.append({"q": question, "a": answer.lower(), "aliases": _aliases(answer), "id": r.get("id", ""), "kind": "riddle", "hints": hints})
    return rows

def _fit(rows):
    """Nothing that points to where the streamer lives, not even as a quiz answer."""
    return [r for r in rows if not stage.hints(' '.join([r["q"], r["a"], *r["aliases"], *r.get("hints", [])]))]

TRIVIA_ONLY = _fit(_trivia_rows())
RIDDLE_BANK = _fit(_riddle_rows())
TRIVIA_BANK = TRIVIA_ONLY + RIDDLE_BANK

def _aloud(text: str):
    """The answer of a command that was spoken already, so agent.py only shows it."""
    vt = _vt()
    return vt.Aloud(text) if vt else text

def _vt():
    return sys.modules.get("jarvis_plugin_maya_vtuber") or sys.modules.get("maya_vtuber")

def _load_scores() -> dict:
    if not SCORES_FILE.exists():
        return {}
    try:
        return json.loads(SCORES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _save_scores(db: dict):
    if practice.now:
        return
    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    if len(db) > MOST_SCORES:         # the whole list goes into a file with the date, and the best half plays on
        SCORES_FILE.with_name(f"trivia_scores-{time.strftime('%Y-%m-%d_%H-%M-%S')}.json").write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")
        db = dict(sorted(db.items(), key=lambda r: -int(r[1]))[:MOST_SCORES // 2])
    SCORES_FILE.write_text(json.dumps(db, indent=2, ensure_ascii=False), encoding="utf-8")

CROSS_LORE_FILE = JARVIS_DIR / "cross_session_lore.json"

def _load_lore_arcs() -> list[dict]:
    if not CROSS_LORE_FILE.exists():
        return []
    try:
        raw = json.loads(CROSS_LORE_FILE.read_text(encoding="utf-8"))
        arcs = []
        for item in raw:
            if isinstance(item, dict) and "summary" in item:
                arcs.append(item)
            elif isinstance(item, str):
                arcs.append({
                    "date": time.strftime("%Y-%m-%d"),
                    "viewer": "Chat",
                    "topic": "stream lore",
                    "summary": item,
                    "mood": "smug",
                    "gesture": "zoom_in",
                    "callbacks": 0
                })
        return arcs
    except Exception:
        return []

def _save_lore_arcs(arcs: list[dict]):
    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    CROSS_LORE_FILE.write_text(json.dumps(arcs[-35:], indent=2, ensure_ascii=False), encoding="utf-8")

def _save_cross_lore(viewer: str, msg: str, reply: str, mood: str = "smug"):
    if not viewer or not msg or len(msg.strip()) < 6:
        return
    arcs = _load_lore_arcs()
    gest_map = {"laughing": "bounce", "shocked": "gasp", "smug": "zoom_in", "angry": "shake", "blush": "tilt"}
    words = [w.lower() for w in re.findall(r"[a-zA-Z0-9_]{4,}", msg) if w.lower() not in {"maya", "robin", "chat", "what", "that", "this", "with", "your", "have", "just", "like"}]
    topic = words[0] if words else "stream chaos"
    arcs.append({
        "date": time.strftime("%Y-%m-%d"),
        "viewer": viewer,
        "topic": topic,
        "summary": f"On {time.strftime('%b %d')}, {viewer} said '{msg[:85]}' and Maya fired back '{reply[:85]}'",
        "mood": mood if mood in gest_map else "smug",
        "gesture": gest_map.get(mood, "zoom_in"),
        "callbacks": 0
    })
    _save_lore_arcs(arcs)

def get_relevant_lore_callback(viewer: str = "", current_msg: str = "") -> tuple[str, str, str]:
    arcs = _load_lore_arcs()
    if not arcs:
        return "", "", ""

    u_low = (viewer or "").strip().lower()
    m_low = (current_msg or "").strip().lower()
    scored = []
    for idx, arc in enumerate(arcs):
        score = 0
        if u_low and arc.get("viewer", "").lower() == u_low:
            score += 40
        topic = arc.get("topic", "").lower()
        if topic and topic in m_low:
            score += 35
        score -= int(arc.get("callbacks", 0)) * 10
        score += random.randint(0, 15)
        scored.append((score, idx, arc))

    scored.sort(key=lambda x: x[0], reverse=True)
    _, best_idx, chosen = scored[0]
    arcs[best_idx]["callbacks"] = int(chosen.get("callbacks", 0)) + 1
    _save_lore_arcs(arcs)

    instruction = (
        f"DYNAMIC LORE CALLBACK (weave this past stream canon naturally into your reply if it fits): "
        f"{chosen['summary']}.\n"
    )
    return instruction, chosen.get("mood", "smug"), chosen.get("gesture", "zoom_in")

@jarvis_tool("add_canon_lore", "Save an ongoing stream storyline or inside joke into Maya's permanent cross-session lore arcs.", schema(story=STRING, viewer=STRING), "low")
def add_canon_lore(story: str, viewer: str = "Chat") -> str:
    s = (story or "").strip()
    if not s:
        return "Tell me the storyline or inside joke to add to Maya's lore!"
    arcs = _load_lore_arcs()
    arcs.append({
        "date": time.strftime("%Y-%m-%d"),
        "viewer": (viewer or "Chat").strip(),
        "topic": "canon",
        "summary": s,
        "mood": "smug",
        "gesture": "zoom_in",
        "callbacks": 0
    })
    _save_lore_arcs(arcs)
    return f"Locked into Maya's canon stream lore: '{s}'"

@jarvis_tool("recap_stream_lore", "Have Maya dramatically recap a favorite past stream moment or inside joke with animated reactions.", schema(), "low")
async def recap_stream_lore() -> str:
    if stage.hushed():
        return SILENT
    arcs = _load_lore_arcs()
    vt = _vt()
    if not arcs:
        msg = "We haven't built up any deep lore archives yet chat, so start saying unhinged things right now!"
        if vt:
            vt.set_avatar_reaction(text=msg, mood="smug", gesture="zoom_in", duration=6.0)
            await asyncio.to_thread(vt._speak_kokoro, msg)
        return _aloud(msg)
    chosen = random.choice(arcs)
    msg = f"Stream lore throwback! Remember {chosen['summary']}? Truly peak cinema, chat."
    if vt:
        vt.set_avatar_reaction(text=msg, mood=chosen.get("mood", "laughing"), gesture=chosen.get("gesture", "bounce"), duration=6.5)
        await asyncio.to_thread(vt._speak_kokoro, msg)
    return _aloud(msg)

def record_last_exchange(viewer: str, msg: str, reply: str, mood: str = ""):
    global _LAST_CHAT_EXCHANGE
    _LAST_CHAT_EXCHANGE = (viewer, msg, reply)
    if practice.now:                 # nothing is kept, and OBS is not touched
        return
    if mood in ("laughing", "shocked", "smug") or "?" in msg:
        _save_cross_lore(viewer, msg, reply, mood=mood)
    if mood in ("laughing", "shocked", "smug"):
        try:
            import threading
            def _bg_pop():
                lp = asyncio.new_event_loop()
                lp.run_until_complete(show_chat_highlight())
                lp.close()
            threading.Thread(target=_bg_pop, daemon=True).start()
        except Exception:
            pass

def _write_trivia_overlay():
    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    if not _ACTIVE_GAME:
        TRIVIA_FILE.write_text("", encoding="utf-8")
        return
    rem = max(0, int(_ACTIVE_GAME["end_time"] - time.monotonic()))
    title = "RIDDLE" if _ACTIVE_GAME.get("kind") == "riddle" else "TRIVIA"
    hints = _ACTIVE_GAME.get("hints") or []
    body = "\n".join(hints) if hints else _ACTIVE_GAME["question"]
    TRIVIA_FILE.write_text(f"{title} ({rem}s):\n{body}\nType your guess in chat!", encoding="utf-8")

async def _obs_toggle_text_source(source_name: str, file_path: Path, visible: bool, pos_x: float = 40.0, pos_y: float = 220.0):
    if practice.now or visible and stage.hushed():
        return
    await asyncio.to_thread(obs_text.toggle, source_name, file_path, visible, pos_x, pos_y)

SILENT = "I am silent after the stop, so I start nothing. Talk to me first."
@jarvis_tool("show_chat_highlight", "Display the last funny Twitch viewer message and Maya's reply on OBS (MayaHighlightOverlay) for 12 seconds.", schema(custom_text=STRING), "low")
async def show_chat_highlight(custom_text: str = "") -> str:
    if stage.hushed():
        return SILENT
    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    v, m, r = _LAST_CHAT_EXCHANGE
    if custom_text and custom_text.strip():
        banner = f"CHAT HIGHLIGHT:\n{custom_text.strip()}"
    elif v and m:
        banner = f"FEATURED CHATTER [{v}]: \"{m}\"\nMAYA: \"{r}\""
    else:
        df = JARVIS_DIR / "maya_training_data.jsonl"
        if df.exists():
            lines = [ln for ln in df.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                last = json.loads(lines[-1]).get("messages", [])
                if len(last) >= 3:
                    banner = f"FEATURED CHATTER: {last[1]['content']}\nMAYA: {last[2]['content']}"
                else:
                    return "No recent chat exchange to highlight yet!"
            else:
                return "No recent chat exchange to highlight yet!"
        else:
            return "No recent chat exchange to highlight yet!"

    if not await stage.fit(banner):
        return "That is not fit for viewers, or I could not check it, so I did not show it."
    if stage.hushed():
        return SILENT
    HIGHLIGHT_FILE.write_text(banner, encoding="utf-8")
    await _obs_toggle_text_source("MayaHighlightOverlay", HIGHLIGHT_FILE, True, pos_x=40.0, pos_y=860.0)

    async def _auto_hide():
        await asyncio.sleep(12.0)
        HIGHLIGHT_FILE.write_text("", encoding="utf-8")
        await _obs_toggle_text_source("MayaHighlightOverlay", HIGHLIGHT_FILE, False)

    asyncio.create_task(_auto_hide())
    return f"Popped up OBS Chat Highlight for 12s:\n{banner}"

async def _trivia_timeout_watcher():
    global _ACTIVE_GAME
    try:
        while _ACTIVE_GAME and time.monotonic() < _ACTIVE_GAME["end_time"]:
            _write_trivia_overlay()
            await asyncio.sleep(1.0)
        if _ACTIVE_GAME:
            ans = _ACTIVE_GAME["answer"]
            _ACTIVE_GAME = None
            _write_trivia_overlay()
            await _obs_toggle_text_source("MayaTriviaOverlay", TRIVIA_FILE, False)
            vt = _vt()
            msg = f"Time is up chat! Nobody got it. The answer was {ans}. Honestly, my neural network is disappointed in all of you."
            if vt:
                vt.set_avatar_reaction(text=msg, mood="smug", gesture="zoom_in", duration=6.0)
                await asyncio.to_thread(vt._speak_kokoro, msg)
    except asyncio.CancelledError:
        pass

@jarvis_tool("start_trivia_game", "Start a 30-second interactive trivia or riddle mini-game (!guessme) with OBS overlay.", schema(started_by=STRING, kind=STRING), "low")
async def start_trivia_game(started_by: str = "Robin", kind: str = "trivia") -> str:
    global _ACTIVE_GAME, _GAME_TASK
    if stage.hushed():
        return SILENT
    if (started_by or "Robin") != "Robin":
        return "Only the streamer can start a game."
    if _ACTIVE_GAME:
        return f"A trivia round is already active: {_ACTIVE_GAME['question']}"

    vt = _vt()
    if vt:
        alone = not stage.showing()
        if why := vt.read_chat_for_game():
            return why
        if alone:
            await asyncio.sleep(1.0)
    if stage.hushed():
        return SILENT

    bank = RIDDLE_BANK if (kind or "").strip().lower() == "riddle" else TRIVIA_ONLY
    if not bank:
        return "I have no questions for that game."
    item = random.choice(bank)
    _ACTIVE_GAME = {
        "question": item["q"],
        "answer": item["a"],
        "aliases": [a.lower() for a in item["aliases"]],
        "end_time": time.monotonic() + 30.0,
        "started_by": "Robin",
        "kind": item.get("kind", "trivia"),
        "hints": list(item.get("hints") or [])
    }
    _write_trivia_overlay()
    await _obs_toggle_text_source("MayaTriviaOverlay", TRIVIA_FILE, True, pos_x=40.0, pos_y=220.0)
    _GAME_TASK = asyncio.create_task(_trivia_timeout_watcher())

    announce = f"Mini game time! {item['q']} Type your answer in chat right now, you have 30 seconds!"
    if vt:
        vt.set_avatar_reaction(text=announce, mood="happy", gesture="bounce", duration=6.5)
        await asyncio.to_thread(vt._speak_kokoro, announce)
    return _aloud(f"Started !guessme Trivia (30s): {item['q']}")

@jarvis_tool("stop_trivia_game", "Cancel the active trivia round immediately and hide the OBS trivia overlay.", schema(), "low")
async def stop_trivia_game() -> str:
    global _ACTIVE_GAME
    if not _ACTIVE_GAME:
        await _obs_toggle_text_source("MayaTriviaOverlay", TRIVIA_FILE, False)
        return "No active trivia game right now."
    ans = _ACTIVE_GAME["answer"]
    _ACTIVE_GAME = None
    _write_trivia_overlay()
    await _obs_toggle_text_source("MayaTriviaOverlay", TRIVIA_FILE, False)
    return f"Stopped trivia round (the answer was '{ans}') and hid OBS overlay."

def handle_incoming_game_chat(sender: str, txt: str, owner: bool = False) -> bool:
    """owner: the badge of the streamer. Only the streamer starts a round from the chat. Everybody may guess."""
    global _ACTIVE_GAME
    low = (txt or "").strip().lower()
    if low.startswith("!lore") and owner:          # from viewers it goes the way of chat_commands.py, with its waiting time
        asyncio.create_task(recap_stream_lore())
        return True
    if low.startswith("!guessme") or low.startswith("!riddle"):
        if not _ACTIVE_GAME and owner:
            asyncio.create_task(start_trivia_game(started_by="Robin", kind="riddle" if low.startswith("!riddle") else "trivia"))
        return True

    if not _ACTIVE_GAME:
        return False

    guess = re.sub(r"^!guess\s*", "", low).strip(" .!?\"'")
    if any(alias == guess or (len(alias) >= 4 and alias in guess) for alias in _ACTIVE_GAME["aliases"]):
        ans = _ACTIVE_GAME["answer"]
        _ACTIVE_GAME = None
        _write_trivia_overlay()
        scores = _load_scores()
        ukey = sender.lower()
        scores[ukey] = int(scores.get(ukey, 0)) + 1
        _save_scores(scores)
        pts = scores[ukey]

        winner = stage.name(sender)
        async def _celebrate():
            if stage.hushed():
                return
            await _obs_toggle_text_source("MayaTriviaOverlay", TRIVIA_FILE, False)
            vt = _vt()
            win_msg = f"Ding ding ding! {winner} nailed it with {ans}! That puts {winner} at {pts} trivia points. Take notes, Robin!"
            if vt:
                vt.set_avatar_reaction(text=win_msg, mood="laughing", gesture="bounce", duration=6.5)
                await asyncio.to_thread(vt._speak_kokoro, win_msg)

        asyncio.create_task(_celebrate())
        return True
    return False

# A whole sentence that asks for it, not only a sentence with the words in it
_GAME = r"(?:trivia|riddles?|mini ?games?|guessing game)(?: game| round| quiz)*"
GAME_ON = re.compile(rf"(?:start|play|begin|run|host|do) (?:(?:a|an|another|some|the|new|one more|twitch|chat) )*{_GAME}(?: with (?:the )?chat)?|!?guess ?me")
GAME_OFF = re.compile(rf"(?:stop|end|cancel|close|quit) (?:the |this )?{_GAME}")
RIDDLE_ON = re.compile(r"(?:start|play|begin|run|host|do) (?:(?:a|an|another|some|the|new|one more) )*riddles?(?: game| round)?|!?riddle")
BINGO_ON = re.compile(r"(?:start|play|begin|run|host|do) (?:(?:a|an|another|some|the|new) )?(?:viewership )?bingo(?: game| card)?")

def parse(text: str):
    c = (text or "").strip().lower()
    want = stage.command(c)
    if GAME_OFF.fullmatch(want):
        return "stop_trivia_game", {}
    if RIDDLE_ON.fullmatch(want):
        return "start_trivia_game", {"started_by": "Robin", "kind": "riddle"}
    if BINGO_ON.fullmatch(want):
        return "start_bingo", {}
    if GAME_ON.fullmatch(want):
        return "start_trivia_game", {"started_by": "Robin", "kind": "trivia"}
    if any(k in want for k in ("recap lore", "stream lore recap", "tell lore", "lore throwback")):
        return "recap_stream_lore", {}
    m_canon = re.match(r"^(?:maya[,\s]+)?(?:add\s+lore|canon\s+lore|new\s+lore)[:\s]+(.+)$", c)
    if m_canon:
        return "add_canon_lore", {"story": m_canon.group(1).strip(), "viewer": "Robin"}
    if any(k in want for k in ("highlight chat", "highlight last", "show highlight", "feature chat", "chat echo")):
        return "show_chat_highlight", {}
    return None

@jarvis_tool("start_bingo", "Start a new bingo card for chat. Only the streamer starts it.", schema(), "low")
async def start_bingo() -> str:
    if stage.hushed():
        return SILENT
    suite = sys.modules.get("jarvis_plugin_stream_suite") or sys.modules.get("stream_suite")
    if not suite:
        return "Bingo is not ready."
    return await suite.viewership_bingo("reset", "")
