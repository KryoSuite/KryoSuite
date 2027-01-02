# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""keepon.py - with Full control on, nothing waits for a person. From, about "I stopped here ... Press Continue": "i even have it in full control so it runs by itself".
Every place that used to pause asks here first. Progress decides: as long as the job makes something new it goes on, as often as needed. Without anything new it takes a clearly different way; when that brings nothing either,
it ends with a plain summary (done, what didn't work, what would help) and no Continue button. Stop, Kill everything, a full drive and the time the person set still end it at once.
Without Full control the pause stays, and words says what is done and what is left."""
import json, os, re
import goon

K = None
WAYS, LOOKS = 2, 3          # different ways in a row that brought nothing new; so often reading something new alone counts as getting on
WAY = ("(KryoSuite, not the user: this doesn't get any further: %s. Nobody is there to answer, so don't ask and don't wait. Say in one short sentence what didn't work. Then do it in a clearly different way: another tool, another file or a simpler way. "
       "Don't repeat a step that brought nothing. If everything that can be done is done, say so. Don't mention this message.\nThe user's request, word for word:\n%s)")
SUM = ("(KryoSuite, not the user: nothing new came of the last tries, so the work ends here. Use no tools now and ask nothing. Write a short summary in plain words with three parts: what is done, what didn't work, what would help. "
       "Only what the steps above really show; a step that wasn't run or brought nothing isn't done. Don't mention this message.\nThe user's request, word for word:\n%s)")


def on(chat):
    return K.nolimits.on(chat)


def begin(chat):
    chat.pop("keepon", None)


def ending(chat):
    return bool((chat.get("keepon") or {}).get("end"))


def _new(chat):
    """(steps that made something, different results of looking)"""
    ms = goon._since(chat); seen = set()
    for m in ms:
        if m.get("role") == "tool" and goon._worked([m]):
            seen.add(hash(re.sub(r"\d+", "0", str(m.get("content") or ""))[:4000]))
    return goon._made(ms), len(seen)


def _say(chat, text, emit):
    last = (chat.get("messages") or [{}])[-1]
    if last.get("role") == "assistant":
        last.pop("complete", None)
        if last.pop("tool_calls", None) and not last.get("content"):          # a step that was cut off can't run
            last["content"] = ""
    chat["messages"].append({"role": "user", "auto": True, "keepon": True, "content": text})
    chat["_goon"] = dict(chat.get("_goon") or {}, n=0, all=0, row=0, next=0, waits=0, why="on")
    chat["_goon"].pop("gave_up", None)
    getattr(emit, "drop", lambda: None)(); emit("delta", "\n\n"); K.save_chat(chat)


def go(chat, emit, key, why):
    """A place that would pause. True = the model is asked again. False = Stop was pressed."""
    if key in K.state["stops"] or K.state.get("quitting"):
        return False
    st = chat.get("keepon") or {"ways": 0, "looks": 0, "made": 0, "seen": 0}
    made, seen = _new(chat)
    if made > st["made"]:
        st["ways"] = st["looks"] = 0
    elif seen > st["seen"] and st["looks"] < LOOKS:
        st["looks"] += 1; st["ways"] = 0
    st["made"], st["seen"], st["ways"] = max(made, st["made"]), max(seen, st["seen"]), st["ways"] + 1
    chat["keepon"] = st
    if st["ways"] > WAYS:
        return close(chat, emit, key)
    K.log("FULL CONTROL: no pause, another way (%d in a row without anything new)" % st["ways"])
    emit("notice", "It didn't get any further that way, so it tries another one by itself.")
    _say(chat, WAY % (why.strip().rstrip("."), goon.wish_of(chat)[:6000]), emit)
    return True


def close(chat, emit, key):
    """Nothing more comes of it: one last question to the model, for the summary."""
    if key in K.state["stops"] or K.state.get("quitting"):
        return False
    chat["keepon"] = dict(chat.get("keepon") or {"ways": 0, "looks": 0, "made": 0, "seen": 0}, end=True)
    K.log("FULL CONTROL: nothing new any more, it ends with a summary")
    _say(chat, SUM % goon.wish_of(chat)[:6000], emit)
    return True


def finish(chat, emit, content, calls):
    """The answer to that last question is the end. A model that has no words, or wants another step, gets KryoSuite's own."""
    last = chat["messages"][-1]
    if calls or not (content or "").strip():
        if last.get("role") == "assistant":
            last.pop("tool_calls", None)
        text = summary(chat); emit("delta", ("\n\n" if (content or "").strip() else "") + text)
        if last.get("role") == "assistant":
            last["content"] = ((content or "").strip() + "\n\n" + text).strip()
        else:
            chat["messages"].append({"role": "assistant", "content": text}); last = chat["messages"][-1]
    last["complete"] = True
    chat["_goon"] = dict(chat.get("_goon") or {}, gave_up=True, why="closed"); K.save_chat(chat)
    return False


def facts(chat):
    """From the steps themselves: (what was made, how many steps did something, the last error, what is left)"""
    ms = goon._since(chat); files, wrong = [], ""
    for m in ms:
        if m.get("role") != "tool":
            continue
        t = str(m.get("content") or ""); got = re.match(r"(?:written|edited): (.+?)\s*(?:\n|$)", t)
        if got and os.path.basename(got[1]) not in files:
            files.append(os.path.basename(got[1]))
        if re.match(r"(?i)\s*error\b", t):
            wrong = re.sub(r"\s+", " ", t.strip().split("\n")[0])[:160]
        elif goon._worked([m]):
            wrong = ""
    left = goon.open_points(chat)[:5] or list(chat.get("_gaps") or [])[:5]
    if not left:
        said = next((str(m.get("content")) for m in reversed(ms) if m.get("role") == "assistant" and isinstance(m.get("content"), str) and m["content"].strip()), "")
        left = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", said[-900:]) if goon.NEXT.search(s) and 8 < len(s.strip()) < 200][-1:]
    return files, goon._worked(ms), wrong, left


def words(chat):
    """What is done and what is left, for the pause without Full control."""
    files, n, wrong, left = facts(chat)
    done = "Done: " + (", ".join(files[:6]) + (" and %d more" % (len(files) - 6) if len(files) > 6 else "") if files else "%d step%s, no file was made or changed" % (n, "" if n == 1 else "s") if n else "nothing yet") + "."
    return done + (" Still open: " + "; ".join(x.rstrip(".") for x in left) + "." if left else "") + (" The last step didn't work: %s" % wrong.rstrip(".") + "." if wrong else "")


def summary(chat):
    return "I have tried different ways and nothing new came of it, so the work ends here. " + words(chat) + " What would help: tell me more exactly what you want, or choose a stronger model for this job."
