# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""How fast the model is writing right now. For every engine, while it thinks, too. An engine that sends its own running numbers is believed; for any other the words are counted here and the value is marked "about". Numbers only, never a word of a chat."""
import threading
import time

NOW, GIVES, LAST = {}, {}, {}          # chat -> its running step; engine -> it sends numbers of its own; the last value that was only counted
_LOCK = threading.Lock()
FRESH = 4          # seconds without a new word: then it isn't writing at the moment (a tool is working, or it is reading)


class Step:
    """One round of writing. words() for every piece that comes, numbers() when the engine says it itself."""

    def __init__(self, model, chat=""):
        self.model, self.chat = model, chat
        self.again()

    def again(self):
        self.t0 = self.t = None
        self.pieces = self.letters = 0
        self.own = None

    def words(self, text):
        if not text:
            return
        self.t = time.time()
        self.t0 = self.t0 or self.t
        self.pieces += 1; self.letters += len(text)
        self._put()

    def numbers(self, x):
        if isinstance(x, dict) and (x.get("predicted_n") or 0) >= 2 and (x.get("predicted_per_second") or 0) > 0:
            self.own, self.t = float(x["predicted_per_second"]), time.time()
            self._put()

    def written(self):
        return int(max(self.pieces, self.letters / 4))          # a piece is one token or a few; four letters are about one

    def speed(self):
        """-> (tokens a second, only counted?) or None while there is too little to say it."""
        if self.own:
            return round(self.own, 1), False
        if self.t0 and self.t - self.t0 >= 0.7 and self.written() >= 8:
            return round(self.written() / (self.t - self.t0), 1), True

    def _put(self):
        s = self.speed()
        if s:
            with _LOCK:
                NOW[self.chat] = {"chat": self.chat, "model": self.model, "write_tps": s[0], "about": s[1], "t": self.t}

    def over(self, keep=False):
        """This round is finished. keep = nobody else reports a value for it."""
        s = self.speed()
        import goon
        whole = round(time.time() - goon.T0[self.chat], 1) if self.chat in goon.T0 else None
        with _LOCK:
            NOW.pop(self.chat, None)
            if keep and s:
                LAST.clear(); LAST.update(model=self.model, read_tps=0, write_tps=s[0], about=s[1], written=self.written(), time=self.t, whole=whole)
        self.again()


def view(last, before=None):
    """For the page: the last finished value, and "now" while something is being written. before() = the last one from the time before this start."""
    with _LOCK:
        now = max((dict(x) for x in NOW.values() if time.time() - x["t"] < FRESH), key=lambda x: x["t"], default=None)
        out = dict(max(last or {}, LAST, key=lambda x: x.get("time") or 0))
    if not out.get("write_tps") and before:
        out = before() or out
    if now:
        now.pop("t"); out["now"] = now
    return out
