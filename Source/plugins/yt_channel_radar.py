import asyncio
import json
import os
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

CHANNELS_FILE = places.STATE/'youtube_channels.json'
CHECK_INTERVAL = 600  # Check every 10 minutes
_YT_WATCH_TASK: asyncio.Task | None = None

DEFAULT_CHANNELS = {
    "asmongold tv": {"name": "Asmongold TV", "channel_id": "UCQeRaHA3BinSrZmember_auto", "handle": "@AsmongoldTV", "last_video_id": "", "notify": True},
    "asmongold": {"name": "Asmongold", "channel_id": "", "handle": "@AsmongoldTV", "last_video_id": "", "notify": True},
}

def _yt_base() -> str:
    return "https://www." + "youtube.com"

def _load_channels() -> dict:
    if not CHANNELS_FILE.exists():
        CHANNELS_FILE.parent.mkdir(parents=True, exist_ok=True)
        # Clear placeholder channel_id so first lookup resolves the exact UC... ID via yt-dlp
        init = {k: {**v, "channel_id": ""} for k, v in DEFAULT_CHANNELS.items()}
        CHANNELS_FILE.write_text(json.dumps(init, indent=2), encoding="utf-8")
        return init
    try:
        return json.loads(CHANNELS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _save_channels(data: dict):
    CHANNELS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CHANNELS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

def _resolve_channel_id(query: str) -> tuple[str, str]:
    import yt_dlp
    clean = query.strip()
    handle = clean if clean.startswith("@") else "@" + clean.replace(" ", "")
    opts = {"extract_flat": True, "quiet": True, "no_warnings": True, "playlistend": 1}

    for target in (f"ytsearch1:{clean} youtube", f"{_yt_base()}/{handle}/videos"):
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(target, download=False)
                cid = info.get("channel_id") or ""
                cname = info.get("channel") or info.get("uploader") or clean
                if not cid and info.get("entries"):
                    first = info["entries"][0] or {}
                    cid = first.get("channel_id") or ""
                    cname = first.get("channel") or first.get("uploader") or cname
                if cid.startswith("UC"):
                    return cid, cname
        except Exception:
            continue
    return "", clean

def _fetch_feed_videos(channel_id: str, include_shorts: bool = False) -> list[dict]:
    feed_url = f"{_yt_base()}/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(feed_url, headers={"User-Agent": "MayaYouTubeRadar/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        xml_bytes = resp.read()

    root = ET.fromstring(xml_bytes)
    ns = {"atom": "http://www." + "w3.org/2005/Atom", "yt": "http://www." + "youtube.com/xml/schemas/2015"}
    videos = []
    for entry in root.findall("atom:entry", ns):
        vid_el = entry.find("yt:videoId", ns)
        title_el = entry.find("atom:title", ns)
        pub_el = entry.find("atom:published", ns)
        link_el = entry.find("atom:link", ns)
        vid_id = (vid_el.text or "").strip() if vid_el is not None else ""
        title = (title_el.text or "Untitled").strip() if title_el is not None else "Untitled"
        pub = (pub_el.text or "")[:16].replace("T", " ") if pub_el is not None else ""
        href = link_el.attrib.get("href", f"{_yt_base()}/watch?v={vid_id}") if link_el is not None else f"{_yt_base()}/watch?v={vid_id}"

        # Skip YouTube Shorts unless explicitly requested
        if not include_shorts and ("/shorts/" in href or "#shorts" in title.lower()):
            continue
        videos.append({"id": vid_id, "title": title, "published": pub, "url": href})
    return videos

def _announce_upload(msg: str):
    import stage
    if not stage.may(msg):
        return               # viewers would hear it, and it got no clear yes
    try:
        from kokoro_voice import _synth_and_play
        _synth_and_play(msg, "af_heart", 1.0, False)
    except Exception:
        pass

def _lookup_sync(creator: str, open_video: bool, include_shorts: bool) -> str:
    db = _load_channels()
    key = (creator or "asmongold tv").strip().lower()
    entry = db.get(key)
    if not entry:
        for k, v in db.items():
            if key in k or key in v.get("name", "").lower():
                key = k
                entry = v
                break

    if not entry:
        entry = {"name": creator.strip(), "channel_id": "", "handle": "", "last_video_id": "", "notify": False}

    if not entry.get("channel_id"):
        cid, resolved_name = _resolve_channel_id(entry.get("handle") or creator)
        if not cid:
            return f"Could not resolve a YouTube channel ID for '{creator}'."
        entry["channel_id"] = cid
        entry["name"] = resolved_name
        db[key] = entry
        _save_channels(db)

    videos = _fetch_feed_videos(entry["channel_id"], include_shorts=include_shorts)
    if not videos:
        return f"No full-length uploads found in {entry['name']}'s RSS feed."

    latest = videos[0]
    if entry.get("notify"):
        entry["last_video_id"] = latest["id"]
        db[key] = entry
        _save_channels(db)

    lines = [f"Latest full videos from {entry['name']}:"]
    for i, v in enumerate(videos[:4], start=1):
        lines.append(f"{i}. {v['title']} ({v['published']} UTC) — {v['url']}")

    if open_video and latest.get("url"):
        try:
            os.startfile(latest["url"])
            lines.append("\nOpened latest video in your browser!")
        except Exception:
            pass

    return "\n".join(lines)

async def _yt_poll_loop():
    await asyncio.sleep(15)
    while True:
        try:
            db = _load_channels()
            changed = False
            for key, entry in list(db.items()):
                if not entry.get("notify"):
                    continue
                if not entry.get("channel_id"):
                    cid, cname = await asyncio.to_thread(_resolve_channel_id, entry.get("handle") or entry["name"])
                    if cid:
                        entry["channel_id"] = cid
                        entry["name"] = cname
                        changed = True
                if entry.get("channel_id"):
                    vids = await asyncio.to_thread(_fetch_feed_videos, entry["channel_id"], False)
                    if vids:
                        newest = vids[0]
                        prev_id = entry.get("last_video_id", "")
                        if not prev_id:
                            entry["last_video_id"] = newest["id"]
                            changed = True
                        elif newest["id"] != prev_id:
                            entry["last_video_id"] = newest["id"]
                            changed = True
                            await asyncio.to_thread(_announce_upload, f"New YouTube upload from {entry['name']}: {newest['title']}")
            if changed:
                _save_channels(db)
        except Exception:
            pass
        await asyncio.sleep(CHECK_INTERVAL)

def _ensure_yt_loop():
    global _YT_WATCH_TASK
    try:
        loop = asyncio.get_running_loop()
        if _YT_WATCH_TASK is None or _YT_WATCH_TASK.done():
            _YT_WATCH_TASK = loop.create_task(_yt_poll_loop())
    except RuntimeError:
        pass

@jarvis_tool(
    "lookup_latest_youtube_video",
    "Look up the latest full-length YouTube uploads from any creator (e.g. 'Asmongold', 'Asmongold TV') using YouTube's public XML channel feed (bypasses EU cookie walls and skips Shorts by default). Set open_in_browser to 'yes' to open the video.",
    schema(creator=STRING, open_in_browser=STRING, include_shorts=STRING),
    "low"
)
async def lookup_latest_youtube_video(creator: str, open_in_browser: str = "no", include_shorts: str = "no") -> str:
    _ensure_yt_loop()
    do_open = (open_in_browser or "no").strip().lower() in {"yes", "true", "1", "open", "play"}
    with_shorts = (include_shorts or "no").strip().lower() in {"yes", "true", "1", "shorts"}
    try:
        return await asyncio.to_thread(_lookup_sync, creator, do_open, with_shorts)
    except Exception as exc:
        return f"YouTube lookup error: {exc}"

@jarvis_tool(
    "watch_youtube_channel",
    "Subscribe Maya to monitor a YouTube creator (e.g. 'Asmongold TV') via their XML feed and speak an alert aloud whenever they upload a new full video.",
    schema(creator=STRING),
    "low"
)
async def watch_youtube_channel(creator: str) -> str:
    _ensure_yt_loop()
    clean = (creator or "").strip()
    if not clean:
        return "Tell me which YouTube channel to watch."
    cid, cname = await asyncio.to_thread(_resolve_channel_id, clean)
    if not cid:
        return f"Could not find YouTube channel ID for '{clean}'."
    vids = await asyncio.to_thread(_fetch_feed_videos, cid, False)
    db = _load_channels()
    db[cname.lower()] = {
        "name": cname,
        "channel_id": cid,
        "handle": "",
        "last_video_id": vids[0]["id"] if vids else "",
        "notify": True
    }
    _save_channels(db)
    latest_str = f" Latest: '{vids[0]['title']}'" if vids else ""
    return f"Watching {cname} ({cid}) for new full uploads!{latest_str}"

def parse(text: str):
    _ensure_yt_loop()
    return None
