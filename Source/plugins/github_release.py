import asyncio
import json
import os
import subprocess
import urllib.request
from pathlib import Path
import places
import brains
from config import URL
from registry import jarvis_tool, schema, STRING

REPO_ROOT = places.ROOT
NOTES_OUT = REPO_ROOT / "RELEASE_NOTES.md"

def _collect_changes() -> str:
    sections = []
    # 1. Recent git commits if inside a git repo
    try:
        res = subprocess.run(
            ["git", "log", "-n", "25", "--pretty=format:- %s (%ad)", "--date=short"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=8
        )
        if res.returncode == 0 and res.stdout.strip():
            sections.append("Recent Git Commits:\n" + res.stdout.strip())
    except Exception:
        pass

    # 2. Installed plugins and their tool descriptions
    plugins_dir = REPO_ROOT / "plugins"
    if plugins_dir.exists():
        plugin_lines = []
        for py_file in sorted(plugins_dir.glob("*.py")):
            if py_file.name.startswith("__"):
                continue
            plugin_lines.append(f"- {py_file.name}")
        if plugin_lines:
            sections.append("Active Plugins in plugins/:\n" + "\n".join(plugin_lines))

    return "\n\n".join(sections) if sections else "Initial release of Maya custom plugins and upgrades."

def _draft_notes_with_llm(version: str, title: str, raw_changes: str) -> str:
    prompt = (
        f"Write clean, well-organized GitHub Release Notes in Markdown for release '{version}' ({title}).\n"
        "Group changes under clear headings like '## New Plugins & Features', '## Improvements', and '## Summary'.\n"
        "Keep bullet points concise and accurate based ONLY on these project details:\n\n"
        f"{raw_changes}"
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
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8"))["message"]["content"].strip()

def _publish_to_github(repo: str, version: str, title: str, notes: str) -> str:
    # Method 1: Use GitHub CLI (gh) if installed and authenticated
    try:
        gh_check = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, timeout=6)
        if gh_check.returncode == 0:
            cmd = ["gh", "release", "create", version, "--title", title, "--notes-file", str(NOTES_OUT)]
            if repo:
                cmd.extend(["--repo", repo])
            pub = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=20)
            if pub.returncode == 0:
                return f"Published live GitHub Release {version}: {pub.stdout.strip()}"
            return f"gh release error: {pub.stderr.strip()}"
    except FileNotFoundError:
        pass

    # Method 2: Fallback to GitHub REST API if GITHUB_TOKEN is set
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token and repo:
        api_url = f"https://api.github.com/repos/{repo}/releases"
        body = json.dumps({
            "tag_name": version,
            "name": title,
            "body": notes,
            "draft": False,
            "prerelease": False
        }).encode("utf-8")
        req = urllib.request.Request(
            api_url,
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "MayaReleaseManager/1.0",
                "Content-Type": "application/json"
            },
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return f"Published live GitHub Release {version}: {data.get('html_url', '')}"

    return (
        f"Drafted release notes to {NOTES_OUT} and copied to clipboard! "
        "To publish directly to GitHub, run 'winget install GitHub.cli' + 'gh auth login' once (or set GITHUB_TOKEN)."
    )

@jarvis_tool(
    "create_github_release",
    "Generate structured GitHub release notes summarizing all added plugins and changes, and optionally publish a live GitHub Release. Set publish to 'yes' to push to GitHub, or 'no' to draft/preview first.",
    schema(version=STRING, title=STRING, repo=STRING, publish=STRING),
    "high"        # it can publish something, so it asks first
)
async def create_github_release(
    version: str = "v1.0.0",
    title: str = "Maya Custom Plugins & Upgrades",
    repo: str = "",
    publish: str = "no"
) -> str:
    ver = (version or "v1.0.0").strip()
    rel_title = (title or f"Maya Release {ver}").strip()
    clean_repo = (repo or "").strip().replace("https://github.com", "").strip("/")
    should_publish = (publish or "no").strip().lower() in {"yes", "true", "1", "publish"}

    try:
        raw = await asyncio.to_thread(_collect_changes)
        notes = await asyncio.to_thread(_draft_notes_with_llm, ver, rel_title, raw)
        NOTES_OUT.write_text(notes + "\n", encoding="utf-8")
        try:
            import pyperclip
            pyperclip.copy(notes)
        except Exception:
            pass

        if should_publish:
            status = await asyncio.to_thread(_publish_to_github, clean_repo, ver, rel_title, notes)
            return f"{status}\n\n{notes}"

        return f"Release notes drafted to {NOTES_OUT} (and copied to clipboard):\n\n{notes}"
    except Exception as exc:
        return f"GitHub release error: {exc}"

def parse(text: str):
    return None
