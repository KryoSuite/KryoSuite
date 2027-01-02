# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""problems.py - one place for everything that goes wrong: page, server, helper programs.
Each problem is saved on this PC at once, also without a click. The same problem is one entry with a count. The full text stays here and is shown only to the person.
fixed() is what a report may hold: every value is checked against a list or is a number. There is no way for a text to get in, so no name, folder, chat or key can. What isn't on a list
becomes "not sent" and is counted. Nothing in this file sends anything."""
import ast, datetime, json, os, re, secrets, subprocess, sys, threading, time, traceback
import places

HERE, LOCK, MOST, SAID = os.path.dirname(os.path.abspath(__file__)), threading.RLock(), 200, 4000
# short codes: what went wrong, as a person would call it. New ones are added here and nowhere else.
CODES = {"answer failed": "An answer ended with an error", "model not loaded": "A model didn't load", "download stopped": "A download stopped", "feature stays off": "An added feature stays off", "first try failed": "The try after adding a feature failed",
         "update failed": "An update didn't go through", "exit hangs": "Exit didn't finish", "waited too long": "Something took far longer than normal", "page fault": "A part of the page stopped working", "server fault": "A part of KryoSuite stopped working",
         "helper ended": "A helper program ended by itself", "nothing there": "Something is missing on the page", "cut off": "KryoSuite was cut off last time", "no answer": "KryoSuite didn't answer", "other": "Something didn't work"}
PARTS = ("chat", "add", "update", "exit", "settings", "setup", "models", "preview", "create", "search", "web search", "harness", "window", "helper", "server", "page")
STEPS = ("find", "download", "check", "unpack", "install", "start", "try", "load", "run", "save", "stop", "show", "close", "ask")
KINDS = frozenset(n for n in dir(__import__("builtins")) if re.fullmatch(r"[A-Z]\w*(Error|Exception|Interrupt|Exit)", n)) | {"URLError", "HTTPError", "JSONDecodeError", "TimeoutExpired", "CalledProcessError", "BadZipFile", "IncompleteRead", "RemoteDisconnected", "SSLError",
         "TypeError", "ReferenceError", "SyntaxError", "RangeError", "AbortError", "NetworkError", "NotAllowedError", "OutOfMemoryError", "gaierror", "error"}
LIBS = frozenset(("urllib", "http", "json", "zipfile", "subprocess", "socket", "ssl", "threading", "ctypes", "asyncio", "nacl", "psutil", "numpy", "PIL", "yaml", "openpyxl", "docx"))
NO = "not sent"
_names, _seen = {}, {}


class Gone(Exception):
    """Somebody closed the page or pressed Stop: no problem of KryoSuite."""


def _file():
    return os.path.join(places.get("data"), "problems.json")


def _read():
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
        return [x for x in d if isinstance(x, dict) and x.get("id")] if isinstance(d, list) else []
    except (OSError, ValueError, RecursionError):
        return []


def _write(rows):
    p = _file(); t = "%s.%d-%d.tmp" % (p, os.getpid(), threading.get_ident())
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(t, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False); f.flush(); os.fsync(f.fileno())
        os.replace(t, p)
    except OSError:          # a full drive must not turn one problem into two
        try: os.remove(t)
        except OSError: pass


def _ours():
    """Files that came with KryoSuite: path in small letters -> the short name a report may hold. From the list of the setup; beside the source it is the folder itself."""
    if not _seen:
        top = os.path.dirname(os.path.dirname(HERE)); rows = []
        try:
            with open(os.path.join(top, "setup", "files.txt"), encoding="utf-8") as f: rows = [x.rstrip("\n").split(" ", 2)[-1] for x in f if not x.startswith("# ")]
        except OSError: pass
        if rows:
            for r in rows:
                if r.endswith((".py", ".js")): _seen[os.path.normcase(os.path.join(top, *r.split("/")))] = r
        else:
            for d in (HERE, os.path.join(HERE, "web"), os.path.join(os.path.dirname(HERE), "setup")):
                for n in os.listdir(d) if os.path.isdir(d) else ():
                    if n.endswith((".py", ".js")): _seen[os.path.normcase(os.path.join(d, n))] = ("setup/" if d.endswith("setup") else "app/home/web/" if d.endswith("web") else "app/home/") + n
    return _seen


def _defs(path):
    """Names of our own functions in our own file. A name that isn't in the file as we ship it never goes out."""
    if path not in _names:
        try:
            with open(path, encoding="utf-8") as f: _names[path] = {n.name for n in ast.walk(ast.parse(f.read())) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))} | {"<module>", "<lambda>", "<genexpr>", "<listcomp>"}
        except (OSError, ValueError, SyntaxError, RecursionError): _names[path] = set()
    return _names[path]


def chain(tb):
    """Where it happened: our file, function and line; from outside only the name of a known package."""
    out = []
    for f, line in traceback.walk_tb(tb):
        p = os.path.normcase(os.path.abspath(f.f_code.co_filename)); short = _ours().get(p)
        if short: out.append([short, f.f_code.co_name if f.f_code.co_name in _defs(f.f_code.co_filename) else NO, int(line)])
        else:
            m = str(f.f_globals.get("__name__") or "").split(".")[0]; out.append([m if m in LIBS else NO, "", 0])
    return [x for i, x in enumerate(out) if not i or x != out[i - 1]][-12:]


def note(code, part="", step="", exc=None, said="", at=None, kind="", number=None, solved=False, quiet=False):
    """Saves a problem here on the PC. Never raises: the catcher must not become a problem itself."""
    try:
        code, part, step = (v if isinstance(v, str) else "" for v in (code, part, step)); spot = ""
        if exc is not None:
            last = traceback.extract_tb(exc.__traceback__)[-1:]; spot = "%s:%s" % (last[0].filename, last[0].lineno) if last else ""      # tells two problems apart here on the PC; fixed() doesn't know it
            kind, at = type(exc).__name__, chain(exc.__traceback__); said = "" if quiet else "%s\n%s" % (said, exc) if said and str(exc) not in said else str(exc) or said
            number = next((n for n in (getattr(exc, "winerror", None), getattr(exc, "code", None), getattr(exc, "errno", None)) if isinstance(n, int) and not isinstance(n, bool)), number)
        r = {"code": code if code in CODES else "other", "part": part if part in PARTS else "", "step": step if step in STEPS else "", "kind": str(kind or "")[:60], "at": at or [], "number": number}
        now = datetime.datetime.now().isoformat(timespec="seconds"); key = json.dumps([r["code"], r["part"], r["step"], r["kind"], spot or (r["at"][-1:] if r["at"] else str(said)[:200]), number], ensure_ascii=False)
        with LOCK:
            rows = _read(); old = next((x for x in rows if x.get("key") == key), None)
            if old: rows.remove(old); old.update(last=now, count=int(old.get("count") or 1) + 1, said=str(said)[:SAID], solved=bool(solved)); old.pop("told", None)
            else: old = {"id": secrets.token_hex(8), "key": key, **r, "said": str(said)[:SAID], "first": now, "last": now, "count": 1, "solved": bool(solved)}
            rows.append(old); _write(rows[-MOST:]); return old["id"]
    except Exception:
        return ""


def solved(code, part=""):
    """It went through on a later try by itself: the entry stays, with "Solved by itself"."""
    with LOCK:
        rows = _read(); hit = [x for x in rows if x.get("code") == code and (not part or x.get("part") == part) and not x.get("solved")]
        for x in hit: x["solved"] = True
        if hit: _write(rows)
    return len(hit)


def rows():
    """For the person, on this PC: newest first, with the full text."""
    return [{"id": x["id"], "what": CODES.get(x.get("code"), CODES["other"]), "said": x.get("said") or "", "first": x.get("first"), "last": x.get("last"), "count": x.get("count") or 1, "solved": bool(x.get("solved")), "told": bool(x.get("told"))} for x in reversed(_read())]


def drop(i=None):
    with LOCK: _write([] if i is None else [x for x in _read() if x["id"] != i])


def told(i):
    with LOCK:
        r = _read()
        for x in r:
            if x["id"] in i.split(","): x["told"] = True
        _write(r)


def fixed(x):
    """One entry as it may leave the PC. -> (values, how many were held back). Read again from the lists here, so a changed file on the PC can't smuggle anything in."""
    held = 0
    def one(v, known):
        nonlocal held
        if v in ("", None): return ""
        if isinstance(v, str) and v in known: return v
        held += 1; return NO
    number = lambda v, most: v if isinstance(v, int) and not isinstance(v, bool) and -most <= v <= most else None
    short = {s: p for p, s in _ours().items()}; at = []
    for a in (x.get("at") or [])[-12:]:
        a = a if isinstance(a, list) and len(a) == 3 else [None, None, None]; f = a[0] if isinstance(a[0], str) and (a[0] in short or a[0] in LIBS) else NO; held += f == NO
        fn = ""
        if f in short and f.endswith(".py"):
            fn = a[1] if isinstance(a[1], str) and a[1] in _defs(short[f]) else NO; held += fn == NO
        at.append([f, fn, number(a[2], 10 ** 6) or 0 if f in short else 0])
    day = lambda v: v[:10] if isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", v[:10]) else ""
    return {"code": one(x.get("code"), CODES), "part": one(x.get("part"), PARTS), "step": one(x.get("step"), STEPS), "kind": one(x.get("kind"), KINDS), "at": at, "number": number(x.get("number"), 2 ** 32), "count": min(number(x.get("count"), 10 ** 6) or 1, 9999), "day": day(x.get("last")), "solved": x.get("solved") is True}, held


def text(i):
    """What a report says about one entry, in lines. The page shows exactly this before it goes."""
    if "," in i: return "\n\n".join(t for t in map(text, i.split(",")[:30]) if t)          # Report all: the newest 30 in one report
    x = next((x for x in _read() if x["id"] == i), None)
    if not x: return ""
    v, held = fixed(x); out = ["Problem: " + v["code"]] + ["%s: %s" % (n, v[k]) for n, k in (("Part", "part"), ("Step", "step"), ("Kind", "kind"), ("Number", "number"), ("Day", "day")) if v[k] not in ("", None)]
    out += ["Times: %d" % v["count"]] + (["Solved by itself"] if v["solved"] else []) + ["At: " + " > ".join(" ".join(str(y) for y in a if y not in ("", 0)) for a in v["at"])] * bool(v["at"])
    return "\n".join(out + (["Held back on the PC: %d" % held] if held else []))


def page(b):
    """A problem of the page (problems.js). Its place comes as static file and line, checked like everything else."""
    at = []
    for a in b.get("at") if isinstance(b.get("at"), list) else []:
        m = re.fullmatch(r"([\w.-]{1,60}\.js):(\d{1,6})", str(a))
        if m: at.append(["app/home/web/" + m[1], "", int(m[2])])
    return note(b.get("code"), b.get("part"), b.get("step"), said=str(b.get("said") or ""), at=at[:12][::-1], kind=b.get("kind"), number=b.get("number") if isinstance(b.get("number"), int) else None, solved=b.get("solved") is True)


def catch():
    """Everything nobody caught, in the main part and in every thread."""
    main, thread = sys.excepthook, threading.excepthook
    def a(t, e, tb): note("server fault", "server", exc=e); main(t, e, tb)
    def b(x):
        if x.exc_value is not None and x.exc_type is not SystemExit: note("server fault", "server", exc=x.exc_value)
        thread(x)
    sys.excepthook, threading.excepthook = a, b


# ---------------- cut off last time: a small mark while KryoSuite is open, taken away by Exit, Quit and an update
def _mark():
    return os.path.join(places.get("data"), "run", "open.json")


def _alive(pid):
    try:
        import psutil; return psutil.Process(int(pid)).name().lower().startswith("python")
    except Exception: return False


def _windows(since):
    """What Windows wrote down since then about its own ends: "clean" = the person shut down, restarted or signed out; "power" = it went off without that; "" = it stayed on. Only numbers and times are read."""
    ask = "*[System[(EventID=7002 or EventID=1074 or EventID=6008 or EventID=41) and TimeCreated[@SystemTime>='%s']]]" % datetime.datetime.fromtimestamp(max(0, since), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    try: t = subprocess.run([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "wevtutil.exe"), "qe", "System", "/q:" + ask, "/c:40", "/f:xml"], capture_output=True, timeout=15, creationflags=0x08000000, stdin=subprocess.DEVNULL).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError): return "clean"          # not known: nothing is claimed
    ids = {int(x) for x in re.findall(r"<EventID[^>]*>(\d+)</EventID>", t)}
    return "power" if ids & {41, 6008} else "clean" if ids else ""


def begin(windows=_windows, beat=60):
    """At the start of the server. -> True when the last time ended hard: that is one entry, and the page says one quiet line."""
    p, cut = _mark(), False
    try:
        with open(p, encoding="utf-8") as f: old = json.load(f)
        if isinstance(old, dict) and old.get("pid") != os.getpid() and not _alive(old.get("pid") or 0):
            how = windows(os.path.getmtime(p) - 120); cut = how != "clean"
            if cut: note("cut off", "server", kind="", said="The PC went off while KryoSuite was open." if how == "power" else "KryoSuite ended without Exit.")
    except (OSError, ValueError, TypeError): pass
    def write():
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f: json.dump({"pid": os.getpid()}, f)
        except OSError: pass
    def go():
        while not ended:
            time.sleep(beat)
            try: ended or os.utime(p)          # its time = the last moment KryoSuite was surely alive
            except OSError: pass
    ended.clear(); write(); LAST[0] = cut; threading.Thread(target=go, daemon=True).start(); return cut


def end():
    """Exit, Quit, an update: meant to end."""
    ended.append(1)
    try: os.remove(_mark())
    except OSError: pass


ended, LAST = [], [False]


def was_cut():
    """Once for each start: the first page that asks says it."""
    c, LAST[0] = LAST[0], False; return c
