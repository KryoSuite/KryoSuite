# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""rest.py - a big model with an engine of its own (Nano) keeps the whole graphics card, also when nobody uses it. Unused for 15 minutes = its engine is closed and the card is free.
It comes back by itself with the next question. When somebody else needs the room, 2 minutes are enough, and the next answer says so in one line.
Unused = no chat is at work, no answer waits for the card, the engine says that it writes nothing, and it hasn't answered anybody since (OpenCode asks it directly). Can't it say so, it stays.
Measured with Nano: 14.3 GB become 1.6 GB; coming back takes about 26 seconds, and a long chat is read again (53,000 word parts: 33 seconds).
Setting rest_minutes: 0 = never. Of the engine's answer only the numbers are looked at, never a text."""
import json, threading, time, urllib.request

K = None
USUAL, SOON, EVERY = 15, 2, 30      # minutes, minutes when the room is needed, seconds between two looks
FULL, TAKEN = 800, 300              # MB: less than this is free, and this much was taken by somebody else since the engine was loaded
_used, _mark, _room, _tight, _why = {}, {}, {}, {}, {}
now, pause = time.time, time.sleep


def start(k, run=True):
    global K
    K = k
    for d in (_used, _mark, _room, _tight, _why):
        d.clear()
    if run:
        threading.Thread(target=_loop, daemon=True).start()


def _loop():
    while not K.state.get("quitting"):
        time.sleep(EVERY)
        try:
            tick()
        except Exception as e:
            K.log("rest: " + type(e).__name__)


def minutes():
    try:
        return max(0, min(1440, int(float(K.settings().get("rest_minutes", USUAL)))))
    except (TypeError, ValueError):
        return USUAL


def slots(cfg):
    """The engine's own list of what it works on. None = it doesn't say."""
    try:
        with urllib.request.urlopen(cfg["url"].rstrip("/") + "/slots", timeout=5) as r:
            d = json.loads(r.read())
        return d if isinstance(d, list) and d else None
    except Exception:
        return None


def _quiet(eid, cfg):
    """(is it doing nothing, a mark that changes with every question it was asked)"""
    s = slots(cfg)
    if not s or any(not isinstance(x, dict) or "is_processing" not in x or x["is_processing"] for x in s):
        return False, None
    return True, tuple((x.get("id"), x.get("id_task")) for x in s)


def _needed(eid, cfg):
    """Is anything of ours at work that could need it?"""
    e = K.engines
    return bool(K.state["live"].num or K.reply_streaming() or K.engine_lock_owner() or e.STARTING.get(eid) or any(e.WRITING.get(c) for c in cfg.get("cards") or []))


def _least(cfg):
    """Free memory in MB on its fullest card. None = not known."""
    v = [K.engines._free(str(c).replace("CUDA", "")) for c in cfg.get("cards") or [] if str(c).startswith("CUDA")]
    return min(v) if v and all(v) else None


def tick():
    limit = minutes()
    for eid, cfg in K.engines.singles().items():
        if K.engines.state(eid, cfg) != "loaded":
            for d in (_used, _mark, _room, _tight):
                d.pop(eid, None)
            continue
        if not limit or not cfg.get("stop_match"):
            _used.pop(eid, None)
            continue
        quiet, mark = _quiet(eid, cfg)
        if eid not in _used or not quiet or _needed(eid, cfg) or mark != _mark.get(eid):
            _used[eid], _mark[eid] = now(), mark
            _tight.pop(eid, None)
            if eid not in _room:
                _room[eid] = _least(cfg)
            continue
        free, had = _least(cfg), _room.get(eid)
        if free is not None and had is not None and free < FULL and had - free >= TAKEN:
            _tight.setdefault(eid, now())
        else:
            _tight.pop(eid, None)
        idle = now() - _used[eid]
        soon = eid in _tight and now() - _tight[eid] >= 60 and idle >= 60 * min(SOON, limit)
        if idle >= 60 * limit or soon:
            _close(eid, cfg, mark, idle, soon)


def _close(eid, cfg, mark, idle, soon):
    pause(1)
    with K.engines._TURN:           # nobody can begin an answer on its card meanwhile
        if _quiet(eid, cfg) != (True, mark) or _needed(eid, cfg):
            return
        K.engines.stop(eid, cfg, log=K.log)
        K.engines._STATE_CACHE.pop(eid, None)
    K.log("rest: engine %s unused for %d min, closed%s" % (eid, idle // 60, ", the card was needed" if soon else ""))
    if soon and K.engines.state(eid, cfg) != "loaded":
        _why[eid] = "%s was put away because another program needed the graphics card. " % cfg.get("name", "The model")
    for d in (_used, _mark, _room, _tight):
        d.pop(eid, None)


def words(model):
    """Why it isn't there any more, for the line that is shown while it loads. Once, and only when it went early."""
    own = K.engines.owner_of(model)
    return _why.pop(own[0], "") if own else ""
