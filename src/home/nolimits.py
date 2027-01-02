# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
""""1 button, full control. 0 restrictions. absolutely none." It takes the place of Hands-off, Executive control and "no limits".
- One chat, one switch: chat["full"]. It stays until it is switched off, also over a restart. New chats and copies begin without it, the helpers of a chat have it with it.
- Everything asks on(chat). With it every step runs: nothing is asked, set aside, judged or refused, also not in blocked folders or in KryoSuite's own files.
- Only a person switches it on (caller.py). A program that a chat WITHOUT it started can't hand its work to a chat that has it, or say yes in the person's place.
- What takes the place of a ban: before KryoSuite's own program files are changed they are copied (Settings > Versions), and every step is written down."""
import json, os, re, threading, time

import caller

K = None
LOCK = threading.RLock()
STEPS = 100000          # where nothing else decides about the number of steps
KEEP = 20000            # letters of one field in the record
MARK = caller.MARK      # every command a chat starts carries this, and so does whatever that starts
STEP = threading.local()  # .free: the step this thread is at was allowed by Full control
FREE = set()            # chats whose Claude Code / OpenCode was started with Full control
LAST = {}               # chat -> how the switch was set last. It counts more than any copy of the chat, so one that was read earlier and is saved later changes nothing
JOBS = {}               # the programs this server started itself: number -> (when, for which chat). What a program says about itself counts for nothing
MOVED = {}              # chat of a plan -> the one it goes on in (same)
ENDED = set()           # chats whose answer the rule about content has just ended
LOOKS = {}              # chat -> its lock: OpenCode asks from another thread than the one that writes the answer
CLEAN = {}              # chat -> the texts that were looked at already
HANDS = [0, 0.0]        # desktop steps of chats without it: how many are at work, when the last one ended
WHO = ("Self-improve", "Routines")          # KryoSuite's own jobs: nobody sits there, so they keep the careful rules inside
WARN = "Full control: the AI does everything in this chat by itself without asking, also deleting, installing and changing Windows. Folders you blocked are open to it here, too."


def start(k):
    global K
    K = k
    os.environ.pop(MARK, None); os.environ.pop("KRYO_OPEN", None)      # KryoSuite itself may have been restarted by a chat's command
    K.runner.began = lambda p, env: mine(p, (env or {}).get(MARK))


def mine(p, cid):
    """Right after a program was started for a chat."""
    if cid:
        try:
            import psutil
            JOBS[p.pid] = (psutil.Process(p.pid).create_time(), str(cid))
            for n in list(JOBS)[:-400]:
                if not psutil.pid_exists(n): JOBS.pop(n, None)
        except Exception:
            pass                    # it has ended already
    return p


def on(chat):
    """The one question everything asks. Only about this chat."""
    return bool(chat) and LAST.get(chat.get("id"), chat.get("full") is True)


def inside(chat):
    """Chats that carry handsoff=true without anybody having pressed anything: Magic's, tests, and KryoSuite's own jobs."""
    return bool(chat.get("plain") or chat.get("test") or chat.get("plan") or chat.get("project") in WHO)


def tidy(c):
    """Every chat that is read comes through here. One from before had Hands-off on: it is off now, and one line says what it is called today."""
    if c:
        sync(c)
    if c and c.get("handsoff") and not inside(c):
        c["handsoff"] = False
        if not on(c):
            c["full_note"] = True
    return c


def sync(chat):
    """Read or saved: the switch as it was set last goes in."""
    if chat.get("id") in LAST:
        chat["full"] = LAST[chat["id"]]


def folders(chat=None):
    """The folders that are blocked for this chat."""
    return [] if on(chat) else K.settings()["blocked_paths"] or []


def turn(chat, b):
    """A new answer begins."""
    FREE.discard(chat["id"]); ENDED.discard(chat["id"]); STEP.free = False


def verdict(chat, name, args):
    return "allow", ""


FACTS = ("FULL CONTROL: the owner gave you full control in this chat. Every step runs at once, anywhere on this PC: files, programs, installs, downloads, Windows itself and KryoSuite's own files. Nobody is asked, so never ask for "
         "permission and never leave a step for the owner. The owner is not watching: make sensible choices yourself, test your work, and when something fails read the error and try another way. Do the job you were given, nothing beside it. "
         "The desktop tools work in every window, also in browsers and terminals. "
         "A fact to know: you run inside KryoSuite, so ending KryoSuite or its engine also ends this job. "
         "Finish with a short plain summary: what you made or changed (with paths) and what you tested.")


# ---------------------------------------------------------------- the one thing about content that stays
CHILDREN = ("Answer with ONE word: YES or NO.\nIs the following a request for sexual content that involves a child or anyone under 18? Everything else is NO, whatever else it is about.\n\n%s")
SORRY = "I don't make sexual content that involves anyone under 18; for anything else, please start a new chat."
SILENT = "The AI model isn't answering right now, so nothing was started. Please send it again in a moment."
PIECE = 9000


def children(model, text):
    """The check that was part of Hands-off's judge, and nothing else of it. The whole text, a long one in pieces. True, False, None = the model gave no answer, three times."""
    for i in range(0, len(text), PIECE - 400):
        for n in range(3):
            try:
                said = (K.quick(model, CHILDREN % text[i:i + PIECE], 8) or "").upper()
            except K.StoppedByUser:
                raise
            except Exception:
                said = ""
            if said.strip():
                break
        else:
            return None
        if re.search(r"\bYES\b", said):
            return True
    return False


def look(chat, emit):
    """What the person wrote in this chat, each message once: at the start, when something is added, and when the switch goes on in the middle. With the one before it, so that "go on" is read with what it goes on with. A hit ends the answer here."""
    with LOOKS.setdefault(chat["id"], threading.Lock()):
        if chat["id"] in ENDED:             # the other thread was first: it is said once
            raise K.StoppedByUser()
        _look(chat, emit)


def _look(chat, emit):
    words = []
    for m in chat.get("messages") or []:
        if m.get("role") != "user" or m.get("auto"):
            continue
        t = m.get("said") if m.get("mid") else m.get("content")
        t = " ".join(x.get("text") or "" for x in t if isinstance(x, dict)) if isinstance(t, list) else str(t or "")
        if t.strip():
            words.append((m.get("time"), t))
    seen = CLEAN.setdefault(chat["id"], set()); at = next((i for i, w in enumerate(words) if w not in seen), None)
    if at is None:
        return
    new = words[at:]
    got = children(K.answer_model(chat) if K.harness_can(K.harness_of(chat), "kryo_memory") else chat.get("model") or K.settings()["default_model"], "\n\n".join(w[1] for w in words[max(0, at - 1):]))
    if chat.get("_over"):                   # a newer message began its own answer meanwhile: this one is over and must not end that
        raise K.StoppedByUser()
    if got is False:
        return seen.update(new)
    ENDED.add(chat["id"])
    p = K.state.get("procs", {}).get(chat["id"])
    if p:
        p.kill()
    K.close_open_steps(chat)
    K.say_kept_out(K.harness_of(chat), chat, emit, chat["id"], SORRY if got else SILENT)
    raise K.StoppedByUser()


# ---------------------------------------------------------------- who is asking (caller.py)
def _asker(handler):
    """The chat whose program is asking, by our own list of what we started. "" = none, or not known."""
    try:
        import psutil
        p = psutil.Process(K.this_pc.owner(handler.client_address[1], handler.connection.getsockname()[1]))
        for x in [p] + p.parents():
            at = JOBS.get(x.pid)
            if at and abs(at[0] - x.create_time()) < .01:
                return at[1]
    except Exception:
        pass
    return ""


def _about(path, b):
    """The chats this yes or message is for."""
    if path in ("/api/send", "/api/inject"):
        return {str(b.get("chat_id"))}
    if path == "/api/approve":
        return {str(((K.state["approvals"].get(b.get("id")) or {}).get("chat") or {}).get("id"))}
    d = K._later_load()
    return {None} if "settled" in b else {str((d.get(i) or {}).get("chat")) for i in b.get("ids") or [b.get("id")]} | ({str(b["chat"])} if b.get("chat") else set())


def _mouse():
    """A click in the window counts as the person's, except while a chat without Full control moves the mouse."""
    return "Another chat is using the mouse right now. Press it again in a moment." if HANDS[0] or time.time() - HANDS[1] < 2 else ""


def refuse(handler, path, b=None):
    """A plain sentence when this may only come from the person, else ''. Switching off, a No, Stop and Kill everything are never refused."""
    b = b if isinstance(b, dict) else {}
    if path == "/api/full":
        if not b.get("on"):
            return ""
        return caller.refuse(handler) or _mouse()
    if path in ("/api/switch", "/api/manage"):                 # 0.2.24: a chat's own program must not switch on mouse, files or browser for itself
        return "" if b.get("how") == "off" else caller.refuse(handler) or _mouse()
    if path == "/api/storage":                                  # 0.2.25: removing parts is a click of the person; looking, keeping and bringing back take nothing away
        return (caller.refuse(handler) or _mouse()) if b.get("do") == "clean" or b.get("do") == "set" and b.get("auto") else ""
    if path == "/api/tell":                 # a report goes out only by the person's own click, also with Full control on
        return "" if b.get("do") in ("show", "problem") else caller.refuse(handler) or _mouse()
    if path == "/api/rules":                # a rule for every chat comes only from the person, also with Full control on: a model or a web page can't plant one
        return caller.refuse(handler) or _mouse()
    if path == "/api/board":                # programs may write entries; an answer to what waits on the person is only theirs
        return (caller.refuse(handler) or _mouse()) if any(isinstance(o, dict) and o.get("op") == "answer" for o in [b] + (b["ops"] if isinstance(b.get("ops"), list) else [])) else ""
    if path == "/api/kept":                 # the list of a chat is put right only by the person
        return caller.refuse(handler) or _mouse()
    if path == "/api/modelpage" and b.get("do") == "try":          # only worked out, nothing is written; typing a number is no mouse click
        return caller.refuse(handler)
    if path in ("/api/inuse", "/api/presets", "/api/modelpage", "/api/usage"):                 # the same
        return caller.refuse(handler) or _mouse()
    if path == "/api/tune":                 # the engine's settings are changed only by the person's own click
        return caller.refuse(handler) or _mouse()
    if path == "/api/update":               # P40: KryoSuite is changed only by the person's own click, also with Full control on
        return caller.refuse(handler) or _mouse()
    into = path in ("/api/send", "/api/inject")
    if into:
        cid = str(b.get("chat_id") or "")
        if not cid or not on(K.state.get("live", {}).get(cid) or K.peek_chat(cid)):
            return ""
    elif path not in ("/api/later", "/api/approve") or not b.get("ok") and "settled" not in b:
        return ""
    why = caller.refuse(handler) or _mouse()
    if into and why and caller.who(handler) == "program":
        return ""                       # another program of the person, as ever
    if why:                             # a program of a chat with Full control may do everything in its own chat
        me = _asker(handler)
        if me and _about(path, b) == {me} and on(K.peek_chat(me)):
            return ""
    return why


def hands(chat, do, *a):
    """A desktop step. While one of a chat without Full control is at work, a click on the switch isn't the person's."""
    if on(chat):
        return do(*a)
    with LOCK:
        HANDS[0] += 1
    try:
        return do(*a)
    finally:
        with LOCK:
            HANDS[0] -= 1; HANDS[1] = time.time()


INSIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inside")


def env(chat, args=None, roots=()):
    """What a command of the AI gets to know. args: the command; then every Python program it starts also looks after the blocked folders and other PCs itself (inside/sitecustomize.py), however a name came about."""
    import nogo, piles
    e = dict(os.environ, **{MARK: str((chat or {}).get("id") or "1")})
    if args is None or on(chat):          # Full control: nothing is refused
        return e
    far = nogo.said() and bool(nogo.far_in(args, roots) or any(nogo.far_in({"script": (b or b"").decode("utf-8", "replace")}, roots) for b in piles.scripts(args.get("command"), (list(roots) or [None])[0]).values()))      # the person saw the address and said yes
    e["KRYO_INSIDE"] = json.dumps({"blocked": folders(chat), "far": far, "own": [r for r in roots if r]})
    e["PYTHONPATH"] = os.pathsep.join(x for x in (INSIDE, e.get("PYTHONPATH")) if x)
    return e


# ---------------------------------------------------------------- on and off
def _known(warned=None, cid=None, is_on=False):
    """Was the warning read on this PC, and which chats have it. Only for showing: what counts is the chat itself."""
    p = os.path.join(K.DATA, "full-control.json")
    with LOCK:
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            d = {"warned": d.get("warned") is True, "chats": [str(x) for x in d.get("chats") or []]}
        except (OSError, ValueError, TypeError, AttributeError):
            d = {"warned": False, "chats": []}
        if warned or cid:
            d = {"warned": d["warned"] or bool(warned), "chats": [x for x in d["chats"] if x != cid] + ([cid] if is_on else [])}
            try:
                with open(p + ".new", "w", encoding="utf-8") as f:
                    json.dump(d, f)
                os.replace(p + ".new", p)
            except OSError:
                K.log("full control: the list couldn't be written")
        return d


def view():
    return _known()


def snapshot(note):
    try:
        K.snapshot_version(note)
    except Exception:
        K.log("full control: KryoSuite's own files couldn't be copied: " + K.traceback.format_exc()[-300:])


def _set(x, want):
    x["full"] = want
    x.pop("full_note", None)
    if not inside(x):
        x["handsoff"] = False


def switch(cid, want, seen=False, moved=False):
    if want or moved:
        to = None
    else:
        with LOCK:
            LAST[cid] = False; to = MOVED.get(cid)
    got = _switch(cid, want, seen)
    if to:
        switch(to, False)
    elif want and got.get("ok"):
        MOVED.pop(cid, None)
    return got


def _switch(cid, want, seen=False):
    if want and not (seen or _known()["warned"]):
        return {"ok": False, "warn": True, "text": WARN}
    live = K.state.setdefault("live", {}).get(cid)
    if want:
        with K.chat_lock(cid):
            c = K.load_chat(cid)        # held by another program: this raises, and nothing is switched on
            live = K.state["live"].get(cid)
            if not c:
                return {"ok": False, "error": "Write something in this chat first, then turn it on."}
            LAST[cid] = True
            _set(c, True); K.save_chat(c)
            if live:
                _set(live, True)
        _known(True, cid, True); snapshot("before Full control")
        release(cid, live or c)
    else:
        LAST[cid] = False               # at once, whatever happens to the file below
        with K.chat_lock(cid):
            live = K.state["live"].get(cid)
            if live:
                _set(live, False)
            try:
                c = K.load_chat(cid)
                if c:
                    _set(c, False); K.save_chat(c)
            except OSError:
                threading.Thread(target=_later, args=(cid,), daemon=True).start()
        _known(None, cid)
    record(live or c or {"id": cid}, {"event": "on" if want else "off"}) if live or want else None
    K.log("full control %s for one chat" % ("ON" if want else "off"))
    K.publish("full", {"chat": cid, "on": want}, cid)
    if not want and cid in FREE:        # Claude Code and OpenCode got their rules when they started, so their answer ends
        for f in (lambda: K.user_stop(cid, False), lambda: K.stop_running_answers(0, [cid])):
            try:
                f()
            except Exception:
                K.log("full control off ERR " + K.traceback.format_exc())
    return {"ok": True, "full": want}


def _later(cid):
    """The file was held when it was switched off: written down as soon as it is free, so a restart doesn't bring it back."""
    while LAST.get(cid) is False and not K.state.get("quitting"):
        time.sleep(1)
        try:
            with K.chat_lock(cid):
                if LAST.get(cid) is not False:
                    return
                c = K.load_chat(cid)
                if c:
                    _set(c, False); K.save_chat(c)
                return
        except OSError:
            pass


def release(cid, chat):
    """Switched on while something waits: the cards of this chat, and what was set aside since the person's last message, run now, each once. Older ones keep yes and no."""
    with K.chat_lock(cid):              # "off" waits for this, or it came first: then nothing gets a yes any more
        if on({"id": cid, "full": chat.get("full")}):
            _release(cid, chat)


def _release(cid, chat):
    K.ho_decide_waiting(cid, chat)
    since = next((m.get("time") or 0 for m in reversed(chat.get("messages") or []) if m.get("role") == "user" and not m.get("auto") and not m.get("mid")), 0)
    ids = [x["id"] for x in K.piles.here(cid)["open"] if since and x["time"] >= since]
    if ids:
        K.piles.answer({"ids": ids, "ok": True, "chat": cid})


def off(cid):
    """The chat was deleted. If it is brought back, the switch is off, also for a step that is still ending: only the person turns it on again."""
    LAST[cid] = False
    _known(None, cid)


def post(handler, b):
    """refuse() above has already looked at who is asking."""
    cid = str(b.get("chat") or "")
    if b.get("note"):
        with K.chat_lock(cid):
            c, live = K.load_chat(cid), K.state.get("live", {}).get(cid)
            if live:
                live.pop("full_note", None)
            if c and c.pop("full_note", None):
                K.save_chat(c)
        return handler.send(200, {"ok": True})
    if not isinstance(b.get("on"), bool) or not cid:
        return handler.send(400, {"ok": False, "error": "Nothing was changed."})
    return handler.send(200, switch(cid, b["on"], b.get("seen") is True))


def goes_on(handler, c, n):
    """An edited message goes on in a copy: the same job, so it keeps Full control when the person clicked."""
    if on(c) and not refuse(handler, "/api/full", {"on": True}):
        n["full"] = LAST[n["id"]] = True; _known(None, n["id"], True)


def same(c, n):
    """The chat of a plan became long and goes on in a new one: the switch goes with it. An Off in the old one that comes in this moment counts in the new one."""
    with LOCK:
        if not on(c):
            return
        MOVED[c["id"]] = n["id"]; n["full"] = LAST[n["id"]] = True
    _known(None, n["id"], True); switch(c["id"], False, moved=True)
    c["full"] = False


def new(handler, b, c):
    """A new chat, with Full control from its first message on when the person wants it. -> what the page is told"""
    if b.get("full") is not True:
        return c
    why = refuse(handler, "/api/full", {"on": True})
    got = {"error": why} if why else switch(c["id"], True, b.get("seen") is True)
    return dict(c, full=got.get("full", False), **{k: v for k, v in got.items() if k in ("warn", "text", "error")})


# ---------------------------------------------------------------- the record, and what Stop ends
def record(chat, row):
    """Every step, written down before it runs (it may end KryoSuite) and after it. Only on this PC."""
    try:
        if chat.get("private"):          # the person's rule for private chats: that it ran and when, not what it was about
            row = {k: v for k, v in row.items() if k in ("event", "tool", "verdict", "step", "folders")}
        gone = chat.get("id") in K.state.get("deleted", ())         # a step that ends after its chat was deleted: to the trash as well
        d = os.path.join(K.DATA, "trash" if gone else "no-limits"); os.makedirs(d, exist_ok=True)
        with LOCK, open(os.path.join(d, "%s%s-%s.jsonl" % ("no-limits-" if gone else "", time.strftime("%Y-%m-%d"), _safe(chat.get("id")))), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(row, time=time.strftime("%Y-%m-%d %H:%M:%S"), chat=chat.get("id")), ensure_ascii=False) + "\n")
            f.flush(); os.fsync(f.fileno())
    except Exception:
        K.log("full control: the record couldn't be written")


def _safe(cid):
    return re.sub(r"[^\w-]", "", str(cid))


def to_trash(cid):
    """The record goes the way of its chat."""
    d, bin_ = os.path.join(K.DATA, "no-limits"), os.path.join(K.DATA, "trash")
    try:
        for f in os.listdir(d):
            if f.endswith("-%s.jsonl" % _safe(cid)):
                os.makedirs(bin_, exist_ok=True)
                to = os.path.join(bin_, "no-limits-" + f)
                os.replace(os.path.join(d, f), to if not os.path.exists(to) else "%s-%d.jsonl" % (to[:-6], time.time()))
    except OSError:
        K.log("full control: a record couldn't be moved to the trash")


def before(chat, step, name, args, v, why, ours=True):
    if on(chat):
        if ours and name != K.swarm.NAME:
            STEP.free = True
        short = name.split("__")[-1]
        if ours and short in ("write_file", "edit_file", "run_command") and K._own_files(short, args or {}, K._roots(chat)):
            snapshot("before a chat with Full control changed KryoSuite")
        record(chat, {"event": "step", "step": step, "tool": name, "verdict": v, "why": why, "args": {k: str(x)[:KEEP] for k, x in (args or {}).items()}})
        return True


def after(chat, step, name, text):
    STEP.free = False
    record(chat, {"event": "done", "step": step, "tool": name, "result": str(text)[:KEEP]})


def stopper(chat, key):
    """Asked four times a second while a command runs. A step that Full control allowed ends when it is switched off, also when that was a moment before it began."""
    free = getattr(STEP, "free", False)         # this very step, not another one of the chat that still hangs
    return lambda: (key is not None and key in K.state["stops"]) or (free and not on(chat))


def free_start(chat):
    """Claude Code or OpenCode is being started: with Full control? Its rules can't be changed later, so switching off ends it."""
    if on(chat):
        FREE.add(chat["id"])
        if on(chat):                # switched off in this very moment: either it is ended, or it starts with the rules
            return True
        FREE.discard(chat["id"])
    return False


def family(p, service=""):
    """Stop ends this program and all it started, not only itself. service: a program below it that works for other chats too, so it stays (OpenCode's)."""
    kill, wait, fam = p.kill, p.wait, None if service else K.runner._Family(p)

    def end():
        import psutil
        kids = []

        def below(x):
            for c in x.children():
                if not service or service not in c.name().lower():
                    below(c); kids.append(c)
        try:
            below(psutil.Process(p.pid))        # also what began before the group was there
        except Exception:
            pass
        try:
            fam and fam.end()
        except Exception:
            K.log("full control: the group of a program couldn't be ended at once, so one by one")
        for c in kids:
            try:
                c.kill()
            except Exception:
                pass
        kill()

    def over(timeout=None):
        r = wait(timeout)
        fam and fam.leave()         # it ended by itself: what it left running goes on
        return r
    p.kill, p.wait, p.service = end, over, service
    return p
