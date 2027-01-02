# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""tune.py - KryoSuite finds the settings with which each chat model is finished soonest, on this PC, by itself.
Judged by the whole time from sending to the last word, on three jobs whose right answer is known: a short question, a change in given code, a long text with a short answer.
When: only while nobody uses the PC (15 minutes without any input; where Windows can't tell that, 30 minutes with a still mouse, the same window and no sound, and a note first; or the screen locked or off, no game, no call, no answer, no job, on mains power, the cards idle), or after "Tune now". Whatever begins, tuning ends at once and goes on later where it stopped.
How: an engine of its own on another port, one setting at a time, every setting several times in a mixed order. What the person's engine does is not touched meanwhile, except that an unused chat model leaves the card and comes back.
A setting wins only with equally right answers, all its runs sooner than all runs of today's setting, and at least 10 % sooner in all; at the end the winner has to show it once more against today's setting. Else nothing changes.
Written by KryoSuite's setup = changed by itself, with one line about it and a way back. Written by a person = only offered. A new setting that crashes or finds the card too full goes back by itself.
Everything measured is kept in data\\tune.json. Measured again after another engine, driver, card or model file.
Another engine needs one entry in ENGINES: how it is started, and which settings can be tried. (llama.cpp takes none of these with a single question: that part is switched off in its source, so one setting per model is chosen, for the person's usual mix.)"""
import ctypes, hashlib, json, os, random, re, statistics, subprocess, sys, tempfile, threading, time, urllib.request, uuid

import drafters, drafters_net, plays

K = None
REST, EVERY, ROUNDS = 900, 60, 3          # seconds since the last answer; seconds between two looks; runs of each setting
GAIN, WORSE, DROP, FULL = 0.10, 0.10, 1.25, 250      # sooner by this much or no change; no kind of job later than this; a setting this much later in everything is left out after its first run; MB that must stay free
KINDS = ("short", "code", "long")
MAY = {"spec-type": r"none|ngram-mod|draft-(?:mtp|dflash2|dspark|dflash|eagle3)(?:,ngram-mod)?", "model-draft": r"[^;#\r\n\[\]]+\.gguf", "device-draft": r"[A-Za-z]+\d", "spec-draft-ngl": r"99", "spec-draft-n-ubatch": r"64|128|256", "spec-draft-type-k": r"q8_0", "spec-draft-type-v": r"q8_0", "spec-draft-n-max": r"[1-9]|1[0-6]", "spec-draft-sampling": r"greedy|probabilistic", "spec-ngram-mod-n-match": r"1[6-9]|2\d|3[0-2]", "spec-ngram-mod-n-min": r"\d{1,2}", "spec-ngram-mod-n-max": r"\d{1,2}",
       "ubatch-size": r"256|512|1024|2048|4096", "batch-size": r"2048|4096", "backend-sampling": r"true|false", "tensor-split": r"\d{1,2},\d{1,2}", "mmproj-device": r"[A-Za-z]+\d"}
_mx, _halt, _go = threading.RLock(), threading.Event(), threading.Event()
_run, _used, _proc, _driver = {}, {"t": 0.0}, {"p": None, "job": None}, {"t": 0.0, "v": None}
now = time.time


class Stop(Exception):
    """Somebody needs the PC. The words say who."""


def tools():
    """The setup's own modules (gguf, rules, pc, trial, conf) can be used. Without them there is no tuning."""
    d = os.path.join(K.places.ROOT, "setup")
    if not all(os.path.isfile(os.path.join(d, f)) for f in ("rules.py", "gguf.py", "pc.py", "trial.py", "conf.py")):
        return False
    if d not in sys.path:
        sys.path.append(d)
    return True


# ---------------- what is known
def _file():
    return os.path.join(K.DATA, "tune.json")


def _load():
    d = K.jload(_file(), {})
    return d if isinstance(d, dict) and isinstance(d.get("models", {}), dict) else {}


def _save(d):
    K.jsave(_file(), d)


def _keep(mid, **x):
    with _mx:
        d = _load(); d.setdefault("models", {}).setdefault(mid, {}).update(x); _save(d)


def _of(mid):
    return (_load().get("models") or {}).get(mid) or {}


def on():
    s = K.settings(); return s.get("tune_asked") is True and s.get("self_tune", True) is not False          # never by itself before the person was asked


def sections(text):
    return K.modes._sections(text)


def part(text, mid):
    """This model's own lines, exactly as they stand in the file."""
    m = re.search(r"(?ms)^\[%s\][^\n]*\n.*?(?=^\[|\Z)" % re.escape(mid), text)
    return m[0] if m else ""


def others(text, mid):
    p = part(text, mid)
    return text.replace(p, "", 1) if p else text


def lines_of(text, mid):
    s = sections(text)
    return {**s.get("*", {}), **s.get(mid, {})}


def as_setup(own, m, here, more, rules):
    """0.2.26: an older KryoSuite kept no note of what its setup wrote. Are a model's lines, all of them, exactly what the setup works out for this PC? Every way it may have looked at the PC is tried; one line more, less or other = no, and then the person is asked."""
    s = rules.shape(m)
    for runs in (False, True):
        for look in (lambda p: p, rules.roomy):
            x = (rules.plan(look({**here, "engine_runs": runs}), s, *more) or {}).get("lines")
            if x and own in ({k: str(v) for k, v in x.items()}, {k: str(v) for k, v in rules.careful(x).items()}):
                return True
    return False


def _older(text, mid):
    """Once for a model without a note, while its cards are empty. Yes = the note is written now."""
    note = K.INI + ".written.json"
    try:
        with open(note, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict) or mid in d:
            return
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError):
        return
    try:
        import gguf, pc, rules, trial
        own = sections(text).get(mid) or {}; m = gguf.read(own["model"]); eyes = own.get("mmproj"); here = pc.look(); rules.use_engine(here, {**trial.about(K.places.get("engine_exe"), stop=_halt.is_set), "path": K.places.get("engine_exe")}); here = getattr(pc, "without_ours", lambda p, *_: p)(here, rules.engine_cards)
        if as_setup(own, m, here, (os.path.getsize(eyes) if eyes and os.path.exists(eyes) else 0, pc.disk_speed(m["files"][-1]), own["model"], eyes), rules):
            d[mid] = own; K.shelf._write(note, json.dumps(d, indent=1)); K.log("tune: %s has exactly the lines the setup writes on this PC" % mid)
        else:
            K.log("tune: %s has other lines than the setup would write here: only offered" % mid)
    except Exception as e:
        K.log("tune: who wrote the lines of %s isn't known (%s): only offered" % (mid, type(e).__name__))


def by_hand(text, mid, keys):
    """The settings among these that KryoSuite's setup didn't write: they are the person's own."""
    try:
        with open(K.INI + ".written.json", encoding="utf-8") as f:
            ours = json.load(f).get(mid)
    except (OSError, ValueError, AttributeError):
        ours = None
    if not isinstance(ours, dict):
        return sorted(keys)
    x, mine = lines_of(text, mid), {k: v[1] for k, v in ((_of(mid).get("undo") or {}).items())}
    return sorted(k for k in keys if x.get(k) != ours.get(k) and x.get(k) != mine.get(k, object()))


def _stamp(p):
    try:
        s = os.stat(p); return "%d %d" % (s.st_size, int(s.st_mtime))
    except (OSError, TypeError):
        return ""


def _drafters(x):
    drafters.K = K; return drafters.here(x)


def signature(text, mid):
    """What a result belongs to: engine, driver, cards, model file, and the model's settings without our own change."""
    base = K.modes.give_back(text, {mid: _of(mid)["undo"]})[0] if _of(mid).get("undo") else text
    x = lines_of(base, mid)
    if now() - _driver["t"] > 600:          # asking takes a moment
        try:
            import pc
            _driver.update(t=now(), v=pc.look().get("driver"))
        except Exception:
            _driver.update(t=now(), v=None)
    how = [_stamp(K.places.get("engine_exe")), _driver["v"], sorted("%s %s" % (g.get("name"), g.get("total")) for g in K.gpus()), _stamp(x.get("model")), sorted(x.items()), *([[_stamp(r["path"]) for r in d]] if (d := _drafters(x)) else [])]          # a new drafter: measured again; without one, earlier results stay good
    return hashlib.sha256(json.dumps(how, sort_keys=True).encode("utf-8", "replace")).hexdigest()[:16]


# ---------------- which settings
def llama_stages(x, pc):
    """[(what, function(settings so far) -> [changes])]. pc = {"cards": [{"device", "mb"}], "need": MB of the whole model, "mtp": it can guess by itself, "switches": what this engine knows}"""
    has = pc["switches"].__contains__

    def guess(y):
        t = y.get("spec-type", "none"); own = pc.get("drafters") or []
        if own and pc["cards"] and has("spec-draft-n-max"):          # every drafter on this PC that fits, and none at all; what the model can do by itself stays in the race
            off = {"spec-type": "none", **{k: None for k in drafters.OFF if k in y}}
            return [off, *({**{k: None for k in drafters.OFF if k in y}, **drafters.lines(r, pc["cards"][0]["device"], n)} for r in own for n in (4, 7)), *({**off, "spec-type": "draft-mtp", "spec-draft-n-max": str(n)} for n in ((2,) if pc["mtp"] else ()))]
        if "draft-dflash2" in t:
            return [{"spec-type": "none"}, *({"spec-draft-n-max": str(n)} for n in (2, 4, 6))]
        if not pc["mtp"] and "draft-mtp" not in t or not has("spec-draft-n-max"):
            return []
        return [{"spec-type": "none"}, *({"spec-type": "draft-mtp", "spec-draft-n-max": str(n)} for n in (1, 2, 3))]

    def copy(y):
        if not has("spec-ngram-mod-n-match"):
            return []
        t = [k for k in y.get("spec-type", "none").split(",") if k not in ("none", "ngram-mod")]
        w = {"spec-type": ",".join([*t, "ngram-mod"])}
        return [{"spec-type": ",".join(t) or "none"}, {**w, "spec-ngram-mod-n-match": "24", "spec-ngram-mod-n-min": "48", "spec-ngram-mod-n-max": "64"}, {**w, "spec-ngram-mod-n-match": "16", "spec-ngram-mod-n-min": "16", "spec-ngram-mod-n-max": "48"}]

    def read(y):
        u = int(y.get("ubatch-size", "512"))
        return [{"ubatch-size": str(n), "batch-size": str(max(2048, n))} for n in (u // 2, u * 2) if 256 <= n <= 4096]

    def choose(y):
        return [{"backend-sampling": "true"}] if pc["cards"] and has("backend-sampling") and y.get("backend-sampling") != "true" else []

    def share(y):
        c = pc["cards"]
        if len(c) != 2 or not has("tensor-split") or "tensor-split" in y or any(k in y for k in ("n-gpu-layers", "cpu-moe", "n-cpu-moe", "moe-cache-mib")):
            return []
        # The engine stops measuring for itself as soon as a share is given, so it is worked out here: the whole model with its chat has to fit, each part on its card
        room = [k["mb"] - 1800 for k in c]; need = pc["need"]
        if not need or need > sum(room) * 0.95:
            return []
        most = min(92, int(100 * room[0] / need)); least = max(8, 100 - int(100 * room[1] / need)); even = round(100 * c[0]["mb"] / (c[0]["mb"] + c[1]["mb"]))
        eyes = {"mmproj-device": c[1]["device"]} if y.get("mmproj") and has("mmproj-device") else {}
        return [{"tensor-split": "%d,%d" % (p, 100 - p), **eyes} for p in dict.fromkeys((most, (most + max(even, least)) // 2)) if least <= p <= most]
    return [("guessing", guess), ("copying", copy), ("choosing", choose), ("reading", read), ("sharing", share)]


def _is(k, v):
    """No line about it means the same as this value."""
    return v or {"spec-type": "none", "ubatch-size": "512", "batch-size": "2048", "backend-sampling": "false", "spec-draft-n-max": "3"}.get(k)


def right(changes):
    return bool(changes) and all(k in MAY and (v is None or re.fullmatch(MAY[k], v)) for k, v in changes.items())


def llama_command(exe, folder, x, port):
    """The model alone in a list of its own: the same way KryoSuite's engine loads it."""
    ini = os.path.join(folder, "tune.ini")
    with open(ini, "w", encoding="utf-8") as f:
        f.write("[tune]\n" + "".join("%s = %s\n" % (k, v) for k, v in x.items() if k != "sleep-idle-seconds"))
    return ([sys.executable, exe] if exe.lower().endswith(".py") else [exe]) + ["--models-preset", ini, "--models-max", "1", "--host", "127.0.0.1", "--port", str(port), "--no-webui"]


ENGINES = {"llama.cpp": {"stages": llama_stages, "command": llama_command, "per_question": ()}}          # per_question: settings the engine takes with a single question; none today


# ---------------- the three jobs
FIELDS = "price weight height width stock rating delay score budget speed depth load".split()


def _code(n):
    x = ['"""Small sums for a shop."""', "RATE = 0.19", ""]
    for i, f in enumerate(FIELDS[:n]):
        x += ["def total_%s(items, limit=%d):" % (f, 100 + i * 7), "    total = 0", "    for item in items:", "        value = item.get(\"%s\", 0)" % f, "        if value < 0:", "            raise ValueError(\"%s can't be below zero\")" % f, "        total += value * (1 + RATE)", "    return min(round(total, 2), limit)", ""]
    return "\n".join(x).strip()


def _bare(t):
    m = re.search(r"```(?:\w+)?\s*\n(.*?)```", t, re.S)
    return [l.rstrip() for l in (m[1] if m else t).strip().splitlines()]


def jobs(r, size):
    """{kind: (question, is this answer right?, most word parts)}. Another number in every round, so nothing can be taken from the round before."""
    a, b = 17 + r * 6, 23 + r
    src = _code(size["code"]); name = FIELDS[r % min(size["code"], len(FIELDS))]
    want = src.replace("RATE = 0.19", "RATE = 0.2%d" % (r % 9 + 1)).replace("def total_%s(" % name, "def sum_of_%s(" % name)
    n = size["long"]; i = n * 2 // 3 + r
    text = "\n".join("Record %d: the pump in hall %d ran for %d minutes and used %d litres of water at %d degrees." % (k, k % 17, k * 7 % 240, k * 13 % 900 + 100, 20 + k % 60) for k in range(n))
    return {"short": ("A shop sells %d boxes with %d candles each. How many candles is that? Show the sum in one or two sentences." % (a, b), lambda t: str(a * b) in t.replace(",", ""), 200),
            "code": ("In this Python file change the RATE to 0.2%d and rename the function total_%s to sum_of_%s. Change nothing else. Write the whole file again in one code block, nothing before or after it.\n\n```python\n%s\n```" % (r % 9 + 1, name, name, src), lambda t: _bare(t) == want.splitlines(), 130 * size["code"] + 200),
            "long": ("Notes, part %d.\n%s\n\nHow many litres did record %d use? One short sentence." % (r, text, i), lambda t: str(i * 13 % 900 + 100) in t.replace(",", ""), 80)}


def sizes(ctx, write, read):
    """As long as real work, but never so long that one run takes minutes on a slow PC."""
    long_ = min(1200, int(ctx * 0.45 / 32), int(read * 20 / 32)); code = min(len(FIELDS), int(ctx * 0.3 / 200), int(write * 25 / 100))
    return {"code": max(2, code), "long": max(20, long_)}


KNOWN = 20          # finished answers from which on the person's own mix counts


def mix():
    """How the person really works, from the numbers of the finished answers of this PC: the share of each kind, and from how many. Too few = each kind counts the same."""
    n = dict.fromkeys(KINDS, 0)
    try:
        with open(os.path.join(K.places.at("logs"), "speed-history.jsonl"), encoding="utf-8") as f:
            rows = f.readlines()[-400:]
    except OSError:
        rows = []
    for l in rows:
        try:
            r = json.loads(l); n["long" if (r.get("prompt_tokens") or 0) > 6000 and (r.get("written") or 0) < 800 else "code" if (r.get("written") or 0) > 700 else "short"] += 1
        except (ValueError, AttributeError, TypeError):
            continue
    s = sum(n.values())
    return ({k: (v + 1) / (s + 3) for k, v in n.items()} if s >= KNOWN else dict.fromkeys(KINDS, 1 / 3)), s


# ---------------- who needs the PC?
# Is somebody there? Never asked: which key, what is typed, what a window shows.
# On most PCs Windows' own time of the last input tells it. With flight sticks and the like that time stays at "just now" for ever, although nobody touches them (P39):
# so it counts only after it has once grown older than a minute here. Until then: a still mouse, the same window with the same title and no sound, twice as long, and a note with "Not now" first.
SURE, UNSURE, NOTE, PAUSE = 900, 1800, 60, 3 * 3600          # seconds: nobody there / the same without a clock to trust / the note stands / after "Not now"
_still = {"at": None, "t": 0.0, "aged": False, "told": None, "no": 0.0}
_shown = threading.Event()
_dark = {"off": False, "keep": None}


def _last_input():
    """Seconds since Windows last got any input. No keys, only the time."""
    x = (ctypes.c_uint * 2)(8, 0)
    if not ctypes.windll.user32.GetLastInputInfo(x):
        return 0.0
    return (ctypes.windll.kernel32.GetTickCount() - x[1]) % 2 ** 32 / 1000


def _signs():
    """Where the mouse is, which window is in front, and a fingerprint of its title: kept in memory only, to see that it changed."""
    u = ctypes.windll.user32; p, t = (ctypes.c_long * 2)(), ctypes.create_unicode_buffer(512)
    ok, w = u.GetCursorPos(p), u.GetForegroundWindow()
    u.InternalGetWindowText(ctypes.c_void_p(w), t, 512)
    return (p[0], p[1]) if ok else None, w, hash(t.value)


def _watch_screen():
    """Windows says by itself when it switches the screen off or on."""
    kind = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p)

    def said(_, what, at):
        if what == 0x8013 and at:          # a power setting: 16 bytes which one, 4 bytes length, then its value
            _dark["off"] = ctypes.c_ulong.from_address(at + 20).value == 0
        return 0
    f = kind(said); par = (ctypes.c_void_p * 2)(ctypes.cast(f, ctypes.c_void_p), None); h = ctypes.c_void_p()
    which = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("6fe69556-704a-47a0-8f24-c28d936fda47").bytes_le)
    _dark["keep"] = f, par, h, which
    ctypes.windll.powrprof.PowerSettingRegisterNotification(which, 2, par, ctypes.byref(h))


def gone():
    """The screen is locked or switched off."""
    if _dark["off"]:
        return True
    p, n, w = ctypes.c_void_p(), ctypes.c_ulong(), ctypes.WinDLL("wtsapi32")
    if not w.WTSQuerySessionInformationW(None, ctypes.c_ulong(-1 & 0xFFFFFFFF), 25, ctypes.byref(p), ctypes.byref(n)):
        return False
    try:
        return n.value >= 20 and ctypes.c_ulong.from_address(p.value).value == 1 and ctypes.c_long.from_address(p.value + 16).value == 0
    finally:
        w.WTSFreeMemory(p)


def _call(o, n, *a):
    """Function n of a Windows object."""
    f = ctypes.cast(ctypes.cast(o, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))[n]
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *[type(x) if isinstance(x, (ctypes.c_uint, ctypes.c_int)) else ctypes.c_void_p for x in a])(f)(o, *a)


def sound(tries=1):
    """Does this PC play anything right now? Only how loud it is; nothing is recorded or listened to."""
    g = lambda x: (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(x).bytes_le)
    ole = ctypes.windll.ole32; began = ole.CoInitializeEx(None, 0) in (0, 1); have = []
    try:
        for step in range(3):
            o = ctypes.c_void_p()
            if step == 0:
                r = ole.CoCreateInstance(g("bcde0395-e52f-467c-8e3d-c4579291692e"), None, 23, g("a95664d2-9614-4f35-a746-de8db63617e6"), ctypes.byref(o))
            elif step == 1:
                r = _call(have[0], 4, ctypes.c_uint(0), ctypes.c_uint(1), ctypes.byref(o))
            else:
                r = _call(have[1], 3, g("c02216f6-8c67-4b5b-9d00-d008e73e0064"), ctypes.c_uint(23), None, ctypes.byref(o))
            if r or not o:
                return False          # nothing to hear with on this PC
            have.append(o)
        for n in range(tries):
            v = ctypes.c_float()
            if not _call(have[2], 3, ctypes.byref(v)) and v.value > 0.0005:
                return True
            if n + 1 < tries:
                time.sleep(0.1)
        return False
    finally:
        for o in reversed(have):
            _call(o, 2)
        if began:
            ole.CoUninitialize()


def sure():
    """Is there something to rely on here, so that no note is needed?"""
    return _still["aged"] or gone()


def untouched(tries=1):
    """Seconds since somebody was seen here. Counts from the first look on."""
    t, last, x = time.monotonic(), _last_input(), _signs()
    _still["aged"] = _still["aged"] or last > 60
    if gone():
        _still.update(at=x, t=t); return 1e9          # the moment it is unlocked counts as "somebody is there"
    if _still["aged"]:
        x = x[:2]
    if x != (_still["at"][:2] if _still["aged"] and _still["at"] else _still["at"]) or not _still["aged"] and sound(tries):
        _still["t"] = t
    _still["at"] = x
    return min(t - _still["t"], last) if _still["aged"] else t - _still["t"]


def _told(mid):
    """Without a clock to trust: a small note first, for a minute, with "Not now". True = nobody objected, and somebody could have seen it."""
    if sure() or _still["told"] == _still["t"]:          # nobody was seen since the last note
        return True
    _shown.clear(); mark = _still["t"]; K.publish("tune_soon", {"secs": NOTE, "text": "Nobody seems to be here. In a minute KryoSuite tries which settings are fastest for %s." % K.names.label(mid)})
    try:
        if not _shown.wait(10):
            _still["no"] = now() + UNSURE; _run["why"] = "Goes on when KryoSuite can show you a note first"; return False
        t = time.monotonic()
        while time.monotonic() - t < NOTE:
            if _halt.wait(1):
                return False
            untouched()
            why = needed()
            if why:
                _run["why"] = why; return False
        if _still["t"] != mark:
            return False
        _still["told"] = mark
        return True
    finally:
        K.publish("tune_soon", {"secs": 0})


def on_mains():
    b = (ctypes.c_ubyte * 12)()
    return not ctypes.windll.kernel32.GetSystemPowerStatus(b) or b[0] != 0


def _others():
    """Chat models the person's engine has on the cards or on their way there."""
    return {m["id"] for m in K.models() if m["status"] in ("loaded", "loading")}


def needed(asked=False):
    """Why not now, in plain words, or None."""
    if not on() and not asked:
        return "Self-tuning is switched off"
    if os.path.exists(K.ENGINE_OFF):
        return "The AI is switched off"
    if not asked and K.state.get("killed"):          #
        return "Goes on after your next message"
    why = K.ahead.busy()
    if why:
        return why.replace("Loads ", "Goes on ")
    if K.state["live"].num or any(a.get("busy") for a in list(K.ACTIVE.values())):
        return "Goes on after the answer that is being written"
    if K.current_mode() in ("desk", "game"):
        return "Goes on when the priority is AI again"
    if asked:
        return None
    if not on_mains():
        return "Goes on when this PC is plugged in"
    if plays.screen() in (2, 3, 4):
        return "Goes on when nothing fills the screen"
    if now() < _still["no"]:
        return "Goes on later, as you wished"
    if untouched(10) < (SURE if sure() else UNSURE):
        return "Goes on when nobody uses this PC"
    if now() - _used["t"] < REST:
        return "Goes on when the AI hasn't been used for a while"
    return None


def give_way(why="an answer"):
    """Called before anything of the person's needs a card. Comes back when the test engine is gone; costs nothing when none is there."""
    _used["t"] = now()
    if not _run or threading.get_ident() == _run.get("thread"):
        return
    _run["why"] = why; _halt.set(); _end()
    t = time.monotonic()
    while _run and time.monotonic() - t < 20:
        time.sleep(0.05)


def _watch(asked, away):
    """Once a second, while a test engine runs."""
    base, n = untouched(), 0
    while not _halt.wait(1):
        n += 1
        try:
            u = untouched()
            why = "Goes on when nobody uses this PC" if not asked and u < base - 1 else "Self-tuning is switched off" if not asked and not on() else "Goes on when nothing fills the screen" if not asked and plays.screen() in (2, 3, 4) else None
            base = u
            if not why and n % 3 == 0:          # the longer look costs a little processor time, so not every second
                plays._seen[0] = 0; why = needed(True)
            if not why and _others() - away:
                why = "Goes on after the answer that is being written"          # another program asked the engine directly
        except Exception as e:
            why = "Goes on later"; K.log("tune: watch: " + type(e).__name__)
        if why:
            _run["why"] = why; _halt.set(); _end(); return


# ---------------- one run
def _end():
    p, j = _proc["p"], _proc["job"]
    _proc.update(p=None, job=None)
    if j:
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(j))          # ends the engine and everything it started
    if p:
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            p.kill()


def _http(url, body=None, wait=5):
    r = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=wait) as x:
        got = json.loads(x.read() or b"{}")
    if url.endswith("/v1/chat/completions") and K:          #
        K.usage.answer(_run.get("model") if body.get("model") == "tune" and _run.get("model") else body.get("model"), got)
    return got


def _check():
    if _halt.is_set():
        raise Stop(_run.get("why") or "Goes on later")


def _ask(url, q, most, wait=600):
    t = time.monotonic()
    a = _http(url + "/v1/chat/completions", {"model": "tune", "messages": [{"role": "user", "content": q}], "max_tokens": most, "temperature": 0, "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}, wait)
    return time.monotonic() - t, str(((a.get("choices") or [{}])[0].get("message") or {}).get("content") or ""), a.get("timings") or {}


def _free(cards):
    """Least free memory in MB on the cards it uses, or None = not known."""
    v = [int(float(g["total"])) - int(float(g["used"])) for g in K.gpus() for c in cards if str(g.get("index")) == str(K.hardware.index(c)) and g.get("total") and g.get("used") not in (None, "")]
    return min(v) if len(v) == len(cards) and v else None


def one(engine, x, r, size, today=False):
    """Starts the engine with these settings, asks, ends it. -> {"jobs": {kind: [seconds, right]}} or {"failed": why}"""
    import conf, trial
    _check()
    e, cards = ENGINES[engine], [c for c in x.get("device", "").split(",") if c and c != "none"]
    with tempfile.TemporaryDirectory(prefix="kryosuite-tune-", ignore_cleanup_errors=True) as folder:
        port = conf.free_port(8361); url = "http://127.0.0.1:%d" % port; log = os.path.join(folder, "engine.log")
        try:
            with open(log, "wb") as f:
                p = subprocess.Popen(e["command"](K.places.get("engine_exe"), folder, x, port), stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=0x08004000, env={**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID"})          # below normal, no console
            j = trial._job(); trial.K.AssignProcessToJobObject(j, ctypes.c_void_p(int(p._handle))); _proc.update(p=p, job=j)

            def gone():
                _check()
                if p.poll() is not None:
                    with open(log, encoding="utf-8", errors="replace") as g:
                        return trial.reason(g.read())[0]
            t = time.monotonic()
            while True:                                         # the engine itself
                if k := gone():
                    return {"failed": k}
                try:
                    _http(url + "/health", wait=2); break
                except (OSError, ValueError):
                    pass
                if time.monotonic() - t > 120:
                    return {"failed": "start"}
                time.sleep(0.1)
            try:
                _http(url + "/models/load", {"model": "tune"}, 30)
            except (OSError, ValueError):
                pass
            t, began = time.monotonic(), False
            while True:                                         # the model
                if k := gone():
                    return {"failed": k}
                try:
                    st = next((m.get("status") or {} for m in _http(url + "/models").get("data", []) if m.get("id") == "tune"), {})
                except (OSError, ValueError):
                    st = {}
                v = st.get("value"); began = began or v == "loading"
                if v == "loaded":
                    break
                if st.get("failed") or v == "failed" or began and v == "unloaded" or time.monotonic() - t > 900:
                    with open(log, encoding="utf-8", errors="replace") as g:
                        return {"failed": trial.reason(g.read())[0]}
                time.sleep(0.2)
            _, _, g = _ask(url, "Say hello in one short sentence.", 32)          # warms up, isn't counted
            if size is None:
                _, _, h = _ask(url, "Count from 1 to 40, separated by commas.", 160)
                return {"write": h.get("predicted_per_second") or g.get("predicted_per_second") or 10, "read": _ask(url, jobs(0, {"code": 2, "long": 60})["long"][0], 8)[2].get("prompt_per_second") or 200}
            out, todo = {}, list(jobs(r, size).items()); random.Random("%s %d" % (sorted(x.items()), r)).shuffle(todo)
            for kind, (q, ok, most) in todo:
                _check(); s, a, _ = _ask(url, q, most); _check(); out[kind] = [round(s, 2), bool(ok(a))]
            left = _free(cards) if cards else None
            return {"failed": "full"} if left is not None and left < FULL and not today else {"jobs": out}
        except (OSError, ValueError, KeyError) as er:
            _check()
            with open(log, encoding="utf-8", errors="replace") as g:
                return {"failed": trial.reason(g.read())[0] if p.poll() is not None else type(er).__name__}
        finally:
            _end()


# ---------------- better or not?
def judge(old, new, share, runs=None):
    """old, new = the runs of two settings, [{kind: [seconds, right]}]. -> (sooner by this share, may it win?, why not)"""
    runs = runs or ROUNDS
    if len(old) < runs or len(new) < runs:
        return 0.0, False, "too few runs"
    good = [k for k in KINDS if any(r[k][1] for r in old)]          # what today's setting never gets right says nothing about another one
    if len(good) < 2:
        return 0.0, False, "the model can't do these jobs, so nothing can be judged"
    if any(sum(r[k][1] for r in new) < sum(r[k][1] for r in old) for k in good):
        return 0.0, False, "wrong answers"
    mid = lambda rows, k: statistics.median(r[k][0] for r in rows)
    w = {k: share[k] / sum(share[q] for q in good) for k in good}
    total = lambda r: sum(w[k] * r[k][0] / mid(old, k) for k in good)          # each kind counts by how often it is done, not by how long it takes
    gain = 1 - statistics.median(map(total, new)) / statistics.median(map(total, old))
    if gain < GAIN:
        return gain, False, "not clearly sooner"
    if max(map(total, new)) >= min(map(total, old)):
        return gain, False, "the runs differ as much as the settings"
    late = [k for k in good if mid(new, k) > (1 + WORSE) * mid(old, k)]
    return gain, not late, "later in: " + ", ".join(late) if late else ""


def _name(ch):
    return ", ".join("%s=%s" % kv for kv in sorted(ch.items())) or "as now"


def _plus(x, ch):
    y = {**x, **ch}
    return {k: v for k, v in y.items() if v is not None}


def _compare(mid, engine, x, all_, key, size, share, tell):
    """Runs every setting of one stage, the present one included. all_[0] = the present one. -> the best change, or {}"""
    d = _of(mid); rows = d.get("rows") or {}
    get = lambda ch, r: rows.get("%s|%s|%d" % (key, _name(ch), r))
    out = set()
    for r in range(ROUNDS):
        todo = list(range(len(all_))); random.Random("%s%s%d" % (mid, key, r)).shuffle(todo)
        for i in todo:
            ch = all_[i]
            if i in out or get(ch, r):
                if (get(ch, r) or {}).get("failed"):
                    out.add(i)
                continue
            tell(key, r * len(all_) + todo.index(i) + 1, ROUNDS * len(all_))
            t0 = now(); got = one(engine, _plus(x, ch), r, size, i == 0); got["took"] = round(now() - t0, 1)
            _run["done"] = _run.get("done", 0) + 1; _run["spent"] = _run.get("spent", 0) + got["took"]
            rows["%s|%s|%d" % (key, _name(ch), r)] = got; _keep(mid, rows=rows)
            K.log("tune: %s, %s, round %d: %s -> %s" % (mid, key, r + 1, _name(ch), got.get("failed") or {k: v[0] if v[1] else "%s wrong" % v[0] for k, v in got["jobs"].items()}))
            if got.get("failed"):
                if i == 0:
                    raise RuntimeError("today's setting didn't run: " + got["failed"])
                out.add(i)
        if r == 0:                      # clearly behind in everything: not worth two more runs
            a = get(all_[0], 0)["jobs"]
            was = len(out); out |= {i for i in range(1, len(all_)) if i not in out and all(get(all_[i], 0)["jobs"][k][0] > DROP * a[k][0] for k in KINDS)}
            _run["less"] = _run.get("less", 0) + (len(out) - was) * (ROUNDS - 1)
    runs = lambda ch: [get(ch, r)["jobs"] for r in range(ROUNDS)]
    old, best = runs(all_[0]), (0.0, {})
    for i in range(1, len(all_)):
        if i not in out:
            g, ok, why = judge(old, runs(all_[i]), share)
            K.log("tune: %s, %s: %s is %+.0f%% -> %s" % (mid, key, _name(all_[i]), -100 * g, "better" if ok else why))
            if ok and g > best[0]:
                best = g, all_[i]
    return best


def _with(b):
    """", with the drafter DSpark": only when it lies in a file of its own."""
    return " with the drafter " + drafters.WORDS.get(b.get("spec-type", "").split(",")[0], "of its own") if b.get("model-draft") else ""


SAY = (("guessing", lambda a, b: ("guesses %s word part%s ahead" % (b["spec-draft-n-max"], "" if b["spec-draft-n-max"] == "1" else "s") + _with(b) if b.get("spec-type", "none") not in ("none", "ngram-mod") else "doesn't guess ahead any more") if (a.get("spec-type", "none").replace(",ngram-mod", "").replace("ngram-mod", "none"), a.get("spec-draft-n-max")) != (b.get("spec-type", "none").replace(",ngram-mod", "").replace("ngram-mod", "none"), b.get("spec-draft-n-max")) else ""),
       ("copying", lambda a, b: "copies parts that are in the chat already" if "ngram" in b.get("spec-type", "") and "ngram" not in a.get("spec-type", "") else ""),
       ("choosing", lambda a, b: "picks its words on the graphics card" if a.get("backend-sampling") != b.get("backend-sampling") else ""),
       ("reading", lambda a, b: "reads in %s pieces" % ("bigger" if int(b.get("ubatch-size", 512)) > int(a.get("ubatch-size", 512)) else "smaller") if a.get("ubatch-size", "512") != b.get("ubatch-size", "512") else ""),
       ("sharing", lambda a, b: "shares the work between your two cards differently" if a.get("tensor-split") != b.get("tensor-split") else ""))


def words(a, b):
    v = [w for _, f in SAY if (w := f(a, b))]
    return " and ".join([", ".join(v[:-1]), v[-1]] if len(v) > 1 else v) or "uses other settings"


# ---------------- into use, and back
def _put(mid, text, new):
    """Only this model's own part may differ. Else nothing is written."""
    if others(new, mid) != others(text, mid):
        raise RuntimeError("another model's part would change")
    if new != text:
        K.shelf._write(K.INI, new); K.shelf._reload(); K.SPILL_BASE.pop(mid, None)          # what is usual in the main memory is learned again


def use(mid, asked=False):
    """Writes the winner. First the note, then the list. Then it has to load and answer; else the old one comes back."""
    with _mx:
        d = _of(mid); ch = d.get("change")
        if not right(ch) or d.get("undo"):
            return False
        text = K.modes._text()
        if d.get("sig") != signature(text, mid):
            _keep(mid, state="old"); return False
        if by_hand(text, mid, ch) and not asked:
            _keep(mid, state="offer"); return False
        if mid in K.room._kept() or K.current_mode() in ("desk", "game"):          # its settings are smaller for the moment: later
            _keep(mid, state="ready"); return False
        new, undo = K.modes.make_small(text, {mid: {"set": ch}})
        _keep(mid, state="on", undo=undo.get(mid, {}), used=now()); _put(mid, text, new)
    K.log("tune: %s now uses %s" % (mid, _name(ch)))
    return True


def back(mid, why="asked"):
    with _mx:
        d = _of(mid)
        if not d.get("undo"):
            return False
        text = K.modes._text(); new, left = K.modes.give_back(text, {mid: d["undo"]})
        if left:
            return False          # the model isn't in the list right now; its way back stays
        _put(mid, text, new); _keep(mid, state="back" if why == "asked" else "failed", undo=None, why=why)
    K.log("tune: %s has its old settings again: %s" % (mid, why))
    return True


def crashed(model):
    """The engine lost this model. With a setting of ours in use, the old one comes back before anything else is tried. -> True: load it again"""
    if not model or not _of(model).get("undo") or not (K.nohelper.crashed(model, True)):
        return False
    ok = back(model, "it stopped with them")
    if ok:
        K.publish("notice", {"text": "%s stopped with the faster settings, so it has its old ones again." % K.names.label(model)})
    return ok


def _proved(mid):
    """Once in the person's own engine: does it load and answer?"""
    try:
        K.http("POST", K.ENGINE + "/models/load", {"model": mid}, timeout=30)
        t = time.monotonic()
        while time.monotonic() - t < 900:
            _check()
            st = next((m.get("status") or {} for m in json.loads(K.http("GET", K.ENGINE + "/models", timeout=5))["data"] if m["id"] == mid), {})
            if st.get("value") == "loaded":
                a = json.loads(K.http("POST", K.ENGINE + "/v1/chat/completions", {"model": mid, "messages": [{"role": "user", "content": "Say hello."}], "max_tokens": 16, "chat_template_kwargs": {"enable_thinking": False}}, timeout=120))
                return bool(a.get("choices"))
            if st.get("failed"):
                return False
            time.sleep(0.3)
    except Stop:
        raise
    except Exception as e:
        K.log("tune: first load with the new settings: " + type(e).__name__)
    return False


# ---------------- one model, from start to end
def _pc(text, mid, x):
    import gguf, rules, trial
    exe = K.places.get("engine_exe"); a = trial.about(exe, stop=_halt.is_set); _check()
    if not a["ok"]:
        raise RuntimeError("the engine doesn't answer")
    dev = {d["device"]: d.get("mb") or 0 for d in a["devices"]}
    use_ = [c.strip() for c in x.get("device", "").split(",") if c.strip() in dev]
    s = rules.shape(gguf.read(x["model"])); size = sum(os.path.getsize(f) for f in gguf.read(x["model"])["files"]) / 2 ** 20
    eyes = os.path.getsize(x["mmproj"]) / 2 ** 20 if x.get("mmproj") and os.path.exists(x["mmproj"]) else 0
    return {"cards": [{"device": c, "mb": dev[c]} for c in use_], "need": (size - s["table"] / 2 ** 20) * 1.05 + eyes + s["per_token"] * int(x.get("ctx-size") or 4096) / 2 ** 20 + 2000, "mtp": bool(s["helper"]), "switches": a["switches"], "drafters": _drafters(x)}


def tune(mid, asked=False, engine="llama.cpp"):
    """-> what came out, as a state."""
    text = K.modes._text(); sig = signature(text, mid); d = _of(mid)
    if d.get("sig") != sig:                                     # new here, or something about this PC is new
        undo = d.get("undo"); _keep(mid, sig=sig, rows={}, best={}, part=0, size=None, change=None, state="runs", why="", gain=0, stage=0, tries=0)
        if undo:                                                # what was measured before no longer counts: from the old settings on
            back(mid, "measured again"); _keep(mid, state="runs", why=""); text = K.modes._text()
    d = _of(mid); x = lines_of(text, mid)
    if d.get("undo"):
        return d["state"]
    if d.get("state") in ("same", "offer", "ready", "back", "failed", "no") and not asked:
        return d["state"]
    if d.get("state") in ("same", "back", "failed", "no"):      # "Tune now" starts from the beginning
        _keep(mid, rows={}, best={}, part=0, stage=0, change=None, tries=0)
    _keep(mid, state="runs"); d = _of(mid)
    pc = _pc(text, mid, x); share, seen = mix(); size = d.get("size"); _keep(mid, mix=share, seen=seen)
    if not size:
        g = one(engine, x, 0, None)
        if g.get("failed"):
            raise RuntimeError("today's setting didn't run: " + g["failed"])
        size = sizes(int(x.get("ctx-size") or 4096) // max(1, int(x.get("parallel") or 1)), g["write"], g["read"]); _keep(mid, size=size)
    stages = [*ENGINES[engine]["stages"](x, pc)]; best = dict(d.get("best") or {})

    def tell(what, n, of):
        _run.update(what=what, n=n, of=of)
    for i in range(int(d.get("stage") or 0), len(stages)):
        what, f = stages[i]; y = _plus(x, best); ways = [{**best, **c} for c in f(y) if right(c) and any(_is(k, y.get(k)) != _is(k, v) for k, v in c.items())]
        if ways:
            g, ch = _compare(mid, engine, x, [best, *ways], what, size, share, tell)
            if ch:
                best = ch; _keep(mid, part=round(1 - (1 - (_of(mid).get("part") or 0)) * (1 - g), 3))
        _keep(mid, best=best, stage=i + 1)
    ch = {k: v for k, v in best.items() if _is(k, x.get(k)) != _is(k, v)}
    if not ch:
        _keep(mid, state="same", when=now()); return "same"
    g, won = _compare(mid, engine, x, [{}, ch], "the last check", size, share, tell)          # once more, side by side: a lucky run doesn't count twice
    if not won:
        _keep(mid, state="same", when=now()); return "same"
    _older(text, mid); _keep(mid, change=ch, gain=round(g, 3), when=now(), say=words(x, _plus(x, ch)), state="ready")
    use(mid)
    return _of(mid)["state"]


def _can():
    """Every model this can be done for, used or not."""
    return [m["id"] for m in K.models() if not K.hardware.is_game(m) and not K.engines.owner_of(m["id"]) and (K.ini_sections().get(m["id"]) or {}).get("model") and m["status"] != "unknown"]


def candidates():
    """The ones that are measured by themselves: the usual model and those that were used, the most used one first."""
    n = {}
    try:
        for m, *_ in K.speed_lines():
            n[m] = n.get(m, 0) + 1
    except Exception:
        pass
    usual = K.settings()["default_model"]
    return sorted((m for m in _can() if m == usual or m in n), key=lambda m: (-n.get(m, 0), m != usual))


def run(asked=None):
    """asked = the model of a click, or "" for the most used one; None = by itself."""
    if _run:
        return
    by_click = asked is not None
    if needed(by_click):
        return
    _halt.clear(); _run.update(thread=threading.get_ident(), model="", n=0, of=0, what="", why="")
    put_back = []
    try:
        todo = [asked] if asked else candidates()
        text = K.modes._text()
        todo = [m for m in todo if by_click or _of(m).get("sig") != signature(text, m) or _of(m).get("state") in ("runs", "ready")][:1]
        if not todo:
            return
        mid = todo[0]; cards = set(map(K.hardware.index, K.model_cards(mid)))
        for m in K.models():
            if m["status"] in ("loaded", "loading") and cards & set(map(K.hardware.index, K.model_cards(m["id"]))):
                if K.hardware.is_game(m) or K.stuck.engine_says(m["id"]) != "idle":          # somebody else's, or at work
                    _run["why"] = "Goes on when %s is free" % K.names.label(m["id"]); return
                put_back.append(m["id"])
        if not by_click and not _told(mid):
            put_back = []; return
        for m in put_back:
            K.http("POST", K.ENGINE + "/models/unload", {"model": m}, timeout=120)
        t = time.monotonic()
        while _others() & set(put_back) and time.monotonic() - t < 30:
            time.sleep(0.2)
        if not by_click and any(int(float(g.get("util") or 0)) > 20 for g in K.gpus() if g.get("index") is not None and K.hardware.index(str(g["index"])) in cards):
            _run["why"] = "Goes on when the graphics card is free"; return
        _run["model"] = mid; threading.Thread(target=_watch, args=(by_click, _others()), daemon=True).start()
        K.log("tune: %s begins or goes on" % mid)
        st = tune(mid, by_click)
        if st == "on" and _of(mid).get("used", 0) > now() - 60:
            _halt.set(); _halt.clear()
            if not _proved(mid):
                back(mid, "it didn't start with them")
        d = _of(mid); name = K.names.label(mid)
        text = {"on": "%s now finishes about %d%% sooner: it %s." % (name, 100 * (d.get("gain") or 0), d.get("say")), "offer": "%s could finish about %d%% sooner. Its settings are your own, so KryoSuite only changes them if you say so." % (name, 100 * (d.get("gain") or 0)),
                "failed": "%s keeps its old settings: with the faster ones it didn't start." % name}.get(_of(mid)["state"])
        K.log("tune: %s: %s" % (mid, _of(mid)["state"]))
        if text or by_click:
            K.publish("notice", {"text": text or "%s is already as fast as KryoSuite can make it here." % name, "toast": True})
    except Stop as e:
        K.log("tune: stopped: %s" % e)
        _load_later(put_back, str(e)); put_back = []
    except Exception as e:
        K.log("tune: %s: %s" % (type(e).__name__, str(e)[:200]))
        if _run.get("model"):
            n = (_of(_run["model"]).get("tries") or 0) + 1          # it may only have been a bad moment: three tries
            _keep(_run["model"], state="no" if n >= 3 or by_click else "runs", tries=n, why=str(e)[:200] if isinstance(e, RuntimeError) else "something went wrong")
    finally:
        _halt.set(); _end(); last = _run.get("why"); _run.clear(); _last["why"] = last or ""
        _load_later(put_back, "")


_last = {"why": ""}


def _load_later(ids, why):
    """What was on the card before is there again when the person comes back. Not for a game, and not when an answer loads its own."""
    if not ids or "game" in why or "answer" in why or "off" in why:
        return
    try:
        if not _others() & set(ids) and not needed(True):
            K.http("POST", K.ENGINE + "/models/load", {"model": ids[0]}, timeout=30)
    except Exception as e:
        K.log("tune: loading %s again: %s" % (ids[0], type(e).__name__))


# ---------------- for the page
STATES = {"same": "No faster settings or drafter were found. The same model packed differently may still be faster: the page with its settings can look for that.", "back": "It has its old settings again.", "failed": "The faster settings didn't work here, so it keeps its old ones.", "runs": "Not finished yet. It goes on by itself.", "ready": "Faster settings are found and come into use when the model is free.", "old": "Something about this PC is new. It will be measured again."}


_beside = {}


def _drafts(mid):
    """For the page: the drafters on this PC that fit this model. Looked up again after half a minute."""
    if now() - (_beside.get(mid) or (0,))[0] > 30:
        try:
            _beside[mid] = (now(), [{k: r[k] for k in ("word", "mb", "sure", "why", "path")} | {"ours": drafters_net.ours(r["path"])} for r in _drafters(lines_of(K.modes._text(), mid))])
        except Exception as e:
            K.log("tune: drafters not looked up: " + type(e).__name__); _beside[mid] = (now(), [])
    return _beside[mid][1]


def view(focus=""):
    """focus = the model whose "Make it faster" was pressed: it stands first, used or not."""
    d, rows = _load(), []; l = candidates(); drafters_net.K = drafters.K = K
    if focus and (drafters_net.JOB.get("state") == "done") and not drafters_net.JOB.get("told"):
        drafters_net.JOB["told"] = True; _beside.clear()          # a new file has arrived: the list beside the model is read anew
    if focus and focus in _can():
        l = [focus, *[m for m in l if m != focus]]
    for m in l:
        x = (d.get("models") or {}).get(m) or {}; st = x.get("state"); p = round(100 * (x.get("gain") or 0))
        rows.append({"id": m, "mins": minutes(m) if tools() else 0, "label": K.names.label(m), "state": st or "new", "when": x.get("when"), "back": bool(x.get("undo")), "use": bool(x.get("change")) and not x.get("undo") and st in ("offer", "ready", "back"), "runs": _run.get("model") == m, "drafts": _drafts(m), "net": drafters_net.view(m) if m == focus else None, "now": lines_of(K.modes._text(), m).get("model-draft", ""), "mix": x.get("mix"), "seen": x.get("seen"), "known": (x.get("seen") or 0) >= KNOWN,
                     "text": ("Finishes about %d%% sooner: it %s." % (p, x.get("say")) if st == "on" else "Could finish about %d%% sooner: it %s. These settings are your own, so you decide." % (p, x.get("say")) if st == "offer" else "It couldn't be measured: %s." % x.get("why", "") if st == "no" else STATES.get(st, "Not measured yet."))})
    s = K.settings(); ask = tools() and s.get("tune_asked") is not True; first = next(iter(rows), {}).get("id")
    return {"pc": "|".join("%s %s" % (g.get("name"), g.get("total")) for g in K.gpus() or []), "ask": ask, "asked_for": K.names.label(first) if first else "", "mins": minutes(first) if first and tools() else 0, "cards": bool(K.gpus()), "later": s.get("self_tune", True) is not False, "left": left(), "there": tools(), "on": on(), "running": {k: _run.get(k) for k in ("model", "n", "of", "what")} if _run.get("model") else None, "wait": "" if _run else _last["why"] or (needed() or "" if on() else ""), "models": rows}


def _runs(mid):
    """How many runs the whole calibration of a model has, as far as it can be told without starting an engine."""
    x = lines_of(K.modes._text(), mid); cards = [c for c in x.get("device", "").split(",") if c.strip()]; every = type("All", (), {"__contains__": lambda s, k: True})()
    n = 1 + 2 * ROUNDS
    for what, f in llama_stages(x, {"cards": [{"device": c, "mb": 0} for c in cards], "need": 0, "mtp": "draft-mtp" in x.get("spec-type", "") or bool(_of(mid).get("mtp")), "switches": every, "drafters": _drafters(x)}):
        ways = [c for c in f(x) if right(c) and any(_is(k, x.get(k)) != _is(k, v) for k, v in c.items())]
        n += ROUNDS * (1 + len(ways)) if ways else 0
    return n + (2 * ROUNDS if len(cards) == 2 else 0)


def _each(mid):
    """Seconds one run takes here: measured if there are runs, else worked out from the file's size and the model's speed."""
    took = [r["took"] for r in (_of(mid).get("rows") or {}).values() if r.get("took") and not r.get("failed")]
    if took:
        return statistics.median(took)
    x = lines_of(K.modes._text(), mid)
    try:
        gb = os.path.getsize(x["model"]) / 1e9
    except (OSError, KeyError):
        gb = 10
    w = K.normal_speed(mid); w = float(w) if isinstance(w, (int, float)) else 0
    w = w or 30; z = sizes(int(x.get("ctx-size") or 4096), w, w * 15)
    return 5 + gb / 1.2 + 80 / w + z["code"] * 100 / w + z["long"] * 32 / (w * 15)          # start, reading the file from the drive, the three jobs


def minutes(mid):
    """About how long a calibration takes here, in minutes, rather too long than too short."""
    try:
        m = _runs(mid) * _each(mid) * 1.15 / 60
    except Exception as e:
        K.log("tune: no time worked out: " + type(e).__name__); return 0
    return max(5, int(-(-m // 5) * 5))


def left():
    """Minutes that are left of the calibration that runs, by the real speed so far. 0 = nothing runs."""
    m = _run.get("model")
    if not m:
        return 0
    n = _run.get("done", 0); each = _run["spent"] / n if n else _each(m)
    old = len(_of(m).get("rows") or {}) if n else 0
    return max(1, round(max(1, _runs(m) - max(n, old) - _run.get("less", 0)) * each / 60))


def _use_so_far(mid):
    """Skipped: what won a whole part already comes into use. It had to be sooner in every run, only the last check is missing."""
    d = _of(mid); best = {k: v for k, v in (d.get("best") or {}).items()}
    if not best or d.get("undo") or d.get("state") != "runs" or (d.get("part") or 0) < GAIN:
        return False
    text = K.modes._text(); x = lines_of(text, mid); ch = {k: v for k, v in best.items() if _is(k, x.get(k)) != _is(k, v)}
    if not ch or by_hand(text, mid, ch):
        return False
    _older(text, mid); _keep(mid, change=ch, gain=d["part"], when=now(), say=words(x, _plus(x, ch)), state="ready")
    return use(mid)


def act(b):
    """Only the person's own click gets here."""
    do, m = b.get("do"), str(b.get("model") or "")
    if not tools():
        return {"error": "This KryoSuite has no part for that."}
    if do == "now":
        if m and m not in _can():
            return {"error": "That model isn't in the list."}
        why = needed(True)
        if why:
            return {"error": why + "."}
        if not _run:
            _run_asked["m"] = m or (candidates() or [""])[0]; _go.set()
    elif do in ("net_look", "net_get", "net_stop", "net_remove"):          # drafters online
        drafters_net.K = K
        if m not in _can():
            return {"error": "That model isn't in the list."}
        why = drafters_net.look(m, lines_of(K.modes._text(), m).get("model") or "") if do == "net_look" else drafters_net.fetch(m, str(b.get("id") or "")) if do == "net_get" else drafters_net.stop() if do == "net_stop" else drafters_net.remove(str(b.get("id") or ""))
        _beside.pop(m, None)
        if why:
            return {"error": why}
    elif do == "shown":
        _shown.set()
    elif do == "not_now":
        _still["no"] = now() + PAUSE
        if _run:
            _run["why"] = "Goes on later, as you wished"; _halt.set(); _end()
    elif do == "skip":          # "Skip and start now"
        _run_asked.pop("m", None); m = _run.get("model"); who = _run.get("thread")
        if _run:
            _run["why"] = "Stopped"; _halt.set(); _end()
        t = now()
        while _run.get("thread") == who and who and now() - t < 10:
            time.sleep(.1)
        if m and not _run and not K.reply_streaming():
            _use_so_far(m)
    elif do == "stop":
        _run_asked.pop("m", None)
        if _run:
            _run["why"] = "Stopped"; _halt.set(); _end()
    elif do in ("back", "use"):
        if K.reply_streaming() or _run:
            return {"error": "Please wait until the answer or the measuring is finished."}
        if not (back(m) if do == "back" else use(m, True)):
            return {"error": "That isn't possible right now. Nothing was changed."}
    else:
        return {"error": "KryoSuite doesn't know this wish."}
    return view(str(b.get("focus") or ""))


_run_asked = {}


def _loop():
    while not K.state.get("quitting"):
        asked = _go.wait(EVERY); _go.clear()
        try:
            run(_run_asked.pop("m", "")) if asked else run()
        except Exception as e:
            K.log("tune: " + type(e).__name__)


def start(k, loop=True):
    global K
    K = k; _used["t"] = now()
    if loop and tools():
        try:
            _watch_screen()
        except (OSError, AttributeError) as e:
            K.log("tune: the screen going off isn't noticed here: " + type(e).__name__)
        threading.Thread(target=_loop, daemon=True).start()
