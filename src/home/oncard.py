# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# oncard.py: says in plain words whether a loaded model stands whole on the graphics card. The engine doesn't tell, so it is worked out:
# what the model file and this chat size need, against what the engine's own program really takes on the cards (Windows' counter).
import os
import time

K, NEAR = None, 0.97          # a little less than counted is still all of it
_shape = {}


def start(k):
    global K
    K = k


def need(path, ctx):
    """(MB of the model that belong on a card, MB of chat memory)"""
    import gguf
    import rules
    key = (path, os.path.getmtime(path))
    if key not in _shape:
        _shape[key] = rules.shape(gguf.read(path))
    s = _shape[key]; s_ = {**s, "state": s.get("state", 0) / rules.PLACES}
    return (s["rest"] + s["experts"]) / rules.MIB, rules._memory(s_, ctx)


def share(body, memory, taken):
    """How much of the model is on the card, 0 to 1. None = can't be said."""
    if body <= 0 or taken is None:
        return None
    return max(0.0, min(1.0, (taken - memory) / body))


def words(x, experts=False):
    if x is None:
        return ""
    if x >= NEAR:
        return "The whole model is on the graphics card."
    if x < 0.1:          # the engine's own working room can look like a small part of the model (measured: 0.05 to 0.08 with no layer on the card)
        return "The model runs on the processor."
    return "About %d of 10 parts of the model are on the graphics card, the rest runs on the processor%s." % (max(1, min(9, round(x * 10))), ". This kind of model is made for that" if experts else ", which is slower")


def now(path, sec, taken):
    """taken = MB the engine's program has on the cards now. Without what else it keeps there: the picture reader and a speed helper."""
    if sec.get("device") == "none":
        return {"share": 0.0, "say": words(0.0)}
    for f, off in ((sec.get("mmproj"), sec.get("mmproj-offload") == "false"), (sec.get("model-draft"), sec.get("device-draft") == "none")):
        if f and not off and os.path.isfile(f):
            taken -= os.path.getsize(f) / 2 ** 20
    b, m = need(path, int(sec.get("ctx-size") or 0) or 4096); x = share(b, m, taken)
    return {"share": x, "say": words(x, bool(_shape[(path, os.path.getmtime(path))]["experts"]))}


def said(mid, sec):
    """For the model list: one sentence about a loaded model, "" = not known."""
    try:
        if not K.tune.tools():
            return ""
        g = getattr(K, "GPUMEM", {})
        row = next((p for p in g.get("procs") or [] if p["name"] == "AI engine (%s)" % mid), None) if time.time() - g.get("time", 0) < 60 else None
        if sec.get("device") != "none" and not row:
            return ""
        return now(K.model_file(mid), {**(K.ini_sections().get("*") or {}), **sec}, row["dedicated_mb"] if row else 0)["say"]
    except Exception:          # a file nobody can read, another engine: nothing is claimed
        return ""
