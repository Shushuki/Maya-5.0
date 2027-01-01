import asyncio
import json
import urllib.request
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

FEEDS_FILE = places.STATE/'maya_feeds.json'

DEFAULT_FEEDS = {
    "beamng": "https://steampowered.com",
    "wow": "https://wowhead.com",
    "comfyui": "https://github.com",
    "ollama": "https://github.com",
    "assetto": "https://steampowered.com",
}

def _load_feeds() -> dict[str, str]:
    if not FEEDS_FILE.exists():
        FEEDS_FILE.parent.mkdir(parents=True, exist_ok=True)
        FEEDS_FILE.write_text(json.dumps(DEFAULT_FEEDS, indent=2), encoding="utf-8")
        return dict(DEFAULT_FEEDS)
    try:
        return json.loads(FEEDS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return dict(DEFAULT_FEEDS)

def _save_feeds(feeds: dict[str, str]):
    FEEDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    FEEDS_FILE.write_text(json.dumps(feeds, indent=2), encoding="utf-8")

def _normalize_url(target: str) -> str:
    t = target.strip()
    if t.startswith(("http://", "https://")):
        if "https://reddit.com" in t and not t.rstrip("/").endswith(".rss"):
            return t.rstrip("/") + "/.rss"
        return t
    if t.lower().startswith("r/"):
        sub = t[2:].strip("/")
        return f"https://www.reddit.com/r/{sub}/.rss"
    if "/" in t and not t.startswith("/"):
        return f"https://github.com/{t.strip('/')}/releases.atom"
    return t

def _fetch_all(topic: str) -> str:
    import feedparser
    feeds = _load_feeds()
    q = (topic or "").strip().lower()
    selected = {k: v for k, v in feeds.items() if not q or q in k.lower()}
    if not selected:
        selected = feeds

    out_lines = []
    for name, url in selected.items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "MayaFeedRadar/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
            parsed = feedparser.parse(raw)
            entries = parsed.entries[:3]
            if not entries:
                continue
            out_lines.append(f"[{name.upper()}]")
            for e in entries:
                title = (e.get("title") or "Untitled").strip()
                pub = (e.get("published") or e.get("updated") or "")[:16]
                out_lines.append(f"  - {title} ({pub})" if pub else f"  - {title}")
        except Exception as exc:
            out_lines.append(f"[{name.upper()}] (could not fetch: {exc})")

    return "\n".join(out_lines) if out_lines else "No feed updates found right now."

@jarvis_tool(
    "check_feed_radar",
    "Check the latest game patch notes, subreddit posts, and GitHub release updates from Maya's custom RSS/Atom feed radar (BeamNG, WoW, ComfyUI, Ollama, Assetto Corsa, or any subscribed feed). Leave topic empty to check all feeds.",
    schema(topic=STRING),
    "low"
)
async def check_feed_radar(topic: str = "") -> str:
    try:
        return await asyncio.to_thread(_fetch_all, topic)
    except Exception as exc:
        return f"Feed radar error: {exc}"

@jarvis_tool(
    "subscribe_feed",
    "Add a new RSS URL, subreddit (e.g. 'r/BeamNG' or 'r/LocalLLaMA'), or GitHub repo (e.g. 'AUTOMATIC1111/stable-diffusion-webui') to Maya's feed radar.",
    schema(name=STRING, source=STRING),
    "low"
)
def subscribe_feed(name: str, source: str) -> str:
    key = (name or "").strip().lower()
    src = (source or "").strip()
    if not key or not src:
        return "Provide both a short name and a source (URL, r/subreddit, or owner/repo)."
    feeds = _load_feeds()
    feeds[key] = _normalize_url(src)
    _save_feeds(feeds)
    return f"Subscribed '{key}' -> {feeds[key]}"

@jarvis_tool(
    "list_feeds",
    "List all feeds currently subscribed in Maya's feed radar.",
    schema(),
    "low"
)
def list_feeds() -> str:
    feeds = _load_feeds()
    return "Subscribed feeds:\n" + "\n".join(f"- {k}: {v}" for k, v in feeds.items())

def parse(text: str):
    return None

