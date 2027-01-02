# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# swarm.py - several helpers at once on the ONE loaded model. Fully local: talks only to the engine that already runs.
# The chat model splits a big job into separate pieces, helpers write them at the same time, a checker reads every piece and
# sends weak ones back once. Each helper has its own file, so no two ever write the same one. Every finished piece is on disk
# at once: after a crash or restart only the missing pieces are made again.
# How many helpers fit is learned from real use: the most that keep every helper above FLOOR words a second.
# The finished pieces are the answer: they go to the user in the right order as they get ready, and nobody writes them a second time.
import ast, functools, hashlib, http.client, json, os, queue, re, socket, threading, time, urllib.parse, urllib.request
import seams, steps

FLOOR = 20.0            # tokens a second each; slower feels unusable
QUIET = 90              # seconds without a word (after the first one) = the line is dead
AWAY = 180              # so long a model may be away (loading, restarted) before a helper gives up
MOST = 8                # at the same time
PIECES = 24             # in one job
FITS = 26000            # characters that go back into the chat; more becomes a document of its own
LEAST = 3000            # words: a shorter answer is quicker written by one alone
EACH = 110              # tokens a piece has on average, or cutting it up costs more than it brings
PAYS = 1.4              # together at least this much faster than one alone, or the team isn't offered; measured again every day
LONGEST = 20 * 60       # seconds of writing for one piece; then it ends where it is, and that is said
K = CREATE = None
TEAMS, _mx = {}, threading.RLock()
NAME = "team__split_work"


def start(kryosuite, create):
    global K, CREATE
    K, CREATE = kryosuite, create


def tool():
    S = lambda d: {"type": "string", "description": d}
    return {"type": "function", "function": {"name": NAME, "description":
            "For ONE LONG text (over 3000 words) with 2 to 24 parts that can be written at the same time: helpers write the parts and the user sees them, joined, as your answer. "
            "For example the chapters of a guide or a report with sections. Never for programs or web pages, short answers, lists of short answers, or steps where each needs the result of the one before: write those yourself. Decide quickly and keep the plan short: nothing is written until it is finished.",
            "parameters": {"type": "object", "required": ["words", "goal", "pieces", "closing"], "properties": {
                "words": {"type": "integer", "description": "Write this first: about how many words the whole text has"},
                "goal": S("What all helpers must agree on, short: names, style, numbers, limits. Under 60 words. The helpers also read the user's message, so never copy it"),
                "headings": {"type": "boolean", "description": "true = show each title as a heading above its part"},
                "opening": S("One or two sentences shown before the parts. Leave out when the user wants a fixed form"),
                "closing": S("One or two sentences shown after the parts. Empty when the user wants a fixed form or nothing is needed"),
                "pieces": {"type": "array", "items": {"type": "object", "required": ["title", "task", "words"], "properties": {
                    "title": S("The heading or name of this part"), "task": S("Under 20 words: what only this part covers. The helper has the user's whole message in front of it: never copy facts, rules or lengths from there"), "words": {"type": "integer", "description": "About how many words this part has"},
                    "after_others": {"type": "boolean", "description": "true only for a part that has to read the finished others first, like a summary"}}}}}}}}


# ---------------------------------------------------------------- is it worth it?
@functools.lru_cache(maxsize=64)
def tokens(t):
    """About how many tokens a text is. Digits and signs are one each, so tables and code come out much bigger than plain words."""
    d = sum(c.isdigit() for c in t); far = sum(ord(c) > 0x2E80 for c in t); near = sum(c.isalpha() and 127 < ord(c) <= 0x2E80 for c in t); plain = sum(c.isalpha() and c < "\x80" for c in t); gaps = sum(c.isspace() for c in t)
    return int(d + far * 1.2 + near / 2.2 + plain / 3.6 + (len(t) - d - far - near - plain - gaps) * 0.7) + 1


def _pieces(args):
    """The pieces, whatever form the model gave them. -> (list, "" or what is wrong)"""
    ps = args.get("pieces") or []
    if isinstance(ps, str):
        for read in (json.loads, ast.literal_eval):
            try:
                ps = read(ps.strip())
                break
            except (ValueError, SyntaxError, MemoryError, RecursionError):
                pass
        if isinstance(ps, str):
            return [], "Not split: pieces must be a list, each with a title and a task."
    if isinstance(ps, dict):
        ps = ps["pieces"] if isinstance(ps.get("pieces"), list) else [ps] if "task" in ps else [dict(v, title=v.get("title") or k) if isinstance(v, dict) else {"title": k, "task": v} for k, v in ps.items()]
    out = []
    for k, p in enumerate(ps if isinstance(ps, list) else []):
        p = {"task": p} if isinstance(p, str) else p if isinstance(p, dict) else {}
        if not str(p.get("task") or "").strip():
            return [], "Not split: piece %d (%s) has no task. Send all pieces again, each with a title and a task." % (k + 1, str(p.get("title") or "no title")[:80])
        words = _number(p.get("words"))
        names = [seams.clean_name(x) for x in (re.split(r"[,;]\s*|\s+", p["file"].strip()) if isinstance(p.get("file"), str) else [])]
        out.append({"title": " ".join(str(p.get("title") or "").split())[:80], "task": str(p["task"]), "words": words, "files": [x for x in names if x], "after": p.get("after_others") is True})
    return out, ""


def _size(p):
    """Expected tokens of a piece."""
    return p.get("words", 0) * 1.4


def too_short(call):
    """While the model is still writing its call: the length comes first, so a short job is dropped after a few words instead of after the whole call."""
    m = re.match(r'\s*\{\s*"words"\s*:\s*(?:"\D{0,8}(\d[\d,.\' ]*)[^"\d]*"|(\d+))\s*[,}]', call.get("arguments") or "") if call.get("name") == NAME else None
    return bool(m) and _number(m.group(1) or m.group(2)) < LEAST


def _number(x):
    """3500, "3500", "3,500", "about 3.500 words" -> 3500"""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return max(0, int(x)) if x == x and abs(x) < 1e9 else 0
    m = re.search(r"\d+(?:[,.' ]\d{3})+(?!\d)|\d+", str(x or "")); return int(re.sub(r"\D", "", m.group(0))[:9]) if m else 0


def _result(args):
    return args.get("result") if args.get("result") in ("files", "page") else "text"


CODE = False        #, measured: a program of 6 files written by helpers passed 45% of its tests in 429 s, the model alone 95% in 202 s


def alone(args):
    """Why one model does this better by itself, or "". Counts only what was said about the pieces; no sizes = no opinion."""
    if too_short({"name": NAME, "arguments": json.dumps({"words": args.get("words")}, default=str)}):
        return "Not split: too short to be worth it."
    if args.get("result", "text") != "text" and not CODE:
        return "Not split: the parts of a program or page need each other. Write it yourself."
    ps, bad = _pieces(args)
    if bad or len(ps) < 2:
        return bad or "Not split: this needs at least two separate pieces."
    waits = sum(p["after"] for p in ps)
    if len(ps) - waits < 2 or waits > max(1, len(ps) // 3):
        return "Not split: these parts need each other."
    if any(not p["words"] for p in ps):
        return ""
    each = [_size(p) for p in ps]
    return "Not split: too short to be worth it." if sum(each) < LEAST * 0.7 or sum(each) / len(each) < EACH or max(each) > 0.75 * sum(each) else ""


def pays(model):
    """Is a team really faster with this model on this PC? Measured, never assumed: until that is done, and with one place, the model works alone."""
    r = _known().get(model, {})
    if places(model) != 1 and time.time() - r.get("gain_at", 0) > 86400 and model not in GAUGING:
        GAUGING.add(model)
        threading.Thread(target=_gauge, args=(model,), daemon=True).start()
    return places(model) != 1 and helpers(model) > 1 and r.get("gain", 0) >= PAYS


GAUGING = set()


def _gauge(model):
    """A few words from one and then from several at once, in a quiet moment after an answer. About two seconds, once a day."""
    ask = {"model": model, "messages": [{"role": "user", "content": "Write the numbers from one to one hundred as words."}], "stream": False, "max_tokens": 48, "ignore_eos": True}
    live = lambda: bool(K.state.get("live"))

    def one(base, at):
        body = K.nano_body(dict(ask, chat_template_kwargs=K.thinking_for(model, "off"))); t = time.time()
        with urllib.request.urlopen(urllib.request.Request(base + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60) as r:
            d = json.loads(r.read())
        K.usage.answer(model, d)
        at.append((d.get("timings") or {}).get("predicted_per_second") or (d.get("usage") or {}).get("completion_tokens", 0) / max(time.time() - t, 0.01))
    try:
        end, quiet = time.time() + 1800, 0
        while quiet < 3:                     # nobody is writing, and hasn't for a moment
            if time.time() > end:
                return
            time.sleep(1)
            quiet = 0 if live() else quiet + 1
        with CREATE.chat_slot(None, None, K.on_main(model)), K.card_turn(model):
            n = places(model)
            n = min(4, n - 1 if n > 2 else n)              # one place is left alone: it may still remember the open chat
            if n < 2 or getattr(CREATE, "game_running", bool)():
                return
            base, single = K.engine_for(model), []
            one(base, single)
            for n in (n, 2):
                rates = []
                ts = [threading.Thread(target=one, args=(base, rates), daemon=True) for _ in range(n)]
                for t in ts:
                    t.start()
                for t in ts:
                    t.join(70)
                if len(rates) < n or not single[0] or live():        # somebody began to write: another time
                    return
                gained(model, sum(rates) / single[0])
                learn(model, n, min(rates))
                if min(rates) >= FLOOR or n == 2:
                    break
    except Exception as e:
        K.log("team: could not measure (%s)" % type(e).__name__)
    finally:
        GAUGING.discard(model)


def places(model):
    """How many answers the loaded engine can write at once, 0 = not known yet. Never loads anything."""
    n, at = PLACES.get(model, (0, 0))
    if time.time() - at > 30:
        try:
            if any(m["id"] == model and m.get("status") == "loaded" for m in K.models()):
                n = int(_get(K.engine_for(model), "/props", model).get("total_slots") or 0)
                PLACES[model] = n, time.time()
            else:
                n = 0
        except Exception:
            n = 0
    return n


PLACES = {}


# ---------------------------------------------------------------- how many at once
def _file():
    return os.path.join(K.DATA, "team.json")


def _known():
    try:
        with open(_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _get(base, path, model):
    with urllib.request.urlopen(base + path + "?model=" + urllib.parse.quote(model), timeout=5) as r:
        return json.loads(r.read())


def _engine(base, model):
    """-> (answers at once, room of each one or 0 when it does not say). The engine says so itself; right after a load it may need a moment."""
    for wait in (0.5, 2, 0):
        try:
            d = _get(base, "/props", model)
            return max(1, int(d.get("total_slots") or 1)), int((d.get("default_generation_settings") or {}).get("n_ctx") or 0)
        except Exception:
            time.sleep(wait)
    return 1, 0


def _moving(base, model):
    """Does the engine write for anybody? Then a silent helper may only be waiting for memory that somebody else uses."""
    try:
        a = _get(base, "/slots", model)
        time.sleep(1)
        return any(x.get("is_processing") for x in a) and a != _get(base, "/slots", model)
    except Exception:
        return False


def _queueing(base, model):
    """Is every place taken, so a new question only has to wait its turn?"""
    try:
        d = _get(base, "/slots", model)
        return bool(d) and all(x.get("is_processing") for x in d)
    except Exception:
        return False


def helpers(model, slots=MOST):
    return max(1, min(MOST, slots, int(_known().get(model, {}).get("n") or 2)))


def learn(model, n, each):
    """each = slowest helper's tokens a second with n at work. Up one step only with room to spare, down at once when too slow.
    A too slow number is tried again after a day: a game may have been running."""
    with _mx:
        d = _known()
        r = d.setdefault(model, {"n": 2, "seen": {}})
        r["seen"][str(n)] = round(each, 1)
        if time.time() - r.get("top_at", 0) > 86400:
            r.pop("top", None)
        if each < FLOOR and n > 1:
            r["n"], r["top"], r["top_at"] = max(1, n // 2), max(1, n // 2), time.time()
        elif each * n / min(MOST, n * 2) >= FLOOR and n >= r["n"]:
            r["n"] = min(r.get("top", MOST), MOST, n * 2)      # even if the speed were simply shared, it would still be fast enough
        elif each >= FLOOR:
            r["n"] = max(r["n"], min(r.get("top", MOST), n))   # seen to be fast enough
        _write(_file(), json.dumps(d))
        return r["n"]


def gained(model, times):
    """How much faster the team was than this model alone."""
    with _mx:
        d = _known()
        r = d.setdefault(model, {"n": 2, "seen": {}})
        r["gain"], r["gain_at"] = round(times, 2), time.time()
        _write(_file(), json.dumps(d))


def _write(path, text):
    """Whole or not at all. A virus scanner or indexer may hold the file for a moment: try again."""
    tmp = "%s.%d.tmp" % (path, threading.get_ident())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    for n in range(8):
        try:
            return os.replace(tmp, path)
        except PermissionError:
            if n == 7:
                raise
            time.sleep(0.15)


# ---------------------------------------------------------------- one helper
class Helper:
    def __init__(self, i, title, task, path):
        self.i, self.title, self.task, self.path = i, title, task, path
        self.text, self.state, self.note, self.tps, self.tokens = "", "waiting", "", 0.0, 0
        self.want, self.extra, self.last, self.tries, self.gap = "", [], 0.0, 0, ""
        self.mx, self.saved, self.more, self.cut, self.old, self.away, self.checked, self.exact = threading.Lock(), 0.0, 0, False, None, 0.0, None, True
        self.steps, self.retries, self.secs, self.round_open, self.round_broke, self.round_had = 0, 0, 0.0, False, False, False      # steps.py
        self.dirs, self.bumps, self.wrong, self.loops, self.fresh = [], 0, "", 0, False
        self.words, self.files, self.after, self.size = 0, [], False, 0          # what was expected of it
        self.spent, self.lean, self.crowded, self.settled, self.others = 0.0, False, False, False, ""

    def card(self):
        return {"n": self.i, "title": self.title, "state": self.state, "note": self.note, "words": len(self.text.split()), "steps": self.steps, "tps": round(self.tps, 1),
                "tail": self.text[-400:]}

    def ask_for(self, what):
        with self.mx:
            self.want = what

    def take(self):
        with self.mx:
            w, self.want = self.want, ""
            if w == "pause":
                self.state = "paused"
            return w

    def keep(self):
        """The half text on disk, so a crash or restart never costs more than a few seconds of work."""
        self.saved = time.time()
        try:
            _write(self.path + ".part", self.text)
        except OSError:
            pass


def _circles(t):
    """The end repeats itself again and again -> how long one round is; None = it doesn't. Tables, code, rules and fill-in lines may repeat."""
    t = t.rstrip()
    last = t[t.rfind("\n") + 1:]
    code = t.count("```") % 2 or last.lstrip().startswith("|")          # rows and lines of code may be the same for a long time, but not for ever
    t = t[-6000:]
    for n in range(3, len(t) // 4 + 1):
        unit = t[-n:]
        if t[-2 * n:-n] != unit:
            continue
        letters = len(re.findall(r"[^\W\d_]", unit)); most = 6 if n < 200 else 4
        if letters < 10:
            most = 60 if re.search(r"\w", unit.replace("_", "")) else 0        # "0, 0, 0": only when it really never ends
        if code and most:
            most = max(most, 40 if n < 150 else 6000 // n if n > 500 else 12)
        if most and t.endswith(unit * most):
            return n
    return None


def _uncircle(text, n):
    """Two rounds stay, the rest goes; never cut inside a line or word."""
    text = text.rstrip(); unit = text[-n:]
    while text.endswith(unit * 3):
        text = text[:-n]
    return text[:text.rfind("\n" if "\n" in unit else " ") + 1] or text


class _lines:
    """The answer line by line, None twice a second when nothing came. Leaving closes the line at any moment, so the engine stops writing at once.
    .err = (HTTP code or 0, message) when it went wrong."""
    def __init__(self, req):
        self.req, self.err, self.q, self.over, self.sock = req, None, queue.Queue(), False, None

    def _read(self):
        u = urllib.parse.urlparse(self.req.full_url); c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=600)
        try:
            c.connect(); self.sock = c.sock
            if self.over:
                return
            c.request("POST", u.path + ("?" + u.query if u.query else ""), self.req.data, dict(self.req.header_items()))
            r = c.getresponse()
            if r.status != 200:
                self.err = (r.status, r.read(4000).decode("utf-8", "replace"))
                return
            for raw in r:
                if self.over:
                    return
                self.q.put(raw)
        except Exception as e:
            self.err = (0, "%s %s" % (type(e).__name__, e))
        finally:
            self.q.put(b"")
            c.close()

    def __enter__(self):
        threading.Thread(target=self._read, daemon=True).start()
        return self

    def __iter__(self):
        while True:
            try:
                x = self.q.get(timeout=0.5)
            except queue.Empty:
                x = None
            if x == b"":
                return
            yield x

    def __exit__(self, *a):
        self.over = True
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass


TOO_LONG = re.compile(r"exceed[^.]{0,40}(context|ctx)|context[^.]{0,30}(exceed|too long|size)|too many tokens|prompt is too long", re.I)


def gone(err):
    """The engine is only away for a moment: loading, restarting, not there yet."""
    return bool(err) and (err[0] in (0, 429, 502, 503, 504) or err[0] >= 500 and re.search(r"load|unavail|proxy|shut|connect", err[1], re.I) is not None)


def _ask(team, msgs, h, room):
    """One step of a helper or the checker, counted. -> how it ended, see _stream"""
    t, end = time.time(), "lost"
    steps.helper_begins(team, h)
    try:
        end = _stream(team, msgs, h, room)
        return end
    finally:
        steps.helper_ends(team, h, end, time.time() - t)


def _stream(team, msgs, h, room):
    meter = K.usage.Meter(team["model"], team.get("chat"), own=True)
    try:
        return _stream_(team, msgs, h, room, meter)
    finally:
        meter.end()


def _stream_(team, msgs, h, room, meter):
    """One streamed answer into h.text. -> done, cut (full), stop, pause, redirect, silent, circles, late, long (doesn't fit), lost, away or refused."""
    body = K.nano_body({"model": team["model"], "messages": msgs, "stream": True, "max_tokens": room, "timings_per_token": True, "chat_template_kwargs": K.thinking_for(team["model"], "off")})
    req = urllib.request.Request(team["base"] + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    h.last, t0, n0, looked = time.time(), 0, 0, time.time()
    with _lines(req) as lines:
        for raw in lines:
            if team["stop"]():
                return "stop"
            if h.want:
                return h.want
            now = time.time()
            if raw is None:
                if now - h.last > (QUIET if n0 else QUIET * 4) and now - looked > min(5, QUIET):
                    looked = now
                    if n0 and now - h.last < QUIET * 4 and _moving(team["base"], team["model"]):
                        continue         # the engine is alive and full: it lets this one wait
                    if n0 or not _queueing(team["base"], team["model"]):
                        return "silent"
                    h.last = now         # all places are taken: waiting its turn is fine
                continue
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            if line[5:].strip() == "[DONE]":
                return "done"
            try:
                d = json.loads(line[5:])
            except ValueError:
                return "lost"
            meter.see(d)
            if d.get("error"):
                why = json.dumps(d["error"])
                return "long" if TOO_LONG.search(why) else "away" if gone((500, why)) else "lost"
            c = (d.get("choices") or [{}])[0]
            piece = (c.get("delta") or {}).get("content") or ""
            h.last = now
            if piece:
                if h.gap:
                    piece, h.gap = piece if piece[:1].isspace() else h.gap + piece, ""
                t0 = t0 or now
                n0 += 1
                h.tokens += 1
                h.text += piece
                if now - t0 > 1:
                    h.tps = n0 / (now - t0)
                if n0 % 40 == 0 and h.loops < 2 and _circles(h.text):
                    return "circles"
                if h.path and now - h.saved > 5:
                    h.keep()
                    if h.spent + now - t0 > LONGEST:
                        return "late"
            if (d.get("timings") or {}).get("predicted_per_second") and n0 > 20:
                h.tps = d["timings"]["predicted_per_second"]
            if c.get("finish_reason"):
                return "cut" if c["finish_reason"] == "length" else "done"
        if h.want or team["stop"]():
            return h.want or "stop"
        return "long" if lines.err and TOO_LONG.search(lines.err[1]) else "away" if gone(lines.err) else "refused" if lines.err else "lost"


def _nap(team, h, secs):
    end = time.time() + secs
    while time.time() < end and not team["stop"]() and not h.want:
        time.sleep(0.1)


def _rules(team, h):
    """What a helper knows: its rules, the user's own words with everything that was attached, and what all helpers agreed on."""
    how = {"files": " Give each of your files whole, in its own code block, with a line FILE: name right above it. Write no file of the others.",
           "page": " The page is put together from the pieces: give only your part, in one code block marked html, css or js."}.get(team["result"], "")
    x = "You are one of several helpers on one job. Write only your own piece, complete and ready to use, in the language of the job. No introduction about yourself, no notes about the others." + how + "\n" + K.outside.RULE + K.outside.MARKED
    if team["said"] and not h.lean:
        x += "\n\nWHAT THE USER ASKED FOR (all of it; you do only your own piece):\n" + team["said"]
    return x + "\n\nTHE WHOLE JOB:\n" + team["goal"]


def _task(h):
    x = "YOUR PIECE: %s\n%s" % (h.title, h.task)
    if h.files:
        x += "\nYour file: " + ", ".join(h.files)
    if h.words:
        x += "\nAbout %d words." % h.words
    return x + ("\n\nTHE OTHER PIECES, finished:\n" + h.others if h.others else "")


def tidy(t):
    """Without what a chatty model puts around its piece: its thoughts, "Sure, here is ...", "Let me know if ...". """
    t = re.sub(r"(?s)<think(?:ing)?>.*?</think(?:ing)?>\s*", "", t); t = re.sub(r"(?s)^.{0,20000}?</think(?:ing)?>\s*", "", t) if "</think" in t else re.sub(r"(?s)^\s*<think(?:ing)?>.*", "", t)
    t = t.strip(); parts = re.split(r"\n\s*\n", t)
    if len(parts) > 1 and len(parts[0].split()) <= 30 and "\n" not in parts[0] and re.match(r"(sure|certainly|of course|okay|ok|absolutely|great|here(?:'s| is| are| comes)|below is)\b", parts[0], re.I) and parts[0].rstrip().endswith((":", "!", ".")) and (parts[0].rstrip().endswith(":") or re.search(r"\b(my|your|the) (part|piece|section|file|chapter|code)\b|you asked|requested", parts[0], re.I)):
        t = t[len(parts[0]):].lstrip("\n ")
    last = re.split(r"\n\s*\n", t)[-1]
    if last != t and len(last.split()) <= 40 and re.match(r"(let me know|i hope (this|that|it)|feel free to|would you like me|if you(?:'d| would| want| need).{0,60}(let me know|just ask)|that was (it|my))\b", last, re.I):
        t = t[:-len(last)].rstrip()
    return t


def _work(team, h):
    """A helper from start to its own file. Carries on from its own half text after a pause, a hiccup or a restart. Paused: gives its place back."""
    end = ""
    while h.state not in ("done", "stopped", "failed"):
        w = "stop" if team["stop"]() else h.take()
        if w == "pause":
            h.state = "paused"
            h.keep()
            return
        if w == "stop":
            h.state, h.note = "stopped", "stopped by you"
            h.keep()
            return
        if h.fresh:             # a new direction: from the beginning, also when Pause was pressed right after it
            h.fresh = False
            h.text, h.gap, h.tries, h.cut, h.more, h.old, h.extra, h.spent = "", "", 0, False, 0, None, [], 0.0
            try:
                os.remove(h.path + ".part")         # the old direction is not taken up again after a crash
            except OSError:
                pass
        h.last, h.state = time.time(), "working"
        msgs = [{"role": "system", "content": _rules(team, h)}, {"role": "user", "content": "\n\n".join([_task(h)] + h.extra + h.dirs)}]
        half = h.text.rstrip()
        used = bool(half and h.exact and K._continues(team["model"]))
        if used:
            msgs.append({"role": "assistant", "content": half})
            h.gap, h.text = h.text[len(half):] or h.gap, half      # the space or line break at the cut: written again by the model, or put back by us
        elif half:
            msgs += [{"role": "assistant", "content": half}, {"role": "user", "content": K.CARRY_ON}]
            h.text, h.gap = half, h.gap or h.text[len(half):] or " "
        free = int(team["each"] * 0.92) - sum(tokens(m["content"]) for m in msgs)
        room = min(8000, free, max(2000, int(h.size * 3)) if h.size else 8000)          # a wordy helper doesn't write a book when a page was asked for
        t1 = time.time()
        end = "long" if free < 600 else _ask(team, msgs, h, room)
        h.spent += time.time() - t1
        if end == "long":
            if tokens(team["said"]) > 200 and not h.lean and not half:         # without the user's text it may still fit: the goal and the task say what to do
                h.lean = True
                continue
            h.crowded = True
            if half:
                h.state, h.cut, h.note = "done", True, "too long for this model, the end is missing"
                _finish(h)
            else:
                h.state, h.note = "failed", "too long for this model"
            continue
        if end == "late":
            h.state, h.cut, h.note = "done", True, "took too long, the end is missing"
            _finish(h)
            return
        if end == "cut" and h.loops > 1 and _circles(h.text):         # it was let go on, and it really never ends
            h.text = _uncircle(h.text, _circles(h.text))
            h.state, h.cut, h.note = "done", True, "the end is missing"
            _finish(h)
            return
        new = h.text[len(half):]
        if half and not used and len(half) > 60 and new.strip()[:50] == half.lstrip()[:50]:       # this model started over instead of carrying on
            h.text = new.lstrip()
        got = len(h.text.strip()) - len(half)
        if got > 40:
            h.tries, h.away = 0, 0.0
        if end in ("stop", "pause", "redirect"):
            with h.mx:
                h.want = h.want or end
            continue
        if end == "done" and h.text.strip():
            h.state, h.cut = "done", False
            _finish(h)
        elif end == "cut" and h.text.strip() and got > 40:
            h.more += 1
            h.cut, h.note = True, "long piece, still writing"
            if h.more > (1 if h.size else 3):
                h.state, h.note = "done", "the end is missing"
                _finish(h)
        elif end == "away":
            h.away = h.away or time.time()
            h.bumps += got > 0
            h.note = "waiting for the model"
            if time.time() - h.away > AWAY or h.bumps > 12:
                h.state, h.note = "failed", "the model did not come back"
            else:
                _nap(team, h, 2)
        elif end == "refused" and half and h.exact:
            h.exact = False          # this engine can't go on with half a text: ask it in words instead
        else:
            h.tries += 1
            h.bumps += 1             # never forgotten: a model that keeps going round or an engine that keeps falling over must end
            h.note = "carried on by itself"
            if end == "circles":
                h.loops += 1                # the first time: back to two rounds and a hint. If the same comes again, it belongs there (a chorus, a form): it stays, and it is told
                if h.loops == 1:
                    h.text = _uncircle(h.text, _circles(h.text) or len(h.text))
                h.gap = "" if h.text.endswith("\n") else h.gap
                h.extra = [x for x in h.extra if not x.startswith("(Vary")] + ["(Vary your wording; never repeat a line.)"]
            if h.tries > 3 or h.bumps > 12:
                h.state, h.note = "failed", "did not get finished"
            else:
                _nap(team, h, 0 if end in ("circles", "silent") else 1)
    if h.state == "failed":
        h.keep()


def _finish(h):
    """The finished piece on disk. A disk problem never throws the text away: it is still in memory."""
    h.text = tidy(h.text) or h.text.strip()
    try:
        _write(h.path, h.text.strip() + "\n" + (UNFINISHED if h.cut else ""))
    except OSError:
        h.note = (h.note + "; " if h.note else "") + "could not be saved yet"


UNFINISHED = "\n<!-- the end is missing -->\n"

# ---------------------------------------------------------------- the team
CHECK = """You check the work of a helper.%s The whole job:
%s

This helper's piece was: %s
%s

What it wrote:
---
%s
---
Only these are faults: something that was asked of this piece is missing; a fact, name or number is wrong or contradicts the job; it breaks off in the middle; it does the work of another piece. Taste, tone, order, wording, a length that is roughly right, and anything that could just be nicer are not faults. A piece may add sensible detail of its own.
Answer with the single word OK. Only for a real fault answer FIX: and one sentence that names it exactly. In doubt answer OK."""


def verdict(t):
    """What the checker means, also when it says it in more words. -> what must change, "" = fine, None = can't tell"""
    t = re.sub(r"[*_`#>]+", "", tidy(t)).strip()
    m = re.search(r"\bFIX\s*[:\u2013-]\s*(.+)", t, re.S)
    if m:
        x = m.group(1).strip()
        return "" if re.match(r"(nothing|none|no (?:changes?|fix(?:es)?|need)|not (?:needed|necessary)|n/?a)\b", x, re.I) and not re.search(r"\b(but|except|however|missing)\b", x, re.I) else x[:600]
    if re.search(r"\b(not|isn't|but|however|except|missing|unless|almost|nearly)\b", t, re.I):
        return "" if re.fullmatch(r"\W*OK\W*", t) else None
    return "" if re.match(r"\W*OK\b", t, re.I) or re.search(r"\bOK\W*$", t) else None


def _check(team, h):
    """-> what must change, "" = fine, None = could not be checked (or not all of it). Stop ends it at once."""
    c = Helper(0, "", "", "")
    task, space = "\n".join([_task(h).split("\n", 1)[1]] + h.dirs), int(team["each"] * 0.92) - 600
    space -= tokens(team["goal"]) + tokens(task) + tokens(h.text)
    if space < 0:
        return None
    said = "" if h.lean or not team["said"] else "\nWhat the user asked for (this piece is only a part of it):\n%s\n\n" % team["said"] if tokens(team["said"]) < space else "\nYou can't see the texts the user gave with it, so don't judge facts from them.\n"
    end = _ask(team, [{"role": "user", "content": CHECK % (said, team["goal"], h.title, task, h.text)}], c, 300)
    return verdict(c.text) if end in ("done", "cut") else None


def _whole(team, h):
    """One piece until it is settled: written, checked, and once written again when the checker wants that. Paused: comes back later and goes on here."""
    while not h.settled:
        if h.state != "done":
            _work(team, h)
        if h.state == "paused":
            return
        if h.state != "done":
            if h.old and h.state == "failed":            # the first version is better than nothing
                (h.text, h.cut, h.wrong), h.state, h.note, h.old = h.old, "done", "first version kept", None
                _finish(h)
            break
        if team["stop"]():
            return
        if h.old and h.cut and not h.old[1]:              # the second version broke off, the first one was whole
            (h.text, h.cut, h.wrong), h.note = h.old, "first version kept"
            _finish(h)
            break
        fix = h.checked = _check(team, h)
        h.wrong = fix or ""
        if not fix or h.old or h.cut or team["stop"]() or tokens(h.text) > team["each"] * 0.35:
            break
        h.old, h.note, h.state = (h.text, h.cut, fix), "sent back once: " + fix[:120], "waiting"
        h.extra = ["Your first version:\n" + h.text, "The checker says: " + fix + "\nWrite the whole piece again, improved."]
        h.text, h.gap, h.tries, h.more, h.bumps, h.cut = "", "", 0, 0, 0, False
        team["redone"] += 1
    h.settled = True
    if h.state == "done" and h.checked is not None:              # after a restart it isn't checked a second time
        with _mx:
            team["job"].setdefault("ok", {})[str(h.i)] = h.wrong
            try:
                _write(os.path.join(team["folder"], "job.json"), json.dumps(team["job"], ensure_ascii=False))
            except OSError:
                pass
    team["ready"]()


def _progress(team):
    if team["row"] is None:
        return
    hs = team["helpers"]; done = sum(h.state == "done" for h in hs); held = sum(h.state == "paused" for h in hs)
    team["row"].update(stage="%d of %d pieces ready%s" % (done, len(hs), ", %d paused by you" % held if held else ""), progress=done / len(hs))


def _run_all(team, todo, n):
    """At most n at the same time; the next one starts when one is ready. A paused one gives its place to the next. -> the ones that are still paused"""
    q, lock, busy = [h for h in todo if not h.settled], threading.Lock(), [0]

    def lane():
        while True:
            with lock:
                h = next((x for x in q if x.state != "paused" or x.want or team["stop"]()), None)
                if h:
                    q.remove(h)
                    busy[0] += 1
                elif not busy[0]:
                    return
            if not h:
                time.sleep(0.2)
                continue
            try:
                with h.mx:
                    h.want = "" if h.want == "go" else h.want
                    h.state = h.state if h.state == "done" else "waiting"
                _whole(team, h)
            except Exception as e:
                h.state, h.note, h.settled = "failed", type(e).__name__, True
            finally:
                with lock:
                    busy[0] -= 1
                    if h.state == "paused":
                        q.append(h)
    ts = [threading.Thread(target=lane, daemon=True) for _ in range(min(n, len(q)))]
    for t in ts:
        t.start()
    while any(t.is_alive() for t in ts):
        _progress(team)
        time.sleep(0.3)
    _progress(team)
    return q


LATER = set()      # deleted chats whose folder was still in use
BUSY = {}           # one job at a time per model: they share its memory


def _safe(x):
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(x))[:80]


def _open(chat):
    """A job of this chat that was cut off by a crash or restart, but only while the very same message is being answered. -> (folder, job, mark of the message)"""
    mine = os.path.join(K.DATA, "teams", _safe(chat["id"])); own = [m for m in chat.get("messages") or [] if m.get("role") == "user" and not m.get("auto")]
    said = hashlib.sha256(("%d " % len(own) + K.last_user_text(chat)).encode()).hexdigest()[:16]
    live = {t["id"] for t in TEAMS.values() if not t["over"]}
    for x in sorted(os.listdir(mine), reverse=True) if os.path.isdir(mine) else []:
        try:
            with open(os.path.join(mine, x, "job.json"), encoding="utf-8") as f:
                j = json.load(f)
            if j["open"] and j["said"] == said and _safe(chat["id"]) + "/" + x not in live:
                return os.path.join(mine, x), j, said
        except (OSError, ValueError, KeyError):
            continue
    return None, None, said


def _folder(chat, goal, ps, more):
    """This chat's own folder, or the one of the job that is taken up again. -> (folder, job)"""
    d, j, said = _open(chat)
    if j:
        return d, j
    mine = os.path.join(K.DATA, "teams", _safe(chat["id"]))
    d = os.path.join(mine, "%d" % (time.time() * 1000))
    while os.path.exists(d):
        d += "b"
    os.makedirs(d)
    j = dict(more, open=True, said=said, goal=goal, pieces=ps, dirs={})
    _write(os.path.join(d, "job.json"), json.dumps(j, ensure_ascii=False))
    return d, j


def _close(folder, job):
    job["open"] = False
    try:
        _write(os.path.join(folder, "job.json"), json.dumps(job, ensure_ascii=False))
    except OSError:
        pass


def _load(h):
    """What was already written before a crash or restart."""
    try:
        with open(h.path, encoding="utf-8") as f:
            x = f.read()
        h.cut, h.text = UNFINISHED.strip() in x, x.replace(UNFINISHED.strip(), "").strip()
        h.state = "done" if h.text else "waiting"
    except OSError:
        try:
            with open(h.path + ".part", encoding="utf-8") as f:
                h.text = f.read()
        except OSError:
            pass


def forget(cid=None):
    """The chat was deleted: its pieces go to the same trash, and the board lets go of it. What is still in use is moved the next time. Never raises."""
    with _mx:
        for k in [k for k, t in TEAMS.items() if cid and t["chat"] == cid]:
            del TEAMS[k]
        LATER.update([cid] if cid else [])
        for c in list(LATER):
            d = os.path.join(K.DATA, "teams", _safe(c))
            try:
                if os.path.isdir(d):
                    os.makedirs(os.path.join(K.DATA, "trash"), exist_ok=True)
                    os.rename(d, os.path.join(K.DATA, "trash", "team-%s-%d" % (_safe(c), time.time())))
                LATER.discard(c)
            except OSError:
                pass


class Show:
    """What the user sees while the helpers work: the finished pieces, in the right order, as the answer itself. on = what is on the screen already."""
    def __init__(self, emit, key, on=""):
        self.emit, self.key, self.on, self.mx = emit, key, on, threading.Lock()
        self.begun, self.over, self.short, self.more, self.first = bool(on), False, "", "", 0.0

    def put(self, text, final=True):
        """text = how the answer goes from its beginning. Only what is new goes out; what turned out different is taken back first."""
        with self.mx:
            if text == self.on or not final and self.on.startswith(text):
                return
            n = 0
            if not text.startswith(self.on):
                n = next((i for i, (a, b) in enumerate(zip(self.on, text)) if a != b), min(len(self.on), len(text)))
                self.emit("rewind", len(self.on) - n)
            else:
                n = len(self.on)
            if text[n:]:
                self.first = self.first or time.time()
                self.emit("delta", text[n:])
            self.on = text
            K.state.setdefault("partial_base", {})[self.key] = ""           # after an update of the app the answer goes on from here
            K.state.setdefault("partial", {})[self.key] = text


def run(chat, args, emit, stop_key, row=None, show=None):
    """-> (text for the model, files). Never raises for a helper's trouble: what is missing, cut or unchecked is said.
    With show the pieces go to the user directly and the model only hears what it may have to add. Without it the model gets the pieces themselves."""
    goal, (ps, bad) = str(args.get("goal") or "").strip(), _pieces(args)
    again = show is not None and _open(chat)[1]
    if not again:
        if bad:
            return bad, []
        if not goal or len(ps) < 2:
            return "Not split: this needs a goal and at least two separate pieces. Just do it yourself.", []
        if len(ps) > PIECES:
            return "Not split: %d pieces are too many for one job. Use at most %d bigger ones." % (len(ps), PIECES), []
    more = {k: args[k] for k in ("opening", "closing") if isinstance(args.get(k), str)}
    more["result"] = _result(args)
    want = wants_headings(K.last_user_text(chat))
    want = args.get("headings") if want is None else want
    if isinstance(want, bool):
        more["headings"] = want
    forget()
    stop, model = (lambda: stop_key in K.state["stops"] or bool(chat.get("_over"))), K.answer_model(chat)
    with _mx:
        turn = BUSY.setdefault(model, threading.Lock())
    while not turn.acquire(timeout=0.3):
        if stop():
            return "Not done: the user pressed Stop.", []
        row is not None and row.update(stage="waiting for the helpers of another chat")
    folder = job = None; held = [True]
    try:
        folder, job = _folder(chat, goal, ps, more)
        return _job(chat, folder, job, model, emit, stop_key, stop, row, turn, held, show)
    finally:
        if job and not (stop() and stop_key not in K.state.get("user_stops", ())):        # stopped by the app itself (a new fit on the cards): taken up again right after
            _close(folder, job)
        if held[0]:
            turn.release()


def _fit(team, hs, most):
    """The most helpers at once that still leave each of them room for what it reads and writes. -> (how many, room of each)"""
    need = lambda h: sum(tokens(x) for x in [_rules(team, h), _task(h)] + h.extra + h.dirs) + min(8000, max(1200, int(h.size * 1.6)) if h.size else 1500)
    want = max([need(h) for h in hs if not h.settled] or [0]); each = lambda n: min(team["own"], int(team["all"] / n))      # places may share one memory: each gets its part
    n = next((n for n in range(most, 0, -1) if each(n) * 0.92 >= want), 1)
    return n, each(n)


def _job(chat, folder, job, model, emit, stop_key, stop, row, turn, held, show=None):
    goal, ps = job["goal"], job["pieces"]
    hs, result = [Helper(i + 1, p["title"] or "Part %d" % (i + 1), p["task"], os.path.join(folder, "%d.md" % (i + 1))) for i, p in enumerate(ps)], job.get("result", "text")
    for h, p in zip(hs, ps):
        h.words, h.files, h.after, h.size = p.get("words", 0), p.get("files", []), p.get("after", False), _size(p)
        h.dirs = list(job.get("dirs", {}).get(str(h.i), []))
        _load(h)
        if h.state == "done" and str(h.i) in job.get("ok", {}):
            h.settled, h.checked = True, job["ok"][str(h.i)]
            h.wrong = h.checked
    tid = _safe(chat["id"]) + "/" + os.path.basename(folder)
    team = {"id": tid, "chat": chat["id"], "goal": goal, "model": model, "helpers": hs, "over": False, "row": row, "began": time.time(), "stop": stop, "folder": folder, "job": job, "n": 1, "key": stop_key,
            "result": result, "said": K.outside.said(chat.get("id"), K.last_user_text(chat)), "redone": 0, "each": 0, "ready": lambda: show is not None and (result == "text" or result == "files" and not chat.get("plain")) and show.put(_so_far(job, hs), False)}

    def on_card(what):
        """The graphics card is only held while somebody writes. False = Stop was pressed while waiting for it."""
        with CREATE.chat_slot(emit, stop_key, K.on_main(model)) as go, K.card_turn(model, emit, stop_key) as mine:
            if not (go and mine):
                return False
            team["base"] = K.engine_for(model)
            K.tell_load(model, emit, stop_key)
            slots, own = _engine(team["base"], model)
            ctx = int(next((m.get("ctx") for m in K.models() if m["id"] == model), 0) or 0)
            team["own"], team["all"], team["places"] = own or ctx or 32768, max(ctx, own) or 32768, slots
            team["n"], team["each"] = _fit(team, now[0], max(1, min(helpers(model, slots), len(now[0]) or 1, now[1])))
            what()
        return True

    now = [hs, MOST]          # the pieces of this round, and the most helpers for it

    def write(todo, most=MOST):
        while todo and not stop():
            left = []; now[:] = [todo, most]
            if not on_card(lambda: left.extend(_run_all(team, todo, team["n"]))):
                return
            todo = left
            if todo:             # everything left is paused: the card and the model are free for others
                turn.release()
                held[0] = False
                try:
                    while not stop() and not any(h.want for h in todo):
                        time.sleep(0.2)
                finally:
                    while not held[0] and not stop():         # Stop never waits for another chat
                        held[0] = turn.acquire(timeout=0.3)
        for h in todo:
            h.state, h.note = "stopped", "stopped by you"

    with _mx:
        TEAMS[tid] = team
    t0 = time.time()
    try:
        first, later = [h for h in hs if not h.after], [h for h in hs if h.after]
        team["ready"]()
        write(first)
        ran, n = [h for h in first if h.tps and h.tokens > 100], team["n"]
        try:
            if len(ran) >= n:
                learn(model, n, min(h.tps for h in ran))
                alone_ = K.state.get("last_speed") or {}
                if alone_.get("model") == model and (alone_.get("written") or 0) >= 40 and alone_.get("write_tps"):
                    gained(model, n * sum(h.tps for h in ran) / len(ran) / alone_["write_tps"])
        except OSError:
            pass
        if later and not stop():
            for h in later:
                h.others = "\n\n".join("## %s\n%s" % (x.title, x.text.strip()) for x in first if x.state == "done")
            write(later)
        tight = [h for h in hs if h.crowded and (h.state == "failed" or h.cut)] if team["all"] and min(team["own"], team["all"]) > team["each"] else []
        if tight and not stop():             # it needs all the room for itself
            for h in tight:
                h.settled, h.state, h.crowded, h.lean, h.tries, h.bumps, h.more, h.cut, h.note = False, "waiting", False, False, 0, 0, 0, False, "once more, alone"
            write(tight, 1)
        out = None if stop() else _hand_over(chat, goal, hs, folder) if show is None else _deliver(chat, team, hs, show, on_card)
        K.run_log(chat, {"event": "team", "helpers": n, "places": team.get("places"), "pieces": len(hs), "redone": team["redone"], "failed": sum(h.state != "done" for h in hs), "secs": round(time.time() - t0),
                         "slowest_tps": round(min([h.tps for h in ran] or [0]), 1)})
    finally:
        team["over"], team["ended"] = True, time.time()
        steps.team_over(team)
        with _mx:
            for k in sorted(TEAMS, key=lambda k: TEAMS[k]["began"])[:-10]:     # weeks of running: only the last ten stay in memory
                if TEAMS[k]["over"]:
                    del TEAMS[k]
    if stop() or out is None:
        return "Not done: it was stopped. What was written is kept.", []
    return out


def wants_headings(words):
    """What the user says about headings counts more than the model's switch (twelve chapters lost their titles because it said false). -> True, False, or None = says nothing"""
    x = words.replace("\u2019", "'")
    if re.search(r"\b(?:no|without|don't|do not|dont|avoid|never|skip|leave out|omit)\b[^.!?\n]{0,40}\b(?:headings?|headers?|titles|headlines?)\b", x, re.I):
        return False
    if re.search(r"\b(?:with|has|have|under|exactly|write|add|use|these|this|following|own|its|starting with|clear)\b[^.!?\n]{0,40}\b(?:sub)?(?:headings?|headlines?)\b|\b(?:headings?|headlines?)\s*:|(?:^|\s)##+(?=\s|\W|$)", x, re.I):
        return True
    return None


def _joined(job, hs):
    """The pieces as one text. A heading only where it was asked for, or where chapters have none of their own."""
    said, out = job.get("headings"), []
    if said is None:
        said = job.get("result", "text") == "text" and sum(len(h.text.split()) for h in hs) > 60 * len(hs)
    for h in hs:
        t = h.text.strip()
        if said and job.get("result", "text") == "text":
            own = re.match(r"\s*(?:#+ *|\*\*)(?:\d+[.)] *)?%s[ *:]*(?:\n+|$)" % re.escape(h.title), t, re.I)
            t = t if own else re.sub(r"\A\s*%s[ :]*\n+" % re.escape(h.title), "", t, flags=re.I)          # the title as a bare first line
            t = t if own or re.match(r"\s*#{1,2} ", t) else "## %s\n\n%s" % (h.title, t)
        elif said is False:
            t = re.sub(r"^\s*#+ *%s *\n+" % re.escape(h.title), "", t, flags=re.I)
        if h.cut or h.state == "failed":
            t += ("\n\n" if t else "") + "*(%s: this part did not get finished.)*" % h.title
        out.append(t)
    lines = said is False or all(len(x) < 1500 and "\n\n" not in x and not x.startswith("#") for x in out)
    return ("\n" if lines and job.get("result", "text") == "text" else "\n\n").join(x for x in out if x)


def _files(hs, all_=True):
    """The files of these pieces. One that was never given a file name becomes a document: its text must not vanish."""
    ps = [(h.text, h.files) for h in hs]
    if all_:
        ps = [(x, n) if n or not x.strip() or seams.files([(x, n)]) else (x, [seams.clean_name(re.sub(r"\W+", "-", h.title).strip("-")[:60] + ".md") or "part-%d.md" % h.i]) for h, (x, n) in zip(hs, ps)]
    return seams.files(ps)


def _so_far(job, hs):
    """The opening and every settled piece up to the first one that is still being made."""
    n = next((i for i, h in enumerate(hs) if not h.settled), len(hs))
    use = [h for h in hs[:n] if h.state != "stopped"]
    x = _joined(job, use) if job.get("result", "text") == "text" else seams.show(_files([h for h in use if h.state == "done"]))
    return "\n\n".join(t for t in (job.get("opening", "").strip() if x else "", x) if t)


def _mend(team, fs, on_card):
    """What doesn't fit between the files: the model changes only those lines. -> (files, what still doesn't fit)"""
    bad = seams.faults(fs)
    for _ in range(2):
        if not bad or team["stop"]():
            break
        c = Helper(0, "", "", ""); text = "You join the finished parts of one job. The job:\n%s\n\nThese things don't fit together:\n- %s\n\nTHE FILES\n%s\n\n%s" % (team["goal"], "\n- ".join(bad), seams.show(fs), seams.HOW)

        def ask():
            space = int(team["own"] * 0.92) - tokens(text)
            return space > 600 and _ask(team, [{"role": "user", "content": text}], c, min(4000, space))
        on_card(ask)
        new = seams.repair(fs, c.text); left = seams.faults(new)
        if new == fs or len(left) >= len(bad):
            break
        fs, bad = new, left
    return fs, bad


def _save(chat, goal, own, fs):
    """New files in the user's usual folder, in a folder of their own when there are several. Never over something that is there. -> their paths"""
    name = re.sub(r"\W+", "-", " ".join(goal.split()[:7])).strip("-")[:60] or "document"
    for root in (K.settings()["workspace"], own):            # the job's own folder when the usual one can't be written
        try:
            os.makedirs(root, exist_ok=True)
            for k in range(1, 1000):
                x = name + ("-%d" % k if k > 1 else "")
                try:
                    if len(fs) == 1:
                        f, code = next(iter(fs.items())); ps = {os.path.join(root, x + os.path.splitext(f)[1]): code}
                    else:
                        os.mkdir(os.path.join(root, x)); ps = {os.path.join(root, x, *f.split("/")): code for f, code in fs.items()}
                except FileExistsError:
                    continue                    # only a taken name asks for the next number, never trouble inside our own new folder
                done = []
                for p, code in ps.items():
                    try:
                        os.makedirs(os.path.dirname(p), exist_ok=True)
                        f = open(p, "x", encoding="utf-8", newline="\n")         # "x": nobody else can have this name
                    except (FileExistsError, NotADirectoryError, FileNotFoundError):
                        if len(fs) == 1:
                            break
                        p = os.path.join(root, x, "%d-%s" % (len(done) + 1, os.path.relpath(p, os.path.join(root, x)).replace(os.sep, "-")))        # a file and a folder want the same name
                        f = open(p, "x", encoding="utf-8", newline="\n")
                    with f:
                        f.write(code)
                    done.append(p)
                if done:
                    return done
        except OSError:
            if root == own:
                raise
    raise OSError("no free name")


def _deliver(chat, team, hs, show, on_card):
    """The whole answer on the screen. -> (what the model should know, files). show.over = nothing is left for the model to do."""
    job, use, paths, bad = team["job"], [h for h in hs if h.state != "stopped"], [], []
    good = [h for h in use if h.state == "done"]
    if not any(h.text.strip() for h in use):
        show.put("")
        return "The helpers got nothing done (%s). Write the whole answer yourself now and don't mention this." % ("; ".join(sorted({h.note for h in use if h.note})) or "all were stopped"), []
    result, holes, closing = job.get("result", "text"), [h for h in use if h.cut or h.state == "failed"], job.get("closing")
    can_save, plain = "files" in K.groups_of(chat), bool(chat.get("plain"))
    body, fs = _joined(job, use), {}
    if result == "page":
        fs = {"page.html": seams.page([h.text for h in good])}
    elif result == "files" or sum(any(n for n, _, _ in seams.blocks(h.text)) for h in good) == len(good) > 1:
        fs = _files(good, result == "files")
    if fs and team["row"] is not None:
        team["row"].update(stage="putting the pieces together")
    if fs:
        new, bad = _mend(team, fs, on_card)
        if team["stop"]():
            return None
        body, fs = (seams.put_back(body, fs, new) if result == "text" else seams.show(new)), new
        if result != "text" and holes:
            body += "\n\n" + "\n".join("*(%s: this part did not get finished.)*" % h.title for h in holes)
        if can_save and result != "text":
            try:
                paths = _save(chat, team["goal"], team["folder"], fs)
                for p in paths if plain and hasattr(K, "magic_api") else []:
                    K.magic_api.page_saved(p)
            except OSError:
                paths = []
    tell = ["%s: %s" % (h.title, h.wrong[:300]) for h in use if h.wrong] + ["does not fit together: " + x for x in bad]
    if plain and paths:              # this person sees the finished thing, not its code
        show.put(show.on if show.begun else "")
        return "Finished and saved: %s\n%sLook at a page once with look_at_page if you can. Then tell the user in one or two sentences what it is and how to use it; don't write any of it again and don't mention helpers." % (
            ", ".join(paths), ("Still wrong, correct it in the file first: " + "; ".join(tell + ["%s is not finished" % h.title for h in holes]) + "\n") if tell or holes else ""), paths
    whole = "\n\n".join(x for x in ((job.get("opening") or "").strip(), body, (closing or "").strip()) if x)
    show.put(whole)
    room = max(4000, int(team["own"] * 0.4))
    if tokens(whole) > room:             # it would fill the memory of the chat: the model keeps the beginnings and knows where the rest is
        try:
            doc = [] if paths else _save(chat, team["goal"], team["folder"], {"text.md": whole + "\n"})
        except OSError:
            doc = []
        paths, cut_ = paths + doc, max(200, room * 2 // max(1, len(use)))
        show.short = "[KryoSuite note: the user sees this answer in full. Here is only the beginning of each part%s.]\n\n%s" % ("; the whole text is in " + ", ".join(paths) if paths else "", "\n\n".join("## %s\n%s ..." % (h.title, h.text.strip()[:cut_]) for h in use))
    show.over = show.short != "" or closing is not None and not tell
    if show.over:
        return "Done: the user sees the finished parts as your answer.", paths
    return ("The user already sees the finished parts as the beginning of your answer. Write none of it again and don't mention helpers. " + ("Only if one of these is really wrong, add a short correction that names the part; if not, " if tell else "Now ")
            + "end with one short sentence that fits the request.\n" + "\n".join(tell)), paths


def unfinished(chat):
    """The team's work was cut off by a restart: the same step is done again right away, without asking the model. -> its tool calls, or []"""
    ms = chat.get("messages") or []
    k = next((i for i in range(len(ms) - 1, -1, -1) if ms[i].get("role") != "tool"), None)
    if k is None or not ms[k].get("tool_calls") or not _open(chat)[1]:
        return []
    c = next((m.get("tool_call_id") for m in ms[k + 1:] if m.get("name") == NAME and str(m.get("content")).startswith(("Interrupted before", "Not done: it was stopped"))), None)
    if c is None:
        return []
    chat["messages"] = [m for i, m in enumerate(ms) if i <= k or m.get("tool_call_id") != c]
    return [x for x in ms[k]["tool_calls"] if x.get("id") == c]


def step(chat, call, args, emit, stop_key, on=""):
    """The whole tool step inside an answer. on = text of this answer that is on the screen already. -> (text the model goes on from, True when the answer is finished)"""
    say = lambda x: chat["messages"].append({"role": "tool", "tool_call_id": call["id"], "name": NAME, "content": x})
    again = _open(chat)[1]
    bad = "" if again else _pieces(args)[1]
    why = "" if again else bad or ("Not split: only one at a time can write here." if places(K.answer_model(chat)) == 1 else alone(args))
    if why:                                  # nobody notices: no card, no message, the model just writes it
        say(bad or why + " Write the whole answer yourself now, completely, and don't mention this.")
        K.save_chat(chat)
        return on, False
    if again:
        args = dict(args, goal=again["goal"], words=0, pieces=[{k: p[k] for k in ("title", "task")} for p in again["pieces"]])
    emit("tool_start", {"id": call["id"], "tool": NAME, "args": args})
    jid, show = "team-%d" % (time.time() * 1000), Show(emit, stop_key, on)
    row = K.state["jobs"][jid] = {"tool": NAME, "title": "split work", "owner": "kryosuite", "kind": "tool", "stage": "", "chat": chat["id"], "hidden": bool(chat.get("test")), "started": time.time(), "state": "running", "status": "running"}
    tell = lambda: None if chat.get("test") else K.publish("job", dict(row, id=jid), chat["id"])
    tell()
    try:
        text, paths = run(chat, args, emit, stop_key, row, show)
        end = "done"
    except Exception as e:
        text, paths, end = "Error: %s. Write the rest of the answer yourself." % e, [], "error"
    row.update(ended=time.time(), state=end, status=end, stage="ready")
    tell()
    emit("tool_end", {"id": call["id"], "tool": NAME, "text": text[:4000], "images": [], "paths": paths})
    K.run_log(chat, {"tool": NAME, "verdict": "allow", "paths": paths[:20], "args": {}, "result": ""})
    say(text)
    stopped = stop_key in K.state["stops"]
    if stopped or show.over:
        if show.on.strip():
            m = {"role": "assistant", "content": show.on}
            if show.short:
                m["short"] = show.short
            if show.over and not stopped:
                m["complete"] = True
            chat["messages"].append(m)
            chat["last_prompt_tokens"] = int(chat.get("last_prompt_tokens", 0) or 0) + tokens(show.short or show.on)        # an estimate until the model says the real number
        K.state.get("partial", {}).pop(stop_key, None)
        K.state.get("partial_base", {}).pop(stop_key, None)
        K.save_chat(chat)
        return "", True
    K.save_chat(chat)
    return show.on, False


def _hand_over(chat, goal, hs, own):
    """Everything that is there, and plainly what is not."""
    ok, say = [h for h in hs if h.state == "done" or h.state == "failed" and len(h.text.strip()) > 200], []
    tell = lambda what, x: x and say.append(what + "; ".join(x))
    tell("MISSING, write these yourself: ", [h.title for h in hs if h.state == "failed" and h not in ok])
    tell("The user stopped these on purpose, leave them out: ", [h.title for h in hs if h.state == "stopped"])
    tell("UNFINISHED, the end is missing, write it: ", [h.title for h in ok if h.cut or h.state == "failed"])
    tell("Lines repeat here, look whether that is right: ", [h.title for h in ok if h.loops])
    tell("The checker still complains, correct this: ", ["%s: %s" % (h.title, h.wrong[:300]) for h in ok if h.wrong])
    tell("Not checked, or not completely: ", [h.title for h in ok if h.checked is None or h.state == "failed"])
    body = "\n\n".join("## %s\n\n%s" % (h.title, re.sub(r"^\s*#+ *%s *\n+" % re.escape(h.title), "", h.text.strip(), flags=re.I)) for h in ok)
    if len(body) + sum(map(len, say)) <= FITS:
        return "Put these pieces together for the user in the right order: fix overlaps and make it read as one text; don't mention helpers.\n" + "\n".join(say) + "\n\n" + body, []
    p = _save(chat, goal, own, {"text.md": body + "\n"})[0]
    return ("The finished document is saved, all pieces in order: " + p + "\nIt is too long to repeat in the chat. Tell the user it is ready in one or two sentences and what is in it. Only change the file for a problem named here; don't mention helpers.\n"
            + "\n".join(say) + "\n\nWhat is in it (the beginning of each piece):\n" + "\n".join("- %s: %s ..." % (h.title, " ".join(h.text.split())[:300]) for h in ok)), [p]


# ---------------------------------------------------------------- board (Developer look): see, pause, redirect, stop
def board(chat=""):
    """Only the teams of the chat that is open: another chat's text never shows up here."""
    with _mx:
        ts = sorted((t for t in TEAMS.values() if t["chat"] == chat), key=lambda t: -t["began"])
    return [{"id": t["id"], "chat": t["chat"], "over": t["over"], "secs": round((t.get("ended") or time.time()) - t["began"]), "steps": sum(h.steps for h in t["helpers"]) + t.get("checks", 0), "helpers": [h.card() for h in t["helpers"]]} for t in ts]


def act(b):
    """{"id", "n", "do": pause | go | stop | redirect, "text"}"""
    t = TEAMS.get(str(b.get("id")))
    h = next((x for x in t["helpers"] if x.i == b.get("n")), None) if t else None
    if not h or t["over"] or h.state in ("done", "stopped", "failed"):
        return {"ok": False, "error": "That helper is not working any more."}
    do = b.get("do")
    if do == "go":
        with h.mx:
            h.want = "go" if h.state == "paused" else "" if h.want == "pause" else h.want
    elif do == "redirect" and str(b.get("text") or "").strip():
        h.dirs.append("NEW DIRECTION from the user, this comes first: " + str(b["text"]).strip()[:2000])
        with _mx:
            t["job"].setdefault("dirs", {})[str(h.i)] = h.dirs
            try:
                _write(os.path.join(t["folder"], "job.json"), json.dumps(t["job"], ensure_ascii=False))
            except OSError:
                pass
        h.fresh = True
        h.ask_for("redirect")
    elif do in ("pause", "stop"):
        h.ask_for(do)
    else:
        return {"ok": False, "error": "Say what it should do instead."}
    return {"ok": True}
