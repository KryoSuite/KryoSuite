# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# shorten.py - a text longer than the model's memory: the model gets its beginning and its end with a note between.
# Only what is sent to the model is shortened, the chat keeps everything.
import json, re

NOTE = "\n\n[KryoSuite note, not from the user: this text is longer than your memory. Its middle is left out here, %d of %d letters. Say so if you need that part.]\n\n"
MIN = 300


def middle(text, room):
    if len(text) <= room:
        return text
    keep = max(60, room - len(NOTE) - 10)
    first = keep * 3 // 5
    return text[:first] + NOTE % (len(text) - keep, len(text)) + text[first - keep:]


def share(sizes, room):
    """The longest a text may be so that all of them fit: short ones stay whole, only the longest give way."""
    left = len(sizes)
    for n in sorted(sizes):
        if n * left >= room:
            return max(MIN, room // left)
        room, left = room - n, left - 1
    return None                 # everything fits


def _texts(m):
    c = m.get("content")
    out = [c] if isinstance(c, str) else [p["text"] for p in c or [] if isinstance(p, dict) and isinstance(p.get("text"), str)]
    return out + [t["function"]["arguments"] for t in m.get("tool_calls") or [] if isinstance((t.get("function") or {}).get("arguments"), str)]


def letters(msgs, tools=None):
    return sum(len(t) for m in msgs for t in _texts(m)) + (len(json.dumps(tools)) if tools else 0)


def _args(raw, cap):
    """What a tool was called with must stay readable for the engine, so only the long texts inside give way."""
    try:
        d = json.loads(raw)
    except ValueError:
        return raw
    return json.dumps({k: middle(v, cap) if isinstance(v, str) else v for k, v in d.items()}, ensure_ascii=False) if isinstance(d, dict) else raw


OLD = "\n[KryoSuite note, not from the user: %d of %d letters left out here, because this step is long over. %s]"
AGAIN = {"read_file": "Read the file again if you need it", "write_file": "The file on the drive is complete, read it if you need it"}


def _old(text, name, keep=400):
    return text if len(text) <= keep * 3 else text[:keep] + OLD % (len(text) - keep, len(text), AGAIN.get(name, "Do the step again if you need the rest"))


def step(m):
    """a step that is long over, as the model gets it: what was done and with which file stays, the long text goes. The chat itself keeps everything."""
    m = dict(m)
    if m.get("role") == "tool" and isinstance(m.get("content"), str):
        m["content"] = _old(m["content"], str(m.get("name")).split("__")[-1])
    if m.get("tool_calls"):
        out = []
        for t in m["tool_calls"]:
            f = t.get("function") or {}
            try:
                d = json.loads(f.get("arguments") or "")
            except (TypeError, ValueError):
                d = None
            out.append(dict(t, function=dict(f, arguments=json.dumps({k: _old(v, str(f.get("name")).split("__")[-1]) if isinstance(v, str) else v for k, v in d.items()}, ensure_ascii=False))) if isinstance(d, dict) else t)
        m["tool_calls"] = out
    return m


LESS = 0.75          # when the longest texts must give way, they make this much room at once. A little at every step would change the old part each time, and the engine would read the whole chat again


def fit(msgs, room, known=None):
    """-> (the messages as the model gets them, which ones were shortened). The messages of the chat itself are not touched."""
    sizes = [len(t) for m in msgs if m["role"] != "system" for t in _texts(m)]; cap = share(sizes, room)
    if known is not None:          # what was cut stays cut in the same way until even that is too much
        was = known.get("cap")
        if cap is None:
            known.pop("cap", None)
        elif was and sum(min(n, was) for n in sizes) <= room:
            cap = was
        else:
            cap = known["cap"] = share(sizes, int(room * LESS)) or cap
    if cap is None:
        return msgs, []
    out, cut = [], []
    for m in msgs:
        if m["role"] != "system" and any(len(t) > cap for t in _texts(m)):
            cut.append("%s %d" % (m["role"], sum(map(len, _texts(m)))))
            m, c = dict(m), m.get("content")
            m["content"] = middle(c, cap) if isinstance(c, str) else [dict(p, text=middle(p["text"], cap)) if isinstance(p, dict) and isinstance(p.get("text"), str) else p for p in c] if isinstance(c, list) else c
            if m.get("tool_calls"):
                m["tool_calls"] = [dict(t, function=dict(t["function"], arguments=_args(t["function"]["arguments"], cap))) if len((t.get("function") or {}).get("arguments") or "") > cap else t for t in m["tool_calls"]]
        out.append(m)
    return out, cut


def memory(msgs, tools, known, ctx):
    """the summary with the user's older words is a system message, so fit leaves it whole. In a small model that alone could be too much: then it gets what the rest leaves over. -> (messages, was it shortened)"""
    if known.get("ctx") != ctx or not known.get("lpt") or len(msgs) < 2 or msgs[1]["role"] != "system" or not isinstance(msgs[1].get("content"), str):
        return msgs, False
    text = msgs[1]["content"]; over = letters(msgs, tools) - int(known["lpt"] * (known.get("real") or ctx) * 0.88)          # the rest is for the answer
    if over <= 0 or len(text) <= MIN * 2:
        return msgs, False
    want, most = max(MIN * 2, len(text) - over), len(text)
    while most > want:          # in big steps, so it stays the same for many rounds
        most = int(most * LESS)
    return [msgs[0], dict(msgs[1], content=middle(text, max(MIN * 2, most)))] + msgs[2:], True


def learn(old, ctx, sent, why):
    """The engine said "too long". -> {"ctx", "lpt"}: how many letters make one token here, from its own numbers or a careful guess that gets smaller each time."""
    n = re.search(r'n_prompt_tokens\W+(\d+)|\((\d+) tokens\) exceeds', why)
    n = int(n.group(1) or n.group(2)) if n else 0
    r = re.search(r'n_ctx\W+(\d+)|context size \((\d+) tokens\)', why)          # the engine names its own memory; it can be smaller than what the settings say
    real = int(r.group(1) or r.group(2)) if r else old.get("real") if old.get("ctx") == ctx else None
    real = real if real and real < ctx else None
    most = sent / max(n, real or ctx, 1)
    before = old.get("lpt") if old.get("ctx") == ctx else None
    lpt = most if n > (real or ctx) else min(most * 0.9, 3.2)
    new = dict(old, ctx=ctx, lpt=min(lpt, before * 0.6) if before and (not (real and n) or lpt > before * 0.97) else lpt)
    new.pop("real", None)
    return dict(new, real=real) if real else new


def room(known, ctx, fill, fixed):
    """Letters there is room for, beside the instructions and tools (fixed)."""
    all_ = known["lpt"] * (known.get("real") or ctx) * fill
    return int(max(all_ - fixed, all_ * 0.1, MIN))


def one_is_enough(msgs, space):
    """Only a few giant texts are to blame: no need to sum up the rest of the chat."""
    sizes = [len(t) for m in msgs if m["role"] != "system" for t in _texts(m)]
    return any(n > space / 3 for n in sizes) and sum(n for n in sizes if n <= space / 3) < space * 0.6
