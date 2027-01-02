# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""planlock.py - Plan is a promise: nothing is changed before the person has seen the plan and said yes.
Before, a chat of kind "plan" only had a sentence for the model in it, and a model can pass over a sentence. Now the program holds it, for KryoSuite's own way, OpenCode and Claude Code, also with Full control: Plan is what the person chose.
  begin(chat)  a message came: is it the yes to the plan that was shown? The yes counts for that plan; the next wish gets a plan of its own
  shut(chat)   True = only looking is allowed now
  stop(chat, name, args)  '' or what the model is told instead of doing the step
  shown(chat)  an answer has ended: the plan in it can be said yes to"""
import re

K = None          # home_server
WORD = ("Not done: this chat works by the method Plan and the user hasn't said yes to a plan yet. Reading files and looking things up is free; changing, making or starting anything isn't. "
        "Don't try another way. Write the plan as a short numbered list, say what each step changes, and end your answer there. The user says go.")
TELL = "METHOD PLAN: first write a short numbered plan and ask the user to approve it. Do not change files or run commands until they say go. KryoSuite holds back every changing step until then; reading is free."
GOES = "METHOD PLAN: the user has said yes to the plan above. Carry it out now, step by step, to the end. What isn't in that plan needs a new plan and a new yes."
ON = re.compile(r"(?i)\W*(?:(?:please|ok(?:ay)?|yes|and|just)\b\W*)*(?:continue|carry on|go on|keep going|weiter|try again)\b[\W\w]{0,20}")          # the same work goes on


def start(k):
    global K
    K = k


def shut(chat):
    return bool(chat) and chat.get("kind") == "plan" and not chat.get("plan_open")


def stop(chat, name, args):
    return "" if not shut(chat) or K.just_looks(str(name).split("__")[-1], args if isinstance(args, dict) else {}, K._roots(chat)) else WORD


def begin(chat):
    if chat.get("kind") != "plan":
        return
    said = K.asks._wrote(chat)
    if chat.get("plan_open") and said and ON.fullmatch(said[-1]):
        return
    chat["plan_open"] = K.asks._go(chat)
    if chat["plan_open"]:
        chat.pop("plan_at", None)


def shown(chat):
    last = next((m for m in reversed(chat.get("messages") or []) if m.get("role") in ("assistant", "user")), {})
    if shut(chat) and last.get("role") == "assistant" and str(last.get("content") or "").strip():
        chat["plan_at"] = len(K.asks._wrote(chat))
