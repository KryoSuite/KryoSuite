# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""The twin of Core.cs in Python: the same rules, so that the cases (cases.json) and the ten wishes can be tried without compiling. NOT part of the program. What differs from C# is a fault of one of the two.
culture: "en" (1,234.56 $), "de" (1.234,56 €)."""
import calendar, datetime as D, json, re
from decimal import Decimal as N, ROUND_HALF_UP, ROUND_CEILING, ROUND_FLOOR, getcontext, InvalidOperation
getcontext().prec = 28
CULT = {"en": dict(dec=".", grp=",", sign="$", money="{s}{n}", minus="({s}{n})", date="%m/%d/%Y", first=6, months="January February March April May June July August September October November December"), "de": dict(dec=",", grp=".", sign="\u20ac", money="{n} {s}", minus="-{n} {s}", date="%d.%m.%Y", first=0, months="Januar Februar M\u00e4rz April Mai Juni Juli August September Oktober November Dezember")}
C = CULT["en"]; MONEY = ""
def culture(c, money=""): global C, MONEY; C, MONEY = CULT[c], money
class Bad(Exception): pass

def num(s):          # KryoNum.Read of Frame.cs
    s = (s or "").strip(); minus = False
    if not s or len(s) > 60: return None
    if s[0] == "(" and s[-1] == ")": minus, s = True, s[1:-1]
    s = re.sub(r"(?<![\d.,])\d{1,3}(?:[\s\u00a0\u202f\u2009'\u2019]\d{3})+(?!\d)", lambda m: re.sub(r"\D", "", m.group()), s)
    if re.search(r"\d[\s\u00a0\u202f\u2009'\u2019]+\d", s): return None
    s = re.sub(r"(?i)[\s\u00a0\u202f\u2009'\u2019]|[$\u20ac\u00a3\u00a5]|%|(?<![a-z])(?:eur|euros?|usd|dollars?|gbp|chf|kr|z\u0142)\.?(?![a-z])", "", s).replace("\u2212", "-").replace("\u2013", "-")
    if s.endswith((",-", ".-")): s = s[:-2]
    if s.startswith("-"): minus, s = not minus, s[1:]
    elif s.startswith("+"): s = s[1:]
    elif s.endswith("-"): minus, s = not minus, s[:-1]
    if not re.fullmatch(r"[0-9.,]*[0-9][0-9.,]*", s): return None
    dot, comma, part, grp = s.rfind("."), s.rfind(","), "", ""
    if dot >= 0 and comma >= 0: part = "." if dot > comma else ","; grp = "," if part == "." else "."
    elif dot >= 0 or comma >= 0:
        c, at = ("." if dot >= 0 else ","), max(dot, comma)
        if s.find(c) != at: grp = c
        elif len(s) - at - 1 != 3 or at == 0 or at > 3 or s[0] == "0": part = c
        elif C["dec"] == c: part = c
        else: grp = c
    whole, rest = (s.rsplit(part, 1) if part else (s, ""))
    if part and part in whole or re.search("[.,]", rest): return None
    if grp and grp in whole:
        if not re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", whole): return None
        whole = whole.replace(grp, "")
    try: n = N((whole or "0") + ("." + rest if rest else ""))
    except InvalidOperation: return None
    return -n if minus else n

plain = lambda n: "0" if n == 0 else format(n.normalize(), "f")
def group(n, most=28, least=0):
    q = plain(abs(n)); w, _, f = q.partition("."); f = f.ljust(least, "0"); w = re.sub(r"(?<=\d)(?=(?:\d{3})+$)", C["grp"], w); return ("-" if n < 0 else "") + w + (C["dec"] + f if f else "")
UNITS = ["min mins minute minutes minuten", "h hr hrs hour hours std stunde stunden", "l liter liters litre litres", "km kilometer kilometers kilometres", "kg kilo kilos", "day days tag tage tagen", "week weeks woche wochen", "month months monat monate", "kwh", "% percent prozent"]
def unitless(s, u):
    if not u: return s
    al = next((g.split() for g in UNITS if u.lower().rstrip(".") in g.split()), [u.lower()])
    for x in sorted(al, key=len, reverse=True):
        t = s.rstrip(".")
        if len(s) > len(x) and t.lower().endswith(x):
            t = t[:-len(x)].rstrip()
            if t and t[-1].isdigit(): return t
    return s
def clock(s, halves=False):
    """5:30 pm, 17:30, 17.30, 1730, 9 Uhr -> a time, or None. halves: 9 alone is no answer where people write am and pm (Core.cs asks then)"""
    m = re.fullmatch(r"(?i)(\d{1,2})(?:\s*[:.h]\s*(\d{2})|(\d{2}))?(?::\d{2})?\s*(?:(a|p)\.?\s*m?\.?|(uhr|h|o'?clock))?", (s or "").replace("\u202f", " ").strip())
    if not m: return None
    h, n, p = int(m[1]), int(m[2] or m[3] or 0), (m[4] or "").lower()
    if n > 59 or h > 24 or h == 24 and n or p and not 1 <= h <= 12: return None
    if p: h = h % 12 + (12 if p == "p" else 0)
    elif halves and 1 <= h <= 12 and m[1][0] != "0": return None
    return D.time(h % 24, n)
def dayname(d):
    """As Windows writes it for this person: the program does the same."""
    try:
        import ctypes; t = (ctypes.c_uint16 * 8)(d.year, d.month, 0, d.day, 0, 0, 0, 0); b = ctypes.create_unicode_buffer(80)
        if C is not CULT["de"] and ctypes.windll.kernel32.GetDateFormatEx(None, 0, ctypes.byref(t), "dddd", b, 80, None): return b.value
    except Exception: pass
    return ("Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag" if C is CULT["de"] else "Monday Tuesday Wednesday Thursday Friday Saturday Sunday").split()[d.weekday()]
def day(s):
    for f in ("%Y-%m-%d", C["date"]):
        try: return D.datetime.strptime(s, f).date()
        except ValueError: pass
def read(f, typed):
    s, k, lab = (typed or "").strip(), f["kind"], f.get("label", f["id"])
    if k == "yesno": return s == "yes"
    if not s:
        if f.get("must"): raise Bad("Please fill in: %s." % lab)
        return None
    if k in ("number", "amount", "stars"):
        n = num(unitless(s, f.get("unit")))
        if n is None: raise Bad('%s: "%s" is not a number.' % (lab, s))
        if (f.get("whole") or k == "stars") and n != n.to_integral_value(): raise Bad("%s: only whole numbers." % lab)
        lo, hi = (1, 5) if k == "stars" else (f.get("least"), f.get("most"))
        if lo is not None and n < N(str(lo)): raise Bad("%s: at least %s." % (lab, group(N(str(lo)))))
        if hi is not None and n > N(str(hi)): raise Bad("%s: at most %s." % (lab, group(N(str(hi)))))
        return n
    if k == "date":
        d = day(s)
        if not d: raise Bad('%s: "%s" is not a date.' % (lab, s))
        return d
    if k == "time":
        t = clock(s)
        if t is None: raise Bad('%s: "%s" is not a time.' % (lab, s))
        return t
    if k == "choice":
        c = next((x for x in f["choices"] if x.lower() == s.lower()), None)
        if c is None: raise Bad("%s: please choose one from the list." % lab)
        return c
    return typed.replace("\r\n", "\n").strip("\n ") if k == "long" else s
def keep(v): return None if v is None else ("yes" if v else "no") if isinstance(v, bool) else plain(v) if isinstance(v, N) else v.isoformat() if isinstance(v, D.date) else v.strftime("%H:%M") if isinstance(v, D.time) else v
def take(f, k):
    if f["kind"] == "yesno": return k in ("yes", "true", "True")
    if not k: return None
    if f["kind"] in ("number", "amount", "stars"): return N(k) if re.fullmatch(r"-?\d+(\.\d*)?|-?\.\d+", k) else None
    if f["kind"] == "date":
        try: return D.date.fromisoformat(k[:10])
        except ValueError: return None
    if f["kind"] == "time": return clock(k) if re.fullmatch(r"\d\d:\d\d", k) else None
    return k
def box(v): return "" if v is None else plain(v).replace(".", C["dec"]) if isinstance(v, N) else keep(v)
def show(kind, v, unit="", worked=False):
    if v is None: return ""
    if isinstance(v, bool): return "\u2713" if v else ""
    if isinstance(v, D.date): return v.strftime(C["date"]) if C is CULT["de"] else "%d/%d/%d" % (v.month, v.day, v.year)
    if isinstance(v, D.time): return v.strftime("%H:%M") if C is CULT["de"] else "%d:%02d %s" % ((v.hour + 11) % 12 + 1, v.minute, "AM" if v.hour < 12 else "PM")
    if isinstance(v, N):
        if kind == "stars": k = max(0, min(5, int(v.quantize(N(1), ROUND_HALF_UP)))); return "\u2605" * k + "\u2606" * (5 - k)
        if worked: v = v.quantize(N("0.01"), ROUND_HALF_UP)
        if kind == "amount": return C["minus" if v < 0 else "money"].format(n=group(abs(v), least=2), s=MONEY or C["sign"])
        return group(v) + ("%" if unit == "%" else " " + unit if unit else "")
    return v.replace("\r", "").replace("\n", "  ")

# ---- formulas
TOK = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|('[^']*')|([A-Za-z_][A-Za-z0-9_]*)|(<=|>=|!=|<>|[-+*/(),=<>]))"); CMP = {"=", "!=", "<>", "<", ">", "<=", ">="}
def parse(s):
    s, t, at = (s or "").rstrip(), [], 0
    while at < len(s):
        m = TOK.match(s, at)
        if not m: raise ValueError('can\'t read "%s"' % s[at:])
        t.append(m.group(0).strip()); at = m.end()
    if not t: raise ValueError("empty formula")
    i = [0]; now = lambda: t[i[0]] if i[0] < len(t) else ""
    def nxt(): i[0] += 1; return t[i[0] - 1]
    def left(sub, ops):
        x = sub()
        while now() in ops: o = nxt(); x = (o, x, sub())
        return x
    def neg():
        if now() == "not": nxt(); return ("not", neg())
        x = left(times, ("+", "-"))
        if now() in CMP: o = nxt(); x = ("!=" if o == "<>" else o, x, left(times, ("+", "-")))
        return x
    times = lambda: left(unary, ("*", "/")); both = lambda: left(neg, ("and",)); either = lambda: left(both, ("or",))
    def unary():
        if now() == "-": nxt(); return ("neg", unary())
        if i[0] >= len(t): raise ValueError("the formula stops too early")
        w = nxt()
        if w[0].isdigit(): return ("number", N(w))
        if w[0] == "'": return ("word", w[1:-1])
        if w == "(":
            e = either()
            if now() != ")": raise ValueError("a ) is missing")
            nxt(); return e
        if not (w[0].isalpha() or w[0] == "_"): raise ValueError('"%s" can\'t stand here' % w)
        if now() != "(": return ("name", w)
        nxt(); a = []
        if now() == ")": nxt(); return ("call", w, a)
        while True:
            a.append(either())
            if now() == ",": nxt(); continue
            if now() == ")": nxt(); return ("call", w, a)
            raise ValueError("a ) is missing")
    e = either()
    if i[0] < len(t): raise ValueError('"%s" is too much' % now())
    return e
true = lambda v: v if isinstance(v, bool) else v != 0 if isinstance(v, N) else v != "" if isinstance(v, str) else v is not None
def order(x, y):
    if x is None or y is None: return 0 if x is y else -1 if x is None else 1
    if type(x) is not type(y): x, y = type(x).__name__, type(y).__name__
    if isinstance(x, str): x, y = x.lower(), y.lower()
    return (x > y) - (x < y)
def ev(e, get, call):
    o = e[0]
    if o in ("number", "word"): return e[1]
    if o == "name": return get(e[1])
    if o == "call": return call(e[1], e[2])
    if o == "or": return true(ev(e[1], get, call)) or true(ev(e[2], get, call))
    if o == "and": return true(ev(e[1], get, call)) and true(ev(e[2], get, call))
    if o == "not": return not true(ev(e[1], get, call))
    if o == "neg": n = ev(e[1], get, call); return -n if isinstance(n, N) else None
    x, y = ev(e[1], get, call), ev(e[2], get, call)
    if o in ("=", "!="): return (order(x, y) == 0) == (o == "=")
    if x is None or y is None: return False if o in CMP else None
    if o in CMP:
        if type(x) is not type(y): return False
        c = order(x, y); return {"<": c < 0, ">": c > 0, "<=": c <= 0, ">=": c >= 0}[o]
    if isinstance(x, D.date) and isinstance(y, N) and o in "+-":
        try: return x + D.timedelta(days=int(y if o == "+" else -y))
        except OverflowError: return None
    if isinstance(x, D.date) and isinstance(y, D.date) and o == "-": return N((x - y).days)
    if not (isinstance(x, N) and isinstance(y, N)): return None
    return x + y if o == "+" else x - y if o == "-" else x * y if o == "*" else None if y == 0 else x / y
def months(d, k): m = d.month - 1 + k; y = d.year + m // 12; m = m % 12 + 1; return D.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))

class Book:
    def __init__(self, d, data=None, today=None):
        self.today = today or D.date.today(); self.data = data if data is not None else {}; self.sheets = {}; self.once = []; self.deep = 0
        for p in d["parts"]:
            if p["part"] == "list":
                rows = self.data.setdefault("list-" + p["id"], []); self.sheets[p["id"]] = (p, rows); seen = set()
                for r in rows:
                    if not r.get("id") or r["id"] in seen: r["id"] = self.free(rows)
                    seen.add(r["id"])
            elif p["part"] == "once": self.once += p["fields"]
        self.single = (self.data.setdefault("once", [{}]) or [{}])[0]
        for f in self.once:
            if f["id"] not in self.single and f.get("start") not in (None, ""): self.single[f["id"]] = self.begin(f)
    free = staticmethod(lambda rows: str(max([int(r["id"]) for r in rows if str(r.get("id") or "").isdigit()] or [0]) + 1))
    def begin(self, f): s = f.get("start"); return self.today.isoformat() if s == "today" else None if s in (None, "") else "yes" if s is True else str(s)
    def row(self, s, i): return next((r for r in self.sheets[s][1] if r["id"] == i), None)
    def fld(self, s, n): return next((f for f in self.sheets[s][0]["fields"] if f["id"] == n), None)
    def readall(self, s, typed):
        o = {}
        for f in self.sheets[s][0]["fields"]:
            t = typed.get(f["id"])
            if f["kind"] == "pick":
                if not t:
                    if f.get("must"): raise Bad("Please fill in: %s." % f["label"])
                    o[f["id"]] = None; continue
                if not self.row(f["from"], t): raise Bad("%s: please choose one from the list." % f["label"])
                o[f["id"]] = t; continue
            o[f["id"]] = keep(read(f, t))
        return o
    def put(self, r, v):
        for k, x in v.items():
            if x is None: r.pop(k, None)
            else: r[k] = x
    def add(self, s, typed): v = self.readall(s, typed); rows = self.sheets[s][1]; r = {"id": self.free(rows)}; self.put(r, v); rows.append(r); return r["id"]
    def texts(self, s, i):
        r = self.row(s, i); o = {}
        for f in self.sheets[s][0]["fields"]: v = None if f["kind"] == "pick" else take(f, r.get(f["id"])); o[f["id"]] = (r.get(f["id"]) or "") if v is None else box(v)
        return o
    def change(self, s, i, typed): self.put(self.row(s, i), self.readall(s, {**self.texts(s, i), **typed}))
    def remove(self, s, i):
        r = self.row(s, i)
        for o, (p, rows) in self.sheets.items():
            for f in p["fields"]:
                if f["kind"] == "pick" and f["from"] == s and any(x is not r and x.get(f["id"]) == i for x in rows): raise Bad('"%s" is still used in %s. Remove those entries first.' % (self.name(s, r), p.get("title", o)))
        self.sheets[s][1].remove(r)
    def do(self, s, label, i=None):
        p, rows = self.sheets[s]; a = next(a for a in p["actions"] if a["label"] == label)
        if a.get("new"):
            r = {"id": self.free(rows)}; i = r["id"]; self.put(r, {f["id"]: self.begin(f) for f in p["fields"] if f.get("start") not in (None, "")}); rows.append(r)
        for r in rows if a.get("all") else [self.row(s, i)]:
            for k, x in a["set"].items():
                f = self.fld(s, k); x = ("yes" if x else "no") if isinstance(x, bool) else str(x)
                self.put(r, {k: keep(self.today if x == "today" else (not true(self.value(s, r, k))) if x == "turn" else None if x == "" else self.work(parse(x[1:]), s, r) if x[0] == "=" else take(f, x))})
    def tick(self, s, i, f, on): self.row(s, i)[f] = "yes" if on else "no"
    def setonce(self, n, typed): self.put(self.single, {n: keep(read(next(f for f in self.once if f["id"] == n), typed))})
    def name(self, s, r): return self.text(s, r, self.sheets[s][0]["fields"][0]["id"])
    def value(self, s, r, n):
        f = s and self.fld(s, n)
        if f:
            if f["kind"] != "pick": return take(f, r.get(n))
            x = self.row(f["from"], r.get(n)); return self.name(f["from"], x) if x else None
        w = s and next((w for w in self.sheets[s][0].get("worked", []) if w["id"] == n), None)
        if w: return self.work(parse(w["value"]), s, r)
        f = next((f for f in self.once if f["id"] == n), None); return take(f, self.single.get(n)) if f else None
    def text(self, s, r, n):
        w = next((w for w in self.sheets[s][0].get("worked", []) if w["id"] == n), None)
        if w: return show(w.get("kind", "number"), self.value(s, r, n), w.get("unit", ""), True)
        f, v = self.fld(s, n), self.value(s, r, n); return r[n] if v is None and f["kind"] not in ("pick", "yesno") and r.get(n) else show(f["kind"], v, f.get("unit", ""))
    def work(self, e, s=None, r=None, more=None):
        if self.deep > 40: return None
        self.deep += 1
        def get(n):
            if more and n in more: return more[n]
            return {"today": self.today, "yes": True, "no": False, "empty": None}[n] if n in ("today", "yes", "no", "empty") else self.value(s, r, n)
        try: return ev(e, get, lambda n, a: self.call(n, a, s, r, more))
        except (InvalidOperation, OverflowError): return None
        finally: self.deep -= 1
    def yearly(self, d):
        y = self.today.year
        while True:
            t = D.date(y, d.month, min(d.day, calendar.monthrange(y, d.month)[1]))
            if t >= self.today: return t
            y += 1
    def call(self, n, a, s, r, more):
        v = lambda i: self.work(a[i], s, r, more) if i < len(a) else None; dt = lambda x: isinstance(x, D.date)
        if n == "if": return v(1) if true(v(0)) else v(2)
        if n == "isempty": return v(0) in (None, "")
        if n in ("round", "up", "down"):
            x, st = v(0), v(1) if len(a) > 1 else N(1)
            if not isinstance(x, N) or not isinstance(st, N) or st <= 0: return None
            q = x / st; nine = q.quantize(N("1e-9"), ROUND_HALF_UP); return (q.quantize(N(1), ROUND_HALF_UP) if n == "round" else nine.quantize(N(1), ROUND_CEILING if n == "up" else ROUND_FLOOR)) * st
        if n == "abs": x = v(0); return abs(x) if isinstance(x, N) else None
        if n in ("min", "max"):
            b = None
            for i in range(len(a)):
                x = v(i)
                if x is not None and (b is None or (order(x, b) < 0) == (n == "min") and order(x, b) != 0): b = x
            return b
        if n == "add":
            d, k, u = v(0), v(1), v(2) or "days"
            if not dt(d) or not isinstance(k, N) or abs(k) > 100000: return None
            try: return months(d, int(k)) if u.startswith("month") else months(d, 12 * int(k)) if u.startswith("year") else d + D.timedelta(days=int(k * 7 if u.startswith("week") else k))
            except (OverflowError, ValueError): return None
        if n == "hoursbetween":
            x, y = v(0), v(1)
            if not isinstance(x, D.time) or not isinstance(y, D.time): return None
            m = y.hour * 60 + y.minute - x.hour * 60 - x.minute; return N(m + 1440 if m < 0 else m) / 60
        if n == "yearly": d = v(0); return self.yearly(d) if dt(d) else None
        if n == "turns": d = v(0); return N(self.yearly(d).year - d.year) if dt(d) else None
        if n == "prev":
            df = self.datefield(s)
            if df and self.value(s, r, df) is None: return None
            al = self.byday(s); g = v(1); i = next(i for i, x in enumerate(al) if x is r) - 1
            while i >= 0:
                if df and self.value(s, al[i], df) is None: return None
                if not (len(a) > 1 and order(self.work(a[1], s, al[i], more), g)):
                    x = self.work(a[0], s, al[i], more)
                    if x is not None: return x
                i -= 1
            return None
        if n == "dayname": d = v(0); return dayname(d) if dt(d) else None
        if n == "lastlinked":
            o = a[0][1]; f = next(f for f in self.sheets[o][0]["fields"] if f["kind"] == "pick" and f["from"] == s); last = None
            for q in self.byday(o):
                if q.get(f["id"]) == r["id"]: x = self.work(a[1], o, q); last = last if x is None else x
            return last
        if n == "linked":
            o = a[0][1]; f = next(f for f in self.sheets[o][0]["fields"] if f["kind"] == "pick" and f["from"] == s)
            return sum((x for x in (self.work(a[1], o, q) for q in self.sheets[o][1] if q.get(f["id"]) == r["id"]) if isinstance(x, N)), N(0))
    def datefield(self, s): return next((f["id"] for f in self.sheets[s][0]["fields"] if f["kind"] == "date"), "")
    def byday(self, s): f = self.datefield(s); return sorted(self.sheets[s][1], key=lambda r: self.value(s, r, f) or D.date.min) if f else list(self.sheets[s][1])
    def view(self, s, find="", filt=None, sort="", down=False):
        import functools
        p, rows = self.sheets[s]; q = p.get("sort", "")
        if not sort: sort, down = q.lstrip("-"), q.startswith("-")
        def fits(r):
            if not all(any(w.lower() in self.text(s, r, f["id"]).lower() for f in p["fields"]) for w in re.split("[ ,]+", find) if w): return False
            return all(not x or ((r.get(k) or "no") == x if self.fld(s, k)["kind"] in ("pick", "yesno") else (r.get(k) or "").lower() == x.lower()) for k, x in (filt or {}).items())
        rows = [r for r in rows if fits(r)]
        if not sort: return rows
        full = [(self.value(s, r, sort), r) for r in rows]; key = functools.cmp_to_key(lambda a, b: order(a[0], b[0])); good = sorted([x for x in full if x[0] is not None], key=key)
        return [r for _, r in (good[::-1] if down else good)] + [r for v, r in full if v is None]
    def span(self, u):
        t = self.today
        if u == "month": a = t.replace(day=1); return a, months(a, 1)
        if u == "year": return D.date(t.year, 1, 1), D.date(t.year + 1, 1, 1)
        if u == "today": return t, t + D.timedelta(1)
        a = t - D.timedelta((t.weekday() - C["first"]) % 7); return a, a + D.timedelta(7)
    def sums(self, s):
        out = []
        for t in self.sheets[s][0].get("totals", []):
            dy = t.get("on") or self.datefield(s); rows = [r for r in self.sheets[s][1] if not t.get("where") or true(self.work(parse(t["where"]), s, r))]; lab = t.get("label", "")
            if t.get("in"): a, b = self.span(t["in"]); rows = [r for r in rows if self.value(s, r, dy) and a <= self.value(s, r, dy) < b]
            by = t.get("by")
            if not by:
                top = next((r for r in self.view(s) if any(r is x for x in rows)), None) if t.get("what") == "first" and t.get("of") != self.sheets[s][0]["fields"][0]["id"] else None
                out.append((lab + (": " + self.name(s, top) if top else ""), self.said(t, s, rows, dy))); continue
            if by == "month":
                for m in sorted({self.value(s, r, dy).replace(day=1) for r in rows if self.value(s, r, dy)}, reverse=True)[:12]: out.append(("%s %s %d" % (lab, C["months"].split()[m.month - 1], m.year), self.said(t, s, [r for r in rows if (self.value(s, r, dy) or D.date.min).replace(day=1) == m], dy)))
                continue
            f = self.fld(s, by); names = [self.name(f["from"], r) for r in self.view(f["from"])] if f["kind"] == "pick" else f["choices"] if f["kind"] == "choice" else sorted({self.value(s, r, by) for r in rows if self.value(s, r, by)}, key=str.lower)
            for n in names: out.append(((lab + " " + n).strip(), self.said(t, s, [r for r in rows if (self.value(s, r, by) or "").lower() == n.lower()], dy)))
        return out
    def total(self, t, s, rows, dy):
        v = self.plain(t, s, rows, dy)
        if not t.get("from"): return v
        have = take(next(f for f in self.once if f["id"] == t["from"]), self.single.get(t["from"])); return None if have is None or v is None else have - v
    def plain(self, t, s, rows, dy):
        if t["what"] == "first": top = next((r for r in self.view(s) if any(r is x for x in rows)), None); return None if top is None else self.work(parse(t["of"]), s, top)
        if t["what"] in ("perday", "perweek"):
            now = self.span("today")[0]; rows = [r for r in rows if self.value(s, r, dy) and self.value(s, r, dy) <= now]
            if not rows: return None
            return (N(len(rows)) if not t.get("of") else sum((x for x in (self.work(parse(t["of"]), s, r) for r in rows) if x is not None), N(0))) / ((now - min(self.value(s, r, dy) for r in rows)).days + 1) * (7 if t["what"] == "perweek" else 1)
        if t["what"] == "count": return N(len(rows))
        e = parse(t["of"]); v = [(r, x) for r, x in ((r, self.work(e, s, r)) for r in rows) if x is not None]; w = t["what"]
        if w == "sum": return sum((x for _, x in v), N(0))
        if not v: return None
        import functools
        if w in ("highest", "lowest"): o = sorted((x for _, x in v), key=functools.cmp_to_key(order)); return o[-1 if w == "highest" else 0]
        if w == "latest": al = self.byday(s); return max(v, key=lambda x: next(i for i, q in enumerate(al) if q is x[0]))[1]
        su = sum(x for _, x in v)
        if w == "average": return su / len(v)
        d = [x for x in (self.value(s, r, dy) for r in rows) if x]; n = (max(d) - min(d)).days if len(d) > 1 else 0; return su / n * N("365.25") / 12 if n else None
    def said(self, t, s, rows, dy): v = self.total(t, s, rows, dy); return ("not enough entries yet" if t["what"] == "permonth" else "\u2013") if v is None else show(t.get("kind", "number"), v, t.get("unit", ""), True)
    def due(self, s):
        r = (self.sheets[s][0].get("remind") or [None])[0]; return [self.text(s, x, r.get("show") or self.sheets[s][0]["fields"][0]["id"]) for x in self.view(s) if true(self.work(parse(r["when"]), s, x))] if r else []

def reckon(part, typed, book):
    v, o = {}, {r["id"]: "" for r in part["results"]}
    for f in part["inputs"]:
        try: v[f["id"]] = read(f, typed.get(f["id"], ""))
        except Bad as e: return o, str(e) if (typed.get(f["id"]) or "").strip() else None
    for r in part["results"]: x = v[r["id"]] = book.work(parse(r["value"]), None, None, v); o[r["id"]] = show(r.get("kind", "number"), x, r.get("unit", ""), True)
    return o, None

class Countdown:
    def __init__(self, now): self.now, self.whole, self.left_, self.run, self.rang, self.end = now, 0, 0, False, False, 0
    def set(self, m):
        if m <= 0 or m > 5999: return False
        self.whole = self.left_ = int((N(m) * 60).quantize(N(1), ROUND_HALF_UP)); self.run = self.rang = False; return self.whole > 0
    def start(self):
        if self.whole > 0 and not self.run: self.left_ = self.left_ if self.left_ > 0 else self.whole; self.rang = False; self.end = self.now() + self.left_; self.run = True
    left = property(lambda s: max(0, s.end - s.now()) if s.run else s.left_)
    def stop(self):
        if self.run: self.left_ = self.left; self.run = False
    def reset(self): self.run = self.rang = False; self.left_ = self.whole
    def over(self):
        if not self.run or self.left > 0: return False
        self.run, self.left_, self.rang = False, 0, True; return True
    @property
    def shown(self): import math; s = math.ceil(self.left); return "%d:%02d" % (s // 60, s % 60)

PICS = ".jpg .jpeg .png .gif .bmp .heic .webp .tif .tiff .raw .dng .cr2 .nef .arw".split()
def natural(f): return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.findall(r"\d+|\D+", f)]
def end(f): i = f.rfind("."); return f[i:] if i > 0 else ""
def plan(files, there, name, first, pics=True):
    name = name.strip()
    if not name: raise Bad("Please fill in: New name.")
    if re.search(r'[\\/:*?"<>|\x00-\x1f]', name): raise Bad('A file name can\'t contain \\ / : * ? " < > |')
    mine = sorted([f for f in files if not pics or end(f).lower() in PICS], key=lambda f: (natural(f), f))
    if not mine: raise Bad("No matching files in this folder.")
    stay, out, skipped, n = {f.lower() for f in set(there) - set(mine)}, [], [], first
    for f in mine:
        while ("%s %d%s" % (name, n, end(f))).lower() in stay: skipped.append(n); n += 1
        out.append((f, "%s %d%s" % (name, n, end(f)))); n += 1
    return out, skipped
