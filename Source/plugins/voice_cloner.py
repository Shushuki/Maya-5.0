import re, threading
from datetime import datetime
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

SAMPLE_DIR = places.OUTPUT/'Voice_Samples'
OUT_DIR = places.OUTPUT/'Cloned_Audio'
_F5 = None
_LOCK = threading.Lock()

def _get_f5():
    global _F5
    with _LOCK:
        if _F5 is None:
            from f5_tts.api import F5TTS
            _F5 = F5TTS(device="cpu")
        return _F5

def _latest_sample() -> Path | None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(
        [p for p in SAMPLE_DIR.iterdir() if p.suffix.lower() in (".wav", ".mp3", ".flac", ".ogg")],
        key=lambda x: x.stat().st_mtime,
        reverse=True,
    )
    return files[0] if files else None

@jarvis_tool(
    name="record_voice_clone_sample",
    description="Record a 10-second clean microphone sample of the user's voice and save it to Voice_Samples for local voice cloning.",
    parameters=schema(profile_name=STRING),
)
def record_voice_clone_sample(profile_name: str = "my_voice") -> str:
    import sounddevice as sd
    import soundfile as sf
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", (profile_name or "my_voice").strip()) or "my_voice"
    out_wav = SAMPLE_DIR / f"{safe}.wav"
    fs = 24000
    audio = sd.rec(int(10 * fs), samplerate=fs, channels=1, dtype="float32")
    sd.wait()
    sf.write(str(out_wav), audio, fs)
    return f"Recorded 10-second voice sample cleanly to {out_wav}! Now ask me to speak using your cloned voice."

@jarvis_tool(
    name="clone_voice_speak",
    description="Generate speech audio (.wav) cloning the user's voice sample from Voice_Samples for any text or script, and save it to Cloned_Audio.",
    parameters=schema(text=STRING, language=STRING, required=["text"]),
)
def clone_voice_speak(text: str, language: str = "en") -> str:
    sample = _latest_sample()
    if not sample:
        return "No voice sample found in Voice_Samples yet. Say 'record my voice sample for 10 seconds' first."
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_wav = OUT_DIR / f"cloned_{stamp}.wav"
    f5 = _get_f5()
    f5.infer(
        ref_file=str(sample),
        ref_text="",
        gen_text=text.strip(),
        file_wave=str(out_wav),
    )
    return f"Cloned voice audio generated at {out_wav} using sample '{sample.name}'!"

def parse(text: str):
    return None

