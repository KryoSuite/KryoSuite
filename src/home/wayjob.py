# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""which ways of working (harnesses) are here and what each can do, and a short real job with one of them.
The job only reads: a small file with one made-up word, in a folder of its own. The word comes back only when harness, tools, engine and model really work together. Nothing is allowed on the person's behalf."""
import os, random, shutil, threading, time, uuid

import safe_json

K = None                # home_server
MOST = 420              # seconds; the model may have to load first
CAN = {"direct": {"tools": True, "closed": True, "job": False}, "opencode": {"tools": True, "closed": True}, "claude": {"tools": True, "closed": True, "auto": False}}     # those with an adapter of their own. Claude Code is only used when a person picks it


def ways():
    blocked = bool(K.settings().get("blocked_paths"))
    out = {}
    for h, x in K.harnesses().items():
        own = CAN.get(h) if h in K.HARNESS_ADAPTERS else None
        out[h] = {"label": x["label"], "min_ctx": x.get("min_ctx") or 0, "kryo_memory": bool(x.get("kryo_memory")), "blocked": blocked, "auto": x.get("auto") is not False,
                  **(own or {"tools": bool(x.get("tools")), "closed": bool(x.get("closed"))})}
    return out


def job(h, model, stop=lambda: False):
    """-> "" or what went wrong, in plain words"""
    cid, word = uuid.uuid4().hex[:12], "".join(random.choice("bdfgklmnprst") + random.choice("aeiou") for _ in range(4))
    d = os.path.join(K.settings()["workspace"], "kit-try-" + cid)
    chat = {"id": cid, "title": "Short job", "messages": [], "created": time.time(), "model": model, "harness": h, "kind": "chat", "groups": ["files"], "thinking": "off", "project": None, "private": False, "skills": [], "test": True, "handsoff": False}
    wrong = []

    def saw(ev, data=None):
        if ev == "error":
            wrong.append(str(data))

    def turn():
        try:
            K.run_turn(chat, {"chat_id": cid, "text": "Read the file %s and answer only with the word that is in it." % os.path.join(d, "word.txt"), "test": True}, saw)
        except Exception as e:
            wrong.append(K.plain_error(e))
    try:
        os.makedirs(d)
        with open(os.path.join(d, "word.txt"), "w", encoding="utf-8") as f:
            f.write(word + "\n")
        K.save_chat(chat)
        t, end = threading.Thread(target=turn, daemon=True), time.time() + MOST
        t.start()
        while t.is_alive() and time.time() < end and not stop():
            t.join(.2)
        late = t.is_alive()
        if late:
            halt(cid)
            t.join(20)
        if stop():
            return ""
        said = " ".join(m["content"] for m in chat["messages"] if m.get("role") == "assistant" and isinstance(m.get("content"), str))
        if word in said.lower():
            return ""
        if late:
            return "it wasn't done with a short job after %d minutes." % (MOST // 60)
        return wrong[0] if wrong else "it couldn't read a small file in a short job."
    finally:
        shutil.rmtree(d, ignore_errors=True)
        away(cid)


def halt(cid):
    K.user_stop(cid, False)
    for rid, a in list(K.state["approvals"].items()):
        if (a.get("chat") or {}).get("id") == cid:
            K.state["stops"].add(rid)
    p = K.state["procs"].get(cid)
    if p:
        try:
            p.kill()
        except OSError:
            pass


def away(cid):
    """A helper chat: neither in the list nor among the deleted ones."""
    p = K.chat_path(cid)
    try:
        K.trash_chat(cid, p)
        b = os.path.join(K.DATA, "trash", os.path.basename(p))
        if os.path.exists(b):
            os.replace(b, os.path.join(K.DATA, "trash", "compare-" + os.path.basename(p)))
    except (OSError, safe_json.InUse) as e:
        K.log("short job: its chat stays for now, %s" % type(e).__name__)
