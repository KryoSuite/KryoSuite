# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""selfback.py - KryoSuite itself copies everything a Self-improve job can change, BEFORE each of its turns. The page always promised it, but it was only an order to the model, and a small model may skip it.
The copy is made in a folder ending in .part, every file is read back and compared, and only then does it get its name: what stands in the list is whole. No good copy = the job doesn't start.
It lies beside the other versions (backups/app-versions), so Versions shows it with the same "Go back to this". Program files all go back; settings only when the job changed them, so what the person set later stays.
What a job added is put aside into the backups, never deleted. Chats, pictures, models and keys aren't copied."""
import sizes  # one way of counting GB
import datetime, hashlib, json, os, re, shutil, threading, time
import places

K = None
LOCK = threading.RLock()
MARK, KEEP = "-improve", 30
KINDS = (".py", ".js", ".css", ".html", ".json", ".ini", ".ps1", ".bat", ".cmd", ".vbs", ".md", ".txt", ".xml", ".xaml", ".cs", ".toml", ".yaml", ".yml", ".cfg", ".manifest")
BIG, DEEP = 5 << 20, 5
SKIP = {"__pycache__", "node_modules", "site-packages", "python_embeded", "python", "runtime", "venv", ".venv", "env", ".git", "models", "model", "cache", "logs", "log", "output", "outputs", "out", "input", "temp", "tmp", "downloads", "private", "data", "chats", "backups", "window", "bench", "memory", "private-notes-helper"}
KEYS = re.compile(r"(?i)(?:^|[._-])(?:tokens?|secrets?|passwords?|credentials?|api[._-]?keys?|private[._-]?key|cookies?)(?:[._-]|$)|^\.env|\.(?:pem|key|pfx)$")


class NoCopy(Exception):
    pass


def _roots():
    """[(name in the copy, folder, what it is)]. The first one is what Versions always kept, in the same places. Folders inside one another are taken once."""
    app = os.path.normpath(K.APP_DIR); out = [("", app, "program")]; up = os.path.dirname(app)
    for n in ("setup", "extras"):
        if os.path.isfile(os.path.join(up, "setup", "wizard.py")) and os.path.isdir(os.path.join(up, n)):
            out.append(("_more/" + n, os.path.join(up, n), "program"))
    stack = os.path.normpath(places.at("stack"))
    if os.path.isdir(stack) and stack.lower() != app.lower():
        out.append(("_more/stack", stack, "program"))
    eng = os.path.normpath(places.at("stack", "health"))          # most PCs: the engine's own scripts lie beside the program
    if os.path.isdir(eng) and not any((eng + os.sep).lower().startswith((d + os.sep).lower()) for _, d, _ in out):
        out.append(("_more/engine", eng, "program"))
    out.append(("_more/config", os.path.normpath(K.CFG), "settings"))
    return out


def _single():
    """Single files that lie among chats or models on other PCs: the model list and KryoSuite's own places. {name: path}"""
    return {"_one/models.ini": os.path.normpath(places.at("stack", "models.ini")), "_one/kryosuite.json": os.path.normpath(os.environ.get("KRYOSUITE_CONFIG") or places.at("kryosuite.json"))}


def touched(chat, name):
    """Do this job's steps name this file? Settings also change when the person presses something meanwhile: that isn't the job's."""
    n, base = name.lower(), os.path.basename(name).lower()
    words = "\n".join(str((c.get("function") or {}).get("arguments")) for m in chat.get("messages", []) for c in m.get("tool_calls") or []).lower()
    return base in words or base == "settings.json" and "/api/settings" in words or base == "models.ini" and "/api/models-ini" in words


def _closed():
    return [os.path.normpath(str(p)).lower() for p in list(places.get("private", []) or []) + list(K.settings().get("blocked_paths") or []) if p and re.match(r"[A-Za-z]:\\.", str(p).replace("/", "\\"))]


def _files(roots=None):
    """{name in the copy: (full path, kind)}"""
    out, seen, closed = {}, set(), _closed()
    for name, top, kind in roots or _roots():
        if not os.path.isdir(top):
            continue
        for at, dirs, files in os.walk(top):
            low = at.lower(); deep = os.path.relpath(at, top).count(os.sep) + 1 if at != top else 0
            dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP and deep < DEEP and os.path.join(at, d).lower() not in closed and not _link(os.path.join(at, d)))
            if low in seen or low in closed:
                dirs[:] = []; continue
            seen.add(low)
            for f in files:
                p = os.path.join(at, f)
                if not f.lower().endswith(KINDS) or KEYS.search(f) or p.lower() in closed or _link(p):
                    continue
                try:
                    if os.path.getsize(p) > BIG:
                        continue
                except OSError:
                    continue
                k = "settings" if kind == "settings" or f.lower().endswith(".ini") or f.lower() == "owner.json" or name.startswith("_more/stack") and f.lower().endswith((".json", ".txt", ".md")) else "program"      # what programs write while they run isn't a program file
                out[(name + "/" if name else "") + os.path.relpath(p, top).replace("\\", "/")] = (p, k)
    have = {os.path.normcase(p) for p, _ in out.values()}
    for n, p in {} if roots else _single().items():
        if os.path.isfile(p) and os.path.normcase(p) not in have:
            out[n] = (p, "settings")
    return out


def _link(p):
    try:
        return os.path.islink(p) or bool(getattr(os.lstat(p), "st_file_attributes", 0) & 0x400)
    except OSError:
        return True


def _try(do):
    """Windows or a virus scanner holds a new file for a moment: that is waited for, up to about 5 seconds."""
    for n in range(20):
        try:
            return do()
        except PermissionError:
            if n == 19:
                raise
            time.sleep(0.03 * (n + 1))


def _sum(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _sheet(vid):
    return K.jload(os.path.join(K.VERSIONS, os.path.basename(vid), "version.json"), {})


def _same(p, rec):
    """Is the file still what the copy holds? Size and time first: reading everything at each look would be slow."""
    try:
        st = os.stat(p)
        return st.st_size == rec["size"] and (st.st_mtime_ns == rec["time"] or _sum(p) == rec["sum"])
    except OSError:
        return False


def _newest():
    return next((d for d in _all() if _sheet(d).get("improve")), None)


def _all():
    number = lambda d: (d.split(MARK)[0], int((re.findall(r"-(\d+)$", d.split(MARK, 1)[1]) or ["1"])[0]))          # 10 comes after 9
    return sorted((d for d in os.listdir(K.VERSIONS) if MARK in d and not d.endswith(".part")), key=number, reverse=True) if os.path.isdir(K.VERSIONS) else []


def unchanged(vid, now=None):
    """Is everything as it was when this copy was made?"""
    have, now = _sheet(vid).get("sums") or {}, now or _files()
    return bool(have) and set(have) == set(now) and all(_same(now[n][0], r) for n, r in have.items())


def current(vid, now=None):
    """For the list: are the program files as they were then?"""
    have, now = {n: r for n, r in (_sheet(vid).get("sums") or {}).items() if r["kind"] == "program"}, {n: p for n, (p, k) in (now or _files()).items() if k == "program"}
    return bool(have) and set(have) == set(now) and all(_same(now[n], r) for n, r in have.items())


def whole(vid):
    """Every file of the copy is there and has the content that was noted. -> [] or the names that aren't right"""
    at = os.path.join(K.VERSIONS, os.path.basename(vid)); bad = []
    for n, r in (_sheet(vid).get("sums") or {"version.json": {"sum": "-"}}).items():
        try:
            if _sum(os.path.join(at, n)) != r["sum"]:
                bad.append(n)
        except OSError:
            bad.append(n)
    return bad


def make(note="before a Self-improve job"):
    """-> the copy's name. NoCopy with a plain sentence when it isn't whole: then nothing may start."""
    with LOCK:
        part = None
        try:
            now = _files(); last = _newest()
            if last and not os.path.isfile(os.path.join(K.VERSIONS, last, "changed.json")):
                after(last)                      # that job was cut off (power, crash): what it changed is noted now
            if last and unchanged(last, now) and not whole(last):
                note_ = os.path.join(K.VERSIONS, last, "changed.json")      # a new job begins: the old note would hide what this one changes
                if os.path.isfile(note_):
                    os.remove(note_)
                return last                      # nothing changed since: the same copy serves
            os.makedirs(K.VERSIONS, exist_ok=True)
            for d in os.listdir(K.VERSIONS):     # halves that a power cut left
                if d.endswith(MARK + ".part"):
                    shutil.rmtree(os.path.join(K.VERSIONS, d), ignore_errors=True)
            need = sum(os.path.getsize(p) for p, _ in now.values())
            if shutil.disk_usage(K.VERSIONS).free < need + (50 << 20):
                raise OSError(28, "full")
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S"); vid, n = stamp + MARK, 1
            while os.path.exists(os.path.join(K.VERSIONS, vid)):      # never over an old one
                n += 1; vid = "%s%s-%d" % (stamp, MARK, n)
            part, sums = os.path.join(K.VERSIONS, stamp + MARK + ".part"), {}
            for name, (p, kind) in now.items():
                to = os.path.join(part, name); os.makedirs(os.path.dirname(to), exist_ok=True); st = os.stat(p); _try(lambda: shutil.copy2(p, to)); s = _sum(p)
                if _sum(to) != s:
                    raise NoCopy("The copy of KryoSuite's own files wasn't right, so the job didn't start. Nothing was changed. Try again.")
                sums[name] = {"sum": s, "size": st.st_size, "time": st.st_mtime_ns, "kind": kind}
            with open(os.path.join(part, "version.json"), "w", encoding="utf-8") as f:
                json.dump({"hash": K._app_hash(), "time": time.time(), "note": note, "files": len(sums), "improve": True, "sums": sums}, f); f.flush(); os.fsync(f.fileno())
            _try(lambda: os.rename(part, os.path.join(K.VERSIONS, vid))); part = None
            if whole(vid):
                raise NoCopy("The copy of KryoSuite's own files couldn't be read back, so the job didn't start. Nothing was changed. Try again.")
            for old in _all()[KEEP:]:
                shutil.rmtree(os.path.join(K.VERSIONS, old), ignore_errors=True)
            K.log("self-improve: copy %s, %d files, %s" % (vid, len(sums), sizes.said(need))); return vid
        except OSError as e:
            K.log("self-improve: no copy: %s %s" % (type(e).__name__, e.errno)); full = e.errno == 28 or getattr(e, "winerror", 0) in (39, 112)
            raise NoCopy("There isn't enough room for a copy of KryoSuite's own files, so the job didn't start. Nothing was changed. Make some room, then try again." if full else
                         "KryoSuite couldn't copy its own files first, so the job didn't start. Nothing was changed. Try again.") from e
        finally:
            if part:
                shutil.rmtree(part, ignore_errors=True)


def needs(chat):
    return (chat or {}).get("project") == "Self-improve"


def after(vid, chat=None):
    """What the job changed, noted beside the copy. Only then can settings the person changes later be told from the job's. Missing after a power cut: everything that differs counts as the job's."""
    with LOCK:
        try:
            at = os.path.join(K.VERSIONS, vid, "changed.json"); now, have = _files(), _sheet(vid).get("sums") or {}; was = K.jload(at, {})
            for n, r in have.items():
                if n not in now:
                    was[n] = None
                elif not _same(now[n][0], r) and (r["kind"] == "program" or not chat or touched(chat, n)):
                    was[n] = _sum(now[n][0])
            for n in set(now) - set(have):
                was[n] = _sum(now[n][0])
            K.jsave(at, was); return len(was)
        except OSError as e:
            K.log("self-improve: what changed couldn't be noted: " + type(e).__name__); return None


def restore(vid):
    """One click in Versions. First a copy of how it is now, so going back can be undone as well."""
    vid = os.path.basename(vid); at = os.path.join(K.VERSIONS, vid); have = _sheet(vid).get("sums") or {}
    bad = whole(vid)
    if bad:
        return {"ok": False, "error": "This copy isn't whole any more, so nothing was changed. Nothing is lost. Choose another version."}
    with LOCK:
        try:
            undo = make("before going back to " + vid)
        except NoCopy as e:
            return {"ok": False, "error": str(e).replace("so the job didn't start", "so KryoSuite didn't go back")}
        roots, one = {n: d for n, d, _ in _roots()}, _single(); now = _files(); changed = K.jload(os.path.join(at, "changed.json"), None); n = 0
        place = lambda name: one[name] if name in one else next(os.path.join(roots[r], name[len(r) + 1:] if r else name) for r in sorted(roots, key=len, reverse=True) if not r or name.startswith(r + "/"))
        try:
            for name, r in have.items():
                to = place(name)
                if r["kind"] == "settings" and changed is not None and (name not in changed or changed[name] != (_sum(to) if os.path.isfile(to) else None)):
                    continue                     # not the job's, or the person changed it since
                if _same(to, r):
                    continue
                os.makedirs(os.path.dirname(to), exist_ok=True); _try(lambda: shutil.copy2(os.path.join(at, name), to + ".new")); _try(lambda: os.replace(to + ".new", to)); n += 1
            for name in set(now) - set(have):    # came with the job: out of the way, not gone
                if now[name][1] == "settings" or changed is not None and name not in changed:
                    continue
                to = os.path.join(places.at("backups", "self-improve-added"), undo, name); os.makedirs(os.path.dirname(to), exist_ok=True); _try(lambda: shutil.move(now[name][0], to)); n += 1
        except OSError as e:
            K.log("self-improve: going back stopped: " + type(e).__name__)
            return {"ok": False, "error": "Not every file could be put back. Close other programs that use KryoSuite's files, then click it again. The copy is still whole."}
    after(undo); K.log("self-improve: back to %s, %d files" % (vid, n)); return {"ok": True, "files": n}


SMALL = 8        # GB of the model file


def hint(model):
    """One plain sentence when the model is a small one; "" = strong enough or not known. Never a block."""
    try:
        gb = (K.model_sizes().get(model) or {}).get("gb") or 0
    except Exception:
        gb = 0
    return "The model you use now is a small one (%s). It may take long and miss the cause. You can start anyway." % sizes.said(gb * sizes.GB) if 0 < gb < SMALL else ""
