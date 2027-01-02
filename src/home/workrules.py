# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""one set of working rules for every chat, model, project and chat engine, and the person's own rules beside it.
Only the person's own page can add or change a rule (home_server.py asks caller.who): no model, web page or file can. The rules of the person stay on this PC."""
import json, os, threading, uuid
import safe_json
LOCK = threading.RLock()
WORK = """HOW TO WORK ON FILES, CODE AND PROGRAMS (talking and writing texts: ignore this part):
1. Change one small thing, then build or run it before the next change. Never collect changes.
2. When it fails, read the FIRST error only. Open that place in the file as it is now, repair just that, build again.
3. Change parts of a file. Don't write an existing file again whole from memory: that takes away changes made since.
4. The same step with the same result twice: stop doing it. Look for the cause, then take another way. After two other ways failed, ask the user one clear question and say what you recommend.
5. Read long files in parts, up to the part you need. A text that was cut off is not the whole file.
6. Keep what already works. Look at what is there before you make something new.
7. At the end say what you tested, what came out, and what you didn't test. Not run is not done."""
# 0.2.25: the same seven for a model with little memory (quiet.small): said in full they took a tenth of what such a model gets
SHORT = """HOW TO WORK ON FILES AND CODE (not for talk): change one small thing, then build or run it. When it fails, read the FIRST error only, repair just that, build again. Change parts of a file, never write it again whole from memory. Same result twice: find the cause, take another way; after two failed ways ask one question. Read long files in parts. Keep what works. At the end say what you tested and what you didn't."""
_file = lambda k: os.path.join(k.CFG, "my-rules.json")
K = None


def start(k):
    global K
    K = k


def _read():
    d = safe_json.read(_file(K), None, lambda d: d if isinstance(d, dict) and isinstance(d.get("rules"), list) else False) if K else None
    d = d or {"on": True, "rules": []}
    return {"on": d.get("on") is not False, "rules": [r for r in d["rules"] if isinstance(r, dict) and str(r.get("text") or "").strip() and r.get("id")]}


def text(short=False):
    """What every chat gets, "" when there is nothing. The person's own rules are never shortened."""
    d = _read(); mine = "\n".join("- " + " ".join(str(r["text"]).split()) for r in d["rules"])
    return "\n\n".join(x for x in ((SHORT if short else WORK) if d["on"] else "", "THE USER'S OWN RULES for every chat (they count before the rules above):\n" + mine if mine else "") if x)


def seen():
    d = _read()
    return dict(d, work=WORK, letters=len(text()))


def act(b):
    """add / change / remove / on. -> what the page shows then."""
    with LOCK:
        d = _read(); do, t = b.get("do"), str(b.get("text") or "").strip()
        if do in ("add", "change") and not t:
            return {"error": "Write the rule first."}
        if do == "add":
            if all(r["text"] != t for r in d["rules"]):
                d["rules"].append({"id": uuid.uuid4().hex[:8], "text": t})
        elif do == "change":
            hit = [r for r in d["rules"] if r["id"] == b.get("id")]
            if not hit:
                return {"error": "This rule isn't there any more."}
            hit[0]["text"] = t
        elif do == "remove":
            d["rules"] = [r for r in d["rules"] if r["id"] != b.get("id")]
        elif do == "on":
            d["on"] = bool(b.get("on"))
        else:
            return {"error": "Unknown."}
        with open(_file(K) + ".new", "w", encoding="utf-8", newline="\n") as h:
            json.dump(d, h, ensure_ascii=False, indent=1)
        os.replace(_file(K) + ".new", _file(K))
    return seen()


def file_with(name, *before):
    """A file of KryoSuite's own with these texts and the rules, for programs that read their rules from a file. -> its path, "" when there is nothing to say."""
    t = "\n\n".join(x.strip() for x in (*before, text()) if x and x.strip())
    if not t:
        return ""
    f = os.path.join(K.CFG, name)
    try:
        with open(f, encoding="utf-8") as h:
            if h.read() == t + "\n":
                return f
    except (OSError, ValueError):
        pass
    try:
        with open(f + ".new", "w", encoding="utf-8", newline="\n") as h:
            h.write(t + "\n")
        os.replace(f + ".new", f)
    except OSError:         # full drive: the older text still counts, it is written with the next answer
        return f if os.path.isfile(f) else ""
    return f
