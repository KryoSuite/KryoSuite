# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""older.py (second leg): the chat keeps every message, so nothing has to live in a summary alone. When the user writes something and the older part was summed up, the program looks in that older part for the lines that
go with the words of the new message and puts the few best beside it, word for word. Only the user's and the AI's own words, never what a tool or a web page said. Kept with the message, so the engine doesn't have to read the chat again."""
import math, re
import onesum
K = None
PLAIN = set("the and for with that this from was were are has have had not but its his her their our your you all any each what which when where who how why into onto over then than there here still been will would should can could also only one line please from write don know about tell give show made make did does done just like them they these those some more most very yes now again".split())
MOST_UNITS = 60000


def start(k):
    global K
    K = k


def words(t):
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in re.findall(r"[^\W_]+", t.lower()) if (len(w) > 2 or w.isdigit()) and w not in PLAIN}


def _text(m):
    c = m.get("content")
    return c if isinstance(c, str) else " ".join(str(p.get("text") or "") for p in c or [] if isinstance(p, dict))


def units(chat, upto=None):
    out = []
    for n, m in enumerate(chat["messages"][:chat.get("summary_upto", 0) if upto is None else upto], 1):
        if m.get("role") not in ("user", "assistant") or m.get("auto"):
            continue
        for x in re.split(r"\n+|(?<=[.!?])\s+(?=[^\s\d])", _text(m)):
            if 8 < len(x.strip()):
                out.append((n, m["role"], x.strip()))
    return out[-MOST_UNITS:]


def outdated(chat, got, at):
    """The finds that a later message changed ("the hall door is green", later "changed: the hall door is now purple"): beside the question the old line would only mislead. The later message itself has to say so; all of the old line stands in it but its last word, the value."""
    late = [(n, set(onesum.row(t))) for n, r, t in units(chat, at) if onesum.CHANGED.search(t)]
    return {(n, r, t) for n, r, t in got for w in [onesum.row(re.sub(r"^[^:.!?]{1,30}:\s+", "", t))] if len(w) > 2 and any(m > n and set(w) - x == {w[-1]} for m, x in late)}


def find(chat, question, most):
    """The lines, oldest first. [] = nothing fits well: then nothing is said, a poor match only confuses."""
    all_ = units(chat); sets = [words(x[2]) for x in all_]; where = {}
    for i, w in enumerate(sets):
        for y in w: where.setdefault(y, []).append(i)
    N = len(all_); weight = lambda y: math.log(1 + N / len(where[y])); got = {}
    asks = [l for l in question.split("\n") if words(l)][:40]
    for l in asks:
        q = words(l); known = [y for y in q if y in where]
        if not known: continue
        whole = sum(weight(y) for y in known) + sum(math.log(1 + N) / 2 for y in q if y not in where); hits = {}
        for y in known:
            if len(where[y]) > max(50, N // 5): continue          # a word that stands everywhere says nothing
            for i in where[y]: hits[i] = hits.get(i, 0) + weight(y)
        best = sorted(hits.items(), key=lambda h: (-h[1], -h[0]))[:3]
        for i, s in best:
            if s >= whole * 0.6 and (len(sets[i] & q) > 1 or len(q) == 1) and s >= best[0][1] * 0.8: got[i] = max(got.get(i, 0), s / whole)
    out, seen, used = [], set(), 0
    for i in sorted(got, key=lambda i: (-got[i], -i)):
        x = all_[i]; t = x[2] if len(x[2]) < 600 else x[2][:600] + " [...]"; k = " ".join(t.lower().split())
        if k in seen or used + len(t) > most: continue
        seen.add(k); used += len(t) + 20; out.append((x[0], x[1], t))
    return sorted(out)


def beside(chat, ctx):
    """Puts the find with the newest message of the user, once."""
    if K is None or not chat.get("summary_upto") or not K.settings().get("look_older"):
        return
    at = next((n for n in range(len(chat["messages"]) - 1, -1, -1) if chat["messages"][n].get("role") == "user" and not chat["messages"][n].get("auto")), None)
    if at is None or at < chat["summary_upto"] or "older" in chat["messages"][at]:
        return
    m = chat["messages"][at]
    try:
        got = find(chat, _text(m)[:6000], max(1500, min(8000, ctx // 8))); old = outdated(chat, got, at); got = [x for x in got if x not in old]
    except Exception as e: K.log("looking into the older part: %s" % type(e).__name__); got = []
    m["older"] = ("KryoSuite looked in the older part of this chat for the words of this message. These lines stood there word for word (number = message, a higher number is newer). They may have been changed later: the newest word counts, here, in the summary or in the messages after it. Use them only if they fit; "
                  "if what is asked is neither here nor in the summary, say that you don't know it any more:\n" + "\n".join("- [%d, %s] %s" % (n, "user" if r == "user" else "you", t) for n, r, t in got)) if got else ""
    if got: K.log("looked into the older part: %d lines" % len(got))
