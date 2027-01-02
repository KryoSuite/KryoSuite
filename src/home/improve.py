# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""Self-improve.
Gathers evidence on this PC (logs, self-check, speed, crashes), writes a precise brief for the local model in plain steps, and the
job runs as a Hands-off chat in the "Self-improve" project: it may ask ONE simple question, backs up before changing anything,
re-runs the checks, and puts things back if a check fails. Research is generic web searching only: never their chats, prompts or files."""
import sizes  # one way of counting GB
import json, os, re, collections
import places

AI = places.at()
LOG = places.at("logs", "kryosuite.log")
WATCH = places.at("logs", "watchdog.log")
SELF = places.at("logs", "selfcheck.log")
FOLDER = places.at("KryoSuite", "self-improve")
PY = places.at("comfyui", "ComfyUI_windows_portable", "python_embeded", "python.exe")

KINDS = {
    "errors": "Errors are showing up. Find what causes them and fix the cause.",
    "slow": "It feels too slow. Find where the time goes (model speed, loading, swaps, the app itself) and make it faster without losing quality (quality rule: under 5% loss is fine, 5-10% only if clearly worth it, over 10% never).",
    "crash": "It keeps crashing or restarting. Find what crashes and stop it happening again.",
    "better": "Make KryoSuite better for everyday people and experts: research what users of similar local AI apps ask for and love, compare with what KryoSuite has, and build the most useful missing piece. Also read the bleeding-edge radar (" + places.at("KryoSuite", "data", "radar.json") + ": trending models, papers, new tools, engine updates) for anything that would make KryoSuite better today.",
    "talk": "",
}


def _tail(path, n=4000):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 600_000))
            return f.read().decode("utf-8", "replace").splitlines()[-n:]
    except Exception:
        return []


FIXED = places.at("KryoSuite", "data", "improve-fixed.json")


def fixed_list():
    """{text that identifies the error: time it was fixed}. Errors logged before their fix time are not shown again."""
    try:
        import json as _j
        with open(FIXED, encoding="utf-8") as f:
            return _j.load(f)
    except Exception:
        return {}


def mark_fixed(key, when=None):
    import json as _j, datetime as _d
    d = fixed_list(); d[key] = when or _d.datetime.now().strftime("%Y-%m-%dT%H:%M")
    with open(FIXED, "w", encoding="utf-8") as f:
        _j.dump(d, f, indent=1)


def error_signatures(hours=48):
    """Distinct error kinds in the app log (first meaningful line of each), newest first, with counts. Text stays on this PC."""
    import datetime as _d
    since = (_d.datetime.now() - _d.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M")
    fixed = fixed_list()
    lines = _tail(LOG); sigs = collections.OrderedDict()
    for i, l in enumerate(lines):
        if re.search(r"\b(ERR|ERROR|Traceback|Exception)\b", l):
            if re.match(r"\d{4}-\d\d-\d\dT", l) and l[:16] < since:
                continue
            tail = next((x.strip() for x in lines[i + 1:i + 25] if re.match(r"^\s*[\w.]*(Error|Exception)\b", x.strip())), "")
            if any(k in (l + " " + tail) and l[:16] < t for k, t in fixed.items()):
                continue  # happened before it was fixed; if it comes back after the fix it shows again
            if re.search(r"ConnectionAbortedError|ConnectionResetError|BrokenPipeError|WinError 1005[34]", tail):
                continue  # the page closed its own request (reload / slow call) - not a fault in KryoSuite
            key = re.sub(r"\d+", "#", (tail or l)[-160:])
            if key not in sigs:
                sigs[key] = {"sig": key, "count": 0, "example": (l[:200] + (" | " + tail[:200] if tail else ""))}
            sigs[key]["count"] += 1
    return sorted(sigs.values(), key=lambda s: -s["count"])[:15]


def gave_up(hours=24):
    """Real slow responses: the screen gave up after waiting over 2 s (new-format WAIT lines with a duration).
    Lines before the 23 55 fix mixed real slowness (fixed: status 4 s -> 0.08 s) with pages simply closing, so they are not counted."""
    import datetime as _d
    since = (_d.datetime.now() - _d.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M"); n = 0; paths = collections.Counter()
    for l in _tail(LOG):
        m = re.search(r"WAIT page gave up waiting on (\S+) \(([\d.]+) s\)", l)
        if m and l[:16] >= since:
            n += 1; paths[m.group(1)] += 1
    return n, paths.most_common(3)


def crash_count():
    n = 0
    for l in _tail(WATCH, 2000):
        if re.search(r"crash|not responding|died|was down|stopped responding", l, re.I) and not re.search(r"code changed|new code", l, re.I):
            n += 1
    return n


def _checks():
    """The last self-checks, one line each. Another PC keeps only the newest, in data\\selfcheck.json."""
    if places.mine:
        return [l.strip() for l in _tail(SELF, 400) if re.search(r"\d+/\d+", l)]
    try:
        with open(os.path.join(places.get("home"), "data", "selfcheck.json"), encoding="utf-8") as f:
            d = json.load(f)
        return ["%s %d/%d%s" % (d.get("when", ""), d["passed"], d["total"], "".join("; not right: " + r["name"] for r in d.get("results", []) if not r.get("ok")))]
    except Exception:
        return []


def evidence(status=None):
    out = []
    errs = error_signatures()
    out.append("ERRORS in the app log (kind x count):" if errs else "ERRORS: none found in the app log.")
    out += ["  - %dx %s" % (e["count"], e["example"]) for e in errs[:10]]
    out.append("Watchdog restart/crash lines recently: %d" % crash_count())
    g, top = gave_up()
    out.append("Page gave up waiting (slow responses) in the last 24 h: %d %s" % (g, top))
    sc = _checks()[-3:]
    out.append("Last self-check: " + (" / ".join(sc) if sc else "no record"))
    if status:
        out.append("Speed now: %s" % json.dumps(status.get("speed", {}))[:300])
        out.append("Graphics cards: %s" % json.dumps(status.get("gpus", []))[:400])
        out.append("Health: %s" % json.dumps(status.get("health", {}))[:300])
    return "\n".join(out)


INSTRUCTIONS = (
    "You are KryoSuite's self-improvement engineer, working on the owner's own PC. Rules:\n"
    "1. The owner may know nothing about computers. If you truly need an answer to do the job right, ask ONE short question in plain words "
    "with 2-3 choices, then stop. Otherwise do not ask: just do it.\n"
    "2. Find the real cause first (read the code and logs under " + places.at("stack") + " and " + places.at("logs") + "). Never guess.\n"
    "3. KryoSuite has already copied its own files. Small, careful changes only.\n"
    "4. " + ("After a change to KryoSuite's own program files, check each changed Python file with " + PY + " -I -m py_compile <file>, then ask the owner to press Settings, Health & Fix it. If something fails, put the copies back.\n" if not places.mine else
    "After a change, run the checks: " + PY + " -I " + places.at("stack", "health", "selfcheck.py") + " --why \"self-improve\" and, for screen changes, "
    "node " + places.at("stack", "health", "ui_audit.js") + ". If any check fails and you cannot fix it, put the backups back.\n") +
    "5. " + ("Every fix gets a never-again test added to " + places.at("stack", "health", "regressions.py") + ". " if places.mine else "") + "When an error is fixed and tested, record it in " + FIXED + " "
    "({\"text that identifies the error\": \"YYYY-MM-DDTHH:MM fix time\"}) so old log lines stop showing; if it happens again after that time it shows again.\n"
    "6. Research: you may search the web for GENERAL know-how (error messages without personal details, settings, what users of similar "
    "local AI apps ask for). Never put the owner's chats, prompts, file names or personal details in a search. Never open " + (", ".join(places.get("private", [])) or "folders the owner blocked") + ".\n"
    "7. Never change the AI models' safety or the owner's private projects; never restart the app while it is answering.\n"
    "8. Finish with a short plain report: what was wrong and what you changed (with paths). Don't call anything fixed, faster or tested: KryoSuite compares, measures and writes the result itself, and puts a change back that brings nothing. If you changed nothing, say so. Also add one "
    "line to " + places.at("setup-log.txt") + ".")


def brief(kind, text, status=None):
    goal = (text or "").strip() or KINDS.get(kind) or KINDS["errors"]
    if kind in KINDS and KINDS[kind] and text:
        goal = KINDS[kind] + " The owner says: " + text.strip()
    return "[Self-improve] %s\n\nWhat this PC shows right now:\n%s" % (goal, evidence(status))


def plain(status=None):
    """The same evidence in plain words for the screen (the raw version is kept for the AI and under 'Details')."""
    errs = error_signatures(); out = []
    if not errs:
        out.append("\u2714 No errors in the app log.")
    else:
        out.append("\u26A0 %d kind%s of error seen (%d times in all). Self-improve can look into them." % (len(errs), "" if len(errs) == 1 else "s", sum(e["count"] for e in errs)))
    g, top = gave_up()
    out.append("\u2714 The app answered quickly (the screen never had to give up waiting in 24 h)." if g == 0 else "\u26A0 The screen gave up waiting %d times in 24 h - something is slow (mostly %s)." % (g, top[0][0] if top else "?"))
    cr = crash_count()
    out.append("\u2714 No crashes lately." if not cr else "\u26A0 %d crash or restart notes lately." % cr)
    sc = _checks()[-1:]
    if sc:
        m = re.search(r"(\d+)/(\d+)", sc[0]); ok = m and m.group(1) == m.group(2)
        out.append(("\u2714 Last self-check: all %s checks passed." % m.group(2)) if ok else ("\u26A0 Last self-check: %s/%s passed." % (m.group(1), m.group(2))))
    for g in (status or {}).get("gpus", []):
        try:
            out.append("\u2022 %s: %s of %s in use." % (__import__("hardware").said(g["name"]).replace("NVIDIA GeForce ", ""), sizes.said_mb(int(g["used"])), sizes.whole(int(g["total"]))))
        except Exception:
            pass
    h = (status or {}).get("health") or {}
    if h.get("text"):
        out.append(("\u2714 " if h.get("level") == "ok" else "\u26A0 ") + h["text"])
    return "\n".join(out)
