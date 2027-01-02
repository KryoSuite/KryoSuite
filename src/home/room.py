# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# room.py - people open other programs later. Before each load of a chat model the graphics card is looked at as it is now:
#   enough room = the settings of the setup; less = a shorter chat, so the model stays on the card; far too little = it loads all the same, and one sentence says how quick it will be.
# Only lines of KryoSuite's own model list change. Each one is kept in data\room.json and comes back as soon as there is room again; a line somebody changed meanwhile stays as it is.
# Also: web search that couldn't be added during the setup is tried again (later()). Not used on the first install, whose settings are made by hand.
import json, os, threading, time
import modes, places
try:
    import gamemode
except ImportError:            # a KryoSuite without Game Mode starts all the same
    gamemode = None

K = None                    # home_server, set by start()
SHORT = 32768               # a chat shorter than this is worth a sentence
SPEC = ("spec-type", "spec-draft-n-max", "spec-draft-sampling", "spec-draft-ngl", "model-draft", "device-draft")
LATER = (1800, 7200, 43200) # seconds between the tries for web search: half an hour, two hours, then twice a day
OURS = ("cache-ram", "threads", "image-min-tokens")          # lines of the setup that depend on the day: they say nothing about who wrote the rest
AGAIN = 60                  # seconds in which the same model isn't looked at twice: meanwhile it is loading, and what fills the card is itself
_lock, _seen, _last = threading.RLock(), {}, {}
_up = {}                    # model -> the lines for a longer chat, until they are written
SEEN = 300                  # MB of working room a loaded model really took besides itself and its chat (Qwen3.5: 306 to 434). Rather too little: else it promises room that isn't there
_had = {}                   # model -> MB it could take at most on each card when it was loaded: what was free, without what its lines keep free
_as = {}                    # model -> how it was loaded: (on the card 2, partly 1, hardly 0; how long a chat may be)


def decide(rules, pc, shape, sec, pictures=0, draft=0, need=0):
    """pc as it is right now, sec = the model's lines as they are without us, need = word parts this chat has already -> {"plan", "set": {key: value, None = without}}.
    Never another card, never more than the lines say, and a line somebody set by hand stays: only what the everyday plan would say too is ours to change."""
    dev = [x.strip() for x in sec.get("device", "none").split(",")]
    cards = [c for c in rules.engine_cards(pc) if c["device"] in dev]
    if len(cards) != len(dev) or any(k in sec for k in modes.DROP):
        return {"plan": None, "set": {}}
    mine = modes._pc_with(pc, cards)
    ask = lambda **k: rules.plan(dict(rules.roomy(mine), **k), shape, pictures, None, sec.get("model"), sec.get("mmproj"), draft, sec.get("model-draft"))
    had = int(sec["ctx-size"]) if sec.get("ctx-size", "").isdigit() else 0
    usual, p = ask(engine_runs=True), ask()                     # with everyday room, and with what is in use now
    least = max(rules.TALK_LEAST, next((c for c in sorted(rules.MEMORY) if c >= need * 1.25), 0))
    if had:
        least = min(least, had)
    if p["fit"] == "card" and p["ctx"] < least:                 # rather a part beside the card than a chat of a few pages, or one that is cut, while it still writes quickly
        q = ask(talk=least)
        p = q if q["fit"] in ("card", "shared") and q["ctx"] > p["ctx"] and (q["speed"] or 0) >= rules.FLOOR else p
    if need and had and p["ctx"] < min(had, need * 1.25):       # this chat is longer than what would fit: slower, but it keeps all of its text (real try: cut to 8K, the answer was wrong)
        return {"plan": p, "set": {"ctx-size": str(least)} if least < had else {}, "full": True}
    new, old, x = p["lines"], usual["lines"], {}
    if p["fit"] not in ("card", "shared") or not old:
        return {"plan": p, "set": {}, "full": usual["fit"] in ("card", "shared")}
    more = 0 if "flash-attn" in sec else 1024                   # the setup needed its safer settings here: they keep their extra room
    room = lambda l: ",".join(str(int(n) + more) for n in l["fit-target"].split(","))
    less = p["fit"] != usual["fit"] or p["ctx"] < usual["ctx"]
    if not less and sec.get("fit-target") == room(new):
        return {"plan": p, "set": {}}
    x["fit-target"] = room(new)
    if less and had > p["ctx"]:
        x["ctx-size"] = str(p["ctx"])
    if less and sec.get("mmproj") and (new.get("mmproj-offload") == "false" or "mmproj" not in new):
        x["mmproj-offload"] = "false"
        if sec.get("image-min-tokens") == "1024":
            x["image-min-tokens"] = None
    if less and "spec-type" in sec and "spec-type" not in new:
        x.update(dict.fromkeys(SPEC))
    return {"plan": p, "set": {k: v for k, v in x.items() if sec.get(k) != v}}


def longer(rules, pc, shape, sec, pictures=0, draft=0):
    """KryoSuite counted the memory of a chat too high before 0.2.19. Are these lines exactly what it wrote then for this PC, and is there room for a longer chat? -> {key: value, None = without}, or None: then somebody changed something, and it stays."""
    before = getattr(rules, "as_before", lambda s: None)(shape)
    dev = [x.strip() for x in sec.get("device", "none").split(",")]
    cards = [c for c in rules.engine_cards(pc) if c["device"] in dev]
    if not before or len(cards) != len(dev):
        return None
    ask = lambda s, c, **k: rules.plan(dict(rules.roomy(modes._pc_with(pc, c)), **k), s, pictures, None, sec.get("model"), sec.get("mmproj"), draft, sec.get("model-draft"))
    same = lambda d: {k: str(v) for k, v in d.items() if k not in OURS}
    fits = lambda d: [int(n) for n in str(d.get("fit-target", "")).split(",") if n.strip().isdigit()]
    want, old, today = fits(sec), None, [c["mb"] - c["free_mb"] for c in cards]
    for used in (today, [0 for c in cards]):          # what was in use on the day of the setup shows in the room it kept free: from there back to that day
        for _ in range(3):
            p = ask(before, [dict(c, free_mb=c["mb"] - u) for c, u in zip(cards, used)], air=False)          # as it was planned then
            got = fits(p["lines"])
            sure = all(rules.leave_mb(dict(c, free_mb=c["mb"] - u)) - u > 512 for c, u in zip(cards, used))          # at its least that room says nothing about the day: then only what fits today counts
            if same(p["lines"]) == same(sec) and (sure or used == today):
                old = p
            if old or len(got) != len(want) or got == want:
                break
            used = [max(0, min(c["mb"], u + g - w)) for c, u, g, w in zip(cards, used, got, want)]
        if old:
            break
    new = ask(shape, cards, engine_runs=True)                   # an everyday PC, not what is open right now
    if not old or (old["fit"], new["fit"]) != ("card", "card") or new["ctx"] <= old["ctx"]:
        return None
    return {k: new["lines"].get(k) for k in ("ctx-size", "mmproj-offload") if new["lines"].get(k) != sec.get(k)}


def clearer(rules, pc, shape, sec, pictures=0, draft=0):
    """0.2.25: a model set up before KryoSuite knew that its picture reader sees too little by itself. -> {"image-min-tokens": value} when only this line is missing, or None. Nothing else is touched."""
    if not sec.get("mmproj") or "image-min-tokens" in sec or sec.get("mmproj-offload") == "false":
        return None
    dev = [x.strip() for x in sec.get("device", "none").split(",")]
    cards = [c for c in rules.engine_cards(pc) if c["device"] in dev]
    if len(cards) != len(dev):
        return None
    new = rules.plan(dict(rules.roomy(modes._pc_with(pc, cards)), engine_runs=True), shape, pictures, None, sec.get("model"), sec.get("mmproj"), draft, sec.get("model-draft"))["lines"]
    return {"image-min-tokens": new["image-min-tokens"]} if new.get("image-min-tokens") else None


def _cleared(d=None):
    """The models that got that line once: whoever takes it out again isn't asked twice."""
    p = os.path.join(K.DATA, "clearer.json")
    if d is not None:
        return K.jsave(p, d)
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _grown(d=None):
    """The models whose chat was made longer once: whatever their lines say later, it isn't done again."""
    p = os.path.join(K.DATA, "longer.json")
    if d is not None:
        return K.jsave(p, d)
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def words(rules, d, sec, better=None):
    """One plain sentence, or None when nobody needs to know."""
    p = d["plan"]
    if not p:
        return None
    if d.get("full") or p["fit"] not in ("card", "shared"):                      # hardly any room at all: it loads as it is, partly in the normal memory. Seen with a real model: 19 s instead of 2, and nobody said why
        return None if not d.get("full") else "Other programs use almost all of your graphics card right now, so answers come much slower. %s" % ("%s would fit completely." % better if better else "Closing some of them helps.")
    ctx = int(d["set"].get("ctx-size") or sec.get("ctx-size") or 0)
    if p["fit"] == "card":
        return None if ctx >= SHORT or "ctx-size" not in d["set"] else "Other programs use a lot of your graphics card right now, so one chat holds %s for now." % rules.pages(ctx)
    if (p["speed"] or 0) >= rules.GOAL:
        return None                                             # still quicker than anybody reads
    how = ": about %d words a second" % max(1, round(p["speed"] * 0.26)) if p["speed"] else ""
    return "Other programs use a lot of your graphics card right now, so answers come slower%s. %s" % (how, "%s would fit completely." % better if better else "Closing some of them helps.")


def _kept():
    for n in ("room.json", "room-copy.json"):                   # a damaged note would make the small settings permanent: there are two
        try:
            with open(os.path.join(K.DATA, n), encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                return d
        except (FileNotFoundError, ValueError):
            pass
    return {}


def _keep(d):
    for n in ("room.json", "room-copy.json"):
        K.jsave(os.path.join(K.DATA, n), d)


def _devices(rules, exe):
    """As modes._devices, but a load doesn't wait for minutes on an engine that doesn't answer."""
    out = []
    t = threading.Thread(target=lambda: out.append(modes._devices(rules, exe)), daemon=True)
    t.start()
    t.join(15)
    return out[0] if out else None


def _free_to_look(mid):
    """The state of all models when this one isn't on the card and isn't on its way there, else None."""
    status = {m["id"]: m.get("status") for m in K.models()}
    if status.get(mid) == "unknown":                            # the engine didn't tell. Its door is open: it may be loading or answering, so hands off
        try:
            K.engines.port_open(K.ENGINE)
            return None
        except OSError:
            return status
    return None if status.get(mid) in (None, "loaded", "loading") else status


def _others(rules, pc, shapes, busy, me=None):
    """A model of ours that is on the card leaves before the next one comes: what it holds isn't in use by other programs. Worked out from its size, a little too low rather than too high."""
    for mid in busy:
        sec, s = shapes.get(mid, (None, None))
        dev = [x.strip() for x in (sec or {}).get("device", "").split(",")]
        cards = [c for c in rules.engine_cards(pc) if c["device"] in dev]
        if s and cards:
            holds = (s["rest"] + s["experts"]) / rules.MIB + rules._memory(s, _as.get(mid, (0, 0))[1] or int(sec.get("ctx-size") or 0)) + (SEEN if mid == me else rules.WORK)
            for n in cards:
                part = holds * n["mb"] / sum(x["mb"] for x in cards)
                if mid == me and n["device"] in _had.get(mid, {}):
                    part = min(part, _had[mid][n["device"]])
                for c in [c for c in pc["cards"] if c["index"] == n["index"]] + [d for d in pc["engine"]["devices"] if d["device"] == n["device"]]:
                    c["free_mb"] = min(c["mb"], int(c["free_mb"] + part))
    return pc


def _size(d, sec):
    p = d["plan"]
    return ({"card": 2, "shared": 1}.get(p["fit"], 0), int(d["set"].get("ctx-size") or sec.get("ctx-size") or 0)) if p else None


def small(mid):
    """Was it loaded with less than the setup wanted, or beside the card?"""
    return mid in _kept() or _as.get(mid, (2, 0))[0] < 2


def fresh(mid):
    """It has just been taken off the card: the next load looks at the card again."""
    _last.pop(mid, None)


def bigger(mid, slow=False):
    """Would it get more room now than when it was loaded? slow = it was loaded well, but was pushed out later: then as much as before is enough, if the card has really been given back."""
    status = {m["id"]: m.get("status") for m in K.models()}
    if status.get(mid) != "loaded":
        return False
    if slow and not any(int(g.get("total") or 0) - int(g.get("used") or 0) > max(2048, 0.15 * int(g.get("total") or 0)) for g in K.gpus()):
        return False
    got = _look(mid, status, 0, True)
    new = got and _size(got[1], got[2])
    if not new:
        return False
    old = _as.get(mid) or (new[0], int((modes._sections(modes._text()).get(mid) or {}).get("ctx-size") or 0))
    return new > old or slow and new >= old


def _look(mid, status, need=0, mine=False):
    """-> (rules, decision, lines of the setup, name of a model here that fits completely) or None"""
    tools, exe = modes._setup(), places.get("engine_exe")
    if not tools or not exe or not os.path.exists(exe):
        return None
    rules, gguf, pc = tools
    if not hasattr(rules, "roomy"):
        return None
    secs = modes._sections(modes.give_back(modes._text(), _kept())[0])

    def shape(i):
        sec = secs.get(i) or {}
        p = sec.get("model")
        if not p or not os.path.isfile(p):
            return None
        k = (p, os.path.getsize(p), os.stat(p).st_mtime_ns)
        if k not in _seen:
            _seen[k] = rules.shape(gguf.read(p))
        size = lambda n: os.path.getsize(sec[n]) if sec.get(n) and os.path.isfile(sec[n]) else 0
        return sec, _seen[k], size("mmproj"), size("model-draft")
    me = shape(mid)
    if not me:
        return None
    here, devices = pc.look(), _devices(rules, exe)
    if devices is None:
        return None
    here["engine"], here["engine_runs"] = {"path": exe, "build": None, "devices": devices}, False        # asked each time: what is free on a card comes from this list
    busy = [i for i, s in status.items() if s == "loaded" and (mine or i != mid)]
    here = _others(rules, here, {i: (shape(i) or (None, None))[:2] for i in busy}, busy, mid if mine else None)
    _up.pop(mid, None)
    up = longer(rules, here, me[1], me[0], me[2], me[3]) if mid not in _grown() else None
    if mid not in _cleared():
        up = {**(up or {}), **(clearer(rules, here, me[1], me[0], me[2], me[3]) or {})} or None
    if up:
        _up[mid] = up
        me = ({k: v for k, v in {**me[0], **up}.items() if v is not None}, *me[1:])
    d, better = decide(rules, here, me[1], me[0], me[2], me[3], need), None
    if not mine:
        x, free = {**me[0], **d["set"]}, {c["device"]: c["free_mb"] for c in rules.engine_cards(here)}
        dev, keep = ([v.strip() for v in str(x.get(k) or "").split(",")] for k in ("device", "fit-target"))
        _had[mid] = {k: max(0, free[k] - int(t)) for k, t in zip(dev, keep) if k in free and t.isdigit()}
    if d["plan"] and d["plan"]["fit"] != "card":
        for i in secs:
            o = shape(i) if i not in ("*", mid) else None
            other = o and decide(rules, here, o[1], o[0], o[2], o[3])["plan"]
            if other and rules.fits(other):
                better = K.names.label(i)
                break
    return rules, d, me[0], better


def before(mid, emit=None, need=0):
    """Called before a chat model is loaded; need = word parts the chat has already. Never stops a load: if anything goes wrong here, it loads with the settings it has."""
    __import__("tune").give_way()          # 0.2.26: self-tuning leaves the cards at once
    try:
        if places.mine or not mid or K.engines.owner_of(mid) or modes.now() in modes.SMALL or modes._busy.locked():
            return
        if _free_to_look(mid) is None:                          # quick, for the usual case: it is loaded
            return
        with _lock:                                             # two may ask at once: the second one sees what the first one began
            status = _free_to_look(mid)
            if status is None or time.monotonic() - _last.get(mid, -AGAIN) < AGAIN:
                return
            got = _look(mid, status, need)
            if not got or _free_to_look(mid) is None:           # it began to load while we looked: nothing is written, nothing read again
                return
            _last[mid] = time.monotonic()
            rules, d, sec, better = got
            _as[mid] = _size(d, sec) or (2, 0)
            text, kept = modes._text(), _kept()
            plain, left = modes.give_back(text, {mid: kept.pop(mid)} if mid in kept else {})
            up = _up.pop(mid, None)
            if up:                                              # for good: this is the new setting, not one that is taken back
                was = modes._sections(plain).get(mid, {}).get("ctx-size")
                plain = modes.make_small(plain, {mid: {"set": up}})[0]
            new, lines = modes.make_small(plain, {mid: d})
            now = {**kept, **left, **lines}
            if new != text:
                _keep({**now, mid: {**_kept().get(mid, {}), **lines.get(mid, {})}} if lines or mid in _kept() else now)       # first the note, then the list: a power cut in between loses nothing
                K.shelf._write(K.INI, new)
                _keep(now)
                K.shelf._reload()
            grown, say = _grown(), words(rules, d, sec, better)
            if up and new != text and "image-min-tokens" in up:
                _cleared(sorted({*_cleared(), mid}))
            if up and new != text and "ctx-size" in up:         # written, so it is done for good
                grown[mid] = {"was": was, "now": up["ctx-size"], "said": False}
                _grown(grown)
            g = grown.get(mid) or {}
            if not say and g.get("said") is False and sec.get("ctx-size") == g["now"] and "ctx-size" not in d["set"]:          # said on the first day it is true: not while other programs make it shorter
                say = "One chat with %s can now hold %s. Before it was %s." % (K.names.label(mid), rules.pages(int(g["now"])), rules.pages(int(g["was"])))
                _grown({**grown, mid: {**g, "said": True}})
        K.log("room for %s: %s, %s changed" % (mid, d["plan"] and d["plan"]["fit"], ", ".join(d["set"]) or "nothing"))
        if say:
            emit("notice", say) if emit else K.publish("notice", {"text": say})
    except Exception as e:
        K.log("room: %s: %s" % (type(e).__name__, e))


def web_later():
    """Once: web search the setup couldn't add. -> does it still have to be tried again. Whoever said no to it (switched off, paused, removed) isn't asked again."""
    setup = places._cfg().get("setup") or {}
    if not setup.get("web_later"):
        return False
    done = lambda: places.save({"setup": {"web_later": False}})

    def note():
        try:
            with open(os.path.join(places.get("data"), "features.json"), encoding="utf-8-sig") as f:
                d = json.load(f)
            return "web-search" in d.get("on", {}), d.get("wish", {}).get("web-search")
        except (OSError, ValueError, AttributeError, TypeError):
            return False, None
    on, wish = note()
    if not on:
        if setup.get("web") is False or not (wish and (wish.get("why") or setup["web_later"] == "trying")):
            done()
            return False
        if gamemode and gamemode.on() or K.reply_streaming():
            return True
        places.save({"setup": {"web_later": "trying"}})         # KryoSuite closed in the middle of it: then it goes on next time
        K.more_ask({"do": "add", "id": "web-search"})
        while not on and (K._more["it"].job is not None if "it" in K._more else False):
            time.sleep(1)
            on, wish = note()
        on, wish = note()                                       # however long the line takes: only when it has ended it is clear whether somebody said no
    if on:
        done()
        import helpers
        helpers.sync()
        K.log("web search was added")
        return False
    if not (wish and wish.get("why")):                          # paused or removed meanwhile
        done()
        return False
    places.save({"setup": {"web_later": True}})
    return True


def later():
    time.sleep(120)
    n = 0
    while True:
        try:
            if not web_later():
                return
        except Exception as e:
            K.log("web search, later: %s: %s" % (type(e).__name__, e))
        time.sleep(LATER[min(n, len(LATER) - 1)])
        n += 1


def start(k):
    global K
    K = k
    if not places.mine:
        threading.Thread(target=later, daemon=True).start()
