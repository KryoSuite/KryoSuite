# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# stuck.py - a job never stands still without a word, and gets going again by itself.
#   Every open question to a chat model has a Watch. Signs of progress are a word, thinking, a piece of a step, a reading figure or a moving counter in the engine.
#   The engine's own sign of life every 30 seconds is none: it also comes when the model is stuck.
#   How long is too long is learned on this PC, model by model: several times the longest pause that turned out fine. No model names, no list of engines.
#   Three pieces that can be switched off one by one: HELP (cut a dead line and load the model again), SIZE (back to full size after a game). Without both it only watches and says what happens.
import collections, json, os, threading, time, urllib.parse, urllib.request

K = None                                # home_server, set by start()
HELP, SIZE = True, False                # SIZE:, off in 0.2.16; the person gets a note instead (smaller)
DEAD = False                            # True = also load again when the engine gives no answer about its places and its program does nothing at all
LOOK, EVERY, SHOW = 10, 5, 3            # seconds of silence before the engine is asked; how often then; shorter than SHOW isn't worth a word
LEAST, NEW, MOST = 120, 300, 1800       # seconds: never sooner than this; nothing measured here yet; the longest (three times as long while the engine works hard)
TIMES, ROWS = 6, 30                     # so many times the longest good pause; pauses that are kept
HELPS = 2                               # times one step gets help, then it says so
PEEK, PEEK_SLOW = 4, 10                 # seconds between two looks at the engine's counters before a model is taken away; the longer one where reading is slow, or nobody knows yet
STEADY, REST = 60, 600                  # back to full size: so long the room must have been free; so long until the next time, twice as long after each time
OPEN, _mx, _file, _mend = {}, threading.RLock(), threading.Lock(), threading.Lock()
_helped, _speeds, _on, _size = {}, {}, [], {}


def start(k):
    global K
    K = k


# ---------------------------------------------------------------- how long is too long here
def _name():
    return os.path.join(K.DATA, "pace.json")


def pace():
    try:
        with open(_name(), encoding="utf-8") as f:
            d = json.load(f)
        return {m: [float(x) for x in v][-ROWS:] for m, v in d.items() if isinstance(v, list)} if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def learn(model, gap):
    with _file:
        d = pace()
        d[model] = (d.get(model, []) + [round(gap, 1)])[-ROWS:]
        try:
            K.jsave(_name(), d)
        except Exception as e:
            K.log("pace not saved: %s" % type(e).__name__)


def limit(model, again=0, hard=False):
    """Seconds without any progress that are too many; hard = the engine is working all the time. Each further try waits twice as long: a slow PC isn't a stuck one.
    Nothing measured yet: 5 minutes for each of the three tries, the first one 10 when it works hard. So nobody waits longer than about 20 minutes for the honest end."""
    seen = pace().get(model)
    if not seen:
        return NEW * 2 if hard and not again else NEW
    n = min(MOST, max(LEAST, TIMES * max(seen)) * 2 ** again)
    return 3 * n if hard else n


def load_limit(model):
    try:
        runs, _ = K.load_runs(model)
    except Exception:
        runs = []
    return max(300, 4 * runs[-1]) if runs else MOST


def ago(s):
    s = int(s)
    return "%d s" % s if s < 90 else "%d min" % round(s / 60)


# ---------------------------------------------------------------- what the engine says
def _json(url, timeout=4):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def status(model):
    """loaded, loading, unloaded ..., None = no answer"""
    try:
        own = K.engines.owner_of(model)
        if own:
            return K.engines.state(own[0], own[1])
        return next((m.get("status", {}).get("value") for m in _json(K.ENGINE + "/models").get("data", []) if m.get("id") == model), None)
    except Exception:
        return None


def slots(model):
    """[(answer number, works, word parts read, word parts written)] or None when it can't be told"""
    try:
        own = K.engines.owner_of(model)
        d = _json(own[1]["url"].rstrip("/") + "/slots" if own else K.ENGINE + "/slots?model=" + urllib.parse.quote(model))
        n = lambda s: sum(int(x.get("n_decoded") or 0) for x in (s.get("next_token") if isinstance(s.get("next_token"), list) else [s.get("next_token")]) if isinstance(x, dict))
        return [(s.get("id_task"), bool(s.get("is_processing")), int(s.get("n_prompt_tokens_processed") or 0), n(s)) for s in d] or None
    except Exception:
        return None


def _works():
    """Is our engine using the processor? True, False, None = can't tell."""
    try:
        import psutil
        name = os.path.basename(K.places.get("engine_exe") or "").lower()
        ps = [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == name]
        ps = [p for p in ps if K.places.mine or K.places.our_engine(p)]
        if not ps:
            return None
        ps = list({q.pid: q for p in ps for q in [p] + p.children(recursive=True)}.values())      # the child does the work, and its line doesn't name our list
        used = lambda: sum(sum(p.cpu_times()[:2]) for p in ps)
        a, t = used(), time.monotonic()
        time.sleep(1)
        return (used() - a) / (time.monotonic() - t) > 0.2
    except Exception:
        return None


def moving(model, me=None, within=30):
    """Does another line to this model get on right now?"""
    now = time.monotonic()
    with _mx:
        return any(w.model == model and w is not me and w.sock and w.moves and now - w.last < within for w in OPEN.values())


def others(model, me=None):
    """Is any other line open, also one that has just asked, waits long already or belongs to the same job? Then nobody takes the model away.
    Not counted: one that was silent itself, asks again and has nothing yet. It has nothing to lose."""
    with _mx:
        return any((model is None or w.model == model) and w is not me and w.sock and not w.why and (w.moves or not w.again) for w in OPEN.values())


def peek(model):
    """A slow PC reads one piece for many seconds, and its counter stands still meanwhile."""
    seen, sp = pace().get(model), K.state.get("last_speed") or {}
    fast = sp.get("model") == model and (sp.get("read_tps") or 0) >= 300
    return PEEK if fast or seen and max(seen) < PEEK else PEEK_SLOW


def engine_says(model, stop=lambda: False):
    """Asked right before a model is taken away; it also knows those who have no Watch (the helper team, OpenCode, Claude Code). Two looks: "moving", "still" (a place is taken, its counters stand), "idle", "unclear"."""
    a = slots(model)
    end = time.monotonic() + (peek(model) if a else 0)
    while a and time.monotonic() < end and not stop():
        time.sleep(0.2)
    b = slots(model) if a else None
    if not b:
        return "unclear"
    if [(x[0], x[2], x[3]) for x in a] != [(x[0], x[2], x[3]) for x in b]:
        return "moving"
    return "still" if any(x[1] for x in b) else "idle"


def in_use(model):
    """Before a person has the model loaded again: is anybody using it? Our chats (also between two steps), and everybody else as far as the engine knows. In doubt yes."""
    ours = lambda: others(model) or any(a.get("busy") and a.get("model") == model for a in list(K.ACTIVE.values()))
    return bool(ours() or engine_says(model) != "idle" or ours())


IN_USE = "Something else is using the model right now. Try again when it is finished."


def reload_which(b, loaded):
    """The note's button and /reload name the model. -> (model, what is said instead of loading it again, may it be loaded anyway?)"""
    want = b.get("model")
    if want not in loaded:
        if not b.get("typed"):
            return None, "That model isn't loaded any more. It is loaded again with the next question.", False
        if len(loaded) > 1:
            return None, "Several models are loaded. Open a chat with the one you mean, then try again.", False
        want = loaded[0]
    if b.get("anyway") is True or not in_use(want):
        return want, "", False
    return None, IN_USE, True          # the window asks the person first, also after the note's button: nobody can be seen using it for ever


def rest_quiet(model):
    """Before the whole engine is started again: is every other model idle, and does the engine say so clearly?"""
    with _mx:
        if any(w.model != model and w.sock and not w.why for w in OPEN.values()):
            return False
    try:
        ids = [m["id"] for m in _json(K.ENGINE + "/models").get("data", []) if (m.get("status") or {}).get("value") in ("loaded", "loading") and m["id"] != model]
    except Exception:
        return False
    return all(engine_says(i) == "idle" for i in ids)


# ---------------------------------------------------------------- one open question
class Watch:
    """with stuck.watch(...) as w: ... Afterwards w.why is "silent" when it was cut off here."""

    def __init__(self, model, key=None, again=0):
        self.model, self.key, self.again = model, key, again
        self.why, self.sock, self.t0, self.last, self.most, self.moves = "", None, time.monotonic(), time.monotonic(), 0.0, 0
        self.words, self.part, self.sign, self.load, self.asked, self.said, self.told = 0, None, None, 0, 0, "", 0

    def __enter__(self):
        self.was = getattr(K._TURN, "watch", None)
        K._TURN.watch = self
        with _mx:
            OPEN[id(self)] = self
            if not _on:
                _on.append(threading.Thread(target=_guard, daemon=True))
                _on[0].start()
        return self

    def __exit__(self, kind, e, tb):
        K._TURN.watch = self.was
        with _mx:
            OPEN.pop(id(self), None)
        if kind is None and not self.why and self.moves and self.key not in K.state["stops"]:
            learn(self.model, max(1.0, self.most))
        return False

    def line(self, sock):
        """The line to the engine is open: from now on it counts."""
        self.last, self.sock = time.monotonic(), sock

    def moved(self):
        now = time.monotonic()
        if not self.load:
            self.most = max(self.most, now - self.last)
        self.last, self.moves = now, self.moves + 1

    def heard(self, ch):
        """One line of the engine's answer."""
        p = ch.get("prompt_progress")
        if isinstance(p, dict) and p.get("total"):
            if not self.part or p.get("processed") != self.part.get("processed"):
                self.part = p
                self.moved()
            return
        for c in ch.get("choices") if isinstance(ch.get("choices"), list) else []:
            d = c.get("delta") if isinstance(c, dict) else None
            if isinstance(c, dict) and c.get("finish_reason") or isinstance(d, dict) and any(v for k, v in d.items() if k != "role"):
                self.moved()
                self.words, self.part = self.words + 1, None
                return

    def cut(self):
        s, self.sock, self.why = self.sock, None, "silent"
        try:
            if s:
                s.shutdown(2)
                K.socket.close(s.detach())      # on Windows only this wakes the one who waits
        except OSError:
            pass

    def say(self, text):
        now = time.monotonic()
        if self.key and now - self.told > (2 if text != self.said else 8):
            self.said, self.told = text, now
            tell(self.key, text)


watch = Watch


def tell(key, text):
    """The one line that says what happens now. It goes over the bus, so it never gets between the words of an answer."""
    chat = K.state.get("live", {}).get(key) or {}
    if key and not chat.get("test"):
        try:
            K.publish("doing", {"text": text}, key)
        except Exception:
            pass


class Waiting:
    """Something else is first: what and since when, every few seconds. Never a limit."""
    def __init__(self, what):
        self.what, self.t0, self.at = what, time.monotonic(), 0

    def __call__(self):
        now = time.monotonic()
        if now - self.at >= 4:
            self.at = now
            tell(getattr(K._TURN, "key", None), "Waiting for %s, %s so far. Stop ends the waiting" % (self.what, ago(now - self.t0)))


def reading(p):
    done, of, had, ms = p.get("processed") or 0, p.get("total") or 1, p.get("cache") or 0, p.get("time_ms") or 0
    left = ms / 1000 / (done - had) * (of - done) if done > had and ms else 0
    return "Reading the chat: %d %%%s" % (min(99, 100 * done // of), ", about %s left" % ago(max(5, left)) if left > 5 else "")


def part(model):
    """" ..." when the model had to be loaded with a part of it beside the card: that is why it is slow."""
    try:
        return ". The model is only partly on the graphics card, so it is slower" if K.room._as.get(model, (2, 0))[0] < 2 else ""
    except Exception:
        return ""


def _look(w):
    """One look at a question that has been silent for a moment."""
    now = time.monotonic()
    quiet = now - w.last
    if not w.sock or w.why or w.key in K.state["stops"] or quiet < SHOW and not (w.part and now - w.t0 > SHOW):      # a reading figure is shown all the time, not only when it pauses
        return
    if quiet < LOOK or now - w.asked < EVERY:
        if w.part:
            w.say(reading(w.part))
        return
    w.asked = now
    st = status(w.model)
    if st == "loading":
        w.load = w.load or now
        if now - w.load < load_limit(w.model) or not HELP:
            eta = K.load_eta(w.model)
            return w.say("Loading the model, %s so far%s" % (ago(now - w.load), ", usually about %s" % ago(eta) if eta else ""))
        K.log("STUCK: loading %s takes %d s" % (w.model, now - w.load))
        return w.cut()
    if w.load:                                  # it has just been loaded: the silence begins here
        w.last, w.load = now, 0
        return
    s = slots(w.model) if st == "loaded" else None
    was, w.sign = w.sign, s or w.sign
    first = not w.moves and moving(w.model, w)
    if s and was and s != was and not first and not (w.words and moving(w.model, w)):       # the counters are ours: it works, but shows nothing yet
        w.moved()
        return w.say(reading(w.part) if w.part else "Thinking" if w.words else "Reading the chat")
    if first and s and all(x[1] for x in s):    # every place is taken by answers that get on: waiting its turn is fine
        w.last = now
        return w.say("Another answer is being written first. This one starts right after")
    most, quiet = limit(w.model, w.again), time.monotonic() - w.last
    if quiet < most or not HELP:
        return w.say((reading(w.part) if w.part and quiet < 60 else "No new words for %s%s" % (ago(quiet), ", KryoSuite is watching it" if quiet > 45 else "")) + part(w.model))
    if quiet < limit(w.model, w.again, True) and _works() is not False:      # it works hard: slow, not stuck
        return w.say("The model is very slow right now, nothing new for %s. KryoSuite is watching it" % ago(quiet))
    if time.monotonic() - w.last >= quiet and w.key not in K.state["stops"]:      # nothing came meanwhile
        K.log("STUCK: %s silent for %d s (limit %d), engine says %s" % (w.model, quiet, most, st))
        w.cut()


def _guard():
    while True:
        time.sleep(1)
        with _mx:
            ws = list(OPEN.values())
        for w in ws:
            try:
                _look(w)
            except Exception as e:
                K.log("stuck: %s: %s" % (type(e).__name__, str(e)[:160]))


# ---------------------------------------------------------------- help
def _off(model, stop, secs=60):
    """Takes the model off the card. -> is it gone?"""
    own = K.engines.owner_of(model)
    if own:
        K.engines.stop(own[0], own[1], log=K.log)
        return True
    try:
        K.http("POST", K.ENGINE + "/models/unload", {"model": model}, timeout=30)
    except Exception as e:
        K.log("unload: %s" % type(e).__name__)
    end = time.monotonic() + secs
    while time.monotonic() < end and not stop():
        if status(model) not in ("loaded", "loading", None):
            return True
        time.sleep(1)
    return False


def mend(model, key, n, since):
    """The model said nothing any more. n = the how manieth help for this step, since = when that question began.
    The model is only taken away when nobody else has an open line and the engine itself says clearly that nothing moves. Otherwise the question is just asked again.
    -> True when it was really loaded again."""
    stop = lambda: key in K.state["stops"] or bool(K.state.get("quitting"))
    while not _mend.acquire(timeout=0.5):
        if stop():
            return
    try:
        if stop() or _helped.get(model, 0) > since:     # somebody else has just done it
            return not stop()
        says = "moving" if others(model) else engine_says(model, stop)
        if stop():
            return
        if says == "moving" or says == "idle" and n < 2:
            K.log("STUCK: %s, engine %s: only asked again" % (model, says))
            return tell(key, "This answer got lost in the engine while something else is being written. Asking again" if says == "moving" else "This answer got lost in the engine. Asking again")
        if says == "unclear" and not (DEAD and _works() is False and _works() is False):
            K.log("STUCK: %s, the engine gives no clear answer: nothing is unloaded, asked again" % model)
            return tell(key, "The engine doesn't say what it is doing, so the model stays where it is. Asking again")
        tell(key, "The model was stuck. It is being loaded again, then the same step goes on")
        done = gone = _off(model, stop)
        if not gone and not stop() and not K.places.mine:
            if not rest_quiet(model):
                K.log("STUCK: the engine doesn't let go of %s, but something else is running there: left alone" % model)
                return tell(key, "The model can't be loaded again while another one is in use. Asking again")
            K.log("STUCK: the engine doesn't listen, it is started again")
            done = bool(K.engine_end())
        if not done:
            K.log("STUCK: %s couldn't be unloaded" % model)
            return None if stop() else tell(key, "The model couldn't be loaded again. Asking again")
        _helped[model] = time.monotonic()
        K.room.fresh(model)
        K.log("STUCK: %s, help %d: %s" % (model, n, "unloaded" if gone else "engine started again"))
        return True
    finally:
        _mend.release()


def pause(chat, emit, said, why):
    """No more tries: say so, with a button. What is done so far is in the chat."""
    loop = why == K.loops.SAY and not K.goon._worked(K.goon._since(chat))          # a plain text that looped: a button that goes on only makes more of the same. A job with steps keeps it
    said, text = said.rstrip(), ("I stopped here: %s What was written stays." % why) if loop else "I stopped here: %s Everything done so far is saved. Press the button below, or write \"go on\"." % why
    emit("delta", ("\n\n" if said else "") + text)
    chat["messages"].append({"role": "assistant", "content": (said + "\n\n" if said else "") + text, "complete": True})
    if not loop:
        emit("step_limit", {"steps": 0, "text": "The work isn't finished yet."})
    K.save_chat(chat)


# ---------------------------------------------------------------- back to full size after a game
def speed(model, tps, written, length=0):
    if (written or 0) >= 40 and tps and (length or 0) < 16000:      # in a long chat every model is slower: that says nothing about the room
        _speeds.setdefault(model, collections.deque(maxlen=3)).append(tps)


def _slow(model):
    s, usual = _speeds.get(model) or (), (K.measured_speeds() or {}).get(model)
    return len(s) == 3 and bool(usual) and max(s) < 0.4 * usual


def full_size(model, key):
    """Only between two steps. Not back and forth: the room must be free at two looks a minute apart, and after each time the next one waits twice as long (10, 20, 40 minutes ...)."""
    now, z = time.monotonic(), _size.setdefault(model, {"free": 0, "look": 0, "next": 0, "rest": REST})
    try:
        if not SIZE or now < z["next"] or now - z["look"] < STEADY or K.engines.owner_of(model) or not (_slow(model) or K.room.small(model)) or others(model):
            return False
        z["look"] = now
        if not K.room.bigger(model, _slow(model)):
            z["free"] = 0
            return False
        if not z["free"]:
            z["free"] = now
            return False
        with _mend:
            if others(model) or engine_says(model) != "idle":
                return False
            z.update(free=0, next=now + z["rest"], rest=z["rest"] * 2)
            tell(key, "There is room on the graphics card again. The model is loaded at full size, then the job goes on")
            K.log("FULL SIZE: %s is loaded again" % model)
            _off(model, lambda: key in K.state["stops"])
            _speeds.pop(model, None)
            _helped[model] = time.monotonic()
            K.room.fresh(model)
            return True
    except Exception as e:
        K.log("full size: %s: %s" % (type(e).__name__, str(e)[:160]))
        return False


def smaller(model, emit):
    """0.2.16: full size isn't fetched by itself. When the model was loaded small and there has been room again for a minute, the person hears once how to get it back."""
    now, z = time.monotonic(), _size.setdefault(model, {"free": 0, "look": 0, "next": 0, "rest": REST})
    try:
        if SIZE or now - z["look"] < STEADY or K.engines.owner_of(model) or not K.room.small(model):
            return False
        how = K.room._as.get(model)
        if z.get("told") == how:
            return False
        z["look"] = now
        if not K.room.bigger(model):
            z["free"] = 0
        elif not z["free"]:
            z["free"] = now
        else:
            z.update(told=how, free=0)
            emit("small", {"model": model})      # for the button on the note
            emit("notice", "The model is running smaller since something else, such as a game, needed the graphics card. There is room again. When no answer is being written, load it again to get it back at full size.")
            return True
    except Exception as e:
        K.log("smaller: %s: %s" % (type(e).__name__, str(e)[:160]))
    return False
