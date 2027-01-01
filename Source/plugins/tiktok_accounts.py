import asyncio
import os
import subprocess
from registry import jarvis_tool, schema

FIREFOX_PATHS = [
    r"C:\Program Files\Mozilla Firefox\firefox.exe",
    r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Mozilla Firefox\firefox.exe"),
]

def _find_firefox():
    for path in FIREFOX_PATHS:
        if os.path.isfile(path):
            return path
    return "firefox.exe"

@jarvis_tool(
    "switch_tiktok_account",
    "Log in to or switch to one of the user's TikTok accounts (Shadow or Shyshuki / Shy) in Firefox.",
    schema(["account"], account=dict(type="string", minLength=1, maxLength=60)),
    "low",
)
async def switch_tiktok_account(account=""):
    key = account.strip().lower()
    container = "Shyshuki" if "shy" in key else "Shadow"
    url = f"ext+container:name={container}&url=https://tiktok.com"
    exe = _find_firefox()
    await asyncio.to_thread(subprocess.Popen, [exe, "-new-tab", url])
    return f"Opening {container} TikTok in Firefox."

def parse(text: str):
    return None

