# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""kept.py: what the person decided and how they want things done, word for word, for as long as the chat lives. A summary of a summary of a summary loses such things; this list doesn't.
It stands in the chat itself, so it moves, is copied, deleted and brought back with it. Only added to: a changed decision puts the old one out of force, it stays in the history.
A model only points at sentences. Every sentence is looked up in the talk; what isn't there word for word doesn't come in."""
import re, time
import jobrecord, shorten

K = None
MOST, ROOM, LONG = 400, 12000, 400          # entries; letters per question; letters of one entry
RULE = re.compile(r"(?i)\b(?:always|never|must(?:n['\u2019]?t)?|from now on|every time|do(?:n['\u2019]t| not)|no more|make sure|only (?:use|do|when|if)|please (?:keep|stop)|i (?:don['\u2019]t )?want|i (?:prefer|like|hate)|let['\u2019]?s (?:use|go with|take|keep|call|drop)|we(?:['\u2019]ll| will)? (?:use|keep|drop|go with)|instead of|immer|nie(?:mals)?|ab jetzt|nur|kein\w*|ich (?:will|m\u00f6chte)|wir nehmen|statt)\b")
ASK = """Below are messages of a user from a long talk, and the list of what is written down already. Find what still has to be known weeks later: rules for how things are done, decisions, fixed names, numbers and choices. Not: single orders that are done with, questions, small talk.
Copy the user's own words exactly, one sentence per line, at most 20 lines:
RULE: "<their words>"
DECIDED: "<their words>"
When new words replace something in the list, write its number:
CHANGED 3: "<their words>"
If there is nothing, answer only: NOTHING

The list:
%s

The messages:
<<
%s
>>"""


def start(k):
    global K
    K = k


def now(chat):
    """What holds today."""
    return [x for x in chat.get("kept") or [] if not x.get("over")]


def _even(s):
    return re.sub(r"\W+", " ", s or "").strip().casefold()


def add(chat, kind, text, by="", old=None):
    """-> the entry, or None when it is there already"""
    text = re.sub(r"\s+", " ", text).strip()[:LONG]; l = chat.setdefault("kept", [])
    if len(_even(text)) < 4 or any(_even(x["text"]) == _even(text) for x in now(chat)):
        return None
    x = {"n": max((y["n"] for y in l), default=0) + 1, "kind": kind, "text": text, "at": round(time.time())}
    if by:
        x["by"] = by
    l.append(x)
    for y in l:
        if old and y["n"] == old and not y.get("over"):
            y["over"] = x["n"]
    return x


def _said(ms):
    """The person's messages, long ones without their middle (that is mostly something pasted)."""
    out = []
    for m in ms:
        if m.get("role") == "user" and not m.get("auto"):
            c = m.get("content"); t = " ".join(p.get("text", "") for p in c if isinstance(p, dict)) if isinstance(c, list) else str(c or "")
            if t.strip():
                out.append(t.strip())
    return out


def _alone(said):
    """Without a model: their sentences that sound like a rule."""
    out = []
    for t in said:
        for s in re.split(r"(?<=[.!?])\s+|\n+", t[:6000]):
            if 12 < len(s.strip()) <= 300 and not s.strip().endswith("?") and RULE.search(s):
                out.append(s.strip())
    return out


def learn(chat, ms, model):
    """Before the older part gives way to a summary: what in it has to stay. Never raises, except when the person pressed Stop. -> how many came in"""
    said = _said(ms); came = 0
    if not said:
        return 0
    even = [_even(t) for t in said]; parts, size = [[]], 0
    for t in said:
        t = shorten.middle(t, 3000)
        if parts[-1] and size + len(t) > ROOM:
            parts.append([]); size = 0
        parts[-1].append(t); size += len(t)
    for part in parts[:-6]:          # a giant older part: the plain way for its beginning, the model reads the newest six pieces
        came += sum(bool(add(chat, "rule", s)) for s in _alone(part))
    for part in parts[-6:]:
        try:
            got = K.quick(model, ASK % ("\n".join("%d. %s" % (x["n"], x["text"]) for x in now(chat)[-60:]) or "(empty)", "\n---\n".join(part)), 700, limit=60) or ""
        except K.StoppedByUser:
            raise
        except Exception as e:
            K.log("kept: %s" % type(e).__name__); got = ""
        hits = 0
        for kind, n, text in re.findall(r"(?mi)^\W*(RULE|DECIDED|CHANGED)\s*(\d*)\W*?:\s*(.+?)\s*$", got)[:20]:
            text = text.strip().strip("\"\u201c\u201d\u201e").strip(); e = _even(text)
            if len(e) < 4 or not any(e in t for t in even):          # not their words: made up or told in its own way
                continue
            hits += 1; old = int(n) if n and any(x["n"] == int(n) for x in now(chat)) else None
            came += bool(add(chat, "rule" if kind.upper() == "RULE" else "decided", text, old=old if kind.upper() == "CHANGED" else None))
        if not hits and not re.match(r"\W*NOTHING\b", got):          # it said nothing one can use: the plain way
            came += sum(bool(add(chat, "rule", s)) for s in _alone(part))
    l = chat.get("kept") or []
    if len(l) > MOST:           # the history gives way first, what holds stays
        gone = {x["n"] for x in [x for x in l if x.get("over")][:len(l) - MOST]}; chat["kept"] = [x for x in l if x["n"] not in gone]
    return came


def back(chat):
    """The chat was cut back to an earlier message: what was said after it was never said."""
    jobrecord.back(chat); l = chat.get("kept")
    if not l:
        return
    said = [_even(t) for t in _said(chat.get("messages") or [])]
    stay = [x for x in l if x.get("by") == "you" or any(_even(x["text"]) in t for t in said)]; here = {x["n"] for x in stay}
    for x in stay:
        if isinstance(x.get("over"), int) and x["over"] not in here:
            x.pop("over")          # what replaced it is gone: it holds again
    chat["kept"] = stay


def clean(chat):
    """A chat from another PC: only entries of the right shape."""
    jobrecord.clean(chat); l = chat.get("kept"); out = []
    for x in l if isinstance(l, list) else []:
        if isinstance(x, dict) and isinstance(x.get("n"), int) and isinstance(x.get("text"), str) and x.get("kind") in ("rule", "decided") and x["n"] not in {y["n"] for y in out}:
            out.append({k: v for k, v in {"n": x["n"], "kind": x["kind"], "text": x["text"][:LONG], "at": x.get("at") if isinstance(x.get("at"), (int, float)) else 0, "by": "you" if x.get("by") == "you" else "", "over": x.get("over") if x.get("over") == "you" or isinstance(x.get("over"), int) else None}.items() if v not in ("", None)})
    chat.pop("kept", None)
    if out:
        chat["kept"] = out[-MOST:]


def without(chat, text):
    """The person's older messages, without the sentences that no longer count."""
    here = {_even(x["text"]) for x in now(chat)}
    for x in chat.get("kept") or []:
        if x.get("over") and _even(x["text"]) not in here:
            text = re.sub(r"\s+".join(re.escape(w) for w in x["text"].split()), "[no longer counts]", text)
    return text


def words(chat, room):
    """For the model, beside the summary. Rules first, then the newest decisions; what has no room is named, not dropped in silence."""
    l = now(chat); got, size = [], 0
    for x in [x for x in reversed(l) if x["kind"] == "rule"] + [x for x in reversed(l) if x["kind"] != "rule"]:
        if size + len(x["text"]) > room:
            break
        got.append(x); size += len(x["text"]) + 6
    if not got:
        return ""
    got.sort(key=lambda x: x["n"]); left = len(l) - len(got)
    return "\n\nWhat the user decided and how they want it, in their own words, oldest first. This list counts more than older messages and the summary. It holds until they say otherwise; of two that don't fit together the later one counts:\n" + "\n".join("- " + x["text"] for x in got) + ("\n(%d older ones have no room here. Ask the user before you go against an earlier decision.)" % left if left else "")


def change(chat, n, text=None):
    """The person takes one out or puts it right. -> True when there was one"""
    x = next((x for x in now(chat) if x["n"] == n), None)
    if not x:
        return False
    if text and _even(text) == _even(x["text"]):
        x["text"] = re.sub(r"\s+", " ", text).strip()[:LONG]
        return True
    if text and text.strip():
        return bool(add(chat, x["kind"], text, "you", n))
    x["over"] = "you"
    return True
