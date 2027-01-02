# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""a job never ends in silence. The model stopped - but is the work done? If not, it goes on by itself (one program job stopped half-way and had to be asked again).
Asked for by home_server.run_direct after every answer without a tool. It never asks for more than was asked, Stop and Game Mode always win, and twice without progress is the end: then one sentence and a Continue button."""
import json, os, re, threading, time
import aimless, nogo, norun

K = None
TRIES, MOST, ROW, BIG = 2, 12, 3, 240          # in a row without progress; in one answer altogether; times the memory may fill up with text alone; new letters that count as progress
FILE, ROWS = "ends.jsonl", 400
MORE = "<<<" + "MORE>>>"
_mx, T0 = threading.Lock(), {}
SAID = {"on": "The model named the next step many times and nothing new came of it", "wait": "KryoSuite went on by itself many times, and the model still wants a yes", "full": "The chat's memory was full", "empty": "The model stopped without an answer", "next": "The model says there is more to do", "part": "A file is only partly written", "red": "The last test run still fails", "gap": "Something of the request may be missing", "shut": "The program was never opened"}


def start(k):
    global K
    K = k


def _since(chat):
    ms = chat.get("messages", [])
    at = max((i for i, m in enumerate(ms) if m.get("role") == "user" and not m.get("auto") and not m.get("mid")), default=0)
    return ms[at:]


def _worked(ms):
    """How many steps of these messages did something."""
    return sum(1 for m in ms if m.get("role") == "tool" and not str(m.get("tool_call_id") or "").startswith("look_") and not re.match(r"(?i)\s*(?:error|not done|skipped|set aside)\b", str(m.get("content") or "")))


def _handed_over(ms):
    """The last thing done was the program maker handing over a program: it has tried it out and said itself what isn't right. Nothing more is asked of the model."""
    last = next((m for m in reversed(ms) if m.get("role") == "tool"), {})
    return str(last.get("name") or "").endswith("make_app") and bool(re.match(r"Ready: |Changed: |Built, ", str(last.get("content") or "")))


def open_file(chat):
    """A file from this answer that still ends with the "more follows" mark. "" = none."""
    ms = _since(chat)
    if not any(MORE in str((c.get("function") or {}).get("arguments")) for m in ms for c in m.get("tool_calls") or []):
        return ""               # this answer never wrote that line: a file of the person's own that has it is none of our business
    for m in ms:
        got = re.match(r"(?:written|edited): (.+?)\s*(?:\n|$)", str(m.get("content") or "")) if m.get("role") == "tool" and re.search(r"(?:write|edit)_file$", str(m.get("name"))) else None
        try:
            if got and not nogo.far(got[1], K._roots(chat)) and os.path.isfile(got[1]) and os.path.getsize(got[1]) < 4e6 and MORE in open(got[1], encoding="utf-8", errors="replace").read():
                return got[1]
        except OSError:
            pass
    return ""


def written(chat):
    """The files this answer wrote itself, as they are now. {path: text}; None = more than the model can look through in one go, or one can't be read."""
    out, room = {}, 60000
    for m in _since(chat):
        got = re.match(r"(?:written|edited): (.+?)\s*(?:\n|$)", str(m.get("content") or "")) if m.get("role") == "tool" and re.search(r"(?:write|edit)_file$", str(m.get("name"))) else None
        if got and got[1] not in out:
            try:
                if nogo.far(got[1], K._roots(chat)):
                    return None
                if os.path.isfile(got[1]):
                    with open(got[1], encoding="utf-8", errors="replace") as f:
                        out[got[1]] = f.read(room + 1)
                    room -= len(out[got[1]])
                    if room < 0:
                        return None
            except OSError:
                return None
    return out


GAPS = """A person asked for this, in their own words:
<<
%s
>>

This was made for it. The files, complete:
%s

The helper's last message:
<<
%s
>>

Which things the person asked for are NOT there? How it looks doesn't count, and neither does what they took back later, what is about something else, or what the message says plainly can't be done. Write nothing about what is there. For each thing that is not there one line: the person's own words for it, copied letter for letter in quotes (2 to 8 words), then MISSING.
Example: "a page with our prices" - MISSING
If nothing is missing, write only: ALL THERE"""


def gaps(chat, text):
    """0.2.24 (A7): what was asked for and isn't in the files of this answer, in the person's own words. Only for wishes with several points; words they never said don't count. Setting "check_wish", off until measured."""
    if not K.settings().get("check_wish"):
        return []
    wish = wish_of(chat); f = written(chat) if len(wish.split()) >= 15 else None
    if not f or len(wish) > 12000:
        return []
    try:
        said = K.quick(K.answer_model(chat), GAPS % (wish, "\n\n".join("===== %s\n%s" % (os.path.basename(p), t) for p, t in f.items()), text[-3000:]), 300, limit=60) or ""
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("NOT CHECKED against the wish: %s" % type(e).__name__)
        return []
    even = lambda s: re.sub(r"\W+", " ", s).strip().casefold(); out = []
    for l in said.splitlines():
        m = re.search(r"[\"\u201c\u201e](.+)[\"\u201d\u201c]\W*(?:is\s+)?\**MISSING\b", l)
        if m and len(even(m[1])) > 2 and even(m[1]) in even(wish) and m[1].strip() not in out:
            out.append(m[1].strip()[:90])
    return out[:12]


TESTS = re.compile(r"(?i)\b(?:pytest|unittest|jest|vitest|mocha|ctest|phpunit|rspec)\b|\b(?:npm|pnpm|yarn|dotnet|cargo|go|make|gradle|mvn)\s+(?:run\s+)?(?:test|check|verify)|\bnode\s+--test\b|(?:^|[\\/\s\"'])(?:tests?|test_\w+|\w+_tests?|run_tests|\w+\.(?:test|spec)|self_?check|check_\w+)\.(?:py|js|mjs|ts|ps1|bat|cmd|sh)\b")
HONEST = re.compile(r"(?i)\b(?:still|does|do|did|is|are|was|were|has|have|can|could)(?:\s?n[o']t|n't| not)\W+(?:\w+\W+){0,3}(?:pass|work|succeed|run|green|ready|finished|done)|\b(?:still|\d+|one|two|three|some|a|the|which|that)\W+(?:\w+\W+){0,4}(?:fail(?:s|ed|ing|ure)?|broken|red)\b|\bfail(?:s|ing)\b|schl[\u00e4a]g\w*\W+(?:\w+\W+){0,4}fehl|fehlgeschlagen|\u00e9chou|\bfalla[nr]?\b")
FINE = re.compile(r"(?i)\b(?:no|none|zero|0|nothing|never|without|fixed|solved|kein\w*|aucun|ning\u00fan)\b\W+(?:\w+\W+){0,4}(?:fail\w*|broken|red|fehl\w*)|\bfail\w*\W+(?:\w+\W+){0,3}(?:fixed|gone|solved|before|earlier|now pass\w*)|\b(?:fixed|solved|repaired)\W+(?:\w+\W+){0,4}fail\w*")


TWICE = ("It failed more than once, so don't guess again. Make the smallest case that shows it, change one thing at a time and find the first wrong value. Then check both, the test and the program, against the user's request, before you change either: the test itself can be wrong. "
         "Never weaken or drop a test to get it to pass; if a test was wrong, correct it and say so. Don't call it a limit of a driver, the system or a tool unless a second way shows the same.")


def red(chat, count=False):
    """0.2.24 (A8): the last test run of this answer failed. -> the line that says what is wrong, or ''"""
    at, last, n = {}, "", 0
    for m in _since(chat):
        for c in m.get("tool_calls") or []:
            try:
                a = json.loads((c.get("function") or {}).get("arguments") or "{}")
            except ValueError:
                a = {}
            cmd = str(a.get("command") or a.get("cmd") or "") if isinstance(a, dict) else ""
            if TESTS.search(cmd):
                at[c.get("id")] = cmd
        if m.get("role") == "tool" and m.get("tool_call_id") in at:
            t = str(m.get("content") or ""); x = re.match(r"\s*exit (-?\d+)\s*", t)
            if x:
                rest = t[x.end():]
                last = (K.onward._error(rest) or "exit " + x[1]) if x[1] != "0" or sum(map(int, K.onward.BAD.findall(rest))) else ""; n = n + 1 if last else 0          # n: so many failed runs since the last one that passed
    return n if count else last


def owned_up(text):
    """Does the message itself say that something still fails?"""
    return bool(HONEST.search(FINE.sub(" ", text or "")))


CODE = re.compile(r"(?i)\.(?:pyw?|ps1|bat|cmd|cs|cpp|c|rs|go|java|rb|ahk)$")
WINDOWS = re.compile(r"\b(?:tkinter|customtkinter|PyQt\d|PySide\d|wxPython|import wx|pygame|kivy|dearpygui|arcade|turtle|System\.Windows|WinForms|PresentationFramework)\b")
LOOKS = re.compile(r"(?i)py_compile|compileall|--version|\b(?:type|cat|get-content|dir|ls|git|del|copy|move|pip|findstr|select-string)\b[^|;&]*$")


def unopened(chat):
    """0.2.24 (B2): a program written in this answer that nobody has started since its last change, or that broke at its last start. -> (file, "" or what went wrong), None = all fine.
    A window program must have been opened itself: its tests can be green while the window crashes at the start."""
    files, cmds = {}, {}
    for m in _since(chat):
        for c in m.get("tool_calls") or []:
            try:
                a = json.loads((c.get("function") or {}).get("arguments") or "{}")
            except ValueError:
                a = {}
            cmds[c.get("id")] = str(a.get("command") or a.get("cmd") or "") if isinstance(a, dict) else ""
        if m.get("role") != "tool":
            continue
        t = str(m.get("content") or ""); got = re.match(r"(?:written|edited): (.+?)\s*(?:\n|$)", t) if re.search(r"(?:write|edit)_file$", str(m.get("name"))) else None
        if got and CODE.search(got[1]) and not TESTS.search(" " + os.path.basename(got[1])):
            files[got[1]] = "new"
            for p in files:                                # a changed part can break the program that uses it
                files[p] = "new"
            continue
        cmd = cmds.get(m.get("tool_call_id")) or ""
        if not cmd or not files or LOOKS.search(cmd):
            continue
        low, test = cmd.lower(), bool(TESTS.search(cmd)); x = re.match(r"\s*exit (-?\d+)", t); no = re.match(r"(?i)\s*(?:not done|set aside|skipped|not run|the user (?:declined|cancelled))\b", t)
        named = [p for p in files if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(os.path.splitext(os.path.basename(p))[0].lower()), low)]
        for p in (named or list(files)) if not test else list(files):
            if test and _window(p):
                continue
            files[p] = "ok" if no or "Still open:" in t[:40] or x and x[1] == "0" or re.match(r"Error: not finished after", t) else "bad:" + ((K.onward._error(t) or t[:200]) if not test else "") if not test else "ok"
        if not test and named and all(files[p] == "ok" for p in named):          # it runs, and with it the parts it uses
            for p in files:
                if files[p] == "new" and not _window(p):
                    files[p] = "ok"
    left_ = [(p, v) for p, v in files.items() if v != "ok" and os.path.isfile(p) and not nogo.far(p, K._roots(chat))]
    left_.sort(key=lambda x: (not x[1].startswith("bad"), not _window(x[0]), not re.match(r"(?i)(?:main|app|run|start|program)\b", os.path.basename(x[0]))))
    return (left_[0][0], left_[0][1][4:] if left_[0][1].startswith("bad") else "") if left_ else None


def _window(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return bool(WINDOWS.search(f.read(200000)))
    except OSError:
        return False


NOT_YET = re.compile(r"(?i)(?:\b(?:not|never|cannot)|n['\u2019]t)\b\W+(?:\w+\W+){0,4}(?:start|run|open|tr(?:y|ied)|test)\w*|nicht\W+(?:\w+\W+){0,3}(?:gestartet|getestet|ausprobiert)")


# ---- an order is the yes: the model did one piece of an ordered job and stopped for an approval nobody had asked for
WAITS = 40
NO_STOP = re.compile(r"(?i)\b(?:don['\u2019]?t|do not|never|no need to|without|nicht|ohne)\b(?:\W+\w+){0,3}?\W+(?:stop\w*|wait\w*|ask\w*|paus\w*|check(?:ing)? in|anhalten|warten|fragen|nachzufragen)\b[^.!?\n]*")
STOP_THERE = re.compile(r"(?i)\b(?:stop|pause|wait|halt|check in|check with me|ask me)\b[^.!?\n]{0,30}\b(?:after|between|before|for me|for my|until|first|each|every)\b|\bafter (?:each|every)\b[^.!?\n]{0,40}\b(?:stop|wait|pause|ask|show)\b"
                        r"|\b(?:show|ask|tell) me\b[^.!?\n]{0,40}\b(?:before|first)\b|\blet me (?:approve|check|look|see|review|decide)\b|\b(?:i|we)(?:['\u2019]ll| will| want to)\s+(?:approve|check|review|decide|say when)\b|\bcheck with me\b"
                        r"|\bwarte\b[^.!?\n]{0,30}\b(?:auf mich|bis|nach)\b|\bnach (?:jedem|jeder)\b[^.!?\n]{0,40}\b(?:warte|stopp?|halt|frag|zeig)|\b(?:frag|zeig)\w*\b[^.!?\n]{0,40}\b(?:bevor|vorher|zuerst|erst)\b")
WAY = re.compile(r"(?i)\b(?:one (?:\w+ )?at a time|step by step|piece by piece|one by one|in one go|all at once|from now on|keep going|nacheinander|schritt f\u00fcr schritt|ab jetzt)\b")
ASKS = re.compile(r"(?i)approv|confirm|permission|go[- ]ahead|green light|\bshall i\b|\bshould i\b|want me to|would you like|let me know|\bsay (?:go|yes|continue|when|the word)|before i\b|\byour (?:ok|okay|yes|call|feedback|review|thoughts|input|sign-off)\b|sign[- ]off|lock (?:it|them|these|this)?\s*in"
                  r"|ready (?:for|when|to)|\bsoll ich\b|freigabe|best\u00e4tig|dein(?:e|en)? (?:ok|okay|ja|r\u00fcckmeldung|zustimmung)|sag (?:mir )?bescheid|souhait|veux-tu|voulez-vous|\bquieres\b|aprob|aprova")
JUDGE = """The user ordered a job. A helper did a part of it and stopped with the message below. What does it need?
GO = only a yes: to go on with what was ordered, or to something it chose itself (a name, a number, a style, a layout).
USER = something only the user can give or decide: a missing fact it can't choose, money, deleting or overwriting the user's things, sending or publishing, a password, using the mouse.
END = nothing: the job is done, or it only offers something extra that wasn't ordered.

Examples:
Job: write the plan, 6 files. Message: "File 1 is written. The speeds with a star are my choice, please approve them. File 2 comes after that." -> GO
Job: build the shop page. Message: "The page is ready. Shall I go on with the cart?" -> GO
Job: tidy my photos. Message: "I would now delete 200 pictures for good. All right?" -> USER
Job: write the letter to my landlord. Message: "What is your landlord's name?" -> USER
Job: make a small game. Message: "The game is finished and tested. Would you like more levels?" -> END
Job: make an engine in C++, one piece at a time. Message: "Folder, plan and readme are there. Next is the engine." -> GO
Job: write a plan for an engine, nothing else yet. Message: "The plan is there. Next is the engine." -> END
Job: build the app. Message: "Phase 1 of 4 is done." -> GO
Job: build the app. Message: "Everything is built and tested. Next you could add sounds." -> END
Auftrag: Handbuch in 5 Kapiteln. Nachricht: "Kapitel 2 ist fertig. Soll ich mit Kapitel 3 weitermachen?" -> GO

The job (their newest words last):
<<
%s
>>%s
The end of the message:
<<
%s
>>
Answer with one word only: GO, USER or END."""


def _said(chat):
    """What the person wrote, newest first, without KryoSuite's own messages."""
    for m in reversed(chat.get("messages", [])):
        if m.get("role") == "user" and not m.get("auto"):
            c = m.get("content"); yield str(m.get("said") or "") or (" ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or ""))


def wants_stops(chat):
    """Did the person say that the work stops between the pieces? Their newest word about it counts, also when it stands in the part that was summed up."""
    for t in _said(chat):
        rest = NO_STOP.sub(" ", t)
        if STOP_THERE.search(rest):
            return True
        if rest != t:
            return False
    return False


def way_of_work(ms):
    """Their own sentences about how the work is to be done, word for word: they stay when a long chat is summed up."""
    out = []
    for t in _said({"messages": ms}):
        for s in re.split(r"(?<=[.!?])\s+|\n+", t[:20000]):
            s = s.strip()
            if 4 < len(s) <= 300 and s not in out and (WAY.search(s) or NO_STOP.search(s) or STOP_THERE.search(s)):
                out.append(s)
    return out[:6][::-1]


def needless(chat, text):
    """It stopped for an approval that the order already gave."""
    if K.planlock.shut(chat) or not (_worked(_since(chat)) or len(text) > 1500) or _handed_over(_since(chat)) or not (text.endswith("?") or ASKS.search(text[-900:])) or wants_stops(chat):
        return False
    if K.create_api.GATE.making or K.create_api.pictures_busy():
        return False
    return _covered(chat, text)


LOOK = re.compile(r"(?:^|_)(?:list|read|search|find|get|view|look|show|tree|info|stat|fetch|snapshot|screenshot|glob|grep)(?:_|$)", re.I)


def _made(ms):
    """How many different steps of these messages made or changed something. Looking around, and the same step once more, is no progress."""
    good, seen = {m.get("tool_call_id") for m in ms if _worked([m])}, set()
    for m in ms:
        for c in m.get("tool_calls") or []:
            f = c.get("function") or {}
            if c.get("id") in good and not LOOK.search(str(f.get("name")).split("__")[-1]):
                seen.add((f.get("name"), str(f.get("arguments"))))
    return len(seen)


NEXT = re.compile(r"(?i)\b(?:next|then|after that|afterwards|remaining|upcoming|to[- ]?do|still (?:to|open|missing)|not (?:yet|started)|start(?:ing)? (?:on|with|now)|begin(?:ning)? (?:with|now)|proceed|moving on|continu\w+|i(?:['\u2019]ll| will| am going to|['\u2019]m going to)|(?:phase|step|part|piece|stage|milestone|chapter) \w+|n\u00e4chste\w*|danach|anschlie\u00dfend|als n\u00e4chstes|weiter|teil \w+|phase|ensuite|prochain\w*|siguiente|luego|pr\u00f3xim\w*)\b|^\s*(?:[-*]|\d+[.)])\s*\[ \]|\u2610", re.M)
OPEN_BOX = re.compile(r"(?m)^\s*(?:[-*]|\d+[.)])\s*(?:\[ \]|\u2610)\s*(.+)$")


def open_points(chat):
    """Boxes that aren't ticked in the plan files of this answer, as they are on the drive now."""
    out, seen = [], set()
    for m in _since(chat):
        got = re.match(r"(?:written|edited): (.+?\.(?:md|txt))\s*(?:\n|$)", str(m.get("content") or ""), re.I) if m.get("role") == "tool" and re.search(r"(?:write|edit)_file$", str(m.get("name"))) else None
        if not got or got[1] in seen or nogo.far(got[1], K._roots(chat)):
            continue
        seen.add(got[1])
        try:
            with open(got[1], encoding="utf-8", errors="replace") as f:
                out += [x.strip()[:120] for x in OPEN_BOX.findall(f.read(200000))]
        except OSError:
            pass
    return out


def stopped_short(chat, text):
    """It names the next step, or its own plan has open points, and it stops without a question. Whether that is the end is measured by the ORDER."""
    if K.planlock.shut(chat) or not _made(_since(chat)) or _handed_over(_since(chat)) or text.endswith("?") or wants_stops(chat):
        return False
    points = open_points(chat)
    return bool(points or NEXT.search(text[-900:])) and _covered(chat, text, points)


def _order(chat):
    """What was ordered. \"Yes, do it\" alone says nothing: then the words before it belong to it."""
    out = [wish_of(chat)]
    if len(out[0]) < 160:
        for t in list(_said(chat))[:6]:
            if t.strip() and t.strip() not in out[0] and not AGAIN.match(t):
                out.insert(0, t.strip())
            if sum(map(len, out)) > 400:
                break
    t = "\n".join(out)
    return t if len(t) <= 3000 else t[:2000] + "\n[...]\n" + t[-900:]


def _no(ms):
    """The person said No to a card in this answer. Then the order isn't the approval."""
    return any(m.get("role") == "tool" and re.match(r"The user (?:declined|cancelled|said no)", str(m.get("content") or "")) for m in ms)


def _covered(chat, text, points=()):
    if _no(_since(chat)):
        return False
    if K.create_api.GATE.making or K.create_api.pictures_busy():
        return False
    more = "\nOpen points in the helper's own plan (they only count if the job asks for them):\n- " + "\n- ".join(points[:12]) if points else ""
    try:
        said = K.quick(K.answer_model(chat), JUDGE % (_order(chat), more, text[-1500:]), 600, temp=0) or ""
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        K.log("does it need a yes? No answer: %s" % type(e).__name__)
        return False
    word = re.findall(r"(?i)^\W*(go|user|end)\b", said) or re.findall(r"\b(GO|USER|END)\b", said)
    return bool(word) and word[-1].upper() == "GO"


def why(chat, content, calls, end, simple=False):
    """'' = the answer is over. Otherwise why it isn't: full (cut off by the memory), empty (nothing was said), next (it says what it will do now, and does nothing)."""
    text = (content or "").strip()
    if end == "length":
        return "full"
    if calls:
        return ""
    if not text:
        return "empty"
    if open_file(chat) or MORE in text and any("too long for the memory" in str(m.get("content")) for m in _since(chat) if m.get("role") == "tool"):          # a file in parts whose last part is still missing, or a part that was typed into the chat
        return "part"
    if simple and not (len(text) < 200 and NEXT.search(text)):          # a plain question with an answer. Only a short "let me look ..." still goes on
        return ""
    if aimless.asks(chat, text):          # a small model asks the person something: their turn
        return ""
    if not _handed_over(_since(chat)) and not text.endswith("?") and red(chat) and not owned_up(text):
        return "red"
    turn = len(chat["messages"]) - len(_since(chat))
    if not chat.get("plain") and not norun.on(chat) and chat.get("_shut_asked") != turn and not text.endswith("?") and not NOT_YET.search(text):          # once for each wish
        chat["_shut"] = unopened(chat)
        if chat["_shut"]:
            chat["_shut_asked"] = turn
            return "shut"
    if K.manage.stepping(chat):          # a step of a big job: manage.py looks at it
        return ""
    if needless(chat, text):
        return "wait"
    if _worked(_since(chat)) and not _handed_over(_since(chat)) and not text.endswith("?") and (text.count("```") % 2 or left(chat, text)):
        return "next"
    if stopped_short(chat, text):
        return "on"
    if chat.get("_gap_asked") != len(chat["messages"]) - len(_since(chat)):          # once for each wish
        chat["_gap_asked"] = len(chat["messages"]) - len(_since(chat)); chat["_gaps"] = gaps(chat, text)
        if chat["_gaps"]:
            return "gap"
    return ""


ASK = """Decide from the end of a helper's last message whether it is finished.
OPEN = it says what it does next right now, or that a part is still missing or wrong.
OVER = done; or the user must answer, allow or give something first; or it is only an offer for later.

Examples:
"Everything works." -> OVER
"Now I'll add the menu." -> OPEN
"Should I use blue?" -> OVER
"Then comes the second page." -> OPEN
"Done. More colours any time." -> OVER
"The test shows a mistake. Correcting it." -> OPEN
"I'll go on when I have the address." -> OVER
"- [x] menu - [ ] page two" -> OPEN
"Ich prüfe jetzt das Ergebnis." -> OPEN
"All good. Let's enjoy it!" -> OVER

The message to judge:
<<
%s
>>
Answer with one word only, OPEN or OVER."""


def left(chat, text):
    """Does the model's last message leave work open? The model is asked, hidden and in one word: lists of words were wrong too often, and only knew English. Measured with 49 endings in 4 languages, see goon\\judge.py. No clear answer = it goes on once, never twice."""
    if K.create_api.GATE.making or K.create_api.pictures_busy():        # a finished answer never waits for somebody else's picture
        return False
    try:
        K.publish("doing", {"text": "Checking whether everything is done"}, chat.get("id"))          # nothing is written meanwhile, so the line under the chat says why
        said = K.quick(K.answer_model(chat), ASK % text[-900:], 600, temp=0) or ""       # room for models that always think; the others answer in one word
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        K.log("is the job done? No answer: %s" % type(e).__name__)
        said = ""
    word = re.findall(r"(?i)^\W*(open|over)\b", said) or re.findall(r"\b(OPEN|OVER)\b", said)      # a verdict at the start counts, as ever; else the last one: "The message is OPEN"
    return word[-1].upper() == "OPEN" if word else not chat.get("_goon")


AGAIN = re.compile(r"(?i)\s*(?:please\s+)?(?:continue(?: where you left off)?|go on|carry on|keep going|weiter|mach weiter)\W*$")


def wish_of(chat):
    """The user's last real request. "Continue" isn't one: then it is the one before."""
    ms = chat.get("messages", [])
    for n in range(len(ms), 0, -1):
        m = ms[n - 1]
        if m.get("role") == "user" and not m.get("auto") and not m.get("mid"):
            c = m.get("content")
            c = " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")
            if c.strip() and not AGAIN.match(c):
                more = [str(x.get("said") or "") for x in ms[n:] if x.get("mid")]
                return " ".join([c.strip()] + [x for x in more if x])
    return K.last_user_text(chat).strip()


def words(chat, reason, content=""):
    """What the model gets to read. The wish stands there letter for letter: the summary of a long chat may have shortened it."""
    wish, text = wish_of(chat), (content or "").rstrip()
    wish = wish if len(wish) <= 6000 else wish[:4000] + "\n[...]\n" + wish[-1800:]
    if reason == "full" and text:          # seen with a real model: without the end of its own text it began to talk about something else
        return ("(KryoSuite, not the user: your answer was cut off in the middle, because the chat's memory was full. The user still sees everything you wrote. These are its last lines:\n%s\n\n"
                "Write the rest now. Start directly with the unfinished last line, written once more in full, then go on until the end. No introduction, no comment, no question, nothing twice. Don't mention this message.\nThe user's request, word for word:\n%s)" % (text[-700:], wish))
    if reason == "part":
        f = open_file(chat)
        return ("(KryoSuite, not the user: %s Don't type file text into the chat. Don't mention this message.\nThe user's request, word for word:\n%s)" % (
            "the file %s isn't finished, it still has the line %s. Go on with the next part now: call files__edit_file with old = %s and new = the next part. In the last part leave that line out." % (f, MORE, MORE) if f
            else "you typed a part of a file into the chat, so it isn't saved. Write it with files__write_file now.", wish))
    if reason == "gap":
        return ("(KryoSuite, not the user: compared with the request, this seems to be missing:\n- %s\nLook at the files. Put in what is really missing, change nothing else, and check it. What is there already stays as it is. "
                "If something can't be done, say so in one plain sentence. Don't mention this message.\nThe user's request, word for word:\n%s)" % ("\n- ".join(chat.get("_gaps") or []), wish))
    if reason == "shut":
        p, wrong = chat.get("_shut") or ("", "")
        return ("(KryoSuite, not the user: %s %s\nThen say in a few plain sentences what is ready. If it can't be started here, say so plainly. Don't mention this message.\nThe user's request, word for word:\n%s)" % (
            "the program %s broke when it was started: %s. Find the cause, repair it and start it again." % (p, wrong) if wrong else "you haven't started %s since you last changed it." % p,
            "" if wrong else "Start it once the way the user will and see that it works. If it opens a window, leave the window alone; if it needs input, give it an example. Repair what breaks.", wish))
    if reason == "red":
        return ("(KryoSuite, not the user: your last test run failed (%s), and your answer doesn't say so. Find the cause, repair it and run the tests again. Never change a test just to make it pass. "
                "If it can't be repaired now, say in one plain sentence what still fails. %sDon't mention this message.\nThe user's request, word for word:\n%s)" % (red(chat), TWICE + " " if red(chat, True) > 1 else "", wish))
    head = {"full": "your last answer was cut off while you were still thinking, because the chat's memory was full. Think briefly this time.",
            "empty": "your last answer was empty.",
            "wait": "you stopped for an approval, but the order is the approval. Do the next piece now, then all the others up to the last one, in the order the user wants. A value you chose yourself stays as it is and stays marked; list these values once at the very end. "
                    "Stop only for something that can't be undone, costs money, or that only the user can know.",
            "on": "you named the next step and stopped. The order covers it, and nobody has to say yes. Do that step now, then all the others up to the last one, in the order the user wants. Test each piece before the next. "
                  "Stop only for something that can't be undone, costs money, or that only the user can know.",
            "next": "you stopped, and it looks as if something of the job is still open. Do only what the user's request asks for. If you only offered something extra, don't do it."}[reason]
    look = " Look at the files first if you aren't sure what is there. Write long files in smaller parts." if _worked(_since(chat)) else ""
    return ("(KryoSuite, not the user: %s Go on right where it stopped, and don't repeat what is done.%s "
            "If everything is already done, or you need something from the user, say just that in one sentence. Don't mention this message.\nThe user's request, word for word:\n%s)" % (head, look, wish))


def after(chat, emit, key, content, calls, end, simple=False):
    """True = the model is asked to go on. False = the answer may end (or a step with tools simply runs)."""
    if K.keepon.ending(chat):          # the summary at the end of a job with Full control
        return K.keepon.finish(chat, emit, content, calls)
    reason = why(chat, content, calls, end, simple)
    g = chat.get("_goon") or {"n": 0, "all": 0, "done": 0, "why": ""}
    if key in K.state["stops"] or K.state.get("quitting"):
        return False
    if not reason:
            return False
    ms = _since(chat)
    done, made = _worked(ms), _made(ms)
    moved = done > g["done"] or reason == "full" and len((content or "").strip()) >= BIG
    read, was = int(chat.get("last_prompt_tokens") or 0), g
    g = {"read": read, "n": 1 if moved or not g["all"] else g["n"] + 1, "all": g["all"] + 1, "done": done, "made": made, "why": reason}
    g["row"] = 1 if done > was["done"] or reason != was.get("why") else was.get("row", 0) + 1
    g["next"], g["waits"] = was.get("next", 0) + (reason == "next"), was.get("waits", 0) + (reason in ("wait", "on"))
    if reason in ("wait", "on", "next") and made > was.get("made", 0):          # something new was made: the limits count standstill, a big job may have any number of pieces
        g["next"], g["waits"], g["all"] = int(reason == "next"), int(reason in ("wait", "on")), 1
    elif reason in ("wait", "on") and moved:          # a long plan has many pieces: each one that is done counts as progress, not as a try
        g["all"] = max(1, was["all"])
    if reason in ("wait", "on") and g["n"] > 1:          # it asks again and has done nothing: then it is the person's turn
        return False
    chat["_goon"] = g
    if g["next"] > 4 or g["waits"] > WAITS:
        return give_up(chat, emit, reason, key)
    tail = (content or "").rstrip()[-160:]
    if reason == "full" and not calls and (g["row"] > ROW or len(tail) == 160 and (content or "").count(tail) > 2):       # a text without end, or one that repeats itself
        return give_up(chat, emit, reason, key)
    if reason == "full":
        chat["last_prompt_tokens"] = max(int(chat.get("last_prompt_tokens") or 0), K.ctx_of(K.answer_model(chat)))      # the next round makes room before it asks
    if calls:                          # a tool call that was cut off: the model hears that from the step itself
        if g["n"] > TRIES or g["all"] > MOST:
            return give_up(chat, emit, reason, key)
        return False
    if g["n"] > TRIES or g["all"] > MOST:
        return give_up(chat, emit, reason, key)
    chat["messages"][-1].pop("complete", None)
    getattr(emit, "drop", lambda: None)()
    if (content or "").strip():
        emit("delta", "\n\n")
    emit("notice", "One moment, making room in the chat's memory. Your answer carries on by itself." if reason == "full" else "One moment, the work isn't finished yet. Your answer carries on by itself.")
    chat["messages"].append({"role": "user", "auto": True, "goon": reason, "content": words(chat, reason, content)})
    K.log("NOT FINISHED (%s), it goes on by itself: %d in a row, %d in this answer" % (reason, g["n"], g["all"]))
    K.save_chat(chat)
    if key in K.state["stops"]:        # pressed in this very moment
        raise K.StoppedByUser()
    return True


def cut(chat, name, model):
    """What the model reads when a step was cut off by the memory. '' = it wasn't that. Seen with a real model: a whole file in one step, three times the same end."""
    g = chat.get("_goon") or {}
    if g.get("why") != "full":
        return ""
    fixed = min(int(g.get("read") or 0), K.ctx_of(model) // 2)
    fits = max(1200, int((K.ctx_of(model) - fixed) * (0.9 if g.get("n", 1) < 2 else 0.45)))        # letters; a word part is about 3 letters of a program, so this is a third of the room, then a sixth
    lines = max(25, fits // 40)
    if name.endswith("write_file"):
        return ("Error: the file was too long for the memory that is left, so nothing was written. Write it in parts. Now: call %s with only the first part, at most about %d lines (%d letters), and make this its very last line: "
                "<<<MORE>>>\nThen for each further part: call files__edit_file with old = <<<MORE>>> and new = the next part (same size at most), again with <<<MORE>>> as the last line. In the last part leave <<<MORE>>> out." % (name, lines, fits))
    return "Error: this step was too long for the memory that is left, so nothing was done. Call %s again with much shorter text: at most about %d letters. Do big changes in several small steps." % (name, fits)


def give_up(chat, emit, reason, key=None):
    """Twice nothing came of it: say so, never "ready"."""
    if K.keepon.on(chat):          # nobody is asked to press anything
        return K.keepon.go(chat, emit, key or chat["id"], SAID[reason])
    if reason in ("empty", "next") and K.piles.waiting(chat):       # nothing goes on without a yes
        chat["_goon"].update(gave_up=True, why="waits")
        return K.piles.wait_here(chat, emit)
    sure = reason in ("full", "part", "red", "wait", "on") or not _worked(_since(chat))
    text = "I stopped here%s %s.\n\n%s What is done so far is saved. Press Continue, or write \"go on\"." % (", and the work isn't finished." if sure else ". I'm not sure everything is done.", SAID[reason], K.keepon.words(chat))
    chat["_goon"]["gave_up"] = True
    getattr(emit, "drop", lambda: None)()
    show = getattr(emit, "go", None)
    show("\n\n" + text) if show else emit("delta", "\n\n" + text)
    emit("step_limit", {"steps": 0, "text": "The text is longer than this chat's memory." if reason == "full" and not _worked(_since(chat)) else "The work isn't finished yet." if sure else "Is everything done?"})
    last = chat["messages"][-1]
    if last.pop("tool_calls", None) and not last.get("content"):      # a step that was cut off in the middle can't run
        last["content"] = ""
    last["complete"] = True
    if last.get("role") == "assistant" and not last.get("tool_calls"):
        last["content"] = ((last.get("content") if isinstance(last.get("content"), str) else "") + "\n\n" + text).strip()
    else:
        chat["messages"].append({"role": "assistant", "content": text, "complete": True})
    K.log("NOT FINISHED (%s), gave up after %d" % (reason, chat["_goon"]["all"]))
    K.save_chat(chat)
    return False


def gave_up(chat):
    return bool((chat.get("_goon") or {}).get("gave_up"))


def think_room(ctx, used):
    """tokens one round may think. A small memory was thought full twice, ten minutes, before the first step was done. A third of what is left: the work itself always finds room. 0 = the memory's size isn't known, then there is no limit, as before."""
    return max(1024, int((ctx - used) * 0.35)) if ctx and ctx > 0 else 0


SLOW, MIDDLE = 25, 40          # tokens a second: below the first one thinking is limited to a minute, below the second to two, a quicker PC thinks as it likes


def think_time(speed, works=False):
    """seconds one answer may think, from how fast this PC really writes. A 2 GB laptop thought 12 of 15 minutes about a plain question. works = a job with steps that got somewhere: twice that. 0 = no limit"""
    return 0 if not speed or speed >= MIDDLE else (60 if speed < SLOW else 120) * (2 if works else 1)


QUICK = "This PC would think for minutes, so this model answers right away."          # the page puts the button under these very words


def picked(chat):
    """The thinking level was chosen by the person, in this chat or for this model."""
    return bool(chat.get("_think_own"))


def straight(chat, level, speed, small):
    """a small model on a slow PC starts without thinking: on a 2 GB laptop it was much quicker and just as clear. What the person picked always wins."""
    return bool(small and speed and speed < SLOW and level != "off" and not picked(chat))


def own_choice(chat, level):
    """Thinking on high or max picked by the person in this chat: as long as it takes."""
    return level == "xhigh" or bool(chat.get("_think_own")) and chat["_think_own"] == level and level not in ("off", "low")


def thinking(chat, level):
    """The memory was used up by thinking alone, or everything it said stayed in the thinking part: the next try is without, or it ends the same way."""
    ms, g = chat.get("messages", []), chat.get("_goon") or {}
    if g.get("why") == "empty" and len(ms) > 1 and ms[-1].get("goon") == "empty" and str(ms[-2].get("thinking") or "").strip():
        return "off"
    if g.get("why") == "full" and len(ms) > 1 and ms[-1].get("goon") == "full" and ms[-2].get("role") == "assistant" and not str(ms[-2].get("content") or "").strip():
        return "off"
    return level


def _number():
    try:
        import about
        return about.number() or "own"
    except Exception:
        return ""


def begin(chat):
    chat.pop("_goon", None); K.keepon.begin(chat)
    T0[chat.get("id")] = time.time()


def ended(chat, how, rec=None):
    """One line for every answer that ended: numbers and the reason, never a word of the chat, no title, no file name, no chat number."""
    try:
        g, t0 = chat.pop("_goon", None) or {}, T0.pop(chat.get("id"), 0)
        getattr(K, "speed_kept", lambda *a: None)(chat, how)
        if chat.get("private") or chat.get("test"):
            return
        model = K.answer_model(chat)
        end = how or (g.get("why") if g.get("gave_up") else "") or "done"
        row = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "v": _number(), "model": K.names.label(model), "ctx": K.ctx_of(model), "used": int(chat.get("last_prompt_tokens") or 0),
               "steps": int((rec or {}).get("n") or 0), "secs": int(time.time() - t0) if t0 else 0, "end": end, "again": int(g.get("all") or 0), "gave_up": bool(g.get("gave_up"))}
        p = os.path.join(os.path.dirname(K.LOG), FILE)
        with _mx:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            old = open(p, encoding="utf-8", errors="replace").read().splitlines() if os.path.isfile(p) else []
            with open(p + ".new", "w", encoding="utf-8") as f:
                f.write("\n".join(old[-ROWS + 1:] + [json.dumps(row, ensure_ascii=False)]) + "\n")
            os.replace(p + ".new", p)
    except Exception as e:
        K.log("how an answer ended couldn't be written down: %s" % type(e).__name__)


ALL_OF = re.compile(r"(?:get-process|gps|ps)\b[^;|]*\b(?:pythonw?|kryosuite)\b[^;|]*\|[^;]*\b(?:stop-process|spps|kill)\b|\b(?:stop-process|spps|kill)\b[^;|]*-(?:name|processname|n)\b[^;|]*\b(?:pythonw?|kryosuite)\b|taskkill[^;|&]*/im\s*\W*(?:pythonw?|kryosuite)\b", re.I)


def ends_all(name, args):
    """, seen with a real model: to restart its own window it ended every Python program of the PC. That hits KryoSuite itself (a job then dies without a word) and other people's work."""
    if name.split("__")[-1] != "run_command" or not ALL_OF.search(str(args.get("command") or "")):
        return ""
    return ("Nothing was run: this would end every program of that kind on this PC, KryoSuite included, and stop your own work. End only the program you started: "
            "$p = Start-Process ... -PassThru, later Stop-Process -Id $p.Id. If you don't have its number, leave it open. Then go on with the job.")
