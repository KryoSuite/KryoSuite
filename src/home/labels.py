# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""labels.py - what the pieces of a model name mean. One source for every text about it: labels.json (from the page "How to read a model name", read).
Nothing is guessed: a piece that isn't in the file is called unknown."""
import json
import os
import re

import families

HERE = os.path.dirname(os.path.abspath(__file__))
_kept = {}
K = None
CODE = re.compile(r"(?i)(I?Q|TQ)(\d)(?:_(K))?(?:_(XXS|XS|XL|S|M|L|NL|0|1))?(?![A-Za-z0-9])")
MIX = {"XXS": "extra-extra-small mix", "XS": "extra-small mix", "S": "small mix", "M": "medium mix", "L": "large mix", "XL": "even larger mix, not an official type", "NL": "the steps between values are spaced unevenly", "0": "the older, simpler way", "1": "the older, simpler way"}
UNKNOWN = "Not in KryoSuite's list. Often the name of a person or a project. The model's own page says more."


def load():
    if not _kept:
        with open(os.path.join(HERE, "labels.json"), encoding="utf-8") as f:
            d = json.load(f)
        _kept.update(d=d, all=[(g, x, re.compile(r"(?i)(?:%s)(?![A-Za-z0-9])" % x["in"])) for g in d["groups"] for x in g["items"] if x.get("in")])
    return _kept["d"]


def _item(i):
    return next(((g, x) for g in load()["groups"] for x in g["items"] if x["id"] == i), (None, None))


def _hit(t):
    """The longest label that begins here, or None -> (letters, group, entry)"""
    load()
    c = CODE.match(t)
    best = (0, None, None)
    for g, x, r in _kept["all"]:
        m = r.match(t)
        if m and m.end() > best[0]:
            best = (m.end(), g, x)
    if c and c.end() > best[0]:          # a size code without a line of its own: put together from its letters
        say = "The size code: about %s bits per parameter%s." % (c[2], ", " + MIX[c[4].upper()] if c[4] else "")
        g = next(g for g in load()["groups"] if g["id"] == "letters")
        return c.end(), g, {"id": "", "name": c[0], "say": say}
    return best if best[2] else None


def apart(name):
    """"maker/Model-2B-i1-GGUF" or a file name -> [{"piece", "say", "group", "id", "known"}]"""
    name = re.sub(r"(?i)^(?:https?://)?(?:www\.)?(?:huggingface\.co|hf\.co)/", "", str(name or "").strip().strip("<>\"'"))[:300]
    name = re.sub(r"/(?:blob|resolve|tree)/[^/]+/?", "/", name)
    out, parts = [], [x for x in re.split(r"\s*/\s*|,\s*(?:file\s+)?|\s+\(|\)", name) if x]
    add = lambda piece, say, group="", i="", known=True: piece.lower() not in [o["piece"].lower() for o in out] and out.append({"piece": piece, "say": say, "group": group, "id": i, "known": known})
    if "/" in name and parts and not parts[0].lower().endswith(".gguf"):
        h = _hit(parts[0]); who = parts.pop(0)
        add(who, "Who uploaded it. That isn't always who made the model." + (" " + h[2]["say"] if h and h[0] == len(who) else ""), "who")
    for p in parts:
        at, loose = 0, []
        first = True
        while at < len(p):
            m = re.match(r"[-_. ]+", p[at:])
            if m:
                at += m.end(); continue
            t = p[at:]
            fam = first and _family(t)
            if fam:
                add(fam[0], fam[1], "family", ""); at += len(fam[0]); first = False; continue
            h = _hit(t)
            if h:
                add(t[:h[0]], _count(t[:h[0]]) or h[2]["say"], h[1]["id"], h[2]["id"]); at += h[0]; continue
            m = re.match(r"\d+(?:\.\d+)*(?![A-Za-z0-9])|[A-Za-z0-9\u00c0-\uffff][^-_. ]*", t)
            w = m[0] if m else t[0]; at += len(w)
            fam = _family(t)
            if fam and len(out) < 4:
                at += len(fam[0]) - len(w); add(fam[0], fam[1], "family", ""); first = False; continue
            if re.fullmatch(r"\d+(?:\.\d+)*", w):
                add(w, "A version or a number of the maker's own.", "size", "3-5-4-v0-1-v3" if _item("3-5-4-v0-1-v3")[0] else ""); continue
            add(w, UNKNOWN, "", "", False)
    return out


def _count(w):
    """2B, 270M, A3B with their own number in words; "" = no such piece"""
    m = re.fullmatch(r"(?i)(a?)(\d+(?:\.\d+)?)([mbt])", w)
    if not m:
        return ""
    n = "%s %s" % (m[2], {"m": "million", "b": "billion", "t": "trillion"}[m[3].lower()])
    return "About %s parameters are active for each word, so it is MoE." % n if m[1] else "%s parameters in total." % n


def _family(t):
    """(text, sentence) when a known family begins here"""
    m = re.match(r"(?i)[A-Za-z][A-Za-z-]*?[-_ ]?\d+(?:\.\d+)*(?![A-Za-z0-9])|[A-Za-z]+(?![a-z])", t)
    f = families
    k = f.of([], "", t)
    if k[0] == "other":
        return None
    r = re.match(r"(?i)(?:%s)" % f.ALL[k[0]][4], t); a = r.end() if r else 0
    m = re.match(r"[\d.]*\d", t[a:]) if a and not t[a - 1].isdigit() else re.match(r"(?:\.\d+)*", t[a:])
    end = a + (m.end() if m else 0)
    n = re.match(r"(?i)[\s_-]*\d+(?:\.\d+)?(?![A-Za-z0-9])", t[end:]) if not re.search(r"\d", t[:end]) else None
    end += n.end() if n else 0
    word = t[:end].strip("-_. ")
    who = k[1].split(" by ")
    return word, "Family and version." + (" The maker is %s." % who[1] if len(who) > 1 else "") + " " + k[2]


def find(q):
    """Search in names and texts, names first -> [(group, entry)]"""
    w = str(q or "").lower().split()
    rows = [(g, x) for g in load()["groups"] for x in g["items"]]
    hit = [r for r in rows if w and all(a in (r[1]["name"] + " " + r[1].get("also", "") + " " + r[1]["say"] + " " + r[0]["title"]).lower() for a in w)]
    return sorted(hit, key=lambda r: not all(a in (r[1]["name"] + " " + r[1].get("also", "")).lower() for a in w))


def words(name, groups=("careful", "free", "trained", "mixed")):
    """A few plain words beside a search result: only what helps to choose."""
    return [{"word": p["piece"], "say": p["say"]} for p in apart(name) if p["known"] and p["group"] in groups][:4]


ASK = re.compile(r"(?i)^\W*(?:(?:hey|hi|so|ok|okay|and|please)\W+)*(?:(?:what|whats|what's)(?: does| is| are| do)?(?: the| an?)?|explain|was (?:bedeutet|hei\u00dft|ist))\W+(?P<w>[^?]{2,120}?)(?:\s+(?:mean|means|stand for|in (?:a|the|my|this) (?:(?:model(?:'s)?|file) name|name of (?:a|the|my|this) (?:model|file))|in model names))*(?:\W+and is (?:that|it) (?:a lot|much|big|large|small|good|bad|enough))?\W*$")
LOT = re.compile(r"(?i)^\W*is\s+(?P<w>\S{2,12})\s+(?:a lot|much|big|large|small)\W*$")
COUNT = re.compile(r"(?i)^a?\d+(?:\.\d+)?b$")
PICK = re.compile(r"(?i)\b(?:or|vs\.?|versus|better|difference|compared?|oder|besser|unterschied)\b")
SHAPE = re.compile(r"(?i)\b(?:I?Q\d(?:_[A-Z0-9]+)*|i1|GGUF|GSQ|RCO|QAT|MoE|A\d+B|\d+x\d+B|E\dB|imatrix|abliterated|heretic|mmproj|MTP|DFlash\d?|APEX|UD|BF16|F16|safetensors|MLX|EXL[23]|AWQ|GPTQ|REAP|LoRA|distill(?:ed)?|eagle)\b")


def called(w):
    """The entry for a word people use instead of the name: "lookup table" -> ngram, PLE, Engram. Says both names once, so the next page or file with the other one is no riddle."""
    w = re.sub(r"^(?:an?|the)\s+|\s+(?:in|inside|of)\s+(?:an?|the|my|this)\s+(?:ai\s+)?model(?:\s+file)?$", "", w.strip().lower())
    flat = lambda a: re.sub(r"[\s-]+", "", a.lower()).rstrip("s")          # "look up tables", "look-up table" and "lookup table" are one word
    return [{"piece": x["name"], "say": x["say"] if w in x["name"].lower() else "(what you call the %s) %s" % (w, x["say"]), "group": g["id"], "id": x["id"], "known": True} for g in load()["groups"] for x in g["items"]
            if flat(w) in [flat(a) for a in x.get("also", "").split(",") if a.strip()] + ([flat(re.sub(r"\s*\(.*", "", x["name"]))] if x.get("also") else [])][:1]


def asked(t):
    """"what does Q5_K_M mean" -> the matching pieces, or []"""
    m = ASK.match(t or "")
    w = m["w"].strip(" \"'") if m else ""
    n = w if COUNT.match(w) else (LOT.match(t or "") or {"w": ""})["w"]
    if COUNT.match(n):          # "what does 1.7B mean and is that a lot"
        return [{**apart(n)[0], "say": _count(n) + " " + _much(n)}]
    if not w or not SHAPE.search(w) or len(w.split()) > 8:
        return called(w) if w else []
    got = [p for s in SHAPE.findall(w) for p in apart(s) if p["known"]]
    return got[:5]


def _much(n):
    """Is that a lot? By the number alone, so only in broad words"""
    if n[0] in "aA":
        return "Only MoE models have such a number."
    v = float(n[:-1])
    return ("That is small: quick and light, but it gets facts wrong more often." if v < 5 else "That is medium: fits many graphics cards." if v < 15 else "That is large: better answers, but it needs a strong graphics card or much RAM." if v < 50 else "That is very large: too much for most PCs, unless it is a MoE model.")


def versus(t):
    """"Q4_K_M or Q8_0" -> both lines and how to choose, or "" """
    if not PICK.search(t) or len(t.split()) > 22 or re.search(r"(?i)\b(?:write|make|create|build|convert|download both|script|program|story|code)\b", t):
        return ""
    got = {}
    for c in CODE.finditer(t):
        p = next((p for p in apart(c[0]) if p["known"]), None); b = re.search(r"bout ([\d.]+)(?: to ([\d.]+))? bits", p["say"]) if p else None
        if b and "_" in c[0]:
            got[c[0].upper()] = (float(b[1]), {**p, "piece": c[0].upper()})
    if not 2 <= len(got) <= 4:
        return ""
    l = sorted(got.values(), key=lambda x: x[0]); lo, hi = l[0], l[-1]
    return "\n\n".join(link(p) for _, p in l) + "\n\n**How to choose:** more bits are closer to the original, but the file is larger: %s takes about %.1f times the room of %s. Take the largest one that fits whole on your graphics card with room left for the chat. If it doesn't fit, the smaller one is usually the better choice, because it stays quick.\n\nSend me the link of the model's page on huggingface.co and ask which one fits this PC, then I work it out." % (hi[1]["piece"], hi[0] / lo[0], lo[1]["piece"])


# ---------------- in the chat (Developer): the file answers, not the model's memory
REPO = re.compile(r"(?:huggingface\.co/|hf\.co/|(?<![\w/.:\\]))([A-Za-z0-9][\w.-]*/[\w.-]*(?:GGUF|gguf)[\w.-]*|(?<=huggingface\.co/)[\w.-]+/[\w.-]+)")
SUITS = re.compile(r"(?i)\b(?:which|what|does|do|will|would|can|welche\w*|passt|l\u00e4uft)\b.*\b(?:suits?|fits?|best|right|runs?|work|passt|l\u00e4uft)\b.*\b(?:pc|computer|laptop|machine|here|mine?|me|it|hier)\b")


def start(k):
    global K
    K = k


def link(p):
    return "**%s**: %s%s" % (p["piece"], p["say"], " [More](#label-%s)" % p["id"] if p["id"] else "")


def first(chat, emit):
    """"what does Q5_K_M mean", "which of these suits my PC": answered by KryoSuite, at once. True = done. Not in Magic."""
    last = (chat.get("messages") or [{}])[-1]
    if chat.get("plain") or last.get("role") != "user" or last.get("auto") or last.get("source") not in (None, "kryosuite") or not isinstance(last.get("content"), str):
        return False
    import showme
    t = last["content"].strip(); vs = versus(t); got = asked(t) if len(t) < 300 and not vs else []
    if got:
        return showme._say(chat, emit, "\n\n".join(link(p) for p in got) + "\n\n[How to read a model name](#label-)")
    if len(t) > 400 or not vs and not SUITS.search(t):
        return False
    users = [m["content"] for m in chat["messages"][-9:] if m.get("role") == "user" and isinstance(m.get("content"), str)]
    repo = next((m[1] for x in reversed(users) for m in [REPO.search(x)] if m), None)
    if not repo:
        return showme._say(chat, emit, vs + "\n\n[How to read a model name](#label-)") if vs else False
    if K.offline_only(chat):
        return showme._say(chat, emit, "This chat is private, so I don't ask huggingface.co for the file sizes. Without them I can't say what fits. In a normal chat I can.")
    r = K.more_ask({"do": "pick", "link": repo}); p = r.get("pick") or {}
    return showme._say(chat, emit, suits(p) if p.get("sizes") else "I can't say yet: %s" % (r.get("error") or "that page has no file KryoSuite can use."))


def suits(p):
    """The size suggestion in words. The numbers and the choice are the planner's, the same as in Add features."""
    import sizes
    best = next((s for s in p["sizes"] if s["key"] == p["best"]), p["sizes"][0])
    if best["runs"] == "big":
        return "**%s**: no size of it fits this PC." % p["name"]
    takes = "%s%s of normal memory (RAM)" % (sizes.said_mb(best["card_mb"]) + " of graphics memory (VRAM) and " if best["card_mb"] else "", sizes.said_mb(best["ram_mb"]))
    return "For **%s** I would take **%s** (%s). %s\n\nEstimated for this PC: it takes about %s%s.\n\nYou can add it in Settings, Add features, Models." % (p["name"], best["quant"] or best["size"], best["size"], p.get("best_why") or "", takes, " and writes about %s tokens per second" % ("%.1f" % best["pace"] if best["pace"] < 20 else "%d" % round(best["pace"])) if best["pace"] else "")


def note(chat, t):
    """A longer question with such words in it: only the entries it speaks of go to the model."""
    if chat.get("plain") or not t or len(t) > 1500 or "?" not in t:
        return ""
    got = {p["piece"].lower(): p for s in SHAPE.findall(t) for p in apart(s) if p["known"]}
    return "[What these words in a model name mean, from KryoSuite's own list. Use this, not your memory:\n%s]" % "\n".join("%s: %s" % (p["piece"], p["say"]) for p in list(got.values())[:6]) if got else ""


def answer(b):
    """For the page."""
    a = b.get("do")
    if a == "all":
        d = load(); f = families
        fam = {"id": "family", "title": "Families", "say": "Models in one family are related.", "more": "", "items": [{"id": "family-" + k, "name": x[0], "say": x[1]} for k, x in f.ALL.items()]}
        return {"ok": True, "say": d["say"], "start": d["start"], "groups": [fam] + [{**g, "items": [{k: x[k] for k in ("id", "name", "say", "also") if k in x} for x in g["items"]]} for g in d["groups"]], "choose": d["choose"], "limits": d["limits"], "sources": d["sources"]}
    if a == "names":
        return {"ok": True, "names": {str(n)[:300]: apart(n) for n in (b.get("names") or [])[:80]}}
    if a == "apart":
        n = str(b.get("name") or "").strip()[:300]; m = REPO.search(n); repo = m[1] if m else ""; row = None
        if not repo and n:
            rows = K.more_ask({"do": "view"}).get("rows") or []; w = re.sub(r"(?i)\.gguf$", "", n).lower()
            row = next((r for r in rows if r.get("repo") and (r["id"] == b.get("id") or w == str(r["name"]).lower())), None)
        code = CODE.search(n)
        return {"ok": True, "name": n, "pieces": apart(n), "repo": repo, "id": row["id"] if row else "", "code": code[0].upper() if code else ""}
    if a == "fits":          # the planner's own answer, no second calculation
        r = K.more_ask({"do": "sizes", "id": b["id"]} if b.get("id") else {"do": "pick", "link": str(b.get("repo") or "")[:300]})
        p = r.get("sizes") if b.get("id") else r.get("pick")
        return {"ok": bool(p and p.get("sizes")), "list": p, "error": r.get("error") or ("That page has no file KryoSuite can use." if p else "")}
    return {"ok": False, "error": "unknown"}
