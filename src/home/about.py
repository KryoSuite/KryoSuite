# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""about.py - which KryoSuite is this? The number and what's new, for Settings. On a PC with an installed KryoSuite the number is the one the setup wrote down; the first install has none and shows when its program was last changed."""
import hashlib, json, os, re, time
import places

HERE = os.path.dirname(os.path.abspath(__file__))


def number():
    """"0.2.10", "0.2.10 trial 2", or "" when no setup made this folder."""
    if places.mine:       # the first install gets the files of each release; which one, says this small file
        try:
            with open(os.path.join(HERE, "release.txt"), encoding="utf-8") as f:
                m = re.match(r"\d+\.\d+\.\d+", f.read())
            return m[0] if m else ""
        except OSError:
            return ""
    try:
        with open(os.path.join(places.ROOT, "setup", "files.txt"), encoding="utf-8-sig") as f:
            m = re.match(r"# version (\d+\.\d+\.\d+(?: trial \d+)?)\s*$", f.readline())
            f.readline()
            more = re.match(r"# label (\d+\.\d+\.\d+ trial \d+)\s*$", f.readline())       # a build that is only tried out
        return more[1] if more else m[1] if m else ""
    except OSError:
        return ""


def _number(t):
    m = re.match(r"\d+\.\d+\.\d+(?: trial \d+)?$", str(t or ""))
    return m[0] if m else ""


def went(number, files):
    """After going back with "Versions": the setup's list says what is really here, the number and the checksums of the files that were put back.
    Without it KryoSuite called itself the newer one, and a later update would not have kept these files. files = their places below home. True = done, or nothing to do."""
    n = _number(number)
    if places.mine or not n:
        return places.mine
    f = os.path.join(places.ROOT, "setup", "files.txt")
    try:
        with open(f, encoding="utf-8-sig", newline="") as h:
            rows = h.read().split("\n")
        if not rows[0].startswith("# version ") or len(rows) < 3:
            return False
        rows[0] = "# version " + n
        if rows[2].startswith("# label "):
            del rows[2]
        new = {}
        for x in files:
            with open(os.path.join(HERE, x), "rb") as h:
                b = h.read()
            p = "app/home/" + x.replace("\\", "/"); new[p.lower()] = "%s %d %s" % (hashlib.sha256(b).hexdigest(), len(b), p)
        for i, r in enumerate(rows):
            p = r.split(" ", 2)
            if len(p) == 3 and not r.startswith("#") and p[2].strip().lower() in new:
                rows[i] = new.pop(p[2].strip().lower())
        while rows and not rows[-1].strip():
            rows.pop()
        with open(f + ".new", "w", encoding="utf-8", newline="") as h:
            h.write("\n".join(rows + list(new.values())) + "\n")
        os.replace(f + ".new", f)
        return True
    except OSError:
        return False


def maker(what="name"):
    """Who makes KryoSuite, or its page ("home"). Both stand in maker.json and nowhere else."""
    try:
        with open(os.path.join(HERE, "maker.json"), encoding="utf-8") as f:
            return str(json.load(f).get(what) or "").strip()[:60 if what == "name" else 200]
    except (OSError, ValueError, AttributeError):
        return ""


def built():
    t = 0
    for d in (HERE, os.path.join(HERE, "web")):
        for e in os.scandir(d):
            if e.name.endswith((".py", ".js", ".html", ".css")):
                t = max(t, e.stat().st_mtime)
    return time.strftime("%d %b %Y, %H:%M", time.localtime(t))


def info():
    """{"name": never empty, "number", "title", "news": [lines]}. News only when they belong to this very number."""
    n, title, news = number(), "", []
    try:
        with open(os.path.join(HERE, "whats-new.txt"), encoding="utf-8-sig") as f:
            rows = [x.strip() for x in f if x.strip()]
        if rows and (not n or re.search(r"(?<![\d.])%s(?![\d.]*\d)" % re.escape(n.split()[0]), rows[0])):
            title, news = rows[0], [x.lstrip("-* ").strip() for x in rows[1:]]
    except OSError:
        pass
    if n and not news:        # the readme inside has it, too
        try:
            with open(os.path.join(HERE, "readme.json"), encoding="utf-8") as f:
                v = next((x for x in json.load(f)["versions"] if x["n"] == n.split()[0]), None)
            title, news = ("What's new in " + v["n"], [l for _, ls in v["parts"] for l in ls]) if v else (title, news)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return {"name": "KryoSuite " + n if n else "KryoSuite, your own build of " + built(), "number": n, "version": n, "title": title, "news": news, "maker": maker(), "home": maker("home"), "began": re.sub(r"[^0-9a-f]", "", os.environ.get("KRYO_STARTED_BY", ""))[:40]}
