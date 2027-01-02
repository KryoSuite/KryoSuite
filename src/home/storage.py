# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""storage.py (0.2.25, P26) - KryoSuite looks after its own parts: models, tools and engines it loaded onto this PC. Never the person's files.
It knows what each part is for and when it was used last, puts what something better has replaced on one list, takes it away with one tap, and brings it back with one tap.
A part that is in use, was never tried, waits for something or is shared is never suggested. data/storage.json: names, sizes and days only."""
import sizes  # one way of counting GB
import json, os, threading, time

K = None
LOCK = threading.RLock()
DAY = 86400
AWAY, LOW = 14, 15 << 30          # days a replaced part must lie unused; bytes free below which the drive counts as nearly full
_going = {}


def start(k):
    global K
    K = k


def _file():
    return os.path.join(K.DATA, "storage.json")


def _load():
    d = K.jload(_file(), {})
    d = d if isinstance(d, dict) else {}
    for key, kind in (("used", dict), ("gone", list), ("keep", list)):
        if not isinstance(d.get(key), kind):
            d[key] = kind()
    return d


def _change(do):
    with LOCK:
        d = _load(); r = do(d); K.jsave(_file(), d)
        return r


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


# ---------------- when was it used
def note(rows):
    """From every look at the models: the loaded ones are in use today. Written once an hour, not at every look."""
    now = time.time(); up = [m["id"] for m in rows if m.get("status") == "loaded"]
    if not up or all(now - _seen.get(i, 0) < 3600 for i in up):
        return
    def do(d):
        for i in up:
            _seen[i] = now; x = d["used"].setdefault(i, {"first": now, "last": now, "days": []}); x["last"] = now
            if _day(now) not in x["days"]:
                x["days"] = (x["days"] + [_day(now)])[-30:]
    try:
        _change(do)
    except Exception as e:          # the state of the models is asked for all the time: a note must never disturb it
        K.log("storage: the day of use could not be saved: " + type(e).__name__)


_seen = {}


def _used(d):
    """{model: (last use, days of use)}, with the loads written down before this file existed."""
    out = {k: [v.get("last", 0), set(v.get("days") or [])] for k, v in d["used"].items() if isinstance(v, dict)}
    try:
        with open(K.LOAD_LOG, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line); x = out.setdefault(r["model"], [0, set()]); x[0] = max(x[0], float(r["time"])); x[1].add(_day(float(r["time"])))
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        pass
    return out


# ---------------- what may go
def _file_of(r):
    return next((f for f in r["files"] if f.lower().endswith(".gguf") and "mmproj" not in f.lower()), "")


def _better(o, n):
    """Is n a full replacement for o? -> the reason in words, or ''. Nothing is guessed: a newer build of the same model, or our measurements."""
    if o["uncensored"] and not n["uncensored"] or n["narrow"] and not o["narrow"]:
        return ""
    a, b = _file_of(o), _file_of(n)
    if any(K.measured.specialist(kind, b, [a]) for kind in K.measured.WORDS):
        return ""                               # clearly better at one kind of work: it keeps its job
    if o["of"] and o["of"] == n["of"] and o["old"] and not n["old"]:
        return "%s is the newer build of the same model" % n["name"]
    top = K.measured.best([a, b])
    if top and top["model"]["files"][0]["file"].lower() == b.lower():
        return "%s did better in the measurements" % n["name"]
    return ""


def _bound(models):
    """Models something is set to: the default, reminders and routines, projects and the game."""
    out = {K.settings().get("default_model")}
    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if isinstance(v, str) and v in models and "model" in str(k).lower():
                    out.add(v)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(K.settings())
    for f in ("routines.json", "projects.json"):
        for at in (K.DATA, K.CFG):
            walk(K.jload(os.path.join(at, f), {}))
    return out


def look(now=None):
    """-> every part with its purpose, last use and what may happen to it. state: use, waiting, new, keep, shared, yours, replaced"""
    now = now or time.time(); r = K.more_ask({"do": "parts"})
    if not r.get("ok"):
        return []
    rows, d = r["parts"], _load(); used, days = _used(d), d.get("days") if isinstance(d.get("days"), (int, float)) else AWAY
    live = {m["id"]: m for m in K.models()}; bound = _bound({x["model"] for x in rows if x["model"]})
    sees = {x["model"]: bool(live.get(x["model"], {}).get("vision")) for x in rows}
    for x in rows:
        u = used.get(x["model"]) if x["model"] else None
        x["last"] = u[0] if u else 0; x["why"] = ""
        x["state"] = ("waiting" if x["state"] in ("waiting", "busy", "failed") else "yours" if x["foreign"] and not x["bytes"] else "shared" if x["shared"] and not x["bytes"] else "keep" if x["id"] in d["keep"] else "use" if not x["chat"]
                      else "new" if not u else "use")
    for x in rows:
        if x["state"] != "use" or not x["chat"] or not x["bytes"] or x["model"] in bound or live.get(x["model"], {}).get("status") in ("loaded", "loading", "unknown") or now - max(x["last"], x["came"]) < days * DAY:
            continue
        for n in rows:
            un = used.get(n["model"])
            if n is x or n["state"] not in ("use", "keep") or not n["chat"] or not un or len({t for t in un[1] if t > _day(x["last"])}) < 3 or sees[x["model"]] and not sees[n["model"]]:
                continue                        # the new one has really taken over: used on three days since
            why = _better(x, n)
            if why:
                x.update(state="replaced", why=why, by=n["name"]); break
    return rows


def drives():
    """The drives our parts lie on: room, and whether models start slowly from there."""
    out, seen = [], set()
    for p in (K.DATA, K.places.get("models_ini"), *(K.places.get("model_dirs") or [])):
        v = os.path.splitdrive(os.path.abspath(str(p or K.DATA)))[0].upper()
        if v in seen or not v:
            continue
        seen.add(v)
        try:
            t = K.shutil.disk_usage(v + os.sep)
        except OSError:
            continue
        out.append({"drive": v, "free": t.free, "total": t.total, "low": t.free < min(LOW, t.total // 10)})
    return out


def slow():
    """A sentence when models start slowly because of their drive: measured at this PC's own loads, nothing is read for it."""
    sizes, by = K.model_sizes(), {}
    try:
        with open(K.LOAD_LOG, encoding="utf-8") as f:
            for line in f.readlines()[-200:]:
                try:
                    r = json.loads(line); by.setdefault(r["model"], []).append(float(r["secs"]))
                except (ValueError, KeyError, TypeError):
                    continue
    except OSError:
        return ""
    for m, s in by.items():
        gb = (sizes.get(m) or {}).get("gb") or 0; mid = sorted(s)[len(s) // 2]
        if len(s) >= 3 and gb >= 3 and mid > 40 and gb / mid < 0.2:
            return "%s needs about %d seconds to start, because its drive is slow. On a faster drive (Add features, \u201CWhere\u201D) new models start sooner." % (K.names.label(m), round(mid / 5) * 5)
    return ""


def gb(n):
    return "under 0.1 GB" if n < .1 * sizes.GB else sizes.said(n)


def view():
    _settle(); rows, d = look(), _load(); go = [x for x in rows if x["state"] == "replaced"]; free = sum(x["bytes"] for x in go); dr = drives(); low = next((x for x in dr if x["low"]), None)
    say = "I can free %s. Nothing you use." % gb(free) if go else ""
    if low:
        say = "Drive %s is nearly full: %s left. " % (low["drive"], gb(low["free"])) + (say or "KryoSuite has nothing there that you don\u2019t use.")
    hide = ("rec", "files", "foreign")
    return {"there": bool(K.more_file()), "rows": [{k: v for k, v in x.items() if k not in hide} for x in rows], "can": [x["id"] for x in go], "bytes": free, "say": say, "low": bool(low), "drives": dr, "slow": slow(),
            "gone": [{k: v for k, v in g.items() if k != "rec"} for g in reversed(d["gone"])], "going": list(_going), "days": d.get("days", AWAY), "days_default": AWAY, "auto": bool(d.get("auto")),
            "said": time.time() - (d.get("said") or 0) < 7 * DAY}


# ---------------- one tap
def clean(ids, by="the person"):
    """Takes these parts away. Looked at again right now: what has come into use since the list was shown stays."""
    rows = {x["id"]: x for x in look() if x["state"] == "replaced"}; go = [rows[i] for i in ids if i in rows]; stay = [i for i in ids if i not in rows]
    if K.reply_streaming() or K.create_api.GATE.making:
        return {"ok": False, "say": "Something is being made right now. Try again when it is done."}
    if not go:
        return {"ok": False, "say": "These are in use again, so nothing was removed." if stay else "There is nothing to remove."}
    def do(d):          # the entry first: whatever happens to the files, it is known what it was and how it comes back
        for x in go:
            d["gone"] = [g for g in d["gone"] if g.get("id") != x["id"]] + [{"id": x["id"], "name": x["name"], "what": x["what"], "bytes": x["bytes"], "when": time.time(), "why": x["why"], "by": by, "last": x["last"], "state": "going", "rec": x["rec"]}]
    _change(do)
    for x in go:
        _going[x["id"]] = time.time(); r = K.more_ask({"do": "remove", "id": x["id"]})
        if not r.get("ok"):
            _going.pop(x["id"], None); K.log("storage: %s stays: %s" % (x["id"], r.get("error")))
    n = sum(x["bytes"] for x in go); K.log("storage: %d parts go, %s, by %s" % (len(go), gb(n), by))
    return {"ok": True, "bytes": n, "say": "%s will be free again.%s You can bring them back any time." % (gb(n), " %d stayed because they are in use again." % len(stay) if stay else "")}


def _settle():
    """What was on its way out: gone, or still here."""
    d = _load()
    if not any(g.get("state") == "going" for g in d["gone"]):
        return
    r = K.more_ask({"do": "parts"})
    if not r.get("ok"):
        return
    here = {x["id"]: x["state"] for x in r["parts"]}
    def do(d):
        for g in list(d["gone"]):
            if g.get("state") != "going" or here.get(g["id"]) == "busy":
                continue
            _going.pop(g["id"], None)
            if g["id"] in here:
                d["gone"].remove(g)             # it could not be removed: it is in the list with the reason
            else:
                g["state"] = "gone"
    _change(do)


def back(i, agree=False):
    """The same part in the same size is loaded again."""
    _settle(); g = next((x for x in _load()["gone"] if x.get("id") == i and x.get("state") == "gone"), None)
    if not g:
        return {"ok": False, "say": "That one isn\u2019t on the list of removed parts."}
    r = K.more_ask({"do": "again", "id": i, "rec": g.get("rec") or {}, "agree": agree})
    if not r.get("ok"):
        return dict(r, say=r.get("error") or "")
    def do(d):
        d["gone"] = [x for x in d["gone"] if x.get("id") != i]; d["keep"] = [x for x in d["keep"] if x != i] + [i]       # wanted once more: not suggested again by itself
    _change(do)
    return {"ok": True, "say": "%s is coming back. You see it under Add features." % g["name"]}


def handle(b):
    a = b.get("do")
    if a == "clean":
        return clean([str(x) for x in b.get("ids") or []])
    if a == "back":
        return back(str(b.get("id")), b.get("agree") is True)
    if a == "keep":
        i, on = str(b.get("id")), b.get("on") is not False
        _change(lambda d: d.update(keep=[x for x in d["keep"] if x != i] + ([i] if on else [])))
    elif a == "said":           # "Not now": a week without that line
        _change(lambda d: d.update(said=time.time()))
    elif a == "set":
        def do(d):
            if isinstance(b.get("days"), int) and not isinstance(b["days"], bool):
                d["days"] = max(1, min(365, b["days"]))
            if isinstance(b.get("auto"), bool):
                d["auto"] = b["auto"]
        _change(do)
    return view()


def tick():
    """Once a day, when nothing is going on: with "by itself" on, the list is worked off. Off unless the person switched it on."""
    if not K.more_file() or not _load().get("auto") or K.state["live"] or K.reply_streaming():
        return
    ids = [x["id"] for x in look() if x["state"] == "replaced"]
    if ids:
        clean(ids, "KryoSuite itself")
