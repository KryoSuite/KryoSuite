# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# tidy.py (0.2.21) - "Put older files in order": what was made before My Creations existed is moved there. The person sees the plan first and presses the button.
# Nothing is deleted. Every move is written down before it happens (data\made\sorted\<time>.jsonl), so it can be stopped, gone on with after a power cut, and undone.
# What private chats made stays where it is and is only counted. Links to other places are never followed.
import ctypes, hashlib, json, os, re, threading, time
import create_api, filing, places
K = None
LOGS = os.path.join(filing.MADE, "sorted")
S = {"state": "", "done": 0, "of": 0, "say": "", "id": None}
_go, _plan = threading.Lock(), {}
_DATE = re.compile(r"^(?:\d{6}|\d{8}-\d{6})[_-]+|_s\d+$|_[0-9a-f]{4}$|^(?:edit_|preset_|clone_|design_|upscale_image_|precise_edit_|cutout_|smooth_video_|quick_upscale_)+")


def start(k):
    global K
    K = k


def _link(p):
    try:
        return bool(os.lstat(p).st_file_attributes & 0x400)
    except OSError:
        return True


def _walk(top):
    todo = [top]
    while todo:
        d = todo.pop()
        try:
            es = sorted(os.scandir(d), key=lambda e: e.name)
        except OSError:
            continue
        for e in es:
            if _link(e.path):
                continue
            if e.is_dir(follow_symlinks=False):
                todo.append(e.path)
            else:
                yield e.path


def _name(p, note):
    words = str((note or {}).get("original_text") or (note or {}).get("prompt_sent") or (note or {}).get("text") or "").strip()
    if words:
        return filing.thing(words, "")
    s = os.path.splitext(os.path.basename(p))[0]
    for _ in range(3):
        s = _DATE.sub("", s)
    return filing.thing(s.replace("-", " ").replace("_", " "), "") if re.search(r"[^\W\d_]{2}", s) else ""


def look():
    """The plan. Nothing is changed. -> rows of {"do", "files", "kind", "name", "project", "when"}, and what stays"""
    import moveit
    rows, stay = [], {"private": 0, "open": 0, "yours": 0}; free, own, bad = moveit.chats()
    marks = moveit.Out(own, moveit.tops()); private = lambda ps: bool(marks.group(ps, True)); now, seen = time.time(), set()
    fresh = lambda ps: any(now - os.path.getmtime(p) < 120 for p in ps)

    def add(do, files, kind, name, when, **more):
        if private(files):
            stay["private"] += 1
        elif fresh(files):
            stay["open"] += 1
        else:
            rows.append(dict(do=do, files=files, kind=kind, name=name, project=None, when=when, **more))
    for shelf in create_api.SHELVES:
        base = os.path.join(create_api.OUT, shelf)
        for day in os.listdir(base) if os.path.isdir(base) and not _link(base) else ():
            for x in os.listdir(os.path.join(base, day)) if os.path.isdir(os.path.join(base, day)) and not _link(os.path.join(base, day)) else ():
                d = os.path.join(base, day, x); it = create_api._item(d) if not _link(d) else None
                if it and os.path.isfile(os.path.join(d, it.get("main") or "?")):
                    fs = list(_walk(d)); seen |= {filing._k(f) for f in fs}; add("job", fs, None, None, it.get("time"), dir=d)
    groups = {}
    for top in ("images", "videos", "voices", "music", "creations"):
        for f in _walk(places.at(top)) if os.path.isdir(places.at(top)) and not _link(places.at(top)) else ():
            if filing._k(f) not in seen and filing.shelf(f) and os.path.basename(f).lower() not in filing._KEEP:
                groups.setdefault((os.path.dirname(f), os.path.basename(f).split(".prompt.json")[0] if f.endswith(".prompt.json") else os.path.splitext(os.path.basename(f))[0]), []).append(f)
    for (d, stem), fs in groups.items():
        big = [f for f in fs if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mov", ".wav", ".mp3", ".flac", ".m4a", ".ogg", ".mid", ".glb", ".stl", ".blend", ".obj", ".fbx"))]
        if not big:
            stay["yours"] += len(fs); continue
        main = sorted(big, key=lambda f: (f.lower().endswith((".stl", ".mp3")), f))[0]; note = filing.card(main) or filing._read(os.path.splitext(main)[0] + ".json", None)
        add("files", [main] + [f for f in fs if f != main], filing.shelf(main), _name(main, note if isinstance(note, dict) else None), os.path.getmtime(main))
    root = os.path.join(create_api.OUT, "programs")
    for x in os.listdir(root) if os.path.isdir(root) and not _link(root) else ():
        d = os.path.join(root, x)
        if os.path.isdir(d) and not _link(d) and os.path.isfile(os.path.join(d, "source", "program.json")):
            fs = list(_walk(d)); add("program", fs, "Programs", x, max(map(os.path.getmtime, fs)), dir=d)
    ws = K.settings()["workspace"]
    if os.path.isdir(ws) and not moveit.too_wide(ws) and not _link(ws):
        folders = [p.get("folder") for p in K.projects().values() if isinstance(p, dict) and p.get("folder")]; used = set()
        if not any(filing._k(ws) == filing._k(f) for f in folders):
            pages = [os.path.join(ws, f) for f in sorted(os.listdir(ws)) if f.lower().endswith((".html", ".htm")) and not _link(os.path.join(ws, f))]
            inner = {filing._k(x) for p in pages for x in filing.needs(p)}
            for p in pages:
                if filing._k(p) not in inner:
                    add("page", [p] + filing.needs(p), "Web pages", None, os.path.getmtime(p))
        docs = os.path.join(ws, "Documents")
        for f in sorted(os.listdir(docs)) if os.path.isdir(docs) and not _link(docs) else ():
            if f.lower().endswith(".docx") and not f.startswith("~$"):
                add("files", [os.path.join(docs, f)], "Documents", filing.slug(os.path.splitext(f)[0]), os.path.getmtime(os.path.join(docs, f)))
    where, names = {filing._k(f): r for r in rows for f in r["files"]}, set(K.projects())
    for cid in free:                                 # a chat of a project made it: it goes to that project
        c = K.load_chat(cid)
        if isinstance(c, dict) and c.get("project") in names:
            for m in re.findall(r"(?i)[a-z]:\\[^\n\"<>|*?]+?\.\w{2,5}\b", json.dumps(c.get("messages") or [], ensure_ascii=False).replace("\\\\", "\\")):
                r = where.get(filing._k(m))
                if r and r["project"] is None:
                    r["project"] = c["project"]
    return rows, stay


def summary(rows, stay):
    n = {}
    for r in rows:
        k = r["kind"] or {"3d": "3D models", "songs": "Music", "sounds": "Sounds", "materials": "Pictures"}.get(os.path.basename(os.path.dirname(os.path.dirname(r.get("dir") or ""))), "Pictures")
        n[k] = n.get(k, 0) + 1
    return {"kinds": n, "things": len(rows), "files": sum(len(r["files"]) for r in rows), "projects": len({r["project"] for r in rows if r["project"]}), "unsorted": sum(not r["name"] and r["do"] == "files" for r in rows),
            "stay": stay, "to": filing.ROOT, "id": None}


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class Log:
    def __init__(self, i):
        os.makedirs(LOGS, exist_ok=True); self.p = os.path.join(LOGS, i + ".jsonl")

    def put(self, **r):
        with open(self.p, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush(); os.fsync(f.fileno())

    def rows(self):
        out = []
        try:
            with open(self.p, encoding="utf-8") as f:
                for x in f:
                    try:
                        out.append(json.loads(x))
                    except ValueError:            # the power went while this line was written: the move it names had not begun
                        pass
        except OSError:
            pass
        return out


def _run(rows, i):
    log = Log(i); moved, left = [], 0

    def step(a, b):
        whole = os.path.isfile(a); h = _sha(a) if whole else None
        log.put(a=a, b=b, h=h); filing.move(a, b); moved.append((a, b))
        if whole and _sha(b) != h:
            filing.move(b, a); raise OSError("changed on the way")
        return b
    for n, r in enumerate(rows):
        if S["state"] != "going":
            break
        S.update(done=n); held = None
        try:
            if not all(os.path.isfile(f) for f in r["files"]):
                continue                             # gone or sorted since the plan was made
            if os.path.splitdrive(r["files"][0])[0].lower() != os.path.splitdrive(filing.ROOT)[0].lower():
                left += 1; continue                  # another drive: that would be copying, not moving
            if r["do"] == "job":
                it = create_api._item(r["dir"]); log.put(job=it["id"]); create_api.shelve(r["dir"], it, r["project"], None, step)
            elif r["do"] == "page":
                filing.page(r["files"][0], r["project"], step, r["when"], lambda to: log.put(hold=to), lambda a, b: log.put(copy=b, h=_sha(a)))
            elif r["do"] == "program":
                base = os.path.join(filing.project_folder(r["project"]) if r["project"] else filing.ROOT, "Programs", filing.folder_name(r["name"])); day = time.strftime("%Y-%m-%d", time.localtime(r["when"])); to, k = os.path.join(base, day), 2
                while os.path.exists(to):
                    to, k = os.path.join(base, "%s-%d" % (day, k)), k + 1
                step(r["dir"], to); log.put(way=r["dir"], to=to); _way(r["dir"], to)
            else:
                main = r["files"][0]; note = filing.card(main); kind = r["kind"]
                to = filing.place(kind, "", os.path.splitext(main)[1].lower(), r["project"], r["name"] or "unsorted", r["when"]); log.put(hold=to); held = to; stem = os.path.splitext(to)[0]
                if note is not None:
                    filing.set_card(to, note)
                for f in r["files"]:
                    e = ".prompt.json" if f.endswith(".prompt.json") else os.path.splitext(f)[1].lower()
                    note_file = e in (".prompt.json", ".json", ".txt") and kind != "Documents"
                    step(f, os.path.join(filing.MADE, "work", "sorted-" + i, "%d-%s" % (n, os.path.basename(f))) if note_file else stem + e)
        except Exception as e:                       # one that is open somewhere stays; the others go on. A full drive ends it
            held and filing.give_back(held)
            left += 1; K.log("MY CREATIONS sort: %s" % type(e).__name__)
            if getattr(e, "errno", 0) == 28 or getattr(e, "winerror", 0) in (39, 112):
                S.update(state="full"); break
    try:
        log.put(end=True, left=left)
    except OSError:
        pass
    for a, _ in moved:                               # empty folders of the older layout
        d = os.path.dirname(a)
        for _ in range(2):
            try:
                os.rmdir(d); d = os.path.dirname(d)
            except OSError:
                break
    n = len(moved); S.update(state="", done=len(rows), id=i, say={"full": "The drive is full, so I stopped. What was moved is fine, the rest is where it was.", "stop": "Stopped. What was moved is fine, the rest is where it was."}.get(S["state"], "Done. " + ("%d %s left where %s: open somewhere or on another drive." % (left, "was" if left == 1 else "were", "it was" if left == 1 else "they were") if left else "Everything is in My Creations.")))


def _way(old, new):
    """A program's old place still leads to it, so the person's own shortcuts and pinned buttons go on working."""
    try:
        import _winapi
        _winapi.CreateJunction(new, old)
    except (OSError, ImportError, AttributeError):
        pass


def undo(i):
    log = Log(i); rows = log.rows(); left = 0
    for r in reversed(rows):
        try:
            if r.get("way"):
                if _link(r["way"]) and os.path.isdir(r["way"]):
                    os.rmdir(r["way"])               # only the sign, never what it leads to
            elif r.get("job"):
                p = os.path.join(create_api.RECORDS, r["job"] + ".json")
                if os.path.isfile(p):
                    os.remove(p)
            elif r.get("hold"):
                filing.give_back(r["hold"])
            elif r.get("copy"):
                if os.path.isfile(r["copy"]) and _sha(r["copy"]) == r["h"]:      # a copy we made for a page, still the same
                    os.remove(r["copy"]); filing.tidy_up(os.path.dirname(r["copy"]))
            elif r.get("a"):
                b = filing.now(r["b"])
                if os.path.exists(b) and not os.path.exists(r["a"]):
                    filing.move(b, r["a"]); filing.tidy_up(os.path.dirname(b))
        except OSError:
            left += 1
    log.put(undone=True, left=left)
    return left


def last():
    """The last time it was sorted, when it can still be undone or was cut off."""
    try:
        fs = sorted(f for f in os.listdir(LOGS) if f.endswith(".jsonl"))
    except OSError:
        return None
    for f in reversed(fs):
        r = Log(f[:-6]).rows()
        if r and not any(x.get("undone") for x in r):
            return {"id": f[:-6], "cut": not any(x.get("end") for x in r) and S["id"] != f[:-6] or False, "files": sum(bool(x.get("a")) for x in r)}
    return None


def handle(b):
    """POST /api/made-sort {"do": "look" | "start" | "stop" | "undo" | ""}"""
    do = b.get("do")
    if do == "stop" and S["state"] == "going":
        S.update(state="stop")
    elif do in ("look", "start", "undo"):
        if not _go.acquire(blocking=False):
            return dict(S, say="It is still working on this.")
        try:
            if do == "look":
                rows, stay = look(); _plan.clear(); _plan.update(rows=rows, sum=dict(summary(rows, stay), id=time.strftime("%Y%m%d-%H%M%S")))
                return dict(S, plan=_plan["sum"], last=last())
            if do == "start":
                if not _plan or b.get("id") != _plan["sum"]["id"]:
                    return dict(S, say="Look at the plan again first.")
                rows, i = _plan["rows"], _plan["sum"]["id"]; _plan.clear(); S.update(state="going", done=0, of=len(rows), say="", id=i)

                def work():
                    try:
                        _run(rows, i)
                    except Exception as e:
                        S.update(state="", say="It stopped (%s). What was moved is fine, the rest is where it was." % type(e).__name__)
                threading.Thread(target=work, daemon=True).start()
            else:
                l = last(); n = undo(l["id"]) if l and S["state"] != "going" else 0; S.update(say="Everything is back where it was." if not n else "%d could not be moved back: open somewhere. Close it and press Undo again." % n)
        finally:
            _go.release()
    return dict(S, last=last() if S["state"] != "going" else None)
