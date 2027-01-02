# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""inuse.py ( part 1) - settings of the model in use, changed from the line below the chat: context size, KV cache quality, temperature.
The numbers come from the setup's planner for THIS PC and from the model's own file; nothing here is a case for one PC or one model. What an engine calls a setting stands only in ENGINE.
Size and KV cache belong to the model (it is loaded anew, the chat stays, the lines before come back when loading fails). The temperature belongs to the chat and counts from the next message."""
import json
import os
import threading
import time

K = None
_mx, DOING, LAST = threading.Lock(), {}, {}          # model -> what is being done; model -> how the last change ended
ENGINE = {"ctx": ("ctx-size",), "kv": ("cache-type-k", "cache-type-v")}          # llama.cpp's own words
KV = {"f16": 2.0, "q8_0": 34 / 32, "q4_0": 18 / 32}          # bytes for one number
KV_SAY = {"f16": "Full quality. Takes the most memory.", "q8_0": "Practically as good as full quality, at about half the memory.", "q4_0": "Smallest. Long chats can lose details."}
LEAST, FIRST = 1024, 4096
GOOD = ((8192, "short questions"), (16384, "everyday chats"), (32768, "long chats, one long document"), (65536, "several long documents, small coding projects"), (262144, "coding in a big project, agent jobs with many steps"), (1 << 62, "very large collections of text"))
LONGER = "This chat is longer than %s (%s tokens). With your next message KryoSuite sums up its older part for the model. You still see the whole chat, but the model then knows the older part only as a summary."
MORE = "Bigger isn\u2019t always better: a full chat takes longer to read, and small models lose track in very long ones."


def start(k):
    global K
    K = k


def _put(mid, text, new):
    """Only this model's own part may differ. Else nothing is written."""
    if K.tune.others(new, mid) != K.tune.others(text, mid):
        raise RuntimeError("another model's part would change")
    if new != text:
        K.shelf._write(K.INI, new); K.shelf._reload(); K.SPILL_BASE.pop(mid, None)          # what is usual in the main memory is learned again


def size_word(n):
    return "%gM" % (n / 1048576) if n >= 1048576 and n % 1048576 == 0 else "%gK" % (n / 1024) if n % 1024 == 0 else "{:,}".format(n)


def sizes(train, now):
    """4K, 8K ... up to what the model was made for. Never a limit of ours. The size in use is always among them."""
    out, n = {now, train}, FIRST
    while n <= train:
        out.add(n); n *= 2
    return sorted(x for x in out if x and x >= LEAST)


def good_for(n):
    return next(w for top, w in GOOD if n <= top)


def rows(rules, pc, s, sec, which, now, kv="q8_0", beside=0, measured=None):
    """One row for each size, for this PC. s = rules.shape(...), sec = the model's lines, beside = MB of a drafter and a picture reader on the card, measured = its real speed at the size of now."""
    import sizes as said
    cards = rules.engine_cards(pc); own = [c.strip() for c in sec.get("device", "").split(",") if c.strip()]
    use = [] if own == ["none"] else [c for c in cards if c["device"] in own] if own else cards
    keep = lambda c: rules.leave_mb(c, pc.get("engine_runs")); little = bool(use) and all(rules.tiny(c) for c in use)
    body, other = (s["rest"] + s["experts"]) / rules.MIB, (s["table"] + s["words"]) / rules.MIB
    work = (rules.TINY_WORK if little else rules.WORK) + rules.WORK_MORE * (len(use) - 1) if use else 500
    room, ram = sum(max(0, c["mb"] - keep(c)) for c in use), pc["ram_mb"] - rules.reserve_mb(pc)
    nailed = bool(use) and (sec.get("fit") == "off" or str(sec.get("n-gpu-layers", "")).isdigit() and int(sec["n-gpu-layers"]) >= s["layers"])          # the person's own lines: everything stays on the card, nothing moves over by itself

    def one(n):
        mem = rules._memory(s, n) * KV[kv] / KV["q8_0"]; need = body + mem + work + (beside if use else 0); over = max(0, need - room) if use else need
        in_ram = other + over; guess = rules.speed(s, over, use, keep, pc.get("ram_speed"))
        short = over if nailed else in_ram - ram
        r = {"n": n, "word": size_word(n), "memory": round(mem), "card": round(min(need, room)) if use else 0, "ram": round(in_ram), "guess": guess, "good": good_for(n), "now": n == now}
        if (nailed and over > 0) or in_ram > ram:
            r.update(fit="no", say="Doesn\u2019t fit: %s are missing%s." % (said.said_mb(short), " on the graphics card, and this model\u2019s own lines keep all of it there" if nailed and over > 0 else ""))
        elif use and over > 0:
            r.update(fit="slower", say="Works, but %s go into normal memory, so it writes slower." % said.said_mb(over))
        else:
            r.update(fit="fits", say="Fits on the graphics card." if use else "Fits into memory. This model runs on the processor here.")
        if n > s["train"]:
            r.update(beyond=True, say=r["say"] + " More than this model was made for (%s)." % size_word(s["train"]))
        return r
    out = [one(n) for n in which]; at = next((r["guess"] for r in out if r["now"]), None) or one(now)["guess"]
    top = None
    for r in out:          # a part in normal memory never counts as a gain: on a slow card the guess alone would say so
        g = r.pop("guess"); g = min(g, top or g) if g else g; top = g or top; r["speed"] = None if r["fit"] == "no" or not g else round(measured * g / at, 1) if measured and at else g; r["real"] = bool(measured and r["now"])
    return out


def _tools():
    return K.tune.tools()


_pc = {"t": 0.0, "pc": None}


def look():
    """This PC as the engine sees it. Kept for a minute: asking the engine for its cards takes a second or two."""
    if time.time() - _pc["t"] > 60:
        import pc, rules, trial
        here = pc.look(); exe = K.places.get("engine_exe"); rules.use_engine(here, {**trial.about(exe), "path": exe}); here["engine_runs"] = True; _pc.update(t=time.time(), pc=here)
    return _pc["pc"]


def _sec(mid):
    d = K.ini_sections(); return {**(d.get("*") or {}), **(d.get(mid) or {})} if mid in d else None


def _note():
    return os.path.join(K.DATA, "inuse.json")


def _kv(sec):
    a, b = (sec.get(k) or "f16" for k in ENGINE["kv"]); return a if a == b and a in KV else None


def word(t):
    return "Precise" if t < 0.5 else "Balanced" if t <= 1.1 else "Creative"


def temp(chat, mid, sec):
    """The temperature of the next message and where it comes from."""
    own = chat.get("temp") if chat else None; usual = None
    for k in ("temp", "temperature"):
        try:
            usual = float(sec[k]) if usual is None and k in sec else usual
        except (TypeError, ValueError):
            pass
    if usual is None:
        usual = K.makers.ask(mid, {}).get("temperature")
    if usual is None:
        usual = ((K.model_profile(mid) or {}).get("sampling") or {}).get("temp")
    known = usual is not None; usual = 0.8 if usual is None else usual; now = own if isinstance(own, (int, float)) else usual          # 0.8: what the engine takes when nobody says anything
    return {"now": round(now, 2), "default": round(usual, 2), "word": word(now), "own": isinstance(own, (int, float)), "from": "this model" if known else "the engine"}


def put_temp(body, chat):
    """Into the question to the model, when the person set one for this chat."""
    t = chat.get("temp")
    if isinstance(t, (int, float)) and not isinstance(t, bool) and 0 <= t <= 2:
        body["temperature"] = t


def planned(rules, pc, s, sec):
    """The lines KryoSuite works out for this model on this PC, or None."""
    try:
        cards = [c.strip() for c in sec.get("device", "").split(",") if c.strip()]
        here = dict(pc, engine=dict(pc["engine"], devices=[d for d in pc["engine"]["devices"] if d["device"] in cards])) if pc.get("engine") and cards and cards != ["none"] else pc
        x = rules.plan(rules.roomy(here), s)["lines"]; int(x["ctx-size"]), x["cache-type-k"]; return x
    except Exception as e:
        K.log("inuse: no value of our own: " + type(e).__name__); return None


def default(rules, pc, s, sec):
    """Context size and KV cache quality of these."""
    x = planned(rules, pc, s, sec); return (int(x["ctx-size"]), x["cache-type-k"]) if x else (None, "q8_0")


def pace(mid):
    """(tokens a second, measured with exactly these settings?). The record of answers belongs to the settings it was made with; a value known from elsewhere is only good for the scale."""
    v = sorted(n for n, _ in K.speed_runs(mid))
    return (v[len(v) * 3 // 4], True) if len(v) >= 5 else (K.normal_speed(mid), False)


def _scales():
    d = K.jload(os.path.join(K.DATA, "inuse-scale.json"), {}); return {m: x for m, x in d.items() if isinstance(x, (int, float)) and .05 < x < 20} if isinstance(d, dict) else {}


def view(mid, chat=None, deep=False):
    doing = DOING.get(mid)          # read before the list: a change that ends in between is asked about once more, never shown as the old size
    sec = _sec(mid)
    if sec is None or K.engines.owner_of(mid):
        return {"can": False, "model": mid, "why": "This model runs on an engine of its own, which sets its context size itself.", "temp": None}
    now, kv = int(sec.get("ctx-size") or 0), _kv(sec); out = {"can": True, "model": mid, "label": next((m.get("name") for m in K.models() if m["id"] == mid), None) or K.names.label(mid), "ctx": now, "kv": kv, "temp": temp(chat, mid, sec), "doing": doing, "last": LAST.get(mid), "more": MORE, "used": (chat or {}).get("last_prompt_tokens") or 0}
    try:
        if not _tools():
            raise OSError("no setup parts")
        import gguf, rules
        s = rules.shape(gguf.read(sec.get("model") or K.model_file(mid))); pc = look(); now = now or s["train"]; out["ctx"] = now
        beside = sum(os.path.getsize(sec[k]) / 2 ** 20 for k, off in (("mmproj", sec.get("mmproj-offload") == "false"), ("model-draft", sec.get("device-draft") == "none")) if sec.get(k) and not off and os.path.isfile(sec[k]))
        table = lambda q: rows(rules, pc, s, sec, sizes(s["train"], now), now, q, beside); out["train"] = s["train"]; out["sizes"] = table(kv or "f16")
        speed, real = pace(mid); bare = next((r["speed"] for r in out["sizes"] if r["now"]), None); kept = None if real else _scales().get(mid); scale = kept or (speed / bare if speed and bare else 1); out["scale"] = scale if kept or speed and bare else None
        out["default"], dkv = default(rules, pc, s, sec); out["kv_default"] = dkv; out["sizes_default"] = table(dkv) if deep and kv != dkv else []          # for presets.py: the same table for the quality KryoSuite would take
        for r in out["sizes"] + out["sizes_default"]:          # one scale for every number in the list
            r["speed"] = round(r["speed"] * scale, 1) if r["speed"] else r["speed"]
        for r in out["sizes"]:
            r["real"] = bool(r["now"] and real)
            if r["real"]:
                r["speed"] = round(speed, 1)
        out["sizes_default"] = out["sizes_default"] or out["sizes"]
        out["kvs"] = [{"v": k, "say": KV_SAY[k], "memory": round(rules._memory(s, now) * f / KV["q8_0"]), "now": k == kv} for k, f in KV.items()]
    except Exception as e:          # a file nobody can read: the size can still be changed, but nothing is claimed
        K.log("inuse: %s can't be worked out: %s" % (mid, type(e).__name__)); now = now or 4096
        out.update(ctx=now, sizes=[{"n": n, "word": size_word(n), "good": good_for(n), "fit": "", "say": "Not known whether it fits.", "now": n == now} for n in sizes(max(now, 131072), now)], default=None, kv_default="q8_0", kvs=[{"v": k, "say": v, "now": k == kv} for k, v in KV_SAY.items()], train=None)
    return out


def room_for(mid, mb):
    """Does a drafter of this size fit on the card beside the model as it is set now? True, False or None = not known."""
    try:
        import gguf, rules
        sec = _sec(mid); s = rules.shape(gguf.read(sec.get("model") or K.model_file(mid))); now = int(sec.get("ctx-size") or 0) or s["train"]
        r = rows(rules, look(), s, sec, [now], now, _kv(sec) or "f16", mb * 1.25 + 60)[0]          # its file, its own small memory and room to work
        return r["fit"] == "fits"
    except Exception:
        return None


def act(b):
    """{"model", "ctx"} or {"model", "kv"}: only from the person's own click."""
    mid, sec = b.get("model"), _sec(b.get("model"))
    if sec is None or K.engines.owner_of(mid):
        return {"error": "The settings of this model can\u2019t be changed here."}
    new = {}
    if "ctx" in b:
        n = b["ctx"]
        if not isinstance(n, int) or isinstance(n, bool) or not LEAST <= n <= 1 << 30:
            return {"error": "The context size is a number of tokens, %s or more." % "{:,}".format(LEAST)}
        new.update({k: str(n) for k in ENGINE["ctx"]})
    if "kv" in b:
        if b["kv"] not in KV:
            return {"error": "KV cache quality is one of %s." % ", ".join(KV)}
        new.update({k: b["kv"] for k in ENGINE["kv"]})
    if not new:
        return {"error": "Nothing to change."}
    return apply(mid, new, b, {"ctx": b.get("ctx"), "kv": b.get("kv")})


def apply(mid, new, b, goal, done=None):
    """new = {line: value, None = without it}, already checked; goal = what the page shows meanwhile; done = called once it stands."""
    sec = _sec(mid)
    if all((sec.get(k) is None) if v is None else str(sec.get(k)) == v for k, v in new.items()):
        if done:
            done()
        return {"ok": True, "same": True}
    if mid in DOING:
        return {"error": "The last change is still being made. One moment."}
    if K.modelpage.CHECKING:
        return {"error": "A model is being checked right now. Change it when that is finished, or stop the check."}
    import leave
    busy = leave.busy()          # an answer, a job, something being made: nothing is loaded anew under it
    if busy:
        return {"error": busy + ". Change it when it is finished."}
    n, used = goal.get("ctx"), b.get("used") if isinstance(b.get("used"), int) else 0
    if n and used > n and not b.get("sure"):
        return {"longer": True, "say": LONGER % (size_word(n), "about {:,}".format(used))}
    if mid in K.room._kept() or K.current_mode() in ("desk", "game"):          # its lines are smaller for the moment and come back later
        return {"error": "Right now the models are kept small for your other programs. Set the priority to AI first."}
    try:          # how far the estimate was from what this PC really does: kept, the new settings have no answers yet
        x = view(mid).get("scale")
        if x:
            K.jsave(os.path.join(K.DATA, "inuse-scale.json"), {**_scales(), mid: round(x, 3)})
    except Exception as e:
        K.log("inuse: the scale isn't kept: " + type(e).__name__)
    DOING[mid] = {**goal, "t": time.time()}; LAST.pop(mid, None)
    threading.Thread(target=_change, args=(mid, new, done), daemon=True).start()
    return {"ok": True, "doing": DOING[mid]}


def _loads(mid):
    """Loaded anew with the lines of now: does it stand?"""
    try:
        K.http("POST", K.ENGINE + "/models/unload", {"model": mid}, timeout=120)
    except Exception:
        pass
    K.room.before(mid); t = time.monotonic(); asked = False
    while time.monotonic() - t < 900:
        try:
            if not asked:
                K.http("POST", K.ENGINE + "/models/load", {"model": mid}, timeout=300); asked = True
            st = next((m.get("status") or {} for m in json.loads(K.http("GET", K.ENGINE + "/models", timeout=5))["data"] if m["id"] == mid), {})
            if st.get("value") == "loaded":
                return True
            if st.get("failed"):
                return False
        except Exception:
            if time.monotonic() - t > 60 and not asked:
                return False
        time.sleep(0.4)
    return False


def _change(mid, new, done=None):
    keys = set(new); what = "context size" if keys <= set(ENGINE["ctx"]) else "KV cache quality" if keys <= set(ENGINE["kv"]) else "setting" if len(keys) == 1 else "set of settings"; ok = False; why = ""
    try:
        with K.create_api.chat_slot(), _mx:
            text = K.modes._text(); after, undo = K.modes.make_small(text, {mid: {"set": new}})
            wrong = K.inicheck.check(K.places.get("engine_exe"), after, text)
            if wrong:
                why = wrong[0]["say"]
            else:
                d = K.jload(_note(), {}); d = d if isinstance(d, dict) else {}; d[mid] = {"undo": undo.get(mid, {}), "t": time.time()}; K.jsave(_note(), d)          # first the way back, then the list
                _put(mid, text, after); K.slow.forget(mid); getattr(K, "_NORMAL", {}).pop(mid, None); ok = _loads(mid)
                if not ok:
                    now = K.modes._text(); back, _ = K.modes.give_back(now, {mid: undo.get(mid, {})}); _put(mid, now, back); again = _loads(mid)
                    why = "The model didn\u2019t load with that %s. The one before is back%s." % (what, "" if again else ", but it isn\u2019t loaded yet")
                d = K.jload(_note(), {}); d.pop(mid, None); K.jsave(_note(), d)
                if ok and done:
                    done()
    except Exception as e:
        K.log("inuse: " + type(e).__name__); why = "That didn\u2019t work. Nothing was changed."; _rest(mid)
    LAST[mid] = {"ok": ok, "say": "" if ok else why, "t": time.time()}; DOING.pop(mid, None); K.state.pop("last_oom", None); K.shelf.tell()
    K.publish("notice", {"text": ("%s now has a context size of %s." % (K.names.label(mid), size_word(int(new[ENGINE["ctx"][0]]))) if what == "context size" and new[ENGINE["ctx"][0]] else "%s: the KV cache quality is now %s." % (K.names.label(mid), new[ENGINE["kv"][0]]) if "KV" in what else "%s runs with the new settings." % K.names.label(mid)) + " Your chat is as it was." if ok else why})


def _rest(mid=None):
    """A change that was cut off (the PC went off while loading): the lines before come back."""
    d = K.jload(_note(), {})
    for m, x in list(d.items() if isinstance(d, dict) else ()):
        if (mid is None or m == mid) and isinstance(x, dict):
            text = K.modes._text(); back, left = K.modes.give_back(text, {m: x.get("undo") or {}})
            if not left:
                _put(m, text, back); d.pop(m, None); K.jsave(_note(), d); K.log("inuse: %s has its lines from before again" % m)
