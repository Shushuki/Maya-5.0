from pathlib import Path
import os
import sys
from dotenv import load_dotenv
from urllib.parse import urlsplit
import places

BASE = Path(__file__).resolve().parent.parent       # the folder with Start.cmd and .env
CODE,PLUGINS,SETUP,INTERFACE,SOUNDS,DOCS = (BASE/n for n in ('python','plugins','setup','interface','sounds','docs'))
CONFIG,LOGS,SECRETS = places.CONFIG,places.LOGS,places.SECRETS
DATA = places.DATA                                  # everything that he learns, stores or logs. Never program code
MODELS = places.MODELS                              # speech and hand models
DATA.mkdir(exist_ok=True)
if str(SETUP) not in sys.path:
    sys.path.append(str(SETUP))
ENV = CONFIG/'.env'
load_dotenv(ENV)
env = os.getenv
URL = (env('OLLAMA_URL','').strip() or env('OLLAMA_BASE_URL','').strip() or 'http://127.0.0.1:11434').rstrip('/').removesuffix('/v1')
if urlsplit(URL).hostname not in ('localhost','127.0.0.1','::1') or urlsplit(URL).scheme != 'http':
    raise ValueError('Use local HTTP Ollama')
def title():
    """How he addresses the user. HONORIFIC is the older name of the same setting."""
    return ' '.join((env('USER_TITLE','').strip() or env('HONORIFIC','').strip() or 'Sir').split())[:40]
def vault():
    """The folder of the Obsidian vault, or None. Looked at again each time, because a vault can be on a drive that is not there."""
    text = env('OBSIDIAN_VAULT','').strip().strip('"')
    path = Path(text).expanduser() if text else None
    return path if path and path.is_absolute() and path.is_dir() else None
def subfolder():
    """Our own folder in the vault. Never a way out of it."""
    parts = [p for p in env('OBSIDIAN_SUBFOLDER','Jarvis').replace('\\','/').split('/') if p.strip(' .') and ':' not in p]
    return '/'.join(parts) or 'Jarvis'
MODEL = env('MODEL','qwen3:8b')
VISION = env('VISION_MODEL','qwen3-vl:4b')
PORT = int(env('PORT','8766'))
# Telegram. The token is taken out of the environment, so no program that Jarvis starts can read it. Empty: Telegram stays off.
TELEGRAM_BOT_TOKEN = os.environ.pop('TELEGRAM_BOT_TOKEN','').strip()
def obs():
    """(address, port, password) of OBS Studio. Read again each time, because OBS-Setup.cmd can change them."""
    host,port = env('OBS_HOST','').strip().lower(),env('OBS_PORT','').strip()
    # 127.0.0.1, because Windows first waits for the other kind of address with "localhost".
    return '127.0.0.1' if host in ('','localhost') else host,int(port) if port.isdigit() else 4455,env('OBS_PASSWORD','') or ''
# Only for judging how a recording sounds, and only after a yes each time. Also taken out of the environment.
GEMINI_API_KEY = os.environ.pop('GEMINI_API_KEY','').strip()
OPENAI_API_KEY = os.environ.pop('OPENAI_API_KEY','').strip()
_number = env('TELEGRAM_ALLOWED_USER_ID','').strip()
TELEGRAM_ALLOWED_USER_ID = int(_number) if _number.isascii() and _number.isdigit() else 0
ORIGIN = f'http://127.0.0.1:{PORT}'
RECORDINGS = DATA/'recordings'
WORK = DATA/'workspace'                             # notes and other files that he makes for the user
WORK.mkdir(parents=True,exist_ok=True)
# "workspace" alone is his own folder. Everything else is a path, or a folder next to Start.cmd.
ROOTS = [(WORK if p.strip().strip('/\\').lower().replace('\\','/') in ('workspace','docs/workspace') else BASE / Path(p.strip()).expanduser()).resolve()
         for p in env('FILE_ROOTS','workspace').split(';') if p.strip()]
if not ROOTS or any(not p.is_dir() or p.parent == p for p in ROOTS):
    raise ValueError('Choose existing approved folders, excluding drive roots')
# QWEN_TTS_URL, QWEN_TTS_VOICE and QWEN_TTS_RATE are read in qwen_tts.py. VOICE below is Piper, the local voice when that server is off.
VOICE = MODELS/(env('VOICE','en_GB-alan-medium')+'.onnx')
# 'realtime' uses RealtimeTTS / RealtimeSTT when Realtime-Voice-Setup.cmd has installed them. Anything else: the usual voices and hearing.
TTS_ENGINE = env('TTS_ENGINE','').strip().lower()
STT_ENGINE = env('STT_ENGINE','').strip().lower()
