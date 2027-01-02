# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""starters.py: small programs people ask for again and again stand here finished and tested. A wish for exactly that is ready in seconds and needs no model at all; a wish for more changes the
finished one, so the model only writes what is different. Cause: a tiny model needed 18 minutes for a dice roller and it was bad; its repairs brought back the same wrong line three times.
The programs are in starters\\: .txt in the form a model answers in (apps.read), lists.json as descriptions for the tested core (core_way). English only: a wish in another language goes the usual way."""
import json, os, re
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "starters")
# what somebody calls it -> which one. The first hit counts
KINDS = (("dice", r"\b(?:dice|die)[ -]?(?:roll(?:er|ing)?|throw(?:er|ing)?|simulator|app|program|game)\b|\b(?:rolls?|rolling|throws?|throwing) (?:(?:a|the|some|my|one|two|three|four|five|six|\d) )?(?:virtual )?(?:dice|die)\b|^\W*(?:a |some )?(?:virtual )?dice\W*$"),
         ("stopwatch", r"\bstop[ -]?watch\b"), ("todo", r"\b(?:to[ -]?do|task)s?[ -]?(?:list|app|program|tracker|manager)?\b"), ("shopping", r"\b(?:shopping|grocery|groceries)[ -]?(?:list|app)\b"),
         ("timer", r"\b(?:countdown|kitchen|egg|cooking)?[ -]?timer\b"), ("notes", r"\bnote(?:s|[ -]?(?:pad|book|taking))?[ -]?(?:app|program)?\b"))
FILL = set("""a an the and or of for to in on my me i we you it its is that this please can could would will like want need make makes making write build create give get show have let lets do just some one small little simple basic tiny easy quick nice good cool pretty neat new
 program programs app apps application tool tools software utility windows window pc computer laptop desktop exe own home kitchen cooking everyday personal daily short virtual random where which with so thanks thank hello hi hey kryosuite which who something""".split())
OWN = {"dice": "dice die roll rolls roller rolling throw throws thrower throwing simulator game sum total number numbers sides one two three four five six", "stopwatch": "stopwatch stop watch time lap laps round rounds start reset", "todo": "to-do todo todos task tasks list lists tracker manager done tick check off",
       "shopping": "shopping grocery groceries list lists buy things food", "timer": "timer countdown egg eggs minutes minute time alarm rings beeps count down", "notes": "note notes notepad notebook taking pad book text keep save"}
OTHER = re.compile(r"(?i)\b(?:web ?site|web ?page|html|browser|phone|android|iphone|python|javascript|excel|spreadsheet)\b")


# they want it written for them, not taken from the shelf
ANEW = re.compile(r"(?i)\bfrom scratch\b|\bwrite it (?:all |completely )?(?:yourself|new|anew)\b|\b(?:without|no|not|don['\u2019]?t (?:use|take|start from|want)) (?:a |an |the |your |any )?(?:ready[ -]?made|finished|template|pre[ -]?made|built[ -]?in)\b|\b(?:your|its|the ai['\u2019]?s) own (?:code|version|design)\b")


# what it is for changes nothing in the program: "for work", "for my board game night". A number, "each", "several" or what follows with "with" and "that" does
PURPOSE = re.compile(r"(?i)\bfor (?!(?:[\w'\u2019-]+ ){0,3}?(?:\d|each|every|several|multiple|many|different|various|both|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|dozens?|up to|at (?:least|most)|(?:more|less|fewer) than|all)\b)(?:[a-z'\u2019-]+)(?: (?!with\b|that\b|which\b|and\b|where\b|so\b|without\b)[a-z'\u2019-]+){0,4}(?=\s*(?:[,.;!?]|$|with\b|that\b|which\b|and\b|where\b|so\b|without\b))")
# the finished timer rings at the end anyway
RINGS = re.compile(r"(?i)\b(?:with|and|that|which|makes?|plays?)\s+(?:(?:makes?|plays?|has|gives?)\s+)?(?:an?|the|some)?\s*(?:(?:little|loud|short|alarm|ring|ringing|beep|beeping)\s+)*(?:sounds?|noise|bell|alarm|beep|signal|tone)(?:\s+(?:at the end|in the end|at zero|when (?:it['\u2019]?s|it is|time is|the time is|time['\u2019]?s|done|finished|over|up)(?: (?:done|finished|over|up|ready))?))?(?=\s*(?:[,.;!?]|$|and\b))")


def find(words):
    """-> (which, what they want beyond it) or None"""
    w = re.sub(r"\s+", " ", str(words or "")).strip()
    if not w or len(w) > 400 or OTHER.search(w) or ANEW.search(w):
        return None
    hit = [k for k, rx in KINDS if re.search("(?i)" + rx, w)]
    if not hit or len(hit) > 1 and not {"todo", "shopping"} >= set(hit):          # two kinds in one wish: that is a program of its own
        return None
    k = "shopping" if "shopping" in hit else hit[0]; own = FILL | set(OWN[k].split())
    w = PURPOSE.sub(" ", w)
    if k == "timer":
        w = RINGS.sub(" ", w)
    rest = [x for x in re.findall(r"[\w'’-]+", w.lower()) if x.strip("'-’") not in own and x.replace("-", "") not in own]
    return k, " ".join(rest)


PLAIN = set("""each every all also always never only more less most other others another add added adding show shows showing see seen count counts counting keep keeps track save saves saved sort sorted sorts sorting field fields column columns box boxes
 button buttons when then than there their them these those what how many much often times if as at by from into out up down over under per about has have had be been being are was were not no any way back new old own same so far like able could should
 first last next different kind kinds thing things item items task tasks entry entries list""".split())


def checkable(more):
    return [w for w in dict.fromkeys(x.strip("'-\u2019") for x in more.split()) if len(w) > 2 and not w.isdigit() and w not in PLAIN]


def absent(more, d):
    """The words of the wish that stand nowhere in the finished window's words. Compared by their beginnings: "priorities" is "priority"."""
    seen = []          # only what a person can see: the description's own words ("totals", "count") stand in every program

    def walk(x, key=""):
        if isinstance(x, dict):
            [walk(v, k) for k, v in x.items() if k not in ("about", "what", "kind", "part", "value", "where", "when", "language", "icon", "color", "money")]
        elif isinstance(x, list):
            [walk(v, key) for v in x]
        elif isinstance(x, str):
            seen.append(x)
    parts = d.get("parts") or []; walk(parts)
    if any(t.get("what") == "sum" for p in parts if isinstance(p, dict) for t in p.get("totals") or [] if isinstance(t, dict)):
        seen.append("total sum")
    there = " | ".join(seen).lower()
    return [w for w in checkable(more) if w[:max(4, min(len(w) - 2, 6))] not in there]


# what is asked for most often beyond the plain list, finished and tested too: a tiny model left the price out and said it was done. (words of the wish, what it adds)
_PRICE = {"fields": [{"id": "price", "label": "Price for one", "kind": "amount", "least": 0}], "worked": [{"id": "cost", "label": "Price", "kind": "amount", "value": "if(isempty(many), price, price * many)"}],
          "totals": [{"label": "Total", "what": "sum", "of": "cost", "kind": "amount"}, {"label": "Still to pay", "what": "sum", "of": "cost", "where": "not got", "kind": "amount"}]}
_PRIO = {"fields": [{"id": "priority", "label": "Priority", "kind": "choice", "choices": ["high", "normal", "low"], "start": "normal"}], "filter": ["priority"]}
_KIND = {"fields": [{"id": "category", "label": "Category", "kind": "text", "keep": True}]}
EXTRAS = {"shopping": ((r"prices?|priced|costs?|totals?|sum|amounts?", _PRICE), (r"shops?|stores?|supermarkets?", {"fields": [{"id": "shop", "label": "Shop", "kind": "text", "keep": True}]}), (r"categor(?:y|ies)", _KIND)),
          "todo": ((r"priorit(?:y|ies)|high|normal|medium|low|importan(?:t|ce)", _PRIO), (r"due|deadlines?|dates?|until", {}), (r"categor(?:y|ies)", _KIND)), "notes": ((r"categor(?:y|ies)|tags?", _KIND), (r"dates?|search(?:able|ing)?", {}))}
NOISE = set("each every all also their them they thing things item items task tasks entry entries".split())


def extras(which, more):
    """-> (what to add, the words of the wish that are then still open)"""
    add, left = [], []
    for w in more.split():
        hit = next((x for rx, x in EXTRAS.get(which, ()) if re.fullmatch(rx, w.strip("'-\u2019"))), None)
        if hit is None:
            left.append(w)
        elif hit not in add:
            add.append(hit)
    return add, "" if add and all(w in NOISE for w in left) else " ".join(left)


def load(which, apps, way, add=()):
    """The finished program as the maker knows it: {"name", "xaml", "code", "steps", "again", ...}"""
    f = os.path.join(HERE, which + ".txt")
    if os.path.isfile(f):
        with open(f, encoding="utf-8") as x:
            p = apps.read(x.read())
        p.pop("_fixed", None); p.pop("_lost", None); return p
    with open(os.path.join(HERE, "lists.json"), encoding="utf-8") as x:
        d = json.load(x)[which]
    for a in add:
        for k, v in a.items():          # new boxes stand before the tick at the end
            l = d["parts"][0].setdefault(k, []); at = next((i for i, f in enumerate(l) if k == "fields" and f.get("kind") == "yesno"), len(l)); l[at:at] = json.loads(json.dumps(v))
    d, bad = way.describe.check(d)
    if bad:
        raise ValueError("; ".join(bad))
    p = way.window.make(d); p.pop("describe", None); return p


def make(apps, way, words, model, stop, tell, log, work, save, check=None):
    """-> the same answer as apps.make(), or None: then the usual way does it. Nothing extra wanted: built, tried out, ready. Something extra: the model changes the finished one; when that doesn't get right, they get the finished one and hear what is not in it."""
    got = find(words)
    if not got:
        return None
    which, more = got; add, more = extras(which, more); tell("starting from a finished program"); p = load(which, apps, way, add); p["name"] = apps.safe_name(p["name"]); p["id"] = apps.new_id(p["name"]); p["keep"] = False; d = os.path.join(work, "starter"); os.makedirs(d, exist_ok=True)
    tell("building it"); exe, bad = apps.build(p, d)
    if not exe:          # never the model's fault
        log(event="starter_broken", which=which, faults=bad[:4]); return None
    tell("opening it and trying it out"); r = apps.try_out(exe, p["steps"], p["again"], d, stop=stop); rank = apps.rank(r); log(event="starter", which=which, more=more[:200], rank=rank, faults=(r.get("faults") or [])[:6], tester=str(r.get("tester") or "")[:200])
    if r.get("tester") or rank >= 20:
        return None
    r["kept"], r["aged"] = bool(p["again"]), False; base = {"ok": True, "p": p, "exe": exe, "result": r, "folder": work, "rank": rank}
    save(p, r.get("faults") or [])
    if not more:
        p["missing"] = []; base.update(ready_made=True, from_start=origin(apps, p, p)); return base
    tell("putting in what you asked for"); g = apps.make(words, model, stop, tell, p, log, tempfile_in(work), None, save, "", "", check, True)
    now, was = way.of(g.get("p")), way.of(p)
    if g.get("ok") and not apps.same(g["p"], p) and not (now and was and way.as_before(now, was, words)):          # a new label alone isn't what they asked for
        gone = absent(more, now) if now else []          # a tiny model changes something else and says it is done: the words of the wish are looked for in what it made
        if not gone and not checkable(more): gone = [more[:80]]          # nothing in the wish that could be looked up ("count how often"): said, never just "done"
        if gone and not g["p"].get("missing"):
            g["p"]["untried"] = list(dict.fromkeys((g["p"].get("untried") or []) + gone))[:4]; log(event="starter_words", gone=gone)
        g.update(folder=work, from_start=origin(apps, p, g["p"])); return g
    log(event="starter_as_it_is", why=str(g.get("why"))[:100]); save(p, r.get("faults") or []); p["missing"] = ["what you asked for beyond that: " + re.sub(r"\s+", " ", words).strip()[:160]]; base.update(starter=True, from_start=origin(apps, p, p)); return base


def origin(apps, was, now):
    """One plain sentence for the end of the answer: where the program comes from, and what the AI changed in it. Read from both programs, never from what the model says."""
    if apps.same(was, now):
        return "This is one of KryoSuite\u2019s ready-made, tested programs; the AI changed nothing in it. For one of its own, say \u201cwrite it from scratch\u201d."
    parts = lambda p: [x.strip() for x in re.split(r"[;:,.]\s|[;:,.]$", apps.built(p)) if x.strip()]
    a, b = parts(was), parts(now); new = [x for x in dict.fromkeys(b) if x not in a][:6]; off = [x for x in dict.fromkeys(a) if x not in b][:6]; q = lambda l: ", ".join("\u201c%s\u201d" % x[:50] for x in l)
    return "It started from one of KryoSuite\u2019s ready-made, tested programs, and the AI changed it: " + ("; ".join(x for x in ("new: " + q(new) if new else "", "gone: " + q(off) if off else "") if x) or "how it works, not what you see") + "."


def tempfile_in(work):
    import tempfile
    return tempfile.mkdtemp(prefix="more-", dir=work)
