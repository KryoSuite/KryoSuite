# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""nohelper.py (0.2.25, X6) - a chat model that crashed goes on without its speed helper (the small part that guesses words ahead). It is slower that way, but the answer goes on.
Only a real crash counts, never a model that was put away. The helper's lines stay in models.ini, marked, and come back unchanged after a day; when it crashes again with them, they rest until the engine or the model is a new one.
data/no-helper.json: which model, since when, how often."""
import os, re, threading, time

K = None
MARK, DAY = "#helper-rests# ", 86400
LINE = re.compile(r"(?i)^\s*(?:spec-[\w-]+|model-draft|device-draft|[\w-]+-draft|draft-[\w-]+)\s*=")
_mx = threading.Lock()


def start(k):
    global K
    K = k


def _file():
    return os.path.join(K.DATA, "no-helper.json")


def _each(text, model, do):
    """The list with do(line) for every line of this model's own part."""
    out, here = [], False
    for l in text.splitlines(keepends=True):
        h = re.match(r"\s*\[([^\]]+)\]", l)
        here = h[1].strip() == model if h else here
        out.append(do(l) if here and not h else l)
    return "".join(out)


def without(text, model):
    return _each(text, model, lambda l: MARK + l if LINE.match(l) else l)


def with_(text, model):
    return _each(text, model, lambda l: l[len(MARK):] if l.startswith(MARK) else l)


def crashed(model, again=False):
    """Did the engine say that this model's program broke? Windows' codes for a crash, or the engine's own emergency stop. A 1 (ended from outside) only counts the second time."""
    try:
        m = next(x for x in K.http("GET", K.ENGINE + "/models", timeout=5)["data"] if x["id"] == model)["status"]
        c = int(m.get("exit_code") or 0) if m.get("failed") else 0
    except Exception:
        return 0
    return c if c < 0 or c >= 0xC0000000 or c == 3 or again and c else 0


def _sig(text, model):
    p = re.search(r"(?m)^\s*model\s*=\s*(.+?)\s*$", _each(text, model, lambda l: "\n" + l if l.lstrip().startswith("model") else "").strip())
    st = lambda f: "%d %d" % (os.path.getsize(f), int(os.path.getmtime(f))) if f and os.path.isfile(f) else ""
    return st(K.places.get("engine_exe")) + "|" + st(p and p[1].strip())


def _put(change):
    text = K.modes._text(); new = change(text)
    if new != text:
        K.shelf._write(K.INI, new); K.shelf._reload()
    return new != text


def off(model, again=False):
    """-> True: it crashed and is loaded without its helper from now on."""
    if not model or K.engines.owner_of(model):
        return False
    code = crashed(model, again)
    if not code:
        return False
    with _mx:
        try:
            text = K.modes._text()
            if without(text, model) == text:
                K.log("CRASH of %s (code %d): it has no speed helper that could be left out" % (model, code)); return False
            d = K.jload(_file(), {}); x = d.get(model) or {}; sig = _sig(text, model)
            n = (x.get("n") or 0) + 1 if x.get("sig") == sig else 1
            d[model] = {"t": time.time(), "n": n, "sig": sig, "code": code, "off": True}; K.jsave(_file(), d)          # first the note, then the list
            _put(lambda t: without(t, model)); K.room.fresh(model)
            K.log("CRASH of %s (code %d), time %d: goes on without its speed helper" % (model, code, n))
            return True
        except (OSError, ValueError) as e:
            K.log("without the helper: " + type(e).__name__); return False


def back():
    """The helpers that have rested long enough. Not while a model is answering."""
    d = K.jload(_file(), {})
    if not any(x.get("off") for x in d.values()) or K.state.get("live") or K.reply_streaming():
        return []
    with _mx:
        text, out = K.modes._text(), []
        for m, x in d.items():
            if x.get("off") and (x["sig"] != _sig(text, m) or x["n"] < 2 and time.time() - x["t"] > DAY):
                out.append(m); x["off"] = False
        if out:
            def change(t):
                for m in out:
                    t = with_(t, m)
                return t
            _put(change); K.jsave(_file(), d); K.log("the speed helper is back for " + ", ".join(out))
        return out


_seen = {"t": 0.0}


def tick():
    """Every few minutes: is a rest over?"""
    if time.monotonic() - _seen["t"] > 300:
        _seen["t"] = time.monotonic()
        try:
            back()
        except Exception as e:
            K.log("the speed helper: " + type(e).__name__)
