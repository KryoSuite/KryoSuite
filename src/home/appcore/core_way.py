# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Way A inside the program maker: description -> window -> built -> tried out. make() gives the same answer as apps.make(), or None: then the way of today does it (the wish doesn't fit, or the description didn't get right).
A is the module apps (or something with the same functions in a test)."""
import html, json, os, re, tempfile
import core_check as describe, core_form as window
ROUNDS = 4
CALL = "CoreWindow.Start("

def guide():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "guide_core.txt"), encoding="utf-8") as f: return f.read()
def of(p):
    """The description inside a program made this way, else None. It stands in the code itself: whoever has the program has it."""
    m = re.search(r'(?s)const string Description = @"((?:[^"]|"")*)";', (p or {}).get("code") or "")
    try: return json.loads(m.group(1).replace('""', '"')) if m else None
    except ValueError: return None

PARTS = ("list", "once", "reckoner", "timer", "rename")
def wanted(d):
    """What an answer wants that isn't in the description: -> (parts there are not, names of boxes it wanted the program to fill in)"""
    ps = [p for p in (d.get("parts") if isinstance(d, dict) and isinstance(d.get("parts"), list) else []) if isinstance(p, dict)]; fs = [f for p in ps for k in ("fields", "inputs") for f in (p.get(k) if isinstance(p.get(k), list) else []) if isinstance(f, dict)]
    return [str(p.get("part")) for p in ps if p.get("part") not in PARTS], {str(f[k]).strip().casefold() for f in fs if {"value", "formula", "what"} & set(f) for k in ("id", "label") if f.get(k)}
def boxes(d, names):
    """The boxes of the description a person would have to fill in although the program was meant to."""
    return [str(f.get("label") or f.get("id")) for p in d["parts"] for k in ("fields", "inputs") for f in p.get(k) or [] if {str(f.get("id")).casefold(), str(f.get("label")).casefold()} & names]

def country():
    """Does this PC count in miles and pounds (a setting of Windows)?"""
    try:
        import ctypes; b = ctypes.create_unicode_buffer(4); return bool(ctypes.windll.kernel32.GetLocaleInfoEx(None, 0xD, b, 4)) and b.value == "1"
    except Exception: return False

SHOWN = {"name": ("1 to 3 words",), "icon": ("one emoji",), "about": ("one or two sentences: what it does",)}          # what the guide shows as an example: a small model hands it back as if it were the answer


def real(d, old):
    """Nobody's program is called "1 to 3 words"."""
    for k, v in SHOWN.items():
        if str(d.get(k) or "").strip().lower() in v:
            if old and old.get(k): d[k] = old[k]
            else: d.pop(k)
    return d


def as_before(d, was, words=""):
    """The same program, whatever its label says now, unless the label is what they want changed."""
    if not was: return False
    skip = () if re.search(r"(?i)\b(?:names?d?|call(?:ed)?|title|rename|icon|colou?rs?|nenn\w*|titel|farbe\w*|symbol)\b", words) else ("name", "about", "icon", "color")
    return all(d.get(k) == was.get(k) for k in set(d) | set(was) if k not in skip)


def ask(words, say, old, log, note="", faults=(), before=None, used=False):
    """-> a clean description, or None"""
    was = describe.check(old)[0] if old else None; head = guide() + "\n\n---\n"
    if old: head += "This program is there and in use:\n%s\n\nThe person now wants this changed, in their own words:\n%s\n\nGive the whole description again with exactly that changed. Every id and everything else stays as it is: people have entries in it." % (json.dumps(old, ensure_ascii=False), words)
    else: head += "The person's request, in their own words. Everything they ask for counts:\n%s%s" % (words, note)
    if not old and country() and not re.search(r"(?i)\b(?:kg|kilo\w*|km|cm|met(?:er|re)s?|celsius|lit(?:er|re)s?)\b", words): head += "\n\nWhere they live people count in miles, pounds, feet and Fahrenheit. When they name no unit themselves, take these."
    text, last = head, None
    if before: text = head + "\n\nYour description:\n%s\n\n%s\n- %s\n\nGive the whole description again, put right." % (json.dumps(before, ensure_ascii=False), "The window was built from it and tried out. This was wrong when it was used (look first at the formulas: is something taken away the wrong way round?):" if used else "This is still missing or wrong:", "\n- ".join(faults[:8]))
    own, told = set(), False
    for n in range(ROUNDS):
        got = say(text)
        if got is None: return None
        got = re.sub(r"(?s)<think>.*?</think>", "", got); d, bad = describe.read(got)
        if isinstance(d, dict) and "no" in d and "parts" not in d: log(event="core_no", why=str(d["no"])[:200]); return None
        if isinstance(d, dict): d = real(d, old)
        odd, mine = wanted(d); own |= mine
        if odd: log(event="core_no", why="no part like " + ", ".join(odd)[:120]); return None          # it needs something the tested core hasn't got: never a make-believe out of boxes
        if d is not None:
            try: d, more = describe.check(d, was)
            except Exception as e: log(event="core_odd", why="%s: %s" % (type(e).__name__, str(e)[:160])); more = ["Something in it has another form than described (%s). Look at every list and object: filter is a list of ids, set an object, fields a list of objects." % str(e)[:80]]          # the checker stumbled: the model's turn, never the end
            bad = bad + more
            if not bad: bad = describe.measures(d, words)
            if not bad: bad = ['"%s": in your first answer the program worked this out, now the person would have to type it in. Make it a worked value, a total (what is left of a limit: "from") or a result, or answer only {"no": "what is missing"}.' % x for x in boxes(d, own)]
        log(event="core_described", ok=not bad, round=n + 1, faults=bad[:6])
        if not bad and old and as_before(d, was, words) and not used and not told and not there(words, window.make(d)["xaml"], say, d):          # nothing is different, and it isn't there: said once
            told = True; log(event="core_same"); text = head + "\n\nYour description is exactly the one from before, so nothing would change. When the wish is in it already, give it again. Otherwise put it in now. When nothing in the description can do it, answer only {\"no\": \"what is missing\"}."; continue
        if not bad: return d
        if bad == last: return None          # the same faults twice: it won't get there
        last = bad; text = head + "\n\nYour answer:\n%s\n\nThis isn't right yet:\n- %s\n\nGive the whole description again, put right." % (got.strip()[:12000], "\n- ".join(bad[:8]))
    return None

def shows(d):
    """What the program shows by itself, with what it means."""
    o = {}
    for p in d["parts"] if d else []:
        for r in p.get("results") or []: o[r["label"]] = "a result: " + r["value"]
        for w in p.get("worked") or []: o[w["label"]] = "a column: " + w["value"]
        for t in p.get("totals") or []: o[t["label"]] = "%s %s" % (t["what"], "where " + t["where"] if t.get("where") else t.get("of", ""))
        for r in p.get("remind") if isinstance(p.get("remind"), list) else []: o[r["say"]] = "a line on top that names every entry where " + r["when"]
        for w in p.get("worked") or []: o.pop(w["label"], None) if w.get("hidden") else None
    return o
def there(words, xaml, say, d=None):
    """The words of the box, button or line that does what they ask for already, "" = nothing does. Only what stands in the window letter for letter."""
    has = [html.unescape(x) for x in re.findall(r'(?:Text|Content|Hint|Header)="([^"{]{2,60})"', xaml or "")]; has = [x for x in dict.fromkeys(has) if re.search(r"\w\w", x)]; mean = shows(d); has += [x for x in mean if x not in has]
    if not has: return ""
    got = say("Somebody has a small Windows program. In its window stand these words:\n- %s\n\nThey now ask for this:\n%s\n\nIs exactly that possible in this window already, with one of these boxes or buttons, or does one of these lines tell them that already? Then answer with its words from the list, letter for letter, without what stands in brackets, and nothing else. If not, or if you aren't sure, answer: no" % ("\n- ".join("%s (%s)" % (x, mean[x]) if x in mean else x for x in has[:60]), words.split("\n\nTheir wish from the beginning")[0])) or ""
    got = re.sub(r"(?s)<think>.*?</think>", "", got).strip().strip("-\u2022\"\u201c\u201d'` ."); return next((x for x in has if x.lower() == got.lower()), "")

def make(A, words, say, stop, tell, old, log, work, save, note="", check=None):
    """old = the program that gets changed (made this way) or None."""
    was = of(old) if old else None
    if old and not was: return None
    tell("working out what it needs"); d = ask(words, say, was, log, note); best = saved = None
    again = filled = False
    for n in range(3):
        if d is None or stop(): break
        p = window.make(d); p["name"] = A.safe_name(p["name"])
        if old: p.update({k: old.get(k) for k in ("name", "id", "icon", "color")})
        p["id"] = p.get("id") or A.new_id(p["name"]); p["keep"] = bool((old or {}).get("keep")); p.pop("describe")
        tell("building it"); b = tempfile.mkdtemp(prefix="core%d-" % n, dir=work); exe, bad = A.build(p, b); log(event="core_build", ok=bool(exe), faults=bad[:4])
        if not exe: break          # never the model's fault: the way of today goes on
        tell("opening it and trying it out"); r = A.try_out(exe, p["steps"], p["again"], b, stop=stop)
        if r.get("tester"): break
        if old:
            r["faults"] = [f for f in r.get("faults") or [] if not f.startswith("FOREVER")]; tell("checking that what was saved before still works"); saved = A.before_change(old, work, stop) if saved is None else saved
            if saved: r["faults"] = r["faults"] + A.older(exe, p, r, saved, b, stop)
        if A.rank(r) < 20 and hasattr(A, "round_trip"):          # used once like a person would, held against the description
            tell("using it once like a person would"); more = A.round_trip(exe, p, r, words, b, stop, old); r["faults"] = (r.get("faults") or []) + more; log(event="app_trip", faults=more[:6], **r["trip"])
        m = A.rank(r); r["aged"] = bool(old); r["kept"] = any(s[0] == "see" for s in p["again"]) and not any(f.startswith("CHECK after") for f in r.get("faults") or []); log(event="core_try", rank=m, faults=(r.get("faults") or [])[:8])
        if m >= 20:
            if again or stop(): break
            again = True; tell("putting right what went wrong"); d2 = ask(words, say, was, log, note, r.get("faults") or [], d, True); log(event="core_again", changed=bool(d2) and d2 != d)
            if d2 is None or d2 == d: break
            d = d2; continue
        gaps = None
        if check:
            tell("comparing it with what was asked for")
            try: gaps = check(p, r, (r.get("pics") or [""])[0])
            except A.StoppedByUser: raise
            except Exception as e: log(event="app_model_lost", why=type(e).__name__)
        if best is None or gaps is not None and len(gaps) < len(best[4] or ()): best = (m, p, exe, r, gaps); save(p, r.get("faults") or [])
        if not gaps or filled: break
        filled = True
        tell("putting in what is still missing"); d = ask(words, say, was, log, note, ["%s (%s)" % (g["t"], g.get("why") or "missing") for g in gaps], d)
    if stop(): raise A.StoppedByUser()
    if not best: return None
    m, p, exe, r, gaps = best
    if old and p.get("code") == old.get("code") and p.get("xaml") == old.get("xaml"): p["there"] = there(words, p["xaml"], say, was)
    p["missing"] = [g["t"][:90] for g in gaps or []][:12]; p["untried"] = (r.get("trip") or {}).get("open") or []
    return {"ok": True, "p": p, "exe": exe, "result": r, "folder": work, "rank": m}
