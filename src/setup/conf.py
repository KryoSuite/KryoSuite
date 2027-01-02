# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# conf.py - kryosuite.json (the ONE settings file) and models.ini. Everything is written to a new file first and then swapped in.
import json, os, re, socket, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)            # the KryoSuite folder
TOOLS = ("pictures", "video", "music", "sound", "voice", "3d", "parts", "search", "opencode", "claude", "ffmpeg", "materials", "split", "songreader")
STEPS = ("pc", "models", "tools", "look")


def path():
    p = os.environ.get("KRYOSUITE_CONFIG")
    return p if p and os.path.basename(p) != "setup-window.json" else os.path.join(ROOT, "kryosuite.json")          # that one is only for the window (own_window.py)


WAIT = 3            # seconds to wait for a file that another program (a virus scanner, a backup) holds right now


class Busy(OSError):
    """Another program holds the file. It is never taken for an empty or missing one, and nothing is written."""
    def __init__(self, p):
        super().__init__("Another program is using KryoSuite's file %s right now. Nothing was changed. Please try again in a moment." % os.path.basename(p))


def patient(do, p, wait=None):
    end = time.time() + (WAIT if wait is None else wait)
    while True:
        try:
            return do()
        except PermissionError as e:
            if time.time() >= end:
                raise Busy(p) from e
            time.sleep(0.05)


def read(p, wait=None):
    """The text of a settings file. FileNotFoundError = there is none; Busy = there is one, but it can't be read now."""
    def do():
        with open(p, encoding="utf-8-sig") as f:
            return f.read()
    return patient(do, p, wait)


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)

    def do():
        with open(p + ".new", "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
    patient(do, p)
    try:
        patient(lambda: os.replace(p + ".new", p), p)
    except Busy:
        try:
            os.remove(p + ".new")
        except OSError:
            pass
        raise


def free_port(first, tries=50):
    """The first free port from here on. Listens for a moment on 127.0.0.1 only."""
    for p in range(first, first + tries):
        with socket.socket() as s:
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                pass
    raise OSError("no free port")


def fresh():
    data = os.path.join(ROOT, "data")
    return {"version": 1, "home": os.path.join(ROOT, "app", "home"), "data": data, "logs": os.path.join(data, "logs"), "output": os.path.join(data, "output"), "creations": None, "engine_exe": None, "model_dirs": [], "models_ini": os.path.join(data, "models.ini"),
            "tools": {t: None for t in TOOLS}, "ports": {"app": 8200, "engine": 8080, "local": 3200}, "setup": {"done": False, "steps": []}}


def load():
    """The settings. A damaged file is kept beside it under another name, and setup starts again."""
    base = fresh()
    try:
        d = json.loads(read(path()))
        if not isinstance(d, dict):
            raise ValueError
    except FileNotFoundError:
        return base
    except ValueError:
        k, kept = 0, path() + ".damaged-" + time.strftime("%Y%m%d-%H%M%S")
        while os.path.exists(kept + ("-%d" % k if k else "")):
            k += 1
        patient(lambda: os.rename(path(), kept + ("-%d" % k if k else "")), path())
        return base
    for k, v in base.items():
        if isinstance(v, dict):
            d[k] = {**v, **(d.get(k) if isinstance(d.get(k), dict) else {})}
        else:
            d.setdefault(k, v)
    if not os.path.isdir(str(d["home"])) and os.path.isdir(base["home"]):        # the whole folder was moved: the places inside it move along
        old = os.path.dirname(os.path.dirname(d["home"]))
        move = lambda v: ROOT + v[len(old):] if isinstance(v, str) and v.lower().startswith(old.lower() + os.sep) else v
        d = {k: move(v) for k, v in d.items()}
        d["model_dirs"] = [move(v) for v in d["model_dirs"]]
        d["tools"] = {k: move(v) for k, v in d["tools"].items()}
        settle(d, old)
    return d


def settle(d, old):
    """The app reads the files themselves: without this it would look in the old place, and all chats would seem gone. The list of models first: if that can't be written now, all of it is done at the next start."""
    try:
        try:
            t = read(d["models_ini"])
            new = re.sub(r"(?im)^([ \t]*[\w-]+[ \t]*=[ \t]*)" + re.escape(old) + r"(?=[\\/])", lambda m: m[1] + ROOT, t)
            if new != t:
                write(d["models_ini"], new)
        except FileNotFoundError:
            pass
        write(path(), json.dumps(d, indent=1, ensure_ascii=False))
    except OSError:
        pass


def save(d):
    try:        # KryoSuite may have moved its ports while this page was open: after the first setup, those in the file count
        now = json.loads(read(path()))
        if now["setup"]["done"] and isinstance(now["ports"], dict):
            d["ports"] = {**d["ports"], **now["ports"]}; d.update({k: now[k] for k in ("creations", "creations_from", "creations_asked", "creations_paused") if now.get(k) is not None})
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        pass
    write(path(), json.dumps(d, indent=1, ensure_ascii=False))


def ports(d, mine=None):
    """Another program sits on one of our ports: take the next free one. Only before the first start. mine = the app's port, which the setup itself holds for it."""
    taken = {mine} if mine else set()
    for k in ("engine", "local") if mine else ("app", "engine", "local"):
        p = free_port(d["ports"][k])
        while p in taken:
            p = free_port(p + 1)
        taken.add(p)
        d["ports"][k] = p


# ---------------- models.ini ----------------
def ini(p, wait=None):
    """{section: {key: value}}"""
    out, now = {}, None
    try:
        t = read(p, wait)
    except FileNotFoundError:
        return out
    for line in t.split("\n"):
        line = line.strip()
        m = re.fullmatch(r"\[(.+)\]", line)
        if m:
            now = out.setdefault(m.group(1), {})
        elif now is not None and "=" in line and line[:1] not in "#;":
            k, v = line.split("=", 1)
            now[k.strip()] = v.strip()
    return out


def section(name, lines):
    return "[%s]\n" % name + "".join("%s = %s\n" % kv for kv in lines.items())


def _cut(text, name):
    return re.sub(r"(?ms)^\[%s\][^\n]*\n.*?(?=^\[|\Z)" % re.escape(name), "", text)


def put_model(p, name, lines):
    """Adds or replaces one model; everything else in the file stays as it is. lines None = take it out."""
    try:
        t = read(p)
    except FileNotFoundError:
        t = "# The models KryoSuite can use, and how the engine loads them. Written by the setup, worked out for this PC. You can change it by hand.\n\n"
    t = _cut(t, name).rstrip("\n") + "\n\n"
    write(p, t + (section(name, lines) if lines else ""))
    note = p + ".written.json"          # 0.2.26: what the setup wrote. Anything else in the list is the person's own, and self-tuning only offers to change it
    try:
        d = json.loads(read(note))
        d = d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        d = {}
    d.pop(name, None)
    if lines:
        d[name] = dict(lines)
    try:
        write(note, json.dumps(d, indent=1))
    except OSError:
        pass


def model_id(name, taken=()):
    x = base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:48].strip("-") or "model"
    n = 2
    while x in taken:
        x, n = "%s-%d" % (base, n), n + 1
    return x
