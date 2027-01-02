# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# moveit.py (0.2.19) - "Save everything" and "Bring everything back": what a person has in KryoSuite goes into ONE file and comes back from it on another PC.
# - Only what is named in here goes in. Tokens, passwords, keys, logs, trash, tool servers, model files and blocked folders never do; private chats only with their own tick.
# - Bringing back only ever adds. The whole file is checked first. The same thing = left alone, another thing with the same name = both stay.
# - Nothing from the file runs, and nothing in it can lead out of KryoSuite's folders. Full control and hands-off never come along.
# The file is an ordinary zip: KryoSuite.json (what it is), the things, list.json (size, sha256 and time of every one). Locked: see lockbox.py.
import sizes  # one way of counting GB
import filing, calendar, contextlib, datetime
import everyday, kept as kept_list, when as when_
import bisect, hashlib, hmac, io, json, os, re, shutil, sys, threading, time, urllib.parse, uuid, zipfile

FORMAT, END = 1, ".kryosave"
NAME = "Save or bring back everything"          # the button's name; web/moveit.js puts the button below an answer that says it
PARTS = ("chats", "projects", "made", "work", "settings")
try:
    import aside
    HAVE = True
except Exception:            # the app runs without it; only saving isn't possible then
    HAVE = False

    class aside:
        start = begin = end = turned = given = learned = add = staticmethod(lambda *a, **k: None)
K = None
LOCK = threading.RLock()
JOB = {"id": 0, "kind": "", "state": "idle"}      # the one job: what the page shows
_stop = threading.Event()
_seen = {}                                        # the file that was checked last and what was in it

# settings that go along; anything else (blocked folders, what is asked about, the working folder, hands-off) belongs to the PC
KEEP = ("theme", "readable", "default_model", "default_harness", "default_groups", "auto_compact_pct", "suggestions", "gui_official", "team", "voice_words", "picture_words", "show_real", "look_first", "freedom",
        "thinking", "looks", "setup_done", "read_aloud_voice", "listen_language", "lead", "file_format", "job_hours", "keep_off")
CHAT = ("id", "title", "messages", "created", "updated", "model", "harness", "kind", "groups", "thinking", "project", "private", "skills", "pinned", "plain", "summary", "summary_upto", "kept")
OURS = ("Self-improve", "Routines")               # KryoSuite's own projects: every PC has them itself
SECRET = re.compile(r"^(\.env(?!\.(example|sample|template)$)(\..*)?|.*\.(pem|key|pfx|p12|kdbx?|ppk|jks|keystore|asc|gpg)|id_(rsa|dsa|ecdsa|ed25519)(\..*)?|\.?(npmrc|pypirc|netrc|git-credentials|htpasswd)|_netrc|known_hosts|"
                    r".*(credential|passw(or|d)|passwort|kennwort).*\.(json|ya?ml|toml|txt|ini|cfg|conf|xml|csv|env|md|docx?|xlsx?)|(.*[-_. ])?(api[-_]?keys?|(access|auth|api|exec|bot|refresh)?[-_]?tokens?)\.(txt|json|ya?ml|toml|ini)|"
                    r"([\w-]*[-_.])?secrets?([-_.][\w-]*)?\.(json|ya?ml|toml|txt|ini|cfg|conf|xml|env)|owner\.json|cookies(\..*)?|login data.*|.*\.(rdp|ovpn))$", re.I)
BIG = re.compile(r"\.(gguf|safetensors|ckpt|onnx|pth?|part|ggml|kryosave)$|\.kryosave\.half$", re.I)
SKIP = {"node_modules", "venv", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".cache", "$recycle.bin", "system volume information", ".ssh", ".aws", ".gnupg", ".azure", ".kube"}
LOGS = re.compile(r"\.log(\.\d+)?$", re.I)
SIDE = re.compile(r"(^|/)(kryo\.json|[^/]+\.prompt\.json)$", re.I)          # KryoSuite's own notes beside a made thing: they name folders


class Plain(Exception):
    """An error in words anybody understands."""


class Stopped(Exception):
    pass


BROKEN = "This file is damaged or not complete, so nothing was changed. Copy it from the old PC again, or save everything there once more."
STRANGE = "This isn't a file from \u201cSave everything\u201d. Its name ends with .kryosave."
NEWER = "This file was made by a newer KryoSuite. Update KryoSuite on this PC first, then try again. Nothing was changed."
WORD = "The password doesn't fit. Nothing was changed."


def start(k):
    global K
    K = k; aside.start(k)


# ---------------------------------------------------------------- places and names
def roots():
    """name in the file -> (part, folder on this PC)"""
    at, home = K.places.at, K.HOME
    return {"my-creations": ("made", filing.ROOT), "images": ("made", at("images")), "videos": ("made", at("videos")), "voices": ("made", at("voices")), "creations": ("made", at("creations")), "music": ("made", at("music")),
            "uploads": ("work", os.path.join(home, "uploads")), "workspace": ("work", K.settings()["workspace"])}


def long(p):
    p = os.path.abspath(p)
    return p if len(p) < 240 or p.startswith("\\\\?\\") else "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def key(p):
    return os.path.normcase(os.path.abspath(p)).rstrip("\\")


def inside(p, root):
    return (key(p) + "\\").startswith(key(root) + "\\")


def real(p):
    """Where p really is: links, short names, a letter that stands for a folder and capital letters don't matter."""
    return key(re.sub(r"^\\\\\?\\(UNC\\)?", lambda m: "\\\\" if m[1] else "", os.path.realpath(p)))


def core():
    """Data, settings and logs: never in the file as files, whatever a project calls its folder."""
    return {real(x) for x in (K.DATA, K.CFG, K.places.at("logs"), os.path.dirname(K.EXEC_TOKEN_FILE)) if x}


def ours(d):
    """Is this folder KryoSuite's own, or below it? The working folder, uploads and made things aren't meant."""
    r = real(d)
    if any(inside(r, c) for c in core()):
        return True
    good = [os.path.join(K.HOME, "workspace"), os.path.join(K.HOME, "uploads")] + [K.places.at(x) for x in ("images", "videos", "voices", "creations", "music")] + [filing.ROOT]
    return any(inside(r, real(x)) for x in [K.HOME, K.places.HERE] + ([] if K.places.mine else [K.places.at()])) and not any(inside(r, real(x)) for x in good)


def never(p, seen={}):
    """The last net, asked for every single file: chats, the bin, lists, keys."""
    if os.path.basename(p).lower() in ("aside.json", "moveit-key.json"):
        return True
    d = os.path.dirname(p)
    if d not in seen:
        if len(seen) > 5000:
            seen.clear()
        seen[d] = any(inside(real(d), c) for c in core())
    return seen[d]


def too_wide(d):
    """A drive, Windows or a person's whole folder is no folder of a project."""
    e = os.environ.get
    whole = [x for x in (e("USERPROFILE"), e("PUBLIC"), K.places.at(), K.HOME, os.path.dirname(e("USERPROFILE") or "") or None, e("APPDATA"), e("LOCALAPPDATA")) if x]
    system = [x for x in (e("SYSTEMROOT"), e("PROGRAMFILES"), e("PROGRAMFILES(X86)"), e("PROGRAMDATA")) if x]
    return not os.path.isabs(d) or any(os.path.dirname(p) == p or p.endswith(":") or any(inside(real(x), p) for x in whole) or any(inside(p, real(x)) for x in system) for p in {key(d), real(d)})


def link(e):
    st = e.stat(follow_symlinks=False)
    return e.is_symlink() or bool(getattr(st, "st_file_attributes", 0) & 0x400 and getattr(st, "st_reparse_tag", 0) in (0xA0000003, 0xA000000C))


def walk(root, blocked, not_in=(), out=None):
    """[(name, path, size, time)] of a folder. Links are never followed. out counts what stays out."""
    out, got, todo, away, top = out if out is not None else {}, [], [(root, "")], {real(x) for x in not_in}, real(root)
    no = lambda why, n: out.setdefault(why, []).append((n, os.path.join(root, n.replace("/", "\\"))))
    shut = lambda p: bool(blocked) and bool(K.nogo.hit(p, blocked, stars=False))
    if not os.path.isdir(root) or shut(root) or ours(root):
        return got
    while todo:
        if _stop.is_set():
            raise Stopped()
        d, rel = todo.pop()
        try:
            rows = sorted(os.scandir(long(d)), key=lambda e: e.name)
        except OSError:
            no("held", rel); continue
        for e in rows:
            p, r = os.path.join(d, e.name), rel + e.name
            try:
                if link(e):
                    no("links", r); continue
                if e.is_dir():
                    if e.name.lower() in SKIP or os.path.exists(os.path.join(long(p), "pyvenv.cfg")):
                        no("again", r)
                    elif key(os.path.join(top, r)) in away:
                        pass
                    elif shut(p):
                        no("blocked", r)
                    else:
                        todo.append((p, r + "/"))
                    continue
                st = e.stat()
                if never(p):
                    continue
                if SECRET.search(e.name) and not SIDE.search(r) or _git_secret(p):
                    no("secret", r)
                elif BIG.search(e.name) or e.name.lower().endswith(".bin") and st.st_size > 200e6:
                    no("models", r)
                elif LOGS.search(e.name):
                    no("logs", r)
                elif shut(p):
                    no("blocked", r)
                else:
                    got.append((r, p, st.st_size, st.st_mtime))
            except OSError:
                no("held", r)
    return got


def _git_secret(p):
    """A repository's settings can hold a sign-in; its hooks are programs."""
    a = p.lower().replace("/", "\\")
    if "\\.git\\hooks\\" in a:
        return True
    if not a.endswith("\\.git\\config"):
        return False
    with open(long(p), "rb") as f:
        return bool(re.search(rb"://[^/\s]*@|extraheader|token|password|helper|fsmonitor|sshcommand", f.read(200000), re.I))


# ---------------------------------------------------------------- what there is to save
def chats():
    """-> (open ones, private ones, how many couldn't be read). One that can't be read counts as private: nobody knows."""
    import glob
    free, own, bad = [], [], 0
    for f in sorted(glob.glob(os.path.join(glob.escape(K.CHATS), "*.json"))):
        if _stop.is_set():
            raise Stopped()
        cid = os.path.splitext(os.path.basename(f))[0]
        try:
            c = K.load_chat(cid)
        except OSError:
            c = None
        if not c:
            bad += 1
        elif not c.get("test") and c.get("messages"):
            (own if c.get("private") else free).append(cid)
    return free, own, bad


def _strings(x):
    todo = [x]
    while todo:
        v = todo.pop()
        if isinstance(v, str):
            yield v
        elif isinstance(v, dict):
            todo += v.values()
        elif isinstance(v, list):
            todo += v


MEDIA = re.compile(r"\.(?:png|jpe?g|webp|gif|mp4|webm|wav|mp3|flac|ogg|glb|stl|3mf|mid)\b", re.I)


class Marks:
    """What the private chats made or were given: the files they name. Those stay out with them."""
    def __init__(self, ids, tops):
        self.jobs, self.names, self.tops, self.dirs, ends = set(), set(), [], set(), {}
        self.n = len(ids)
        for r in tops:
            ends[key(r).replace("\\", "/") + "/"] = []
        for c in ids:
            if not isinstance(c, dict):
                try:
                    c = K.load_chat(c) or {}
                except OSError:
                    raise Plain("A chat is in use right now, so nothing was saved. Try again in a moment.")
            base = [K.settings()["workspace"], (K.projects().get(c.get("project") or "") or {}).get("folder")]
            for s in _strings({k: v for k, v in c.items()}):
                if s.startswith("data:"):
                    continue
                self.jobs.update(re.findall(r"create-[0-9a-f]{12}", s))
                self.dirs.update(key(os.path.normpath(x)).replace("\\", "/").rstrip("/") + "/" for x in re.findall(r"\(folder saved at (.+?) with \d+ files? - use tools", s))      # a dropped folder: all that is in it
                for m in MEDIA.finditer(s):          # "my red castle.png" in a sentence: castle.png, red castle.png and so on, all of them
                    t = re.split(r"[\\/:*?\"<>|\r\n\t`()\[\]]", s[max(0, m.start() - 160):m.end()])[-1].lower().split(" ")
                    self.names.update(" ".join(t[-k:]) for k in range(1, min(len(t), 15) + 1))
                flat = [re.sub(r"[\\/]+", "/", x.lower()) for x in {s, urllib.parse.unquote(s)}]
                args = None
                if s[:1] == "{":
                    try:
                        args = json.loads(s)
                    except ValueError:
                        pass
                for a in _strings(args) if args is not None else ():
                    if 0 < len(a) < 300 and "\n" not in a:
                        flat += [re.sub(r"[\\/]+", "/", key(a if os.path.isabs(a) else os.path.join(b, a))) for b in base if b]
                for t in flat:
                    for r, l in ends.items():
                        i = t.find(r)
                        while i >= 0:
                            l.append(t[i + len(r):i + len(r) + 400]); i = t.find(r, i + 1)
        self.tops = [(r, sorted(set(l))) for r, l in ends.items() if l]

    def has(self, p, made=False):
        if not self.n:
            return False
        q = key(p).replace("\\", "/")
        if made and (os.path.basename(q) in self.names or any(j in q for j in re.findall(r"create-[0-9a-f]{12}", q) if j in self.jobs)):
            return True
        if any(q.startswith(x) for x in self.dirs):
            return True
        for r, l in self.tops:
            if q.startswith(r):
                rel = q[len(r):]; i = bisect.bisect_left(l, rel)
                if i < len(l) and l[i].startswith(rel) and not re.match(r"[\w-]", l[i][len(rel):len(rel) + 1]):
                    return True
        return False


def unit(root, rel):
    """What belongs together: a picture and its note, all files of one made thing."""
    m = re.match(r"(.*?create-[0-9a-f]{12})/", rel)
    if m:
        return m[1] + "/"
    d, _, n = rel.rpartition("/")
    return (d + "/" if d else "") + (n.split(".")[0] or n)


def tops():
    """All folders whose files can go in."""
    return [d for _, d in roots().values()] + [p["folder"] for n, p in K.projects().items() if n not in OURS and isinstance(p, dict) and p.get("folder")]


def every():
    """(path, is it a made thing) of every file in them and of the skills, without looking into links, copies of programs, drives and KryoSuite's own folders."""
    made, seen, skills = {key(d) for part, d in roots().values() if part == "made"}, {real(K.HOME), real(K.places.HERE)} | core(), os.path.join(K.HOME, "skills")
    for d in tops() + [skills]:
        top = real(d)
        if d != skills and (too_wide(d) or ours(d)) or top in seen:
            continue
        seen.add(top); todo = [(d, top)]
        while todo:
            x, rx = todo.pop()
            try:
                for e in os.scandir(long(x)):
                    p = os.path.join(x, e.name)
                    if link(e):
                        continue
                    if e.is_dir():
                        rp = key(os.path.join(rx, e.name))
                        if e.name.lower() not in SKIP and rp not in seen:
                            todo.append((p, rp))
                    else:
                        yield p, key(d) in made
            except OSError:
                pass


class Out:
    """What private chats made: by the list of files (aside.py) and by what the chats themselves name."""
    def __init__(self, own, dirs):
        try:
            self.kept = aside.Kept()
        except aside.Unreadable:
            raise Plain("KryoSuite's list of what private chats made can't be read, so it can't be left out. Nothing was saved. Tick \u201cPrivate chats too\u201d and lock the file with a password, or try again.")
        self.marks = Marks(own, dirs); self.n = self.kept.n + self.marks.n

    def ask(self, p, made=False):
        return "private" if self.marks.has(p, made) else self.kept.ask(p)

    def group(self, paths, made=False):
        """Things that belong together have one answer: the strictest."""
        a = {self.ask(p, made) for p in paths}
        return "private" if "private" in a else "maybe" if "maybe" in a else ""


def gather(private):
    """Everything that goes in, as a plan. Nothing is written."""
    never.__defaults__[0].clear()
    blocked = list(K.settings().get("blocked_paths") or []) + list(K.places.get("private", []) or [])
    free, own, bad = chats()
    pr = {n: p for n, p in K.projects().items() if n not in OURS and isinstance(p, dict)}
    tops = roots()
    folders = [(n, p["folder"]) for n, p in pr.items() if p.get("folder")]
    marks = Out(own, [d for _, d in tops.values()] + [f for _, f in folders])
    out, files, kept, own_files, maybe = {}, [], 0, [], {}

    def sort(part, name, groups, made=False):
        """Every group of files goes in, stays out, or waits for a look."""
        nonlocal kept
        for rows in groups:
            what = marks.group([r[1] for r in rows], made); new = [(part, name + r[0]) + tuple(r[1:]) for r in rows]
            if private:
                own_files.extend((what, f[1]) for f in new if what); files.extend(new)
            elif what == "private":
                kept += len(new)
            elif what:
                maybe[new[0][1]] = new
            else:
                files.extend(new)
    app = [K.HOME, K.places.HERE, K.DATA, K.CFG, K.places.at("logs"), os.path.dirname(K.places.HERE) if not K.places.mine else ""]
    where, wide = {}, []
    for name, (part, d) in tops.items():
        if name == "workspace" and (too_wide(d) or ours(d)) or name != "workspace" and not os.path.isdir(d):
            if name == "workspace":
                wide.append("your working folder")
            continue
        rows = walk(d, blocked, [f for _, f in folders if key(f) != key(d)] + [x for x in app if x] + [x for n, (_, x) in tops.items() if n != name and key(x) != key(d)], out)
        if name == "music":
            rows = [r for r in rows if r[0].lower() not in ("state.json", "library_tags.json")]
        if name == "my-creations":             # their notes lie in the app's data: they go along beside each thing, as before
            for r in list(rows):
                c = filing._card(r[1]); n = os.path.splitext(r[0])[0] + ".prompt.json"
                if os.path.isfile(c) and not any(x[0] == n for x in rows[-9:]):
                    rows.append((n, c, os.path.getsize(c), os.path.getmtime(c)))
        groups = {}
        for r in rows:
            groups.setdefault(unit(d, r[0]) if part == "made" else r[0], []).append(r)
        sort(part, "files/%s/" % name, groups.values(), part == "made")
        where[name] = d
    seen = {}
    for i, (n, f) in enumerate(folders):
        if key(f) in seen:
            where["project/" + n] = f; continue
        if too_wide(f) or ours(f):
            wide.append("the folder of the project " + n); continue
        if key(f) in {key(d) for _, d in tops.values()}:
            continue
        seen[key(f)] = "project-%d" % i
        sort("projects", "files/project-%d/" % i, ([r] for r in walk(f, blocked, [g for _, g in folders if key(g) != key(f) and inside(real(g), real(f))] + [x for x in app if x] + [d for _, d in tops.values()], out)))
        where["project-%d" % i] = f
    for d, n in ((os.path.join(K.HOME, "skills"), "skills/"), (K.AUTO_SKILLS_DIR, "learned/")):
        for x in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            p = os.path.join(d, x)
            if x.lower().endswith(".md") and os.path.isfile(p) and os.path.getsize(p) < 2_000_000 and not os.path.islink(p):
                st = os.stat(p)
                if n == "learned/" and marks.kept.skill(x[:-3], [st.st_mtime, (K.load_skill_index().get(x[:-3]) or {}).get("created")]):
                    if not private:
                        kept += 1; continue
                    own_files.append(("private", n + x)); files.append(("settings", n + x, p, st.st_size, st.st_mtime))
                else:
                    sort("settings", n, [[(x, p, st.st_size, st.st_mtime)]])
    for why, l in out.items():        # on the page only names that surely have nothing to do with a private chat; the rest is only counted
        out[why] = [None if not private and marks.ask(p, True) else n for n, p in l]
    return {"free": free, "own": own, "bad": bad, "projects": pr, "folders": {n: seen.get(key(f)) or next((t for t, (_, d) in tops.items() if key(d) == key(f)), None) for n, f in folders},
            "files": files, "where": where, "out": out, "kept": kept, "wide": wide, "marks": marks, "own_files": own_files, "maybe": maybe, "all": private}


def models():
    """Only names, for the list on the new PC: which version suits that PC is decided there."""
    out = {"models": [], "features": []}
    try:
        out["models"] = sorted({str(m.get("name") or m.get("label") or m["id"])[:120] for m in K.models()})
    except Exception as e:
        K.log("save everything, models: %s" % type(e).__name__)
    d = K.jload(os.path.join(K.places.get("data"), "features.json"), {}) if not K.places.mine else {}
    names = _offers()
    for i in d.get("on") or {}:
        out["features"].append({"id": str(i)[:80], "name": names.get(i) or str((d.get("mine") or {}).get(i, {}).get("name") or i)[:120]})
    return out


def _offers():
    try:
        with open(os.path.join(K.places.ROOT, "setup", "features_offers.json"), encoding="utf-8") as f:
            return {x["id"]: x["name"] for x in json.load(f)["features"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def ready():
    if not HAVE:
        raise Plain("Saving everything isn't available right now: a part of KryoSuite is missing. Install KryoSuite again over this one, everything you have stays.")


def look(private=False):
    """What would go in, counted, for the page."""
    ready()
    g = gather(private); n = {p: [0, 0] for p in PARTS}
    for f in g["files"]:
        n[f[0]][0] += 1; n[f[0]][1] += f[3]
    size = lambda c: os.path.getsize(K.chat_path(c)) if os.path.exists(K.chat_path(c)) else 0
    return {"ok": True, "parts": {"chats": [len(g["free"]), sum(map(size, g["free"]))], "projects": [len(g["projects"]), n["projects"][1], n["projects"][0]], "made": n["made"], "work": n["work"], "settings": [1, 0]},
            "private": [len(g["own"]), sum(map(size, g["own"]))], "left": _left(g), "lock": _lockbox() is not None, "place": suggest(), "maybe": sum(map(len, g["maybe"].values()))}


def unsure():
    """The list behind the button: files made while a private chat's program was open. Only the person on this PC sees it, only after a click."""
    ready(); g = gather(False)
    rows = sorted(({"id": i, "name": i.split("/")[-2] if len(l) > 1 and re.match("create-", i.split("/")[-2]) else os.path.basename(l[0][2]), "path": l[0][2], "time": max(f[4] for f in l), "size": sum(f[3] for f in l), "n": len(l)} for i, l in g["maybe"].items()), key=lambda x: -x["time"])
    return {"rows": rows[:2000], "more": max(0, len(rows) - 2000)}


def _left(g):
    """What stays out, in plain words. Names only of what the person may miss."""
    o = g["out"]

    def some(l):
        names = [x[x.find(".git/"):] if ".git/" in x else os.path.basename(x) for x in l if x][:6]; more = len(l) - len(names)
        return ", ".join(names) + (" and %d more" % more if names and more else "%d file%s" % (more, "" if more == 1 else "s") if more else "")
    say = []
    if g["bad"]:
        say.append("%d chat%s couldn't be read." % (g["bad"], "" if g["bad"] == 1 else "s"))
    if o.get("secret"):
        say.append("Files that look like passwords or keys, or could hold one: " + some(o["secret"]) + ".")
    if o.get("held"):
        say.append("In use by another program or locked by Windows: " + some(o["held"]) + ".")
    if o.get("models"):
        say.append("Big model files: " + some(o["models"]) + ".")
    if g["kept"]:
        say.append("%d file%s from private chats, or made or changed while one was answering." % (g["kept"], "" if g["kept"] == 1 else "s"))
    if g["wide"]:
        say.append("Too wide to copy, or part of KryoSuite itself: the files in " + ", ".join(g["wide"]) + ".")
    if o.get("links"):
        say.append("Links to other places aren't followed: " + some(o["links"]) + ".")
    return say


def suggest():
    d = os.path.join(os.path.expanduser("~"), "Documents")
    return os.path.join(d if os.path.isdir(d) else os.path.expanduser("~"), "KryoSuite everything %s%s" % (time.strftime("%Y-%m-%d"), END))


def _lockbox():
    try:
        import lockbox
        return lockbox if lockbox.there() else None
    except ImportError:
        return None


# ---------------------------------------------------------------- the job
def tell(**v):
    with LOCK:
        JOB.update(v)


def step(done, of, say=""):
    if _stop.is_set():
        raise Stopped()
    with LOCK:
        JOB.update(done=done, of=max(1, of), **({"say": say} if say else {}))


def run(kind, work, *a):
    """One job at a time, in its own thread."""
    with LOCK:
        if JOB["state"] == "busy":
            return {"ok": False, "error": "One thing at a time: this is still at work."}
        _stop.clear(); n = JOB["id"] + 1
        JOB.clear(); JOB.update(id=n, kind=kind, state="busy", done=0, of=1, say="Looking\u2026")

    def go():
        try:
            tell(state="done", **(work(*a) or {}))
        except Stopped:
            tell(state="stopped", error="Stopped. " + ("What is here already stays. You can start again at any time." if kind == "back" else "Nothing was changed."))
        except Exception as e:
            plain = isinstance(e, Plain)
            if not plain:
                K.log("%s: %s at line %s" % (kind, type(e).__name__, e.__traceback__ and _line(e)))       # no names of files: they can be private
            tell(state="failed", error=str(e) if plain else _why(e, kind))
    threading.Thread(target=go, daemon=True, name="moveit").start()
    return {"ok": True, "job": dict(JOB)}


def _line(e):
    t = e.__traceback__
    while t.tb_next:
        t = t.tb_next
    return t.tb_lineno


def _why(e, kind):
    after = " What is here already stays; press the button again to go on." if kind == "back" else ""
    if isinstance(e, OSError) and (e.errno == 28 or getattr(e, "winerror", 0) in (39, 112)):
        return "The drive is full. Make some room or choose another drive, then try again." + after
    if isinstance(e, PermissionError):
        return "Windows didn't allow writing there. Choose another place, then try again." + after
    if isinstance(e, OSError):
        return "The drive didn't answer. Is it still plugged in? Then try again." + after
    return "That didn't work. Please try again." + after


def free_name(p):
    b, e = os.path.splitext(p); n = 2
    while os.path.exists(long(p)):
        p = "%s (%d)%s" % (b, n, e); n += 1
    return p


# ---------------------------------------------------------------- save
def clean_chat(c):
    """Only what a chat is made of. Full control, hands-off, sign-ins of other programs and notes to itself stay behind."""
    c = {k: c[k] for k in CHAT if k in c}
    c["private"] = bool(c.get("private"))
    return c


def target(path):
    p = str(path or "").strip().strip('"')
    if not p:
        raise Plain("Choose a place for the file first.")
    p = os.path.expandvars(p)
    if not os.path.isabs(p):
        raise Plain("Choose a folder on a drive, for example E:\\.")
    if os.path.isdir(p):
        p = os.path.join(p, os.path.basename(suggest()))
    if not p.lower().endswith(END):
        p += END
    if not os.path.isdir(os.path.dirname(p)):
        raise Plain("That folder isn't there. Choose another one.")
    if K.nogo.hit(p, K.settings().get("blocked_paths") or []):
        raise Plain("That folder is blocked in Settings. Choose another one.")
    return free_name(os.path.abspath(p))


def disk(p):
    """(free bytes, how the drive is formatted, what kind of drive) of the place p."""
    import ctypes
    b, r = ctypes.create_unicode_buffer(64), os.path.splitdrive(os.path.abspath(p))[0] + "\\"
    k = ctypes.windll.kernel32
    ok = k.GetVolumeInformationW(ctypes.c_wchar_p(r), None, 0, None, None, None, b, 64)
    return shutil.disk_usage(os.path.dirname(p)).free, b.value.upper() if ok else "", {2: "stick", 4: "network", 5: "disc"}.get(k.GetDriveTypeW(ctypes.c_wchar_p(r)), "drive")


LIMIT = {"FAT32": 2 ** 32 - 1, "FAT": 2 ** 31 - 1}


def room(path, size, files=0):
    """'' = the file fits there. Else a plain sentence. Asked by the page before the start, and again at the start."""
    size = int(size * 1.01) + files * 600 + 2_000_000          # what the file itself needs around the things in it
    try:
        free, kind, what = disk(path)
    except OSError:
        return "That drive doesn't answer. Is it plugged in?"
    if what == "disc":
        return "A CD or DVD can't be written like this. Choose a USB drive or another drive."
    if size > LIMIT.get(kind, size):
        return "This drive is formatted as %s. It can't hold a file bigger than %d GB, and this one needs about %s. Choose another drive, or untick something." % (kind, 4 if kind == "FAT32" else 2, human(size))
    if free < size + 20e6:
        return "There isn't enough room there: about %s are needed, %s are free. Choose another drive, or untick something." % (human(size), human(free))
    return ""


def save(path, parts, private, word, also=()):
    ready()
    parts = [p for p in PARTS if p in (parts or PARTS)]
    if not parts:
        raise Plain("Tick at least one thing to save.")
    box = None
    if word:
        box = _lockbox()
        if not box:
            raise Plain("A password isn't possible with this KryoSuite. Save without one, or leave it.")
        if len(word) < 8:
            raise Plain("Take a password of at least 8 letters or numbers.")
    path = target(path); g = gather(private)
    also = {x for x in also or () if isinstance(x, str)}
    for i in [i for i in g["maybe"] if i in also]:          # looked at and ticked by the person
        g["files"] += g["maybe"].pop(i)
    files = [f for f in g["files"] if f[0] in parts]
    ids = (g["free"] + (g["own"] if private else [])) if "chats" in parts else []
    total = sum(f[3] for f in files) + sum(os.path.getsize(K.chat_path(c)) for c in ids if os.path.exists(K.chat_path(c))) + 1
    no = room(path, total, len(files) + len(ids))
    if no:
        raise Plain(no)
    half = path + ".half"
    if os.path.exists(half):
        half = free_name(half)
    mine = False
    try:
        with open(half, "xb") as f:
            mine = True
            _write(f, g, files, ids, parts, private, word, box, total)
            f.flush(); os.fsync(f.fileno())
        tell(say="Checking the file\u2026", done=0)
        with Bundle(half, word) as b:
            b.check()
            have = b.summary()
        path = free_name(path)
        os.rename(half, path); mine = False
    finally:
        if mine:
            try:
                os.remove(half)
            except OSError:
                pass
    return {"path": path, "size": human(os.path.getsize(path)), "have": have, "left": _left(g), "maybe": sum(map(len, g["maybe"].values())), "locked": bool(word)}


def _write(f, g, files, ids, parts, private, word, box, total):
    import about
    made, rows, done, lost = about.number() or about.built(), {}, 0, 0
    first = {"kind": "KryoSuite everything", "format": FORMAT, "made": time.time(), "version": made}
    outer = zipfile.ZipFile(f, "w", zipfile.ZIP_STORED, allowZip64=True); inner = outer; w = None
    if box:
        outer.writestr("KryoSuite.json", json.dumps(dict(first, locked=True)))
        w = box.Writer(outer, word); inner = zipfile.ZipFile(w, "w", zipfile.ZIP_STORED, allowZip64=True)
    inner.writestr("KryoSuite.json", json.dumps(first))

    def put(name, data):
        nonlocal done
        data = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8", "replace")
        i = zipfile.ZipInfo(name, time.localtime()[:6]); i.compress_type = zipfile.ZIP_DEFLATED
        inner.writestr(i, data, compresslevel=3); rows[name] = [len(data), hashlib.sha256(data).hexdigest(), 0]
    for n, cid in enumerate(ids):
        step(done, total, "Chats: %d of %d" % (n + 1, len(ids)))
        try:
            c = K.load_chat(cid)
        except OSError:
            c = None
        if not c or c.get("private") and not private:          # deleted or made private a moment ago
            lost += not c; continue
        put("chats/%s.json" % cid, clean_chat(c)); done += rows["chats/%s.json" % cid][0]
    if "projects" in parts:
        put("projects.json", {n: {"instructions": str(p.get("instructions") or ""), "folder": g["folders"].get(n), "knowledge": [x for x in p.get("knowledge") or [] if isinstance(x, str)]} for n, p in g["projects"].items()})
    if "settings" in parts:
        put("settings.json", {k: v for k, v in K.own_settings().items() if k in KEEP})
        put("models.json", models())
        put("routines.json", {i: _plan_out(r) for i, r in K.load_routines().items() if not r.get("deleted") and (private or not (r.get("like") or {}).get("private"))})
    for n, (part, name, p, size, when) in enumerate(files):
        step(done, total, "Files: %d of %d" % (n + 1, len(files)))
        if never(p):
            continue
        try:
            if not g["all"] and g["marks"].n and os.stat(long(p)).st_mtime != when:          # changed since it was counted: perhaps by a private chat
                g["kept"] += 1; continue
            s = open(long(p), "rb")
        except OSError:
            g["out"].setdefault("held", []).append(name); continue
        h, got = hashlib.sha256(), 0
        i = zipfile.ZipInfo(name, max((1980, 1, 1, 0, 0, 0), time.localtime(when)[:6]))
        i.compress_type = zipfile.ZIP_STORED if re.search(r"\.(png|jpe?g|webp|gif|mp4|webm|mp3|flac|ogg|m4a|zip|7z|docx|xlsx|pptx|glb|exe)$", name, re.I) else zipfile.ZIP_DEFLATED
        i._compresslevel = i.compress_level = 3
        with s, inner.open(i, "w", force_zip64=True) as z:
            while True:
                b = s.read(1 << 20)
                if not b:
                    break
                z.write(b); h.update(b); got += len(b); step(done + got, total)
        rows[name] = [got, h.hexdigest(), when]; done += size
    if "settings" in parts:
        put("learned.json", {k: v for k, v in K.load_skill_index().items() if "learned/%s.md" % k in rows})
    old = {"home": K.HOME, **g["where"]}
    l = {"files": rows, "old": old, "private": bool(private), "own_files": [f for w, f in g["own_files"] if f in rows and w == "private"], "unsure": [f for w, f in g["own_files"] if f in rows and w == "maybe"], "parts": parts, "lost": lost}
    inner.writestr("list.json", json.dumps(dict(l, own=seal(l, make=True)), ensure_ascii=False), zipfile.ZIP_DEFLATED)
    inner.close()
    if w:
        w.finish(); outer.close()
    g["bad"] += lost


def human(n):
    return sizes.said(n)


# ---------------------------------------------------------------- the file, read
RESERVED = re.compile(r"^(con|prn|aux|nul|conin\$|conout\$|com[0-9\u00b9\u00b2\u00b3]|lpt[0-9\u00b9\u00b2\u00b3])(\..*)?$", re.I)
FORM = re.compile(r"^(KryoSuite\.json|list\.json|projects\.json|settings\.json|models\.json|learned\.json|routines\.json|chats/[A-Za-z0-9_-]{1,80}\.json|(skills|learned)/[^/]+\.md|files/(my-creations|images|videos|voices|creations|music|uploads|workspace|project-\d{1,5})/.+)$")


def good_name(n):
    """May this name be written below one of KryoSuite's folders?"""
    if not FORM.match(n) or len(n) > 1500:
        return False
    return all(s and s not in (".", "..") and s == s.rstrip(" .") and len(s) <= 255 and not re.search(r'[\\:*?"<>|\x00-\x1f]', s) and not RESERVED.match(s) for s in n.split("/"))


def seal(rows, make=False):
    """Made by this very KryoSuite? A signature over the whole list.json: every file, where things were, and what is private, with a key that never leaves this PC. A file from any other PC, also from the person's own old one, hasn't got it."""
    f = os.path.join(K.DATA, "moveit-key.json"); k = K.jload(f, None)
    if not (isinstance(k, dict) and re.fullmatch("[0-9a-f]{64}", str(k.get("key")))):
        if not make:
            return ""
        k = {"key": os.urandom(32).hex()}; K.jsave(f, k)
    return hmac.new(bytes.fromhex(k["key"]), json.dumps(rows, sort_keys=True).encode("utf-8"), hashlib.sha256).hexdigest()


# What comes in at once from somebody else's file: plain content that nothing obeys and nothing starts. All the rest waits for the one question.
PLAIN = set(("txt csv tsv srt vtt lrc pdf epub docx xlsx pptx odt ods odp png jpg jpeg jfif webp gif bmp tif tiff heic heif avif ico psd wav mp3 flac ogg oga opus m4a aac aif aiff mid midi "
             "mp4 webm mkv mov avi m4v mpg mpeg glb stl obj ply 3mf fbx step stp usdz").split())
# settings that only change how KryoSuite looks and sounds. How it works, what it asks about and what it may do never come from another PC
COMFORT = ("theme", "readable", "looks", "setup_done", "read_aloud_voice", "listen_language", "suggestions", "file_format", "show_real", "voice_words", "picture_words", "thinking")


def plain(rel, root="", spot=""):
    """Plain content under a plain name? Asked for the name in the file and for the place it really gets."""
    names = [rel]
    if spot:
        names.append(os.path.relpath(os.path.join(os.path.realpath(long(os.path.dirname(spot))), os.path.basename(spot)), os.path.realpath(long(root))).replace("\\", "/"))
    for n in names:
        parts = n.split("/")
        if re.fullmatch(r"(cmakelists|(requirements|constraints)[^/]*)\.txt", parts[-1], re.I):          # lists other programs work through
            return False
        if any(x[:1] == "." or re.search(r"~\d", x) for x in parts) or not SIDE.search(n) and ("." not in parts[-1] or parts[-1].rsplit(".", 1)[1].lower() not in PLAIN):
            return False
    return True


class Bundle:
    def __init__(self, path, word=""):
        self.path, self.zs = path, []
        try:
            self.f = open(long(path), "rb")
        except OSError:
            raise Plain("That file can't be opened. Choose it again.")
        try:
            self._begin(word)
        except BaseException:
            self.close()
            raise

    def _zip(self, f):
        try:
            z = zipfile.ZipFile(f)
        except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError, EOFError):
            raise Plain(BROKEN)
        self.zs.append(z)
        return z

    def _json(self, name, most=200e6):
        try:
            i = self.z.getinfo(name)
            if i.file_size > most:
                raise Plain(BROKEN)
            return json.loads(self.z.read(i).decode("utf-8"))
        except KeyError:
            return None
        except (zipfile.BadZipFile, ValueError, RuntimeError, NotImplementedError, EOFError, OSError, zlib_error, RecursionError):
            raise Plain(BROKEN)

    def _begin(self, word):
        if self.f.read(4) != b"PK\x03\x04":
            raise Plain(STRANGE if self.path.lower().endswith(END) is False or os.path.getsize(self.path) else BROKEN)
        self.f.seek(0); self.z = self._zip(self.f)
        h = self._json("KryoSuite.json", 1e6)
        if not isinstance(h, dict) or h.get("kind") != "KryoSuite everything":
            raise Plain(STRANGE)
        self._newer(h); self.locked = bool(h.get("locked"))
        if self.locked:
            box = _lockbox()
            if not box:
                raise Plain("This file is locked with a password, and this KryoSuite can't open it. Update KryoSuite here first.")
            if not word:
                raise Plain("PASSWORD")
            try:
                self.z = self._zip(io.BufferedReader(box.Reader(self.z, word), 1 << 20))
            except box.Wrong:
                raise Plain(WORD)
            except (zipfile.BadZipFile, KeyError, ValueError, OSError):
                raise Plain(BROKEN)
            h = self._json("KryoSuite.json", 1e6)
            if not isinstance(h, dict):
                raise Plain(BROKEN)
            self._newer(h)
        self.head, self.list = h, self._json("list.json")
        l = self.list
        if not isinstance(l, dict) or not isinstance(l.get("files"), dict) or not isinstance(l.get("old"), dict):
            raise Plain(BROKEN)
        self.files = l["files"]; mark = seal({k: v for k, v in l.items() if k != "own"})          # a file from before 0.2.19 was signed over less: it opens, and is asked about like one from another PC
        self.own = bool(mark) and hmac.compare_digest(mark, str(l.get("own") or "").encode("ascii", "replace").decode())

    def _newer(self, h):
        if not isinstance(h.get("format"), int) or h["format"] > FORMAT:
            raise Plain(NEWER)

    def check(self):
        """Every byte, before anything is changed."""
        try:
            infos = self.z.infolist(); names = [i.filename for i in infos]
            if len(set(names)) != len(names) or set(names) != set(self.files) | {"KryoSuite.json", "list.json"}:
                raise Plain(BROKEN)
            of, done = sum(i.file_size for i in infos), 0
            for i in infos:
                if not good_name(i.filename):
                    raise Plain("This file has names in it that KryoSuite never writes, so it was left alone. Nothing was changed.")
                r = self.files.get(i.filename)
                if r is None:
                    continue
                if not (isinstance(r, list) and len(r) == 3 and isinstance(r[0], int) and isinstance(r[1], str) and isinstance(r[2], (int, float)) and r[0] == i.file_size):
                    raise Plain(BROKEN)
                h = hashlib.sha256()
                with self.z.open(i) as s:
                    for b in iter(lambda: s.read(1 << 20), b""):
                        h.update(b); done += len(b); step(done, of, "Checking the file\u2026")
                if h.hexdigest() != r[1]:
                    raise Plain(BROKEN)
        except (zipfile.BadZipFile, zlib_error, EOFError, RuntimeError, NotImplementedError, ValueError, KeyError):
            raise Plain(BROKEN)
        except Exception as e:
            if type(e).__name__ == "Wrong":
                raise Plain(BROKEN)
            raise

    def summary(self):
        """What is in it, for the page."""
        n = {p: [0, 0] for p in PARTS}; part = {k: v[0] for k, v in roots().items()}
        for f, r in self.files.items():
            top = f.split("/")[1] if f.startswith("files/") else ""
            p = part.get(top, "projects") if top else "chats" if f.startswith("chats/") else ""
            if p:
                n[p][0] += 1; n[p][1] += r[0]
        pr, m = self._json("projects.json"), self._json("models.json") or {}
        own = 0
        for f in self.files:
            if f.startswith("chats/"):
                c = self._json(f); own += isinstance(c, dict) and bool(c.get("private"))
        s = self._json("settings.json")
        return {"made": self.head.get("made"), "version": str(self.head.get("version") or "")[:60], "chats": n["chats"][0], "private": own, "projects": len(pr or {}), "names": [str(x)[:80] for x in list(pr or {})[:12]],
                "files": n["projects"][0], "things": n["made"][0], "work": n["work"][0], "settings": isinstance(s, dict), "skills": sum(f.startswith(("skills/", "learned/")) for f in self.files),
                "jobs": len(self._json("routines.json") or {}), "models": _names(m.get("models")), "features": _names([x.get("name") for x in m.get("features") or [] if isinstance(x, dict)]), "size": human(sum(r[0] for r in self.files.values()))}

    def close(self):
        for z in reversed(self.zs):
            z.close()
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


import zlib
zlib_error = zlib.error
_names = lambda l: [str(x)[:120] for x in (l if isinstance(l, list) else [])[:200]]


def open_file(path, word):
    """Check it completely, then say what is in it."""
    p = str(path or "").strip().strip('"')
    if not p or not os.path.isabs(p) or not os.path.isfile(long(p)):
        raise Plain("That file can't be found. Choose it again.")
    st = os.stat(long(p))
    with Bundle(p, word) as b:
        b.check(); s = b.summary(); now, new = K.own_settings(), b._json("settings.json") or {}
        differ = sorted(k for k, v in new.items() if k in (KEEP if b.own else COMFORT) and k != "setup_done" and _may(k, v) and k in now and now[k] != v)
    _seen.clear(); _seen.update(path=p, sig=(st.st_size, st.st_mtime_ns), word=word)
    return {"path": p, "have": s, "differ": len(differ), "locked": b.locked}


# ---------------------------------------------------------------- bring back
class Paths:
    """Old folders in a text become the new ones: \\ and /, once or doubled as in commands, also as written in an address."""
    def __init__(self, pairs):
        self.to, alts = {}, []
        for a, b in sorted({(os.path.normpath(a), os.path.normpath(b)) for a, b in pairs if a and b}, key=lambda x: -len(x[0])):
            segs = [s for s in re.split(r"[\\/]+", a) if s]
            if len(segs) < 2 or key(a) == key(b) or tuple(x.lower() for x in segs) in self.to:
                continue
            self.to[tuple(x.lower() for x in segs)] = [s for s in re.split(r"[\\/]+", b) if s], b.startswith("\\\\")
            alts.append((r"\\\\" if a.startswith("\\\\") else "") + r"(?:\\{1,4}|/|%5c|%2f)".join("(?:%s)" % "|".join(dict.fromkeys(re.escape(q) for q in (s, urllib.parse.quote(s), urllib.parse.quote(s, safe=":'()!*~"), urllib.parse.quote(s, safe="'()!*~")))) for s in segs))
        self.re = re.compile(r"(?<![\w.-])(?:%s)(?![\w-]|\.\w|%%(?!5c|2f|22|27|20)[0-9a-f]{2}| \(\d)" % "|".join(alts), re.I) if alts else None

    def text(self, t):
        if t[:1] in "{[" and self.re and "\\" in t and len(t) < 5e6:           # a step of the AI, written as JSON: umlauts can be \\u00f6 in there
            try:
                a = json.loads(t); b = self.all(a)
                return t if a == b else json.dumps(b, ensure_ascii=False)
            except (ValueError, RecursionError):
                pass
        return self.re.sub(self._one, t) if self.re and len(t) > 3 and not t.startswith("data:") else t

    def _one(self, m):
        raw = m[0]; sep = re.search(r"\\+|/|%5c|%2f", raw.lstrip("\\"), re.I)[0]; segs = [s for s in re.split(r"[\\/]+|%5c|%2f", raw, flags=re.I) if s]
        new, net = self.to.get(tuple(s.lower() for s in segs)) or self.to.get(tuple(urllib.parse.unquote(s).lower() for s in segs)) or (None, 0)
        if not new:
            return raw
        if "%" in raw:
            new = [urllib.parse.quote(s, safe="'()!*~" if "%3a" in raw.lower() else ":'()!*~") for s in new]
        return (sep * 2 if net else "") + sep.join(new)

    def all(self, x):
        if isinstance(x, str):
            return self.text(x)
        if isinstance(x, list):
            return [self.all(v) for v in x]
        if isinstance(x, dict):
            return {k: self.all(v) for k, v in x.items()}
        return x


def _may(k, v):
    if k == "readable":
        return isinstance(v, dict) and set(v) <= {"size", "strong"} and isinstance(v.get("strong", True), bool) and (type(v.get("size", 100)) is int and v.get("size", 100) in (90, 100, 110, 125, 150, 175, 200))
    if k in ("looks", "setup_done"):
        return isinstance(v, dict) and len(v) < 50 and all(isinstance(a, str) and isinstance(b, (str, bool, int, float)) and len(str(b)) < 200 for a, b in v.items())
    if k == "default_groups":
        return isinstance(v, list) and all(x in ("studio", "files", "browser") for x in v)        # hands on the PC are switched on by the person, on each PC
    if k == "keep_off":          # 0.2.24: what the person said "Keep off" to stays off on their new PC, too
        import switches
        return isinstance(v, list) and len(v) <= 1 + len(switches.NAMES) and all(isinstance(x, str) and (x in switches.NAMES or x == "desk") for x in v)
    return k in KEEP and isinstance(v, (str, bool, int, float)) and len(str(v)) < 300 and K._fits(k, v)


def _same(p, r):
    try:
        if os.path.getsize(long(p)) != r[0]:
            return False
        h = hashlib.sha256()
        with open(long(p), "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest() == r[1]
    except OSError:
        return False


def _stays(d, room):
    if not inside(real(d), real(room)):         # a link in the way leads somewhere else
        raise Plain("One of KryoSuite's folders is a link to another place, so nothing was put there.")


def _put(p, src, when, room):
    """A new file, whole or not at all. Never over an old one."""
    q, home = long(p), os.path.dirname(os.path.abspath(p)); there = home
    while not os.path.lexists(long(there)) and os.path.dirname(there) != there:
        there = os.path.dirname(there)
    if inside(there, room):          # before the first folder is made, and once more after
        _stays(there, room)
    os.makedirs(long(home), exist_ok=True); _stays(home, room)
    tmp = os.path.join(os.path.dirname(q), ".kryo-%s.half" % uuid.uuid4().hex[:12])
    try:
        with open(tmp, "xb") as f:
            shutil.copyfileobj(src, f, 1 << 20)
        if when > 0:
            try:
                os.utime(tmp, (when, when))
            except (OSError, OverflowError, ValueError):
                pass
        os.rename(tmp, q)            # fails when something has come there meanwhile
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def folder_name(n):
    n = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", str(n)).strip(" .")[:60].strip(" .") or "Project"
    return "_" + n if RESERVED.match(n) else n


# What tells the AI what to do or can start programs waits in data\\waiting until the person has said yes. Nothing reads it there.
def _wait():
    d = os.path.join(K.DATA, "waiting"); os.makedirs(d, exist_ok=True)
    return d, os.path.join(d, "list.json")


class Hold:
    """What waits. The list is written once in a while and at the end: many small files would take forever otherwise."""
    def __init__(self):
        self.d, self.f = _wait(); self.l, self.n = K.jload(self.f, {}), 0

    def add(self, kind, row, src=None):
        """One more thing that waits. The same thing never waits twice."""
        i = hashlib.sha256(json.dumps([kind, {k: v for k, v in row.items() if k != "private"}], sort_keys=True, ensure_ascii=False).encode("utf-8", "replace")).hexdigest()[:24]
        if src is not None and not (i in self.l and os.path.exists(os.path.join(self.d, i + ".bin"))):
            spot = os.path.join(self.d, i + ".bin")
            if not os.path.exists(spot):
                _put(spot, src, 0, self.d)
        self.l[i] = dict(row, kind=kind); self.n += 1
        if self.n % 500 == 0:
            self.save()

    def save(self):
        if self.n:
            K.jsave(self.f, self.l)


def waiting():
    """How many of each kind wait, for the page."""
    f = os.path.join(K.DATA, "waiting", "list.json")
    return _count(K.jload(f, {}) if os.path.exists(f) else {})


def _count(l):
    n = {}
    for x in l.values():
        n[x.get("kind")] = n.get(x.get("kind"), 0) + 1
    return n


def switch_on():
    """The person said yes: everything that waits goes to its place. What is there already stays as it is."""
    d, f = _wait(); l, n, gone, brought = K.jload(f, {}), 0, [], {"private": [], "unsure": []}

    def tidy():          # first what is private, then the list, then the copies: stopped in between, nothing is lost and nothing private is forgotten
        for w, ps in brought.items():
            if ps:
                aside.add("later", ps if w == "private" else (), ps if w == "unsure" else ())
            ps.clear()
        K.jsave(f, l)
        for b in gone:
            try:
                os.remove(b)
            except OSError:
                pass
        gone.clear()
    try:
        return _switch(d, l, gone, brought, tidy)
    finally:
        tidy()


# ---------------------------------------------------------------- plans and reminders
def _plan_out(r):
    out = {k: r.get(k) for k in ("name", "prompt", "schedule_text", "missed", "created", "enabled")}
    out.update(schedule=r.get("schedule") or K.parse_schedule(r.get("schedule_text") or "@daily"), plan=bool(r.get("plan")), h12=bool(r.get("h12")), kind="remind" if r.get("kind") == "remind" else "job", over=bool(r.get("over")))
    return dict(out, like={k: v for k, v in (r.get("like") or {}).items() if k in ("private", "project", "model", "groups", "thinking")})


def _time_in(s):
    """The time of a plan from a file: exactly the kinds when.py knows, with sane values, else None. Nothing is repaired and nothing guessed."""
    whole = lambda x, a, b: type(x) is int and a <= x <= b
    each = lambda l, most, f: isinstance(l, list) and 1 <= len(l) <= most and all(f(x) for x in l) and len(set(l)) == len(l)
    try:
        if not isinstance(s, dict):
            return None
        s = {k: v for k, v in s.items() if k != "guess"}; kind = s.get("kind")
        if kind == "every":
            good = set(s) == {"kind", "minutes"} and whole(s["minutes"], 1, 1440 * 999)
        elif kind == "once":
            good = set(s) == {"kind", "at"} and isinstance(s["at"], str) and bool(re.fullmatch(r"20\d\d-\d\d-\d\dT\d\d:\d\d", s["at"], re.A)) and datetime.datetime.fromisoformat(s["at"]).timestamp() > 0
        elif kind == "times":
            days, dom, step = s.get("days"), s.get("dom"), s.get("step")
            good = set(s) <= {"kind", "times", "days", "clock", "dom", "month", "nth", "step", "of", "from"} and each(s.get("times"), 48, lambda x: isinstance(x, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", x, re.A)) and isinstance(s.get("clock", True), bool)
            good = good and (days is None or each(days, 7, lambda x: whole(x, 0, 6))) and ("dom" not in s or each(dom, 32, lambda x: x == -1 and type(x) is int or whole(x, 1, 31)) and days is None)
            good = good and ("nth" not in s or type(s["nth"]) is int and s["nth"] in (-1, 1, 2, 3, 4) and bool(days) and not {"dom", "month", "step"} & set(s))
            good = good and ("month" not in s or whole(s["month"], 1, 12) and bool(dom) and len(dom) == 1 and 1 <= dom[0] <= calendar.monthrange(2024, s["month"])[1] and "step" not in s)
            if good and {"step", "of", "from"} & set(s):
                good = {"step", "of", "from"} <= set(s) and whole(step, 1, 999) and s["of"] in ("day", "week", "month") and isinstance(s["from"], str) and bool(re.fullmatch(r"20\d\d-\d\d-\d\d", s["from"], re.A)) and bool(datetime.date.fromisoformat(s["from"])) and bool(dom) == (s["of"] == "month") and (s["of"] != "week" or bool(days))
            good = good and when_.next_time(s, time.time()) > 0
        else:
            good = False
        return s if good and when_.say(s) and when_.say(s, True) else None
    except (ValueError, TypeError, KeyError, OverflowError, OSError):
        return None


# From files before 0.2.19 only a sentence comes. These are the ones the reader of that time surely understood, whole; "to", "except", "31st" and "once" aren't among them
_OLD = re.compile(r"(?i)\s*(?:@?(?:hourly|daily|weekly)|@?every\s+(?:half\s+(?:an\s+)?hour|hour|minute|\d{1,5}\s*(?:m|mins?|minutes?|h|hrs?|hours?|d|days?)?)|(?:(?:every\s*day|every|daily|weekly|week|day|on|and|at\s+(?:[01]?\d|2[0-3])(?![\d:])(?!\s*[ap]m)|at|(?:[01]?\d|2[0-3]):[0-5]\d(?!\s*[ap]m)|(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s*[ap]m|noon|midnight|mornings?|evenings?|nights?|weekdays?|workdays?|weekends?|(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:days?)?)(?![a-z0-9])[\s,;&]*)+)\s*")


def _plan_in(r, called, known):
    """-> what goes into the list. A time that isn't sure: kind "unread", it can't run or be switched on, only be typed anew."""
    text = str(r.get("schedule_text") or "")[:100]; s = None
    if "schedule" in r:
        s = _time_in(r["schedule"])
    elif _OLD.fullmatch(text or "@daily"):          # a file from before 0.2.19: there the sentence was all there was
        old = K.parse_schedule(text or "@daily"); s = None if old.get("guess") else _time_in(old)
    like, have = {}, r.get("like") if isinstance(r.get("like"), dict) else {}
    if have.get("private") not in (None, False):
        like["private"] = True
    if isinstance(have.get("project"), str) and called.get(have["project"]):
        like["project"] = called[have["project"]]
    if isinstance(have.get("model"), str) and have["model"] in known:
        like["model"] = have["model"]
    if isinstance(have.get("groups"), list) and _may("default_groups", have["groups"]):
        like["groups"] = have["groups"][:3]
    if isinstance(have.get("thinking"), str) and _may("thinking", have["thinking"]):
        like["thinking"] = have["thinking"]
    plan = r.get("plan") is True; t = when_.next_time(s, time.time()) if s else 0
    return dict({"name": str(r.get("name") or "")[:80], "schedule_text": text or "@daily", "schedule": s or {"kind": "unread", "said": text}, "enabled": False, "missed": r["missed"] if r.get("missed") in ("run", "skip") else "skip", "created": time.time(), "next_run": t, "history": []}, **({"over": True} if s and s["kind"] == "once" and not t else {}),
                **({"plan": True, "kind": "remind" if r.get("kind") == "remind" else "job", "h12": r.get("h12") is True, "like": like} if plan else {}))


@contextlib.contextmanager
def _plans():
    """The list of plans, with everyday's own lock: its clock doesn't write in between. Held by another program: that is not "none"."""
    for n in range(20):
        try:
            everyday._read()
            break
        except OSError:
            if n == 19:
                raise Plain("Another program is using the list of your plans right now. What is back already stays. Please try again.")
            time.sleep(.25)
    with everyday.book() as rts:
        yield rts


def _switch(d, l, gone, brought, tidy):
    n = skipped = 0
    for i, x in list(l.items()):
        step(n, len(l), "Switching on\u2026"); kind, blob = x["kind"], os.path.join(d, i + ".bin")
        if kind == "job":
            with _plans() as rts:
                r = rts.get(x["id"]); t = when_.next_time(r["schedule"], time.time()) if r and not r.get("deleted") and isinstance(r.get("schedule"), dict) else 0
                if t:                        # else its one time is over by now: it stays off
                    r["enabled"], r["next_run"] = True, t
            everyday.WAKE.set()
        elif kind == "project":
            with K._CFG_LOCK:
                now = K.projects(); r = now.get(x["name"])
                if isinstance(r, dict):
                    if not r.get("instructions"):
                        r["instructions"] = x["instructions"]
                    elif x["instructions"] and x["instructions"] not in r["instructions"]:
                        r["instructions"] += "\n\n" + x["instructions"]
                    r["knowledge"] = (r.get("knowledge") or []) + [k for k in x["knowledge"] if k not in (r.get("knowledge") or [])]
                    K.jsave(os.path.join(K.CFG, "projects.json"), now)
        else:
            if kind == "tool":
                spot, room_ = x["to"], x["root"]
                if K.nogo.hit(spot, K.settings().get("blocked_paths") or []):
                    skipped += 1; continue
            else:
                room_ = os.path.join(K.HOME, "skills") if kind == "skill" else K.AUTO_SKILLS_DIR; spot = os.path.join(room_, x["name"] + ".md")
            if not _same(spot, x["is"]):
                spot = free_name(spot)
                try:
                    with open(blob, "rb") as s:
                        _put(spot, s, x.get("time") or 0, room_)
                except (Plain, FileNotFoundError):          # a link is in the way of this one: it goes on waiting, the others don't
                    skipped += 1; continue
            if kind == "learned" and x.get("row"):
                idx = K.load_skill_index(); idx.setdefault(os.path.basename(spot)[:-3], x["row"]); K.save_skill_index(idx)
            if x.get("private") in brought:
                brought[x["private"]].append(spot)
        l.pop(i); n += 1; gone.append(blob)
        if n % 500 == 0:
            tidy()
    return {"on": n, "skipped": skipped}


def back(path, word, replace):
    p = str(path or "")
    try:
        st = os.stat(long(p))
    except OSError:
        raise Plain("That file can't be found. Choose it again.")
    ready()
    with Bundle(p, word) as b:
        if (_seen.get("path"), _seen.get("sig"), _seen.get("word")) != (p, (st.st_size, st.st_mtime_ns), word):
            b.check()
        b.wait = Hold()
        try:
            return _back(b, replace)
        finally:
            b.wait.save()


def _back(b, replace):
    new, old, n = roots(), b.list["old"], {"files": 0, "same": 0, "both": 0, "chats": 0, "projects": 0, "settings": 0, "skills": 0, "jobs": 0, "unread": [], "over": []}
    blocked, home = K.settings().get("blocked_paths") or [], os.path.join(K.HOME, "workspace")
    there = {t: d for t, (_, d) in new.items()}
    if too_wide(there["workspace"]) or ours(there["workspace"]) or K.nogo.hit(there["workspace"], blocked):
        there["workspace"] = home
    # 1. room, on every drive that gets something
    need = {}
    for f, r in b.files.items():
        d = there.get(f.split("/")[1], home) if f.startswith("files/") else K.DATA
        if f.startswith("files/") and not b.own and not plain(f.split("/", 2)[2]):
            d = K.DATA          # it waits there first
        v = os.path.splitdrive(os.path.abspath(d))[0]; need[v] = need.get(v, 0) + r[0]
    for v, x in need.items():
        if shutil.disk_usage(v + "\\").free < x + 200e6:
            raise Plain("There isn't enough room on drive %s: %s are needed. Make some room, then try again. Nothing was changed." % (v, human(x + 200e6)))
    of, done = sum(r[0] for r in b.files.values()), 0

    # 2. projects: where will each one be?
    pr, now = b._json("projects.json") or {}, K.projects()
    pr = {str(k).strip()[:120]: v for k, v in pr.items() if isinstance(v, dict) and str(k).strip() and k not in OURS} if isinstance(pr, dict) else {}
    tops = {}
    for f in b.files:
        if f.startswith("files/"):
            t, rel = f[6:].split("/", 1); tops.setdefault(t, []).append(rel)
    for name, v in pr.items():
        t = v.get("folder") if isinstance(v.get("folder"), str) else None
        if t and t.startswith("project-") and t not in there and t in old:
            own = (now.get(name) or {}).get("folder") if isinstance(now.get(name), dict) else ""
            if own and isinstance(old[t], str) and key(own) == key(old[t]) and not too_wide(own) and not ours(own) and not K.nogo.hit(own, blocked):        # the same project in the same folder on this very PC: back to where it was
                there[t] = own; continue
            base = os.path.join(home, folder_name(name)); k = 1; d = base
            while os.path.exists(long(d)) and any(os.path.exists(long(os.path.join(d, x.replace("/", "\\")))) and not _same(os.path.join(d, x.replace("/", "\\")), b.files["files/%s/%s" % (t, x)]) for x in tops.get(t, ())) or key(d) in {key(x) for x in there.values()}:
                k += 1; d = "%s (%d)" % (base, k)
            there[t] = d
            if k > 1:
                n["both"] += 1
    for t in tops:
        there.setdefault(t, os.path.join(home, "From the old PC", folder_name(t)))

    # 3. files. What belongs together gets the same new name
    pairs = [(old[t], d) for t, d in there.items() if isinstance(old.get(t), str)]
    pairs += [(old["home"], K.HOME)] if isinstance(old.get("home"), str) else []
    notes, taken = [], {}; which = {w: {x for x in (b.list.get(k) if isinstance(b.list.get(k), list) else []) if isinstance(x, str)} for w, k in (("private", "own_files"), ("unsure", "unsure"))}
    of_private = lambda f: next((w for w in which if f in which[w]), "")
    for t, rels in tops.items():
        root = there[t]; units = {}
        if K.nogo.hit(root, blocked):
            raise Plain("The folder %s is blocked in Settings, so nothing can be put there. Take it off the list first." % root)
        for rel in rels:
            units.setdefault(rel if t.startswith(("project-", "workspace", "uploads")) else unit(root, rel), []).append(rel)
        for u, rs in units.items():
            main = [r for r in rs if not SIDE.search(r)] or rs; k = 1
            while True:
                def name(r, k=k):
                    if k == 1:
                        return r
                    if u.endswith("/"):
                        return u[:-1] + "-%d/" % k + r[len(u):]
                    d, _, x = r.rpartition("/"); s, dot, e = x.partition(".") if u != r else (os.path.splitext(x)[0], "", os.path.splitext(x)[1])
                    return (d + "/" if d else "") + "%s (%d)%s%s" % (s, k, dot, e)
                spots = {r: os.path.join(root, name(r).replace("/", "\\")) for r in rs}
                if all((not os.path.lexists(long(spots[r])) or _same(spots[r], b.files["files/%s/%s" % (t, r)]) or SIDE.search(r) and len(rs) > 1) and key(spots[r]) not in taken for r in main):
                    break
                k += 1
            n["both"] += k > 1
            for r in rs:
                f, spot = "files/%s/%s" % (t, r), spots[r]; taken[key(spot)] = 1; taken[f] = spot
                if k > 1 and isinstance(old.get(t), str):
                    pairs.append((os.path.join(old[t], r), spot))
                if SIDE.search(r) and (b.own or plain(r, root, spot)):
                    notes.append((f, spot, root)); continue
                step(done, of, "Files\u2026"); done += b.files[f][0]
                if not b.own and not os.path.lexists(long(spot)) and not plain(r, root, spot):
                    with b.z.open(f) as s:
                        b.wait.add("tool", {"to": spot, "root": root, "is": b.files[f][:2], "time": b.files[f][2], "private": of_private(f)}, s)
                    continue
                if os.path.lexists(long(spot)):
                    n["same"] += 1; continue
                with b.z.open(f) as s:
                    _put(spot, s, b.files[f][2], root)
                n["files"] += 1
    paths = Paths(pairs)
    for f, spot, root in notes:
        if os.path.lexists(long(spot)):
            continue
        try:
            d = json.dumps(paths.all(json.loads(b.z.read(f).decode("utf-8"))), ensure_ascii=False, indent=1).encode("utf-8")
        except (ValueError, RecursionError):
            d = b.z.read(f)
        _put(spot, io.BytesIO(d), b.files[f][2], root)

    mine = {w: [taken[f] for f in l if f in taken] for w, l in which.items()}
    if mine["private"] or mine["unsure"]:          # things of private chats stay known as that here too
        aside.add(b.path, mine["private"], mine["unsure"])

    # 4. projects
    step(done, of, "Projects\u2026"); called = {}
    with K._CFG_LOCK:
        now = K.projects(); low = {x.casefold(): x for x in now}
        for name, v in pr.items():
            t = v.get("folder"); row = {"instructions": paths.text(str(v.get("instructions") or ""))[:200000], "folder": there.get(t, "") if isinstance(t, str) else "", "knowledge": [paths.text(x) for x in v.get("knowledge") or [] if isinstance(x, str)][:200]}
            row["knowledge"] = [x for x in row["knowledge"] if any(inside(x, d) for d in list(there.values()) + [K.HOME]) and not inside(x, K.DATA) and not inside(x, K.CFG)]        # only files that came along: no other file of this PC gets into a chat
            to, k = name, 1
            whole = row
            if not b.own and (row["instructions"] or row["knowledge"]):
                row = dict(row, instructions="", knowledge=[])
            alike = lambda o, row=row: isinstance(o, dict) and str(o.get("instructions") or "") == row["instructions"] and (not row["folder"] or key(o.get("folder") or "") == key(row["folder"]))
            while to.casefold() in low and not alike(now[low[to.casefold()]]) and not alike(now[low[to.casefold()]], whole):
                k += 1; to = "%s (%d)" % (name, k)
            called[name] = low.get(to.casefold(), to)
            if row is not whole and not (to.casefold() in low and alike(now[low[to.casefold()]], whole)):
                b.wait.add("project", {"name": called[name], "instructions": whole["instructions"], "knowledge": whole["knowledge"]})
            if to.casefold() not in low:
                now[to] = row; low[to.casefold()] = to; n["projects"] += 1; n["both"] += k > 1
        if n["projects"]:
            K.jsave(os.path.join(K.CFG, "projects.json"), now)

    # 5. skills, scheduled jobs, settings
    skills = _skills(b, n)
    jobs = b._json("routines.json") or {}
    if isinstance(jobs, dict) and jobs:
        try:
            models_ = {m["id"] for m in K.models()}
        except Exception:
            models_ = set()
        have, fresh = K.load_routines(), {}
        for i, r in jobs.items():
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", str(i)) or not isinstance(r, dict) or not isinstance(r.get("prompt"), str):
                continue
            if i in have:
                if have[i].get("prompt") == paths.text(r["prompt"]):
                    continue
                i = "rt" + hashlib.sha256((i + r["prompt"]).encode("utf-8", "replace")).hexdigest()[:10]
                if i in have:
                    continue
            row = fresh[i] = dict(_plan_in(r, called, models_), prompt=paths.text(r["prompt"])[:20000]); name = "a private one" if (row.get("like") or {}).get("private") else row["name"] or row["prompt"][:60]
            if row["schedule"]["kind"] == "unread":
                n["unread"].append(name)
            elif not row["next_run"]:
                r.get("over") is True or n["over"].append(name)
            elif r.get("enabled") is True:
                b.wait.add("job", {"id": i})
        if fresh:
            with _plans() as rts:
                for i, row in fresh.items():
                    rts.setdefault(i, row)
        n["jobs"] = len(fresh)
    known = set()
    try:
        known = {m["id"] for m in K.models()}
    except Exception:
        pass
    want = b._json("settings.json") or {}
    if isinstance(want, dict):
        with K._SETTINGS_LOCK:
            s = K.own_settings(); was = json.dumps(s, sort_keys=True)
            for k, v in want.items():
                if not _may(k, v) or not b.own and k not in COMFORT or k == "default_model" and v not in known or k == "read_aloud_voice" and not replace and k in s:
                    continue
                if isinstance(v, dict):
                    s[k] = dict(s.get(k) or {}, **v) if replace else dict(v, **(s.get(k) if isinstance(s.get(k), dict) else {}))
                elif replace or k not in s:
                    s[k] = v
            if json.dumps(s, sort_keys=True) != was:
                f = os.path.join(K.CFG, "settings.json")
                if os.path.exists(f):
                    shutil.copy2(f, free_name(os.path.join(K.CFG, "settings-before-%s.json" % time.strftime("%Y%m%d-%H%M%S"))))
                K.jsave(f, s); n["settings"] = 1

    # 6. chats, last: what they point to is there now
    usual = K.settings()["default_model"]; ids = [f for f in b.files if f.startswith("chats/")]
    for i, f in enumerate(ids):
        step(done, of, "Chats: %d of %d" % (i + 1, len(ids))); done += b.files[f][0]
        c = b._json(f); cid = f[6:-5]
        if not isinstance(c, dict) or not isinstance(c.get("messages"), list):
            continue
        c = clean_chat(paths.all({k: v for k, v in c.items() if k in CHAT}))
        c["messages"] = [m for m in c["messages"] if K._whole(m) and m["role"] in ("user", "assistant", "tool")]          # nothing that gives the AI orders of its own
        if not c["messages"]:
            continue
        for x in ("created", "updated"):
            c[x] = float(c[x]) if isinstance(c.get(x), (int, float)) and 0 < c[x] < time.time() + 86400 else time.time()
        c["id"], c["title"] = cid, str(c.get("title") or "")[:300]
        c["harness"] = c["harness"] if c.get("harness") in ("direct", "claude", "opencode") else "direct"
        c["kind"] = c["kind"] if isinstance(c.get("kind"), str) and len(c["kind"]) < 30 else "chat"
        c["model"] = c["model"] if c.get("model") in known else usual
        c["groups"] = [x for x in c.get("groups") or [] if x in ("studio", "files", "browser")] if isinstance(c.get("groups"), list) else ["studio", "files"]
        c["skills"] = [skills.get(x, x) for x in c.get("skills") or [] if isinstance(x, str) and re.fullmatch(r"[\w\- ]+", x)] if isinstance(c.get("skills"), list) else []
        c["project"] = called.get(c.get("project")) if isinstance(c.get("project"), str) else None
        if not isinstance(c.get("summary_upto", 0), int) or not isinstance(c.get("summary", ""), str):
            c.pop("summary", None); c.pop("summary_upto", None)
        kept_list.clean(c)
        n["chats"] += _chat(c, n)
    left = b._json("models.json") or {}
    here = {"models": [], "features": []}
    try:
        here = models()
    except Exception:
        pass
    got = {x["id"] for x in here["features"]}
    miss = [str(x.get("name"))[:120] for x in left.get("features") or [] if isinstance(x, dict) and x.get("id") not in got][:100]
    gone = [m for m in _names(left.get("models")) if m not in here["models"]]
    K.jsave(os.path.join(K.DATA, "from-the-old-pc.json"), {"time": time.time(), "models": gone, "features": miss})
    return {"n": n, "models": gone, "features": miss, "off": _count(b.wait.l), "own": b.own}


def _chat(c, n):
    """1 = came in. There already, or grown since = left alone; another chat with the same number = both stay."""
    plain = lambda m: json.dumps([[x.get("role"), x.get("content")] for x in m], ensure_ascii=False)
    for cid in (c["id"], hashlib.sha256(("moved " + c["id"]).encode()).hexdigest()[:12]):
        with K.chat_lock(cid):
            try:
                old = K.load_chat(cid)
            except OSError:
                raise Plain("Another program is using a chat right now. What is here already stays; press the button again to go on.")
            if old is None and os.path.exists(K.chat_path(cid)):
                continue
            if old is None:
                n["both"] += cid != c["id"]
                K.jsave(K.chat_path(cid), dict(c, id=cid))
                K.state.setdefault("deleted", set()).discard(cid)
                return 1
            have, new = old.get("messages") or [], c["messages"]
            if len(have) >= len(new) and plain(have[:len(new)]) == plain(new):
                return 0
    return _third(c, n)


def _third(c, n):
    """Both the chat and its first copy were written in: a copy named after its content, so the same file never makes two."""
    cid = hashlib.sha256((c["id"] + json.dumps(c["messages"], sort_keys=True)).encode("utf-8", "replace")).hexdigest()[:12]
    with K.chat_lock(cid):
        if os.path.exists(K.chat_path(cid)):
            return 0
        K.jsave(K.chat_path(cid), dict(c, id=cid)); n["both"] += 1
        return 1


def _skills(b, n):
    called, idx, rows = {}, K.load_skill_index(), b._json("learned.json") or {}
    was = len(idx)
    for f in b.files:
        top, _, x = f.partition("/")
        if top not in ("skills", "learned") or b.files[f][0] > 2_000_000:
            continue
        name = re.sub(r"[^\w\- ]", "", x[:-3]).strip()[:80]; d = os.path.join(K.HOME, "skills") if top == "skills" else K.AUTO_SKILLS_DIR
        if not name:
            continue
        to, k = name, 1
        while os.path.exists(os.path.join(d, to + ".md")) and not _same(os.path.join(d, to + ".md"), b.files[f]):
            k += 1; to = "%s %d" % (name, k)
        if top == "skills":
            called[name] = to
        if os.path.exists(os.path.join(d, to + ".md")):
            continue
        r, row = rows.get(x[:-3]) if isinstance(rows, dict) else None, None
        if top == "learned" and isinstance(r, dict):
            row = {"title": str(r.get("title") or to)[:200], "triggers": [str(t)[:200] for t in r.get("triggers") or [] if isinstance(t, str)][:40] if isinstance(r.get("triggers"), list) else [], "enabled": r.get("enabled") is not False,
                   **{q: r[q] for q in ("created", "last_used", "uses", "wins", "fails") if isinstance(r.get(q), (int, float))}}
        data = b.z.read(f)
        if not b.own:
            b.wait.add("skill" if top == "skills" else "learned", {"name": to, "is": b.files[f][:2], "row": row, "private": "private" if f in (b.list.get("own_files") or []) else "unsure" if f in (b.list.get("unsure") or []) else ""}, io.BytesIO(data)); continue
        _put(os.path.join(d, to + ".md"), io.BytesIO(data), 0, d); n["skills"] += 1; n["both"] += k > 1
        if row:
            idx[to] = row
        for w, k in (("private", "own_files"), ("unsure", "unsure")):
            if f in (b.list.get(k) or []):
                aside.add(b.path, [os.path.join(d, to + ".md")] if w == "private" else (), [os.path.join(d, to + ".md")] if w == "unsure" else ())
    if len(idx) != was:
        K.save_skill_index(idx)
    return called


# ---------------------------------------------------------------- the page and the chat
def pick(kind):
    """Windows' own window for choosing a file, in a program of its own: whatever hangs in there never holds up KryoSuite."""
    import ctypes, subprocess
    u = ctypes.windll.user32; u.GetForegroundWindow.restype = ctypes.c_void_p
    r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--pick", kind, suggest(), str(u.GetForegroundWindow() or 0)], capture_output=True, timeout=1800, creationflags=0x08000000)
    try:
        return str(json.loads(r.stdout.decode("ascii"))["path"])
    except (ValueError, KeyError):
        raise Plain("Windows' window for choosing didn't open. Type the place into the field instead.")


def _pick(kind, first, owner):
    import ctypes
    from ctypes import wintypes as w

    class Ofn(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("owner", w.HWND), ("inst", w.HINSTANCE), ("filter", w.LPCWSTR), ("custom", w.LPWSTR), ("ncustom", w.DWORD), ("index", w.DWORD), ("file", w.LPWSTR), ("nfile", w.DWORD), ("title", w.LPWSTR), ("ntitle", w.DWORD),
                    ("dir", w.LPCWSTR), ("caption", w.LPCWSTR), ("flags", w.DWORD), ("off", w.WORD), ("ext", w.WORD), ("defext", w.LPCWSTR), ("data", w.LPARAM), ("hook", ctypes.c_void_p), ("tmpl", w.LPCWSTR), ("res", ctypes.c_void_p), ("res2", w.DWORD), ("flagsex", w.DWORD)]
    ctypes.windll.ole32.CoInitializeEx(None, 2)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    buf = ctypes.create_unicode_buffer(os.path.basename(first) if kind == "save" else "", 32768)
    o = Ofn(size=ctypes.sizeof(Ofn), owner=owner or None, filter="KryoSuite file (*%s)\0*%s\0" % (END, END), index=1, file=ctypes.cast(buf, w.LPWSTR), nfile=32768, dir=os.path.dirname(first),
            caption="Where should the file go?" if kind == "save" else "Choose the file from the old PC", flags=0x80000 | 0x8 | 0x4 | 0x800 | (0 if kind == "save" else 0x1000), defext=END[1:])
    f = ctypes.windll.comdlg32.GetSaveFileNameW if kind == "save" else ctypes.windll.comdlg32.GetOpenFileNameW
    ok = f(ctypes.byref(o))
    print(json.dumps({"path": buf.value if ok else ""}))


def post(handler, b):
    """POST /api/moveit. Saving puts everything into one file and bringing back adds to everything: only the person may ask for it, never a program the AI started."""
    import caller
    b = b if isinstance(b, dict) else {}
    do, word = b.get("do"), b.get("word") if isinstance(b.get("word"), str) else ""
    if do not in ("now", "stop"):
        why = caller.refuse(handler) or K.nolimits._mouse()
        if why:
            return handler.send(403, {"error": why})
    try:
        if do == "now":
            with LOCK:
                j = dict(JOB, ok=True)
            if caller.refuse(handler):          # a program only learns how far it is: no names, no places
                return handler.send(200, {k: j[k] for k in ("ok", "id", "state", "done", "of") if k in j})
            if "rows" in j:          # shown once, then forgotten here
                with LOCK:
                    if JOB.get("id") == j.get("id"):
                        JOB.pop("rows", None)
            return handler.send(200, dict(j, waits=waiting()))
        if do == "stop":
            _stop.set()
            return handler.send(200, {"ok": True})
        if do == "look":
            r = run("look", look, bool(b.get("private")))
        elif do == "pick":
            r = {"ok": True, "path": pick("save" if b.get("kind") == "save" else "open")}
        elif do == "show":
            with LOCK:
                p = JOB.get("path") if JOB.get("kind") == "save" and JOB.get("state") == "done" else ""
            if not p or not os.path.isfile(p):
                raise Plain("The file isn't there any more. Is the drive still plugged in?")
            import subprocess
            subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(p)]); r = {"ok": True}
        elif do == "save":
            r = run("save", save, b.get("path"), b.get("parts"), b.get("private") is True, word, b.get("also") if isinstance(b.get("also"), list) else ())
        elif do == "unsure":
            r = run("unsure", unsure)
        elif do == "open":
            r = run("open", open_file, b.get("path"), word)
        elif do == "room":
            try:
                p, z = target(b.get("path")), b.get("size")
                r = {"ok": True, "no": room(p, max(0, int(z)) if isinstance(z, (int, float)) else 0, int(b.get("files") or 0) if isinstance(b.get("files"), (int, float)) else 0)}
            except Plain as e:
                r = {"ok": True, "no": str(e)}
        elif do == "on":
            r = run("on", switch_on)
        elif do == "back":
            r = run("back", back, b.get("path"), word, b.get("replace") is True)
        else:
            return handler.send(400, {"error": "unknown"})
    except Plain as e:
        r = {"ok": False, "error": str(e)}
    return handler.send(200, r)


SAY = ("Yes, everything fits into one file: your chats, projects, pictures, songs, videos, settings and themes.\n\n1. Here: press **%s**, then **Save everything**, and choose a USB drive.\n2. On the new PC: install KryoSuite, open the same page and choose **Bring everything back**.\n\n"
       "The AI models aren't in the file. The new PC gets the ones that suit it. Private chats go in only if you tick them." % NAME)
FACT = ("KryoSuite can save itself into one file (chats, projects, made things, settings) and bring it back, also on another PC. The person does that with the button \"%s\" in Settings. If they ask about a new PC, a backup of KryoSuite or bringing their chats back, name that button "
        "exactly like this and say what it does in one or two sentences. Don't copy KryoSuite's own folders yourself." % NAME)
_PC = r"(?:new|other|another|next|different|second) (?:\w+ )?(?:pc|computer|laptop|notebook|machine|desktop)"
_ALL = r"(?:kryo ?suite|(?:all|everything)(?: (?:of )?(?:my|the) (?:\w+ )?(?:chats?|stuff|data|things|projects?|settings|conversations))?|(?:all )?my (?:chats|conversations)(?: and \w+)?)"
ASKS = re.compile(r"\b(?:move|moving|transfer|migrate|take|bring|copy|get|put|carry)\b.{0,20}\b%s\b.{0,30}\b%s\b|\b(?:back ?up|make a back ?up of|save a copy of)\b.{0,12}\b(?:kryo ?suite|(?:all )?my chats|everything in kryo ?suite)\b|\b(?:bring|get|restore)\b.{0,12}\b(?:my chats|everything|kryo ?suite)\b.{0,20}\b(?:back from|from) my old (?:pc|computer|laptop)\b"
                  r"|\bkryo ?suite\b.{0,30}\b(?:auf|zu)\b.{0,15}\b(?:neuen?|anderen?) (?:pc|computer|rechner|laptop)\b" % (_ALL, _PC), re.I)
_NOT = re.compile(r"\b(?:write|script|program|code|function|app that|page|website|story|email|letter|python|powershell|excel|files? from|folder|photos?|don't|do not|nicht)\b", re.I)


_ONLY = re.compile(r"(?:(?:hi|hello|hey|please|how|do|does|can|could|would|should|will|you|i|we|to|want|need|help|me|like|'d|is|there|a|way)[ ,]+)*(?:move|moving|transfer|migrate|take|bring|copy|get|put|carry) (?:everything|all (?:of )?my (?:stuff|data|things))(?: over)? (?:to|on|onto) (?:(?:my|a|an|the) )?%s[ ,]*(?:please|thanks|thank you)?[ .!?]*" % _PC, re.I)


def _surely(chat, t):
    """Is KryoSuite itself meant, and not another program, a folder, or what was just made here?"""
    if re.search(r"\bkryo ?suite\b", t, re.I):
        return True
    if re.search(r"\bmy (?:chats|conversations)\b", t, re.I):
        return not re.search(r"\b(?:from|in|on|of|with) (?!(?:my |a |an |the )?(?:old|%s)\b)" % _PC, t, re.I)
    return not chat.get("project") and sum(x.get("role") == "user" and not x.get("auto") for x in chat.get("messages") or []) < 2 and bool(_ONLY.fullmatch(t.strip()))


def asked(t):
    return bool(t) and len(t) < 200 and "\n" not in t and bool(ASKS.search(t)) and not _NOT.search(t)


def first(chat, emit, key):
    """Before the model is asked: the way to a new PC is a fact, no model has to guess it. True = the answer is given."""
    import answers, showme
    m, t = answers.asked(chat)
    return asked(t) and _surely(chat, t) and showme._say(chat, emit, SAY)


if __name__ == "__main__" and sys.argv[1:2] == ["--pick"]:
    _pick(sys.argv[2], sys.argv[3], int(sys.argv[4]))
