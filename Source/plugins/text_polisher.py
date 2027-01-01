import ctypes
import json
import os
import threading
import time
import urllib.request
import brains
from config import MODEL
from registry import jarvis_tool, schema, STRING

OLLAMA_URL = "http://localhost:11434/api/generate"
POLISH_MODEL = os.getenv("POLISHER_MODEL", "qwen3:8b").strip()
HOTKEY = os.getenv("POLISHER_HOTKEY", "ctrl+alt+f").strip()

SYSTEM_PROMPT = (
    "Rewrite and fix all spelling, grammar, punctuation, and sentence flow in the user's text "
    "to match the requested tone while keeping their exact meaning. "
    "If tone is 'natural casual', keep slang and casual personality without sounding robotic. "
    "If tone is 'professional', make it clear, polite, well-structured, and business-ready. "
    "If tone is 'funny', add sharp wit and humor while keeping the original point. "
    "Return ONLY the final rewritten text with zero quotes, markdown, or commentary."
)

def _active_window_title() -> str:
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value or ""
    except Exception:
        return ""

def _clean_text(raw_text: str, tone: str = "natural casual") -> str:
    raw_text = (raw_text or "").strip()
    if not raw_text:
        return ""
    tone = (tone or "natural casual").strip()
    prompt = f"{SYSTEM_PROMPT}\nRequested tone: {tone}\n\nText to fix:\n{raw_text}"
    payload = json.dumps({
        "model": brains.daily() if POLISH_MODEL == MODEL else POLISH_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3}
    }).encode("utf-8")
    req = urllib.request.Request(OLLAMA_URL, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        out = (data.get("response") or "").strip()
        if "</think>" in out:
            out = out.split("</think>")[-1].strip()
        return out.strip('"').strip("'") or raw_text

def _grab_fix_paste(tone: str = "natural casual", check_focus: bool = True) -> str:
    try:
        import keyboard
        import pyperclip

        title = _active_window_title().lower()
        if check_focus and (title.startswith("maya •") or "j.a.r.v.i.s" in title or "jarvis" in title or "127.0.0.1" in title):
            keyboard.send("alt+tab")
            time.sleep(0.35)

        pyperclip.copy("")
        keyboard.send("ctrl+a")
        time.sleep(0.12)
        keyboard.send("ctrl+c")
        time.sleep(0.18)
        grabbed = pyperclip.paste()

        if not grabbed or not grabbed.strip():
            return "Could not grab text—make sure your cursor is clicked inside the YouTube comment box."

        fixed = _clean_text(grabbed, tone=tone)
        if fixed:
            pyperclip.copy(fixed)
            time.sleep(0.08)
            keyboard.send("ctrl+v")
            return f"Updated your comment ({tone}): {fixed}"
        return "Could not rewrite the text."
    except Exception as e:
        return f"Text polisher error: {e}"

@jarvis_tool(
    name="fix_my_text",
    description="Grab the text currently typed in the user's YouTube comment box or active text field, fix/rewrite it in the requested tone ('natural casual', 'professional', 'funny'), and paste it back into the box.",
    parameters=schema(tone=STRING),
)
def fix_my_text(tone: str = "natural casual") -> str:
    return _grab_fix_paste(tone=tone, check_focus=True)

def _hotkey_worker():
    try:
        import keyboard
    except Exception:
        return
    keyboard.add_hotkey(HOTKEY, lambda: _grab_fix_paste(tone="natural casual", check_focus=False))
    keyboard.wait()

threading.Thread(target=_hotkey_worker, daemon=True).start()

def parse(text: str):
    return None

