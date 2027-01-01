import ast
import os
import subprocess
import time
from pathlib import Path
import places
from registry import jarvis_tool, schema

PLUGINS_DIR = places.BASE/'plugins'
OUT_TXT = places.OUTPUT/'Maya_Features_Manual.txt'

def _extract_tools_from_file(py_path: Path) -> list[tuple[str, str]]:
    found = []
    try:
        tree = ast.parse(py_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and getattr(dec.func, "id", "") == "jarvis_tool":
                        args = dec.args
                        t_name = args[0].value if len(args) >= 1 and isinstance(args[0], ast.Constant) else node.name
                        t_desc = args[1].value if len(args) >= 2 and isinstance(args[1], ast.Constant) else (ast.get_docstring(node) or "No description.")
                        found.append((str(t_name), str(t_desc).strip()))
    except Exception:
        pass
    return found

@jarvis_tool(
    "open_features_notepad",
    "Scan all installed Maya plugins, write a complete guide of every feature and what it does into a text file, and open it in Windows Notepad. Use when the user asks for a notepad, list, or manual of all Maya's features.",
    schema(),
    "low"
)
def open_features_notepad() -> str:
    OUT_TXT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "====================================================================",
        "               MAYA AI — COMPLETE FEATURES & COMMANDS GUIDE         ",
        f"               Generated: {time.strftime('%Y-%m-%d %H:%M')}",
        "====================================================================",
        "",
        "HOW TO TALK TO MAYA:",
        "  - Wake Word: Say 'Hey Maya...' followed by any command below.",
        "  - Push-to-Talk: Hold Caps Lock or Mouse 4, speak, and release.",
        "  - Chat Box: Type into 'Type a command...' and press Enter.",
        "",
        "====================================================================",
        "INSTALLED PLUGINS & CAPABILITIES:",
        "====================================================================",
        ""
    ]

    total_tools = 0
    for py_file in sorted(PLUGINS_DIR.glob("*.py")):
        if py_file.name.startswith("__"):
            continue
        tools = _extract_tools_from_file(py_file)
        if not tools:
            continue
        lines.append(f"[{py_file.stem.upper()}]  ({py_file.name})")
        lines.append("-" * 68)
        for t_name, t_desc in tools:
            total_tools += 1
            lines.append(f"  * {t_name}")
            lines.append(f"    What it does: {t_desc}")
            lines.append("")
        lines.append("")

    lines.append("====================================================================")
    lines.append(f"Total Active Tools Scanned: {total_tools}")
    lines.append("====================================================================")

    OUT_TXT.write_text("\n".join(lines), encoding="utf-8")

    try:
        subprocess.Popen(["notepad.exe", str(OUT_TXT)])
    except Exception:
        os.startfile(str(OUT_TXT))

    return f"Scanned {total_tools} active features across your plugins, saved to {OUT_TXT}, and opened it in Notepad!"

def parse(text: str):
    return None
