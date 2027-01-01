import asyncio
from pathlib import Path
from registry import jarvis_tool, schema, STRING

VIDEO_DIR = Path.home() / "Videos" / "Maya_Downloads"
AUDIO_DIR = Path.home() / "Music" / "Maya_Downloads"

def _get_url(raw_url: str) -> str:
    u = (raw_url or "").strip()
    if u and u.startswith(("http://", "https://")):
        return u
    try:
        import pyperclip
        clip = (pyperclip.paste() or "").strip()
        if clip.startswith(("http://", "https://")):
            return clip
    except Exception:
        pass
    return ""

def _run_ytdlp(url: str, mode: str) -> str:
    import yt_dlp
    is_audio = (mode or "video").strip().lower() in {"audio", "mp3", "music", "song"}
    out_dir = AUDIO_DIR if is_audio else VIDEO_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    opts = {
        "outtmpl": str(out_dir / "%(title).80s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    if is_audio:
        opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        })
    else:
        opts.update({
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "merge_output_format": "mp4",
        })

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "media")
    return f"Downloaded '{title}' ({'MP3' if is_audio else 'MP4'}) into {out_dir}"

@jarvis_tool(
    "download_web_media",
    "Download a YouTube, TikTok, X/Twitter, or web video/audio link using yt-dlp. Leave url empty to automatically grab the link from the Windows clipboard. Set mode to 'video' (MP4) or 'audio' (MP3).",
    schema(url=STRING, mode=STRING),
    "low"
)
async def download_web_media(url: str = "", mode: str = "video") -> str:
    target = _get_url(url)
    if not target:
        return "No valid http/https link provided or found in your clipboard. Copy a video link first!"
    try:
        return await asyncio.to_thread(_run_ytdlp, target, mode)
    except Exception as exc:
        return f"yt-dlp download error: {exc}"

def parse(text: str):
    return None

