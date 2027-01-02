# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Add it and carry on (0.2.19). Somebody wishes for something KryoSuite can't make yet: after one yes the feature is added, and then the same wish is done in the same chat, with or without a window.
The wishes are kept in data\\carryon.json, what was attached to them beside it, so closing KryoSuite loses nothing. Adding itself is setup\\more.py's business; this file only waits for it."""
import hashlib, os, re, threading, time, traceback
import nolimits

K = None
LOCK = threading.RLock()
_mem, _run = {"d": None}, {"thread": None, "kicked": set(), "at": 0.0}
KINDS = {"pictures": "a new picture, drawing or photo", "picture-change": "to change a picture they already have", "picture-bigger": "to make a picture they already have bigger or sharper", "picture-cutout": "to cut something out of a picture or take its background away",
         "video": "a video or film clip", "music": "a song or music, also something to be sung", "sound": "a sound or noise as audio", "voice": "a text read aloud", "3d": "a 3D model or a 3D print"}
# One letter as the answer: a list of words made a real model name the thing a question was about ("Who sang this song?" = music).
ABOUT = re.compile(r"\W*(?!(?:how|what)\s+about\b|why\s+(?:not|don.?t)\b|wie\s+w\u00e4re?\b|wie\s+w\u00e4r.?s\b|warum\s+nicht\b)(?:what|who|whose|where|when|why|how|which|was|wer|wessen|wo|wann|warum|wieso|wie|welche[rsmn]?)\b[^.!]*\?\s*$", re.I)
ASK_NEW = """Somebody writes to an assistant on a PC:
<<<
%s
>>>
Answer with the letter only.
A = they ask for a new picture, drawing or photo to be made
B = they ask for a new video or film to be made
C = they ask for a new song or music to be made, or to be sung to
D = they ask for a sound or noise to be made
E = they ask for a text to be read aloud
F = they ask for a 3D model or a 3D print to be made
Z = anything else: a question about a song, a picture or a film, looking for something, a tip, a poem or other text, a plan, a program, small talk"""
ASK_PIC = """A picture is attached. Somebody writes about it to an assistant on a PC:
<<<
%s
>>>
Answer with the letter only.
A = something in the picture should become different: another colour, something added, another style
B = the picture should become bigger or sharper
C = something should be cut out, or the background taken away
D = a video should be made of it
E = a 3D model should be made of it
Z = a question about the picture (who, what, where, what is written there), or anything else"""
LETTERS, LETTERS_PIC = {"A": "pictures", "B": "video", "C": "music", "D": "sound", "E": "voice", "F": "3d"}, {"A": "picture-change", "B": "picture-bigger", "C": "picture-cutout", "D": "video", "E": "3d"}
SECS, NOTES = 6, 400            # so long the short question may take; so many "not now" are remembered


def start(k):
    global K
    K = k


def _file():
    return os.path.join(K.DATA, "carryon.json")


def _extra(i):
    return os.path.join(K.DATA, "carryon", re.sub(r"[^0-9a-f]", "", i) + ".json")


def _load():
    if _mem["d"] is None:
        d = K.jload(_file(), None)
        if d is None and K.safe_json.held(_file()):      # another program holds it: that is not "none", so nothing is written over it
            K.safe_json.forget(_file())
            raise K.safe_json.InUse("carryon.json")
        d = d if isinstance(d, dict) else {}
        _mem["d"] = {"wishes": [w for w in d.get("wishes") or [] if isinstance(w, dict) and w.get("id")], "no": [x for x in d.get("no") or [] if isinstance(x, str)]}
    return _mem["d"]


def _save():
    K.jsave(_file(), _load())


def _same(text):
    return hashlib.sha256(re.sub(r"\W+", " ", str(text).lower()).strip().encode("utf-8")).hexdigest()[:16]


def _rows():
    v = K.more_ask({"do": "view"})
    return {r["id"]: r for r in v.get("rows") or []} if v.get("ok") else None


# ---------------------------------------------------------------- is something wished for that isn't here yet?
def meant(text, pics=False, model=None):
    """One short question to the model that is loaded anyway -> a kind, or "". It never keeps anybody waiting: no answer in time = no wish."""
    ids = [m["id"] for m in K.models() if m["status"] == "loaded"]
    model = model if model in ids else ids[0] if ids else None
    if not model or K.reply_streaming() or K.create_api.GATE.making:
        return ""
    if ABOUT.match(text):
        return ""
    ask = (ASK_PIC if pics else ASK_NEW) % text[:300]
    got = []

    def go():
        try:
            got.append(K.quick(model, ask, 12, temp=0, limit=SECS))
        except Exception as e:
            K.log("carryon, short question: %s" % type(e).__name__)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(SECS + 1)
    return (LETTERS_PIC if pics else LETTERS).get((got[0] if got else "").strip()[:1].upper(), "")


def look(b):
    """-> {} (nothing to offer: the message just goes out) or {"kind", "offer": {...} or None}"""
    text, kind, cid = str(b.get("text") or ""), str(b.get("kind") or ""), str(b.get("chat") or "")
    with LOCK:
        no = _load()["no"]
        if _same(text) in no or kind and cid + ":" + kind in no:
            return {}
    if not kind:
        if not b.get("ask") or len(text) > 300:
            return {}
        rows = _rows()
        if rows is None or not _missing(rows, b.get("pics")):
            return {}                    # everything is here: no question at all
        kind = meant(text, bool(b.get("pics")), b.get("model"))
        if not kind or cid + ":" + kind in no or kind.startswith("picture-") and not b.get("pics"):
            return {}
    r = K.more_ask({"do": "has", "kind": kind})
    if not r.get("ok") or r.get("here"):
        return {}
    return {"kind": kind, "offer": r.get("offer")}


def _missing(rows, pics):
    it = K._more["it"]
    gives = {}
    for i, r in rows.items():
        for g in (it.feature(i) or {}).get("gives", []):
            gives[g] = gives.get(g, False) or r["state"] in ("on", "here") or bool(it.h.tool(g))
    return any(g in KINDS and not here and (pics or not g.startswith("picture-")) for g, here in gives.items())


# ---------------------------------------------------------------- yes, not now, and the buttons of a waiting wish
def answer(b, may=lambda cid: "", person=lambda: True):
    """may(chat) = why this one may not write there, or ""; person() = this one could also write into a chat with Full control: the person, or a program of the person, never another chat."""
    try:
        return _answer(b, may, person)
    except OSError as e:
        return {"ok": False, "error": K.plain_error(e)}


def _full_too(cid, person):
    """May this wish be done with Full control on? Yes for the person, and for whoever was let through (may) while it is on in that chat already."""
    return bool(person()) or nolimits.on(K.peek_chat(cid) or {"id": cid})


def _answer(b, may, person):
    do, cid, i = str(b.get("do") or ""), str(b.get("chat") or ""), str(b.get("id") or "")
    if do == "look":
        return {"ok": True, **look(b)}
    if do == "view":
        return {"ok": True, "wishes": view()}
    if do == "no":
        with LOCK:
            d = _load()
            d["no"] = (d["no"] + [_same(b.get("text")), cid + ":" + str(b.get("kind") or "")])[-NOTES:]
            _save()
        return {"ok": True}
    if do == "yes":
        text, f = str(b.get("text") or "").strip(), str(b.get("feature") or "")
        if not text or not re.fullmatch(r"[\w-]{1,80}", cid):
            return {"ok": False, "error": "That wish is empty. Please type it again."}
        with LOCK:                       # a second click
            same = next((x for x in _load()["wishes"] if x["chat"] == cid and x["state"] != "done" and _same(x["text"]) == _same(text)), None)
        if same:
            return {"ok": True, "id": same["id"]}
        why = may(cid)
        if why:
            return {"ok": False, "error": why}
        was = (_rows() or {}).get(f)
        if not was:
            return {"ok": False, "error": "That isn't on the list any more."}
        yes = b.get("agree") is True     # the licence note was in the question
        if not yes:                      # a model with a special licence: read first, and the wish isn't kept before
            t = next((o.get("terms") for o in [K.more_ask({"do": "has", "kind": str(b.get("kind") or "")}).get("offer") or {}] if o.get("id") == f), None)
            if t:
                return {"ok": False, "terms": t, "error": "Please read the note about the license first."}
        w = {"id": hashlib.sha256(("%s %s %s" % (cid, time.time(), text)).encode("utf-8")).hexdigest()[:16], "chat": cid, "text": text, "kind": str(b.get("kind") or ""), "feature": f, "name": was["name"], "state": "adding", "say": "",
             "paused": False, "person": _full_too(cid, person), "began": was["state"] == "off", "saved": os.path.exists(K.chat_path(cid)), "since": time.time()}
        new = b.get("chat_new") if isinstance(b.get("chat_new"), dict) and b["chat_new"].get("id") == cid else None
        os.makedirs(os.path.dirname(_extra(w["id"])), exist_ok=True)
        K.jsave(_extra(w["id"]), {"attachments": b.get("attachments") or [], "about": str(b.get("about") or ""), "chat": {k: v for k, v in new.items() if k != "full"} if new else None})
        with LOCK:
            _load()["wishes"].append(w)
            try:
                _save()
            except OSError:              # not kept, so it isn't there: the next click tries it again
                _load()["wishes"].remove(w)
                raise
        r = K.more_ask({"do": "add", "id": f, "agree": yes})
        _run["kicked"].add(w["id"])
        if not r.get("ok"):
            _set(w["id"], state="failed", say=r.get("error") or "It couldn't be added. Please try again.")
        wake()
        return {"ok": True, "id": w["id"]}
    with LOCK:
        w = next((dict(x) for x in _load()["wishes"] if x["id"] == i), None)
    if not w:
        return {"ok": False, "error": "That wish is done already."}
    if do == "pause":
        _set(i, paused=True)
        return K.more_ask({"do": "pause", "id": w["feature"]})
    if do == "go":                       # after a pause, or after something went wrong
        why = may(w["chat"])
        if why:
            return {"ok": False, "error": why}
        if w["state"] not in ("adding", "failed"):
            return {"ok": True}
        _set(i, paused=False, state="adding", say="", late=False, person=_full_too(w["chat"], person))
        _run["kicked"].add(i)
        r = K.more_ask({"do": "add", "id": w["feature"], "agree": b.get("agree") is True})
        if not r.get("ok"):
            _set(i, state="failed", say=r.get("error") or "")
        wake()
        return r
    if do == "drop":                     # nothing half stays: what this wish had begun to fetch goes, unless another wish waits for it
        if not _gone(i, unless="doing"):
            return {"ok": False, "error": "It is being made right now."}
        with LOCK:
            others = any(x["feature"] == w["feature"] and x["state"] != "done" for x in _load()["wishes"])
        r = (_rows() or {}).get(w["feature"]) or {}
        if w.get("began") and not others and r.get("state") not in ("on", "here", "off", None):
            K.more_ask({"do": "remove", "id": w["feature"]})
        return {"ok": True}
    return {"ok": False, "error": "That isn't known here."}


def _set(i, **k):
    with LOCK:
        w = next((x for x in _load()["wishes"] if x["id"] == i), None)
        if w and any(w.get(a) != v for a, v in k.items()):
            was = dict(w)
            w.update(k)
            try:
                _save()
            except OSError:
                w.clear()
                w.update(was)
                raise


def _gone(i, unless=None):
    with LOCK:
        d = _load()
        if unless and any(x["id"] == i and x["state"] == unless for x in d["wishes"]):
            return False
        d["wishes"] = [x for x in d["wishes"] if x["id"] != i]
        _save()
    try:
        os.remove(_extra(i))
    except OSError:
        pass
    return True


def view():
    with LOCK:
        ws = [dict(w) for w in _load()["wishes"] if w["state"] == "done" or not _deleted(w)]
    rows = _rows() if any(w["state"] in ("adding", "failed") for w in ws) else {}
    out = []
    for w in ws:
        r = (rows or {}).get(w["feature"]) or {}
        out.append({"id": w["id"], "chat": w["chat"], "text": w["text"][:200], "kind": w["kind"], "name": w["name"], "began": bool(w.get("began")), "private": w["state"] == "done" and bool((K.peek_chat(w["chat"]) or {"private": True}).get("private")), "state": "paused" if w["state"] == "adding" and w.get("paused") else w["state"],
                    "say": w["say"] or (r.get("say") or "Getting ready" if w["state"] == "adding" else ""), "done": r.get("done") or 0, "total": r.get("total") or 0, "pause": r.get("state") in ("loading", "waiting") and r.get("pause", True)})
    return out


# ---------------------------------------------------------------- waiting for it, then doing it
def wake():
    """Also at the start of KryoSuite: what was being fetched when it closed goes on."""
    with LOCK:
        if not (K and getattr(K, "more_file", lambda: None)()) or _run["thread"] and _run["thread"].is_alive() or not (_mem["d"]["wishes"] if _mem["d"] else os.path.exists(_file())):
            return
        _run["thread"] = threading.Thread(target=_loop, daemon=True)
        _run["thread"].start()


def _after_start():
    """Once, when the notes were read: a wish that was being done when KryoSuite closed is looked at again, and what belongs to no wish any more goes."""
    with LOCK:
        d = _load()
        for w in d["wishes"]:
            if w["state"] == "doing" and w["id"] not in _run["kicked"]:
                w["state"] = "ready"
        ids, folder = {w["id"] for w in d["wishes"]}, os.path.dirname(_extra(""))
        for f in os.listdir(folder) if os.path.isdir(folder) else []:
            m = re.fullmatch(r"([0-9a-f]{16})\.json", f)
            if m and m[1] not in ids and time.time() - os.path.getmtime(os.path.join(folder, f)) > 60:
                os.remove(os.path.join(folder, f))


def _loop():
    first, busy = True, True
    while not K.state.get("quitting"):
        try:
            if first:
                _after_start()
                first = False
            step()
            with LOCK:
                if not _load()["wishes"]:
                    _run["thread"] = None
                    return
                busy = any(w["state"] not in ("failed", "done") and not w.get("paused") for w in _load()["wishes"])
        except Exception as e:
            K.log("carryon: %s: %s" % (type(e).__name__, str(e)[:160]))
            busy = False
        time.sleep(1.5 if busy else 5)   # one that is paused or went wrong may wait for months


def step():
    with LOCK:
        ws = [dict(w) for w in _load()["wishes"]]
    for w in ws:
        if w["state"] == "done" and time.time() - w.get("ended", 0) > 90 or w["state"] != "doing" and _deleted(w) and not _undo(w):
            _gone(w["id"], unless="doing")
        elif not w.get("saved") and os.path.exists(K.chat_path(w["chat"])):
            _set(w["id"], saved=True)
    ws = [w for w in ws if w["state"] in ("adding", "failed", "ready") and not _deleted(w)]
    rows = _rows() if any(w["state"] != "ready" for w in ws) else {}
    if rows is None:
        return
    for w in ws:
        if w["state"] != "ready":
            r = rows.get(w["feature"])
            if not r:
                _set(w["id"], state="failed", say="That isn't on the list any more.")
                continue
            if r["state"] in ("on", "here"):
                if w["state"] == "failed" and w.get("late"):
                    continue             # the feature is here, the wish itself didn't get through: that waits for Try again
                _set(w["id"], state="ready", say="")
            elif r["state"] == "failed":
                _set(w["id"], state="failed", say=r.get("say") or "It couldn't be added. Please try again.")
                continue
            elif r["state"] in ("loading", "waiting", "other"):
                _set(w["id"], state="adding", say="", paused=False)      # also when it was begun again under Add features
                continue
            elif w["state"] == "adding" and not w.get("paused"):
                if w["id"] in _run["kicked"]:
                    _set(w["id"], paused=True)      # paused under Add features
                else:                    # KryoSuite was closed meanwhile
                    _run["kicked"].add(w["id"])
                    K.more_ask({"do": "add", "id": w["feature"]})
                continue
            else:
                continue
        begin(w["id"], w["chat"])


def begin(i, cid):
    """Takes the chat and starts the wish. Whatever goes wrong here, the chat is free again and the wish still waits."""
    kill = K.state["inject"].kill
    held = 0 if cid in K.resume_list()["active"] else K.claim(cid)
    if not held:
        return False                     # an answer is being written there, or was cut off and goes on first: the wish comes after it
    started = None
    try:
        with LOCK:                       # is it still wanted, now?
            w = next((x for x in _load()["wishes"] if x["id"] == i and x["state"] == "ready"), None)
            if w:
                w["state"], started = "doing", False
                _save()
                _run["kicked"].add(i)
                threading.Thread(target=run, args=(dict(w), held, kill), daemon=True).start()
                started = True
    finally:
        if not started:
            K.release(cid, held)
            if started is False:
                with LOCK:
                    for x in _load()["wishes"]:
                        if x["id"] == i:
                            x["state"] = "ready"
    return bool(started)


def _deleted(w):
    return w["chat"] in K.state.get("deleted", ()) or w.get("saved") and not os.path.exists(K.chat_path(w["chat"])) and w["chat"] not in K.UNSAVED


def _undo(w):
    """Its chat can still be brought back: so long the wish waits with it."""
    try:
        return any(re.fullmatch(re.escape(w["chat"]) + r"(-\d{9,11})?\.json", f) for f in os.listdir(os.path.join(K.DATA, "trash")))
    except OSError:
        return False


def run(w, held, kill):
    """The wish goes into its chat like a message of the person. The caller holds the chat (claim). Once the message stands in the chat this file has done its part: an answer that is cut off is carried on by KryoSuite itself."""
    cid, uid, ran, chat, say = w["chat"], "wish" + w["id"], False, None, ""
    there = lambda c: any(m.get("uid") == uid for m in (c or {}).get("messages") or [])
    try:
        x = K.jload(_extra(w["id"]), None)
        with K.chat_lock(cid):
            chat = K.wait_chat(cid, lambda: _deleted(w)) or (None if w.get("saved") else (x or {}).get("chat"))
            if chat and not there(chat):
                if nolimits.on(chat) and not w.get("person"):
                    say = "Full control is on in this chat now. Press Try again if the wish is yours."
                elif x is None:
                    say = "What belongs to this wish can't be read. Please type it again."
                else:
                    chat.pop("_over", None)
                    chat.setdefault("messages", [])
                    K.state["live"][cid], ran = chat, True
        if ran:
            p = x.get("about") or ""
            chat["about"] = p if p and K.allowed_file(p) and os.path.isfile(p) else ""
            K.log("carryon: %s is here, the wish goes on in %s" % (w["feature"], cid))
            K.run_turn(chat, {"chat_id": cid, "text": w["text"], "attachments": x.get("attachments") or [], "uid": uid, "_kill": kill}, lambda ev, d: None)
    except Exception:
        K.log("carryon ERR " + traceback.format_exc())
    finally:
        K.release(cid, held)
    if K.state.get("quitting"):
        return
    end = {"state": "done", "ended": time.time()} if there(chat) else {"state": "failed", "late": True, "say": say or "That didn't work just now."}
    for n in range(120):                 # the drive may be full for a moment; the wish must not stay as "being done"
        try:
            return _set(w["id"], **end)
        except OSError:
            time.sleep(5)
