# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""jobrecord.py (first part) - one short page about a job, kept by the program: what was asked, what the person added while it was being worked on, what is made, what went wrong.
Put together from what is there already (messages, kept.py, manage.py); stored is only what stands nowhere else: chat["record"] = {"v": 1, "changes": [{n, at, words, state, kind, short, over}]}.
  words = the person's own, never changed. short = somebody's summary of them; it goes along, never instead, and only when every number, file and size in it was really said.
  state = waiting, handed over, taken back. A model never writes in here."""
import re, time

KINDS = ("change", "question", "new wish", "changed mind", "stop")
STATES = ("waiting", "handed over", "taken back")
MOST, ROOM = 300, 6000          # entries; letters of a page
MADE = re.compile(r"(?i)^(?:written|wrote|saved|created|edited|changed|copied|moved)\b[^\n:]*:?\s+(.+?)\s*$", re.M)
HARD = re.compile(r"[\w-]+\.[A-Za-z]\w{0,5}\b|\d+(?:[.,]\d+)?")          # what must not be made up: file names, numbers


def _text(m):
    c = m.get("content")
    return (" ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")).strip()


def _own(m):
    return str(m.get("said") or _text(m)).strip()


def _list(chat):
    r = chat.get("record")
    return r["changes"] if isinstance(r, dict) and isinstance(r.get("changes"), list) else []


def add(chat, words, handed=False):
    """The person said something while the job was running. handed = the model got it at once, word for word."""
    if not isinstance(chat.get("record"), dict) or not isinstance(chat["record"].get("changes"), list):
        chat["record"] = {"v": 1, "changes": []}
    l = chat["record"]["changes"]; x = {"n": max((y["n"] for y in l), default=0) + 1, "at": round(time.time()), "words": str(words), "state": "handed over" if handed else "waiting"}
    l.append(x); del l[:-MOST]
    return x


def check(chat, n, kind, short="", over=None):
    """What somebody suggests about entry n. False = the short version says something nobody said: it is thrown away, the rest counts."""
    x = next((y for y in _list(chat) if y["n"] == n), None)
    if not x or kind not in KINDS:
        return False
    x["kind"] = kind; o = next((y for y in _list(chat) if y["n"] == over and over != n), None)
    if o:
        o["over"], o["state"] = n, "taken back"
    said = " ".join([y["words"] for y in _list(chat)] + [_own(m) for m in chat.get("messages") or [] if m.get("role") == "user"] + made(chat)).casefold(); there = set(HARD.findall(said))
    if any(h.casefold() not in there for h in HARD.findall(short or "")):
        x.pop("short", None)
        return False
    if short:
        x["short"] = short
    return True


def news(chat):
    """What the model hasn't got yet, once. '' = nothing new."""
    got = [x for x in _list(chat) if x["state"] == "waiting" and x.get("kind") != "question"]
    for x in got:
        x["state"] = "handed over"
    return "\n".join('- "%s"%s' % (x["words"], " (in short: %s)" % x["short"] if x.get("short") else "") for x in got)


def wake(chat):
    """After a restart: what was handed over, but isn't in the talk, waits again."""
    here = {_own(m) for m in chat.get("messages") or [] if m.get("role") == "user" and m.get("said")}
    for x in _list(chat):
        if x["state"] == "handed over" and x["words"] not in here:
            x["state"] = "waiting"


def back(chat):
    """The chat was cut back: what was said after that point was never said."""
    if not isinstance(chat.get("record"), dict):
        return
    here = {_own(m) for m in chat.get("messages") or [] if m.get("role") == "user"}; l = [x for x in _list(chat) if x["words"] in here]; ns = {x["n"] for x in l}
    for x in l:
        if x.get("over") and x["over"] not in ns:
            x.pop("over"); x["state"] = "handed over"
    chat["record"]["changes"] = l


def clean(chat):
    """A chat from another PC: only entries of the right shape."""
    r = chat.pop("record", None); out = []
    for x in r["changes"] if isinstance(r, dict) and isinstance(r.get("changes"), list) else []:
        if isinstance(x, dict) and type(x.get("n")) is int and isinstance(x.get("words"), str) and x.get("state") in STATES and x["n"] not in {y["n"] for y in out}:
            y = {"n": x["n"], "at": x["at"] if type(x.get("at")) in (int, float) else 0, "words": x["words"], "state": x["state"]}
            y.update({k: x[k] for k in ("short",) if isinstance(x.get(k), str)}, **({"kind": x["kind"]} if x.get("kind") in KINDS else {}), **({"over": x["over"]} if type(x.get("over")) is int else {})); out.append(y)
    if out:
        chat["record"] = {"v": 1, "changes": out[-MOST:]}


def made(chat):
    """Files the tools say they wrote, each once, in order."""
    out = []
    for m in chat.get("messages") or []:
        if m.get("role") == "tool":
            for p in MADE.findall(str(m.get("content") or "")[:2000])[:20]:
                if p not in out and re.search(r"[\\/]|\.\w{1,5}$", p) and len(p) < 400:
                    out.append(p)
    return out


def wrong(chat):
    out = []
    for m in chat.get("messages") or []:
        t = str(m.get("content") or "").strip()
        if m.get("role") == "tool" and re.match(r"(?i)(?:error|not done|failed)\b", t):
            t = t.split("\n", 1)[0][:200]
            if t not in out:
                out.append(t)
    return out


def _some(rows, room, name):
    """The newest that have room, and how many more there are."""
    got, size = [], 0
    for r in reversed(rows):
        if size + len(r) > room:
            break
        got.append("- " + r); size += len(r) + 3
    return got + (["(and %d more %s)" % (len(rows) - len(got), name)] if len(got) < len(rows) else [])


def page(chat):
    """The whole page, for a model that comes new to the job."""
    import kept
    ms = chat.get("messages") or []; first = next((_own(m) for m in reversed(ms) if m.get("role") == "user" and not m.get("auto") and not m.get("mid")), "")
    plan = chat.get("manage") if isinstance(chat.get("manage"), dict) else {}; goal = plan.get("goal") or first
    out = ["THE JOB, kept by KryoSuite", "Asked for, word for word:", goal if len(goal) <= 2400 else goal[:1600] + "\n[...]\n" + goal[-700:]]
    rules = [x["text"] for x in kept.now(chat)]; open_ = [x for x in _list(chat) if x["state"] != "taken back" and x.get("kind") != "question"]
    if rules:
        out += ["Rules and decisions of the user:"] + _some(rules, 1200, "older ones")
    if open_:
        out += ["Added while it was being worked on, newest first; the newest counts:"] + _some(['"%s"' % x["words"] for x in open_], 1200, "older ones")
    if plan.get("steps"):
        out += ["The plan:"] + ["- [%s] %s" % ({"done": "done", "now": "now"}.get(s.get("s"), "later"), str(s.get("do"))[:160]) for s in plan["steps"][:25]]
    bad, files = wrong(chat), made(chat)
    if bad:
        out += ["Went wrong, newest first:"] + _some(bad, 700, "older ones")
    if files:
        out += ["Made or changed, newest first (from the tools' own results):"] + _some(files, 1000, "files")
    return "\n".join(out)
