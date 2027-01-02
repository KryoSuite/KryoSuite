# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Every added message exactly once. What a person types while an answer runs belongs to KryoSuite from the moment it has it: this file keeps the list, the page only shows it.
Places = the one place each chat has for an answer (who holds it, and a number for each time it is taken). Words = the list, kept in added-words.json.
A word is: ready (goes into the running answer or out as the next message), held (a file job keeps it for later), taken (stands in the chat, which isn't saved yet), draft (goes into the box, never out by itself).
Locks, always in this order: the chat's own lock, the lock of the places, the lock of the words. Nobody saves a chat while holding the lock of the words."""
import os, threading, time, uuid

DAY, KEEP = 86400, 200
K = None          # home_server


class Places(dict):
    """state["live"]: chat id -> None (taken, not begun yet) or the chat that is being answered. Only take() makes a place, only free() ends it."""
    def __init__(self):
        dict.__init__(self); self.n, self.num = 0, {}

    def take(self, cid):          # the caller holds the lock of the places
        self.n += 1; self.num[cid] = self.n
        dict.__setitem__(self, cid, None)
        return self.n

    def __setitem__(self, cid, chat):
        if cid not in self.num:
            raise RuntimeError("an answer began without taking its chat first")
        dict.__setitem__(self, cid, chat)

    def free(self, cid, who):
        """who = the number from take(), or the chat that was answered. Somebody else's place stays."""
        if cid not in self.num or not (who is not None and dict.get(self, cid) is who or type(who) is int and self.num[cid] == who):
            return False
        del self.num[cid]; dict.pop(self, cid, None)
        return True

    def pop(self, *a):
        raise RuntimeError("a chat is freed with release() only")
    __delitem__ = popitem = clear = pop


def ids_of(m):
    """All names of one message: it can carry several added words."""
    return [x for x in [m.get("uid")] + list(m.get("uids") or []) if x]


def in_chat(chat):
    return {x for m in (chat or {}).get("messages") or [] for x in ids_of(m)}


class Words:
    def __init__(self, path, read, write, log=lambda s: None, tell=lambda cid: None):
        self.path, self.write, self.log, self.tell = path, write, log, tell
        self.mx, self.dirty, self.lent = threading.RLock(), False, set()
        d = read(path) or {}
        self.kill, self.all = int(d.get("kill") or 0), {}
        for cid, c in (d.get("chats") or {}).items():
            if isinstance(c, dict):
                ws = [dict(w, before=True) for w in c.get("words") or [] if isinstance(w, dict) and w.get("id") and isinstance(w.get("text"), str)]
                for w in ws:
                    if w.get("state") == "taken":
                        w["state"] = "draft" if w.pop("kill", self.kill) != self.kill else "ready"          # is it in the chat? next_up and take_in look before anything goes out
                self.all[cid] = {"words": ws, "used": list(c.get("used") or [])[-KEEP:], "t": c.get("t") or time.time()}

    # ---- on the drive
    def _save(self):
        old = time.time() - 7 * DAY
        for cid in [c for c, x in self.all.items() if not x["words"] and x["t"] < old]:
            del self.all[cid]
        self.write(self.path, {"kill": self.kill, "chats": {c: {"words": [{k: v for k, v in w.items() if k != "before"} for w in x["words"]], "used": x["used"], "t": x["t"]} for c, x in self.all.items()}})
        self.dirty = False

    def _try(self):
        try:
            self._save(); return True
        except OSError as e:
            if not self.dirty:
                self.log("added words not written yet (%s)" % type(e).__name__)
            self.dirty = True          # what counts now is the memory; again() writes it as soon as it works
            return False

    def again(self):
        with self.mx:
            return not self.dirty or self._try()

    def _of(self, cid):
        x = self.all.setdefault(cid, {"words": [], "used": [], "t": time.time()}); x["t"] = time.time()
        return x

    def _said(self, cid):
        try:
            self.tell(cid)
        except Exception:
            pass

    # ---- in
    def add(self, cid, text, id=None, person=True, kill=None, there=()):
        """-> "ready", "draft", "had" (it is here already) or "" = not written down, so the page keeps it. there = the names that stand in the chat."""
        old, id = not id, str(id or uuid.uuid4().hex)[:40]
        with self.mx:
            x = self._of(cid)
            if id in x["used"] or id in there or any(w["id"] == id for w in x["words"]):
                return "had"
            w = {"id": id, "text": text, "time": time.time(), "person": bool(person), "state": "draft" if kill is not None and int(kill) != self.kill else "ready"}
            if old:
                w["old"] = True
            x["words"].append(w)
            try:
                self._save()
            except OSError as e:
                x["words"].remove(w); self.log("an added word could not be written (%s)" % type(e).__name__)
                return ""
        self._said(cid)
        return w["state"]

    # ---- looking
    def ready(self, cid):
        with self.mx:
            return [dict(w) for w in self.all.get(cid, {"words": []})["words"] if w["state"] == "ready"]

    def get(self, cid, default=None):
        """Only the texts that wait for this answer. Asked in many places: is there something?"""
        return [w["text"] for w in self.ready(cid)] or default

    def view(self, cid):
        """For the page: what waits and what is a draft."""
        with self.mx:
            return [{k: w.get(k) for k in ("id", "text", "state", "note")} for w in self.all.get(cid, {"words": []})["words"] if w["state"] != "taken"]

    def chats(self, state="ready"):
        with self.mx:
            return [c for c, x in self.all.items() if any(w["state"] == state for w in x["words"])]

    def all_words(self):
        """Every word of every kind, for the one who asks which files are still needed."""
        with self.mx:
            return {c: [w["text"] for w in x["words"]] for c, x in self.all.items() if x["words"]}

    def used(self, cid, ids):
        """Those of ids that are not waiting any more: sent or thrown away already."""
        with self.mx:
            here = {w["id"] for w in self.all.get(cid, {"words": []})["words"]}
            return [i for i in ids if i not in here]

    def lend(self, cid, ids):
        """A window sends these drafts now: only the first one gets them. False = sent or thrown away already, or another window is just sending them."""
        with self.mx:
            if self.used(cid, ids) or any((cid, i) in self.lent for i in ids):
                return False
            self.lent.update((cid, i) for i in ids)
            return True

    def unlend(self, cid, ids):
        with self.mx:
            self.lent.difference_update((cid, i) for i in ids)

    def knows(self, cid, id):
        with self.mx:
            x = self.all.get(cid) or {"words": [], "used": []}
            return id in x["used"] or any(w["id"] == id for w in x["words"])

    # ---- on and off
    def begin(self, cid, ids):
        """They go into the chat right now. False = one of them isn't ready any more (Kill everything, Stop of an old page): then none does."""
        with self.mx:
            ws = [w for w in self.all.get(cid, {"words": []})["words"] if w["id"] in ids]
            if len(ws) != len(set(ids)) or any(w["state"] != "ready" for w in ws):
                return False
            for w in ws:
                w["state"], w["kill"] = "taken", self.kill          # when Kill everything comes while it is on its way in, it must not go out by itself later
            return True

    def back(self, cid, ids, limit=2, count=True):
        """It broke before they stood in the chat: once more, then a draft. Called while the chat is still held. count = False: nobody tried, it was only in the way."""
        with self.mx:
            for w in self.all.get(cid, {"words": []})["words"]:
                if w["id"] in ids and w["state"] in ("taken", "ready"):
                    w["tries"] = w.get("tries", 0) + bool(count)
                    w["state"] = "draft" if w["tries"] >= limit or self._killed(w) else "ready"
                    if w["tries"] >= limit:
                        w["note"] = "This couldn't be sent, so it is back in your box."
            self._try()
        self._said(cid)

    def loose(self, cid):
        """The answer that had begun with them has lost its place and can't save any more: they wait again."""
        with self.mx:
            for w in self.all.get(cid, {"words": []})["words"]:
                if w["state"] == "taken":
                    w["state"] = "draft" if self._killed(w) else "ready"
            self._try()
        self._said(cid)

    def _killed(self, w):
        return w.pop("kill", self.kill) != self.kill

    def off(self, cid, ids):
        """They stand in the saved chat, were sent as a draft, or the person threw them away."""
        ids = set(ids)
        with self.mx:
            x = self.all.get(cid)
            if not x or not ids:
                return
            gone = [w["id"] for w in x["words"] if w["id"] in ids]
            if not gone:
                return
            x["words"] = [w for w in x["words"] if w["id"] not in ids]; self.unlend(cid, ids)
            x["used"] = (x["used"] + gone)[-KEEP:]
            self._try()
        self._said(cid)

    def settle(self, chat):
        """This chat is on the drive now: what stands in it is off the list, whatever it was."""
        with self.mx:
            ws = self.all.get(chat["id"], {"words": []})["words"]
            if not ws:
                return
            here = in_chat(chat); ids = [w["id"] for w in ws if w["id"] in here]
        self.off(chat["id"], ids)

    def draft(self, cid, ids, note=""):
        with self.mx:
            n = 0
            for w in self.all.get(cid, {"words": []})["words"]:
                if w["id"] in ids and w["state"] in ("ready", "held"):
                    w["state"], n = "draft", n + 1
                    if note:
                        w["note"] = note
            n and self._try()
        n and self._said(cid)

    def kill_all(self):
        """Kill everything: nothing that waits goes out by itself. What is on its way to us carries the old number and becomes a draft too."""
        with self.mx:
            self.kill += 1
            cs = [c for c, x in self.all.items() if any(w["state"] in ("ready", "held") for w in x["words"])]
            for c in cs:
                for w in self.all[c]["words"]:
                    if w["state"] in ("ready", "held"):
                        w["state"] = "draft"
            self._try()
        for c in cs:
            self._said(c)

    def drop_old(self, cid):
        """An old page sends its words again itself after Stop."""
        self.off(cid, [w["id"] for w in self.ready(cid) if w.get("old")])

    # ---- a file job keeps words for later
    def hold(self, cid, ids, job):
        with self.mx:
            for w in self.all.get(cid, {"words": []})["words"]:
                if w["id"] in ids and w["state"] == "ready":
                    w["state"], w["job"] = "held", job
            self._try()

    def let_go(self, cid, job=None):
        with self.mx:
            n = 0
            for w in self.all.get(cid, {"words": []})["words"]:
                if w["state"] == "held" and (job is None or w.get("job") == job):
                    w["state"], n = "ready", n + 1; w.pop("job", None)
            n and self._try()

    # ---- the chat goes away or comes back
    def leave(self, cid):
        """-> the words of a chat that is being deleted. They go with that copy."""
        with self.mx:
            x = self.all.pop(cid, None)
            if not x:
                return []
            self._try()
            return [w for w in x["words"] if w["state"] != "taken"]

    def come(self, cid, ws):
        with self.mx:
            x = self._of(cid); here = {w["id"] for w in x["words"]}
            x["words"] += [dict(w, state="draft") for w in ws if isinstance(w, dict) and w.get("id") and w["id"] not in here]
            self._try()


class Later:
    """Chats whose answer goes on by itself in a moment (a reload, a re-fit, a restart). The next message waits for that. Each pass has a mark of its own; in memory only."""
    def __init__(self):
        self.mx, self.marks = threading.Lock(), {}

    def put(self, ids):
        me = object()
        with self.mx:
            for c in ids:
                self.marks.setdefault(c, set()).add(me)
        return me

    def gone(self, cid, me=None):          # None = all: Stop and Kill everything
        with self.mx:
            s = self.marks.get(cid)
            if s is None:
                return
            s.clear() if me is None else s.discard(me)
            if not s:
                del self.marks[cid]

    def __contains__(self, cid):
        with self.mx:
            return cid in self.marks

    def chats(self):
        with self.mx:
            return list(self.marks)
