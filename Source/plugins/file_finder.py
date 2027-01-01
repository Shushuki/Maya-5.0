import os
import shutil
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

USER_HOME = Path.home()
DEFAULT_SEARCH_DIRS = [
    USER_HOME / "Downloads",
    USER_HOME / "Desktop",
    USER_HOME / "Documents",
    places.MEDIA,
    places.OUTPUT
]

@jarvis_tool(
    "find_files",
    "Search for files by partial name or extension (e.g. 'safetensors', 'beamng', '.pdf') across Downloads, Desktop, Documents, and her own results.",
    schema(query=STRING, folder=STRING),
    "low"
)
def find_files(query: str, folder: str = "") -> str:
    q = query.strip().lower()
    roots = [Path(folder)] if folder.strip() else [d for d in DEFAULT_SEARCH_DIRS if d.exists()]
    hits = []
    for root in roots:
        for dirpath, _, filenames in os.walk(root):
            for fn in filenames:
                if q in fn.lower():
                    full = Path(dirpath) / fn
                    hits.append((full.stat().st_mtime, str(full)))
                    if len(hits) >= 40:
                        break
            if len(hits) >= 40:
                break
    if not hits:
        return f"No files found matching '{query}'."
    hits.sort(reverse=True)
    top = [p for _, p in hits[:12]]
    return f"Found {len(hits)} match(es) (newest first):\n" + "\n".join(top)

@jarvis_tool(
    "organize_downloads",
    "Sort loose files in the Windows Downloads folder into clean subfolders (Images, Videos, Audio, Archives, Installers, Documents, AI_Models, Other).",
    schema(),
    "low"
)
def organize_downloads() -> str:
    dl = USER_HOME / "Downloads"
    if not dl.exists():
        return "Downloads folder not found."

    categories = {
        "Images": {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"},
        "Videos": {".mp4", ".mkv", ".webm", ".mov", ".avi"},
        "Audio": {".mp3", ".wav", ".flac", ".ogg", ".m4a"},
        "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
        "Installers": {".exe", ".msi"},
        "Documents": {".pdf", ".docx", ".xlsx", ".txt", ".md", ".csv"},
        "AI_Models": {".safetensors", ".ckpt", ".gguf", ".pt", ".onnx"}
    }

    moved = 0
    for item in dl.iterdir():
        if not item.is_file() or item.name.startswith("."):
            continue
        ext = item.suffix.lower()
        target_cat = "Other"
        for cat, exts in categories.items():
            if ext in exts:
                target_cat = cat
                break
        dest_dir = dl / target_cat
        dest_dir.mkdir(exist_ok=True)
        dest = dest_dir / item.name
        if not dest.exists():
            shutil.move(str(item), str(dest))
            moved += 1

    return f"Organized {moved} file(s) in Downloads into clean category folders."

def parse(text: str):
    return None

