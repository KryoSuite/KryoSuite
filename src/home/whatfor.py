# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""whatfor.py - nothing is made before it is known what. "Are you able to write a short and sweet program for me?" started the program maker on a laptop, with nothing to make.
The rule: a message made only of general words (asking, making, "short", "nice", the thing itself) names no subject. Then KryoSuite answers at once and asks one question with examples. One word more ("dice") and the maker starts as always, also when the wish is worded as a question."""
import re

K = None
_w = lambda s: frozenset(s.split())
THING = {
    "program": _w("program programs app apps application applications software script scripts tool tools code coding programming programm programme programmieren anwendung skript"),
    "game": _w("game games spiel spiele"),
    "page": _w("web page pages website websites webpage webpages site sites webseite webseiten"),
    "picture": _w("picture pictures image images drawing drawings painting paintings pic pics photo photos art artwork illustration illustrations bild bilder foto fotos zeichnung"),
    "song": _w("song songs music track tracks lied lieder musik"),
    "video": _w("video videos clip clips movie movies film films animation animations"),
    "3d": _w("3d 3-d figurine figurines")}
VERB = {"draw": "picture", "paint": "picture", "drawing": "picture", "painting": "picture", "zeichnen": "picture", "zeichne": "picture", "malen": "picture", "male": "picture", "code": "program", "program": "program", "programmieren": "program", "compose": "song"}
MAKE = _w("write make create build code program develop generate draw paint compose produce design writing making creating building coding programming drawing painting composing generating"
          " schreib schreibe schreiben mach mache machen erstell erstelle erstellen bau baue bauen programmiere programmieren zeichne zeichnen male malen komponiere komponieren")
WANT = _w("want need i'd have get give brauche will möchte hätte")
ABLE = re.compile(r"(?i)\b(?:can|could|are|r|able|possible|know how|capable|would|will|do) (?:you|u|i|we|to|of|it)\b|\b(?:able|know how|possible) to\b|\bcapable of\b|\b(?:kannst|könntest|würdest) du\b|\bbist du in der lage\b")
PLAIN = MAKE | WANT | frozenset(VERB) | _w("do please like love web pls hey hi hello hallo ok okay so and or just maybe now then today well um hmm kryosuite also even actually really here there a an the some any one is are r be was were am i'm im if whether wondering tell me us my mine our for to of in on at with"
    " can could would will should you u i we let's lets able possible capable know how good short sweet simple small little quick quickly nice cool fun easy tiny basic great new own beautiful pretty cute neat kind sort type something anything stuff things thing bit lil sure thanks thank"
    " model models object objects figure figures pc computer laptop windows desktop machine python javascript js html c# c++ java"
    " bitte mal kannst könntest würdest du mir uns ein eine einen ich kurz kurzes kurze kleines kleine kleiner schönes schöne einfaches einfache nettes nette neues neue für und oder gern gerne etwas lage bist der zu auch hier jetzt heute")
HOWTO = re.compile(r"(?i)\bhow (?:can|do|could|would|should|did) (?:i|we|you|u|one)\b|\bhow to\b(?<!know how to)|\bwie (?:kann|macht|schreibt|geht)\b")
NAMED = re.compile(r"(?i)[\w-]+\.(?!js\b)[a-z][a-z0-9]{1,5}\b|[\\/\"\u201c\u201e]|\bcalled\b|\bnamed\b")          # a file, a folder or a name is a subject
SAY = {   # can, what is asked, examples
    "program": ("write small programs for this PC", "What should it do?", "a dice roller, a timer for cooking, or a shopping list"),
    "game": ("make small games", "What kind of game?", "a memory game, a snake game, or a quiz about animals"),
    "page": ("make web pages", "What should it be about?", "a birthday invitation, a page for a small shop, or a trip plan"),
    "picture": ("make pictures", "What should be in it?", "a fox in the snow, a castle at night, or a bowl of fruit"),
    "song": ("make songs", "What should it be about, and how should it sound?", "a calm piano piece, a happy birthday song, or a rock song about the sea"),
    "video": ("make short videos", "What should happen in it?", "waves on a beach, a cat chasing a leaf, or a train in the rain"),
    "3d": ("make 3D models", "What should it be?", "a small dragon, a coffee cup, or an old car")}
NEEDS = {"picture": "pictures", "song": "music", "video": "video", "3d": "3d"}


def words(t):
    return re.findall(r"[a-zäöüß0-9][a-zäöüß0-9'#+-]*", t.lower().replace("\u2019", "'"))


def thing(t):
    """(which maker, whether it was asked as an ability), when the message names no subject; else None."""
    if not t or len(t) > 220 or HOWTO.search(t) or NAMED.search(t):
        return None
    s = re.sub(r"(?i)\b(?:is|would) it (?:be )?possible (?:for you )?to\b", "can you", t); ws = words(s)
    if not ws or any(w not in PLAIN and not any(w in v for v in THING.values()) for w in ws):
        return None
    got = [k for k in ("3d", "video", "song", "picture", "game", "page", "program") if any(w in THING[k] for w in ws)] or [VERB[w] for w in ws if w in VERB]
    able = bool(ABLE.search(s)); ws += ["want"] * bool(re.search(r"(?i)\bdo (?:me )?(?:an?|some)\b|\bwould (?:like|love)\b", s))
    if not got or not any(w in MAKE or w in WANT for w in ws):
        return None
    return (got[0] if got[0] != "program" or len(got) < 2 else got[1]), able


def _texts(chat, role):
    return [m["content"] for m in chat.get("messages") or [] if m.get("role") == role and isinstance(m.get("content"), str)]


def spoken_of(chat):
    """What should be made may stand further up: then the model decides, as always."""
    for t in _texts(chat, "user")[:-1][-4:]:
        ws = words(t)
        if thing(t) is None and any(w in MAKE or any(w in v for v in THING.values()) for w in ws):
            return True
    last = _texts(chat, "assistant")[-1:]
    return bool(last and "?" in last[0][-300:] and not chat.get("_whatfor") and any(w in v for v in THING.values() for w in words(last[0][-400:])))


NO = re.compile(r"(?i)^\W*(?:no|nope|nah|nothing|never ?mind|forget it|stop|cancel|later|not now|nein|nichts|egal|lass|vergiss|thanks?|thank you|danke)\b")


def _count(chat):
    return sum(m.get("role") == "user" and not m.get("auto") for m in chat.get("messages") or [])


def answered(chat, t):
    """The message right after our question, when it says what: "a dice roller" -> "make me a program: a dice roller". Else None. Alone, those words don't tell the program maker that they are for it."""
    w = chat.get("_wish") or {}
    return "make me a %s: %s" % (w["what"], t) if w.get("n") == _count(chat) and t else None


def _keep(chat, t):
    """Was this the answer to our question? Not when it is a no, a question, or names another thing to make."""
    what = chat.pop("_whatfor", None); chat.pop("_wish", None); ws = words(t or "")
    if what in ("program", "game") and ws and len(ws) <= 80 and not NO.search(t) and "?" not in t and not any(w in THING[k] for w in ws for k in THING if k not in ("program", "game")):
        chat["_wish"] = {"what": what, "n": _count(chat)}


def first(chat, emit):
    """True = asked back, nothing was started."""
    last = (chat.get("messages") or [{}])[-1]; t = last.get("content") if isinstance(last.get("content"), str) else ""
    if last.get("role") != "user" or last.get("auto") or last.get("source") not in (None, "kryosuite"):
        return False
    x = thing(t)
    if not x or K.ho_active(chat) or spoken_of(chat):
        _keep(chat, t)
        return False
    what, able = x
    if what in NEEDS and not K.places.tool(NEEDS[what]):          # no maker here: the model says so, as before
        return False
    import showme
    can, ask, ex = SAY[what]; chat["_whatfor"] = what
    return showme._say(chat, emit, "%s %s\n\nFor example: %s." % ("Yes, I can %s." % can if able else "Gladly.", ask, ex))
