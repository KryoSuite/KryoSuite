# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""proof.py: "done" is checked by the program, not believed. After a step of a big job KryoSuite looks for itself: is there what the report says, did the named test pass after the last change, is the length right, was nothing left out?
Only hard facts: files, results of runs, numbers. What nobody could check is called "not checked", never "done"."""
import json, os, re
import goon, norun, whole

K = None
MAY_BE_EMPTY = re.compile(r"(?i)(?:^|[\\/])(?:__init__\.py|py\.typed|\.[\w.-]+|[\w.-]+\.(?:lock|log|flag|keep))$")
NAME = re.compile(r"(?<![\w./\\:-])((?:[\w-]+[\\/])*[\w-][\w.-]*\.(?:pyw?|js|mjs|ts|tsx|jsx|cs|cpp|c|h|hpp|rs|go|java|lua|html?|css|json|ya?ml|toml|ini|csv|md|txt|sql|ps1|bat|cmd|sh|svg|png|jpg|pdf|docx|xlsx|pptx))(?![\w-])")
MAKES = re.compile(r"(?i)^\s*(?:set-content|add-content|out-file|new-item|ni|sc|mkdir|md|echo|copy-item|move-item|rename-item)\b[^;|&]*$")          # only puts something there: shows nothing
WORDS = re.compile(r"(?i)\.(?:md|txt|rst|html?)$")
LEFT_OUT = re.compile(r"(?i)\blorem ipsum\b|\[(?:insert|add|your|placeholder|tbd|todo|to be)\b[^\]\n]{0,60}\]|\b(?:TODO|FIXME)\b\W{0,3}(?:implement|write|add|fill|finish)\w*[^\n]{0,50}|\((?:to be (?:written|added|completed|continued)|content (?:follows|goes here))\)")
LEAST = re.compile(r"(?i)\b(at least|at minimum|minimum(?: of)?|no less than|about|around|roughly|~)?\s*(\d{1,3}(?:[,.]\d{3})+|\d{2,6})\s*(?:-|\s)?words?\b")
PARTS = re.compile(r"(?i)\b(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten|twelve)\s+(?:\w+\s+)?(chapters?|sections?)\b")
NUMBER = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}


def start(k):
    global K
    K = k


def steps(ms):
    """What was done, in order: ("wrote", path) and ("ran", command, how it ended)."""
    cmds, out = {}, []
    for m in ms:
        for c in m.get("tool_calls") or []:
            try:
                a = json.loads((c.get("function") or {}).get("arguments") or "{}")
            except ValueError:
                a = {}
            cmds[c.get("id")] = str(a.get("command") or a.get("cmd") or "") if isinstance(a, dict) else ""
        if m.get("role") != "tool":
            continue
        t = str(m.get("content") or ""); w = re.match(r"(?:written|edited): (.+?)\s*(?:\n|$)", t)
        if w:
            out.append(("wrote", w[1])); continue
        cmd, x = cmds.get(m.get("tool_call_id")) or "", re.match(r"\s*exit (-?\d+)\s*", t)
        if cmd and x:
            rest = t[x.end():]; bad = x[1] != "0" or sum(map(int, K.onward.BAD.findall(rest)))
            out.append(("ran", cmd, (K.onward._error(rest) or "exit " + x[1]) if bad else ""))
    return out


def _text(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read(3000000)
    except OSError:
        return ""


def _find(name, folder, wrote):
    """The file of that name: the way it is given, or anywhere among what was written."""
    n = name.replace("/", os.sep).replace("\\", os.sep)
    if os.path.exists(os.path.join(folder, n)):
        return os.path.join(folder, n)
    end = os.path.normcase(os.sep + n)
    hit = next((w for w in wrote if os.path.normcase(os.sep + w.lstrip("\\/")).endswith(end) and os.path.exists(w)), "")
    if hit:
        return hit
    seen = 0
    for d, ds, fs in os.walk(folder):
        ds[:] = [x for x in ds if not x.startswith(".") and x not in ("node_modules", "__pycache__", "venv", "build", "dist")]
        seen += len(fs)
        if seen > 4000:
            return name          # too many to say it isn't there
        for f in fs:
            if os.path.normcase(os.path.join(d, f)).endswith(end):
                return os.path.join(d, f)
    return ""


def _test(s, done, folder, wrote, off):
    """The named test. -> (what is wrong, was it proven)"""
    names = NAME.findall(s.get("test") or ""); f = names[0] if names else ""
    if f and not _find(f, folder, wrote):
        return "its test %s isn't there" % f, False
    if off:
        return "", False
    stem = os.path.splitext(os.path.basename(f.replace("\\", "/")))[0].lower() if f else ""; ran = None
    for d in done:
        if d[0] == "wrote":
            ran = ran if WORDS.search(d[1]) and not d[1].lower().endswith((".html", ".htm")) else None          # a changed program needs its test again, a changed text file doesn't
        elif goon.TESTS.search(" " + d[1]) or stem and stem in d[1].lower():
            ran = d[2]
    if ran is None:
        return "its test %swasn't run after the last change" % (f + " " if f else ""), False
    return ("its test %sfails: %s" % (f + " " if f else "", ran[:160]), False) if ran else ("", True)


def _size(s, texts):
    """Asked length and number of chapters, when this step wrote exactly one text. -> (what is wrong, was it counted)"""
    if len(texts) != 1:
        return "", False
    asked, t, sure = "%s. %s" % (s.get("do") or "", s.get("seen") or ""), _text(texts[0]), False; name = os.path.basename(texts[0])
    if texts[0].lower().endswith((".html", ".htm")):
        heads = len(re.findall(r"(?i)<h[1-4][\s>]", t)); t = re.sub(r"(?s)<(script|style)\b.*?</\1>|<[^>]+>", " ", t)
    else:
        heads = len(re.findall(r"(?m)^#{1,4}\s+\S|^(?i:chapter|section|part)\s+\w+", t))
    m = LEAST.search(asked)
    if m and not re.search(r"(?i)\b(?:at most|max\w*|up to|no more than|under|below|fewer|less than|not more)\b[^.]{0,20}$", asked[:m.start(2)]):
        want, have = int(re.sub(r"\D", "", m[2])), len(re.findall(r"\w+(?:['\u2019-]\w+)*", t)); sure = True
        if have < want * .85:
            return "%s has %d words, %d were asked for" % (name, have, want), True
    m = PARTS.search(asked)
    if m:
        want = NUMBER.get(m[1].lower()) or int(re.sub(r"\D", "", m[1]) or 0); sure = True
        if heads < want:
            return "%s has %d headings, %d %s were asked for" % (name, heads, want, m[2].lower()), True
    return "", sure


def look(chat, s, p, report):
    """-> (hard, soft, proven). hard: the step can't be done like this. soft: said once, then the plan says so. proven: something was really checked."""
    ms = (chat["messages"] + (p.get("did") or []))[s.get("first", p.get("from", 0)):]; done = steps(ms); folder = p["folder"]; off = bool(norun.on(chat)); goal = (p.get("goal") or "") + (s.get("do") or "")
    wrote = list(dict.fromkeys(d[1] for d in done if d[0] == "wrote")); there = [w for w in wrote if os.path.isfile(w)]
    empty = [w for w in there if not MAY_BE_EMPTY.search(w) and os.path.getsize(w) < 200 and not _text(w).strip()]
    if empty:
        return "%s is empty" % os.path.basename(empty[0]), "", False
    said = [n for n in dict.fromkeys(NAME.findall(report or "")) if not re.search(r"(?i)\b(?:remov|delet|renam|replac|no longer|instead of|will|next|not|later)\w*\b[^.\n]{0,60}%s|%s[^.\n]{0,40}\b(?:remov|delet|renam|gone|no longer|will|next|later|when)\w*" % (re.escape(n), re.escape(n)), report)]
    gone = [n for n in said if not _find(n, folder, wrote)]
    proven = False
    if s.get("test"):
        bad, proven = _test(s, done, folder, wrote, off)
        if bad:
            return bad, "", False
    elif not off:
        ran = [d for d in done if d[0] == "ran" and not goon.LOOKS.search(d[1]) and not MAKES.match(d[1])]
        proven = bool(ran) and not ran[-1][2]
    if any("(Picture of the program's own window:" in str(m.get("content") or "") for m in ms if m.get("role") == "tool"):
        proven = True
    bad, counted = _size(s, [w for w in there if WORDS.search(w)])
    soft = bad or ("the report names %s, but there is no such file" % gone[0] if gone else "")
    if not soft:
        for w in there:
            t = _text(w); m = whole.GAP.search(t) or LEFT_OUT.search(t)
            if m and m[0].strip().lower() not in goal.lower():
                soft = "%s still has a gap: \"%s\"" % (os.path.basename(w), m[0].strip()[:70]); break
    return "", soft, proven or counted and not bad


def unproven(p):
    """The steps nobody could check, for the person."""
    l = ["%d (%s)" % (i + 1, s["do"][:60].rstrip(" .")) for i, s in enumerate(p.get("steps") or []) if s.get("proof") is False]
    return "" if not l else "Not checked, because no test or run could show it: step%s %s." % ("" if len(l) == 1 else "s", ", ".join(l[:6]) + (" and %d more" % (len(l) - 6) if len(l) > 6 else ""))
