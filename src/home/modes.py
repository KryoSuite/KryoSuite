# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# modes.py - Work and Desk for any PC, whatever cards it has. Only on PCs that got KryoSuite as a package; the first install keeps its own scripts.
#   Work = the settings the setup worked out and tried on this PC (it takes what the cards have, except what Windows needs).
#   Desk = the same models with less: on a card without a screen, or on half of the card, or on the processor with half of its cores; a smaller model when the usual one is too big for that.
# Only lines in KryoSuite's own model list change. Each changed line is kept in data\modes.json and comes back exactly as it was; a line somebody changed meanwhile stays as it is.
# Sizes come from the setup's own rules (rules.py, gguf.py, pc.py), from this PC's measured hardware and from the model files. No system setting, no other program is touched.
import anycard
import json, os, re, subprocess, sys, threading, time
import places

K = None                    # home_server, set by start()
SHARES = (0.5, 0.35)        # part of a card that stays free in Desk; the second one only when the model doesn't run well in the first
LIGHT, WEAK = 10 << 30, 3 << 29       # Sidekick: a model up to 10 GB is a light one; below 1.5 GB it answers, but knows little, so it is taken only when nothing better is there
SMALL = ("game", "desk")    # these two leave room for other programs
SLOW = 5                    # word parts a second: slower than that is no help to anybody
WAIT = 1800                 # seconds to wait for an answer that is being written
LOAD = 900                  # seconds a model may take to load
DROP = ("n-gpu-layers", "gpu-layers", "ngl", "tensor-split", "override-tensor", "n-cpu-moe", "cpu-moe", "main-gpu")      # set by hand they would overrule the smaller share
NAME = {"work": "AI", "desk": "Shared", "game": "Sidekick"}      # what people see
NOT_YET = "KryoSuite is still looking at this PC. Try again in a moment."
NO_MODEL = "There is no model on this PC yet, so there is nothing to switch."
ONE_WAY = "Your PC runs the AI the same way for work and for everything else, so there is nothing to switch."
SAY = {"work": "The AI may use as much of the graphics card and memory as it can make good use of. Your other programs keep running, but heavy ones can get slow.",
       "work_less": "The AI may use as much of the processor and memory as it can make good use of. Your other programs keep running, but heavy ones can get slow.",
       "other": "The AI moves to the graphics card without a screen. The one with your screen stays free for your other programs.",
       "share": "The AI leaves a big part of the graphics card free for your other programs. Answers can be slower.",
       "processor": "The AI leaves the graphics card free and runs on the processor and in normal memory. Answers take longer.",
       "less": "The AI uses less of the processor, so your PC stays quick. Answers take longer."}
SIDE = "Only a small, light model is loaded. It stays in the background, whatever you're doing, and is there when you ask it something. For big jobs, take AI or Shared."
SIDE_ON = {"other": "It runs on the graphics card without a screen.", "share": "It leaves a big part of the graphics card free.", "processor": "It runs on the processor and leaves the graphics card free.", "less": "It runs on half of the processor."}
NO_SIDE = "Sidekick needs a small, light model, and there is none on this PC yet."
_mx, _busy = threading.RLock(), threading.Lock()
_v = {"sig": None, "view": {"on": False, "why": NOT_YET, "plans": {}, "pick": None, "way": None}, "at": 0.0, "runs": False}


# ---------------- what is kept
def _file():
    return os.path.join(K.DATA, "modes.json")


def kept():
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("lines"), dict) else {"mode": "work", "lines": {}}
    except (FileNotFoundError, ValueError):
        return {"mode": "work", "lines": {}}


def now():
    try:
        m = kept().get("mode")
        return m if m in SMALL else "work"
    except OSError:
        return "work"


# ---------------- models.ini, line by line: everything that isn't ours stays byte for byte
def _head(line):
    m = re.match(r"\[([^\]]+)\]", line)
    return m and m.group(1)


def _key(line):
    return None if line.lstrip()[:1] in ("#", ";", "[", "") or "=" not in line else line.split("=", 1)[0].strip()


def _value(line):
    return line.split("=", 1)[1].split(";")[0].strip()


def _span(rows, name):
    a = next((i for i, l in enumerate(rows) if _head(l) == name), None)
    if a is None:
        return None
    return a + 1, next((i for i in range(a + 1, len(rows)) if _head(rows[i])), len(rows))


def _set(rows, name, key, line):
    """Puts this line (without its end) in the place of the key's old one; None = takes it out. -> the old line or None"""
    a, b = _span(rows, name)
    nl = "\r\n" if rows[a - 1].endswith("\r\n") else "\n"
    i = next((i for i in range(a, b) if _key(rows[i]) == key), None)
    if i is not None:
        old = rows[i].rstrip("\r\n")
        rows[i:i + 1] = [] if line is None else [line + rows[i][len(old):]]
        return old
    if line is not None:
        at = max([a] + [i + 1 for i in range(a, b) if _key(rows[i])])
        if not rows[at - 1].endswith("\n"):
            rows[at - 1] += nl
        rows.insert(at, line + nl)
    return None


def _sections(text):
    out, name = {}, None
    for l in text.splitlines():
        if _head(l):
            name = _head(l)
            out.setdefault(name, {})
        elif name and _key(l):
            if _key(l) != "ctx-size" or str(_value(l)).isdigit():          # a word there is no size
                out[name][_key(l)] = _value(l)
    return out


def give_back(text, lines):
    """The list as it was before Desk. -> (text, what belongs to models that are not in the list right now)"""
    rows, left = text.splitlines(True), {}
    for name, keys in lines.items():
        if not _span(rows, name):
            left[name] = keys               # put away for now: its lines come back when it does
            continue
        have = _sections("".join(rows))[name]
        for key, (old, ours) in keys.items():
            if have.get(key) == ours:       # else somebody changed it meanwhile: theirs counts
                _set(rows, name, key, old)
    return "".join(rows), left


def make_small(text, plans):
    """-> (text for Desk, {model: {key: [the line before, our value]}})"""
    rows, lines = text.splitlines(True), {}
    for name, p in plans.items():
        if p and _span(rows, name):
            have = _sections("".join(rows))[name]
            for key, value in p["set"].items():
                if have.get(key) != value:
                    lines.setdefault(name, {})[key] = [_set(rows, name, key, None if value is None else "%s = %s" % (key, value)), value]
    return "".join(rows), lines


# ---------------- what is possible on this PC
def _pc_with(pc, cards):
    """The same PC, when only these cards (or parts of them) count. They keep the names the engine gave them."""
    return dict(pc, cards=cards, adapters=[], engine={"path": "", "build": None, "devices": [{k: c[k] for k in ("device", "name", "mb", "free_mb")} for c in cards]})


def ways(rules, pc):
    """[(way, pc, {device: MB that stay free on top})], the best one for the person's other programs first."""
    cards, out = rules.engine_cards(pc), []
    lit = [c for c in cards if c.get("display")]
    if lit and len(lit) < len(cards):
        out.append(("other", _pc_with(pc, [c for c in cards if not c.get("display")]), {}))
    for part in SHARES if cards else ():
        less = {c["device"]: max(0, int(c["mb"] * part) - (rules.SCREEN if c.get("display") else rules.OTHER)) for c in (lit or cards)}
        out.append(("share", _pc_with(pc, [dict(c, mb=c["mb"] - less.get(c["device"], 0), free_mb=max(0, c["free_mb"] - less.get(c["device"], 0))) for c in cards]), less))
    out.append(("processor", _pc_with(pc, []), {}))
    return out


def desk_plan(rules, pc, shape, sec, pictures=0):
    """How this model runs in Desk: {"way", "good", "fit", "speed", "plan", "set": {key: value, None = without}} or None. sec = its lines in Work."""
    least = None
    cores = max(1, pc["cpu_cores"] // 2)
    for way, small, less in ways(rules, pc):
        p = rules.plan(small, shape, pictures, None, sec.get("model"), sec.get("mmproj"))
        if p["fit"] == "no" or way != "processor" and p["fit"] == "processor":
            continue
        new, x = p["lines"], {}
        on = way != "processor"
        x["device"] = new["device"] if on else "none"
        if on:
            x["fit-target"] = ",".join(str(int(mb) + less.get(d, 0)) for d, mb in zip(new["device"].split(","), new["fit-target"].split(",")))
            for k in DROP:
                if k in sec:
                    x[k] = None
        elif "fit-target" in sec:
            x["fit-target"] = None
        for k in DROP if not on else ():
            if k in sec:
                x[k] = None
        if "split-mode" in sec or "split-mode" in new:
            x["split-mode"] = new.get("split-mode")
        num = lambda v, d: int(v) if str(v or "").isdigit() and int(v) else d
        x["ctx-size"] = str(min(int(new["ctx-size"]), num(sec.get("ctx-size"), 1 << 30)))
        x["threads"] = str(min(cores, num(sec.get("threads"), cores)))
        if "cache-ram" in sec:
            x["cache-ram"] = str(min(int(new["cache-ram"]), num(sec["cache-ram"], 0)))
        if "load-mode" in sec:
            x["load-mode"] = new["load-mode"]
        if sec.get("mmproj") and (new.get("mmproj-offload") == "false" or "mmproj" not in new):      # it still sees pictures, only the card isn't used for that
            x["mmproj-offload"] = "false"
            if sec.get("image-min-tokens") == "1024":
                x["image-min-tokens"] = None
        if "spec-type" in sec and "spec-type" not in new:
            x["spec-type"] = x["spec-draft-n-max"] = None
        out = {"way": way, "fit": p["fit"], "speed": p["speed"], "good": p["good"] and (p["speed"] is None or p["speed"] >= SLOW), "plan": p, "set": {k: v for k, v in x.items() if v is not None or k in sec}}
        if out["good"]:
            return out
        if least is None or (p["speed"] or 0) > (least["speed"] or 0):
            least = out
    return least


def lighter(rules, pc, shape, sec, d, star=None):
    """Does the PC really get something back with this? Else the button would do nothing."""
    if not d:
        return False
    cards = {c["device"]: c for c in rules.engine_cards(pc)}
    dev = [x.strip() for x in str(sec.get("device") or (star or {}).get("device") or ",".join(cards)).split(",") if x.strip() in cards]
    ctx = int(sec["ctx-size"]) if str(sec.get("ctx-size")).isdigit() else 8192
    if not dev:                             # it runs on the processor in Work already
        t = sec.get("threads")
        return d["way"] == "processor" and str(t or "").isdigit() and int(t) - int(d["set"]["threads"]) >= 2
    if d["way"] == "processor":
        return True
    lit = {x for x, c in cards.items() if c.get("display")}
    if d["way"] == "other":
        return bool(lit & set(dev))
    body = lambda n: (shape["rest"] + shape["experts"]) / rules.MIB + rules._memory(shape, n)
    room = lambda cs, cut: sum(c["mb"] - (rules.SCREEN if c.get("display") else rules.OTHER) - cut.get(c["device"], 0) for c in cs)
    before = min(body(ctx), room([cards[x] for x in dev], {}))
    goal = dict(zip(d["set"]["device"].split(","), map(int, d["set"]["fit-target"].split(","))))
    after = min(body(int(d["set"]["ctx-size"])), sum(max(0, cards[x]["mb"] - mb) for x, mb in goal.items()))
    return before - after >= 1024


def choose(rules, pc, models, default, star=None):
    """models = {id: {"shape", "sec", "pictures"}} -> what the page and the switch need. One plain sentence when there is nothing to choose."""
    plans = {i: desk_plan(rules, pc, m["shape"], m["sec"], m["pictures"]) for i, m in models.items()}
    view = {"on": False, "why": ONE_WAY if models else NO_MODEL, "plans": plans, "pick": None, "way": None, "cards": bool(rules.engine_cards(pc))}
    can = [i for i, d in plans.items() if d and d["good"]]
    if not can:
        return view
    size = lambda i: models[i]["shape"]["rest"] + models[i]["shape"]["experts"]
    # (P8): without a card a model of many parts is really far slower than its plan. The quicker one comes first then; with only the slow one there, Desk still works
    quick = lambda i: plans[i]["fit"] != "processor" or (rules._v(plans[i]["plan"]) or SLOW) >= SLOW
    for pick in sorted(can, key=lambda i: (quick(i), i == default and plans[i]["fit"] != "shared", plans[i]["fit"] == "card", i == default, rules.rank(plans[i]["plan"], models[i]["shape"])), reverse=True):
        # the usual one first, nobody likes to talk to another one for no reason; but when a part of it would have to leave the card, rather a smaller one that fits
        smaller = default in models and size(default) - size(pick) >= 1 << 30        # gives room by itself
        if (smaller or default not in models or pick == default) and (smaller or lighter(rules, pc, models[pick]["shape"], models[pick]["sec"], plans[pick], star)):
            return dict(view, on=True, why="", pick=pick, way="less" if not rules.engine_cards(pc) else plans[pick]["way"])
    return view


def sidekick(rules, models, plans):
    """The model for Sidekick: the smallest light one that answers quickly enough with the room Shared leaves it. -> id or None. A very weak one only when there is no other."""
    size = lambda i: models[i]["shape"]["rest"] + models[i]["shape"]["experts"]
    can = [i for i, d in plans.items() if d and d["good"] and size(i) <= LIGHT]
    return min(can, key=lambda i: (size(i) < WEAK, size(i), i)) if can else None


def offer(rules, pc, rows):
    """No light model here: the best one of the setup's own list that fits beside other programs -> {"name", "bytes", "source", "license"} or None. Only a suggestion, nothing is fetched."""
    way, small, less = ways(rules, pc)[0]
    room = max([c["mb"] for c in rules.engine_cards(small)] or [0]) - rules.OTHER
    have = [o for o in rows if o.get("kind") == "model" and o.get("uncensored") and o.get("files") and 0 < sum(f.get("bytes") or 0 for f in o["files"]) <= LIGHT]
    size = lambda o: sum(f.get("bytes") or 0 for f in o["files"])
    fits = [o for o in have if size(o) / rules.MIB * 1.25 <= room]        # a quarter on top for the chat itself
    if not have:
        return None
    o = max(fits, key=lambda o: (o.get("score") or 0, -size(o))) if fits else min(have, key=size)
    return {"name": o["name"], "bytes": size(o), "source": o.get("source") or "", "license": o.get("license") or ""}


# ---------------- looking at the real PC
def _setup():
    """The setup's own modules (they came with the package), or None."""
    d = os.path.join(places.ROOT, "setup")
    if places.mine or not all(os.path.isfile(os.path.join(d, f)) for f in ("rules.py", "gguf.py", "pc.py")):
        return None
    if d not in sys.path:
        sys.path.append(d)
    import gguf, pc, rules
    return rules, gguf, pc


def _devices(rules, exe):
    """The cards this engine sees. It only prints its list: no model, no card memory."""
    r = subprocess.run(([sys.executable, exe] if exe.lower().endswith(".py") else [exe]) + ["--list-devices"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=240,
                       creationflags=0x08000000, env={**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID"})
    got = rules.listed(r.stdout.decode("utf-8", "replace"))
    if not r.returncode and b"vailable devices" in r.stdout:
        anycard.engine(exe, got)
        __import__("hardware").forget()   # so the bars, texts and lists use the engine's names for the cards, too
    return got


def _text():
    with open(K.INI, encoding="utf-8", newline="") as f:
        return f.read()


def _sig():
    st = lambda p: (os.stat(p).st_mtime_ns, os.stat(p).st_size) if p and os.path.exists(p) else None
    return st(K.INI), places.get("engine_exe"), st(places.get("engine_exe")), K.settings()["default_model"]


def look(text=None):
    """Measures and decides. Takes a few seconds, so never while a page waits for it."""
    tools, exe = _setup(), places.get("engine_exe")
    if not tools or not exe or not os.path.exists(exe):
        return dict(_v["view"], on=False, why=places.WORDS["modes"], plans={}, pick=None)
    rules, gguf, pc = tools
    was = kept()
    secs = _sections(give_back(_text() if text is None else text, was["lines"])[0])
    here = pc.look()
    here["engine"] = {"path": exe, "build": None, "devices": _devices(rules, exe)}
    here = getattr(pc, "without_ours", lambda p, *_: p)(here, rules.engine_cards)        # our own loaded model leaves first: same plans with and without it
    models = {}
    for i, sec in secs.items():
        if i != "*" and sec.get("model"):
            try:
                rd = sec.get("mmproj")
                models[i] = {"shape": rules.shape(gguf.read(sec["model"])), "sec": sec, "pictures": os.path.getsize(rd) if rd and os.path.exists(rd) else 0}
            except (OSError, ValueError, KeyError):         # gone, or not readable: it isn't touched
                continue
    default = was.get("default") if was.get("mode") in SMALL and was.get("default") in models else K.settings()["default_model"]
    v = choose(rules, here, models, default, secs.get("*"))
    side = sidekick(rules, models, v["plans"])
    v["side"] = {"pick": side, "way": "less" if not rules.engine_cards(here) else v["plans"][side]["way"], "weak": models[side]["shape"]["rest"] + models[side]["shape"]["experts"] < WEAK} if side else {"pick": None, "weak": False}
    if not side or v["side"]["weak"]:
        try:
            with open(os.path.join(places.ROOT, "setup", "offers.json"), encoding="utf-8") as f:
                v["side"]["offer"] = offer(rules, here, json.load(f)["offers"])
        except (OSError, ValueError, KeyError):
            v["side"]["offer"] = None
    return v


def _refresh():
    try:
        for _ in range(3):
            s = _sig()
            v = look()
            if s == _sig():
                break
        _v.update(sig=s, view=v)
    except Exception as e:
        K.log("modes: %s: %s" % (type(e).__name__, e))
        _v.update(sig=_sig(), view=dict(_v["view"], on=False, why=ONE_WAY, plans={}, pick=None))
    finally:
        _v.update(at=time.time(), runs=False)


def view():
    """What is known right now; looks again in the background when the model list, the engine or the usual model changed."""
    try:
        with _mx:
            if not _v["runs"] and not _busy.locked() and time.time() - _v["at"] > 5 and _v["sig"] != _sig():
                _v["runs"] = True
                threading.Thread(target=_refresh, daemon=True).start()
    except Exception:
        pass
    return _v["view"]


def info():
    """For the page: are there two modes here, which one is on, and what each one does."""
    v, m = view(), now()
    side = v.get("side") or {}
    on = bool(v["on"] or m in SMALL or side.get("pick") or side.get("offer"))       # whoever is in Shared or Sidekick can always go back
    say = {"work": SAY["work" if v.get("cards", True) else "work_less"], "desk": SAY.get(v["way"] or "share") + (" It switches to a smaller model for that." if m == "work" and v["pick"] and v["pick"] != K.settings()["default_model"] else "")}
    say["game"] = SIDE + (" " + SIDE_ON.get(side.get("way"), "") + (" The only small model here is a very simple one. A better one is in Add features." if side.get("weak") else "") if side.get("pick") else " " + NO_SIDE) + (" You can also talk to it." if side.get("pick") and _talks() else "")
    return {"on": on, "now": m, "why": "" if on else v["why"], "say": say, "shared": bool(v["on"] or m == "desk"), "side": {"ready": bool(side.get("pick")), "offer": side.get("offer"), "weak": K.names.label(side["pick"]) if side.get("weak") else ""}}


def _talks():
    """Voice is set up here: it can listen and speak."""
    try:
        return bool(K.can_listen() and places.tool("voice"))
    except Exception:
        return False


def light():
    """Sidekick is on: the one model that answers, whatever model a chat had before. None = not on."""
    if places.mine or now() != "game":
        return None
    p = kept().get("pick")
    return p if p and p in _sections(_text()) else None


def fit(chat):
    """Before an answer, and when a chat is shown: while Sidekick is on it uses the small model and remembers its own; afterwards it has its own again. Whatever the person picks in between stays. -> True = changed.
    One place on purpose: more than twenty parts read chat["model"]."""
    small, was = light(), chat.get("side")
    if small:
        if chat.get("model") == small:
            return False
        chat["side"] = {"own": chat.get("model"), "as": small}
        chat["model"] = small
        return True
    if not isinstance(was, dict):
        return False
    del chat["side"]
    if chat.get("model") != was.get("as"):
        return False
    chat["model"] = was.get("own")
    return True


def can(mode):
    return bool(view()["on"]) if mode == "desk" else info()["side"]["ready"] if mode == "game" else info()["on"]


# ---------------- switching
def _write(mode, plans, pick=None, only_new=False):
    """The model list and the usual model for this mode. What was there is written down first. -> did the list change"""
    with _mx:
        text, was = _text(), kept()
        plain, left = give_back(text, was["lines"])
        new, lines = make_small(plain, plans) if mode in SMALL else (plain, {})
        d = {"mode": mode, "lines": {**left, **lines}, "default": was.get("default"), "pick": was.get("pick")}
        s = K.own_settings()
        mine = s.get("default_model") or K.settings()["default_model"]
        if not only_new:
            if was.get("mode") in SMALL and was.get("pick") == mine and was.get("default"):       # nobody chose another one meanwhile
                mine = was["default"]
            d.update(default=mine if mode in SMALL else None, pick=pick if mode in SMALL else None)
        both = {n: {**was["lines"].get(n, {}), **d["lines"].get(n, {})} for n in {*was["lines"], *d["lines"]}}
        K.jsave(_file(), dict(d, lines=both))       # first the note, then the list: a power cut in between loses nothing
        if new != text:
            K.shelf._write(K.INI, new)
        K.jsave(_file(), d)
        want = pick if mode in SMALL else mine
        if not only_new and want and want != s.get("default_model") and want in _sections(new):
            K.jsave(os.path.join(K.CFG, "settings.json"), dict(s, default_model=want))
        return new != text


def tidy():
    """Before the engine starts: models that came or came back since the last switch get the lines of the mode that is on."""
    try:
        d = kept()
        if places.mine or not d["lines"] and d.get("mode") not in SMALL or _busy.locked():
            return
        if d.get("mode") not in SMALL:
            _write("work", {}, only_new=True)
        elif _v["view"]["plans"]:
            _write(d["mode"], _v["view"]["plans"], only_new=True)
    except Exception as e:
        K.log("modes: %s: %s" % (type(e).__name__, e))


def _state(mid):
    return next(((m.get("status") or {}) for m in json.loads(K.http("GET", K.ENGINE + "/models", timeout=5)).get("data", []) if m["id"] == mid), {})


def _load(mid):
    """The engine reads the list again and loads this model. True = it is ready."""
    end = time.time() + LOAD
    K.state["engine_start"] = 0
    K.engine_begin(asked=True)
    while K.engine_ready() is not True:
        if time.time() > end or K.engine_other():
            return False
        time.sleep(1)
    for m in json.loads(K.http("GET", K.ENGINE + "/models", timeout=5)).get("data", []):
        if (m.get("status") or {}).get("value") in ("loaded", "loading", "sleeping"):
            K.http("POST", K.ENGINE + "/models/unload", {"model": m["id"]}, timeout=120)
            t = time.time()
            while time.time() - t < 60 and _state(m["id"]).get("value") not in ("unloaded", None):      # its memory is really free before the next one is measured
                time.sleep(0.3)
    K.http("GET", K.ENGINE + "/models?reload=1", timeout=60)
    began, t = False, time.time()
    try:
        K.http("POST", K.ENGINE + "/models/load", {"model": mid}, timeout=60)
    except Exception:
        pass                                # the list tells what really happened
    while time.time() < end:
        st = _state(mid)
        v = st.get("value")
        if v == "loaded":
            return True
        if (began or time.time() - t > 30) and (st.get("failed") or v in ("failed", "unloaded")):
            return False
        began = began or v == "loading"
        time.sleep(0.5)
    return False


def switch(mode, source="kryosuite"):
    """(status, job number or the plain reason), like local_api.do_mode."""
    import create_api, local_api
    if mode not in ("work",) + SMALL:
        return "refused", "This PC has three priorities: AI, Shared and Sidekick."
    i = info()
    if mode == "game" and not i["side"]["ready"]:
        return "refused", NO_SIDE + " Add features has small models."
    if not i["on"] or mode == "desk" and not i["shared"]:
        return "refused", i["why"] or _v["view"]["why"] or ONE_WAY
    if create_api.GATE.making:
        return "refused", create_api.GATE.making + ". Try again when it is ready."
    if local_api.lock_blocks(source):
        return "refused", "The AI is busy with something else. Try again when it is finished."
    if not _busy.acquire(blocking=False):
        return "refused", "KryoSuite is already switching."
    try:
        jid = local_api.new_job("mode", "Switching to %s" % local_api.NAME[mode], source, stage="Getting ready")
        threading.Thread(target=_run, args=(mode, jid, local_api.update_job), daemon=True).start()
    except BaseException:
        _busy.release()
        raise
    return "started", jid


def _run(mode, jid, tell):
    import create_api
    try:
        end = time.time() + WAIT
        while K.reply_streaming():          # an answer that is being written is finished first
            if time.time() > end:
                return tell(jid, {"status": "failed", "detail": "An answer is still being written, so nothing was changed. Try again when it is finished."})
            tell(jid, {"stage": "Waiting until the answer is finished"})
            time.sleep(1)
        v = look() if mode in SMALL else _v["view"]
        if mode == "desk" and not v["on"]:
            return tell(jid, {"status": "failed", "detail": v["why"]})
        side = (v.get("side") or {}).get("pick")
        if mode == "game" and not side:
            return tell(jid, {"status": "failed", "detail": NO_SIDE})
        with create_api.Making("mode", create_api.mode_plan(mode), "Switching to %s now." % NAME[mode], None, K.state["jobs"][jid], jid, True) as mk:
            before = now()
            _write(mode, v["plans"], side if mode == "game" else v["pick"])
            ok = mk.good = _load(K.settings()["default_model"])
        if ok:
            tell(jid, {"status": "done", "stage": "ready", "progress": 1.0, "detail": "%s is on." % NAME[mode]})
        elif mode in SMALL and before == "work":
            _write("work", {})
            back = _load(K.settings()["default_model"])
            tell(jid, {"status": "failed", "detail": NAME[mode] + " didn't work this time, so KryoSuite went back to AI." + ("" if back else " The AI loads with your next question.")})
        else:
            tell(jid, {"status": "failed", "detail": "%s is set, but the AI isn't ready yet. It loads with your next question." % NAME[mode]})
        K.publish("notice", {"text": K.state["jobs"][jid].get("detail", ""), "toast": True})
    except Exception as e:
        K.log("modes: %s: %s" % (type(e).__name__, e))
        tell(jid, {"status": "failed", "detail": "That did not work. Please try again."})
    finally:
        _busy.release()
        _v["at"] = 0.0


def start(home):
    global K
    K = home
