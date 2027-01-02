# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# kit.py - a kit = model, engine, harness and settings that were put together and tried together. One written record, one way back.
# Before anything is changed, how it was is on the disk. When a step fails, or the PC goes off in the middle, exactly that comes back. Downloaded files stay where they are: the next try needs no new download.
import copy, json, threading, time, uuid
import conf

KEEP = 30           # records that are kept; the ones in use and under way always
KEYS = ("engine", "model", "harness")


OWN = {"label": "KryoSuite", "min_ctx": 0, "tools": True, "closed": True, "kryo_memory": True, "job": False}          # our own way of working: always there, and tried by the model's first job


class Stop(Exception):
    pass


class Give(Exception):
    """It failed, and the next model wouldn't change that: no further kit is tried."""


def ways(have, asked="", proven=None, ctx=0):
    """Which way of working (harness) a kit gets, by what each can do, never by its name. have = {id: {"label", "tools", "closed", "min_ctx", "kryo_memory", "auto": False = only when a person picks it, "blocked": are folders blocked now}}.
    proven = {id: "good"/"bad"} from the jobs done on this PC. Reliability first: what did its job here, then what keeps a long chat by itself, then what needs less room.
    -> {"fits": best first, "out": those that don't, each with its reason, "say": one plain sentence}"""
    proven, fits, out = proven or {}, [], []
    for i, x in have.items():
        why = room(x, ctx)
        if not why and not x.get("closed") and x.get("blocked", True):
            why = "it can't promise to stay out of blocked folders"
        if not why and not asked:
            why = "you can pick it yourself, KryoSuite doesn't do that for you" if x.get("auto") is False else "it can't use KryoSuite's tools" if not x.get("tools") else "it failed its short job on this PC" if proven.get(i) == "bad" else ""
        if not asked or i == asked:
            (out if why else fits).append({"id": i, "label": x.get("label") or i, "why": why})
    fits.sort(key=lambda f: (proven.get(f["id"]) != "good", not have[f["id"]].get("kryo_memory"), have[f["id"]].get("min_ctx") or 0))
    if asked:
        say = "You picked it." if fits else "%s doesn't fit here: %s." % (out[0]["label"], out[0]["why"]) if out else "That way of working isn't on this PC."
    elif not fits:
        say = "No way of working fits here."
    elif len(fits) == 1:
        say = "It is the only one on this PC that fits."
    else:
        say = "It did its job on this PC." if proven.get(fits[0]["id"]) == "good" else "It keeps long chats going by itself." if have[fits[0]["id"]].get("kryo_memory") else "It needs the least room."
    return {"fits": fits, "out": out, "say": say}


def room(x, ctx):
    need = x.get("min_ctx") or 0
    return "it needs a chat memory of {:,} tokens, the model has {:,} here".format(need, ctx) if ctx and need > ctx else ""


class Kits:
    """now() -> how it is: {"engine", "model", "harness", "ini" (the text of models.ini), "on" (what is switched on)}. put(was) -> brings that back, as often as it is called; what isn't in was stays as it is."""
    def __init__(self, file, now, put, log=lambda s: None):
        self.file, self.now, self.put, self.log, self.mx = file, now, put, log, threading.RLock()

    def read(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("kits"), list):
                return d
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            raise RuntimeError("The list of kits can't be read, so nothing is changed.") from None
        return {"use": None, "kits": []}

    def _write(self, d):
        old = [k for k in d["kits"] if k["id"] != d["use"] and k["state"] != "trying"]
        drop = {k["id"] for k in old[:max(0, len(old) - KEEP)]}
        d["kits"] = [k for k in d["kits"] if k["id"] not in drop]
        conf.write(self.file, json.dumps(d, indent=1))

    def _set(self, i, use=False, **x):
        d = self.read()
        k = next(k for k in d["kits"] if k["id"] == i)
        k.update(x)
        if use is not False:
            d["use"] = use
        self._write(d)
        return k

    def note(self, kit, good, why="", facts=None):
        """What the first start put together and tried itself: one finished record, so that Add features knows what works here and what didn't. There is no way back in it: before it there was nothing."""
        with self.mx:
            d = self.read()
            i = "%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:6])
            d["kits"].append({"id": i, "kit": {x: kit.get(x) for x in KEYS}, "date": time.strftime("%Y-%m-%d %H:%M"), "state": "good" if good else "bad", "step": None if good else "first job", "facts": facts or {}, "why": why, "before": None})
            d["use"] = i if good else d["use"]
            self._write(d)
            return d["kits"][-1]

    def tried(self, kit):
        """The last record of the same model, engine and harness, or None."""
        return next((k for k in reversed(self.read()["kits"]) if all(k["kit"].get(x) == kit.get(x) for x in KEYS) and k["state"] in ("good", "bad")), None)

    def recover(self):
        """At the start: a kit that was cut off goes back. -> its record or None"""
        with self.mx:
            k = next((k for k in self.read()["kits"] if k["state"] == "trying"), None)
            return self._back(k, "It was cut off, so everything is as it was before.") if k else None

    def _back(self, k, why):
        self.put(copy.deepcopy(k["before"]))                # first back, then noted: cut off here, it is simply done again
        self.log("kit %s: back as before, at step %s" % (k["id"], k.get("step")))
        return self._set(k["id"], state="bad", why=why, before=None)

    def do(self, kit, steps, stop=lambda: False):
        """steps = [(name, function)]: each returns facts to note ({} = none) or raises with a plain sentence. -> the record; "good" = it is in use now."""
        with self.mx:
            self.recover()
            d = self.read()
            i = "%s-%s" % (time.strftime("%Y%m%d-%H%M%S"), uuid.uuid4().hex[:6])
            d["kits"].append({"id": i, "kit": {x: kit.get(x) for x in KEYS}, "date": time.strftime("%Y-%m-%d %H:%M"), "state": "trying", "step": None, "facts": {}, "why": "", "before": self.now()})
            self._write(d)
            facts = {}
            try:
                for name, f in steps:
                    if stop():
                        raise Stop("Stopped. Everything is as it was before.")
                    self._set(i, step=name)
                    facts.update(f() or {})
                    self._set(i, facts=facts)
                if stop():
                    raise Stop("Stopped. Everything is as it was before.")
            except Exception as e:          # whatever it was: back first
                k = next(k for k in self.read()["kits"] if k["id"] == i)
                r = self._back(k, str(e) or "It didn't work.")
                if isinstance(e, Give):
                    return self._set(i, final=True)
                if not isinstance(e, Stop):
                    return r
                return self._set(i, state="stopped")
            d = self.read()
            k = next(k for k in d["kits"] if k["id"] == i)
            return self._set(i, use=i, state="good", why="", step=None, instead=d["use"], before={x: k["before"].get(x) for x in KEYS})

    def first_good(self, kits, steps, stop=lambda: False, tell=lambda s: None, again=False, most=3):
        """kits = best first. steps(kit) -> its steps. The first one that works stays. One that failed here before is passed over (again = the person wants it all the same).
        At most so many are tried: each may be a long download. -> (its record or None, the records of those that didn't work)"""
        failed, n = [], 0
        for kit in kits:
            old = None if again else self.tried(kit)
            if old and old["state"] == "bad" and not old["why"].startswith("It was cut off"):
                failed.append(old)
                continue
            if n == most or stop():
                break
            n += 1
            if failed:
                tell("That one didn't work here. Trying the next best")
            r = self.do(kit, steps(kit), stop)
            if r["state"] == "good":
                return r, failed
            if r["state"] == "stopped":
                break
            failed.append(r)
            if r.get("final"):
                break
        return None, failed

    def undo(self):
        """The way back by a click: how it was before the kit in use. -> True when there was one"""
        with self.mx:
            d = self.read()
            k = next((k for k in d["kits"] if k["id"] == d["use"]), None)
            if not k or not k.get("before"):
                return False
            self.put({x: k["before"].get(x) for x in KEYS})           # only which ones are used: models that were added since then stay
            self._set(k["id"], use=k.get("instead"), state="left", before=None)
            return True
