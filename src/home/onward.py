# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""A long job isn't cut off by a number any more (one job stopped at step 300 and waited for him).
At the usual number of steps (30, Hands-off 300), and then every 30 steps, this file looks whether the job really gets anywhere. If so, it goes on without a word. If not, the model is told once to do it another way; when that doesn't help it stops, says why, and there is the Continue button.
"Something was changed" is not a sign of that. A STRONG sign is: a check or test that works now and didn't before, more that passes, fewer faults, something new that runs or was made for the first time.
Two safeguards when there is none: after 120 steps the model is asked whether the changes bring the job nearer, and only a clear yes counts; after 300 steps it ends, whatever the model says (a job in which nothing can be tested: only when it came nearer and something named is still missing it goes on). So it is never worse than the fixed 300.
And every 300 steps, even when all is well, the model is asked what is still missing: nothing = the job is brought to its end, three times the same = it stops. In doubt it stops, as before. Everything it knows is kept in the chat, so a restart in the middle doesn't begin again."""
import difflib, glob, hashlib, os, re, shutil, time
import nogo
import goon, kept, older, shorten

K = None
BLOCK, WIDE = 30, 60             # steps between two looks; how far back the first look of a Hands-off job goes, and how long before the usual end it is
ASKS, HARD = 120, 300            # so many steps without a strong sign: ask the model; end
FIRSTS = 10                      # so often "it ran for the first time" is a strong sign, until something gets better that was there already
READS = 2                        # so often reading alone is enough
FAILS = 3                        # so many failed runs of the same thing, and none better: changing files doesn't count
ERRORS = 3                       # so often always another error counts as moving on
MANY = 10                        # so many new files since the last look: are they needed at all?
SPACE = 500 * 2 ** 20            # less room on the drive than this: no more steps by itself


def start(k):
    global K
    K = k; older.start(k)


def _on(chat):
    return "KRYO_STEP_LIMIT" not in os.environ          # the app's own test of the limit


def _text(m):
    c = m.get("content")
    return (" ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")).strip()


def _last(chat):
    """The place of the person's newest message (also "Continue"): there the counting begins."""
    ms = chat.get("messages", [])
    return next((i for i in range(len(ms) - 1, -1, -1) if ms[i].get("role") == "user" and not ms[i].get("auto") and not ms[i].get("mid")), 0)


def _mem(chat):
    at, L = _last(chat), chat.get("_onward")
    if not isinstance(L, dict) or L.get("at") != at:
        L = chat["_onward"] = {"at": at, "i": at, "n": 0, "strong": 0, "asked": 0, "firsts": 0, "fails": {}, "was": {}, "worked": 0, "last": 0, "open_at": 0, "open": [], "closing": False, "out": "", "seen": [], "best": {}, "w": [], "made": 0, "reads": 0, "errors": 0, "looks": 0, "warned": False, "why": ""}
    return L


def further(chat):
    """Is it past the usual number of steps? Then the display says "Step 412" and no longer "of 420"."""
    L = chat.get("_onward")
    return bool(isinstance(L, dict) and L.get("looks") and _on(chat))


def _hash(*a):
    return hashlib.sha1("|".join(map(str, a)).encode("utf-8", "replace")).hexdigest()[:12]


COPIES = re.compile(r"(?m)^[^\n]*\.bak-\d{8}-\d{6}(?:-\d+)?(?::\d+:[^\n]*)?[ \t\r]*(?:\n|\Z)")          # the safety copies KryoSuite itself puts beside a file


def _flat(t):
    """Another number, time or folder is not another text."""
    return re.sub(r"\s+", " ", re.sub(r"\d+", "", re.sub(r"[A-Za-z]:[\\/][^\s\"']+", "", t.lower()))).strip()


def _new(L, h):
    if h in L["seen"]:
        return False
    L["seen"].append(h)
    del L["seen"][:-3000]
    return True


def _inside(p):
    if nogo.far(p) and not K.allowed_file(p):
        return ""
    try:
        if os.path.getsize(p) > 2_000_000:
            return "large " + _hash(os.path.getsize(p))
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _program(cmd):
    return bool(re.search(r"(?i)\.(?:py|pyw|js|mjs|ts|ps1|bat|cmd|sln|csproj|exe)\b|-m\s+[\w.]+|\b(?:npm|pnpm|yarn|dotnet|cargo|go|node|make|gradle|mvn)\s", cmd))


def _what(cmd):
    """What is being run, however it is written: "cd x; python -m pytest -v" and "pytest" are the same."""
    x = (re.findall(r"([\w.-]+\.(?:py|pyw|js|mjs|ts|ps1|bat|cmd|sln|csproj|exe))\b", cmd, re.I) or re.findall(r"-m\s+([\w.]+)", cmd)
         or re.findall(r"\b((?:npm|pnpm|yarn|dotnet|cargo|go|node|make|gradle|mvn)\s+(?:run\s+)?[\w:-]+)", cmd))
    return x[-1].lower() if x else (re.split(r"[;&|]+", cmd)[-1].split() or [""])[0].strip("\"'").lower()


BAD = re.compile(r"(?i)\b(\d+)\s+(?:tests?\s+)?(?:failed|failures?|failing|errors?|wrong)\b")
GOOD = re.compile(r"(?i)\b(\d+)\s+(?:tests?\s+)?(?:passed|passing|ok|good|succeeded)\b")


def _error(t):
    """The one line that says what is wrong."""
    lines = [l.strip() for l in t.splitlines() if l.strip()]
    return next((l for l in reversed(lines) if re.search(r"(?i)\w*(?:error|exception|failed|fehler)\b", l)), lines[-1] if lines else "")[:200]


def _run(L, r, cmd, t):
    """A command: did it work, and is that better than ever before?"""
    x = re.match(r"exit (-?\d+)\s*", t)
    if not x:
        return
    key, rest = _what(cmd), t[x.end():]
    L["out"] = (key + ": " + rest.strip())[:400]
    bad, good = sum(map(int, BAD.findall(rest))), sum(map(int, GOOD.findall(rest)))
    was = L["best"].get(key)
    if x[1] == "0" and not bad:
        r["ok"] = key
        r["better"] = bool(was) and (was[0] > 0 or good > was[1])                 # it failed until now and works, or more of it works than ever
        r["first"] = not was and _program(cmd)
        L["best"][key] = [0, max(good, was[1] if was else 0)]
        L["fails"].pop(key, None)
        return
    if not rest.strip():                                   # "nothing found" ends like this, too
        return
    r["bad"], r["err"] = key, _error(rest)
    r["newerr"] = _new(L, _hash("err", key, _flat(r["err"])))
    bad = bad or 10 ** 6
    r["better"] = bool(was) and was[0] > 0 and (bad < was[0] < 10 ** 6 or good > was[1])
    L["best"][key] = [min(bad, was[0]) if was else bad, max(good, was[1] if was else 0)]
    L["fails"][key] = 0 if r["better"] else L["fails"].get(key, 0) + 1
    while len(L["best"]) > 200:
        L["fails"].pop(next(iter(L["best"])), None)
        L["best"].pop(next(iter(L["best"])))


def _note(chat, L):
    """Writes down what the newest steps brought. Reads only what came since the last time."""
    ms = chat.get("messages", [])
    fresh, L["i"] = ms[L["i"]:], len(ms)
    tools = [m for m in fresh if m.get("role") == "tool"]
    if not tools:
        return
    calls = {c.get("id"): (c.get("function") or {}).get("arguments") for m in fresh for c in m.get("tool_calls") or []}
    L["n"] += 1
    moved = False
    for m in tools:
        name, t = str(m.get("name") or "").split("__")[-1], _text(m)
        a = str(calls.get(m.get("tool_call_id")) or "")
        r = {"n": L["n"]}
        for x in L["w"]:                                   # a new file that is used later on: read, changed, started, named in another one
            if x.get("made") and not x.get("used") and os.path.basename(x["made"]).lower() in a.lower():
                x["used"] = True
        p = re.match(r"(?:written|edited): (.+?)\s*(?:\n|$)", t) if name in ("write_file", "edit_file") else None
        if p:
            p = p[1]
            r["file"], h = os.path.basename(p), _flat(_inside(p))
            baks = [] if nogo.far(p) and not K.allowed_file(p) else sorted(glob.glob(glob.escape(p) + ".bak-*"))
            if p not in L["was"] and len(L["was"]) < 40:
                L["was"][p] = baks[-1] if baks else ""     # how it looked before, for the question to the model
            first = name == "write_file" and not baks
            own = _new(L, _hash("file", p.lower(), h))     # this file has never been like this before
            r["change"] = own and (not first or _new(L, _hash("file", h)))          # and a new one isn't the copy of another
            r["back"] = not own
            if first:
                r["made"] = p
                L["made"] += 1
        elif re.match(r"(?i)\s*(?:error|blocked|not done|not run|skipped)\b", t):
            r["err"] = name.replace("_", " ") + ": " + t.splitlines()[0][:200]
        elif name == "run_command":
            _run(L, r, a, t)
            r["new"] = _new(L, _hash(name, _flat(COPIES.sub("", t[:200000]).strip()[:30000])))
        else:
            made = re.findall(r"(?m)^made: (.+?)\s*$", t) if nogo.MAKER.match(str(m.get("name") or "")) else []
            r["change"] = bool(made) and _new(L, _hash("made", *made, *[_hash(_inside(x)) for x in made]))
            r["first"] = r["change"]
            r["new"] = _new(L, _hash(name, COPIES.sub("", t[:200000]).strip()[:30000]))
        moved = moved or r.get("change") or r.get("better")
        if r.get("better") or r.get("first") and L["firsts"] < FIRSTS:
            L["firsts"] = 0 if r.get("better") else L["firsts"] + 1
            L.update(strong=L["n"], warned=False, asked=L["n"], was={})
        L["w"].append({k: v for k, v in r.items() if v})
    L["w"] = [x for x in L["w"] if x["n"] > L["n"] - WIDE]
    if moved and chat.get("_goon"):                        # a "next I'll ..." every now and then in a job that moves is no reason to end it
        chat["_goon"].update(all=min(chat["_goon"].get("all", 0), 1), next=0)


ASK = """A helper works on a job for somebody and keeps making new files. Decide whether these files are part of what was asked for.
NEEDED = the job asks for them, or the finished result needs them.
NOT = notes, copies, trials, empty shells or more of the same that nobody asked for.

The job:
<<
%s
>>
Files made so far: %d. The newest ones:
%s

Answer with one word only, NEEDED or NOT."""


def _needed(chat, L, made):
    """Only the job itself can tell whether 200 new files are the result or rubbish. No clear answer = not needed."""
    rows = "\n".join("- %s: %s" % (os.path.basename(p), re.sub(r"\s+", " ", _inside(p)[:160])) for p in made[-12:])
    try:
        said = K.quick(K.answer_model(chat), ASK % (shorten.middle(goon.wish_of(chat), 4000), L["made"], rows), 600, temp=0, limit=300) or ""
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        K.log("onward: no answer: %s" % type(e).__name__)
        return False
    return bool(re.match(r"\W*needed\b", said, re.I))


NEARER = """A helper works on a job for somebody. For a long time no check or test has turned out better. Decide whether what was changed in the last %d steps brings the job nearer to its end.
NEARER = these changes are parts of what was asked for, and each one adds something.
NOT = the same thing is written again and again in other words, notes about the work, trials, or changes that don't help. Also when you aren't sure.

The job:
<<
%s
>>
What was changed (- before, + now):
%s
What was run last: %s

Answer with one word only, NEARER or NOT."""


def _nearer(chat, L):
    """The model sees the changes themselves, not what it said about them. No clear yes = no; no answer at all isn't a no, only the third time in a row."""
    rows = []
    for p, old in list(L["was"].items())[-6:]:
        d = [x for x in difflib.unified_diff(_inside(old).splitlines()[:3000] if old else [], _inside(p).splitlines()[:3000], n=0, lineterm="") if not x.startswith(("---", "+++", "@@"))]
        rows.append("[%s%s]\n%s" % (os.path.basename(p), "" if old else ", new", shorten.middle("\n".join(d), 1500) or "(the same as before)"))
    if not rows:
        return False
    ran = next((x["err"] if x.get("bad") else x["ok"] + " worked" for x in reversed(L["w"]) if x.get("bad") or x.get("ok")), "nothing")
    try:
        said = K.quick(K.answer_model(chat), NEARER % (L["n"] - L["asked"], shorten.middle(goon.wish_of(chat), 4000), "\n".join(rows), ran), 600, temp=0, limit=300) or ""
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        K.log("onward: no answer: %s" % type(e).__name__)
        L["mute"] = L.get("mute", 0) + 1
        return L["mute"] < 3
    L.update(asked=L["n"], was={}, mute=0)
    return bool(re.match(r"\W*nearer\b", said, re.I))


MISSING = """A helper works on a job for somebody. What of the job is still missing? Look only at what was asked for; more tests, notes or polish that nobody asked for are not missing.

The job:
<<
%s
>>
What is done, as far as it was written down:
%s
Files changed last: %s
What was run last: %s
Your answer last time: %s

Answer with one short line: the most important thing that is still missing, with the number of what is still to be done when there is one. When it is still the same as last time, answer with the same words. When nothing is missing, answer with one word only: NOTHING."""
REPORT = "(KryoSuite, not the user: everything that was asked for seems to be done. Check that quickly against the request below. If something really is missing, do just that. Otherwise make no more changes, tell the user shortly what is ready and where it is, and stop. Don't mention this message.\nThe user's request, word for word:\n%s)"


def _same(a, b):
    """The same thing said a little differently. Another number is another answer: then it moves."""
    x, y = set(re.findall(r"\w+", a.lower())), set(re.findall(r"\w+", b.lower()))
    return {w for w in x if w.isdigit()} == {w for w in y if w.isdigit()} and len(x & y) * 10 >= len(x | y) * 6


def _missing(chat, L):
    """Every 300 steps, even when all looks well: a job can also collect good signs for ever. '' = go on, otherwise why it ends."""
    try:
        said = K.quick(K.answer_model(chat), MISSING % (shorten.middle(goon.wish_of(chat), 4000), shorten.middle(chat.get("summary") or "-", 3000), ", ".join(dict.fromkeys(x["file"] for x in reversed(L["w"]) if x.get("file"))) or "-", L["out"] or "-", (L["open"] or ["-"])[-1]), 600, temp=0, limit=300) or ""
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        K.log("onward: no answer: %s" % type(e).__name__)
        said = ""
    said = re.sub(r"\s+", " ", said).strip()[:300]
    L["open_at"] = L["n"]
    if re.match(r"\W*nothing\W*$", said, re.I):
        if L["closing"]:
            return "everything that was asked for seems to be done, but it went on working"
        L.update(closing=True, open=[])
        chat["messages"].append({"role": "user", "auto": True, "onward": True, "content": REPORT % shorten.middle(goon.wish_of(chat), 6000)})
        K.save_chat(chat)
        return ""
    L["closing"] = False
    L["open"] = (L["open"] if L["open"] and _same(L["open"][-1], said) else []) + [said]
    if len(L["open"]) >= 3:
        return "the same thing has been missing for %d steps: %s" % (2 * HARD, said or "it couldn't say what")
    return ""


def _look(chat, L, back):
    """'' = it gets somewhere. Otherwise the reason why not, in plain words."""
    alone = L["n"] - L["strong"]
    if alone >= HARD and not L["best"]:                    # 0.2.24 (A5): a job of texts, tables or pages runs no test that could turn out better. Two clear answers count instead: it came nearer, and this is still missing
        why = _near(chat, L, back)
        if why:
            return why
        if not _nearer(chat, L):
            return "files were changed for %d steps, but that didn't bring the job nearer" % alone
        n = L["n"]; why = _missing(chat, L)
        if not why:
            L.update(strong=n, asked=n, warned=False)
        return why
    if alone >= HARD:
        return _near(chat, L, back) or "in the last %d steps no check, no test and no result turned out better than before" % alone
    why = _near(chat, L, back)
    if not why and alone >= ASKS and (L["warned"] or L["n"] - L["asked"] >= ASKS):
        if not _nearer(chat, L):
            return "files were changed for %d steps, but that didn't bring the job nearer" % alone
        L["warned"] = False                                # a clear yes, and never for longer than HARD
    return why


def _near(chat, L, back):
    """What the newest steps show by themselves."""
    w = [x for x in L["w"] if x["n"] > L["n"] - back]
    files, made = [x for x in w if x.get("change")], [x["made"] for x in w if x.get("made")]
    better, bad = any(x.get("better") for x in w), {}
    for x in w:
        if x.get("bad"):
            bad.setdefault(x["bad"], []).append(x)
    if better:
        L["errors"] = 0
    for key, rows in bad.items():
        if len(rows) >= FAILS and not better and not any(x.get("ok") == key for x in w):
            if len({_flat(x["err"]) for x in rows if x.get("newerr")}) >= FAILS and L["errors"] < ERRORS:          # each time another error: perhaps one after the other gets solved
                L["errors"] += 1
                continue
            return "%s was run %d times in the last %d steps and never got better. It says: %s" % (key, len(rows), back, rows[-1]["err"])
        if not better and L["fails"].get(key, 0) >= 2 * FAILS and (L["errors"] >= ERRORS or not any(x.get("newerr") for x in rows)):          # seldom, but all the time
            return "%s failed %d times and never got better. It says: %s" % (key, L["fails"][key], rows[-1]["err"])
    unused = [x for x in files if x.get("made") and not x.get("used")]
    if files and not better and (len(unused) == len(files) or len(made) >= MANY) and not _needed(chat, L, made):
        return "the last %d steps only made new files that the job doesn't need (%s)" % (back, ", ".join(os.path.basename(p) for p in made[-3:]))
    if files or better:
        L["reads"] = 0
        return ""
    if w and sum(bool(x.get("new")) for x in w) * 3 >= len(w) and L["reads"] < READS:
        L["reads"] += 1
        return ""
    errs = [_flat(x["err"]) for x in w if x.get("err")]
    top = max(set(errs), key=errs.count) if errs else ""
    if errs and errs.count(top) >= FAILS:
        return "the same error came %d times in the last %d steps: %s" % (errs.count(top), back, next(x["err"] for x in reversed(w) if x.get("err") and _flat(x["err"]) == top))
    turned = [x["file"] for x in w if x.get("back")]
    if len(turned) >= FAILS:
        return "%s was changed back and forth between the same versions" % max(set(turned), key=turned.count)
    return "the last %d steps brought nothing new" % back


OTHER = ("(KryoSuite, not the user: this job doesn't get any further: %s.\nStop doing it that way. Think about the cause, then do it in a clearly different way: another tool, another way of doing it or a simpler build. You decide which, don't ask. If the same failure keeps coming, first make the smallest case that shows it and look whether the test or the program is wrong. Never weaken a test, and don't call it a limit unless a second way shows the same. "
         "If the job is finished already, or it can't be done, say so plainly and stop. Don't mention this message.\nThe user's request, word for word:\n%s)")


def step(chat, key, at, limit):
    """Before each step, at = its number since the start or a restart. -> the limit that counts now, or 0 = stop() says why and it ends."""
    if not _on(chat) or key in K.state["stops"]:
        return limit
    try:
        L = _mem(chat)
        _note(chat, L)
        hours, now = float(K.settings().get("job_hours") or 0), time.time()
        L["worked"] += max(0, now - L["last"]) if at and L["last"] else 0          # only while it works, not while the PC was off
        L["last"] = now
        if hours > 0 and L["worked"] > hours * 3600:
            L["why"] = "the time you set for one job (%g hours) is over" % hours; L["hard"] = True
            return 0
        if at == 0 and L["n"]:                             # KryoSuite was started again in the middle: the count goes on, it doesn't begin again
            return BLOCK if L["looks"] else max(1, limit - L["n"])
        early = limit > BLOCK and limit - at == WIDE and not L["looks"]          # Hands-off: a word in time, but nothing ends before the usual number of steps
        if at < limit and (not early or L["strong"] or K.state["inject"].get(chat.get("id"))):
            return limit
        if K.engine_is_off() or not K.places.mine and K.gamemode.on():
            return limit
        if K.state["inject"].get(chat.get("id")):          # the person has just said something: that comes first
            return at + BLOCK
        if not early and shutil.disk_usage(os.path.splitdrive(os.path.abspath(K._roots(chat)[0]))[0] + os.sep).free < SPACE:
            L["why"] = "the drive is nearly full"; L["hard"] = True
            return 0
        why = _look(chat, L, WIDE if not L["looks"] and L["n"] > WIDE else BLOCK)
        L["looks"] += not early
        K.run_log(chat, {"event": "onward", "steps": L["n"], "moved": not why, "warned": L["warned"]})
        if key in K.state["stops"]:
            return limit
        if early and not why:
            return limit
        if not why and L["n"] - L["open_at"] >= (ASKS if L["closing"] else HARD):          # "nothing is missing" can be wrong: then it has had time to go on
            why = L["why"] = _missing(chat, L)
            if why:
                return 0
        if why and (L["warned"] or L["n"] - L["strong"] >= HARD):
            L["why"] = why
            return 0
        if why:
            L["warned"] = True
            chat["messages"].append({"role": "user", "auto": True, "onward": True, "content": OTHER % (why, shorten.middle(goon.wish_of(chat), 6000))})
            K.save_chat(chat)
        if early:
            return limit
        v = K.rounds.LIVE.get(key)
        if v:
            v.rec.pop("lim", None)
        return at + BLOCK
    except Exception as e:
        if type(e).__name__ == "StoppedByUser":
            raise
        K.log("onward: %s" % type(e).__name__)          # a fault in here must never cost anybody their job: then it is as before
        return limit


def stop(chat, emit, key):
    """It says why, and there is one button."""
    L = _mem(chat)
    text = "I stopped here after %d steps, because %s.\n\n%s What is done so far is saved. Press Continue, or write \"go on\". You can also tell me what I should do differently." % (L["n"], L["why"].rstrip("."), K.keepon.words(chat))
    K.rounds.limit_hit(key)                                # not "finished", also in the list of the steps
    getattr(emit, "drop", lambda: None)()
    show = getattr(emit, "go", None)
    show("\n\n" + text) if show else emit("delta", "\n\n" + text)
    chat["messages"].append({"role": "assistant", "content": text, "complete": True})
    emit("step_limit", {"steps": L["n"], "text": "This job didn't get any further by itself."})
    K.run_log(chat, {"event": "step_limit", "steps": L["n"]})
    K.save_chat(chat)


def messages(chat):
    """What the model gets to read. A very long summary is shortened only there, the chat keeps all of it: many summaries one after the other would fill its memory."""
    if not chat.get("summary") or not _on(chat):
        return K.to_api_messages(chat)
    room = max(6000, K.ctx_of(K.answer_model(chat)) or 0)          # letters: about a quarter of the memory
    _wish(chat, room); older.beside(chat, room)
    msgs, root = K.to_api_messages(chat)
    if len(chat["summary"]) > room and len(msgs) > 1 and msgs[1]["role"] == "system":
        msgs[1] = dict(msgs[1], content=shorten.middle(msgs[1]["content"], room))
    said = "" if (K.manage.on(chat) if getattr(K, "manage", None) else None) else _said(chat, max(3000, room // 6), any(m.get("wish") and not m.get("manage") and goon.wish_of(chat)[:300] in str(m.get("content")) for m in chat["messages"][chat.get("summary_upto", 0):]))          # a project sheet has them already
    held = kept.words(chat, max(2500, room // 8))
    if said and len(msgs) > 1 and msgs[1]["role"] == "system":
        msgs[1] = dict(msgs[1], content=msgs[1]["content"] + "\n\nThe user's own messages from that older part, word for word. They are for looking things up; the newest message in the chat counts. What they asked for and never took back still holds:\n" + kept.without(chat, said))
    if held and len(msgs) > 1 and msgs[1]["role"] == "system":
        msgs[1] = dict(msgs[1], content=msgs[1]["content"] + held)
    return msgs, root


def _said(chat, room, there=False):
    """0.2.24 (F3): a summary says things in its own words, and after three of them "a tool that sorts by date" can be another program. The first message stays, then the newest that fit."""
    ms = chat["messages"][:chat.get("summary_upto", 0)]
    mine = [t for m in ms if m.get("role") == "user" and not m.get("auto") for t in [str(m.get("said") or "") if m.get("mid") else _text(m).split("\n\n[Attached file ")[0].strip()] if t and not goon.AGAIN.match(t) and len(t.split()) > 2]
    if there:          # the request stands word for word right behind this, once is enough
        wish = goon.wish_of(chat); mine = [t for t in mine if t.strip() != wish]
    if not mine:
        return ""
    out = [shorten.middle(mine[0], room // 2)]; left = room - len(out[0]); tail = []
    for t in reversed(mine[1:]):
        t = shorten.middle(t, 1500)
        if len(t) > left:
            break
        tail.insert(0, t); left -= len(t)
    return "\n".join("- " + t for t in out + (["[...]"] if len(tail) < len(mine) - 1 else []) + tail)


def _wish(chat, room):
    """The older part was summed up, and the request with it. Then the model gets the request again, letter for letter, once after each summing up."""
    upto = chat.get("summary_upto", 0)
    ms, at = chat["messages"], _last(chat)
    if any(m.get("wish") for m in ms[upto:]) or at >= upto and not goon.AGAIN.match(_text(ms[at])):
        return
    ms.append({"role": "user", "auto": True, "wish": True, "content": "(KryoSuite, not the user: the older part of this chat was summed up to make room. The user's request, word for word:\n%s\nGo on with it where you are. Don't start again and don't mention this message.)" % shorten.middle(goon.wish_of(chat), max(6000, room // 2))})
