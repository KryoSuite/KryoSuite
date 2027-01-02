# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""creations.py - the folder for what a person makes: one they can find, KryoSuite in their own user folder, or the one they choose.
Settings, chats and the program stay where they are. The setup uses the first half (no other part of KryoSuite is needed for it); the app uses both.
Moving what is there already: only after a click. New things go to the new folder at once; each old file is renamed (same drive) or copied, compared and only then taken away
(other drive, filing.move). It can be stopped at any file and goes on later. Nothing is ever written over: a file that is there already with other content stays in both places and is named."""
import os, re, shutil, sys, threading, time

KINDS = ("3D models", "Pictures", "Videos", "Music", "Voice", "Sounds", "Documents", "Programs", "Web pages", "Projects")
_key = lambda p: os.path.normcase(os.path.realpath(p)).rstrip("\\")


def _in(p, top):
    return (_key(p) + "\\").startswith(_key(top) + "\\")


def ours(p):
    """Empty, not there yet, or a creations folder from before (after a new install they are found again)."""
    try: names = [n for n in os.listdir(p) if n.lower() not in ("desktop.ini", "thumbs.db")]
    except FileNotFoundError: return True
    except OSError: return False
    return not names or all(n in KINDS for n in names if os.path.isdir(os.path.join(p, n))) and any(n in KINDS for n in names)


def cloud(p, env=None):
    """A folder that Microsoft's OneDrive copies to its servers."""
    e = os.environ if env is None else env
    return any(x and _in(p, x) for x in (e.get("OneDrive"), e.get("OneDriveConsumer"), e.get("OneDriveCommercial")))


def default(root, env=None):
    e = os.environ if env is None else env; home = e.get("KRYO_CREATIONS") or e.get("USERPROFILE") or os.path.expanduser("~")          # KRYO_CREATIONS: our tests, so that none makes a folder in a real user folder
    for n in ["KryoSuite", "KryoSuite creations"] + ["KryoSuite creations %d" % k for k in range(2, 50)]:
        p = os.path.join(home, n)
        if not _in(root, p) and not _in(p, root) and ours(p): return p
    return os.path.join(home, "KryoSuite creations")


def check(p, root, env=None):
    """-> (the folder that will be used, "" or why not). A folder with other things in it gets a folder KryoSuite inside, so nothing is mixed up. Nothing is made here."""
    e = os.environ if env is None else env; p = str(p or "").strip().strip('"')
    if not re.match(r"[A-Za-z]:[\\/]", p): return "", "Please choose a folder on a drive of this PC."
    p = os.path.abspath(p)
    if not os.path.isdir(os.path.splitdrive(p)[0] + "\\"): return "", "This drive isn't there."
    if os.path.isfile(p): return "", "This is a file. Please choose a folder."
    if not ours(p) or os.path.dirname(p) == p: p = os.path.join(p, "KryoSuite")
    if not ours(p): p = next(x for x in (p + " creations" + (" %d" % k if k > 1 else "") for k in range(1, 99)) if ours(x))
    if _in(p, root) or _in(root, p): return "", "This is KryoSuite's own program folder. Choose another one, so that your creations are easy to find and stay when KryoSuite is removed."
    for x in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        if e.get(x) and _in(p, e[x]): return "", "This folder belongs to Windows or to programs. Please choose another one."
    if len(p) > 120: return "", "This folder's name is too long for Windows. Please choose a shorter one."
    try:                                  # may something be written there? One empty try-out file, gone again at once
        up = p
        while not os.path.isdir(up): up = os.path.dirname(up)
        t = os.path.join(up, ".kryosuite-%d-%d" % (os.getpid(), time.time_ns())); open(t, "xb").close(); os.remove(t)
    except OSError: return "", "KryoSuite isn't allowed to write there. Please choose another folder."
    return p, ""


# ---------------------------------------------------------------- the app
K = None
NOW = {"state": "", "done": 0, "of": 0, "bytes": 0, "say": "", "left": []}
_one, _stop = threading.Lock(), threading.Event()


def start(k):
    """A move that was cut off (Exit, power), or left something that was open, goes on by itself: the person has said yes to it already. Not after Stop."""
    global K
    K = k; import filing; filing.OLD = k.places.get("creations_from") or filing.ROOT
    if not k.places.mine and k.places.get("creations_from") and not k.places.get("creations_paused") and _files(_old()): _go()


def _old():
    """Where creations were kept before: <install>\\data\\output\\My Creations, or the folder before the newest change."""
    import filing, places
    o = places.get("creations_from") or os.path.join(places.get("output"), filing.NAME); return os.path.abspath(o)


def _files(top):
    out, todo = [], [top]
    while todo:
        d = todo.pop()
        try: es = sorted(os.scandir(d), key=lambda x: x.name.lower())
        except OSError: continue
        for x in es:
            try:
                if os.lstat(x.path).st_file_attributes & 0x400 and (x.is_symlink() or os.path.isjunction(x.path)): continue      # a link to another place stays where it is
                if x.is_dir(follow_symlinks=False): todo.append(x.path)
                else: out.append((x.path, x.stat(follow_symlinks=False).st_size))
            except OSError: pass
    return out


def view():
    """For Settings and the one question."""
    import filing, places
    if places.mine: return {"at": filing.ROOT, "mine": True}
    c = places.get("creations"); r = {"at": filing.ROOT, "chosen": bool(c), "cloud": cloud(filing.ROOT), "job": dict(NOW, left=NOW["left"][:20]), "ask": False}
    if places.get("creations_from"): r["behind"] = len(_files(_old()))
    if not c:
        fs = _files(filing.ROOT); to = default(places.ROOT); r.update(to=to, to_cloud=cloud(to), files=len(fs), bytes=sum(s for _, s in fs), ask=not places.get("creations_asked"))
    return r


def choose(p=None):
    """The person's click. -> view() or {"error"}"""
    import filing, places
    if places.mine: return {"error": "This KryoSuite keeps its creations in its own place."}
    if not _one.acquire(False): return {"error": "Your creations are being moved right now."}
    _one.release()
    to, why = check(p or default(places.ROOT), places.ROOT)
    if why: return {"error": why}
    was = os.path.abspath(filing.ROOT)
    if _key(to) == _key(was): return view()
    if _in(to, was) or _in(was, to): return {"error": "One folder would lie inside the other. Please choose another one."}
    fs = _files(was); need = sum(s for _, s in fs)
    if fs and os.path.splitdrive(to)[0].lower() != os.path.splitdrive(was)[0].lower():
        free = shutil.disk_usage(os.path.splitdrive(to)[0] + "\\").free
        if free < need + (500 << 20): return {"error": "There isn't enough room on drive %s. Nothing was changed." % os.path.splitdrive(to)[0]}
    os.makedirs(to, exist_ok=True)
    places.save({"creations": to, "creations_asked": True, "creations_paused": False, "creations_from": was}); filing.ROOT, filing.OLD = to, was       # from now on new things go there
    NOW.update(state="done", say="Done. Your creations are in %s." % to)
    if fs: filing.remember([(was, to)]); _go()      # an old link in a chat finds its file in the new folder as soon as it is there, and until then in the old one
    return view()


def later():
    import places
    if not places.mine: places.save({"creations_asked": True})
    return view()


def _go():
    NOW.update(state="moving", done=0, of=len(_files(_old())), say="", left=[])          # said before the work begins: the page asks at once
    threading.Thread(target=_move, daemon=True).start()


def _same(a, b):
    import filing
    return os.path.getsize(a) == os.path.getsize(b) and filing._sum(a) == filing._sum(b)


def _move():
    import filing, places
    if not _one.acquire(False): return
    try:
        was, to = _old(), filing.ROOT; fs = _files(was); _stop.clear(); NOW.update(state="moving", done=0, of=len(fs), bytes=sum(s for _, s in fs), say="", left=[])
        for a, _ in fs:
            if _stop.is_set(): break
            b = os.path.join(to, os.path.relpath(a, was))
            try:
                if os.path.exists(b) and os.path.getsize(b) and _same(a, b): os.remove(a)          # cut off between copy and clearing: the same file is there
                elif os.path.exists(b) and os.path.getsize(b): NOW["left"].append(a)
                else: filing.step_over(a, b)
            except OSError as e:
                NOW["left"].append(a)
                if e.errno == 28 or getattr(e, "winerror", 0) in (39, 112): NOW["say"] = "The drive is full, so the rest stayed where it was. Make some room and try again."; break
            NOW["done"] += 1
        for d, _, _ in os.walk(was, topdown=False):          # rmdir never takes a folder with something in it
            try: os.rmdir(d)
            except OSError: pass
        left = len(_files(was))
        NOW.update(state="stopped" if _stop.is_set() else "done", say=NOW["say"] or ("%d of %d files are still in %s, because they are open or another file with that name is in the new folder." % (left, len(fs), was) if left and not _stop.is_set() else "" if left else "Done. Your creations are in %s." % to))
    except Exception as e:
        NOW.update(state="done", say="The move stopped. Nothing is lost: each file is in the old or in the new folder.")
        if K: K.log("CREATIONS ERR %s" % type(e).__name__)
    finally: _one.release()


def stop():
    import places
    _stop.set(); places.save({"creations_paused": True}); return view()


def go_on():
    import places
    if places.get("creations_from"): places.save({"creations_paused": False}); _go(); time.sleep(.1)
    return view()


def folders(p):
    """For the chooser on the page: names of folders only."""
    if not p:
        home = os.environ.get("USERPROFILE") or os.path.expanduser("~"); ds = [("Your folder", home)] + [(n, os.path.join(home, n)) for n in ("Documents", "Pictures")] + [("Drive " + c + ":", c + ":\\") for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.isdir(c + ":\\")]
        return {"path": "", "up": None, "dirs": [{"name": n, "path": x} for n, x in ds if os.path.isdir(x)]}
    if not re.match(r"[A-Za-z]:[\\/]", p): return {"path": "", "up": None, "dirs": []}
    p = os.path.abspath(p); up = os.path.dirname(p); out = []
    try:
        for x in os.scandir(p):
            try:
                if x.is_dir() and not x.stat(follow_symlinks=False).st_file_attributes & 6: out.append({"name": x.name, "path": x.path})       # hidden and system ones aren't offered
            except OSError: pass
    except OSError: pass
    return {"path": p, "up": up if up != p else "", "dirs": sorted(out, key=lambda x: x["name"].lower())[:500]}


def handle(b):
    do = b.get("do")
    if do == "folders": return folders(str(b.get("path") or ""))
    return choose(b.get("path")) if do == "choose" else later() if do == "later" else stop() if do == "stop" else go_on() if do == "go on" else view()
