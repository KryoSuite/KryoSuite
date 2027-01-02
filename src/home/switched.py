# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""switched.py - a switch that is changed in the middle of an answer counts from the next step, in every chat engine.
  ticks    Files, Desktop, PC control, Browser, Studio taken off: that tool isn't used any more in this answer, a card that waits for it goes away. On again = the last choice counts.
  Private  what goes online is refused at once. KryoSuite's own way looks at each step anyway; Claude Code asks nogo_hook.py before each step, which reads now(chat); OpenCode asks asks.py.
           Where OpenCode doesn't ask (Full control, the first PC), its step ends and it goes on in the same place without the web.
  Plan     another kind of chat and back: an old yes to a plan is gone."""
import os, threading

K = None            # home_server
NAMES = {"files": "Files", "desk": "Desktop", "pc": "PC control", "browser": "Browser", "studio": "Studio"}
ENDS = {}           # chat -> what ends the running step of an OpenCode that doesn't ask
WEB = ("webfetch", "websearch", "web_search")
OFFLINE = "Not done: this chat was made private, so nothing is looked up online any more. Carry on with what you know."
NOTE = "[KryoSuite note: the user made this chat private while you were working. Nothing is looked up online from here on. Carry on with the same task where you were, with what is on this PC and what you know. Don't start again.]"


def start(k):
    global K
    K = k


def group(name):
    top = str(name).partition("__")[0]
    return top if top in ("files", "desk") else K.registry.group_of(top)


def gone(chat, name):
    """'' or what the model is told: the person took the tick off since this answer began."""
    g = group(name) if chat.get("_off") else ""
    return "Not done: the user has just switched %s off for this chat, so it isn't used any more. Don't try another way to the same thing. Say in one or two sentences what is done and what is still open." % NAMES.get(g, g) if g and g in chat["_off"] else ""


def web(name):
    return str(name).lower().endswith(WEB)


def before(chat, b):
    """A change is about to be written into this chat (the saved one, and the one of a running answer)."""
    if isinstance(b.get("groups"), list):
        off = (set(chat.get("_off") or []) | set(K.groups_of(chat))) - set(b["groups"])
        chat["_off"] = sorted(off)
    if "kind" in b and b["kind"] != chat.get("kind"):
        chat.pop("plan_open", None); chat.pop("plan_at", None)


def after(chat):
    """It is written. chat = the one of the running answer."""
    cid = chat["id"]
    if chat.get("_off"):
        for rid, a in list(K.state["approvals"].items()):
            if (a.get("chat") or {}).get("id") != cid or not gone(chat, a.get("name") or ""):
                continue
            with K.lock:
                if a["event"].is_set():
                    continue                    # answered a moment ago; the step itself looks once more
                a["ok"], a["later"] = False, gone(chat, a["name"])
                a["event"].set()
            K.publish("approval_done", {"id": rid, "ok": False, "by": "switch"}, cid)
    if K.harness_of(chat) != "direct":
        if os.path.exists(place(cid)):
            now(chat)
        end = ENDS.get(cid)
        if end and K.offline_only(chat):
            threading.Thread(target=end, daemon=True).start()


# ---------------------------------------------------------------- what Claude Code's hook reads before each step
def place(cid):
    return os.path.join(os.path.dirname(K.EXEC_TOKEN_FILE), "now", str(cid) + ".json")


def now(chat):
    p = place(chat["id"]); os.makedirs(os.path.dirname(p), exist_ok=True)
    K.jsave(p, {"offline": bool(K.offline_only(chat))})
    return p


def over(chat):
    try:
        os.remove(place(chat["id"]))            # only this small note of ours
    except OSError:
        pass
