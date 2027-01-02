# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""How much normal memory (RAM) a model takes: measured while it is loaded, said before it loads again ( steps 2 to 4). Never worked out from file sizes: parts that wait on the drive would be counted wrongly. A warning never stops a load."""
import sizes  # one way of counting GB
import json
import os
import threading
import time

K = None          # home_server
_seen, _said, _kept = {"t": 0.0}, {}, {"mt": None, "d": {}}
_LOCK = threading.Lock()
AIR = 1024          # MiB that Windows and everything else should keep
STEP = 256          # smaller changes aren't written down


def _file():
    return os.path.join(K.HOME, "data", "model-ram.json")


def kept():
    try:
        mt = (_file(), os.stat(_file()).st_mtime_ns)
        if _kept["mt"] != mt:
            with open(_file(), encoding="utf-8") as f:
                _kept.update(mt=mt, d=json.load(f))
        return _kept["d"]
    except (OSError, ValueError):
        return {}


def _private(pid):
    """What a program asked Windows for, in MiB. Memory on the cards is in it as well."""
    import psutil
    return psutil.Process(pid).memory_info().private >> 20


def _took(pid):
    """The most normal memory it really used so far, in MiB. Asking Windows for memory isn't using it: a 2B model that used 1.7 GB had asked for 3.4 GB, and the warning said 3.4."""
    import psutil
    m = psutil.Process(pid).memory_info(); return getattr(m, "peak_wset", m.rss) >> 20


def running():
    """{model: MiB of normal memory} of every loaded model whose engine is known. What lies on the cards is taken off."""
    g = K.GPUMEM; out = {}
    if not 0 <= time.time() - (g.get("time") or 0) < 40:
        return out
    here = [m["id"] for m in K.models() if m["status"] == "loaded"]; own = [i for i in here if K.engines.owner_of(i)]
    for p in g.get("procs") or []:
        n = str(p.get("name") or "")
        if p.get("test") or not (n.startswith("AI engine") or p.get("part") == "engine"):
            continue
        mid = n[11:-1] if n.startswith("AI engine (") else own[0] if len(own) == 1 else ""
        if mid in here and p.get("pid"):
            try:
                out[mid] = max(0, min(int(_private(p["pid"])) - int(p.get("dedicated_mb") or 0), int(_took(p["pid"]))))
            except Exception:
                continue
    return out


def note(every=30):
    """Called with every look at the state. The most a model has taken with today's settings is kept: a long chat needs more than an empty one."""
    if time.time() - _seen["t"] < every:
        return
    _seen["t"] = time.time()
    try:
        with _LOCK:
            d, new = dict(kept()), False
            for mid, mb in running().items():
                sig, old = K.names._sig(mid), d.get(mid) or {}; old = old if old.get("used") else {}          # numbers of before 0.2.27 were too high
                if old.get("sig") != sig or mb > (old.get("mb") or 0) + STEP:
                    d[mid], new = {"mb": mb, "used": True, "sig": sig, "day": time.strftime("%Y-%m-%d")}, True
            if new:
                with open(_file() + ".new", "w", encoding="utf-8") as f:
                    json.dump(d, f)
                os.replace(_file() + ".new", _file()); _kept["mt"] = None
    except Exception as e:
        K.log("model needs in memory not kept: %s" % type(e).__name__)


def need(mid):
    """MiB as measured here with today's settings; None = not measured yet"""
    d = kept().get(mid) or {}
    return d.get("mb") if d.get("used") and d.get("sig") == K.names._sig(mid) else None


def free_for(mid):
    """What is free once the models that are loaded now have made room. None = Windows didn't say."""
    r = K.hardware.ram_now()
    return None if not r else r["total"] - r["used"] + sum(v for k, v in running().items() if k != mid)


def fits(mid, free=None):
    """False only when it is known not to fit."""
    n = need(mid); f = free_for(mid) if free is None else free
    return n is None or f is None or n + AIR <= f


def warn(mid):
    """One plain sentence before a model loads that needs more normal memory than there is; "" = fine or not known. At most every ten minutes for the same model."""
    try:
        n, f = need(mid), free_for(mid)
        if fits(mid, f) or time.time() - _said.get(mid, 0) < 600:
            return ""
        _said[mid] = time.time(); other = K.fitting(mid, "small"); gb = lambda mb: sizes.said_mb(mb)
        return "%s needs about %s of this PC's normal memory, and %s are free. The whole PC can get very slow. Close big programs first%s." % (K.names.label(mid), gb(n), gb(f), ", or use %s" % other if other else "")
    except Exception as e:          # the load must never fail because of this sentence
        K.log("memory warning: %s" % type(e).__name__)
        return ""
