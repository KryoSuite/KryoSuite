# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# wizard.py - the friendly setup page, only on this PC (127.0.0.1). Steps: pc, models, tools, look. Can be closed at any time and goes on later.
# Everything that writes, downloads or starts an engine happens only through a button the person pressed. The small guide model can only point at a button.
import copy, ctypes, hashlib, importlib.util, json, os, re, secrets, shutil, subprocess, sys, tempfile, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import conf, find, first_report, firstjob, get, gguf, kit, own_window, pc, rules, trial, winners
import os as _o, sys as _s; _s.path += [x for x in (_o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), *p) for p in (("app", "home"), ("home",))) if _o.path.isfile(_o.path.join(x, "sizes.py")) and x not in _s.path]      # LAST: the setup's own files win
import sizes  # one way of counting GB

GONE = 180              # seconds without a page until the wizard ends itself (a page in the background only speaks up once a minute). Only when nobody can see whether its window is still there
FREE = ("scan_again", "choose_folder", "explain", "skip", "back", "next")       # what the guide may do by itself; for the rest it only points at the button
TOOL_TEXT = {"claude": ("Claude Code", "Works on your projects. It needs its own account and sends your project to the internet."), "opencode": ("OpenCode", "A coding helper that can use your own models."), "ffmpeg": ("FFmpeg", "A helper for sound and video. You can ignore this.")}
TOOL_FILE = {"claude": ("claude.exe", "claude.cmd"), "opencode": ("opencode.exe", "opencode.cmd"), "ffmpeg": ("ffmpeg.exe",)}


def gb(b):
    return sizes.said(b) if b >= sizes.MB else "less than 1 MB"


def took(s):
    if s < 59.5:
        return "less than a second" if s < 1 else "1 second" if s < 1.5 else "%d seconds" % round(s)
    if s < 75 * 60:
        return "1 minute" if s < 90 else "%d minutes" % round(s / 60)
    h = round(s / 1800) / 2
    return "an hour and a half" if h == 1.5 else "%d hours" % h if h == int(h) else "%d and a half hours" % h


def togo(s):
    return "almost done" if s < 1 else "about %s to go" % took(s)


def span(a, b):
    """About 1 to 5 minutes"""
    x, y = took(a), took(b)
    if "minute" in y and x.endswith("seconds") and a >= 45:
        x = "%d minutes" % max(1, round(a / 60))
    return "less than a second" if y == took(0) else y if x == y or a < 1 else "%s to %s" % (x.split()[0] if x.split()[1:] == y.split()[1:] else x, y)


CODE = r" \((I?Q\d\w*|B?F(?:16|32))(?:, table \w+)?\)$"


def short(name):
    """A model's name as a person reads it: without the kind of file."""
    return re.sub(CODE, "", name).replace(", the maker's own", ", original")


def titles(rows):
    """[(name, bytes)] -> names to show. Of two builds of one model the smaller one says so; with more of them the kind of file has to tell them apart."""
    out = []
    for n, b in rows:
        same = [y for x, y in rows if short(x) == short(n)]
        kind = re.search(CODE, n)
        out.append(short(n) + ("" if len(same) == 1 or len(set(same)) == 2 == len(same) and b == max(same) else ", smaller and faster" if len(set(same)) == 2 == len(same) else kind[0] if kind else ""))
    return out


def inside(p, folder):
    """Is p this folder or something in it? "D:\\KryoSuite models" is not in "D:\\KryoSuite"."""
    a, b = (os.path.normcase(os.path.abspath(x)).rstrip(os.sep) + os.sep for x in (p, folder))
    return a.startswith(b)


def awake(on):
    """Windows doesn't go to sleep by itself while this thread works. No setting is changed; it ends with the thread."""
    return ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)


class Wizard:
    def __init__(self, sim=None, roots=None, offers=None, env=None, guide=None, first_port=8300, disk=None):
        self.sim, self.roots, self.env, self.first_port = sim, roots, env or os.environ, first_port
        self.lock = threading.RLock()
        self.cfg = conf.load()
        self.report = first_report.Report(self.cfg["data"])
        self.pc, self.disks, self.found = None, {}, None
        self.fixed_disk = disk
        self.models, self.engines, self.engine, self.tools = {}, [], None, {}
        self.more, self.web_why = None, None
        self.names = None                     # model file -> its name in the list of Add features
        self.job = None
        self.ended = {}                       # what the last job of a kind said
        self.seen = time.time()
        self.port = None                      # the port of the app, while the setup stands in for it
        self.page = 0                         # when the page last spoke up
        self.start_anew = False                  # start anew when this one has ended
        self.left = False                     # the page inside KryoSuite's window was put away
        self.stop_job = threading.Event()
        self.speed = None                     # bytes a second of the last download, measured
        self.step = next((s for s in conf.STEPS if s not in self.cfg["setup"]["steps"]), "models")
        self.home = bool(self.cfg["setup"]["done"])          # opened again after it was finished: first the question what to change
        self.easy = bool(self.cfg["setup"].get("easy")) and not self.home          # "Set it up for me" was pressed: nothing more is asked than the look
        try:
            with open(offers or os.path.join(HERE, "offers.json"), encoding="utf-8") as f:
                self.offers = json.load(f)["offers"]
        except (OSError, ValueError, KeyError):
            self.offers = []
        self.guide, self.guide_on, self.say, self.point, self.ask_folder, self.silent, self.tried, self.builds = guide, False, None, None, 0, 0, {}, {}
        self.had = self.uses()
        self.last_ini = self.had[1]
        self.start_scan()
        threading.Thread(target=self.start_guide, daemon=True).start()

    def made_in(self):
        """For the first page: the folder for what the person makes, in plain sight, with Change."""
        if self.cfg["setup"]["done"]:
            return None
        try:
            import creations
            p = self.cfg.get("creations") or creations.default(conf.ROOT); return {"path": p, "cloud": creations.cloud(p)}
        except Exception:
            return None

    def uses(self):
        """What KryoSuite's engine works with; changed = it has to start again."""
        return self.cfg["engine_exe"], conf.ini(self.cfg["models_ini"])

    # ---------------- the small guide
    def start_guide(self):
        try:
            if self.guide is None:
                import guide
                d = os.path.join(conf.ROOT, "guide", "model")
                files = [f for f in os.listdir(d) if f.lower().endswith(".gguf")]
                self.guide = guide.Guide(os.path.join(d, files[0]), os.path.join(conf.ROOT, "guide", "engine"))
            t = time.time()
            self.guide_on = bool(self.guide.start())
            over = not self.guide_on and self.cfg["setup"]["done"]
            self.report.add("The small guide starts", None if over else self.guide_on, round(time.time() - t, 1), "" if self.guide_on else "not needed any more" if over else "The plain buttons do the same.")
        except Exception:
            self.guide_on = False
            self.report.add("The small guide starts", False, None, "The plain buttons do the same.")

    def actions(self):
        a = ["explain", "scan_again"]
        i = conf.STEPS.index(self.step)
        if self.job:
            return ["explain"]
        if self.step == "models":
            a += ["choose_folder", "skip"]
            if self.engines and not (self.engine and self.engine["ok"]):
                a.append("test_engine")
            if self.engine and self.engine["ok"] and any(m["plan"]["fit"] != "no" and m["state"] != "ok" for m in self.models.values()):
                a.append("test_model")
            if self.pick_offers():
                a.append("download")
        if self.step == "tools":
            a.append("skip")
        return a + (["back"] if i else []) + (["next"] if self.step != "look" else [])

    def facts(self):
        f = {}
        if self.pc:
            w = pc.words(self.pc)
            f = {"graphics card": w["card"], "memory": w["ram"], "free room": w["room"]}
        if self.step == "models":
            ok = [m["name"] for m in self.models.values() if m["state"] == "ok"]
            f.update({"engine": "works" if self.engine and self.engine["ok"] else "found, not tried yet" if self.engines else "not found", "models found": len(self.models) or "none", "models ready": ", ".join(ok) or "none"})
            o = self.pick_offers()
            if o and not any(m["plan"]["good"] or m["state"] == "ok" for m in self.models.values()):
                f["offered download"] = "%s, %s" % (o[0]["name"], gb(sum(x["bytes"] for x in o[0]["files"])))
        if self.step == "tools":
            f["found"] = ", ".join(TOOL_TEXT[t][0] for t in self.tools) or "none, nothing is missing for chatting"
        return f

    def talk(self, said):
        """What the person typed. The guide chooses, this checks and does, or only points."""
        acts, r = self.actions(), None
        if self.guide_on:
            try:
                r = self.guide.next({"step": self.step, "facts": self.facts(), "actions": acts}, said[:400])
            except Exception:
                r = None
            self.silent = 0 if r else self.silent + 1
            if self.silent >= 2:                 # it doesn't answer any more: only the plain buttons from here on
                self.guide_on = False
                self.report.add("The small guide answers", False, None, "It stopped answering. The plain buttons do the same.")
        if not isinstance(r, dict) or r.get("action") not in acts or not isinstance(r.get("say"), str):
            self.say, self.point = "I didn't get that. The buttons below do everything.", None
            return
        a, self.say, self.point = r["action"], r["say"][:300], None
        if a not in FREE:
            self.point = a             # the guide may think it does it itself; the person has to press, so the words come from here
            self.say = {"download": "That's the marked button. Nothing is downloaded until you press it.", "test_engine": "That's the marked button. Press it, and the engine gets a short try.", "test_model": "That's the marked button. Press it, and the model gets a short try."}.get(a, "That's the marked button.")
        elif a == "choose_folder":
            self.ask_folder += 1
        elif a != "explain":
            self.act(a)

    # ---------------- looking
    def start_job(self, kind, text, work):
        with self.lock:
            if self.job:
                return False
            self.stop_job.clear()
            self.job = {"kind": kind, "text": text, "done": None, "total": None, "since": time.time(), "left": None}
            self.ended.pop(kind, None)
        threading.Thread(target=self._work, args=(kind, work), daemon=True).start()
        return True

    def _work(self, kind, work):
        awake(True)
        try:
            end = work()
        except get.Stop:
            end = {"ok": None, "text": "Stopped. What has arrived is kept."}
        except get.Fail as e:
            end = {"ok": False, "text": str(e)}
            self.report.add("Stopped while: %s" % kind, False, None, str(e))
        except conf.Busy as e:
            end = {"ok": False, "text": str(e)}
            self.report.add("A file is held by another program", False, None, str(e))
        except Exception as e:
            full = getattr(e, "winerror", 0) in (39, 112) or getattr(e, "errno", 0) == 28
            end = {"ok": False, "text": "The drive is full. Make some room and try again." if full else "Something went wrong here. You can go on without it; the report has the details."}
            self.report.add("Unexpected problem while: %s" % kind, False, None, "%s: %s" % (type(e).__name__, e), traceback.format_exc())
        awake(False)
        with self.lock:
            self.job = None
            self.seen = time.time()
            if end:
                self.ended[kind] = end

    def tell(self, text=None, done=None, total=None):
        j = self.job
        if j:
            j.update({k: v for k, v in (("text", text), ("done", done), ("total", total)) if v is not None})

    def start_scan(self):
        return self.start_job("scan", "Looking at this PC", self._scan)

    def _scan(self, also=None):
        """also = a folder the person points to right now; it isn't remembered yet"""
        t = time.time()
        try:
            get.recover(os.path.join(conf.ROOT, "llama"))          # only if a change of the engine was cut off
        except OSError:
            pass
        p = pc.look(self.sim)
        exe = self.cfg["engine_exe"]
        if exe and not (self.engine and self.engine.get("devices") is not None) and os.path.isfile(exe):      # chosen earlier: the plans depend on the cards it sees
            e = trial.about(exe, self.tell, self.stop_job.is_set)
            if e["ok"]:
                self.engine = {**e, "path": exe}
                self.builds[exe] = e["build"]
        rules.use_engine(p, self.engine)
        self.pc = p = pc.without_ours(p, rules.engine_cards)
        base = self.fixed_disk
        if base is None:
            d = os.path.join(conf.ROOT, "guide", "model")
            big = [os.path.join(d, f) for f in os.listdir(d)] if os.path.isdir(d) else []
            if big:
                self.tell("Measuring the disk")
                base = pc.disk_speed(max(big, key=os.path.getsize))
        self.disks[os.path.splitdrive(conf.ROOT)[0].upper()] = base
        self.report.pc(self.pc, base, conf.ROOT)
        self.tell("Looking for models")
        ready = {os.path.normcase(x.get("model", "")): (k, x) for k, x in conf.ini(self.cfg["models_ini"]).items()}          # first: without it nobody knows what is ready
        f = find.look([also] * bool(also) + self.cfg["model_dirs"], self.roots, conf.ROOT, tell=self.tell, env=self.env)
        self.found, self.engines = f, f["engines"]
        rows = {}
        for m in f["models"]:
            r = find.reader_for(m, f["readers"])
            s = rules.shape(m)
            i = hashlib.sha1(os.path.normcase(m["path"]).encode()).hexdigest()[:10]
            had = ready.get(os.path.normcase(m["path"]))
            had = had if had and rules.suits(had[1], self.pc) else None           # set up for another engine's cards: it has to be tried again
            rows[i] = {"id": i, "name": m["name"], "m": m, "shape": s, "reader": r, "plan": self.plan(m, s, r), "state": "ok" if had else "new", "note": "Ready to use." if had else None, "speed": (self.cfg["setup"].get("speeds") or {}).get(self.same_here(m)) if had else None}
        self.models = rows
        self.tools = find.tools(self.env)
        if self.cfg["engine_exe"] and not (self.engine and self.engine["path"] == self.cfg["engine_exe"]):
            if os.path.isfile(self.cfg["engine_exe"]):
                self.engine = {"path": self.cfg["engine_exe"], "ok": True, "cards": None, "build": None, "switches": set(), "why": None}
            else:
                self.cfg["engine_exe"] = None
        self.report.add("Looking for models and engines", True, round(time.time() - t, 1), "%d models, %d damaged files, %d engines%s" % (len(rows), len(f["broken"]), len(self.engines), "" if f["all"] else ", stopped after the time limit"))

    def fit_engine(self):
        """Another engine can use other cards: all plans are worked out again, and old marks no longer count."""
        if not rules.use_engine(self.pc, self.engine):
            return
        ready = {os.path.normcase(x.get("model", "")): x for x in conf.ini(self.cfg["models_ini"]).values()}
        for m in self.models.values():
            m["plan"] = self.plan(m["m"], m["shape"], m["reader"])
            if m["state"] == "bad" or m["state"] == "ok" and not rules.suits(ready.get(os.path.normcase(m["m"]["path"]), {}), self.pc):
                m.update(state="new", note="It was set up for another engine. Try it once more." if m["state"] == "ok" else None)

    def disk_of(self, path, measure=False):
        d = os.path.splitdrive(path)[0].upper()
        if measure and self.disks.get(d) is None:
            self.disks[d] = self.fixed_disk or pc.disk_speed(path)
        return self.disks.get(d)

    def plan(self, m, s, r, measure=False):
        h = self.helper_of(m)
        return rules.plan(rules.roomy(self.pc), s, r["bytes"] if r else 0, self.disk_of(m["files"][-1], measure), m["path"], r and r["path"], h and os.path.getsize(h) or 0, h)

    def same_here(self, m):
        """What a measured speed belongs to: the file, its size and the cards of this PC."""
        return "%s|%d|%s" % (os.path.basename(m["path"]).lower(), m["bytes"], "+".join(sorted("%s %d" % (c.get("name", "card"), c["mb"]) for c in rules.engine_cards(self.pc))) or "processor")

    def helper_of(self, m):
        """The speed helper that came with this model from our list: same folder, the names that belong together. A file somebody else put there isn't used."""
        d, n = os.path.split(m["path"])
        o = next((o for o in self.offers if o["kind"] == "model" and o["files"][0]["file"].lower() == n.lower()), None)
        f = o and next((f for f in o["files"][1:] if f["file"].lower().startswith("dflash")), None)
        p = f and os.path.join(d, f["file"])
        return p if p and os.path.isfile(p) and os.path.getsize(p) == f["bytes"] else None

    def rows(self):
        """Every model on our list, planned for this PC with room for the person's other programs."""
        size = lambda o, w: sum(f["bytes"] for f in o["files"] if w in f["file"].lower())
        here = rules.roomy(self.pc)
        return [{"of": o.get("of") or o["name"], "score": o.get("score"), **rules.weigh(rules.from_numbers(o["numbers"])), "table": o["numbers"].get("table", 0), "o": o, "plan": rules.plan(here, rules.from_numbers(o["numbers"]), size(o, "mmproj"), draft=size(o, "dflash"))} for o in self.offers if o["kind"] == "model"]

    def cards(self):
        """The cards models can use here, or will once the engine is there."""
        return self.pc["cards"] or rules.engine_cards(self.pc)

    passed = False           # an engine of somebody else was passed over, because it leaves the card alone

    def blind(self):
        """Does the engine in use leave this PC's card alone? Of an NVIDIA card only said of somebody else's engine, never of ours."""
        e = self.engine
        if not (e and e["ok"] and e.get("devices") is not None) or rules.engine_cards(self.pc):
            return False
        return bool(rules.coming(self.pc)) or bool(self.pc["cards"]) and (self.passed or not inside(e["path"], os.path.join(conf.ROOT, "llama")))

    def no_card(self):
        """Why the answers come from the processor, in one sentence."""
        if self.blind():
            return "The engine that is here can\u2019t use the graphics card of this PC, so answers come slower."
        if rules.shared(self.pc) and pc.other_card(self.pc) and self.pc.get("engine") is None:
            return "Answers come from the processor of this PC, so they come slower."         # how much of it is really their own only the engine can tell
        if not self.pc["cards"] and (rules.engine_cards(self.pc) or rules.shared(self.pc)):
            return "The graphics in this PC have too little memory of their own for models, so answers come slower."
        return "This PC has no graphics card that KryoSuite can use, so answers come slower."

    def advice(self):
        """What a person gets who doesn't want to think about it: a model that is here and suits, else the best one to fetch."""
        if not self.pc:
            return None
        rows = self.rows()
        known = {r["o"]["files"][0]["file"].lower(): r for r in rows}
        bad = {os.path.basename(m["m"]["path"]).lower() for m in self.models.values() if m["state"] == "bad"} | self.unfit()
        free = [r for r in rows if r["o"].get("uncensored") and r["o"]["files"][0]["file"].lower() not in bad]        # one that didn't work here isn't recommended again
        b, speed = rules.best(free), lambda r: r["plan"]["speed"] or 0
        half = next((r for r in free if 0 < self.begun(r["o"])[1] < sum(f["bytes"] for f in r["o"]["files"]) and (rules.fits(r["plan"]) or b["way"] not in ("card", "slow") and r["plan"]["good"])), None)
        top = half or b["best"]                                     # what was begun goes on, while it still suits
        mine = []
        for m in self.models.values():
            f = os.path.basename(m["m"]["path"])
            r = known.get(f.lower())
            w = rules.weigh(m["shape"]) if m.get("shape") else {}
            r = {"of": r["of"], "score": r["score"], "free": bool(r["o"].get("uncensored"))} if r else rules.from_our_list(rows, f + " " + m["name"], w.get("body"))
            mine.append({**w, **r, "ours": f.lower() in known, "table": 0, "plan": m["plan"], "id": m["id"], "state": m["state"], "name": m["name"]})
        mine = [r for r in mine if r["state"] != "bad"]
        for r in mine:
            r["why"] = rules.lacks(r, top, b["way"] in ("card", "slow")) or (None if firstjob.everyday(os.path.join(self.cfg["data"], "model_facts.json"), self.models[r["id"]]["m"]["path"]) else "tools")
        suits = [r for r in mine if not r["why"]]
        ready = [r for r in suits if r["state"] == "ok"]
        got = rules.best(ready or suits)["best"] if suits else None
        if not got and not top:
            return None
        p = (got or top)["plan"]
        fast = rules.say_words
        real = got and self.models[got["id"]].get("speed")                     # measured on this PC: then that is said
        on = "your graphics card" + ("s" if len(p.get("cards") or []) > 1 else "")
        fit = {"card": "runs on %s, with %s more %s" % (on, rules._gb(p["aside"]), "read from your drive" if p.get("table_on_disk") else "in your normal memory") if p.get("aside") else "fits completely on " + on, "shared": "fits on your graphics card, with a small part in normal memory so that chats can be long" if p.get("part") else "partly in your normal memory", "processor": "runs on the processor"}[p["fit"]]
        web = self.web_part()
        out = {"have": got and got["id"], "ready": bool(ready), "title": short(got["name"] if got else top["o"]["name"]), "fit": fit, "speed": max(1, round(real * 0.75)) if real else fast(p), "slow": None if real else p["fit"] == "processor" and rules.SLOWLY, "talk": rules.pages(p["ctx"]), "web": web and {k: web[k] for k in ("on", "size", "ready")}, "note": None, "yours": [], "faster": None, "smarter": None}
        if not got and b["way"] not in ("card", None):
            out["note"] = {"processor": self.no_card(), "beside": "None of the models we know fits completely on the graphics card of this PC, so answers come slower.", "slow": "This is the quickest that fits completely on your graphics card. Answers still come a little slowly."}[b["way"]]
        if not got:                                                 # what is here can always be used instead, with one honest reason why it isn't the first choice
            order = lambda r: (r["plan"]["fit"] != "no", r["free"], r["score"] or 0, speed(r))
            for x in sorted((r for r in mine if top or r["plan"]["good"]), key=order, reverse=True)[:3]:
                n = fast(x["plan"])
                why = {"refuses": "It\u2019s the original version, which can refuse some topics.", "fit": "It doesn\u2019t fit completely%s%s." % (" on your graphics card" if self.cards() else " into the memory that is free", ", so it would write about %d words a second" % n if n else ""),
                       "slow": "It writes slower here%s." % (", about %d words a second" % n if n else ""), "weaker": "Its answers are weaker.", "tools": "In the first try it couldn\u2019t use tools, so it can talk but not work with files or the web.", "unknown": "KryoSuite doesn\u2019t know this one, so it can\u2019t say how good it is."}[x["why"]]
                if x["why"] == "unknown" and not x["free"]:
                    why = "KryoSuite doesn\u2019t know this version. It may refuse some topics."
                out["yours"].append({"id": x["id"], "title": short(x["name"]), "speed": n, "why": why})
        out.update(self.whole(None if got else top["o"]), uncensored=got["free"] if got else True, byname=bool(got) and not got["ours"])
        for k in ("faster", "smarter"):
            if b[k] and not got and b[k]["o"] is not top["o"]:
                out[k] = {**self.whole(b[k]["o"]), "title": short(b[k]["o"]["name"]), "speed": fast(b[k]["plan"]), "slow": b[k]["plan"]["fit"] == "processor" and rules.SLOWLY}
        return out

    def whole(self, o):
        """What one click fetches: the model with all its parts, the engine if there is none that works, and web search. o None = the model is here."""
        e = None if self.engine and self.engine["ok"] else self.engine_offer()
        rows = []
        if o:
            to = self.begun(o)[0] or self.folder_for(o, self.cfg["setup"].get("drive"))
            rows.append((to, get.room(o["files"], to)))
        if e and not (not o and self.engines):                       # with an engine here that wasn't tried yet, that one is tried first
            z = self.folder_for(e, None) + ".zip"
            rows.append((z, get.room(e["files"], z, True)))
        w = self.web_part()
        if w and w["on"] and not w["ready"]:
            rows.append((conf.ROOT, (w["load"], w["room"] + get.SPARE, pc.free_bytes(conf.ROOT))))
        drives = {}
        for p, (_, need, free) in rows:
            d = os.path.splitdrive(p)[0].upper()
            drives[d] = (drives[d][0] + need - get.SPARE if d in drives else need, free)      # the room kept free counts once for each drive
        left = sum(r[0] for _, r in rows)
        full = next(((d, n - f) for d, (n, f) in drives.items() if n > f), None)
        slow = left / self.speed * 1.15 if self.speed else left / 2.8e6 * 1.15          # with the start and the short try, and some room for a slower hour
        return {"whole": "about " + span((left / self.speed if self.speed else left / 11e6) + 60, slow + 240), "name": o and o["name"], "size": gb(left), "all": not left, "begun": bool(o) and 0 < self.begun(o)[1], "time": "about " + took(left / self.speed) if self.speed else "about " + span(left / 11e6, left / 2.8e6),
                "short": "Drive %s is too full: %s more are needed. Free some room, then click Search again." % (full[0].strip(":"), gb(full[1])) if full else None}

    # ---------------- web search comes with the same click
    def web(self):
        """"Add features" itself, working from here: the app finds what it noted (data\\features.json) and switches the chat's web search on."""
        if self.more is None:
            import more
            self.more = more.More(more.Host(root=lambda: conf.ROOT, data=lambda: self.cfg["data"], models_ini=lambda: self.cfg["models_ini"], engine_exe=lambda: self.cfg["engine_exe"], model_dirs=lambda: self.cfg["model_dirs"], home=lambda: self.cfg["home"]), look=False)
        self.more.pc = self.pc
        return self.more

    def web_part(self):
        """{"on": wanted, "ready", "size", "load", "room"} or None when this package has no web search."""
        try:
            m = self.web()
            d, f = m.state(), m.feature("web-search")
            if not f:
                return None
            ready = "web-search" in d["on"] and all(os.path.exists(m.real(p)) for p in d["on"]["web-search"]["parts"].values())
            load, room = (0, 0) if ready else m.cost(f["ways"][0], d)
            return {"on": self.cfg["setup"].get("web", True), "ready": ready, "size": gb(load), "load": load, "room": room}
        except Exception as e:                                   # never in the way of the model
            self.web_why = "%s: %s" % (type(e).__name__, e)
            return None

    def get_web(self):
        """-> a sentence when it didn't work, else "". The model is in place already, whatever happens here."""
        w = self.web_part()
        if not w or not w["on"] or w["ready"]:
            self.cfg["setup"]["web_later"] = False               # nothing is owed any more
            return ""
        t, m, why = time.time(), self.web(), "?"
        try:
            self.tell("Adding web search", 0, 0)
            r = m.act({"do": "add", "id": "web-search"})
            while m.job is not None:
                if self.stop_job.is_set():
                    m.halt.set()
                j = m.job or {}
                self.tell("Adding web search. " + (j.get("text") or ""), j.get("done") or 0, j.get("total") or 0)
                time.sleep(0.2)
            d = m.state()
            ok, why = "web-search" in d["on"], r.get("error") or (d["wish"].get("web-search") or {}).get("why") or "stopped"
        except Exception as e:
            ok, why = False, "%s: %s" % (type(e).__name__, e)
        if not ok and not self.stop_job.is_set():                 # the app sees by this that it is still wanted
            try:
                m.change(lambda d: d["wish"].setdefault("web-search", {}).setdefault("why", why))
            except (OSError, conf.Busy):
                pass
        self.report.add("Web search", ok, round(time.time() - t, 1), "" if ok else why)
        self.cfg["setup"]["web_later"] = not ok and not self.stop_job.is_set()
        conf.save(self.cfg)
        return "" if ok else " Web search was left out, because you pressed Stop. You can add it later under Add features." if self.stop_job.is_set() else " Web search couldn\u2019t be added just now. KryoSuite tries again later by itself."

    def go(self, b):
        """The one button: the engine if it is missing, then the model with its picture part and speed helper, a short try, then web search."""
        less, self.word = "", False
        if not (self.engine and self.engine["ok"]):
            r, was = {"ok": False}, self.advice()
            for p in [p for p in self.engines if p not in self.tried]:      # one that is here already is tried first
                r = self.use_engine(p)
                if r["ok"] and not self.blind() or r["ok"] is None:        # one that works but leaves the card alone is only the way back
                    break
            e = self.engine_offer()
            if r["ok"] is False and self.engine and self.engine["ok"]:       # the last one tried didn't start, but one before it works
                r = {"ok": True, "text": "The engine works."}
            self.passed = self.passed or bool(r["ok"]) and self.blind()
            if e and (r["ok"] is False or r["ok"] and self.blind()):
                try:
                    got = self.bring(e, None)
                except get.Fail as x:
                    if not r["ok"]:
                        raise
                    got = {"ok": False, "text": str(x)}
                r = r if r["ok"] and got["ok"] is False else got             # the one that works on the processor is better than none
            if not r["ok"]:                                                  # then the big download isn't begun
                return {"ok": r["ok"], "text": r.get("text") or "There is no engine for this PC on our list."}
            asked = b.get("name")
            b, more = self.again(b, was)
            if asked and b.get("name") and b["name"] != asked:       # never another one than the clicked one without a word
                less = " KryoSuite took it instead of %s, because it suits this PC better right now." % short(asked)
            if self.blind():
                less += " The engine can\u2019t use the graphics card of this PC, so models run on the processor. A newer driver for the card often solves that."
            if more:
                return {"ok": None, "text": more}
        r, more = self.kit(b)
        less += more
        if r["ok"]:
            p, real = self.models[r["id"]]["plan"] if r.get("id") in self.models else {}, r.get("speed")
            if real and p.get("fit") == "card" and p["speed"] and real < p["speed"] * p.get("said", 0.75) / 1.5:
                r["text"] += " It writes slower here than it should: about %d words a second. If that bothers you, there are quicker models under Add features." % max(1, round(real * 0.75))
            self.word = bool(less) or "slower here" in r["text"] and real < 30      # 30 and more is quick enough for everybody: no reason to stop at the end
            r["text"] += less + self.get_web()
            for s in ("pc", "models", "tools"):                              # nothing is left to decide there; the steps at the top still open them
                if s not in self.cfg["setup"]["steps"]:
                    self.cfg["setup"]["steps"].append(s)
            for t, p in self.tools.items():
                if self.cfg["tools"].get(t) is None:
                    self.cfg["tools"][t] = p
            conf.save(self.cfg)
            self.step, r["went"] = "look", True
        return r

    def kit(self, b):
        """the model that was clicked is tried with a short real job. When it was KryoSuite's own suggestion and fails, the next best one comes, never a larger one, at most three. -> (how it ended, a sentence when it isn't the clicked one)"""
        size = lambda n: sum(f["bytes"] for o in self.offers if o["name"] == n for f in o["files"])
        now, spare, first = self.advice() or {}, None, b
        ours, most = b.get("id") == now.get("have") if b.get("id") else b.get("name") == now.get("name"), size(b.get("name"))
        for n in range(3):
            if b.get("id") in self.models:
                r = {**self.try_model(b["id"]), "id": b["id"]}
            else:
                r = self.bring(next(o for o in self.offers if o["name"] == b.get("name")), self.cfg["setup"].get("drive"))
            m = self.models.get(r.get("id"))
            if r["ok"] is None or not m:                    # stopped, or nothing was tried
                break
            fit = r["ok"] and self.everyday(m)
            self.noted(m, fit, "" if fit else "It answers, but it couldn\u2019t use tools in its first job." if r["ok"] else r["text"])
            if fit or not ours:
                break
            if r["ok"] and not spare:
                spare = r                                   # can talk: better than none
            now = self.advice() or {}
            b = {"id": now["have"]} if now.get("have") else {"name": now.get("name")}
            if n == 2 or self.stop_job.is_set() or not now.get("have") and (not now.get("name") or size(now["name"]) > most or now.get("short")):
                break
            self.tell("That one didn\u2019t work well enough here. Trying the next best: %s%s" % (now["title"], "" if now.get("have") else ", %s" % now["size"]), 0, 0)
        if r["ok"] is None or not r["ok"] and not spare:
            return r, ""
        if spare and not (r["ok"] and self.everyday(self.models[r["id"]])):
            r = spare
        m = self.models.get(r.get("id"))
        if m:
            self.usual(m)
        limp = m and r["ok"] and not self.everyday(m)          # also one the person picked: they are told
        other = m and first != {k: v for k, v in b.items() if k in ("id", "name")} and not limp
        return r, " It can talk, but in its first job it couldn\u2019t use tools, so files and the web may not work with it." if limp else " KryoSuite took it because the one suggested first didn\u2019t work well enough here." if other else ""

    def everyday(self, m):
        return firstjob.everyday(os.path.join(self.cfg["data"], "model_facts.json"), m["m"]["path"])

    def family(self, file):
        """The name the list of Add features has for this model file, in all its sizes. None = a file of the person's own."""
        if self.names is None:
            self.names = {}
            try:
                with open(os.path.join(HERE, "features_offers.json"), encoding="utf-8") as f:
                    d = json.load(f)
                for x in d["features"]:
                    for w in x["ways"]:
                        for p in w["parts"]:
                            for y in d["parts"].get(p, {}).get("files", []):
                                if y["file"].lower().endswith(".gguf"):
                                    self.names.setdefault(os.path.basename(y["file"]).lower(), x["id"])
            except (OSError, ValueError, KeyError):
                pass
        return self.names.get(os.path.basename(file).lower())

    def unfit(self):
        """Files of the models that couldn't use tools here, in every size: a smaller one of the same won't do it better."""
        gone = {self.family(m["m"]["path"]) or os.path.basename(m["m"]["path"]).lower() for m in self.models.values() if not self.everyday(m)}
        return {f for o in self.offers if o["kind"] == "model" for f in [os.path.basename(o["files"][0]["file"]).lower()] if (self.family(f) or f) in gone}

    def noted(self, m, good, why):
        try:
            way = kit.ways({"direct": kit.OWN})["fits"][0]["id"]          # nothing else is there at the first start
            kit.Kits(os.path.join(self.cfg["data"], "kits.json"), dict, lambda was: None).note({"engine": "here", "model": self.family(m["m"]["path"]) or os.path.basename(m["m"]["path"]), "harness": way}, good, why, {"said": m["note"] if good else ""})
        except (OSError, RuntimeError, conf.Busy) as e:
            self.report.add("Noting what was tried", False, None, type(e).__name__)

    def usual(self, m):
        """New chats use the model that was tried. One the person has already is left alone."""
        ini = conf.ini(self.cfg["models_ini"])
        name = next((k for k, v in ini.items() if os.path.normcase(v.get("model", "")) == os.path.normcase(m["m"]["path"])), None)
        p, d = self.app_settings(5, True)
        if name and d.get("default_model") not in ini:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            conf.write(p, json.dumps({**d, "default_model": name}, indent=1))

    def all_of_it(self, b):
        """"Set it up for me": go(), while the person picks a look. Anything but a good end brings back the first page, which says what happened."""
        good = False
        try:
            r = self.go(b)
            good = bool(r["ok"])
            if good:
                r["tell"] = self.word                       # there is something to read: then KryoSuite doesn't open by itself
            return r
        finally:
            if not good:
                self.step = "pc"

    def again(self, b, was):
        """Only the engine knows for certain what a card can hold. Now that it is there: is the model that was clicked still the right one? was = the advice from before.
        -> (what to get, a sentence when the person should look again first: never a larger download than the one that was clicked)"""
        o = next((o for o in self.offers if o["name"] == b.get("name")), None)
        if self.pc["cards"] and not self.blind() or not o or not was or b.get("id") in self.models:
            return b, None
        now, plan = self.advice(), next((r["plan"] for r in self.rows() if r["o"] is o), None)
        if not now or now["name"] == o["name"] or was["name"] != o["name"] and plan and plan["good"]:      # one the person chose stays, while it runs well
            return b, None
        if now["have"]:
            return {"id": now["have"]}, None
        new = next(x for x in self.offers if x["name"] == now["name"])
        size = lambda x: sum(f["bytes"] for f in x["files"])
        if size(new) > size(o):
            return b, ("The engine can\u2019t use the graphics card of this PC, so another model suits it better. It is suggested now. A newer driver for the card often solves that." if self.blind() else "The engine works, and this PC can do more than expected. A better model is suggested now.")
        return {"name": new["name"]}, None

    def pick_offers(self, most=3):
        """What fits this PC, worked out now; nothing is chosen beforehand. Between models the rules decide. Of one model the uncensored build comes first, the maker's own right behind it."""
        same = {}
        for o in self.offers:
            if o["kind"] == "model" and self.pc:
                s = rules.from_numbers(o["numbers"])
                p = rules.plan(rules.roomy(self.pc), s, sum(f["bytes"] for f in o["files"] if "mmproj" in f["file"].lower()), None, draft=sum(f["bytes"] for f in o["files"] if f["file"].lower().startswith("dflash")))
                if self.has(o):
                    continue
                if p["good"] and not any(os.path.basename(m["m"]["path"]) == o["files"][0]["file"] for m in self.models.values()):
                    same.setdefault(o.get("of") or o["name"], []).append((bool(o.get("uncensored")), rules.rank(p, s), {**o, "plan": p}))
        best = lambda rows, key, plan: rules.order(sorted(rows, key=key, reverse=True), plan)
        sizes = lambda rows: sorted(rows, key=lambda z: z[1], reverse=True) if any(z[2]["numbers"].get("table") for z in rows) else best(rows, lambda z: z[1], lambda z: z[2]["plan"])       # with a look-up table the memory it lies in says nothing about the size
        lines = [[y for free in (True, False) for y in sizes([z for z in x if z[0] == free])] for x in same.values()]
        out = []
        for x in rules.suggest(sorted(lines, key=lambda x: x[0][1], reverse=True), lambda x: x[0][2]["plan"], lambda x: x[0][2].get("first"))[:most]:
            out.append(x[0][2])
            other = next((y[2] for y in x[1:] if not y[0]), x[1][2] if len(x) > 1 else None)
            if other:
                out.append({**other, "second": True})
        return out

    def has(self, o):
        """Is a build of this model here that fits? Then nobody is sent for another size of it. The maker's own build doesn't stand for the uncensored one."""
        for m in self.models.values():
            f = os.path.basename(m["m"]["path"])
            ours = next((x for x in self.offers if x["kind"] == "model" and x["files"][0]["file"].lower() == f.lower()), None)
            same, free = (ours.get("of") == o.get("of"), bool(ours.get("uncensored"))) if ours else rules.family(o.get("of") or o["name"], f + " " + m["name"])
            if same and (free or not o.get("uncensored")) and m["state"] != "bad" and (rules.fits(m["plan"]) or not self.cards() and m["plan"]["good"]):
                return True
        return False

    def others(self, picked):
        """The rest of our uncensored models, for somebody who wants exactly that one. What doesn't fit says so once, with the speed to expect."""
        shown, here, out = {o.get("of") for o in picked}, {os.path.basename(m["m"]["path"]).lower() for m in self.models.values()}, []
        for r in sorted(self.rows(), key=lambda r: (r["plan"]["good"], r["plan"]["fit"] != "no", r["plan"]["speed"] or 0), reverse=True):
            if r["of"] in shown or not r["o"].get("uncensored") or self.has(r["o"]) or any(x["of"] == r["of"] and x["o"]["files"][0]["file"].lower() in here for x in self.rows()):
                continue
            shown.add(r["of"])
            p, o = r["plan"], {**r["o"], "plan": r["plan"]}
            if p["fit"] == "no":
                o["warn"] = "It needs about %s of memory, more than is free on this PC, so it may not start. You can still try it." % gb(p["need_mb"] << 20)
            elif self.cards() and p["fit"] != "card" or not p["good"]:
                o["warn"] = "It doesn\u2019t fit completely%s, so it will be slower%s." % (" on your graphics card" if self.cards() else "", ": about %d words a second" % rules.say_words(p) if rules.say_words(p) else "")
            out.append(o)
        return out

    def engine_offer(self):
        need = "nvidia" if self.pc and self.pc["cards"] else "vulkan" if self.pc and pc.other_card(self.pc) else "processor"
        e = {o["needs"]: o for o in self.offers if o["kind"] == "engine"}
        return e.get(need) or (e.get("processor") if need == "vulkan" else None)

    # ---------------- doing
    def use_engine(self, path):
        t = time.time()
        self.tell("Trying the engine")
        e = trial.about(path, self.tell, self.stop_job.is_set)
        if not e["ok"] and self.stop_job.is_set():
            return {"ok": None, "text": "Stopped."}
        e["path"] = path
        self.builds[path] = e["build"]
        if e["ok"] and self.pc["cards"] and not rules.engine_cards(self.pc, e):
            e["why"] = "This engine works, but it doesn't see your graphics card, so everything would run on the slower processor. The one offered here can use the card."
        self.tried[path] = None if e["ok"] else e["why"]
        if e["ok"] or not (self.engine and self.engine["ok"]):      # one that works is never given up for one that doesn't
            if not self.engine or os.path.normcase(self.engine["path"]) != os.path.normcase(path) or not self.engine["build"]:
                for m in self.models.values():          # what failed with the other engine may work with this one
                    if m["state"] == "bad":
                        m.update(state="new", note=None)
            self.engine = e
            self.fit_engine()
        self.report.add("The engine starts", e["ok"], round(time.time() - t, 1), "build %s, cards it sees: %s. %s" % (e["build"], ", ".join(e["cards"]) or "none", e["why"] or ""))
        if e["ok"]:
            self.cfg["engine_exe"] = path
            conf.save(self.cfg)
        text = e["why"] or "The engine works."
        if not e["ok"] and any(p not in self.tried for p in self.engines):          # the ones not tried yet come first on the page
            text = text.replace(" A newer one solves that.", "") + " Try the one at the top."
        return {"ok": e["ok"], "text": text}

    def try_model(self, i):
        x = self.models[i]
        self.tell("Getting ready")
        if not self.engine or not self.engine["ok"]:
            return {"ok": False, "text": "First the engine, then the model."}
        if not self.engine["switches"]:
            e = trial.about(self.engine["path"], self.tell, self.stop_job.is_set)
            if not e["ok"] and self.stop_job.is_set():
                return {"ok": None, "text": "Stopped."}
            self.builds[self.engine["path"]] = e["build"]
            self.engine = {**e, "path": self.engine["path"]}
            if not e["ok"]:
                return {"ok": False, "text": e["why"]}
            self.fit_engine()
        x["plan"] = p = self.plan(x["m"], x["shape"], x["reader"], True)
        if p["fit"] == "no":
            return {"ok": False, "text": p["why"]}
        size, disk = x["m"]["bytes"], self.disk_of(x["m"]["files"][-1])
        guess = size / 1e6 / disk if disk else None

        def tell(text, s):
            j = self.job
            if not j:
                return
            if s is not None and guess:
                left = guess - s
                text += ". " + ("About %s to go" % took(left) if left > 1 else "A little longer than the disk alone would need")
            elif s is not None and s > trial.LONG:
                text += ". " + trial.SLOWLY
            j.update(text=text, done=min(s, guess * 0.97) if s and guess else None, total=guess if s and guess else None)
        r = winners.first(p, x["m"]["path"], lambda y: trial.run(self.engine["path"], y, tell, self.stop_job.is_set, self.first_port + 20, self.engine["switches"]))
        g = x["m"]["facts"]
        what = "Model test: %s, %s, %s" % (g.get("general.architecture"), gb(size), {"card": "all on the card", "shared": "card and normal memory", "processor": "processor"}[p["fit"]])
        if r["kind"] == "stopped":
            return {"ok": None, "text": "Stopped."}
        lines = " / ".join("%s=%s" % (k, v) for k, v in r["lines"].items() if k not in ("model", "mmproj"))
        before = "".join(x + " " for x in r["failed"])
        if not r["ok"]:
            x.update(state="bad", note=r["why"])
            self.report.add(what, False, None, "%s Stage: %s. %s%s" % (r["why"], r["stage"], before, lines), r["tail"])
            return {"ok": False, "text": r["why"]}
        self.report.add(what, True, round(r["start_s"] + r["load_s"] + r["answer_s"], 1), "loaded in %.1f s, first answer after %.1f s, %s. %s%s" % (r["load_s"], r["answer_s"], "%.0f tokens a second" % r["speed"] if r["speed"] else "speed not told", (before + ("Then it worked with safer settings. " if r["second"] else "Then it worked with the same settings. ")) if before else "", lines))
        have = conf.ini(self.cfg["models_ini"])
        name = next((k for k, v in have.items() if os.path.normcase(v.get("model", "")) == os.path.normcase(x["m"]["path"])), None) or conf.model_id(x["name"], have)
        conf.put_model(self.cfg["models_ini"], name, r["lines"])
        d = os.path.dirname(x["m"]["path"])
        if d not in self.cfg["model_dirs"]:
            self.cfg["model_dirs"].append(d)
        if r["speed"]:
            self.cfg["setup"].setdefault("speeds", {})[self.same_here(x["m"])] = round(r["speed"], 1)
        conf.save(self.cfg)
        firstjob.keep(os.path.join(self.cfg["data"], "model_facts.json"), x["m"]["path"], r, self.engine.get("build"))
        x.update(state="ok", speed=r["speed"], note="It works. It answered: \u201c%s\u201d %s%s" % (r["said"], firstjob.words(r.get("can")), " It needed safer settings: one chat now holds %s." % rules.pages(int(r["lines"]["ctx-size"])) if r["second"] else ""))
        return {"ok": True, "text": "%s works on this PC." % short(x["name"]), "speed": r["speed"]}

    def folder_for(self, o, where):
        """Only KryoSuite's own folder or a new folder on one of this PC's drives."""
        sub = re.sub(r"[^A-Za-z0-9.]+", "-", o["name"]).strip("-")
        if o["kind"] == "engine":
            return os.path.join(conf.ROOT, "llama")
        if where and any(where.upper() == d["path"].upper() for d in self.pc["drives"]):
            return os.path.join(where, "KryoSuite models", sub)
        return os.path.join(conf.ROOT, "models", sub)

    def begun(self, o):
        """(folder, bytes) where a part of this download already lies, whichever drive was chosen then"""
        here = [self.folder_for(o, w) for w in ([self.cfg["setup"].get("drive"), None] + [d["path"] for d in self.pc["drives"]])]
        if o["kind"] == "engine":
            here = [here[0] + ".zip"]
        got = [(d, sum(os.path.getsize(p) for f in o["files"] for p in (os.path.join(d, f["file"]), os.path.join(d, f["file"] + get.PART)) if os.path.isfile(p))) for d in dict.fromkeys(here)]
        return next(((d, n) for d, n in got if n), (None, 0))

    def bring(self, o, where, source=None):
        engine, dest = o["kind"] == "engine", self.folder_for(o, where)
        if not engine:
            dest = self.begun(o)[0] or dest
        box = dest + ".zip" if engine else dest
        left, need, free = get.room(o["files"], box, engine)
        if need > free:
            return {"ok": False, "text": "Drive %s is too full: %s more are needed. Free some room, then click Search again%s." % (os.path.splitdrive(box)[0].strip(":"), gb(need - free), "" if engine else ", or choose another drive")}
        t, total, before, got = time.time(), sum(f["bytes"] for f in o["files"]), 0, []
        begin, pace = [None, None, None], get.Pace()
        for f in o["files"]:
            def tell(done, before=before):
                now, all_ = time.time(), before + done
                if begin[0] is None:
                    begin[:] = [now, all_, now]
                if now - begin[2] > get.SLOW:            # the line was away or the PC asleep: that time doesn't count
                    begin[0] += now - begin[2]
                begin[2] = now
                speed = (all_ - begin[1]) / (now - begin[0]) if now - begin[0] > 4 else 0
                if speed and not source:
                    self.speed = speed
                pace.add(all_, now)
                fast = pace.speed() or speed
                self.tell("%s %s: %s of %s%s" % ("Copying" if source else "Downloading", short(o["name"]), gb(all_), gb(total), ", %s, %s" % (get.pace(fast), togo((total - all_) / fast)) if fast > 0 else ""), all_, total)
            tell(0)
            try:
                got.append(get.fetch(f, box, tell, self.stop_job.is_set, source, word=lambda text: self.tell(text, 0, 0)))
            except get.Offline as e:
                names = [x["file"] for x in o["files"]]
                raise get.Fail("%s Or fetch %s on another PC: open %s there, get %s, put %s on a USB drive and show me the folder." % (e, "it" if len(names) == 1 else "them", o["source"], " and ".join(names), "it" if len(names) == 1 else "all of them into one folder")) from e
            before += f["bytes"]
        if not source and self.speed and total > 100 << 20:
            self.web().remember(self.speed)
        self.report.add("%s: %s" % ("Copied from a folder" if source else "Downloaded", o["name"]), True, round(time.time() - t, 1), "%s, exactly the published file" % gb(total))
        if engine:
            self.tell("Unpacking the engine", 0, 0)
            exe = get.unpack(got, dest)
            __import__("vc").beside(exe)
            was, before = self.cfg["engine_exe"], self.engine
            chosen = was
            was = was if was and inside(was, dest) else None          # one that worked, in the place where the new one is now
            self.engines = [exe] + [e for e in self.engines if e != exe]
            try:
                r = self.use_engine(exe)
            except conf.Busy as e:
                r = {"ok": False, "text": str(e)}
            try:
                back, aside = get.settle(dest, r["ok"] or not was)
            except get.Fail as e:
                back, aside, r = True, None, {"ok": False, "text": str(e)}
            if back:
                self.engine, self.cfg["engine_exe"] = before, chosen
                self.engines = [chosen] * bool(chosen) + [e for e in self.engines if e != chosen]
                self.tried.pop(exe, None)
                conf.save(self.cfg)
                if "stays as it was" not in r["text"]:
                    r["text"] += " The engine from before is back in its place."
            else:
                for p in got:                       # the two zips of ours, nothing else in that folder
                    os.remove(p)
                try:
                    os.rmdir(box)
                except OSError:
                    pass
            if aside:
                r["text"] += " Files of your own that were among the engine's are now in %s." % aside
            self.engines = [e for e in self.engines if os.path.isfile(e)]
            return r
        if not inside(dest, conf.ROOT) and dest not in self.cfg["model_dirs"]:
            self.cfg["model_dirs"].append(dest)
            conf.save(self.cfg)
        self._scan()
        i = next((k for k, m in self.models.items() if os.path.normcase(m["m"]["path"]) == os.path.normcase(got[0])), None)
        if i is None:
            return {"ok": False, "text": "The file is here, but it can't be read as a model."}
        if not (self.engine and self.engine["ok"]):
            return {"ok": True, "text": "The model is here. Now the engine, then it can be tried."}
        x = self.models[i]                  # worked out again from the file's own data; the published numbers no longer count
        said, real = rules.from_numbers(o["numbers"]), x["shape"]
        self.report.add("The file's own data", True, None, "layers %d (published %d), chat memory for each word part %d bytes (published %d), now: %s" % (real["layers"], said["layers"], real["per_token"], said["per_token"], x["plan"]["fit"]))
        if not x["plan"]["good"] and (x["plan"]["fit"] == "no" or next((r["plan"]["good"] for r in self.rows() if r["o"] is o), False)):       # one the person chose although it doesn't fit well is tried all the same
            x["note"] = "The file needs more memory than its publisher says, so it wasn't started. " + x["plan"]["why"]
            return {"ok": False, "text": x["note"], "id": i}
        return {**self.try_model(i), "id": i}

    def folder(self, p):
        """The person points to a folder: look there too, and see whether it has something from the offers (a USB drive)."""
        p = os.path.abspath(p.strip().strip('"'))
        if not os.path.isdir(p):
            return {"ok": False, "text": "That folder isn't there."}
        before = self.found
        self.disks.pop(os.path.splitdrive(p)[0].upper(), None)
        self._scan(p)
        for o in self.offers:
            o.pop("folder", None)
            d = get.here(o, p)
            if d and not inside(d, conf.ROOT):
                o["folder"] = d
        r = find.news(before, self.found, p, sum(bool(o.get("folder")) for o in self.offers))
        self.cfg["model_dirs"] += [d for d in r.pop("remember") if d not in self.cfg["model_dirs"]]
        conf.save(self.cfg)
        return r

    def set_tool(self, name, p):
        if name not in TOOL_TEXT:
            return {"ok": False, "text": "That isn't known here."}
        if p:
            p = p.strip().strip('"')
            hit = next((os.path.join(p, f) for f in TOOL_FILE[name] if os.path.isfile(os.path.join(p, f))), p if os.path.isfile(p) and os.path.basename(p).lower() in TOOL_FILE[name] else None)
            if not hit:
                return {"ok": False, "text": "%s isn't in that folder." % TOOL_TEXT[name][0]}
            p = hit
            self.tools[name] = p
        self.cfg["tools"][name] = p or None
        conf.save(self.cfg)
        return {"ok": True, "text": "Saved."}

    def looks(self):
        """The looks the app in this folder really has, read from its own files. One list, kept by the app: KryoSuite, those for Magic, those for Advanced."""
        good = lambda d: re.fullmatch(r"[\w#%.,()\s-]+", d) and "url" not in d.lower()

        def read(name):
            with open(os.path.join(self.cfg["home"], "web", name), encoding="utf-8") as f:
                return f.read()
        try:
            t = read("themes.js")
            own, name = re.search(r"\bOWN = '([a-z0-9-]+)'", t)[1], re.search(r"\bKRYO = \{ name: '([^'\\]+)'", t)[1]
            rows = re.findall(r"(?m)^\s*([a-z0-9-]+):\{name:'([^'\\]+)',dot:'([^'\\]+)'\},?\s*$", re.search(r"(?s)const THEMES=\{(.*?)\n\};", t)[1])
            all_ = [{"id": own, "name": name, "dot": "", "of": ""}] + [{"id": i, "name": n, "dot": d, "of": "magic"} for i, n, d in rows if good(d)]
        except (OSError, TypeError, ValueError):
            return [{"id": "kryosuite", "name": "KryoSuite", "dot": "", "of": ""}]
        try:
            if "KSDev" in t:                # the app's themes.js takes the looks for Advanced from scenes-dev.js
                s = read("scenes-dev.js")
                order = re.findall(r"'([a-z0-9-]+)'", re.search(r"const LOOKS = \{\}; for \(const k of \[([^\]]+)\]", s)[1])
                dots, names = dict(re.findall(r'([a-z0-9-]+): "([^"\\]+)"', re.search(r"const DOTS = \{(.*?)\};", s)[1])), dict(re.findall(r"\b([a-z0-9-]+):\{name:'([^'\\]+)'", s))
                all_ += [{"id": i, "name": names[i], "dot": dots[i], "of": "dev"} for i in order if i in names and good(dots.get(i, "")) and i not in [x["id"] for x in all_]]
        except (OSError, TypeError, ValueError):
            pass
        return all_

    def app_settings(self, wait=None, keep=False):
        """(path, what is in it) - the app's own settings, where it keeps the chosen look. keep = it will be written: a damaged one is copied first."""
        p = os.path.join(self.cfg["data"], "config", "settings.json")
        try:
            d = json.loads(conf.read(p, wait))
            return p, d if isinstance(d, dict) else {}
        except FileNotFoundError:
            return p, {}
        except ValueError:
            if not keep:
                return p, {}
            k, kept = 0, p + ".damaged-" + time.strftime("%Y%m%d-%H%M%S")          # nothing is thrown away, an earlier copy neither
            while os.path.exists(kept + ("-%d" % k if k else "")):
                k += 1
            shutil.copyfile(p, kept + ("-%d" % k if k else ""))
            return p, {}

    def easy_to_read(self):
        """Text size and contrast for the page: chosen in KryoSuite, else as Windows has them. Never a reason for the setup not to open."""
        try:
            s = importlib.util.spec_from_file_location("readable", os.path.join(self.cfg["home"], "readable.py"))
            m = importlib.util.module_from_spec(s)
            s.loader.exec_module(m)
            return json.dumps(m.for_page(self.app_settings()[1].get("readable")))
        except Exception:
            return "{}"

    def keep_look(self, look, sound, movie, mode=None, tone=None):
        """As the app itself keeps it, so it doesn't ask again. Magic and Advanced have a look each; KryoSuite's own is for both."""
        p, d = self.app_settings(keep=True)
        all_ = self.looks()
        x = next((x for x in all_ if x["id"] == look), all_[0])
        for_ = [x["of"]] if x["of"] else ["magic"] + ["dev"] * any(y["of"] == "dev" for y in all_)
        d["looks"] = {**(d.get("looks") or {}), **{k: x["id"] for k in for_}, "sound": bool(sound), "movie": bool(movie)}
        d["setup_done"] = {**(d.get("setup_done") or {}), **{{"magic": "look", "dev": "look_dev"}[k]: True for k in for_}}
        if mode in ("magic", "dev"):          # Magic or Developer was chosen here: the app opens in it and doesn't ask again
            d["looks"]["mode"], d["setup_done"]["mode"] = mode, True
        if tone in ("dark", "light"):          #
            d["theme"] = tone
        conf.write(p, json.dumps(d, indent=1, ensure_ascii=False))

    def drive(self, where):
        """The drive for models, remembered: a download that was closed halfway goes on there."""
        if (where or None) != self.cfg["setup"].get("drive"):
            self.cfg["setup"]["drive"] = where or None
            conf.save(self.cfg)

    def act(self, a, b=None):
        """Every button and every wish of the guide goes through here. If it can't be saved, everything here is as before too."""
        free = not self.job
        was = copy.deepcopy(self.cfg), self.step, self.home
        try:
            return self._act(a, b)
        except OSError:
            if free and not self.job:
                self.cfg, self.step, self.home = was
            raise

    def _act(self, a, b=None):
        b = b or {}
        i = conf.STEPS.index(self.step)
        if a == "stop":
            self.stop_job.set()
            return True
        if a == "heard":             # the person has read what was moved
            self.cfg["setup"].pop("told", None)
            conf.save(self.cfg)
            return True
        if a == "creations":         # where the person's own things will be. Nothing is made before the setup is finished
            import creations
            p, why = ("", "") if self.cfg["setup"]["done"] else creations.check(b.get("path"), conf.ROOT)
            self.ended["creations"] = {"ok": False, "text": why} if why else None
            if p:
                self.cfg["creations"] = p; conf.save(self.cfg)
            return bool(p)
        if a == "pick":              # a look is chosen, not finished yet: remembered in case the window is closed now
            if b.get("look") not in [x["id"] for x in self.looks()]:
                return False
            self.cfg["setup"]["look"] = {"look": b["look"], "sound": bool(b.get("sound", True)), "movie": bool(b.get("movie", True)), "mode": b.get("mode") if b.get("mode") in ("magic", "dev") else None, "tone": b.get("tone") if b.get("tone") in ("dark", "light") else None}
            conf.save(self.cfg)
            return True
        if self.job:
            return False
        self.home = False
        if a in ("next", "skip", "back", "step") and self.easy:          # from here on the person chooses
            self.easy = self.cfg["setup"]["easy"] = False
        if a == "scan_again":
            return self.start_scan()
        if a in ("next", "skip") and i < len(conf.STEPS) - 1:
            if self.step not in self.cfg["setup"]["steps"]:
                self.cfg["setup"]["steps"].append(self.step)
            if self.step == "tools":
                for t, p in self.tools.items():
                    if self.cfg["tools"].get(t) is None and a == "next":
                        self.cfg["tools"][t] = p
            self.report.add("Step \"%s\"" % self.step, None if a == "skip" else True, None, "left out by the person" if a == "skip" else "")
            conf.save(self.cfg)
            self.step = conf.STEPS[i + 1]
        elif a == "back" and i:
            self.step = conf.STEPS[i - 1]
        elif a == "step" and b.get("step") in conf.STEPS:
            self.step = b["step"]
        elif a == "test_engine":
            p = b.get("path") or (self.engines[0] if self.engines else None)
            return p in self.engines and self.start_job("engine", "Trying the engine", lambda: self.use_engine(p))
        elif a == "test_model":
            return b.get("id") in self.models and self.start_job("model", "Getting ready", lambda: {**self.try_model(b["id"]), "id": b["id"]})
        elif a == "download":
            o = next((o for o in self.offers if o["name"] == b.get("name")), None)
            if "where" in b:
                self.drive(b["where"])
            return bool(o) and self.start_job("engine" if o["kind"] == "engine" else "model", "Getting ready", lambda: self.bring(o, self.cfg["setup"].get("drive"), o.get("folder") if b.get("copy") else None))
        elif a == "best":
            if b.get("id") not in self.models and not any(o["name"] == b.get("name") and o["kind"] == "model" for o in self.offers):
                return False
            if b.get("all"):
                self.easy, self.step = True, "look"
                self.cfg["setup"]["easy"] = True
                conf.save(self.cfg)
                return self.start_job("model", "Getting ready", lambda: self.all_of_it(b))
            return self.start_job("model", "Getting ready", lambda: self.go(b))
        elif a == "web":
            self.cfg["setup"]["web"] = not self.cfg["setup"].get("web", True)
            self.cfg["setup"]["web_later"] = False
            conf.save(self.cfg)
        elif a == "where":
            self.drive(b.get("where"))
        elif a == "folder":
            return self.start_job("folder", "Looking there", lambda: self.folder(str(b.get("path", ""))))
        elif a == "tool":
            self.ended["tool"] = {**self.set_tool(b.get("name"), b.get("path")), "id": b.get("name")}
        elif a == "open":            # nothing to change: just KryoSuite
            return self.cfg["setup"]["done"]
        elif a == "finish":
            return self.finish(b.get("look"), b.get("sound", True), b.get("movie", True), b.get("mode"), b.get("tone"))
        else:
            return False
        return True

    def finish(self, look=None, sound=False, movie=False, mode=None, tone=None):
        """look None = the person chooses later: then the app asks at its first start."""
        if look is not None and len(self.looks()) > 1:          # one look only: nothing was chosen
            self.keep_look(look, sound, movie, mode, tone)
        self.report.add("A look", None if look is None else True, None, "later, the app asks" if look is None else "")
        first = not self.cfg["setup"]["done"]
        engine = os.path.join(self.cfg["home"], "engine_start.py")
        if not first and self.had != self.uses() and os.path.isfile(engine):         # KryoSuite may be open meanwhile; its engine reads the list of models only at its start
            subprocess.Popen([sys.executable, "-I", engine, "--restart"], creationflags=0x08000000, cwd=os.path.dirname(engine), stdin=subprocess.DEVNULL, env={k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
            self.had = self.uses()
        if first:
            conf.ports(self.cfg, self.port)
        self.cfg["model_dirs"] = self.cfg["model_dirs"] or [os.path.join(conf.ROOT, "models")]      # the app needs one place to look
        if first:
            import creations
            self.cfg["creations"] = self.cfg.get("creations") or creations.default(conf.ROOT)
            try: os.makedirs(self.cfg["creations"], exist_ok=True)
            except OSError:          # the chosen drive was unplugged meanwhile
                self.cfg["creations"] = creations.default(conf.ROOT); os.makedirs(self.cfg["creations"], exist_ok=True)
        for k in ("data", "logs", "output"):
            os.makedirs(self.cfg[k], exist_ok=True)
        if not os.path.exists(self.cfg["models_ini"]):
            conf.write(self.cfg["models_ini"], "# No model yet. Run the setup again to add one.\n")
        self.cfg["setup"] = {**self.cfg["setup"], "done": True, "steps": list(conf.STEPS)}
        self.cfg["setup"].pop("look", None)
        self.home = True
        conf.save(self.cfg)
        self.report.add("Setup finished", True, None, "%d model(s) ready, engine: %s" % (sum(m["state"] == "ok" for m in self.models.values()), "yes" if self.cfg["engine_exe"] else "no"))
        return True

    # ---------------- what the page shows
    def view(self):
        self.seen = time.time()
        if get.NOTES:                # kept until the person has read it, also if the window is closed now
            self.cfg["setup"]["told"] = " ".join([self.cfg["setup"].get("told") or ""] + [get.NOTES.pop(0) for _ in range(len(get.NOTES))]).strip()
            try:
                conf.save(self.cfg)
            except OSError:
                pass
        v = {"told": self.cfg["setup"].get("told"), "step": self.step, "steps": [{"id": s, "done": s in self.cfg["setup"]["steps"]} for s in conf.STEPS], "done": self.cfg["setup"]["done"], "job": self.job and {k: self.job[k] for k in ("kind", "text", "done", "total")}, "ended": self.ended,
             "guide": self.guide_on, "say": self.say, "point": self.point, "ask_folder": self.ask_folder, "pc": None, "creations": self.made_in()}
        if self.pc:
            w, drives = pc.words(self.pc), self.pc["drives"]
            d = self.disks.get(os.path.splitdrive(conf.ROOT)[0].upper())
            v["pc"] = {**w, "disk": ("Fast enough (%s)" if d >= rules.SSD_OK else "Slow (%s), so a model takes longer to load") % sizes.pace(d * 1e6) if d else None, "nvidia": bool(self.pc["cards"]), "vc": self.pc["vc"], "old_driver": bool(self.pc["driver"] and float(re.match(r"\d+", self.pc["driver"])[0]) < 528), "windows": self.pc["windows"]}
            v["place"] = self.cfg["setup"].get("drive") or ""
            v["places"] = [{"where": "", "text": "KryoSuite's own folder (%s free)" % gb(pc.free_bytes(conf.ROOT))}] + [{"where": x["path"], "text": "Drive %s (%s free)" % (x["path"][:2], sizes.said(x["free_gb"] * sizes.GB))} for x in drives if not x["usb"]]
        if self.found is not None:
            order = sorted(self.models.values(), key=lambda m: (m["state"] == "ok", rules.rank(m["plan"], m["shape"])), reverse=True)
            order = [m for m in order if m["state"] == "ok"] + rules.order([m for m in order if m["state"] != "ok"], lambda m: m["plan"])
            best = next((m["id"] for m in order if m["state"] == "new" and m["plan"]["good"]), None) if not any(m["state"] == "ok" for m in order) else None
            kept = {os.path.normcase(y.get("model", "")): y for y in self.saved().values()} if any(m["state"] == "ok" for m in order) else {}
            v["models"] = [{"id": m["id"], "name": m["name"], "size": gb(m["m"]["bytes"]), "where": os.path.dirname(m["m"]["path"]), "fit": m["plan"]["fit"], "good": m["plan"]["good"], "why": self.why(m, kept), "state": m["state"], "note": m["note"], "best": m["id"] == best} for m in order]
            for m, t in zip(v["models"], titles([(m["name"], m["m"]["bytes"]) for m in order])):
                m["title"] = t
            v["broken"] = [os.path.basename(b["path"]) + (" isn't complete. Wait until it has arrived, or download it again." if "end of the file" in b["why"] else " can't be used: %s." % b["why"]) for b in self.found["broken"]]
            v["all"] = self.found["all"]
            a = self.advice()
            if a:                                                    # one rule for "best", wherever it is written
                for m in v["models"]:
                    m["best"] = m["state"] == "new" and m["id"] == a["have"]
            picked = self.pick_offers()
            v["advice"] = self.advice()
            picked += self.others(picked)
            v["offers"] = [{**self.show(o), "warn": o.get("warn"), "title": t} for o, t in zip(picked, titles([(o["name"], o["files"][0]["bytes"]) for o in picked]))]
            main = next((i for i, o in enumerate(v["offers"]) if o["begun"]), 0)          # what was begun comes first, else what fits best
            of = self.group(v["offers"][main]["name"]) if v["offers"] else None
            for i, o in enumerate(v["offers"]):
                o.update(best=i == 0, more=self.group(o["name"]) != of)
            e, o = self.engine, self.engine_offer()
            v["engine"] = {"ok": bool(e and e["ok"]), "why": e and e["why"], "build": e and e["build"], "found": [{"path": p, "where": os.path.dirname(p), "folder": self.called(p), "version": self.version(p), "why": self.tried.get(p), "used": bool(e and e["ok"] and os.path.normcase(e["path"]) == os.path.normcase(p))} for p in sorted(self.engines, key=lambda p: p in self.tried)], "offer": self.show(o) if o else None}
            v["later"] = self.web().later()
            v["tools"] = [{"id": t, "name": TOOL_TEXT[t][0], "about": TOOL_TEXT[t][1], "path": self.cfg["tools"].get(t) or self.tools.get(t)} for t in TOOL_TEXT]
        v["home"] = self.home and not self.point and bool(self.found is not None and self.engine and self.engine["ok"] and any(m["state"] == "ok" for m in self.models.values()))
        v["looks"], v["easy"] = self.looks(), self.easy
        now = self.cfg["setup"].get("look"); v["tone"] = (now.get("tone") if isinstance(now, dict) else None) or ("light" if self.app_settings(0.5)[1].get("theme") == "light" else "dark")
        if self.step == "look":
            kept = self.app_settings(0.5)[1].get("looks") or {}          # held = the page says so: a guessed look would be saved with Finish
            v["look"] = next((x["id"] for x in v["looks"][1:] if x["id"] == kept.get(x["of"])), v["looks"][0]["id"])
            v["sound"], v["movie"] = (bool(kept.get(k, not self.cfg["setup"]["done"])) for k in ("sound", "movie"))          # on, until somebody turns them off in KryoSuite
            now = self.cfg["setup"].get("look")
            v["mode"] = None if self.cfg["setup"]["done"] or not any(x["of"] == "dev" for x in v["looks"]) else (now.get("mode") if isinstance(now, dict) else None) or "magic"
            v["picked"] = isinstance(now, dict)
            if isinstance(now, dict) and now.get("look") in [x["id"] for x in v["looks"]]:
                v.update(look=now["look"], sound=bool(now.get("sound")), movie=bool(now.get("movie")))
        return v

    def group(self, name):
        o = next(o for o in self.offers if o["name"] == name)
        return o.get("of") or name

    def saved(self):
        """models.ini for the page, which asks all the time: while another program holds it, what was read last."""
        try:
            self.last_ini = conf.ini(self.cfg["models_ini"], 0)
        except conf.Busy:
            pass
        return self.last_ini

    def why(self, m, kept):
        """The sentence of the plan. For a model that is ready the length of a chat comes from its saved settings: after a safer try they are other ones."""
        n = kept.get(os.path.normcase(m["m"]["path"]), {}).get("ctx-size", "") if m["state"] == "ok" else ""
        return re.sub(r"(One chat can hold )about \d+ pages", lambda k: k[1] + rules.pages(int(n)), m["plan"]["why"]) if n.isdigit() and int(n) else m["plan"]["why"]

    def called(self, p):
        """The folder a person knows an engine by: not "bin" or "Release"."""
        d = os.path.dirname(p)
        while os.path.basename(d).lower() in ("bin", "release", "build", "server") and os.path.basename(os.path.dirname(d)):
            d = os.path.dirname(d)
        return os.path.basename(d) or d

    def version(self, p):
        """What tells two found engines apart, without starting them."""
        m = re.search(r"(?<![a-z0-9])b(\d{4,6})(?!\d)", p, re.I)
        n = self.builds.get(p) or m and m[1]
        try:
            return "version %s" % n if n else time.strftime("from %d %b %Y", time.localtime(os.path.getmtime(p)))
        except OSError:
            return ""

    def show(self, o):
        engine = o["kind"] == "engine"
        place, got = self.begun(o)
        place = place or self.folder_for(o, self.cfg["setup"].get("drive")) + (".zip" if engine else "")
        left, need, free = get.room(o["files"], place, engine)
        total = sum(f["bytes"] for f in o["files"])
        return {"need": gb(need), "got": gb(got) if got else None, "there": os.path.splitdrive(place)[0], "time": ("Takes about %s at the speed measured before." % took(left / self.speed) if self.speed else "About %s, depending on your internet." % span(left / 11e6, left / 2.8e6)).replace("about less", "less").replace("About less", "Less"), "name": o["name"], "source": o["source"], "license": o["license"], "size": gb(total), "left": gb(left), "begun": left < total, "all": not left, "short": gb(need - free) if need > free else None, "free": gb(free), "room": need <= free, "why": o.get("plan", {}).get("why"), "copy": o.get("folder"), "uncensored": o.get("uncensored", False), "second": o.get("second", False), "model": o["kind"] == "model"}


def folders(p):
    """For the folder chooser on the page: only names of folders."""
    if not p:
        home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
        return {"path": "", "up": None, "dirs": [{"name": n, "path": x} for n, x in [("Downloads", os.path.join(home, "Downloads")), ("Documents", os.path.join(home, "Documents")), ("Desktop", os.path.join(home, "Desktop"))] if os.path.isdir(x)] +
                [{"name": "Drive %s%s" % (d["path"][:2], " (USB)" if d["usb"] else ""), "path": d["path"]} for d in pc.drives()]}
    p = os.path.abspath(p)
    up = os.path.dirname(p)
    c = find.choices(p)
    return {"path": p, "up": up if up != p else "", "dirs": c["dirs"][:500], "note": c["note"]}


def serve(w, port, open_app=None, mode=""):
    """The page is only handed out with the key in its address (server.url): other people signed in on this PC can reach the port too. The window can't bring a key: /next is for it alone (own_window.is_window).
    mode: own = in KryoSuite's own window, the app follows in the same one; in = inside the window of KryoSuite, which is open already"""
    token, key = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    same = lambda a, b: secrets.compare_digest(a.encode(), b.encode())
    hosts = {"127.0.0.1:%d" % port, "localhost:%d" % port}

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def out(self, body, kind="application/json", code=200):
            b = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                         ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.headers.get("Host") not in hosts:
                return self.out({"error": "no"}, code=403)
            path, _, q = self.path.partition("?")
            if path in ("/", "/hello", "/report", "/show") and not same(q, "k=" + key):
                return self.out("Please open the setup of KryoSuite from the Start menu.", "text/plain", 403)
            if path == "/next" and mode == "own" and not own_window.is_window(self, w.cfg):
                return self.out("<meta http-equiv=refresh content=2>This page is for KryoSuite's own window. Please open KryoSuite from the Start menu.", "text/html", 403)
            if path == "/" or path == "/next" and mode == "own":
                w.seen, w.page, w.left = time.time(), time.time(), False
                with open(os.path.join(HERE, "wizard.html"), encoding="utf-8") as f:
                    return self.out(f.read().replace("@TOKEN@", token).replace("@KEY@", key).replace("@MODE@", mode).replace("@READ@", w.easy_to_read()), "text/html")
            if path == "/show":             # the Start menu was clicked again
                s.show.set()
                return self.out({"ok": True})
            if path == "/api/hello" and mode == "own":          # KryoSuite.exe: is it really the setup? Says nothing else; KEY: own_window.HELLO
                return self.out(own_window.hello(q[2:] if q.startswith("n=") else "", port), "text/plain")
            if path == "/hello":
                return self.out({"kryosuite-setup": True})
            if path == "/readme":           # the readme inside, a page without any key or number of this PC
                try:
                    with open(os.path.join(w.cfg["home"], "web", "readme.html"), encoding="utf-8") as f:
                        return self.out(f.read(), "text/html")
                except OSError:
                    return self.out("The readme isn't there. Please run the setup again.", "text/plain", 404)
            if path == "/report":
                return self.out(w.report.text(), "text/plain")
            if self.path == "/logo.svg":
                try:
                    with open(os.path.join(w.cfg["home"], "web", "kryosuite.svg"), "rb") as f:
                        return self.out(f.read(), "image/svg+xml")
                except OSError:
                    pass
            self.out({"error": "not here"}, code=404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(min(n, 65536))
            if self.headers.get("Host") not in hosts or not same(self.headers.get("X-Kryo", ""), token) or n > 65536:
                return self.out({"error": "no"}, code=403)
            try:
                b = json.loads(raw or b"{}")
                w.page = time.time()
                if self.path == "/left":
                    w.left = True
                    if b.get("stop"):
                        w.stop_job.set()
                    return self.out({"ok": True})
                if self.path == "/state":
                    w.left = w.left and mode == "in"          # the page speaks: it is there after all
                    return self.out(w.view())
                if self.path == "/folders":
                    return self.out(folders(str(b.get("path") or "")))
                if self.path == "/tell":                # the yellow button; only Send leaves this PC
                    import told
                    return self.out(told.press(w, b))
                if self.path == "/talk":
                    w.talk(str(b.get("said", "")))
                elif self.path == "/do":
                    w.say = w.point = None
                    ok = w.act(str(b.get("action")), b)
                    if ok and b.get("action") in ("finish", "open") and open_app:
                        w.opened = open_app(w.cfg)
                    if ok and b.get("action") in ("finish", "open") and mode == "own":
                        s.finished.set()
                        return self.out({**w.view(), "did": True, "opened": getattr(w, "opened", None), "hand": s.hand})
                    return self.out({**w.view(), "did": bool(ok), "opened": getattr(w, "opened", None)})
                self.out(w.view())
            except (ValueError, KeyError, AttributeError, TypeError):
                self.out({"error": "not understood"}, code=400)
            except OSError as e:
                full = getattr(e, "winerror", 0) in (39, 112) or e.errno == 28
                self.out({"error": str(e) if isinstance(e, conf.Busy) else "The drive is full, so it couldn't be saved. Make some room and try again." if full else "It couldn't be saved in KryoSuite's folder."}, code=500)

    class S(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = False

        def handle_error(self, *a):
            pass

        def process_request(self, line, who):
            self.lines.add(line)
            super().process_request(line, who)

        def shutdown_request(self, line):
            self.lines.discard(line)
            super().shutdown_request(line)

        def let_go(self):
            """The port is free for KryoSuite: also of the lines the page keeps open."""
            self.shutdown()
            self.server_close()
            for x in list(self.lines):
                self.shutdown_request(x)
    s = S(("127.0.0.1", port), H)
    s.lines = set()
    s.show, s.finished, s.key, s.token, s.hand = threading.Event(), threading.Event(), key, token, secrets.token_hex(32)
    s.url = "http://127.0.0.1:%d/?k=%s" % (port, key)
    return s


def opened(note, wait):
    """The address of a setup that is already running for this folder, or None."""
    end = time.time() + wait
    while True:
        try:
            with open(note) as f:
                url = re.fullmatch(r"http://127\.0\.0\.1:\d+/\?k=[\w-]+", f.read().strip())[0]
            trial._http(url.replace("/?", "/hello?"), wait=2)["kryosuite-setup"]
            return url
        except (OSError, ValueError, KeyError, TypeError):
            if time.time() > end:
                return None
            time.sleep(0.2)


def main(open_app=None, show=True, first=8300, **k):
    """Runs until its window has been closed, or until KryoSuite has taken over in it. show False: only the page, for tests."""
    cfg = conf.load()
    # the address with its key: in this person's own temporary folder, because KryoSuite's folder can be one that others may read
    mark = "kryosuite-setup-" + hashlib.sha256(os.path.normcase(conf.ROOT).encode()).hexdigest()[:16]
    note = os.path.join(tempfile.gettempdir(), mark + ".txt")
    lock = ctypes.WinDLL("kernel32", use_last_error=True)
    lock.CreateMutexW.restype = ctypes.c_void_p
    held = lock.CreateMutexW(None, False, mark)                     # one setup for this folder: a second click comes while the first is still starting
    if ctypes.get_last_error() == 183:
        lock.CloseHandle(ctypes.c_void_p(held))
        url = opened(note, 20)
        try:
            return bool(url and show and trial._http(url.replace("/?", "/show?"), wait=5)["ok"])
        except (OSError, ValueError, KeyError, TypeError):
            return False
    w = s = None
    try:
        app = own_window.app_runs(cfg) if show else None
        web = bool(show and not app and not own_window.program(cfg))          # a virus scanner took the window file: the setup goes on in the browser
        if show and not app and not web and not own_window.ready(cfg):
            return False
        w = Wizard(first_port=first, **k)
        if show and not app and not web:           # the setup stands in for the app, on its port
            if not w.cfg["setup"]["done"]:
                conf.ports(w.cfg)
            port, mode = conf.free_port(w.cfg["ports"]["app"]), "own"
            if not w.cfg["setup"]["done"]:
                w.cfg["ports"]["app"] = w.port = port
        else:
            if web and not w.cfg["setup"]["done"]:
                conf.ports(w.cfg)
            port, mode = conf.free_port(first), "in" if app else ""
        s = serve(w, port, None if show and not web else open_app, mode)
        try:
            conf.write(note, s.url)
        except OSError:
            pass
        threading.Thread(target=s.serve_forever, daemon=True).start()
        if not show:
            idle, last = 0, w.seen
            while idle < GONE:                       # counts seconds this program was awake; asleep ones don't count, and never during a download or a test
                time.sleep(1)
                idle, last = 0 if w.job or w.seen != last else idle + 1, w.seen
        elif app:
            inside_app(w, s, port, app)
        else:
            in_browser(w, s) if web else alone(w, s, port)
    except KeyboardInterrupt:
        pass
    finally:
        if w:
            w.stop_job.set()
            if w.guide:
                w.guide.stop()
        try:
            os.remove(note)
        except OSError:
            pass
        if s:
            if s.finished.is_set():
                time.sleep(0.7)                       # the page gets its answer
            s.let_go()
            if mode == "own" and s.finished.is_set():
                own_window.hand_over(w.cfg, port, s.hand)
            elif mode == "own":
                own_window.stand_in(w.cfg, port, False)
        lock.CloseHandle(ctypes.c_void_p(held))
        if w and w.start_anew:                                 # only now: before, it would take us for the running setup
            subprocess.Popen([sys.executable, os.path.join(HERE, "start.py"), "--setup"], creationflags=0x08000000, env=own_window.clean_env(), stdin=subprocess.DEVNULL)


def busy(w):
    """What is going on that is worth a question when the window is closed. A search is not."""
    j = w.job
    return None if not j or j["kind"] in ("scan", "folder") else "getting what you chose" if j["total"] else "trying it out"


def in_browser(w, s):
    """The setup in the person's browser. Ends when its page has been closed and nothing has to go on, or when KryoSuite is open."""
    hidden, quiet, seen, asked = False, 0, None, True          # quiet counts seconds this program was awake: a sleeping PC doesn't count
    while True:
        if asked or s.show.is_set():                           # the start, or the Start menu was clicked again
            alive = seen is not None and not w.left and quiet < 70 and not hidden
            s.show.clear(); hidden = asked = False; quiet = 0
            if not alive:
                w.left, seen = False, w.page
            if not own_window.show_page(w.cfg, s.url, alive):
                if own_window.no_browser():
                    asked = True
                    continue
                return stopped(w)
        time.sleep(1)
        if w.page != seen and not w.left:
            quiet, seen = 0, w.page
        else:
            quiet += 1
        if getattr(w, "opened", None) and quiet > 12:          # KryoSuite is open and the page has said goodbye
            return
        if hidden:
            if not w.job:
                return
        elif not w.page and quiet > 60:                  # it never came up
            if own_window.no_browser():
                asked = True
                continue
            return stopped(w)
        elif w.left and quiet > 4 or quiet > GONE:             # closed, not only loaded again
            what = own_window.ask_closed(busy(w))
            if what == "stop":
                return stopped(w)
            hidden, asked, w.left = what == "keep", what == "open", True


def alone(w, s, port):
    """The setup in KryoSuite's own window. Ends when the window is closed and nothing has to go on, or when KryoSuite follows in it."""
    own_window.stand_in(w.cfg, port)
    hidden, since, seen = False, 0, w.page                # hidden: goes on without a window
    while not s.finished.is_set():
        if s.show.is_set() or not since:
            s.show.clear()
            hidden, since, seen = False, time.time(), w.page
            own_window.start(w.cfg)
        s.finished.wait(1)
        here = bool(own_window.windows(w.cfg))
        if not here and not own_window.program(w.cfg) and not s.finished.is_set() and not (hidden and w.job and not s.show.is_set()):          # taken away while the setup was open: it comes up again in the browser
            w.start_anew = True
            return stopped(w)
        if hidden and here and w.page > since:            # opened again with KryoSuite's own icon
            hidden = False
        if hidden:
            if not w.job:
                return
        elif not here and w.page != seen:                 # it was there and was closed
            s.finished.wait(1)
            if s.finished.is_set() or own_window.windows(w.cfg):
                continue
            what = own_window.ask_closed(busy(w))
            if what == "stop":
                return stopped(w)
            hidden, since = what == "keep", time.time()
            if not hidden:
                s.show.set()
        elif w.page == seen and time.time() - since > (15 if not here else 60):          # it didn't come up
            if w.job and busy(w) or own_window.no_window():
                since = 0
            else:
                return own_window.close(w.cfg)


def inside_app(w, s, port, app):
    """KryoSuite is open: its page shows the setup inside the same window."""
    show, hidden, had, off, since, seen, late, ever = True, False, False, 0, time.time(), w.page, False, False
    while True:
        r = own_window.tell_app(app, port, s, show)
        off, ever = 0 if r else off + 1, ever or bool(r)
        if off > 5 and not ever:                          # another person's, or one from before an update that doesn't know the setup yet
            if own_window.cant_show():
                off, show = 0, True
                if own_window.app_runs(w.cfg):
                    continue
                w.start_anew = True                            # it was closed as we asked: the setup has the window to itself
            return stopped(w)
        if show:
            since, seen, late = time.time(), w.page, False
        if r and seen == w.page and not hidden and not late and (not r.get("open") or time.time() - since > 5):      # only the small sign next to the clock is there: its window opens, and finds the setup
            late = own_window.start(w.cfg, False) or own_window.open_kryosuite(w.cfg)
        show = False
        time.sleep(1)
        here = bool(own_window.windows(w.cfg))
        if s.show.is_set():
            s.show.clear()
            show, hidden, w.left, since, seen = True, False, False, time.time(), w.page
        elif hidden:
            if not w.job:
                return
        elif w.left or off > 5 or had and not here or time.time() - max(w.page, since) > GONE:
            if w.left:                                    # the page has asked already
                hidden = True
                continue
            what = own_window.ask_closed(busy(w)) if w.page != seen else "stop"
            if what == "stop":
                return stopped(w)
            hidden, show = what == "keep", what == "open"
            since, had = time.time(), False
            if show and off > 5:                          # KryoSuite itself was ended meanwhile
                w.start_anew = True
                return
        had = here and w.page != seen


def stopped(w):
    w.stop_job.set()
    end = time.time() + 20
    while w.job and time.time() < end:
        time.sleep(0.1)
