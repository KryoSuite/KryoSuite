# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# aside.py (0.2.19) - which files private chats made, also through programs they started, and also after such a chat is deleted. "Save everything" leaves those out.
# Kept in data\aside.json: when a private chat was answering, when a program it started stayed open after that, and a fingerprint of every file. No names, no titles, no text.
#   private = made, changed or named while the chat was answering, or made in the folder of its own program while that was open: stays out, only counted
#   maybe   = made while such a program was open, somewhere else: stays out too, but the person can look at the list and tick what is ordinary work
import bisect, hashlib, json, os, threading, time

K = None
LOCK, HERE = threading.RLock(), threading.local()
EARLY, LONG, AFTER = 3, 2 * 3600, 600       # seconds before a message; the longest guess for an answer from before this list existed; a skill is learned a little after the answer
MARK = "KRYO_JOB"                           # every program a chat starts carries it with the chat's number (caller.py), and so does what that starts


class Unreadable(Exception):
    pass


def start(k):
    global K, MARK
    K = k; MARK = getattr(k.nolimits, "MARK", MARK)
    if getattr(k, "__name__", "") == "__main__":
        t = threading.Timer(90, wake); t.daemon = True; _safe(t.start)


def name():
    return os.path.join(K.DATA, "aside.json")


def _whole(d):
    num = lambda x: isinstance(x, (int, float))
    return (isinstance(d["chats"], dict) and isinstance(d["salt"], str) and isinstance(d.setdefault("skills", {}), dict)
            and all(isinstance(r["files"], list) and isinstance(r.setdefault("maybe", []), list) and all(len(w) == 2 and num(w[0]) and num(w[1]) for w in r["when"])
                    and all(len(w) == 3 and num(w[0]) and num(w[1]) and isinstance(w[2], list) for w in r.setdefault("open", [])) for r in d["chats"].values()))


def load():
    try:
        with open(name(), encoding="utf-8") as f:
            d = json.load(f)
        if not _whole(d):
            raise ValueError
        return d
    except FileNotFoundError:
        return {"since": time.time(), "salt": os.urandom(16).hex(), "chats": {}, "skills": {}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise Unreadable()


def entry(d, h):
    return d["chats"].setdefault(h, {"when": [], "open": [], "files": [], "maybe": []})


def change(cid, work):
    """One entry, read, changed and written in one go."""
    with LOCK:
        d = load(); back = work(d, entry(d, mark(d, cid))); K.jsave(name(), d)
        return back


def mark(d, text):
    return hashlib.sha256((d["salt"] + str(text)).encode("utf-8", "replace")).hexdigest()[:20]


def prints(d, path, st=None):
    """A file by its place and by its number on the drive: the number stays when it is renamed or moved."""
    import moveit
    st = st or os.stat(moveit.long(path))
    return [mark(d, moveit.key(path))] + ([mark(d, "%d:%d" % (st.st_dev, st.st_ino))] if st.st_ino else [])


# ---------------------------------------------------------------- while a chat works. Nothing in here may ever hold up an answer
def begin(chat):
    HERE.t = None
    _safe(_begin, chat)


def _begin(chat):
    HERE.t = time.time() - EARLY
    if chat.get("private") and not chat.get("test"):
        change(chat["id"], lambda d, r: r["when"].append([HERE.t, 0]))      # 0 = still at work. Written at once: a power cut can't lose it


def end(chat):
    _safe(_end, chat)


def _end(chat):
    t = getattr(HERE, "t", None); HERE.t = None
    if t is None or not chat.get("private") or chat.get("test"):
        return

    def work(d, r):
        if not any(w[0] == t for w in r["when"]):        # it became private on the way
            r["when"].append([t, 0])
    _safe(change, chat["id"], work)
    _behind(finish, chat["id"], t, time.time())


def turned(chat):
    """The private switch was used."""
    if chat.get("private") and not chat.get("test"):
        _safe(lambda: _behind(learn, json.loads(json.dumps(chat, default=str))))


def given(cid, private, path):
    """A file the person attached: known at once, also when the message is never sent."""
    def work():
        c = K.peek_chat(cid) if cid else None
        if private is True or c and c.get("private"):
            change(cid or "given", lambda d, r: r.update(files=sorted(set(r["files"]) | set(prints(d, path)))))
    _safe(work)


def learned(chat, skill):
    """Which chat a skill was learned from: that chat can be made private later."""
    def work():
        with LOCK:
            d = load(); l = d["skills"].setdefault(mark(d, "skill " + skill), []); h = mark(d, chat["id"])
            if h not in l:
                l.append(h); K.jsave(name(), d)
    _safe(work)


def _behind(f, *a):
    threading.Thread(target=_safe, args=(f,) + a, daemon=True).start()


def _safe(f, *a):
    try:
        return f(*a)
    except Exception as e:
        try:
            K.log("private files list: %s" % type(e).__name__)
        except Exception:
            pass


def making(same):
    """Is a picture, song or video of this chat still being made?"""
    return any(j.get("chat") and same(str(j["chat"])) and j.get("state") == "running" for j in list(K.state.get("jobs", {}).values()) if isinstance(j, dict))


def programs(same):
    """The folders in which programs of this chat are open. None = no such program."""
    import psutil
    out = None
    for p in psutil.process_iter():
        try:
            x = p.environ().get(MARK)
            if x and p.pid != os.getpid() and same(x):
                out = out or set()
                out.add(p.cwd())
        except Exception:          # another person's or Windows' own program
            pass
    return out


def finish(cid, t, done, wait=20):
    """After the answer: what the chat still makes itself belongs to it. As long as a program it started is open, that time is written down apart."""
    same = lambda x: x == cid
    while making(same):
        time.sleep(wait); done = time.time()

    def close(d, r):
        for w in r["when"]:
            if w[0] == t:
                w[1] = done + 2
    now = programs(same)
    if now is None:
        change(cid, close); note(cid)
        return
    at = done + 2
    change(cid, lambda d, r: (close(d, r), r["open"].append([at, 0, []]))); _until(lambda: mark(load(), cid), same, at, now, wait); note(cid)


def _until(entry_of, same, at, now, wait):
    """Follows open programs until the last one is closed."""
    import moveit
    shared, seen = {moveit.key(x) for x in moveit.tops()} | {moveit.key(K.HOME)}, set()          # the working folder is everybody's: being there says nothing
    while now is not None:
        new = {moveit.key(x) for x in now if x and moveit.key(x) not in shared and not moveit.too_wide(x)} - seen
        if new:
            seen |= new; _open(entry_of(), at, new, None)
        time.sleep(wait); wait = min(wait * 1.3, 90); now = programs(same)
    _open(entry_of(), at, (), time.time() + 1)


def _open(h, at, dirs, over):
    with LOCK:
        d = load()
        for w in entry(d, h)["open"]:
            if w[0] == at:
                w[2] = sorted(set(w[2]) | {mark(d, x) for x in dirs}); w[1] = over or w[1]
        K.jsave(name(), d)


def note(cid):
    """The fingerprints of all files of this chat."""
    with LOCK:
        d = load(); r = d["chats"].get(mark(d, cid))
    try:
        c = K.load_chat(cid)
    except OSError:
        c = None
    find({cid: r}, {cid: c} if c else {})


def find(rows, chats, done=False):
    """Many chats at once: the files are gone through one time. First the question for all together; only a hit is asked for each."""
    import moveit
    dirs = moveit.tops(); every, marks, one, new = Rec(None, rows.values()), moveit.Marks(list(chats.values()), dirs), {}, {i: set() for i in rows}
    with LOCK:
        d = load()
    every.d = d
    for p, made in moveit.every():
        try:
            st = os.stat(moveit.long(p))
        except OSError:
            continue
        if every.private(p, st) or marks.has(p, made):
            one = one or {i: (Rec(d, [r]), moveit.Marks([chats[i]] if i in chats else [], dirs)) for i, r in rows.items()}; f = prints(d, p, st)
            for i, (t, m) in one.items():
                if t.private(p, st) or m.has(p, made):
                    new[i].update(f)
    with LOCK:
        d = load()
        for i, r in rows.items():
            e = entry(d, mark(d, i)); have = [x[0] for x in e["when"]]
            e["when"] += [x for x in r["when"] if not any(abs(x[0] - y) < 5 for y in have)]; e["files"] = sorted(set(e["files"]) | new[i])
            if done:
                e["learned"] = True
        K.jsave(name(), d)


def add(what, paths, maybe=()):
    """Files that came from another PC as things of private chats."""
    def work(d, r):
        for kind, l in (("files", paths), ("maybe", maybe)):
            new = set(r[kind])
            for p in l:
                try:
                    new.update(prints(d, p))
                except OSError:
                    pass
            r[kind] = sorted(new)
    change("brought " + os.path.basename(what), work)


def learn(chat):
    """A private chat from before this list, or one that was made private later: its messages say when it worked."""
    learn_all([chat])


def learn_all(chats):
    find({c["id"]: {"when": worked(c), "open": [], "files": [], "maybe": []} for c in chats}, {c["id"]: c for c in chats}, True)


def worked(chat):
    """[[from, to]] of its answers, by the times of its messages."""
    ms = [m for m in chat.get("messages") or [] if isinstance(m, dict)]; at = [m["time"] for m in ms if m.get("role") == "user" and isinstance(m.get("time"), (int, float))]
    last = chat.get("updated") if isinstance(chat.get("updated"), (int, float)) else 0; when = []
    for i, a in enumerate(at):
        b = at[i + 1] if i + 1 < len(at) else max(last, a)
        when.append([a - EARLY, min(max(b, a), a + LONG) + 1])
    return when or ([[last - LONG, last + 1]] if last else [])


def wake():
    """After a start: what was at work when KryoSuite ended, and private chats that aren't in the list yet."""
    _safe(_wake)


def _wake():
    now, late = time.time(), []
    with LOCK:
        d = load(); live = {mark(d, c) for c in list(K.state.get("live", {}))}; names = {mark(d, f[:-5]): f for f in os.listdir(K.CHATS) if f.endswith(".json")}; dirty = False
        for h, r in d["chats"].items():
            for w in r["when"]:
                if not w[1] and h not in live:        # it ended in the middle: until its last word it was the chat, after that nobody knows
                    try:
                        w[1] = max(w[0], os.path.getmtime(os.path.join(K.CHATS, names[h]))) + 2
                    except (KeyError, OSError):
                        w[1] = w[0] + LONG
                    w[1] = min(w[1], now); r["open"].append([w[1], 0, []]); dirty = True
            late += [(h, w[0]) for w in r["open"] if not w[1]]
        if dirty:
            K.jsave(name(), d)
    for h, at in late:
        same = lambda x, h=h: mark(d, x) == h
        _behind(_until, lambda h=h: h, same, at, programs(same), 60)
    all_known()


def _all():
    """Private chats here and in the bin. One that can't be read counts as private."""
    import glob
    for d in (K.CHATS, os.path.join(K.DATA, "trash")):
        for f in glob.glob(os.path.join(glob.escape(d), "*.json")):
            try:
                with open(f, encoding="utf-8", errors="replace") as s:
                    raw = s.read()
            except OSError:
                continue
            cid = os.path.splitext(os.path.basename(f))[0]
            try:
                c = json.loads(raw)
                if not isinstance(c, dict) or not isinstance(c.get("messages"), list):
                    if d != K.CHATS:
                        continue
                    raise ValueError
            except ValueError:
                c = {"private": True, "messages": [{"role": "user", "content": raw}], "updated": os.path.getmtime(f)}
            if c.get("private") and not c.get("test"):
                yield dict(c, id=str(c.get("id") or cid))


def all_known():
    with LOCK:
        d = load()
        if not os.path.exists(name()):
            K.jsave(name(), d)
    new = [c for c in _all() if not d["chats"].get(mark(d, c["id"]), {}).get("learned")]
    if new:
        learn_all(new)


# ---------------------------------------------------------------- the question "Save everything" asks
class Times:
    def __init__(self, pairs):
        self.w = []; now = time.time() + 5
        for a, b in sorted((a, b or now) for a, b in pairs):
            if self.w and a <= self.w[-1][1]:
                self.w[-1][1] = max(b, self.w[-1][1])
            else:
                self.w.append([a, b])
        self.a = [x[0] for x in self.w]

    def at(self, t):
        i = bisect.bisect_right(self.a, t) - 1
        return i >= 0 and t <= self.w[i][1]

    def has(self, st):
        return bool(self.w) and (self.at(st.st_mtime) or self.at(getattr(st, "st_birthtime", st.st_ctime)))


class Rec:
    """What some entries of the list say about a file."""
    def __init__(self, d, rows):
        rows = [r for r in rows if r]
        self.d, self.when, self.open = d, Times((a, b) for r in rows for a, b in r["when"]), Times((w[0], w[1]) for r in rows for w in r["open"])
        self.dirs = [(Times([w[:2]]), set(w[2])) for r in rows for w in r["open"] if w[2]]
        self.files, self.unsure = {x for r in rows for x in r["files"]}, {x for r in rows for x in r["maybe"]}

    def private(self, path, st):
        if self.when.has(st):
            return True
        for t, marks in self.dirs:
            if t.has(st):
                import moveit
                x = os.path.dirname(moveit.key(path))
                while True:
                    if mark(self.d, x) in marks:
                        return True
                    if os.path.dirname(x) == x:
                        break
                    x = os.path.dirname(x)
        return False


class Kept(Rec):
    """All that private chats made, as far as it is known."""
    def __init__(self):
        all_known()
        with LOCK:
            d = load()
        free = set()          # chats that are there and not private any more
        for f in os.listdir(K.CHATS):
            if f.endswith(".json") and mark(d, f[:-5]) in d["chats"]:
                c = K.peek_chat(f[:-5])
                if c and not c.get("private"):
                    free.add(mark(d, f[:-5]))
        rows = {h: r for h, r in d["chats"].items() if h not in free}
        super().__init__(d, rows.values()); self.n, self.chats = len(rows), set(rows)

    def ask(self, path):
        """'private', 'maybe' or ''"""
        if not self.n:
            return ""
        try:
            import moveit
            st = os.stat(moveit.long(path)); f = prints(self.d, path, st)
        except OSError:
            return "private"
        if any(x in self.files for x in f) or self.private(path, st):
            return "private"
        return "maybe" if self.open.has(st) or any(x in self.unsure for x in f) else ""

    def skill(self, name, times):
        """A learned skill: by the chat it came from, and by its own times (it is written shortly after the answer)."""
        return any(h in self.chats for h in self.d["skills"].get(mark(self.d, "skill " + name), [])) or any(a <= t <= b + AFTER for a, b in self.when.w + self.open.w for t in times if isinstance(t, (int, float)))
