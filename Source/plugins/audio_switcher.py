import json
import subprocess
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

REPO_DIR = Path(__file__).resolve().parent.parent
SVV_EXE = places.SHARED/'Assets'/'SoundVolumeView.exe'

DEVICE_ALIASES = {
    "main": "Realtek(R) Audio\\Device\\H",
    "main speaker": "Realtek(R) Audio\\Device\\H",
    "headset": "Realtek(R) Audio\\Device\\H",
    "headphones": "Realtek(R) Audio\\Device\\H",
    "realtek": "Realtek(R) Audio\\Device\\H",
    "monitor": "VG248",
    "monitor speaker": "VG248",
    "screen": "VG248",
    "vga": "VG248",
    "vg248": "VG248",
    "stream": "CABLE Input",
}

def _get_playback_devices() -> list[dict]:
    if not SVV_EXE.exists():
        raise FileNotFoundError(f"Missing {SVV_EXE}")
    temp_json = places.STATE/'audio_devices.json'
    temp_json.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [str(SVV_EXE), "/sjson", str(temp_json)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    items = json.loads(temp_json.read_text(encoding="utf-16"))
    return [
        {
            "name": i.get("Name", ""),
            "device_name": i.get("Device Name", ""),
            "full_id": i.get("Command-Line Friendly ID", ""),
        }
        for i in items
        if i.get("Type") == "Device" and i.get("Direction") == "Render" and i.get("Device State") == "Active"
    ]

@jarvis_tool(
    "set_windows_audio_output_device",
    "ONLY call this tool when the user explicitly commands to switch or change Windows audio output devices (headset, speakers, stream). NEVER call this for insults, complaints, or casual conversation.",
    schema(target=STRING),
    "low"
)
def switch_speaker(target: str) -> str:
    if not any(k in (target or '').lower() for k in ('headset', 'headphone', 'speaker', 'stream', 'monitor', 'realtek', 'amd', 'default')):
        return 'Tell me which audio device (headset or speakers) you want to switch to.'
    devices = _get_playback_devices()
    query = DEVICE_ALIASES.get(target.strip().lower(), target.strip()).lower()
    matched = next(
        (d for d in devices if query in f"{d['name']} {d['device_name']} {d['full_id']}".lower()),
        None
    )
    if not matched:
        avail = ", ".join(d["name"] for d in devices)
        return f"Could not find speaker '{target}'. Available devices: {avail}"

    target_id = matched["full_id"] or matched["name"]
    for role in ["0", "1", "2"]:
        subprocess.run(
            [str(SVV_EXE), "/SetDefault", target_id, role],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    return f"Switched audio output to {matched['name']} ({matched['device_name']})."

@jarvis_tool(
    "list_speakers",
    "List all active Windows audio playback devices and speakers.",
    schema(),
    "low"
)
def list_speakers() -> str:
    devices = _get_playback_devices()
    return json.dumps(devices, indent=2)

def parse(text: str):
    c = (text or "").strip().lower()
    if any(k in c for k in ("switch speaker", "change speaker", "switch audio", "use headset", "use speakers")):
        target = "headset" if "headset" in c else ("stream" if "stream" in c else "speakers")
        return "set_windows_audio_output_device", {"target": target}
    return None
