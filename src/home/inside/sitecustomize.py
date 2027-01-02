# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# KryoSuite (0.2.25): runs inside every Python program that the AI starts here, before the program itself. It refuses a file or folder BEFORE it is touched when it lies in a folder the person blocked,
# or on another PC nobody was asked about - also when the script only puts the name together while it runs. A guard against mistakes; it reads nothing, writes nothing and sends nothing.
import os, sys


def _guard(told):
    import functools, json, threading
    d = json.loads(told); far_ok = bool(d.get("far")); real, busy = os.path.realpath, threading.local()
    line = lambda p: os.path.normcase(os.path.abspath(p)).rstrip("\\")
    strip = lambda p: "\\\\" + p[8:] if p[:8].upper() == "\\\\?\\UNC\\" else p[4:] if p[:4] in ("\\\\?\\", "\\??\\") else p
    no, said = [], set()
    for f in d.get("blocked") or []:
        try:
            no += [(f, x) for x in {line(f), line(strip(real(f)))}]
        except (OSError, ValueError):
            no.append((f, os.path.normcase(f).rstrip("\\")))
    own = [line(x) for x in d.get("own") or [] if x]

    @functools.lru_cache(8192)
    def why(p, here):
        t = strip(p.replace("/", "\\"))
        if t[:2] == "\\\\" and t[2:4] not in (".\\", "?\\") or here[:2] == "\\\\" and not t[1:2] == ":":
            q = line(t)
            if not far_ok and not any((q + "\\").startswith(o + "\\") for o in own):
                return "it lies on another PC in the network and the user wasn't asked about that. Write the whole address, as it is, into the command or the script: then the user is asked"
            return ""
        if t[:4] == "\\\\.\\":
            return ""
        for q in {line(t), line(strip(real(t)))}:
            for f, x in no:
                if (q + "\\").startswith(x + "\\"):
                    return "the user blocked this folder in KryoSuite (%s). Leave it alone and say so" % f
        return ""

    def look(p):
        if p is None or isinstance(p, int) or getattr(busy, "on", False):
            return
        busy.on = True
        try:
            p = os.fsdecode(p) if isinstance(p, (str, bytes, os.PathLike)) else ""
            w = why(p, os.getcwd()) if p and "\0" not in p else ""
        except (OSError, ValueError, TypeError):
            w = ""
        finally:
            busy.on = False
        if w:
            if w not in said and sys.stderr:          # many functions swallow the error ("glob" just finds nothing): it is said in any case, once
                said.add(w); sys.stderr.write("KryoSuite stopped this step: %s.\n" % w)
            raise PermissionError(13, "KryoSuite stopped this step: %s." % w)
    PATHS = {"open": (0,), "os.listdir": (0,), "os.scandir": (0,), "os.chdir": (0,), "os.mkdir": (0,), "os.remove": (0,), "os.rmdir": (0,), "os.rename": (0, 1), "os.link": (0, 1), "os.symlink": (0, 1),
             "os.startfile": (0,), "os.truncate": (0,), "os.utime": (0,), "os.chmod": (0,), "sqlite3.connect": (0,), "shutil.rmtree": (0,), "shutil.move": (0, 1), "shutil.copytree": (0, 1), "shutil.copyfile": (0, 1)}

    def hook(event, args):
        if event in PATHS:
            for i in PATHS[event]:
                if i < len(args):
                    look(args[i])
        elif event == "subprocess.Popen":
            a = args[1] if len(args) > 1 else ()
            for x in ([a] if isinstance(a, str) else list(a or ())) + [args[2] if len(args) > 2 else None]:
                x = os.fsdecode(x) if isinstance(x, (bytes, os.PathLike)) else x
                for y in ([x] + x.replace('"', " ").replace("'", " ").split() if isinstance(x, str) else ()):
                    if ("\\" in y or "/" in y) and (y[1:3] in (":\\", ":/") or y[:2] == "\\\\" or ".." in y or x is a or not y.startswith("/")):
                        look(y)
    sys.addaudithook(hook)

    def ask_first(f):          # whether something is there is asked of Windows without a report, and that alone already reaches another PC
        @functools.wraps(f)
        def g(p, *a, **k):
            look(p); return f(p, *a, **k)
        return g
    for m, names in ((os, ("stat", "lstat")), (os.path, ("exists", "isfile", "isdir", "lexists", "islink", "getsize", "getmtime", "samefile"))):
        for n in names:
            if hasattr(m, n):
                setattr(m, n, ask_first(getattr(m, n)))


_told = os.environ.get("KRYO_INSIDE")
if _told and os.name == "nt":
    try:
        _guard(_told)
        KRYO = True
    except Exception:          # the program must be able to run whatever happens here
        pass
_me = os.path.dirname(os.path.abspath(__file__))           # another sitecustomize of this Python still gets its turn
for _p in sys.path:
    _f = os.path.join(_p or ".", "sitecustomize.py")
    if os.path.normcase(os.path.abspath(_p or ".")) != os.path.normcase(_me) and os.path.isfile(_f):
        with open(_f, "rb") as _h:
            exec(compile(_h.read(), _f, "exec"), {"__name__": "sitecustomize", "__file__": _f})
        break
