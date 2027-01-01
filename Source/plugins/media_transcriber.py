import asyncio
import subprocess
import tempfile
from pathlib import Path
from registry import jarvis_tool, schema, STRING

CLIPS_DIR = Path.home() / "Videos" / "Maya_Clips"
TRANSCRIPTS_DIR = Path.home() / "Documents" / "Maya_Transcripts"
_WHISPER_MODEL = None

def _get_whisper():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        from faster_whisper import WhisperModel
        _WHISPER_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
    return _WHISPER_MODEL

def _fmt_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    hrs, ms = divmod(ms, 3_600_000)
    mins, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"

def _resolve_media(target: str) -> Path | None:
    raw = (target or "").strip().strip('"')
    if raw and raw.lower() not in {"latest", "last", "newest", "clip", "latest clip"}:
        p = Path(raw)
        if p.exists() and p.is_file():
            return p
        for folder in [CLIPS_DIR, Path.home() / "Videos", Path.home() / "Downloads", Path.home() / "Desktop"]:
            if folder.exists():
                matches = sorted(
                    [f for f in folder.rglob("*") if f.is_file() and raw.lower() in f.name.lower() and f.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".mp3", ".wav", ".m4a", ".ogg"}],
                    key=lambda x: x.stat().st_mtime,
                    reverse=True
                )
                if matches:
                    return matches[0]
        return None

    # Default: pick newest media file in Maya_Clips or Videos
    for folder in [CLIPS_DIR, Path.home() / "Videos"]:
        if folder.exists():
            files = sorted(
                [f for f in folder.glob("*") if f.is_file() and f.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".mp3", ".wav", ".m4a"}],
                key=lambda x: x.stat().st_mtime,
                reverse=True
            )
            if files:
                return files[0]
    return None

def _run_transcription(target: str, language: str) -> str:
    media = _resolve_media(target)
    if not media:
        return f"Could not find media file matching '{target or 'latest clip'}'."

    TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav_path = Path(tmp) / "audio.wav"
        res = subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(media), "-vn", "-ac", "1", "-ar", "16000", str(wav_path)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        if res.returncode != 0 or not wav_path.exists() or wav_path.stat().st_size < 512:
            return f"No audio track found in '{media.name}'."

        model = _get_whisper()
        lang_arg = language.strip().lower()[:2] if language and language.strip() else None
        segments, info = model.transcribe(str(wav_path), language=lang_arg, beam_size=5)
        seg_list = list(segments)

    if not seg_list:
        return f"No speech detected in '{media.name}'."

    full_text = " ".join(s.text.strip() for s in seg_list if s.text.strip())
    srt_lines = []
    for idx, s in enumerate(seg_list, start=1):
        srt_lines.append(f"{idx}\n{_fmt_srt_time(s.start)} --> {_fmt_srt_time(s.end)}\n{s.text.strip()}\n")

    txt_out = TRANSCRIPTS_DIR / f"{media.stem}.txt"
    srt_out = TRANSCRIPTS_DIR / f"{media.stem}.srt"
    txt_out.write_text(full_text + "\n", encoding="utf-8")
    srt_out.write_text("\n".join(srt_lines), encoding="utf-8")

    preview = full_text[:800] + ("..." if len(full_text) > 800 else "")
    return (
        f"Transcribed '{media.name}' (lang={info.language}) -> saved .txt & .srt to Documents\\Maya_Transcripts\\:\n\n"
        f"{preview}"
    )

@jarvis_tool(
    "transcribe_media",
    "Transcribe speech from a video or audio file (MP4, MKV, MP3, WAV) into text and an .srt subtitle file locally using Whisper. Leave file empty or pass 'latest' to transcribe the newest clip in Videos\\Maya_Clips.",
    schema(file=STRING, language=STRING),
    "low"
)
async def transcribe_media(file: str = "", language: str = "") -> str:
    try:
        return await asyncio.to_thread(_run_transcription, file, language)
    except Exception as exc:
        return f"Transcription error: {exc}"

def parse(text: str):
    return None

