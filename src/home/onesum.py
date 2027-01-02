# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""onesum.py: a chat has one summary, not a row that only grows. The AI writes down only what is new; putting it together with what was there is done by the program: nothing twice, and what has something solid in it is never dropped as long as there is room.
Measured with the real model (32K, 288 facts): asked to write everything anew, it once copied all and once wrote "keep all lists" and left the lists out. So it isn't asked."""
import re
PLAIN = set("the and for with that this from was were are has have had not but its his her their our your all any each one two who what when into onto over then than there here still been will would should can could also only".split())
SOLID = re.compile(r"\d|=|\u2192|->|[\x22\u201c\u201d\u201e`]|[\\/]\w|:\s*\S")
BACK = "From earlier summaries, word for word (where something further down says otherwise, that counts):"
NEWEST = "What came after that:"
NOTHING = re.compile(r"(?i)(?:none|nothing|no|n/a)\b")
CHANGED = re.compile(r"(?i)\b(?:chang(?:e|es|ed)|now|instead|no longer|not any ?more|replac(?:e|es|ed)|updated|corrected|was before)\b")
VALUE = re.compile(r"(?:=|:|\||\u2192|->|\u2014|\u2013)\s*[\x22\u201c\u201d*`]*[^\W_]+[\x22\u201c\u201d*`.|\s]*$")
LARGE = 65536          # tokens. Measured at 131K, 3 rounds: with everything left as the AI wrote it 408 of 432 facts and none wrong, with the lines taken out that stood there twice 381 and 10 wrong
EDGE = " \t-*#\u2022"


def room(ctx):
    """Letters the summary may have before it is put in order, about an eighth of the memory."""
    return max(6000, min(64000, (ctx or 0) // 2))


def bits(t):
    return [x.strip(EDGE) for l in t.split("\n") for x in (re.split(r";\s+|(?<=[.!?])\s+(?=\S)", l) if len(l) > 60 else [l]) if len(x.strip(EDGE)) > 5]


def words(t):
    return {w for w in re.findall(r"[^\W_]+", t.lower()) if (len(w) > 2 or w.isdigit()) and w not in PLAIN}


def fresh(old, new):
    """Lines the new one says over again go out, or the row doubles each time (seen: 65,000 letters after ten times)."""
    have = {" ".join(l.lower().split()) for l in old.split("\n") if len(l.strip()) > 24}
    return "\n".join(l for l in new.split("\n") if " ".join(l.lower().split()) not in have).strip()


def row(x):
    """The words that count, in their order, without "Note 12:" in front."""
    return [w for w in re.findall(r"[^\W_]+", re.sub(r"(?i)^\W*(?:note|step|message|no\.?)\s*\d+\s*[:.)-]\s*", "", x).lower()) if (len(w) > 2 or w.isdigit()) and w not in PLAIN]


def current(old, new):
    """The old one without what a later line says was changed: "hall door: green", later "hall door: purple (changed)". Only when the later line itself says so and names the same thing; everything else stays."""
    told, at = {}, 0
    for t in (old, new):
        for l in t.split("\n"):
            for x in bits(l):
                at += 1
                if CHANGED.search(x):
                    w = row(x)
                    for n in range(2, min(len(w), 9)): told[tuple(w[:n])] = (at, w[n])
    if not told:
        return old
    out, at = [], 0
    for l in old.split("\n"):
        b, keep = bits(l), []
        for x in b:
            at += 1; x_, x = x, re.sub(r"(?i)[\s|,]*\(?\bnotes?\s+\d+\)?[\s|.]*$", "", x); w = row(x); hit = told.get(tuple(w[:-1])) if 2 < len(w) < 9 and VALUE.search(x) and not CHANGED.search(x) else None
            if not (hit and hit[0] > at and hit[1] != w[-1]): keep.append(x_)
        if len(keep) == len(b): out.append(l)
        elif keep: out.append(re.match(r"[ \t\-*#\u2022]*", l)[0] + "; ".join(keep))
    return "\n".join(out)


def rest(old, new, most):
    """What of the old one the new one doesn't say, word for word, oldest first. No room for all: lines with nothing solid in them (a number, name = value, a quote, a path) go first, then the oldest. The chat itself keeps everything."""
    have = [words(x) for x in bits(new)]; where = {}
    for n, h in enumerate(have):
        for w in h: where.setdefault(w, set()).add(n)
    out, seen = [], set()
    for x in bits(old):
        w, k = words(x), " ".join(x.lower().split())
        if len(w) < 2 or k in seen or x in (BACK, NEWEST) or len(w) < 5 and NOTHING.match(x):
            continue
        seen.add(k); hits = {}
        for y in w:
            for n in where.get(y, ()): hits[n] = hits.get(n, 0) + 1
        near = [n for n, h in hits.items() if h >= len(w) - len(w) // 10]          # "part 1 is ready" and "part 2 is ready" are two things: in a short line every word counts, in a long one all but a tenth, and numbers always
        if not any(all(y in have[n] for y in w if any(c.isdigit() for c in y)) for n in near): out.append(x)
    size = sum(len(x) + 3 for x in out)
    for soft in (True, False):
        for x in list(out):
            if size <= most: break
            if not (soft and SOLID.search(x)): out.remove(x); size -= len(x) + 3
    return out


def join(old, new, ctx):
    """(the summary, was the old one taken apart?)"""
    old, new = (old or "").strip(), (new or "").strip()
    if not old or not new:
        return old or new, False
    if (ctx or 0) >= LARGE and len(old) + len(new) <= room(ctx):
        return old + "\n" + new, False
    old = current(old, new); short = fresh(old, new)
    if len(old) + len(short) <= room(ctx):
        return (old + "\n" + short).strip(), False
    left = rest(old, new, max(3000, int(room(ctx) * 1.75) - len(new)))
    return (BACK + "\n- " + "\n- ".join(left) + "\n\n" + NEWEST + "\n" if left else "") + new, True          # always oldest first: when room runs out, it is the oldest that goes
