# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# pc_rules.py - what PC control (pc__...), the older desktop tools (desk__...) and Blender's Python may do. One place for all of it.
# A chat with "Full control" is never asked, refused or looked at here: how() says "free" and everything goes through.
#   how()      "free" Full control | "hands" nobody is watching (Magic, KryoSuite's own jobs) | "yes" the same, but a person said yes to exactly this step | "ask" an ordinary chat
#   verdict()  nobody is watching: None = the usual rules decide, else ("ask" = into the Waiting list, or "refused", why)
#   ready()    just before a step runs: the arguments as they may go out, with how() for the last look, or an error with the plain reason
#   start_line() the first install's PC control gets the last look, too
#   window()   '' or the reason why nothing may be clicked or typed there: KryoSuite itself, command windows, password and permission windows.
#              pc_run.py asks it once more inside PC control, at the very moment of the click, when the exact place is known.
# Standard library only, so it also runs under PC control's own Python.
import ctypes, os, re
from ctypes import wintypes

INPUT = {"Click", "Type", "Scroll", "Move", "Shortcut", "MultiSelect", "MultiEdit"}
SHELLS = {"cmd", "powershell", "pwsh", "powershell_ise", "windowsterminal", "wt", "openconsole", "conhost", "bash", "wsl", "mintty", "regedit"}
SHELL_CLASS = {"ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow", "mintty"}
STARTERS = {"searchhost", "searchapp", "startmenuexperiencehost", "explorer"}     # what is typed there starts programs: Start, taskbar, desktop, a folder's address line
EDITORS = {"code", "cursor", "devenv", "idea64", "pycharm64", "webstorm64", "rider64", "clion64", "sublime_text", "notepad++", "windsurf", "zed"}      # with a command window inside
SYSTEM = {"systemsettings", "taskmgr", "mmc", "control"}      # Windows' own settings and tools
FRAME = "applicationframehost"       # the frame around Settings and other apps from Windows: what counts is the program inside
INPUT_DESK = {"left_click", "right_click", "middle_click", "double_click", "triple_click", "left_click_drag", "mouse_move", "left_mouse_down", "left_mouse_up", "type", "key", "hold_key", "scroll"}
RULE = "kryo_rule"                   # goes along with a step to pc_run.py, which takes it off again
COMPANION, OWN = "", 0                     # the folder of an added desktop companion and the number of KryoSuite's own program: home_server says both
desk_place = lambda c: tuple(c)      # home_server: where a place of the desktop tools lies on the screen
SECRET = {"consent", "credentialuibroker", "logonui", "lockapp", "sechealthui", "securityhealthsystray", "1password", "bitwarden", "keepass", "keepassxc", "lastpass", "dashlane", "protonpass"}
BROWSERS = {"chrome", "msedge", "brave", "firefox", "opera", "vivaldi", "arc", "librewolf", "waterfox", "iexplore"}
START_SHELL = re.compile(r"\b(cmd|command prompt|eingabeaufforderung|power ?shell|pwsh|terminal|bash|wsl|ubuntu|run|regedit|registry editor|python|task manager|task scheduler)\b", re.I)


def _program(k, pid):
    p, name = k.OpenProcess(0x1000, False, pid), "?"
    if p:
        b, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        if k.QueryFullProcessImageNameW(p, 0, b, ctypes.byref(n)):
            name = b.value.replace("/", "\\").rsplit("\\", 1)[-1].lower().rsplit(".", 1)[0]
        k.CloseHandle(p)
    return name


def _pips(pid):
    """An added companion runs as an ordinary Python program: the folder in its command line tells it apart."""
    if not COMPANION:
        return False
    try:
        import psutil
        top = os.path.normcase(os.path.abspath(COMPANION)).rstrip("\\") + "\\"
        return any(os.path.normcase(a.replace("/", "\\")).startswith(top) for a in psutil.Process(pid).cmdline())
    except Exception:
        return False


def _inside(u, k, h, pid):
    """The program inside a frame, "?" when Windows doesn't say."""
    found, CALL = [], ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def one(c, _):
        q = wintypes.DWORD()
        u.GetWindowThreadProcessId(c, ctypes.byref(q))
        if q.value and q.value != pid:
            found.append(q.value)
        return not found
    u.EnumChildWindows.argtypes = [wintypes.HWND, CALL, wintypes.LPARAM]
    u.EnumChildWindows(h, CALL(one), 0)
    return _program(k, found[0]) if found else "?"


def look(x=None, y=None):
    """(program, window class, title, is this a password field) at this point, or of the window in front."""
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [wintypes.POINT], wintypes.HWND
    u.GetAncestor.argtypes, u.GetAncestor.restype = [wintypes.HWND, wintypes.UINT], wintypes.HWND
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    u.GetClassNameW.argtypes = u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    k.OpenProcess.restype, k.CloseHandle.argtypes = wintypes.HANDLE, [wintypes.HANDLE]
    k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    if x is None:
        inner = h = u.GetForegroundWindow()
    else:
        inner = u.WindowFromPoint(wintypes.POINT(int(x), int(y)))
        h = u.GetAncestor(inner, 2) or inner if inner else None
    if not h:
        return "?", "", "", False
    pid, cls, sort, title = wintypes.DWORD(), ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(512)
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    name = _program(k, pid.value)
    if name == FRAME:
        name = _inside(u, k, h, pid.value)
    if OWN and pid.value == OWN:
        name = "kryosuite"
    elif name.startswith("python") and _pips(pid.value):
        name = "companion"
    u.GetClassNameW(h, cls, 256)
    u.GetClassNameW(inner, sort, 256)
    u.GetWindowTextW(h, title, 512)
    return name, cls.value, title.value, sort.value.lower().endswith("edit") and bool(u.GetWindowLongW(inner, -16) & 0x20)


def waits(exe):
    """'' or why this window waits for a yes when nobody is watching."""
    if exe in BROWSERS:
        return "This is in your own web browser, where you are signed in."
    return "This is in Windows' own settings." if exe in SYSTEM else ""


def window(x=None, y=None, typing=False, careful=False):
    exe, cls, title, secret = look(x, y)
    if exe == "?":                       # belongs to Windows' own protection, or to somebody with more rights
        return "Not done: Windows doesn't say whose window this is, so nothing is clicked or typed there."
    if exe == "kryosuite" or exe in BROWSERS and "kryosuite" in title.lower():
        return "Not done: this is KryoSuite's own window, and only the person uses that one. Bring the other window to the front first (App, switch)."
    if exe == "companion":
        return "Not done: this is the desktop companion's own window, and only the person uses that one."
    if careful and waits(exe):
        return "Not done: %s It needs a yes first." % waits(exe)
    if exe in SHELLS or cls in SHELL_CLASS or exe == "explorer" and cls == "#32770":
        return "Not done: this is a window for commands, and PC control doesn't click or type there."
    if exe in SECRET or "credential" in cls.lower() or secret:
        return "Not done: this is for a password or a permission, and only the person fills that in."
    if typing and exe in STARTERS:
        return "Not done: what is typed here starts programs. Open the program by its name instead (App, launch)."
    if typing and exe in EDITORS:
        return "Not done: this program has a command window inside, so PC control doesn't type there."
    return ""


def _list(v):
    import json
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return None


def _spots(short, args):
    """Where this step clicks or types: [(x, y)], [(None, None)] for the window in front, None when only a label says it."""
    if any(args.get(k) not in (None, "", []) for k in ("label", "labels")):
        return None
    out = []
    for k in ("loc", "from_loc"):
        v = _list(args.get(k))
        if isinstance(v, list) and len(v) >= 2:
            out.append((v[0], v[1]))
    for v in _list(args.get("locs")) or []:
        if isinstance(v, list) and len(v) >= 2:
            out.append((v[0], v[1]))
    return out if out and short != "Shortcut" else [(None, None)]


def _where(short, args, browsers=False):
    """'' or why this step may not go there."""
    spots = _spots(short, args)
    if spots is None:
        return "Not done: give the place as loc [x, y] from the last Snapshot instead of a label."
    typing = short in ("Type", "Shortcut", "MultiEdit")
    for x, y in spots:
        try:
            no = window(x, y, typing)
            no = no or browsers and waits(look(x, y)[0]) or ""
        except (TypeError, ValueError, ctypes.ArgumentError):
            no = "Not done: loc must be two whole numbers [x, y]."
        if no:
            return no
    return ""


def is_pc(name):
    return name.startswith("pc__")


def whole(name):
    """What is typed counts as an action for these, so the fixed rules read all of it."""
    return name.startswith(("desk__", "pc__"))


def foreign(name):
    """Text on the screen or in a Blender file is somebody else's text."""
    return name.startswith(("browser__", "pc__", "desk__", "blender__")) or name.split("__")[-1] in ("blender_scene", "blender_python")


KEYS = re.compile(r"\b(win|windows|cmd|super|meta|delete|del)\b|\balt\s*\+\s*f4\b", re.I)


PLACE = re.compile(r"[\\/:]|\.\w{1,10}\s*$")          # a path, a web address, or the name of a file; the names in the Start menu look different
OPEN = {".txt", ".md", ".csv", ".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".avif", ".heic", ".ico",
        ".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v"}       # what KryoSuite made opens by itself only when it is one of these, a web page or a folder
PAGES = {".html", ".htm", ".xhtml", ".svg"}      # these open in the person's browser and could send something out


def opens(app, known=None):
    """'' or why opening this waits when nobody is watching. known(app) = the person named exactly this, or KryoSuite just made it in the chat's folder."""
    app = str(app or "").strip()
    if not PLACE.search(app) or known and known(app):
        return ""
    return "this opens a file, a program or a web address that you didn't name yourself, so it waits for a yes."


def made_opens(full, outside):
    """A thing KryoSuite made, by its real path: may it open without a yes? outside = this chat has read somebody else's text."""
    if ":" in full[2:]:
        return False
    kind = os.path.splitext(full)[1].lower()
    return kind in OPEN or kind in PAGES and not outside


def person_named(app, texts):
    """Did the person write exactly this? A longer address or path that only begins the same doesn't count."""
    tidy = lambda t: re.sub(r"https?://", "", str(t).replace("\\", "/"), flags=re.I).lower()
    a = tidy(app).strip().strip("\"'").rstrip("/")
    if not a:
        return False
    return any(re.search(r"(?<![\w/.:@%%~-])%s/?(?![\w/\\:@%%?#&=+~-]|\.\w)" % re.escape(a), tidy(t)) for t in texts)


def _desk(short, args, ask, known=None):
    """The older desktop tools. In a batch only the first place is known now; desk_tools looks again before every single step."""
    steps = [(str(s.get("action") or str(s.get("name") or "").split("__")[-1]), s["input"] if isinstance(s.get("input"), dict) else s) for s in args.get("actions") or [] if isinstance(s, dict)] if short == "batch" else [(short, args)]
    for a, b in steps:
        if a == "read_clipboard":
            return ask("what you copied last could be private, so reading it always waits for a yes.")
        if a == "open_application" and START_SHELL.search(str(b.get("app") or "")):
            return ask("this opens a window for commands, so it always waits for a yes.")
        if a == "open_application" and opens(b.get("app"), known):
            return ask(opens(b.get("app"), known))
        if a in ("key", "hold_key") and KEYS.search(str(b.get("text") or "")):
            return ask("this key could start, close or delete something, so it always waits for a yes.")
    a, b = steps[0] if steps else ("", {})
    if a in INPUT_DESK:
        for x, y in desk_spots(a, b):
            no = window(x, y, a in ("type", "key", "hold_key"))
            if no:
                return "refused", no
            if waits(look(x, y)[0]):
                return ask(waits(look(x, y)[0]) + " It always waits for a yes.")
    return None


def desk_spots(a, b):
    out = []
    for k in ("start_coordinate", "coordinate"):
        try:
            if b.get(k) and a not in ("type", "key", "hold_key"):
                out.append(desk_place(b[k]))
        except Exception:
            pass                     # the tool itself says what is wrong with it
    return out or [(None, None)]


def how(free, hands, yes):
    return "free" if free else "ask" if not hands else "yes" if yes else "hands"


def verdict(name, args, known=None):
    short, ask = name.split("__")[-1], lambda why: ("ask", "Hands-off option C: " + why)
    if short == "blender_python" and args.get("open"):
        return ask("this changes the scene you have open in Blender (a copy is saved first), so it always waits for a yes.")
    if short == "blender_python":
        return ask("this runs a program inside Blender that could reach everything on the PC, so it always waits for a yes.")
    if name.startswith("desk__"):
        return _desk(short, args, ask, known)
    if not is_pc(name):
        return None
    mode = str(args.get("mode") or "").lower()
    if short in ("PowerShell", "Registry", "FileSystem", "Scrape"):
        return ask("this reaches past the screen (%s), so it always waits for a yes." % short)
    if short == "App" and (mode == "launch_executable" or args.get("executable")):
        return ask("this starts a program with its own instructions, so it always waits for a yes.")
    if short == "App" and mode in ("", "launch", "switch") and START_SHELL.search(str(args.get("name") or "")):
        return ask("this opens a window for commands, so it always waits for a yes.")
    if short == "App" and mode in ("", "launch") and opens(args.get("name"), known):
        return ask(opens(args.get("name"), known))
    if short == "Process" and mode != "list":
        return ask("this ends a program, and unsaved work could be lost.")
    if short == "Clipboard" and mode != "set":
        return ask("what you copied last could be private, so reading it always waits for a yes.")
    if short == "Shortcut" and KEYS.search(str(args.get("shortcut") or "")):
        return ask("this key could start, close or delete something, so it always waits for a yes.")
    if short in INPUT:
        no = _where(short, args, True)
        if no.startswith("This is in"):
            return ask(no + " It always waits for a yes.")
        if no:
            return "refused", no
    return None


def guarded(cmd):
    """Is this program started through pc_run.py, which looks once more at the very moment of a click?"""
    return any(str(x).replace("/", "\\").lower().endswith("\\pc_run.py") for x in cmd or [])


def start_line(cmd):
    """The first install starts PC control with uvx: the same program, the same version, but through pc_run.py. Anything else stays as it is."""
    if len(cmd) > 2 and os.path.basename(str(cmd[0])).lower() in ("uvx", "uvx.exe") and cmd[1:3] == ["windows-mcp", "serve"]:
        return [cmd[0], "--from", "windows-mcp", "python", "-I", "-B", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pc_run.py"), "--here"] + list(cmd[2:])
    return cmd


def ready(name, args, mode, registry=None):
    """mode = how(). A PC control that was started without pc_run.py can't look by itself, so the place is looked at here."""
    if not is_pc(name):
        return args
    short = name.split("__")[-1]
    args = {k: v for k, v in args.items() if k != RULE and (k != "save_path" or mode == "free")}      # a picture of the screen goes to the chat, never into a file
    if short in INPUT:
        s = (getattr(registry, "servers", None) or {}).get(name.split("__")[0])
        if guarded(getattr(s, "line", None)):
            args[RULE] = [mode, COMPANION, OWN]
        elif mode != "free":
            no = _where(short, args, mode == "hands")
            if no:
                raise RuntimeError(no if no.startswith("Not done") else "Not done: %s It needs a yes first." % no)
    return args
