# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""unchecked.py: one quiet line under an answer: which program nobody has started since its last change. From KryoSuite's own records, never a guess; the AI isn't asked and does nothing for it.
A wrong line is worse than none. So it stays silent when the answer says it itself, when the person didn't want a run, when anything was started that could have used the file, and when the records leave a doubt."""
import json, os, re
import goon, nogo

K = None
NO_RUN = re.compile(r"(?i)\b(?:don['\u2019]?t|do not|never|no need to|without|nicht|ohne)\b(?:\W+\w+){0,3}?\W+(?:run(?:ning)?|start(?:ing)?|test(?:ing|s)?|execut\w+|launch\w*|open(?:ing)?|starten|testen|ausf\u00fchren|\u00f6ffnen)\b")
NEVER = re.compile(r"(?i)\s*(?:not done|set aside|skipped|not run|blocked:|the user (?:declined|cancelled))")
DOUBT = re.compile(r"(?i)\b(?:start|open|launch|run|exec|play|preview|try|build|make)\w*|process|debug")          # another tool that may have started it: its name is enough for a doubt


def start(k):
    global K
    K = k


def files(chat):
    """-> [(file, "" = not started since its last change, or what went wrong at its last start)]"""
    state, cmds = {}, {}
    for m in goon._since(chat):
        for c in m.get("tool_calls") or []:
            f = c.get("function") or {}
            try:
                a = json.loads(f.get("arguments") or "{}")
            except ValueError:
                a = {}
            cmds[c.get("id")] = (str(f.get("name") or "").split("__")[-1], str(a.get("command") or a.get("cmd") or "") if isinstance(a, dict) else "")
        if m.get("role") != "tool":
            continue
        t = str(m.get("content") or ""); name, cmd = cmds.get(m.get("tool_call_id")) or (str(m.get("name") or "").split("__")[-1], "")
        if NEVER.match(t):
            continue
        got = re.match(r"(?:written|edited): (.+?)\s*(?:\n|$)", t) if re.search(r"(?:write|edit)_file$", name) else None
        if got:
            p = got[1]
            if goon.CODE.search(p) and not goon.TESTS.search(" " + os.path.basename(p)) and os.path.basename(p) != "__init__.py":
                state[p] = "new"
                for q in state:          # a changed part can break the program that uses it
                    state[q] = "new"
            continue
        if not state:
            continue
        if not cmd:
            if DOUBT.search(name):
                state.clear()          # nobody can tell from here what it started
            continue
        if goon.LOOKS.search(cmd) and not re.search(r"[;|&\n]", cmd):
            continue
        test = bool(goon.TESTS.search(cmd)); x = re.match(r"\s*exit (-?\d+)", t); low = cmd.lower()
        if not x:
            state.clear(); continue          # it runs on, or nobody knows how it ended
        named = [p for p in state if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(os.path.splitext(os.path.basename(p))[0].lower()), low)]
        if x[1] == "0":
            for p in list(state):
                if not (test and not named and goon._window(p)):
                    state[p] = "ok"
        else:
            for p in named or (list(state) if test else []):
                state[p] = "bad"
            if not named and not test:
                state.clear()          # something else went wrong: not surely this program
    return [(p, v) for p, v in state.items() if v != "ok" and os.path.isfile(p) and not nogo.far(p, K._roots(chat))]


def line(chat, text):
    """The line for the person, or ""."""
    text = str(text or ""); ms = goon._since(chat); wish = str(ms[0].get("content") or "") if ms else ""
    if not text.strip() or NO_RUN.search(wish) or goon.NOT_YET.search(text) or goon.HONEST.search(text) or goon._handed_over(ms):
        return ""
    l = files(chat)
    if not l:
        return ""
    bad = [p for p, v in l if v == "bad"]; l = bad or [p for p, v in l]; names = list(dict.fromkeys(os.path.basename(p) for p in l))
    said = ", ".join(names[:3]) + (" and %d more" % (len(names) - 3) if len(names) > 3 else "")
    return "Not checked: %s %s" % (said, "ended with an error at the last start or test, and nothing newer shows that it works." if bad else "%s been started since the last change." % ("hasn't" if len(names) == 1 else "haven't"))


def after(chat, emit, key, content):
    """At the very end of an answer. Says it once; the AI's words stay as they are."""
    try:
        if key in K.state["stops"] or K.state["inject"].get(chat["id"]) or (chat.get("manage") or {}).get("state") == "run" or chat["messages"][-1].get("role") == "notice":
            return
        s = line(chat, content)
        if s:
            emit("notice", s); chat["messages"].append({"role": "notice", "content": s}); K.log("UNCHECKED: the person was told"); K.save_chat(chat)
    except Exception as e:
        K.log("unchecked line: %s" % type(e).__name__)
