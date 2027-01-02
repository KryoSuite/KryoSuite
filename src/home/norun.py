# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""norun.py - "You can't start programs here", or two times No to a card that wants to start one: then KryoSuite doesn't ask again in this chat.
Before: a real job of 150 minutes brought 194 such cards, and the plan stood still at one step because "nothing was run".
Now the tool is put away, the AI checks by reading and says plainly what was never tried, and the plan goes on. "You may run it" brings it back.
It is read from the chat each time, so nothing is stored and nothing can be out of step."""
import json, re

WHAT = r"(?:programs?|code|commands?|scripts?|(?:the |my |your |any )?tests?|anything|something|it)"
END = r"\s*(?:here|yourself|at all|for now|(?:in|on) (?:this|my) \w+)?\s*(?=[.!;,:)\n]|$)"
NO = re.compile(r"(?i)\b(?:you (?:can['\u2019]?t|cannot|can not|may not|must not|mustn['\u2019]?t|shouldn['\u2019]?t)|(?<!\bif you )(?<!\bwhen you )(?<!\bwhy )(?<!\bi )(?<!\bwe )(?<!\bthey )(?<!\bthat you )(?<!\byou )(?:don['\u2019]?t|do not|never))\s+(?:start|run|execute)\s+(?:any |the |my |your )?" + WHAT + END)
THIS = r"(?:it|them|this|that|these|those|all|" + WHAT[3:] + r"\b"
YES = re.compile(r"(?i)\b(?:you (?:can|may)(?!['\u2019]t|\s*not\b)(?: now)?|please|go ahead and|now)\s+(?:(?:run|execute|start|test|try)\s+(?:(?:the|my|your|all|any)\s+){0,2}" + THIS + r"|(?:run|execute)\s*(?=[.!,\n]|$))|^\s*(?:run|start|execute|test|try)\s+(?:(?:the|my|your|all)\s+){0,2}" + THIS)
FENCE = re.compile(r"(?s)```.*?(?:```|$)")      # pasted code and pasted texts aren't an order
RUN = "files__run_command"
TELL = "I won't ask again to start programs in this chat. Write \"you may run it\" when you want that."
WORD = " KryoSuite doesn't ask the user again to start anything in this chat. Check by reading instead, go on with the work, and say plainly what was never tried."
HERE = "Nothing can be started here: the user doesn't want it, or does it alone. So don't try and don't ask for it. Check by reading: go through each test line by line with the real files. What was never run is said plainly"


def _text(m):
    c = m.get("content")
    return " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")


def _card(m, calls):
    """A plan card with a program on it."""
    return str(m.get("name") or "").endswith("__plan") and '"run"' in calls.get(m.get("tool_call_id"), "")


def count(chat):
    """-> (put away?, how often a card was answered No since the last run)"""
    off, no, calls = False, 0, {}
    for m in chat.get("messages") or []:
        r = m.get("role")
        if r == "assistant":
            for c in m.get("tool_calls") or []:
                f = c.get("function") or {}
                if str(f.get("name")).endswith("__plan"):
                    a = f.get("arguments"); calls[c.get("id")] = a if isinstance(a, str) else json.dumps(a)
        elif r == "user" and not m.get("auto"):
            t = FENCE.sub(" ", _text(m))
            if NO.search(t):
                off = True
            elif YES.search(t):
                off, no = False, 0
        elif r == "tool":
            t = str(m.get("content") or "")
            if m.get("name") == RUN and t.startswith("The user declined") or _card(m, calls) and t.startswith("The user cancelled. Nothing was done"):
                no += 1
            elif m.get("name") == RUN and re.match(r"\s*exit -?\d+", t):
                no = 0
    return off or no >= 2, no


def on(chat):
    return count(chat)[0]


def declined(chat, name, emit):
    """The words after a No to this card, "" = as always. The second No in a row puts the tool away."""
    if name != RUN:
        return ""
    off, no = count(chat)
    if off or no < 1:
        return ""
    emit("notice", TELL)
    return WORD


def tools(chat, have):
    return [t for t in have if t["function"]["name"] != RUN] if have and on(chat) else have
