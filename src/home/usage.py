# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""usage.py - how many tokens this KryoSuite has used, and where they went: reading, thinking, writing. The engine's own counts, never a guess.
Reading = text the engine really read anew. Text it still had in memory is counted apart and isn't in the total. KryoSuite's own work (summaries, checks, second models, makers) is in the total and is also shown alone.
data/usage.json: numbers only, no words, no names of chats, no ids of chats. What one chat used stands in that chat's own file and goes with it."""
import json, os, re, threading, time

K = None
LOCK = threading.RLock()
KEYS = ("r", "t", "w", "m", "k", "rs", "ws")          # read, thought, written, written with the thinking in it, still in memory (not in the total), seconds reading, seconds writing
HERE = "this PC"          # where it was worked out. Today always this; the field is there so a cloud service could stand beside it later
_all, _chats = None, {}


def _file():
    return os.path.join(K.DATA, "usage.json")


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x < 1e15 else 0


def _plus(at, n, own):
    for k in KEYS:
        if n.get(k):
            at[k] = round(_num(at.get(k)) + n[k], 1) if k in ("rs", "ws") else int(_num(at.get(k)) + n[k])
    if own:
        at["own"] = int(_num(at.get("own")) + sum(n.get(k) or 0 for k in "rtwm"))


def _old():
    """Once, at the first start with this part: what the lines about the speed of earlier answers already know. They hold numbers only. Thinking isn't apart in them, private chats aren't in them."""
    out, first = {}, None
    try:
        with open(os.path.join(K.places.at("logs"), "speed-history.jsonl"), encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    d = json.loads(line); t, wrote, tps = float(d["time"]), _num(d.get("written")), _num(d.get("write_tps"))
                    if not isinstance(d.get("model"), str) or not wrote:
                        continue
                    n = {"r": _num(d.get("prompt_tokens")), "k": _num(d.get("reused")), "m": wrote, "rs": _num(d.get("read_secs")), "ws": wrote / tps if tps else 0}
                except (ValueError, TypeError, KeyError):
                    continue
                first = min(first or t, t); _plus(out.setdefault(d["model"], {"at": HERE}), n, False)
    except OSError:
        pass
    return out, first


def _load():
    global _all
    if _all is None:
        d = K.jload(_file(), None)
        if not (isinstance(d, dict) and all(isinstance(d.get(k), dict) for k in ("day", "month", "ever")) and isinstance(d.get("since"), (int, float))):
            old, first = _old(); now = time.time()
            d = {"v": 1, "since": first or now, "apart": now, "on": "", "day": {}, "month": {}, "ever": old}
        for k in ("day", "month", "ever"):
            d[k] = {m: x for m, x in d[k].items() if isinstance(x, dict)}
        _all = d
    now = time.strftime("%Y-%m-%d")
    if _all.get("on") != now:
        if str(_all.get("on"))[:7] != now[:7]:
            _all["month"] = {}
        _all["day"], _all["on"] = {}, now
    return _all


def note(model, n, chat=None, own=False):
    """What was really worked out just now. It must never disturb an answer."""
    try:
        n = {k: _num(n.get(k)) for k in KEYS}
        if not any(n[k] for k in "rtwm"):
            return
        mine = _of(chat) if chat else None          # before the lock: reading a chat may wait for somebody who saves one
        with LOCK:
            d = _load()
            for part in ("day", "month", "ever"):
                _plus(d[part].setdefault(str(model), {"at": HERE}), n, own)
            if chat:
                _plus(mine, n, own)
            K.jsave(_file(), d)
    except Exception as e:
        K.log("usage: not counted: " + type(e).__name__)


def _of(cid):
    if cid not in _chats:
        c = K.load_chat(cid) or {}
        with LOCK:
            _chats.setdefault(cid, dict(c["tokens"]) if isinstance(c.get("tokens"), dict) else {})
    return _chats[cid]


def put(chat):
    """Before a chat is saved: its own numbers go into its file. Two parts may hold the same chat, the newest numbers win."""
    with LOCK:
        n = _chats.get(chat.get("id"))
        if n:
            chat["tokens"] = dict(n)


class Meter:
    """Listens to one streamed answer. The engine says with every piece how far it is, so thinking and writing can be told apart exactly, also when somebody presses Stop in the middle."""

    def __init__(self, model, chat=None, own=False, thinks=("reasoning_content", "reasoning")):
        self.a, self.thinks, self.n, self.loose, self.last, self.saw, self.head, self.over = (model, chat, own), thinks, 0, 0, None, False, "", False
        self.c = dict.fromkeys(KEYS, 0); self.use = None; self.step = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.end()

    def see(self, d):
        if not isinstance(d, dict):
            return
        kind = None
        for c in d.get("choices") if isinstance(d.get("choices"), list) else []:
            x = c.get("delta") if isinstance(c, dict) else None
            if isinstance(x, dict):
                if any(x.get(k) for k in self.thinks):
                    kind = "t"; self.saw = True
                elif x.get("content") or x.get("tool_calls"):
                    kind = "w"
                    if isinstance(x.get("content"), str) and len(self.head) < 20:
                        self.head += x["content"]
        p, t = d.get("prompt_progress"), d.get("timings")
        if isinstance(p, dict) and not self.n:          # still reading: if it is stopped here, this much was read
            self.c["r"] = max(0, _num(p.get("processed")) - _num(p.get("cache"))); self.c["k"] = _num(p.get("cache")); self.c["rs"] = _num(p.get("time_ms")) / 1000
        if isinstance(t, dict) and t:
            n = _num(t.get("predicted_n")); new = max(0, n - self.n); self.n = max(n, self.n)
            if kind:
                self.c[kind] += new + self.loose; self.loose, self.last, self.step = 0, kind, True
            else:
                self.loose += new
            self.c.update(r=_num(t.get("prompt_n")), k=_num(t.get("cache_n")), rs=_num(t.get("prompt_ms")) / 1000, ws=_num(t.get("predicted_ms")) / 1000)
        if isinstance(d.get("usage"), dict):
            self.use = d["usage"]

    def end(self):
        if self.over:
            return
        self.over = True; c, u = self.c, self.use
        if self.n:
            c[self.last if self.step else "m" if self.saw else "w"] += self.loose
        elif u:          # an engine that only gives the sums at the end
            c.update(whole(u))
            if self.saw and not c["t"]:
                c["m"], c["w"] = c["m"] + c["w"], 0
        if c["w"] and not c["t"] and re.match(r"\s*<(think|\|channel)", self.head):          # the thinking stands in the answer itself
            c["m"], c["w"] = c["m"] + c["w"], 0
        note(self.a[0], c, self.a[1], self.a[2])


def whole(u):
    """The sums an engine gives at the end, in the words of the OpenAI way."""
    kept = _num((u.get("prompt_tokens_details") or {}).get("cached_tokens") if isinstance(u.get("prompt_tokens_details"), dict) else 0)
    t = _num((u.get("completion_tokens_details") or {}).get("reasoning_tokens") if isinstance(u.get("completion_tokens_details"), dict) else 0)
    return {"r": max(0, _num(u.get("prompt_tokens")) - kept), "k": kept, "t": t, "w": max(0, _num(u.get("completion_tokens")) - t)}


def answer(model, d, chat=None, own=True):
    """One answer that came in one piece: KryoSuite's own short questions."""
    try:
        d = json.loads(d) if isinstance(d, (bytes, str)) else d
        m = ((d.get("choices") or [{}])[0].get("message")) or {}; t = d.get("timings") or {}; n = whole(d.get("usage") or {})
        if t:
            n.update(r=_num(t.get("prompt_n")), k=_num(t.get("cache_n")), w=max(0, _num(t.get("predicted_n")) - n["t"]), rs=_num(t.get("prompt_ms")) / 1000, ws=_num(t.get("predicted_ms")) / 1000)
        if (m.get("reasoning_content") or m.get("reasoning") or "<think>" in str(m.get("content"))[:20]) and not n["t"]:
            n["m"], n["w"] = n["w"], 0
        note(model, n, chat, own)
    except Exception as e:
        K.log("usage: not counted: " + type(e).__name__)


def _view(c):
    c = c if isinstance(c, dict) else {}; g = lambda k: _num(c.get(k)); wrote = g("t") + g("w") + g("m")
    return {"reading": g("r"), "thinking": g("t"), "writing": g("w") + g("m"), "mixed": g("m"), "total": g("r") + wrote, "kept": g("k"), "own": g("own"), "secs": round(g("rs") + g("ws")), "speed": round(wrote / g("ws"), 1) if g("ws") >= 1 else None}


def view(cid=None):
    mine = _view(_of(cid)) if cid else None
    with LOCK:
        d = _load(); out = {"since": d["since"], "apart": d.get("apart") or d["since"], "where": HERE}
        for part, name in (("day", "today"), ("month", "month"), ("ever", "ever")):
            s = {}
            for x in d[part].values():
                for k in KEYS + ("own",):
                    s[k] = _num(s.get(k)) + _num(x.get(k))
            out[name] = _view(s)
        out["models"] = sorted(({"name": K.names.label(m), **_view(x), "where": x.get("at") or HERE} for m, x in d["ever"].items()), key=lambda x: -x["total"])
        out["chat"] = mine
    return out


def reset():
    """Only the person's own click gets here (nolimits.refuse). The numbers of single chats stay with their chats."""
    with LOCK:
        d = _load(); now = time.time(); d.update(since=now, apart=now, day={}, month={}, ever={}); K.jsave(_file(), d)
    return {"ok": True}


class Claude:
    """Claude Code, when it runs through our engine. It doesn't tell thinking and writing apart, so an answer with thoughts in it is shown as that."""

    def __init__(self, model, chat):
        self.a, self.at, self.sum, self.saw, self.over = (model, chat), None, dict.fromkeys("rkw", 0), False, False

    def _add(self):
        if self.at:
            for k in "rkw":
                self.sum[k] += self.at[k]
        self.at = None

    def see(self, ev):
        try:
            e = ev.get("event") or {}; t = e.get("type")
            if ev.get("type") == "stream_event" and t == "message_start":
                self._add(); u = (e.get("message") or {}).get("usage") or {}; self.at = {"r": _num(u.get("input_tokens")), "k": _num(u.get("cache_read_input_tokens")), "w": 0}
            elif ev.get("type") == "stream_event" and t == "message_delta" and self.at:
                self.at["w"] = max(self.at["w"], _num((e.get("usage") or {}).get("output_tokens")))
            elif ev.get("type") == "stream_event" and (e.get("delta") or {}).get("type") == "thinking_delta":
                self.saw = True
            elif ev.get("type") == "result":
                self._add(); every = [x for x in (ev.get("modelUsage") or {}).values() if isinstance(x, dict)] if isinstance(ev.get("modelUsage"), dict) else []; u = ev.get("usage") or {}
                s = {"r": sum(_num(x.get("inputTokens")) for x in every), "k": sum(_num(x.get("cacheReadInputTokens")) for x in every), "w": sum(_num(x.get("outputTokens")) for x in every)} if every else \
                    {"r": _num(u.get("input_tokens")), "k": _num(u.get("cache_read_input_tokens")), "w": _num(u.get("output_tokens"))}
                if s["r"] + s["w"] >= self.sum["r"] + self.sum["w"]:
                    self.sum = s
        except (AttributeError, TypeError):
            pass

    def end(self):
        if not self.over:
            self.over = True; self._add(); s = self.sum
            note(self.a[0], {"r": s["r"], "k": s["k"], "m" if self.saw else "w": s["w"]}, self.a[1])


def opencode(model, chat, tk, saw):
    """One finished step of OpenCode through our engine."""
    kept = _num((tk.get("cache") or {}).get("read")) if isinstance(tk.get("cache"), dict) else 0; t = _num(tk.get("reasoning"))
    note(model, {"r": _num(tk.get("input")), "k": kept, "t": t, "m" if saw and not t else "w": _num(tk.get("output"))}, chat)
