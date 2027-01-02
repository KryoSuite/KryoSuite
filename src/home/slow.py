# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Slower than usual: is it lasting, and why?. One short dip is no news; what lasts is said once, with the cause if the program knows it, and a reload is only offered when it can help and nobody is in the middle of something. Numbers and program names only."""
import sizes  # one way of counting GB
import threading
import time

K = None          # home_server, for what is running right now
SEEN, SINCE = {}, {}          # model -> its last answers [(when, share of normal, seconds of writing)]; model -> since when parts of it sit in the main memory
_LOCK = threading.Lock()
LONG, TWICE, FRESH, HOLD = 45, 2, 900, 45          # seconds one slow answer must have written; else this many in a row; how long an answer counts; how long spilling must last


def note(model, share, tokens, tps):
    """Every finished piece of writing of 40 tokens and more."""
    if not model or not share or not tps or (tokens or 0) < 40:
        return
    with _LOCK:
        SEEN[model] = (SEEN.get(model) or [])[-5:] + [(time.time(), share, tokens / tps)]


def forget(model=None):
    """The model was loaded again: what was before says nothing any more."""
    with _LOCK:
        for d in (SEEN, SINCE):
            d.pop(model, None) if model else d.clear()


def lasting(model, below=0.5):
    """Is it still slow, and for long enough to be worth a word? The newest answer decides; then either it was a long one, or the one before was slow as well."""
    now = time.time()
    with _LOCK:
        rows = [r for r in SEEN.get(model) or [] if 0 <= now - r[0] < FRESH]
    if not rows or rows[-1][1] >= below:
        return False
    n = next((i for i, r in enumerate(reversed(rows)) if r[1] >= below), len(rows))
    return n >= TWICE or rows[-1][2] >= LONG


def stays(model, spilling):
    """Parts of the model in the main memory: true only when it has been so for a while."""
    with _LOCK:
        if not spilling:
            SINCE.pop(model, None)
            return False
        return time.time() - SINCE.setdefault(model, time.time()) >= HOLD


def busy():
    """Is an answer or a job running? Then no reload is offered."""
    try:
        return bool(K.reply_streaming() or K.create_api.GATE.making or any(a.get("busy") for a in list(K.ACTIVE.values())))
    except Exception:
        return True


def can_reload(model):
    """An engine of its own keeps its fixed share of the card: loading it again changes nothing."""
    try:
        return bool(model) and not K.engines.owner_of(model) and not busy()
    except Exception:
        return False


def _ram_free():
    try:
        import psutil
        return psutil.virtual_memory().available / 1024 ** 3
    except Exception:
        return None


def cause():
    """What the program knows for sure, as one plain sentence; "" when it doesn't know."""
    try:
        if K.create_api.GATE.making:
            return "Something is being made on the graphics card at the same time (%s)." % str(K.create_api.GATE.making).strip(" .")
        if any(getattr(p, "poll", lambda: 0)() is None for p in list((K.state.get("procs") or {}).values())):
            return "A command of the AI is running at the same time, for example a build or a test."
        ram = _ram_free()
        if ram is not None and ram < 1.5:
            return "The normal memory of this PC is almost full (%s free)." % sizes.said(ram * sizes.GB)
        rows = [p for p in K.GPUMEM.get("procs") or [] if not str(p.get("name") or "").startswith("AI engine") and p.get("part") != "engine" and (p.get("dedicated_mb") or 0) >= 2048] if 0 <= time.time() - (K.GPUMEM.get("time") or 0) < 60 else []
        if rows:
            p = max(rows, key=lambda p: p["dedicated_mb"])
            return "%s is using %s of graphics memory." % (p["name"], sizes.said_mb(p["dedicated_mb"]))
    except Exception:
        pass
    return ""


def words(share, model):
    """The one line in the chat. A repair is only promised where the program really tries one."""
    own = True
    try:
        own = bool(K.engines.owner_of(model))
    except Exception:
        pass
    why = cause()
    return "The answers are slower than usual (%d%% of normal).%s%s" % (100 * share, " " + why if why else "", "" if own else " When the answer is finished, KryoSuite loads the model again to see if that helps.")
