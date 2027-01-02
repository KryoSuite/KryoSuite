# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Way A of the program maker: the model writes a description (JSON), this file checks it; core_form.py makes the window from it; Core.cs and CoreWindow.cs do the work.
read(text) -> (description or None, [faults])   check(d, old) -> (clean description, [faults])
Every fault is a sentence the model can act on. Nothing in a description is ignored without a word: a key nobody knows is a fault."""
import json, re
from core_ref import parse, N

KINDS = ("text", "long", "number", "amount", "date", "time", "yesno", "stars", "choice", "pick")
SAME = {"clock": "time", "clock time": "time", "hour": "time", "time of day": "time", "string": "text", "note": "long", "notes": "long", "longtext": "long", "long text": "long", "multiline": "long", "int": "number", "integer": "number", "decimal": "number", "money": "amount", "price": "amount", "currency": "amount", "bool": "yesno", "boolean": "yesno", "yes/no": "yesno", "checkbox": "yesno", "tick": "yesno", "rating": "stars", "select": "choice", "option": "choice", "options": "choice", "reference": "pick", "link": "pick", "day": "date"}
FIELD = "id label kind unit hint start must keep whole least most choices from".split()
KEYS = {"": "name language icon color money about parts own".split(), "list": "part id title one empty fields worked totals actions sort filter find remind draw".split(), "once": "part title fields".split(), "reckoner": "part title inputs results".split(), "timer": "part title minutes buttons phases rounds".split(), "rename": "part title pictures".split(),
        "worked": "id label kind unit value hidden".split(), "total": "label what of where by in on kind unit from big".split(), "action": "label set all ask new".split(), "remind": "when say show".split(), "draw": ["label"], "timer button": "label minutes".split()}
FUNCS = {"if": (3, 3), "isempty": (1, 1), "round": (1, 2), "up": (1, 2), "down": (1, 2), "abs": (1, 1), "min": (2, 9), "max": (2, 9), "add": (2, 3), "hoursbetween": (2, 2), "yearly": (1, 1), "turns": (1, 1), "prev": (1, 2), "linked": (2, 2), "lastlinked": (2, 2), "dayname": (1, 1)}
WORDS = {"today": "date", "yes": "yesno", "no": "yesno", "empty": None}
TYPE = {"text": "text", "long": "text", "choice": "text", "pick": "text", "number": "number", "amount": "number", "stars": "number", "date": "date", "time": "time", "yesno": "yesno"}
SAYS = {"text": "a text", "number": "a number", "date": "a date", "time": "a clock time", "yesno": "yes or no"}
SPAN = "day days week weeks month months year years".split()
UNITS = {"weight": r"(?i)\b(kilos?|kilograms?|kilogramm|kg|grams?|gramm|pounds?|pfund|lbs?|ounces?|oz|stones?|tons?|tonnen)\b", "length": r"(?i)\b(feet|foot|ft|inch|inches|zoll|cm|mm|km|centimet(?:er|re)s?|zentimeter|millimet(?:er|re)s?|met(?:er|re)s?|kilomet(?:er|re)s?|kilometern?|miles?|meilen?|yards?)\b", "temperature": r"(?i)\b(celsius|fahrenheit|kelvin)\b|\u00b0[CF]\b", "volume": r"(?i)\b(lit(?:er|re)s?|gallons?|gallonen|millilit(?:er|re)s?|ml|cups?|pints?)\b"}
ID = re.compile(r"[a-z][a-z0-9_]{0,30}\Z")

def plain(f):
    """The name without the unit in brackets at its end: the window writes the unit itself."""
    u = str(f.get("unit") or "").strip(); return re.sub(r"\s*[(\[]\s*(?:in\s+)?%s\s*[)\]]\s*$" % re.escape(u), "", f["label"], flags=re.I) or f["label"] if u else f["label"]


def slug(s):
    s = (s or "").lower().replace("\u00e4", "ae").replace("\u00f6", "oe").replace("\u00fc", "ue").replace("\u00df", "ss"); s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:28]
    return s if ID.match(s) else "f_" + s if s else ""

def whole(text):
    """The last whole description in an answer with more than one ("Wait, let me redo this"), else the answer as it is."""
    found, i, j = [], text.find("{"), json.JSONDecoder()
    while i >= 0:
        try: d, end = j.raw_decode(text, i)
        except ValueError: i = text.find("{", i + 1); continue
        if isinstance(d, dict) and ("parts" in d or "no" in d): found.append(text[i:end])
        i = text.find("{", end)
    return found[-1] if len(found) > 1 else text

def read(text):
    """The description out of the model's answer. -> (dict or None, [faults])"""
    t = re.sub(r"(?s)^.*?```(?:json)?\s*\n(.*?)```.*$", r"\1", whole(text or "")); a, b = t.find("{"), t.rfind("}")
    if a < 0 or b < a: return None, ["There is no description in the answer. Write one JSON object and nothing else."]
    twice = []
    def pairs(p):
        k = [x for x, _ in p]; twice.extend(x for x in set(k) if k.count(x) > 1); return dict(p)
    t = t[a:b + 1]; a, b = 0, len(t) - 1
    for _ in range(3):          # one closing bracket too many inside: the AI does that often, and it is taken out instead of asked about
        try: json.loads(t); break
        except ValueError as e:
            i = getattr(e, "pos", -1)
            if not str(e).startswith("Expecting ',' delimiter") or not 0 <= i < len(t) - 1 or t[i] not in "}]": break
            t = t[:i] + t[i + 1:]; b = len(t) - 1
    try: twice.clear(); d = json.loads(t[a:b + 1], object_pairs_hook=pairs)
    except ValueError as e: return None, ["The JSON can't be read: %s, near: %s" % (e, t[a:b + 1][max(0, getattr(e, "pos", 0) - 40):getattr(e, "pos", 0) + 20].replace("\n", " "))]
    return d, ['"%s" stands twice in the same place: only one of them would count.' % x for x in twice]

def number(v):
    if isinstance(v, bool): return None
    try: n = N(str(v)); return n if n.is_finite() else None
    except Exception: return None

MONEY = re.compile(r"(?i)[$\u20ac\u00a3]|price|cost|\bpa(?:y|id)|amount|money|euro|dollar|\bfee|wage|salary|income|rent\b|budget|spen[dt]|saved|saving|\bbill|\btips?\b|\bow(?:e|es|ed)\b|worth|value|earn|debt|loan|expense|preis|kosten|betrag|geld|miete|lohn|gehalt|ausgab|einnahm|rechnung|wert|schuld|gespart")
def fits(f, v):
    """Can this field hold this kept value?"""
    k = f["kind"]
    if k == "date": return v == "today" or bool(re.fullmatch(r"\d{4}-\d\d-\d\d", v))
    if k == "time": return bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v))
    if TYPE[k] == "number":
        n = number(v); lo, hi = (N(1), N(5)) if k == "stars" else (number(f.get("least", "x")), number(f.get("most", "x")))
        return n is not None and (lo is None or n >= lo) and (hi is None or n <= hi) and not ((f.get("whole") or k == "stars") and n != n.to_integral_value())
    return v in ("yes", "no") if k == "yesno" else v in f.get("choices", []) if k == "choice" else k != "pick"

MEASURES = (("pounds", "lb", r"\b(?:pounds?|lbs?)\b", "kg", r"\b(?:kg|kilos?|kilograms?)\b"), ("miles", "mi", r"\b(?:miles?|mph)\b", "km", r"\b(?:km|kilomet(?:er|re)s?|km/h|kmh)\b"), ("feet or inches", "ft or in", r"\b(?:feet|foot|ft|inch(?:es)?)\b", "m or cm", r"\b(?:cm|m|met(?:er|re)s?|centimet(?:er|re)s?)\b"))
def measures(d, words):
    """They say pounds, and the program counts in kg (or the other way round): their word counts."""
    o = []; has = lambda r, t: re.search("(?i)(?<![a-z'’])" + r, re.sub(r"(?<=\d)(?=[a-z])", " ", t))
    for name, short, one, other, two in MEASURES:
        a, b = has(one, words), has(two, words)
        if bool(a) == bool(b): continue          # neither, or both: that is a converter
        if a and short == "lb" and re.search(r"(?i)\bpounds?\b", words) and re.search(r"(?i)price|cost|\bpay|\bpaid|spen[dt]|salary|rent\b", words): continue          # money, not weight
        for f in [f for p in d["parts"] for k in ("fields", "inputs", "worked", "results") for f in p.get(k) or [] if isinstance(f, dict) and f.get("unit")]:
            if has(two if a else one, str(f["unit"])) and not has(one if a else two, str(f["unit"])): o.append('they say %s, and "%s" is in %s. Take their unit everywhere: %s.' % (a.group() if a else b.group(), f["label"], f["unit"], short if a else other))
    return o

def check(d, old=None):
    """-> (the description in its clean form, [faults]). old = the clean description before a change: what people have entered has to live on."""
    F = []
    def say(s, *a): F.append(s % a if a else s)
    def words_(x):          # "hours" is what many people call a box of theirs, so the function has a longer name, and the short one is understood
        if isinstance(x, dict): return {k: re.sub(r"\bhours\s*\((?=[^()]*,)", "hoursbetween(", re.sub(r"\bweekday\s*\(", "dayname(", re.sub(r"\blast\s*\((?=\s*\w+\s*,)", "lastlinked(", v))) if k in ("value", "where", "of", "when") and isinstance(v, str) else words_(v) for k, v in x.items()}
        return [words_(v) for v in x] if isinstance(x, list) else x
    d = words_(d)
    if not isinstance(d, dict): return None, ["The description has to be one JSON object."]
    d = json.loads(json.dumps(d)); d["name"] = str(d.get("name") or "").strip()
    def known(o, what, where):
        for k in list(o):
            if o[k] is None: del o[k]
            elif k not in KEYS.get(what, FIELD): say('%s: "%s" is not a word of the description and would do nothing. Possible here: %s. When nothing in the description can do what was meant, answer only {"no": "what is missing"}.', where, k, ", ".join(KEYS.get(what, FIELD)))
    known(d, "", "At the top")
    if not d["name"]: say("The program has no name.")
    if d.setdefault("language", "en") not in ("en", "de"): d["language"] = "en"          # the core's own words exist in these two
    if d.get("color") and not re.fullmatch("#[0-9A-Fa-f]{6}", str(d["color"])): del d["color"]
    d["money"] = str(d.get("money") or "")
    if len(d["money"]) > 4: say('"money" is only the sign, such as $ or \u20ac; leave it out for the one of the PC.')
    if "own" in d and not isinstance(d["own"], str): say('"own" is C# code as a text.')
    if not isinstance(d.get("parts"), list) or not d["parts"] or not all(isinstance(p, dict) for p in d["parts"]): return d, F + ['"parts" has to be a list with at least one part.']
    lists, once, kinds = {}, [], [p.get("part") for p in d["parts"]]

    def field(f, where, ids, inlist):
        if not isinstance(f, dict): say("%s: every field is an object with id, label and kind.", where); return None
        f["label"] = str(f.get("label") or f.get("id") or "").strip(); f["id"] = str(f.get("id") or slug(f["label"])); at = '%s, field "%s"' % (where, f["label"]); known(f, "field", at); i = f["id"]; f["label"] = plain(f)
        if not f["label"]: say("%s: a field without a label.", where)
        if not ID.match(i) or i == "id": say('%s: the id "%s" has to be small letters, digits and _, beginning with a letter, and not "id".', at, i)
        if i in WORDS or i in ("and", "or", "not") or i in FUNCS: say('%s: the id "%s" is a word of the formulas. Take another one.', at, i)
        if i in ids: say('%s: the id "%s" is there twice.', at, i)
        ids.add(i); k = str(f.get("kind") or "text").lower()
        if k in ("int", "integer"): f["whole"] = True
        k = f["kind"] = SAME.get(k, k)
        if k not in KINDS: say('%s: there is no kind "%s". Possible: %s.', at, k, ", ".join(KINDS)); f["kind"] = "text"; return f
        if f.get("kind") in ("yesno", "stars"): f.pop("keep", None)          # the next thing would begin ticked
        for w in ("must", "keep", "whole"):
            if w in f and not isinstance(f[w], bool): say('%s: "%s" is true or false.', at, w)
        if k == "choice":
            c = f.get("choices"); c = f["choices"] = [str(x).strip() for x in c] if isinstance(c, list) else []
            if len(c) < 2: say("%s: a choice needs at least two choices.", at)
            if len({x.lower() for x in c}) < len(c) or "" in c: say("%s: every choice has to be there once and not be empty.", at)
        elif "choices" in f: say('%s: choices belong to the kind "choice".', at)
        if k == "pick" and not inlist: say("%s: pick is only possible in a list.", at)
        if k != "pick" and "from" in f: say('%s: "from" belongs to the kind "pick".', at)
        for w in ("least", "most", "whole", "unit"):
            if w in f and TYPE[k] != "number": say('%s: "%s" belongs to numbers.', at, w)
        for w in ("least", "most"):
            if w in f and number(f[w]) is None: say('%s: "%s" has to be a number.', at, w); del f[w]
        if "least" in f and "most" in f and number(f["least"]) > number(f["most"]): say("%s: least is more than most.", at)
        if k == "amount" and f.get("unit"): say('%s: an amount has the sign of the money and no unit. Take the kind "number" for things such as km or kWh.', at)
        if k == "text" and re.search(r"(?i)\b\d{1,2}(:\d\d)?\s*(am|pm|uhr)\b|\b\d{1,2}:\d\d\b", str(f.get("hint") or "")): say('%s: this box is for a clock time, so take the kind "time". Then the hours between two of them are hoursbetween(from, to) and nobody has to type them.', at)
        if k == "time" and not f.get("hint"): f["hint"] = "17:30" if d.get("language") == "de" else "5:30 pm"
        if "start" in f:
            s = f["start"]; s = f["start"] = ("yes" if s else "no") if isinstance(s, bool) else str(s)
            if s and not fits(f, s): say('%s: start "%s" doesn\'t fit this field.', at, s)
            elif k == "date" and s not in ("", "today"): say("%s: a fixed date as a start is wrong for nearly every entry. Take today, or leave it out.", at)
        return f

    for n, p in enumerate(d["parts"]):
        kind = p.get("part"); where = 'Part %d (%s)' % (n + 1, p.get("title") or p.get("id") or kind)
        if kind not in ("list", "once", "reckoner", "timer", "rename"): say('Part %d: there is no part "%s". Possible: list, once, reckoner, timer, rename. When none of these does it by itself, answer only {"no": "what is missing"}: a box the person has to fill in is no way out.', n + 1, kind); continue
        known(p, kind, where); ids = set()
        if kind != "list" and kinds.count(kind) > 1: say('There may be only one part "%s".', kind)
        for w in {"list": ["fields", "worked", "totals", "actions", "filter"], "once": ["fields"], "reckoner": ["inputs", "results"]}.get(kind, []):
            if not isinstance(p.setdefault(w, []), list): say('%s: "%s" has to be a list.', where, w); p[w] = []
        if kind == "list":
            p["title"] = str(p.get("title") or p.get("id") or "List"); p["id"] = str(p.get("id") or slug(p["title"])); p.setdefault("one", p["title"])
            if not ID.match(p["id"]): say('%s: the id "%s" has to be small letters, digits and _.', where, p["id"])
            if p["id"] in lists: say('Two lists have the id "%s".', p["id"])
            lists[p["id"]] = p; p["fields"] = [f for f in (field(f, where, ids, True) for f in p["fields"]) if f]
            if not p["fields"]: say("%s: a list needs at least one field.", where)
            elif p["fields"][0]["kind"] in ("yesno", "stars", "long"): say('%s: the first field names the entry (a name, a date or what it is about). "%s" can\'t.', where, p["fields"][0]["label"])
            else: p["fields"][0]["must"] = True          # an entry without a name can't be told from another one
        elif kind == "once": p["fields"] = [f for f in (field(f, where, ids, False) for f in p["fields"]) if f]; once += p["fields"]
        elif kind == "reckoner": p["inputs"] = [f for f in (field(f, where, ids, False) for f in p["inputs"]) if f]
        elif kind == "timer":
            if p.get("rounds") is not None and not p.get("phases"): say('%s: rounds needs "phases": the steps of one round, such as [{"label": "Exercise", "seconds": 45}, {"label": "Rest", "seconds": 15}].', where); p.pop("rounds")
            if p.get("phases"):
                ph = p["phases"] if isinstance(p["phases"], list) else []; [p.pop(k_, None) for k_ in ("minutes", "buttons")]
                for f in ph:
                    if isinstance(f, dict) and "seconds" not in f and number(f.get("minutes")) is not None: f["seconds"] = number(f.pop("minutes")) * 60
                if not 1 <= len(ph) <= 6 or not all(isinstance(f, dict) and str(f.get("label") or "").strip() and number(f.get("seconds")) is not None and 0 < number(f["seconds"]) <= 86400 and number(f["seconds"]) == int(number(f["seconds"])) for f in ph): say('%s: phases is a list of 1 to 6 steps such as {"label": "Rest", "seconds": 15}, each with a label and whole seconds.', where); p["phases"] = [{"label": "Step", "seconds": 60}]
                else: p["phases"] = [{"label": str(f["label"]).strip(), "seconds": int(number(f["seconds"]))} for f in ph]
                r_ = number(p.get("rounds", 1)); p["rounds"] = int(r_) if r_ is not None and 1 <= r_ <= 999 and r_ == int(r_) else 1; p["minutes"] = []; continue
            for b in p["buttons"] if isinstance(p.get("buttons"), list) else []:
                if isinstance(b, dict) and re.search(r"(?i)\d+\s*(?:s|sec\w*|seconds?|min\w*)?\s*(?:on|off|work|rest|exercise|pause|break|arbeit)\b.*\d|\brounds\b|\brunden\b|\bintervals\b", str(b.get("label") or "")): say('%s: the button "%s" would only be called so, it just counts down once. Steps that follow each other are "phases": {"part": "timer", "phases": [{"label": "Exercise", "seconds": 45}, {"label": "Rest", "seconds": 15}], "rounds": 8}.', where, b["label"]); break
            bs = p.get("buttons")
            if bs is not None and (not isinstance(bs, list) or not 1 <= len(bs) <= 8 or not all(isinstance(b, dict) and str(b.get("label") or "").strip() and number(b.get("minutes")) is not None for b in bs)): say('%s: buttons is a list of 1 to 8 such as {"label": "Tea", "minutes": 4}, each with a label and minutes.', where); p.pop("buttons"); bs = None
            if bs:
                for b in bs: known(b, "timer button", '%s, button "%s"' % (where, b["label"])); b["label"] = str(b["label"]).strip()
                if len({b["label"].lower() for b in bs}) < len(bs): say("%s: every button needs a label of its own.", where)
                p["minutes"] = [b["minutes"] for b in bs]
            m = p.setdefault("minutes", [5, 10, 15]); m = m if isinstance(m, list) else []
            if not 1 <= len(m) <= 8 or any(number(x) is None or not 0 < number(x) <= 5999 for x in m): say("%s: minutes is a list of 1 to 8 numbers, such as [5, 10, 15].", where)
        else: p.setdefault("pictures", True)
    of_once = {f["id"]: f for f in once}
    for p in lists.values():
        for f in p["fields"]:
            if f["kind"] == "pick":
                to = lists.get(f.get("from"))
                if not to: say('List "%s", field "%s": "from" has to be the id of a list. There is: %s.', p["title"], f["label"], ", ".join(lists)); f["from"] = p["id"]
                elif to["fields"] and to["fields"][0]["kind"] == "pick": say('List "%s", field "%s": the list "%s" is named by another list itself.', p["title"], f["label"], f["from"])
            if f["id"] in of_once: say('"%s" is an id in the list "%s" and in "once": take different ones.', f["id"], p["title"])

    # ---- formulas: every name is there, every kind fits, nothing goes round in circles
    trail = []
    def worked(l, w):
        if (l["id"], w["id"]) in trail: raise ValueError("%s is worked out from itself" % w["id"])
        trail.append((l["id"], w["id"]))
        try: return kindof(parse(str(w.get("value", ""))), l, {})
        finally: trail.pop()
    def name(n, l, more):
        if n in more: return more[n]
        if n in WORDS: return WORDS[n]
        for f in (l["fields"] if l else []):
            if f["id"] == n: return TYPE[f["kind"]]
        for w in (l["worked"] if l else []):
            if isinstance(w, dict) and w.get("id") == n: return worked(l, w)
        if n in of_once: return TYPE[of_once[n]["kind"]]
        raise ValueError('there is no "%s" here. There is: %s' % (n, ", ".join(([f["id"] for f in l["fields"]] + [str(w.get("id")) for w in l["worked"] if isinstance(w, dict)] if l else list(more)) + list(of_once))))
    def spans(n, l): return any(f["id"] == n and f["kind"] == "choice" and all(c in SPAN for c in f["choices"]) for f in (l["fields"] if l else []))
    def kindof(e, l, more):
        o = e[0]; go = lambda x: kindof(x, l, more)
        def want(x, k, what):
            t = go(x)
            if t not in (k, None): raise ValueError("%s needs %s, and there stands %s" % (what, SAYS[k], SAYS[t]))
        if o == "number": return "number"
        if o == "word": return "text"
        if o == "name": return name(e[1], l, more)
        if o in ("and", "or", "not"):
            for x in e[1:]: go(x)
            return "yesno"
        if o == "neg": want(e[1], "number", "-"); return "number"
        if o != "call":
            a, b = go(e[1]), go(e[2])
            if o in ("=", "!=", "<", ">", "<=", ">="):
                if a and b and a != b: raise ValueError("%s is compared with %s: that never fits" % (SAYS[a], SAYS[b]))
                return "yesno"
            if a == "date" and b == "date" and o == "-": return "number"
            if a == "date" and b in ("number", None) and o in ("+", "-"): return "date"
            if "time" in (a, b): raise ValueError("clock times aren't added or taken away. The time between two of them is hoursbetween(from, to), a number of hours, and the pay is hoursbetween(from, to) * the price of an hour. How long something took (a run, a film) is no clock time: a number in minutes")
            for t in (a, b):
                if t not in ("number", None): raise ValueError('"%s" can\'t reckon with %s' % (o, SAYS[t]))
            return "number"
        f, a = e[1], e[2]
        if f not in FUNCS: raise ValueError('there is no function "%s". Possible: %s' % (f, ", ".join(FUNCS)))
        lo, hi = FUNCS[f]
        if f in ("min", "max") and len(a) == 1: raise ValueError("%s of one value is always that value. It compares values of the same entry, such as max(a, 0), and never looks at the other entries. The best of the list is a total (highest, lowest), and who won is a yesno the person ticks" % f)
        if not lo <= len(a) <= hi: raise ValueError("%s takes %s values" % (f, lo if lo == hi else "%d to %d" % (lo, hi)))
        if f == "if":
            go(a[0]); x, y = go(a[1]), go(a[2])
            if x and y and x != y: raise ValueError("if gives %s one time and %s the other" % (SAYS[x], SAYS[y]))
            return x or y
        if f == "isempty": go(a[0]); return "yesno"
        if f == "round" and len(a) > 1 and a[1][0] == "number" and a[1][1] in (2, 3, 4): raise ValueError("round(x, %s) rounds to %s, %s, %s: the second number is the step. Two places are round(x, 0.01), one place is round(x, 0.1)" % (a[1][1], a[1][1], a[1][1] * 2, a[1][1] * 3))
        if f in ("round", "up", "down", "abs"):
            for x in a: want(x, "number", f)
            if len(a) > 1 and a[1][0] == "number" and a[1][1] <= 0: raise ValueError("the step of %s has to be more than 0" % f)
            return "number"
        if f in ("min", "max"):
            t = {go(x) for x in a} - {None}
            if len(t) > 1: raise ValueError("%s compares different kinds" % f)
            return t.pop() if t else None
        if f == "add":
            want(a[0], "date", f); want(a[1], "number", f)
            if len(a) > 2 and not (a[2][0] == "word" and a[2][1] in SPAN or a[2][0] == "name" and spans(a[2][1], l)): raise ValueError("add ends with 'days', 'weeks', 'months' or 'years' (or a choice of only these words)")
            return "date"
        if f == "hoursbetween": want(a[0], "time", f); want(a[1], "time", f); return "number"
        if f == "dayname": want(a[0], "date", f); return "text"
        if f in ("yearly", "turns"): want(a[0], "date", f); return "date" if f == "yearly" else "number"
        if not l: raise ValueError("%s works only in a list" % f)
        if f == "prev":
            for x in a[1:]: go(x)
            return go(a[0])
        q = lists.get(a[0][1]) if a[0][0] == "name" else None
        if not q or sum(x["kind"] == "pick" and x.get("from") == l["id"] for x in q["fields"]) != 1: raise ValueError('%s needs the id of a list with one pick from "%s"' % (f, l["id"]))
        t = kindof(a[1], q, {})
        if f == "lastlinked": return t
        if t not in ("number", None): raise ValueError("linked adds up numbers only")
        return "number"
    def same(text):
        """No box and no worked value in it: the same for every entry."""
        def names(e): return {e[1]} if isinstance(e, tuple) and len(e) > 1 and e[0] == "name" else set().union(*map(names, e)) if isinstance(e, (tuple, list)) and e else set()
        try: return not names(parse(str(text))) - {"yes", "no", "today", "empty"}
        except (ValueError, RecursionError): return False
    def formula(text, l, more, where, kind=None):
        try: t = kindof(parse(str(text)), l, more)
        except (ValueError, RecursionError) as e: say("%s: %s. The formula: %s", where, e, text); return
        if kind and t and t != TYPE.get(kind, kind): say("%s: the formula gives %s, but %s is wanted. The formula: %s", where, SAYS[t], SAYS[TYPE.get(kind, kind)], text)
    def result(w, l, more, where, ids):
        if not isinstance(w, dict): say("%s: this has to be an object with id, label and value.", where); return False
        w["label"] = str(w.get("label") or w.get("id") or ""); w["id"] = str(w.get("id") or slug(w["label"])); at = '%s, worked out "%s"' % (where, w["label"]); known(w, "worked", at); k = str(w.get("kind", "number")); w["kind"] = SAME.get(k, k); w["label"] = plain(w)
        if w["kind"] not in ("text", "number", "amount", "date", "yesno", "stars"): say('%s: kind "%s" is not possible here.', at, w["kind"]); w["kind"] = "number"
        if w["id"] in ids or not ID.match(w["id"]) or w["id"] in WORDS or w["id"] in FUNCS or w["id"] == "id": say('%s: the id "%s" is taken or not possible.', at, w["id"])
        ids.add(w["id"])
        if "value" not in w: say('%s: "value" with the formula is missing.', at); return False
        formula(w["value"], l, more, at, w["kind"]); v = str(w["value"]); boxes = (p.get("fields") or []) + (p.get("inputs") or [])
        if re.search(r"(?i)\bspeed\b|geschwindigkeit|\bkm/?h\b|\bmph\b", w["label"]) and "60" not in v:          # way / minutes is no speed anybody knows
            m = next((f for f in boxes if isinstance(f, dict) and f.get("kind") in ("number", "amount") and re.search(r"/\s*\(?\s*%s\b" % re.escape(str(f.get("id"))), v) and re.search(r"(?i)\bmin(?:ute)?[sn]?\b", "%s %s %s" % (f.get("id"), f.get("label"), f.get("unit") or ""))), None)
            if m: say('%s: "%s" is in minutes, so this gives the way in one minute. A speed is for one hour: divide by (%s / 60), and give it the unit km/h or mph.', at, m["label"], m["id"])
        return True
    for p in d["parts"]:
        where = '"%s"' % (p.get("title") or p.get("part"))
        if p.get("part") == "reckoner":
            more = {f["id"]: TYPE[f["kind"]] for f in p["inputs"]}; ids = set(more)
            if not p["inputs"] or not p["results"]: say("%s: a reckoner needs inputs and results.", where)
            used = " ".join(str(w.get("value")) for w in p["results"] if isinstance(w, dict))
            def sort(x): return next((k for k, r in UNITS.items() if re.search(r, "%s %s" % (x.get("label", ""), x.get("unit", "")))), None)
            for w in p["results"]:          # a converter: "Kilos" from feet and inches is a number, but never the right one
                if not isinstance(w, dict) or not sort(w) or not any(str(f["label"]).lower() == str(w.get("label") or "").lower() for f in p["inputs"]): continue
                of = [f for f in p["inputs"] if re.search(r"\b%s\b" % re.escape(f["id"]), str(w.get("value")))]; kinds_ = {sort(f) for f in of} - {None}
                if kinds_ and sort(w) not in kinds_: say('%s, worked out "%s": it is made from %s, which is another kind of thing (%s, not %s). To turn one into the other both ways, each side needs a box of its own.', where, w["label"], ", ".join('"%s"' % f["label"] for f in of), " and ".join(sorted(kinds_)), sort(w))
            for f in p["inputs"]:
                if not re.search(r"\b%s\b" % re.escape(f["id"]), used): say('%s: "%s" is typed in and used by no result.', where, f["label"])
            for w in p["results"]:
                if result(w, None, more, where, ids): more[w["id"]] = TYPE[w["kind"]]
        if p.get("part") != "list" or p is not lists.get(p["id"]): continue
        fids = {f["id"]: f for f in p["fields"]}; ids = set(fids); dates = [f["id"] for f in p["fields"] if f["kind"] == "date"]
        for w in p["worked"]:          # "the one before with the same day" is never there: the one before by day is meant
            if dates and isinstance(w, dict) and isinstance(w.get("value"), str): w["value"] = re.sub(r"\bprev\(\s*([^(),]+?)\s*,\s*%s\s*\)" % re.escape(dates[0]), r"prev(\1)", w["value"])
        for w in p["worked"]: result(w, p, {}, where, ids)
        for f in p["fields"]:          # its names come from the person, so no fixed word ever fits
            fixed = re.compile(r"\b%s\s*(?:!=|<>|=)\s*'|'\s*(?:!=|<>|=)\s*%s\b" % ((re.escape(str(f["id"])),) * 2)) if f["kind"] == "pick" else None
            for q, n in [(x, k) for x in p["worked"] + p["totals"] + (p["remind"] if isinstance(p.get("remind"), list) else [p.get("remind")]) if isinstance(x, dict) for k in ("value", "where", "of", "when")] if fixed else []:
                if fixed.search(str(q.get(n) or "")): say('%s, "%s": "%s" is picked from another list, and its names are typed in by the person, so a fixed word never fits. For one total each write "by": "%s" and leave the word out.', where, q.get("label") or q.get("say") or n, f["label"], f["id"])
        s = str(p.get("sort") or "")
        if s and s.lstrip("-") not in ids: say('%s: sort "%s" is no field of this list. There is: %s.', where, s, ", ".join(sorted(ids)))
        p["filter"] = [str(x.get("id") or x.get("field") or "") if isinstance(x, dict) else str(x) for x in p["filter"]]
        for x in p["filter"]:
            if x not in fids or fids[x]["kind"] not in ("choice", "pick", "yesno"): say('%s: filter "%s" has to be a field of the kind choice, pick or yesno. For texts there is "find": true.', where, x)
        for x in p["worked"]:          # hidden and used by nothing: then it was meant to be seen
            if isinstance(x, dict) and x.get("hidden") and x.get("id") and not re.search(r"\b%s\b" % re.escape(str(x["id"])), json.dumps([{k: v for k, v in y.items() if k not in ("id", "label")} for q in d["parts"] if isinstance(q, dict) for k_ in ("worked", "totals", "actions", "remind") for y in (q.get(k_) if isinstance(q.get(k_), list) else [q.get(k_)]) if isinstance(y, dict) and y is not x] + [p.get("sort")])): del x["hidden"]
        for t in p["totals"]:
            if not isinstance(t, dict): say("%s: every total is an object.", where); continue
            t["label"] = str(t.get("label") or ""); at = '%s, total "%s"' % (where, t["label"]); known(t, "total", at); w = t.setdefault("what", "count"); o = next((f for f in p["fields"] + p["worked"] if isinstance(f, dict) and f.get("id") == t.get("of")), {}).get("kind")
            if o == "amount" and t.get("kind", "number") == "number" or "kind" not in t and w in ("first", "highest", "lowest", "latest") and o in ("text", "date", "time", "choice", "pick", "long"): t["kind"] = "amount" if o == "amount" else "date" if o == "date" else "text"
            k = str(t.get("kind", "number")); t["kind"] = SAME.get(k, k); of = next((f for f in p["fields"] + p["worked"] if isinstance(f, dict) and f.get("id") == t.get("of")), {})
            if t["kind"] == "amount" and (w == "count" or o == "number" and of and not MONEY.search(" ".join(str(x or "") for x in (of.get("id"), of.get("label"), of.get("unit"), t["label"]))) and not any(f["kind"] == "amount" and re.search(r"\b%s\b" % re.escape(f["id"]), str(of.get("value") or "")) for f in p["fields"])): t["kind"] = "number"          # miles, hours and pieces are no money
            if t["kind"] not in ("number", "amount", "date", "text"): say('%s: kind "%s" is not possible here.', at, t["kind"]); t["kind"] = "number"
            if w not in ("count", "sum", "average", "highest", "lowest", "latest", "permonth", "perweek", "perday", "first"): say('%s: there is no "%s". Possible: count, sum, average, highest, lowest, latest, permonth, perweek, perday, first.', at, w); continue
            if t.get("from") and not [f for q in d["parts"] if q.get("part") == "once" for f in q["fields"] if f.get("id") == t["from"] and f.get("kind") in ("number", "amount")]: say('%s: "from" has to be the id of a number or amount that stands there once (part "once").', at); t.pop("from")
            if w in ("perday", "perweek", "permonth"):
                if re.search(r"(?i)^\s*(?:this|today|current|diese|heute)", t["label"]) or t.get("in"): say('%s: "%s" is an average, not what came in this week or month. For that take "what": "sum" (or "count") with "in": "today", "week" or "month". For the average say so in the label and leave "in" out.', at, w)
            if w == "average" and t.get("in") and re.search(r"(?i)\b(?:per|a|each|every|pro|je)\s+(?:day|week|month|tag|woche|monat)", t["label"]): say('%s: this is the average of the entries inside this %s, not an average for each one. Take "what": "perday", "perweek" or "permonth" without "in".', at, t["in"])
            if w == "first" and "where" not in t and isinstance(t.get("of"), str):          # days that are left: only for what is still to come
                x = next((x for x in p["worked"] if isinstance(x, dict) and x.get("id") == t["of"]), {}); m = re.fullmatch(r"\s*(\w+)\s*-\s*today\s*", str(x.get("value") or t["of"]))
                if m: t["where"] = m.group(1) + " >= today"
            if w in ("sum", "perday", "perweek", "permonth") and re.fullmatch(r"\w+", str(t.get("of") or "")) and any(isinstance(x, dict) and re.search(r"\b%s\s*-\s*prev\(\s*%s\b" % (re.escape(t["of"]), re.escape(t["of"])), str(x.get("value"))) for x in p["worked"]):
                say('%s: "%s" is where something stands (like a weight or a meter), so adding the entries up means nothing. Take "latest", "average", "lowest" or "highest". What is left to a goal is a worked value (%s - goal) and a total "latest" of it.', at, next((f["label"] for f in p["fields"] if f["id"] == t["of"]), t["of"]), t["of"])
            if w == "first" and o == "date" and isinstance(t.get("of"), str) and t["of"] != str(p.get("sort") or "").lstrip("-"): say('%s: first is the entry at the top of the list, and the list is sorted by "%s". For the next one the list has to go by it: "sort": "%s".', at, p.get("sort") or "nothing", t["of"])
            ticks = [f for f in p["fields"] if f["kind"] == "yesno" and re.search(r"(?i)bought|paid|gekauft|bezahlt|ordered|bestellt", f["label"] + " " + f["id"])]
            if w == "sum" and not t.get("where") and not t.get("from") and ticks and fids.get(t.get("of"), {}).get("kind") == "amount" and re.search(r"(?i)\bspent\b|\bpaid\b|ausgegeben|\bbezahlt\b", t["label"]): say('%s: this adds up everything, also what has no tick at "%s" yet, so it isn\'t what was spent. Add "where": "%s", or call it what it is (all together).', at, ticks[0]["label"], ticks[0]["id"])
            if w not in ("count", "perday", "perweek") and "of" not in t: say('%s: "of" is missing: what is added up?', at)
            if w == "count" and "of" in t: say('%s: count takes no "of". To count only some, use "where".', at)
            elif "of" in t: formula(t["of"], p, {}, at, t["kind"] if w in ("highest", "lowest", "latest", "first") else "number")
            if "where" in t: formula(t["where"], p, {}, at, "yesno")
            if "where" in t and same(t["where"]): say('%s: "where": "%s" is the same for every entry, so it counts all or none. Name the field: which one says it?', at, t["where"])
            if w == "sum" and t.get("by") and not t.get("from") and not t.get("where") and fids.get(t.get("of"), {}).get("kind") in ("amount", "number") and re.search(r"(?i)\bleft\b|\bstill\b|\bhas\b|balance|remain|\bnoch\b|\u00fcbrig|\brest\b|guthaben", t["label"]): say('%s: "%s" only ever goes up, so this isn\'t what is left. A choice has to say whether it comes in or goes out, a hidden worked value turns it round (if(way = \'gets\', %s, -%s)), and the total adds that up.', at, fids[t["of"]]["label"], t["of"], t["of"])
            if t.get("in") and t["in"] not in ("today", "week", "month", "year"): say('%s: "in" is today, week, month or year.', at)
            if t.get("on") and fids.get(t["on"], {}).get("kind") != "date": say('%s: "on" has to be a date field.', at)
            if (t.get("in") or t.get("by") == "month" or w in ("permonth", "perweek", "perday")) and not dates: say("%s: this needs a date field in the list.", at)
            if t.get("by") and t["by"] != "month" and fids.get(t["by"], {}).get("kind") not in ("choice", "pick", "text"): say('%s: "by" is month or a field of the kind choice, pick or text.', at)
            if not t["label"] and not t.get("by"): say("%s: a total without a label says nothing.", where)
            elif t["label"] and [x for x in p["totals"][:p["totals"].index(t)] if isinstance(x, dict) and str(x.get("label") or "") == t["label"]]: say('%s: two totals are called "%s", nobody can tell them apart. Say what each one counts.', where, t["label"])
        labels = set()
        for a in p["actions"]:
            if not isinstance(a, dict): say("%s: every action is an object.", where); continue
            a["label"] = str(a.get("label") or ""); at = '%s, button "%s"' % (where, a["label"]); known(a, "action", at)
            if re.search(r"(?i)refill|restock|\bbought\b|top(?:ped)? up|nachgef|aufgef", a["label"]) and isinstance(a.get("set"), dict):
                for k, v in a["set"].items():
                    if fids.get(k, {}).get("kind") == "number" and re.fullmatch(r"=?\s*0+", str(v).strip()): say('%s: this empties "%s" instead of filling it. Add a field for how many come in a full one (such as "In a full box", kind number) and add that to what is left: "set": {"%s": "=%s + full"}.', at, fids[k]["label"], k, k)
            if not a["label"] or a["label"] in labels: say("%s: every button needs a label of its own.", at)
            labels.add(a["label"])
            if not isinstance(a.get("set"), dict) or not a["set"]: say('%s: "set" says which field gets which value.', at); a["set"] = {}
            for k, v in list(a["set"].items()):
                f = fids.get(k); v = a["set"][k] = ("yes" if v else "no") if isinstance(v, bool) else "" if v is None else str(v)
                if not f: say('%s: there is no field "%s" to set.', at, k)
                elif v.startswith("="): formula(v[1:], p, {}, at, f["kind"])
                elif v == "" and f.get("must"): say('%s: "%s" has to be filled in and can\'t be emptied.', at, f["label"])
                elif v and not (v == "turn" and f["kind"] == "yesno") and not fits(f, v): say('%s: "%s" can\'t become "%s".', at, f["label"], v)
            if not a.get("all") and p["fields"] and set(a["set"]) >= set(fids): a["new"] = True          # it fills in every box: that is an entry of its own, not a change
            gap = [f["label"] for f in p["fields"] if f.get("must") and f["id"] not in a["set"] and f.get("start") in (None, "")] if a.get("new") else []
            if a.get("new") and a.get("all"): say('%s: "new" and "all" don\'t go together.', at)
            elif gap: say('%s: it makes a new entry, but %s has to be filled in and isn\'t set. A button can\'t know that. Leave the button out and give the other fields a start value: then choosing it and pressing Add is all it takes.', at, ", ".join('"%s"' % x for x in gap))
        r = p.get("draw")
        if r:
            r = r[0] if isinstance(r, list) and r else r
            if not isinstance(r, dict) or not str(r.get("label") or "").strip(): say('%s: draw is {"label": "the words on the button"}.', where); del p["draw"]
            else: [r.pop(k_) for k_ in list(r) if k_ in ("no_repeat", "norepeat", "no_repeats", "never_twice", "not_twice", "unique", "avoid_last") and r[k_] or k_ in ("repeat", "repeats", "twice") and r[k_] is False]; known(r, "draw", where + ", draw"); r["label"] = str(r["label"]).strip(); p["draw"] = [r]
        elif "draw" in p: del p["draw"]
        r = p.get("remind")
        if r:
            r = r[0] if isinstance(r, list) else r
            if not isinstance(r, dict) or not r.get("when") or not r.get("say"): say('%s: remind needs "when" (a formula) and "say" (the words in front of the names).', where); del p["remind"]
            else:
                known(r, "remind", where + ", remind"); formula(r["when"], p, {}, where + ", remind", "yesno"); p["remind"] = [r]
                if same(r["when"]): say('%s: remind "%s" is the same for every entry. Name the field.', where, r["when"])
                if r.get("show") and r["show"] not in ids: say('%s: remind shows "%s", which is not there.', where, r["show"])
    return d, F + (living(old, d) if old and not F else [])

FREE = {("number", "amount"), ("amount", "number"), ("stars", "number"), ("text", "long"), ("long", "text"), ("choice", "text"), ("choice", "long"), ("number", "text"), ("amount", "text"), ("stars", "text"), ("date", "text"), ("time", "text")}
def living(old, new):
    """What was entered with the old description has to be there in the new one. -> [faults]"""
    F = []; lists = lambda d: {p["id"]: p for p in d["parts"] if p["part"] == "list"}; single = lambda d: {f["id"]: f for p in d["parts"] if p["part"] == "once" for f in p["fields"]}; was, now = lists(old), lists(new)
    def fields(a, b, where, rows):
        for i, f in a.items():
            g = b.get(i)
            if not g: F.append('%s: the field "%s" (id %s) was there before and people have filled it in. Keep it with the same id; the label may change.' % (where, f["label"], i)); continue
            if f["kind"] != g["kind"] and (f["kind"], g["kind"]) not in FREE: F.append('%s: "%s" was %s and can\'t become %s, the old entries would be lost. Keep the kind and add a new field.' % (where, f["label"], f["kind"], g["kind"])); continue
            gone = [c for c in f.get("choices", []) if c not in g.get("choices", [])] if g["kind"] == "choice" else []
            if gone: F.append('%s: "%s" could be %s before. Keep these choices and add the new ones.' % (where, f["label"], ", ".join(gone)))
            if g["kind"] == "pick" and f["from"] != g["from"]: F.append('%s: "%s" has to go on picking from "%s".' % (where, f["label"], f["from"]))
            for w, worse in (("least", lambda x, y: y > x), ("most", lambda x, y: y < x)):
                if w in g and (w not in f or worse(number(f[w]), number(g[w]))): F.append('%s: "%s" allowed other numbers before. Leave "%s" as it was, else old entries can\'t be changed any more.' % (where, f["label"], w))
            if g.get("whole") and not f.get("whole"): F.append('%s: "%s" could have decimals before. Leave "whole" out.' % (where, f["label"]))
            if rows and g.get("must") and not f.get("must"): F.append('%s: "%s" could be empty before. Leave "must" out.' % (where, f["label"]))
        for i, g in b.items():
            if rows and i not in a and g.get("must"): F.append('%s: the new field "%s" is empty in all old entries. Leave "must" out, else none of them can be changed any more.' % (where, g["label"]))
    for i, p in was.items():
        if i not in now: F.append('The list "%s" (id %s) was there before and has entries. Keep it with the same id.' % (p["title"], i)); continue
        fields({f["id"]: f for f in p["fields"]}, {f["id"]: f for f in now[i]["fields"]}, '"%s"' % p["title"], True)
    fields(single(old), single(new), '"once"', False)
    for k in ("reckoner", "timer", "rename"):
        if any(p["part"] == k for p in old["parts"]) and not any(p["part"] == k for p in new["parts"]): F.append('The part "%s" was there before. Keep it.' % k)
    return F
