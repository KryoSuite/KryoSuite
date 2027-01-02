# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# steps.py - how many steps one answer took. One step = the model worked once, with the tools it called in that round.
# Fed by run_turn, the harnesses and the helper team; read by web\steps.js. Nothing here runs per word, only per step and per tool,
# and nothing here may ever break an answer: every call swallows its own trouble.
#
# While an answer runs its count lives in chat["_steps"], so it is saved whenever the chat is and an interrupted answer counts on.
# When the answer is over it moves to the last message of that answer as message["stp"]. Messages without it are older: nothing is shown.
# The names inside are single letters on purpose: the chat search looks through the whole file, and words like "tools" would match everywhere.
#   record: n steps, s seconds, l list of steps, hn rounds of helpers, lim most steps allowed, h harness, w why it ended (L limit, S stopped by
#           the user, P paused by KryoSuite, E error, X cut off), u the harness didn't say its rounds, p some steps were not seen, lt tools without a step
#   step:   s seconds, i tokens read, o tokens written, r tries again, g picked up after an interruption, q not finished, t tools, m more tools than listed
#   tool:   t name, x what it was about, s seconds (none = no result yet), b why it failed, z set aside, a seconds waiting for an OK, hs helpers, c rounds of the checker
#   k where the time went, seconds: f until the first sentence could be read, lo loading the model, rd until the model's first sign (reading), th thinking, wr writing. Tools and waiting for an OK stand with the tools.
#   helper: x title, n steps, r tries again, s seconds, o tokens written, e how it stands (first letter of waiting, working = k, paused, done, stopped, failed)
import collections, functools, json, os, re, threading, time, traceback

K = None
LIVE, LAST, _mx = {}, collections.OrderedDict(), threading.RLock()
MOST, TOOLS = 400, 30       # listed per answer, listed per step; everything is counted
BAD = re.compile(r"\s*(Error\b|Blocked:|Not done|Not split|Not run|Skipped:|Interrupted before|The user declined|Exit code [1-9-]|exit [1-9-]|<tool_use_error>)")


def start(kryosuite):
    global K
    K = kryosuite


def _calm(f):
    @functools.wraps(f)
    def g(*a, **k):
        try:
            return f(*a, **k)
        except Exception:
            try:
                K.log("steps ERR " + traceback.format_exc()[-600:])
            except Exception:
                pass
    return g


class _Run:
    """One answer at work."""
    def __init__(self, chat, emit, rec, again):
        self.chat, self.emit, self.rec, self.again = chat, emit, rec, again
        try:
            self.root = K._roots(chat)[0]          # folders are named from here
        except Exception as e:
            self.root = ""; K.log("steps: no folder to name from: %r" % e)          # then steps carry no place; the record itself must never be lost for that
        self.t0, self.had, self.before = time.time(), rec["s"], rec["n"]
        self.cur, self.s0, self.shad, self.open, self.on, self.last, self.why, self.redo = None, 0.0, 0.0, False, {}, None, "", False
        if again and rec["l"] and rec["l"][-1].get("q"):       # the last round was cut off in the middle: it is the same step that goes on
            self.redo = True
        self.ph, self.at, self.words = "rd", self.t0, None if again else ""

    def spent(self, now, nxt):
        """The time since the last event belongs to what was going on."""
        k, d = self.rec.setdefault("k", {}), now - self.at
        if self.ph == "rd":
            a, z = K.LOADED_AT.get(self.chat.get("model") or K.settings()["default_model"], (0, 0))
            lo = max(0.0, min(now, z) - max(self.at, a)); d -= lo
            if lo:
                k["lo"] = round(k.get("lo", 0) + lo, 2)
        if self.ph:
            k[self.ph] = round(k.get(self.ph, 0) + d, 2)
        self.at, self.ph = now, nxt

    def tick(self):
        now = time.time()
        self.rec["s"] = round(self.had + now - self.t0, 1)
        if self.cur is not None:
            self.cur["s"] = round(self.shad + now - self.s0, 1)

    def event(self):
        d = {"n": self.rec["n"]}
        if self.rec.get("lim"):
            d["lim"] = self.rec["lim"]
        if self.rec["hn"]:
            d["hn"] = self.rec["hn"]
        return d


def _new():
    return {"n": 0, "s": 0.0, "hn": 0, "l": []}


def _turn(chat):
    """The assistant messages of the newest answer, newest first."""
    for m in reversed(chat.get("messages") or []):
        if m.get("role") == "user" and not m.get("auto") and not m.get("mid"):
            return
        if m.get("role") == "assistant":
            yield m


def _attach(chat, rec):
    m = next(_turn(chat), None)
    if m is not None and (rec["n"] or rec.get("lt") or rec.get("u")):
        m["stp"] = rec


# ---------------------------------------------------------------- from run_turn
@_calm
def begin_answer(chat, emit, carry_on=False, resend=False):
    rec = chat.get("_steps")
    if not carry_on and rec is not None:
        chat.pop("_steps")
        if not resend and isinstance(rec, dict):       # an answer that was cut off and never finished: its count stays with what it wrote
            rec["w"] = "X"
            _attach(chat, rec)
        rec = None
    if not isinstance(rec, dict) or "l" not in rec:
        rec = _new()
        if carry_on:
            rec["p"] = 1
    rec.pop("w", None)
    h = K.harness_of(chat)
    if h != "direct":
        rec["h"] = h
    chat["_steps"] = rec
    with _mx:
        LIVE[chat["id"]] = _Run(chat, emit, rec, carry_on)


@_calm
def from_the_start(key):
    """Another model does the whole request again: what the first one did is gone from the chat, so it isn't counted. The time is."""
    v = LIVE.get(key)
    if v:
        with _mx:
            v.tick()
            v.rec.update(n=0, hn=0, l=[])
            v.rec.pop("lt", None)
            v.before, v.cur, v.open, v.redo, v.last, v.why = 0, None, False, False, None, ""
            v.on.clear()


@_calm
def end_answer(chat, stopped=False):
    """Just before 'done' goes out: the window reads the record as soon as it hears that."""
    key = chat["id"]
    v = LIVE.get(key)
    if not v or K.state.get("quitting"):        # KryoSuite is restarting: the answer isn't over, its count waits in the chat
        return
    with _mx:
        v.tick()
        v.spent(time.time(), "")
        rec = v.rec
        if v.words and re.search(r"\w", v.words):          # one short answer without an end sign: "42"
            rec["k"]["f"] = rec["s"]
        if stopped:
            v.why = "S" if key in K.state.get("user_stops", {}) else "P"
        if v.why:
            rec["w"] = v.why
        if v.cur is not None and v.open and not v.why:
            v.cur.pop("q", None)
        if not rec["n"] and rec.get("h") and not v.why:
            rec["u"] = 1
        chat.pop("_steps", None)
        _attach(chat, rec)
        K.goon.ended(chat, {"S": "stop", "P": "pause", "L": "steps", "E": "error"}.get(rec.get("w"), ""), rec)
        LIVE.pop(key, None)
        LAST[key] = json.loads(json.dumps(rec))
        while len(LAST) > 20:
            LAST.popitem(last=False)
    K.save_chat(chat)


@_calm
def leave(key):
    """Whatever happened: a finished answer never stays in memory."""
    LIVE.pop(key, None)


@_calm
def settle(chat):
    """KryoSuite gave up on carrying this answer on."""
    rec = chat.pop("_steps", None)
    if isinstance(rec, dict) and "l" in rec:
        rec["w"] = "X"
        _attach(chat, rec)


@_calm
def take_back(chat):
    """An answer is carried on: its count goes on too."""
    if "_steps" not in chat:
        m = next((m for m in _turn(chat) if "stp" in m), None)
        if m:
            chat["_steps"] = m.pop("stp")


# ---------------------------------------------------------------- from the harnesses
@_calm
def begin(key, limit=0):
    """The model starts working. When it never finished the last round, this is the same step tried again."""
    v = LIVE.get(key)
    if not v:
        return
    with _mx:
        if v.open:
            v.cur["r"] = v.cur.get("r", 0) + 1
            return
        v.tick()
        if v.redo:
            v.cur, v.before = v.rec["l"][-1], v.rec["n"] - 1
        else:
            v.cur = {"s": 0.0, "t": []}
            v.rec["n"] += 1
            if len(v.rec["l"]) < MOST:
                v.rec["l"].append(v.cur)
        if v.again:
            v.cur["g"] = 1
        v.again = v.redo = False
        v.s0, v.shad, v.open, v.cur["q"] = time.time(), v.cur["s"], True, 1
        if limit:
            v.rec["lim"] = v.before + limit          # after an interruption the app starts counting towards its limit again
        d = v.event()
    v.emit("step", d)


_END = re.compile(r"[.!?:\u2026](?:\s|$)|\n")


def seen(key, ev, data):
    """Every event of an answer comes by here, also each word: so only a look at the clock and two sums."""
    v = LIVE.get(key)
    if not v or ev not in ("thinking", "delta", "tool_building", "tool_start", "tool_end", "approval", "first", "heard thinking", "heard writing"):
        return
    try:
        now = time.time()
        if ev == "first":           # the sentence before the work (firstly.py): that is what the person can read first
            v.spent(now, "rd")
            if v.words is not None:
                v.words = None
                v.rec["k"]["f"] = round(v.had + now - v.t0, 1)
        elif ev in ("thinking", "heard thinking"):
            v.spent(now, "th")
        elif ev in ("delta", "tool_building", "heard writing"):
            v.spent(now, "wr")
            if ev == "delta" and v.words is not None:
                v.words += str(data)
                if len(v.words) > 60 or _END.search(v.words.strip() + " ") and re.search(r"\w", v.words):
                    v.words = None
                    v.rec["k"]["f"] = round(v.had + now - v.t0, 1)
        else:
            v.spent(now, "rd" if ev == "tool_end" else "")
    except Exception:
        pass


@_calm
def note(key, text):
    """what KryoSuite itself said between the steps. Kept with the record: y = [after how many steps, the words]. So the saved chat can tell it, too."""
    v, text = LIVE.get(key), str(text or "").strip()
    if v and text:
        with _mx:
            y = v.rec.setdefault("y", [])
            if len(y) < MOST and not (y and y[-1] == [v.rec["n"], text[:600]]):
                y.append([v.rec["n"], text[:600]])


@_calm
def again(key):
    """The model went away in the middle and is asked once more."""
    v = LIVE.get(key)
    if v and v.cur is not None:
        v.cur["r"] = v.cur.get("r", 0) + 1


@_calm
def wrote(key, read=None, written=None):
    """The model is finished with this round (its tools may still have to run)."""
    v = LIVE.get(key)
    if not v or v.cur is None or not v.open:
        return
    with _mx:
        if read:
            v.cur["i"] = int(read)
        if written:
            v.cur["o"] = int(written)
        if key not in K.state["stops"]:         # stopped in the middle: stays marked as not finished
            v.open = False
            v.cur.pop("q", None)
        v.tick()


@_calm
def finished(key, read=None, written=None):
    """For a harness that says when a round is over, and not always when it began."""
    v = LIVE.get(key)
    if v and not v.open:
        begin(key)
    wrote(key, read, written)


@_calm
def missed(key):
    """Part of the answer was made while KryoSuite was away."""
    v = LIVE.get(key)
    if v:
        v.rec["p"] = 1


@_calm
def tokens(key, read=None, written=None):
    """Only the numbers, for a harness that says them in pieces."""
    v = LIVE.get(key)
    if v and v.cur is not None:
        if read:
            v.cur["i"] = int(read)
        if written:
            v.cur["o"] = int(written)


@_calm
def limit_hit(key):
    v = LIVE.get(key)
    if v:
        v.why = "L"


@_calm
def failed(key):
    v = LIVE.get(key)
    if v:
        v.why = "E"


_LOOKS, _HUNTS, _FILE = ("list_dir", "list", "ls"), ("search_files", "grep", "glob"), ("read_file", "read", "write_file", "write", "edit_file", "edit", "multiedit", "patch")


def _place(p, root):
    """a place as the chat names it: "" = the working folder itself, a short name inside it, the whole path outside. Only the text is looked at, never the disk."""
    q = os.path.normpath(os.path.join(root, os.path.expandvars(os.path.expanduser(str(p or "").strip().strip('"')))))
    r = os.path.normpath(root)
    if os.path.normcase(q) == os.path.normcase(r):
        return ""
    if os.path.normcase(q).startswith(os.path.normcase(r).rstrip("\\") + "\\"):
        q = q[len(r.rstrip("\\")) + 1:]
    return q if len(q) <= 110 else q[:30] + "\u2026" + q[-79:]


def named(key, d):
    """{"x": what, "w": where} for a step that reads or changes files, {} for every other. The page and the kept steps say the same."""
    v = LIVE.get(key); a = d.get("args"); t = str(d.get("tool") or "").split("__")[-1].lower()
    if not v or not getattr(v, "root", None) or not isinstance(a, dict):
        return {}
    p = next((a[k] for k in ("path", "file_path", "filePath", "folder", "file") if isinstance(a.get(k), str) and a[k].strip()), "")
    if t in _LOOKS:
        return {"x": _place(p, v.root)}
    if t in _HUNTS:
        x = next((a[k] for k in ("pattern", "query", "text") if isinstance(a.get(k), str)), "")
        return {"x": " ".join(x.split())[:80], "w": _place(p, v.root)}
    if t in _FILE and p:
        x = _place(p, v.root)
        return {"x": x if os.path.isabs(x) or x.startswith("\\\\") or "\u2026" in x else os.path.basename(x)[:80]}
    return {}


def _about(args):
    """In a few letters what a tool was used on: a file name, a command, a search."""
    a = args if isinstance(args, dict) else {}
    for k in ("path", "file_path", "filePath", "file", "folder"):
        if isinstance(a.get(k), str) and a[k].strip():
            x = os.path.basename(a[k].strip().rstrip("/\\")) or a[k]
            return "" if x in (".", "/", "\\") else x[:80]
    for k in ("command", "query", "q", "url", "pattern", "name", "key"):
        if isinstance(a.get(k), str) and a[k].strip():
            return " ".join(a[k].split())[:80]
    if isinstance(a.get("pieces"), list):
        return str(len(a["pieces"]))
    return ""


def _tool(v, d):
    e = {"t": str(d.get("tool") or "tool").split("__")[-1][:60], "x": _about(d.get("args")), "s": None}
    e.update(d.get("at") or {})
    if e["t"] == "split_work":
        e.update(hs=[], c=0)
    k = d.get("time") or {}                      # a harness that only tells about a tool afterwards says how long it took
    began = time.time() - (k["end"] - k["start"]) / 1000 if k.get("start") and k.get("end") else time.time()
    if v.cur is None:
        into = v.rec.setdefault("lt", [])
    else:
        into = v.cur["t"]
    if len(into) < TOOLS:
        into.append(e)
    elif v.cur is not None:
        v.cur["m"] = v.cur.get("m", 0) + 1
    v.on[d.get("id")], v.last = (e, began), e
    return e


@_calm
def tool(key, d):
    v = LIVE.get(key)
    if v:
        d = d if "at" in d else dict(d, at=named(key, d))
        with _mx:
            if d.get("id") in v.on:              # OpenCode tells the same one twice: waiting, then at work
                e = v.on[d["id"]][0]
                e["x"] = e["x"] or _about(d.get("args"))
                e.update(d.get("at") or {})
            else:
                _tool(v, d)


@_calm
def tool_done(key, d):
    v = LIVE.get(key)
    if v:
        with _mx:
            if d.get("id") not in v.on:
                _tool(v, d)
            e, t = v.on.pop(d.get("id"))
            e["s"] = round(time.time() - t, 1)
            x = str(d.get("text") or "")
            if x.startswith("Set aside for the owner"):
                e["z"] = 1
            elif d.get("failed") or BAD.match(x):
                e["b"] = " ".join(re.sub(r"</?\w+>", " ", x).split())[:140] or "it gave no reason"
            v.tick()


def waited(key, id_, ask, *a):
    """Asks for the user's OK and remembers how long that took, so a slow answer isn't blamed on the tool."""
    t = time.time()
    try:
        return ask(*a)
    finally:
        _waited(key, id_, time.time() - t)


@_calm
def _waited(key, id_, secs):
    v = LIVE.get(key)
    if v and id_ in v.on and secs >= 1:
        v.on[id_][0]["a"] = round(secs)


# ---------------------------------------------------------------- from the helper team (swarm.py)
_LETTER = {"waiting": "w", "working": "k", "paused": "p", "done": "d", "stopped": "s", "failed": "f"}


@_calm
def helper_begins(team, h):
    """A helper (or the checker, number 0) asks the model. Its last round broke off by itself = the same step again."""
    with _mx:
        if not h.i:
            team["checks"] = team.get("checks", 0) + 1
        elif h.round_open and not (h.round_had and not h.text):
            h.retries += h.round_broke
            return
        else:
            h.steps += 1
    _team(team, True)


@_calm
def helper_ends(team, h, end, secs):
    with _mx:
        h.round_open, h.round_broke, h.round_had = end not in ("done", "cut", "redirect"), end not in ("pause", "stop"), bool(h.text)
        h.secs += secs


@_calm
def team_over(team):
    _team(team, False)


def _team(team, tell):
    v = LIVE.get(team.get("key"))
    if not v or v.last is None or "hs" not in v.last:
        return
    with _mx:
        e, hs = v.last, team["helpers"]
        was = sum(h["n"] for h in e["hs"]) + e["c"]
        e["hs"] = [{"x": h.title[:80], "n": h.steps, "r": h.retries, "s": round(h.secs, 1), "o": h.tokens, "e": _LETTER.get(h.state, "")} for h in hs]
        e["c"] = team.get("checks", 0)
        v.rec["hn"] += sum(h.steps for h in hs) + e["c"] - was
        d = v.event()
    if tell:
        v.emit("step", d)


# ---------------------------------------------------------------- for the window
def view(cid):
    """The answer that is running in this chat, or the last one that ended. {} = nothing known (then the chat itself has it)."""
    with _mx:
        v = LIVE.get(cid)
        if v:
            if v.rec["n"] or v.rec.get("lt"):
                v.tick()
            return {"live": True, "rec": json.loads(json.dumps(v.rec))}
        return {"live": False, "rec": LAST[cid]} if cid in LAST else {}
