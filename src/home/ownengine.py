# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""ownengine.py - settings for an engine that runs beside the router and starts from its own start sheet (the .json beside its start script, engines.sheet).
The sheet is never written: what it says is the default. Changes stand apart in config\\engine-settings.json ({engine: {"now": {line: value}, "good": the last set it started with}}) and are put into the command line at the start.
If the engine doesn't start with a change, the last set that worked comes back by itself. Names no engine, no model and no PC; needs nothing from Windows."""
import json
import os
import threading
import time

import safe_json

_mx = threading.RLock()
K = None


def _file():
    import engines
    return os.path.join(os.path.dirname(engines.CONFIG), "engine-settings.json")


def _all():
    d = safe_json.read(_file(), {}, lambda d: isinstance(d, dict)); return d if isinstance(d, dict) else {}


def _entry(eid):
    e = _all().get(eid); e = e if isinstance(e, dict) else {}
    return {k: {a: b for a, b in (e.get(k) or {}).items() if isinstance(a, str) and isinstance(b, str)} if isinstance(e.get(k), dict) else {} for k in ("now", "good")}


def _save(path, d):
    safe_json.sure(path); tmp = "%s.%d-%d.tmp" % (path, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False); f.flush(); os.fsync(f.fileno())
    for n in range(20):          # another program may hold it for a moment
        try:
            with safe_json.SWAP:
                os.replace(tmp, path)
            return
        except PermissionError:
            if n == 19:
                raise
            time.sleep(.05)


def _put(eid, e):
    with _mx:
        d = _all(); d[eid] = e; _save(_file(), d)


def changed(eid):
    """{line: value}: what the person set for this engine."""
    return _entry(eid)["now"]


def pairs(args):
    """The words of a command line -> [(name or "", [its words])]"""
    out, args = [], [str(a) for a in args]
    for a in args:
        flag = a.startswith("-") and len(a) > 1 and not a[1:].replace(".", "", 1).isdigit()
        if flag:
            out.append((a.lstrip("-"), [a]))
        elif out and len(out[-1][1]) == 1:
            out[-1][1].append(a)
        else:
            out.append(("", [a]))
    return out


def _option(opts, name):
    return next((o for o in opts if name in o["names"]), None)


def read(args, opts):
    """The command line as lines of settings, under the engine's long names."""
    out = {}
    for name, words in pairs(args):
        if name:
            o = _option(opts, name); out[name if name.startswith("no-") or not o else o["name"]] = words[1] if len(words) > 1 else "true"
    return out


def merged(args, new, opts):
    """The command line with the changes in it; everything else stays word for word."""
    if not new:
        return [str(a) for a in args]
    names = set()
    for k in new:
        o = _option(opts, k); names |= set(o["names"]) if o else {k}
    out = [w for name, words in pairs(args) if name not in names for w in words]
    for k, v in new.items():
        o = _option(opts, k)
        if o and o["kind"] == "switch":
            no = next((n for n in o["names"] if n.startswith("no-")), None)
            if v == "true":
                out.append("--" + k)
            elif no:
                out.append("--" + no)
        else:
            out += ["--" + k, v]
    return out


def options(sheet):
    """What every program of this sheet knows (it may have a second one for when much memory is free)."""
    import allsettings
    a = allsettings.options(sheet["program"]); w = sheet.get("when_free") or {}
    if w.get("program") and w["program"] != sheet["program"] and os.path.isfile(w["program"]):
        b = {n for o in allsettings.options(w["program"]) for n in o["names"]}
        a = [o for o in a if b & set(o["names"])] if b else a
    return a


def dress(eid, sheet):
    """For engines.start: the sheet as it starts now."""
    new = changed(eid) if sheet else {}
    return {**sheet, "args": merged(sheet["args"], new, options(sheet))} if new else sheet


def sizes(d):
    """For engines.load: a changed context size is the size everything else counts with, too."""
    for eid, cfg in d.items():
        if isinstance(cfg, dict) and cfg.get("kind") == "single" and isinstance(cfg.get("models"), dict) and len(cfg["models"]) == 1:
            n = changed(eid).get("ctx-size", "")
            if n.isdigit() and int(n) > 0:
                mid, m = next(iter(cfg["models"].items())); cfg["models"] = {mid: {**(m or {}), "ctx": int(n)}}
    return d


def works(eid):
    e = _entry(eid)
    if e["now"] != e["good"]:
        _put(eid, {"now": e["now"], "good": e["now"]})


def back(eid):
    """It didn't start. -> True when a change was taken out, so another try makes sense."""
    e = _entry(eid)
    if e["now"] == e["good"]:
        return False
    _put(eid, {"now": e["good"], "good": e["good"]}); return True


def of(mid):
    """-> (engine id, its config, its sheet or None) for a model with an engine of its own, or None"""
    import engines
    own = engines.owner_of(mid)
    return (own[0], own[1], engines.sheet(own[1])) if own else None


def apply(mid, new, b, goal, done=None):
    """Like inuse.apply. When the engine runs it starts anew with the change, else the change waits for its next start."""
    import engines, leave
    I = K.inuse; eid, cfg, sheet = of(mid); e = _entry(eid)
    if mid in I.DOING:
        return {"error": "The last change is still being made. One moment."}
    want = {k: v for k, v in {**e["now"], **new}.items() if v is not None}
    if want == e["now"]:
        if done:
            done()
        return {"ok": True, "same": True}
    if leave.busy():
        return {"error": leave.busy() + ". Change it when it is finished."}
    n, used = goal.get("ctx"), b.get("used") if isinstance(b.get("used"), int) else 0
    if n and used > n and not b.get("sure"):
        return {"longer": True, "say": I.LONGER % (I.size_word(n), "about {:,}".format(used))}
    I.DOING[mid] = {**goal, "t": time.time()}; I.LAST.pop(mid, None); threading.Thread(target=_change, args=(mid, eid, cfg, want, done), daemon=True).start()
    return {"ok": True, "doing": I.DOING[mid]}


def _change(mid, eid, cfg, want, done):
    import engines
    I, ok, why, say = K.inuse, False, "", ""; name = K.names.label(mid)
    try:
        with K.create_api.chat_slot():
            running = engines.state(eid, cfg) == "loaded"; _put(eid, {"now": want, "good": _entry(eid)["good"]})
            if running:
                engines.stop(eid, cfg, log=K.log); engines._STATE_CACHE.pop(eid, None); K.engine_start(eid)
            ok = changed(eid) == want
            if ok and done:
                done()
            say = "%s runs with the new settings." % name if running else "Saved. %s uses these settings from its next start." % name
            why = "" if ok else "The engine didn\u2019t start with that. The settings from before are back."
    except engines.StillLoading:
        ok = changed(eid) == want; say = "%s is still loading with the new settings. That can take a few minutes." % name
    except Exception as e:
        K.log("ownengine: " + type(e).__name__); back(eid); why = "The engine didn\u2019t start with that. The settings from before are back, but it isn\u2019t running yet."
    I.LAST[mid] = {"ok": ok, "say": "" if ok else why, "note": say if ok else "", "t": time.time()}; I.DOING.pop(mid, None); K.publish("notice", {"text": say if ok else why})
