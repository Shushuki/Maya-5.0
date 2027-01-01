import json
import time
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

MEMORY_FILE = places.STATE/'maya_memory.json'

def _load() -> list[dict]:
    if not MEMORY_FILE.exists():
        return []
    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []

def _save(items: list[dict]):
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")

@jarvis_tool(
    "remember_fact",
    "Save an important fact, preference, hardware spec, game character, or note into Maya's permanent long-term memory vault. Use only when the user asks you to remember something or shares a lasting personal fact.",
    schema(fact=STRING, category=STRING),
    "low"
)
def remember_fact(fact: str, category: str = "general") -> str:
    text = fact.strip()
    if not text:
        return "Nothing provided to remember."
    items = _load()
    for item in items:
        if item["fact"].lower() == text.lower():
            return f"Already stored in memory: {text}"
    items.append({
        "id": int(time.time() * 1000),
        "category": (category or "general").strip().lower(),
        "fact": text,
        "saved_at": time.strftime("%Y-%m-%d %H:%M")
    })
    _save(items)
    return f"Saved to permanent memory [{category or 'general'}]: {text}"

@jarvis_tool(
    "recall_memory",
    "Search Maya's permanent long-term memory vault for saved facts, preferences, specs, or notes. Pass an empty query to list recent memories.",
    schema(query=STRING),
    "low"
)
def recall_memory(query: str = "") -> str:
    items = _load()
    if not items:
        return "Long-term memory vault is currently empty."
    q = query.strip().lower()
    if not q:
        recent = items[-15:]
        return "Recent memories:\n" + "\n".join(f"- [{m['category']}] {m['fact']} ({m['saved_at']})" for m in recent)
    words = [w for w in q.split() if len(w) > 1]
    matches = [
        m for m in items
        if q in m["fact"].lower() or q in m["category"].lower() or any(w in m["fact"].lower() for w in words)
    ]
    if not matches:
        return f"No saved memories found matching '{query}'."
    return "Matching memories:\n" + "\n".join(f"- [{m['category']}] {m['fact']} ({m['saved_at']})" for m in matches[-15:])

@jarvis_tool(
    "forget_memory",
    "Delete a specific fact from Maya's permanent long-term memory vault by keyword.",
    schema(keyword=STRING),
    "low"
)
def forget_memory(keyword: str) -> str:
    k = keyword.strip().lower()
    if not k:
        return "Provide a keyword for the memory you want to delete."
    items = _load()
    kept = [m for m in items if k not in m["fact"].lower()]
    removed = len(items) - len(kept)
    if removed == 0:
        return f"No memory found matching '{keyword}'."
    _save(kept)
    return f"Removed {removed} memory entry(s) matching '{keyword}'."

def parse(text: str):
    return None

