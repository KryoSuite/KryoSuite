# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# switches.py - no switch stops a wish without a word.
# A switch that is only about convenience (Studio, Files, Browser in a chat that isn't Private) is used for the job when the wish needs it, and one sentence says so: "Keep on" / "Keep off". After "Keep off" one button asks first.
# Mouse, keyboard and screen (Desktop): never without a person's click. Magic asks each time in plain words; Developer gets one clear warning, once on this PC, and then the same sentence as the others.
# Private and blocked folders are never touched here. In a Private chat Browser counts as one of them: off there means nothing goes online.
import os, re

import wishes

K = None          # home_server
NAMES = {"studio": "Studio", "files": "Files", "browser": "Browser"}
_FILE = r"[\w()-]+\.(?:txt|md|csv|json|xlsx?|docx?|pdf|py|js|ts|html?|css|svg|xml|ya?ml|ini|log|bat|ps1|cs|cpp|c|h|java|zip)\b"
_FILES = re.compile(r"(?i)(?:" + wishes._WANT[4:].replace("(?:make|", "(?:make|build|write|code|program|set up|schreib|baue?|", 1) + r"(?:program|app|game|tool|script|web ?(?:page|site)|landing page|spreadsheet|excel|word document|slides?|presentation|files?|folder|programm|spiel|datei)\b"
                    r"|\b(?:write|save|put|store|read|open|edit|change|fix|rename|move|look (?:in|into|at)|check|sort|list|convert)\b[^.!?\n]{0,60}?(?:\b" + _FILE + r"|\b(?:(?:my|the|this|that|a|an|new|all) (?:\w+ )?(?:folder|files?|directory))\b|\b[a-z]:\\))")
_WEB = re.compile(r"(?i)(?:\b(?:go to|open|visit|log ?in(?:to)? (?:to|on|at)?|sign in(?:to)? (?:to|on|at)?|click|fill (?:in|out)|navigate to)\b[^.!?\n]{0,50}?(?:https?://|www\.|\b[\w-]+\.(?:com|org|net|io|gov|edu|de|fr|es|ch|at|uk|eu)\b|\bweb ?(?:site|page)\b)|\b(?:in|with|using) (?:the|a|my) (?:web )?browser\b)")
_HOW = re.compile(r"(?i)^\W*(?:how|what|why|when|where|who|which|is|are|does|do you|do i|did|should|can i|explain|tell me (?:how|what|why|about))\b")


_HANDS = re.compile(r"(?i)\b(?:on|at|see|read|watch|control|use|move|take over|look at) (?:(?:my|the|this) )(?:screen|mouse|keyboard|cursor)\b|\b(?:control|take over|operate) (?:my|this|the) (?:pc|computer)\b"
                    r"|\b(?:click|press|type|scroll|drag)\b[^.!?\n]{0,50}\b(?:in|into|on) (?:the |my |an? )?(?:\w+ ){0,2}(?:window|taskbar|start menu|notepad|dialog)\b")
ASK = {True: "For this I have to see your screen and use your mouse and keyboard. You can end it at any moment with Stop.",
       False: "This needs Desktop, and Desktop is off. With it I see your whole screen and use your own mouse and keyboard, so keep your hands off them while I work. What is on the screen goes only to the model on this PC. "
              "Stop or Kill everything ends it at once. I tell you this one time; from then on I switch it on for such a job by myself and say so."}


def _hands(chat, groups, t):
    """Does this need the person's mouse and screen, and is that off?"""
    return not {"desk", "pc"} & set(groups) and not chat.get("no_tools") and chat.get("kind") != "plan" and bool(_HANDS.search(t)) and not re.match(r"(?i)^\W*(?:how|why|when|where|who|which|does|did|should|explain)\b", t)


def _off():
    v = K.settings().get("keep_off")
    return [x for x in v if x in NAMES] if isinstance(v, list) else []


def need(chat, groups, text):
    """The switches this wish needs and that are off, with the word for the thing: [("studio", "picture")]"""
    if chat.get("no_tools") or chat.get("kind") == "plan":
        return []
    t = str(text or "")[:1500]; out = []
    want = wishes.kind(t) or (wishes.anew(t) and wishes.kind(wishes.words(chat, "make_image", t)))
    if want and "studio" not in groups:
        out.append(("studio", want[1]))
    if not _HOW.match(t):
        web = _WEB.search(t)
        if "files" not in groups and _FILES.search(t[:web.start()] + t[web.end():] if web else t):          # "open notes.txt": a file; "open example.com": a page
            out.append(("files", "job"))
        if web and "browser" not in groups and not chat.get("private"):
            out.append(("browser", "job"))
    return out


def turn(chat, groups, text, emit):
    """-> (the switches that count for this answer, a sentence when the person has to press a button first)"""
    chat.pop("switch_note", None); once = str(chat.pop("_once_ok", None) or "").split("+"); chat.pop("_groups", None)
    if _hands(chat, groups, str(text or "")[:1500]):
        s, plain = K.settings(), bool(chat.get("plain"))
        if once != ["desk"] and not K.nolimits.on(chat) and (plain or not s.get("hands_told") or "desk" in (s.get("keep_off") or [])):
            note = {"group": "desk", "name": "my mouse and screen" if plain else "Desktop", "ask": True}
            chat["switch_note"] = note; emit("switch", note)
            return groups, ASK[plain] if plain or not s.get("hands_told") else "Desktop is off, and you chose to keep it off. This job needs it."
        groups = chat["_groups"] = list(groups) + ["desk"]
        if once != ["desk"] and not plain:
            note = {"group": "desk", "name": "Desktop", "text": "Desktop was off, I used it for this."}
            chat["switch_note"] = note; emit("switch", note)
        return groups, ""
    n = [x for x in need(chat, groups, text) if x[0] not in groups]
    if not n:
        return groups, ""
    free = K.nolimits.on(chat); ask = [x for x in n if x[0] in _off() and x[0] not in once and not free]
    if ask:
        who = " and ".join(NAMES[g] for g, _ in ask); note = {"group": "+".join(g for g, _ in ask), "name": who, "ask": True}
        chat["switch_note"] = note; emit("switch", note)
        return groups, "%s %s off, and you chose to keep %s off. This %s needs %s." % (who, "are" if len(ask) > 1 else "is", "them" if len(ask) > 1 else "it", ask[0][1], "them" if len(ask) > 1 else "it")
    chat["_groups"] = list(groups) + [g for g, _ in n]; new = [g for g, _ in n if g not in once]
    if new and not chat.get("plain"):
        who = " and ".join(NAMES[g] for g in new); note = {"group": "+".join(new), "name": who, "text": "%s %s off, I used %s for this." % (who, "were" if len(new) > 1 else "was", "them" if len(new) > 1 else "it")}
        chat["switch_note"] = note; emit("switch", note)
    return chat["_groups"], ""


def press(b):
    """A button under the answer: on = the tick of this chat, off = ask me from now on, once = only for the next answer."""
    gs, how = [x for x in str(b.get("group") or "").split("+") if x], b.get("how")
    if not gs or any(g not in NAMES and g != "desk" for g in gs) or how not in ("on", "off", "once"):
        return {"error": "Unknown switch."}
    if how == "off":
        with K._SETTINGS_LOCK:
            s = K.own_settings(); K.jsave(os.path.join(K.CFG, "settings.json"), dict(s, keep_off=sorted(set(s.get("keep_off") or []) | set(gs))))
    elif how == "on":
        with K._SETTINGS_LOCK:
            s = K.own_settings(); K.jsave(os.path.join(K.CFG, "settings.json"), dict(s, keep_off=[x for x in s.get("keep_off") or [] if x not in gs]))
    c = K.load_chat(str(b.get("chat") or ""))
    if c and gs == ["desk"] and how != "off" and not c.get("plain") and not K.settings().get("hands_told"):       # the warning was read, once on this PC
        with K._SETTINGS_LOCK:
            K.jsave(os.path.join(K.CFG, "settings.json"), dict(K.own_settings(), hands_told=True))
    if c:
        if how == "on":
            c["groups"] = list(dict.fromkeys(K.groups_of(c) + gs))
        elif how == "once":
            c["_once_ok"] = "+".join(gs)
        c.pop("switch_note", None); K.save_chat(c)
    return {"ok": True}
