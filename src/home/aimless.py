# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""aimless.py - a small model on a slow laptop was asked to make itself faster: 58 steps, 1 h 36 min, nothing. It opened a model file of 1.3 GB as text again and again, asked the person something and was pushed on.
1. A file that isn't text gets one line of facts. 2. and 4. live in loops.Steps (the same file again, nothing new for too long); the words are here. 3. A small model's question waits for the person. 5. "Make this model faster" is KryoSuite's own tuning."""
import os
import re

K = None
KINDS = {".gguf": "a chat model", ".safetensors": "a model file", ".zip": "a packed folder", ".7z": "a packed folder", ".rar": "a packed folder", ".exe": "a program", ".dll": "a part of a program", ".png": "a picture", ".jpg": "a picture", ".jpeg": "a picture",
         ".webp": "a picture", ".gif": "a picture", ".mp4": "a video", ".mkv": "a video", ".mp3": "a sound file", ".wav": "a sound file", ".flac": "a sound file", ".db": "a database", ".sqlite": "a database", ".stl": "a 3D model", ".glb": "a 3D model"}
WIDE = (b"\xff\xfe", b"\xfe\xff")


def start(k):
    global K
    K = k


def coding(path):
    """How a text file is to be opened; "" = it isn't a text. Looks at the first 8 KB only."""
    with open(path, "rb") as f:
        b = f.read(8192)
    if b[:2] in WIDE:
        return "utf-16"
    return "" if b"\0" in b or b[:4] == b"GGUF" else "utf-8"


def facts(path):
    """One line instead of the content: what it is, how big, and that reading it brings nothing."""
    import sizes
    name = os.path.basename(path); ext = os.path.splitext(path)[1].lower(); more = ""
    if ext == ".gguf":
        import labels
        more = "".join("; %s: %s" % (p["piece"], str(p["say"]).split(". ")[0].rstrip(".")) for p in [p for p in labels.apart(name) if p.get("known") and re.match(r"(?i)\d|i?q\d|i1|tq\d|bf?\d", p["piece"])][:3])[:230]
    return "[KryoSuite: %s is %s, %s%s. It can't be read as text, and nothing else is to be found in it. Don't open it again.]" % (name, KINDS.get(ext, "no text file"), sizes.said(os.path.getsize(path)), more)


def limit(speed):
    """Seconds a slow PC may look around without finding anything new; 0 = no limit (fast enough, or not measured yet)."""
    return int(min(600, max(180, 4000 / speed))) if speed and speed < 25 else 0


HAVE = "(KryoSuite: you already have exactly this, it stands further up. It isn't shown again. Use it, or answer.)"
TWICE = "\n\n(KryoSuite: you have opened this before in this answer and it hasn't changed. Don't open it again.)"
SAID = {"same": "It kept opening the same things and nothing new came of it, so it sums up now.", "time": "It looked around for %s and found nothing new, so it sums up now."}
SUM = "(KryoSuite, not the user: %s Use no tools now. Tell the user in two or three plain sentences what you found out and what you didn't. Don't guess numbers. End with ONE short question about what is missing, if something is. Don't mention this message.)"
WHY = {"same": "you opened the same things several times and nothing new came of it.", "time": "you have looked around for a long time and found nothing new."}
CHOICE = "Nothing new came of it. Go on looking anyway?"


def long(secs):
    return "%d seconds" % secs if secs < 60 else "1 minute" if secs < 90 else "%d minutes" % round(secs / 60)


QUESTION = re.compile(r"(?i)\?|\blet me know\b|\btell me (?:which|what|if|whether|how)\b|\bwould you like\b|\bdo you want\b|\bplease (?:choose|tell|confirm|say|provide|specify)\b|\bsag (?:mir )?bescheid\b|\bsoll ich\b")


def asks(chat, text):
    """Does a small model end with a question to the person? It can't judge for itself whether its question is needed: asked that, LFM3 said "go on" each time."""
    end = (text or "").strip()[-300:]
    return K is not None and bool(QUESTION.search(end)) and 0 < K.plainq._bytes(K.answer_model(chat)) < K.plainq.SMALL_BYTES and not K.keepon.on(chat)


_WHAT = r"(?:yourself|itself|you|(?:this|the|my|your|that)?\s*(?:\w+ )?(?:model|llm|ai|engine)\b|kryosuite)"
FAST = re.compile(r"(?i)\bself[- ]?tun\w*|\b(?:tune|calibrate|optimi[sz]e|speed up)\s+" + _WHAT + r"|\bmake\s+" + _WHAT + r"[^.?!\n]{0,30}\b(?:faster|quicker|run better)\b|\b(?:fastest|best|optimal) settings (?:for|of)\s+" + _WHAT
                  + r"|\bget " + _WHAT + r"[^?!\n]{0,40}\b(?:top|best|full|maximum|more) (?:performance|speed)\b|\bmach\w* (?:dich|das modell|die ki)\b[^.?!\n]{0,20}\bschneller\b")
LOOKS_UP = re.compile(r"(?i)\bresearch\b|\b(?:look|search)\b[^.?!\n]{0,20}\b(?:online|internet|web)\b|\brecherch\w*")


def wants(t):
    return bool(t) and len(t) < 500 and bool(FAST.search(t))


def first(chat, emit):
    """Tuning is measured by KryoSuite, a model can only guess. True = answered."""
    last = (chat.get("messages") or [{}])[-1]
    t = last.get("content") if isinstance(last.get("content"), str) else ""
    if last.get("role") != "user" or last.get("auto") or last.get("source") not in (None, "kryosuite") or not wants(t) or not K.tune.tools():
        return False
    import showme
    mid = K.answer_model(chat); x = K.tune._of(mid) if mid else {}; n = K.tune.minutes(mid) if mid in K.tune.candidates() else 0; why = K.tune.needed(True)
    now = "It has done that for this model already: %s." % x["say"] if x.get("state") == "on" and x.get("say") else "It found nothing faster for this model so far." if x.get("state") == "same" else "It hasn't done that for this model yet."
    out = ["KryoSuite can do that itself. It tries different settings for **%s** on this PC, measures each one and keeps the ones that finish an answer soonest, if it is just as right. A model can't measure that, it would only guess." % K.names.label(mid),
           now + (" It takes about %d minutes, and you can stop it at any time." % n if n else ""), ("Right now it waits: %s.\n\n" % (why[:1].lower() + why[1:]) if why and x.get("state") != "on" else "") + "**[Open \"Fastest settings\"](#open-tune)**"]
    if LOOKS_UP.search(t):
        out.append("You also asked for research." + (" Ask for it in a second message, for example: \"look up the best settings for %s\"." % K.names.label(mid) if K.answers._search_here() else " There is no web search on this PC yet. You can add it in Settings, Add features, \"Search the web\"."))
    return showme._say(chat, emit, "\n\n".join(out))
