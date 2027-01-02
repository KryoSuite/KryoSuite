# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""What KryoSuite does by itself (0.2.19): "every Monday at 9 look up ...", "remind me every morning at 8 to ...". One card, one yes, a chat of its own for each plan.
The plans are routines like the ones before and stand in the same file; this file keeps that file (one lock), the clock and the chats. The words are read in when.py."""
import contextlib, datetime, hashlib, json, os, re, threading, time, traceback, uuid
import when

K = None
LOCK, WAKE = threading.RLock(), threading.Event()
SOON = 900                      # up to so many seconds late it is simply done
_run = {"start": time.time(), "tick": None, "gaps": [], "live": set(), "cards": {}, "told": {}, "wrote": {}}
LIKE = ("model", "harness", "kind", "groups", "thinking", "project", "private", "skills", "plain", "gui_keep_model")
GONE = "KryoSuite was closed or the PC was off"
FOREIGN = re.compile(r"\b(?:cada|todos\s+los|todas\s+las|tous\s+les|toutes\s+les|chaque|ogni|tutti\s+i|elke|iedere|hver|varje|ka\u017cd\w+|\u043a\u0430\u0436\u0434\w+)\b", re.I)


def start(k):
    global K
    K = k


def _read():
    rts = K.load_routines()
    for f in (K.ROUTINES_FILE, K.PLANS_FILE):
        if K.safe_json.held(f):              # another program holds it: that is not "none", so nothing is written over it
            K.safe_json.forget(f)
            raise K.safe_json.InUse(os.path.basename(f))
    return rts


@contextlib.contextmanager
def book(bad=None):
    """The plans, to read and to change: nobody else writes in between, and what was changed is saved at the end. bad = a list for what went wrong while saving, for somebody who can go on without it."""
    with LOCK:
        rts = _read(); was = json.dumps(rts, sort_keys=True)
        yield rts
        if json.dumps(rts, sort_keys=True) != was:
            try:
                K.save_routines(rts)
            except OSError as e:
                if bad is None:
                    raise
                bad.append(type(e).__name__)


def _surely(rid, f):
    """A change that must get through, also when the drive is full or the file is held for a while."""
    for n in range(120):
        try:
            with book() as rts:
                if rid in rts:
                    f(rts[rid])
                return
        except OSError:
            if K.state.get("quitting"):
                return
            time.sleep(5)


def _sched(r):
    return r.get("schedule") or K.parse_schedule(r.get("schedule_text", "@daily"))


def _day(t, h12=False, year=False):
    d = datetime.datetime.fromtimestamp(t)
    return "%s, %d %s%s, at %s" % (when.NAMES[d.weekday()], d.day, when.MNAMES[d.month - 1], " %d" % d.year if year or d.year != datetime.datetime.now().year else "", when.clock(d.strftime("%H:%M"), h12))


def _when(r, now):
    """The next time. One that was served already doesn't come again when the clock is set back a little."""
    s, d = _sched(r), r.get("served") or 0; t = when.next_time(s, now)
    return when.next_time(s, d) if t and t <= d < now + 3700 and s.get("kind") == "times" else t


def _next(r, now):
    """Works out the next time. A single one that is over is switched off."""
    r["next_run"] = _when(r, now)
    if not r["next_run"]:
        r["enabled"], r["over"] = False, _sched(r).get("kind") != "unread"


def _last(s, due, now):
    """The newest of the times that went by."""
    for _ in range(2000):
        t = when.next_time(s, due) if s.get("kind") != "every" else now + 1
        if not t or t > now:
            break
        due = t
    return due


def _off(due):
    """Was KryoSuite closed, or the PC asleep, at that time?"""
    return due < _run["start"] or any(a < due <= b for a, b in _run["gaps"])


def busy():
    why = K.routine_can_run()
    return why or ("something is being made" if K.create_api.GATE.making else None)


# ---------------------------------------------------------------- the clock
def _cut(r, now):
    """It was cut off. An answer that had begun is carried on by KryoSuite itself, so it isn't begun again. One that hadn't stays due: it is done, or offered."""
    r["running"] = False
    if r.pop("begun", None) or not r.get("plan"):
        r.pop("run_once", None); _next(r, now)
        if r.get("plan"):
            r["new"] = True


def reset():
    """At the start: nothing is running any more."""
    with book() as rts:
        for r in rts.values():
            if r.get("running"):
                _cut(r, time.time())


def loop():
    while not K.state.get("quitting"):
        wait = 30
        try:
            wait = step(time.time())
        except Exception:
            K.log("ROUTINES LOOP ERR " + traceback.format_exc())
        WAKE.wait(max(.5, min(30, wait))); WAKE.clear()


def step(now):
    """One look at the clock. -> seconds until it is worth looking again"""
    if _run["tick"] is not None and now - _run["tick"] > 120:
        _run["gaps"] = _run["gaps"][-19:] + [(_run["tick"], now)]
    _run["tick"] = now; go, says, wait, no, bad = None, [], 30, None, []
    with book(bad) as rts:
        for rid, r in rts.items():
            if r.get("running") and rid not in _run["live"]:
                _cut(r, now)                 # what did it is gone
            if r.get("deleted") or r.get("running") or not (r.get("enabled", True) or r.get("run_once")):
                continue
            s, due = _sched(r), r.get("next_run") or 0
            if now < due:
                if s.get("kind") == "every" and due - now > (s.get("minutes") or 60) * 60 + 7200:
                    r["next_run"] = due = when.next_time(s, now)          # the clock was wrong then
                elif s.get("kind") == "times":
                    r["next_run"] = due = min(due, _when(r, now) or due)
                wait = min(wait, due - now); continue
            if r.get("plan") and r.get("kind") == "remind":
                says.append((rid, dict(r), _last(s, due, now))); continue
            if r.get("plan") and not r.get("run_once") and s.get("kind") != "every" and now - due > SOON and _off(due):
                first = not r.get("offer"); r["offer"] = _last(s, due, now); _next(r, now)          # several that went by are one offer
                if first:
                    says.append((rid, dict(r), None))
                continue
            if r.get("missed") == "skip" and not r.get("run_once") and now - due > ((s.get("minutes") or 60) * 60 if s.get("kind") == "every" else 86400):
                _next(r, now); continue
            if go or _run["live"]:
                wait = min(wait, 5); continue             # one at a time
            no = busy() if no is None else no
            if no:
                no = no or ""; wait = min(wait, 10); continue
            r["running"], go = True, rid; r.pop("begun", None)
            if r.get("plan") and not r.get("run_once"):
                r["served"] = _last(s, due, now)
    if bad:                                  # 0.2.20: the drive is full. Reminders come all the same, the rest stays due until it can be written down
        go, says, wait = None, [x for x in says if x[2]], min(wait, 10)
        if not _run.get("full"):
            K.log("everyday: the plans can't be saved right now (%s)" % bad[0])
    _run["full"] = bool(bad)
    for rid, r, due in says:
        try:
            if not (remind(rid, r, due, now) if due else offered(rid, r)):
                wait = 5
        except Exception:
            K.log("everyday ERR " + traceback.format_exc()); wait = 30
    _run["tick"] = time.time()               # writing may have taken a while; that isn't sleep
    if go:
        _run["live"].add(go); plan = rts[go].get("plan"); threading.Thread(target=_work, args=(go, plan), daemon=True).start()
    return wait


def _work(rid, plan):
    try:
        (work if plan else K.routine_worker)(rid)
    except Exception:
        K.log("ROUTINE ERR " + traceback.format_exc())
        _surely(rid, lambda r: (r.update(running=False), _next(r, time.time())))
    finally:
        _run["live"].discard(rid); WAKE.set()


# ---------------------------------------------------------------- the chat of a plan
def _new_chat(r, rid, messages=()):
    c = {"id": "routine" + uuid.uuid4().hex[:8], "title": ("Reminder: " if r.get("kind") == "remind" else "") + r["name"], "messages": list(messages), "created": time.time(), "model": K.loaded_or_default(), "harness": "direct", "kind": "chat",
         "groups": list(K.settings()["default_groups"]), "thinking": K.settings()["thinking"], "project": None, "private": False, "skills": [], "test": False}
    c.update({k: v for k, v in (r.get("like") or {}).items() if k in LIKE}); c.update(plan=rid, handsoff=True, **({"summary": "KryoSuite does something by itself in this chat. " + messages[-1]["content"], "summary_upto": len(messages)} if messages else {}))      # careful rules: risky steps are set aside there. Full control is off until a person switches it on in this chat
    K.save_chat(c)
    return c


def _chat(rid, r):
    """The chat of this plan, held for us. None = somebody is writing there."""
    cid = r.get("chat") or ""; c = K.wait_chat(cid) if cid else None
    if not c:
        c = _new_chat(r, rid); cid = c["id"]
        _surely(rid, lambda x: x.update(chat=cid))
    held = 0 if cid in K.resume_list()["active"] else K.claim(cid)
    if not held:
        return None
    HELD[cid] = held
    try:
        return K.wait_chat(cid) or c
    except BaseException:
        _free(cid); raise


HELD = {}         # chat -> the number of our place there: the answer that comes after ours is never freed by us


def _free(cid):
    K.release(cid, HELD.pop(cid, 0))


def _add(c, text, **more):
    m = dict({"role": "assistant", "content": text, "complete": True, "time": time.time()}, **more)
    c.setdefault("messages", []).append(m); K.save_chat(c)
    K.publish("message", {"index": len(c["messages"]) - 1, "role": m["role"], "text": text[:4000], "source": "routine"}, c["id"])


def _tell(rid, r, kind, cid, **more):
    K.publish("everyday", dict({"id": rid, "kind": kind, "name": "" if (r.get("like") or {}).get("private") else r["name"], "private": bool((r.get("like") or {}).get("private"))}, **more), cid)


def _pip(r, text):
    if (r.get("like") or {}).get("private"):
        return
    try:
        import local_api
        f = next((getattr(local_api, n) for n in ("say", "announce", "notify") if hasattr(local_api, n)), None)
        if f:
            f(text)
    except Exception:
        pass


def remind(rid, r, due, now):
    """A reminder needs no model and no graphics card, so it comes in time, also during a game. -> False = its chat is in use, it is written there in a moment"""
    late = now - due > SOON
    if _run["told"].get(rid) != due:
        _run["told"][rid] = due; _tell(rid, r, "remind", r.get("chat"), late=_day(due, r.get("h12")) if late else ""); _pip(r, "Reminder: " + r["name"])
    c = None if _run["wrote"].get(rid) == due else _chat(rid, r)
    if not c and _run["wrote"].get(rid) != due:
        return False
    try:
        old = [m for m in c["messages"] if m.get("by") == "remind"] if c else []
        if len(old) > 200:                   # every hour for months: the oldest of these lines make room
            drop = {id(m) for m in old[:-100]}; c["messages"] = [m for m in c["messages"] if id(m) not in drop]; c.pop("summary", None); c.pop("summary_upto", None)
        if c:                                # 0.2.20: once, also when the drive is full and the plan can't be saved
            _run["wrote"][rid] = due
            _add(c, "**%s**%s" % (r["prompt"], "\n\nThis was due on %s, but %s." % (_day(due, r.get("h12")), GONE if _off(due) else "it couldn't be shown then") if late else ""), by="remind")
        if c and not any(m.get("role") == "user" for m in c["messages"][c.get("summary_upto") or 0:]):
            c["summary"], c["summary_upto"] = "KryoSuite reminds the person by itself in this chat, %s: %s. The last time was %s." % (when.say(_sched(r)), r["prompt"], _day(time.time())), len(c["messages"]); K.save_chat(c)
    finally:
        if c:
            _free(c["id"])

    def done(x):
        x["last_run"], x["new"], x["served"] = time.time(), True, due; x.pop("run_once", None); _next(x, time.time())
    try:
        with book() as rts:
            if rid in rts:
                done(rts[rid])
    except OSError:                          # tried again in a moment; the other reminders don't wait for it
        return False
    return True


def offered(rid, r):
    """It was missed. That stands in its chat once, and the page offers it; nothing is done without a yes."""
    _tell(rid, r, "offer", r.get("chat"), late=_day(r["offer"], r.get("h12")))
    _surely(rid, lambda x: x.update(new=True))
    c = _chat(rid, r)
    if c:                                    # else the offer in the list is enough
        try:
            _add(c, "This was due on %s, but %s. It hasn't been done." % (_day(r["offer"], r.get("h12")), GONE), role="notice")
        finally:
            _free(c["id"])
    return True


def since(c, mine, on=False):
    """What the person wrote in this chat, newest last. mine(m) = this message was put there by the plan itself; between somebody else's runs nothing counts."""
    out = []
    for m in c["messages"]:
        if m.get("role") != "user" or m.get("auto"):
            continue
        if m.get("source") == "routine" and not m.get("mid"):
            on = mine(m)
        elif on and isinstance(m.get("content"), str) and m["content"].strip():
            out.append(re.sub(r"\s+", " ", m["content"])[:400])
    return out[-6:]


def memory(c, last, said, plan=""):
    """What a run gets to know of the ones before: the last result, and what the person said to it."""
    said = (c.get("said_before") or []) + [t for t in said if t not in (c.get("said_before") or [])]
    return "\n\n".join(x for x in (plan, "This routine ran before. Its last result was:\n" + (last if len(last) <= 1500 else last[:1500] + " ...") if last else "",
                                   "After earlier results the person wrote here (keep to what is meant for every time, the newest counts most):\n" + "\n".join("- " + t for t in said[-6:]) if said else "") if x)


def _fresh(c, rid, r):
    """Each run begins with a short memory. A chat that has become long is kept under its name with the date, and the plan goes on in a new one."""
    last, mine = "", False
    for m in c["messages"]:
        if m.get("role") == "user" and not m.get("mid"):
            mine = m.get("source") == "routine"
        elif m.get("role") == "assistant" and mine and isinstance(m.get("content"), str) and m["content"].strip():
            last = m["content"].strip()
    said = since(c, lambda m: True, True)
    if len(c["messages"]) > 200 or os.path.exists(K.chat_path(c["id"])) and os.path.getsize(K.chat_path(c["id"])) > 3_000_000:
        n = _new_chat(dict(r, like=dict(r.get("like") or {}, **{k: c[k] for k in LIKE if k in c})), rid)
        n["said_before"] = ((c.get("said_before") or []) + said)[-6:]; K.nolimits.same(c, n); K.save_chat(n); HELD[n["id"]] = K.claim(n["id"])
        _surely(rid, lambda x: x.update(chat=n["id"]))
        c["title"] = "%s (until %s)" % (c.get("title") or r["name"], time.strftime("%d %b %Y")); c.pop("pinned", None); c.pop("plan", None)
        if not K.nolimits.inside(c):         # an ordinary chat from now on
            c["handsoff"] = False
        try:
            K.save_chat(c)
        except Exception as e:               # a full drive: the old one only keeps its name
            K.log("everyday, the old chat: %s" % type(e).__name__)
        finally:
            _free(c["id"])
        c, said = n, []
    c["summary"] = memory(c, last, said, "KryoSuite does the job in the newest message by itself: %s. The person said yes to that. Do it now, completely, and write the result as the answer. Don't set up a time or a reminder for it, that is done already. When the person writes here, just answer them." % (when.say(_sched(r))[:1].lower() + when.say(_sched(r))[1:]))
    c["summary_upto"] = len(c["messages"])
    for k in ("last_prompt_tokens", "claude_session", "opencode_session"):
        c.pop(k, None)
    c.update(plan=rid, handsoff=True)
    return c


def work(rid):
    """One run of a plan, in its own chat."""
    c = None
    while not c:
        with LOCK:
            r = dict(_read().get(rid) or {})
        if K.state.get("quitting"):
            return
        if not r or r.get("deleted") or not (r.get("enabled", True) or r.get("run_once")) or not r.get("running"):
            return _surely(rid, lambda x: x.update(running=False))      # paused or taken away while it waited
        c = _chat(rid, r)
        if not c:
            time.sleep(1)
        elif busy():                         # a game or something else began in the meantime: it stays due
            _free(c["id"]); return _surely(rid, lambda x: x.update(running=False))
    note, ran = "done", False
    try:
        c = _fresh(c, rid, r); cid = c["id"]
        _surely(rid, lambda x: (x.pop("offer", None), x.update(begun=True)))

        def emit(ev, data):
            nonlocal note
            if ev == "error":
                note = "error: " + str(data)[:200]
            elif ev == "done" and (data or {}).get("stopped"):
                note = "stopped"
        ran = True
        K.run_turn(c, {"text": r["prompt"], "source": "routine"}, emit)
    except Exception as e:
        note = "error: " + str(e)[:200]; K.log("ROUTINE %s ERR %s" % (rid, type(e).__name__ if (r.get("like") or {}).get("private") else traceback.format_exc()[-600:]))
    finally:
        _free(c["id"])
    if K.state.get("quitting"):
        return                               # reset() and the answer that is carried on do the rest
    finish(rid, note)
    _tell(rid, r, "done", c["id"], wrong=note if note.startswith("error") else "", steps=_steps(c["id"])); _pip(r, "\u201c%s\u201d is done." % r["name"])


def _steps(cid):
    """How many steps of this chat wait for an OK."""
    try:
        return len(K.piles.here(cid)["open"]) if cid else 0
    except Exception:
        return 0


def _name(r, rid=""):
    """What may be read in a list: of a private plan only that it is one."""
    return ("Private reminder" if r.get("kind") == "remind" else "Private plan") if (r.get("like") or {}).get("private") else r.get("name") or rid


def shown(rts):
    """The plans as any list may show them: of a private one neither name nor words, also not in an error."""
    return {i: dict(r, name=_name(r, i), prompt="", history=[dict(h, status=str(h.get("status")).split(":")[0]) for h in r.get("history") or []]) if (r.get("like") or {}).get("private") else r for i, r in rts.items()}


def finish(rid, note):
    """After a run, of a plan or an older routine."""
    now = time.time()

    def f(r):
        r["running"] = False; r.pop("run_once", None); r.pop("begun", None); r["last_run"] = now; r["history"] = ([{"time": now, "status": note}] + (r.get("history") or []))[:10]
        if r.get("plan"):
            r["new"] = True
        _next(r, now)
    _surely(rid, f)


# ---------------------------------------------------------------- the card
def look(b):
    """-> {} = an ordinary message, or {"card": ...}: what is asked before anything is set"""
    text, h12, now = str(b.get("text") or ""), bool(b.get("h12")), datetime.datetime.now()
    with LOCK:
        rts = {i: r for i, r in _read().items() if not r.get("deleted") and not r.get("over")}
    here = next((i for i, r in rts.items() if r.get("chat") and r["chat"] == b.get("chat")), None)
    m = when.manage(text, [{"id": i, "what": r.get("prompt") if r.get("plan") else "%s" % r.get("name"), "sched": _sched(r), "on": r.get("enabled", True)} for i, r in rts.items()], here, now)
    if m and m.get("no"):
        return {"card": {"do": "date", "say": m["no"]}}
    if m:
        rows = []
        for i in m["ids"][:12]:
            r = rts[i]; row = {"id": i, "name": _name(r, i), "say": when.say(_sched(r), h12)}
            if m["do"] == "move":
                s = when.moved(_sched(r), m["words"], now); t = when.next_time(s, time.time())
                row.update(new=when.say(s, h12), next=_day(t, h12), card=_keep({"move": i, "sched": s}))
            rows.append(row)
        return {"card": {"do": m["do"], "rows": rows}}
    x = when.read(text, now) or (_foreign(text, now, b.get("model")) if FOREIGN.search(text) and re.search(r"\d", text) else None)
    if x and x.get("no"):                    # a date that can't be read, or that is over: said, never left out
        return {"card": {"do": "date", "say": x["no"]}}
    if x and x.get("ask"):
        kind = _meant(text, b.get("model")); rest = when._tidy(when.POLITE.sub("", when.SPAN.sub(lambda k: " " if when.RUNIT.search(k[0]) else k[0], text[when.PRE.match(text).end():]))).rstrip(" .")
        x = {"kind": kind, "what": rest[:1].upper() + rest[1:], "sched": x["sched"]} if kind and len(rest) > 3 else None
    if not x:
        return {}
    t = when.next_time(x["sched"], time.time())
    if not t:
        return {}
    return {"card": {"do": "new", "id": _keep(x), "kind": x["kind"], "what": x["what"], "say": when.say(x["sched"], h12), "next": _day(t, h12)}}


def _keep(x):
    i = uuid.uuid4().hex[:12]; cs = _run["cards"]
    with LOCK:
        cs[i] = x
        for k in list(cs)[:-200]:
            del cs[k]
    return i


def _ask(model, words, n, secs=6):
    """One short question to the model that is loaded anyway. It keeps nobody waiting: no answer in time = an ordinary message."""
    ids = [m["id"] for m in K.models() if m["status"] == "loaded"]; model = model if model in ids else ids[0] if ids else None
    if not model or K.reply_streaming() or K.create_api.GATE.making:
        return ""
    got = []

    def go():
        try:
            got.append(K.quick(model, words, n, temp=0, limit=secs))
        except Exception as e:
            K.log("everyday, short question: %s" % type(e).__name__)
    t = threading.Thread(target=go, daemon=True); t.start(); t.join(secs + 1)
    return (got[0] if got else "").strip()


def _meant(text, model):
    a = _ask(model, """Somebody writes to an assistant on a PC:
<<<
%s
>>>
Which is it? Answer with the letter only.
A = they want ONE thing made or answered now, and the times are only part of what it is about. Examples: "make a poster for the dance class every Monday at 7", "write a song about a man who wakes up every day at 6"
B = the assistant itself should do a job each time it is that time. Examples: "every Monday at 9 the football results please", "a short overview of my mails every day at 6"
C = they themselves have to do something each time and want to be told then. Examples: "every day at 7 feed the dog", "every Sunday at 6 call grandma\"""" % text[:400], 4)
    m = re.match(r"\W*([ABC])\b(?! +[a-z])", a)          # "Actually ..." is no A
    return {"B": "job", "C": "remind"}.get(m[1], "") if m else ""


def _foreign(text, now, model):
    """Another language: the model only translates, and the rules of when.py decide, like for an English sentence."""
    if len(text) > 400:
        return None
    clean = lambda a: re.sub(r"[<>]+", "", a).strip().strip('"\u201c\u201d').strip()
    x = when.read(clean(_ask(model, "Translate this message into English, word for word. Write only the translation.\n<<<\n%s\n>>>" % text, 200, 8)), now)
    if not x or x.get("ask"):
        return None
    if x.get("no"):
        return x
    w = clean(_ask(model, "A message to an assistant:\n<<<\n%s\n>>>\nWrite only what is to be done, with the words and in the language of the message. Leave out when, how often, and words like \"remind me\"." % text, 160))
    words = lambda t: set(re.findall(r"[^\W\d_]+", t.lower()))
    if len(w) < 4 or not words(w) <= words(text):       # not the person's own words: then all of them
        w = re.sub(r"\s+", " ", text).strip()
    return dict(x, what=w[:1].upper() + w[1:])


# ---------------------------------------------------------------- yes, and the list
def answer(b, person=lambda: True):
    try:
        return _answer(b, person)
    except OSError as e:
        return {"ok": False, "error": K.plain_error(e)}


def _answer(b, person):
    do, i = str(b.get("do") or ""), str(b.get("id") or "")
    if do == "look":
        return dict(look(b), ok=True)
    if do == "view":
        return {"ok": True, "plans": view(bool(b.get("h12")))}
    if do in ("yes", "move", "on", "now") and not person():
        return {"ok": False, "error": "Only you can set this, with a click in KryoSuite."}
    if do == "yes":
        return _yes(b, i)
    if do == "move":
        x = _run["cards"].get(i) or {}
        if not x.get("move"):
            return {"ok": False, "error": "KryoSuite was started anew in the meantime. Please type it again."}
        with book() as rts:
            r = rts.get(x["move"])
            if not r or r.get("deleted"):
                return {"ok": False, "error": "That one isn't there any more."}
            r["schedule"], r["schedule_text"] = x["sched"], when.say(x["sched"]); r["enabled"] = True; r.pop("over", None); r.pop("offer", None); r.pop("served", None); _next(r, time.time())
            if r.get("over"):
                return _over(r)
            t = _day(r["next_run"], bool(b.get("h12")))
        WAKE.set()
        return {"ok": True, "next": t}
    with book() as rts:
        r = rts.get(i)
        if not r or r.get("deleted"):
            return {"ok": do in ("drop", "seen", "skip"), "error": "That one isn't there any more."}
        if do == "pause":
            r["enabled"] = False; r.pop("offer", None); r.pop("run_once", None)
        elif do == "on" and _sched(r).get("kind") == "unread":
            return {"ok": False, "error": "Its time could not be read when it came from the other PC. Please type it again, with the time."}
        elif do == "on":
            r["enabled"] = True; r.pop("over", None); _next(r, time.time())          # from now on; what went by while it was paused isn't made up for
            if r.get("over"):
                return _over(r)
        elif do == "drop":
            r["enabled"], r["deleted"] = False, True; r.pop("offer", None); r.pop("run_once", None)          # its chat stays
        elif do == "now":
            if not r.get("running"):
                r.pop("offer", None); r["run_once"], r["next_run"] = True, time.time()
        elif do == "skip":
            r.pop("offer", None); r.pop("new", None)
        elif do == "seen":
            r.pop("new", None)
        else:
            return {"ok": False, "error": "That isn't known here."}
        now = bool(r.get("running")) and do in ("pause", "drop")
    WAKE.set()
    return {"ok": True, **({"running": True} if now else {})}


def _over(r):
    r["enabled"] = False
    return {"ok": False, "error": "That time is over by now. Please type it again with a new one."}


def _yes(b, i):
    x = _run["cards"].get(i)
    if not x or x.get("move"):
        return {"ok": False, "error": "KryoSuite was started anew in the meantime. Please type it again."}
    with LOCK:
        if x.get("rid"):                     # a second click
            return {"ok": True, "id": x["rid"], "chat": x["chat"], "next": x["next"]}
        t = when.next_time(x["sched"], time.time())
        if not t:
            return {"ok": False, "error": "That time is over by now. Please type it again with a new one."}
        cid = str(b.get("chat") or ""); new = b.get("chat_new") if isinstance(b.get("chat_new"), dict) else {}
        src = K.peek_chat(cid) if re.fullmatch(r"[\w-]{1,80}", cid) else None
        like = {k: v for k, v in (src or new).items() if k in LIKE}; h12 = bool(b.get("h12")); rid = "rt" + uuid.uuid4().hex[:8]
        name = x["what"] if len(x["what"]) <= 60 else x["what"][:57].rsplit(" ", 1)[0] + " ..."
        r = {"name": name, "prompt": x["what"], "schedule_text": when.say(x["sched"]), "schedule": x["sched"], "enabled": True, "missed": "run", "created": time.time(), "history": [], "plan": True, "kind": x["kind"], "like": like, "h12": h12, "next_run": t}
        c = _new_chat(r, rid, [{"role": "assistant", "content": "%s: %s\n\nThe next time is %s. What comes of it stands here." % (when.say(x["sched"], h12), x["what"], _day(t, h12)), "complete": True, "time": time.time()}])
        r["chat"] = c["id"]
        with book() as rts:
            rts[rid] = r
        x.update(rid=rid, chat=c["id"], next=_day(t, h12))
    K.publish("chat_created", {"id": c["id"]}, c["id"]); WAKE.set()
    return {"ok": True, "id": rid, "chat": c["id"], "next": x["next"]}


def view(h12=False):
    now = time.time()
    with LOCK:
        rts = _read()
    out, no, full = [], None, set(K.nolimits.view()["chats"])
    for i, r in rts.items():
        if r.get("deleted") or r.get("over") and not (r.get("new") or r.get("offer") or r.get("running") or r.get("run_once")):
            continue
        on = r.get("enabled", True) or bool(r.get("run_once")); due = on and not r.get("running") and now >= (r.get("next_run") or 0)
        if due and no is None:
            no = busy() or ""
        h = (r.get("history") or [{}])[0]
        out.append({"id": i, "name": _name(r, i), "full": r.get("chat") in full, "steps": _steps(r.get("chat")) if r.get("plan") else 0, "kind": r.get("kind") or "job", "say": when.say(_sched(r), h12), "next": _day(r["next_run"], h12) if r.get("next_run") and on and not due else "", "at": r.get("next_run") or 0, "on": on, "over": bool(r.get("over")), "running": bool(r.get("running")),
                    "waits": (no or "it is next") if due else "", "new": bool(r.get("new")), "offer": _day(r["offer"], h12) if r.get("offer") else "", "wrong": str(h.get("status") or "").startswith("error"), "chat": r.get("chat") or (K.state.get("routine_chat_id") if not r.get("plan") else None) or ""})
    return sorted(out, key=lambda x: (not x["offer"], not x["on"], x["at"]))


# ---------------------------------------------------------------- the older routines, from the Routines tab
def old_post(b, person=lambda: True):
    """-> (code, answer). As before, but nobody else writes in between, and one that is switched on again waits for its next time."""
    now = time.time()
    with book() as rts:
        rid = b.get("id")
        if b.get("delete") and rid in rts:
            rts[rid]["enabled"], rts[rid]["deleted"] = False, True      # moved aside, not deleted
            return 200, {"ok": True, "action": "disabled"}
        if rid in rts and rts[rid].get("plan") and not (set(b) <= {"id", "enabled"} and b.get("enabled") is False) and not person():
            return 403, {"error": "Only you can set this, with a click in KryoSuite."}
        if not rid and not str(b.get("prompt") or "").strip():
            return 200, [dict(v, id=k) for k, v in sorted(shown(rts).items())]          # an empty one only asks for the list
        if "schedule_text" in b and K.parse_schedule(str(b["schedule_text"])[:100]).get("guess"):
            return 400, {"error": "I could not read that time. Try 08:00, 8am, every 30 (minutes), hourly, monday 08:00 or weekdays 18:30."}
        rid = rid or "rt" + uuid.uuid4().hex[:6]
        if rid not in rts:
            rts[rid] = {"name": "", "prompt": "", "schedule_text": "@daily", "enabled": True, "missed": "run", "created": now, "history": []}
        r = rts[rid]
        if "name" in b:
            r["name"] = str(b["name"])[:80]
        if "prompt" in b:
            r["prompt"] = str(b["prompt"])[:20000]
        if "schedule_text" in b:
            r["schedule_text"] = str(b["schedule_text"])[:100]; r["schedule"] = K.parse_schedule(r["schedule_text"]); _next(r, now)
        if "enabled" in b:
            if b["enabled"] and not r.get("enabled", True):
                r.pop("over", None); r["enabled"] = True; _next(r, now)
            elif not b["enabled"]:
                r["enabled"] = False
        if "missed" in b:
            r["missed"] = b["missed"] if b["missed"] in ("run", "skip") else "run"
        out = dict(shown({rid: r})[rid], id=rid)
        if b.get("run_now") and not r.get("running"):
            r["next_run"], r["run_once"] = now, True; out = dict(shown({rid: r})[rid], id=rid, running=not busy() and not _run["live"])
    WAKE.set()
    return 200, out
