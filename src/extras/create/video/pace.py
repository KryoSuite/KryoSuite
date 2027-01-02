# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# pace.py - how far a job is and how long it still takes, measured from the engine's own step counter while it works. Nothing is promised before something was measured.
import json, math, os, re, time


def words(sec, least=False):
    """'about 4 min left'; at least = a piece of the work was never timed on this PC."""
    n, unit = (max(10, math.ceil(sec / 10) * 10), "s") if sec < 90 else (math.ceil(sec / 60), "min")
    return "%s %d %s left" % ("at least" if least else "about", n, unit)


class Pace:
    """parts = how much work each part is (its pictures). bar = what a line of the counter that counts looks like, None = this work has no counter.
    tail = how long the work after the last step usually takes, compared with all steps together; used until this PC has measured it.
    file + key = what earlier jobs of this kind and size took on this PC: seconds for one picture, no words, no names."""
    def __init__(self, parts, bar, file, key, state, tool, seconds, now=time.time, tail=None):
        self.parts, self.bar, self.file, self.key, self.state, self.now = parts, bar and re.compile(bar + r"[^\r\n]*?(\d+)/(\d+) \["), file, key, state, now
        self.base = {"tool": tool, "chunks": len(parts), "seconds_of_video": seconds}
        self.k, self.began, self.t, self.first, self.second, self.ahead, self.f, self.at, self.pos, self.log, self.tail = 0, now(), now(), None, None, 0.0, 0.0, None, 0, None, tail
        self.known = {k: v for k, v in (self._all().get(key) or {}).items() if k in ("bar", "end", "whole") and isinstance(v, (int, float))}

    def _all(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def say(self, what):
        """Something without a measure: getting ready, adding the sound."""
        self.state["progress"] = dict(self.base, chunk=min(self.k + 1, len(self.parts)), says=what, done=None, left=None)

    def part(self, k, log):
        self.k, self.t, self.first, self.second, self.ahead, self.f, self.at, self.log = k, self.now(), None, None, 0.0, 0.0, None, log
        self.pos = os.path.getsize(log) if os.path.isfile(log) else 0
        self.look()

    def look(self):
        """Called twice a second while the engine works."""
        now = self.now()
        if self.bar and self.f < 1:
            try:
                with open(self.log, "rb") as f:
                    f.seek(self.pos)
                    rows = self.bar.findall(f.read().decode("utf-8", "replace"))
            except OSError:
                rows = []
            a, b = map(int, rows[-1]) if rows else (0, 1)
            if b and a and a / b > self.f:
                self.f, self.at = a / b, now
                if self.first is None:
                    self.first = (self.f, now)           # the first step has the loading in it, so measuring begins after it
                elif self.f >= 1:                        # all steps are done and the counter is right again
                    self.known["bar"], self.ahead = (now - self.first[1]) / (1 - self.first[0]) / self.parts[self.k], 0.0
                elif self.second is None:                # the counter may run one step ahead of the card: then the second step seems to take no time at all, so it is never used as a measure
                    self.second = (self.f, now)
                elif now > self.second[1]:
                    all_ = (now - self.second[1]) / (self.f - self.second[0])
                    self.known["bar"], self.ahead = all_ / self.parts[self.k], max(0.0, self.second[0] - self.first[0] - (self.second[1] - self.first[1]) / all_)
        left, least = self.left(now)
        what = "part %d of %d, " % (self.k + 1, len(self.parts)) if len(self.parts) > 1 else ""
        text = "getting the video maker ready" if left is None and not self.f and not self.k else what + (words(left, least) if left and left >= 1 else "finishing the video" if self.f >= 1 else "working")
        gone = now - self.began
        self.state["progress"] = dict(self.base, chunk=self.k + 1, says=text, done=round(min(0.97, gone / (gone + left)), 3) if left is not None and gone > 0 else None, left=round(left) if left is not None else None)

    def left(self, now):
        """(seconds, is a piece of it unknown)"""
        m = self.known if "end" in self.known or not self.tail or "bar" not in self.known else dict(self.known, end=self.known["bar"] * self.tail)
        w, later = self.parts[self.k], sum(self.parts[self.k + 1:])
        if not self.bar:
            if "whole" not in m:
                return None, True
            return max(0.0, m["whole"] * w - (now - self.t)) + m["whole"] * later, False
        if "bar" not in m or not self.f:                 # before the first step it is still loading, and nobody knows how long that takes
            return (None, True) if not self.k or "bar" not in m else ((m["bar"] + m.get("end", 0)) * (w + later), "end" not in m)
        since, end = now - self.at, m.get("end", 0)
        here = max(0.0, (1 - self.f + self.ahead) * m["bar"] * w - since) + end * w if self.f < 1 else max(0.0, end * w - since)
        return here + (m["bar"] + end) * later, "end" not in m

    def ended(self):
        """This part is finished: now it is known how long the end of it takes."""
        now, w = self.now(), self.parts[self.k]
        if self.bar and self.f >= 1:
            self.known["end"] = (now - self.at) / w
        if self.k or len(self.parts) == 1 or "whole" not in self.known:
            self.known["whole"] = (now - self.t) / w

    def keep(self):
        try:
            d = self._all()
            d[self.key] = {k: round(v, 5) for k, v in self.known.items()}
            with open(self.file + ".new", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(self.file + ".new", self.file)
        except OSError:
            pass
