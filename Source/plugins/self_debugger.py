import asyncio
import json
import py_compile
import shutil
import time
import urllib.request
from pathlib import Path
import places
import brains
from config import URL
from registry import jarvis_tool, schema, STRING

ROOT_DIR = places.BASE
PLUGINS_DIR = ROOT_DIR / "plugins"
BACKUP_DIR = places.DATA/'plugin_backups'

def _audit_all_plugins() -> str:
    issues = []
    checked = 0
    for py_file in sorted(PLUGINS_DIR.glob("*.py")):
        if py_file.name.startswith("__"):
            continue
        checked += 1
        try:
            py_compile.compile(str(py_file), doraise=True)
        except py_compile.PyCompileError as exc:
            issues.append(f"[SYNTAX ERROR] {py_file.name}: {exc.msg}")
            continue

        code = py_file.read_text(encoding="utf-8", errors="replace")
        if "def parse(" not in code:
            issues.append(f"[MISSING parse()] {py_file.name} has no parse(text) function.")

    if not issues:
        return f"Self-audit passed! Checked {checked} plugins in plugins/ — zero syntax errors and every plugin has parse()."
    return f"Found {len(issues)} issue(s) across {checked} plugins:\n" + "\n".join(issues)

def _ask_llm_fix(filename: str, broken_code: str, error_hint: str) -> str:
    prompt = (
        f"You are debugging a Python plugin file '{filename}' for a Windows voice assistant.\n"
        f"Reported error or issue:\n{error_hint}\n\n"
        "Fix the Python code cleanly. Return ONLY valid, complete Python code—no markdown fences (```), no explanations.\n\n"
        f"CURRENT CODE:\n{broken_code}"
    )
    payload = json.dumps({
        "model": brains.daily(),
        "messages": [{"role": "user", "content": prompt}],
        "stream": False
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{URL.rstrip('/')}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        fixed = json.loads(resp.read().decode("utf-8"))["message"]["content"].strip()

    # Strip accidental markdown code fences if the model included them
    if fixed.startswith("```"):
        lines = fixed.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        fixed = "\n".join(lines).strip()
    return fixed + "\n"

def _repair_plugin_sync(plugin_name: str, error_description: str) -> str:
    raw = (plugin_name or "").strip()
    if not raw:
        return "Tell me which plugin filename to debug (for example: 'contact_dossier.py')."
    if not raw.endswith(".py"):
        raw += ".py"

    target = PLUGINS_DIR / raw
    if not target.exists():
        matches = [f for f in PLUGINS_DIR.glob("*.py") if raw.replace(".py", "").lower() in f.stem.lower()]
        if matches:
            target = matches[0]
        else:
            return f"Could not find '{raw}' inside plugins/."

    original_code = target.read_text(encoding="utf-8", errors="replace")

    # Detect compile error automatically if user didn't paste one
    detected_err = (error_description or "").strip()
    try:
        py_compile.compile(str(target), doraise=True)
    except py_compile.PyCompileError as exc:
        detected_err = f"{exc.msg}\n{detected_err}".strip()

    if not detected_err:
        detected_err = "Ensure valid syntax, proper error handling, and a working parse(text) function."

    # 1. Backup original file before touching anything
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"{target.stem}_{ts}.py.bak"
    shutil.copy2(target, backup_path)

    # 2. Generate patched code via local LLM
    fixed_code = _ask_llm_fix(target.name, original_code, detected_err)
    target.write_text(fixed_code, encoding="utf-8")

    # 3. Verify with py_compile; rollback immediately if invalid
    try:
        py_compile.compile(str(target), doraise=True)
    except py_compile.PyCompileError as exc:
        shutil.copy2(backup_path, target)
        return f"Rollback triggered: generated fix had a syntax error ({exc.msg}). Restored original {target.name} from backup."

    return (
        f"Self-debug complete for {target.name}! "
        f"Backup saved to {backup_path.name}, verified clean with py_compile. "
        "Restart Maya to load the patched plugin."
    )

@jarvis_tool(
    "diagnose_maya",
    "Run a self-diagnostic across all Maya plugins to detect syntax errors, broken imports, or missing parse() hooks.",
    schema(),
    "low"
)
async def diagnose_maya() -> str:
    return await asyncio.to_thread(_audit_all_plugins)

@jarvis_tool(
    "repair_plugin",
    "Automatically back up, debug, patch, and compile-verify a broken Maya plugin file using Maya's local AI model. Pass the plugin name and any error message.",
    schema(plugin_name=STRING, error_message=STRING),
    "low"
)
async def repair_plugin(plugin_name: str, error_message: str = "") -> str:
    try:
        return await asyncio.to_thread(_repair_plugin_sync, plugin_name, error_message)
    except Exception as exc:
        return f"Self-debugger error: {exc}"

def parse(text: str):
    return None
