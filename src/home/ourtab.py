# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
""" (P15): KryoSuite in the person's own browser when its own window can't open.
  show             opens it in the browser Windows uses for web pages: in a window of its own with its own profile when that browser can do it, else in a normal tab
  kind(handler)      app / tab = this page was opened by KryoSuite, '' = it was not. Only such a page may say yes or switch Full control on (caller.py)
  box(handler, ...)  in a normal tab a small window of Windows asks instead of the card: no page and no extension can press that
How a page proves it: the address it is opened with carries a ticket that works once and for two minutes. The page trades it for its key, takes it out of the address, and keeps the key in that tab only."""
import calendar, ctypes, hashlib, json, os, re, secrets, subprocess, threading, time
import gamemode, places

K = None
HEAD, LOCK, TICKETS, ASKING, SAID = "X-KryoSuite-Page", threading.Lock(), {}, set(), [""]
OWN_PROFILE = ("brave", "msedge", "chrome", "vivaldi", "chromium")          # these can show a page as a window without address bar, with a profile of its own
NOT_OURS = "This page wasn't opened by KryoSuite itself, so it can't tell that it is you. Press \"Open it properly\" at the bottom of this page and do it there."
SW = ["--no-first-run", "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required", "--disable-sync", "--disable-background-networking", "--disable-background-mode", "--window-size=1500,950"]
U = ctypes.WinDLL("user32")


def start(k):
    global K
    K = k


def _hash(x):
    return hashlib.sha256(x.encode()).hexdigest()


# ---------------------------------------------------------------- which page is ours
def _file():
    return os.path.join(K.DATA, "pages.json")


def _keys():
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, list) and time.time() - v[1] < 90 * 86400}
    except (OSError, ValueError, TypeError, IndexError, AttributeError):
        return {}


def ticket(kind):
    t = secrets.token_urlsafe(32)
    with LOCK:
        for x in [x for x, v in TICKETS.items() if v[1] < time.time()]:
            del TICKETS[x]
        TICKETS[_hash(t)] = (kind, time.time() + 120)
    return t


def trade(t):
    """The ticket for the page's key. Works once."""
    with LOCK:
        got = TICKETS.pop(_hash(str(t)), None)
        if not got or got[1] < time.time():
            return None
        key, all_ = secrets.token_urlsafe(32), _keys()
        all_[_hash(key)] = [got[0], time.time()]
        new = _file() + ".new"
        with open(new, "w", encoding="utf-8") as f:           # only what the key looks like from outside, never the key
            json.dump(dict(sorted(all_.items(), key=lambda x: -x[1][1])[:40]), f)
        os.replace(new, _file())
    return {"key": key, "kind": got[0]}


def kind(handler):
    k = handler.headers.get(HEAD) or ""
    return (_keys().get(_hash(k)) or [""])[0] if re.fullmatch(r"[A-Za-z0-9_-]{20,100}", k) else ""


# ---------------------------------------------------------------- which browser
def _of(progid):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + r"\shell\open\command") as k:
        cmd = os.path.expandvars(winreg.QueryValueEx(k, "")[0].strip())
    return cmd[1:].split('"')[0] if cmd.startswith('"') else cmd.split(" ")[0]


def default():
    """The program Windows opens web pages with, '' = can't be told. Only read."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice") as k:
            p = _of(winreg.QueryValueEx(k, "ProgId")[0])
        return p if os.path.isfile(p) else ""
    except (OSError, IndexError, TypeError, AttributeError):
        return ""


def installed():
    """Every browser that Windows knows on this PC."""
    import winreg
    out = []
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, r"Software\Clients\StartMenuInternet") as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        with winreg.OpenKey(k, winreg.EnumKey(k, i) + r"\shell\open\command") as c:
                            p = os.path.expandvars(winreg.QueryValueEx(c, "")[0]).strip().strip('"')
                        if os.path.isfile(p) and p.lower() not in [x.lower() for x in out] and "iexplore" not in p.lower():
                            out.append(p)
                    except OSError:
                        pass
        except OSError:
            pass
    return out


def name(p):
    return os.path.splitext(os.path.basename(p))[0].lower()


def word(p):
    return {"msedge": "Edge", "brave": "Brave", "chrome": "Chrome", "firefox": "Firefox", "vivaldi": "Vivaldi", "opera": "Opera", "chromium": "Chromium"}.get(name(p), name(p).capitalize())


def profile(p):
    """A folder of KryoSuite's own for each browser. The person's own profile isn't touched."""
    base = os.path.join(places.get("data") if not places.mine else os.path.join(places.ROOT, "KryoSuite"), "window-profile")
    return base if name(p) == "msedge" else base + "-" + re.sub(r"\W", "", name(p))


def command(p, at, plain=False, chat=""):
    """(what to start, app / tab)"""
    if name(p) in OWN_PROFILE:
        off = ["--disable-features=msEdgeSidebarV2,msShoppingExp,msEdgeDiscover,msEdgeStartupBoost"] if name(p) == "msedge" else []          # without the last one Edge stays in the background (150 MB) after our window has closed, in the person's own profile
        return [p, "--app=" + (at if plain else "%s#ks=%s%s" % (at, ticket("app"), chat)), "--user-data-dir=" + profile(p)] + SW + off, "app"
    return [p, at if plain else "%s#ks=%s%s" % (at, ticket("tab"), chat)], "tab"


def _start(cmd):
    env = {k: v for k, v in os.environ.items() if k != "KRYO_JOB"}
    subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def by_hand(handler):
    """A page in the person's browser that KryoSuite didn't open: it can chat, but its yes doesn't count."""
    import caller
    return not kind(handler) and caller.who(handler) == "browser"


def show(at, quiet=False, plain=False, chat=""):
    """plain = the setup's page, which has its own key in the address. quiet = nobody clicked: when a browser was opened less than a minute ago, that one counts.
    -> {"ok", "browser", "kind", "said"}. The browser of the person first, then the others that are there."""
    chat = "&chat=" + chat if isinstance(chat, str) and re.fullmatch(r"[a-z0-9]{1,40}", chat) else ""          # which chat the new page shows
    with LOCK:
        if quiet and time.time() - LAST[0] < 60:
            return {"ok": True, "browser": "", "kind": "tab", "said": ""}
        LAST[0] = time.time()
    mine = default(); rest = [p for p in installed() if p.lower() != mine.lower()]
    for i, p in enumerate(([mine] if mine else [None]) + rest):
        if not p:
            continue
        cmd, k = command(p, at, plain, chat)
        try:
            _start(cmd)
        except OSError as e:
            K and K.log("BROWSER %s didn't start: %s" % (name(p), getattr(e, "winerror", "")))
            continue
        said = SAID[0] = "" if p == mine else ("Your usual browser didn't start" if mine else "Windows didn't say which browser is your usual one") + ", so KryoSuite opened in %s." % word(p)
        K and K.log("GUI window: %s (%s)" % (name(p), k))
        return {"ok": True, "browser": word(p), "kind": k, "said": said}
    return {"ok": False, "error": "KryoSuite found no browser on this PC that it could open."}


# ---------------------------------------------------------------- the window file vanishes while KryoSuite is open
LAST = [0.0]
OWN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "window", "KryoSuite.exe")


_KK = ctypes.WinDLL("kernel32"); _KK.OpenProcess.restype = ctypes.c_void_p


def _hold(pid):
    """A look at how this program will have ended: 0x1000 = ask only. None = Windows says no."""
    return _KK.OpenProcess(0x1000, False, pid)


def _ended_itself(h):
    """Did it end the normal way (code 0)? Then the person or KryoSuite closed it. Not known = yes: when in doubt it stays closed."""
    c = ctypes.c_ulong(0)
    return not h or not _KK.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(c)) or c.value == 0


def _program(known=None):
    """Our window program as it runs now: a psutil.Process or None. known = the one from the last look, which costs nearly nothing to ask again."""
    import psutil
    try:
        if known and known.is_running():
            return known
        for p in psutil.process_iter(["name"]):
            if (p.info["name"] or "").lower() == os.path.basename(OWN).lower():
                try:
                    if os.path.normcase(p.exe()) == os.path.normcase(OWN):
                        return p
                except psutil.Error:
                    pass
    except psutil.Error:
        pass
    return None


def _shown(pid):
    """Is a window of this program on the screen (or minimised)? Closed by the person = no, although the icon beside the clock stays."""
    hit = []

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        n, t = ctypes.c_ulong(), ctypes.create_unicode_buffer(64)
        U.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(n))
        if n.value == pid and U.IsWindowVisible(ctypes.c_void_p(h)) and U.GetWindowTextW(ctypes.c_void_p(h), t, 64) and t.value.startswith("KryoSuite"):
            hit.append(h)
            return 0
        return 1
    U.EnumWindows(each, None)
    return bool(hit)


def _may():
    """At most twice in ten minutes, also when KryoSuite was started again in between."""
    p, now = os.path.join(K.DATA, "window-opened.json"), time.time()
    try:
        with open(p, encoding="utf-8") as f:
            was = [float(x) for x in json.load(f) if 0 <= now - float(x) < 600]
    except (OSError, ValueError, TypeError):
        was = []
    if len(was) >= 2:
        return False
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(was + [now], f)
    os.replace(p + ".new", p)
    return True


def look_after(at, pause=1.0, slow=40):
    """ (P15): the window was open, its program is gone and nobody closed it, and its file is gone, too: a virus scanner took it. Then KryoSuite opens in the browser, once.
    A window the person closed, Quit, an update, Game Mode and a crash with the file still there open nothing (P35: closed stays closed). Runs in this server, no helper."""
    p, open_, turn, h, seen = None, False, 0, None, 0
    while not K.state.get("quitting"):
        time.sleep(pause); turn += 1
        try:
            if p is None:
                if turn % 5 == 1:
                    p = _program(); open_ = False
                    if h:
                        _KK.CloseHandle(ctypes.c_void_p(h))
                    h = _hold(p.pid) if p else None
                continue
            if _program(p) is p:
                open_ = _shown(p.pid); seen = time.time()
                continue
            p = None
            if not open_ or gamemode.on():
                if not os.path.isfile(OWN):
                    K.log("GUI window: ended and its file is gone, but %s, so nothing opens" % ("Game Mode is on" if open_ else "it wasn't on the screen"))
                continue
            itself = _ended_itself(h)
            gone, end = 0, time.time() + slow            # a scanner ends the program first and takes the file some seconds later
            while time.time() < end and gone < 4 and not K.state.get("quitting"):
                time.sleep(pause); gone = 0 if os.path.isfile(OWN) else gone + 1
                if not gone and _program():              # opened again meanwhile
                    break
            if gone < 4 or K.state.get("quitting") or gamemode.on():
                continue
            if itself and not _defender(seen - 120):      # it ended with code 0, as after a normal close. Only when Windows' log says that Defender took it just now, it was the scanner after all
                K.log("GUI window: ended the normal way and its file is gone, so it stays closed")
                continue
            if not _may():
                K.log("GUI window: its file is gone again, not opened a third time in ten minutes")
                continue
            K.log("GUI window: ended by somebody else and its file is gone, so the browser")
            show(at, True)
        except Exception as e:
            K.log("GUI window: look_after %s" % type(e).__name__); p = None; time.sleep(5)


# ---------------------------------------------------------------- what the page remembers in its browser: another browser starts with it, too
KEPT = {"ks-look": r"[a-z]{1,20}", "ks-magic-chat": r"[a-z0-9]{1,40}", "lastChat": r"[a-z0-9]{1,40}", "ks-firstrun-done": r"1", "ks-walk": r"1", "ks-view": r"[a-z]{1,20}", "ks-magic-visits": r"\d{1,6}"}      # no words of any chat


def kept():
    try:
        with open(os.path.join(K.DATA, "page-kept.json"), encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if k in KEPT and isinstance(v, str) and re.fullmatch(KEPT[k], v)}
    except (OSError, ValueError, AttributeError):
        return {}


def keep(b):
    new = {k: v for k, v in b.items() if k in KEPT and isinstance(v, str) and re.fullmatch(KEPT[k], v)}
    with LOCK:
        if new and new != kept():
            p = os.path.join(K.DATA, "page-kept.json")
            with open(p + ".new", "w", encoding="utf-8") as f:
                json.dump(new, f)
            os.replace(p + ".new", p)
    return True


def few_dumps(at, most=3):
    """Dumps of a crashed page (WebView2 writes them into the window's own folder, they go nowhere): only the newest stay. Returns how many went."""
    d, n = os.path.join(at, "own", "EBWebView", "Crashpad", "reports"), 0
    try:
        l = sorted((e for e in os.scandir(d) if e.name.lower().endswith(".dmp") and e.is_file(follow_symlinks=False)), key=lambda e: e.stat().st_mtime, reverse=True)
    except OSError:
        return 0
    for e in l[most:]:
        try:
            os.remove(e.path)
            n += 1
        except OSError:
            pass
    return n


# ---------------------------------------------------------------- the question in a normal tab
def _ask(title, text, gone=lambda: False):
    """Yes / No in a window of Windows. gone() = answered somewhere else: it closes by itself, that is a No here."""
    got = []
    t = threading.Thread(target=lambda: got.append(U.MessageBoxW(None, text, title, 0x4 | 0x20 | 0x100 | 0x10000 | 0x40000)), daemon=True)      # Yes/No, No is marked first, in front
    t.start()
    while t.is_alive():
        t.join(.5)
        if t.is_alive() and gone():
            h = U.FindWindowW("#32770", title)
            if h:
                U.PostMessageW(ctypes.c_void_p(h), 0x111, 7, None)      # 7 = its No button
    return bool(got) and got[0] == 6


def box(handler, path, b):
    """'' = go on, else the sentence for the page. Only for a normal tab, and only where a yes is needed anyway."""
    if kind(handler) != "tab":
        return ""
    no = secrets.token_hex(2)
    if path == "/api/full" and b.get("on"):
        return "" if _ask("KryoSuite (%s)" % no, "Switch Full control on for this chat?\n\nIt then does everything on this PC without asking you first.") else "Full control stays off."
    if path == "/api/update" and b.get("do") == "now":
        return "" if _ask("KryoSuite (%s)" % no, "Update KryoSuite now?\n\nIt closes, puts the new version in and opens again.") else "Nothing was changed."
    if path == "/api/approve" and b.get("ok"):
        a = K.state["approvals"].get(b.get("id"))
        if not a or a["event"].is_set():
            return ""
        with LOCK:
            if b["id"] in ASKING:           # the page was loaded again: the question is on the screen already
                return "KryoSuite asks you in a small window of its own. Answer there."
            ASKING.add(b["id"])
        what = "\n".join("%s: %s" % (k, v) for k, v in (a.get("args") or {}).items())
        what = what if len(what) < 900 else what[:900] + "\n... (all of it stands in the chat)"
        try:
            yes = _ask("KryoSuite (%s)" % no, "May KryoSuite do this?\n\n%s\n%s\n\n%s" % (str(a.get("name")).split("__")[-1].replace("_", " "), a.get("why") or "", what), a["event"].is_set)
        finally:
            with LOCK:
                ASKING.discard(b["id"])
        if yes:
            return ""
        with K.lock:
            if not a["event"].is_set():
                a["ok"] = False; a["event"].set()
        return "You said no."
    if path == "/api/later" and (b.get("ok") or "settled" in b):
        n = len(b.get("ids") or [b.get("id")])
        return "" if _ask("KryoSuite (%s)" % no, "Say yes to %s in the Waiting list?" % ("this step" if n == 1 else "%d steps" % n)) else "Nothing was changed."
    return ""


# ---------------------------------------------------------------- the short note, once each time it happens
def _note_file():
    return os.path.join(K.DATA, "window-note.json")


def _defender(since=0):
    """Does Windows' own log say that Defender took the file (after this time)? Only read, only our own file's name."""
    try:
        q = "*[System[(EventID=1116 or EventID=1117)]]"
        r = subprocess.run(["wevtutil", "qe", "Microsoft-Windows-Windows Defender/Operational", "/q:" + q, "/c:30", "/rd:true", "/f:xml"], capture_output=True, timeout=20, creationflags=0x08000000)
        own = os.path.join(os.path.dirname(os.path.abspath(__file__)), "window", "KryoSuite.exe").lower()
        for x in r.stdout.decode("utf-8", "replace").lower().split("</event>"):
            at = re.search(r"systemtime=['\"](\d{4}-\d\d-\d\dt\d\d:\d\d:\d\d)", x)
            if own in x and at and calendar.timegm(time.strptime(at[1], "%Y-%m-%dt%H:%M:%S")) >= since:
                return True
        return False
    except (OSError, subprocess.SubprocessError):
        return False


KNOWN = ("Known issue: a virus scanner may remove KryoSuite's window file, KryoSuite.exe. Then KryoSuite opens in your browser, and your chats and files stay. "
         "Don't allow or restore the file. More about it: Settings, Readme.")


def note(change=False):
    """The note for the page, None = nothing to say. One time the file goes away = one note. The known issue itself: once on this PC, at the first opening."""
    own = os.path.join(os.path.dirname(os.path.abspath(__file__)), "window", "KryoSuite.exe")
    there = os.path.isfile(own)
    with LOCK:
        try:
            with open(_note_file(), encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        was = dict(d); known = bool(d.get("known"))
        if there:
            d = {"known": known}
        elif not d.get("since"):
            d = {"since": time.time(), "by": "defender" if _defender() else "", "seen": False, "known": known}
        if change:
            d["known"] = True
            if not there:
                d["seen"] = True
                SAID[0] = ""
        if d != was:
            with open(_note_file() + ".new", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(_note_file() + ".new", _note_file())
    if there:
        return None if d["known"] else KNOWN
    if d.get("seen"):
        return None
    why = "Windows Defender took away KryoSuite's window file, KryoSuite.exe." if d.get("by") else "KryoSuite's window file, KryoSuite.exe, is missing. A virus scanner may have removed it."
    return why + " So KryoSuite opened in your browser. " + (SAID[0] + " " if SAID[0] else "") + "Your chats and files are safe, and you can go on here. You don't need to allow or restore anything. More about it: Settings, Readme."
