import asyncio
import ctypes
import os
import shutil
import tempfile
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

def _fmt_size(num_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} PB"

def _dir_size(path: Path, max_depth: int = 2, _depth: int = 0) -> int:
    total = 0
    try:
        with os.scandir(path) as it:
            for entry in it:
                try:
                    if entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_size
                    elif entry.is_dir(follow_symlinks=False) and _depth < max_depth:
                        total += _dir_size(Path(entry.path), max_depth, _depth + 1)
                except Exception:
                    pass
    except Exception:
        pass
    return total

def _scan_space(target_path: str) -> str:
    lines = []
    # 1. Free space on all mounted drives
    for letter in "CDEFGH":
        drive = Path(f"{letter}:\\")
        if drive.exists():
            try:
                usage = shutil.disk_usage(drive)
                pct = (usage.used / usage.total) * 100
                lines.append(f"Drive {letter}: {_fmt_size(usage.free)} free of {_fmt_size(usage.total)} ({pct:.0f}% used)")
            except Exception:
                pass

    # 2. Largest subfolders in target directory (default: user home and the media folder)
    roots = [Path(target_path.strip().strip('"'))] if target_path.strip() else [Path.home(), places.MEDIA]
    folder_sizes = []
    for root in roots:
        if not root.exists():
            continue
        try:
            for sub in root.iterdir():
                if sub.is_dir() and not sub.name.startswith("."):
                    sz = _dir_size(sub, max_depth=3)
                    folder_sizes.append((sz, str(sub)))
        except Exception:
            pass

    folder_sizes.sort(reverse=True)
    if folder_sizes:
        lines.append("\nTop space-consuming folders:")
        for sz, p in folder_sizes[:10]:
            lines.append(f"  - {_fmt_size(sz):>9} | {p}")

    return "\n".join(lines) if lines else "Could not scan disk usage."

def _clean_junk() -> str:
    freed = 0
    removed_items = 0
    temp_dirs = [
        Path(tempfile.gettempdir()),
        Path.home() / "AppData" / "Local" / "pip" / "cache",
        places.OUTPUT/'Clip_Buffer',
    ]

    for tdir in temp_dirs:
        if not tdir.exists():
            continue
        for item in tdir.iterdir():
            try:
                if item.is_file():
                    sz = item.stat().st_size
                    item.unlink()
                    freed += sz
                    removed_items += 1
                elif item.is_dir():
                    sz = _dir_size(item, max_depth=3)
                    shutil.rmtree(item, ignore_errors=False)
                    freed += sz
                    removed_items += 1
            except Exception:
                # Skip files currently locked by active Windows apps
                pass

    # Empty Windows Recycle Bin silently
    try:
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x0007)
    except Exception:
        pass

    return f"Cleanup complete! Emptied Recycle Bin and cleared {removed_items} temp item(s), freeing ~{_fmt_size(freed)}."

@jarvis_tool(
    "scan_disk_space",
    "Check free disk space across drives (C:, D:, E:) and find the largest space-hogging folders in a directory (defaults to User Home and the media folder).",
    schema(folder=STRING),
    "low"
)
async def scan_disk_space(folder: str = "") -> str:
    try:
        return await asyncio.to_thread(_scan_space, folder)
    except Exception as exc:
        return f"Disk scan error: {exc}"

@jarvis_tool(
    "clean_temp_junk",
    "Safely clean Windows %TEMP% files, pip cache, old clip buffers, and empty the Recycle Bin to free up SSD space. It cannot be undone, so it asks the user first.",
    schema(),
    "high"           # it was 'low': any brain could empty the Recycle Bin on an idea of its own
)
async def clean_temp_junk() -> str:
    try:
        return await asyncio.to_thread(_clean_junk)
    except Exception as exc:
        return f"Cleanup error: {exc}"

def parse(text: str):
    return None

