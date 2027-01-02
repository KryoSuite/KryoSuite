# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""What happened? (F4, row 14) KryoSuite's own log, told in plain sentences: what stopped, what was repaired, what goes on by itself. Reads only lines it knows, so nothing of a chat, no file name and no address
can come through. Nothing is stored here; the log stays the one record.
start(K), days(n), told(n), asked(text)."""
import datetime, re

K = None; END = 3 << 20
ENG = {"engine": "The AI engine", "image": "The picture maker", "pictures": "The picture maker", "video": "The video maker", "voice": "The voice", "3d": "The 3D maker", "search": "The web search"}
# (line of the log, sentence for people, kind): fixed = KryoSuite put it right, look = worth knowing, "" = just happened. {0} = what the line caught, shown only through the words above or as a number
SAYS = [(r"KryoSuite listening on ", "KryoSuite started.", ""), (r"EXIT: pressed by the person", "You closed KryoSuite.", ""), (r"KILL EVERYTHING: ", "Kill everything was pressed: all AI work stopped, the graphics cards were freed.", ""),
        (r"GAME MODE on: (\d+) MB freed", "The PC was freed up: {0} MB of graphics memory.", ""), (r"GAME MODE off", "The AI was switched on again after the PC had been freed up.", ""), (r"GAME MODE: the model didn't come back", "The model didn't load by itself after the PC had been freed up. Your next message loads it.", "look"),
        (r"ENGINE: starting it", "The AI engine was started.", ""), (r"ENGINE does not answer: starting it", "The AI engine had stopped answering, so it was started again.", "fixed"), (r"ENGINE: port \d+ belongs to another program", "Another program uses the AI engine's place on this PC, so the engine couldn't start.", "look"),
        (r"ANSWER INTERRUPTED ", "An answer was cut off and went on by itself.", "fixed"), (r"(?:CLAUDE|OPENCODE) INTERRUPTED try", "A coding job was cut off and went on by itself.", "fixed"), (r"CARRY ON gave up on ", "An answer couldn't be finished after three tries. It waits in its chat.", "look"), (r"CARRY ON \S+ \(", "After the restart an unfinished answer went on by itself.", "fixed"),
        (r"GOING IN CIRCLES \(", "The model repeated itself. KryoSuite stopped that by itself.", "fixed"), (r"SAME STEP again after being told", "The model did the same step again and again, so its answer was ended.", "look"), (r"NOT FINISHED \([^)]*\), it goes on by itself", "An answer ended too early, so KryoSuite let it go on.", "fixed"), (r"NOT FINISHED \([^)]*\), gave up", "A job couldn't be finished by itself. Its chat says how far it came.", "look"),
        (r"create: (\S+) did not work", "Making something didn't work at the first try.", "look"), (r"damaged file: ", "A damaged settings file was found and mended. A copy of the old one was kept.", "fixed"), (r"a damaged chat was mended", "A damaged chat was mended.", "fixed"), (r"chat not saved \(", "A chat couldn't be saved at once. It was kept in memory and saved again.", "look"),
        (r"AUTO REFIT ESCALATE ", "The graphics card was still too full, so more room was made on it.", "fixed"), (r"AUTO REFIT (?!ERR|stopped)", "The model had become slow because the graphics card was full. KryoSuite made room and loaded it again.", "fixed"), (r"restored app version ", "An earlier version of KryoSuite was put back.", ""),
        (r"full control ON for one chat", "Full control was switched on for one chat.", ""), (r"full control off for one chat", "Full control was switched off.", ""), (r"GUI window: its file is gone|GUI window: ended by somebody else and its file is gone", "Windows took KryoSuite's window program away, so the browser is used.", "look"),
        (r"allowed after a safer way didn't work", "A step was allowed after a safer way hadn't worked.", ""), (r"the clock of this PC was set ", "The clock of this PC was changed. Planned jobs follow the new time.", ""), (r"carryon: \S+ is here, the wish goes on", "A new feature was ready, and the job that waited for it went on.", "fixed")]
SAYS = [(re.compile(a), b, c) for a, b, c in SAYS]; WHEN = re.compile(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d):\d\d (.*)")
ASKED = re.compile(r"\b(what(?:'s| has| just)?\s+happened|what\s+(?:did|has)\s+kryosuite\s+(?:do|done)|why\s+(?:did|was|has)\s+(?:it|kryosuite|the (?:app|engine|model|window))\s+(?:stop\w*|restart\w*|clos\w*|crash\w*|unload\w*|gone))\b(?!\s+(?:in|to|with|at|on|after|when|during)\b)", re.I)


def start(k):
    global K; K = k


def lines():
    try:
        with open(K.LOG, "rb") as f:
            f.seek(0, 2); n = f.tell(); f.seek(max(0, n - END)); t = f.read().decode("utf-8", "replace").split("\n")
        return t[1:] if n > END else t
    except OSError:
        return []


def days(n=7, today=None):
    """[{"day", "date", "rows": [{"t", "text", "kind", "n"}]}], newest first. The same thing several times in a row is one row with a number."""
    today = today or datetime.date.today(); first = (today - datetime.timedelta(days=n - 1)).isoformat(); out = {}
    for l in lines():
        m = WHEN.match(l.strip())
        if not m or m[1] < first: continue
        for r, says, kind in SAYS:
            x = r.match(m[3])
            if not x: continue
            text = says.format(x[1] if x.re.groups and (x[1] or "").isdigit() else ""); rows = out.setdefault(m[1], [])
            if rows and rows[-1]["text"] == text: rows[-1].update(t=m[2], n=rows[-1]["n"] + 1)
            else: rows.append({"t": m[2], "text": text, "kind": kind, "n": 1})
            break
    def name(d):
        a = (today - datetime.date.fromisoformat(d)).days; x = datetime.date.fromisoformat(d); return "Today" if a == 0 else "Yesterday" if a == 1 else x.strftime("%A, ") + "%d %s" % (x.day, x.strftime("%B"))
    return [{"day": name(d), "date": d, "rows": r[::-1][:60]} for d, r in sorted(out.items(), reverse=True)]


def asked(text):
    """Is it a question about KryoSuite itself? Only a short one counts: a long message about something else can hold the same words."""
    return len(text or "") < 160 and bool(ASKED.search(text or ""))


def told():
    """For the model, when the person asks: the same rows as in the window, today and yesterday."""
    d = days(2); rows = ["%s %s%s: %s" % (x["day"], r["t"], " (%d times)" % r["n"] if r["n"] > 1 else "", r["text"]) for x in d for r in x["rows"][:25]]
    return "The person may be asking what KryoSuite itself did. Its own record, newest first:\n" + ("\n".join(rows) or "Nothing special today or yesterday.") + "\nAnswer from this record in plain words and only if that is what they mean. Never guess a cause that isn't in it."
