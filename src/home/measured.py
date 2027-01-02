# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""measured.py (X2 and the base of P29) - what was really measured, one row per tested combination.
results.json beside this file comes with KryoSuite (our tests). data\\results.jsonl is this PC's own; it never leaves the PC.
Form of a row: docs/results-form.md. No prompts, no answers, no paths. A row that isn't right is left out, never repaired by guessing."""
import json, os, re, threading, time

K = None
LOCK = threading.Lock()
FLOOR, SAME, OUT = 20, 5, 10            # words parts a second that are enough; percent of quality that count as the same; percent that are out
WORDS = {"facts": "knowledge questions", "sums": "sums", "tools": "tool jobs", "programs": "programs", "pictures": "pictures"}


def start(k):
    global K
    K = k


def own_file():
    return os.path.join(K.DATA, "results.jsonl")


def _num(v, low, high):
    return v is None or isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high


def right(r):
    """Is this a row we can use?"""
    try:
        if not re.fullmatch(r"[\w.\-]{3,120}", r["id"]) or not re.fullmatch(r"\d{4}-\d\d-\d\d", r["date"]) or r["source"] not in ("measured here", "reported by others"):
            return False
        if not re.fullmatch(r"[^\\/:]+\.gguf", r["model"]["files"][0]["file"], re.I) or not r["engine"]["name"]:
            return False
        if re.search(r"[A-Za-z]:[\\/]|\\\\", json.dumps(r).replace("\\\\", "\\")):       # no paths
            return False
        q = r.get("quality") or {}
        return (all(isinstance(s, dict) and all(_num(v, 0, 1e6) for v in s.values()) for s in (r.get("speed") or {}).values())
                and all(_num(q.get(k), 0, 1e6) and (q.get(k) is None or 0 < (q.get("of") or {}).get(k, 0) >= q[k]) for k in WORDS) and _num(r.get("loss_percent"), -100, 100))
    except (KeyError, IndexError, TypeError, AttributeError, ValueError):
        return False


def rows():
    """All good rows, this PC's own first; the same id counts once."""
    out = {}
    try:
        with open(own_file(), encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if right(r):
                    out[r["id"]] = dict(r, own=True)
    except (OSError, ValueError, AttributeError):
        pass
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), encoding="utf-8-sig") as f:
            for r in json.load(f)["rows"]:
                if right(r):
                    out.setdefault(r["id"], dict(r, own=False))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return list(out.values())


def add(row):
    """Keeps a result of this PC. True = kept."""
    if not right(row):
        return False
    with LOCK:
        with open(own_file(), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return True


def quality(r):
    """Percent right over everything that was counted, None = never counted. Only the kinds in both rows can be compared: see best()."""
    q = r.get("quality") or {}
    return {k: 100 * q[k] / q["of"][k] for k in WORDS if q.get(k) is not None}


def pace(r):
    """Writing with a long text in front, else the shortest one that was measured."""
    s = r.get("speed") or {}
    return next((s[k]["write_tps"] for k in ("100k", "40k", "2k") if (s.get(k) or {}).get("write_tps")), None)


def best(files, all_rows=None):
    """files = the model files that suit this PC (the setup's rules say which). -> the row of the one our measurements put first, None = nothing was measured for two of them.
    Up to 5 % less quality counts as the same, more than 10 % is out, between them it only wins when the better one is too slow. Among the same: the quicker one."""
    names = {os.path.basename(f).lower() for f in files}
    rs = [r for r in (rows() if all_rows is None else all_rows) if r["model"]["files"][0]["file"].lower() in names and quality(r) and r.get("verdict") != "worse"]
    if len({r["model"]["files"][0]["file"].lower() for r in rs}) < 2:
        return None
    kinds = set.intersection(*(set(quality(r)) for r in rs))
    if not kinds:
        return None
    score = {id(r): sum(quality(r)[k] for k in kinds) / len(kinds) for r in rs}
    top = max(score.values()); less = lambda r: 100 * (top - score[id(r)]) / top if top else 0
    rs = [r for r in rs if less(r) <= OUT]
    quick = lambda r: (pace(r) or 0) >= FLOOR
    good = [r for r in rs if less(r) <= SAME]
    use = [r for r in good if quick(r)] or [r for r in rs if quick(r)] or good
    return max(use, key=lambda r: (pace(r) or 0, score[id(r)]))


def specialist(kind, now, files, all_rows=None):
    """0.2.24 (F1): is one of these files measured clearly better than the one in use at one kind of work ("programs", "sums")? -> its row or None. Only our own measurements with at least 20 questions decide;
    it must be more than 5 % better, quick enough, and as good with tools as a step of a job needs. The one in use must have been measured at the same kind, or it would be a guess."""
    base = lambda f: os.path.basename(f or "").lower()
    names, rs = {base(f) for f in files} - {base(now)}, rows() if all_rows is None else all_rows
    def done(r, k):
        q = r.get("quality") or {}
        return 100 * q[k] / q["of"][k] if q.get(k) is not None and q["of"][k] >= 20 else None
    file = lambda r: r["model"]["files"][0]["file"].lower()
    mine = [done(r, kind) for r in rs if file(r) == base(now) and r["source"] == "measured here" and done(r, kind) is not None]
    if not mine:
        return None
    good = [r for r in rs if file(r) in names and r["source"] == "measured here" and r.get("verdict") != "worse" and (pace(r) or 0) >= FLOOR and done(r, kind) is not None
            and done(r, kind) > max(mine) * (1 + SAME / 100) and (done(r, "tools") or 0) >= 90]
    return max(good, key=lambda r: (done(r, kind), pace(r)), default=None)


def saves(kind, now, r, secs, all_rows=None):
    """Seconds the person saves when a step that usually takes secs is done by r instead of the model in use: less to do over, and the difference in writing speed. Loading isn't in it."""
    base = os.path.basename(now or "").lower()
    mine = [x for x in (rows() if all_rows is None else all_rows) if x["model"]["files"][0]["file"].lower() == base and x["source"] == "measured here" and quality(x).get(kind) is not None and pace(x)]
    if not mine or not pace(r) or not secs:
        return 0
    old = max(mine, key=lambda x: quality(x)[kind])
    return secs * ((quality(r)[kind] - quality(old)[kind]) / 100 + 1 - pace(old) / pace(r))


def about(file):
    """One line for the model's card, '' = not tested. It says when, and that another PC has another speed: so no speed of ours is named."""
    rs = sorted((r for r in rows() if r["model"]["files"][0]["file"].lower() == os.path.basename(file or "").lower() and quality(r)), key=lambda r: (r["own"], r["date"]))
    if not rs:
        return ""
    r = rs[-1]; q = r["quality"]
    day = time.strptime(r["date"], "%Y-%m-%d")
    return ", ".join("%d of %d %s" % (q[k], q["of"][k], WORDS[k]) for k in WORDS if q.get(k) is not None) + " right (%s, %d %s)" % ("this PC" if r["own"] else "our test", day.tm_mday, time.strftime("%b %Y", day))
