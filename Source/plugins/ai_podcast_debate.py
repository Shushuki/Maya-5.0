import asyncio, json, os, re, subprocess, urllib.request
from datetime import datetime
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

HOST_DIR = places.OUTPUT/'Podcast_Hosts'
OUT_DIR = places.OUTPUT/'Video_Output'
OLLAMA_URL = "http://localhost:11434/api/generate"
CREATIVE_MODEL = os.getenv("CREATIVE_MODEL", "huihui_ai/qwen3-abliterated:14b-v2").strip()
FALLBACK_MODEL = "qwen3:8b"

def _find_ffmpeg() -> str:
    for c in (str(places.MEDIA/'ffmpeg/bin/ffmpeg.exe'), r"C:\ffmpeg\bin\ffmpeg.exe", "ffmpeg"):
        if c == "ffmpeg" or Path(c).exists():
            return c
    return "ffmpeg"

def _probe_duration(ffmpeg_bin: str, media_path: Path) -> float:
    ffprobe = ffmpeg_bin.replace("ffmpeg.exe", "ffprobe.exe") if "ffmpeg.exe" in ffmpeg_bin else "ffprobe"
    res = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(media_path)], capture_output=True, text=True)
    try:
        return max(0.4, float(res.stdout.strip()))
    except Exception:
        return 2.5

def _ensure_default_avatars() -> tuple[Path, Path]:
    from PIL import Image, ImageDraw, ImageFont
    HOST_DIR.mkdir(parents=True, exist_ok=True)
    a_path, b_path = HOST_DIR / "host_a.png", HOST_DIR / "host_b.png"
    for path, bg, ring, label in [(a_path, (20, 35, 65), (0, 210, 255), "MAX"), (b_path, (55, 22, 65), (255, 195, 0), "NOVA")]:
        if path.exists():
            continue
        img = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((16, 16, 496, 496), fill=bg + (245,), outline=ring + (255,), width=14)
        d.ellipse((186, 115, 326, 255), fill=ring + (230,))
        d.pieslice((116, 265, 396, 470), start=180, end=360, fill=ring + (210,))
        try:
            font = ImageFont.truetype("arialbd.ttf", 44)
        except Exception:
            font = ImageFont.load_default()
        tw = d.textbbox((0, 0), label, font=font)[2]
        d.text(((512 - tw) // 2, 405), label, fill=(255, 255, 255, 255), font=font)
        img.save(path)
    return a_path, b_path

def _write_debate_script(topic: str) -> list[tuple[str, str]]:
    prompt = (
        f"Write a fast-paced 6-line podcast debate for a 25-second vertical Short about: {topic}\n"
        "MAX: bold, energetic, takes the wild/pro side.\nNOVA: sharp, skeptical, witty counterpoints.\n"
        "Format EVERY line strictly as `MAX: ...` or `NOVA: ...` alternating speakers, 8-14 words each. "
        "Start with a hook and end with a spicy question for the comments. Return ONLY the 6 lines."
    )
    raw = ""
    for model in (CREATIVE_MODEL, FALLBACK_MODEL):
        try:
            payload = json.dumps({"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0.75}}).encode("utf-8")
            req = urllib.request.Request(OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                out = (json.loads(resp.read().decode("utf-8")).get("response") or "").strip()
                if "</think>" in out:
                    out = out.split("</think>")[-1].strip()
                if out:
                    raw = out
                    break
        except Exception:
            continue
    turns = []
    for line in raw.splitlines():
        m = re.match(r"^\s*(MAX|NOVA)\s*:\s*(.+)$", line.strip(), re.IGNORECASE)
        if m:
            turns.append((m.group(1).upper(), m.group(2).strip().strip('"')))
    if len(turns) < 2:
        turns = [
            ("MAX", f"Let's be honest, {topic} is completely changing the game right now."),
            ("NOVA", "Hold on, you're ignoring the biggest flaw nobody wants to talk about."),
            ("MAX", "People said the exact same thing five years ago and look at us now."),
            ("NOVA", "Fair point, until it backfires on everyone who jumped in blind."),
            ("MAX", "So tell us in the comments—whose side are you actually on?"),
        ]
    return turns[:8]

async def _render_turn_audio(turns: list[tuple[str, str]], work_dir: Path) -> list[tuple[str, str, Path]]:
    import edge_tts
    res = []
    for idx, (sp, tx) in enumerate(turns):
        v = "en-US-AndrewMultilingualNeural" if sp == "MAX" else "en-US-AvaMultilingualNeural"
        mp3 = work_dir / f"turn_{idx:02d}.mp3"
        await edge_tts.Communicate(tx, voice=v, rate="+8%").save(str(mp3))
        res.append((sp, tx, mp3))
    return res

def _build_ass(timeline: list[tuple[float, float, str, str]], ass_path: Path):
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,Arial Black,52,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,340,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    fmt = lambda t: f"{int(t//3600)}:{int((t%3600)//60):02d}:{int(t%60):02d}.{int((t-int(t))*100):02d}"
    events = []
    for s, e, sp, tx in timeline:
        words = tx.split()
        if not words:
            continue
        chunks = [words[i:i+3] for i in range(0, len(words), 3)]
        step = max(0.35, (e - s) / len(chunks))
        tcol = r"{\c&H00FFE600&}" if sp == "MAX" else r"{\c&H0000E6FF&}"
        for ci, grp in enumerate(chunks):
            cs, ce = s + ci * step, min(e, s + (ci + 1) * step)
            bi = max(range(len(grp)), key=lambda i: len(re.sub(r"[^a-zA-Z0-9]", "", grp[i])))
            styled = [f"{tcol}{sp}:{{\\c&H00FFFFFF&}}"] + [
                (r"{\c&H0000E6FF&}" + w.upper() + r"{\c&H00FFFFFF&}") if wi == bi else w.upper()
                for wi, w in enumerate(grp)
            ]
            events.append(f"Dialogue: 0,{fmt(cs)},{fmt(ce)},Default,,0,0,0,,{' '.join(styled)}")
    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")

@jarvis_tool(
    name="update_podcast_hosts",
    description="Grab the 2 newest generated jarvis_image pictures from her results, crop them into glowing circular podcast avatars for MAX and NOVA, and save them to Podcast_Hosts.",
    parameters=schema(),
)
def update_podcast_hosts() -> str:
    from PIL import Image, ImageDraw
    imgs = sorted((p for d in (places.OUTPUT,places.MEDIA/"Comfy_Output") for p in d.rglob("jarvis_image_*.png")), key=lambda x: x.stat().st_mtime, reverse=True)
    if len(imgs) < 2:
        return f"Found only {len(imgs)} jarvis_image file(s)—generate 2 host portraits first!"
    HOST_DIR.mkdir(parents=True, exist_ok=True)
    def make_circle(src: Path, dst: Path, ring: tuple):
        im = Image.open(src).convert("RGBA").resize((512, 512), Image.LANCZOS)
        mask = Image.new("L", (512, 512), 0)
        ImageDraw.Draw(mask).ellipse((16, 16, 496, 496), fill=255)
        out = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        out.paste(im, (0, 0), mask)
        ImageDraw.Draw(out).ellipse((16, 16, 496, 496), outline=ring, width=14)
        out.save(dst)
    make_circle(imgs[1], HOST_DIR / "host_a.png", (0, 210, 255, 255))
    make_circle(imgs[0], HOST_DIR / "host_b.png", (255, 195, 0, 255))
    return f"Updated MAX ({imgs[1].name}) and NOVA ({imgs[0].name}) as glowing circular podcast avatars!"
@jarvis_tool(
    name="create_podcast_debate_short",
    description="Generate a 2-character AI podcast debate video (9:16 MP4) with two contrasting voices, reactive speaking avatars, and yellow-highlighted captions saved to Video_Output. Do NOT open Firefox.",
    parameters=schema(topic=STRING, required=["topic"]),
)
def create_podcast_debate_short(topic: str) -> str:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", topic.strip())[:28] or "debate"
    work_dir = HOST_DIR / f"tmp_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = _find_ffmpeg()
    host_a, host_b = _ensure_default_avatars()
    turns = _write_debate_script(topic)
    audio_turns = asyncio.run(_render_turn_audio(turns, work_dir))
    timeline, cur, clines = [], 0.0, []
    for sp, tx, mp3 in audio_turns:
        dur = _probe_duration(ffmpeg, mp3)
        timeline.append((cur, cur + dur, sp, tx))
        cur += dur
        clines.append(f"file '{str(mp3).replace(chr(92), '/')}'")
    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text("\n".join(clines) + "\n", encoding="utf-8")
    full_audio = work_dir / "debate_full.mp3"
    subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(full_audio)], capture_output=True)
    ass_file = work_dir / "debate.ass"
    _build_ass(timeline, ass_file)
    final_mp4 = OUT_DIR / f"podcast_{safe}_{stamp}.mp4"
    mw = "+".join([f"between(t,{s:.2f},{e:.2f})" for s, e, sp, _ in timeline if sp == "MAX"]) or "0"
    nw = "+".join([f"between(t,{s:.2f},{e:.2f})" for s, e, sp, _ in timeline if sp == "NOVA"]) or "0"
    ass_esc = str(ass_file).replace("\\", "/").replace(":", "\\:")
    fc = (
        f"color=c=#0b1020:s=1080x1920:d={cur:.2f}[bg];"
        f"[0:v]format=rgba,scale='if({mw},440,370)':'if({mw},440,370)':eval=frame[avA];"
        f"[1:v]format=rgba,scale='if({nw},440,370)':'if({nw},440,370)':eval=frame[avB];"
        "[bg][avA]overlay=x=70:y=560+10*sin(t*5):eval=frame[t1];"
        "[t1][avB]overlay=x=W-w-70:y=560+10*cos(t*5):eval=frame,"
        f"ass='{ass_esc}'[vout]"
    )
    res = subprocess.run([
        ffmpeg, "-y", "-loop", "1", "-t", f"{cur:.2f}", "-i", str(host_a),
        "-loop", "1", "-t", f"{cur:.2f}", "-i", str(host_b), "-i", str(full_audio),
        "-filter_complex", fc, "-map", "[vout]", "-map", "2:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_mp4)
    ], capture_output=True, text=True, encoding="utf-8", errors="replace")
    for f in work_dir.glob("*"):
        f.unlink(missing_ok=True)
    work_dir.rmdir()
    if final_mp4.exists():
        return f"2-Character Podcast Debate video ready at {final_mp4}!\n\nScript:\n" + "\n".join([f"{sp}: {tx}" for sp, tx in turns])
    return f"Podcast render failed: {res.stderr[:250]}"


def parse(text: str):
    return None

