# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# shelf.py - which models are here right now, the archive, and new files.
# Archive = the files move to AI\archive\models (same drive, nothing is copied, overwritten or deleted) and "Bring back" puts files, preset and list entry back.
# Every open page hears about a change within seconds. A chat whose model is gone uses the default one and says so in one line.
import sizes  # one way of counting GB
import hashlib, json, os, re, struct, threading, time
import places

K = CREATE = None
_mx = threading.RLock()
_sig = {"v": None, "scan": 0.0, "sizes": {}}
EVERY = 2.0


def start(k, create, loop=True):
    global K, CREATE
    K, CREATE = k, create
    recover()
    if loop:
        threading.Thread(target=_loop, daemon=True).start()


# ---------------- small helpers ----------------
def root():
    return places.at("archive", "models")


def models_dir():
    return places.at("models")


def _manifest():
    return os.path.join(root(), "manifest.json")


def _read(p, default):
    for again in range(20):
        try:
            with open(p, encoding="utf-8-sig") as f:
                return json.load(f)
        except FileNotFoundError:
            return default
        except PermissionError:             # being replaced this very moment
            if again == 19:
                raise
            time.sleep(0.05)


def _write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".new", "w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    for again in range(60):                 # Windows says no while somebody reads the file: the pages do that all the time
        try:
            return os.replace(p + ".new", p)
        except PermissionError:
            if again == 59:
                raise
            time.sleep(0.05)


def shelved():
    """{line: entry}. An unreadable list is an error, never an empty archive."""
    return _read(_manifest(), {})


def _save(d):
    _write(_manifest(), json.dumps(d, indent=1, ensure_ascii=False))


def _parts(p):
    """All pieces of a model that comes in several files."""
    m = re.search(r"-(\d{5})-of-(\d{5})(\.gguf)$", p, re.I)
    return [p] if not m else [p[:m.start()] + "-%05d-of-%s%s" % (i, m[2], m[3]) for i in range(1, int(m[2]) + 1)]


def files_of(mid):
    """Every file this preset needs."""
    sec = K.ini_sections().get(mid)
    if sec is None:
        f = K.model_file(mid)
        return _parts(f) if f else []
    return [os.path.normpath(x) for k in ("model", "mmproj", "model-draft") if sec.get(k) for x in _parts(sec[k])]


def here(mid):
    """Are its files on this PC? A preset without a known file counts as here: nobody can say otherwise."""
    try:
        return all(os.path.exists(f) for f in files_of(mid))
    except Exception:
        return True


# ---------------- a model that is gone ----------------
def usable(mid):
    return bool(mid) and (mid in K.MODEL_LABELS and mid in K.ini_sections() or bool(K.engines.owner_of(mid))) and here(mid) and not _away(mid)      # an engine of its own needs no name in the list


def _away(mid):
    try:
        return any(mid in e.get("ids", ()) for e in shelved().values())
    except (OSError, ValueError):
        return False


def pick(mid):
    """This model, or the one that stands in for it: the default, else the first uncensored one that is here."""
    if usable(mid) or (mid and mid not in K.MODEL_LABELS and not _away(mid) and mid in K.ini_sections() and here(mid)):
        return mid
    d = K.settings().get("default_model")
    if usable(d):
        return d
    rows = K.models()
    return next((m["id"] for m in rows if m.get("uncensored") and m.get("section") != "Game"), None) or next((m["id"] for m in rows), None) or d or mid


def name_of(mid):
    """Its name, also when it is archived."""
    try:
        for e in shelved().values():
            if mid in e.get("ids", ()):
                return e["name"]
    except (OSError, ValueError):
        pass
    v = K.names.table().get(K.names.line_of(mid)) or {}
    return v.get("name") or (K.MODEL_LABELS.get(mid) or ("The model of this chat",))[0]


def swap(chat):
    """Called before an answer: the chat's own model is gone = use the stand-in, and say it in one plain line."""
    m = chat.get("model")
    if not m:
        return None
    new = pick(m)
    if new == m or not new:
        return None
    chat["model"] = new
    a, b = name_of(m), K.names.label(new)
    if a == b:          # two settings of one model: then what makes them different belongs in the sentence
        size = lambda i: str((K.ini_sections().get(i) or {}).get("ctx-size") or "")
        a, b = ("%s with %dK context" % (x, int(size(i)) // 1024) if size(i).isdigit() else x for x, i in ((a, m), (b, new)))
    off = next((h["drive"] for h in held() if h["id"] == m and h["why"] == "drive"), "")
    if off:
        return "%s lies on the drive %s, which isn't connected. This chat now uses %s. Once the drive is back, you can pick the old one again." % (a, off, b)
    return "%s isn't here any more, so this chat now uses %s." % (a, b)


# ---------------- archive and bring back ----------------
def _users(f, but=()):
    """Which other presets need this file: models.ini, its parked copies and the engines with their own model."""
    f = os.path.normcase(os.path.normpath(f))
    out = [s for s in K.ini_sections() if s not in but and s != "*" and any(os.path.normcase(x) == f for x in files_of(s))]
    for mid, _, _, _ in K.engines.single_models():
        if mid not in but and any(os.path.normcase(os.path.normpath(x)) == f for x in files_of(mid)):
            out.append(mid)
    for line, e in shelved().items():       # an archived model still needs what it shared: without it "Bring back" would bring back nothing
        for p in e.get("presets", ()):
            if p["id"] not in but and any(os.path.normcase(os.path.normpath(x)) == f for w in re.findall(r"(?m)^(?:model|mmproj|model-draft)[ \t]*=[ \t]*([^;\r\n]+)", p["text"]) for x in _parts(w.strip())):
                out.append(line)
    return out


def _why_not(ids):
    rows = {m["id"]: m for m in K.models()}
    if any(rows.get(i, {}).get("status") in ("loaded", "loading") for i in ids):
        return "This model is in use right now. Pick another one first."
    if any(rows.get(i, {}).get("status") == "unknown" for i in ids):
        return "I can't see right now whether this model is in use. Try again in a moment."
    if K.settings().get("default_model") in ids:
        return "This is your default model. Choose another default first."
    if any(K.hardware.is_game(rows[i]) for i in ids if i in rows):
        return "The game model stays where it is."
    if K.reply_streaming() or CREATE.GATE.chats or CREATE.GATE.making or any(j.get("state") == "running" for j in K.all_jobs()):
        return "Something is being made right now. Try again when it is done."
    return None


SEC = r"(?m)^\[%s\][^\r\n]*(?:(?:\r?\n(?![ \t]*\[)[^\r\n]*)*\r?\n(?![ \t]*[\[;#])[ \t]*[^\s\[;#][^\r\n]*)?"      # up to its last real line: comments and blank lines below belong to what follows
SPOT = "; archived, comes back here: "


def _cut(ids):
    """Takes these presets out of models.ini and leaves a marked line in each place. Every other byte stays."""
    with open(K.INI, encoding="utf-8", newline="") as f:
        t = f.read()
    out = []
    for i in ids:
        m = re.search(SEC % re.escape(i), t)
        if m:
            out.append({"id": i, "text": m.group(0)})
            t = t[:m.start()] + SPOT + i + t[m.end():]
    return out, t


def _paste(presets):
    with open(K.INI, encoding="utf-8", newline="") as f:
        t = f.read()
    for p in presets:
        if re.search(r"(?m)^\[%s\]" % re.escape(p["id"]), t):
            continue
        m = re.search(r"(?m)^%s(?=\r?\n|\Z)" % re.escape(SPOT + p["id"]), t)
        nl = "\r\n" if "\r\n" in t else "\n"
        t = t[:m.start()] + p["text"] + t[m.end():] if m else t + ("" if t.endswith("\n") else nl) + nl + p["text"] + nl
    return t


def _move(pairs):
    """[(from, to)]: all or nothing. Never onto an existing file."""
    done = []
    try:
        for a, b in pairs:
            if os.path.exists(b):
                raise FileExistsError("there is already a file at " + b)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            os.rename(a, b)                  # same drive: instant, nothing is copied
            done.append((a, b))
    except OSError:
        for a, b in reversed(done):
            if not os.path.exists(a):
                os.rename(b, a)
        raise


def _reload():
    """The engine reads models.ini again. Models whose preset did not change stay loaded."""
    try:
        K.http("GET", K.ENGINE + "/models?reload=1", timeout=15)
    except Exception as e:
        K.log("engine list reload: %s" % type(e).__name__)


def archive(line):
    try:
        return _archive(line)
    except (OSError, ValueError) as e:
        K.log("archive: %s" % type(e).__name__)
        recover()                           # half done = everything back where it was
        return {"ok": False, "error": "The archive list can't be read or saved right now, so nothing was changed."}


def _archive(line):
    """Puts one model (all its choices) away."""
    with _mx:
        rows = [m for m in K.models() if m["line"] == line]
        if not rows:
            return {"ok": False, "error": "That model isn't in the list."}
        ids = [m["id"] for m in rows]
        why = _why_not(ids)
        if why:
            return {"ok": False, "error": why}
        d = shelved()
        if line in d:
            return {"ok": False, "error": "It is already archived."}
        mine = [f for f in dict.fromkeys(x for i in ids for x in files_of(i)) if os.path.exists(f) and not _users(f, ids)]
        if not mine:
            return {"ok": False, "error": "All its files are also used by another model, so archiving it would free nothing."}
        base = os.path.normcase(models_dir()) + os.sep
        if any(not os.path.normcase(f).startswith(base) for f in mine):
            return {"ok": False, "error": "Its files are not in the models folder, so it stays."}
        if any(K.engines.owner_of(i) for i in ids):
            return {"ok": False, "error": "This model has its own engine, so it stays."}
        presets, ini = _cut(ids)
        with open(K.INI, encoding="utf-8", newline="") as f:
            old = f.read()
        fs = [{"from": f, "to": os.path.join(root(), os.path.relpath(f, models_dir())), "size": os.path.getsize(f)} for f in mine]
        d[line] = {"name": rows[0]["name"], "ids": ids, "files": fs, "presets": presets, "size": sum(f["size"] for f in fs), "date": time.strftime("%Y-%m-%d %H:%M"), "state": "going",
                   "rows": [{k: m.get(k) for k in ("id", "label", "choice", "best", "uncensored")} for m in rows]}
        _save(d)
        try:
            _move([(f["from"], f["to"]) for f in fs])
        except OSError as e:
            d.pop(line)
            _save(d)
            return {"ok": False, "error": "Windows would not move the files (%s), so nothing was changed." % (e.strerror or type(e).__name__)}
        try:
            _backup(old)
            _write(K.INI, ini)
        except OSError:
            _move([(f["to"], f["from"]) for f in fs])
            d.pop(line)
            _save(d)
            return {"ok": False, "error": "The model list could not be saved, so nothing was changed."}
        d[line]["state"] = "away"
        _save(d)
    _after()
    return {"ok": True, "name": d[line]["name"], "gb": sizes.gb(d[line]["size"])}


def archive_files(name, files, note=""):
    try:
        return _archive_files(name, files, note)
    except (OSError, ValueError) as e:
        K.log("archive: %s" % type(e).__name__)
        recover()
        return {"ok": False, "error": "The archive list can't be read or saved right now, so nothing was changed."}


def _archive_files(name, files, note):
    """Model files that no preset uses (test leftovers). Same rules: moved, never overwritten, listed under Archived with "Bring back"."""
    with _mx:
        files = [os.path.normpath(p) for f in files for p in _parts(f)]
        base = os.path.normcase(models_dir()) + os.sep
        for f in files:
            if not os.path.exists(f) or not os.path.normcase(f).startswith(base) or _users(f):
                return {"ok": False, "error": "%s is used, missing or outside the models folder. Nothing was moved." % os.path.basename(f)}
        d, line = shelved(), "file:" + os.path.relpath(files[0], models_dir()).replace("\\", "/")
        if line in d:
            return {"ok": False, "error": "It is already archived."}
        fs = [{"from": f, "to": os.path.join(root(), os.path.relpath(f, models_dir())), "size": os.path.getsize(f)} for f in files]
        d[line] = {"name": name, "ids": [], "files": fs, "presets": [], "size": sum(f["size"] for f in fs), "date": time.strftime("%Y-%m-%d %H:%M"), "state": "going", "rows": [], "note": note}
        _save(d)
        try:
            _move([(f["from"], f["to"]) for f in fs])
        except OSError as e:
            d.pop(line)
            _save(d)
            return {"ok": False, "error": "Windows would not move the files (%s), so nothing was changed." % (e.strerror or type(e).__name__)}
        d[line]["state"] = "away"
        _save(d)
    _after(False)
    return {"ok": True, "name": name, "line": line, "gb": sizes.gb(d[line]["size"])}


def _after(engine=True):
    """The move is done and saved. Trouble with telling others about it must not sound like "nothing was changed"."""
    for f in ([_reload] if engine else []) + [tell]:
        try:
            f()
        except Exception as x:
            K.log("archive: done, but %s: %s" % (f.__name__, type(x).__name__))


def _backup(text):
    _write(K.own_name(places.at("backups", "models.ini.before-archive-") + time.strftime("%Y%m%d-%H%M%S")), text)


def restore(line):
    try:
        return _restore(line)
    except (OSError, ValueError) as e:
        K.log("archive: %s" % type(e).__name__)
        recover()                           # half back = all the way back
        try:
            if line not in shelved():
                return {"ok": True, "name": name_of(line)}
        except (OSError, ValueError):
            pass
        return {"ok": False, "error": "The archive list can't be read or saved right now. Try again in a moment."}


def _restore(line):
    """The "Bring back" button: files, preset and list entry are back where they were."""
    with _mx:
        d = shelved()
        e = d.get(line)
        if not e:
            return {"ok": False, "error": "It isn't in the archive."}
        twice = [f["from"] for f in e["files"] if os.path.exists(f["to"]) and os.path.exists(f["from"])]
        if twice:
            return {"ok": False, "error": "This file is in your models folder already, so the copy stays in the archive: " + ", ".join(os.path.basename(x) for x in twice)}
        gone = [f["to"] for f in e["files"] if not os.path.exists(f["to"]) and not os.path.exists(f["from"])]
        if gone:
            return {"ok": False, "error": "Some of its files are missing from the archive folder, so it can't come back: " + ", ".join(os.path.basename(x) for x in gone)}
        e["state"] = "coming"
        _save(d)
        try:
            _move([(f["to"], f["from"]) for f in e["files"] if os.path.exists(f["to"])])
            _write(K.INI, _paste(e["presets"]))
        except OSError as x:
            e["state"] = "away"
            for f in e["files"]:            # whatever came back goes away again: the archive list must stay true
                if os.path.exists(f["from"]) and not os.path.exists(f["to"]):
                    os.rename(f["from"], f["to"])
            _save(d)
            return {"ok": False, "error": "Windows would not move the files (%s), so it stays in the archive." % (x.strerror or type(x).__name__)}
        d.pop(line)
        _save(d)
    _after()
    return {"ok": True, "name": e["name"]}


def recover():
    """A move was interrupted (power, a file that was busy): finish it backwards, so the model is simply there again. The watcher calls this too."""
    n = 0
    try:
        with _mx:
            d = shelved()
            for line, e in list(d.items()):
                if e.get("state") not in ("going", "coming"):
                    continue
                for f in e["files"]:
                    if os.path.exists(f["to"]) and not os.path.exists(f["from"]):
                        os.makedirs(os.path.dirname(f["from"]), exist_ok=True)
                        os.rename(f["to"], f["from"])
                _write(K.INI, _paste(e["presets"]))
                both = [f for f in e["files"] if os.path.exists(f["to"]) and os.path.exists(f["from"])]
                d.pop(line)
                if both:                    # it was downloaded again meanwhile: the copy in the archive must not be forgotten
                    d[line] = dict(e, files=both, presets=[], ids=[], state="away", size=sum(f["size"] for f in both))
                _save(d)
                n += 1
                K.log("archive: finished an interrupted move, the model is back")
    except (OSError, ValueError) as e:
        K.log("archive list: %s" % type(e).__name__)
    if n:
        _reload()                           # the engine may have read the short list in between
        tell()


def view():
    """For the "Archived" group."""
    try:
        return [{"line": k, "name": e["name"], "gb": sizes.gb(e.get("size", 0)), "date": e.get("date", ""), "rows": e.get("rows", [])} for k, e in shelved().items() if e.get("state") == "away"]
    except (OSError, ValueError):
        return []


# ---------------- new model files ----------------
_KINDS = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?", 10: "<Q", 11: "<q", 12: "<d"}


def facts(path):
    """What a GGUF file says about itself: {"general.name": ..., "general.architecture": ...}. Damaged or half-downloaded = ValueError."""
    out = {}
    with open(path, "rb") as f:
        def num(fmt):
            b = f.read(struct.calcsize(fmt))
            if len(b) < struct.calcsize(fmt):
                raise ValueError("too short")
            return struct.unpack(fmt, b)[0]

        def text():
            n = num("<Q")
            if n > 1 << 24:
                raise ValueError("not a GGUF text")
            b = f.read(n)
            if len(b) < n:
                raise ValueError("too short")
            return b.decode("utf-8", "replace")

        if f.read(4) != b"GGUF":
            raise ValueError("not a GGUF file")
        num("<I")
        num("<Q")
        for _ in range(min(num("<Q"), 200)):
            k, kind = text(), num("<I")
            if kind == 9:
                break                       # the word lists come after the general facts
            v = text() if kind == 8 else num(_KINDS[kind]) if kind in _KINDS else None
            if v is None:
                raise ValueError("unknown kind")
            out[k] = v
    return out


_BLOCKS = {0: (1, 4), 1: (1, 2), 2: (32, 18), 3: (32, 20), 6: (32, 22), 7: (32, 24), 8: (32, 34), 10: (256, 84), 11: (256, 110), 12: (256, 144), 13: (256, 176), 14: (256, 210), 16: (256, 66), 17: (256, 74),
           18: (256, 98), 20: (32, 18), 21: (256, 110), 22: (256, 82), 23: (256, 136), 24: (1, 1), 25: (1, 2), 26: (1, 4), 27: (1, 8), 28: (1, 8), 29: (256, 56), 30: (1, 2), 39: (32, 17)}     # kind of number: (how many, bytes), measured on 49 real files


def _all_there(path):
    """Is the whole file here? A stalled download has its beginning, but not its last part."""
    skip = {k: struct.calcsize(v) for k, v in _KINDS.items()}
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        def num(fmt):
            b = f.read(struct.calcsize(fmt))
            if len(b) < struct.calcsize(fmt):
                raise ValueError("too short")
            return struct.unpack(fmt, b)[0]

        def jump(n):
            if n < 0 or f.tell() + n > size:
                raise ValueError("too short")
            f.seek(n, 1)

        if f.read(4) != b"GGUF":
            return False
        num("<I")
        tensors, facts_n, align = num("<Q"), num("<Q"), 32
        for _ in range(facts_n):
            k = f.read(num("<Q") & 0xFFFFFF)
            kind = num("<I")
            if kind == 8:
                jump(num("<Q"))
            elif kind == 9:
                kind, n = num("<I"), num("<Q")
                if kind == 8:
                    for _ in range(n):
                        jump(num("<Q"))
                else:
                    jump(n * skip[kind])
            elif k == b"general.alignment" and kind == 4:
                align = num("<I") or 32
            else:
                jump(skip[kind])
        last = 0
        for _ in range(tensors):
            jump(num("<Q"))
            n = 1
            for _ in range(num("<I")):
                n *= num("<Q")
            block, bytes_ = _BLOCKS.get(num("<I"), (0, 0))       # a kind we don't know: at least its first byte must be there
            last = max(last, num("<Q") + (n // block * bytes_ if block and n % block == 0 else 1))
        if (f.tell() + align - 1) // align * align + last > size and tensors:
            return False
        f.seek(max(0, size - 65536))
        return any(f.read())                # some programs reserve the full size first: still empty at the end = not done


METHOD = r"(?:UD-)?(?:IQ\d_[A-Z]+|Q\d_K(?:_[A-Z]+)?|Q\d_\d|MXFP4|BF16|F16)"


def readable(path):
    """(name, uncensored) from the file's own facts. What it does not say is left out."""
    g, stem = facts(path), re.sub(r"-\d{5}-of-\d{5}$", "", os.path.splitext(os.path.basename(path))[0])
    said = str(g.get("general.name") or "").strip()
    file = re.sub(r"[-_. ]*" + METHOD + r"(?![A-Za-z0-9])", "", stem, flags=re.I)
    vague = not re.search(r"\d", re.sub(METHOD + r"(?![A-Za-z0-9])", "", said, flags=re.I)) and re.search(r"\d", file) and not re.match(r"sha256-", file)       # some files only call themselves "Ours": the file name says more
    base = re.sub(r"[-_]+", " ", file if vague else said or file or stem)
    size = str(g.get("general.size_label") or "").strip()
    free = bool(re.search(r"uncensored|abliterated|heretic", said + " " + stem, re.I))
    m = re.search(METHOD + r"(?![A-Za-z0-9])", stem, re.I)
    base = re.sub(r"\b(uncensored|abliterated|heretic|gguf|it|instruct|%s)\b" % METHOD, " ", base, flags=re.I)
    base = re.sub(r"\s+", " ", base).strip(" -_.") or stem
    if re.fullmatch(r"\d+(\.\d+)?[BM]", size) and not re.search(r"\b\d+(\.\d+)?[BM]\b", base):
        base += " " + size
    return base + (" (uncensored)" if free else "") + (" (%s)" % m[0].upper() if m else ""), free


def _found():
    return os.path.join(K.DATA, "seen-model-files.json")


def look():
    """New chat models in the models folder get a preset and a line in the list. The first look only remembers what is there."""
    now = {}
    for d, sub, fs in os.walk(models_dir()):
        if os.path.relpath(d, models_dir()).count(os.sep) >= 2:
            sub[:] = []
        for f in fs:
            if f.lower().endswith(".gguf") and not re.search(r"mmproj|^mtp-|mtp-head|d-?flash|d-?spark|draft|eagle\d*[-_]|embedding|imatrix", f, re.I) and not re.search(r"-0000[2-9]-of-|-000[1-9]\d-of-", f):
                p = os.path.join(d, f)
                try:
                    st = [os.stat(x) for x in _parts(p)]
                    now[p] = [sum(s.st_size for s in st), max(s.st_mtime for s in st)]      # some programs reserve the full size first: then only the time changes
                except OSError:
                    pass                    # a piece is still missing: later
    seen = _read(_found(), None)
    if seen is None:
        _write(_found(), json.dumps(sorted(now), indent=1))
        return []
    came = [p for p in now if p not in seen]
    ready = [p for p in came if _sig["sizes"].get(p) == now[p]]       # the size did not change since the last look: the download is done
    _sig["sizes"] = {p: now[p] for p in came}
    new, before = [], len(seen)
    for p in ready:
        if _sig.setdefault("bad", {}).get(p) == now[p]:
            continue                        # looked at already, not readable or not complete, and not changed since
        if any(_parts(s.get("model", ""))[0].lower() == p.lower() for s in K.ini_sections().values()):
            seen.append(p)
            continue
        try:
            name, free = readable(p)
            if not all(_all_there(x) for x in _parts(p)):
                raise ValueError("not complete")
        except OSError:
            continue                        # another program holds it right now: next time
        except (ValueError, struct.error, KeyError):
            _sig["bad"][p] = now[p]         # not readable (yet): not in the list
            continue
        _add(p, name, free)
        seen.append(p)
        new.append(name)
    if len(seen) != before:
        _write(_found(), json.dumps(sorted(seen), indent=1))
    if new:
        _reload()
    return new


def _add(p, name, free):
    mid = "new-" + re.sub(r"[^a-z0-9]+", "-", os.path.splitext(os.path.basename(p))[0].lower()).strip("-")[:40] + "-" + hashlib.sha1(os.path.normcase(os.path.relpath(p, models_dir())).encode()).hexdigest()[:6]      # two files with the same name in two folders are two models
    with _mx:
        with open(K.INI, encoding="utf-8", newline="") as f:
            t = f.read()
        while "[%s]" % mid in t or _away(mid):
            mid += "x"
        nl = "\r\n" if "\r\n" in t else "\n"
        reg = _read(K.MODELS_JSON, {})
        reg.setdefault("labels", {})[mid] = [name, "Found in your models folder.", "Work - {all_cards}", free, None]
        _backup(t)
        _write(K.MODELS_JSON, json.dumps(reg, indent=1, ensure_ascii=False))
        _write(K.INI, t + ("" if t.endswith("\n") else nl) + nl + nl.join(["[%s]" % mid, "device = " + K.hardware.default_device(), "model = " + p, "ctx-size = 32768", ""]))


# ---------------- every page knows at once ----------------
def held():
    """Entries of models.ini that stand there and are not in the list, and why. It left them out without a word (two copies whose drafter file lay elsewhere)."""
    out, has = [], K.state.get("engine_has")
    try:
        for i, s in K.ini_sections().items():
            if i == "*" or not s.get("model") or i.startswith(("bv-", "dv-")) or i not in K.MODEL_LABELS or _away(i) or K.engines.owner_of(i):
                continue
            word = K.names.drafter(s); row = {"id": i, "name": name_of(i) + (" \u00b7 " + word if word else ""), "section": i}
            gone = next((f for f in files_of(i) if not os.path.exists(f)), None)
            if gone:
                d = os.path.splitdrive(gone)[0]
                out.append({**row, "why": "drive" if re.fullmatch("[A-Za-z]:", d) and not os.path.exists(d + "\\") else "file", "drive": d, "file": gone})       # unplugged isn't deleted
            elif has is not None and i not in has:
                out.append({**row, "why": "engine"})
    except Exception as e:
        K.log("entries not in the list: %s" % type(e).__name__)
    return out


def _mark():
    out = []
    for p in (K.INI, K.MODELS_JSON, os.path.join(K.HOME, "config", "names.json"), os.path.join(K.HOME, "config", "engines.json"), _manifest(), os.path.join(K.DATA, "model-memory.json")):
        try:
            out.append(os.path.getmtime(p))
        except OSError:
            out.append(0)
    ids = [i for i in K.ini_sections() if i in K.MODEL_LABELS]
    if any(h["why"] == "engine" for h in held()):          # the engine may have read the new list since
        K.models()
    return out, [here(i) for i in ids], sorted((k, round(v)) for k, v in K.measured_speeds().items()), K.settings().get("default_model"), [(h["id"], h["why"]) for h in held()]


def tell():
    K.publish("models", {"models": K.models(), "archived": view(), "held": held()})


def tick():
    if time.time() - _sig["scan"] > 10:
        _sig["scan"] = time.time()
        try:
            if any(e.get("state") != "away" for e in shelved().values()):
                recover()
            _sig["list"] = ""
        except (OSError, ValueError) as x:  # a damaged archive list must not hide new models, and is said once
            if _sig.get("list") != type(x).__name__:
                _sig["list"] = type(x).__name__
                K.log("archive list: %s" % type(x).__name__)
        look()
    v = _mark()
    if _sig["v"] is not None and v != _sig["v"]:
        tell()
    _sig["v"] = v


def _loop():
    said = None
    while True:
        try:
            tick()
            said = None
        except Exception as e:
            if said != type(e).__name__:    # once, not every two seconds for months
                said = type(e).__name__
                K.log("model list watcher: %s" % said)
        time.sleep(EVERY)
