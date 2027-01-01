import asyncio
import ctypes
from ctypes import wintypes
import time
import psutil
import pygetwindow as gw
import hands
from registry import jarvis_tool, schema, STRING

TYPE = r"type|typing|write|dictate|enter|insert|paste|put|send|message|reply|respond|answer|tell|say|post|comment|skriv|send|svar"
CLEAR = r"clear|delete|erase|remove|wipe|empty|undo|scratch|backspace|slett|fjern|angre|t\u00f8m"

def _force_focus(hwnd: int):
    user32 = ctypes.windll.user32
    SW_RESTORE = 9
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    fg = user32.GetForegroundWindow()
    cur_tid = ctypes.windll.kernel32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None)
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(fg_tid, cur_tid, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    if fg_tid and fg_tid != cur_tid:
        user32.AttachThreadInput(fg_tid, cur_tid, False)

def _focus_app(app_name: str):
    target = (app_name or "").strip().lower()
    if not target:
        return None
    user32 = ctypes.windll.user32
    wins = [w for w in gw.getAllWindows() if w.title.strip() and not any(x in w.title.lower() for x in ["powershell", "cmd.exe", "maya", "jarvis"])]
    # 1. Match by process name first (finds Discord even when title is a DM or channel name)
    for w in wins:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(w._hWnd, ctypes.byref(pid))
        try:
            pname = psutil.Process(pid.value).name().lower()
        except Exception:
            pname = ""
        if target in pname or target in w.title.lower():
            _force_focus(w._hWnd)
            time.sleep(0.25)
            return w
    return None

def _type_into_cursor(text: str, target_app: str, press_enter: bool) -> str:
    import pyautogui
    import pyperclip

    clean = (text or "").strip()
    if not clean:
        return "Nothing provided to type."

    win = _focus_app(target_app)
    if win and "discord" in (target_app or "").lower():
        # Click inside Discord's bottom message input box (center-bottom of Discord window)
        click_x = win.left + int(win.width * 0.55)
        click_y = win.top + win.height - 42
        pyautogui.click(click_x, click_y)
        time.sleep(0.15)

    old_clip = ""
    try:
        old_clip = pyperclip.paste()
    except Exception:
        pass

    try:
        pyperclip.copy(clean)
        time.sleep(0.08)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.1)
        if press_enter:
            pyautogui.press("enter")
    finally:
        time.sleep(0.15)
        try:
            pyperclip.copy(old_clip)
        except Exception:
            pass

    dest = f" into '{win.title}'" if win else " at your active cursor"
    sent_note = " and pressed Enter" if press_enter else ""
    return f"Typed{dest}{sent_note}: \"{clean}\""

def _edit_cursor_text(mode: str, target_app: str) -> str:
    import pyautogui
    win = _focus_app(target_app)
    if win and "discord" in (target_app or "").lower():
        pyautogui.click(win.left + int(win.width * 0.55), win.top + win.height - 42)
        time.sleep(0.12)
    if mode == "undo":
        pyautogui.hotkey("ctrl", "z")
        action = "Undid last typed text (Ctrl+Z)"
    else:
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.06)
        pyautogui.press("backspace")
        action = "Highlighted all text (Ctrl+A) and deleted it"
    dest = f" in '{win.title}'" if win else " in the active text box"
    return f"{action}{dest}."

@jarvis_tool(
    "type_text_at_cursor",
    "Type or dictate text directly into the currently focused window/text box (or bring Discord, Chrome, or Notepad to the front and type into its chat box). Set press_enter to 'yes' if the user says 'and send' or 'press enter'.",
    schema(text=STRING, target_app=STRING, press_enter=STRING),
    "low"
)
async def type_text_at_cursor(text: str, target_app: str = "", press_enter: str = "no") -> str:
    should_enter = (press_enter or "no").strip().lower() in {"yes", "true", "1", "send", "enter"}
    if not hands.asked(TYPE):
        return hands.NO.format("type", "type hello in Discord")
    try:
        return await asyncio.to_thread(_type_into_cursor, text, target_app, should_enter)
    except Exception as exc:
        return f"Voice typer error: {exc}"

@jarvis_tool(
    "clear_or_undo_text",
    "Highlight all text in the active text box (or target app) and delete it (mode='clear_all'), or undo the last text Maya typed (mode='undo').",
    schema(mode=STRING, target_app=STRING),
    "low"
)
async def clear_or_undo_text(mode: str = "clear_all", target_app: str = "") -> str:
    if not hands.asked(CLEAR):
        return hands.NO.format("clear any text", "clear the text")
    m = (mode or "clear_all").strip().lower()
    clean_mode = "undo" if "undo" in m else "clear_all"
    try:
        return await asyncio.to_thread(_edit_cursor_text, clean_mode, target_app)
    except Exception as exc:
        return f"Text edit error: {exc}"

def parse(text: str):
    return None
