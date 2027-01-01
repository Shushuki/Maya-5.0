import json
import re
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

MAP_PATH = places.STATE/'my_speech_map.json'
LAST_TRANSCRIPT_PATH = places.STATE/'last_transcript.txt'

def _load_map() -> dict:
    if MAP_PATH.exists():
        try:
            return json.loads(MAP_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def _save_map(data: dict):
    MAP_PATH.parent.mkdir(parents=True, exist_ok=True)
    MAP_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def normalize_speech(text: str) -> str:
    if not text:
        return text
    LAST_TRANSCRIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    LAST_TRANSCRIPT_PATH.write_text(text, encoding="utf-8")
    mapping = _load_map()
    result = text
    for heard, actual in sorted(mapping.items(), key=lambda x: len(x[0]), reverse=True):
        pattern = re.compile(r"\b" + re.escape(heard) + r"\b", re.IGNORECASE)
        result = pattern.sub(actual, result)
    return result

@jarvis_tool(
    name="teach_jarvis_word",
    description="Teach Maya a personal phonetic speech correction when Whisper mishears a word.",
    parameters=schema(heard_phrase=STRING, actual_word=STRING, required=["heard_phrase", "actual_word"]),
)
def teach_jarvis_word(heard_phrase: str, actual_word: str) -> str:
    mapping = _load_map()
    mapping[heard_phrase.strip().lower()] = actual_word.strip()
    _save_map(mapping)
    return f"Learned: whenever I hear '{heard_phrase}', I will understand '{actual_word}'."

@jarvis_tool(
    name="correct_last_transcription",
    description="Correct a misheard word from the user's previous voice message without repeating the misheard word.",
    parameters=schema(actual_word=STRING, required=["actual_word"]),
)
def correct_last_transcription(actual_word: str) -> str:
    if not LAST_TRANSCRIPT_PATH.exists():
        return "I don't have a previous voice transcription saved yet."
    last = LAST_TRANSCRIPT_PATH.read_text(encoding="utf-8").strip()
    return f"Saved '{actual_word}' to your vocabulary. Last transcription was: '{last}'. Tell me which phrase in it meant '{actual_word}' if you want an exact rule."

def parse(text: str):
    return None

