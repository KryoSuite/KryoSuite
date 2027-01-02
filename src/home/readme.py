# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""readme.py - the readme inside KryoSuite. readme.json is made from the texts of the GitHub page; here is only decided what is shown by itself: once a welcome after the
first install, once what's new after an update, with every version in between. Works without internet."""
import glob, json, os, re, threading
import about, places

HERE, LOCK, K = os.path.dirname(os.path.abspath(__file__)), threading.Lock(), None
num = lambda v: tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:3])


def start(home):
    """At the start of the server, before a new chat could look like an old one."""
    global K
    K = home
    try:
        state()
    except Exception as e:
        home.log("README: can't tell whether this is new (%s)" % type(e).__name__)


def _file():
    return os.path.join(places.get("data"), "readme-seen.json")


def _load():
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(d):
    os.makedirs(os.path.dirname(_file()), exist_ok=True)
    with open(_file() + ".new", "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(_file() + ".new", _file())


def _before(now):
    """The version used before this one, from KryoSuite's own list of ended answers. "" = not known."""
    import report
    seen = [m[1] for m in (re.search(rb'"v": ?"(\d+\.\d+\.\d+)', x) for x in report._end(os.path.join(places.get("logs"), "ends.jsonl"), 1 << 20)) if m]
    old = [v.decode() for v in seen if num(v.decode()) < num(now)]
    return old[-1] if old else ""


def _used():
    """Has somebody chatted here before? Only counts files, opens none."""
    return bool(glob.glob(os.path.join(K.CHATS, "*.json"))) if K else False


def state():
    """{"show": "welcome", "update" or "", "from": the version before}. Decided once per version and kept until the page was closed."""
    now = about.number()
    with LOCK:
        d = _load()
        if not now or d.get("done") == now:
            return {"show": "", "from": d.get("from") or ""}
        if d.get("for") != now:
            old = d.get("done") or d.get("last") or _before(now)
            if old and num(old) >= num(now):      # back to an older one: nothing is new
                d.update({"for": now, "show": "", "done": now})
            else:
                d.update({"for": now, "from": old, "show": "update" if old or _used() else "welcome"})
            d["last"] = now
            _save(d)
        return {"show": d.get("show") or "", "from": d.get("from") or ""}


def page():
    """All the page needs. {"version", "show", "from", "since": [versions], "older": [versions], "welcome", "sections"}"""
    try:
        with open(os.path.join(HERE, "readme.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {"version": about.number(), "show": "", "from": "", "since": [], "older": [], "welcome": [], "sections": []}
    s = state()
    since = [v for v in d["versions"] if num(v["n"]) > num(s["from"])] if num(s["from"]) else []
    since = since or d["versions"][:1]
    return {"version": about.number() or d["version"], "show": s["show"], "from": s["from"], "since": since, "older": [v for v in d["versions"] if v not in since], "welcome": d["welcome"], "sections": d["sections"], "maker": about.maker()}


def seen():
    now = about.number()
    with LOCK:
        d = _load()
        d.update({"done": now, "for": now, "last": now})
        _save(d)
    return {"ok": True}
