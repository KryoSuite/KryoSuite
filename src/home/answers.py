# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# answers.py - questions about KryoSuite, its models or this PC get the real facts, and what the model can't know can be looked up.
# The server decides, so it works with small models too. Other questions get nothing extra: no text, no waiting.
# What the server sends out by itself: only fixed words of our own (AI models with this card's memory, the version of a program from PROGRAMS, the year).
# For anything else it asks what to search for, and sends what the person writes after "look up". It never suggests words from a question: a name written small can't be told from any other word.
import datetime, json, os, re, sys, threading, time, uuid
import talk

K = None
SEARCH = True       # False = facts only: the server never searches and never offers to
LOOK = "look_"      # the calls that were made here begin with this
LONG = 600          # longer than this is a text to work on, not a question


def start(k):
    global K
    K = k


# ---------------------------------------------------------------- what kind of question is it
# "model" alone is a 3D print, a car or a person: it needs a clear sign that an AI is meant
_ADJ = r"(?:better|best|good|local|bigger|smaller|smarter|faster|quicker|stronger|other|another|different|newer|newest|latest|new|which|what|your|this)"
MODELS = re.compile(r"\b(?:ai|llm|chat|language|uncensored) (?:chat |language )?models?\b(?! who\b)|\b%s (?:local |uncensored |chat )*(?:ais?|llms?)\b(?=\W*$| (?:is|are|do|does|can|could|should|would|to|for|than|here|on|runs?|i|we)\b)|\bsmarter (?:model|one)\b|\bmodels?\b.*\b(?:uncensored|tok/s|kryo ?suite|llm)\b|\b(?:uncensored|kryo ?suite|llm)\b.*\bmodels?\b|"
                    r"\b(?:what|which) (?:\w+ )?(?:are|r) (?:you|u)(?: (?:running|based|using|built)(?: on)?)?\W*$|\bwho (?:are|r) (?:you|u)\W*$|\bwhat model (?:do|are) you\b|\bare you (?:uncensored|censored|the (?:best|latest|newest)(?: model)?\W*$)|"
                    r"\b(?:better|smarter|faster|newer|stronger|quicker) (?:model |one |ai )?(?:than|version of) (?:you|yourself|this ai)\b(?! \w)|\b(?:better|smarter|faster|stronger|other|different) model (?:(?:that |which )?(?:i|we) (?:can|could|should) (?:use|run|switch to))(?: (?:here|instead|now|on (?:this|my) (?:pc|computer)))?\W*$|"
                    r"^\W*(?:\w+\W+)?(?:you|u)(?:'re| are|r)? (?:so |too |really |very |kinda |pretty )*(?:slow|dumb|stupid|useless)\b|\bwhy (?:are|r) (?:you|u) (?:so |this )?slow\b" % _ADJ, re.I)
PC = re.compile(r"\b(?:my|this) (?:pc|computer|laptop|rig|graphics cards?|gpus?|video card)\b|\b(?:how much|what) (?:v?ram|graphics card|gpu)\b.*\b(?:i|my|this)\b", re.I)
APP = re.compile(r"\bkryo ?suite\b|\bwhat (?:else |all )?can (?:you|u) do\W*$", re.I)
CAN = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|so|and|but|please|kryo)\W+)*(?:can|could|do|are) (?:you|u|i)\b|\bis there a way to\b|\bwhere (?:is|are|do i|can i)\b|\bhow (?:do|can) i\b", re.I)
ASKS = re.compile(r"\?|^\W*(?:(?:hey|hi|ok|okay|so|and|but|please)\W+)*(?:who|what|whats|what's|when|where|which|why|how|is|are|was|were|did|do|does|has|have|will|can|could|any)\b", re.I)
# signs of time, never a list of topics
NEWS = re.compile(r"^\W*(?:newest|latest)\b|\b(?:the|what's|whats|is|are) (?:\w+ )?(?:latest|newest|most recent)\b|\b(?:is|are|did|has|have)\b.{2,60}\b(?:out|released|announced|available) (?:yet|already|now)\b|\bcome out yet\b", re.I)
NOW = re.compile(r"\b(?:right now|currently|as of (?:now|today)|up[- ]to[- ]date|these days|this (?:week|month|year)|(?:just|recently) (?:released|announced|came out))\b", re.I)
FIRST = re.compile(r"\b(?:i|i'm|im|i've|i'd|i'll|me|myself|we|we're|us|let's|my|our|mine|ours|he|she|his|her|hers|him|they|their|them|your|yours)\b", re.I)
HOW = re.compile(r"\bhow (?:do|can|to|would|should)\b", re.I)
NEWER = re.compile(r"\b(?:newer|newest|latest|just released|came out|out yet|released yet|what's new|whats new)\b", re.I)
UNSURE = re.compile(r"\b(?:my|the) (?:knowledge|training)(?: data)?(?: \w+)? ?(?:cut-?off|only goes|goes up|ends|stops|is limited)|\bknowledge cut-?off\b|\bas of my (?:last|latest|knowledge|training)\b|"
                    r"\b(?:don't|do not|can't|cannot|can not|unable to) (?:have|access|browse|check|look up|search|get|provide|give)\b.{0,50}\b(?:real[- ]time|live|current|up[- ]to[- ]date|latest|internet|web|online)\b|"
                    r"\bi(?:'m| am) not (?:aware of|familiar with|sure (?:who|when|whether|if (?:it|that|there|this)))\b|\bi (?:don't|do not) (?:know(?! (?:what|which|who|how) (?:you|your)\b)|have (?:any )?(?:information|details|data)\b)", re.I)
# the person says it themselves: "look up ...", "search the web for ..."
TOLD = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|yes|and|then|just|please|can you|could you|will you|would you)\W+)*(?:(?P<it>look (?:it|this|that) up)|look up|google(?= for\b|:)|search (?:the (?:web|internet|net)|online)|(?:look|check) online)\b(?: for\b)?(?P<rest>.*)$", re.I | re.S)
# ... but this is about their own things, not about the web
OWN = re.compile(r"^\W*(?:to|at|from)\b|\b(?:files?|folders?|documents?|docs?|attach\w*|lists?|chats?|notes?|calendar|e?-?mails?|inbox|invoices?|photos?|pictures?|contacts?|messages?|pc|computer|laptop|disk|drive|here|above|below)\b", re.I)
# programs whose newest version may be looked up without asking: what is sent is only the name as it stands here
PROGRAMS = {"blender": "Blender", "python": "Python", "windows": "Windows", "nvidia driver": "NVIDIA driver", "amd driver": "AMD driver", "nvidia drivers": "NVIDIA driver", "amd drivers": "AMD driver", "firefox": "Firefox", "chrome": "Google Chrome", "node": "Node.js", "node.js": "Node.js", "git": "Git", "gimp": "GIMP", "krita": "Krita", "inkscape": "Inkscape",
            "libreoffice": "LibreOffice", "obs": "OBS Studio", "vlc": "VLC", "cura": "UltiMaker Cura", "prusaslicer": "PrusaSlicer", "orcaslicer": "OrcaSlicer", "freecad": "FreeCAD", "fusion 360": "Autodesk Fusion", "unity": "Unity", "unreal engine": "Unreal Engine", "godot": "Godot", "vs code": "Visual Studio Code", "llama.cpp": "llama.cpp", "comfyui": "ComfyUI", "audacity": "Audacity", "steam": "Steam", "discord": "Discord"}
_PROG = "(%s)" % "|".join(re.escape(k) for k in sorted(PROGRAMS, key=len, reverse=True))
VERSION = re.compile(r"\b(?:latest|newest|current|most recent|newer|new) (?:stable )?(?:version|release|update) (?:of|for) %s(?:\W*$|\W+(?:right now|now|out)\W*$)|\b(?:latest|newest|most recent) %s(?: (?:version|release|update))?\W*$" % (_PROG, _PROG), re.I)


def _flat(t):
    return re.sub(r"[ \t]+", " ", (t or "").replace("\u2019", "'")).strip()


def asked(chat):
    """The person's last message, if it is typed and short. '' = something else (an attachment, a long text, one of our own notes)."""
    m = next((m for m in reversed(chat.get("messages") or []) if m.get("role") == "user" and not m.get("auto")), None)
    if not m:
        return None, ""
    c = m.get("said") if m.get("mid") else m.get("content")
    if not isinstance(c, str) or len(c) > LONG or "```" in c:
        return m, ""
    return m, _flat(c)


_named = {"t": 0.0, "re": None}


def _names():
    """The model names people may say, from what is here and what can be added. Read once in a while, without asking the engine."""
    if time.time() - _named["t"] > 600:
        got = [str(v[0]) for v in K.MODEL_LABELS.values()]
        try:
            got += [str(v.get("name") or "") for v in K.names.table().values()]
            p = getattr(K, "more_file", lambda: None)()
            if p:
                with open(os.path.join(os.path.dirname(p), "features_offers.json"), encoding="utf-8") as f:
                    got += [str(x.get("of") or "") for x in json.load(f)["features"]]
        except (OSError, ValueError, AttributeError):
            pass
        w = {m[1].lower() for m in (re.match(r"(?:\w+ )?([A-Za-z]{4,})[- ]?\d", x) for x in got) if m}
        _named.update(t=time.time(), re=re.compile(r"\b(?:%s)(?:[- ]\d)?[\w.]*" % "|".join(map(re.escape, sorted(w))), re.I) if w else None)
    return _named["re"]


SPEED = re.compile(r"(?i)\bhow (?:fast|quick|slow) (?:are|r) (?:you|u)\b|\b(?:are|r) (?:you|u) (?:\w+ )?(?:faster|slower|quicker|slow|fast)\b|\bwhy (?:are|r) (?:you|u) (?:so |this |that )*(?:slow|fast)\b|\b(?:you'?re|you are|you got|you feel|you seem) (?:\w+ ){0,2}(?:faster|slower|quicker|slow)\b"
                   r"|\b(?:how many|what(?:'s| is| are)?(?: your| the)?) (?:tok(?:en)?s?|words|t)\s?(?:/|per|a)\s?(?:s|sec|second)\b|\byour (?:\w+ )?(?:speed|tok/s)\b|\bwie schnell bist du\b")


def about(t):
    """Which facts belong to it: models, pc, app, speed."""
    out = [k for k, r in (("models", MODELS), ("pc", PC)) if r.search(t)]
    if SPEED.search(t):
        return [k for k in out if k == "pc"] + ["speed"]        # "how fast are you now": its own numbers, no list of models
    if "models" not in out and (ASKS.search(t) or talk.chooses(t)) and K and _names():
        said = {x.lower() for x in _names().findall(t)}
        if len(said) > 1 or said and re.search(r"\b(?:models?|ai|uncensored|better|faster|smarter|newer|out|released|run|switch|use|pick|compare)\b", t, re.I) and any(re.search(r"\d", x) for x in said):
            out.append("models")
    if "models" not in out and talk.which(t):
        out.insert(0, "models")
    if "pc" in out and not talk.asks(t):
        out.remove("pc")
    if "models" in out and not SELF.search(t) and not talk.chooses(t):        # talk about a model, no question which one to use
        out.remove("models")
    if (APP.search(t) or (CAN.search(t) and len(t.split()) <= 14)) and talk.asks(t):
        out.append("app")
    return out


def outdated(t):
    """Does it ask for something that changes with time?"""
    if not ASKS.search(t) or HOW.search(t):
        return False
    y = datetime.date.today().year
    return bool(NEWS.search(t) or not FIRST.search(t) and (NOW.search(t) or any(int(x) >= y for x in re.findall(r"\b20\d\d\b", t))))


# ---------------------------------------------------------------- the search words
_PRIVATE = re.compile(r"https?://\S+|www\.\S+|\S+@\S+|\b[A-Za-z]:[\\/]\S*|\\\\\S+|\S*[\\/]\S+[\\/]\S*|\+?\d[\d ().-]{6,}\d|\b\d{5,}\b|\"[^\"]*\"")
_SMALL = set("""a an the is are was were be been do does did has have had can could will would should shall may might to of in on at for from with by and or but if then than that this these those it its it's what's whats who's
i i'm im me my we us our you your u he she they them his her their there here what which please tell show give know want need let's lets hey hi hello ok okay so just really very about any some up look search web internet online google check find out
yet already year month week right now currently thanks thank kryosuite""".split())


def words(t):
    """Up to eight words without the small ones, addresses, paths and long numbers."""
    out = []
    for w in re.findall(r"[^\W_][\w.+#'-]*", _PRIVATE.sub(" ", t)):
        w = re.sub(r"'s$", "", w.strip(".'-"))
        if w and w.lower() not in _SMALL and w.lower() not in [x.lower() for x in out]:
            out.append(w)
    return " ".join(out[:8])


# Only these public names may go out by themselves. _names() is for recognising a question: it also holds names the person gave their own models.
FAMILIES = {x.lower(): x for x in ("Qwen", "Gemma", "Llama", "Mistral", "Glimmer", "DeepSeek", "Phi", "Granite", "Nemotron", "Codestral")}
_FAMILY = re.compile(r"\b(%s)(?=[\d\W]|$)" % "|".join(FAMILIES), re.I)
_BUILD = re.compile(r"\W*(?:(?:please|can you|could you|i want you to|help me)\s+)*(?:write|build|make|create|code|program|develop|design)\b", re.I)


def own(t, kinds):
    """The search the server may do by itself, in our own fixed words. '' = none."""
    if not ASKS.search(t):
        return ""
    y = datetime.date.today().year
    v = VERSION.search(t)
    if v:
        return "latest version %s %d" % (PROGRAMS[next(x for x in v.groups() if x).lower()], y)
    if "models" in kinds and NEWER.search(t) and (re.search(r"\b(?:models?|llms?)\b", t, re.I) or _FAMILY.search(t)):
        gb = 0
        try:
            gb = max([round(c["total"] / 1024) for c in K.hardware.rows()] or [0])
        except Exception:
            pass
        said = _FAMILY.search(t)
        if said:                            # spelled as in our list, never as the person wrote it
            return "newest %s AI model release %d" % (FAMILIES[said[1].lower()], y)
        return "newest local AI chat model GGUF %s%d" % ("%d GB " % gb if gb else "", y)
    return ""


def told(t):
    """What to search for when the person says "look up": their words, '' = ask for them, None = it isn't about the web."""
    m = TOLD.search(t)
    if not m:
        return None
    rest = m["rest"]
    if m["it"] and not rest.startswith(":"):        # "look it up": what follows is something else
        return ""
    rest = re.split(r"[.?!;](?:\s|$)|\n", rest.lstrip(" :,"), maxsplit=1)[0]
    if FIRST.search(rest) or OWN.search(rest):
        return None
    q = words(rest)
    return None if not q and re.search(r"\b(?:can|could|will|would) you (?:search|look online|check online)\b", t, re.I) else q       # that asks whether it can


# ---------------------------------------------------------------- the facts
def _view(stopped=lambda: False):
    """What Add features shows, best for this PC first. None = not part of this setup."""
    ask, there = getattr(K, "more_ask", None), getattr(K, "more_file", None)
    if not (ask and there and there()):
        return None
    end = time.time() + 3       # the first time KryoSuite looks at this PC for a moment
    while True:
        v = ask({"do": "view"})
        if not v.get("ok") or not v.get("looking") or time.time() > end or stopped():
            return v if v.get("ok") else None
        time.sleep(0.2)


def _speed(m):
    return "about %d words a second%s" % (round(m["speed"] * 0.75), ", measured on this PC" if m.get("speed_measured") else "") if m.get("speed") and m.get("speed_measured") else "speed not measured yet"


def _one(m):
    good = str(m.get("best") or m.get("about") or "").strip()
    return "%s (%s, %s)%s" % (m.get("name") or m["label"], "uncensored" if m.get("uncensored") else "may refuse some topics", _speed(m), ": " + good if good else "")


def _same(row, m):
    """Is this model in the list the one of that row?"""
    try:
        of = K._more["it"].feature(row["id"]).get("of")
        path = K.ini_sections().get(m["id"], {}).get("model", "")
        same, free = sys.modules["rules"].family(of, os.path.basename(path) + " " + m["label"]) if of else (False, False)
        return same and (free or not row.get("uncensored"))
    except Exception:
        return False


SELF = re.compile(r"\b(?:what|which) (?:\w+ )?(?:are|r) (?:you|u)\b|\bwho (?:are|r) (?:you|u)\b|\bwhat model (?:do|are) you\b", re.I)


def _models(chat, stopped=lambda: False, me_only=False):
    rows, now = K.models(), K.answer_model(chat)
    me = next((m for m in rows if m["id"] == now), None)
    lines, seen, others = [], {me.get("line") if me else None}, []
    for m in rows:
        if m.get("line", m["id"]) not in seen and m.get("section") != "Game":
            seen.add(m.get("line", m["id"])); others.append(m)
    lines.append("You are running as: %s" % (_one(me) if me else now))
    if me_only:
        return lines
    lines.append("Also on this PC, chosen in the model list at the top: " + "; ".join(_one(m) for m in others[:5]) if others else "No other chat model is on this PC.")
    v = _view(stopped)
    if v is None:                   # everything is here already: the order of the model list is the order of our choice
        first = K.settings()["default_model"]          # the person's own everyday model comes first, then the order of the list
        best = next((m for m in rows if m["id"] == first), None) or next((m for m in rows if m.get("section") != "Game"), None)
        if best and me and best.get("line", best["id"]) == me.get("line", me["id"]):
            lines.append("THE PICK: the one in use is the first choice on this PC." + (" For another strength: %s." % others[0]["label"] if others else ""))
        elif best:
            lines.append("THE PICK: %s, already on this PC." % _one(best))
        return lines
    coming = [r for r in v["rows"] if r["group"] == "Chat and coding" and r["state"] in ("loading", "waiting", "paused")]
    if coming:
        lines.append("Being added right now: " + ", ".join(r["name"] for r in coming))
    good = [r for r in v["rows"] if r["group"] == "Chat and coding" and r["state"] in ("off", "on", "here") and r["uncensored"] and r["runs"] in ("well", "") and not r.get("short")]
    if v.get("looking") or not good:
        lines.append("Which other model suits this PC best isn't known yet. Settings, Add features shows the list, best first.")
        return lines
    top = good[0]
    where = "is on this PC already, choose it in the model list at the top" if top["state"] != "off" else "Settings, Add features, then Add%s" % ("; %s to download%s" % (top["size"], ", " + top["time"] if top.get("time") else "") if top.get("size") else "")
    if me and _same(top, me):
        lines.append("THE PICK: the model in use, %s, is already the best one for this PC in KryoSuite's list." % top["name"])
        rest = [r for r in good[1:] if not _same(r, me)]
    else:
        lines.append("THE PICK, best of KryoSuite's list for this PC: %s. %s %s How: %s." % (top["name"], top["what"], (top.get("why") or "").strip(), where))
        rest = good[1:]
    if rest:
        lines.append("Next in line, for another strength: " + "; ".join("%s (%s; %s)" % (r["name"], r["what"].rstrip("."), "not on this PC yet: Settings, Add features, then Add" if r["state"] == "off" else "on this PC already, in the model list at the top") for r in rest[:3]))
    return lines


def _entries():
    import features as f
    if hasattr(f, "help_page"):
        rows = f.help_page(K).get("entries") or []
        if rows:
            return [(e["name"], e.get("what") or "", e.get("say") or [], e.get("how") or []) for e in rows]
    return [(e["name"], e.get("purpose") or "", e.get("synonyms") or [], e.get("path") or []) for e in f.build(K)["features"] if not e.get("auto") and not e["id"].startswith(("model:", "setting:"))]


def _stem(w):
    return re.sub(r"(?:ing|es|s)$", "", w) if len(w) > 4 else w


_PLAIN = (_SMALL - {"search", "web", "internet", "online"}) | set("make use add get app program good work how where when who why there way change turn switch set open find see kryo suite".split())


def _app(t, sure):
    """The two parts of KryoSuite the question is most likely about."""
    low = " %s " % re.sub(r"[^\w']+", " ", t.lower())
    mine = {_stem(w) for w in low.split() if w not in _PLAIN}
    rows = [(n, what, say, how, "") for n, what, say, how in _entries()]
    v = _view() if sure or mine & {_stem(w) for w in "search web voice microphone browser talk speak internet".split()} or re.search(r"\b(?:web|internet|online)\b", low) else None
    for r in (v or {}).get("rows", []):
        if r["group"] != "Chat and coding":
            rows.append((r["name"], r["what"], [], [], "on this PC already" if r["state"] in ("on", "here") else "not on this PC yet: Settings, Add features, then Add"))
    marks = []
    for n, what, say, how, state in rows:
        name = {_stem(w) for w in re.findall(r"\w+", n.lower()) if w not in _PLAIN}
        hit = mine & (name | {_stem(w) for s in say for w in s.lower().split()})
        if not sure and len(hit) < 0.6 * len(mine):         # most of the question is about something else
            continue
        k = 3 * len(mine & name) + sum(3 if " " in s else 2 for s in say if " %s " % s.lower() in low) + len(mine & {_stem(w) for w in re.findall(r"\w+", what.lower())})
        if k >= (3 if sure else 2 if hit and len(hit) == len(mine) else 5):
            marks.append((k, n, what, how, state))
    marks.sort(key=lambda x: -x[0])
    out = ["%s: %s%s%s" % (n, what[:260], " How: " + " > ".join(map(str, how))[:200] if how else "", " (%s)" % state if state else "") for k, n, what, how, state in marks[:2]]
    if sure and not out:
        off = [r["name"] for r in (v or {}).get("rows", []) if r["group"] != "Chat and coding" and r["state"] == "off"]
        out = ["KryoSuite is an app that runs AI on this PC: chats, writing, code, programs and pages, files on this PC. Its Help (the ? tab) explains every part."] + (["Can be added under Settings, Add features: " + ", ".join(off)] if off else [])
    return out


def _pace(chat):
    """What this PC measured itself: this model's last answer, its last ten, and the ones before. Nothing measured = said so."""
    mid = K.answer_model(chat); me = K.names.label(mid); r = K.speed_runs(mid)
    before, other = chat.get("ran_before"), []          # after a change of model the two are put side by side
    if before and before != mid:
        b = [x[0] for x in K.speed_runs(before)[-10:]]
        if b and r:
            x, y = sorted(b)[len(b) // 2], sorted([x[0] for x in r[-10:]])[len(r[-10:]) // 2]
            other = ["The model before, %s, wrote %.1f tokens a second on this PC; %s writes %.1f. So it is %s now. This is measured: answer with these two numbers." % (K.names.label(before), x, me, y, "about the same" if abs(y / x - 1) < .08 else "%.1f times as fast" % (y / x) if y > x else "slower")]
        elif b:
            other = ["The model before, %s, wrote %.1f tokens a second on this PC. %s isn't measured yet: say that its speed shows at the top after this answer." % (K.names.label(before), sorted(b)[len(b) // 2], me)]
        if other:
            return other
    if len(r) < 2:
        return ["Speed of %s on this PC: not measured often enough yet (%s). Say that you don't know it yet, and that it shows at the top after some answers. Name no number." % (me, "1 longer answer" if len(r) == 1 else "%d longer answers" % len(r))]
    mid_ = lambda v: sorted(v)[len(v) // 2]; new, old = [x[0] for x in r[-10:]], [x[0] for x in r[:-10][-30:]]
    say = lambda n: "%d tokens a second (about %d words)" % (round(n), round(n * 0.75))
    out = ["Measured on this PC for %s: last longer answer %s; usual over the last %d answers %s." % (me, say(r[-1][0]), len(new), say(mid_(new)))]
    if len(old) >= 5:
        d = 100 * (mid_(new) / mid_(old) - 1)
        out.append("Before that, over %d answers: %s. So it is %s." % (len(old), say(mid_(old)), "about the same as before" if abs(d) < 8 else "%d%% %s than before" % (abs(round(d)), "faster" if d > 0 else "slower")))
    else:
        out.append("There aren't enough earlier answers to say whether it got faster or slower.")
    out.append("Only these numbers are measured. The cause of a change isn't known from them: name none as certain, and give no other figure.")
    return out


def pace_first(chat, emit):
    """"are you faster now?" is answered by KryoSuite itself, with the two measured numbers and without the model: a small one only repeated our note. True = the answer is given."""
    last = (chat.get("messages") or [{}])[-1]
    if last.get("role") != "user" or last.get("auto") or last.get("source") not in (None, "kryosuite"):
        return False
    m, t = asked(chat)
    if m is not last or not t or about(t) != ["speed"] or len(t.split()) > 30 or re.search(r"(?i)\b(?:why|how come|make|improve|fix|speed up|and (?:then|also|please))\b", t):
        return False          # a cause or a job is asked for: that is the model's
    me = K.answer_model(chat); name = K.names.label; runs = [x for x in K.speed_lines()]
    mine = [x[1] for x in runs if x[0] == me][-10:]; sp = K.state.get("last_speed") or {}
    if not mine and sp.get("model") == me and sp.get("write_tps") and (sp.get("written") or 0) >= 20:
        mine = [sp["write_tps"]]
    past = next((x[0] for x in reversed(runs) if x[0] != me), None); past = chat.get("ran_before") if chat.get("ran_before") not in (None, me) else past
    old = [x[1] for x in runs if x[0] == past][-10:]; mid = lambda v: sorted(v)[len(v) // 2]; n = lambda v: ("%.1f" % v if v < 30 else "%d" % round(v)) + " tokens/s (about %d words a minute)" % (round(v * 45 / 5) * 5)
    if not mine:
        say = "I can't say yet: **%s** hasn't written a long enough answer on this PC. Ask me something that takes a few sentences, then ask again." % name(me) + (" The model before, **%s**, wrote %s." % (name(past), n(mid(old))) if old else "")
    elif not old:
        say = "**%s** writes %s on this PC. No other model was measured here in the last 30 days, so there is nothing to compare it with." % (name(me), n(mid(mine)))
    else:
        a, b = mid(mine), mid(old); q = a / b
        say = ("About the same." if abs(q - 1) < .08 else "Yes, about %.1f times as fast." % q if q >= 1.1 else "Yes, a little." if q > 1 else "No, slower than before.") + "\n\n- Now: **%s**, %s\n- Before: **%s**, %s\n\nBoth measured on this PC." % (name(me), n(a), name(past), n(b))
    import showme
    return showme._say(chat, emit, say)


def facts(chat, t, kinds, stopped=lambda: False):
    out = []
    for k, f in (("speed", lambda: _pace(chat)), ("models", lambda: _models(chat, stopped, bool(SELF.search(t)))), ("pc", lambda: ["This PC. " + K.hardware.pc_said()]), ("app", lambda: _app(t, bool(APP.search(t))))):
        if k in kinds or k == "pc" and "models" in kinds and not SELF.search(t):
            try:
                out += f()
            except Exception as e:          # an answer without this fact is better than none
                K.log("answers, %s: %s: %s" % (k, type(e).__name__, str(e)[:160]))
    return out


HEAD = "[KryoSuite looked these facts up on this PC just now; the user didn't write them. Use them if they fit the question, else leave them out without a word. "
PICK = "Only if the user asks which model is better or which to use: name ONE pick from here with one reason and how to get it. Don't introduce yourself. Never add model names or numbers that aren't here or in search results. "
SAID = "Answer the question itself in the first sentence, in two to four short sentences."
END = "Answer the question itself in the first sentence, in two to four short sentences.]\n"
FOUND = "[KryoSuite is looking this up on the web for you; the results come next. Answer from them. Give the answer itself, with the numbers or names from the page, say that you looked it up, and give the address of the page you used. If they don't answer it, say so.]"


WEB = "\n[First say what the page says about newer models. A model that only the page names isn't in KryoSuite's list: no size, no download time and no Add features for it.%s]"
BELOW = " THE PICK below is a different model; name it as what runs well here today."


def give(content, extra):
    """The message as the model reads it. The chat itself keeps the person's words only."""
    if isinstance(content, list):
        return content + [{"type": "text", "text": "\n\n" + extra}]
    return "%s\n\n%s" % (content, extra)


# ---------------------------------------------------------------- the search the server does
_down = {"until": 0.0}
MOST = 6.0          # seconds: then the answer starts without it


def call(name, args, cid, key):
    """In place of registry.call: a search of the server has its own thread, so it never holds up the tools or another chat, and Stop counts at once."""
    if not str(cid).startswith(LOOK):
        import mcp_client
        try:
            return K.registry.call(name, args, lambda: key in K.state["stops"])
        except mcp_client.Stopped:          # the step itself ends, not only the answer
            return {"content": [{"type": "text", "text": "Not done: the user pressed Stop."}]}
    import lookup
    box = {}

    def work():
        try:
            box["hits"] = lookup.search(args.get("query") or "", 8)
            _down["until"] = 0.0            # also when it came too late for this answer: the next one gets it
        except Exception as e:
            box["bad"] = type(e).__name__
    th = threading.Thread(target=work, daemon=True)
    end = time.monotonic() + MOST
    th.start()
    while th.is_alive() and time.monotonic() < end and key not in K.state["stops"]:
        th.join(0.1)
    if key in K.state["stops"]:
        out = "Not done: the user pressed Stop."
    elif box.get("hits"):
        out = json.dumps([{"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:300]} for x in box["hits"]], indent=1, ensure_ascii=False)
    elif "hits" in box:
        out = "Nothing was found for these words. Say so, then answer from what you know. Never present a guess as something you looked up."
    else:
        _down["until"] = time.time() + 600
        out = LATE + " Say so in one short sentence, then answer from what you know. Never present a guess as something you looked up."
    return {"content": [{"type": "text", "text": out}]}


LATE = "The web search didn't answer in time."


# ---------------------------------------------------------------- the two places in run_direct
def _tool(tools):
    return next((t["function"]["name"] for t in tools or [] if t["function"]["name"].endswith("web_search")), None)


def _search_here():
    P = sys.modules.get("places")
    return bool(P.tool("search")) if P else True


def _alone(chat, m):
    """Nobody sits there, or it isn't the person who wrote this: facts yes, no search and no question from us."""
    return m.get("source") not in (None, "kryosuite") or bool(chat.get("test")) or (K.ho_active(dict(chat, handsoff=False)) if chat.get("plain") else K.ho_active(chat))          # Magic is always hands-off, and someone sits there


def _call(name, q):
    return [{"id": LOOK + uuid.uuid4().hex[:12], "type": "function", "function": {"name": name, "arguments": json.dumps({"query": q}, ensure_ascii=False)}}]


def before(chat, tools, said="", key=None):
    """Before the model is asked. Puts the facts beside a new question; -> the search to do first, or None."""
    last = (chat.get("messages") or [{}])[-1]
    if last.get("role") != "user" or last.get("auto") or said:
        return None
    talk.fresh(key)
    try:
        for m in chat["messages"]:          # only the newest question carries facts
            m.pop("facts", None)
            m.pop("quick", None)
        chat.pop("_ask_words", None)
        m, t = asked(chat)
        if m is not last or not t:
            return None
        kinds = about(t)
        mid = chat.get("model") or ""          # asked about its own drafter, a small model gets that one fact alone (names.told), no Help entry on top
        if "app" in kinds and hasattr(K, "tiny_model") and K.tiny_model(mid) and K.names.told(mid, t):
            kinds = [k for k in kinds if k != "app"]
        rows = facts(chat, t, kinds, lambda: key in K.state["stops"]) if kinds else []
        note = [HEAD + (PICK if "models" in kinds and not SELF.search(t) else "") + END + "\n".join(rows)] if rows else []
        words = K.labels.note(chat, t) if hasattr(K, "labels") else ""          #
        if words:
            note.append(words)
        look = None
        if K.offline_only(chat):
            if SEARCH and (outdated(t) or told(t) is not None):
                note.append("[This is a private chat, so nothing is looked up online by itself. Say in one short sentence that this may have changed and that a normal chat can look it up, then tell what you know.]")
        elif SEARCH and not _alone(chat, last):
            name, wish = _tool(tools), told(t)
            if wish == "":
                chat["_ask_words"] = True
            q = wish or ""
            if wish is None and time.time() > _down["until"]:
                q = own(t, kinds)
            if q and name:
                look = _call(name, q)
                note.append(FOUND)
                if "models" in kinds:       # small models mixed the page's model with the size and the steps of ours: now they only get its name
                    pick = next((re.split(r"\.(?:\s|$)", r)[0] for r in rows if r.startswith("THE PICK")), "")
                    note = [FOUND + WEB % (BELOW if pick else "") + ("\n" + pick + "." if pick else "")]
            elif q or wish is not None:
                note.append("" if name else "[Web search is switched off for this chat. Say so in one short sentence, then tell what you know and that it may be old.]" if _search_here() else
                            "[There is no web search on this PC yet. Say so in one short sentence and offer it: Settings, Add features, \"Search the web\". Then tell what you know and that it may be old.]")
        note = [n for n in note if n]
        if note:
            last["facts"] = "\n\n".join(note)
            if look:          # a note alone never lowers the thinking
                last["quick"] = True
        return look
    except Exception as e:                  # never a reason to lose an answer
        K.log("answers: %s: %s" % (type(e).__name__, str(e)[:160]))
        return None


def thinking(chat, level):
    """The facts or the page stand beside the question already: no long thinking. Seen with a small model: it thought for minutes and never answered.
    Only for a question about models or after our own search. As soon as another tool has run it is a job, and the person's setting counts."""
    m = next((m for m in reversed(chat.get("messages") or []) if m.get("role") == "user" and not m.get("auto")), None)
    return "off" if m and m.get("quick") and not any(x.get("role") == "tool" and not str(x.get("tool_call_id")).startswith(LOOK) for x in _this_turn(chat)) else level


def _this_turn(chat):
    out = []
    for m in reversed(chat.get("messages") or []):
        if m.get("role") == "user" and not m.get("auto"):
            break
        out.insert(0, m)
    return out


def after(chat, tools, content, emit):
    """The model is done. -> its text, with the source of our search below it, or with the offer to look it up. Nothing is sent here."""
    add = ""
    try:
        turn = _this_turn(chat)
        mine = {c["id"] for m in turn for c in m.get("tool_calls") or [] if str(c.get("id")).startswith(LOOK)}
        m, t = asked(chat)
        flat = _flat(content)
        if mine:
            hits, late = [], False
            for x in turn:
                if x.get("role") == "tool" and x.get("tool_call_id") in mine:
                    hits += re.findall(r'"title":\s*"((?:[^"\\]|\\.)*)",\s*"url":\s*"(https?://[^"\s()<>\\]+)"', str(x.get("content")))
                    late = late or str(x.get("content")).startswith(LATE)
            if hits and flat and not any(re.sub(r"^https?://(?:www\.)?|/.*$", "", u) in content for _, u in hits):
                add = "\n\nPage I found: [%s](%s)" % (re.sub(r"[\[\]\\\n]", " ", hits[0][0]).strip()[:90] or "source", hits[0][1])
            elif late and flat and not re.search(r"\b(?:search|look(?:ed)? .{0,12}up|didn't answer)\b", flat, re.I):
                add = "\n\n" + LATE + " This is from memory."
        elif SEARCH and m and t and flat and not any(x.get("role") == "tool" for x in turn) and not K.offline_only(chat) and not _alone(chat, m) and not K.looks_refused({"messages": [{"role": "assistant", "content": content}]}):
            wants = chat.pop("_ask_words", False)
            if wants or ASKS.search(t) and len(flat) <= 1500 and UNSURE.search(flat):
                if _tool(tools):
                    add = "\n\nI can look this up. What should I search for? Write \"look up\" and the words, and I'll do it."
                elif not _search_here() and not chat.get("_offered") and "Add features" not in flat and getattr(K, "more_file", lambda: None)():
                    chat["_offered"] = True
                    add = "\n\nKryoSuite can look such things up once \"Search the web\" is added: Settings, Add features."
        if add:
            emit("delta", add)
    except Exception as e:
        K.log("answers: %s: %s" % (type(e).__name__, str(e)[:160]))
    return content + add
