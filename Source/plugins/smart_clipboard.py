import json
import urllib.request
import brains
from config import URL
from registry import jarvis_tool, schema, STRING

@jarvis_tool(
    "read_clipboard",
    "Read the current text copied to the Windows clipboard.",
    schema(),
    "low"
)
def read_clipboard() -> str:
    import pyperclip
    text = pyperclip.paste()
    if not text or not text.strip():
        return "Clipboard is currently empty."
    return f"Clipboard content ({len(text)} chars):\n{text[:3000]}"

@jarvis_tool(
    "transform_clipboard",
    "Process whatever is currently in the Windows clipboard (e.g. 'translate to Norwegian', 'summarize', 'fix Python error', 'rewrite professionally') and optionally copy the result back.",
    schema(instruction=STRING, copy_back=STRING),
    "low"
)
def transform_clipboard(instruction: str, copy_back: str = "yes") -> str:
    import pyperclip
    text = pyperclip.paste()
    if not text or not text.strip():
        return "Clipboard is empty—copy something first."

    payload = json.dumps({
        "model": brains.daily(),
        "messages": [
            {"role": "system", "content": "Follow the user's instruction precisely on the provided clipboard text. Return only the clean result without filler."},
            {"role": "user", "content": f"Instruction: {instruction}\n\nClipboard text:\n{text[:6000]}"}
        ],
        "stream": False
    }).encode("utf-8")

    req = urllib.request.Request(f"{URL.rstrip('/')}/api/chat", data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode("utf-8"))["message"]["content"].strip()

    if copy_back.strip().lower() in {"yes", "true", "1"}:
        pyperclip.copy(result)
        return f"Done (and copied result to clipboard):\n{result}"
    return result

def parse(text: str):
    return None

