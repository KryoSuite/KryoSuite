# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""plainq.py - a plain question gets a plain answer. A 1.7B model on a laptop was asked "how capable are you?" and searched the folder 21 times for its own name, 15 minutes, and then told wrong numbers.
1. What KryoSuite knows itself (which model, its size, this PC, the speed, what it can do) is answered by KryoSuite, at once.
2. A question that needs no file, no internet and no job starts a small model with one tool only: the door to all the others.
3. Whatever the model: after three rounds of looking around for a plain question comes the answer."""
import os
import re

import answers

K = None
MORE = "kryosuite__more_tools"
TOOL = {"type": "function", "function": {"name": MORE, "description": "Opens the other tools: files, commands, internet, pictures. Only when the user's message can't be answered without them.", "parameters": {"type": "object", "properties": {"why": {"type": "string"}}, "required": ["why"]}}}
OPENED = "The tools are open now. Use the one you need, or answer."
ROUNDS = 3
SMALL_BYTES, SLOW = 3.6 * 2 ** 30, 25

SELF = re.compile(r"(?i)\bhow (?:\w+ )?(?:capable|good|smart|powerful|strong|clever|advanced|big|large) (?:are|r) (?:you|u)\b|\bwhat (?:are|r) (?:you|u) (?:\w+ )?(?:capable of|good at|bad at|best at)\b|\b(?:what|which) (?:\w+ )?(?:model|ai|llm|version) (?:are|r) (?:you|u)\b|\bwhat model (?:do|am i|are we)\b"
                  r"|\bwhat (?:are|r) your (?:\w+ )?(?:strengths?|weakness\w*|limits?|limitations?|abilities|capabilit\w+|skills|specs?|specifications?)\b|\btell me (?:something )?about (?:yourself|your (?:abilities|capabilit\w+|skills|specs))\b|\bwas kannst du (?:gut|alles)\b|\bwelches modell bist du\b|\bwie (?:gut|schlau|f\u00e4hig) bist du\b")
JOB = re.compile(r"(?i)\b(?:and then|write|build|make|create|draw|paint|code|program|fix|change|open|install|run|test|prove|show me how|compare|better|best|switch|download|why|story|poem|pretend|imagine|play|act)\b")
NEED = re.compile(r"(?i)https?:|www\.|[A-Za-z]:[\\/]|\b[\w-]+\.(?:txt|md|pdf|docx?|xlsx?|csv|py|js|html?|json|png|jpe?g|mp[34]|wav|zip|exe|ini|log|stl|glb)\b"
                  r"|\b(?:files?|folders?|director(?:y|ies)|documents?|desktop|downloads?|disks?|drives?|open|install\w*|uninstall\w*|run|start|launch|search|look (?:\w+ )?up|google|browse|internet|online|web|website|page|news|latest|newest|weather|forecast|price|prices|stock|score|today|tonight|tomorrow|yesterday|right now|currently|this week"
                  r"|build|make|create|generate|draw|paint|sketch|design|code|script|program|app|game|edit|change|fix|convert|rename|move|copy|delete|remove|save|send|schedule|remind\w*|record|print|read|check|scan|find|list|show|pictures?|images?|photos?|videos?|songs?|music|sounds?|voice|3d|stl|chart|graph|spreadsheet|presentation"
                  r"|tasks?|plans?|projects?|assignment|milestones?|(?:the|my|your|our|this|that|next|first|last) (?:\w+ )?(?:work|jobs?|steps?|rest|part|chapter)|take care|everything|finish\w*|aufgaben?|arbeit|pl\u00e4ne|schritte?|projekte?|rest"
                  r"|earlier|last time|you said|we (?:talked|spoke|made|did)|continue|go on|again|it|that|this|those|these|them"
                  r"|datei\w*|ordner\w*|suche?|such|wetter|heute|morgen|nachrichten|internet|\u00f6ffne|starte|erstelle?|mach\w*|baue?|zeichne|male?|schreib\w*|bild\w*|lied\w*|lies|zeig\w*|pr\u00fcfe?|l\u00f6sche?|speicher\w*|das|dies\w*|weiter)\b")
TEXT = re.compile(r"(?i)^\W*(?:(?:please|can you|could you|bitte)\W+)*(?:write|tell|give)\s+(?:me\s+)?(?:an?\s+)?(?:\w+\s+){0,3}(?:story|poem|joke|message|letter|greeting|riddle|recipe|haiku|limerick|toast|text)s?\b")
FILES = re.compile(r"(?i)\b(?:files?|folder|page|web\w*|html|pdf|docx?|save|app|program|song|video|pictures?|images?|with (?:the|my)|from (?:the|my))\b|\b\w+\.\w{2,4}\b")
ORDER = re.compile(r"(?i)^\W*(?:(?:please|now|ok|okay|so|and|bitte)\W+)*(?:do|have|will)\b")
TALK = re.compile(r"(?i)^\W*(?:hi|hey|hello|hallo|good (?:morning|evening|night)|thanks?|thank you|danke|moin|servus)\b")


def start(k):
    global K
    K = k


def _last(chat):
    last = (chat.get("messages") or [{}])[-1]
    m, t = answers.asked(chat)
    return t if m is last and m and not m.get("auto") else ""


def plain(chat):
    """A question or a small text that needs nothing but words? In doubt: no."""
    t = _last(chat)
    if not t or len(t.split()) > 60 or chat.get("manage") or chat.get("_goon") or any(m.get("role") == "tool" for m in chat["messages"][-6:]):
        return False
    if about_self(t):
        return True
    if ORDER.search(t) and "?" not in t:          # "Please do the work.": an order, no question (such a job was cut off in the middle of a change)
        return False
    if TEXT.search(t):
        return not FILES.search(t)
    return bool(answers.ASKS.search(t) or "?" in t or TALK.search(t)) and not NEED.search(t) and not answers.outdated(t) and answers.told(t) is None


def about_self(t):
    return bool(SELF.search(t)) and not JOB.search(SELF.sub(" ", t)) and len(t.split()) <= 30


def _row(mid):
    return next((m for m in K.models() if m["id"] == mid), None)


def _bytes(mid):
    try:
        return os.path.getsize(K.model_file(mid))
    except (OSError, TypeError, ValueError):
        return 0


def light(mid):
    """A small model, or one that is slow here: every tool it has to read costs time and sense."""
    n, v = _bytes(mid), K.normal_speed(mid)
    return bool(0 < n < SMALL_BYTES or v and v < SLOW)


def slim(chat, model, tools):
    """The tools for a plain question on a small model: one, which opens the rest. Once a chat had all of them it keeps them: another set of tools means the engine reads the whole chat again from the beginning, minutes on a slow PC."""
    if tools and not chat.get("_open") and not K.nolimits.on(chat) and light(model) and plain(chat):
        return [TOOL]
    if tools:
        chat["_open"] = True
    return tools


USUAL = ("search_files", "read_file", "list_dir", "web_search", "fetch_page")
COMMON = set("the and for you your with this that what how are can need want user question answer tool tools use about from has have into more not new here which when why will does was were would could should it its model models bigger smaller difference between page like much many make".split())
NEVER = {"plan"}          # asks for a big job with downloads and steps: a small model called it 18 times for "how capable are you?"


def few(chat, tools, why):
    """The door is open: the five tools that fit the question best, by its words. A small model lost its way among all of them (LFM3: 19 rounds). Every other one still works when the model names it."""
    chat["_open"] = True
    words = {w[:5] for w in re.findall(r"[^\W\d_]{3,}", (_last(chat) + " " + why).lower()) if w not in COMMON}; rows = []
    for t in tools:
        f = t["function"]; name = f["name"].split("__")[-1]
        if name in NEVER:
            continue
        own = {w[:5] for w in re.findall(r"[a-z]{3,}", name.lower())}; said = {w[:5] for w in re.findall(r"[^\W\d_]{3,}", (f.get("description") or "").lower())}
        rows.append((3 * len(words & own) + len(words & said), name in USUAL, t))
    rows.sort(key=lambda r: (-r[0], not r[1])); best = [t for n, usual, t in rows if n or usual][:5]
    return best or tools


def first(chat, emit):
    """"How capable are you?": KryoSuite answers itself, with what it knows for sure. True = done."""
    last = (chat.get("messages") or [{}])[-1]; t = _last(chat)
    if last.get("role") != "user" or last.get("source") not in (None, "kryosuite") or not t or not about_self(t):
        return False
    mid = K.answer_model(chat); m = _row(mid) or {}
    if not mid:
        return False
    import showme
    import sizes
    n, runs, ctx = _bytes(mid), [x[1] for x in K.speed_lines() if x[0] == mid][-10:], int(m.get("ctx") or 0)
    size = "a small" if 0 < n < 2.6 * 2 ** 30 else "a middle-sized" if 0 < n < 9 * 2 ** 30 else "a large" if n else "a"
    good = {"a small": ("short questions, explaining things, short texts and simple steps with files", "It gets facts wrong more often, and long jobs or bigger programs are too much for it. For those pick a bigger model in the list at the top, or add one in Settings, Add features."),
            "a middle-sized": ("everyday questions, longer texts, sums and small programs", "Long jobs with many steps can go wrong. Check important facts.")}.get(size, ("longer texts, programs and jobs with many steps", "It can still be wrong. Check important facts."))
    line = ["I'm **%s**, %s chat model that runs only on this PC." % (K.names.label(mid), size), "", "- **Good at:** %s." % good[0], "- **Limits:** %s" % good[1],
            "- **Pictures:** %s" % ("I can look at pictures you add." if m.get("vision") else "I can't look at pictures."), "- **Tools:** files, commands and the internet, as far as they are switched on for this chat."]
    if ctx:
        line.append("- **This chat can hold:** %s tokens, about %s words. Older parts are summed up by themselves." % (format(ctx, ","), format(round(ctx * .75 / 1000) * 1000, ",")))
    if runs:
        v = sorted(runs)[len(runs) // 2]; line.append("- **Speed here:** %s tokens per second, measured." % ("%.1f" % v if v < 30 else "%d" % round(v)))
    if n:
        line.append("- **Size:** %s on the drive." % sizes.said(n))
    line.append("- **This PC:** %s." % K.hardware.pc_text())
    return showme._say(chat, emit, "\n".join(line))
