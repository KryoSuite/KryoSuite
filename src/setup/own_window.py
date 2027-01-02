# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# own_window.py - shows the setup in KryoSuite's own window (window\KryoSuite.exe, unchanged) and never in a browser. Standard library, and psutil from KryoSuite's Python.
# The window opens http://127.0.0.1:<port>/next of the settings file it is given, as soon as data\run\app.json names the program that serves this port. So the setup gives it a settings file of its own
# (data\run\setup-window.json: "done", its own port) and stands in for the app until it is finished. KryoSuite's real settings file stays as it is.
import ctypes, hmac, importlib.util, json, os, re, secrets, subprocess, sys, tempfile, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "setup-window.json"
MICROSOFT = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"          # Microsoft's own small installer for WebView2
NOWIN = 0x08000000
HELLO = secrets.token_hex(32)          # new at every start, only in the note for the window


def hello(word, port):
    """The window asks whether this port is really the program of the note, as it asks the app (home_server.py, /api/hello). "" = no such question."""
    return hmac.new(HELLO.encode(), ("%s:%d:%d" % (word, os.getpid(), port)).encode(), "sha256").hexdigest() if re.fullmatch(r"[0-9a-f]{32}", word) else ""


def program(cfg):
    p = os.path.join(cfg["home"], "window", "KryoSuite.exe")
    return p if os.path.isfile(p) else None


def note_file(cfg):
    return os.path.join(cfg["data"], "run", NAME)


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("PYTHON") and not (k == "KRYOSUITE_CONFIG" and os.path.basename(v) == NAME)}


def _put(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    os.replace(p + ".new", p)


def stand_in(cfg, port, on=True):
    """on: the window finds the setup where it looks for the app. off: the app may take over."""
    import psutil
    d = json.loads(json.dumps(cfg))
    d["ports"]["app"], d["setup"], d["setting_up"] = port, {"done": True, "steps": list(d["setup"]["steps"])}, on
    _put(note_file(cfg), d)
    me, p = psutil.Process(), os.path.join(cfg["data"], "run", "app.json")
    if not on:
        try:
            with open(p, encoding="utf-8-sig") as f:
                if json.load(f).get("pid") != me.pid:          # KryoSuite has written itself down meanwhile
                    return
        except (OSError, ValueError, AttributeError):
            pass
    _put(p, {"pid": me.pid, "born": int(me.create_time() * 1000), "key": HELLO} if on else {})


def app_runs(cfg):
    """The port of KryoSuite when it runs already, else None."""
    try:
        import psutil
        with open(os.path.join(cfg["data"], "run", "app.json"), encoding="utf-8-sig") as f:
            d = json.load(f)
        p = psutil.Process(d["pid"])
        return int(d["ports"]["app"]) if p.pid != os.getpid() and abs(d["born"] - p.create_time() * 1000) < 1500 else None
    except Exception:
        return None


def windows(cfg):
    """The window programs of this KryoSuite."""
    import psutil
    want, out = os.path.normcase(os.path.realpath(os.path.join(cfg["home"], "window", "KryoSuite.exe"))), []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == "kryosuite.exe":
            try:
                if os.path.normcase(os.path.realpath(p.exe())) == want:
                    out.append(p)
            except psutil.Error:
                pass
    return out


def show_page(cfg, url, front=False):
    """The setup's page in the browser Windows uses for web pages, as a window of its own when that browser can do it. front = an open one only comes to the front. False = no browser could be opened."""
    try:
        return subprocess.run([sys.executable, "-I", os.path.join(cfg["home"], "opener.py"), "--page"] + (["--front"] if front else []), cwd=cfg["home"], env=dict(clean_env(), KRYO_PAGE=url), stdin=subprocess.DEVNULL, creationflags=NOWIN, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def open_kryosuite(cfg):
    try:
        subprocess.Popen([sys.executable, "-I", os.path.join(cfg["home"], "opener.py")], cwd=cfg["home"], env=clean_env(), stdin=subprocess.DEVNULL, creationflags=NOWIN)
        return True
    except OSError:
        return False


def start(cfg, stand=True):
    """True = the program was started. A second one only brings the first to the front."""
    env = clean_env()
    if stand:
        env["KRYOSUITE_CONFIG"] = note_file(cfg)
    try:
        subprocess.Popen([program(cfg)], cwd=cfg["home"], env=env, stdin=subprocess.DEVNULL)
        return True
    except (OSError, TypeError):
        return False


def close(cfg):
    """Like its X, and the icon goes, too."""
    for p in windows(cfg)[:1]:
        try:
            subprocess.run([program(cfg), "--end"], cwd=cfg["home"], env=clean_env(), stdin=subprocess.DEVNULL, timeout=20)
        except (OSError, TypeError, subprocess.TimeoutExpired):
            pass
    end = time.time() + 8
    while windows(cfg) and time.time() < end:
        time.sleep(0.2)


def is_window(handler, cfg):
    """Does the window of this KryoSuite ask, opened by the same person? Other people signed in on this PC can reach the port, too. The same check as in the app (caller.py, this_pc.py)."""
    try:
        for n in ("this_pc", "caller"):
            if n not in sys.modules:
                s = importlib.util.spec_from_file_location(n, os.path.join(cfg["home"], n + ".py"))
                sys.modules[n] = m = importlib.util.module_from_spec(s)
                s.loader.exec_module(m)
        import caller, this_pc
        pid = this_pc.owner(handler.client_address[1], handler.connection.getsockname()[1])
        return bool(pid) and caller.who(handler) == "window" and this_pc.person(pid) == this_pc.person(os.getpid()) is not None
    except Exception:
        return False


# ---------------------------------------------------------------- the app takes over, in the same window
def hand_over(cfg, port, hand):
    """After the setup's own server has let go of the port. True = the app answers there, so the page in the window can go on to it."""
    stand_in(cfg, port, False)
    more = dict(creationflags=NOWIN, cwd=cfg["home"], env=clean_env(), stdin=subprocess.DEVNULL)
    try:
        ok = subprocess.run([sys.executable, "-I", os.path.join(cfg["home"], "opener.py"), "--server"], timeout=240, **dict(more, env=dict(more["env"], KRYOSUITE_HAND=hand))).returncode == 0         # it says itself why, if it can't
    except (OSError, subprocess.TimeoutExpired):                   # then a second click has to find the way free
        ok = False
    if not ok:
        return False
    try:
        subprocess.Popen([program(cfg), "--tray"], **more)         # the icon comes; the window that is open stays
    except (OSError, TypeError):
        pass
    if app_runs(cfg) != port:            # another program has taken the port in that moment: the app has moved, the page can't come along
        close(cfg)
        return start(cfg, False) or open_kryosuite(cfg)
    return True if program(cfg) else open_kryosuite(cfg)          # the file went away meanwhile: the browser


# ---------------------------------------------------------------- KryoSuite is open already: the setup comes up inside its window
def tell_app(app, port, s, show):
    """-> {"open": the page is on the screen} or None when the app doesn't answer."""
    try:
        r = urllib.request.Request("http://127.0.0.1:%d/api/setup-page" % app, json.dumps({"port": port, "key": s.key, "token": s.token, "show": show}).encode(), {"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=5) as f:
            return json.loads(f.read())
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- boxes
class _Button(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("id", ctypes.c_int), ("text", ctypes.c_wchar_p)]


CALL = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_ssize_t)


class _Box(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("size", ctypes.c_uint), ("parent", ctypes.c_void_p), ("inst", ctypes.c_void_p), ("flags", ctypes.c_uint), ("common", ctypes.c_uint), ("title", ctypes.c_wchar_p), ("icon", ctypes.c_void_p), ("head", ctypes.c_wchar_p), ("text", ctypes.c_wchar_p),
                ("n", ctypes.c_uint), ("buttons", ctypes.c_void_p), ("first", ctypes.c_int), ("nr", ctypes.c_uint), ("radios", ctypes.c_void_p), ("firstr", ctypes.c_int), ("check", ctypes.c_wchar_p), ("more", ctypes.c_wchar_p), ("open", ctypes.c_wchar_p),
                ("closed", ctypes.c_wchar_p), ("ficon", ctypes.c_void_p), ("foot", ctypes.c_wchar_p), ("call", CALL), ("data", ctypes.c_ssize_t), ("width", ctypes.c_uint)]


class _Act(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("flags", ctypes.c_ulong), ("src", ctypes.c_wchar_p), ("arch", ctypes.c_ushort), ("lang", ctypes.c_ushort), ("dir", ctypes.c_wchar_p), ("res", ctypes.c_void_p), ("app", ctypes.c_wchar_p), ("mod", ctypes.c_void_p)]


def box(head, text, buttons, first=0, title="KryoSuite setup", until=None):
    """A plain Windows box with buttons in words. -> the number of the button, the last one when it is closed. until = work that runs meanwhile (a moving bar); the box goes away when it returns."""
    done = threading.Event()
    try:                                                           # sharp letters on every screen
        aware = ctypes.windll.user32.SetThreadDpiAwarenessContext
        aware.argtypes = [ctypes.c_void_p]
        aware(ctypes.c_void_p(-4))
    except AttributeError:
        pass

    @CALL
    def call(h, what, a, b, c):
        if what == 0:                                             # it is there now: to the front
            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(h))
        if what == 0 and until:
            ctypes.windll.user32.SendMessageW(ctypes.c_void_p(h), 0x400 + 107, 1, 30)
        if what == 2 and until and not done.is_set():              # it can't be closed while the work goes on: then nothing would be on the screen
            hint = ctypes.create_unicode_buffer(text + "\n\nIt is still working. This box closes by itself when it is done.")
            ctypes.windll.user32.SendMessageW(ctypes.c_void_p(h), 0x400 + 108, 0, hint)
            return 1
        if what == 4 and until and done.is_set():
            ctypes.windll.user32.PostMessageW(ctypes.c_void_p(h), 0x400 + 102, 100, 0)
        return 0
    if until:
        def work():
            try:
                until()
            finally:
                done.set()
        threading.Thread(target=work, daemon=True).start()
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateActCtxW.restype = ctypes.c_void_p
        a = _Act(size=ctypes.sizeof(_Act), flags=0x8 | 0x4, src=os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "shell32.dll"), dir=os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32"), res=124)      # Windows' own word for "the newer boxes, please"
        ctx, cookie = k.CreateActCtxW(ctypes.byref(a)), ctypes.c_size_t()
        if ctx in (None, ctypes.c_void_p(-1).value) or not k.ActivateActCtx(ctypes.c_void_p(ctx), ctypes.byref(cookie)):
            raise OSError("no newer boxes")
        try:
            row = (_Button * len(buttons))(*[_Button(100 + i, t) for i, t in enumerate(buttons)])
            b = _Box(size=ctypes.sizeof(_Box), flags=0x8 | 0x01000000 | (0x400 | 0x800 if until else 0), title=title, icon=0xFFFD, head=head, text=text, n=len(buttons), buttons=ctypes.cast(row, ctypes.c_void_p), first=100 + first, call=call)
            hit = ctypes.c_int()
            f = ctypes.WinDLL("comctl32").TaskDialogIndirect
            f.restype = ctypes.c_long
            if f(ctypes.byref(b), ctypes.byref(hit), None, None):
                raise OSError("no box")
            return hit.value - 100 if hit.value >= 100 else len(buttons) - 1
        finally:
            k.DeactivateActCtx(0, cookie)
    except (OSError, AttributeError):                              # the old kind, which only knows Yes, No, Cancel
        if until:
            ctypes.windll.user32.MessageBoxW(None, head + "\n\n" + text + "\n\nIt goes on after you close this box. You hear from the setup when it is done.", title, 0x40 | 0x10000)
            done.wait()
            return len(buttons) - 1
        words = ("Yes", "No", "Cancel")
        ask = head + "\n\n" + text + ("\n\n" + "\n".join("%s = %s" % (words[i], t) for i, t in enumerate(buttons)) if len(buttons) > 1 else "")
        r = ctypes.windll.user32.MessageBoxW(None, ask, title, {1: 0, 2: 4, 3: 3}[len(buttons)] | 0x40 | 0x10000 | first * 0x100)
        return {6: 0, 7: 1}.get(r, len(buttons) - 1)          # no box at all counts as closed, never as a yes


def ask_closed(first):
    """The window was closed while something is still being fetched or tried."""
    return ("keep", "stop", "open")[box("KryoSuite is still " + first, "You closed the setup window. What would you like to do?\n\nKeep going: it finishes in the background, and the PC stays awake until then. Open KryoSuite again later and you go on where you were.\nStop: what has arrived is kept.",
                                        ["Keep going", "Stop", "Open setup again"])] if first else "stop"


# ---------------------------------------------------------------- the free part from Microsoft that shows the pages
def webview(cfg=None):
    """The version of WebView2 on this PC, or ''. Looked up where Microsoft says it is noted (learn.microsoft.com, "Distribute your app and the WebView2 Runtime"): once for the PC, once for this person."""
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, at in ((winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\" + key), (winreg.HKEY_CURRENT_USER, "Software\\" + key)):
        try:
            with winreg.OpenKey(root, at) as k:
                v = str(winreg.QueryValueEx(k, "pv")[0] or "")
            if v and v != "0.0.0.0":
                return v
        except OSError:
            pass
    return ""


def from_microsoft(p):
    """Signed by Microsoft, and not changed since? Windows itself looks."""
    shell = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    r = subprocess.run([shell, "-NoProfile", "-Command", "$s=Get-AuthenticodeSignature -LiteralPath $env:KRYO_LOOK; [string]$s.Status + '|' + $s.SignerCertificate.Subject"], capture_output=True, text=True, errors="replace", creationflags=NOWIN,
                       stdin=subprocess.DEVNULL, env=dict(clean_env(), KRYO_LOOK=p), timeout=90)
    s, _, who = r.stdout.strip().partition("|")
    return s == "Valid" and "O=Microsoft Corporation," in who + ","


def get_webview(cfg):
    """Only after a click. '' = it is there now, else what went wrong. The file lies in a new folder of this person, and from the check to the end nobody can change or exchange it."""
    said, held, at, k = "It couldn't be fetched. Is this PC connected to the internet?", None, None, ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    try:
        at = tempfile.mkdtemp(prefix="kryosuite-")
        p = os.path.join(at, "webview2-from-microsoft.exe")
        with urllib.request.urlopen(MICROSOFT, timeout=60) as r, open(p, "xb") as f:
            while True:
                b = r.read(1 << 16)
                if not b:
                    break
                f.write(b)
        said = "What arrived couldn't be checked, so it wasn't opened."
        held = k.CreateFileW(p, 0x80000000, 1, None, 3, 0, None)          # others may read it, not write or delete it
        if held in (None, ctypes.c_void_p(-1).value):
            held = None
            return said
        if not from_microsoft(p):
            return "What arrived isn't signed by Microsoft, so it wasn't opened."
        said = "Microsoft's installer didn't finish."
        subprocess.run([p, "/install"], timeout=900, stdin=subprocess.DEVNULL)          # Microsoft's installer is seen: the person knows what comes onto the PC
        return "" if webview(cfg) else "Microsoft's installer ended, but the part still isn't there."
    except Exception:                                  # whatever it is: a sentence, never silence
        return said
    finally:
        if held:
            k.CloseHandle(ctypes.c_void_p(held))
        for f in (os.remove, os.rmdir) if at else ():
            try:
                f(os.path.join(at, "webview2-from-microsoft.exe") if f is os.remove else at)
            except OSError:
                pass


def ready(cfg):
    """Can the window work on this PC? Asks and helps when not. False = the person closed it."""
    while not program(cfg):
        if box("Some of KryoSuite's own files are missing", "Double-click the setup file again and choose Repair. Your chats and settings stay.", ["Look again", "Close"], 1):
            return False
    said = ""
    while not webview(cfg):
        if box("One free part from Microsoft is missing", (said + "\n\n" if said else "") + "KryoSuite shows itself with Microsoft's WebView2, and this PC doesn't have it yet. One click gets it from Microsoft and opens Microsoft's installer. It takes a minute or two and needs the internet.\n\nIf it doesn't work, restart Windows and open KryoSuite again.", ["Get it from Microsoft", "Close"]):
            return False
        got = []
        box("Getting the part from Microsoft", "This takes a minute or two. The setup opens by itself afterwards. Windows may ask for your OK.", ["Please wait"], until=lambda: got.append(get_webview(cfg)))
        while not got:
            time.sleep(0.2)
        said = got[0]
    return True


def no_browser():
    return box("The setup page didn't open", "KryoSuite shows its setup in your browser, and no browser opened. Please check that one is installed and opens web pages, then click Try again. Your chats and settings stay.", ["Try again", "Close"]) == 0


def cant_show():
    return box("KryoSuite is open but couldn't show the setup", "Please close KryoSuite first: click the snowflake next to the clock, then Quit. Then click Try again.", ["Try again", "Close"]) == 0


def no_window():
    return box("The setup window didn't open", "Please restart Windows and try again. If that doesn't help, double-click the setup file again and choose Repair. Your chats and settings stay.", ["Try again", "Close"]) == 0
