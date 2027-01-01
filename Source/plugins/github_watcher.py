import asyncio
import json
import subprocess
import time
import urllib.request
from pathlib import Path
import places
from registry import jarvis_tool, schema, STRING

STATE_FILE = places.STATE/'github_watch.json'
CHECK_INTERVAL_SECONDS = 600  # Check every 10 minutes
_WATCH_TASK: asyncio.Task | None = None

DEFAULT_REPOS = {
    "TecnaGamer/BeamNG.Earth": {
        "last_release": "",
        "last_commit": "",
        "last_title": "",
        "last_checked": ""
    }
}

def _load_state() -> dict:
    if not STATE_FILE.exists():
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(DEFAULT_REPOS, indent=2), encoding="utf-8")
        return json.loads(json.dumps(DEFAULT_REPOS))
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return json.loads(json.dumps(DEFAULT_REPOS))

def _save_state(data: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

def _gh_get(url: str):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MayaGitHubWatcher/1.0",
            "Accept": "application/vnd.github+json"
        }
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _announce_update(message: str):
    import stage
    if not stage.may(message):
        return               # viewers would hear it, and it got no clear yes
    # 1. Speak aloud via Kokoro-82M if installed, else Windows SAPI voice
    try:
        from kokoro_voice import _synth_and_play
        _synth_and_play(message, "af_heart", 1.0, False)
        return
    except Exception:
        pass
    try:
        safe_msg = message.replace('"', "'")
        ps = f'Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak("{safe_msg}")'
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def _check_repo_once(repo: str, info: dict) -> tuple[bool, str]:
    # Check latest release/tag first, plus latest commit on default branch
    rel_tag = ""
    rel_name = ""
    rel_notes = ""
    try:
        rel = _gh_get(f"https://api.github.com/repos/{repo}/releases/latest")
        rel_tag = (rel.get("tag_name") or "").strip()
        rel_name = (rel.get("name") or rel_tag).strip()
        rel_notes = (rel.get("body") or "").strip()[:300]
    except Exception:
        try:
            tags = _gh_get(f"https://api.github.com/repos/{repo}/tags?per_page=1")
            if tags:
                rel_tag = (tags[0].get("name") or "").strip()
                rel_name = rel_tag
        except Exception:
            pass

    commit_sha = ""
    commit_msg = ""
    try:
        commits = _gh_get(f"https://api.github.com/repos/{repo}/commits?per_page=1")
        if commits:
            commit_sha = (commits[0].get("sha") or "")[:7]
            commit_msg = (commits[0].get("commit", {}).get("message") or "").splitlines()[0][:120]
    except Exception:
        pass

    prev_rel = info.get("last_release", "")
    prev_sha = info.get("last_commit", "")
    first_run = not prev_rel and not prev_sha

    if rel_tag:
        info["last_release"] = rel_tag
        info["last_title"] = rel_name
    if commit_sha:
        info["last_commit"] = commit_sha
    info["last_checked"] = time.strftime("%Y-%m-%d %H:%M:%S")

    if first_run:
        return False, f"Baseline saved for {repo}: version {rel_tag or 'N/A'} (commit {commit_sha}: {commit_msg})"

    if rel_tag and prev_rel and rel_tag != prev_rel:
        alert = f"GitHub update alert! {repo} just released {rel_name} ({rel_tag})."
        if rel_notes:
            alert += f" Notes: {rel_notes}"
        return True, alert

    if commit_sha and prev_sha and commit_sha != prev_sha:
        alert = f"GitHub push alert! {repo} pushed a new update: {commit_msg} (commit {commit_sha})."
        return True, alert

    return False, f"{repo} is still on {rel_tag or commit_sha} ({commit_msg})."

async def _poll_loop():
    await asyncio.sleep(8)
    while True:
        try:
            state = _load_state()
            changed = False
            for repo, info in list(state.items()):
                is_new, msg = await asyncio.to_thread(_check_repo_once, repo, info)
                changed = True
                if is_new:
                    await asyncio.to_thread(_announce_update, msg)
            if changed:
                _save_state(state)
        except Exception:
            pass
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)

def _ensure_bg_loop():
    global _WATCH_TASK
    try:
        loop = asyncio.get_running_loop()
        if _WATCH_TASK is None or _WATCH_TASK.done():
            _WATCH_TASK = loop.create_task(_poll_loop())
    except RuntimeError:
        pass

@jarvis_tool(
    "watch_github_repo",
    "Subscribe Maya to monitor a GitHub repository (e.g. 'TecnaGamer/BeamNG.Earth') in the background and notify you aloud whenever a new release or update is uploaded.",
    schema(repo=STRING),
    "low"
)
async def watch_github_repo(repo: str = "TecnaGamer/BeamNG.Earth") -> str:
    _ensure_bg_loop()
    clean = (repo or "TecnaGamer/BeamNG.Earth").strip().replace("https://github.com/", "").strip("/")
    state = _load_state()
    info = state.setdefault(clean, {"last_release": "", "last_commit": "", "last_title": "", "last_checked": ""})
    _, status = await asyncio.to_thread(_check_repo_once, clean, info)
    _save_state(state)
    return f"Watching {clean} every 10 minutes! {status}"

@jarvis_tool(
    "check_github_updates",
    "Immediately check all watched GitHub repositories (including TecnaGamer/BeamNG.Earth) for new releases, versions, or commits right now.",
    schema(repo=STRING),
    "low"
)
async def check_github_updates(repo: str = "") -> str:
    _ensure_bg_loop()
    state = _load_state()
    target = (repo or "").strip().replace("https://github.com/", "").strip("/")
    if target and target not in state:
        state[target] = {"last_release": "", "last_commit": "", "last_title": "", "last_checked": ""}

    results = []
    for r_name, info in state.items():
        if target and target.lower() not in r_name.lower():
            continue
        is_new, msg = await asyncio.to_thread(_check_repo_once, r_name, info)
        results.append(("NEW! " if is_new else "") + msg)
    _save_state(state)
    return "\n".join(results) if results else "No GitHub repositories watched yet."

def parse(text: str):
    _ensure_bg_loop()
    return None
