import asyncio
import json
import time
import urllib.request
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

BRIEF_STATE = places.STATE/'sitdown_briefing.json'
_BRIEF_TASK: asyncio.Task | None = None

def _fetch_brumunddal_weather() -> str:
    # Official MET Norway / Yr.no Locationforecast API for Brumunddal (60.8819, 10.9394)
    url = "https://met.no"
    req = urllib.request.Request(url, headers={"User-Agent": "MayaBrumunddalBriefing/1.0 https://github.com"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    ts = data["properties"]["timeseries"][0]
    inst = ts["data"]["instant"]["details"]
    temp = inst.get("air_temperature")
    wind = inst.get("wind_speed")
    sym = ts["data"].get("next_1_hours", {}).get("summary", {}).get("symbol_code", "").replace("_", " ")
    return f"Brumunddal weather: {temp}°C ({sym or 'clear'}), wind {wind} m/s."

def _build_briefing_text() -> str:
    parts = [f"Sit-down briefing for {time.strftime('%A, %H:%M')}:"]

    # 1. Brumunddal live weather
    try:
        parts.append("- " + _fetch_brumunddal_weather())
    except Exception:
        parts.append("- Brumunddal weather: offline right now.")

    # 2. Watched GitHub repos (TecnaGamer/BeamNG.Earth)
    gh_file = places.STATE/'github_watch.json'
    if gh_file.exists():
        try:
            gh = json.loads(gh_file.read_text(encoding="utf-8"))
            for repo, info in gh.items():
                ver = info.get("last_release") or info.get("last_commit") or "tracked"
                parts.append(f"- GitHub {repo}: latest is {ver}.")
        except Exception:
            pass

    # 3. Saved Contact Vault count
    contacts_file = places.STATE/'Contacts'/'contacts.json'
    if contacts_file.exists():
        try:
            c_db = json.loads(contacts_file.read_text(encoding="utf-8"))
            if c_db:
                parts.append(f"- Contact Dossier Vault: {len(c_db)} saved profile(s) ready.")
        except Exception:
            pass

    # 4. Feed Radar check
    feeds_file = places.STATE/'maya_feeds.json'
    if feeds_file.exists():
        try:
            feeds = json.loads(feeds_file.read_text(encoding="utf-8"))
            parts.append(f"- Feed Radar: monitoring {', '.join(list(feeds.keys())[:4])}.")
        except Exception:
            pass

    return "\n".join(parts)

def _speak_briefing(summary: str):
    spoken = summary.replace("- ", "").replace("\n", " ")
    import stage
    if not stage.may(spoken):
        return               # viewers would hear it, and it got no clear yes
    try:
        from kokoro_voice import _synth_and_play
        _synth_and_play(spoken, "af_heart", 1.0, False)
    except Exception:
        pass

async def _auto_sitdown_watcher():
    # Announces once per PC unlock / session start if auto-briefing is enabled
    await asyncio.sleep(12)
    try:
        st = json.loads(BRIEF_STATE.read_text(encoding="utf-8")) if BRIEF_STATE.exists() else {"auto_on_boot": True, "last_spoken_date": ""}
        today = time.strftime("%Y-%m-%d")
        if st.get("auto_on_boot", True) and st.get("last_spoken_date") != today:
            summary = await asyncio.to_thread(_build_briefing_text)
            st["last_spoken_date"] = today
            BRIEF_STATE.parent.mkdir(parents=True, exist_ok=True)
            BRIEF_STATE.write_text(json.dumps(st, indent=2), encoding="utf-8")
            await asyncio.to_thread(_speak_briefing, summary)
    except Exception:
        pass

def _ensure_brief_task():
    global _BRIEF_TASK
    try:
        loop = asyncio.get_running_loop()
        if _BRIEF_TASK is None or _BRIEF_TASK.done():
            _BRIEF_TASK = loop.create_task(_auto_sitdown_watcher())
    except RuntimeError:
        pass

@jarvis_tool(
    "sitdown_briefing",
    "Deliver a spoken and written Sit-Down Briefing covering Brumunddal live weather (Yr.no), watched GitHub repositories (TecnaGamer/BeamNG.Earth), saved contacts, and Feed Radar status. Use when the user says 'catch me up', 'give me my briefing', or 'sit-down briefing'.",
    schema(speak=STRING),
    "low"
)
async def sitdown_briefing(speak: str = "yes") -> str:
    summary = await asyncio.to_thread(_build_briefing_text)
    if (speak or "yes").strip().lower() in {"yes", "true", "1", "speak"}:
        await asyncio.to_thread(_speak_briefing, summary)
    return summary

def parse(text: str):
    _ensure_brief_task()
    return None
