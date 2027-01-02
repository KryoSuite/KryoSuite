# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""drafters_net.py - looks online for a drafter that fits a model, and fetches one. Only on the person's own click, and only the model's name leaves this PC.
What a file is comes from its own first megabytes (drafters.py judges it exactly like one on this PC), never from its name. Fetched files lie in one folder of their own, so they can be taken away again; nothing else is ever removed."""
import hashlib, os, re, shutil, threading, time

import drafters

K = None
FOLDER, WORDS, MOST = "drafters", ("dflash", "dspark", "eagle3", "drafter"), 12          # MOST: pages looked into, so a search ends within a minute
LOOKS, JOB, _mx = {}, {}, threading.Lock()          # model -> {"state", "rows", "t", "say"}; the one file on its way
_stop = threading.Event()


def _more():
    import more
    return more


def folder():
    return os.path.join(K.shelf.models_dir(), FOLDER)


def origins(f, hub, up=3):
    """The model itself and what it was made from, as the site names them, nearest first."""
    out, now = [], sorted(drafters.made_for(f))
    while now and up:
        new = []
        for i in now:
            if i not in out:
                out.append(i)
                try:
                    b = ((hub("models/" + i).get("cardData") or {}).get("base_model")) or []
                except Exception:
                    b = []
                new += [x.lower() for x in ([b] if isinstance(b, str) else b) if isinstance(x, str) and re.fullmatch(r"[\w.-]+/[\w.-]+", x)]
        now, up = new, up - 1
    return out


def _learn(ours, roots):
    """A changed copy of a changed copy names only the last step in its file. What the site says about the steps before is kept, so the look-up on this PC knows it without internet."""
    if len(ours) == 1 and len(roots) > 1:
        d = K.jload(drafters._kin_file(), {}); d = d if isinstance(d, dict) else {}; d[next(iter(ours))] = roots[1:]; K.jsave(drafters._kin_file(), d)


def find(model, m, hub, peek, tell=lambda t: None):
    """-> rows of files online that fit this model. m = drafters.facts(model)."""
    import gguf
    roots = origins(m, hub); _learn(drafters.made_for(m), roots); names = list(dict.fromkeys(r.split("/")[1] for r in roots)) or [re.sub(r"(?i)[-_.](?:i1-)?(?:iq|q|bf|f)\d\w*$", "", os.path.splitext(os.path.basename(model))[0])]
    if not roots:          # no origin in the file: "Name-2B-changed-again" is asked for as "Name-2B", too
        s = re.match(r"(.*?[-_.]\d+(?:\.\d+)?[BbMm])(?=[-_.]|$)", names[0]); names += [s[1]] if s and s[1] != names[0] else []
    pages, asked, broken = {}, 0, None
    for q in [dict(filter=["gguf", "base_model:" + r]) for r in roots] + [dict(search=n + " " + w, filter="gguf") for n in names for w in WORDS]:
        try:
            asked += 1
            for r in hub("models", sort="downloads", direction="-1", limit="60", **q):
                if isinstance(r, dict) and re.fullmatch(r"[\w.-]+/[\w.-]+", str(r.get("id") or "")):
                    pages.setdefault(r["id"], r)
        except Exception as e:
            broken = e
    if broken and not pages:
        raise broken
    looks = sorted((i for i in pages if gguf.DRAFTER.search(i.split("/")[1] + "-") or "search" in pages[i]), key=lambda i: -(pages[i].get("downloads") or 0))[:MOST]; out = []
    for n, i in enumerate(looks):
        tell("Looking into %d of %d" % (n + 1, len(looks)))
        try:
            d = hub("models/" + i, blobs="true")
        except Exception:
            continue
        sha = str(d.get("sha") or ""); files = []
        for s in d.get("siblings") or []:
            p, size, h = str(s.get("rfilename") or ""), s.get("size") or 0, (s.get("lfs") or {}).get("sha256")
            if p.lower().endswith(".gguf") and h and 0 < size <= m["_bytes"] and re.fullmatch(r"[\w./+-]+", p) and ".." not in p and not re.search(r"(?i)-\d{5}-of-\d{5}|imatrix|mmproj", p):
                files.append((size, p, h))
        if not files or not re.fullmatch(r"[0-9a-f]{40}", sha):
            continue
        files.sort(); url = lambda p: _more().HUB + "/%s/resolve/%s/%s" % (i, sha, p); kinds = {}
        for size, p, h in files:          # the sizes of one drafter say the same about themselves: one of each sort is enough
            sort = re.sub(r"(?i)[-_.](?:i1-)?(?:iq|q|bf|f)\d\w*(?=\.gguf$)", "", p)
            if sort not in kinds:
                if len(kinds) >= 4:
                    continue
                x = peek(url(p), size); f = x and {**x["facts"], "_bytes": size}; w = drafters.kind(f) if f else ""; kinds[sort] = (w, *(drafters.fits(m, f) if w else ("", "")))
            w, how, why = kinds[sort]
            if how:
                lic = _more().licence(d)
                out.append({"id": hashlib.sha256((i + "/" + p).encode()).hexdigest()[:12], "repo": i, "file": p.rsplit("/", 1)[-1], "url": url(p), "bytes": size, "mb": round(size / 2 ** 20), "sha256": h, "kind": w, "word": drafters.WORDS[w], "sure": how == "made", "why": why, "license": lic, "note": _more().special(lic, True), "page": _more().HUB + "/" + i})
    return sorted(out, key=lambda r: (not r["sure"], r["mb"], r["repo"]))[:20]


def _have(r):
    p = os.path.join(folder(), r["repo"].replace("/", "__"), r["file"])
    return os.path.isfile(p) and os.path.getsize(p) == r["bytes"]


def _look(mid, path):
    L = LOOKS[mid]
    try:
        m = drafters.facts(path)
        if not m:
            raise OSError("unreadable")
        rows = find(path, m, _more().hub, _more().peek, lambda t: L.update(say=t))
        for r in rows:
            r["room"] = K.inuse.room_for(mid, r["mb"])
        L.update(state="done", rows=rows, say="" if rows else "Nothing that fits this model was found online today.")
    except Exception as e:
        K.log("drafters online: " + type(e).__name__); L.update(state="done", rows=[], say=str(e) if type(e).__name__ in ("Fail", "Offline") else "The search didn\u2019t work. Try again in a few minutes.")
    L["t"] = time.time()


def look(mid, path):
    with _mx:
        if (LOOKS.get(mid) or {}).get("state") != "looking":
            LOOKS[mid] = {"state": "looking", "rows": [], "say": "Searching on huggingface.co", "t": time.time()}; threading.Thread(target=_look, args=(mid, path), daemon=True).start()
    return ""


def fetch(mid, key):
    r = next((r for r in (LOOKS.get(mid) or {}).get("rows") or [] if r["id"] == key), None)
    if not r:
        return "That file isn\u2019t in the list any more. Search again."
    with _mx:
        if JOB.get("state") == "running":
            return "One drafter is already on its way. It comes first."
        os.makedirs(folder(), exist_ok=True)
        if shutil.disk_usage(folder()).free < r["bytes"] + (1 << 30):
            return "There isn\u2019t enough room on the drive of your models."
        _stop.clear(); JOB.clear(); JOB.update(state="running", model=mid, id=key, name=r["file"], done=0, bytes=r["bytes"], say="")
    threading.Thread(target=_fetch, args=(r,), daemon=True).start()
    return ""


def _fetch(r):
    import get
    to = os.path.join(folder(), r["repo"].replace("/", "__"))
    try:
        p = get.fetch({k: r[k] for k in ("file", "bytes", "sha256", "url")}, to, lambda n: JOB.update(done=n), _stop.is_set, word=lambda t: JOB.update(say=t or ""))
        if drafters.kind(drafters.facts(p)) != r["kind"]:          # it said something else online than it is
            os.remove(p); raise OSError("another file")
        JOB.update(state="done", say="It is here. \u201cCalibrate now\u201d tries it on this PC and keeps it only if answers finish sooner.")
    except get.Stop:
        JOB.update(state="stopped", say="Stopped. What has arrived is kept: a new click goes on from there.")
    except Exception as e:
        K.log("drafter not fetched: " + type(e).__name__); JOB.update(state="failed", say=str(e) if isinstance(e, get.Fail) else "The download didn\u2019t work. Nothing was changed.")


def stop():
    _stop.set()
    return ""


def ours(path):
    """Did KryoSuite fetch it? Only these can be removed here."""
    try:
        a, b = (os.path.normcase(os.path.realpath(x)) for x in (path, folder()))
        return os.path.dirname(os.path.dirname(a)) == b and a.endswith(".gguf")
    except (OSError, ValueError):
        return False


def remove(path):
    if not ours(path) or not os.path.isfile(path):
        return "KryoSuite removes only drafters it fetched itself."
    same = os.path.normcase(os.path.realpath(path))
    if any(s.get("model-draft") and os.path.normcase(os.path.realpath(s["model-draft"])) == same for s in K.ini_sections().values()):
        return "A model uses this drafter right now. First click \u201cGo back to the old settings\u201d there."
    try:
        os.remove(path); d = os.path.dirname(path)
        if not os.listdir(d):
            os.rmdir(d)
    except OSError:
        return "The file is still in use. Try again in a moment."
    return ""


def view(mid):
    L = LOOKS.get(mid) or {}
    return {"state": L.get("state", ""), "say": L.get("say", ""), "rows": [{**{k: r[k] for k in ("id", "repo", "file", "mb", "word", "sure", "why", "license", "note", "page", "room")}, "have": _have(r)} for r in L.get("rows") or []], "job": {k: JOB[k] for k in ("state", "id", "name", "done", "bytes", "say")} if JOB.get("model") == mid else None}


def loads():
    """The same file in the list of all downloads."""
    return [{"id": "drafter", "own": True, "name": "Drafter " + JOB["name"], "state": "running", "done": JOB["done"], "total": JOB["bytes"], "pace": 0, "left": None, "text": "A drafter for one of your models", "chat": False, "gives": []}] if JOB.get("state") == "running" else []
