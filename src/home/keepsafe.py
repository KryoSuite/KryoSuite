# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""keepsafe.py: automatic backups that stay small. Chats, settings, own rules, learned skills, names.json and models.ini. Never models, pictures, videos, music, keys or tickets.
data\\backups\\auto\\files: every content once, packed, named after its own sum. data\\backups\\auto\\points: what belonged together at one moment. A point is written last, so a stop in the middle leaves the older ones whole.
What is damaged, empty or missing never takes the place of a good copy: the last good one is carried along. What the person deletes for good leaves every point (forget)."""
import hashlib, json, os, re, shutil, threading, time, uuid, zlib
import sizes
K = None
EVERY, FIRST, SPARE, LEAST, MOST = 3600, 300, 1 << 30, 50 << 20, 500 << 20        # seconds; room that always stays free; the start value lies between LEAST and MOST
LOCK, STATE = threading.RLock(), {"said": "", "at": 0}
QUIET = [0, False]
CID = re.compile(r"[A-Za-z0-9_]{1,40}$")
SECRET = re.compile(r"(?i)token|ticket|secret|passw|api_?key|credential")


def start(k):
    global K
    K = k


NAME = "KryoSuite automatic backups"


def base(to=None):
    """The folder of the backups: beside the chats, or in the folder or on the drive the person chose."""
    to = str(K.settings().get("keep_to") or "") if to is None else to
    return os.path.join(to, NAME) if to else os.path.join(K.DATA, "backups", "auto")


def root(*a):
    return os.path.join(base(), *a)


def away():
    """The chosen folder isn't there (a drive that isn't plugged in): its name, else nothing. Nothing is written anywhere else then, and the person's folder is never made anew."""
    to = str(K.settings().get("keep_to") or "")
    return to if to and not os.path.isdir(to) else ""


def gone_words(to):
    d = os.path.splitdrive(to)[0]
    return ("The drive %s isn't connected" % d if d and not os.path.isdir(d + "\\") else "The folder %s isn't there" % to) + ", so there is no new backup right now. It goes on by itself when it's back."


def _own():
    """A number of this KryoSuite's own: a drive can be used by two PCs, and neither touches the other's."""
    i = str(K.settings().get("keep_id") or "")
    if not i:
        i = uuid.uuid4().hex[:12]; _set(keep_id=i)
    return i


def _set(**new):
    with K.lock:
        K.jsave(os.path.join(K.CFG, "settings.json"), dict(K.own_settings(), **new))


def mine(ps):
    i = _own(); return [p for p in ps if p.get("pc", i) == i]


def free():
    os.makedirs(root(), exist_ok=True)
    return shutil.disk_usage(root()).free


def on():
    return K.settings().get("keep_auto", True) is not False


def budget():
    """Bytes. The person's own number, or one hundredth of what is free, between 50 and 500 MB."""
    n = K.settings().get("keep_mb")
    return int(n) << 20 if type(n) is int and n > 0 else max(LEAST, min(MOST, (free() + used()) // 100))


def _objs():
    for a in (os.scandir(root("files")) if os.path.isdir(root("files")) else ()):
        yield a


def used():
    return sum(e.stat().st_size for e in _objs()) + sum(e.stat().st_size for e in (os.scandir(root("points")) if os.path.isdir(root("points")) else ()))


# ---------------- what goes in ----------------
def _clean(x):
    return {k: _clean(v) for k, v in x.items() if not SECRET.search(str(k))} if isinstance(x, dict) else [_clean(v) for v in x] if isinstance(x, list) else x


def _read(p):
    with open(p, "rb") as f:
        return f.read()


def sources():
    """-> (name in the backup, file, kind)"""
    out = []
    if os.path.isdir(K.CHATS):
        for e in os.scandir(K.CHATS):
            if e.name.endswith(".json") and CID.match(e.name[:-5]) and e.is_file(follow_symlinks=False):
                out.append(("chats/" + e.name, e.path, "chat"))
    for n in ("settings.json", "my-rules.json", "names.json", "presets.json", "modelpage.json"):
        out.append(("config/" + n, os.path.join(K.CFG, n), "json"))
    out.append(("models.ini", K.INI, "text"))
    if os.path.isdir(K.AUTO_SKILLS_DIR):
        for e in os.scandir(K.AUTO_SKILLS_DIR):
            if e.name.lower().endswith((".md", ".json")) and e.is_file(follow_symlinks=False) and e.stat().st_size < 2_000_000:
                out.append(("learned/" + e.name, e.path, "text" if e.name.lower().endswith(".md") else "json"))
    return out


def good(kind, b):
    """-> what is stored, or None: empty, half written or unreadable"""
    if not b.strip(b"\0 \r\n\t"):
        return None
    try:
        t = b.decode("utf-8-sig")
        if kind == "text":
            return None if "\0" in t else b
        d = json.loads(t)
    except ValueError:
        return None
    if kind == "chat":
        return b if isinstance(d, dict) and isinstance(d.get("messages"), list) and d["messages"] and not d.get("test") else None
    return json.dumps(_clean(d), ensure_ascii=False, indent=1).encode() if isinstance(d, (dict, list)) else None


# ---------------- the store ----------------
def _obj(s):
    return root("files", s + ".z")


def _sum(b):
    return hashlib.sha256(b).hexdigest()


def get(s):
    """The content, or None when it isn't whole any more."""
    try:
        b = zlib.decompress(_read(_obj(s)))
    except (OSError, zlib.error):
        return None
    return b if _sum(b) == s else None


def _write(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    t = p + ".part"
    try:
        with open(t, "wb") as f:
            f.write(b); f.flush(); os.fsync(f.fileno())
        for n in range(10):
            try:
                return os.replace(t, p)
            except PermissionError:          # a virus scanner has it for a moment
                if n == 9:
                    raise
                time.sleep(.05 * (n + 1))
    except BaseException:
        try: os.remove(t)
        except OSError: pass
        raise


def points():
    return _points(base())


def _points(at):
    """Newest first. One that can't be read isn't in the list."""
    out, at = [], os.path.join(at, "points")
    for e in os.scandir(at) if os.path.isdir(at) else ():
        if not e.name.endswith(".json"):
            continue
        try:
            d = json.loads(_read(e.path)); body = d["body"]
            if d["sum"] == _sum(json.dumps(body, sort_keys=True).encode()):
                out.append(dict(body, id=e.name[:-5], bytes=e.stat().st_size))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return sorted(out, key=lambda p: p["at"], reverse=True)


def _save_point(p):
    body = {k: p[k] for k in ("at", "files", "pc") if k in p}
    _write(root("points", p["id"] + ".json"), json.dumps({"sum": _sum(json.dumps(body, sort_keys=True).encode()), "body": body}).encode())


def _sweep(ps):
    """Contents no point needs any more, and halves of a stop in the middle."""
    need = {f["s"] for p in ps for f in p["files"].values()}
    for e in list(_objs()):
        if not e.name.endswith(".z") or e.name[:-2] not in need:
            try: os.remove(e.path)
            except OSError: pass


def _thin(ps):
    """All of the last day, one a day for a month, one a week before that."""
    now, seen, keep = time.time(), set(), []
    for p in ps:
        a = now - p["at"]; k = p["id"] if a < 86400 else "d%d" % (p["at"] // 86400) if a < 31 * 86400 else "w%d" % (p["at"] // (7 * 86400))
        if k not in seen:
            seen.add(k); keep.append(p)
    return keep


def _drop(p):
    try: os.remove(root("points", p["id"] + ".json"))
    except OSError: pass


def human(n):
    return sizes.said(n)


def make(stop=lambda: False):
    """-> {"ok", "said", "new"}. Nothing old is given up before the new one is whole."""
    with LOCK:
        if away():
            STATE["said"] = gone_words(away()); return {"ok": False, "said": STATE["said"]}
        try:
            _late(); return _make(stop)
        except OSError as e:
            full = e.errno == 28 or getattr(e, "winerror", 0) in (39, 112); _sweep(points())
            STATE["said"] = "The drive is full, so there is no new backup. The ones before are all still there." if full else "Windows didn't let KryoSuite write the backup. It tries again later."
            return {"ok": False, "said": STATE["said"]}


def _make(stop):
    ps = points(); own = mine(ps); last = own[0]["files"] if own else {}; files, new, seen, room = {}, [], set(), 0; most = budget()
    for name, path, kind in sources():
        if stop():
            _sweep(ps); return {"ok": False, "said": "", "stopped": True}
        seen.add(name); was = last.get(name)
        try:
            st = os.stat(path)
            if was and was.get("m") == st.st_mtime_ns and was.get("n") == st.st_size and os.path.exists(_obj(was["s"])):
                files[name] = {k: v for k, v in was.items() if k != "gone"}; continue
            b = good(kind, _read(path))
        except OSError:
            b = None
        if b is None:
            if was:
                files[name] = dict(was, gone="damaged")
            continue
        s = _sum(b); files[name] = {"s": s, "m": st.st_mtime_ns, "n": st.st_size}
        if kind == "chat": files[name]["c"] = len(json.loads(b.decode("utf-8-sig"))["messages"])
        if get(s) is None:
            z = zlib.compress(b, 6); room += len(z)
            if room > most or free() - len(z) < SPARE:
                _sweep(ps); STATE["said"] = ("There is too little free room on the drive for a new backup." if room <= most else "A backup needs more than the %s it may use." % human(most)) + (" The last good one stays." if ps else "")
                return {"ok": False, "said": STATE["said"]}
            _write(_obj(s), z); new.append(s)
    for name, was in last.items():          # not there any more: kept until the person deletes it for good
        if name not in seen:
            files[name] = dict(was, gone="missing")
    for s in new:          # read back from the drive before it counts
        if get(s) is None:
            _sweep(ps); STATE["said"] = "The new backup wasn't right when it was read back, so it wasn't used. The last good one stays."; return {"ok": False, "said": STATE["said"]}
    if not files or {n: f["s"] for n, f in files.items()} == {n: f["s"] for n, f in last.items()} and ps:
        STATE.update(said="", at=time.time()); return {"ok": True, "said": "Nothing has changed since the last backup.", "new": False}
    now = time.time(); p = {"id": "%s-%03d" % (time.strftime("%Y%m%d-%H%M%S", time.localtime(now)), now * 1000 % 1000), "at": now, "files": files, "pc": _own()}; _save_point(p); STATE.update(said="", at=now)
    shrink(most); return {"ok": True, "said": "Saved.", "new": True, "id": p["id"]}


def shrink(most=None):
    """The oldest go first, the newest good one always stays."""
    with LOCK:
        if away(): return
        most = budget() if most is None else most; ps = points(); own = mine(ps); other = [p for p in ps if p not in own]; keep = _thin(own); [_drop(p) for p in own if p not in keep]; _sweep(keep + other)
        while len(keep) > 1 and (used() > most or free() < SPARE):
            _drop(keep.pop()); _sweep(keep + other)


def forget(cids):
    """Deleted for good: out of every point, and its content off the drive. Hand-made backups aren't touched."""
    names = {"chats/%s.json" % c for c in cids}
    with LOCK:
        if away():          # the drive isn't here: remembered, and done as soon as it is
            old = K.jload(_list(), []); K.jsave(_list(), sorted(set(old if isinstance(old, list) else []) | set(cids))); return
        ps = points()
        for p in ps:
            if names & set(p["files"]):
                p["files"] = {n: f for n, f in p["files"].items() if n not in names}; _save_point(p) if p["files"] else _drop(p)
        _sweep(points())


def _list():
    return os.path.join(K.DATA, "backups", "forget-later.json")


def _late():
    l = K.jload(_list(), []) if os.path.exists(_list()) and not away() else []
    if l:
        forget([c for c in l if isinstance(c, str) and CID.match(c) and not os.path.exists(os.path.join(K.CHATS, c + ".json"))]); os.remove(_list())


def places_():
    """The drives somebody could choose: fixed and plugged-in ones, with their room."""
    import ctypes
    out, home = [], os.path.splitdrive(os.path.abspath(K.DATA))[0].upper()
    for n in range(26):
        d = chr(65 + n) + ":"
        if ctypes.windll.kernel32.GetLogicalDrives() >> n & 1 and ctypes.windll.kernel32.GetDriveTypeW(d + "\\") in (2, 3):
            try: out.append({"at": d + "\\", "free": shutil.disk_usage(d + "\\").free, "same": d == home})
            except OSError: pass
    return out


def move(to):
    """Another place. What is there already goes along: copied, read back, and only then taken away here. -> (done, words)"""
    to = os.path.normpath(str(to).strip().strip('"')) if str(to or "").strip() else ""
    if to and (not os.path.isabs(to) or to.startswith("\\\\?") or not os.path.isdir(to)):
        return False, "That folder isn't there. Type it the way Windows shows it, for example E:\\Backups."
    if to and K.nogo.hit(to, K.settings().get("blocked_paths") or []):
        return False, "You blocked that folder for KryoSuite. Choose another one."
    with LOCK:
        was, new = base(), base(to); lost = away()
        if os.path.normcase(was) == os.path.normcase(new):
            return True, "They are there already."
        new_ones = []
        try:
            os.makedirs(new, exist_ok=True)
            if not lost:
                _late()
                if shutil.disk_usage(new).free - used() < SPARE:
                    return False, "There is too little free room there. At least 1 GB stays free."
                for part in ("files", "points"):
                    for e in list(os.scandir(os.path.join(was, part))) if os.path.isdir(os.path.join(was, part)) else ():
                        t = os.path.join(new, part, e.name)
                        if not os.path.exists(t) or _read(t) != _read(e.path):
                            _write(t, _read(e.path)); new_ones.append(t)
                            if _read(t) != _read(e.path): raise OSError("not the same")
            else:
                _write(os.path.join(new, "try.part"), b"x"); os.remove(os.path.join(new, "try.part"))
        except OSError:
            for t in new_ones:
                try: os.remove(t)
                except OSError: pass
            return False, "KryoSuite couldn't write there, so nothing was changed. The backups are where they were."
        _set(keep_to=to)
        if not lost:
            i = _own(); stay = [p for p in _points(was) if p.get("pc", i) != i]; need = {x["s"] + ".z" for p in stay for x in p["files"].values()} | {p["id"] + ".json" for p in stay}          # another PC's stay where they are
            for part in ("files", "points"):
                for e in list(os.scandir(os.path.join(was, part))) if os.path.isdir(os.path.join(was, part)) else ():
                    if e.name not in need:
                        try: os.remove(e.path)
                        except OSError: pass
        STATE.update(said="", at=0)
        return True, "From now on they lie in %s.%s" % (new, " The ones in %s stay there: it isn't connected right now." % lost if lost else "")


# ---------------- bringing back ----------------
def rows():
    i = _own(); return [{"id": p["id"], "at": p["at"], "other": p.get("pc", i) != i, "chats": sum(n.startswith("chats/") for n in p["files"]), "bytes": sum(f["n"] for f in p["files"].values())} for p in points()]


def chats(pid):
    p = next((p for p in points() if p["id"] == pid), None); out = []
    for n, f in (p or {"files": {}})["files"].items():
        if n.startswith("chats/"):
            b = get(f["s"]); d = json.loads(b.decode("utf-8-sig")) if b else {}
            out.append({"id": n[6:-5], "title": "Private chat" if d.get("private") else str(d.get("title") or "Chat")[:120], "messages": f.get("c", 0), "updated": d.get("updated") or 0, "whole": bool(b), "here": os.path.exists(os.path.join(K.CHATS, n[6:]))})
    return sorted(out, key=lambda c: c["updated"] if isinstance(c["updated"], (int, float)) else 0, reverse=True)


def back(pid, one=None, yes=False):
    """Everything of one point, or one chat. A chat that went on since stays as it is (moveit._chat); any other file that is newer here is asked about first."""
    with LOCK:
        ps = points(); p = next((p for p in ps if p["id"] == pid), None)
        if not p:
            return {"ok": False, "said": "That backup isn't there any more."}
        n, came, bad, ask = {"both": 0}, 0, [], []
        older = ps[ps.index(p):]
        put = []
        for name, f in p["files"].items():
            if one and name != "chats/%s.json" % one:
                continue
            b = get(f["s"]) or next((b for q in older[1:] if name in q["files"] for b in [get(q["files"][name]["s"])] if b), None)
            if b is None:
                bad.append(name); continue
            if name.startswith("chats/"):
                put.append((name, None, b)); continue
            to = os.path.join(K.CFG, name[7:]) if name.startswith("config/") else K.INI if name == "models.ini" else os.path.join(K.AUTO_SKILLS_DIR, os.path.basename(name))
            try: here = _read(to)
            except OSError: here = None
            kind = "json" if to.lower().endswith(".json") else "text"; h = good(kind, here) if here else None
            if h == b:
                continue
            if h is not None and not yes:
                ask.append(os.path.basename(name))
            put.append((name, to, b))
        if ask:
            return {"ok": False, "ask": sorted(ask), "said": "These are different here now: %s. Bring the saved ones back in their place? Today's are saved first." % ", ".join(sorted(ask)[:6])}
        if any(to for _, to, _ in put) and yes:
            m = _make(lambda: False)
            if not m.get("ok"):
                return {"ok": False, "said": "Today's state couldn't be saved first, so nothing was changed. " + m.get("said", "")}
        for name, to, b in put:
            if to:
                if name.startswith("config/settings") and os.path.exists(to):          # what was never saved (keys) stays as it is here
                    try: b = json.dumps({**{k: v for k, v in json.loads(_read(to).decode("utf-8-sig")).items() if SECRET.search(k)}, **json.loads(b)}, ensure_ascii=False, indent=1).encode()
                    except ValueError: pass
                _write(to, b); came += 1
            else:
                came += K.moveit._chat(dict(json.loads(b.decode("utf-8-sig")), id=name[6:-5]), n)
        return {"ok": True, "came": came, "both": n["both"], "bad": len(bad), "said": ("%d brought back." % came if came else "Everything of it is here already.") + (" %d could not be read." % len(bad) if bad else "")}


# ---------------- the page ----------------
def show():
    lost = away()
    if lost:
        return {"ok": True, "on": on(), "away": gone_words(lost), "to": str(K.settings().get("keep_to") or ""), "at": base(), "places": places_(), "rows": [], "said": "", "more": 0}
    _late(); ps = rows()
    return {"ok": True, "on": on(), "mb": budget() >> 20, "own": bool(K.settings().get("keep_mb")), "start": max(LEAST, min(MOST, (free() + used()) // 100)) >> 20, "used": used(), "free": free(), "said": STATE["said"], "to": str(K.settings().get("keep_to") or ""), "at": base(), "places": places_(), "rows": ps[:200], "more": max(0, len(ps) - 200)}


def post(handler, b):
    """POST /api/keep. Only the person: bringing back changes what is here."""
    import caller
    b = b if isinstance(b, dict) else {}; do = b.get("do"); why = caller.refuse(handler) or (K.nolimits._mouse() if do != "now" else None)
    if why:
        return handler.send(403, {"error": why})
    if do == "now": r = show()
    elif do == "set":
        new = {}
        if isinstance(b.get("on"), bool): new["keep_auto"] = b["on"]
        if type(b.get("mb")) is int and 0 <= b["mb"] <= 1 << 20: new["keep_mb"] = b["mb"] and max(10, b["mb"])
        if new: _set(**new)
        if "keep_mb" in new: shrink()
        r = show()
    elif do == "place": done, said = move(b.get("to")); r = dict(show(), told=said, good=done)
    elif do == "make": m = make(); r = dict(show(), told=m["said"], good=m["ok"])
    elif do == "chats": r = {"ok": True, "chats": chats(str(b.get("id") or ""))}
    elif do == "back":
        one = b.get("chat"); r = back(str(b.get("id") or ""), one if isinstance(one, str) and CID.match(one) else None, b.get("yes") is True) if one is None or isinstance(one, str) and CID.match(one) else {"ok": False, "said": "That chat isn't in this backup."}
    else: r = {"ok": False, "said": "not found"}
    return handler.send(200, r)


# ---------------- by itself ----------------
def quiet():
    """Nothing is being written or made, and no game runs."""
    import ahead
    if time.time() - QUIET[0] > 5:          # asked between two files: not every time anew
        QUIET[:] = [time.time(), not K.gamemode.busy() and not ahead.plays.game()]
    return QUIET[1]


def loop():
    time.sleep(FIRST)
    while not K.state.get("leaving"):
        try:
            if on() and not away() and time.time() - (STATE["at"] or (points() or [{"at": 0}])[0]["at"]) > EVERY and quiet():
                make(lambda: not quiet() or K.state.get("leaving"))
        except Exception as e:
            K.log("automatic backup: " + type(e).__name__)
        time.sleep(60)
