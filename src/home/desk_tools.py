# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# desk_tools.py - KryoSuite "Desktop" tool group.
# Mirrors the Claude desktop app's computer-use toolset for the LOCAL AI: screenshot, zoom, all click kinds, drag, mouse
# move/down/up, type, key combos, hold key, scroll, wait, cursor position, open app, list windows, find on-screen items by
# name (UI Automation), clipboard, switch display, and batch. Same safety style: per-app tiers (browsers look-only,
# terminals/code editors click-only, everything else full). Pure Windows API (ctypes) + Pillow; nothing leaves the PC.
# Coordinates are always in the frame of the most recent screenshot (it is scaled down to save model memory).
import base64, ctypes, io, os, subprocess, threading, time
NOW = threading.local()         # .stop = has the person pressed Stop? for the step at work in this thread
from ctypes import wintypes

import psutil
import pc_rules
from PIL import ImageGrab

U = ctypes.windll.user32
try:
    U.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per-monitor v2: real pixels
except Exception:
    pass
NOWIN = 0x08000000
MAX_SIDE = 1280
ST = {"display": 0, "scale": 1.0, "origin": (0, 0), "size": (0, 0)}

BROWSERS = {"chrome", "msedge", "brave", "firefox", "opera", "vivaldi", "arc", "librewolf", "waterfox", "iexplore"}
CLICK_ONLY = {"windowsterminal", "openconsole", "powershell", "pwsh", "cmd", "conhost", "wt", "code", "cursor", "devenv", "idea64",
              "pycharm64", "webstorm64", "rider64", "clion64", "sublime_text", "notepad++", "windsurf", "zed", "mintty", "bash", "wsl"}
SHELL_HOSTS = {"powershell", "pwsh", "cmd", "conhost", "bash", "wsl", "python", "pythonw"}
TIER_NEED = {"left_click": "click", "scroll": "click", "right_click": "full", "middle_click": "full", "double_click": "full",
             "triple_click": "full", "left_click_drag": "full", "left_mouse_down": "full", "left_mouse_up": "full", "type": "full",
             "key": "full", "hold_key": "full"}


# ---------------- displays / coordinates ----------------
class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def displays():
    out = []
    cb = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM)

    def f(h, dc, r, lp):
        out.append((r.contents.left, r.contents.top, r.contents.right - r.contents.left, r.contents.bottom - r.contents.top))
        return 1
    U.EnumDisplayMonitors(None, None, cb(f), 0)
    out.sort(key=lambda d: (d[0] != 0 or d[1] != 0, d[0], d[1]))  # primary (0,0) first
    return out or [(0, 0, U.GetSystemMetrics(0), U.GetSystemMetrics(1))]


def _frame():
    ds = displays()
    d = ds[min(ST["display"], len(ds) - 1)]
    if ST["size"] == (0, 0) or ST["origin"] != (d[0], d[1]):
        ST["origin"], ST["size"] = (d[0], d[1]), (d[2], d[3])
        ST["scale"] = min(1.0, MAX_SIDE / max(d[2], d[3]))
    return d


def to_screen(c):
    _frame()
    x, y = c
    return int(ST["origin"][0] + x / ST["scale"]), int(ST["origin"][1] + y / ST["scale"])


def to_shot(x, y):
    return int((x - ST["origin"][0]) * ST["scale"]), int((y - ST["origin"][1]) * ST["scale"])


def _img(im, q=80):
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=q)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def screenshot(scale=None):
    d = _frame()
    im = ImageGrab.grab(bbox=(d[0], d[1], d[0] + d[2], d[1] + d[3]), all_screens=True)
    s = min(1.0, MAX_SIDE / max(im.size)) * float(scale or 1)
    ST["scale"], ST["size"] = s, im.size
    im = im.resize((max(1, int(im.size[0] * s)), max(1, int(im.size[1] * s))))
    return "Screenshot of display %d: %dx%d (coordinates for clicks use this frame)." % (ST["display"], im.size[0], im.size[1]), [_img(im)]


def zoom(region, scale=None):
    x0, y0 = to_screen(region[:2])
    x1, y1 = to_screen(region[2:])
    im = ImageGrab.grab(bbox=(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)), all_screens=True)
    if scale:
        im = im.resize((max(1, int(im.size[0] * float(scale))), max(1, int(im.size[1] * float(scale)))))
    return "Zoomed region %s (coordinates still use the screenshot frame)." % list(region), [_img(im, 90)]


# ---------------- app tiers ----------------
def _exe_of_hwnd(h):
    pid = wintypes.DWORD()
    U.GetWindowThreadProcessId(h, ctypes.byref(pid))
    try:
        return psutil.Process(pid.value).name().lower().rsplit(".", 1)[0]
    except Exception:
        return "?"


def _window_at(x, y):
    h = U.WindowFromPoint(wintypes.POINT(x, y))
    return U.GetAncestor(h, 2) or h  # GA_ROOT


def tier(exe):
    if exe in BROWSERS:
        return "read"
    if exe in CLICK_ONLY:
        return "click"
    return "full"


def check_tier(action, x=None, y=None):
    need = TIER_NEED.get(action)
    if not need or all_free():
        return None
    hw = _window_at(x, y) if x is not None else U.GetForegroundWindow()
    exe = _exe_of_hwnd(hw)
    t = tier(exe)
    if t == "click" and exe in SHELL_HOSTS:  # a script's own GUI window (e.g. a WinForms form) is not a terminal
        cls = ctypes.create_unicode_buffer(256)
        U.GetClassNameW(hw, cls, 256)
        if cls.value not in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS", "PseudoConsoleWindow", "mintty"):
            t = "full"
    rank = {"read": 0, "click": 1, "full": 2}
    if rank[t] < rank[need]:
        if t == "read":
            return "Not done: %s is a web browser, which is look-only for desktop control. Use the Browser tools for websites." % exe
        return ("Not done: %s is a terminal/code editor, which is click-only (no typing, keys, right-click or dragging). "
                "Use the Files tools (run_command, write_file) instead." % exe)
    return None


# ---------------- only the person says yes ----------------
all_free = lambda: False       # home_server says whether this chat has Full control
yes_waits = lambda: False      # home_server says whether a yes card or the Waiting list is open


def _title(h):
    b = ctypes.create_unicode_buffer(512)
    U.GetWindowTextW(h, b, 512)
    return b.value.lower()


def own_window(x=None, y=None):
    """Is this KryoSuite's own window, here or in front? A browser that shows KryoSuite counts, too."""
    h = _window_at(x, y) if x is not None else U.GetForegroundWindow()
    exe = _exe_of_hwnd(h)
    pid = wintypes.DWORD(); U.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value == os.getpid() or exe == "kryosuite" or exe in BROWSERS and "kryosuite" in _title(h)


def watch(how, typing, *spots):
    """None, or the plain reason. how = pc_rules.how(): where nobody is watching KryoSuite's own window stays shut, also after a yes; without one the same places as for PC control, too."""
    if how in ("hands", "yes") and any(own_window(*s) for s in spots or [()]):
        return "Not done: this is KryoSuite's own window, and only the person uses that one."
    if how == "hands":
        return next((no for no in (pc_rules.window(*s, typing=typing, careful=True) for s in spots or [()]) if no), None)
    return None


def hands_off_own(*spots):
    """None, or the plain reason. spots = the places a step touches, nothing = the window in front."""
    if yes_waits() and any(own_window(*s) for s in spots or [()]):
        return "Not done: KryoSuite is waiting for a yes, and only the person decides about that. Nothing is clicked or typed in KryoSuite's own window until then."
    return None


def _mouse_at():
    p = wintypes.POINT()
    U.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


# ---------------- input (SendInput) ----------------
PUL = ctypes.POINTER(ctypes.c_ulong)


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", PUL)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", PUL)]


class _I(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _I)]


def _send(*inps):
    arr = (INPUT * len(inps))(*inps)
    U.SendInput(len(inps), arr, ctypes.sizeof(INPUT))


def _key(vk=0, scan=0, flags=0):
    i = INPUT(type=1)
    i.u.ki = KEYBDINPUT(vk, scan, flags, 0, None)
    return i


def _mouse(flags, data=0):
    i = INPUT(type=0)
    i.u.mi = MOUSEINPUT(0, 0, data & 0xFFFFFFFF, flags, 0, None)
    return i


VK = {"ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "option": 0x12, "win": 0x5B, "windows": 0x5B, "cmd": 0x5B, "meta": 0x5B,
      "super": 0x5B, "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "backspace": 0x08, "delete": 0x2E,
      "del": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23, "pageup": 0x21, "page_up": 0x21, "prior": 0x21, "pagedown": 0x22,
      "page_down": 0x22, "next": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "space": 0x20, "printscreen": 0x2C,
      "capslock": 0x14, "menu": 0x5D, "apps": 0x5D, "volumeup": 0xAF, "volumedown": 0xAE, "volumemute": 0xAD, "playpause": 0xB3}
EXT = {0x2E, 0x2D, 0x24, 0x23, 0x21, 0x22, 0x26, 0x28, 0x25, 0x27, 0x5B, 0x5D}


def _vk(name):
    n = name.strip().lower()
    if n in VK:
        return VK[n], False
    if len(n) > 1 and n[0] == "f" and n[1:].isdigit() and 1 <= int(n[1:]) <= 24:
        return 0x6F + int(n[1:]), False
    if len(n) == 1:
        r = U.VkKeyScanW(ord(n))
        if r != -1:
            return r & 0xFF, bool(r & 0x100)
    raise ValueError("unknown key '%s'" % name)


def press_combo(combo, hold=0.0):
    parts = [p for p in combo.replace("-", "+").split("+") if p] if combo not in ("+", "-") else [combo]
    vks, needs_shift = [], False
    for p in parts:
        v, sh = _vk(p)
        vks.append(v)
        needs_shift |= sh and len(parts) == 1
    if needs_shift:
        vks.insert(0, 0x10)
    _go()
    _send(*[_key(v, 0, 1 if v in EXT else 0) for v in vks])
    try:
        _rest(hold or 0.02)
    finally:            # a key is never left down
        _send(*[_key(v, 0, (1 if v in EXT else 0) | 2) for v in reversed(vks)])


def type_text(text):
    for ch in text:
        _go()
        if ch == "\n":
            press_combo("enter")
            continue
        code = ord(ch)
        units = [code] if code < 0x10000 else [0xD800 + ((code - 0x10000) >> 10), 0xDC00 + ((code - 0x10000) & 0x3FF)]
        for u in units:
            _send(_key(0, u, 4), _key(0, u, 4 | 2))  # KEYEVENTF_UNICODE
        time.sleep(0.004)


def _held(mods):
    return [m for m in (mods or "").replace("-", "+").split("+") if m]


def click(coord, button="left", count=1, modifiers=None):
    x, y = to_screen(coord)
    U.SetCursorPos(x, y)
    time.sleep(0.03)
    down, up = {"left": (2, 4), "right": (8, 16), "middle": (32, 64)}[button]
    mods = [_vk(m)[0] for m in _held(modifiers)]
    _go()
    _send(*[_key(v) for v in mods]) if mods else None
    try:
        for _ in range(count):
            _send(_mouse(down), _mouse(up))
            _rest(0.05)
    finally:
        _send(*[_key(v, 0, 2) for v in reversed(mods)]) if mods else None


def scroll(coord, direction, amount=3):
    x, y = to_screen(coord)
    U.SetCursorPos(x, y)
    n = int(amount or 3) * 120
    if direction in ("up", "down"):
        _send(_mouse(0x0800, n if direction == "up" else -n))
    else:
        _send(_mouse(0x01000, n if direction == "right" else -n))


def drag(start, end):
    x0, y0 = to_screen(start)
    x1, y1 = to_screen(end)
    U.SetCursorPos(x0, y0)
    _send(_mouse(2))
    try:
        for i in range(1, 21):
            U.SetCursorPos(int(x0 + (x1 - x0) * i / 20), int(y0 + (y1 - y0) * i / 20))
            _rest(0.015)
    finally:
        _send(_mouse(4))


# ---------------- Stop ----------------
class Halted(Exception):
    pass


def _go():
    """Before every key, click and wait: nothing more is pressed after Stop."""
    s = getattr(NOW, "stop", None)
    if s and s():
        raise Halted()


def _rest(seconds):
    end = time.monotonic() + seconds
    while True:
        _go()
        left = end - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(left, 0.1))


# ---------------- windows, apps, UI Automation, clipboard (Windows PowerShell 5.1 + .NET) ----------------
def _ps(script, timeout=60):
    import runner
    _go()
    r = runner.quiet(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=NOWIN, stop=getattr(NOW, "stop", None))
    return ((r.stdout or "") + (r.stderr or "")).strip()


def list_windows():
    out = []
    cb = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def f(h, lp):
        if U.IsWindowVisible(h) and U.GetWindowTextLengthW(h) > 0:
            buf = ctypes.create_unicode_buffer(512)
            U.GetWindowTextW(h, buf, 512)
            r = RECT()
            U.GetWindowRect(h, ctypes.byref(r))
            if r.right - r.left > 50 and r.bottom - r.top > 50:
                exe = _exe_of_hwnd(h)
                out.append("%s | %s | tier=%s | at %s" % (buf.value[:80], exe, tier(exe), list(to_shot(r.left, r.top)) + list(to_shot(r.right, r.bottom))))
        return True
    _frame()
    U.EnumWindows(cb(f), 0)
    fg = U.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(512)
    U.GetWindowTextW(fg, buf, 512)
    return "Front window: %s (%s)\n" % (buf.value, _exe_of_hwnd(fg)) + "\n".join(out[:60])


def open_application(app):
    a = app.replace("'", "''")
    return _ps("$a='%s'; $s=Get-StartApps | ? { $_.Name -like \"*$a*\" } | Select -First 1; "
               "if($s){ Start-Process ('shell:AppsFolder\\' + $s.AppID); 'Opened ' + $s.Name } "
               "else { try { Start-Process $a -ErrorAction Stop; 'Started ' + $a } catch { 'No app found named ' + $a } }" % a)


FIND_PS = r"""
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$q='%s'.ToLower(); $root=[Windows.Automation.AutomationElement]::FromHandle([IntPtr]%d)
$all=$root.FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition)
$n=0; foreach($e in $all){ $c=$e.Current; $ct=$c.ControlType.ProgrammaticName.Replace('ControlType.','')
 $nm=$c.Name; if(-not $nm){ if(($ct -in 'Edit','Document','ComboBox','Button','CheckBox','ListItem','MenuItem','TabItem','Hyperlink') -or ($c.ClassName -match 'EDIT|TextBox|RichEdit') -or ($c.IsKeyboardFocusable -and -not [Windows.Automation.TreeWalker]::ControlViewWalker.GetFirstChild($e))){ $nm='(unnamed ' + $ct + ($(if($c.AutomationId){' ' + $c.AutomationId}else{''})) + ')' } else { continue } }
 if($q -and -not ($nm.ToLower().Contains($q) -or $ct.ToLower() -eq $q)){continue}
 $r=$c.BoundingRectangle; if($r.IsEmpty -or $r.Width -lt 2){continue}
 '{0}|{1}|{2}|{3}|{4}|{5}' -f $nm.Replace('|','/').Substring(0,[Math]::Min(80,$nm.Length)), $ct, [int]($r.X+$r.Width/2), [int]($r.Y+$r.Height/2), $c.IsEnabled, $c.IsOffscreen
 $n++; if($n -ge 40){break} }
"""


def find(query, window=None):
    _frame()
    h = U.GetForegroundWindow()
    if window:
        cb = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        hit = []

        def f(w, lp):
            buf = ctypes.create_unicode_buffer(512)
            U.GetWindowTextW(w, buf, 512)
            if U.IsWindowVisible(w) and window.lower() in buf.value.lower():
                hit.append(w)
                return False
            return True
        U.EnumWindows(cb(f), 0)
        h = hit[0] if hit else h
    raw = _ps(FIND_PS % ((query or "").replace("'", "''"), h), timeout=90)
    lines = []
    for ln in raw.splitlines():
        p = ln.split("|")
        if len(p) == 6 and p[2].lstrip("-").isdigit():
            if p[5] == "True":
                continue
            x, y = to_shot(int(p[2]), int(p[3]))
            lines.append("%s (%s) -> click at [%d, %d]%s" % (p[0], p[1], x, y, "" if p[4] == "True" else " (disabled)"))
    return ("Items in '%s' matching '%s' (coordinates in the screenshot frame):\n" % (_exe_of_hwnd(h), query or "*") + "\n".join(lines)) if lines else \
        "Nothing named '%s' found in the front window (%s). Take a screenshot and look instead." % (query, _exe_of_hwnd(h))


# ---------------- dispatcher ----------------
def _do(a, args, how="ask", known=None):
    _go()
    c = args.get("coordinate")
    if a == "screenshot":
        return screenshot(args.get("scale"))
    if a == "zoom":
        return zoom(args["region"], args.get("scale"))
    typing = a in ("type", "key", "hold_key")
    if a in pc_rules.INPUT_DESK and how in ("hands", "yes"):
        bad = watch(how, typing, *([] if typing else [to_screen(c) if c else _mouse_at()] + ([to_screen(args["start_coordinate"])] if a == "left_click_drag" else [])))
        if bad:
            return bad, []
    if a == "read_clipboard" and how == "hands":
        return "Not done: what was copied last could be private, so reading it needs a yes first.", []
    if a == "open_application" and how == "hands" and pc_rules.opens(args.get("app"), known):
        return "Not done: " + pc_rules.opens(args.get("app"), known), []
    if a in TIER_NEED:
        xy = to_screen(c) if c else (None, None)
        bad = check_tier(a, *xy) if c else check_tier(a)
        if bad:
            return bad, []
        spots = [] if a in ("type", "key", "hold_key") else [xy if c else _mouse_at()] + ([to_screen(args["start_coordinate"])] if a == "left_click_drag" else [])
        bad = hands_off_own(*spots)
        if bad:
            return bad, []
    if a in ("left_click", "right_click", "middle_click", "double_click", "triple_click"):
        if not c:
            raise ValueError("coordinate [x, y] is required")
        btn = {"right_click": "right", "middle_click": "middle"}.get(a, "left")
        click(c, btn, {"double_click": 2, "triple_click": 3}.get(a, 1), args.get("modifiers"))
        return "%s at %s" % (a, c), []
    if a == "left_click_drag":
        drag(args["start_coordinate"], c)
        return "dragged %s -> %s" % (args["start_coordinate"], c), []
    if a == "mouse_move":
        U.SetCursorPos(*to_screen(c))
        return "mouse at %s" % c, []
    if a in ("left_mouse_down", "left_mouse_up"):
        if c:
            U.SetCursorPos(*to_screen(c))
        _send(_mouse(2 if a == "left_mouse_down" else 4)); ST["held"] = a == "left_mouse_down"
        return a, []
    if a == "type":
        type_text(args.get("text", ""))
        return "typed %d characters" % len(args.get("text", "")), []
    if a == "key":
        for _ in range(int(args.get("repeat") or 1)):
            for combo in args.get("text", "").split():
                bad = hands_off_own() or watch(how, True)       # the key before may have brought another window to the front
                if bad:
                    return bad, []
                press_combo(combo)
                _rest(0.03)
        return "pressed %s" % args.get("text"), []
    if a == "hold_key":
        press_combo(args.get("text", ""), float(args.get("duration") or 1))
        return "held %s" % args.get("text"), []
    if a == "scroll":
        scroll(c, args.get("scroll_direction", "down"), args.get("scroll_amount", 3))
        return "scrolled %s" % args.get("scroll_direction", "down"), []
    if a == "wait":
        _rest(min(30, float(args.get("duration") or 1)))
        return "waited", []
    if a == "cursor_position":
        p = wintypes.POINT()
        U.GetCursorPos(ctypes.byref(p))
        _frame()
        return "cursor at %s (screenshot frame)" % list(to_shot(p.x, p.y)), []
    if a == "open_application":
        r = open_application(args.get("app", ""))
        _rest(1.5)
        return r, []
    if a == "list_windows":
        return list_windows(), []
    if a == "find":
        return find(args.get("query", ""), args.get("window")), []
    if a == "read_clipboard":
        return _ps("Get-Clipboard -Raw")[:20000], []
    if a == "write_clipboard":
        t = args.get("text", "").replace("'", "''")
        _ps("Set-Clipboard -Value '%s'" % t)
        return "clipboard set (%d characters)" % len(args.get("text", "")), []
    if a == "switch_display":
        ds = displays()
        d = int(args.get("display") or 0)
        if not 0 <= d < len(ds):
            return "There are %d displays (0-%d)." % (len(ds), len(ds) - 1), []
        ST["display"], ST["size"] = d, (0, 0)
        return "Now using display %d (%dx%d). Take a screenshot." % (d, ds[d][2], ds[d][3]), []
    raise ValueError("unknown action " + a)


def run_desk_tool(name, args, how="ask", known=None, stop=None):
    """-> (text, [image data urls]). stop() = has the person pressed Stop?"""
    done = []; NOW.stop = stop
    try:
        return _run(name, args, how, known, done)
    except (Halted, subprocess.TimeoutExpired):
        if not (stop and stop()):
            raise
        if ST.get("held"):          # a mouse button held for the next step
            _send(_mouse(4)); ST["held"] = False
        return "Not done: the user pressed Stop." + ("\nDone before that:\n" + "\n".join(done) if done else ""), []
    finally:
        NOW.stop = None


def _run(name, args, how, known, texts):
    a = name.split("__", 1)[1]
    if a == "batch":
        imgs = []
        for i, step in enumerate(args.get("actions") or []):
            act = step.get("action") or step.get("name", "").split("__")[-1]
            inp = step.get("input") if isinstance(step.get("input"), dict) else step
            try:
                t, im = _do(act, inp, how, known)
            except Halted:
                raise
            except Exception as e:
                if getattr(NOW, "stop", None) and NOW.stop():
                    raise Halted() from None
                texts.append("%d. %s FAILED: %s (batch stopped)" % (i + 1, act, e))
                break
            texts.append("%d. %s" % (i + 1, t))
            imgs = im or imgs
            if t.startswith("Not done"):
                texts.append("(batch stopped)")
                break
        return "\n".join(texts), imgs[-1:]
    return _do(a, args, how, known)


C = {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2, "description": "[x, y] in the latest screenshot's frame"}
MODS = {"type": "string", "description": "optional held keys, e.g. 'ctrl' or 'ctrl+shift'"}


def _t(name, desc, props=None, req=None):
    return {"type": "function", "function": {"name": "desk__" + name, "description": desc,
                                             "parameters": {"type": "object", "properties": props or {}, "required": req or []}}}


_ACTIONS = "screenshot, zoom, left_click, right_click, middle_click, double_click, triple_click, left_click_drag, mouse_move, left_mouse_down, left_mouse_up, type, key, hold_key, scroll, wait, cursor_position, open_application, list_windows, find, read_clipboard, write_clipboard, switch_display"
DESK_TOOLS = [
    _t("screenshot", "Take a screenshot of the current display. All coordinates for other desktop tools use this picture's frame. Take one before clicking and after anything changes.", {"scale": {"type": "number", "description": "0.1-1, smaller = cheaper"}}),
    _t("zoom", "Look closer at part of the screen (full resolution).", {"region": {"type": "array", "items": {"type": "integer"}, "description": "[x0, y0, x1, y1] in the screenshot frame"}, "scale": {"type": "number"}}, ["region"]),
    _t("left_click", "Left-click at a point. Browsers are look-only; terminals/code editors allow only left_click and scroll.", {"coordinate": C, "modifiers": MODS}, ["coordinate"]),
    _t("right_click", "Right-click at a point (context menu).", {"coordinate": C, "modifiers": MODS}, ["coordinate"]),
    _t("middle_click", "Middle-click at a point.", {"coordinate": C}, ["coordinate"]),
    _t("double_click", "Double-click at a point.", {"coordinate": C, "modifiers": MODS}, ["coordinate"]),
    _t("triple_click", "Triple-click at a point (selects a line).", {"coordinate": C}, ["coordinate"]),
    _t("left_click_drag", "Drag with the left button from start_coordinate to coordinate.", {"start_coordinate": C, "coordinate": C}, ["start_coordinate", "coordinate"]),
    _t("mouse_move", "Move the mouse (hover, reveals tooltips/menus).", {"coordinate": C}, ["coordinate"]),
    _t("left_mouse_down", "Press and hold the left button (optionally at a point).", {"coordinate": C}),
    _t("left_mouse_up", "Release the left button (optionally at a point).", {"coordinate": C}),
    _t("type", "Type text into the focused field (any language, new lines press Enter).", {"text": {"type": "string"}}, ["text"]),
    _t("key", "Press keys: space-separated combos, e.g. 'ctrl+s', 'alt+tab', 'Return', 'ctrl+shift+esc'.", {"text": {"type": "string"}, "repeat": {"type": "integer"}}, ["text"]),
    _t("hold_key", "Hold a key or combo for some seconds.", {"text": {"type": "string"}, "duration": {"type": "number"}}, ["text", "duration"]),
    _t("scroll", "Scroll at a point.", {"coordinate": C, "scroll_direction": {"type": "string", "enum": ["up", "down", "left", "right"]}, "scroll_amount": {"type": "integer", "description": "wheel ticks, default 3"}}, ["coordinate", "scroll_direction"]),
    _t("wait", "Wait a few seconds for something to load.", {"duration": {"type": "number"}}, ["duration"]),
    _t("cursor_position", "Where the mouse is now (screenshot frame)."),
    _t("open_application", "Open an app by name (Start menu name, e.g. 'Notepad', 'Blender', 'File Explorer').", {"app": {"type": "string"}}, ["app"]),
    _t("list_windows", "List open windows with their app, access tier and position."),
    _t("find", "Find buttons/fields/menu items by their name (or by kind, e.g. 'edit' for text boxes, 'button') in the front window (or a window whose title contains 'window') and get exact click coordinates. More reliable than guessing from the picture.", {"query": {"type": "string"}, "window": {"type": "string"}}, ["query"]),
    _t("read_clipboard", "Read the clipboard text."),
    _t("write_clipboard", "Put text on the clipboard.", {"text": {"type": "string"}}, ["text"]),
    _t("switch_display", "Use another monitor (0 = main). Take a screenshot after.", {"display": {"type": "integer"}}, ["display"]),
    _t("batch", "Do several desktop actions in one go, in order, stopping at the first failure - much faster when you can predict the steps (e.g. click a field, type, press Return, screenshot). Each item: {\"action\": one of " + _ACTIONS + ", plus that action's inputs}. End with a screenshot to check the result.",
       {"actions": {"type": "array", "items": {"type": "object"}}}, ["actions"]),
]
