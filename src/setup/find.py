# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# find.py - looks for models, engines and tools in likely places. Reads only folder names and the beginning of model files. Copies, moves and changes nothing.
import os, re, shutil, time
import gguf

OWN = r"private?|privat|personal|secret|vault|temp|tmp|backups?|onedrive.*|dropbox.*"         # left out unless the person picks one of them, and then we say so
SKIP = re.compile(r"(?i)^(%s|windows(\.old)?|winsxs|program files.*|programdata|\$.*|system volume information|recovery|perflogs|node_modules|site-packages|__pycache__|\..*cache)$" % OWN)
OWN = re.compile("(?i)^(%s)$" % OWN)
DOWN = "KryoSuite models"       # the wizard's folder for downloads on another drive
FAR = 0x1000 | 0x40000 | 0x400000       # Windows' marks for a file that is only in the cloud: reading it would download it
HINT = re.compile(r"(?i)(^|[^a-z])(ai|llms?|ggufs?|models?|llama.*|lm[ -]?studio|huggingface|hub|gpt4all|jan|koboldcpp|text-generation-webui)([^a-z]|$)")
SERVER = "llama-server.exe"


def _list(p):
    """(folders, files, left out, not allowed) of one folder. No links. left out = names like Backup or OneDrive."""
    ds, fs, left = [], [], []
    try:
        with os.scandir(p) as it:
            for e in it:
                try:
                    if e.is_dir(follow_symlinks=False):
                        if not e.is_junction():
                            if not SKIP.match(e.name):
                                ds.append(e.name)
                            elif OWN.match(e.name):
                                left.append(e.name)
                    else:
                        fs.append(e.name)
                except OSError:
                    pass
    except PermissionError:
        return ds, fs, left, True
    except OSError:
        pass
    return ds, fs, left, False


def _dirs(p):
    """(folders, files) of one folder. No links, nothing that is private or belongs to Windows."""
    return _list(p)[:2]


def _drive(p):
    p = os.path.abspath(p)
    return os.path.dirname(p) == p


DENIED = "Windows doesn't let us look into that folder. Choose another one, or copy the files to a folder of your own."


def choices(p):
    """For the folder chooser: {"dirs": [{"name", "path", "left_out"}], "denied": bool, "note": a sentence or None}. Folders that a search leaves out are there too: the person may pick them."""
    ds, _, left, denied = _list(p)
    rows = [{"name": d, "path": os.path.join(p, d), "left_out": d in left} for d in sorted((d for d in ds + left if not d.startswith((".", "$"))), key=str.lower)]
    return {"dirs": rows, "denied": denied, "note": DENIED if denied else _left([os.path.join(p, d) for d in left])}


def _left(paths):
    """The sentence about folders that were left out, or None."""
    names = list(dict.fromkeys(os.path.basename(p) for p in paths))
    if names:
        return "We didn't look into: %s. If your models are in there, choose that folder." % (", ".join(names[:5]) + (" and %d more" % (len(names) - 5) if len(names) > 5 else ""))


def places(env):
    """[(folder, how deep)] - the usual homes of models."""
    home = env.get("USERPROFILE") or os.path.expanduser("~")
    j = os.path.join
    local = env.get("LOCALAPPDATA") or j(home, "AppData", "Local")
    out = [(env.get("OLLAMA_MODELS") or j(home, ".ollama", "models"), 1), (j(env.get("HF_HOME") or j(home, ".cache", "huggingface"), "hub"), 5), (j(home, ".lmstudio", "models"), 4), (j(home, ".cache", "lm-studio", "models"), 4),
           (j(local, "llama.cpp"), 2), (j(local, "Microsoft", "WinGet", "Packages"), 2)]
    return out + [(j(home, d), 3) for d in ("Downloads", "Documents", "Desktop")] + [(home, 2)]


def walk(folder, deep, stop=lambda: False, note=lambda left, denied: None):
    """Folders to this depth; three levels more below a folder whose name speaks of models. note gets the folders that were left out, and the one Windows keeps closed."""
    todo = [(folder, deep, bool(HINT.search(os.path.basename(folder.rstrip("\\/")))))]
    while todo and not stop():
        p, n, hint = todo.pop(0)
        ds, fs, left, denied = _list(p)
        note([os.path.join(p, d) for d in left], p if denied else None)
        yield p, fs
        for d in ds:
            h = hint or bool(HINT.search(d))
            left = max(n - 1, 3) if h and not hint else n - 1
            if n > 0:
                todo.append((os.path.join(p, d), left, h))


def look(extra=(), roots=None, own=None, limit=25.0, tell=None, env=os.environ):
    """-> {"models": [...], "readers": [...], "engines": [paths], "broken": [{"path", "why"}], "all": bool, "slow": [folders that weren't finished], "left_out": [folders], "denied": [folders]}
    extra = folders the person pointed to; roots = drives (None = all fixed and USB drives); own = KryoSuite's folder (its guide's own small model is not for chats).
    Order: KryoSuite's own folders and downloads, without a time limit; then what the person pointed to; then the usual places and the drives. A time limit counts for one group only, so a big drive can't take the time of the others."""
    out = {"models": [], "readers": [], "engines": [], "broken": [], "all": True, "slow": [], "left_out": [], "denied": []}
    if roots is None:
        import pc
        roots = [d["path"] for d in pc.drives()]
    norm = lambda p: os.path.normcase(os.path.abspath(p))
    guide = norm(os.path.join(own, "guide")) if own else None
    seen, real, extra = set(), set(), list({norm(p): p for p in extra}.values())
    groups = [([(os.path.join(own, "models"), 3), (os.path.join(own, "llama"), 3)] if own else []) + [(os.path.join(r, DOWN), 3) for r in roots], [(p, 6) for p in extra if not _drive(p)]]
    groups += [[(p, 6)] for p in extra if _drive(p)] + [places(env) + [(r, 2) for r in roots]]

    def note(left, denied):
        out["left_out"] += [p for p in left if p not in out["left_out"]]
        if denied and denied not in out["denied"]:
            out["denied"].append(denied)

    for i, group in enumerate(groups):
        end = time.time() + limit if i else float("inf")
        late = lambda: time.time() > end
        for folder, deep in group:
            if not os.path.isdir(folder):
                continue
            if tell:
                tell("Looking in %s" % folder)
            for p, fs in walk(folder, deep, late, note):
                key = norm(p)
                if key in seen or guide and (key + os.sep).startswith(guide + os.sep):
                    continue
                seen.add(key)
                _take(p, fs, out, real, late)
            if late():
                out["all"] = False
                if folder not in out["slow"]:
                    out["slow"].append(folder)
    hit = shutil.which("llama-server", path=env.get("PATH"))
    if hit:
        out["engines"].append(hit)
    picked = {norm(p) for p in extra}
    out["left_out"] = [p for p in out["left_out"] if norm(p) not in picked]
    out["engines"] = list({os.path.normcase(e): e for e in out["engines"]}.values())
    return out


def _take(p, fs, out, real, late):
    """Reads the beginning of the model files in one folder and sorts them."""
    low = {f.lower(): f for f in fs}
    if SERVER in low:
        out["engines"].append(os.path.join(p, low[SERVER]))
    blobs = os.path.basename(p).lower() == "blobs"
    for f in fs:
        n = re.search(r"-(\d{5})-of-\d{5}\.gguf$", f, re.I)
        if not (f.lower().endswith(".gguf") and (not n or n.group(1) == "00001") or blobs and f.startswith("sha256-")):
            continue
        if late():
            return
        p1 = os.path.join(p, f)
        r = os.path.normcase(os.path.realpath(p1))
        if r in real:
            continue
        real.add(r)
        try:
            if any(os.stat(x).st_file_attributes & FAR for x in gguf.parts(p1) if os.path.exists(x)):
                out["broken"].append({"path": p1, "why": "It's only in your cloud storage, not on this PC. Download it there first."})
                continue
            if f.startswith("sha256-"):
                with open(p1, "rb") as b:
                    if b.read(4) != b"GGUF":
                        continue
            m = gguf.read(p1)
        except (gguf.Broken, OSError) as e:
            out["broken"].append({"path": p1, "why": str(e) if isinstance(e, gguf.Broken) else "Windows doesn't let us read it"})
            continue
        kind = gguf.role(m)
        if kind == "chat":
            m["name"] = gguf.name_of(m)
            out["models"].append(m)
        elif kind == "pictures":
            out["readers"].append(m)


def news(before, after, folder, copies=0):
    """What pointing to a folder brought. before, after = what look() gave (before may be None), copies = file sets there that can be copied to this PC.
    -> {"ok", "text", "remember": [folders to keep in the settings]}. A whole drive, or a folder too big to finish, is never remembered itself, only the folders where something was."""
    top = os.path.normcase(os.path.abspath(folder)).rstrip(os.sep) + os.sep
    here = lambda f: {os.path.normcase(p): p for p in [m["path"] for m in f["models"]] + f["engines"] if os.path.normcase(p).startswith(top)} if f else {}
    old, now = here(before), here(after)
    new = {k: p for k, p in now.items() if k not in old}
    names = [m["name"] for m in after["models"] if os.path.normcase(m["path"]) in new]
    engines = len(new) - len(names)
    many = lambda n, one: "%d %s%s" % (n, one, "" if n == 1 else "s")
    said = [many(len(names), "new model") + " (%s)" % (", ".join(names[:3]) + (" and %d more" % (len(names) - 3) if len(names) > 3 else ""))] if names else []
    said += ["an engine" if engines == 1 else many(engines, "engine")] if engines else []
    said += [many(copies, "file set") + " that can be copied to this PC"] if copies else []
    big, denied = _drive(folder) or folder in after["slow"], os.path.normcase(os.path.abspath(folder)) in [os.path.normcase(os.path.abspath(p)) for p in after["denied"]]
    if said:
        text = "Found there: %s." % ", ".join(said)
    elif denied:
        text = DENIED
    elif now:
        text = "Nothing new there. What's in that folder is already on the list."
    else:
        text = "Nothing for KryoSuite was found there."
    if not denied:
        unread = [b for b in after["broken"] if os.path.normcase(b["path"]).startswith(top)]
        if unread and not said:
            text += " %s couldn't be used: %s." % (os.path.basename(unread[0]["path"]), unread[0]["why"].rstrip("."))
        if folder in after["slow"]:
            text += " It's too big to look through completely. If something is missing, choose the folder it is in."
        left = _left([p for p in after["left_out"] if os.path.normcase(p).startswith(top)])
        text += " " + left if left else ""
    keep = [os.path.dirname(p) for p in now.values()] if big else [folder] if now else []
    small = []
    for d in sorted(dict.fromkeys(keep), key=len):          # a folder inside one that is kept already needs no line of its own
        if not any((os.path.normcase(d) + os.sep).startswith(os.path.normcase(s).rstrip(os.sep) + os.sep) for s in small) and not (big and _drive(d)):
            small.append(d)
    return {"ok": bool(said), "text": text, "remember": small}


def reader_for(m, readers):
    """The picture reader that belongs to this model: same folder and the same width inside, never just a similar name."""
    g = m["facts"]
    width = g.get("%s.embedding_length" % g.get("general.architecture"))
    here = os.path.dirname(m["path"])
    near = [r for r in readers if os.path.normcase(os.path.dirname(r["path"])) == os.path.normcase(here)]
    said = lambda r: r["facts"].get("clip.vision.projection_dim") or r["facts"].get("clip.projection_dim")
    same = [r for r in near if said(r) and said(r) == width]
    if not same and len(near) == 1 and not said(near[0]):
        others = [f for f in _dirs(here)[1] if f.lower().endswith(".gguf") and "mmproj" not in f.lower() and os.path.join(here, f) not in m["files"]]
        same = [] if others else near
    return min(same, key=lambda r: r["bytes"]) if same else None


def tools(env=os.environ):
    """{name: path} of the extra programs that are here."""
    home = env.get("USERPROFILE") or os.path.expanduser("~")
    first = lambda *ps: next((p for p in ps if p and os.path.isfile(p)), None)
    w = lambda n: shutil.which(n, path=env.get("PATH"))
    out = {"ffmpeg": w("ffmpeg"), "claude": first(w("claude"), os.path.join(home, ".local", "bin", "claude.exe")), "opencode": first(w("opencode"), os.path.join(home, ".opencode", "bin", "opencode.exe"))}
    return {k: v for k, v in out.items() if v}
