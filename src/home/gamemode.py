# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# gamemode.py ("the button needs to be clearly indicated that its going to unload the model and free up resources so the user can play games")
#   Since it frees everything on the first install, too; when the game companion is open it asks first.
#   One button for any PC: the model leaves the graphics card, the engine ends, routines wait. It stays that way, also after KryoSuite was closed and opened,
#   until the person sends a message or presses the button again. What was freed is measured on the card, never guessed.
#   One mark for "off": the same file that Kill everything uses, with other words in it. Whoever switches the AI on takes it away (engine_begin).
import sizes  # one way of counting GB
import sys, threading, time

K = None                    # home_server, set by start()
WORDS = "Game Mode is on. A message or the button switches the AI on again."
_mx = threading.Lock()


def start(home):
    global K
    K = home


def on():
    try:
        with open(K.ENGINE_OFF, encoding="utf-8") as f:
            return f.read().startswith("Game Mode")
    except (OSError, UnicodeDecodeError, AttributeError):
        return False


def busy():
    """What would be stopped, in plain words, or None."""
    import create_api
    if create_api.GATE.making or any(j.get("state") == "running" for j in K.all_jobs()):
        return "Something is still being made. It would be stopped and lost."
    if K.places.mine and K.engine_lock_owner():
        return "Another job is using the AI right now. It would be stopped and lost."
    if K.reply_streaming() or K.state.get("live"):
        return "An answer is still being written. It would be stopped; what is already there stays in the chat."
    return None


def program_open(exe):
    """Is this program running? Only its name is looked at."""
    import psutil
    return any((p.info["name"] or "").lower() == exe.lower() for p in psutil.process_iter(["name"]))


def launch(what):
    import subprocess
    subprocess.Popen(what, creationflags=0x08000000, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _companion():
    """The game companion of the first install (its own program), when it is open right now."""
    c = (K.places.get("game", {}) or {}).get("companion") if K.places.mine else None
    try:
        return c if c and program_open(c["exe"]) else None
    except Exception:
        return None


def _used():
    try:
        return sum(int(g["used"]) for g in K.gpus())
    except (TypeError, ValueError, KeyError):
        return None


def switch_on(now=False):
    with _mx:
        if on():
            return {"ok": True, "on": True, "text": "Your PC is freed up already. A message or the button brings the AI back."}
        why, c = busy(), _companion(); running = bool(why)
        if c:                          # never silently: the program stays open, but it has no AI any more
            why = ((why + " ") if why else "") + "%s is open. It stays open, but it can't answer until the AI is back." % c["name"]
        if why and not now:
            return {"ok": False, "busy": why, "running": running}
        before = _used()
        K.kill_everything(True)        # on the first install, too: every model, voice and maker, and the shared engine, so no other program can load one through it
        with K._ENGINE_MX, open(K.ENGINE_OFF, "w", encoding="utf-8") as f:
            f.write(WORDS)
        if not K.places.mine:
            K.engine_end()                 # whoever was just starting it between the two
        after, t = _used(), time.time()
        while time.time() - t < 12:    # Windows gives the memory back a moment later
            time.sleep(0.7)
            x = _used()
            if x is not None and after is not None and abs(x - after) < 30 and time.time() - t > 2:
                break
            after = x
        still = _runs()
        free = (before or 0) - (after or 0) if before is not None and after is not None else 0
        K.log("GAME MODE on: %s MB freed%s" % (free, ", but the engine still runs" if still else ""))
        if still:
            return {"ok": False, "on": True, "text": "The AI could not be stopped completely. Close KryoSuite and open it again, then try once more."}
        return {"ok": True, "on": True, "freed_mb": free, "text": ("%s of graphics memory freed. " % sizes.said_mb(free) if free >= 300 else "The AI is unloaded. ") + "Your PC is ready to play. A message or the button brings the AI back."}


def _runs():
    try:
        K.engines.port_open(K.ENGINE)
        return not K.engine_other()
    except OSError:
        return False


def _bring_back(model=False, engine=True):
    """The first install: what the button ended comes back. model = also the usual model; engine = not when a switch of its own starts it."""
    try:
        K.engines.port_open("http://127.0.0.1:%d" % K.places.port("pictures"))
    except OSError:
        try:
            launch([sys.executable, "-I", K.places.at("stack", "image", "image_gateway.py")])
        except OSError as e:
            K.log("GAME MODE: the picture maker didn't start (%s)" % type(e).__name__)
    if not engine:
        return
    c = _companion()
    if c and c.get("voice"):
        launch(["wscript.exe", c["voice"]])
    try:
        K.engines.port_open(K.ENGINE)
    except OSError:
        K.state["engine_start"] = time.time()
        K.this_pc.script(K, K.MODE_SCRIPTS["start"])
    if not model:
        return
    m = K.settings()["default_model"]
    for _ in range(90):
        if on() or K.shut():
            return
        try:
            K.engines.port_open(K.ENGINE)
            if not K.engines.owner_of(m) and not any(x["status"] in ("loaded", "loading") for x in K.models()):
                K.http("POST", K.ENGINE + "/models/load", {"model": m}, timeout=600)
            return
        except OSError:
            time.sleep(1)
        except Exception as e:
            return K.log("GAME MODE: the model didn't come back by itself (%s); the next message loads it" % type(e).__name__)


def _unmark():
    try:
        if on():
            K.os.remove(K.ENGINE_OFF)
    except OSError:
        pass
    if K.places.mine:
        K.state.pop("engine_off", None)


def over():
    """AI, Shared or Sidekick was pressed: that switch brings the engine itself, only the mark and the picture maker are left to do."""
    if on():
        _unmark(); K.log("GAME MODE off (another button)")
        if K.places.mine:
            threading.Thread(target=_bring_back, args=(False, False), daemon=True).start()


def switch_off(button=False):
    """A message or the button: the AI comes back."""
    if not on():
        return {"ok": True, "on": False, "text": "The AI is available."}
    K.state["engine_start"] = 0
    K.engine_begin(asked=True)
    _unmark()                          # no engine to start (no model yet): it is over all the same
    K.log("GAME MODE off")
    if K.places.mine:
        threading.Thread(target=_bring_back, args=(button,), daemon=True).start()
        return {"ok": True, "on": False, "text": "The AI is coming back, so the first answer takes a little longer."}
    return {"ok": True, "on": False, "text": "The AI is starting; your next message loads the model, so the first answer takes a little longer."}
