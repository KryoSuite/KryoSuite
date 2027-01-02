# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""presets.py ( part 2) - named settings of a model, nested in the model list: the person's own first, then KryoSuite's.
A preset holds context size, KV cache quality and, if the person set one, a temperature. KryoSuite's are worked out for THIS PC by the same planner as the context bar (inuse.py) and appear only when they really differ.
Applying one goes through inuse.act: loaded anew, the chat stays, the lines before come back when loading fails.
A model with an engine of its own: a preset holds everything that was changed against its start sheet ("lines"), and the one from KryoSuite is the sheet itself."""
import os
import re
import threading
import time

K = None
_mx = threading.Lock()
MOST = 40          # letters in a name, so it fits into the list
SAFE, LONG, FAST, SHEET = "ks-safe", "ks-long", "ks-fast", "ks-sheet"
NAMES = {SAFE: "Safe start", LONG: "Long chats", FAST: "Faster answers", SHEET: "As set up"}


def start(k):
    global K
    K = k


def _file():
    return os.path.join(K.CFG, "presets.json")


def _load():
    d = K.jload(_file(), {}); d = d if isinstance(d, dict) else {}
    return {"own": d.get("own") if isinstance(d.get("own"), dict) else {}, "at": d.get("at") if isinstance(d.get("at"), dict) else {}, "gone": d.get("gone") if isinstance(d.get("gone"), dict) else {}}


def _own(d, mid):
    return [p for p in d["own"].get(mid) or [] if isinstance(p, dict) and isinstance(p.get("name"), str) and isinstance(p.get("ctx"), int)]


def _alone(mid):
    """-> (engine id, its config) when the model has an engine of its own that KryoSuite can start with other settings, else None"""
    own = K.modelpage.ownengine.of(mid)
    return own[:2] if own and own[2] and len(own[1].get("models") or {}) == 1 else None


def _now(mid, chat=None):
    """What is set right now: size, quality, and the temperature only if the person set one for this chat."""
    sec = K.inuse._sec(mid) or {}; t = (chat or {}).get("temp"); own = _alone(mid)
    if own:
        return {"ctx": int((own[1]["models"].get(mid) or {}).get("ctx") or 0), "kv": None, "temp": t if isinstance(t, (int, float)) and not isinstance(t, bool) else None, "lines": K.modelpage.ownengine.changed(own[0])}
    return {"ctx": int(sec.get("ctx-size") or 0), "kv": K.inuse._kv(sec), "temp": t if isinstance(t, (int, float)) and not isinstance(t, bool) else None, "more": K.modelpage.kept(mid)}


def _same(p, now, chat):
    if "lines" in now:
        return (p.get("lines") or {}) == now["lines"] and (chat is None or p.get("temp") == now["temp"])
    return p["ctx"] == now["ctx"] and p.get("kv") == now["kv"] and (p.get("more") or {}) == (now.get("more") or {}) and (chat is None or p.get("temp") == now["temp"])


def ours(v):
    """KryoSuite's presets for this model on this PC. v = inuse.view(...). Nothing is offered that brings nothing."""
    d, kv, rows = v.get("default"), v.get("kv_default"), {r["n"]: r for r in v.get("sizes_default") or []}
    if not d or v.get("train") is None:
        return []
    line = lambda i, n, say, when, cost: {"id": i, "name": NAMES[i], "own": False, "ctx": n, "kv": kv, "temp": None, "say": say, "when": when, "cost": cost, "speed": rows.get(n, {}).get("speed"), "fit": rows.get(n, {}).get("fit", ""), "real": bool(rows.get(n, {}).get("real")) and v.get("kv") == kv}
    base = rows.get(d); word = K.inuse.size_word          # each says first why it is called that
    out = [line(SAFE, d, "Called safe because the model and its context fit into this PC\u2019s memory with room to spare, so it shouldn\u2019t run out." if (base or {}).get("fit") == "fits" else "Called safe because this PC has enough memory for it, although a part of the model runs outside the graphics card.", "you aren\u2019t sure or just want it to work", "")]
    if not base:
        return out
    big = [n for n, r in rows.items() if n > d and n <= v["train"] and (r["fit"] == "fits" or r["fit"] == "slower" and (r.get("speed") or 0) >= .6 * (base.get("speed") or 1e9))]
    if big:
        n = max(big); out.append(line(LONG, n, "Called long because it keeps %s of chat and files in mind instead of the usual %s." % (word(n), word(d)), "the chat or the documents are long", "a full chat takes longer to read" + (", and writing is slower" if rows[n]["fit"] == "slower" and base["fit"] == "fits" else "")))
    small = [n for n, r in rows.items() if 8192 <= n < d and (r.get("speed") or 0) >= 1.15 * (base.get("speed") or 1e9)]
    if small:
        n = max(small); out.append(line(FAST, n, "Called faster because more of the model is on the graphics card: about %g tok/s instead of the usual %g." % (round(rows[n]["speed"]), round(base["speed"])), "you mostly have short questions and answers", "it keeps %s in mind instead of %s, so long chats are summed up sooner" % (word(n), word(d))))
    return out


def named(mid):
    """The person's own presets of this model."""
    return _own(_load(), mid)


def _view_own(mid, chat):
    f = K.modelpage.facts(mid)
    if not f or not f.get("own"):
        return None
    d, now = _load(), _now(mid, chat); ctx = lambda ls: int(ls.get("ctx-size") or f["star"].get("ctx-size") or 0); sheet = {"id": SHEET, "name": NAMES[SHEET], "own": False, "lines": {}, "temp": None, "say": "Called that because the engine starts just as it was set up, without any change.", "when": "you aren\u2019t sure or want everything as it was", "cost": ""}
    rows = [{**p, "own": True} for p in _own(d, mid)] + [sheet]
    for p in rows:
        ls = p.get("lines") or {}; p.update(ctx=ctx(ls), kv=ls.get("cache-type-k") or f["star"].get("cache-type-k"), fit="", speed=None, real=False, word=K.inuse.size_word(ctx(ls)))
    at = next((p for p in rows if p["id"] == d["at"].get(mid)), None); hit = at if at and _same(at, now, chat) else next((p for p in rows if _same(p, now, chat)), None)
    for p in rows:
        p["now"] = p is hit
    return {"can": True, "model": mid, "rows": rows, "at": (hit or at or {}).get("id"), "name": (hit or at or {}).get("name", ""), "changed": bool(at and not hit), "over": at["id"] if at and at["own"] and not hit else None,
            "hint": hint({**now, "ctx": now["ctx"] or ctx({})}, {"default": ctx({})}, [p["name"] for p in rows]), "gone": (d["gone"].get(mid) or {}).get("name"), "doing": K.inuse.DOING.get(mid), "used": None}


def view(mid, chat=None):
    if _alone(mid):
        v = _view_own(mid, chat)
        if v:
            return v
    v = K.inuse.view(mid, chat, True)
    if not v.get("can"):
        own = K.modelpage.ownengine.of(mid)          # an engine beside the router: started only by its own script: no presets, but the page that says why
        return {"can": False, "model": mid, "rows": [], "why": v.get("why"), "page": bool(own and own[2])}
    d, now = _load(), _now(mid, chat); rows = [{**p, "own": True} for p in _own(d, mid)] + ours(v); now["ctx"] = now["ctx"] or v.get("ctx") or 0
    words = {r["n"]: r for r in v.get("sizes") or []}
    for p in rows:
        p["word"] = K.inuse.size_word(p["ctx"])
        if p["own"]:
            r = words.get(p["ctx"], {}); p["fit"] = r.get("fit", ""); p["speed"] = r.get("speed") if p.get("kv") == v.get("kv") else None; p["real"] = bool(r.get("real")) and p["speed"] is not None
    at = next((p for p in rows if p["id"] == d["at"].get(mid)), None); hit = at if at and _same(at, now, chat) else next((p for p in rows if _same(p, now, chat)), None)
    for p in rows:
        p["now"] = p is hit
    return {"can": True, "model": mid, "rows": rows, "at": (hit or at or {}).get("id"), "name": (hit or at or {}).get("name", ""), "changed": bool(at and not hit), "over": at["id"] if at and at["own"] and not hit else None,
            "hint": hint(now, v, [p["name"] for p in rows]), "gone": (d["gone"].get(mid) or {}).get("name"), "doing": v.get("doing"), "used": v.get("used")}


def said(mid):
    """The name for the list and the closed box, without the planner: only what the person chose, and "(changed)" when the settings are no longer those."""
    d = _load(); i = d["at"].get(mid)
    if not i:
        return ""
    p = next((p for p in _own(d, mid) if p["id"] == i), None); now = _now(mid)
    if p:
        return p["name"] + ("" if _same(p, now, None) else " (changed)")
    if i == SHEET:
        return NAMES[i] + (" (changed)" if now.get("lines") else "")
    x = d["at"].get(mid + "|as")          # one of ours: what it was when it was chosen
    return NAMES[i] + ("" if isinstance(x, list) and x == [now["ctx"], now["kv"]] and not now.get("more") else " (changed)") if i in NAMES else ""


def hint(now, v, taken):
    """Two plain ideas for a name that fit the settings. Only shown in the empty box."""
    hot, long_ = (now["temp"] or 0) > 1.1, now["ctx"] > (v.get("default") or 1 << 60); ideas = []
    ideas += ["Long stories"] if hot and long_ else []
    ideas += ["Story writing"] if hot else []; ideas += ["Long documents"] if long_ else []
    ideas += ["Facts and code"] if now["temp"] is not None and now["temp"] < .5 else []; ideas += ["Short questions"] if now["ctx"] < (v.get("default") or 0) else []
    low = {t.lower() for t in taken}
    return [i for i in ideas + ["My everyday chat", "While gaming"] if i.lower() not in low][:2]


def _name(d, mid, name, but=None):
    """-> (the name, None) or (None, why not)"""
    n = re.sub(r"\s+", " ", str(name or "")).strip()
    if not n:
        return None, "Give it a name first."
    if len(n) > MOST:
        return None, "That name is too long: at most %d letters." % MOST
    if n.lower() in {x.lower() for x in NAMES.values()} or any(p["name"].lower() == n.lower() and p["id"] != but for p in _own(d, mid)):
        return None, "\u201c%s\u201d is taken. Choose another name." % n
    return n, None


def act(b, chat=None):
    """{"do": use|save|over|rename|remove|undo, "model", ...}: only from the person's own click."""
    mid, do = b.get("model"), b.get("do")
    alone = _alone(mid)
    if not alone and (K.inuse._sec(mid) is None or K.engines.owner_of(mid)):
        return {"error": "The settings of this model can\u2019t be changed here."}
    if do == "use":
        return _use(b, mid, chat)
    with _mx:
        d = _load(); own = _own(d, mid); p = next((p for p in own if p["id"] == b.get("id")), None)
        if do == "save":
            n, no = _name(d, mid, b.get("name"))
            if no:
                return {"error": no}
            p = {"id": "own-%x" % int(time.time() * 1000), "name": n, **_now(mid, chat)}
            if not alone and (not p["ctx"] or p["kv"] is None):
                return {"error": "These settings stand differently in the model list, so they can\u2019t be kept as a preset. Choose a context size and a KV cache quality first."}
            own.append(p); d["at"][mid] = p["id"]; say = "Saved as \u201c%s\u201d." % n
        elif do == "undo":
            p = d["gone"].pop(mid, None)
            if not p:
                return {"error": "There is nothing to bring back."}
            at = p.pop("_at", None); own = [x for x in own if x["id"] != p["id"]]; n, no = _name(d, mid, p["name"], p["id"])
            p["name"] = n or p["name"][:MOST - 4] + " (2)"; own.insert(min(at if isinstance(at, int) else len(own), len(own)), p); say = "\u201c%s\u201d is back." % p["name"]
        elif not p:
            return {"error": "That preset isn\u2019t there any more."}
        elif do == "over":
            d["gone"][mid] = {**p, "_at": own.index(p)}; now = _now(mid, chat)
            if not alone and (not now["ctx"] or now["kv"] is None):
                return {"error": "These settings can\u2019t be kept as a preset."}
            p.update(now); d["at"][mid] = p["id"]; say = "\u201c%s\u201d now holds these settings." % p["name"]
        elif do == "rename":
            n, no = _name(d, mid, b.get("name"), p["id"])
            if no:
                return {"error": no}
            p["name"] = n; say = "Now called \u201c%s\u201d." % n
        elif do == "remove":          # the model and its settings stay as they are
            d["gone"][mid] = {**p, "_at": own.index(p)}; own.remove(p); say = "\u201c%s\u201d is removed. The settings stay as they are." % p["name"]
            if d["at"].get(mid) == p["id"]:
                d["at"].pop(mid)
        else:
            return {"error": "unknown"}
        d["own"][mid] = own; K.jsave(_file(), d)
    K.shelf.tell()          # every open page shows the new name
    return {"ok": True, "say": say, "id": p["id"]}


def _use(b, mid, chat):
    p = next((p for p in view(mid, chat)["rows"] if p["id"] == b.get("id")), None)
    if not p:
        return {"error": "That preset isn\u2019t there any more."}
    if _alone(mid):
        return _use_own(b, mid, p)
    more = {**{i: None for i in K.modelpage.kept(mid)}, **(p.get("more") or {})}          # what the page changed for another preset goes back to its default
    what = {"ctx": p["ctx"], **({"kv": p["kv"]} if p.get("kv") else {})}; say = {"used": b.get("used"), "sure": b.get("sure")}
    r = K.modelpage.put(mid, {**what, **more}, say) if more else K.inuse.act({"model": mid, **what, **say})
    if r.get("ok"):
        with _mx:
            d = _load(); d["at"][mid] = p["id"]; d["at"][mid + "|as"] = [p["ctx"], p.get("kv")]; K.jsave(_file(), d)
        r["temp"] = p.get("temp"); r["name"] = p["name"]; K.shelf.tell()
    return r


def _use_own(b, mid, p):
    f = K.modelpage.facts(mid); R = K.modelpage.rest; own = K.modelpage.ownengine; new = {k: None for k in own.changed(f["own"])}
    for k, v in (p.get("lines") or {}).items():          # the file may have been changed by hand: every line is looked at as if it were typed on the page
        o = own._option(f["opts"], k)
        if k != (o or {}).get("name") and k not in (o or {}).get("names", ()) or R.check(o, R._shown(o, v))[1]:
            return {"error": "\u201c%s\u201d in this preset isn\u2019t a setting of this engine, so nothing was changed." % k[:60]}
        new[k] = str(v)
    r = own.apply(mid, new, b, {"ctx": p["ctx"] or None, "kv": p.get("kv")})
    if r.get("ok"):
        with _mx:
            d = _load(); d["at"][mid] = p["id"]; K.jsave(_file(), d)
        r["temp"] = p.get("temp"); r["name"] = p["name"]; K.shelf.tell()
    return r
