import subprocess
from registry import jarvis_tool, schema, STRING

@jarvis_tool(
    "set_app_volume",
    "Set volume (0 to 100) or mute/unmute a specific Windows application like chrome, discord, spotify, or a game.",
    schema(app_name=STRING, level=STRING),
    "low"
)
def set_app_volume(app_name: str, level: str = "50") -> str:
    try:
        from pycaw.pycaw import AudioUtilities
        target = app_name.strip().lower().replace(".exe", "")
        vol = max(0, min(100, int(level))) / 100.0
        matched = []
        for session in AudioUtilities.GetAllSessions():
            if session.Process:
                pname = session.Process.name().lower()
                if target in pname:
                    iface = session.SimpleAudioVolume
                    iface.SetMute(vol == 0.0, None)
                    iface.SetMasterVolume(vol, None)
                    matched.append(session.Process.name())
        if not matched:
            return f"No active audio stream found matching '{app_name}'."
        return f"Set {', '.join(set(matched))} volume to {int(vol * 100)}%."
    except Exception as exc:
        return f"App volume error: {exc}"

@jarvis_tool(
    "control_window",
    "Focus, minimize, maximize, or close an open window by title (e.g., Chrome, Discord, OBS, Steam).",
    schema(title=STRING, action=STRING),
    "low"
)
def control_window(title: str, action: str = "focus") -> str:
    try:
        import pygetwindow as gw
        matches = [w for w in gw.getAllWindows() if title.lower() in w.title.lower() and w.title.strip()]
        if not matches:
            return f"No open window found matching '{title}'."
        win = matches[0]
        act = action.strip().lower()
        if act in {"focus", "show", "front", "activate"}:
            if win.isMinimized:
                win.restore()
            win.activate()
            return f"Brought '{win.title}' to front."
        if act in {"minimize", "hide"}:
            win.minimize()
            return f"Minimized '{win.title}'."
        if act in {"maximize", "fullscreen"}:
            win.maximize()
            return f"Maximized '{win.title}'."
        if act in {"close", "quit"}:
            win.close()
            return f"Closed '{win.title}'."
        return f"Unknown action '{action}'. Use focus, minimize, maximize, or close."
    except Exception as exc:
        return f"Window control error: {exc}"

@jarvis_tool(
    "list_open_windows",
    "List all currently open visible application windows on the PC.",
    schema(),
    "low"
)
def list_open_windows() -> str:
    import pygetwindow as gw
    titles = [w.title.strip() for w in gw.getAllWindows() if w.title.strip() and w.visible]
    return "Open windows: " + (", ".join(dict.fromkeys(titles)) if titles else "None")

@jarvis_tool(
    "snap_side_by_side",
    "Move and tile two open application windows side-by-side (left half and right half) on a chosen monitor (left, right, middle, or primary). Use this tool only when the user explicitly asks to put, place, tile, or arrange two apps (including OBS, Discord, Chrome, Spotify) beside each other or on the left/right monitor.",
    schema(left_app=STRING, right_app=STRING, monitor=STRING),
    "low"
)
def snap_side_by_side(left_app: str = "", right_app: str = "", monitor: str = "primary") -> str:
    try:
        import ctypes
        from ctypes import wintypes
        import pygetwindow as gw

        user32 = ctypes.windll.user32
        monitors = []
        MONITORENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

        def _cb(hMonitor, hdcMonitor, lprcMonitor, dwData):
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            user32.GetMonitorInfoW(hMonitor, ctypes.byref(mi))
            w = mi.rcWork
            monitors.append({"left": w.left, "top": w.top, "width": w.right - w.left, "height": w.bottom - w.top, "primary": bool(mi.dwFlags & 1)})
            return 1

        user32.EnumDisplayMonitors(0, 0, MONITORENUMPROC(_cb), 0)
        monitors.sort(key=lambda m: m["left"])

        mon_key = (monitor or "primary").strip().lower()
        target_mon = next((m for m in monitors if m["primary"]), monitors[0])
        if "left" in mon_key or "1" in mon_key:
            target_mon = monitors[0]
        elif "right" in mon_key or "2" in mon_key:
            target_mon = monitors[-1]
        elif ("mid" in mon_key or "center" in mon_key) and len(monitors) >= 3:
            target_mon = monitors[len(monitors) // 2]

        half_w = target_mon["width"] // 2
        all_wins = [w for w in gw.getAllWindows() if w.title.strip()]

        def _pick(name: str):
            key = name.strip().lower()
            if not key:
                return gw.getActiveWindow()
            # Prefer exact/prefix app title matches first, avoiding PowerShell/Command Prompt windows
            clean = [w for w in all_wins if not any(x in w.title.lower() for x in ["powershell", "cmd.exe", "command prompt"])]
            for w in clean:
                if w.title.lower().startswith(key) or f" - {key}" in w.title.lower():
                    return w
            for w in clean:
                if key in w.title.lower():
                    return w
            return None

        w_left = _pick(left_app)
        w_right = _pick(right_app)

        if not w_left or not w_right:
            return f"Could not find both windows (left='{left_app or 'active'}', right='{right_app}'). Make sure both apps are open (not minimized to tray)."

        SW_RESTORE = 9
        SWP_NOZORDER = 0x0004
        SWP_SHOWWINDOW = 0x0040
        for win, offset_x in [(w_left, 0), (w_right, half_w)]:
            hwnd = win._hWnd
            user32.ShowWindow(hwnd, SW_RESTORE)
            x = target_mon["left"] + offset_x
            y = target_mon["top"]
            # Move twice so Windows applies target monitor DPI scaling cleanly
            user32.SetWindowPos(hwnd, 0, x, y, half_w, target_mon["height"], SWP_NOZORDER | SWP_SHOWWINDOW)
            user32.SetWindowPos(hwnd, 0, x, y, half_w, target_mon["height"], SWP_NOZORDER | SWP_SHOWWINDOW)

        return f"Snapped '{w_left.title}' and '{w_right.title}' side-by-side on your {mon_key} monitor."
    except Exception as exc:
        return f"Side-by-side snap error: {exc}"

def parse(text: str):
    return None

