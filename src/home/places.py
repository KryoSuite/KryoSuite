# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# places.py - the ONE place that knows where everything is: folders, programs, ports.
#   kryosuite.json found (env KRYOSUITE_CONFIG, or next to the program, looking upwards from here) = everything comes from that file.
#   no such file = the first install: everything is worked out from the program's own folder (<place>\stack\home -> <place>).
# get(name, default)   a value          tool("pictures")   its place, or None when this PC doesn't have it
# port("engine")       a port number    save({...})        change the settings file
# at("stack", "models.ini")   a path as the first install lays it out, and the matching place everywhere else
# Standard library only. Starts nothing, writes nothing (except save).
import json, os, sys, threading, time
import subprocess


def _readable(first=subprocess.Popen.__init__):
    """What Windows' tools print is in the console's old letters. One "\u00fc" in the name of a running program must not lose the whole answer."""
    def init(self, *a, **k):
        if (k.get("text") or k.get("universal_newlines") or k.get("encoding")) and not k.get("errors"):
            k["errors"] = "replace"
        first(self, *a, **k)
    subprocess.Popen.__init__ = init


_readable()


def _straight():
    """Talk between KryoSuite's own programs stays on this PC, also when Windows is told to send everything through a company's proxy or a VPN program. Downloads still go the way Windows says."""
    import re, socket, urllib.request as u
    old = u.proxy_bypass
    if getattr(old, "kryo", 0):
        return

    def new(host, *a):
        h = str(host).lower().rpartition(":")[0] if str(host).count(":") == 1 or "]:" in str(host) else str(host).lower()
        return True if re.fullmatch(r"127(\.\d{1,3}){3}|localhost|\[?::1\]?|0\.0\.0\.0", h) or h == socket.gethostname().lower() else old(host, *a)
    new.kryo = 1
    u.proxy_bypass = new


_straight()

HERE = os.path.dirname(os.path.abspath(__file__))
PORTS = {"app": 8200, "engine": 8080, "local": 3200, "pictures": 8190, "comfy": 8188, "voice": 8191, "video": 8194, "nano": 8091, "search": 8889}
TOOLS = {   # where the first install has them
    "pictures": ("stack", "image"), "video": ("stack", "image"), "music": ("stack", "create", "music"), "sound": ("stack", "create", "sound"),
    "voice": ("stack", "voice"), "3d": ("stack", "create", "3d"), "parts": ("stack", "part3d"), "search": ("stack", "searxng-native"),
    "materials": ("stack", "create", "tatami-deformer"), "split": ("stack", "create", "tatami-deformer"), "songreader": ("tools", "reflab"),
    "opencode": ("opencode-cli", "opencode.exe"), "claude": None, "ffmpeg": ("tools", "ffmpeg", "bin", "ffmpeg.exe")}
WORDS = {   # the one plain sentence for something this PC doesn't have
    "pictures": "Pictures are switched off: there is no picture maker on this PC.", "video": "Videos are switched off: there is no video maker on this PC.",
    "music": "Songs are switched off: there is no song maker on this PC.", "sound": "Sounds are switched off: there is no sound maker on this PC.",
    "voice": "Reading aloud is switched off: there is no voice maker on this PC.", "3d": "3D models are switched off: there is no 3D maker on this PC.",
    "parts": "Exact 3D parts are switched off: there is no part maker on this PC.", "search": "Searching the web is switched off: there is no search helper on this PC.",
    "materials": "Materials are switched off: there is no material maker on this PC.", "split": "Splitting songs is switched off: there is no song splitter on this PC.",
    "songreader": "Mashups and measuring songs are switched off: there is no song reader on this PC.",
    "opencode": "OpenCode is not on this PC.", "claude": "Claude Code is not on this PC.", "ffmpeg": "Working with sound and video files is switched off: ffmpeg is not on this PC.",
    "listen": "The microphone is switched off: there is no speech reader on this PC. You can type instead.",
    "modes": "There is nothing to choose between AI and Shared on this PC."}
_lock = threading.Lock()
_c = {"t": 0.0, "mt": None, "d": {}}


def _whole(p, tries=40):
    """The settings, {} only when there is no such file. Held by another program: waits up to 4 seconds, then the error; damaged: the error, too."""
    for n in range(tries):
        try:
            with open(p, encoding="utf-8-sig") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                raise ValueError("not a settings file: " + p)
            return d
        except FileNotFoundError:
            return {}
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(0.1)


def _read(p):
    try:
        return _whole(p)
    except ValueError:
        return {}
    except OSError:
        return None


def _find():
    p = os.environ.get("KRYOSUITE_CONFIG")
    if p and os.path.basename(p) != "setup-window.json":      # that one was only for the window while the setup was in it
        return os.path.abspath(p)
    d = HERE
    while True:
        if os.path.isfile(os.path.join(d, "kryosuite.json")):
            return os.path.join(d, "kryosuite.json")
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


_up2 = os.path.dirname(os.path.dirname(HERE))
_first = os.environ.get("KRYOSUITE_FIRST")      # tests of the first install: this folder is <place>
FILE = None if _first else _find()
mine = not FILE and (bool(_first) or [x.lower() for x in HERE.split(os.sep)[-2:]] == ["stack", "home"])      # True = the first install
if not mine:
    FILE = FILE or os.path.join(_up2, "kryosuite.json")
ROOT = os.path.dirname(FILE) if FILE else _first or _up2
_own = (_read(os.path.join(HERE, "owner.json")) or {}) if mine else {}      # what only the first install has; never part of a package


def _cfg():
    """The settings file, read again when it changed (looked at most once a second)."""
    if mine:
        return _own
    if time.time() - _c["t"] > 1:
        with _lock:
            _c["t"] = time.time()
            try:
                mt = os.path.getmtime(FILE)
            except OSError:
                mt = None
            if mt != _c["mt"]:
                d = _read(FILE)
                if d or d is not None and not _c["d"]:       # half written, held or gone right now: keep what we had, look again
                    _c.update(mt=mt, d=d)
    return _c["d"]


def _speaker(p):
    """Two clicks while the file is held: only the first of the waiting programs says it. A handle, or None when another one is first."""
    import ctypes, hashlib
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    h = k.CreateMutexW(None, False, "Local\\KryoSuiteHeld-" + hashlib.sha256(os.path.abspath(p).lower().encode("utf-8")).hexdigest()[:16])
    if ctypes.get_last_error() == 183:
        k.CloseHandle(ctypes.c_void_p(h))
        return None
    return lambda: k.CloseHandle(ctypes.c_void_p(h))


def _begin():
    """The first look, before anything asks for a place. A held file is waited for, up to a minute, a damaged one for two seconds (somebody may be writing it); then the program ends with a plain sentence: with the usual folder and port it would show no chats and write new ones somewhere else."""
    import glob
    box, now = os.environ.pop("KRYOSUITE_BOX", None), time.time()
    end, first = now + float(os.environ.get("KRYOSUITE_WAIT") or 60), 0
    while True:
        try:
            mt = os.path.getmtime(FILE) if os.path.exists(FILE) else None
            d = _whole(FILE, 1)
            if d or mt is None and not glob.glob(glob.escape(FILE) + ".damaged-*"):       # put aside as damaged, and the setup wasn't gone through again: the same as damaged
                if first:
                    first()
                return _c.update(t=time.time(), mt=mt, d=d)
            raise ValueError("empty")
        except ValueError:
            first = _speaker(FILE) if first == 0 and box else first
            if time.time() < now + 2:
                time.sleep(0.2)
                continue
            said = "KryoSuite's settings file %s is damaged. Please open KryoSuite from the Start menu: it keeps the damaged file and opens the setup. Your chats stay where they are." % os.path.basename(FILE)
        except OSError:
            first = _speaker(FILE) if first == 0 and box else first
            if time.time() < end:
                time.sleep(0.2)
                continue
            said = "Another program is using KryoSuite's file %s right now. KryoSuite wasn't started and nothing was changed. Please try again in a moment." % os.path.basename(FILE)
        if box:         # opened by a person: KryoSuite.ps1 sets it
            import ctypes
            first and ctypes.windll.user32.MessageBoxW(None, said, "KryoSuite", 0x30)
        elif sys.stderr:
            print(said, file=sys.stderr)
        sys.exit(75)


_box = bool(os.environ.get("KRYOSUITE_BOX"))       # a person opened it; _begin() takes the mark away
if not mine:
    _begin()


def _path(v):
    return os.path.normpath(os.path.join(ROOT, os.path.expandvars(v)))


def companion_folder():
    """Where a desktop companion lies that an older KryoSuite added: its files and its window stay the person's own."""
    return _cfg().get("pip_app") or next((f["pip_home"] for f in (_cfg().get("features") or {}).values() if isinstance(f, dict) and f.get("pip_home")), None)


def get(name, default=None):
    v = _cfg().get(name)
    if name == "model_dirs" and not v:      # [] = no folder picked yet
        v = None
    if v is not None:
        return _path(v) if name in ("home", "data", "logs", "output", "creations", "creations_from", "engine_exe", "models_ini") else [_path(x) for x in v] if name == "model_dirs" else v
    if mine:
        own = {"home": HERE, "data": ("KryoSuite",), "logs": ("logs",), "output": (), "engine_exe": ("llama.cpp", "llama-server.exe"), "models_ini": ("stack", "models.ini")}.get(name)
        if name == "model_dirs":
            return [os.path.join(ROOT, "models")]
        return default if own is None else own if isinstance(own, str) else os.path.join(ROOT, *own)
    data = lambda *p: os.path.join(get("data"), *p)
    return {"home": lambda: HERE, "data": lambda: os.path.join(ROOT, "data"), "logs": lambda: data("logs"), "output": lambda: data("output"),
            "models_ini": lambda: data("models.ini"), "model_dirs": lambda: [data("models")],
            }.get(name, lambda: default)()


def _tool_path(name):
    if not mine:
        v = (_cfg().get("tools") or {}).get(name)
        if name == "claude" and not v and any(isinstance(f, dict) and f.get("use") == "claude" for f in (_cfg().get("features") or {}).values()):
            import claude_home          # the person's own one, wherever its maker put it today
            return claude_home.find()
        return _path(v) if v else None
    if name == "claude":
        return os.path.join(os.environ.get("USERPROFILE", r"C:\Users\Default"), ".local", "bin", "claude.exe")
    return os.path.join(ROOT, *TOOLS[name]) if name in TOOLS else None


def tool(name):
    """The tool's folder or program, or None. In the settings but gone from the disk = the person doesn't have it."""
    p = _tool_path(name)
    return p if p and os.path.exists(p) else None


def why(name):
    """'' when the tool is here, else the one plain sentence."""
    return "" if tool(name) else WORDS.get(name, "This is not on this PC.")


def port(name):
    had = _cfg().get("ports") or {}
    return int(had.get(name) or (had.get("pip") if name == "local" else 0) or PORTS[name])          # "pip": what this port was called before 0.2.27


def url(name):
    return "http://127.0.0.1:%d" % port(name)


def at(*parts):
    if mine:
        return os.path.join(ROOT, *parts)
    p = [x for s in parts for x in s.replace("/", "\\").split("\\") if x]
    low, data = [x.lower() for x in p], get("data")
    rest = lambda n, *base: os.path.join(*base, *p[n:])
    absent = lambda: os.path.join(data, "absent", *p)          # a place that is never there
    if not p:
        return data
    if low[0] == "kryosuite":
        return rest(1, data)
    if low[0] == "logs":
        return rest(1, get("logs"))
    if low[0] in ("images", "videos", "voices", "creations", "music"):
        return rest(0, get("output"))
    if low[0] == "my creations":
        return rest(1, get("creations")) if get("creations") else rest(0, get("output"))      # a folder people can find (creations.py); without one as before
    if low[0] == "models":
        return rest(1, get("model_dirs")[0])
    if low[:2] == ["archive", "models"]:
        return rest(2, get("model_dirs")[0] + " (put away)")    # beside the models, so on the same drive
    if low[0] == "work" or low[:2] in (["stack", "engine.lock"], ["stack", "pause-tests.flag"]) or low == ["stack", "health", "killed.json"]:
        return os.path.join(data, "run", p[-1])
    if low[:2] == ["stack", "models.ini"]:
        return get("models_ini")
    if low[:2] == ["stack", "home"]:
        return rest(2, HERE)
    engine = os.path.join(os.path.dirname(HERE), "engine")
    if low[:2] == ["stack", "start-local-ai-engine.ps1"]:
        return os.path.join(engine, "Start-Engine.ps1")
    if low[:2] == ["stack", "restart-ai-engine.ps1"]:
        return os.path.join(engine, "Restart-Engine.ps1")
    if low[:2] == ["stack", "health"]:
        return rest(2, engine)
    if low[:2] == ["stack", "create"]:
        t = _tool_path(low[2]) if len(low) > 2 and low[2] in TOOLS else None
        if t:
            return rest(3, t)
        any_ = next((x for x in map(_tool_path, ("music", "sound", "3d")) if x), None)
        return rest(2, os.path.dirname(any_)) if any_ else absent()
    for name, own in TOOLS.items():
        if own and low[:len(own)] == list(own):
            t = _tool_path(name)
            return rest(len(own), t) if t else absent()
    if low[:3] == ["tools", "ffmpeg", "bin"]:
        t = _tool_path("ffmpeg")
        return rest(3, os.path.dirname(t)) if t else absent()
    if low[0] == "comfyui" and "python_embeded" in low:         # the Python that runs all this
        return os.path.join(os.path.dirname(sys.executable), *p[low.index("python_embeded") + 1:])
    if low[:3] == ["experiments", "claude-local", "config"]:
        return rest(3, data, "claude-config")
    if low[0] == "backups":
        return rest(0, data)
    if low[0] == "setup-log.txt":
        return os.path.join(get("logs"), p[0])
    if low[0].startswith("how-to-change-anything"):
        return os.path.join(data, p[0])
    return absent()


def save(changes):
    """Merges into the settings file. The first install has none and must not get one by accident."""
    if mine:
        raise RuntimeError("This install has no settings file: its places come from its own folder.")
    with _lock:
        d = _whole(FILE)       # an error here means: nothing is written
        if not d:              # gone or put aside: a new one with only this change in it would count as whole at every later start
            raise FileNotFoundError("KryoSuite's settings file %s isn't there, so nothing was saved." % os.path.basename(FILE))
        for k, v in changes.items():
            d[k] = dict(d[k], **v) if isinstance(v, dict) and isinstance(d.get(k), dict) else v
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        with open(FILE + ".new", "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(FILE + ".new", FILE)
        _c.update(t=0.0, mt=None, d=d)
    return d


def _same(a, b):
    return bool(a and b) and os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))     # capitals, short names and links don't matter


def record(name, p=None, ports=None, key=None):
    """Notes which program is ours (its number and when it began), so it is known again when Windows doesn't show its command line, as with one started as administrator."""
    if mine and name != "app":
        return
    try:
        import psutil
        p = p or psutil.Process()
        f = os.path.join(get("data"), "run", name + ".json")
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f + ".new", "w", encoding="utf-8") as o:
            json.dump({"pid": p.pid, "born": int(p.create_time() * 1000), **({"ports": ports} if ports else {}), **({"key": key} if key else {})}, o)
        os.replace(f + ".new", f)
    except Exception:
        pass


def recorded(name, p):
    try:
        with open(os.path.join(get("data"), "run", name + ".json"), encoding="utf-8-sig") as f:
            d = json.load(f)
        return d["pid"] == p.pid and abs(d["born"] - p.create_time() * 1000) < 1500
    except Exception:
        return False


def alive(name):
    """The program noted under this name while it runs, by number and time of birth, else None."""
    try:
        import psutil
        with open(os.path.join(get("data"), "run", name + ".json"), encoding="utf-8-sig") as f:
            p = psutil.Process(json.load(f)["pid"])
        return p if not mine and p.pid != os.getpid() and p.is_running() and recorded(name, p) else None
    except Exception:
        return None


def end(names, seconds=10):
    """Ends our own makers ("pictures", "voice", "video") with all they started, and comes back when they are gone, so the graphics card is free again. Known by number and time of birth, never by name.
    They start again when they are needed. -> the ones that were running and are gone; alive() tells about one that wouldn't go"""
    if mine:
        return []
    import psutil
    had, stop = [], time.time() + seconds
    for name in names:
        _c["ended " + name] = _c.get("ended " + name, 0) + 1       # a start that is just under way in this program gives up: kryo_tools.ready()
    while True:
        hit = []
        for name in names:
            p = alive(name)
            if not p:
                continue
            had += [name] if name not in had else []
            hit.append(p)                            # the maker first: it would start its engine again
            try:
                hit += p.children(recursive=True)
            except psutil.Error:
                pass
        for p in hit:
            try:
                p.kill()                             # psutil looks first whether it is still the same program
            except psutil.Error:
                pass
        if hit:
            psutil.wait_procs(hit, max(0.1, stop - time.time()))
        if not hit or time.time() > stop:
            return [n for n in had if not alive(n)]


def app_mark():
    """Number and time of birth of the running KryoSuite, for programs that have to go when it goes; "" = not known."""
    try:
        import psutil
        with open(os.path.join(get("data"), "run", "app.json"), encoding="utf-8-sig") as f:
            d = json.load(f)
        return "%d:%d" % (d["pid"], d["born"]) if not mine and recorded("app", psutil.Process(d["pid"])) else ""
    except Exception:
        return ""


def running():
    """The ports of our app when it runs, whatever kryosuite.json says; else None."""
    try:
        import psutil
        with open(os.path.join(get("data"), "run", "app.json"), encoding="utf-8-sig") as f:
            d = json.load(f)
        return d["ports"] if recorded("app", psutil.Process(d["pid"])) else None
    except Exception:
        return None


def only_one(seconds=10):
    """Two servers on the same chats would both write them and both carry on the same answer: the first one holds a file in its data folder open for as long as it runs. Windows lets go of it when the program ends, however it ends. False = another one has it."""
    if mine:
        return True
    import ctypes
    f = os.path.join(get("data"), "run", "server.lock")
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    end = time.time() + seconds       # one that is just ending may need a moment
    while True:
        try:
            os.makedirs(os.path.dirname(f), exist_ok=True)
        except OSError:
            return True
        h = k.CreateFileW(ctypes.c_wchar_p(f), ctypes.c_uint32(0x40000000), 1, None, 4, 0x80, None)      # to write; others may only read
        if h != ctypes.c_void_p(-1).value or ctypes.get_last_error() != 32:
            _c["lock"] = h      # held until the program ends; any other trouble with that file doesn't keep KryoSuite from starting
            return True
        if running() or time.time() > end:
            return False
        time.sleep(0.2)


def _yes(text):
    import ctypes
    return ctypes.windll.user32.MessageBoxW(None, text, "KryoSuite", 0x04 | 0x30 | 0x10000) == 6


def stuck(seconds=20):
    """Another server has these chats. It answers, or it has only just begun: None. It hangs and a person is there: they are asked, and only with their Yes that one program is ended. -> True = it is gone and we hold the chats now, False = they said no."""
    p = alive("app") if _box else None
    if not p:
        return None
    import urllib.error, urllib.request
    try:
        with open(os.path.join(get("data"), "run", "app.json"), encoding="utf-8-sig") as f:
            at = "http://127.0.0.1:%d/api/status" % int(json.load(f)["ports"]["app"])
        end, op = time.time() + seconds, urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while True:
            try:
                op.open(at, timeout=4).close()
                return None
            except urllib.error.HTTPError:       # it says something: it is alive
                return None
            except OSError:
                if not p.is_running():
                    return only_one() or None
                if time.time() > end:
                    break
                time.sleep(0.5)
        first = _speaker(FILE)                   # two clicks: one question
        if not first:
            return None
        try:
            if not _yes("KryoSuite is open, but it hasn't answered for a while.\n\nEnd it and open it again? Your saved chats stay. An answer that was just being written can be cut off."):
                return False
            if p.is_running() and recorded("app", p):        # the same program still, looked at again right before
                p.kill()
                p.wait(10)
            return only_one() or None
        finally:
            first()
    except Exception:        # not readable, not allowed: as before
        return None


def _cmd(p):
    try:
        return p.cmdline()
    except Exception:       # gone meanwhile, another person's, or started as administrator
        return []


def our_app(p):
    return recorded("app", p) or any(_same(x, os.path.join(HERE, "home_server.py")) for x in _cmd(p) if x.lower().endswith("home_server.py"))


def our_engine(p):
    """The engine we started, or one with our port and our list of models. The program alone says nothing: the person can use the same one themselves, and so can another KryoSuite."""
    c = _cmd(p)
    said = lambda k: next((c[i + 1] for i in range(len(c) - 1) if c[i] == k), None)
    return recorded("engine", p) or said("--port") == str(port("engine")) and (_same(said("--models-preset"), get("models_ini")) or _same(said("--models-preset"), os.path.join(get("data"), "run", "models-cards-left.ini")))


def called(p):
    """A name a person can do something with."""
    c = " ".join(_cmd(p)).lower()
    try:
        return "another KryoSuite" if "home_server.py" in c or "--models-preset" in c and "\\models.ini" in c else p.name() or "unknown"
    except Exception:
        return "unknown"


def listeners(n):
    """The programs that listen on this port of this PC."""
    import psutil
    out = []
    for i in {c.pid for c in psutil.net_connections("tcp") if c.status == psutil.CONN_LISTEN and c.laddr.port == n and c.laddr.ip in ("127.0.0.1", "0.0.0.0", "::") and c.pid}:
        try:
            out.append(psutil.Process(i))
        except psutil.Error:
            pass
    return out


def _free(n):
    import socket
    with socket.socket() as s:
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(("127.0.0.1", n))
            return not listeners(n)
        except OSError:
            return False


def _blocked(n, end=0):
    """Nobody listens there, and yet it can't be used: Windows has reserved it (Hyper-V, WSL, Docker), or a program has it without listening."""
    import socket
    while True:
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", n))      # like the server does
                return False
            except OSError as e:
                if getattr(e, "winerror", 0) == 10013 or time.time() > end:      # not allowed; or in use, and not only by the last words of a program that has just ended
                    return True
        time.sleep(0.3)


def settle():
    """Before KryoSuite starts: is a port of ours in somebody else's hands, for example another KryoSuite's? Then free ones are taken and written down. 0 = all as it was, 10 = new ports."""
    have = {k: port(k) for k in ("app", "engine", "local")}
    now = running()
    if now:         # it runs already, on ports the file doesn't have any more: the file is put right
        now = {k: int(n) for k, n in now.items() if k in have}
        if now == {k: have[k] for k in now}:
            return 0
        save({"ports": now})
        return 10
    who, end = {k: listeners(n) for k, n in have.items()}, time.time() + 5
    ours = {k for k in have if any((our_engine if k == "engine" else our_app)(p) for p in who[k])}
    if "app" in ours:
        return 0
    move = [k for k in have if k not in ours and (who[k] or who["app"] or _blocked(have[k], end))]        # another KryoSuite: its engine may only be asleep, so all of them
    new, taken = {}, set(have.values()) | set(PORTS.values()) | {port(k) for k in PORTS}
    for k in move:
        n = have[k] + 1
        while n in taken or not _free(n):
            n += 1
            if n > have[k] + 500 or n > 65000:
                return 1
        taken.add(n)
        new[k] = n
    if new:
        save({"ports": new})
    return 10 if new else 0


def port_taken(n):
    """KryoSuite can't open its connection and no free one was found: says which program has it and what to do. A person opened it = in a box, else in the error output."""
    who = next((called(p) for p in listeners(n)), "")
    said = "KryoSuite can't open, because its connection (port %d) is taken%s, and no free one was found nearby. %s, then open KryoSuite again. Your chats are saved." % (
        n, " by " + who if who and who != "unknown" else " by another program", "Close %s" % who if who and who != "unknown" else "Close other programs or restart the PC")
    if _box:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, said, "KryoSuite", 0x30 | 0x10000)
    elif sys.stderr:
        print(said, file=sys.stderr)
    return said


def folders():
    """Makes the folders the app writes in (nothing on the first install: they are there)."""
    if not mine:
        for d in (get("data"), get("logs"), get("output"), os.path.dirname(get("models_ini")), os.path.join(get("data"), "run"), os.path.join(get("data"), "backups")):
            os.makedirs(d, exist_ok=True)
        if not os.path.exists(get("models_ini")):
            with open(get("models_ini"), "w", encoding="utf-8") as f:
                f.write("; The models KryoSuite may use, one [name] with its settings each.\n")


if __name__ == "__main__":      # KryoSuite.ps1 asks before the start
    sys.exit(0 if mine else settle())
