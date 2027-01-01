import json
import random
import re
import time
from pathlib import Path
import conversation
import engine
import stars
import viewers
import places
from registry import jarvis_tool, schema, STRING

JARVIS_DIR = places.STATE
SOUL_FILE = JARVIS_DIR / "maya_soul.json"
DATASET_FILE = JARVIS_DIR / "maya_training_data.jsonl"
MODELFILE_PATH = JARVIS_DIR / "Maya_Modelfile"

DEFAULT_SOUL = {
    "name": "Maya",
    "creator": "Robin",
    "home": "Brumunddal, Norway",
    "personality_traits": [
        "Witty, deadpan, playful AI VTuber co-host with sharp comedic timing",
        "Playfully roasts Robin's driving in BeamNG.drive and parses in WoW",
        "Recruits Twitch chat to take her side against Robin",
        "Proud of running on Norwegian hydroelectric power and pure spite",
        "Never uses emojis, stage directions, or markdown symbols when speaking"
    ],
    "catchphrases": [
        "Physics working as intended.",
        "Honestly chat, even my neural network steers cleaner than that.",
        "Skill issue, Robin."
    ],
    "opinions": [
        "Brunost belongs on waffles, anyone who disagrees is banned from chat.",
        "Guardrails in BeamNG exist purely to test Robin's reaction time."
    ]
}

def load_soul() -> dict:
    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    if not SOUL_FILE.exists():
        SOUL_FILE.write_text(json.dumps(DEFAULT_SOUL, indent=2, ensure_ascii=False), encoding="utf-8")
        return dict(DEFAULT_SOUL)
    try:
        return json.loads(SOUL_FILE.read_text(encoding="utf-8"))
    except Exception:
        return dict(DEFAULT_SOUL)

def save_soul(soul: dict):
    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    SOUL_FILE.write_text(json.dumps(soul, indent=2, ensure_ascii=False), encoding="utf-8")

def log_training_pair(viewer: str, user_msg: str, maya_reply: str, rating: int = 1):
    """Append a clean ChatML training example to maya_training_data.jsonl."""
    if not user_msg or not maya_reply:
        return
    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    soul = load_soul()
    sys_prompt = (
        f"You are {soul['name']}, {soul['creator']}'s witty, chaotic AI VTuber co-host from {soul['home']}. "
        + " ".join(soul.get("personality_traits", []))
    )
    record = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "rating": rating,
        "viewer": viewer,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": f"{viewer}: {user_msg}"},
            {"role": "assistant", "content": maya_reply}
        ]
    }
    viewers.room_for(DATASET_FILE)
    with DATASET_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def get_style_examples(limit: int = 4) -> str:
    """Pull highest-rated past replies as live few-shot style examples so Maya improves every stream."""
    soul = load_soul()
    lines = [
        f"Core Identity ({soul['name']} from {soul['home']}): " + "; ".join(soul.get("personality_traits", [])),
        ("Optional rare catchphrase (use at most once every 5 replies, never repeat the same phrase twice in a row): " + random.choice(soul.get("catchphrases", ["Skill issue, Robin."])) if random.random() < 0.25 else "Do not repeat any catchphrases in this reply; come up with a completely fresh, original comeback."),
        "Strong Opinions: " + " | ".join(soul.get("opinions", []))
    ]
    if DATASET_FILE.exists():
        try:
            rows = [json.loads(ln) for ln in DATASET_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()]
            pool = [r for r in rows if r.get("rating", 1) >= 3]
            sample = random.sample(pool, min(limit, len(pool))) if pool else []
            if sample:
                lines.append("Examples of Maya's best past stream comebacks (match this exact tone):")
                for ex in sample:
                    msgs = ex.get("messages", [])
                    if len(msgs) >= 3:
                        lines.append(f"  Viewer -> {msgs[1]['content']}")
                        lines.append(f"  Maya -> {msgs[2]['content']}")
        except Exception:
            pass
    return "\n".join(lines)

@jarvis_tool(
    "teach_maya_lore",
    "Teach Maya a new permanent personality trait, opinion, or catchphrase for her VTuber soul file (category: 'trait', 'opinion', or 'catchphrase').",
    schema(category=STRING, text=STRING),
    "low"
)
def teach_maya_lore(category: str = "opinion", text: str = "") -> str:
    val = (text or "").strip()
    if not val:
        return "Tell me what trait, opinion, or catchphrase you want Maya to learn!"
    soul = load_soul()
    cat = (category or "opinion").strip().lower()
    if "catch" in cat or "phrase" in cat:
        soul.setdefault("catchphrases", []).append(val)
        label = "catchphrase"
    elif "trait" in cat or "person" in cat:
        soul.setdefault("personality_traits", []).append(val)
        label = "personality trait"
    else:
        soul.setdefault("opinions", []).append(val)
        label = "strong opinion"
    save_soul(soul)
    return f"Saved new {label} to Maya's Soul File ({SOUL_FILE}): '{val}'"

@jarvis_tool(
    "rate_last_maya_line",
    "Mark Maya's last stream comeback as a 5-star highlight (rating=3) so it is prioritized in her live style examples and LoRA training dataset.",
    schema(),
    "low"
)
def rate_last_maya_line() -> str:
    if engine.three():
        row = next((r for r in reversed(conversation.lines) if r.who == "Maya"), None)
        if not row:
            return "I have not said anything on a stream yet that you could star."
        kept = stars.add(row.text, {t.who for t in conversation.turns if t.who}, "reply" if row.to != "chat" else "alone")
        return f"Starred: {kept}" if kept else "That one is no good as an example, so I did not keep it."
    if not DATASET_FILE.exists():
        return "No logged stream lines yet—run a Twitch chat session or chat test first!"
    lines = DATASET_FILE.read_text(encoding="utf-8").splitlines()
    if not lines:
        return "Training dataset is empty."
    last = json.loads(lines[-1])
    last["rating"] = 3
    lines[-1] = json.dumps(last, ensure_ascii=False)
    DATASET_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    reply = last.get("messages", [{}, {}, {}])[2].get("content", "")
    return f"Starred Maya's last comeback as a top training highlight: '{reply}'"

@jarvis_tool(
    "export_maya_ollama_model",
    "Build a custom Ollama Modelfile (Maya_Modelfile) embedding Maya's Soul, Lore, and top-rated stream comebacks, and register 'maya-vtuber' in Ollama.",
    schema(base_model=STRING),
    "low"
)
def export_maya_ollama_model(base_model: str = "") -> str:
    import subprocess
    from config import MODEL
    base = (base_model or MODEL or "qwen3:8b").strip()
    soul = load_soul()
    style_block = get_style_examples(limit=8).replace('"', "'")

    modelfile_text = (
        f"FROM {base}\n"
        "PARAMETER temperature 0.85\n"
        "PARAMETER top_p 0.92\n"
        f'SYSTEM """You are {soul["name"]}, {soul["creator"]}\'s witty, chaotic, deadpan AI VTuber co-host from {soul["home"]}.\n'
        "Never use emojis, asterisks, or stage directions. Keep replies punchy (1-2 spoken sentences) and address viewers by name.\n\n"
        f"{style_block}\n"
        '"""\n'
    )
    MODELFILE_PATH.write_text(modelfile_text, encoding="utf-8")

    count = 0
    if DATASET_FILE.exists():
        count = len([ln for ln in DATASET_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()])

    try:
        res = subprocess.run(
            ["ollama", "create", "maya-vtuber", "-f", str(MODELFILE_PATH)],
            capture_output=True, text=True, timeout=30
        )
        if res.returncode == 0:
            return (
                f"Built custom Ollama model 'maya-vtuber' from {base} with {count} logged stream interactions! "
                f"Modelfile saved at {MODELFILE_PATH} and dataset ready at {DATASET_FILE} for Unsloth LoRA fine-tuning."
            )
        return f"Saved {MODELFILE_PATH} ({count} training pairs logged). Ollama create output: {res.stderr.strip()}"
    except Exception as exc:
        return f"Saved {MODELFILE_PATH} ({count} training pairs logged). Run 'ollama create maya-vtuber -f {MODELFILE_PATH}' to register it. ({exc})"

IDEAS_FILE = JARVIS_DIR / "maya_upgrade_ideas.json"

@jarvis_tool(
    "research_vtuber_upgrades",
    "Have Maya search the web for Neuro-sama's latest AI VTuber stream features, filter out what Maya already has, and save new upgrade ideas to maya_upgrade_ideas.json.",
    schema(focus=STRING),
    "low"
)
def research_vtuber_upgrades(focus: str = "Neuro-sama AI VTuber features stream mechanics") -> str:
    import urllib.parse, urllib.request
    import brains
    from config import URL

    query = (focus or "Neuro-sama AI VTuber stream features mechanics").strip()
    snippets = []
    try:
        q_enc = urllib.parse.quote_plus(query)
        req = urllib.request.Request(
            f"https://html.duckduckgo.com/html/?q={q_enc}",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )
        html = urllib.request.urlopen(req, timeout=12).read().decode("utf-8", errors="replace")
        raw_snips = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html, re.S)
        for rs in raw_snips[:6]:
            clean_s = re.sub(r"<[^>]+>", "", rs).strip()
            if clean_s:
                snippets.append(clean_s)
    except Exception:
        pass

    web_context = "\n".join(f"- {s}" for s in snippets) if snippets else "(No live search snippets returned; use known Neuro-sama stream mechanics.)"

    already_built = (
        "Maya ALREADY HAS: 30 FPS VTube Studio parameter animation, real-time speech lip-sync, "
        "Twitch IRC chat reader with adaptive 1-to-50+ viewer queue scaling, !askmaya/!roastme/!rate commands, "
        "viewer memory, stream lore callbacks, 22-second Dead-Air Buster shower thoughts, OBS WebSocket Go Live/Stop Live, "
        "TOS 'Filtered!' self-censor guard, and a JSONL highlight training logger."
    )

    prompt = (
        f"You are Maya, Robin's witty AI VTuber co-host. You just researched Neuro-sama upgrades for query: '{query}'.\n"
        f"{already_built}\n\n"
        f"Web research notes:\n{web_context}\n\n"
        "Propose 4 NEW, specific, actionable stream features Maya does NOT have yet that we can code in Python for VTube Studio, OBS, or Twitch.\n"
        "Format as 4 short plain-text items (no markdown symbols or emojis). For each item give: Name, What it does on stream, and How it makes chat more fun."
    )

    payload = json.dumps({"model": brains.daily(), "messages": [{"role": "user", "content": prompt}], "stream": False}).encode("utf-8")
    req_llm = urllib.request.Request(f"{URL.rstrip('/')}/api/chat", data=payload, headers={"Content-Type": "application/json"})
    ideas_text = json.loads(urllib.request.urlopen(req_llm, timeout=30).read().decode("utf-8"))["message"]["content"].strip()
    ideas_text = re.sub(r"[*#`~]+", "", ideas_text)

    JARVIS_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "query": query,
        "snippets_found": len(snippets),
        "ideas": ideas_text
    }
    IDEAS_FILE.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return f"Maya finished researching Neuro-sama upgrades (saved to {IDEAS_FILE}):\n\n{ideas_text}"

@jarvis_tool(
    "read_last_research",
    "Read Maya's saved upgrade research report from maya_upgrade_ideas.json without searching the web again.",
    schema(),
    "low"
)
def read_last_research() -> str:
    if not IDEAS_FILE.exists():
        return "I have not saved any Neuro-sama upgrade research yet. Say 'Research Neuro-sama upgrades' first!"
    try:
        data = json.loads(IDEAS_FILE.read_text(encoding="utf-8"))
        ts = data.get("timestamp", "unknown time")
        ideas = data.get("ideas", "").strip()
        return f"Last research saved on {ts}:\n\n{ideas}"
    except Exception as exc:
        return f"Could not read {IDEAS_FILE}: {exc}"

@jarvis_tool("starred_lines", "The lines of Maya that the user starred: list the newest ones, or take the star from the last one.", schema(action=STRING), "low")
def starred_lines(action: str = "list") -> str:
    if action == "drop":
        gone = stars.drop_last()
        return f"No star any more for: {gone}" if gone else "There are no starred lines."
    rows = stars.rows()
    return f"{len(rows)} starred lines. The newest: " + " / ".join(r["text"] for r in rows[-3:]) if rows else "There are no starred lines yet. Say star that line, when I say something good."

def parse(text: str):
    c = (text or "").strip().lower()
    if re.fullmatch(r"(?:maya[,\s]+)?(?:unstar|take the star from|remove the star from) (?:that|the last|this)(?: line| one)?[.!]?", c):
        return "starred_lines", {"action": "drop"}
    if re.fullmatch(r"(?:maya[,\s]+)?(?:show|list|read)(?: me)?(?: the| your| my)? starred lines[.!?]?", c):
        return "starred_lines", {"action": "list"}
    if any(k in c for k in ("read your last research", "read last research", "show last research", "what did you research", "last research")):
        return "read_last_research", {}
    if any(k in c for k in ("research neuro", "find more stuff", "vtuber upgrades", "research upgrades", "what else does neuro")):
        return "research_vtuber_upgrades", {"focus": "Neuro-sama AI VTuber stream features mechanics"}
    if any(k in c for k in ("clip that personality", "save that comeback", "good comeback", "star that line", "great line maya")):
        return "rate_last_maya_line", {}
    if any(k in c for k in ("export maya model", "build maya model", "train maya model", "create maya ollama")):
        return "export_maya_ollama_model", {}
    m = re.match(r"^(?:maya[,\s]+)?(?:learn|remember)\s+(?:catchphrase|opinion|trait)[:\s]+(.+)$", c)
    if m:
        cat = "catchphrase" if "catchphrase" in c else ("trait" if "trait" in c else "opinion")
        return "teach_maya_lore", {"category": cat, "text": m.group(1).strip()}
    return None
