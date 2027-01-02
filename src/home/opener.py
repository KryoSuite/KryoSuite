# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# opener.py - what KryoSuite.ps1 did besides the icon: starts the server, says why it can't, and shows KryoSuite in the person's own browser when its own window can't open (P15).
#   --server             starts the server when it isn't there. 0 = it answers, 75 = it doesn't, and the reason was said in a box
#   --front              brings an open browser window to the front. 1 = there is none
#   --browser [--if-none]  opens it in the browser, --if-none = only when it isn't open there
#   --ask [--look]       KryoSuite's own window didn't open: opens the browser. 20 = it can open now, 21 = shown in the browser, 22 = closed, 23 = the question is on the screen already
#   --close              closes the browser window      --engine-off   ends the chat engine
#   (nothing)            opens KryoSuite: its own window, and when that file is missing the browser
import ctypes, hashlib, importlib.util, json, os, re, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
NOWIN, U, K32 = 0x08000000, ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32", use_last_error=True)
K32.CreateMutexW.restype, K32.OpenMutexW.restype = ctypes.c_void_p, ctypes.c_void_p
if os.path.basename(os.environ.get("KRYOSUITE_CONFIG") or "") == "setup-window.json":       # the window had the setup in it: KryoSuite's real settings count here
    os.environ.pop("KRYOSUITE_CONFIG")
os.environ["KRYOSUITE_BOX"] = "1"                # a person opened it: a problem at the start is said in a box
import places


def tag():
    """The same name for one folder as in KryoSuite.exe. The first install has none."""
    return "" if places.mine else hashlib.sha256(HERE.lower().encode("utf-8")).digest()[:8].hex()


class turn:
    """One at a time on this PC, for one folder. got = False: somebody else has it."""
    def __init__(self, name, wait):
        self.h = ctypes.c_void_p(K32.CreateMutexW(None, False, "Local\\" + name))
        self.got = K32.WaitForSingleObject(self.h, wait) in (0, 0x80)

    def __enter__(self):
        return self.got

    def __exit__(self, *a):
        if self.got:
            K32.ReleaseMutex(self.h)
        K32.CloseHandle(self.h)


def read(p):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def noted():
    """(number, port) of the server that runs with our chats, as it wrote itself down. (0, port) = none."""
    port = places.port("app")
    if places.mine:
        return next((p.pid for p in places.listeners(port)), 0), port
    import psutil
    d = read(places.at("work", "app.json"))
    try:
        p = psutil.Process(d["pid"])
        if abs(d["born"] - p.create_time() * 1000) < 1500:
            return p.pid, int((d.get("ports") or {}).get("app") or port)
    except (KeyError, TypeError, ValueError, psutil.Error):
        pass
    return 0, port


def up():
    """The address of our server when it answers, else ''."""
    pid, port = noted()
    if not pid or pid not in [p.pid for p in places.listeners(port)]:
        return ""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://127.0.0.1:%d/api/status" % port, timeout=3) as r:
            return "http://127.0.0.1:%d" % port if r.status == 200 else ""
    except OSError:
        return ""


def say(text):
    U.MessageBoxW(None, text, "KryoSuite", 0x30 | 0x10000)


def python(*args):
    return subprocess.Popen([sys.executable, "-I", *args], cwd=HERE if places.mine else places.ROOT, creationflags=NOWIN, stdin=subprocess.DEVNULL,
                            env={k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})


def server(show=True):
    """-> its address, or '' (the reason is on the screen already)"""
    if up():
        return up()
    end = time.time() + 45                       # Quit was pressed a moment ago: it ends first
    while tag() and time.time() < end:
        h = K32.OpenMutexW(0x100000, False, "Local\\KryoSuiteQuit" + tag())
        if not h:
            break
        K32.CloseHandle(ctypes.c_void_p(h)); time.sleep(0.5)
    with turn("KryoSuiteStart" + tag(), 90000):
        if up():
            return up()
        if not places.mine:                      # somebody has our port, or Windows keeps it: places.py looks for another one, or says what is wrong
            q = python(os.path.join(HERE, "places.py"))
            try:
                if q.wait(60) == 75:
                    return ""
            except subprocess.TimeoutExpired:
                pass
            if up():
                return up()
            port = read(places.FILE).get("ports", {}).get("app") or places.port("app")
            other = next((p.pid for p in places.listeners(port)), 0)
            if other and other != noted()[0]:
                import psutil
                try:
                    n = psutil.Process(other).name()
                except psutil.Error:
                    n = "unknown"
                say("Another program on this PC (%s) is using the connection that KryoSuite needs (port %d). Close that program, then open KryoSuite again." % (n, port))
                return ""
        p = python(os.path.join(HERE, "home_server.py"))
    end = time.time() + 75
    while time.time() < end:
        at = up()
        if at:
            return at
        if p.poll() == 75:                       # it has said itself why
            return ""
        if p.poll() not in (None, 76):           # 76 = it runs already with these chats: that one is looked for
            say("KryoSuite didn't start. Please try again in a moment. If that doesn't help, double-click the setup file again and choose Repair. Your chats and settings stay.")
            return ""
        time.sleep(0.3)
    return ""


# ---------------------------------------------------------------- the browser window
def profile():
    return os.path.join(places.get("data") if not places.mine else os.path.join(places.ROOT, "KryoSuite"), "window-profile")


def window(setup=False):
    """The open browser window that shows KryoSuite (or its setup), 0 = none."""
    import psutil
    want, pids, hit = os.path.normcase(profile()), set(), []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() in ("msedge.exe", "brave.exe", "chrome.exe", "vivaldi.exe", "chromium.exe"):
            try:
                if want in os.path.normcase(" ".join(p.cmdline())):
                    pids.add(p.pid)
            except psutil.Error:
                pass

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        n, t = ctypes.c_ulong(), ctypes.create_unicode_buffer(256)
        U.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(n))
        if n.value in pids and U.IsWindowVisible(ctypes.c_void_p(h)) and U.GetWindowTextW(ctypes.c_void_p(h), t, 256) and "KryoSuite" in t.value and t.value.startswith("KryoSuite setup") == setup:
            hit.append(h)
            return 0
        return 1
    if pids:
        U.EnumWindows(each, None)
    return hit[0] if hit else 0


class _Key(ctypes.Structure):
    _fields_ = [("id", ctypes.c_ubyte * 16), ("n", ctypes.c_ulong)]


class _Value(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_ushort), ("r", ctypes.c_ushort * 3), ("text", ctypes.c_wchar_p), ("more", ctypes.c_void_p)]


def named(h):
    """KryoSuite's name and picture for this browser window in the taskbar; pinned there it opens KryoSuite. Windows' own function for it: SHGetPropertyStoreForWindow. True = done, or it was so already."""
    import uuid
    o32, s = ctypes.WinDLL("ole32"), ctypes.c_void_p()
    if not h or not U.IsWindow(ctypes.c_void_p(h)):
        return False
    ready = o32.CoInitializeEx(None, 2)
    call = lambda n, *kinds: ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(ctypes.cast(ctypes.cast(s, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))[n])
    key = lambda n: _Key((ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3").bytes_le), n)
    try:
        iid = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99").bytes_le)
        if ctypes.WinDLL("shell32").SHGetPropertyStoreForWindow(ctypes.c_void_p(h), iid, ctypes.byref(s)) or not s:
            return False
        v = _Value()
        call(5, ctypes.c_void_p, ctypes.c_void_p)(s, ctypes.byref(key(5)), ctypes.byref(v))
        was = v.text if v.kind == 31 else None
        o32.PropVariantClear(ctypes.byref(v))
        if was == "KryoSuite.App":
            return True
        own, w = os.path.join(HERE, "window", "KryoSuite.exe"), os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        again = '"%s"' % own if os.path.isfile(own) else '"%s" -I "%s"' % (w, os.path.join(HERE, "opener.py"))
        done = True
        for n, x in ((2, again), (4, "KryoSuite"), (3, os.path.join(HERE, "web", "kryosuite.ico")), (5, "KryoSuite.App")):
            done &= call(6, ctypes.c_void_p, ctypes.c_void_p)(s, ctypes.byref(key(n)), ctypes.byref(_Value(kind=31, text=x))) >= 0
        return done and call(7)(s) >= 0
    except (OSError, AttributeError, ValueError):
        return False                                   # only a name: KryoSuite works without it
    finally:
        if s:
            call(2)(s)
        if ready >= 0:
            o32.CoUninitialize()


def front(setup=False):
    h = window(setup)
    if h:
        if not setup:
            named(h)
        if U.IsIconic(ctypes.c_void_p(h)):
            U.ShowWindow(ctypes.c_void_p(h), 9)          # 9 = as it was before
        U.SetForegroundWindow(ctypes.c_void_p(h))
    return bool(h)


def order(at, path):
    """Our server does it: the browser gets a ticket that nobody else sees (ourtab.py)."""
    q = urllib.request.Request(at + path, b"{}", {"Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=30) as r:
            return json.load(r)
    except (OSError, ValueError):
        return {}


def browser(quiet=False):
    """KryoSuite in the browser that Windows uses for web pages: in a window of its own when that browser can do it, else in a normal tab."""
    os.environ["KRYO_NO_WINDOW"] = "1"           # the server started now doesn't look for a window by itself: it would come twice
    at = server()
    if not at:
        return False
    with turn("KryoSuiteOpenWindow" + tag(), 15000):
        if window() if quiet else front():
            return True
        got = order(at, "/api/open-window?quiet" if quiet else "/api/open-window")
        if not got.get("ok"):
            say(got.get("error") or "KryoSuite runs, but it could not open a browser. Please try again in a moment.")
            return False
        if got.get("kind") == "app":
            end = time.time() + 9
            while time.time() < end and not window():
                time.sleep(0.3)
            if not quiet:
                front()
            else:
                named(window())
    return True


def boxes():
    """own_window.py of the setup has the boxes and the part from Microsoft."""
    p = os.path.join(os.path.dirname(os.path.dirname(HERE)), "setup", "own_window.py")
    if not os.path.isfile(p):
        return None
    s = importlib.util.spec_from_file_location("own_window", p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def ask(look=False, quiet=False):
    """Says plainly what happened. -> 20 the own window can open now, 21 it is shown in the browser, 22 closed, 23 the question is on the screen already"""
    if quiet and window():                       # the server started anew by itself: the person may be busy with something else
        return 21
    if places.mine or window():                  # open in the browser already: it only comes to the front
        return 21 if browser() else 22
    with turn("KryoSuiteAsk" + tag(), 0) as mine:
        if not mine:
            return 23
        o, cfg, said = boxes(), {"home": HERE}, ""
        while o and not quiet and o.program(cfg) and not o.webview(cfg):      # only the free part from Microsoft is missing: the person can have it
            k = o.box("One free part from Microsoft is missing", (said + "\n\n" if said else "") + "KryoSuite shows itself with Microsoft\u2019s WebView2, and this PC doesn\u2019t have it yet. One click gets it from Microsoft and opens Microsoft\u2019s installer. It takes a minute or two and needs the internet.\n\nKryoSuite works in your browser, too.", ["Get it from Microsoft", "Open in my browser instead", "Close"], title="KryoSuite")
            if k:
                return (21 if browser() else 22) if k == 1 else 22
            said = o.get_webview(cfg)
            if not said and o.webview(cfg):
                return 20
        if look and o and o.program(cfg) and o.webview(cfg):       # all there again: the window can open
            return 20
        return 21 if browser(quiet) else 22      # P15: no question, it just opens. The page says once why


def main(a):
    if "--server" in a:
        return 0 if server() else 75
    if "--page" in a:
        at = os.environ.get("KRYO_PAGE") or ""
        if not re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}/\?k=[\w-]+", at):
            return 1
        if "--front" in a and front(True):
            return 0
        import ourtab
        return 0 if ourtab.show(at, plain=True)["ok"] else 1
    if "--front" in a:
        return 0 if front() else 1
    if "--browser" in a:                         # the watchdog, the icon and the server when the window program isn't there
        return 0 if browser("--if-none" in a) else 1
    if "--ask" in a:
        return ask("--look" in a, "--if-none" in a)
    if "--close" in a:                           # Quit: the browser window goes, too, like with its X
        for _ in range(20):
            h = window()
            if not h:
                break
            U.PostMessageW(ctypes.c_void_p(h), 0x10, None, None)
            time.sleep(0.3)
        return 0
    if "--engine-off" in a:
        import engine_start
        if not places.mine:
            engine_start.end_starters()
            engine_start.stop()
        return 0
    own = os.path.join(HERE, "window", "KryoSuite.exe")
    for _ in range(5):
        if os.path.isfile(own):
            try:
                subprocess.Popen([own], cwd=HERE, stdin=subprocess.DEVNULL)
                return 0
            except OSError:                      # Windows may refuse it: then the question
                pass
        if ask() != 20:
            break
    return 0


if __name__ == "__main__":
    os._exit(main(sys.argv[1:]))                 # a box of Windows can leave a thread behind
