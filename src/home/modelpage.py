# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""modelpage.py ( part 3) - a model's own page: every setting that matters, each with plain words, its value, where its default comes from and a way back to it.
The values stand in the model's own lines of models.ini. What the engine doesn't know isn't shown. Nothing here names a PC or a model: the planner (setup\\rules.py), the maker's numbers (makers.py) and the engine's own help say what is usual.
Changing goes through inuse.apply: tried by the engine first, loaded anew, the chat stays, and the lines before come back when loading fails."""
import hashlib
import json
import os
import re
import subprocess
import threading
import time

import allsettings as rest
import ownengine
import packings

K = None
_mx = threading.Lock()
_checking = threading.Lock()
_help = {}
GROUPS = [("memory", "Memory"), ("speed", "Speed"), ("answers", "How it answers")]
# id, the engine's words for it (the first is written), group, plain name, slider from, to, step, what it is, more, less
FIELDS = [
    ("ctx", ("ctx-size",), "memory", "Context size", 4096, None, None, "How much the model can keep in mind at once: your chat, its files and its own answer. Counted in tokens, a token is a word or a piece of one. It doesn\u2019t make the model smarter. When it gets full, KryoSuite sums up the older part and the chat goes on.", "Long chats and big files fit in word for word. It takes more memory, even while the chat is short. A very full context is also slower, and details from its middle are missed more easily.", "Leaves memory free, so the model is more likely to fit on the graphics card, where it is fast. Long chats are summed up sooner, and small details can get lost."),
    ("kv", ("cache-type-k", "cache-type-v"), "memory", "KV cache quality", None, None, None, "How exactly the context is stored. The KV cache is the memory that holds it.", "", ""),
    ("ngl", ("n-gpu-layers", "gpu-layers", "ngl"), "memory", "Layers on the graphics card", 0, None, 1, "A model is a stack of layers. Those on the graphics card are fast, the others run on the processor.", "Writes faster, and needs more graphics memory.", "Leaves room for games and other programs, and writes slower."),
    ("moe", ("n-cpu-moe",), "memory", "Expert layers kept in RAM", 0, None, 1, "This model has many small experts and uses only a few for each word. Their bulk can lie in normal memory.", "Less graphics memory is used, and it writes slower.", "Writes faster, and needs more graphics memory."),
    ("same", ("parallel", "np"), "memory", "Answers at the same time", 1, 8, 1, "How many chats this model answers at the same moment. You can have as many chats as you like with any number here; the others just wait for their turn.", "Chats don\u2019t have to wait for each other. But the context size is divided between them: with 4, each chat gets only a quarter of it.", "With 1, every chat gets the whole context size. A second chat waits until the first answer is finished."),
    ("step", ("ubatch-size",), "speed", "Reading step", 64, 4096, 64, "How many tokens the model reads in one go before it answers.", "Long chats are read faster, and a little more graphics memory is used.", "Saves graphics memory on small cards, and reads slower."),
    ("threads", ("threads",), "speed", "Processor threads", 1, None, 1, "How many parts of the processor work on the layers that aren\u2019t on the graphics card.", "Can be faster up to the number of real cores. Beyond that it is often slower.", "Leaves more of the processor to other programs."),
    ("ahead", ("spec-draft-n-max",), "speed", "Tokens the drafter writes ahead", 1, 16, 1, "The drafter is a small second model. It writes the next tokens ahead and this model only checks them: the same answers, sooner.", "Faster when the text is easy to guess, like code. Slower when the guesses are often wrong.", "Steadier. Less is thrown away."),
    ("dkv", ("spec-draft-type-k", "spec-draft-type-v"), "memory", "KV cache quality of the drafter", None, None, None, "The drafter keeps the chat in mind too. This is how exactly it does that. This model still checks every token, so the answers stay the same.", "", ""),
    ("dstep", ("spec-draft-n-ubatch",), "speed", "Reading step of the drafter", 32, 2048, 32, "How many tokens the drafter reads in one go.", "Long chats are read faster, and a little more graphics memory is used.", "Saves graphics memory on small cards."),
    ("temp", ("temp", "temperature"), "answers", "Temperature", 0, 2, .05, "Before each word the model has a list of candidates, from likely to unlikely. This is how often it takes one that isn\u2019t at the top.", "Ask the same thing twice and you get clearly different answers, with more unusual words and ideas, and more mistakes.", "Ask twice and you get nearly the same answer, with the most expected words. Good for facts and code."),
    ("topk", ("top-k",), "answers", "Top K", 0, 200, 1, "How many candidates the model may choose from for each token (a word or a piece of one). 40 means the 40 likeliest. 0 means no limit.", "Rarer words can come up too, so answers differ more from each other.", "Only the most expected words are left. At 1 it always takes the likeliest."),
    ("topp", ("top-p",), "answers", "Top P", 0, 1, .01, "Keeps the likeliest candidates until their chances add up to this share. 0.95 means the top 95 percent; the unlikely rest is left out. 1 means all.", "Unlikely words can come up too, so answers differ more from each other.", "Only words the model is fairly sure of are left."),
    ("minp", ("min-p",), "answers", "Min P", 0, .5, .01, "Leaves out candidates that are far behind the likeliest one. 0.05 means: less than 5 percent of its chance. 0 leaves out none.", "Only words close to the likeliest one are left.", "Unlikely words can come up too, so answers differ more from each other."),
    ("rep", ("repeat-penalty",), "answers", "Repeat penalty", 1, 1.5, .01, "Makes tokens that were just used less likely. 1 means off.", "Repeats itself less. Too much makes odd sentences.", "Writes freely, but small models may repeat themselves."),
    ("pres", ("presence-penalty",), "answers", "Presence penalty", 0, 2, .1, "Nudges the model to new topics. 0 means off.", "More new topics and words.", "Stays closer to what was said."),
]
BY = {f[0]: f for f in FIELDS}
ASKS = {"temp": "temperature", "topk": "top_k", "topp": "top_p", "minp": "min_p", "rep": "repeat_penalty", "pres": "presence_penalty"}          # the same settings in a question to the model
OURS, MAKER, LIST, ENGINE, SHEET = "worked out by KryoSuite for this PC", "advised by the model\u2019s maker", "set in your list for all models", "usual for the AI engine", "set up with this engine"
WHOLE = {"ctx", "ngl", "moe", "same", "step", "threads", "ahead", "dstep", "topk"}


def start(k):
    global K
    K = k


# ---------------- what this page has written: only that is taken along by a preset and put back by another one
def _file():
    return os.path.join(K.CFG, "modelpage.json")


def _by(mid):
    d = K.jload(_file(), {}); v = d.get(mid) if isinstance(d, dict) else None
    return [i for i in v if i in BY or str(i).startswith("x:")] if isinstance(v, list) else []


def _note(mid, ids):
    with _mx:
        d = K.jload(_file(), {}); d = d if isinstance(d, dict) else {}; d[mid] = sorted(set(ids)); K.jsave(_file(), d)


def asks(mid):
    """For makers.ask: which settings of a question stand in this model's lines because of this page. The maker's other numbers still count."""
    return {ASKS[i] for i in _by(mid) if i in ASKS}


# ---------------- values
def engine_says(exe):
    """{option: its default, in the engine's own words}. Read from the engine's help, once for each engine."""
    try:
        key = (exe, os.path.getmtime(exe))
        if key not in _help:
            t = subprocess.run([exe, "--help"], capture_output=True, timeout=12, stdin=subprocess.DEVNULL, creationflags=0x08000000).stdout.decode("utf-8", "replace"); d = {}
            for block in re.split(r"\n(?=--?[A-Za-z])", t):
                head = re.split(r"\s{2,}", re.sub(r",\s+", ", ", block.split("\n")[0].strip()))[0]; m = re.search(r"default:\s*'?([^\s,;)']+)", re.sub(r"\s+", " ", block))
                d.update({n: m[1] if m else "" for n in re.findall(r"(?<![\w-])--?([A-Za-z][\w-]*)", head)})
            if not d:          # nothing understood: ask again next time
                return {}
            _help.clear(); _help[key] = d
        return _help[key]
    except (OSError, subprocess.SubprocessError, TypeError):
        return {}


def _num(i, v):
    """The value as a number, a word, or None when it says nothing."""
    if v in (None, ""):
        return None
    if i in ("kv", "dkv"):
        return str(v)
    try:
        n = float(v); return int(n) if i in WHOLE or n == int(n) and i != "temp" else round(n, 3)
    except ValueError:
        return str(v)          # "auto", "all"


def _line(i, v):
    return str(v) if i in WHOLE or isinstance(v, str) else "%g" % v


def _key(i, sec):
    return next((k for k in BY[i][1] if k in sec), BY[i][1][0])


def facts(mid):
    """Everything known about the model, this PC and the engine, for one drawing."""
    own = ownengine.of(mid)
    if own:
        return _own_facts(mid, own)
    sec = K.inuse._sec(mid)
    if sec is None:
        return None
    import gguf, rules
    s = rules.shape(gguf.read(sec.get("model") or K.model_file(mid))); pc = K.inuse.look(); exe = K.places.get("engine_exe"); said = engine_says(exe)
    plan = K.inuse.planned(rules, pc, s, sec); star = K.ini_sections().get("*") or {}; maker = K.makers.of([os.path.basename(sec.get("model") or ""), (K.model_profile(mid) or {}).get("name") or ""], False)
    opts = rest.options(exe)
    return {"opts": opts, "opt": {o["id"]: o for o in opts}, "mid": mid, "sec": sec, "s": s, "pc": pc, "said": said, "plan": plan or {}, "star": star, "maker": maker, "rules": rules}


def _own_facts(mid, own):
    """an engine beside the router. Its start sheet is what "the default" means, the person's changes stand apart (ownengine.py)."""
    eid, cfg, sheet = own
    if not sheet or len(cfg.get("models") or {}) != 1:
        return None
    import gguf, rules
    opts = ownengine.options(sheet); star = ownengine.read(sheet["args"], opts); ownengine.K = K
    if not opts or not star.get("model"):
        return None
    return {"own": eid, "opts": opts, "opt": {o["id"]: o for o in opts}, "mid": mid, "sec": {**star, **ownengine.changed(eid)}, "s": rules.shape(gguf.read(star["model"])), "pc": K.inuse.look(), "said": engine_says(sheet["program"]), "plan": {}, "star": star, "maker": {}, "rules": rules}


def default(f, i):
    """-> (value, who says so, the line for it: None = the line is left out)"""
    keys = BY[i][1]
    if i in ("ctx", "kv") and not f["plan"] and not f.get("own"):
        return None, "", None
    if i in ASKS and ASKS[i] in f["maker"]:          # no line for it: a line would silence the maker's other numbers (makers.ask)
        return _num(i, f["maker"][ASKS[i]]), MAKER, None
    for k in keys:
        if k in f["plan"]:
            return _num(i, f["plan"][k]), MAKER if i in ASKS else OURS, str(f["plan"][k])          # the numbers for answers in a plan were read from the model's own file
    for k in keys:
        if k in f["star"]:
            return _num(i, f["star"][k]), SHEET if f.get("own") else LIST, None
    v = _num(i, next((f["said"][k] for k in keys if f["said"].get(k)), None))
    if i == "ngl" and v in ("auto", -1) or i in ("threads", "same") and v == -1:
        v = "auto"
    return v, ENGINE, None


def there(f, i):
    """Is this setting one for this model and this engine?"""
    if f["said"] and not any(k in f["said"] for k in BY[i][1]):
        return False
    if i == "moe":
        return f["s"]["experts"] > 0 and "cpu-moe" not in f["sec"]          # with that one all of them are there already
    if i in ("ahead", "dkv", "dstep"):
        return bool(f["sec"].get("model-draft") or f["sec"].get("spec-draft-model") or "draft" in str(f["sec"].get("spec-type", "")))
    return True


def top(f, i):
    return {"ctx": f["s"]["train"], "ngl": f["s"]["layers"], "moe": f["s"]["layers"], "threads": max(1, f["pc"].get("cpu_threads") or os.cpu_count() or 1)}.get(i, BY[i][5])


def check(f, values):
    """-> ({id: value or None = back to the default}, None) or (None, why not)"""
    out = {}
    for i, v in values.items():
        if str(i).startswith("x:"):
            o = f["opt"].get(i)
            if o is None and v is None:          # an older engine had it; there is nothing to take out
                continue
            v, no = (None, None) if v is None and o and not rest.locked(o) else rest.check(o, v)
            if no:
                return None, no
            out[i] = v; continue
        if i not in BY or not there(f, i):
            return None, "That setting isn\u2019t there for this model."
        name = BY[i][3]
        if v is None:
            out[i] = None; continue
        if i in ("kv", "dkv"):
            if v not in K.inuse.KV:
                return None, "%s is one of %s." % (name, ", ".join(K.inuse.KV))
        elif i == "ngl" and v in ("auto", "all"):
            pass
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or i in WHOLE and v != int(v):
            return None, "%s needs a %snumber." % (name, "whole " if i in WHOLE else "")
        else:
            lo = BY[i][4]; hi = {"ngl": 100000, "moe": 100000, "ctx": 1 << 30, "temp": 5, "topp": 1, "minp": 1, "rep": 3, "pres": 2, "ahead": 64}.get(i, 65536)          # what makes sense at all, not what we'd advise
            if not lo <= v <= hi:
                return None, "%s goes from %s to %s." % (name, _say(i, lo), _say(i, hi))
            v = int(v) if i in WHOLE else round(float(v), 3)
        out[i] = v
    return out, None


def _say(i, v):
    return "not known" if v is None else K.inuse.size_word(v) if i == "ctx" and isinstance(v, int) else "{:,}".format(v) if isinstance(v, int) else "%g" % v if isinstance(v, float) else str(v)


def lines(f, values):
    """{line: value or None} for these values."""
    new = {}
    for i, v in values.items():
        if i.startswith("x:"):
            new.update(rest.lines(f["opt"][i], v, f)); continue
        keys = BY[i][1] if i in ("kv", "dkv") else [_key(i, f["sec"])]
        for k in keys:
            new[k] = default(f, i)[2] if v is None else _line(i, v)
    return new


def now_of(f, i, draft):
    """-> (value, is it a line of this model's own?)"""
    if i in draft and draft[i] is not None:
        return draft[i], True
    if i not in draft:
        k = next((k for k in BY[i][1] if k in f["sec"] and f["sec"].get(k) != f["star"].get(k)), None)
        if k and i == "kv":
            return K.inuse._kv(f["sec"]), True
        if k:
            return _num(i, f["sec"][k]), True
        return running(f, i), False
    return default(f, i)[0], False


def running(f, i):
    """No line of its own: what is really at work then. That is the list's common line or the engine's own default, not what KryoSuite would advise: the page said q8_0 while the engine used f16."""
    if i in ASKS:          # from the maker or the model's own file, sent along with every question
        return default(f, i)[0]
    v = next((f["star"][k] for k in BY[i][1] if k in f["star"]), None)
    if v is None:
        v = next((f["said"][k] for k in BY[i][1] if f["said"].get(k)), None)
    if v is None:          # the engine didn't say; for the KV cache the bar at the bottom takes f16 then, so does the page
        return "f16" if i == "kv" else default(f, i)[0]
    v = _num(i, v)
    if i == "ctx" and not v:          # 0 = as much as the model was made for
        return f["s"]["train"]
    return "auto" if i == "ngl" and v in ("auto", -1) or i in ("threads", "same") and v == -1 else v


def holds(f, val):
    """Memory and speed with these values, by the same planner as the context bar."""
    if f.get("own"):          # it shares out the memory in its own way; a number of ours would be a guess
        return {"card": 0, "ram": 0, "room": 0, "fit": "unknown", "say": "This engine shares out the memory in its own way, so KryoSuite can\u2019t work out beforehand what fits. If it doesn\u2019t start with a change, the settings from before come back by themselves.", "speed": None}
    I, r, s, sec = K.inuse, f["rules"], f["s"], f["sec"]; n = val["ctx"] if isinstance(val.get("ctx"), int) else s["train"]; kv = val.get("kv") if val.get("kv") in I.KV else "f16"; layers = max(1, s["layers"])
    sec = {**sec, "n-gpu-layers": str(val["ngl"]) if isinstance(val.get("ngl"), int) else ""}
    beside = sum(os.path.getsize(sec[k]) / 2 ** 20 for k, off in (("mmproj", sec.get("mmproj-offload") == "false"), ("model-draft", sec.get("device-draft") == "none")) if sec.get(k) and not off and os.path.isfile(sec[k]))
    one = I.rows(r, f["pc"], s, sec, [n], n, kv, beside)[0]; body = (s["rest"] + s["experts"]) / r.MIB; away = 0
    if isinstance(val.get("ngl"), int) and val["ngl"] < layers:
        away = (body + (one.get("memory") or 0)) * (layers - val["ngl"]) / layers          # a layer takes its part of the context with it (measured)
    elif isinstance(val.get("moe"), int) and val["moe"] > 0:
        away = s["experts"] / r.MIB * min(1, val["moe"] / layers)
    out = {k: one[k] for k in ("card", "ram", "fit", "say", "speed")}; room = sum(max(0, c["mb"] - r.leave_mb(c, f["pc"].get("engine_runs"))) for c in _cards(f)); out["room"] = round(room)
    if away and room:
        whole = one["card"] + max(0, one["ram"] - (s["table"] + s["words"]) / r.MIB); card = max(0, min(room, whole - away)); out.update(card=round(card), ram=round(one["ram"] + one["card"] - card), fit="slower" if one["fit"] != "no" or whole - away <= room else "no")
        out["speed"] = r.speed(s, max(away, whole - room), _cards(f), lambda c: r.leave_mb(c, f["pc"].get("engine_runs")), f["pc"].get("ram_speed")) if out["fit"] != "no" else None
        out["say"] = "Works, but about %s of the model run on the processor, so it writes slower." % K.sizes.said_mb(round(max(away, whole - room))) if out["fit"] != "no" else one["say"]
    if out["speed"]:
        out["speed"] *= f.get("scale", 1)
    return out


def _cards(f):
    cards = f["rules"].engine_cards(f["pc"]); own = [c.strip() for c in f["sec"].get("device", "").split(",") if c.strip()]
    return [] if own == ["none"] else [c for c in cards if c["device"] in own] if own else cards


def advice(f, val, h):
    """All of it, the heaviest first (the left side shows three, the rest stands at the settings themselves): {"of", "kind": problem|tip, "say", "button", "set"}. Only what brings something that can be named."""
    out, s, free = [], f["s"], lambda **k: holds(f, {**val, **k}); add = lambda of, kind, say, button=None, set_=None: out.append({"of": of, "kind": kind, "say": say, "button": button, "set": set_ or {}})
    gain = lambda x: " That would make it faster: about %g tok/s instead of %g." % (round(x["speed"]), round(h["speed"])) if x["speed"] and h["speed"] and h["speed"] >= 1 and x["speed"] > h["speed"] * 1.1 else ""          # each advice: how it is now, what is possible, what that brings
    ctx, word = val.get("ctx"), K.inuse.size_word
    if val.get("kv") == "f16" and h["fit"] in ("no", "slower") and _cards(f):          # the smallest loss first: half the memory at practically the same quality
        x = free(kv="q8_0"); less = (h.get("ram") or 0) - (x.get("ram") or 0)
        if x["fit"] != "no" and (x["fit"] != h["fit"] or less >= 100):
            add("kv", "tip", "Right now the KV cache is stored in full quality (f16) and the graphics card is full. q8_0 takes about half the memory at practically the same quality%s.%s" % (", so all of the model fits" if x["fit"] == "fits" else ", so %s less go into the slower normal memory" % K.sizes.said_mb(round(less)) if less >= 100 else "", gain(x)), "Use q8_0", {"kv": "q8_0"})
    if isinstance(ctx, int) and h["fit"] in ("no", "slower") and h["room"]:
        fits = [n for n in K.inuse.sizes(s["train"], ctx) if n < ctx and free(ctx=n)["fit"] == "fits"]
        if fits:
            n = max(fits); x = free(ctx=n); add("ctx", "problem" if h["fit"] == "no" else "tip", ("%s doesn\u2019t fit on this PC." if h["fit"] == "no" else "Right now, with %s, a part of the model doesn\u2019t fit on the graphics card and runs on the slower processor.") % word(ctx) + " With %s all of it would fit.%s" % (word(n), gain(x)), "Use " + word(n), {"ctx": n})
        elif h["fit"] == "no":
            add("ctx", "problem", h["say"])
    if isinstance(ctx, int) and ctx > s["train"]:
        add("ctx", "problem", "%s is more than this model was made for. It may lose the thread." % word(ctx), "Use " + word(s["train"]), {"ctx": s["train"]})
    if isinstance(val.get("ngl"), int) and val["ngl"] < s["layers"] and _cards(f):
        x = free(ngl=s["layers"])
        if x["fit"] == "fits":
            add("ngl", "tip", "Right now only %d of the model\u2019s %d layers (its building blocks) run on the graphics card. There is room for all %d.%s" % (val["ngl"], s["layers"], s["layers"], gain(x) or " That makes it write faster."), "Use all %d" % s["layers"], {"ngl": s["layers"]})
    n = val.get("same"); all_ = {**f["star"], **f["sec"]}
    if isinstance(n, int) and n > 1 and isinstance(ctx, int) and n != default(f, "same")[0] and not any(str(all_.get(k, "")).lower() in ("true", "on", "1") for k in ("kv-unified", "kvu")):
        add("same", "tip", "Right now the context size of %s is divided between %d chats, so each chat gets only about %s. With 1, every chat gets all of it, and a second chat waits until the first answer is finished." % (word(ctx), n, word(ctx // n)), "Use 1", {"same": 1})
    if val.get("kv") == "q4_0":
        x = free(kv="q8_0")
        if x["fit"] == h["fit"] or x["fit"] == "fits":
            add("kv", "tip", "Right now the KV cache is stored as q4_0, which can lose details in long chats. There is room for q8_0, which is practically as good as full quality.", "Use q8_0", {"kv": "q8_0"})
    d = default(f, "rep")[0]
    if isinstance(val.get("rep"), (int, float)) and isinstance(d, (int, float)) and val["rep"] < d and d > 1:
        add("rep", "tip", "The maker of this model uses %g. Lower can be faster, but small models then mix up more often who is speaking." % d, "Use %g" % d, {"rep": None})
    base = default(f, "temp")[0]
    if isinstance(val.get("temp"), (int, float)) and val["temp"] > 1.5:
        add("temp", "tip", "Above 1.5 many models write nonsense now and then.", *(("Use %g" % base, {"temp": None}) if isinstance(base, (int, float)) and base <= 1.5 else ("Use 1", {"temp": 1.0})))
    n, cores = val.get("threads"), f["pc"].get("cpu_cores")
    if isinstance(n, int) and isinstance(cores, int) and n > cores > 0:
        add("threads", "tip", "Right now %d processor threads are set, but this processor has %d real cores. More threads than cores is often slower." % (n, cores), "Use %d" % cores, {"threads": cores})
    n = val.get("moe")
    if isinstance(n, int) and n > 0 and _cards(f) and h["fit"] != "no":
        less = next((k for k in range(0, n) if free(moe=k)["fit"] == "fits"), None)
        if less is not None:
            add("moe", "tip", "Right now the experts of %d layers run on the processor. There is room on the graphics card for more of them, so %d is enough.%s" % (n, less, gain(free(moe=less)) or " That makes it write faster."), "Use %d" % less, {"moe": less})
    if val.get("dkv") == "q4_0":
        add("dkv", "tip", "Right now the drafter\u2019s KV cache is stored as q4_0. It can then guess wrong more often, which makes it slower. The answers stay the same.", "Use q8_0", {"dkv": "q8_0"})
    return sorted(out, key=lambda x: x["kind"] != "problem")


def _deep(e):
    t = e.__traceback__
    while t.tb_next:
        t = t.tb_next
    return t.tb_lineno


def _all(f, i, v):
    """99 layers of 24 are all 24."""
    return f["s"]["layers"] if i == "ngl" and (v == "all" or isinstance(v, int) and v > f["s"]["layers"]) else v


def view(mid, draft=None, whole=True):
    """The whole page. draft = values that are only tried on the page, nothing is written."""
    label = next((m.get("name") for m in K.models() if m["id"] == mid), None) or K.names.label(mid)
    try:
        if not K.inuse._tools():
            return {"can": False, "model": mid, "label": label, "why": "This KryoSuite has no part for that."}
        f = facts(mid)
    except Exception as e:
        K.log("modelpage: %s, line %d" % (type(e).__name__, _deep(e))); return {"can": False, "model": mid, "label": label, "why": "The file of this model can\u2019t be read right now. Is its drive plugged in?"}
    if not f:
        return {"can": False, "model": mid, "label": label, "why": "This model runs on an engine of its own, which is started by its own script. KryoSuite can change its settings here once the engine has a start sheet (a .json file with the same name beside the script)." if K.engines.owner_of(mid) else "The settings of this model can\u2019t be changed here."}
    draft, no = check(f, draft or {})
    if no:
        return {"error": no}
    val, rows = {}, []
    for i, *_ in FIELDS:
        if there(f, i):
            val[i] = _all(f, i, now_of(f, i, draft)[0])
    saved = {i: _all(f, i, now_of(f, i, {})[0]) for i in val}; speed, real = K.inuse.pace(mid); same = all(val[i] == saved[i] for i in val)
    base = holds(f, saved)["speed"]; f["scale"] = K.inuse._scales().get(mid) or (speed / base if speed and base else 1)          # the same scale as in the context bar
    h = holds(f, val); tips = [t for t in advice(f, val, h) if not f.get("own") or t["of"] not in ("kv", "ngl", "moe")]; h["speed"] = round(speed, 1) if same and real else round(h["speed"], 1) if h["speed"] else None; h["real"] = bool(same and real)
    for i, keys, group, name, lo, hi, step, what, more, less in FIELDS:
        if i not in val:
            continue
        d, who, _ = default(f, i); v = val[i]; t = next((t for t in tips if t["of"] == i), None); r = {"id": i, "group": group, "name": name, "tech": _key(i, f["sec"]), "what": what, "more": more, "less": less, "value": v, "said": _say(i, v), "default": d, "default_said": _say(i, d) if d is not None else "", "from": who,
             "is_default": v == d and v is not None or i == "ngl" and v == f["s"]["layers"] and h["fit"] in ("fits", "unknown") and d in ("all", "auto", 99, 999), "changed": v != saved[i], "min": lo, "max": top(f, i), "step": step}
        r["mark"] = {"kind": t["kind"], "say": t["say"]} if t else {"kind": "fine", "say": who[:1].upper() + who[1:] + "."} if r["is_default"] and d is not None else {"kind": "open", "say": "Nothing was set here, so this is what the AI engine takes by itself. KryoSuite would take %s on this PC." % _say(i, d) if not now_of(f, i, draft)[1] and i not in ASKS and v is not None and d is not None else "Your own value. KryoSuite can\u2019t work out beforehand whether it is better. \u201cCheck it now\u201d shows whether it works." if v is not None else "The AI engine doesn\u2019t say what it takes here."}
        if i == "ctx":
            r["choices"] = [{"v": n, "say": K.inuse.size_word(n)} for n in K.inuse.sizes(f["s"]["train"], v if isinstance(v, int) else f["s"]["train"])]
        elif i in ("kv", "dkv"):
            r["choices"] = [{"v": k, "say": k, "what": w} for k, w in K.inuse.KV_SAY.items()]
        elif i == "ngl":
            r["auto"] = True
        elif i == "temp":
            r["word"] = K.inuse.word(v) if isinstance(v, (int, float)) else ""
        rows.append(r)
    if f.get("own"):
        return _own_view(f, label, rows, h, tips, draft, val, saved, whole)
    text = K.modes._text(); new, _ = K.modes.make_small(text, {mid: {"set": lines(f, draft)}}) if draft else (text, None)
    now_ = checked(new, mid); was = check_say(now_, [o for o in (_checks().get(mid) or {}).values() if isinstance(o, dict) and o != now_]); tun = tuned(new, mid)
    if was and was["kind"] == "fine":
        for r in rows:
            if r["mark"]["kind"] == "open" and r["value"] is not None:
                r["mark"] = {"kind": "fine", "say": "Your own value. It works: this PC was checked with it."}
    ideas = name_ideas(rows, draft, [p["name"] for p in K.presets.named(mid)])
    return {"can": True, "model": mid, "check": was, "tuned": tun, "checking": CHECKING.get(mid), "packs": {**packings.view(mid), "twins": [{**t, "versus": versus(mid, t, text)} for t in packings.twins(mid)]}, "label": label, "ideas": ideas, "idea_why": {n: why_idea(n, rows, draft) for n in ideas}, "groups": [{"id": g, "name": n, "rows": [r for r in rows if r["group"] == g]} for g, n in GROUPS if any(r["group"] == g for r in rows)], "memory": h, "advice": tips, "tested": bool(real and same), "text": K.tune.part(new, mid).strip(),
            "different": [r["name"] for r in rows if not r["is_default"] and r["value"] is not None], "doing": K.inuse.DOING.get(mid), "last": K.inuse.LAST.get(mid), "draft": {**{i: v for i, v in draft.items() if i in val and (v is None and saved[i] != val[i] or v is not None and v != saved[i])}, **{i: v for i, v in draft.items() if i.startswith("x:")}},
            **({"rest": rest.rows(f, f["opts"], {k for i in val for k in BY[i][1]}, set(_by(mid))), "topics": [{"id": a, "name": b} for a, b in rest.TOPICS]} if whole else {})}          # the long list only once, not at every move of a slider


def _own_view(f, label, rows, h, tips, draft, val, saved, whole):
    mid = f["mid"]; ideas = name_ideas(rows, draft, [p["name"] for p in K.presets.named(mid)])
    had = (_checks().get(mid) or {}) if not draft else {}; now_ = had.get(_print_own(mid)) if had else None; was = check_say(now_, [o for o in had.values() if isinstance(o, dict) and o != now_])
    put_ = lines(f, draft); sec = {**f["sec"]}
    for k, v in put_.items():
        if v is None:
            sec.pop(k, None)
            if k in f["star"]:
                sec[k] = f["star"][k]
        else:
            sec[k] = v
    return {"can": True, "own": True, "engine": K.engines.load().get(f["own"], {}).get("name") or f["own"], "model": mid, "check": was, "tuned": None, "checking": CHECKING.get(mid), "packs": {}, "label": label, "ideas": ideas, "idea_why": {n: why_idea(n, rows, draft) for n in ideas}, "groups": [{"id": g, "name": n, "rows": [r for r in rows if r["group"] == g]} for g, n in GROUPS if any(r["group"] == g for r in rows)], "memory": h, "advice": tips, "tested": False,
            "text": "\n".join("%s = %s" % (k, "set" if re.search(r"key|token$|password|secret", k) else v) for k, v in sec.items()), "different": [r["name"] for r in rows if not r["is_default"] and r["value"] is not None], "doing": K.inuse.DOING.get(mid), "last": K.inuse.LAST.get(mid),
            "draft": {**{i: v for i, v in draft.items() if i in val and (v is None and saved[i] != val[i] or v is not None and v != saved[i])}, **{i: v for i, v in draft.items() if i.startswith("x:")}}, **({"rest": rest.rows(f, f["opts"], {k for i in val for k in BY[i][1]}, set()), "topics": [{"id": a, "name": b} for a, b in rest.TOPICS]} if whole else {})}


# ---------------- the check of the settings in use: does it start, does it answer right, how fast is it, is there memory left?
CHECKING, ENDS = {}, set()          # {model: {"n", "of", "t"}}; models whose check the person has stopped
ASKS_SAY = {"short": "a sum", "code": "changing a code file", "long": "finding a line in a long text"}


def _checks():
    d = K.jload(os.path.join(K.DATA, "modelchecks.json"), {}); return d if isinstance(d, dict) else {}


def _print(text, mid):
    """What a check belongs to: this model's lines, those for all models, the engine and the cards. Another preset has another one, and its result is still there when it is picked again."""
    exe = K.places.get("engine_exe"); how = [sorted(K.tune.lines_of(text, mid).items()), K.tune._stamp(exe), K.tune._stamp(K.tune.lines_of(text, mid).get("model")), sorted("%s %s" % (g.get("name"), g.get("total")) for g in K.gpus() or [])]
    return hashlib.sha256(json.dumps(how, sort_keys=True, default=str).encode("utf-8", "replace")).hexdigest()[:16]


def _print_own(mid):
    """The same for an engine of its own: every line it starts with, its program, the model and the cards."""
    f = facts(mid)
    if not f or not f.get("own"):
        return None
    exe = ownengine.of(mid)[2]["program"]; how = [sorted(f["sec"].items()), K.tune._stamp(exe), K.tune._stamp(f["star"].get("model")), sorted("%s %s" % (g.get("name"), g.get("total")) for g in K.gpus() or [])]
    return hashlib.sha256(json.dumps(how, sort_keys=True, default=str).encode("utf-8", "replace")).hexdigest()[:16]


def checked(text, mid):
    x = (_checks().get(mid) or {}).get(_print(text, mid)); return x if isinstance(x, dict) else None


def tuned(text, mid):
    """Was "Make it faster" run to its end for these settings? -> {"t", "say"} or None"""
    d = K.tune._of(mid)
    if not d.get("when") or d.get("state") not in ("on", "same", "back", "offer", "ready") or d.get("sig") != K.tune.signature(text, mid):
        return None
    p = round(100 * (d.get("gain") or 0))
    return {"t": d["when"], "say": {"on": "About %d%% faster settings were found and are in use." % p, "same": "No faster settings were found, so they stay. Another packing of the model may still be faster, see below."}.get(d["state"], "About %d%% faster settings were found, they aren\u2019t in use." % p)}


ROUNDS = 3          # comparing two packings: this many times the three questions, each time with other numbers


def compare_now(mid, other):
    """Two packings of one model, one after the other, with the same questions. Only from the person's own click."""
    if other not in [t["model"] for t in packings.twins(mid)]:
        return {"error": "These two aren\u2019t the same model."}
    return check_now(mid, other)


def _compare(mid, other):
    same = {"seed": int(time.time()) % 7, "pair": "%x" % int(time.time() * 1000)}
    try:
        same["ctx"] = min(_room(K.tune.lines_of(K.modes._text(), m)) for m in (mid, other))
        for m in (other, mid):          # the one whose page is open last: it stays loaded
            CHECKING[mid]["now"] = m
            if _check_run(m, same) is None:
                break
    except Exception as e:
        K.log("modelpage compare: " + type(e).__name__)
    finally:
        for m in (mid, other):
            CHECKING.pop(m, None); ENDS.discard(m)


def _room(x):
    return int(x.get("ctx-size") or 4096) // max(1, int(x.get("parallel") or 1))


def versus(mid, twin, text):
    """What the last comparison of these two says, in plain words, or None: never made, or one of them has other settings since."""
    a, b = checked(text, mid), checked(text, twin["model"])
    if not a or not b or not a.get("pair") or a["pair"] != b.get("pair"):
        return None
    me, it = "This one (%s)" % (twin["mine"]["quant"] or K.sizes.said_mb(twin["mine"]["mb"])), "the other one (%s)" % (twin["quant"] or K.sizes.said_mb(twin["mb"])); cap = lambda t: t[:1].upper() + t[1:]
    for x, n in ((a, me), (b, it)):
        if x.get("bad"):
            return {"kind": "problem", "t": a["t"], "say": "%s %s. So the two can\u2019t be compared." % (cap(n), "didn\u2019t start" if x["bad"] == "start" else "stopped answering")}
    num = lambda v: "%g" % (round(v) if v >= 10 else v); right = lambda x: x["of"] - len(x.get("wrong") or []); ra, rb, n = right(a), right(b), a["of"]
    say = "%s writes %s tok/s and got %d of %d questions right. %s writes %s tok/s and got %d of %d right. " % (me, num(a["speed"]), ra, n, cap(it), num(b["speed"]), rb, n)
    fast = None if max(a["speed"], b["speed"]) < 1.1 * min(a["speed"], b["speed"]) else (me if a["speed"] > b["speed"] else it)
    clever = None if abs(ra - rb) < 2 else (me if ra > rb else it); a_mb, b_mb = twin["mine"]["mb"], twin["mb"]; big = None if abs(a_mb - b_mb) <= .03 * max(a_mb, b_mb) else me if a_mb > b_mb else it; slow = min(a["speed"], b["speed"]); up = lambda w: cap(w.split(" (")[0].lower() if w is me else w.split(" (")[0])
    if clever:
        say += "%s is the better choice: it made clearly fewer mistakes%s." % (up(clever), "" if fast in (None, clever) else ", even though it is slower")
    elif not big:          # as big as each other: the size says nothing about what was lost
        say += "%s is the better choice: faster, just as big, and no clear difference in the answers." % up(fast) if fast else "No clear difference between the two. Keep the one you have."
    elif not fast:
        say += "Both are about as fast and as good here. The bigger file lost less in the packing, so %s is the safer choice." % up(big).lower()
    elif fast == big:
        say += "%s is the better choice: faster, and less was lost in its packing." % up(big)
    elif slow >= ENOUGH:
        say += "No clear difference in the answers. %s is faster, but both are quick enough to read along. The bigger file lost less in the packing, so %s is the safer choice." % (up(fast), up(big).lower())
    else:
        say += "No clear difference in the answers, and %s is faster. Take it for everyday work. The bigger file lost less in the packing: take it when mistakes matter most." % up(fast).lower()
    never = [w for w in ASKS_SAY if min((x.get("wrong") or []).count(w) for x in (a, b)) >= ROUNDS]
    if never:
        say += " Both got one thing wrong every time: %s. That is the model itself, not the packing." % " and ".join(ASKS_SAY[w] for w in never) if len(never) == 1 else " Both got these wrong every time: %s. That is the model itself, not the packing." % " and ".join(ASKS_SAY[w] for w in never)
    return {"kind": "fine", "t": a["t"], "say": say, "more": "%d questions show speed and big faults. Small differences in cleverness only show in your own work." % n}


ENOUGH = 40          # tok/s from which on more speed matters less than a better packing


def check_now(mid, other=None):
    """Only from the person's own click. other = a second packing of the same model, to compare."""
    import leave
    if CHECKING:
        return {"error": "A check is already running."}
    if mid in K.inuse.DOING or other in K.inuse.DOING:
        return {"error": "The last change is still being made. One moment."}
    if leave.busy():
        return {"error": leave.busy() + ". Check it when it is finished."}
    if mid in K.room._kept() or other in K.room._kept() or K.current_mode() in ("desk", "game"):
        return {"error": "The model is made smaller to leave room for something else right now. Check it when it has its normal size again."}
    if _print_own(mid) is None if K.engines.owner_of(mid) else K.inuse._sec(mid) is None:
        return {"error": "This model can\u2019t be checked here."}
    if other:
        ENDS.difference_update((mid, other)); CHECKING[mid] = CHECKING[other] = {"n": 0, "of": 2 * (len(ASKS_SAY) * ROUNDS + 1), "t": time.time(), "pair": [mid, other], "now": other}; threading.Thread(target=_compare, args=(mid, other), daemon=True).start()
        return {"ok": True}
    def run():
        _check_run(mid); CHECKING.pop(mid, None); ENDS.discard(mid)
    ENDS.discard(mid); CHECKING[mid] = {"n": 0, "of": len(ASKS_SAY) + 1, "t": time.time()}; threading.Thread(target=run, daemon=True).start()
    return {"ok": True}


class _Left(Exception):
    pass


def _up(mid, eid, cfg):
    """An engine of its own: one that runs already has these settings and stays. A big model may need minutes to load, and the person may stop waiting."""
    import engines
    try:
        engines.state(eid, cfg) == "loaded" or K.engine_start(eid)
    except engines.StillLoading:
        pass
    end = time.monotonic() + 1200
    while time.monotonic() < end and mid not in ENDS:
        engines._STATE_CACHE.pop(eid, None); s = engines.state(eid, cfg)
        if s != "loading" and (s == "loaded" or not engines.ours(cfg)):          # a program that opens its door only when it is ready
            return s == "loaded"
        time.sleep(1)
    if mid in ENDS:
        raise _Left()
    return False


def _check_run(mid, same=None):
    """-> what came out, None when it was stopped. same = the same questions for two packings: {"seed", "ctx", "pair"}, their length is set by the first one."""
    import leave
    own = ownengine.of(mid); text = K.modes._text(); stamp = lambda: _print_own(mid) if own else _print(K.modes._text(), mid); out, mine = None, stamp(); url = own[1]["url"] if own else K.ENGINE

    def ask(q, most):
        if mid in ENDS or leave.busy():          # the person goes first
            raise _Left()
        go = lambda n: K.tune._http(url + "/v1/chat/completions", {"model": mid, "messages": [{"role": "user", "content": q}], "max_tokens": n, "temperature": 0, "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}, 600)
        a = go(most); m = (a.get("choices") or [{}])[0].get("message") or {}
        if not m.get("content") and m.get("reasoning_content"):          # it can't leave the thinking out: then it gets room for both
            a = go(most + 3000); m = (a.get("choices") or [{}])[0].get("message") or {}
        return str(m.get("content") or ""), a.get("timings") or {}
    try:
        with K.create_api.chat_slot() as go:
            if go is False or mid in ENDS:
                raise _Left()
            if not (_up(mid, own[0], own[1]) if own else K.inuse._loads(mid)):
                out = {"bad": "start"}
            else:
                x = {**facts(mid)["sec"], "device": ",".join(own[1].get("cards") or [])} if own else K.tune.lines_of(text, mid); ask("Say hello in one short sentence.", 32); _, h = ask("Count from 1 to 40, separated by commas.", 160); CHECKING[mid]["n"] += 1
                write = h.get("predicted_per_second") or 10; read = ask(K.tune.jobs(0, {"code": 2, "long": 60})["long"][0], 8)[1].get("prompt_per_second") or 200
                size = (same or {}).get("size") or K.tune.sizes(same["ctx"] if same else _room(x), write, read); wrong, speeds = [], []
                if same:
                    same["size"] = size
                for i in range(ROUNDS if same else 1):
                    for kind, (q, right, most) in K.tune.jobs((same["seed"] if same else int(time.time()) % 7) + i, size).items():
                        a, g = ask(q, most); speeds.append((g.get("predicted_n") or 0, g.get("predicted_per_second") or 0)); CHECKING[mid]["n"] += 1
                        if not right(a):
                            wrong.append(kind)
                cards = [c for c in str(x.get("device") or "").split(",") if c and c != "none"]; left = K.tune._free(cards) if cards else None
                out = {"speed": round(max(speeds)[1] or write, 1), "wrong": wrong, "of": len(ASKS_SAY) * (ROUNDS if same else 1), "left": left, "full": left is not None and left < K.tune.FULL}
    except _Left:
        pass
    except Exception as e:
        K.log("modelpage check: " + type(e).__name__); out = {"bad": "answer"}
    if out and stamp() == mine:          # the settings weren't changed meanwhile
        with _checking:
            d = _checks(); m = d.setdefault(mid, {}); m[mine] = {"t": time.time(), **out, **({"pair": same["pair"]} if same else {})}
            for k in sorted(m, key=lambda k: -(m[k].get("t") or 0))[24:]:
                m.pop(k)
            K.jsave(os.path.join(K.DATA, "modelchecks.json"), d)
    return out


def check_say(x, others=()):
    """A check in plain words -> {"kind": fine|tip|problem, "say", "t"}. others = this model's checks with other settings: they tell whether a wrong answer comes from the model or the settings."""
    if not x:
        return None
    if x.get("bad"):
        return {"kind": "problem", "t": x["t"], "say": "The model didn\u2019t start with these settings." if x["bad"] == "start" else "The model started, but stopped answering during the check."}
    ran = [set(o.get("wrong") or []) for o in others if not o.get("bad")]; mine = set(x.get("wrong") or [])
    why = "With other settings it got that right, so it can be these settings." if any(mine - o for o in ran) else "It gets that wrong with other settings too, so it is the model and not these settings." if ran else "Whether that is the model or these settings shows when another preset is checked too."
    wrong = x.get("wrong") or []; n = x.get("of", 3); say = "It starts and writes %g tok/s. %s" % (round(x["speed"]) if x["speed"] >= 10 else x["speed"], "All %d test questions were answered right." % n if not wrong else "%d of %d test questions were answered right. Wrong: %s. %s" % (n - len(wrong), n, ", ".join(ASKS_SAY.get(w, w) for w in dict.fromkeys(wrong)), why))
    if x.get("full"):
        say += " The graphics card is nearly full, only %s are free. A smaller context size is safer." % K.sizes.said_mb(round(x["left"]))
    return {"kind": "tip" if wrong or x.get("full") else "fine", "say": say, "t": x["t"]}


# ---------------- presets
def kept(mid):
    """For presets.py: what this page changed beside context size and KV cache quality, as it stands now."""
    ids = [i for i in _by(mid) if i not in ("ctx", "kv")]
    if not ids:
        return {}
    sec = K.inuse._sec(mid) or {}
    exe = [o for o in rest.options(K.places.get("engine_exe")) if o["id"] in ids] if any(i.startswith("x:") for i in ids) else []
    return {**{i: _num(i, sec[k]) for i in ids if i in BY for k in [_key(i, sec)] if k in sec}, **{o["id"]: rest._in(o, sec)[1] for o in exe if rest._in(o, sec)[0]}}


# what a changed setting usually is for, in names a person would pick: (setting, higher or lower than the default, names). The clearest purpose first
IDEAS = [("ctx", 1, ("Long documents", "Big projects")), ("temp", -1, ("Facts and code", "Exact answers")), ("temp", 1, ("Stories and ideas", "Brainstorming")), ("ctx", -1, ("Quick questions", "Short chats")), ("ngl", -1, ("Beside a game", "Leaves room on the card")), ("moe", 1, ("Beside a game", "Leaves room on the card")),
         ("same", 1, ("Several chats at once",)), ("kv", -1, ("Saves memory",)), ("kv", 1, ("Careful with details",)), ("rep", 1, ("No repeating",)), ("pres", 1, ("New topics",)), ("ahead", 1, ("Fast writing",)), ("topk", -1, ("Exact answers",)), ("topp", -1, ("Exact answers",)), ("threads", -1, ("Quiet in the background",)), ("step", -1, ("Saves memory",)), ("step", 1, ("Reads long files faster",)), ("seed", 1, ("Same answer every time",))]
SIZE_KV = {"f32": 4, "f16": 3, "bf16": 3, "q8_0": 2, "q4_0": 1}


def name_ideas(rows, draft=(), taken=()):
    """Plain names that fit what was changed, as a hint beside the empty field. Never filled in by itself, never one that is there already. What is being changed right now counts before what was changed earlier."""
    num = lambda v: SIZE_KV.get(v) if isinstance(v, str) else v if isinstance(v, (int, float)) and not isinstance(v, bool) else None; way, new = {}, set()
    for r in rows:
        a, b = num(r["value"]), num(r["default"])
        if r["id"] == "ngl" and a is not None and not isinstance(r["default"], int):          # "auto" and "all" mean as many as fit
            b = r.get("max")
        far = {"temp": bool(a is not None and b is not None) and (a >= .9 if a > b else a <= .5), "ctx": bool(a and b) and (a >= b * 1.5 and a >= 32768 or a < b and a <= 16384)}.get(r["id"], True)          # a little more isn't another purpose yet
        if a is not None and b is not None and a != b and far and not r["is_default"]:
            way[r["id"]] = 1 if a > b else -1
            if r["changed"]:
                new.add(r["id"])
    if "x:seed" in draft:
        way["seed"] = 1; new.add("seed")
    hit = [x for x in IDEAS if way.get(x[0]) == x[1]]; hit = [x for x in hit if x[0] in new] + [x for x in hit if x[0] not in new]; have, out = {str(t).strip().lower() for t in taken}, []
    for k in (0, 1):          # one name for every change first, then second ones
        out += [x[2][k] for x in hit if len(x[2]) > k and x[2][k] not in out and x[2][k].lower() not in have]
    return out[:3] or [x for x in ("My everyday chat",) if x.lower() not in have]


def why_idea(name, rows, draft=()):
    """Which change an idea comes from: pointing at a name teaches the setting."""
    of = next((x for x in IDEAS if name in x[2] and (x[0] == "seed" and "x:seed" in draft or any(r["id"] == x[0] and not r["is_default"] for r in rows))), None); r = next((r for r in rows if of and r["id"] == of[0]), None)
    if not r:
        return "A fixed seed gives the same answer to the same question again." if of else ""
    return "Because %s is %s than usual: %s, the default is %s. %s" % (r["name"], "higher" if of[1] > 0 else "lower", r["said"], r["default_said"] or "not set", (r["more"] if of[1] > 0 else r["less"]).split(". ")[0].rstrip(".") + "." if (r["more"] if of[1] > 0 else r["less"]) else "It decides how exactly the context is stored." if of[0] == "kv" else "")


def act(b):
    """{"do": try|use, "model", "set": {id: value or None}}: "use" only from the person's own click."""
    mid, values = b.get("model"), b.get("set") if isinstance(b.get("set"), dict) else {}
    if b.get("do") == "try":
        return view(mid, values, False)
    if b.get("do") == "check":
        return check_now(mid)
    if b.get("do") == "compare":
        return compare_now(mid, b.get("other"))
    if b.get("do") == "packs":
        sec = K.inuse._sec(mid)
        if sec is None or not K.inuse._tools():
            return {"error": "This model runs on an engine of its own. KryoSuite can\u2019t look for other packings of it yet."}
        packings.K = K
        return packings.look(mid, sec.get("model") or K.model_file(mid))
    if b.get("do") == "stop":
        ENDS.update((CHECKING.get(mid) or {}).get("pair") or [mid]) if mid in CHECKING else None; return {"ok": True}
    if b.get("do") != "use":
        return {"error": "unknown"}
    return put(mid, values, b)


def put(mid, values, b=None):
    try:
        f = facts(mid) if K.inuse._tools() else None
    except Exception as e:
        K.log("modelpage: " + type(e).__name__); f = None
    if not f:
        return {"error": "The settings of this model can\u2019t be changed here."}
    values, no = check(f, values)
    if no:
        return {"error": no}
    new = lines(f, values)
    if not new:
        return {"ok": True, "same": True}
    if f.get("own"):
        return ownengine.apply(mid, new, b or {}, {"ctx": values.get("ctx") if "ctx" in values else None, "kv": values.get("kv")})
    r = K.inuse.apply(mid, new, b or {}, {"ctx": values.get("ctx") if "ctx" in values else None, "kv": values.get("kv")}, lambda: _note(mid, [i for i in _by(mid) if i not in values] + [i for i, v in values.items() if v is not None]))
    return r
