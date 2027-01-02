# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# ahead.py - the model is ready before the chat starts: picking one puts it on the card, opening KryoSuite brings back the last one.
# It never disturbs: nothing is loaded or swapped while an answer, a picture, a voice or any other job runs, or while a game or a call has the card.
import ctypes, json, os, re, subprocess, threading, time, winreg
import gamemode, places, plays

K = CREATE = None
WANT, SEQ, _mx, _go = {}, [0], threading.Lock(), threading.Event()
STATE = {"model": None, "say": "", "how": ""}        # what the small line next to the model name says
EVERY = 1.0
GAME_EVERY = 20.0
PLAYS = "Your PC is freed up. The AI loads when you send a message."


def start(k, create):
    global K, CREATE
    K, CREATE = k, create
    threading.Thread(target=_loop, daemon=True).start()


def _file():
    return os.path.join(K.DATA, "last-model.json")


def used(model):
    """A real answer was asked from this model: it is the one to bring back next time."""
    try:
        if model and last() != model:
            with open(_file() + ".new", "w", encoding="utf-8") as f:
                json.dump({"model": model}, f)
            os.replace(_file() + ".new", _file())
    except OSError:
        pass


def last():
    try:
        with open(_file(), encoding="utf-8") as f:
            return str(json.load(f)["model"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def ask(b):
    """b = {"model": id or nothing, "how": "picked" or "open"}. Picked: this one, as soon as nothing is running. Open: only when no model is there and the card has room."""
    how = "picked" if b.get("how") == "picked" else "open"
    ids = {m["id"] for m in K.models()}
    model = next((m for m in ([b.get("model")] if how == "picked" else [b.get("model"), last(), K.settings()["default_model"]]) if m in ids), None)
    if not model:
        return {"ok": False, "error": "There is no such model."}
    with _mx:
        if how == "open" and WANT and WANT["how"] == "picked":
            return dict(STATE, ok=True)             # a second window never undoes a choice
        SEQ[0] += 1
        WANT.clear(); WANT.update(model=model, how=how, n=SEQ[0], at=time.time())
        STATE.update(model=model, how=how, say="")
    _go.set()
    return dict(STATE, ok=True)


CALLS = r"discord|teams|zoom|skype|whatsapp|signal|telegram|slack|webex"
MIC = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"


ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong


def playing():
    """A game or a call: they come first. (KryoSuite's own microphone button is not a call.)"""
    try:
        said = subprocess.run(["tasklist", "/NH", "/FO", "CSV"], capture_output=True, text=True, creationflags=0x08000000, timeout=20).stdout.lower()
        if places.get("game", {}).get("first") and re.search(r'"(%s)\.exe"' % places.get("game")["first"], said):
            return True
        if plays.game():            # 0.2.24: also the games that fill the screen as an ordinary window
            return True
        for root in (MIC, MIC + r"\NonPackaged"):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, root) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    n = winreg.EnumKey(k, i)
                    if not re.search(CALLS, n, re.I):
                        continue
                    with winreg.OpenKey(k, n) as x:
                        exe = n.split("#")[-1].lower()
                        try:                # Windows' own record: started, not stopped = in use now; since this start of Windows, because a crashed app leaves an old one behind
                            if winreg.QueryValueEx(x, "LastUsedTimeStop")[0] == 0 and winreg.QueryValueEx(x, "LastUsedTimeStart")[0] / 1e7 - 11644473600 > time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000 and ("#" not in n or '"%s"' % exe in said):
                                return True
                        except OSError:
                            continue
    except (OSError, subprocess.SubprocessError):
        pass
    return False


def busy():
    """Why no model may be moved now, in plain words, or None."""
    if gamemode.on():               # (P35): the person asked for a free PC. Opening the page is no wish for the AI; a message or the button is
        return PLAYS
    if K.reply_streaming() or CREATE.GATE.chats:
        return "Loads after the answer that is being written"
    if CREATE.GATE.making or CREATE.pictures_busy() or any(j.get("state") == "running" for j in K.all_jobs()):
        return "Loads after the job that is running"
    if os.path.exists(CREATE.OWNER_FLAG) or playing():
        return "Loads when your game or call is over"
    if K.engine_lock_owner():
        return "Loads after the job that is running"
    return None


def room(model):
    """Is there free memory for it without pushing anything out? Unknown = no."""
    try:
        cards = set(K.model_cards(model)); need = os.path.getsize(K.model_file(model)) / 1048576 * 1.1 + 1500
        gs = [g for g in K.gpus() if any(str(K.hardware.index(c)) == str(g.get("index")) for c in cards)]
        total = sum(int(g["total"]) for g in gs)
        return bool(gs) and sum(int(g["total"]) - int(g["used"]) for g in gs) >= min(need, total * 0.8)
    except (OSError, TypeError, ValueError, KeyError):
        return False


def _mine(n):
    return WANT.get("n") == n


def _loop():
    while True:
        _go.wait(); _go.clear()
        try:
            _one()
        except Exception as e:
            K.log("load ahead: %s: %s" % (type(e).__name__, str(e)[:200]))
            with _mx:
                WANT.clear(); STATE.update(say="")


def _one():
    with _mx:
        w = dict(WANT)
    while w and _mine(w["n"]):
        if gamemode.on():
            if w["how"] == "open":
                break
            STATE.update(say=PLAYS)
            _go.wait(EVERY); _go.clear()
            with _mx:
                w = dict(WANT, at=time.time()) if WANT else {}
            continue
        if not places.mine and not K.engines.owner_of(w["model"]):      # another PC: the engine starts together with KryoSuite, so it may need a moment
            there = K.engine_ready()
            if there is None or not there and time.time() - w["at"] > 60:
                break                   # it won't come, or takes too long: the first question loads the model as before
            if not there:
                _go.wait(0.5); _go.clear()
                with _mx:
                    w = dict(WANT)
                continue
        rows = {m["id"]: m.get("status") for m in K.models()}
        on = [m for m, s in rows.items() if s in ("loaded", "loading")]
        if rows.get(w["model"]) in ("loaded", "loading"):
            break
        why = busy()
        if w["how"] == "open" and (why or on or not room(w["model"])):
            break                       # opening the app never waits in line and never pushes anything out: the first question loads it as before
        if not why:
            with CREATE.GATE.c:         # nobody can start a job in between
                free = not (CREATE.GATE.chats or CREATE.GATE.making)
                CREATE.GATE.chats += free
            if free:
                try:
                    _load(w["model"])
                finally:
                    with CREATE.GATE.c:
                        CREATE.GATE.chats -= 1
                        CREATE.GATE.c.notify_all()
                    CREATE._wake.set()
                break
        STATE.update(say=why or STATE["say"])
        _go.wait(GAME_EVERY if "game" in (why or "") else EVERY)      # looking for a game costs a little: not every second during one
        _go.clear()
        with _mx:
            w = dict(WANT)              # the choice may have changed while waiting
    with _mx:
        if w and _mine(w["n"]):
            WANT.clear(); STATE.update(say="")
        elif WANT:
            _go.set()


def _load(model):
    STATE.update(say="")
    K.log("load ahead: %s" % model)
    if K.engine_for(model) != K.ENGINE:
        return                          # an engine of its own: it is ready when it answers
    K.room.before(model)
    K.http("POST", K.ENGINE + "/models/load", {"model": model}, timeout=600)
    end = time.time() + 600
    while time.time() < end:
        s = next((m.get("status") for m in K.models() if m["id"] == model), None)
        if s != "loading":
            return
        time.sleep(0.5)
