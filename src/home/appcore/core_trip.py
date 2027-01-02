# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The round trip for a described program: fields, buttons and answers come from its description, nothing is guessed from the source. The steps are the ones Tester.cs knows (trip_part.cs), what comes back is held against the twin of the core, to the last digit.
plan(d) -> {"steps", "want": {step: what has to be so after it}} or None      judge(plan, shots) -> {"faults", "done", "open"} like trip.judge()"""
import datetime, json, re
import core_ref as R, core_check as describe
from core_form import names, big
N = R.N; FILES = ["holiday 1.jpg", "holiday 2.jpg"]; WORD = ["Zebra L\u00f6we", "Anton Quist", "Mitte Varga", "Otto Prinz", "Kilo Ostrow", "Ulme Radke", "Yara Bolz", "Ivo Tamm", "Enno Falk", "Resi Wolke", "Hugo Sand", "Paula Krug"]          # each list its own four: a name in one never stands in another

def number(t):
    """The first number in a shown text, however this PC writes it: "$1,234.56", "1.234,56 \u20ac", "(2,00 \u20ac)"."""
    m = re.search(r"\d(?:[\d.,\u00a0\u202f']|\s(?=\d{3}))*", t or "")
    if not m: return None
    s = re.sub(r"[\s\u00a0\u202f']", "", m.group()).rstrip(".,"); a, b = s.rfind("."), s.rfind(","); at = max(a, b)
    if min(a, b) >= 0 or at >= 0 and s.count(s[at]) == 1 and len(s) - at - 1 != 3: s = re.sub("[.,]", "", s[:at]) + "." + s[at + 1:]
    elif at >= 0: s = re.sub("[.,]", "", s)
    head = (t[:m.start()] + t[m.end():]); return -N(s) if re.search(r"[-\u2212(]", head) else N(s)

NTH = {}          # which of the clock times of its part a field is
def typed(f, n, today, kids=(), at=0):
    """What goes into this box for entry n: every entry something else, always something the box takes."""
    k, i = f["kind"], n
    if k in ("number", "amount"):
        good = [v for v in (["17", "23", "12", "19"] if f.get("whole") else ["1234.56", "5.25", "17.75", "8.45"]) if describe.fits(f, v)]
        lo = N(str(f.get("least", 0))); spare = [str(lo + x) for x in (1, 2, 3, 4) if describe.fits(f, str(lo + x))] or [str(f.get("most", lo))]; return good[i] if len(good) == 4 else (good + spare)[i % len(good + spare)]
    if k == "date": return (today - datetime.timedelta(days=(10, 20, 3, 5)[i])).isoformat()
    if k == "time": return ("17:30", "22:40", "13:05", "18:15")[(i + NTH.get(id(f), 0)) % 4]          # each box of an entry another one, and one entry goes over midnight
    if k == "stars": return str((4, 2, 5, 3)[i])
    if k == "choice": return f["choices"][i % len(f["choices"])]
    if k == "pick": return kids[i % len(kids)] if kids else ""
    return "yes" if k == "yesno" and i == 0 else "no" if k == "yesno" else WORD[(4 * at + i) % len(WORD)] + (" blau" if k == "long" else "")

def box(f, v, b):
    """The same for Tester.cs: a list to choose from gets the place in it."""
    lead = 0 if f.get("must") else 1
    if f["kind"] == "stars": return "#%d" % (int(v) - 1 + lead)
    if f["kind"] == "choice": return "#%d" % (f["choices"].index(v) + lead)
    if f["kind"] == "pick": return "#%d" % ([r["id"] for r in b.view(f["from"])].index(v) + lead)
    return v

def plan(d, today=None):
    today = today or datetime.date.today(); steps, want = [], {}; b = R.Book(json.loads(json.dumps(d)), {}, today); parts = d["parts"]; tabs = sum(p["part"] != "once" for p in parts) > 1; NTH.clear(); NTH.update({id(f): i for p in parts for i, f in enumerate([f for f in p.get("fields", []) + p.get("inputs", []) if f["kind"] == "time"])})
    def do(name, what, see=None, **k): steps.append({"as": name, "do": what, **k}); want[name] = {"ok": True, **(see or {})}
    kept = lambda s: json.loads(json.dumps(b.sheets[s][1]))
    def rows(s):
        """Every row in its order, every filled cell: (kind, value)"""
        p = b.sheets[s][0]; cols = [f for f in p["fields"] if f["kind"] != "yesno"] + [w for w in p.get("worked", []) if not w.get("hidden") and w.get("kind") != "yesno"]
        return [[(c.get("kind", "number"), R.keep(b.value(s, r, c["id"])), c in p.get("worked", []), c["label"]) for c in cols if b.value(s, r, c["id"]) is not None] for r in b.view(s)]
    state = lambda s: {"list": s, "saved": kept(s), "rows": rows(s)}
    def words(s, i):          # the words Tester.cs finds this row by
        f = next((f for f in b.sheets[s][0]["fields"] if f["kind"] == "text"), None) or next((f for f in b.sheets[s][0]["fields"] if f["kind"] in ("number", "amount")), None); v = b.value(s, b.row(s, i), f["id"]) if f else None
        if v is None: return None
        if isinstance(v, str): return [v]
        out, was = [], (R.C, R.MONEY)
        for c in R.CULT: R.culture(c); out += [R.group(v), R.group(v, least=2)]
        R.C, R.MONEY = was; return list(dict.fromkeys(out))
    do("start", "look", {"empty": True}, choices=[])
    for p in parts:
        if p["part"] == "once":
            fill = []
            for f in p["fields"]:
                if f["kind"] in ("text", "long", "number", "amount", "date", "time", "stars", "choice"): v = typed(f, 1, today); fill.append([names("once", f), box(f, v, b)]); b.setonce(f["id"], v)
            if fill: do("once", "fill", {"once": dict(b.single), "boxes": [[names("once", f), f["kind"], b.single.get(f["id"])] for f in p["fields"] if f["kind"] in ("text", "number", "amount")]}, fill=fill)
    lists = [p for p in parts if p["part"] == "list"]; lists.sort(key=lambda p: any(f["kind"] == "pick" for f in p["fields"]))
    for at, p in enumerate(lists):
        s, a, fs = p["id"], big(p["id"]), p["fields"]; go = (lambda n: do("%s:%s" % (s, n), "press", key=p["title"])) if tabs else (lambda n: None); go("tab")
        val = lambda n: {f["id"]: typed(f, n, today, [r["id"] for r in b.view(f["from"])] if f["kind"] == "pick" else (), at) for f in fs}; fill = lambda v: [[names(s, f), box(f, v[f["id"]], b)] for f in fs if f["kind"] != "yesno"]; ids = []
        for n in range(3):
            v = val(n)
            for f in fs:
                if f["kind"] == "yesno" and (v[f["id"]] == "yes") != (f.get("start") == "yes"): do("%s:tick%d:%s" % (s, n, f["id"]), "press", key=names(s, f))
            t = [fill(v)]; ids.append(b.add(s, v)); do("%s:add%d" % (s, n + 1), "add", {**state(s), "took": 0, "typed": {f["id"]: v[f["id"]] for f in fs}}, key=a + "AddButton", tries=t)
        # what is no number is refused and nothing changes
        for f in [f for f in fs if f["kind"] in ("number", "amount", "time")][:2]:
            v = val(3); t = [[i, "45 xyz" if i == names(s, f) else x] for i, x in fill(v)]; do("%s:odd:%s" % (s, f["id"]), "add", {**state(s), "took": None}, key=a + "AddButton", tries=[t])
        do("%s:sort" % s, "sort", {"list": s, "saved": kept(s), "count": 3})
        # after sorting: the second one is chosen, changed in one field, and only that field of only that entry is another one
        w = words(s, ids[1]); f = next((f for f in fs[1:] if f["kind"] in ("number", "amount", "text", "long")), fs[0])
        if w and f["kind"] in ("number", "amount", "text", "long"):
            do("%s:chosen" % s, "row", text=w); do("%s:boxes" % s, "press", {"boxes": [[names(s, g), g["kind"], b.row(s, ids[1]).get(g["id"])] for g in fs if g["kind"] in ("text", "long", "number", "amount")]}, key=a + "ChangeButton")
            x = typed(f, 3, today) if f["kind"] in ("number", "amount") else WORD[(4 * at + 1) % len(WORD)] + " neu"; do("%s:typed" % s, "fill", fill=[[names(s, f), x]]); b.change(s, ids[1], {f["id"]: x}); do("%s:changed" % s, "press", {"list": s, "saved": kept(s), "count": 3}, key=a + "AddButton")
            # opened to change and saved untouched: every digit stays
            w = words(s, ids[0]); do("%s:chosen2" % s, "row", text=w); do("%s:boxes2" % s, "press", key=a + "ChangeButton"); do("%s:untouched" % s, "press", {"list": s, "saved": kept(s), "count": 3}, key=a + "AddButton")
            w = words(s, ids[2]); do("%s:row" % s, "row", text=w)
            for i, x in enumerate(p.get("actions", [])):
                if not x.get("all") and not x.get("new"): b.do(s, x["label"], ids[2]); do("%s:do%d" % (s, i), "press", {"list": s, "saved": kept(s), "count": 3}, key="%sDo%d" % (a, i))
            if not any(f_["kind"] == "pick" and f_["from"] == s for q in lists for f_ in q["fields"]): b.remove(s, ids[2]); do("%s:removed" % s, "press", {"list": s, "saved": kept(s), "count": 2}, key=a + "RemoveButton")
        if p.get("draw"): do("%s:draw" % s, "press", {"list": s, "saved": kept(s)}, key=a + "DrawButton"); do("%s:draw2" % s, "press", {"list": s, "saved": kept(s)}, key=a + "DrawButton")
        for i, x in enumerate(p.get("actions", [])):
            if x.get("all") or x.get("new"): b.do(s, x["label"]); do("%s:all%d" % (s, i), "press", {"list": s, "saved": kept(s)}, key="%sDo%d" % (a, i))
    k = {p["part"]: p for p in parts}
    if "reckoner" in k:
        p = k["reckoner"]
        if tabs: do("reckon:tab", "press", key=p.get("title") or d["name"])
        flags = [f for f in p["inputs"] if f["kind"] == "yesno"]; on = {f["id"]: f.get("start", "no") or "no" for f in flags}
        def see(v): was = (R.C, R.MONEY); R.culture("en"); o, why = R.reckon(p, {**v, **on}, b); R.C, R.MONEY = was; return {"results": [[r["label"], r.get("kind", "number"), o[r["id"]]] for r in p["results"] if not r.get("hidden")], "why": why}
        use = {"percent": ["15", "20", "12.5"], "heads": ["4", "3", "7"], "sum": ["86.40", "1234.56", "5,25"]}
        for n in range(3):
            v = {f["id"]: (lambda l: l[n] if describe.fits(f, l[n].replace(",", ".")) else typed(f, n, today))(use["percent" if f.get("unit") == "%" else "heads" if f.get("whole") else "sum"]) if f["kind"] in ("number", "amount") else typed(f, n, today) for f in p["inputs"] if f["kind"] != "yesno"}
            do("reckon%d" % (n + 1), "fill", see(v), fill=[[names("in", f), box(f, v[f["id"]], b)] for f in p["inputs"] if f["kind"] != "yesno"])
        for f in flags: on[f["id"]] = "no" if on[f["id"]] == "yes" else "yes"; do("reckon:" + f["id"], "press", see(v), key=names("in", f))
    if "rename" in k:
        if tabs: do("rename:tab", "press", key=k["rename"].get("title") or ("Umbenennen" if d["language"] == "de" else "Rename"))
        do("folder", "press", key="RenameFolderButton"); fill = lambda n: [["RenameNameBox", "Beach"], ["RenameFirstBox", n]]
        do("preview1", "fill", {"preview": 50}, fill=fill("50")); do("renamed1", "press", {"files": 50}, key="RenameNowButton"); do("undone", "press", {"files": 0}, key="RenameUndoButton")
        do("preview2", "fill", {"preview": 60}, fill=fill("60")); do("put", "put", {"put": True}); do("shown-first", "press", {"files": 0, "put": True}, key="RenameNowButton"); do("renamed2", "press", {"files": None, "put": True}, key="RenameNowButton")
    if lists or "once" in k:
        do("reopen", "reopen", {"all": {p["id"]: kept(p["id"]) for p in lists}, **({"once": dict(b.single)} if "once" in k else {})})
        for p in lists:
            if tabs: do("again:%s" % p["id"], "press", state(p["id"]), key=p["title"])
            else: do("again:%s" % p["id"], "look", state(p["id"]), choices=[])
    return {"kind": "described", "steps": steps, "want": want} if len(steps) > 1 else None          # only a timer: the try-out has its own look at clocks

def saved(shot, key):
    """-> what stands in the file of this list now, None = there is none"""
    for f, s in (shot.get("saved") or {}).items():
        if f == key + ".json":
            try: v = json.loads(s.lstrip("\ufeff")); return v if isinstance(v, list) else None
            except ValueError: return None

def judge(plan_, shots, words="", old=False):
    faults, done, open_ = [], [], []; bad = lambda s: faults.append("TRIP: " + s) if "TRIP: " + s not in faults else None; steps = {s["as"]: s for s in plan_["steps"]}; before = None
    for name, w in plan_["want"].items():
        shot = shots.get(name)
        if shot is None: open_.append("the last steps of the try-out"); break
        if shot.get("errors"): bad("at the step %s an error came up: %s" % (name, str(shot["errors"])[:160]))
        if shot.get("ok") is False: bad("the step %s could not be done: %s is not there or switched off." % (name, steps[name].get("key") or steps[name].get("text") or "the list")); break
        if w.get("empty") and shot.get("rows"): bad('when it is opened for the first time, "%s" is already in the list, and nobody typed that. Begin with an empty list.' % " ".join(shot["rows"][0])[:60])
        if "took" in w and shot.get("took") != w["took"]: bad("every box was filled and Add pressed, and nothing was entered (%s)." % name if w["took"] == 0 else '"45 xyz" was typed into a box for numbers, and it was taken without a word (%s).' % name)
        for key, need in ([("list-" + w["list"], w["saved"])] if "saved" in w else []) + [("list-" + s, v) for s, v in w.get("all", {}).items()] + ([("once", [w["once"]])] if "once" in w else []):
            got = saved(shot, key); same = lambda l: sorted((json.dumps({k: str(v) for k, v in r.items() if v is not None}, sort_keys=True, ensure_ascii=False) for r in l))
            if got is None and need: bad("after %s nothing is saved in %s." % (name, key)); continue
            if same(got or []) == same(need): done.append("what is typed in is saved to the last digit"); continue
            a = {r.get("id"): r for r in got or []}; c = {r.get("id"): r for r in need}
            for i in c:
                if i not in a: bad("after %s the entry %s is gone." % (name, " ".join(map(str, c[i].values()))[:60])); continue
                for f in sorted(set(c[i]) | set(a[i])):
                    if a[i].get(f) != c[i].get(f): bad('"%s" was typed into %s, and "%s" was saved (%s).' % (c[i].get(f), f, a[i].get(f), name))
            for i in a:
                if i not in c: bad("after %s there is an entry too many: %s." % (name, " ".join(map(str, a[i].values()))[:60]))
        if "rows" in w:
            got = [[str(x) for x in (r if isinstance(r, list) else [r])] for r in shot.get("rows") or []]
            if len(got) != len(w["rows"]): bad("%d entries are saved and %d are shown (%s)." % (len(w["rows"]), len(got), name))
            else:
                for cells, need in zip(got, w["rows"]):
                    for kind, v, worked, label in need:
                        if kind in ("number", "amount"): n = N(v); n = n.quantize(N("0.01"), R.ROUND_HALF_UP) if worked else n; ok = any(number(x) == n for x in cells)
                        elif kind == "stars": ok = any(x.count("\u2605") == int(N(v)) for x in cells)
                        elif kind == "time": ok = any(R.clock(x) == R.clock(v) for x in cells)
                        elif kind == "date": y, m, t = (int(x) for x in v.split("-")); ok = any({y, t} <= {int(z) for z in re.findall(r"\d+", x)} | {2000 + int(z) for z in re.findall(r"\b\d\d\b", x)} for x in cells)
                        else: ok = any(re.sub(r"\s+", " ", v) == re.sub(r"\s+", " ", x) for x in cells)
                        if not ok: bad('%s should show %s in this row, and it says: %s (%s).' % (label, v, " | ".join(cells)[:120], name))
                    done.append("every row shows what was typed in")
        if "count" in w and len(shot.get("rows") or []) != w["count"]: bad("%d entries should be shown, there are %d (%s)." % (w["count"], len(shot.get("rows") or []), name))
        for i, kind, v in w.get("boxes", []):
            got = (shot.get("boxes") or {}).get(i, ""); ok = (number(got) == N(v) if v and kind in ("number", "amount") else R.clock(got) == R.clock(v) if v and kind == "time" else re.sub(r"\s+", " ", got or "").strip() == re.sub(r"\s+", " ", v or "").strip()); done.append("Change puts the same into the boxes again")
            if not ok: bad('"%s" stands in %s when it is opened to change, and "%s" was saved.' % (got, i, v))
        if "results" in w:
            seen = [number(x) for x in shot.get("texts") or [] if number(x) is not None]
            for label, kind, v in w["results"]:
                if number(v) is not None and number(v) not in seen: bad("%s should be %s. The window shows %s (%s)." % (label, v, ", ".join(map(str, seen))[:80], name))
            done.append("the sums are right")
        if "preview" in w:
            before = shot.get("files") or []; pairs = [r[-2:] for r in shot.get("rows") or []]; need = [[f, "Beach %d.jpg" % (w["preview"] + i)] for i, f in enumerate(FILES)]
            if pairs != need: bad("the preview should show %s and shows %s." % (need, pairs))
        if "files" in w:
            now = set(shot.get("files") or []); put = {shots["put"].get("put")} - {None} if "put" in w and "put" in shots else set(); rest = set(before or []) - set(FILES)
            if w["files"] == 0: need = set(before or []) | put
            elif w["files"]: need = rest | {"Beach %d.jpg" % (w["files"] + i) for i in range(len(FILES))}
            else: need = None
            if need is not None and now != need or need is None and (not put <= now or len(now) != len(before or []) + len(put) or not rest <= now): bad("before %s was pressed the window promised other names than the files have now: %s." % (steps[name].get("key"), ", ".join(sorted(now))[:160]))
            done.append("the files get exactly the names of the preview")
    return {"faults": faults[:8], "done": list(dict.fromkeys(done)), "open": list(dict.fromkeys(open_))}
