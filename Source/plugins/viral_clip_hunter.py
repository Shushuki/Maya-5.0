import asyncio
import base64
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

RAW_DIR = places.OUTPUT/'Raw_Clips'
OUT_DIR = places.OUTPUT/'Video_Output'
OLLAMA_URL = "http://localhost:11434/api/generate"
CREATIVE_MODEL = os.getenv("CREATIVE_MODEL", "huihui_ai/qwen3-abliterated:14b-v2").strip()
FALLBACK_MODEL = "qwen3:8b"

def _find_ffmpeg() -> str:
    for candidate in (
        str(places.MEDIA/'ffmpeg/bin/ffmpeg.exe'),
        r"C:\ffmpeg\bin\ffmpeg.exe",
        "ffmpeg",
    ):
        if candidate == "ffmpeg" or Path(candidate).exists():
            return candidate
    return "ffmpeg"

def _describe_clip_with_vision(ffmpeg_bin: str, video_path: Path) -> str:
    frames_b64 = []
    for idx, sec in enumerate((1.5, 5.0, 9.0)):
        frame_jpg = video_path.with_name(f"{video_path.stem}_f{idx}.jpg")
        subprocess.run(
            [ffmpeg_bin, "-y", "-ss", str(sec), "-i", str(video_path), "-frames:v", "1", "-q:v", "4", str(frame_jpg)],
            capture_output=True
        )
        if frame_jpg.exists():
            frames_b64.append(base64.b64encode(frame_jpg.read_bytes()).decode("ascii"))
            frame_jpg.unlink(missing_ok=True)
    if not frames_b64:
        return ""
    try:
        payload = json.dumps({
            "model": "qwen3-vl:8b",
            "prompt": "Describe in 2 short factual sentences what actually happens visually across these 3 frames from a viral video clip.",
            "images": frames_b64,
            "stream": False
        }).encode("utf-8")
        req = urllib.request.Request(OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            out = (data.get("response") or "").strip()
            if "</think>" in out:
                out = out.split("</think>")[-1].strip()
            return out
    except Exception:
        return ""

def _generate_commentary(topic: str, clip_title: str, visual_summary: str = "") -> str:
    prompt = (
        "Write a punchy, high-retention 15-to-20 second YouTube Shorts / TikTok voiceover commentary "
        f"reacting to a viral clip.\nTopic: {topic}\nOriginal clip title: {clip_title}\n"
        f"What actually happens on screen: {visual_summary or clip_title}\n"
        "Rules: Start with an immediate 2-second hook, describe what is actually shown on screen with natural human energy, "
        "and end with a question that makes viewers comment. Return ONLY the spoken voiceover script (35-55 words), "
        "no stage directions, no hashtags, no emojis."
    )
    for model in (CREATIVE_MODEL, FALLBACK_MODEL):
        try:
            payload = json.dumps({
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.7}
            }).encode("utf-8")
            req = urllib.request.Request(OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                out = (data.get("response") or "").strip()
                if "</think>" in out:
                    out = out.split("</think>")[-1].strip()
                if out:
                    return out.strip('"').strip("'")
        except Exception:
            continue
    return f"You will not believe what happens next in this {topic} clip. Watch closely till the very end—would you have survived that?"

async def _tts_to_mp3(text: str, out_mp3: Path):
    import edge_tts
    communicate = edge_tts.Communicate(text, voice="en-US-AndrewMultilingualNeural", rate="+8%")
    await communicate.save(str(out_mp3))

def _build_srt(script: str, duration_sec: float, srt_path: Path):
    words = script.split()
    if not words:
        srt_path.write_text("", encoding="utf-8")
        return
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Arial Black,54,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,360,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    chunk_size = 3
    chunks = [words[i:i+chunk_size] for i in range(0, len(words), chunk_size)]
    per_chunk = max(0.55, duration_sec / len(chunks))
    def fmt(t):
        h = int(t // 3600)
        m = int((t % 3600) // 60)
        s = int(t % 60)
        cs = int((t - int(t)) * 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"
    events = []
    for idx, grp in enumerate(chunks):
        start = idx * per_chunk
        end = min(duration_sec, (idx + 1) * per_chunk)
        # Highlight the longest/punchiest word in bright viral yellow (&H0000E6FF in BGR)
        best_i = max(range(len(grp)), key=lambda i: len(re.sub(r"[^a-zA-Z0-9]", "", grp[i])))
        styled_words = []
        for i, w in enumerate(grp):
            up = w.upper()
            if i == best_i:
                styled_words.append(r"{\c&H0000E6FF&}" + up + r"{\c&H00FFFFFF&}")
            else:
                styled_words.append(up)
        events.append(f"Dialogue: 0,{fmt(start)},{fmt(end)},Default,,0,0,0,,{' '.join(styled_words)}")
    srt_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")

def _probe_duration(ffmpeg_bin: str, media_path: Path) -> float:
    ffprobe = ffmpeg_bin.replace("ffmpeg.exe", "ffprobe.exe") if "ffmpeg.exe" in ffmpeg_bin else "ffprobe"
    res = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(media_path)],
        capture_output=True, text=True
    )
    try:
        return max(3.0, float(res.stdout.strip()))
    except Exception:
        return 15.0

@jarvis_tool(
    name="hunt_viral_clip_and_narrate",
    description="Download a real viral video clip on a topic, watch its frames with vision AI, add voiceover commentary and captions, and save an MP4 to Video_Output. Do NOT open Firefox.",
    parameters=schema(topic=STRING, required=["topic"]),
)
def hunt_viral_clip_and_narrate(topic: str) -> str:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_topic = re.sub(r"[^a-zA-Z0-9_-]+", "_", topic.strip())[:30] or "viral"
    raw_pattern = str(RAW_DIR / f"{safe_topic}_{stamp}.%(ext)s")

    ytdlp = str(Path(sys.executable).with_name('yt-dlp.exe'))
    if not Path(ytdlp).exists():
        ytdlp = "yt-dlp"

    search_query = f"ytsearch5:{topic} crazy moment short clip"
    cmd = [
        ytdlp,
        search_query,
        "--match-filter", "duration >= 8 & duration <= 55",
        "--max-downloads", "1",
        "-f", "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
        "--merge-output-format", "mp4",
        "--print", "after_move:TITLE::%(title)s||PATH::%(filepath)s",
        "-o", raw_pattern,
        "--no-playlist",
        "--quiet",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")

    clip_title = topic
    raw_file = None
    for line in res.stdout.splitlines():
        if "TITLE::" in line and "||PATH::" in line:
            parts = line.split("||PATH::", 1)
            clip_title = parts[0].replace("TITLE::", "").strip()
            p = Path(parts[1].strip())
            if p.exists():
                raw_file = p

    if not raw_file:
        matches = sorted(RAW_DIR.glob(f"{safe_topic}_{stamp}.*"), key=lambda x: x.stat().st_mtime, reverse=True)
        if matches:
            raw_file = matches[0]

    if not raw_file or not raw_file.exists():
        return f"Could not download a short clip for '{topic}'. Output: {res.stderr[:250]}"

    ffmpeg = _find_ffmpeg()
    visual_desc = _describe_clip_with_vision(ffmpeg, raw_file)
    script = _generate_commentary(topic, clip_title, visual_desc)

    vo_mp3 = RAW_DIR / f"{safe_topic}_{stamp}_vo.mp3"
    srt_file = RAW_DIR / f"{safe_topic}_{stamp}.ass"
    final_mp4 = OUT_DIR / f"{safe_topic}_{stamp}_short.mp4"

    asyncio.run(_tts_to_mp3(script, vo_mp3))
    vo_dur = _probe_duration(ffmpeg, vo_mp3)
    vid_dur = _probe_duration(ffmpeg, raw_file)
    target_dur = min(max(vo_dur + 0.5, vid_dur), 45.0)
    _build_srt(script, vo_dur, srt_file)

    srt_escaped = str(srt_file).replace("\\", "/").replace(":", "\\:")
    fc_sub = (
        "[0:v]split=2[bgv][fgv];"
        "[bgv]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:10[bgblur];"
        "[fgv]scale=1080:1920:force_original_aspect_ratio=decrease[fgfit];"
        "[bgblur][fgfit]overlay=(W-w)/2:(H-h)/2,"
        f"ass='{srt_escaped}'[vout];"
        "[0:a]volume=0.25[bg];[1:a]volume=1.35[vo];[bg][vo]amix=inputs=2:duration=longest[aout]"
    )

    ff_cmd = [
        ffmpeg, "-y",
        "-stream_loop", "-1", "-i", str(raw_file),
        "-i", str(vo_mp3),
        "-t", f"{target_dur:.2f}",
        "-filter_complex", fc_sub,
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k",
        str(final_mp4)
    ]
    ff_res = subprocess.run(ff_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not final_mp4.exists():
        fc_nosub = (
            "[0:v]split=2[bgv][fgv];"
            "[bgv]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:10[bgblur];"
            "[fgv]scale=1080:1920:force_original_aspect_ratio=decrease[fgfit];"
            "[bgblur][fgfit]overlay=(W-w)/2:(H-h)/2[vout];"
            "[0:a]volume=0.25[bg];[1:a]volume=1.35[vo];[bg][vo]amix=inputs=2:duration=longest[aout]"
        )
        ff_cmd_no_sub = [
            ffmpeg, "-y",
            "-stream_loop", "-1", "-i", str(raw_file),
            "-i", str(vo_mp3),
            "-t", f"{target_dur:.2f}",
            "-filter_complex", fc_nosub,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "aac", "-b:a", "192k",
            str(final_mp4)
        ]
        subprocess.run(ff_cmd_no_sub, capture_output=True, text=True)

    if final_mp4.exists():
        return (
            f"Viral Short ready at {final_mp4}!\n"
            f"Source clip: {clip_title}\n"
            f"Visual check: {visual_desc}\n"
            f"Voiceover script: \"{script}\""
        )
    return f"Downloaded clip ({raw_file}), but FFmpeg render failed: {ff_res.stderr[:250]}"






def parse(text: str):
    return None

