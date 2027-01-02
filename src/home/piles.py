# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""piles.py: two things that only ever grow, kept in hand.
1. The list "waiting for your OK": the newest first, the same step once, settled ones apart. Nothing is approved or dropped here by itself.
2. "Deleted things" and "Files you added": how big they are, and emptying them. That happens only after a yes to a question that names
   the number of files, and only the files that were counted for that question go."""
import sizes  # one way of counting GB
import ctypes, datetime, hashlib, json, os, re, stat, threading, time, uuid
import nogo

K = None                         # home_server, set when it loads
LOCK = threading.RLock()         # the list is read, changed and written in one go


# ====================================================================== 1. waiting for your OK
def _short(tool):
    return str(tool).split("__")[-1]


def _same(v, root=""):
    """Two entries with the same answer here are the same step: letter for letter the same, in the same folder."""
    a = {k: x for k, x in (v.get("args") or {}).items() if k != "timeout"}
    if isinstance(a.get("command"), str):
        a["command"] = " ".join(a["command"].split())
    return json.dumps([_short(v.get("tool")), a or v.get("what"), bool(v.get("test")), os.path.normcase(v.get("root") or root)], sort_keys=True, ensure_ascii=False, default=str)


def _can_look(p):
    """A full path on a drive inside this PC. A network drive that is away would make everybody wait."""
    return bool(re.match(r"[a-zA-Z]:[\\/]", p)) and ctypes.windll.kernel32.GetDriveTypeW(p[:2] + "\\") not in (0, 1, 4)


def _gone(p):
    try:
        os.lstat(p)
    except (FileNotFoundError, NotADirectoryError):
        return os.path.isdir(p[:2] + "\\")
    except (OSError, ValueError):
        pass                     # not allowed to look: that doesn't mean it is gone
    return False


def _in_command(cmd):
    """The files a command is about, or [] when that isn't clear (several commands in one, or * and ?)."""
    cmd = str(cmd)
    if re.search(r"[;|&*?\n]", cmd):
        return []
    quoted = r"""["']([a-zA-Z]:[\\/][^"']+)["']"""
    return re.findall(quoted, cmd) + re.findall(r"""(?<![\w"'])[a-zA-Z]:[\\/][^\s"',)]+""", re.sub(quoted, " ", cmd))


def files_of(name, args, root):
    """The files a step needs that are there now. When all of them are gone, there is nothing left to decide."""
    if K.nogo.far_in(args, [root]):
        return []
    if _short(name) in ("write_file", "edit_file"):
        ps = [K.in_workspace(str(args.get("path") or ""), root)] if args.get("path") else []
    else:
        ps = _in_command(args.get("command") or "")
    return [p for p in ps if _can_look(p) and not _gone(p)]


def _needs(v):
    if isinstance(v.get("there"), list):
        return v["there"]
    a, t = v.get("args") or {}, _short(v.get("tool"))          # written before today: only what is certain
    if t == "edit_file" or t == "write_file" and "already there" in str(v.get("why")):
        ps = [str(a.get("path") or "")]
    else:
        ps = _in_command(a.get("command") or "") if re.match(r"\s*(remove-item|rm|del|erase|rmdir|rd)\s", str(a.get("command") or ""), re.I) else []
    return ps if all(_can_look(p) for p in ps) else []


def _settled(v):
    if v.get("done"):
        return "Already done."
    if v.get("chat") and not os.path.exists(K.chat_path(v["chat"])):
        return "Its chat was deleted."
    ps = _needs(v)
    return "The file isn't there any more." if ps and all(_gone(p) for p in ps) else ""


def _groups(d, tests=False):
    g = {}
    for i, v in d.items():
        if (tests or not v.get("test")) and not _said(d, v):
            g.setdefault(_same(v), []).append((i, v, _settled(v)))
    out = []
    for vs in g.values():
        vs.sort(key=lambda x: (bool(x[2]), -x[1].get("time", 0)))      # the newest that is still open speaks for all
        i, v, why = vs[0]
        out.append(dict({k: x for k, x in v.items() if k not in ("args", "there", "done", "marks", "root", "with")}, id=i, args=None, settled=why, ids=[x[0] for x in vs], chats=[x[1].get("chat") for x in vs if not x[2]] or [v.get("chat")],
                        time=max(x[1].get("time", 0) for x in vs)))
    return sorted(out, key=lambda x: (bool(x["settled"]), -x["time"]))


def view(tests=False):
    with LOCK:
        d = K._later_load(); gs = _groups(d, tests)
    return [dict(g, **row(d[g["id"]]), title="A private chat" if _private(d[g["id"]]) else g.get("title")) for g in gs]


def _private(v):
    return v["private"] if "private" in v else bool((K.peek_chat(str(v.get("chat"))) or {}).get("private"))


_seen = {"key": None, "at": 0, "n": 0}


def count():
    """How many still need an answer. Asked every few seconds, so it looks at the files at most every 5 s."""
    try:
        s = os.stat(K.LATER_FILE); key = (s.st_mtime_ns, s.st_size)
    except OSError:
        return 0
    if key != _seen["key"] or time.time() - _seen["at"] > 5:
        open_ = [x for x in _groups(K._later_load()) if not x["settled"]]
        _seen.update(n=len(open_), chats=sorted({c for x in open_ for c in x["chats"] if c}), key=key, at=time.time())
    return _seen["n"]


def chats():
    """The chats with a step that waits, for their mark in the list."""
    return _seen.get("chats", []) if count() else []


def _worked(out):
    return not re.match(r"Error|Blocked:|Not done|exit (?!0\b)|Not run", str(out))


def step_done(chat, name, args, out):
    """A step was really carried out: if it is on the list, it is settled."""
    if not _worked(out):
        return
    with LOCK:
        d = K._later_load(); now = _entry(chat, name, args); me = _same(now); hit = [v for v in d.values() if not v.get("done") and _same(v, now["root"]) == me]
        for v in hit:
            v["done"] = time.time()
        if hit:
            K._later_save(d)


_RUN, _taken = uuid.uuid4().hex, set()        # this start of KryoSuite; the steps that were begun in it
_going = set()                                # chats that take up an answer in a moment
NOTE = ("(KryoSuite, not the user: the owner has now decided about steps you had set aside. KryoSuite does that right here, one step after the other: what got a yes is carried out as you wrote it, "
        "what got a no is not. Read the results and go on with the job. Don't do any of these steps again, and don't mention this message.)")
SAYS = {"no": "Not done: the owner said no to this step. Don't try it again, also not in another form. Go on without it, or say in one sentence what can't be done without it.",
        "done": "Not run again: exactly this step was carried out a moment ago from another chat, with the owner's yes.",
        "changed": "Not done: what this step would do has changed since the owner was asked. It is set aside again and waits for a new yes. Carry on with the rest.",
        "unsaved": "Error: not done, because KryoSuite can't write to its disk right now. The owner has to make room first."}
SCRIPTS = r"(?i)[\"']([^\"']+\.(?:py|ps1|bat|cmd|js|vbs))[\"']|([^\s\"';|&]+\.(?:py|ps1|bat|cmd|js|vbs))\b"


def parts(cmd, root):
    """The pieces of a command, each with the folder it works in ("" = that can't be read from the text)."""
    at = root
    for x in re.findall(r"(?:\"[^\"]*\"|'[^']*'|[^;|&\n\r\"'])+|&(?=\s*[\"'])", str(cmd or "")):
        x = x.strip(); m = re.match(r"(?i)(?:cd|chdir|sl|pushd|set-location|push-location)(?:\s+-(?:literal)?path)?\s+(\"[^\"]+\"|'[^']+'|\S+)\s*$", x)
        if m:
            to = m[1].strip("\"'"); at = "" if re.search(r"[$%*?~`]", to) or not at and not os.path.isabs(to) else os.path.normpath(os.path.join(at, to))
        elif re.match(r"(?i)(?:cd|chdir|sl|pushd|popd|set-location|push-location|pop-location)\b", x):
            at = ""
        elif x:
            yield x, at


def scripts(cmd, root):
    """The scripts a command starts: full path, or only the name when nobody can say where it is. -> {path or name: what is in it now, None = not found}"""
    out = {}
    for x, at in parts(cmd, root):
        for m in re.finditer(SCRIPTS, x):
            name = m[1] or m[2]
            p = os.path.normpath(os.path.join(at, name)) if (at or os.path.isabs(name)) and not re.search(r"[$%*?`]", name) else ""
            try:
                if nogo.far(p, [root]):
                    raise OSError
                with open(p, "rb") as f:
                    out[p] = f.read()
            except (OSError, ValueError):
                out[p or name] = None
    out.update(K.installs.own(cmd, root))
    return out


DOES = [(r"remove-item|\brm\b|\bdel\b|\bri\b|rmdir|\brd\b|\berase\b|clear-content|rmtree|unlink|os\.remove", "deletes something"), (r"stop-process|taskkill|\bkill\b|\bspps\b|stop-service", "ends a program"), (r"move-item|rename-item|\bmove\b|\bren\b", "moves or renames something"),
        (r"(set|add)-content|out-file|copy-item|new-item|\bcopy\b|\bxcopy\b|robocopy|\bmkdir\b|\btee\b|\0>", "writes something")]


def does(cmd, root):
    """What a command really does, for the card: "deletes something and writes something", or "" when the words don't say it."""
    def find(texts):       # [(text, is it a command line)]: only there a > outside of quotes writes a file; in a program it compares, and 2>&1 only hides messages
        t = "\n".join(x.lower() + "\n\0>" * (shell and ">" in re.sub(r"\"[^\"]*\"|'[^']*'|\d?>&\d|[\d*]?>+\s*(\$null|/dev/null|nul\b)|[-=]>|>=", " ", x.lower())) for x, shell in texts)
        return " and ".join(w for r, w in DOES if re.search(r, t))
    said, texts = find([(str(cmd or ""), True)]), []
    for p, b in scripts(cmd, root).items():
        if b and os.path.basename(p) == "package.json":
            texts += [(str(x), True) for x in json.loads(b).values()]
        elif b:
            texts.append((b.decode("utf-8", "replace"), p.lower().endswith((".ps1", ".bat", ".cmd", ".sh"))))
    more = find(texts)
    return said or more and "starts a script that " + more


def _marks(args, root):
    """The scripts a command starts, as they are now. A yes is for these, not for what they turn into later."""
    return {p: hashlib.sha1(b).hexdigest() if b is not None else "" for p, b in scripts(args.get("command"), root).items()}


def _said(d, v):
    """Answered already, or the same step of another chat was: it isn't asked any more."""
    return bool(v.get("say") or (d.get(v.get("with")) or {}).get("say"))


def _entry(chat, name, args):
    return {"chat": chat.get("id"), "tool": name, "args": args, "root": K._roots(chat)[0], "test": bool(chat.get("test")), "private": bool(chat.get("private"))}


def add(chat, name, args, why):
    """Set a step aside. -> its number"""
    v = _entry(chat, name, args); me, path = _same(v), str(args.get("path") or "")
    with LOCK:
        d = K._later_load()
        mine = [i for i, x in d.items() if x.get("chat") == v["chat"] and not x.get("say") and not x.get("done")]
        lid, marks = next((i for i in mine if _same(d[i], v["root"]) == me), None), _marks(args, v["root"])
        chat["_again"] = bool(chat.get("_again") or lid)
        if _short(name) == "write_file":          # a newer text for the same file takes the place of the older one
            for i in mine:
                if i != lid and _short(d[i].get("tool")) == "write_file" and (d[i].get("args") or {}).get("path") == path:
                    d.pop(i)
        if lid and d[lid].get("marks", marks) != marks:      # its script is another one now: a new question, the old card counts for nothing any more
            d.pop(lid); lid = None
        lid = lid or uuid.uuid4().hex[:8]
        d[lid] = dict(d.get(lid) or {}, **dict(v, title=chat.get("title") or "chat", what=str(args.get("command") or path or args.get("url") or "")[:300], why=why, time=time.time(),
                                               there=files_of(name, args, v["root"]), marks=marks))
        K._later_save(d)
    return lid


def told(chat):
    """What the person has answered since the last step, as steps for the job."""
    with LOCK:
        d = K._later_load()
        vs = sorted(((v.get("at", 0), i, v) for i, v in d.items() if v.get("chat") == chat.get("id") and v.get("say") and not v.get("ran") and i not in _taken), key=lambda x: x[:2])
    return [{"id": "ok_%s_%s" % (i, uuid.uuid4().hex[:6]), "type": "function", "function": {"name": v["tool"], "arguments": json.dumps(v.get("args") or {}, ensure_ascii=False)}} for _, i, v in vs]


def take(chat, call, name, args):
    """Right before a step runs. -> (number, answer) when a person has answered exactly this step in this chat, else (None, ""). Written down first, so a yes never counts twice."""
    now = _entry(chat, name, args)
    with LOCK:
        d = K._later_load(); me = _same(now); ask = str(call).split("_")[1] if str(call).startswith("ok_") else ""
        lid = next((i for i, v in d.items() if v.get("chat") == now["chat"] and v.get("say") and not v.get("ran") and i not in _taken and (i == ask or not ask and _same(v, now["root"]) == me)), None)
        if not lid:
            return None, ""
        v = d[lid]; say = "done" if v.get("done") else v["say"]
        if say == "yes" and not K.nolimits.on(chat) and (_same(v, now["root"]) != me or v.get("marks", _marks(args, now["root"])) != _marks(args, now["root"])):
            say = "changed"
            d.pop(lid); d[uuid.uuid4().hex[:8]] = dict({k: x for k, x in v.items() if k not in ("say", "at")}, **dict(now, marks=_marks(args, now["root"]), time=time.time()))
        elif say == "yes":
            v["ran"] = _RUN; _taken.add(lid); mine = K.installs.sign(args.get("command"), now["root"])
            if mine and mine not in chat.setdefault("ho_own", []):      # the project's own install scripts, exactly as the person saw them
                chat["ho_own"].append(mine)
        else:
            d.pop(lid)
        if not K._later_save(d):
            say = "unsaved"; _taken.add(lid)
            if not _ask_again(lid):
                threading.Thread(target=_until_saved, args=(lid,), daemon=True).start()
    if say == "no":
        chat.setdefault("ho_no", []).append(me)
    tell(now["chat"])
    return lid, say


def _ask_again(lid):
    """The disk is full, so nothing can be written down: the yes is taken back and the step is a question again. The shorter list goes over the old one, that needs no room."""
    with LOCK:
        d = K._later_load(); v = d.get(lid)
        if v:
            for k in ("say", "at", "ran"):
                v.pop(k, None)
            if not K._later_save(d):
                try:
                    with open(K.LATER_FILE, "r+b") as f:
                        room, b = len(f.read()), json.dumps(d, ensure_ascii=False).encode("utf-8")
                        if len(b) > room:
                            return False
                        f.seek(0); f.write(b.ljust(room)); f.flush(); os.fsync(f.fileno())
                except OSError:
                    return False
        _taken.discard(lid)
        return True


def _until_saved(lid):
    while not _ask_again(lid):
        time.sleep(3)


def finish(chat, lid, out):
    """The step is over. The same step in other chats: told that it is done, or asked again when it didn't work."""
    with LOCK:
        d = K._later_load(); d.pop(lid, None); more = [v for v in d.values() if v.get("with") == lid]
        for v in more:
            v.pop("with")
            if _worked(out):
                v.update(say="done", at=time.time())
        K._later_save(d)
    tell(chat.get("id"))
    for v in more:
        if v.get("say"):
            go_on(v["chat"])


def verdict(chat, name, args, say):
    """A person said yes to exactly this step: only a blocked folder still stands in its way."""
    if say != "yes":
        return "refused", SAYS[say]
    if K.nolimits.on(chat):
        return "allow", ""
    no = K.settings()["blocked_paths"]; b = K.nogo.yes(K.nogo.blocked, args, no, K._roots(chat) + K._starts(name))
    return ("blocked", "This path is blocked in Settings (%s)." % b) if b else K.nogo.yes(K._through, _short(name), args, K._roots(chat), no) or ("allow", "")


def refused(chat, name, args):
    """The person said no to exactly this in this answer."""
    return _same(_entry(chat, name, args)) in chat.get("ho_no", [])


def back(cid):
    """Stop: a yes that wasn't used yet is a question again. Nothing runs later that nobody expects any more."""
    with LOCK:
        d = K._later_load(); hit = [v for v in d.values() if v.get("chat") == cid and v.get("say") == "yes" and not v.get("ran")]
        for v in hit:
            v.pop("say"); v.pop("at", None)
        if hit:
            K._later_save(d)
    if hit:
        tell(cid)


def tell(cid):
    """The windows draw the list again."""
    K.publish("later", {"count": count()}, cid)


def here(cid):
    """The steps of one chat, for the card in it."""
    with LOCK:
        d = K._later_load(); mine = [(i, v) for i, v in d.items() if v.get("chat") == cid]
    return {"open": sorted((dict(row(v), id=i, time=v.get("time", 0)) for i, v in mine if not _said(d, v) and not _settled(v)), key=lambda x: x["time"]),
            "yes": sum(v.get("say") == "yes" and not v.get("ran") for _, v in mine)}


NAMES = {"command": "", "path": "File", "content": "What it writes", "old": "Takes out", "new": "Puts in", "url": "Address", "timeout": "Longest time in seconds"}


def row(v):
    """Everything a person has to see before a yes: the stored step itself, field by field, and the scripts it starts as they were when it was asked. The same in every list and card."""
    a, root = v.get("args") or {}, v.get("root") or ""
    show = [["" if k == "command" else NAMES.get(k, str(k).replace("_", " ")), _cut(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1))] for k, x in sorted(a.items(), key=lambda x: list(NAMES).index(x[0]) if x[0] in NAMES else 99)]
    if root and not any(re.match(r"[a-zA-Z]:[\\/]", str(a.get(k) or "")) for k in ("path",)):
        show.append(["In the folder", root])
    now, was = scripts(a.get("command"), root), v.get("marks")
    for p, b in now.items():
        name = os.path.basename(p); old = (was or {}).get(p, "")
        show.append(["It also starts the project's own scripts" if name == "package.json" else "The script " + name, "KryoSuite could not find this script, so nobody can say here what it does." if b is None else "It has changed since this question. After a yes you will be asked again." if was is not None and hashlib.sha1(b).hexdigest() != old else _cut(b.decode("utf-8", "replace"))])
    if now:
        show.append(["Please note", "Further files these scripts load are not checked."])
    return {"tool": _short(v.get("tool")), "why": v.get("why"), "what": _cut(str(a.get("command") or a.get("path") or a.get("url") or v.get("what") or "")), "show": show or [["", str(v.get("what") or "")]]}


def _cut(t, n=20000):
    return t if len(t) <= n else t[:n] + "\n... and %d more characters that are not shown here" % (len(t) - n)


def waiting(chat):
    return len(here(chat.get("id"))["open"])


def circles(chat, asked, did):
    """Asked for the same again, or nothing else was done: three such rounds, and going on makes no sense."""
    chat["_aside"] = chat.get("_aside", 0) + 1 if asked and (chat.pop("_again", False) or not did) else 0 if did else chat.get("_aside", 0)
    return chat["_aside"] >= 3 and waiting(chat) > 0


def wait_here(chat, emit):
    """Nothing goes on without a yes: say so and end the answer. The yes starts it again."""
    n = waiting(chat)
    text = "I need your OK before I can go on: %s below. As soon as you answer, I carry on by myself." % ("one step is waiting" if n == 1 else "%d steps are waiting" % n)
    chat.pop("_aside", None)
    getattr(emit, "drop", lambda: None)()
    show = getattr(emit, "go", None)
    show("\n\n" + text) if show else emit("delta", "\n\n" + text)
    last = chat["messages"][-1]
    if last.get("role") == "assistant" and not last.get("tool_calls"):
        last.update(content=((last.get("content") if isinstance(last.get("content"), str) else "") + "\n\n" + text).strip(), complete=True)
    else:
        chat["messages"].append({"role": "assistant", "content": text, "complete": True})
    K.save_chat(chat)
    return False


def go_on(cid):
    """A step was answered. A running job takes it by itself; otherwise the chat goes on from here, with or without a window."""
    with LOCK:
        if not cid or cid in _going:
            return
        _going.add(cid)

    def go():
        tried = None
        try:
            while not K.state.get("quitting"):
                if cid in K.state.get("live", {}) or cid in K.resume_list()["active"]:
                    time.sleep(.3); continue
                with LOCK:                # an answer that comes from here on starts its own helper
                    now = [c["id"].split("_")[1] for c in told({"id": cid})]
                    if not now or now == tried or cid in K.state.get("deleted", ()):
                        _going.discard(cid)
                        return
                tried = now if K.take_up(cid) else None
                time.sleep(.1)
        except Exception as e:
            K.log("a waiting step could not go on: %s" % type(e).__name__)
        finally:
            _going.discard(cid)
    threading.Thread(target=go, daemon=True).start()


def wake():
    """KryoSuite has started: answers nobody has used yet are used now. A step that was running when it ended is never run again; its job was told to look."""
    with LOCK:
        d = K._later_load(); old = [i for i, v in d.items() if v.get("ran") not in (None, _RUN) or v.get("say") and not os.path.exists(K.chat_path(str(v.get("chat"))))]
        for i in old:
            d.pop(i)
        if old:
            K._later_save(d)
        ids = {v.get("chat") for v in d.values() if v.get("say") == "yes" and not v.get("ran")}
    for cid in ids:
        go_on(cid)


def answer(b):
    """Yes or no to steps ("id" or "ids"), or {"settled": [ids]}: put away the settled ones that were on the screen."""
    with LOCK:
        d = K._later_load(); gs = _groups(d, True)
        if "settled" in b:
            seen = set(b["settled"] or []); go = [g for g in gs if g["settled"] and seen & set(g["ids"])]
            for i in [i for g in go for i in g["ids"]]:
                d.pop(i, None)
            K._later_save(d)
            return {"ok": True, "gone": len(go)}
        ok, error, chats, tell_no = bool(b.get("ok")), "", [], set()
        for lid in b.get("ids") or [b.get("id")]:
            v = d.get(lid) or {}
            if v.get("say") == "yes" and not v.get("ran") and lid not in _taken and not ok:       # a second thought in time
                v["say"] = "no"; chats.append(v["chat"]); continue
            if v.get("say") == "yes" and ok:              # pressed twice, or in two windows: it counts once
                chats.append(v["chat"]); continue
            g = next((g for g in gs if lid in g["ids"]), None)
            if not g or _said(d, v):
                error = "That one is already handled."; continue
            if ok and g["settled"]:
                error = g["settled"] + " Nothing was done."; continue
            cid = b["chat"] if b.get("chat") in g["chats"] else v["chat"] if v.get("chat") in g["chats"] else g["chat"]
            mine = lid if v.get("chat") == cid else next(i for i in g["ids"] if d[i].get("chat") == cid)
            for i in g["ids"]:
                if ok:
                    d[i].update({"say": "yes", "at": time.time()} if i == mine else {"with": mine})
                elif g["settled"]:
                    d.pop(i)
                elif not b.get("chat") or i == mine:
                    d[i].update(say="no", at=time.time()); tell_no.add(d[i]["chat"])
            chats.append(cid)
        if chats and not K._later_save(d):
            return {"ok": False, "error": "KryoSuite can't write to its disk right now, so nothing was changed. Make some room and press it again."}
    if not chats:
        return {"ok": False, "error": error or "That one is already handled."}
    for cid in set(chats) | tell_no:
        tell(cid)
        if ok or b.get("chat") == cid and not here(cid)["open"]:       # a no from the long list starts nothing; in the chat the last no lets the job go on without the step
            go_on(cid)
    return {"ok": True, "chats": sorted(set(chats)), "error": error}


# ====================================================================== 2. the folders that only grow
BIG = 1e9                        # below this nobody needs to hear about it
FRESH = 3600                     # a file added this lately may still wait in a message that isn't sent yet
PLAN = {}                        # the one question that is open now: exactly these files
_empty = threading.Lock()
LINK = stat.FILE_ATTRIBUTE_REPARSE_POINT


def folder(which):
    return {"trash": os.path.join(K.DATA, "trash"), "uploads": os.path.join(K.HOME, "uploads")}[which]


def walk(top, dirs=None):
    """(path, size, time) of every file. A link to another place is never followed, and never listed."""
    todo = [top]
    while todo:
        d = todo.pop()
        try:
            es = list(os.scandir(d))
        except OSError:
            continue
        for e in es:
            try:
                s = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if s.st_file_attributes & LINK:
                continue
            if stat.S_ISDIR(s.st_mode):
                todo.append(e.path)
                if dirs is not None:
                    dirs.append(e.path)
            else:
                yield e.path, s.st_size, s.st_mtime_ns


def _root(which):
    """The real place of the folder, written so that odd names (a dot at the end, very long) mean exactly themselves. None = a link, or not there."""
    p = folder(which)
    try:
        if os.lstat(p).st_file_attributes & LINK:
            return None
    except OSError:
        return None
    p = os.path.realpath(p)
    return p if p.startswith("\\\\") else "\\\\?\\" + p


def big():
    """What Settings shows: only folders that are worth a word."""
    keys = {folder(w): w for w in ("trash", "uploads")}
    return [dict(f, empty=keys[f["path"]] if f["path"] in keys and _root(keys[f["path"]]) else "") for f in K.room_used() if f["bytes"] >= BIG]


def _running():
    """(ids, all the words) of the chats and jobs that are running or waiting for their turn."""
    st = K.state
    ids = set(st.get("live") or {}) | set(K.waiting_approval_chats()) | set(st["inject"].all_words()) | {c for c, a in list(K.ACTIVE.items()) if a.get("busy")}
    jobs = [j for j in list(K.create_api.JOBS.values()) + list(st["jobs"].values()) if j.get("state") in ("running", "queued")]
    for n in range(9):
        try:
            return ids, json.dumps([jobs, [[(st.get("live") or {}).get(i), K.load_chat(i)] for i in ids], st["inject"].all_words()], ensure_ascii=False, default=str).lower()
        except (RuntimeError, K.safe_json.InUse):     # it grew while we were reading, or another program holds a chat
            time.sleep(.1)
    return ids, None


def _in_use(which, root):
    ids, words = _running()
    stamps = {words[m.start():m.start() + 7] for m in re.finditer(r"\d{6}_", words)} if words else set()
    tops = {}

    def used(p):
        if words is None:
            return True
        if which == "trash":     # the chat or thing the file belongs to
            n = p[len(root) + 1:].split("\\")[0].lower(); n = n[:-5] if n.endswith(".json") else n
            if n not in tops:
                tops[n] = bool(re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(n), words)) or any(str(i).lower() in n for i in ids)
            return tops[n]
        n = os.path.basename(p).lower()
        return n in words if n[:7] in stamps or not re.match(r"\d{6}_", n) else False
    return used


def plan(which):
    """Count what would go. Nothing is touched yet."""
    root, dirs = _root(which), []
    if not root:
        return {"ok": False, "error": "That folder is kept in another place, so KryoSuite doesn't empty it."}
    used, files, kept, now = _in_use(which, root), [], 0, time.time()
    for f in walk(root, dirs):
        if used(f[0]) or which == "uploads" and now - f[2] / 1e9 < FRESH:
            kept += 1
        else:
            files.append(f)
    PLAN.clear(); PLAN.update(id=uuid.uuid4().hex, which=which, root=root, files=files, dirs=dirs, at=now)
    return {"ok": True, "id": PLAN["id"], "files": len(files), "bytes": sum(f[1] for f in files), "kept": kept}


def _still(root, p):
    """Really inside the folder, also when somebody just put a link in the way."""
    d = os.path.dirname(p)
    return (d + "\\").lower().startswith(root.lower() + "\\") and os.path.normcase(os.path.realpath(d)) == os.path.normcase(d)


def _remove(root, f):
    p, size, when = f
    s = os.lstat(p)
    if s.st_file_attributes & LINK or not stat.S_ISREG(s.st_mode) or (s.st_size, s.st_mtime_ns) != (size, when) or not _still(root, p):
        return False             # not the file that was counted
    try:
        os.unlink(p)
    except PermissionError:
        if not s.st_file_attributes & stat.FILE_ATTRIBUTE_READONLY or s.st_nlink > 1:
            raise
        os.chmod(p, stat.S_IWRITE); os.unlink(p)
    return True


def empty(pid):
    """After the yes. Only the files that were counted go; what is in use by now stays."""
    with _empty:
        if not pid or PLAN.get("id") != pid or time.time() - PLAN["at"] > 1800:
            return {"ok": False, "error": "That was a while ago. Press Empty again to count anew."}
        p = dict(PLAN); PLAN.clear(); root = p["root"]
        if _root(p["which"]) != root:
            return {"ok": False, "error": "That folder has moved. Nothing was deleted."}
        gone = size = kept = 0; used, looked = None, 0; chats = set()
        for f in p["files"]:
            if time.time() - looked > 2:      # a chat may have started meanwhile
                used, looked = _in_use(p["which"], root), time.time()
            try:
                if not used(f[0]) and _remove(root, f):
                    gone += 1; size += f[1]; c = re.match(r"([A-Za-z0-9_]{1,40}?)(?:-\d+)?\.json$", os.path.basename(f[0])) if p["which"] == "trash" else None
                    if c: chats.add(c.group(1))
                else:
                    kept += 1
            except FileNotFoundError:
                pass
            except OSError:
                kept += 1                      # open in another program
        if chats and hasattr(K, "keepsafe"):          # deleted for good also means out of the automatic backups; a chat that is here again stays in them
            try: K.keepsafe.forget({c for c in chats if not os.path.exists(os.path.join(K.CHATS, c + ".json"))})
            except OSError as e: K.log("automatic backup, forgetting: " + type(e).__name__)
        today = datetime.date.today().isoformat()
        for d in reversed(p["dirs"]):
            try:
                if os.path.basename(d) != today and _still(root, d) and not os.lstat(d).st_file_attributes & LINK:
                    os.rmdir(d)                # only when nothing is left in it
            except OSError:
                pass
        K.log("emptied by the owner: %s, %d files, %s, %d stayed" % (p["which"], gone, sizes.said(size), kept))
        return {"ok": True, "files": gone, "bytes": size, "kept": kept}
