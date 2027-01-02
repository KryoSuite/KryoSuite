# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""swapped.py - the chat got another model. The new one is told so, the old state text of a Self-improve job no longer goes out as if it were today's,
and the person sees how long the new model needs to read the chat. Nothing of the chat itself is changed: only what the model reads."""
K = None
STATE = "\n\nWhat this PC shows right now:\n"
PAST = "\n\n[What the PC showed at that time is left out here: it is over.]"
LEAST = 10          # seconds: below that nobody needs a word about it


def start(k):
    global K
    K = k


def begin(chat, emit=None):
    """Before an answer, when it is clear which model writes it."""
    now = K.answer_model(chat); was = chat.get("ran_on"); chat["ran_on"] = now
    ms = chat.get("messages") or []
    if not was or was == now or not ms:
        return
    chat["ran_before"] = was
    for m in ms[:-1]:
        if m.get("role") == "user" and isinstance(m.get("content"), str) and STATE in m["content"]:
            m["past"] = True          # the new model reads the chat from the beginning anyway, so this costs nothing
    last = ms[-1]
    if last.get("role") == "user":
        last["moved"] = "[KryoSuite: this chat now runs on %s. Until just now it was %s. Anything above that names another model as the one in use is over.]" % (K.names.label(now), K.names.label(was))
    n, v = int(chat.get("last_prompt_tokens") or 0), (K.state.get("last_speed") or {}).get("read_tps") or 0
    s = n / v if n and v else 0
    if emit and s >= LEAST:
        emit("notice", "One moment: the new model reads this chat first, about %d seconds." % (round(s / 5) * 5))


def text(m, content):
    """One message as the model reads it."""
    if m.get("past") and isinstance(content, str) and STATE in content:
        content = content.split(STATE, 1)[0] + PAST
    return K.answers.give(content, m["moved"]) if m.get("moved") else content
