"""Where everything is. The only file that knows the folders of this version and the folders that several programs share.

Maya-4.0/            this version
  Source/            the program. Nothing is written in here while she runs
  Config/            .env with settings and keys, places.json with folders, secrets/ with sign-in files
  Data/              her memory and settings, state/ for small files, output/ for what she makes, workspace/ for notes
  Logs/
Shared/              Models and Voices, only read
"media" is a folder outside with big things that more programs use: ComfyUI, Singer, Music, Assets, My_Clips.
"""
import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent           # Source
if str(BASE.parent) not in sys.path:
    sys.path.append(str(BASE.parent))          # the package Brain, what is new in 4.0
ROOT = Path(os.environ.get('MAYA_HOME') or BASE.parent)      # MAYA_HOME: tests and practice shows have folders of their own
CONFIG,DATA,LOGS = ROOT/'Config',ROOT/'Data',ROOT/'Logs'
SECRETS,STATE,OUTPUT = CONFIG/'secrets',DATA/'state',DATA/'output'
def _settings():
    try:
        return json.loads((CONFIG/'places.json').read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return {}
SET = _settings()
def _place(name,usual):
    text = str(SET.get(name) or '').strip()
    return (ROOT/os.path.expandvars(text)).resolve() if text else Path(usual)
SHARED = _place('shared',BASE.parent.parent/'Shared')
MODELS,VOICES = SHARED/'Models',SHARED/'Voices'
MEDIA = _place('media',Path(BASE.anchor)/'Jarvis')
VOICE_LAB = _place('voice_lab',Path.home()/'Documents'/'Maya-Voice-Lab')
HEALTH = _place('health_file',DATA/'seizures.dpapi')    # one record for every version, see one_record.py
VERSION = str(SET.get('version') or BASE.parent.name.removeprefix('Maya-'))
for folder in (DATA,LOGS,STATE,OUTPUT):
    folder.mkdir(parents=True,exist_ok=True)

def output(name):
    """A folder for what she makes. An old setting that points to the media folder counts as this one: results belong to one version."""
    text = str(name).strip().strip('"')
    path = Path(text) if text else OUTPUT/'Video_Output'
    if path.is_absolute():
        path = OUTPUT/path.relative_to(MEDIA) if path.is_relative_to(MEDIA) and path!=MEDIA else path
    else:
        path = OUTPUT/path
    return path
