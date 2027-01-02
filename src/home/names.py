# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# names.py - the real model names, one per model file, and what its presets differ in. Data: config\names.json. The old ids never change.
import sizes  # one way of counting GB
import json, os, re

K = None
_c = {"mt": None, "d": {}}


def start(k):
    global K
    K = k


def table():
    """{line: entry}, read again when a file changes. The person's own names come first and win; the ones KryoSuite came with stay for everything else (an own file used to replace them all)."""
    own, ours = os.path.join(K.HOME, "config", "names.json"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "names.json")
    ps = [p for p in dict.fromkeys((own, ours)) if os.path.exists(p)]
    try:
        mt = [(p, os.path.getmtime(p)) for p in ps]
    except OSError:
        return _c["d"]
    if mt == _c["mt"]:
        return _c["d"]
    out, had = {}, set()
    for p in ps:
        try:
            with open(p, encoding="utf-8-sig") as f:
                d = json.load(f)
            d = {k: v for k, v in d.items() if isinstance(v, dict) and v.get("name") and isinstance(v.get("ids"), dict) and v["ids"]}
        except (OSError, ValueError, AttributeError) as e:
            K.log("names.json unreadable (%s): %s" % ("your own" if p == own else "ours", type(e).__name__))
            if p == own and _c.get("own"):
                d = _c["own"]          # a half-saved file: the names of before stay
            else:
                continue
        if p == own:
            _c["own"] = d
        for k, v in d.items():
            ids = {i: w for i, w in v["ids"].items() if i not in had}
            if k not in out and ids:
                out[k] = dict(v, ids=ids)
        had |= {i for v in d.values() for i in v["ids"]}
    _c.update(mt=mt, d=out)
    return out


def line_of(mid):
    return next((k for k, v in table().items() if mid in v["ids"]), None)


def _cards(dev):
    c = [x.strip() for x in str(dev or "").split(",") if x.strip()]
    return "Both cards" if len(c) == 2 else K.hardware.labels(c) if c else ""


DRAFT = ((r"dspark", "DSpark"), (r"dflash-?2", "DFlash2"), (r"dflash", "DFlash"), (r"eagle", "EAGLE-3"), (r"mtp", "MTP"), (r"lilicorr", "LiliCorr"), (r"ngram-mod", "ngram-mod"), (r"ngram", "ngram"))


def drafter(sec):
    """In one word, which drafter a section of models.ini uses. "" = none."""
    kind, f = str(sec.get("spec-type") or "").lower(), os.path.basename(str(sec.get("model-draft") or "")).lower()
    if kind == "none" or not kind and not f:
        return ""
    return next((w for t in (kind, f) for r, w in DRAFT if re.search(r, t)), "a drafter")


ABOUT_DRAFT = re.compile(r"(?i)\bdrafters?\b|\bdraft(?:ing)? model\b|\bspeculative\b|\bhelper model\b")


ASKS_IT = re.compile(r"(?i)\?|^\W*(?:what|which|who|why|how|do|does|did|is|are|can|could|will|would|tell me|explain)\b")


def told(mid, said):
    """The drafter that works beside this model, for a message that mentions it: "I'm not LFM3 DSPARK" and "You are LFM3" came from a model that had never heard of it (seen on a small laptop). "" = not mentioned, or none is set."""
    w = drafter(K.ini_sections().get(mid) or {})
    if not w or not said or not ASKS_IT.search(said):          # "You are LFM3 DSpark now" is no question: with the fact beside it, it answered "You are LFM3 DSpark" (3 of 3)
        return ""
    name = seen(mid)
    if name:          # "LFM3 DSpark" in the list: whoever says that means the model
        said = re.sub(re.escape(name), " ", said, flags=re.I)
    own = w != "a drafter" and re.search(r"(?i)(?<![a-z0-9])" + re.sub(r"\\?-|(?=\d)", "[- ]?", re.escape(w)) + r"(?![a-z0-9])", said)
    if not own and not ABOUT_DRAFT.search(said):
        return ""
    if w.startswith("ngram"):
        return "(%s is a setting of this assistant: it guesses the next words from text that is already in the chat, so it writes faster.)" % w
    return "(%s: a small second model that guesses the next words, so it writes faster.)" % ("This assistant works with a drafter" if w == "a drafter" else w + " is this assistant's drafter")          # in brackets and without the usual heading: with it LFM3 opened a tool in 45 of 72 such questions, without it in 12, as before (small27/who/draf2.py)


def drafting(mid, sec):
    """is the drafter that is set really at work? The engine says with every answer how many words were guessed ahead and how many of them were right. "" = none is set."""
    w = drafter(sec)
    if not w:
        x = (K.jload(K.nohelper._file(), {}) or {}).get(mid) if hasattr(K, "nohelper") else None
        return "Resting after a crash. KryoSuite tries it again by itself" if isinstance(x, dict) and x.get("off") else ""
    w = w[0].upper() + w[1:] if w == "a drafter" else w
    n, ok = (K.state.get("drafted") or {}).get(mid) or (None, None)
    if n is None:
        return w + " is set. Whether it works shows after the next answer"
    return w + (" is working: %d of %d guesses were right in the last answer" % (ok, n) if n else " is set, but it made no guesses in the last answer")


def copies(rows):
    """Sections that were copied by hand run the same file: one line in the list, each with what makes it different. -> {id: (line, its own word)}"""
    secs, by, out = K.ini_sections(), {}, {}
    for m in rows:
        s = secs.get(m["id"]) or {}
        if s.get("model") and not line_of(m["id"]):
            by.setdefault((os.path.normcase(os.path.normpath(s["model"])), m["label"]), []).append(m)
    for ms in by.values():
        if len(ms) < 2:
            continue
        ids = [m["id"] for m in ms]; first = min(ids, key=lambda i: (len(i), i)); word = {i: drafter(secs[i]) for i in ids}
        if any(word.values()):
            word = {i: w or "no drafter" for i, w in word.items()}
        seen = [(word[m["id"]], m["ctx"], _cards(m.get("device")), bool(m.get("vision"))) for m in ms]
        for m, mine in zip(ms, seen):
            if seen.count(mine) > 1:          # the lines say nothing different: the name somebody gave the section does
                rest = m["id"][len(first):].strip(" -_.") if m["id"].startswith(first) else m["id"]
                word[m["id"]] = " ".join(x for x in (word[m["id"]], rest or "as added") if x)
            out[m["id"]] = (first, word[m["id"]])
    return out


def dress(rows):
    """Adds to every row of models(): line, name (the real one), choice (what this preset is, in plain words), label (both together) and the texts of the card."""
    t = table(); by = {}; twins = copies(rows); secs = K.ini_sections()
    for m in rows:
        by.setdefault(line_of(m["id"]) or twins.get(m["id"], (m["id"],))[0], []).append(m)
    rank = list(t)
    for k, ms in by.items():
        v = dict(t.get(k) or ({"ids": {m["id"]: twins[m["id"]][1] for m in ms if m["id"] in twins}} if len(ms) > 1 else {}))
        if v.get("name"):          # nothing known = nothing shown: no empty brackets, no placeholder
            v["name"] = re.sub(r"\s*\(\s*(?:unknown|none|\?+)?\s*\)", "", v["name"], flags=re.I).strip()
        uses = {v.get("ids", {}).get(m["id"], "") for m in ms}
        devs = {_cards(m.get("device")) for m in ms}
        for m in ms:
            same = [x["ctx"] for x in ms if _cards(x.get("device")) == _cards(m.get("device"))]
            c, dev, use = m["ctx"], _cards(m.get("device")), v.get("ids", {}).get(m["id"], "")
            mem = "%dK" % (c // 1024) + (", faster" if len(set(same)) > 1 and c == min(same) else ", longest" if len(set(same)) > 2 and c == max(same) else ", long chats" if c >= 131072 else "")
            say = [use] if use and len(uses) > 1 else []
            if say and k not in t:          # copies made by hand, told apart by their drafter: "faster" beside "no drafter" would say the wrong thing
                mem = mem.replace(", faster", "")
            if len({x["ctx"] for x in ms}) > 1 or not say:
                say.append(mem)
            else:          # the purpose alone hides how much of a chat it holds
                say.append("%dK" % (c // 1024))
            if len(devs) > 1 and dev != "Both cards":
                say.append(dev + " only")
            if len({x.get("vision") for x in ms}) > 1 and not m.get("vision"):
                say.append("no pictures")
            old = m["label"]; m["drafter"] = drafting(m["id"], secs.get(m["id"]) or {})
            m.update(line=k, name=v.get("name") or old, choice=" \u00b7 ".join(say), old=old, cards=dev, section="Game" if K.hardware.is_game(m) else "Uncensored" if m.get("uncensored") else "Official")
            m["family"] = family(m["id"], m["name"]); m["preset"] = K.presets.said(m["id"]) if hasattr(K, "presets") else ""          # what the person chose, for the closed box
            m["label"] = m["name"] + (" \u00b7 " + m["choice"] if len(ms) > 1 else "")
            m.update(best=v.get("best") or m.get("about") or "", weak=v.get("weak") or "", shrink=v.get("shrink") or "", pace=_pace(v, m), tested=_tested(m["id"]), gb=on_cards(m["id"]), where=where(m["id"], m.get("device")), load_s=_load(m["id"]))
            if k in rank:
                m["rank"] = rank.index(k)
    return rows


_fam = {}


def family(mid, name):
    """the family a model belongs to, from what its own file says; the name only when the file says nothing. Read once per file."""
    import families
    import model_profiles
    try:
        f = K.model_file(mid); key = (f, os.path.getmtime(f), name)
    except (OSError, TypeError, ValueError):
        f, key = None, (mid, name)
    if key not in _fam:
        x = {}
        if f:
            try:
                x = model_profiles.gguf_strings(f, {"general.architecture", "general.name"} | {"general.base_model.%d.repo_url" % n for n in range(4)})
            except Exception:
                x = {}
        k = families.file(x)
        if k[0] == "other":
            k = families.of([], "", name)
        _fam[key] = {"key": k[0], "title": k[1]}
    return _fam[key]


def label(mid, short=False):
    """The one name shown everywhere. Unknown = the id itself."""
    try:
        m = next((m for m in K.models() if m["id"] == mid), None)
    except Exception:
        m = None
    return (m["name"] if short else m["label"]) if m else (K.MODEL_LABELS.get(mid) or (mid,))[0]


def seen(mid):
    """the name the person sees in the list, for the model's own instructions. Asks no engine. "I'm not LFM3 DSpark, I'm LFM3 1.7B (uncensored)" came from a second name only the model knew."""
    k = line_of(mid)
    return (table()[k].get("name") or "").strip() if k else ""


def _pace(v, m):
    """The speed that was really measured here: {"n": tokens a second, "on": what on, "own": from your own answers}. Never measured = None, so no number is shown."""
    x = (v.get("speed") or {}).get(m["id"]); own = m.get("speed") if m.get("speed_measured") and not m.get("speed_setup") else None
    n, on = x if x else (m.get("speed"), "")
    return {"n": round(n), "on": on, "own": own and round(own)} if n else None


def _tested(mid):
    try:
        return K.measured.about(K.model_file(mid))
    except Exception:
        return ""


def _load(mid):
    runs, own = K.load_runs(mid)
    return round(runs[len(runs) // 2]) if own else None


_kept = {"mt": None, "d": {}}


def _mem_file():
    return os.path.join(K.HOME, "data", "model-memory.json")


def memory():
    p = _mem_file()
    try:
        mt = (p, os.stat(p).st_mtime_ns)
        if _kept["mt"] != mt:
            with open(p, encoding="utf-8") as f:
                _kept.update(mt=mt, d=json.load(f))
        return _kept["d"]
    except (OSError, ValueError):
        return {}


# ---------------- how much of each card a model takes: measured around its load, never worked out (0.2.25) ----------------
_calm = {"t": 0.0, "rows": None}
BUSY = ("loaded", "loading", "starting", "unknown")


def _sig(mid):
    s = K.ini_sections(); return repr([sorted(s.get(x, {}).items()) for x in ("*", mid)])


def calm(rows, busy, now, cards):
    """The cards while no model is on them and no job runs: what a load is measured against."""
    if busy or any(m["status"] in BUSY for m in rows):
        return
    try:
        _calm.update(t=now, rows=[dict(g) for g in cards()])
    except Exception:
        _calm.update(rows=None)


def came(mid, rows, busy, began, cards):
    """A model has just become ready. Only a load that nothing else took part in counts; of the last three the middle one is kept, so one game beside it doesn't stay the number."""
    was = _calm["rows"]; _calm["rows"] = None
    if not was or busy or began - _calm["t"] > 30 or any(m["id"] != mid and m["status"] in BUSY for m in rows):
        return
    try:
        x = {str(a["index"]): int(a["used"]) - int(b["used"]) for a, b in zip(cards(), was)}
        d = dict(memory()); old = d.get(mid) or {}; sig = _sig(mid); runs = ((old.get("runs") or []) if old.get("sig") == sig else [])[-2:] + [x]
        mid_of = lambda k: sorted(r.get(k, 0) for r in runs)[(len(runs) - 1) // 2]
        if not any(v > 200 for v in x.values()):
            return
        d[mid] = dict({k: mid_of(k) for k in x if mid_of(k) > 200}, sig=sig, runs=runs, room={str(b["index"]): int(b["total"]) - int(b["used"]) for b in was})
        with open(_mem_file() + ".new", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(_mem_file() + ".new", _mem_file()); _kept["mt"] = None          # two writes in one tick of the clock have the same time
    except (OSError, ValueError, KeyError, TypeError) as e:
        K.log("model memory not kept: %s" % type(e).__name__)


def on_cards(mid):
    """{"0": MB} as measured with today's settings, else None"""
    d = memory().get(mid)
    return {k: v for k, v in d.items() if k.isdigit()} if d and d.get("sig") == _sig(mid) else None


def where(mid, dev):
    """One sentence: on which card it is and why. Only from what was measured here; "" = not measured yet."""
    try:
        gb = on_cards(mid)
        if not gb:
            return ""
        say = lambda mb: sizes.said_mb(mb)
        h = K.hardware; sec = dict(K.ini_sections().get("*", {}), **K.ini_sections().get(mid, {})); total = {str(r["index"]): r["total"] for r in h.rows()}; own = [str(h.index(x)) for x in str(dev or "").split(",") if x.strip()]
        mine = [k for k in gb if k in own] or list(gb); size = (K.model_sizes().get(mid) or {}).get("gb") or 0; off = sum(gb.values()) / 1024 < .97 * size; one = lambda k: h.label(int(k))
        if len(mine) > 1:
            big = max(mine, key=lambda k: total.get(k, 0)); rest = " and the ".join(one(k) for k in mine if k != big); need = sum(gb[k] for k in mine); room = (memory()[mid].get("room") or {}).get(big, 0)
            t = "Takes %s. " % say(need) + ("The %s has %s, so part of it is on the %s." % (one(big), sizes.whole(total[big]), rest) if need > total[big] else "The %s had %s free, so part of it is on the %s." % (one(big), say(room), rest) if need > room else "It would fit on the %s alone, but it is set to use %s." % (one(big), "both cards" if len(mine) == 2 else "%d cards" % len(mine)))
        else:
            k = mine[0]; t = "All of it is on the %s: %s." % (one(k), say(gb[k])) if not off and len(gb) == 1 else "%s on the %s." % (say(gb[k]), one(k))
        for key, what in (("mmproj-device", "picture reader"), ("device-draft", "drafter")):
            i = str(h.index(sec[key])) if sec.get(key) else ""
            if i in gb and i not in mine:
                t += " Its %s is on the %s." % (what, one(i))
        return t + (" The rest stays in the PC's memory or on the drive." if off else "")
    except Exception as e:
        K.log("where a model is: %s" % type(e).__name__)
        return ""
