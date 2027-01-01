import asyncio
import ctypes
from ctypes import wintypes
import shutil
import subprocess
import time
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

BUFFER_DIR = places.OUTPUT/'Clip_Buffer'
CLIPS_OUT_DIR = Path.home() / "Videos" / "Maya_Clips"
_BUFFER_PROC: subprocess.Popen | None = None
_CLEANER_TASK: asyncio.Task | None = None
_BUFFER_STARTED_AT: float = 0.0

def _get_monitor_rect(monitor: str = "primary") -> dict:
    user32 = ctypes.windll.user32
    class DEVMODEW(ctypes.Structure):
        _fields_ = [("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
                    ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
                    ("dmPositionX", ctypes.c_long), ("dmPositionY", ctypes.c_long), ("dmDisplayOrientation", wintypes.DWORD),
                    ("dmDisplayFixedOutput", wintypes.DWORD), ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
                    ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short),
                    ("dmFormName", wintypes.WCHAR * 32), ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
                    ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD), ("dmDisplayFlags", wintypes.DWORD),
                    ("dmDisplayFrequency", wintypes.DWORD)]
    class DISPLAY_DEVICEW(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32), ("DeviceString", wintypes.WCHAR * 128),
                    ("StateFlags", wintypes.DWORD), ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128)]
    monitors = []
    i = 0
    while True:
        dd = DISPLAY_DEVICEW(); dd.cb = ctypes.sizeof(DISPLAY_DEVICEW)
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0): break
        i += 1
        if not (dd.StateFlags & 1): continue
        dm = DEVMODEW(); dm.dmSize = ctypes.sizeof(DEVMODEW)
        if user32.EnumDisplaySettingsW(dd.DeviceName, -1, ctypes.byref(dm)):
            monitors.append({"left": dm.dmPositionX, "top": dm.dmPositionY, "width": dm.dmPelsWidth, "height": dm.dmPelsHeight, "primary": bool(dd.StateFlags & 4)})
    monitors.sort(key=lambda m: m["left"])
    key = (monitor or "primary").strip().lower()
    if "left" in key or "1" in key: return monitors[0]
    if "right" in key or "2" in key: return monitors[-1]
    if ("mid" in key or "center" in key) and len(monitors) >= 3: return monitors[len(monitors) // 2]
    return next((m for m in monitors if m["primary"]), monitors[0])

async def _cleanup_loop():
    while _BUFFER_PROC and _BUFFER_PROC.poll() is None:
        try:
            segs = sorted([p for p in BUFFER_DIR.glob("seg_*.mp4") if p.stat().st_mtime >= _BUFFER_STARTED_AT], key=lambda p: p.stat().st_mtime)
            for old in segs[:-8]:
                try:
                    old.unlink()
                except Exception:
                    pass
        except Exception:
            pass
        await asyncio.sleep(5.0)

def _start_ffmpeg_ring(monitor: str = "primary") -> tuple[subprocess.Popen, dict]:
    if BUFFER_DIR.exists():
        shutil.rmtree(BUFFER_DIR, ignore_errors=True)
    BUFFER_DIR.mkdir(parents=True, exist_ok=True)
    CLIPS_OUT_DIR.mkdir(parents=True, exist_ok=True)

    mon = _get_monitor_rect(monitor)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "gdigrab", "-framerate", "30",
        "-offset_x", str(mon["left"]),
        "-offset_y", str(mon["top"]),
        "-video_size", f"{mon['width']}x{mon['height']}",
        "-i", "desktop",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-g", "30", "-sc_threshold", "0",
        "-f", "segment", "-segment_time", "5", "-reset_timestamps", "1",
        str(BUFFER_DIR / "seg_%05d.mp4")
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW
    )
    return proc, mon

@jarvis_tool(
    "start_clip_buffer",
    "Start Maya's standalone FFmpeg 30-second rolling screen capture buffer on a single monitor (primary, left, right, or middle) when the user says 'start screen capture buffer' or 'arm desktop recorder'. NEVER use ComfyUI, OBS, or Twitch.",
    schema(monitor=STRING),
    "low"
)
async def start_clip_buffer(monitor: str = "primary") -> str:
    global _BUFFER_PROC, _CLEANER_TASK, _BUFFER_STARTED_AT
    _BUFFER_STARTED_AT = time.time() - 0.5
    if _BUFFER_PROC and _BUFFER_PROC.poll() is None:
        return "Screen capture buffer is already running! Say 'save desktop clip' anytime to save the last 30 seconds."
    try:
        _BUFFER_PROC, mon = _start_ffmpeg_ring(monitor)
        _CLEANER_TASK = asyncio.create_task(_cleanup_loop())
        label = (monitor or "primary").strip().lower()
        return f"Screen capture buffer active on your {label} monitor ({mon['width']}x{mon['height']})! Say 'save desktop clip' anytime."
    except Exception as exc:
        return f"Could not start screen capture buffer ({exc})."

@jarvis_tool(
    "save_instant_clip",
    "Save the last 30 seconds from Maya's standalone FFmpeg screen capture buffer into Videos\\Maya_Clips when the user says 'save desktop clip' or 'grab desktop clip'. NEVER use OBS.",
    schema(label=STRING),
    "low"
)
async def save_instant_clip(label: str = "") -> str:
    global _BUFFER_PROC
    if not _BUFFER_PROC or _BUFFER_PROC.poll() is not None:
        return "Screen capture buffer isn't running yet—say 'start screen capture buffer' first!"

    segs = sorted([p for p in BUFFER_DIR.glob("seg_*.mp4") if p.stat().st_mtime >= _BUFFER_STARTED_AT], key=lambda p: p.stat().st_mtime)
    ready = segs[:-1][-6:]
    if not ready:
        return "Buffer just started—wait 5 seconds for the first segment, then say 'save desktop clip'!"

    concat_list = BUFFER_DIR / "concat.txt"
    concat_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in ready), encoding="utf-8")

    clean_tag = "".join(c if c.isalnum() or c in "-_" else "_" for c in (label or "clip")).strip("_")[:30]
    ts = time.strftime("%Y-%m-%d_%H-%M-%S")
    out_file = CLIPS_OUT_DIR / f"{clean_tag}_{ts}.mp4"

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c", "copy", str(out_file),
        stdout=asyncio.subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    await proc.wait()

    if out_file.exists() and out_file.stat().st_size > 1024:
        return f"Saved last ~{len(ready) * 5}s clip to {out_file}"
    return "Failed to stitch clip—try again in a few seconds."

@jarvis_tool(
    "stop_clip_buffer",
    "Stop Maya's standalone FFmpeg screen capture buffer when the user says 'stop screen capture buffer' or 'stop desktop recorder'.",
    schema(),
    "low"
)
async def stop_clip_buffer() -> str:
    global _BUFFER_PROC, _CLEANER_TASK, _BUFFER_STARTED_AT
    _BUFFER_STARTED_AT = time.time() - 0.5
    if _BUFFER_PROC and _BUFFER_PROC.poll() is None:
        try:
            _BUFFER_PROC.stdin.write(b"q\n")
            _BUFFER_PROC.stdin.flush()
            _BUFFER_PROC.wait(timeout=3)
        except Exception:
            _BUFFER_PROC.kill()
    _BUFFER_PROC = None
    if _CLEANER_TASK:
        _CLEANER_TASK.cancel()
        _CLEANER_TASK = None
    shutil.rmtree(BUFFER_DIR, ignore_errors=True)
    return "Stopped screen capture buffer and cleared temporary files."



def parse(text: str):
    return None

