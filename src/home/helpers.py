# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# helpers.py - the small programs KryoSuite starts for chats: the tool collection, and whatever "Add features" brought (kryosuite.json, features).
#   servers()   the tool servers this PC has without anybody writing a list: the tool collection, and every feature with "group" and "command"
#   feature(i)  what "Add features" noted for one feature, {} when it isn't there
#   sync()      takes over what "Add features" remembers (data\\features.json) into kryosuite.json, whichever window added or removed it
#   changed(r)  the same at once, and everything a removed feature had running is ended before its files go (r = the app's tool servers)
#   let_go()    ends the helpers, so that a removed feature's files can go. Called when features change; a helper comes back by itself when it is needed
import json, os, sys, threading, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import places

NAMES = ("video", "pictures", "voice", "search", "listen", "opencode")
_seen = {"t": -9.0, "have": []}
_sync = {"mt": None, "lock": threading.Lock()}


def _file(p):
    return places.ROOT.rstrip("\\/") + p[1:] if p.startswith("@") else p      # "@" = inside KryoSuite's folder


def _put(v, i, parts):
    """The places in what a feature wants remembered, also inside lists."""
    if isinstance(v, list):
        return [_put(x, i, parts) for x in v]
    if isinstance(v, dict):
        return {k: _put(x, i, parts) for k, x in v.items()}
    if not isinstance(v, str):
        return v
    w = v = _file(v)
    for k, p in [("{part:%s}" % n, _file(q)) for n, q in parts.items()] + [("{work}", os.path.join(places.get("data"), "features", i)), ("{app}", places.HERE), ("{root}", places.ROOT)]:
        w = w.replace(k, p)
    return w if w == v else w.replace("/", "\\")


def sync():
    if places.mine:
        return
    p = os.path.join(places.get("data"), "features.json")
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return
    if mt == _sync["mt"]:
        return
    with _sync["lock"]:
        if mt == _sync["mt"]:
            return
        try:
            with open(p, encoding="utf-8-sig") as f:
                on = json.load(f)["on"]
            fs = {i: _put(x.get("set") or {}, i, x.get("parts") or {}) for i, x in on.items()}
            ts = {t: _file(v) for x in on.values() for t, v in (x.get("tools") or {}).items()}
            c = places._cfg()
            was, tools, had = c.get("feature_tools") or {}, c.get("tools") or {}, c.get("features") or {}
            ts = {t: v for t, v in ts.items() if not tools.get(t) or tools[t] in (v, was.get(t))}        # a tool the person has set up already is never replaced
            gone = [t for t, v in was.items() if v and t not in ts]
            new = {"features": {**{i: None for i in had if i not in fs}, **fs}, "feature_tools": {**{t: None for t in gone}, **ts}, "tools": {**{t: None for t in gone if tools.get(t) == was[t]}, **ts}}
            if any((c.get(k) or {}).get(a) != b for k, d in new.items() for a, b in d.items()):
                places.save(new)
            _sync["mt"], _seen["t"] = mt, -9.0
            oc = sys.modules.get("oc_home")
            if oc:
                oc.tidy()
        except (OSError, ValueError, KeyError, AttributeError, TypeError):       # half written or held: looked at again next time
            pass


def changed(registry=None):
    sync()
    if registry:
        had = [s.proc for s in registry.servers.values() if s.proc]
        registry.fresh()
        left = [s.proc for s in registry.servers.values()]
        for p in had:
            if p not in left:
                try:
                    p.wait(5)
                except Exception:
                    pass
    let_go()


def feature(i):
    sync()
    f = (places.get("features") or {}).get(i)
    return f if isinstance(f, dict) else {}


def python():
    p = os.path.join(os.path.dirname(sys.executable), "python.exe")      # KryoSuite itself runs without a window; its helper needs the one that can talk
    return p if os.path.exists(p) else sys.executable


def servers():
    if places.mine:
        return {}
    sync()
    if time.monotonic() - _seen["t"] > 2:
        import kryo_tools
        _seen.update(have=kryo_tools.have(), t=time.monotonic())
    here = os.path.dirname(os.path.abspath(__file__))
    out = {"kryosuite": {"group": "studio", "enabled": True, "command": python(), "args": ["-X", "utf8", "-I", os.path.join(here, "kryo_tools.py")],
                         "env": {"KRYO_HAVE": ",".join(_seen["have"]), **({"KRYOSUITE_CONFIG": places.FILE} if places.FILE else {})}}}      # changes when a maker comes or goes, so it starts again
    for i, f in (places.get("features") or {}).items():
        if isinstance(f, dict) and f.get("group") and f.get("command") and os.path.exists(f["command"][0]):
            if f.get("cwd"):
                os.makedirs(f["cwd"], exist_ok=True)
            out[f.get("server") or i] = {"group": f["group"], "enabled": True, "command": f["command"][0], "args": list(f["command"][1:]), "env": f.get("env") or {}, "cwd": f.get("cwd"), "startup_timeout": 120}
    return out


def _at_work(name):
    """A maker in the middle of a picture or a sentence is not cut off because something else was added."""
    if name not in ("pictures", "voice", "video"):
        return False
    import urllib.request
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(places.url(name) + "/health", timeout=2) as r:
            h = json.loads(r.read())
        return bool(h.get("busy") or h.get("waiting"))
    except (OSError, ValueError):
        return False


def let_go(data=None):
    import psutil
    for n in NAMES:
        p = os.path.join(data or places.get("data"), "run", n + ".json")
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            x = psutil.Process(d["pid"])
            if n == "opencode" and os.path.normcase(places.tool(n) or "") == os.path.normcase(x.exe()):
                continue                        # still wanted: an answer may be on its way
            if abs(d["born"] - x.create_time() * 1000) < 1500 and not _at_work(n):       # only the very program we started, never another one with its number
                x.kill()
                x.wait(5)
        except (OSError, ValueError, KeyError, psutil.Error):
            pass
