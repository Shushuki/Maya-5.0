import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
import places
from config import env
from registry import jarvis_tool, schema, STRING

REPO_ROOT = places.ROOT

def _run(cmd: list[str]) -> tuple[int, str]:
    res = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return res.returncode, (res.stdout + "\n" + res.stderr).strip()

def _build_readme() -> str:
    plugins = sorted(p.stem for p in (REPO_ROOT / "plugins").glob("*.py") if not p.name.startswith("_"))
    lines = [
        "# Jarvis 2.1 — Private Personal AI Assistant",
        "",
        f"Last synced: **{datetime.now().strftime('%Y-%m-%d %H:%M')}**",
        "",
        "## Installed Plugins & Capabilities",
        "",
    ]
    for name in plugins:
        lines.append(f"- `{name}`")
    lines.append("")
    return "\n".join(lines)

def _append_changelog(note: str, changed_files: list[str]):
    cl = REPO_ROOT / "CHANGELOG.md"
    existing = cl.read_text(encoding="utf-8") if cl.exists() else "# Changelog\n\n"
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    entry = [f"## [{stamp}] — {note}"]
    for f in changed_files[:25]:
        entry.append(f"- `{f}`")
    entry.append("")
    header = "# Changelog\n\n"
    body = existing[len(header):] if existing.startswith(header) else existing
    cl.write_text(header + "\n".join(entry) + body, encoding="utf-8")

@jarvis_tool(
    name="upload_jarvis_to_github",
    description="Create a private GitHub repo if needed, generate README & CHANGELOG, and push Jarvis code safely.",
    parameters=schema(repo_name=STRING),
)
def upload_jarvis_to_github(repo_name: str = "jarvis-2.1-private") -> str:
    repo_name = (repo_name or "jarvis-2.1-private").strip()
    if not (REPO_ROOT / ".git").exists():
        _run(["git", "init", "-b", "main"])
    (REPO_ROOT / "README.md").write_text(_build_readme(), encoding="utf-8")
    _append_changelog("Initial private backup & feature documentation", ["All active Jarvis plugins & core modules"])
    _run(["git", "add", "-A"])
    _run(["git", "commit", "-m", "Initial Jarvis 2.1 private backup"])
    rc, remote_out = _run(["git", "remote", "get-url", "origin"])
    if rc != 0:
        rc2, create_out = _run(["gh", "repo", "create", repo_name, "--private", "--source=.", "--remote=origin", "--push"])
        if rc2 != 0:
            return f"GitHub repo setup note: {create_out}"
        return f"Private GitHub repository '{repo_name}' created and uploaded with full README & CHANGELOG!"
    rc3, push_out = _run(["git", "push", "-u", "origin", "main"])
    return f"Pushed Maya to private GitHub ({remote_out}). {push_out}"

@jarvis_tool(
    name="sync_github_update",
    description="Commit and push any new or modified Jarvis code to private GitHub with a fresh changelog entry.",
    parameters=schema(custom_note=STRING),
)
def sync_github_update(custom_note: str = "") -> str:
    if not (REPO_ROOT / ".git").exists():
        return upload_jarvis_to_github()
    _, status = _run(["git", "status", "--porcelain"])
    changed = [line[3:].strip() for line in status.splitlines() if line.strip()]
    if not changed:
        return "Maya is already up to date on GitHub—no new changes detected."
    (REPO_ROOT / "README.md").write_text(_build_readme(), encoding="utf-8")
    note = custom_note.strip() or f"Auto-sync ({len(changed)} file{'s' if len(changed)!=1 else ''} updated)"
    _append_changelog(note, changed)
    _run(["git", "add", "-A"])
    _run(["git", "commit", "-m", note])
    rc, push_out = _run(["git", "push", "origin", "main"])
    return f"Synced {len(changed)} updated file(s) to private GitHub with changelog. {push_out}" if rc == 0 else f"Committed locally, push output: {push_out}"

def auto_on() -> bool:
    """Uploading by itself is off. GITHUB_AUTO_SYNC=1 in .env switches it on, after a restart. The two tools above always ask first."""
    return (env("GITHUB_AUTO_SYNC", "") or "").strip().lower() in ("1", "true", "yes", "on")

def _auto_watch_loop():
    last_snapshot = {}
    pending_since = None
    while True:
        time.sleep(5)
        try:
            if not (REPO_ROOT / ".git").exists():
                continue
            snap = {}
            for folder in ("plugins", "python"):
                p = REPO_ROOT / folder
                if p.exists():
                    for f in p.glob("*.py"):
                        snap[str(f)] = f.stat().st_mtime
            if not last_snapshot:
                last_snapshot = snap
                continue
            if snap != last_snapshot:
                last_snapshot = snap
                pending_since = time.time()
            elif pending_since and (time.time() - pending_since) >= 20:
                pending_since = None
                sync_github_update("Automated background sync after code update")
        except Exception:
            pass

if auto_on():
    threading.Thread(target=_auto_watch_loop, daemon=True).start()

def parse(text: str):
    return None

