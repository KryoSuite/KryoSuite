# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# firstly.py - the first thing the user reads comes quickly and is true.
#   Model loaded: one short sentence of what was understood and what comes, written without thinking, before the real work. It is shown above the answer and is no part of what the model reads later.
#   Model not loaded, card busy: KryoSuite itself says only what it knows (home_server.tell_load), before the first question of any kind goes to the model.
# Whether the sentence makes the finished answer later or worse is measured first (setting "first_words"); until then it is off.
import re, time

K = None          # home_server
SAY = ("Somebody just wrote the message below to you. You will do it right after this. Write ONE short sentence (at most 20 words), in the language of the message: what you understood and what you do first. "
       "No greeting, no praise, no result, no number, no promise about time or quality, no question.\n\nMESSAGE:\n%s")
_WORK = re.compile(r"(?i)\b(?:make|create|build|write|draw|generate|design|fix|change|add|remove|find|look|search|compare|check|explain|plan|sort|move|rename|convert|summari[sz]e|translate|analy[sz]e|review|test|help|mach|baue?|schreib|erkl\u00e4r|such|haz|crea|busca|fais|cr\u00e9e|cherche)\w*\b")
_BAD = re.compile(r"(?i)^\W*(?:sure|of course|certainly|absolutely|great|okay|ok|got it|as an ai|i(?:'m| am) sorry|i can(?:'|no)t|i won'?t)\b|\b(?:is|are) (?:done|ready|finished)\b|\bi(?:'ve| have) (?:made|created|written|built|finished|done|fixed)\b|\b\d+ ?(?:s|sec\w*|min\w*|hours?)\b|\?\s*$")


def wanted(chat, text):
    """Is there something to wait for? A greeting or a short question is answered faster than announced."""
    t = str(text or "").strip()
    return bool(K.settings().get("first_words")) and len(t.split()) >= 5 and bool(_WORK.search(t)) and str(chat.get("thinking") or K.settings().get("thinking") or "") != "off"


def fit(s):
    """The sentence, or '' when it says nothing, promises, or claims something is finished."""
    s = re.sub(r"\s+", " ", str(s or "")).strip().strip('"\u201c\u201d')
    s = re.split(r"(?<=[.!?\u2026])\s", s)[0].strip()
    return "" if not 12 <= len(s) <= 220 or _BAD.search(s) else s if s[-1] in ".!\u2026:" else s + "."


def say(chat, text, emit):
    """Before the real work. Never a reason to lose or hold up an answer: at most 6 seconds, and only when the model is on the card already."""
    chat.pop("_first", None)
    if not wanted(chat, text):
        return ""
    t0, model = time.time(), K.answer_model(chat)
    try:
        if not any(m["id"] == model and m["status"] == "loaded" for m in K.models()):
            return ""
        s = fit(K.quick(model, SAY % text.strip()[:2000], 60, temp=0, limit=6))
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("first sentence: %s" % type(e).__name__)
        return ""
    if s:
        chat["_first"] = s
        emit("first", {"text": s, "secs": round(time.time() - t0, 1)})
    return s


def keep(chat):
    """The answer is over: the sentence stays above its first part."""
    s = chat.pop("_first", None)
    if s:
        ms = chat.get("messages") or []
        i = next((i for i in range(len(ms) - 1, -1, -1) if ms[i].get("role") == "user" and not ms[i].get("auto") and not ms[i].get("mid")), -1)
        m = next((m for m in ms[i + 1:] if m.get("role") == "assistant"), None)
        if m is not None:
            m["first"] = s
