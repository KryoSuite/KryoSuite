# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
""" (P36): Exit. One click and all of KryoSuite is closed: answers, jobs, makers, model, engine, window, icon, server. Nothing of it comes back by itself.
Only what KryoSuite started. On the first install the game companion's model, its voice and the shared engine program stay: they belong to other programs."""
import ctypes, hashlib, json, os, threading, time
import gamemode, places

K = None
U = ctypes.WinDLL("user32"); U.GetPropW.restype = ctypes.c_void_p
WORDS = {"video": "A video is still being made", "sing": "A video is still being made", "quick_upscale": "A video is still being made", "image": "A picture is still being made", "picture": "A picture is still being made", "3d": "A 3D model is still being made",
         "song": "Music is still being made", "music": "Music is still being made", "mashup": "Music is still being made", "voice": "A voice is still being made", "speech": "A voice is still being made", "sound": "A sound is still being made", "every_file": "Your files are still being worked on"}


def start(k):
    global K
    K = k


def busy():
    """What would be stopped, in plain words, or ''."""
    import create_api
    for j in K.all_jobs():
        if j.get("state") in ("running", "queued"):
            t = "%s %s" % (j.get("tool"), j.get("kind"))
            return next((w for k, w in WORDS.items() if k in t), "A job is still running")
    if create_api.GATE.making:
        return "Something is still being made"
    if K.reply_streaming() or K.state.get("live"):
        return "An answer is still being written"
    if places.mine and K.engine_lock_owner():
        return "Another job is using the AI right now"
    return ""


def loading():
    """a download that Exit would stop. Only Exit asks this; nothing else waits for a download."""
    r = next((x for x in K._loads() if x.get("state") == "running"), None)
    return "\"%s\" is still downloading%s. What has arrived is kept, and \"Go on\" in your downloads carries on from there" % (r["name"], ", %d %% so far" % (100 * r["done"] // r["total"]) if r.get("total") else "") if r else ""


def sign():
    """"Closing right now": a KryoSuite that is opened in this moment waits until this one has gone. KryoSuite.exe and opener.py look for this name; Windows takes it away with the program."""
    k = ctypes.WinDLL("kernel32"); k.CreateMutexW.restype = ctypes.c_void_p
    return k.CreateMutexW(None, False, "Local\\KryoSuiteQuit" + hashlib.sha256(os.path.dirname(os.path.abspath(__file__)).lower().encode()).hexdigest()[:16])


def window_runs():
    """Does KryoSuite.exe of this folder run, with its window open or only its icon? Found by its own mark, as in close_windows."""
    tag, n = "KryoSuite" + hashlib.sha256(os.path.dirname(os.path.abspath(__file__)).lower().encode()).hexdigest()[:16], [0]

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        n[0] += bool(U.GetPropW(ctypes.c_void_p(h), tag))
        return 1
    U.EnumWindows(each, None)
    return n[0] > 0


def close_windows():
    """KryoSuite's own window and icon, and its window in a browser with a profile of its own. Asked to close, as with the X. A normal tab can't be closed from outside: its page says so."""
    import psutil
    tag = "KryoSuite" + hashlib.sha256(os.path.dirname(os.path.abspath(__file__)).lower().encode()).hexdigest()[:16]
    base = os.path.normcase(os.path.join(places.get("data") if not places.mine else os.path.join(places.ROOT, "KryoSuite"), "window-profile")); pids, n = set(), [0]
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() in ("msedge.exe", "brave.exe", "chrome.exe", "vivaldi.exe", "chromium.exe"):
            try:
                if any(os.path.normcase(x).startswith("--user-data-dir=" + base) for x in p.cmdline()):
                    pids.add(p.pid)
            except psutil.Error:
                pass
    say = U.RegisterWindowMessageW("KryoSuite.Show")

    @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        h, i, t = ctypes.c_void_p(h), ctypes.c_ulong(), ctypes.create_unicode_buffer(256)
        if U.GetPropW(h, tag):
            U.PostMessageW(h, say, 3, None); n[0] += 1          # 3 = end, the same word the setup uses
        elif pids and U.GetWindowThreadProcessId(h, ctypes.byref(i)) and i.value in pids and U.IsWindowVisible(h) and U.GetWindowTextW(h, t, 256) and "KryoSuite" in t.value:
            U.PostMessageW(h, 0x10, None, None); n[0] += 1
        return 1
    U.EnumWindows(each, None)
    return n[0]


ONE = threading.Lock()


def go(b):
    with ONE:          # two clicks at the same moment close it once
        return _go(b)


def _go(b):
    """{"now": True} = also when something is running. text + chat = what stands in the message box: it waits there as a draft."""
    why = busy() or loading()
    if why and b.get("now") is not True:
        return {"ok": False, "busy": why + ". Exit anyway?"}
    if K.state.get("leaving"):
        return {"ok": True}
    K.state["leaving"] = True
    text, cid = str(b.get("text") or "").strip(), str(b.get("chat") or "")
    if text and cid:
        try:
            if not K.state["inject"].add(cid, text[:200000], kill=-1):
                raise OSError("not written")
        except Exception as e:
            K.state["leaving"] = False; K.log("EXIT: the text in the box could not be saved (%s)" % type(e).__name__)
            return {"ok": False, "error": "KryoSuite couldn't save what stands in the message box, so it stays open. Copy your text, empty the box and press Exit again."}
    K.state["quit_sign"] = sign()
    threading.Thread(target=_all, daemon=True).start()
    return {"ok": True}


def _all():
    K.log("EXIT: pressed by the person")
    game = gamemode.on()
    time.sleep(0.8)                 # the answer to the page goes first
    for f in (lambda: K.log("EXIT: %d window(s) asked to close" % close_windows()), lambda: K.kill_everything(False, True), lambda: K.log("EXIT: search helper, %d process(es) ended" % __import__("lookup").stop())):
        try:
            f()
        except Exception as e:
            K.log("EXIT: %s: %s" % (type(e).__name__, str(e)[:200]))
    try:                            # the watchdog reads this: ended on purpose, nothing is started again
        with open(places.at("stack", "health", "killed.json"), "w") as f:
            json.dump({"time": time.time(), "stopped": ["Exit"]}, f)
    except OSError:
        pass
    if game and not gamemode.on():  # Game Mode counts until the person ends it
        with open(K.ENGINE_OFF, "w", encoding="utf-8") as f:
            f.write(gamemode.WORDS)
    K.update.at_exit()              # P40: a loaded new version is put in now
    K.quit_server()
