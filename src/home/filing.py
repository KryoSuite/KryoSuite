# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# filing.py (0.2.21) - where finished things go and what they are called.  Standard library only: the app and the makers use the same one.
#   My Creations\<kind>\<thing>\<day>\<thing>.png            and for a project   My Creations\Projects\<project>\<kind>\<thing>\<day>\<thing>.png
# Prompts and notes for "Again" lie out of sight in the app's data (made\cards). moved.json knows where a file is now, so an old link in a chat still finds it.
import contextlib, datetime, hashlib, json, os, re, shutil, sys, threading, time, unicodedata, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nogo
import places
sys.path.pop(0)

NAME, PROJECTS = "My Creations", "Projects"
KINDS = ("3D models", "Pictures", "Videos", "Music", "Voice", "Sounds", "Documents", "Programs", "Web pages")
ROOT = places.at(NAME)
OLD = ROOT          # where they were before, while the last ones still move (creations.py)
MADE = places.at("KryoSuite", "data", "made")
CARDS, MOVED = os.path.join(MADE, "cards"), os.path.join(MADE, "moved.json")
MOST = 60
_mx = threading.RLock()


# ---------------------------------------------------------------- names
_NOT = set("""a an the my our your this that these those some any one two please me us it its i im id we you to of for from in on at by and or with is are be as so just new nice cool good great really very
3d 2d model models picture pictures image images photo photos pic render rendering drawing video videos clip song songs music track sound sounds voice page website file glb stl png version
high fidelity quality resolution detailed realistic reference references views view different style styled make made create generate build draw design want like need show give whip look up get find sure
ein eine einen einem einer der die das den dem des mein meine mir uns bitte und oder mit von vom im bild bilder foto modell mach mache erstelle zeichne ich will hätte gern
un une le la les de du des mon ma moi et ou avec image modèle fais crée dessine je veux el los las unos una mi y o con imagen foto modelo haz crea dibuja quiero""".split())
_WEAK = set("car toy animal thing object item hot wheels die cast diecast scale figure miniature black white red blue green yellow".split())
_ASK = re.compile(r"(?i)\b(?:of|for|want|like|need|make(?: me)?|create|generate|build|draw|design|paint|render|show me|give me|whip up|about|von|vom|mach(?:e)?(?: mir)?|erstelle|zeichne|will|d'|de|une? (?:image|photo|vidéo) d[eu'])\s+")
_END = re.compile(r"(?i)[,.;:!?()\[\]\"\n]|\s[-–—]\s|\s(?:with|that|which|who|in|on|at|for|from|and make|and then|so that|using|standing|sitting|wearing|while|holding|mit|auf|der|die|das|für|avec|qui|dans|sur|pour|con|que|para)\s")
# the kind said first: "a small program: a to-do list", "an app that converts inches to cm". Then only what follows is the name
_KIND = r"(?:programs?|apps?|applications?|tools?|software|pictures?|images?|photos?|songs?|tracks?|videos?|clips?|websites?|web ?pages?|games?|programm|werkzeug|bild|foto|lied|webseite|spiel|programme|outil|chanson|jeu|programa|aplicaci[oó]n|imagen|canci[oó]n|juego)"
_SAID_KIND = re.compile(r"(?i)^(?:(?!\b(?:of|for|about|from|with|that|which)\b)[^:.,;!?\n]){0,60}?\b" + _KIND + r"\s*:\s+(?=\S)")
_DOES = re.compile(r"(?i)^(?:(?!\b(?:of|for|about|from|with|that|which)\b)[^:.,;!?\n]){0,60}?\b(?:programs?|apps?|applications?|tools?|software)\s+(?:that|which)\s+(?:can\s+|will\s+|just\s+)?(?=\w)")
_BAD = re.compile(r"(?i)^(?:con|prn|aux|nul|com\d|lpt\d)$")


def slug(text, most=MOST):
    """Safe on Windows, in any language, cut between two words."""
    t = unicodedata.normalize("NFKC", str(text or "")).lower().replace("'", "").replace("’", "")
    w, out = re.findall(r"[^\W_]+", "".join(c if not unicodedata.combining(c) or not c.isascii() else "" for c in t)), ""
    for x in w:
        if len(out) + len(x) + bool(out) > most:
            if not out:
                out = x[:most]
            break
        out += ("-" if out else "") + x
    return out + "-1" if _BAD.match(out) else out


def thing(words, other="untitled"):
    """The short name of what was asked for: "I want a red sports car with 5 spoke rims" -> red-sports-car"""
    t = re.sub(r"https?://\S+", " ", unicodedata.normalize("NFKC", str(words or ""))[:3000]).strip(); t = re.sub(r"(?i)\bto[- ]do(?=[- ]?lists?\b)", "todo", t)
    first = t.split("\n")[0]
    if first != t and thing(first, "") and len(first.split()) < 60:          # "a dragon", then "make it bigger": it is still the dragon
        return thing(first)
    kind = _SAID_KIND.match(t)
    if kind and re.search(r"\w", t[kind.end():]):
        return thing(t[kind.end():], other)
    does = _DOES.match(t)
    if does:          # the first words say it: "converts inches to cm"
        w = [x for x in re.findall(r"[^\W_]+", re.split(r"[,.;:!?()\n]|\s(?:and|so|when|while|with|for)\s", t[does.end():])[0]) if x.lower() not in _NOT][:4]
        if len(w) > 1:
            return slug(" ".join(w))
    best, top = "", 0
    starts = [0] + [m.end() for m in _ASK.finditer(t)]
    for n, a in enumerate(starts[:60]):
        part = t[a:a + 200]; e = _END.search(part + " ", 1); part = part[:e.start()] if e else part
        w = [x for x in re.findall(r"[^\W_]+(?:['’][^\W_]+)?", re.sub(r"(?i)\b[dl]['’](?=\w)", "", part)) if x.lower().replace("'", "").replace("’", "") not in _NOT]
        good = sum(2 if any(c.isdigit() for c in x) else 1 for x in w[:6] if x.lower() not in _WEAK) + 0.3 * sum(x.lower() in _WEAK for x in w[:6])
        good -= 0.1 * max(0, len(w) - 5) + (0.5 if n == 0 else 0)
        if w and good > top + 0.01:
            best, top = " ".join(w[:6]), good
    return slug(best) or slug(" ".join(re.findall(r"[^\W_]+", t)[:4])) or other


# (F5): one place per piece of work
_LOOSE = re.compile(r"(?i)\s*\bor (?:something|smth|so|whatever|anything|such)(?: like (?:that|this))?\b|\b(?:kind|sort) of\b|\b(?:oder so(?: was| etwas)?|ou quelque chose|o algo)\b")
_MAKE = re.compile(r"(?i)\b(?:make|create|generate|build|draw|design|paint|render|show|give|want|need|like|whip up|picture|image|photo|video|clip|song|track|model|sculpture|logo|poster|page|website|program|game|mach|erstelle|zeichne|male|bild|dessine|crée|dibuja|haz)\b")
_AFTER = re.compile(r"(?i)^\W*(?:no|nope|not|wrong|hmm+|ugh|ok(?:ay)?|yes|well|again|same|once more|another|more|try|redo|do (?:it|this|that)|make (?:it|this|that|them)|bigger|smaller|better|brighter|darker|change|fix|nochmal|noch mal|nein|encore|otra vez)\b")
_THE = re.compile(r"(?i)\b(?:a|an|some|another|ein(?:e|en|em|er)?|une?|una?)\s+(?!bit\b|little\b|lot\b|new one\b|video\b.{0,3}where)")
_FILLER = set("something someone somebody anything thing one again please now then dawg bro dude lol k hd uhd full size res bigger smaller better".split())


def own_thing(words):
    """The thing a wish names itself: "a picture of a candy castle or something" -> candy-castle. '' for "again", "8K please", a complaint or a change: those are about what is there already."""
    t = _LOOSE.sub(" ", str(words or "")[:3000]).strip()
    t = re.sub(r"(?i)^\W*(?:(?:hey|hi|hello|ok(?:ay)?|so|and|now|then|please|can you|could you|cool|great|nice|thanks)\b[\s,.!]*)+", "", t)
    if not t or _AFTER.match(t) or re.search(r"(?i)\b(?:of|from|about|out of|von) (?:it|this|that|them|these|those|him|her)\b(?! \w+ing\b)|\bdavon\b|\bdaraus\b", t) or not (_MAKE.search(t) or _THE.search(t)):
        return ""
    if re.match(r"(?i)^(?:paint|draw|render|sketch|male|zeichne|dessine|dibuja)\s+", t):
        t = "make " + t.split(None, 1)[1]
    w = [x for x in thing(t, "").split("-") if x and x not in _FILLER and not re.fullmatch(r"\d+(?:k|p|x\d+)?", x)]
    while w and w[0] in ("about", "of", "with", "for", "the", "a", "an"):
        w.pop(0)
    return slug(" ".join(w))


def piece(chat, said, prompt=""):
    """Where the things of a chat without a project lie, and what this one is called: (key for project_folder, name). The first wish gives the folder its name; it stays, whatever is said later."""
    cid, mine = str(chat.get("id") or ""), own_thing(said)
    if not cid:
        return None, None
    if chat.get("private"):          # F4 row 46: a private chat's things never tell by their name what they are
        return "chat:%s:Private" % cid, "private"
    key = str(chat.get("work") or "")
    if not key.startswith("chat:%s:" % cid):
        first = mine or own_thing(chat.get("title")) or (own_thing("make a " + str(prompt)[:200]) if prompt and prompt != said else "")
        key = chat["work"] = "chat:%s:%s" % (cid, first.replace("-", " ") or datetime.date.today().strftime("Chat %Y-%m-%d"))
    return key, mine or slug(key.split(":", 2)[2])


_SIGHT = re.compile(r"(?i)\b(?:(?:front|rear|back|side|left|right|top|bottom)(?:[\s-]+(?:left|right|side|end|corner|quarter|profile|view|angle|three[\s-]?quarters?|3/4))*|(?:three|3)[\s/-]?(?:quarters?|4)|quarter|profile|angles?|views?|exterior|interior|seen from behind|close[\s-]?up|\d+[\s-]spokes?(?:\s+\w+)?\s+(?:rims?|wheels?)|\d+[\s-]spokes?)\b")


def sight(q):
    """A photo search without the side it is seen from: front, side and rear of one car go into one folder."""
    t = " ".join(_SIGHT.sub(" ", str(q or "")).split())
    return t if len(t) > 2 else str(q or "")


def folder_name(text):
    """A project's own name, only without what Windows doesn't allow."""
    t = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", unicodedata.normalize("NFC", str(text or "")))
    t = re.sub(r"\s+", " ", t).strip(" .")[:MOST].strip(" .") or "Project"
    return t + " 1" if _BAD.match(t.split(".")[0]) else t


# ---------------------------------------------------------------- small files of our own
def _read(p, d):
    for _ in range(20):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return d
        except PermissionError:
            time.sleep(0.05)
        except ValueError:
            return d
    return d


def _write(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    t = "%s.%d.%d.new" % (p, os.getpid(), threading.get_ident())
    with open(t, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno())
    for n in range(40):
        try:
            return os.replace(t, p)
        except PermissionError:
            if n == 39:
                raise
            time.sleep(0.05)


@contextlib.contextmanager
def alone():
    """One at a time, also between the app and the makers (they are programs of their own)."""
    import msvcrt
    with _mx:
        os.makedirs(MADE, exist_ok=True)
        with open(os.path.join(MADE, "lock"), "a+b") as f:
            for n in range(600):
                try:
                    f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); break
                except OSError:
                    time.sleep(0.05)
            else:
                raise OSError("the list of moved files is in use")
            try:
                yield
            finally:
                f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def _k(p):
    return os.path.normcase(os.path.abspath(p))


# ---------------------------------------------------------------- places
def project_folder(name):
    """Two projects whose names look the same to Windows get two folders."""
    with alone():
        f = os.path.join(MADE, "projects.json"); d = _read(f, {})
        if name not in d:
            base, n, taken = folder_name(name.split(":", 2)[2] if re.match(r"chat:[^:]+:", name) else name), 1, {x.lower() for x in d.values()}
            v = base
            while v.lower() in taken:
                n += 1; v = "%s (%d)" % (base, n)
            d[name] = v; _write(f, d)
        return os.path.join(ROOT, PROJECTS, d[name])


def _stem_free(folder, stem):
    try:
        return not any(x.lower() == stem or x.lower().startswith(stem + ".") for x in os.listdir(folder))
    except FileNotFoundError:
        return True


def place(kind, words, ext, project=None, name=None, when=None):
    """A free place for a new file, kept free by an empty file until it is written. name = the thing's name when it is known already."""
    assert kind in KINDS, kind
    base = os.path.join(project_folder(project) if project else ROOT, kind); day = (datetime.date.fromtimestamp(when) if when else datetime.date.today()).isoformat()
    n = slug(name) if name else thing(words)
    room = (245 - len(base) - len(day) - 3 - len(ext) - 4) // 2          # Windows' 260 letters
    n = slug(n.replace("-", " "), max(12, min(MOST, room))) or "untitled"
    folder = os.path.join(base, n, day); os.makedirs(folder, exist_ok=True)
    for i in range(1, 10000):
        stem = n if i == 1 else "%s-%d" % (n, i)
        if not _stem_free(folder, stem):
            continue
        p = os.path.join(folder, stem + ext)
        try:
            with open(p, "xb"):
                return p
        except FileExistsError:
            pass
    raise OSError("no free name")


def give_back(p):
    """It didn't work out: the empty file and folders nobody needs go."""
    try:
        if os.path.getsize(p) == 0:
            os.remove(p)
        tidy_up(os.path.dirname(p))
    except OSError:
        pass


def tidy_up(folder):
    """Empty folders below My Creations. rmdir never takes one with something in it."""
    r = _k(ROOT) + os.sep
    while (_k(folder) + os.sep).startswith(r) and _k(folder) + os.sep != r:
        try:
            os.rmdir(folder)
        except OSError:
            return
        folder = os.path.dirname(folder)


def inside(p):
    return _k(p).startswith(_k(ROOT) + os.sep)


def parts(p):
    """-> {"project", "kind", "name", "day"} of a file of ours, or None"""
    if not inside(p):
        return None
    x = os.path.relpath(os.path.abspath(p), ROOT).split(os.sep); project = None
    if x[0].lower() == PROJECTS.lower() and len(x) > 2:
        project, x = x[1], x[2:]
    kind = next((k for k in KINDS if k.lower() == x[0].lower()), None)
    return {"project": project, "kind": kind, "name": x[1], "day": x[2]} if kind and len(x) >= 4 else None


# ---------------------------------------------------------------- notes for "Again", and where things are now
def _card(p):
    return os.path.join(CARDS, hashlib.sha256(_k(os.path.splitext(p)[0]).encode("utf-8", "surrogatepass")).hexdigest()[:24] + ".json")


def card(p):
    """The notes of a made file: ours, or the old .prompt.json beside it."""
    d = _read(_card(p), None)
    return d if isinstance(d, dict) else _read(os.path.splitext(p)[0] + ".prompt.json", None)


def set_card(p, info):
    _write(_card(p), info)


def now(p):
    """Where a file is that was moved or renamed. The path itself when nothing is known."""
    if not p or not isinstance(p, str) or nogo.far(p) or os.path.exists(p):      # another PC: never even looked for here, whoever calls asks first
        return p
    d, seen, q = _read(MOVED, {}), set(), p
    while _k(q) not in seen and not os.path.exists(q):
        seen.add(_k(q)); hit = d.get(_k(q))
        if hit is None:                       # a whole folder was moved
            up, rest = os.path.dirname(os.path.abspath(q)), os.path.basename(q)
            while hit is None and os.path.dirname(up) != up:
                if d.get(_k(up)):
                    hit = os.path.join(d[_k(up)], rest)
                else:
                    up, rest = os.path.dirname(up), os.path.join(os.path.basename(up), rest)
        if not hit:
            break
        q = hit
    return q if os.path.exists(q) else p


_FILE = re.compile(r"(?i)path|picture|image|photo|song|audio|video|model|file")


def follow(args):
    """What a tool is called with: files that were renamed or sorted since, under the name they have now. Only whole local paths in fields meant for files; words, commands and everything else stay as they are."""
    if not isinstance(args, dict):
        return args
    one = lambda v: now(v) if isinstance(v, str) and len(v) < 1000 and re.match(r"[A-Za-z]:[\\/]", v) else v
    return {k: ([one(x) for x in v] if isinstance(v, list) else one(v)) if _FILE.search(k) else v for k, v in args.items()}


def remember(pairs):
    """old -> new, before anything is moved: if the power goes in between, the old path still counts as long as the file is there."""
    with alone():
        d = _read(MOVED, {})
        for a, b in pairs:
            d.pop(_k(b), None); d[_k(a)] = os.path.abspath(b)
        _write(MOVED, d)


def _sum(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while x := f.read(1 << 20):
            h.update(x)
    return h.digest()


def _across(a, b):
    """0.2.25 (P16): to another drive. Copied beside its place, compared, put in place, and only then the old one goes. Whatever goes wrong before that: the old one is untouched and no half file stays."""
    t = os.path.join(os.path.dirname(b), "." + uuid.uuid4().hex[:12] + ".part"); one = os.path.isfile(a)
    all_ = [a] if one else [os.path.join(d, f) for d, _, fs in os.walk(a) for f in fs]
    if not one and any(os.path.islink(x) or getattr(os.path, "isjunction", lambda p: False)(x) for d, ds, fs in os.walk(a) for x in [os.path.join(d, n) for n in ds + fs]):
        raise OSError("a link to another place is in this folder")          # copied it would become a second set of files
    need = sum(os.path.getsize(x) for x in all_)
    if shutil.disk_usage(os.path.dirname(b)).free < need + (200 << 20):
        raise OSError(28, "not enough room on the other drive")
    try:
        shutil.copy2(a, t) if one else shutil.copytree(a, t)
        there = [t] if one else [os.path.join(t, os.path.relpath(x, a)) for x in all_]
        if any(_sum(x) != _sum(y) for x, y in zip(all_, there)):
            raise OSError("the copy is not the same")
        os.replace(t, b) if one else os.rename(t, b)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(t) if one else shutil.rmtree(t)
        raise
    try:
        os.remove(a) if one else shutil.rmtree(a)
    except OSError:          # open somewhere: both are there now, nothing is lost
        pass


def move(a, b):
    """One file or folder, never over another one. On the same drive it is renamed, to another drive copied, compared and then taken away."""
    if os.path.exists(b) and not (os.path.isfile(b) and os.path.getsize(b) == 0):
        raise FileExistsError(b)
    if _k(a) == _k(b):
        return b
    os.makedirs(os.path.dirname(b), exist_ok=True)
    note = _read(_card(a), None)
    if note is not None:
        _write(_card(b), note)
    remember([(a, b)])
    try:
        for n in range(20):
            try:
                os.replace(a, b) if os.path.isfile(a) else os.rename(a, b)
                break
            except OSError as e:
                if getattr(e, "winerror", None) != 17 and os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower() or isinstance(e, FileNotFoundError):
                    if isinstance(e, PermissionError) and n < 19:           # a player or a virus scanner has it for a moment
                        time.sleep(0.1); continue
                    raise
                _across(a, b)
                break
    except OSError:
        with alone():
            d = _read(MOVED, {}); d.pop(_k(a), None); _write(MOVED, d)
        raise
    return b


def step_over(a, b):
    """creations.py: one file of the whole folder that moves. The folder itself is noted as moved already, so only the note for "Again" comes along here."""
    note = _read(_card(a), None); os.makedirs(os.path.dirname(b), exist_ok=True)
    if note is not None: _write(_card(b), note)
    if os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower():
        try: return os.replace(a, b)
        except OSError as e:
            if getattr(e, "winerror", None) != 17: raise
    _across(a, b)


def into_project(p, project, name=None):
    """A chat of a project made it: everything with this name of that day goes along. -> {old: new}"""
    x = parts(p)
    if not x or x["project"] or not project or not os.path.isfile(p):
        return {}
    d, stem, out = os.path.dirname(p), os.path.splitext(os.path.basename(p))[0], {}
    fs = [f for f in os.listdir(d) if os.path.splitext(f)[0] == stem]
    to = place(x["kind"], "", os.path.splitext(p)[1], project, name or x["name"]); new = os.path.splitext(to)[0]
    for f in sorted(fs, key=lambda f: f != os.path.basename(p)):
        a = os.path.join(d, f)
        try:
            out[a] = move(a, new + os.path.splitext(f)[1])
        except OSError:
            pass
    give_back(to); tidy_up(d)
    return out


def rename(p, new):
    """A new name for a thing: its folder and its files. -> the file's new path"""
    if (parts(p) or {}).get("kind") == "Programs":      # its shortcuts and its own data hang on the name
        raise ValueError("Tell the chat the new name of this program, then it changes it everywhere.")
    x = parts(p)
    if not x or not os.path.isfile(p):
        raise ValueError("Only things in My Creations can be renamed here.")
    n = slug(new)
    if not n:
        raise ValueError("Type a name with letters or numbers.")
    if n == x["name"]:
        return p
    top = p
    while os.path.basename(top) != x["name"] or os.path.basename(os.path.dirname(top)).lower() != x["kind"].lower():
        top = os.path.dirname(top)
    to = os.path.join(os.path.dirname(top), n); out = None; pairs = []
    if len(to) - len(top) + len(p) > 250:
        raise ValueError("That name is too long for this folder.")
    for d, _, fs in os.walk(top):
        for f in fs:
            a = os.path.join(d, f); rel = os.path.relpath(d, top); g = n + f[len(x["name"]):] if f.lower().startswith(x["name"]) else f
            pairs.append((a, os.path.join(to, rel, g)))
    if os.path.exists(to) and any(os.path.exists(b) for _, b in pairs):
        raise ValueError("There is something with that name already.")
    done = []
    try:
        for a, b in pairs:
            move(a, b); done.append((a, b))
            if _k(a) == _k(p):
                out = b
    except OSError:
        for a, b in reversed(done):           # all or nothing
            try:
                move(b, a)
            except OSError:
                pass
        raise ValueError("One of its files is open somewhere. Close it, then try again.")
    for d, _, _ in os.walk(top, topdown=False):
        tidy_up(d)
    return out


def files(kind=None):
    """Everything of ours, of one kind or all: (time, path). Links to other places are never followed."""
    tops = [ROOT]
    try:
        tops += [e.path for e in os.scandir(os.path.join(ROOT, PROJECTS)) if e.is_dir(follow_symlinks=False) and not e.is_junction()] if hasattr(os.DirEntry, "is_junction") else [e.path for e in os.scandir(os.path.join(ROOT, PROJECTS)) if e.is_dir(follow_symlinks=False)]
    except OSError:
        pass
    out, todo = [], [os.path.join(t, k) for t in tops for k in ((kind,) if kind else KINDS)]
    while todo:
        try:
            for e in os.scandir(todo.pop()):
                s = e.stat(follow_symlinks=False)
                if getattr(s, "st_file_attributes", 0) & 0x400:
                    continue
                if e.is_dir(follow_symlinks=False):
                    todo.append(e.path)
                elif s.st_size:
                    out.append((s.st_mtime, e.path))
        except OSError:
            pass
    return out


# ---------------------------------------------------------------- what a maker put somewhere else
_OLD = (("images", "Pictures"), ("videos", "Videos"), ("voices", "Voice"), ("music", "Music"))
_KIND = {"songs": "Music", "3d": "3D models", "sounds": "Sounds", "materials": "Pictures", "photos": "Pictures"}
_KEEP = ("profiles.json", "library_tags.json", "state.json")


def shelf(p):
    """The kind of a file in one of the older folders, or None: the makers' own material (voices to speak with, song plans, reference songs) stays where it is."""
    k = _k(p)
    for top, kind in _OLD:
        r = _k(places.at(top)) + os.sep
        if k.startswith(r):
            x = k[len(r):].split(os.sep)
            if x[0] == "blender":
                return "3D models" if k.endswith((".glb", ".stl", ".blend", ".obj", ".fbx")) else kind
            return kind if len(x) > 1 and (re.fullmatch(r"\d{4}-\d\d-\d\d", x[0]) or x[0] in ("edits", "suno", "mashups")) else None
    r = _k(places.at("creations")) + os.sep
    return _KIND.get(k[len(r):].split(os.sep)[0]) if k.startswith(r) and len(k[len(r):].split(os.sep)) > 2 else None


def adopt(p, words, project=None, name=None):
    """A maker without this file saved it the older way: it gets its proper place, with what lies beside it under the same name. -> {old: new}"""
    kind = shelf(p)
    if not kind or not os.path.isfile(p) or os.path.basename(p).lower() in _KEEP:
        return {}
    d, (stem, ext), out = os.path.dirname(p), os.path.splitext(os.path.basename(p)), {}
    to = place(kind, words, ext, project, name, os.path.getmtime(p)); new = os.path.splitext(to)[0]
    try:
        note = card(p)
        out[p] = move(p, to)
        if note is not None:
            set_card(to, note)
        for f in os.listdir(d):
            s, e = os.path.splitext(f)
            if s == stem and os.path.isfile(os.path.join(d, f)):
                out[os.path.join(d, f)] = move(os.path.join(d, f), new + e)
            elif f == stem + ".prompt.json" and note is not None:
                move(os.path.join(d, f), os.path.join(CARDS, "from-before", hashlib.sha256(_k(p).encode("utf-8", "surrogatepass")).hexdigest()[:24] + ".json"))
    except OSError:
        give_back(to)
    try:
        os.rmdir(d)
    except OSError:
        pass
    return out


# ---------------------------------------------------------------- web pages
_REF = re.compile(r"""(?i)(?:src|href|poster|data-src)\s*=\s*["']([^"'#?:]+)["'?#]|url\(\s*["']?([^"')#?:]+)|(?:from|import|fetch|load|Audio|Image)\s*\(?\s*["'](\.?/?[^"'#?:]+\.\w{2,5})["']""")


def needs(page):
    """The files beside a page that it uses, and those that these use. Only what really lies in its own folder or below."""
    top, seen, todo = os.path.dirname(os.path.abspath(page)), {}, [os.path.abspath(page)]
    while todo and len(seen) < 500:
        f = todo.pop()
        try:
            if os.path.getsize(f) > 30 << 20:
                continue
            with open(f, encoding="utf-8", errors="ignore") as h:
                text = h.read()
        except OSError:
            continue
        for m in _REF.finditer(text):
            r = next(x for x in m.groups() if x); p = os.path.normpath(os.path.join(os.path.dirname(f), r.replace("%20", " ").replace("/", os.sep)))
            if _k(p).startswith(_k(top) + os.sep) and os.path.isfile(p) and _k(p) not in seen and _k(p) != _k(page):
                seen[_k(p)] = p
                if p.lower().endswith((".html", ".htm", ".css", ".js", ".mjs")):
                    todo.append(p)
    return list(seen.values())


def page(p, project=None, step=None, when=None, hold=lambda to: None, copied=lambda a, b: None):
    """A page with everything it uses: the links between them stay right. Another page beside it that uses the same files keeps them, the page gets copies. -> {old: new}"""
    import shutil
    step, top = step or move, os.path.dirname(os.path.abspath(p)); mine = needs(p); others = set()
    for f in os.listdir(top):
        if f.lower().endswith((".html", ".htm")) and _k(os.path.join(top, f)) not in {_k(x) for x in mine + [p]}:
            others |= {_k(x) for x in needs(os.path.join(top, f))}
    to = place("Web pages", "", os.path.splitext(p)[1].lower(), project, os.path.splitext(os.path.basename(p))[0], when); hold(to); d, out = os.path.dirname(to), {}
    if any(os.path.exists(os.path.join(d, os.path.relpath(x, top))) for x in mine):        # another page's files of that day are there: a folder of its own
        give_back(to); d = os.path.splitext(to)[0]; os.makedirs(d, exist_ok=True); to = os.path.join(d, os.path.basename(to))
    for x in mine:
        n = os.path.join(d, os.path.relpath(x, top)); os.makedirs(os.path.dirname(n), exist_ok=True)
        if _k(x) in others:
            copied(x, n); shutil.copy2(x, n)
        else:
            step(x, n); out[x] = n
    try:
        step(p, to)
    except OSError:
        give_back(to); raise
    out[p] = to
    for f in os.listdir(top):                          # the safety copies of this page
        if f.startswith(os.path.basename(p) + ".bak-"):
            n = os.path.join(d, os.path.basename(to) + f[len(os.path.basename(p)):]); step(os.path.join(top, f), n); hide(n)
    return out


def hide(p):
    try:
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(p, 2)
    except (OSError, AttributeError):
        pass
