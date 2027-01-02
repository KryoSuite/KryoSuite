# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""before.py (0.2.20): a safety copy of the files that OpenCode, Claude Code or a script inside a chat change. Nobody can know beforehand which files those will be, so:
- Before the first such step of an answer the files in the chat's folder are listed with size and time (milliseconds). Copying runs beside the answer, with a head start of 2 seconds at most.
- A copy only counts when size and time are still those of the list before AND after reading. A file that something was faster with is never kept as "the original".
- When the answer ends, the folder is compared with the list. Only when files that were there before are different or gone, one line stands under the answer, with "Put it back".
- Putting back first keeps what is there now, so it can be undone. What has no copy is said.
- Never silently over something the person did: a file that isn't as the answer, or the list on the screen, left it stays until the person says so for this very file.
- Hidden and protected files come back hidden and protected. A file with a second name (hard link) is written into, so both names stay one file.
- Room: ONE a file, FILES and ALL a folder, ROOM and DAYS in all, the oldest go first. What was moved aside by putting back stays its DAYS whatever its size; a version over ONE is only moved aside while FREE stays free.
Everything lies in data\\before on this PC: files\\ holds each content once, <chat>\\ one list per answer, seen\\ what of a folder is known already. Nothing in here may ever stop or spoil an answer: every way in catches its own faults."""
import ctypes, hashlib, heapq, json, os, re, shutil, stat, threading, time, uuid

K = None
ONE, FILES, ALL = 10 * 2 ** 20, 2000, 200 * 2 ** 20          # one file, how many of a folder, how much of a folder
ROOM, DAYS, FREE = 4 * 2 ** 30, 14, 2 * 2 ** 30                  # all copies together, how long, what stays free on the disk
PIECE = 2 ** 30                                              # finished pictures, sounds, videos and 3D models bigger than ONE: how much of a folder
AHEAD, LOOK, MOST = 2.0, 1.2, 100_000                        # seconds before the answer starts, seconds of them for the list, files in the list
SKIP = {".git", ".hg", ".svn", "node_modules", "bower_components", "venv", ".venv", "__pycache__", ".cache", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".gradle", ".next", ".nuxt", ".parcel-cache", ".turbo", "$recycle.bin", "system volume information"}
BUILT = {"dist", "build", "out", "target", "bin", "obj", "coverage", "vendor"}          # build output, but only beside a file that says a program is built here
MAKES = re.compile(r"(?i)^(?:package\.json|cargo\.toml|pom\.xml|build\.gradle(?:\.kts)?|cmakelists\.txt|makefile|pyproject\.toml|setup\.py|go\.mod|composer\.json|.+\.(?:csproj|vbproj|vcxproj|sln))$")
LEFTOVER = re.compile(r"(?i)\.(?:pdb|ilk|tlog|idb|pch|iobj|ipdb|ipch|sdf|lastbuildstate|recipe|pyc|pyo|gcno|gcda|ninja_deps|ninja_log)$|^\.ninja_(?:deps|log)$|^CMakeCache\.txt$")          # what a build writes for itself. Nobody misses it, the next build makes it anew
MAYBE = re.compile(r"(?i)\.(?:obj|o|exp|lib|a)$")          # leftovers only when they are machine code: a 3D model is called .obj, too
BUILDS = {"cmakecache.txt", ".ninja_log", ".ninja_deps", "build.ninja"}          # a folder that holds one of these is a build folder, whatever its name
SOURCE = re.compile(r"(?i)^cmakelists\.txt$|\.(?:c|cc|cpp|cxx|h|hh|hpp|hxx|inl|cs|rs|go|java|kt|py|js|mjs|ts|tsx|jsx|lua|glsl|hlsl|vert|frag|swift|m|mm|zig|html|css|md)$")
LEAVE = re.compile(r"(?i)\.bak-\d{8}-\d{6}(?:-\d+)?$|^~\$|^~kryo-[0-9a-f]{12}\.tmp$")
LINK, CLOUD, SHY = 0x400, 0x441000, 7                          # SHY: protected 1, hidden 2, system 4
LIVE, MX, BL, SEEN = {}, threading.RLock(), threading.Lock(), threading.Lock()          # LIVE: chat -> what is being kept for the answer that runs
_tidied = [0.0]


def start(k):
    global K
    K = k
    t = threading.Timer(90, tidy); t.daemon = True; t.start()


# ---------------------------------------------------------------- places
_safe = lambda x: re.sub(r"[^A-Za-z0-9_-]", "", str(x))[:80] or "_"
_top = lambda *a: os.path.join(K.DATA, "before", *a)
_blob = lambda sha: _top("files", sha[:2], sha)
_file = lambda r: _top(_safe(r["chat"]), r["id"] + ".json")


def _is(p):
    """[size, time] of an ordinary file, None = not there (or not a file any more)"""
    try:
        s = os.lstat(p)
        return [s.st_size, s.st_mtime_ns] if stat.S_ISREG(s.st_mode) and not s.st_file_attributes & LINK else None
    except (OSError, ValueError):
        return None


def _load(cid, id_):
    try:
        with open(_top(_safe(cid), _safe(id_) + ".json"), encoding="utf-8") as f:
            r = json.load(f)
        r["files"], r["root"], r["attr"], r["state"], r["kept"], r["changed"], r["back"]
        return r
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _json(p, d):
    """Really on the disk before it takes the old one's place. Small: a list can have many thousand names."""
    tmp, text = "%s.%s.tmp" % (p, uuid.uuid4().hex[:8]), json.dumps(d, separators=(",", ":"))
    try:
        for n in range(3):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            try:
                with open(tmp, "w", encoding="utf-8", errors="surrogatepass") as f:
                    f.write(text); f.flush(); os.fsync(f.fileno())
                break
            except FileNotFoundError:            # the tidying took the empty folder at this very moment
                if n == 2:
                    raise
        for n in range(20):
            try:
                return os.replace(tmp, p)
            except PermissionError:              # a virus scanner looks at it for a moment
                if n == 19:
                    raise
                time.sleep(.05)
    finally:
        _drop(tmp)


def _save(r):
    _json(_file(r), {k: v for k, v in r.items() if not k.startswith("_")})


def _drop(p):
    """Something of our own in data\\before"""
    try:
        os.remove(p)
    except OSError:
        pass


# ---------------------------------------------------------------- the contents, each once
def _have(sha, size):
    """Is it there and whole by its size? Then it counts as used now, so the tidying leaves it."""
    p = _blob(sha)
    with BL:
        try:
            if os.path.getsize(p) == size:
                os.utime(p)
                return True
        except OSError:
            pass
    return False


def _store(data, sure=False):
    sha = hashlib.sha256(data).hexdigest(); p = _blob(sha)
    if not _have(sha, len(data)):
        os.makedirs(os.path.dirname(p), exist_ok=True); tmp = p + "." + uuid.uuid4().hex[:8]
        try:
            with open(tmp, "wb") as f:
                f.write(data)
                if sure:
                    f.flush(); os.fsync(f.fileno())
            with BL:
                os.replace(tmp, p)
        except BaseException:
            _drop(tmp); raise
    return sha


def _store_big(path, was):
    """The present version of a file, whatever its size, really on the disk. It must stay the same while it is read."""
    if was[0] > ONE and shutil.disk_usage(K.DATA).free - was[0] < FREE:
        raise Not("it is so big that there isn't enough room to keep it as it is now")
    os.makedirs(_top("files"), exist_ok=True); tmp, h = _top("files", "new-" + uuid.uuid4().hex), hashlib.sha256()
    try:
        with open(path, "rb") as f, open(tmp, "wb") as o:
            while True:
                b = f.read(2 ** 20)
                if not b:
                    break
                h.update(b); o.write(b)
            o.flush(); os.fsync(o.fileno())
        if _is(path) != was:
            raise Not("it is being changed right now")
        p = _blob(h.hexdigest()); os.makedirs(os.path.dirname(p), exist_ok=True)
        with BL:
            os.replace(tmp, p)
        return h.hexdigest()
    except BaseException:
        _drop(tmp); raise


def _sum(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(2 ** 20)
            if not b:
                return h.hexdigest()
            h.update(b)


# ---------------------------------------------------------------- the list
def _own():
    """KryoSuite itself, its settings, chats and keys"""
    return [os.path.normcase(os.path.realpath(p)) for p in (os.path.dirname(os.path.abspath(K.__file__)), K.DATA, K.CFG, os.path.dirname(K.EXEC_TOKEN_FILE)) if p]


def _ours(real):
    """Does this folder belong to KryoSuite itself? The usual chat folder and what the person added may lie inside its folder, too: those don't."""
    low = lambda p: os.path.normcase(os.path.realpath(p)); own = _own(); code = own.pop(0)
    if any(_in(real, o) for o in own):
        return True
    return _in(real, code) and not any(_in(real, d) for d in (low(K.settings()["workspace"]), low(os.path.join(K.HOME, "workspace")), low(os.path.join(K.HOME, "uploads"))) if d != code)


_in = lambda p, d: (p + os.sep).startswith(d.rstrip(os.sep) + os.sep)


def _walk(root, secs, attr=None):
    """({name below root: [size, time]}, names that are only in the cloud, True = there is more than was looked at). The upper folders first. Links aren't followed, blocked folders and KryoSuite's own aren't entered."""
    out, cloud, todo, end = {}, set(), [root], time.time() + secs
    no, own = K.settings()["blocked_paths"], _own(); real = os.path.normcase(os.path.realpath(root))
    for d in todo:
        if len(out) >= MOST or time.time() > end:
            return out, cloud, True
        try:
            es = []
            with os.scandir(d) as it:
                for e in it:
                    es.append(e)
                    if len(es) % 500 == 0 and time.time() > end:
                        break
        except OSError:
            continue
        if d != root and any(e.name.lower() in BUILDS or e.name.lower().endswith(".tlog") for e in es) and not any(SOURCE.search(e.name) for e in es):
            continue                             # a build folder. Not when somebody builds in the middle of the sources
        makes, fine = any(MAKES.match(e.name) for e in es), set()
        for n, e in enumerate(es):
            if n % 500 == 0:                     # one folder can hold a hundred thousand files
                if n and (time.time() > end or len(out) >= MOST):
                    return out, cloud, True
                fine = set(K.nogo.outside([x.path for x in es[n:n + 500]], no)) if no else None
            if no and e.path not in fine:
                continue
            try:
                s = e.stat(follow_symlinks=False); low = e.name.lower()
                if s.st_file_attributes & LINK and not s.st_file_attributes & CLOUD or LEAVE.search(e.name) or LEFTOVER.search(e.name):
                    continue
                if stat.S_ISDIR(s.st_mode):
                    if low in SKIP or low in BUILT and makes or os.path.normcase(os.path.join(real, os.path.relpath(e.path, root))) in own or os.path.lexists(os.path.join(e.path, "pyvenv.cfg")):
                        continue
                    todo.append(e.path)
                elif stat.S_ISREG(s.st_mode):
                    rel = os.path.relpath(e.path, root); out[rel] = [s.st_size, s.st_mtime_ns]
                    if attr is not None and s.st_file_attributes & SHY:
                        attr[rel] = s.st_file_attributes & SHY
                    if s.st_file_attributes & CLOUD:
                        cloud.add(rel)
            except (OSError, ValueError):
                continue
    return out, cloud, False


def _choose(files, cloud, words):
    """Which ones get a copy: named in the message first, then the ones changed last."""
    words = words.lower(); named = lambda n: len(n) > 3 and n.lower() in words
    big = heapq.nsmallest(50, ((not named(os.path.basename(p)), -s[1], p) for p, s in files.items() if s[0] > ONE and p not in cloud and _piece(p)))      # finished pieces over ONE, too
    fit = ((not named(os.path.basename(p)), -s[1], p) for p, s in files.items() if s[0] <= ONE and p not in cloud)
    out, room = [], PIECE
    for x in big:
        if files[x[2]][0] <= room:
            out.append(x[2]); room -= files[x[2]][0]
    first, out, room = out, [], ALL
    for x in heapq.nsmallest(FILES * 2, fit):
        size = files[x[2]][0]
        if size <= room and len(out) < FILES:
            out.append(x[2]); room -= size
    return out[:20] + first + out[20:]


# ---------------------------------------------------------------- an answer begins, runs and ends
def _asked(m):
    """The sign of a question. Nothing may alter an old question's text or time in the saved chat: _left would take its answer for one that was cut away."""
    return hashlib.sha256(("%s %s" % (m.get("time"), json.dumps(m.get("content"), sort_keys=True))).encode()).hexdigest()[:16]


def _wish(chat):
    return next((m for m in reversed(chat.get("messages") or []) if m.get("role") == "user" and not m.get("auto") and not m.get("mid")), {})


def _open(cid):
    """What an answer that was cut off had begun."""
    d = _top(_safe(cid))
    try:
        ns = [n for n in os.listdir(d) if n.endswith(".json")]
    except OSError:
        return None
    for n in sorted(ns, key=lambda n: _age(os.path.join(d, n))):
        r = _load(cid, n[:-5])
        if r and r["state"] == "open":
            try:
                with open(_file(r)[:-5] + ".kept", encoding="utf-8") as f:
                    for line in f:
                        try:
                            rel, sha = json.loads(line); r["kept"][rel] = sha
                        except (ValueError, TypeError):
                            continue          # cut off by the crash
            except OSError:
                pass
            return r
    return None


def turn(chat, carry, resend=False):
    """A new answer. One that only goes on after a restart keeps the list from its beginning; one that was never ended is ended now."""
    try:
        if chat.get("test"):
            return
        cid = chat["id"]; old = LIVE.pop(cid, None) or _open(cid)
        if old and carry:
            LIVE[cid] = old
        elif old:
            old["_go"] = False; _end(chat, old, True, not resend)          # Retry: its new answer takes this over at its end
    except Exception as e:
        K.log("before, a new answer: %s" % type(e).__name__)


def begin(chat, root):
    """Before the first step that can change files. At most AHEAD seconds; then the step starts and copying goes on beside it."""
    try:
        t0 = time.time(); cid = (chat or {}).get("id")
        if not cid or chat.get("test") or chat.get("kind") == "plan":
            return
        with MX:
            r = LIVE.get(cid)
        if r and (r.get("_go") or r.get("none") or not os.path.normcase(r["root"]) == os.path.normcase(os.path.abspath(root))):
            return
        job = {"chat": chat, "root": root, "at": t0, "r": r, "late": False, "no": False, "ready": threading.Event()}
        t = threading.Thread(target=_work, args=(job,), daemon=True); t.start()
        while t.is_alive() and time.time() - t0 < AHEAD and cid not in K.state["stops"]:
            t.join(.05)
        with MX:
            if not job["ready"].is_set():
                job["late"] = True               # a sleeping or very slow disk: a list from after the start would be worth nothing
                if not r and not job["no"]:      # and a later step of this answer mustn't make one either, also not after a restart
                    LIVE[cid] = m = dict(_new(chat, root, t0), none=True)
                    threading.Thread(target=_mark, args=(m,), daemon=True).start()
    except Exception as e:
        K.log("before, the list: %s" % type(e).__name__)


def _new(chat, root, at):
    return {"id": "%d-%s" % (at, uuid.uuid4().hex[:6]), "chat": chat["id"], "root": root, "asked": _asked(_wish(chat)), "at": at, "used": 0, "state": "open", "part": False, "files": {}, "attr": {}, "cloud": [], "kept": {}, "changed": [], "back": {}, "tmp": []}


def _mark(r):
    try:
        with MX:
            if LIVE.get(r["chat"]) is r:
                _save(r)
    except OSError as e:
        K.log("before, no list: %s" % type(e).__name__)


def _work(job):
    """The list, then the copies, in a thread of its own: however slow the disk is, the answer waits AHEAD seconds at most."""
    try:
        chat, root, t0, r = job["chat"], job["root"], job["at"], job["r"]; cid = chat["id"]
        if not r:
            if not root or K.nogo.far(root) or not os.path.isdir(root) or K.shut_out(root) or _ours(os.path.normcase(os.path.realpath(os.path.abspath(root)))):
                job["no"] = True
                return
            root = os.path.abspath(root)
            attr = {}; files, cloud, part = _walk(root, LOOK, attr)
            r = dict(_new(chat, root, t0), part=part, files=files, attr=attr, cloud=sorted(cloud))
        with MX:
            if job["late"]:
                return                           # never written down, so nobody can take it for the state before the answer
            if not job["r"]:
                _save(r)
            r["_go"], r["_t"] = True, threading.current_thread(); LIVE[cid] = r; job["ready"].set()
        _copy(r, str(_wish(chat).get("content") or ""))
    except Exception as e:
        K.log("before, the list: %s" % type(e).__name__)


def _seen(root):
    return _top("seen", hashlib.sha256(os.path.normcase(root).encode("utf-8", "surrogatepass")).hexdigest()[:24] + ".json")


def _known(root):
    try:
        with open(_seen(root), encoding="utf-8") as f:
            d = json.load(f)["files"]
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _copy(r, words):
    """Beside the answer. It goes on after the end of a short one: next time these files are known already."""
    try:
        known, new, files = _known(r["root"]), {}, r["files"]; os.makedirs(os.path.dirname(_file(r)), exist_ok=True)
        with open(_file(r)[:-5] + ".kept", "a", encoding="utf-8") as log:
            log.write("\n")
            for n, rel in enumerate(_choose(files, set(r["cloud"]), words)):
                if K.state.get("quitting") or r.get("_gone") or n % 25 == 0 and shutil.disk_usage(K.DATA).free < FREE:
                    break
                was, p = files[rel], os.path.join(r["root"], rel)
                if rel in r["kept"]:
                    new[rel] = was + [r["kept"][rel]]; continue
                k = known.get(rel)
                if not (k and k[:2] == was and _is(p) == was and _have(k[2], was[0])):
                    try:
                        if _is(p) != was:
                            continue
                        if was[0] > ONE:
                            k = was + [_store_big(p, was)]
                        else:
                            with open(p, "rb") as f:
                                data = f.read(ONE + 1)
                            if _is(p) != was or len(data) != was[0]:
                                continue
                            k = was + [_store(data)]
                    except Not:
                        continue
                    except OSError as e:
                        if e.errno == 28 or getattr(e, "winerror", 0) in (39, 112):
                            break                # the disk is full: what is there counts
                        continue                 # held by another program
                new[rel] = k; shy = _attr(p)      # a folder's list can be behind for a file with a second name, the file itself isn't
                with MX:
                    if r["state"] == "open":
                        r["attr"][rel] = shy
                        r["kept"][rel] = k[2]; log.write(json.dumps([rel, k[2]]) + "\n"); log.flush()
        with SEEN:
            os.makedirs(_top("seen"), exist_ok=True); _json(_seen(r["root"]), {"root": r["root"], "at": time.time(), "files": new})
        with MX:
            if r["state"] != "open":
                _drop(_file(r)[:-5] + ".kept")
    except Exception as e:
        K.log("before, copying: %s" % type(e).__name__)


def _machine(p):
    """Is this .obj, .lib ... machine code from a build? Machine code has zero bytes at its beginning, a 3D model is text. Not readable = it counts as the person's."""
    try:
        with open(p, "rb") as f:
            return b"\0" in f.read(512)
    except (OSError, ValueError):
        return False


def _built(r, rel, there):
    """did a build write this file for itself? Lists from before this rule may hold such files, too."""
    if LEFTOVER.search(os.path.basename(rel)):
        return True
    if any(x.lower().endswith(".tlog") or x.lower() == "cmakefiles" for x in rel.split(os.sep)[:-1]):
        return True
    sha = r["kept"].get(rel)
    return bool(MAYBE.search(rel)) and _machine(os.path.join(r["root"], rel) if there else _blob(sha) if sha else "")


def outside(chat, path, root):
    """a file step is about to change a file that was there before and lies outside the chat's folder: it goes into the list with a copy, under its whole path."""
    try:
        if not chat or chat.get("test") or chat.get("kind") == "plan":
            return
        p = os.path.abspath(path); s = _is(p)
        if not root or not s or _in(os.path.normcase(p), os.path.normcase(os.path.abspath(root))):
            return
        with MX:
            r = LIVE.get(chat.get("id"))
        if not r:
            begin(chat, root)
            with MX:
                r = LIVE.get(chat.get("id"))
        if not r or r.get("none") or r["state"] != "open" or not s or LEFTOVER.search(p) or p in r["files"] or _in(os.path.normcase(p), os.path.normcase(r["root"])) or _ours(os.path.normcase(os.path.realpath(p))):
            return
        shy = _attr(p); sha = _store_big(p, s)
        with MX:
            r["files"][p], r["attr"][p], r["kept"][p] = s, shy, sha; r.setdefault("out", {})[p] = os.path.normcase(os.path.realpath(p)); _save(r)
    except (OSError, Not) as e:
        K.log("before, a file outside: %s" % type(e).__name__)


def _compare(r):
    """Which of the files from the list are different or gone."""
    root = r["root"]
    if not os.path.isdir(os.path.splitdrive(root)[0] + os.sep):
        return []                                # the drive isn't there: that says nothing about the files
    now, _, _ = _walk(root, 5); out, new = [], {}
    for rel, s in now.items():
        if rel not in r["files"]:
            new.setdefault((s[0], s[1]), []).append(rel)
    for rel, was in r["files"].items():
        p = os.path.join(root, rel); cur = now.get(rel) or _is(p)
        if cur == was or _built(r, rel, bool(cur)):
            continue
        if cur and cur[0] == was[0] and r["kept"].get(rel):
            try:
                if _sum(p) == r["kept"][rel]:
                    continue                     # only its time is new
            except OSError:
                pass
        to = new.get(tuple(was)) if not cur and was[0] else None
        out.append({"rel": rel, "what": "changed" if cur else "moved" if to else "deleted", "after": cur, **({"to": to[0]} if to else {})})
    return out


def _left(chat, r):
    """Records of answers that Retry (or a changed question) has cut away, the newest first: the way to the real originals."""
    asked = r["asked"] if r else _asked(_wish(chat)); there = {_asked(m) for m in chat.get("messages") or [] if m.get("role") == "user"}
    try:
        ns = [n[:-5] for n in os.listdir(_top(_safe(chat["id"]))) if n.endswith(".json")]
    except OSError:
        return []
    out = [o for o in (_load(chat["id"], n) for n in ns if not r or n != r["id"]) if o and o["state"] == "done" and (o["asked"] == asked or o["asked"] not in there)]
    return sorted(out, key=lambda o: -o["at"])


def _free(r, of, taken=()):
    """A name for a kept version that nobody uses: not in the list, not in an older one that is just being taken over, not on the disk."""
    top, ext = os.path.splitext(of); n = 1; new = "%s (your version)%s" % (top, ext)
    while new in r["files"] or new in taken or os.path.lexists(os.path.join(r["root"], new)):
        n += 1; new = "%s (your version %d)%s" % (top, n, ext)
    return new


def _spare(r, of, sha, was, taken=(), attr=0):
    """A version whose place is needed for another one stays: as one more file in the list, beside the other."""
    if sha and sha not in r["kept"].values() and _have(sha, was[0]):
        new = _free(r, of, taken); r["files"][new], r["kept"][new], r["attr"][new] = was, sha, attr; r["changed"].append({"rel": new, "what": "aside", "of": of, "after": None})


def _aside(r, rel, b, c, taken=()):
    """The same for what was moved aside by putting back. Not when nothing was there, or just what the answer had written."""
    if b and b["now"] and (b["is"] != c["after"] or c.get("late")):
        _spare(r, c.get("of") or rel, b["now"], b["is"], taken, b.get("attr", 0))


def _adopt(r, o, taken):
    """What an answer that was cut away had changed is still changed: the original is the one from before THAT answer."""
    mine = {c["rel"]: c for c in r["changed"]}; whole = r["state"] == "open"; more = dict(r, changed=[])          # the same files and copies, a list of its own
    for c in o["changed"]:
        rel, a = c["rel"], c["after"]; n, start = mine.get(rel), r["files"].get(rel); was = o["files"][rel]; p = os.path.join(r["root"], rel)
        if n and start != a:                     # changed by someone in between: that version is what the new answer found
            if start != was:
                _spare(more, c.get("of") or rel, o["kept"].get(rel), was, taken, o["attr"].get(rel, 0))
            _aside(more, rel, o["back"].get(rel), c, taken)
            continue
        after = n["after"] if n else _is(p) if whole and start == a else a          # not in n: the same content, but perhaps written once more
        kept, b = o["kept"].get(rel), o["back"].get(rel)
        try:
            if not b and kept and after and after[0] == was[0] and _sum(p) == kept:
                mine.pop(rel, None); continue    # the new answer has made it right again
        except OSError:
            pass
        mine[rel] = dict(c, after=after, what=c["what"] if c["what"] == "aside" else "changed" if after else "deleted" if c["what"] == "changed" else c["what"], late=bool(c.get("late") or n and n.get("late")))
        r["files"][rel], r["attr"][rel] = was, o["attr"].get(rel, 0); r["kept"].pop(rel, None)
        if kept and _have(kept, was[0]):
            r["kept"][rel] = kept
        if b and rel not in r["back"]:
            r["back"][rel] = b
            if b["now"]:
                _have(b["now"], b["is"][0])
        elif b:
            _aside(more, rel, b, c, taken)
    r["changed"] = list(mine.values()) + more["changed"]; r["used"] = max(r.get("used", 0), o.get("used", 0))


def _end(chat, r, own=False, say=True):
    """own: it was cut off and ends only now, so a change can just as well be the person's."""
    if r and r.get("none"):
        with MX:
            _drop(_file(r))
        r = None
    olds = _left(chat, r)
    if r:
        r["changed"] = [dict(c, late=True) if own else c for c in _compare(r)]
    elif olds:
        r = olds.pop(0); r["asked"] = _asked(_wish(chat))
    else:
        return ""
    id_ = r["id"]
    with MX:
        gone = [o for o in olds if os.path.normcase(o["root"]) == os.path.normcase(r["root"])]
        taken = {f for o in gone for f in o["files"]}
        for o in gone:
            _adopt(r, o, taken)
        got = r["changed"]; rels = {c["rel"] for c in got}
        r.update(state="done", files={k: r["files"][k] for k in rels}, kept={k: v for k, v in r["kept"].items() if k in rels}, attr={k: v for k, v in r["attr"].items() if v and k in rels}, cloud=[])
        if got:
            _save(r)
        else:
            _drop(_file(r))
        if not (r.get("_t") and r["_t"].is_alive()):
            _drop(_file(r)[:-5] + ".kept")
        for o in gone:                           # only now: the new record is on the disk
            _drop(_file(o))
    if got and say:
        for m in chat.get("messages") or []:
            if m.get("before") in {o["id"] for o in gone} | {id_}:
                del m["before"]
        ms = chat.get("messages") or []; i = next((i for i, m in enumerate(ms) if m.get("role") == "user" and _asked(m) == r["asked"]), None)
        if i is not None:
            n = next((n for n in range(i + 1, len(ms)) if ms[n].get("role") == "user" and not ms[n].get("auto") and not ms[n].get("mid")), len(ms))
            m = next((ms[k] for k in range(n - 1, i, -1) if ms[k].get("role") == "assistant"), None)
            if m is None:
                m = {"role": "assistant", "content": "This answer ended early.", "complete": True}; ms.insert(n, m)
            m["before"] = id_; K.save_chat(chat)
    if time.time() - _tidied[0] > 600:
        threading.Thread(target=tidy, daemon=True).start()
    return id_ if got else ""


def end(chat, emit):
    """The answer is over, also after Stop or a fault. Not when KryoSuite itself restarts: then it goes on."""
    try:
        cid = chat["id"]
        if K.state.get("quitting") or chat.get("_over"):
            return
        if chat.get("test"):
            return
        id_ = _end(chat, LIVE.pop(cid, None))
        if id_:
            emit("before", {"id": id_})
            K.whole.after(chat, _load(cid, id_))          # files that got much shorter are named
    except K.StoppedByUser:
        pass
    except Exception as e:
        K.log("before, the end: %s" % type(e).__name__)


# ---------------------------------------------------------------- finished pieces are never replaced
PIECES = {".glb", ".gltf", ".stl", ".obj", ".3mf", ".fbx", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mov", ".mkv", ".wav", ".mp3", ".flac", ".ogg", ".m4a"}
PAGES = {".html", ".htm", ".js", ".mjs", ".jsx", ".ts", ".tsx", ".css", ".json", ".svg"}
COPIES = re.compile(r"(?i)(?<![\w.-])(?:x?copy|robocopy|cp|mv|move|ren|copy-item|move-item|cpi|mi|curl|wget|iwr|invoke-webrequest)(?:\.exe)?(?![\w-])|shutil\.(?:copy|move)|copyfile|copyto\(|os\.(?:replace|rename)|writeallbytes|copyfilesync|renamesync")
SPOT = re.compile(r"(?i)\"([a-z]:[\\/][^\"<>|*?]+)|'([a-z]:[\\/][^'<>|*?]+)|(?<![\w])([a-z]:[\\/][^\s\"'<>|*?;,)]+)")
BIG, HURRY = 2 * 2 ** 30, 3.0          # what is kept for one command, and the seconds for pieces the command doesn't name


def _piece(p):
    return os.path.splitext(p)[1].lower() in PIECES


def guard(root, command):
    """Before a command that copies or moves: the finished pieces that are there now, each with a real copy. None = nothing to look after."""
    try:
        command = str(command or "")
        if not COPIES.search(command) or not root or K.nogo.far(root) or K.shut_out(root) or not os.path.isdir(root):
            return None
        t0, low, no = time.time(), command.lower(), K.settings()["blocked_paths"]; root = os.path.abspath(root); found = {}
        if not _ours(os.path.normcase(os.path.realpath(root))):
            for rel, s in _walk(root, LOOK)[0].items():
                if _piece(rel):
                    found[os.path.join(root, rel)] = s
        for m in SPOT.finditer(command):         # places outside the chat's folder that the command names
            p = os.path.abspath(next(x for x in m.groups() if x).rstrip("\\/ ") + (os.sep if m.group(0).rstrip().endswith(":") else ""))
            d = p if os.path.isdir(p) else os.path.dirname(p)
            if not os.path.isdir(d) or _in(os.path.normcase(d), os.path.normcase(root)) or K.nogo.far(d) or _ours(os.path.normcase(os.path.realpath(d))):
                continue
            with os.scandir(d) as it:
                got = [e.path for _, e in zip(range(5000), it) if _piece(e.name)]
            for q in K.nogo.outside(got, no) if no else got:
                s = _is(q)
                if s and os.path.basename(q).lower() in low:
                    found[q] = s
        kept, room = {}, BIG
        named = lambda p: os.path.basename(p).lower() in low
        for p in sorted(found, key=lambda p: (not named(p), -found[p][1])):
            s = found[p]
            if s[0] > room or not named(p) and time.time() - t0 > HURRY:
                continue
            try:
                kept[p] = s + [_store_big(p, s)]; room -= s[0]
            except (OSError, Not):
                continue
        return {"root": root, "kept": kept} if kept else None
    except Exception as e:
        K.log("before, finished pieces: %s" % type(e).__name__)
        return None


def _next(p):
    top, ext = os.path.splitext(p); m = re.fullmatch(r"(.+)-(\d{1,3})", top); base, n = (m.group(1), int(m.group(2))) if m and os.path.lexists(m.group(1) + ext) else (top, 1)
    while True:
        n += 1; new = "%s-%d%s" % (base, n, ext)
        if not os.path.lexists(new):
            return new


def _twin(p, sha, size):
    """The same piece is already here under a number: an answer that copies twice doesn't make two of it."""
    top, ext = os.path.splitext(os.path.basename(p)); d = os.path.dirname(p)
    for n in os.listdir(d):
        if re.fullmatch(re.escape(top) + r"-\d{1,3}" + re.escape(ext), n, re.I) and os.path.getsize(os.path.join(d, n)) == size and _sum(os.path.join(d, n)) == sha:
            return os.path.join(d, n)
    return None


def _point(root, old, new):
    """Pages that load the old piece load the new one from now on. Each page gets a safety copy like every other change."""
    from urllib.parse import quote, unquote
    a, b = os.path.basename(old), os.path.basename(new); done = []; pages = {}
    for top in {root, os.path.dirname(old)}:
        for rel, s in _walk(top, LOOK)[0].items():
            if os.path.splitext(rel)[1].lower() in PAGES and s[0] <= 2 * 2 ** 20:
                pages[os.path.normcase(os.path.join(top, rel))] = os.path.join(top, rel)
    homes = {os.path.dirname(p) for p in pages.values() if p.lower().endswith((".html", ".htm"))} | {root}
    same = lambda p: os.path.normcase(os.path.abspath(p)) == os.path.normcase(old)
    names = "|".join(re.escape(x) for x in sorted({a, quote(a)}, key=len, reverse=True))
    rx = re.compile(r"(?i)(?<=[\"'`(=])([^\"'`()<>\r\n]*?)(%s)(?=[\"'`)?#\s>])" % names)
    for p in list(pages.values())[:2000]:
        try:
            with open(p, "rb") as f:
                t = f.read().decode("utf-8", "surrogateescape")
            def put(m):
                lead = unquote(re.sub(r"(?i)^file:/{2,3}", "", m.group(1))).replace("\\\\", "\\")
                if re.match(r"(?i)[a-z][a-z0-9+.-]+:", lead) or lead and lead[-1] not in "/\\":
                    return m.group(0)
                at = [lead] if re.match(r"(?i)[a-z]:", lead) else [os.path.join(h, lead.lstrip("/\\")) for h in {os.path.dirname(p)} | homes]
                return m.group(1) + (b if m.group(2) == a or quote(a) == a else quote(b)) if any(same(os.path.join(x, a)) for x in at) else m.group(0)
            u = rx.sub(put, t)
            if u != t:
                K.keep_copy(p)
                with open(p, "wb") as f:
                    f.write(u.encode("utf-8", "surrogateescape"))
                done.append(os.path.relpath(p, root) if _in(os.path.normcase(p), os.path.normcase(root)) else p)
        except (OSError, ValueError):
            continue
    return done


def after(g):
    """After it: a piece that was replaced comes back under its name, the new one gets the next number. -> what the model is told"""
    said = []
    for p, (size, at, sha) in (g or {}).get("kept", {}).items():
        try:
            cur = _is(p)
            if not cur or cur == [size, at] or cur[0] == size and _sum(p) == sha:
                continue                         # untouched, the same content, or gone (then "Put it back" has it)
            now = _sum(p); new = _twin(p, now, cur[0])
            if not new:
                new = _next(p)
                for n in range(20):
                    try:
                        os.rename(p, new); break
                    except PermissionError:      # a preview or the virus check still reads it
                        time.sleep(.1)
                else:                            # it stays in use: then the earlier one gets the number, nothing is lost
                    _pour_to(sha, new, at); said.append("'%s' was replaced while it was in use. The earlier one is kept as '%s'." % (os.path.basename(p), os.path.basename(new))); continue
            _pour_to(sha, p, at); pages = _point(g["root"], p, new)
            said.append("'%s' was there already, so it stays as it was. The new one is '%s'.%s Use the new name from here on." % (os.path.basename(p), os.path.basename(new), " Changed to load the new one: %s." % ", ".join(pages[:8]) if pages else ""))
        except Exception as e:
            K.log("before, a finished piece: %s" % type(e).__name__)
    return "\n\nKEPT: " + "\n".join(said) if said else ""


def _pour_to(sha, p, at):
    """The kept version, whole or not at all, with its own time."""
    tmp = os.path.join(os.path.dirname(p), "~kryo-%s.tmp" % uuid.uuid4().hex[:12])
    try:
        shutil.copyfile(_blob(sha), tmp); os.utime(tmp, ns=(at, at)); os.replace(tmp, p)
    except BaseException:
        _drop(tmp); raise


# ---------------------------------------------------------------- put it back
class Not(Exception):
    """A plain reason why this one file stays as it is."""


def _sign(cur):
    """What the list on the screen has seen of a file"""
    return "%d-%d" % tuple(cur) if cur else "gone"


def _state(r):
    out = []
    for c in r["changed"]:
        rel = c["rel"]; cur, b = _is(os.path.join(r["root"], rel)), r["back"].get(rel)
        back = cur == r["files"][rel]; away = bool(b) and cur == b["is"]
        out.append({"name": rel.replace("\\", "/"), "what": c["what"], "to": (c.get("to") or c.get("of") or "").replace("\\", "/"), "copy": rel in r["kept"], "big": r["files"][rel][0] > ONE, "now": _sign(cur), "back": back, "undo": back and bool(b), "later": not back and not away and (cur != c["after"] or bool(c.get("late")) or c["what"] == "aside"), "own": bool(c.get("late")) and cur == c["after"]})
    return {"ok": True, "folder": os.path.basename(r["root"].rstrip("\\/")) or r["root"], "files": out, "most": ONE // 2 ** 20, "part": bool(r["part"])}


def _place(r, rel):
    """The file on the disk. It must still lie in the chat's folder and be a file: a folder may have become a link to somewhere else meanwhile."""
    p = os.path.join(r["root"], rel); d = os.path.dirname(p)
    if K.nogo.hit(p, K.settings()["blocked_paths"]):
        raise Not("it is in a folder that is blocked now")
    up = d
    while not os.path.lexists(up) and up != os.path.dirname(up):
        up = os.path.dirname(up)
    if os.path.isabs(rel):                       # outside the chat's folder: only the very file a step of this chat changed
        if (r.get("out") or {}).get(rel) != os.path.normcase(os.path.realpath(p)):
            raise Not("its folder leads somewhere else now")
    elif not _in(os.path.normcase(os.path.realpath(up)), os.path.normcase(os.path.realpath(r["root"]))) and os.path.lexists(r["root"]):
        raise Not("its folder leads somewhere else now")
    if os.path.lexists(p) and not _is(p):
        raise Not("there is something else with this name now")
    return p


def _attr(p):
    try:
        return os.lstat(p).st_file_attributes & SHY
    except OSError:
        return 0


def _dress(p, attr):
    """Hidden, protected, system: as it was"""
    try:
        now = os.lstat(p).st_file_attributes
        if now & SHY != attr:
            ctypes.windll.kernel32.SetFileAttributesW(ctypes.c_wchar_p("\\\\?\\" + os.path.abspath(p) if not p.startswith("\\\\") else p), now & 0x2FA0 | attr or 0x80)
    except OSError:
        pass


def _pour(sha, out):
    """A kept content into an open file, in pieces: it can be bigger than the memory. -> its sum"""
    h = hashlib.sha256()
    with open(_blob(sha), "rb") as f:
        while True:
            b = f.read(2 ** 20)
            if not b:
                return h.hexdigest()
            h.update(b); out.write(b)


def _swap(r, rel, p, sha, want, cur, attr=0, other=None, undo=False):
    """This content takes the place, whole or not at all. want = [size, time] it had, cur = what is there now, other = where that is kept."""
    if not os.path.exists(_blob(sha)):
        raise Not("its copy isn't there any more")
    if cur and other and os.stat(p).st_nlink > 1:
        return _into(r, rel, p, sha, want, cur, attr, other, undo)
    os.makedirs(os.path.dirname(p), exist_ok=True); tmp = os.path.join(os.path.dirname(p), "~kryo-%s.tmp" % uuid.uuid4().hex[:12])
    r["tmp"] = r["tmp"][-50:] + [os.path.relpath(tmp, r["root"])]; _save(r); shy = _attr(p) if undo else 0
    try:
        with open(tmp, "wb") as f:
            if _pour(sha, f) != sha:
                raise Not("its copy is damaged")
            f.flush(); os.fsync(f.fileno())
        os.utime(tmp, ns=(want[1], want[1])); _dress(tmp, attr)
        if _is(p) != cur:
            raise Not("it is being changed right now")
        if shy & 1:
            _dress(p, shy & 6)                   # we protected it ourselves when we put it back
        try:
            if cur:
                os.replace(tmp, p)
            else:
                os.rename(tmp, p)                # never over something that appeared meanwhile
        except OSError:
            if shy & 1:
                _dress(p, shy)
            raise
    finally:
        if os.path.lexists(tmp):
            _dress(tmp, 0); _drop(tmp)


def _into(r, rel, p, sha, want, cur, attr, other, undo):
    """A file with a second name: another file in its place would tear the two apart, so it is written into. That isn't done at one stroke, so it is written down first; both contents are kept, and _mend finishes it after a crash."""
    if _sum(_blob(sha)) != sha or _sum(_blob(other)) != other:
        raise Not("its copy is damaged")
    r.setdefault("doing", {})[rel] = [sha, other, want, attr]; _save(r); shy = _attr(p)
    if _is(p) != cur:
        del r["doing"][rel]; raise Not("it is being changed right now")
    if undo and shy & 1:
        _dress(p, shy & 6)
    try:
        _write(p, sha, want)
    except OSError:
        try:
            if _is(p) != cur:
                _write(p, other, cur)            # the disk is full or so: as it was, that room was there
            _dress(p, shy); del r["doing"][rel]
        except OSError:
            pass
        raise
    _dress(p, attr); del r["doing"][rel]


def _write(p, sha, want):
    with open(p, "r+b") as f:
        _pour(sha, f); f.truncate(); f.flush(); os.fsync(f.fileno())
    os.utime(p, ns=(want[1], want[1]))


def _half(p, sha, other):
    """Our own half-done writing, nobody else's work? Then every piece is from the one content or from the other, begins with the one and goes on with the other, or its rest is still empty. In any order: Windows brings the pieces of a file to the disk as it likes."""
    def fits(s, y, z):
        if s in (y, z):
            return True
        k = next(i for i in range(len(s)) if s[i] != y[i])
        return s[k:] == z[k:] or not any(s[k:]) or not any(s[next(i for i in range(len(s)) if s[i] != z[i]):])
    with open(p, "rb") as f, open(_blob(sha), "rb") as a, open(_blob(other), "rb") as b:
        while True:
            x = f.read(2 ** 16)
            if not x:
                return True
            y, z = (g.read(2 ** 16)[:len(x)].ljust(len(x), b"\0") for g in (a, b))
            if x not in (y, z) and not all(fits(x[i:i + 512], y[i:i + 512], z[i:i + 512]) for i in range(0, len(x), 512)):
                return False


def _mend(r):
    for rel, (sha, other, want, attr) in list((r.get("doing") or {}).items()):
        try:
            p = _place(r, rel)
            if _is(p) and _sum(p) not in (sha, other) and _half(p, sha, other):
                _write(p, sha, want); _dress(p, attr)
            elif _is(p) and _sum(p) == sha:
                os.utime(p, ns=(want[1], want[1])); _dress(p, attr)
        except (Not, FileNotFoundError, NotADirectoryError):
            pass                                 # the file or its copy is gone
        except OSError:
            continue                             # open in another program, or the disk is full: next time
        del r["doing"][rel]


def _swept(r):
    """Half files a crash left behind while putting back: only names we wrote down ourselves."""
    for rel in r["tmp"]:
        if LEAVE.search(os.path.basename(rel)):
            _drop(os.path.join(r["root"], rel))
    r["tmp"] = []; _mend(r)


def _one(r, rel, undo, seen=False):
    """seen = what the person was shown (None = no file), False = not asked."""
    p = _place(r, rel); cur, was, b = _is(p), r["files"][rel], r["back"].get(rel)
    if not undo:
        if cur == was:
            return
        if seen is not False and _sign(cur) != seen:          # saved while the ones before it were put back
            raise Not("it was changed again just now")
        c = next(c for c in r["changed"] if c["rel"] == rel)
        if c["what"] == "aside" and cur:         # its name is in use meanwhile: it takes another one
            new = _free(r, c["of"]); c["rel"] = new; r["back"].pop(rel, None)
            for k in ("files", "kept", "attr"):
                if rel in r[k]:
                    r[k][new] = r[k].pop(rel)
            return _one(r, new, False)
        now = _store_big(p, cur) if cur else None      # first the present version is safe, then it is written down, only then something changes
        _aside(r, rel, b, c); r["back"][rel] = {"now": now, "is": cur, "attr": _attr(p) if cur else 0}; r["used"] = time.time(); _save(r)
        return _swap(r, rel, p, r["kept"][rel], was, cur, r["attr"].get(rel, 0), now)
    if cur == b["is"]:
        return
    if cur != was:
        raise Not("it was changed again since")
    if b["now"]:
        return _swap(r, rel, p, b["now"], b["is"], cur, b.get("attr", 0), r["kept"][rel], True)
    if _sum(_blob(r["kept"][rel])) != r["kept"][rel] or _sum(p) != r["kept"][rel]:          # it was gone before: it goes again only while its copy is safe
        raise Not("its copy is damaged")
    _dress(p, 0); os.remove(p)


_BACK = threading.Lock()


def refuse(handler, b):
    """'' or a plain sentence: a program or a chat's own step can't put files back. Looking changes nothing and isn't asked about: finding out who calls takes a third of a second."""
    if b.get("do") == "look":
        return ""
    import caller
    return caller.refuse(handler)


def post(b):
    """look / back / undo for one answer. Only the person gets here (home_server asks caller first)."""
    cid, id_, do = _safe(b.get("chat")), _safe(b.get("id")), b.get("do")
    if do == "look":
        r = _load(cid, id_)
        return _state(r) if r and r["changed"] else {"ok": False}
    if do not in ("back", "undo"):
        return {"ok": False, "error": "Unknown."}
    with _BACK:
        r = _load(cid, id_)
        if not r:
            return {"ok": False, "error": "These copies aren't there any more. They are kept for %d days." % DAYS}
        if cid in K.state.get("live", {}):
            return {"ok": False, "error": "Wait until this answer is finished."}
        _swept(r); st = {f["name"]: f for f in _state(r)["files"]}; want = b.get("files"); seen = b.get("seen") if isinstance(b.get("seen"), dict) else {}; bad, n = [], 0
        for c in list(r["changed"]):             # one can be added meanwhile
            rel = c["rel"]; name = rel.replace("\\", "/"); f = st[name]
            if want is not None and name not in want or (not f["undo"] if do == "undo" else f["back"] or not f["copy"] or want is None and f["later"]):
                continue
            if do == "back" and name in seen and seen[name] != f["now"]:
                bad.append({"name": name, "why": "it was changed again just now"}); continue
            try:
                _one(r, rel, do == "undo", f["now"]); n += 1
            except Not as e:
                bad.append({"name": name, "why": str(e)})
            except PermissionError:
                bad.append({"name": name, "why": "it is open in another program, or Windows protects it"})
            except OSError as e:
                bad.append({"name": name, "why": "the disk is full" if e.errno == 28 or getattr(e, "winerror", 0) in (39, 112) else "Windows didn't let KryoSuite read or write it"})
        r["tmp"] = []
        try:
            _save(r)
        except OSError:
            pass
        return dict(_state(r), done=n, failed=bad)


# ---------------------------------------------------------------- tidying up
def _chat_there(cid):
    """Also in the bin: from there it can come back."""
    d = os.path.join(K.DATA, "trash")
    return os.path.exists(os.path.join(K.CHATS, cid + ".json")) or cid in LIVE or cid in K.state.get("live", {}) or cid in K.UNSAVED or os.path.isdir(d) and any(n.startswith(cid) and n.endswith(".json") for n in os.listdir(d))


def _held(r):
    """Something was put back from it in the last DAYS: what was there before may exist nowhere else. It stays, whatever its size."""
    return (any(b["now"] for b in r["back"].values()) or any(c["what"] == "aside" for c in r["changed"])) and time.time() - r.get("used", 0) <= DAYS * 86400


def _away(c, n, room=False):
    """One record, looked at once more while nobody puts anything back."""
    with _BACK:
        r = _load(c, n)
        if r and (_held(r) or not room and time.time() - max(r["at"], r.get("used", 0)) <= DAYS * 86400):
            return
        _drop(_top(c, n + ".json")); _drop(_top(c, n + ".kept"))


def _age(p):
    """Seconds since it was written; 0 when it has just gone (answers go on meanwhile)"""
    try:
        return time.time() - os.path.getmtime(p)
    except OSError:
        return 0


def tidy():
    """Older than DAYS, over ROOM (the oldest first), or of a chat that is gone for good. Only our own copies in data\\before."""
    _tidied[0] = time.time()
    try:
        top, rows = _top(), []
        if not os.path.isdir(top):
            return
        for c in os.listdir(top):
            d = os.path.join(top, c)
            if c in ("files", "seen") or not os.path.isdir(d):
                continue
            there = _chat_there(c)
            for n in os.listdir(d):
                p = os.path.join(d, n)
                if not n.endswith(".json"):
                    if n.endswith(".kept") and not there or not os.path.exists(p[:-5] + ".json") and _age(p) > 3600:
                        _drop(p)
                    continue
                r = _load(c, n[:-5])
                if not r and there and _age(p) < 86400:
                    continue                     # held for a moment, not broken
                if not there or not r:
                    _drop(p); _drop(p[:-5] + ".kept"); continue
                last = max(r["at"], r.get("used", 0))
                if time.time() - last > DAYS * 86400:
                    _away(c, n[:-5]); continue
                if r.get("doing"):               # the PC went off while a file with two names was written
                    with _BACK:
                        r = _load(c, n[:-5]) or r; _mend(r); _save(r)
                run = r["state"] == "open" or _held(r)
                if r["state"] == "open":
                    r = LIVE.get(c) or _open(c) or r
                with MX:                         # the copying adds to it meanwhile
                    shas = set(r["kept"].values()) | {b["now"] for b in r["back"].values() if b["now"]}
                rows.append((run, last, (c, n[:-5]), shas))
            try:
                os.rmdir(d)                      # only when nothing is left in it
            except OSError:
                pass
        with SEEN:
            for n in os.listdir(_top("seen")) if os.path.isdir(_top("seen")) else []:
                p = _top("seen", n)
                try:
                    with open(p, encoding="utf-8") as f:
                        s = json.load(f)
                    if time.time() - s["at"] > DAYS * 86400:
                        raise ValueError
                    rows.append((False, s["at"], p, {x[2] for x in s["files"].values()}))
                except OSError:
                    continue
                except (ValueError, KeyError, TypeError, IndexError):
                    _drop(p)
        size, there = {}, set()
        for a, _, fs in os.walk(_top("files")):
            for n in fs:
                try:
                    size[n] = os.path.getsize(os.path.join(a, n)); there.add(os.path.join(a, n))
                except OSError:
                    pass
        used, total = set(), 0
        for run, _, w, shas in sorted(rows, key=lambda x: (not x[0], -x[1])):          # what runs, then the newest
            more = sum(size.get(s, 0) for s in shas - used)
            if run or total + more <= ROOM:
                used |= shas; total += more
            else:
                _drop(w) if isinstance(w, str) else _away(*w, True)
        for p in there:
            with BL:
                try:
                    if os.path.basename(p) not in used and _age(p) > 3600:
                        os.remove(p)
                except OSError:
                    pass
    except Exception as e:
        K.log("before, tidying: %s" % type(e).__name__)
