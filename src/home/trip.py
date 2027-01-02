# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""the round trip. Before a program made from plain words is called ready, it is used once the way a person would: every field gets a value that can be recognised,
it is saved, changed, sorted, removed, closed and opened again, and what comes back is compared with what was typed.
plan(p, words) reads the source and says what to do, appkit\\Tester.cs only does it and writes down what it saw, judge compares. Nothing here guesses at the code or changes it:
a fault is one plain sentence with the field, what was typed and what came back."""
import datetime, json, re

NAMES = ["Zebra L\u00f6we", "Anton Quist", "Mitte Varga", "Kilo Ostrow", "Otto Prinz", "Ulme Radke"]
MORE = ["", " blau", " rund", " fern", " leise", " warm"]
ODD = "45 min"
_SEARCH = r"(?i)search|find|filter|such|buscar|cherch|\bsort"
_PEOPLE = r"(?i)\b(kids?|child(?:ren)?|persons?|people|who|names?|members?|friends?|players?|owners?|kind(?:er)?|wer|freund\w*|ni\u00f1os?|enfants?)\b"
_MONEY = r"(?i)price|cost|money|euro|dollar|preis|geld|kosten|precio|prix|prezzo|\u20ac|\$"
_METER = r"(?i)meter|reading|z\u00e4hler|mileage|odometer|kwh"
_TAKE = r"(?i)\b(take|taken|taking|withdraw\w*|spend|spent|pay ?out|abheb\w*|ausgeb\w*|sacar|retir\w*)\b"
_FEW = ((r"month|monat|\bmes\b|mois", (3, 7, 11, 5, 8, 2)), (r"year|jahr|a\u00f1o|ann\u00e9e", (1994, 1987, 2001, 1979, 2010, 1999)), (r"rating|stars?\b|stern|bewert", (4, 2, 5, 3, 1, 4)))


# ---------------------------------------------------------------- reading the source
def _apart(s):
    return re.sub(r"(?<=[a-z\d])(?=[A-Z])", " ", s)


def _body(code, name, deep=1):
    """What a method does, with the own methods it calls."""
    m = re.search(r"\b(?:void|bool|int|decimal|double|string|Task(?:<[^>]*>)?|DateTime)\s+%s\s*\([^)]*\)\s*\{" % re.escape(name), code)
    if not m:
        return ""
    at, n = m.end(), 1
    while at < len(code) and n:
        n += {"{": 1, "}": -1}.get(code[at], 0); at += 1
    own = code[m.end():at]
    if deep:
        for other in dict.fromkeys(re.findall(r"(?<![\w.])(\w+)\s*\(", own)):
            if other != name and other not in ("if", "while", "for", "foreach", "switch", "catch", "using", "return", "lock"):
                own += "\n" + _body(code, other, deep - 1)
    return own


def _tags(xaml):
    out = []
    for tag, rest in re.findall(r"<(TextBox|ComboBox|DatePicker|CheckBox|Button|ToggleButton|ListView|ListBox|DataGrid)\b((?:\"[^\"]*\"|'[^']*'|[^<>\"'])*)>", xaml or ""):
        get = lambda k: (re.search(r'(?<![\w.:])%s\s*=\s*"([^"]*)"' % re.escape(k), rest) or [None, ""])[1]
        out.append({"tag": tag, "id": get("x:Name") or get("Name"), "word": get("Content") or get("k:On.Hint") or get("ToolTip"), "click": get("Click"), "primary": "Primary" in get("Style"), "rest": rest})
    return out


def _parsed(code, i):
    """What the program reads the box as: whole, number, date, time or "" for words. The code says it, not the name of the box."""
    ways = [r"([\w.]+)\s*\(\s*(?:this\.)?%s\.Text" % re.escape(i)]
    ways += [r"([\w.]+)\s*\(\s*%s\b" % re.escape(v) for v in re.findall(r"(?<!\w)(\w+)\s*=\s*(?:this\.)?%s\.Text\b" % re.escape(i), code)]
    found = set()
    for w in ways:
        for f in re.findall(w, code):
            k = f.lower()
            if "parse" not in k and not k.startswith("convert.to"):
                continue
            found.add("date" if "date" in k else "time" if "timespan" in k else "whole" if re.match(r"(int|long|short|byte|int32|int64|uint)\b", k) or "toint" in k else "number")
    return next((k for k in ("date", "time", "whole", "number") if k in found), "")


def fields_of(p, act):
    """The boxes that belong to the button that enters something."""
    out, code = [], p.get("code") or ""
    for t in _tags(p.get("xaml")):
        i = t["id"]
        if t["tag"] not in ("TextBox", "ComboBox", "DatePicker") or not i or not re.search(r"(?<!\w)%s\b" % re.escape(i), act) or re.search(_SEARCH, i + " " + t["word"]) or re.search(r'IsReadOnly\s*=\s*"True"', t["rest"]):
            continue
        kind = {"ComboBox": "combo", "DatePicker": "date"}.get(t["tag"]) or _parsed(code, i) or "text"
        if kind == "date" and t["tag"] == "TextBox":
            kind = "day"
        about = _apart(i) + " " + t["word"]; form = re.search(r"(?i)\b(mm|dd)\s*([/.-])\s*(mm|dd)\b(?![/.-]\s*yy)", about)
        if kind == "text" and form:          # "MM/DD": a day without a year
            kind = "monthday"
        elif kind == "text" and re.search(r"(?i)yyyy", about):
            kind = "day"
        out.append({"id": i, "kind": kind, "label": (_apart(i) + " " + t["word"]).strip(), "free": 'IsEditable="True"' in t["rest"], **({"form": (form.group(1).lower(), form.group(2))} if kind == "monthday" else {})})
    return out


def _label(f, xaml):
    """The words right before a box belong to it, too: "Tip %"."""
    m = re.search(r'Text="([^"{]{1,40})"[^<>]*/?>\s*(?:</TextBlock>\s*)?<(?:TextBox|ComboBox|DatePicker)\b[^<>]*Name="%s"' % re.escape(f["id"]), xaml or "")
    return f["label"] + (" " + m.group(1) if m else "")


def parts(p):
    """Which button enters, changes, removes, takes out; which boxes there are. Read from the source."""
    code, xaml = p.get("code") or "", p.get("xaml") or ""; tags = _tags(xaml); buttons = [t for t in tags if t["tag"] in ("Button", "ToggleButton") and t["click"] and (t["id"] or t["word"])]
    boxes = [t["id"] for t in tags if t["tag"] in ("TextBox", "ComboBox", "DatePicker") and t["id"]]
    says = lambda b: _apart(b["id"]) + " " + b["word"]; does = {b["click"]: _body(code, b["click"], 2) for b in buttons}
    reads = lambda b: [i for i in boxes if re.search(r"(?<!\w)%s\.(?:Text|SelectedItem|SelectedIndex|SelectedValue|SelectedDate)\b(?!\s*=[^=])" % re.escape(i), does[b["click"]])]
    fills = lambda b: [i for i in boxes if re.search(r"(?<!\w)%s\.(?:Text|SelectedItem|SelectedIndex|SelectedValue|SelectedDate)\s*=[^=]" % re.escape(i), _body(code, b["click"], 0))]
    away = lambda b: re.search(r"(?i)\b(remove|delete|l\u00f6schen|entfernen|eliminar|borrar|supprimer|elimina)\b", says(b)) and not re.search(r"(?i)\ball\b|alle", says(b))
    edit = lambda b: re.search(r"(?i)\b(change|edit|\u00e4ndern|bearbeiten|cambiar|editar|modif\w*)\b", says(b)) and "Selected" in does[b["click"]] and fills(b)
    stars = [b for b in buttons if re.fullmatch(r"\W*[\u2605\u2606]+\W*", b["word"]) or re.fullmatch(r"(?i)star\d(button)?", b["id"])]
    enter = [b for b in buttons if reads(b) and not away(b) and not edit(b) and b not in stars and not re.search(_SEARCH + r"|clear|reset|leeren|preview|folder", says(b)) and not re.search(_TAKE, says(b))]
    steps = p.get("steps") or []; typed = [n for n, s in enumerate(steps) if s[0] == "type"]
    first = next((s[1] for s in steps[typed[0] if typed else 0:] if s[0] in ("press", "click")), "")
    main = next((b for b in enter if first and first in (b["id"], b["word"])), None) or next((b for b in enter if b["primary"]), None) or (enter[0] if enter else None)
    own = {b["click"]: [i for i in boxes if re.search(r"(?<!\w)%s\.(?:Text|Selected\w+)\b(?!\s*=[^=])" % re.escape(i), _body(code, b["click"], 0))] for b in enter}; much = lambda b: (any(_parsed(code, i) in ("whole", "number") for i in own[b["click"]]), len(own[b["click"]]))
    add = max(enter, key=much) if main and not much(main)[0] and any(much(b)[0] for b in enter) else main          # "Add kid" comes first, the money is what it is about
    asks = [b for b in buttons if "Ask.Text(" in does[b["click"]] and ".Add(" in does[b["click"]] and not reads(b)]
    key = lambda b: (b["id"] or b["word"]) if b else ""
    fs = fields_of(p, does[add["click"]]) if add else []
    for f in fs:
        f["label"] = _label(f, xaml)
    before = [(key(b), [f for f in fields_of(p, _body(code, b["click"], 0)) if f["kind"] == "text"]) for b in enter if b is not add and own[b["click"]] and enter.index(b) < enter.index(add) and not any(_parsed(code, i) for i in own[b["click"]])] if add else []
    take = next((b for b in buttons if re.search(_TAKE, says(b)) and reads(b)), None)
    return {"add": key(add), "fields": fs, "change": key(next((b for b in buttons if edit(b)), None)), "remove": key(next((b for b in buttons if away(b)), None)), "star": key(stars[3] if len(stars) > 3 else stars[-1] if stars else None),
            "before": [(k, f) for k, f in before if f], "asks": [key(b) for b in asks], "yearly": bool(re.search(r"new DateTime\([^;]*\.\s*Year", code)), "less": bool(re.search(_TAKE, re.sub(r"<[^>]*x:Class[^>]*>", "", xaml))), "take": key(take), "takes": fields_of(p, does[take["click"]]) if take else [], "list": any(t["tag"] in ("ListView", "ListBox", "DataGrid") for t in tags), "keeps": "Store.Save" in code,
            "ticks": [t["id"] for t in tags if t["tag"] == "CheckBox" and t["id"] and add and re.search(r"(?<!\w)%s\.IsChecked" % re.escape(t["id"]), does[add["click"]])],
            "folder": key(next((b for b in buttons if "Ask.Folder" in does[b["click"]]), None)), "rename": key(next((b for b in buttons if re.search(r"File\.(Move|Copy)\s*\(", does[b["click"]]) and not re.search(r"(?i)undo|back|zur\u00fcck", says(b))), None)),
            "preview": key(next((b for b in buttons if re.search(r"(?i)preview|vorschau|show|load|vista|aper", says(b)) and "Ask.Folder" not in does[b["click"]]), None)), "boxes": [t for t in tags if t["tag"] == "TextBox" and t["id"]]}


# ---------------------------------------------------------------- what is typed
def _today():
    return datetime.date.today()


def values(fs, n, today, whole=False, given=None, meter=False):
    """Entry number n: every box its own value, never the same twice, so that it can be recognised wherever it turns up."""
    out, words, nums = [], 0, 0; ago = (10, 20, 3, 5, 6, 7)[n]
    for f in fs:
        k, i = f["kind"], f["id"]
        if given and k in ("whole", "number", "day", "time", "monthday") and i in given:
            v = given[i]
        elif k == "combo":
            v = "#%d" % ((1, 2, 0, 1, 2, 0)[n]) + ("|" + NAMES[n] + MORE[words % len(MORE)] if f["free"] else "")
        elif k in ("date", "day"):
            v = (today - datetime.timedelta(days=ago)).isoformat()
        elif k == "monthday":
            a, b = (3, 7, 11, 5, 8, 2)[n], (17, 23, 21, 19, 14, 25)[n]; v = f["form"][1].join(str(x) for x in ((a, b) if f["form"][0] == "mm" else (b, a)))
        elif k == "time":
            v = ("07:45", "18:20", "12:05", "09:10", "20:35", "06:55")[n]
        elif k in ("whole", "number"):
            few = next((l for w, l in _FEW if re.search("(?i)" + w, f["label"])), None)
            if few:
                v = str(few[n])
            elif meter and re.search(_METER, f["label"]) and not re.search(_MONEY, f["label"]):          # a meter only ever goes up: by date
                v = str((1130, 1010, 1250, 1200, 1190, 1180)[n])
            elif k == "number" and not whole or re.search(_MONEY, f["label"]) and not whole:
                v = ("%d.25", "%d,75", "%d.35", "%d.45", "%d.15", "%d.65")[n] % ((5, 10, 7, 8, 9, 6)[n] + 3 * nums)          # one with a comma
            else:
                v = str((17, 23, 12, 19, 14, 21)[n] + nums * 2 if (17, 23, 12, 19, 14, 21)[n] + nums * 2 < 29 else 5 + nums)
            nums += 1
        else:
            v = NAMES[n] + MORE[words % len(MORE)]; words += 1
        out.append([i, v])
    return out


def mark(fs, tries):
    """The words an entry is found by in a list: its name, or its number as a PC may write it."""
    v = [dict(t).get(fs[0]["id"], "") for t in tries] if fs else []
    if fs and fs[0]["kind"] == "text":
        return v[:1]
    return list(dict.fromkeys(y for x in v[:2] for n in [num(x)] if n is not None for y in ([x] if n == int(n) else ["%.2f" % n, ("%.2f" % n).replace(".", ","), "%g" % n, ("%g" % n).replace(".", ",")])))


def plan(p, words="", today=None):
    """What the try-out does, step by step. "tries" = the same boxes filled in other ways: the next one only when the one before wasn't taken. None = there is nothing to enter."""
    today = today or _today(); q = parts(p); fs = q["fields"]; given = {s[1]: s[2] for s in p.get("steps") or [] if s[0] == "type" and len(s) > 2}; steps = []
    do = lambda name, what, **k: steps.append({"as": name, "do": what, **k})
    if q["rename"]:
        text = [t for t in q["boxes"] if not re.search(r'IsReadOnly\s*=\s*"True"', t["rest"]) and _parsed(p.get("code") or "", t["id"]) == ""]; num = [t for t in q["boxes"] if _parsed(p.get("code") or "", t["id"]) in ("whole", "number")]
        fill = [[t["id"], "holiday" if re.search(_SEARCH + r"|old|alt\b", _apart(t["id"]) + " " + t["word"]) else "Beach"] for t in text if not re.search(r"(?i)folder|ordner|path|\bext|type|format|jpg", _apart(t["id"]) + " " + t["word"])]
        do("start", "look")
        for n, first in ((1, "50"), (2, "51"), (3, "60")):
            if q["folder"]:
                do("folder%d" % n, "press", key=q["folder"])
            do("typed%d" % n, "fill", fill=fill + [[t["id"], first] for t in num[:1]])
            if q["preview"]:
                do("preview%d" % n, "press", key=q["preview"])
            if n == 3:
                do("put", "put")          # somebody else puts a file there, called like one the window has just promised
            do("renamed%d" % n, "press", key=q["rename"])
        do("reopen", "reopen")
        return {"kind": "files", "parts": q, "start": num[0]["id"] if num else "", "steps": steps}
    if not q["add"] or not fs:
        return None
    if not (q["list"] and q["keeps"]) and re.search(r"DispatcherTimer|Stopwatch|\bRandom\b", p.get("code") or ""):          # a clock: the try-out has its own look at that
        return None
    meter = bool(re.search(_METER, " ".join(f["label"] for f in fs) + " " + (p.get("name") or ""))) and any(f["kind"] in ("date", "day") for f in fs)
    fill = lambda n: [v for i, v in enumerate((values(fs, n, today, meter=meter), values(fs, n, today, whole=True, meter=meter), values(fs, n, today, given=given, meter=meter))) if i == 0 or v != values(fs, n, today, meter=meter)]
    nums = [f for f in fs if f["kind"] in ("whole", "number")]
    if q["list"] and q["keeps"]:
        do("start", "look", choices=[f["id"] for f in fs if f["kind"] == "combo"])
        for k in q["asks"][:1]:
            do("asked", "press", key=k)
        for k, l in q["before"][:2]:
            for a in ("Kim", "Lou"):
                do("fill:%s:%s" % (k, a), "fill", fill=[[f["id"], a] for f in l]); do("before:%s:%s" % (k, a), "press", key=k)
        for n in range(3):
            do("add%d" % (n + 1), "add", key=q["add"], tries=fill(n), n=n)
        first = [f for f in fs if f["kind"] == "text"]; other = first[-1] if first else next((f for f in fs if f["kind"] == "combo"), None); who = lambda n: mark(first or nums, fill(n))
        if q["star"] and first:
            do("beside", "row", text=who(0)); do("filled", "fill", fill=fill(3)[0]); do("star", "press", key=q["star"]); do("starred", "add", key=q["add"], tries=[[]], n=3)
        do("reopen", "reopen")
        if first or nums:
            do("sorted", "sort")
            if q["change"] and other:
                do("chosen", "row", text=who(1)); do("boxes", "press", key=q["change"])
                do("typed", "fill", fill=[[other["id"], NAMES[1] + MORE[(len(first) - 1) % len(MORE)] + " neu" if first else "#1"]]); do("changed", "press", key=q["add"])
            if q["remove"]:
                do("row", "row", text=who(2)); do("removed", "press", key=q["remove"])
        for f in nums[:3]:
            v = fill(4)[0]; do("odd:" + f["id"], "add", key=q["add"], tries=[[[i, ODD if i == f["id"] else x] for i, x in v], [[i, ODD if i == f["id"] else x] for i, x in fill(4)[min(1, len(fill(4)) - 1)]]], n=4)
        if q["take"]:
            v = [[i, x if k == "text" or k == "combo" else "3" if k in ("whole", "number") else x] for (i, x), k in zip(values(q["takes"], 0, today), [f["kind"] for f in q["takes"]])]; do("before-take", "fill", fill=v); do("took", "press", key=q["take"])
        elif q["less"] and nums and not q["take"]:
            do("before-take", "fill", fill=[[i, "-3" if i in [f["id"] for f in nums[:1]] else x] for i, x in fill(0)[0]]); do("took", "press", key=q["add"])
        do("end", "reopen")
        leap = next((f for f in fs if f["kind"] in ("date", "day", "monthday")), None)
        if leap and q["yearly"]:          # 29 February exists only every four years
            v = "2024-02-29" if leap["kind"] != "monthday" else leap["form"][1].join(("2", "29") if leap["form"][0] == "mm" else ("29", "2"))
            do("leap", "add", key=q["add"], tries=[[[i, v if i == leap["id"] else x] for i, x in fill(5)[0]]], n=5); do("leap-open", "reopen")
        return {"kind": "list", "parts": q, "steps": steps}
    if not nums:
        return None
    is_ = lambda f: "percent" if re.search(r"(?i)%|percent|prozent|porcent|pour ?cent|\btip\b|trinkgeld", f["label"]) else "heads" if re.search(r"(?i)people|person|guest|friends|heads|leute|g\u00e4ste|many|personas|personnes", f["label"]) else "sum"
    what = {f["id"]: is_(f) for f in nums}; share = sorted(what.values()) == ["heads", "percent", "sum"]
    base = values(fs, 0, today); base = [[i, {"percent": "15", "heads": "4", "sum": "86.40"}[what[i]] if share else v] for i, v in base] if share else base
    turn = lambda i, v: [[a, v if a == i else b] for a, b in base]; more = {}
    do("start", "look"); do("typed", "fill", fill=base); do("calc", "press", key=q["add"])
    for f in nums[:5]:
        now = dict(base)[f["id"]]; new = {"percent": "20", "heads": "5", "sum": "97.30"}[what[f["id"]]] if share else values(fs, 1, today)[[g["id"] for g in fs].index(f["id"])][1]
        do("fill:" + f["id"], "fill", fill=turn(f["id"], new)); do("vary:" + f["id"], "press", key=q["add"]); more[f["id"]] = [now, new]
    dot = next((f["id"] for f in nums if "." in dict(base)[f["id"]]), "")
    if dot:
        do("fill,", "fill", fill=turn(dot, dict(base)[dot].replace(".", ","))); do("comma", "press", key=q["add"])
    for t in q["ticks"][:2]:
        do("fill:" + t, "fill", fill=base); do("tick:" + t, "press", key=t); do("ticked:" + t, "press", key=q["add"])
    return {"kind": "sum", "parts": q, "base": dict(base), "vary": more, "dot": dot, "what": what if share else {}, "steps": steps}


# ---------------------------------------------------------------- comparing
def num(s):
    """The number in a text, read the way people write it; None = there is none, or something else is in it, too."""
    s = re.sub(r"[\s\u00a0\u202f$\u20ac\u00a3%]", "", str(s)); m = re.fullmatch(r"([-\u2212]?)(\d[\d.,]*)", s)
    if not m:
        return None
    t = m.group(2).rstrip(".,"); last = max(t.rfind("."), t.rfind(","))
    if last >= 0 and (t.count(t[last]) > 1 or len(t) - last == 4 and t[0] != "0"):          # 1.234 and 1,234 are thousands
        t = re.sub(r"[.,]", "", t)
    elif last >= 0:
        t = re.sub(r"[.,]", "", t[:last]) + "." + t[last + 1:]
    return (-1 if m.group(1) else 1) * float(t)


def seen_numbers(texts):
    return [(m.group(0), num(m.group(0))) for t in texts for m in re.finditer(r"(?<![\w.,:/-])[-\u2212]?\d[\d.,]*(?<![.,])(?![\w:/]|[.,]\d)", t) if num(m.group(0)) is not None]


def _flat(e, at=""):
    if isinstance(e, dict):
        for k, v in e.items():
            yield from _flat(v, (at + "." if at else "") + k)
    elif isinstance(e, list):
        for v in e:
            yield from _flat(v, at)
    else:
        yield at, e


def saved(shot):
    """-> (the entries of every list that was saved, also of lists within an entry; everything else that was saved)"""
    rows, rest = [], []

    def go(v, f):
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            for e in v:
                inside = {k: x for k, x in e.items() if isinstance(x, list) and all(isinstance(y, dict) for y in x)}
                rows.append({k: x for k, x in e.items() if k not in inside}); [go(x, f) for x in inside.values()]
        elif isinstance(v, dict) and any(isinstance(x, list) and x and isinstance(x[0], dict) for x in v.values()):
            for k, x in v.items():
                go(x, k)
        elif v != []:
            rest.append({f: v})
    for f, s in (shot.get("saved") or {}).items():
        try:
            go(json.loads(s.lstrip("\ufeff")), f)
        except ValueError:
            continue
    return rows, rest


def _minus(a, b):
    left = [json.dumps(x, sort_keys=True) for x in b]; out = []
    for x in a:
        k = json.dumps(x, sort_keys=True)
        if k in left:
            left.remove(k)
        else:
            out.append(x)
    return out


def _day(v):
    m = re.fullmatch(r"/Date\((-?\d+)\)/", v) if isinstance(v, str) else None
    if m:          # saved as UTC, meant in local time
        return (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=int(m.group(1))))
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", v) if isinstance(v, str) else None
    return datetime.datetime(*map(int, m.groups())) if m else None


def _is(f, v, x, picked=""):
    """Is x, as it was saved, what was typed?"""
    if isinstance(x, bool) or x is None:
        return False
    if f["kind"] == "monthday":
        return isinstance(x, str) and sorted(int(n) for n in re.findall(r"\d+", x) if len(n) < 3) == sorted(int(n) for n in re.findall(r"\d+", v)) or _day(x) is not None and sorted((_day(x).month, _day(x).day)) == sorted(int(n) for n in re.findall(r"\d+", v))
    if f["kind"] == "combo":
        return isinstance(x, str) and picked != "" and x.strip().lower() == picked.strip().lower() or isinstance(x, (int, float)) and f.get("at") is not None and x in (f["at"], f["at"] + 1) or num(picked) is not None and num(x) == num(picked)
    if f["kind"] in ("date", "day"):
        d, t = _day(x), datetime.datetime.fromisoformat(v) if re.fullmatch(r"\d{4}-\d\d-\d\d", v) else None
        return bool(t) and (d is not None and abs((d - t).total_seconds()) < 86400 or isinstance(x, str) and all(re.search(r"(?<!\d)0?%d(?!\d)" % n, x) for n in (t.day, t.year)))
    if f["kind"] in ("whole", "number"):
        n = num(v); m = x if isinstance(x, (int, float)) else num(x); return n is not None and m is not None and abs(n - m) < 1e-6
    return isinstance(x, str) and (v.strip().lower() in x.lower() if v.strip() else True)


_CUT = r"(?i)(text)?(box|combo|picker|input|field|entry|tb)$"


def _came(f, entry, taken):
    """What stands there instead: the property named like the box. -> its value as words, or None"""
    n = re.sub(_CUT, "", f["id"]).lower()
    for k, x in _flat(entry):
        b = k.split(".")[-1].lower()
        if k not in taken and n and b and (n == b or len(n) > 3 and n in b or len(b) > 3 and b in n) and isinstance(x, (int, float, str)) and not isinstance(x, bool):
            d = _day(x); return d.date().isoformat() if d else str(x)
    return None


def _entry(rows, text):
    """The entry with this name in it; a list = with one of these names or numbers."""
    words = [text] if isinstance(text, str) else text; nums = [num(t) for t in words if num(t) is not None]
    return next((e for e in rows if any(isinstance(x, str) and any(num(t) is None and t.lower() in x.lower() for t in words) or isinstance(x, (int, float)) and not isinstance(x, bool) and any(abs(abs(x) - n) < 1e-6 for n in nums) for _, x in _flat(e))), None)


def _said(shot, before=None):
    had = set((before or {}).get("texts") or []); return " | ".join(x for x in shot.get("texts") or [] if x not in had and x.strip())[:160]


def judge(plan_, shots, words="", old=False):
    """shots = what the try-out wrote down after each step: {as: {"ok", "took" (which of the tries), "picked" {box: entry chosen}, "boxes", "rows", "texts", "saved", "files", "choices"}}.
    -> {"faults": [one plain sentence each], "done": what was proven, "open": what could not be tried}"""
    faults, done, open_ = [], [], []; q = plan_["parts"]; steps = {s["as"]: s for s in plan_["steps"]}
    bad = lambda s: faults.append("TRIP: " + s) if "TRIP: " + s not in faults else None
    (_files if plan_["kind"] == "files" else _sums if plan_["kind"] == "sum" else _list)(plan_, steps, shots, q, words, bad, done, open_, old)
    return {"faults": faults[:8], "done": list(dict.fromkeys(done)), "open": list(dict.fromkeys(open_))}


def _list(plan_, steps, shots, q, words, bad, done, open_, old):
    fs = q["fields"]; start = shots.get("start") or {}; low = words.lower(); by = {f["id"]: f for f in fs}; asked = lambda t: any(w in low for w in re.findall(r"\w{3,}", t.lower())) or re.fullmatch(r"\D*\d+", t.strip())
    # nobody typed anything yet: is there something all the same?
    if not old and not re.search(r"(?i)\b(examples?|samples?|defaults?|presets?|common|typical|usual|beispiel\w*|vorgaben?)\b", words):
        mine = [" ".join(r) if isinstance(r, list) else str(r) for r in start.get("rows") or []] or [" ".join(str(x) for _, x in _flat(e) if isinstance(x, str) and not _day(x)) for e in saved(start)[0]]
        made = [r for r in mine if r.strip() and not asked(r) and not re.fullmatch(r"\W*", r)]
        if made:
            bad('when it is opened for the first time, "%s" is already in the list, and nobody typed that. Begin with an empty list.' % made[0][:60])
        for i, l in (start.get("choices") or {}).items():
            f = by.get(i)
            if f and not f["free"] and l and re.search(_PEOPLE, f["label"]) and all(x.strip() and not asked(x) and not re.fullmatch(r"[\d\W]+", x) for x in l):
                bad('%s offers "%s", and nobody typed %s. The person has to be able to enter these names.' % (i, '" and "'.join(l[:3]), "that name" if len(l) == 1 else "those names"))
    # entering: what was typed is what is kept
    away, faults = set(), []; tell = bad; bad = lambda s: (faults.append(s), tell(s))          # away = boxes nothing is kept of: said once
    typed, entries = {}, {}; was = next((shots[k] for k in reversed(list(shots)) if k == "asked" or k.startswith("before:")), start); who = lambda n: (steps.get("chosen", {}).get("text") if n == 1 else steps.get("row", {}).get("text")) or [NAMES[n]]
    for n in range(3):
        name = "add%d" % (n + 1); s = shots.get(name)
        if not s:
            open_.append("entering something"); break
        if s.get("took") is None:
            if n == 0:
                bad('every box was filled in (%s) and %s pressed, but nothing was kept. The window said: "%s".' % (", ".join('%s "%s"' % (i, v) for i, v in steps[name]["tries"][-1]), q["add"], _said(s, was))); return
            open_.append("a second entry"); was = s; continue
        fill = dict(steps[name]["tries"][s["took"]]); had, now = saved(was), saved(s); new = _minus(now[0], had[0]); gone = _minus(had[0], now[0]); values_ = [x for e in new + (now[1] if now[1] != had[1] else []) for x in _flat(e)]; texts = [f for f in fs if f["kind"] == "text"]
        mine = _entry(new, fill[texts[0]["id"]]) if texts else _entry(new, mark([f for f in fs if f["kind"] in ("whole", "number")], [list(fill.items())])) or (new[-1] if new else None)
        if mine is not None and len(new) == 1:
            values_ = list(_flat(mine)) + [x for e in now[1] for x in _flat(e)]
        if s["took"] and n == 0:
            for (i, a), (_, b) in zip(steps[name]["tries"][0], steps[name]["tries"][s["took"]]):
                if a != b and by[i]["kind"] in ("whole", "number") and re.search(_MONEY, by[i]["label"]):
                    bad('%s does not take "%s": with it nothing was entered, with "%s" it was. Money has cents.' % (i, a, b))
        taken = set(); lost = []
        for f in fs:
            v = fill.get(f["id"]); picked = (s.get("picked") or {}).get(f["id"], "")
            if v is None or f["kind"] == "combo" and not picked or (re.search(_SEARCH + r"|show|view|unit", f["label"]) and f["kind"] == "combo"):
                continue
            f = dict(f, at=int(re.match(r"#(\d+)", v).group(1)) if v.startswith("#") else None); same = [(k, x) for k, x in values_ if k not in taken and _is(f, v, x, picked)]; hit = next((k for k, x in same if isinstance(x, str) and x.strip().lower() == v.strip().lower()), same[0][0] if same else None)          # exactly this before a longer one with it inside
            if hit is None and f["kind"] in ("whole", "number"):          # added to a sum that is kept, or used up in a product
                a = {k: x for e in gone for k, x in _flat(e) if isinstance(x, (int, float)) and not isinstance(x, bool)}; nums = [(k, x) for k, x in values_ if isinstance(x, (int, float)) and not isinstance(x, bool)]; w = num(v)
                hit = next((k for k, x in nums if k in a and abs(abs(x - a[k]) - abs(w)) < 1e-6 or x and any(abs(x - w * y) < 0.006 for j, y in nums if j != k and y and abs(y) != 1)), None)
            if hit is None and f["kind"] in ("whole", "time") and any(isinstance(x, (int, float)) and num(v) is not None and x and abs(x / 60 - num(v)) < 1e-6 for _, x in values_):
                hit = f["id"]
            if hit is None:
                lost.append((f, picked or v))
            else:
                taken.add(hit)
        for f, v in [x for x in lost if x[0]["id"] not in away]:
            away.add(f["id"])
            back = _came(f, mine or (new[0] if new else {}), taken)
            if back is not None and back.strip():
                bad('"%s" was typed into %s, and %s was saved. What is typed must be kept exactly, or refused with a sentence that says why.' % (v, f["id"], '"%s"' % back))
            else:
                bad('"%s" was typed into %s, and it is saved nowhere: after closing the program it is gone.' % (v, f["id"]))
        if texts and gone and not any(isinstance(x, (int, float)) for e in gone for _, x in _flat(e)):
            bad('entering "%s" changed the entry before: %s.' % (fill[texts[0]["id"]], _short(gone[0])))
        for f in fs:          # shown shorter than it is
            v = fill.get(f["id"], ""); w = num(v) if f["kind"] == "number" else None
            if n == 0 and w is not None and round(w * 100) % 10:
                had_ = {t for t, _ in seen_numbers(was.get("texts") or [])}; t = next((t for t, x in seen_numbers(s.get("texts") or []) if t not in had_ and re.search(r"[.,]\d$", t) and abs(x - w) <= 0.0501 and x != w), None)
                if t:
                    bad('"%s" was typed into %s, and the window shows %s. Numbers with cents are shown with both digits: ToString("0.00") or Say.Money(...).' % (v, f["id"], t))
            b = (s.get("boxes") or {}).get(f["id"]); b0 = (start.get("boxes") or {}).get(f["id"], "")
            if n == 0 and f["kind"] in ("number", "whole", "text") and b and b.strip() not in (b0.strip(), v.strip()) and num(b) != num(v) and not (num(b) is not None and num(v) is not None and num(b) == num(v) + 1):
                bad('after pressing %s, "%s" stands in %s, and nobody typed that. Leave it empty or as it was.' % (q["add"], b[:40], f["id"]))
        typed[n], entries[n] = fill, mine; was = s
    if len(entries) == 3 and not faults:
        done.append("what is typed is what is kept")
    rows = [e for e in entries.values() if e]
    if len(rows) > 1:          # a sum that never comes about
        for k in {k for e in rows for k, _ in _flat(e)}:
            if re.search(r"(?i)cost|total|price|amount|kosten|summe|betrag|preis", k) and all(dict(_flat(e)).get(k) == 0 for e in rows):
                bad('%s is 0 in every entry, whatever numbers are typed in.' % k)
    last = max(typed, default=None)
    # stars picked while a new one is being filled in belong to the new one
    if shots.get("starred") and shots.get("filled"):
        a, b = saved(shots["filled"])[0], saved(shots["starred"])[0]; old_ = _entry(a, NAMES[0]); now = _entry(b, NAMES[0]); new = _entry(b, NAMES[3])
        if old_ and now and old_ != now:
            bad('a new entry "%s" was being filled in and %s pressed: that changed the entry "%s" that was already there (%s). It belongs to the new one.' % (NAMES[3], q["star"], NAMES[0], _diff(old_, now)))
        elif new and not any(isinstance(x, (int, float)) and not isinstance(x, bool) and x in (4, 5) for _, x in _flat(new)):
            bad('%s was pressed while the new entry "%s" was being filled in, and it was saved without the stars.' % (q["star"], NAMES[3]))
        else:
            done.append("stars go to the right entry")
        was = shots["starred"]
    if last is None:
        return
    # closing and opening
    r = shots.get("reopen")
    if r and r.get("ok") is not False:
        a, b = saved(was)[0], saved(r)[0]
        if _minus(a, b):
            x = _minus(a, b)[0]; e = next((e for e in b if e not in a), None); bad("after closing and opening it again, an entry is %s: %s." % ("another one" if e else "gone", _diff(x, e) if e else _short(x)))
        elif q["list"] and not r.get("rows") and was.get("rows"):
            bad("after closing and opening it again the list is empty, though the entries are saved.")
        else:
            done.append("everything is there again after closing")
    # changing one box changes that box, in that entry
    c, d = shots.get("boxes"), shots.get("changed"); texts = [f for f in fs if f["kind"] == "text"] or [f for f in fs if f["kind"] in ("whole", "number")]
    if c and d and entries.get(1) and texts:
        if (shots.get("chosen") or {}).get("ok") is False:
            open_.append("changing an entry")
        else:
            a, b = saved(c)[0], saved(d)[0]; ent = _entry(a, who(1)); box = (c.get("boxes") or {}); one = texts[0]; other = list(steps["typed"]["fill"][0]); picked = ((shots.get("typed") or {}).get("picked") or {}).get(other[0]); by_num = one["kind"] != "text"; other[1] = picked or other[1]
            new = _entry([e for e in b if e not in a or not by_num], who(1) if by_num else other[1])
            if by_num and new and picked and not any(isinstance(x, str) and picked.lower() in x.lower() for _, x in _flat(new)):
                bad('"%s" was chosen, %s pressed, %s set to "%s" and %s pressed: the entry was saved with the old one (%s).' % (who(1)[0], q["change"], other[0], picked, q["add"], _short(new))); new = ent = {}
            if ent == {}:
                pass
            elif box.get(one["id"]) is not None and not (any(num(t) == num(box[one["id"]]) for t in who(1)) if by_num else NAMES[1].lower() in box[one["id"]].lower()) and not (by_num and num(box[one["id"]]) is not None and any(abs(num(t) - num(box[one["id"]])) < 0.06 for t in who(1))):
                bad('the list was sorted, "%s" chosen and %s pressed: "%s" stands in %s.' % (who(1)[0], q["change"], box[one["id"]] or "nothing", one["id"]))
            elif not new and other[0] in away:
                pass
            elif not new:
                bad('"%s" was chosen, %s pressed, "%s" typed into %s and %s pressed: the entry is still the same as before.' % (who(1)[0], q["change"], other[1], other[0], q["add"]))
            elif len(b) > len(a):
                bad('changing "%s" made a second entry instead of changing it.' % who(1)[0])
            else:
                x, y = dict(_flat(ent)), dict(_flat(new)); hurt = [k for k in x if x[k] != y.get(k) and not (isinstance(x[k], str) and isinstance(y.get(k), str) and other[1].lower() in y[k].lower())]
                for k in hurt[:3]:
                    f = next((f for f in fs if _came(f, {k: x[k]}, set()) is not None), None); shown = box.get(f["id"]) if f else None
                    bad('%s: "%s" was saved. Only %s was changed, then %s pressed: now %s is saved.%s' % (f["id"] if f else k, _word(x[k]), other[0], q["add"], '"%s"' % _word(y.get(k)), ' %s had put "%s" into the box: put the number there as it is, ToString() without a format.' % (q["change"], shown) if shown and num(shown) is not None and num(shown) != x[k] else ""))
                others = [e for e in _minus(a, b) if e != ent]
                if others and not any(isinstance(z, (int, float)) for _, z in _flat(others[0])):
                    bad('changing "%s" changed another entry, too: %s.' % (who(1)[0], _short(others[0])))
                if not hurt:
                    done.append("a change stays where it belongs")
    # the right one goes
    c, d = shots.get("row"), shots.get("removed")
    if c and d and entries.get(2):
        if c.get("ok") is False:
            open_.append("removing an entry")
        else:
            a, b = saved(c)[0], saved(d)[0]; keys = {n: who(n) if n in (1, 2) and num(who(n)[0]) is not None else [NAMES[n]] for n in range(3)}; names = lambda l: {n for n in keys if _entry(l, keys[n])}; gone = names(a) - names(b)
            if gone - {2}:
                bad('the list was sorted, "%s" chosen and %s pressed: "%s" was removed.' % (keys[2][0], q["remove"], keys[sorted(gone - {2})[0]][0]))
            elif not gone:
                open_.append("removing an entry")
            else:
                done.append("the right entry is removed")
                if shots.get("end") and _entry(saved(shots["end"])[0], keys[2]):
                    bad('"%s" was removed, and after closing and opening the program it is there again.' % keys[2][0])
    # words where a number belongs: refused, or the number in it. Never another one.
    names = list(shots)
    for name in [n for n in names if n.startswith("odd:")]:
        s, before = shots[name], shots[names[names.index(name) - 1]]
        if s.get("took") is None:
            done.append("words instead of a number are refused"); continue
        i = name[4:]; new = _minus(saved(s)[0], saved(before)[0]); e = _entry(new, NAMES[4]) or (new[0] if new else {}); fill = dict(steps[name]["tries"][s["took"]]); vals = [x for _, x in _flat(e)]
        if not any(isinstance(x, (int, float)) and not isinstance(x, bool) and x in (45, 2700, 0.75) or isinstance(x, str) and "45" in x for x in vals):
            back = _came(by[i], e, set()); bad('"%s" was typed into %s, and %s was saved without a word. Say in the window that a number belongs there, and save nothing.' % (fill[i], i, '"%s"' % back if back is not None else "the entry"))
    s, o = shots.get("leap"), shots.get("leap-open")          # 29 February
    if s:
        i = next((f["id"] for f in fs if f["kind"] in ("date", "day", "monthday")), ""); v = dict(steps["leap"]["tries"][0])[i]; e = _entry(saved(s)[0], NAMES[5]); one = next((f["id"] for f in fs if f["kind"] == "text"), "")
        if s.get("ok") is False or s.get("errors"):
            bad('"%s" was typed into %s: that ends in an error (%s). In most years there is no 29 February: use Math.Min(day, DateTime.DaysInMonth(year, month)).' % (v, i, str(s.get("errors") or "the window is gone")[:100]))
        elif e is None and one and not (s.get("boxes") or {}).get(one, "").strip():
            bad('"%s" was typed into %s and %s pressed: the boxes were emptied, but the entry is not in the list and not saved. In most years there is no 29 February: use Math.Min(day, DateTime.DaysInMonth(year, month)).' % (v, i, q["add"]))
        elif o and (o.get("ok") is False or e is not None and _entry(saved(o)[0], NAMES[5]) is None):
            bad('"%s" was typed into %s and saved, and after that the program %s. In most years there is no 29 February: use Math.Min(day, DateTime.DaysInMonth(year, month)).' % (v, i, "does not open any more" if o.get("ok") is False else "opens without that entry"))
        else:
            done.append("29 February works")
    # what is taken out becomes less
    if shots.get("took") and shots.get("before-take"):
        a, b = shots["before-take"], shots["took"]; all_ = lambda s: [n for _, n in seen_numbers((s.get("texts") or []) + [c for r in s.get("rows") or [] for c in (r if isinstance(r, list) else [r])])]; x, y = all_(a), all_(b); new = _minus(saved(b)[0], saved(a)[0])
        up = [n for n in x if any(abs(m - n - 3) < 1e-6 for m in y) and not any(abs(m - n) < 1e-6 for m in y)]; down = [n for n in x if any(abs(m - n + 3) < 1e-6 for m in y)]
        if up and not down:
            bad('"%s" was typed in and %s pressed: %s became %s. What is taken out has to make it less.' % ("3" if q["take"] else "-3", q["take"] or q["add"], _word(up[0]), _word(up[0] + 3)))
        elif down or new:
            done.append("taking out makes it less")
        else:
            open_.append("taking something out")


def _word(v):
    d = _day(v); return d.date().isoformat() if d else ("%.10g" % v if isinstance(v, float) else str(v))


def _short(e):
    return ", ".join("%s %s" % (k, _word(v)) for k, v in list(_flat(e))[:5])


def _diff(a, b):
    a, b = dict(_flat(a)), dict(_flat(b)); return ", ".join("%s was %s, now %s" % (k, _word(a[k]), _word(b.get(k))) for k in a if a[k] != b.get(k))[:160]


def _results(shot):
    return sorted(n for _, n in seen_numbers(shot.get("texts") or []))


def _sums(plan_, steps, shots, q, words, bad, done, open_, old):
    base, first = plan_["base"], shots.get("calc")
    if not first:
        open_.append("the calculation"); return
    said = ", ".join('%s "%s"' % kv for kv in base.items()); mine = _results(first)
    if mine == _results(shots.get("start") or {}):
        bad('every box was filled in (%s) and %s pressed, but no result came. The window said: "%s".' % (said, q["add"], _said(first, shots.get("start")))); return
    for i, (a, b) in plan_["vary"].items():
        s = shots.get("vary:" + i)
        if not s:
            continue
        if _results(s) == mine:
            bad('%s changes nothing: with "%s" and with "%s" the result is the same (%s).' % (i, a, b, _said(first, shots.get("start"))[:80]))
        else:
            done.append("every number counts")
    s = shots.get("comma")
    if s and _results(s) != mine:
        v = base[plan_["dot"]]; bad('%s: "%s" and "%s" are the same number, but the window shows "%s" for the one and "%s" for the other.' % (plan_["dot"], v, v.replace(".", ","), _said(first, shots.get("start"))[:80], _said(s, shots.get("start"))[:80]))
    elif s:
        done.append("a comma and a point mean the same")
    if plan_["what"]:          # a sum anybody can check: 86.40 and 15 percent, shared by 4
        got = {i: num(v) for i, v in base.items()}; w = {k: got[i] for i, k in plan_["what"].items()}; right = round(w["sum"] * (1 + w["percent"] / 100) / w["heads"], 2)
        all_ = [n for k, s in shots.items() if k == "calc" or k.startswith("ticked:") for n in _results(s)]; near = min(all_, key=lambda n: abs(n - right)) if all_ else None
        if not any(abs(n - right) < 0.0001 for n in all_) and not (not q["ticks"] and near == int(near) and abs(near - right) < 1):
            bad('%.2f and %g percent more, shared by %d, is %.2f for each. The window shows %s. Work out with decimal and round only where it is shown, to two digits.' % (w["sum"], w["percent"], w["heads"], right, "%.2f" % near if near is not None else "nothing"))
        else:
            done.append("the sum is right to the cent")


def _told(a, b):
    return re.search(r"(?i)\b(skip\w*|already|exists?|left|not renamed|taken|error|fail\w*|couldn.t|could not|schon|\u00fcbersprungen|belegt|fehler)\b", " ".join(x for x in b.get("texts") or [] if x not in (a.get("texts") or [])))


def _files(plan_, steps, shots, q, words, bad, done, open_, old):
    file_ = re.compile(r"[^\\/:*?\"<>|]{1,80}\.(?:jpe?g|png|txt)"); photos = re.search(r"(?i)photo|picture|image|foto|bild", words) and not re.search(r"(?i)\ball files|every file|alle dateien", words)
    c, d, stranger = shots.get("preview3"), shots.get("renamed3"), (shots.get("put") or {}).get("put")
    if c and d and stranger:
        had, now, will = set(c.get("files") or []), set(d.get("files") or []), {x.strip() for r in c.get("rows") or [] for x in (r if isinstance(r, list) else [r]) if file_.fullmatch(x.strip())}
        odd_ = sorted(now - had - will - {stranger}); told = _told(c, d)
        if odd_ or len(now) < len(had) + 1:
            bad('a file "%s" was in the way when %s was pressed. Afterwards %s. Check all names before the first file is renamed, and put everything back when one fails.' % (stranger, q["rename"], 'a photo is called "%s" and its old name is lost' % odd_[0] if odd_ else "a file is missing"))
        elif not told and will - now | (will & had):
            bad('a file "%s" was in the way when %s was pressed: one photo kept its old name, and the window says nothing about it.' % (stranger, q["rename"]))
        else:
            done.append("a name that is taken is noticed")
    for n in (1, 2):
        a, b = shots.get("preview%d" % n) or shots.get("typed%d" % n), shots.get("renamed%d" % n)
        if not a or not b or a.get("files") is None:
            open_.append("renaming files"); return
        had, now = a["files"], b.get("files") or []; cells = [c for r in a.get("rows") or [] for c in (r if isinstance(r, list) else [r])]; will = list(dict.fromkeys(c.strip() for c in cells + list(a.get("texts") or []) if file_.fullmatch(c.strip()))); will = [c for c in will if c not in had or n == 2 and cells.count(c) > 1]
        twice = next((f for f in now if re.search(r"(?i)(\.\w{2,4})\1$", f)), None)
        if twice:
            bad('after pressing %s a file is called "%s": the ending is there twice.' % (q["rename"], twice))
        if n == 1 and photos and "Shopping list.txt" in had and "Shopping list.txt" not in now:
            bad('"Shopping list.txt" was renamed, too, but only photos were asked for. Take only files that end in .jpg, .jpeg, .png, .gif, .bmp, .webp or .heic.')
        told = _told(a, b)
        kept = [f for f in had if f in now and not re.search(r"(?i)\.txt$", f)]; missing = [w for w in will if w not in now]
        if missing and not told and not twice:
            bad('before %s was pressed the window showed "%s", but afterwards there is no file with that name%s, and the window says nothing about it. Check first which names are taken.' % (q["rename"], missing[0], ': "%s" was left as it was' % kept[0] if kept else ""))
        elif will and not missing:
            done.append("the files get the names shown before")
        if not will and n == 1:
            open_.append("renaming files")
    r, i = shots.get("reopen"), plan_["start"]
    if r and i:
        v, back = "60", (r.get("boxes") or {}).get(i, ""); keeps = any(x == 60 or x == "60" for part in saved(r) for e in part for _, x in _flat(e))
        if keeps and back.strip() not in ("", v):
            bad('"%s" was typed into %s and saved, but after closing and opening it again "%s" stands there.' % (v, i, back))


# ---------------------------------------------------------------- what needs no try-out
def by_source(p, old=None):
    """Two things no try-out of today can show: what is wrong only on a Sunday, and a change that changed nothing."""
    code, out = p.get("code") or "", []
    if re.search(r"AddDays\(\s*-\s*\(\s*int\s*\)\s*[\w.]+\.DayOfWeek\s*\+\s*(?:1|\(int\)\s*DayOfWeek\.Monday)\s*\)", code):
        out.append("TRIP: on a Sunday the week begins only tomorrow, so nothing counts as this week: DayOfWeek is 0 on Sunday. Use AddDays(-(((int)day.DayOfWeek + 6) % 7)).")
    for k in re.findall(r"public bool (\w+)\s*\{\s*get;\s*set;", code):          # only reached by pressing Change twice
        if not re.search(r"k:On\.Ticked|<CheckBox", p.get("xaml") or ""):
            flips = [t["id"] or t["word"] for t in _tags(p.get("xaml")) if t["click"] and re.search(r"\.%s\s*=\s*![\w.]+\.%s\b" % (k, k), _body(code, t["click"], 0))]
            if flips and all(re.search(r"(?i)change|edit|\u00e4nder", x) for x in flips):
                out.append("TRIP: %s can only be switched by pressing %s twice, nobody finds that. Put k:On.Ticked on the list and %s in its columns, then it is a box to click in every row." % (k, flips[0], k))
    if old:
        same = lambda s: re.sub(r"\s+", "", re.sub(r"(?m)//[^\n\"]*$", "", s or ""))
        if same(code) == same(old.get("code")) and same(p.get("xaml")) == same(old.get("xaml")):
            out.append("TRIP: the program is exactly the same as before: the change that was asked for isn't in it.")
    return out


def plain(fault):
    """The same for the person: the field in words, what was typed, what came back."""
    f = fault[6:] if fault.startswith("TRIP: ") else fault; b = lambda s: "\u201c%s\u201d" % re.sub(r"\s*\b(Box|Combo|Picker|Text|Input|Field)$", "", _apart(s)).strip().lower(); m = re.match(r'"([^"]*)" was typed into (\w+), and "([^"]*)" was saved', f)
    if m:
        return "%s typed in as %s is kept as %s" % (m.group(1), b(m.group(2)), m.group(3))
    m = re.match(r'"([^"]*)" was typed into (\w+), and the window shows (\S+?)\. ', f)
    if m:
        return "%s typed in as %s is shown as %s" % (m.group(1), b(m.group(2)), m.group(3))
    m = re.match(r'"[^"]*" was typed into (\w+), and it is saved nowhere', f)
    if m:
        return "what you type in as %s isn\u2019t kept" % b(m.group(1))
    m = re.match(r'(\w+): "([^"]*)" was saved\. Only', f)
    if m:
        return "changing an entry also changes its %s" % b(m.group(1))
    m = re.match(r"(\w+) changes nothing", f)
    if m:
        return "%s has no effect on the result yet" % b(m.group(1))
    for a, t in ((r"a new entry .*belongs to the new one|.*without the stars", "the stars can go to the wrong entry"), (r".*no 29 February", "a birthday on 29 February doesn\u2019t work yet"), (r".*was in the way when", "a file with the same name gets in the way when renaming"), (r".*saved with the old one", "changing an entry doesn\u2019t work right yet"), (r".*pressing \w+ twice", "ticking something off is hard to find"), (r"when it is opened for the first time|.* offers ", "it begins with something nobody typed"), (r".*for each\. The window shows|.*are the same number", "it doesn\u2019t work out the right sum yet"), (r"every box was filled", "nothing happens when everything is filled in"), (r".* does not take ", "it doesn\u2019t take cents yet"), (r".*\bstands in ", "after sorting or saving, the wrong thing stands in a box"),
                 (r".*was removed\.", "it removes the wrong entry"), (r".*there again|after closing", "what was entered isn\u2019t the same after closing it"), (r"before .* was pressed|.*renamed, too|.*ending is there twice|.*typed into \w+ and saved, but", "the files don\u2019t all get the names it shows"), (r"on a Sunday", "it counts the week wrong on Sundays"),
                 (r"the program is exactly the same", "the change isn\u2019t in it yet"), (r".*(second entry|changed another|still the same|changed the entry)", "changing an entry doesn\u2019t work right yet"), (r".*has to make it less", "what is taken out is added instead"), (r".*is 0 in every entry", "one of its sums always stays 0")):
        if re.match(a, f):
            return t
    return "what comes back isn\u2019t what was typed in"


def unproved(result):
    """What could not be tried: said, never called ready."""
    return ["\u201c%s\u201d" % x for x in result.get("open") or []]
