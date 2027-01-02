# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# engines.py - the engine layer as plug-ins.
# Every engine KryoSuite can talk to is described in AI\KryoSuite\config\engines.json, not in code:
#   - "router": a llama.cpp router (many presets in a models.ini, loads/unloads on demand)
#   - "single": any server with the standard OpenAI-style chat API, started by its own script on its own port
#               (Mistral Nano on chonk.cpp today; Basalt / Strata / vLLM / anything tomorrow)
# Adding an engine = adding an entry. home_server.py asks this module: which engine serves model X, is it up,
# start it, stop the ones that would fight it for a graphics card.
import contextlib, json, os, subprocess, threading, time, urllib.error, urllib.request
import places
import safe_json

CONFIG = places.at("KryoSuite", "config", "engines.json")
NOWIN = 0x08000000
_LOCKS = {}
STARTING = {}
CLOSED = lambda: False          # home_server says whether Kill everything still counts

DEFAULT = {
    "_readme": "Engines KryoSuite can use. kind=router (llama.cpp router + presets file) or single (one OpenAI-compatible server "
               "started by a script). cards: which graphics cards it uses (@CARDS@). Models listed under a "
               "single engine appear in the model picker. stop_match: regex on the server's command line, used to stop it - only together with its own port (url) and its own folder or start script.",
    "router": {"kind": "router", "url": places.url("engine"), "presets": places.at("stack", "models.ini"), "default": True},
    "nano": {"kind": "single", "url": places.url("nano"), "start": places.at("stack", "nano", "Start-Nano.ps1"),
             "process": "llama-server.exe", "stop_match": r"--alias\s+smart-nano\b", "cards": ["CUDA0"],
             "free_cards_on_start": True, "start_timeout": 300, "log": places.at("logs", "nano-engine.log"),
             "name": "Mistral 5 Nano engine (chonk.cpp)",
             "models": {"smart-nano": {"ctx": 131072, "vision": True, "device": "CUDA0", "output": 32768}}},
}
if not places.mine:
    DEFAULT.pop("nano")


def load():
    cfg = safe_json.read(CONFIG, None, lambda d: isinstance(d, dict))
    if not cfg:
        busy = safe_json.held(CONFIG)
        import hardware
        cfg = dict(DEFAULT, _readme=DEFAULT["_readme"].replace("@CARDS@", hardware.device_list()))
        try:
            if busy:
                raise safe_json.InUse(CONFIG)
            os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
            with open(CONFIG, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh, indent=1)
        except Exception:
            pass
    import ownengine
    return ownengine.sizes({k: v for k, v in cfg.items() if not k.startswith("_") and isinstance(v, dict) and v.get("enabled", True)})


def router():
    """(id, cfg) of the default router engine."""
    for k, v in load().items():
        if v.get("kind") == "router" and v.get("default", True):
            return k, v
    return "router", DEFAULT["router"]


def singles():
    return {k: v for k, v in load().items() if v.get("kind") == "single"}


def owner_of(model):
    """(engine_id, cfg) of the single engine that serves this model, or None (= router)."""
    for k, v in singles().items():
        if model in (v.get("models") or {}):
            return k, v
    return None


def single_models():
    """[(model_id, engine_id, engine_cfg, model_cfg)] for the picker."""
    out = []
    for k, v in singles().items():
        if v.get("start") and not os.path.exists(v["start"]):
            continue
        for mid, mc in (v.get("models") or {}).items():
            out.append((mid, k, v, mc or {}))
    return out


_STATE_CACHE = {}


def port_open(url, wait=0.1):
    """Raises OSError if nothing listens there. A local port answers in under 1 ms; Windows takes 2 s to report a closed one."""
    import socket
    from urllib.parse import urlparse
    u = urlparse(url)
    socket.create_connection((u.hostname or "127.0.0.1", u.port or 80), timeout=wait).close()


def state(eid, cfg=None):
    """ fix: on Windows a connect to a closed local port takes ~2 s to fail, and /api/status asked twice per call,
    so every status check took 4 s and the page's requests piled up (gallery, search, graphics-card list looked broken).
    Now: a 0.3 s port check first, and the answer is cached briefly."""
    import time as _t
    cfg = cfg or load().get(eid) or {}
    hit = _STATE_CACHE.get(eid)
    if hit and _t.time() - hit[0] < (1.5 if hit[1] != "unloaded" else 5) and not STARTING.get(eid):
        return hit[1]
    try:
        port_open(cfg["url"])
    except Exception:
        st = "loading" if STARTING.get(eid) else "unloaded"
        _STATE_CACHE[eid] = (_t.time(), st)
        return st
    st = _state_http(eid, cfg)
    _STATE_CACHE[eid] = (_t.time(), st)
    return st


def _state_http(eid, cfg):
    try:
        with urllib.request.urlopen(cfg["url"].rstrip("/") + cfg.get("health", "/health"), timeout=2) as r:
            return "loaded" if r.status == 200 else "loading"
    except urllib.error.HTTPError as e:
        return "loading" if e.code == 503 else "unloaded"
    except Exception:
        return "loading" if STARTING.get(eid) else "unloaded"


def sheet(cfg):
    """How this engine starts: the .json beside its start script (program, args, env, log, when_free). None = there is none, then the script starts it.."""
    start = cfg.get("start") or ""
    d = safe_json.read(os.path.splitext(start)[0] + ".json", None, lambda d: isinstance(d, dict)) if start else None
    return d if d and isinstance(d.get("program"), str) and isinstance(d.get("args"), list) else None


def _free(card):
    """Free memory of this card in MB, 0 = not known."""
    import gpu_info
    return next((int(g.get("free") or 0) for g in gpu_info.cards() or [] if g["index"] == str(card)), 0)


def _line(log, text):
    with open(log, "ab") as f:
        f.write((time.strftime("%Y-%m-%dT%H:%M:%S ") + text + "\n").encode("utf-8"))


def direct(s):
    """Starts the engine as its own program, under its own name, with its own log. It has no window because it is a program without one; Task Manager shows it like any other."""
    prog, args, env, log, w = s["program"], [str(a) for a in s["args"]], dict(s.get("env") or {}), s["log"], s.get("when_free")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    if w:
        free = _free(w.get("card", 0)); more = free >= w["mb"] and os.path.isfile(w["program"])
        if more:
            prog = w["program"]; env.update(w.get("env") or {}); args += [str(a) for a in w.get("args") or []]
        _line(log, "free on the card: %d MB, faster settings: %s" % (free, more))
    _line(log, "START %s %s" % (prog, " ".join(args)))
    with open(log, "ab") as f:
        p = subprocess.Popen([prog, *args], env={**os.environ, **{k: str(v) for k, v in env.items()}}, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN)

    def over():
        code = p.wait()
        try:
            _line(log, "EXIT code %d" % code)
        except OSError:
            pass
    threading.Thread(target=over, daemon=True).start()
    return p


def ours(cfg, log=None):
    """The programs of this engine: right program, right words in its command line, OUR port, and from our folder or named in our own start script. The same engine of another KryoSuite, or one the person started, is never touched."""
    import re, psutil
    from urllib.parse import urlparse
    port, out = urlparse(cfg.get("url") or "").port, []
    start = cfg.get("start") or ""
    try:
        with open(start, encoding="utf-8-sig", errors="replace") as f:
            script = os.path.normcase(f.read())
    except OSError:
        script = ""
    own_sheet = sheet(cfg)
    if own_sheet:
        script += "\n" + os.path.normcase("\n".join([own_sheet["program"], (own_sheet.get("when_free") or {}).get("program") or "", *own_sheet["args"]]))
    own = os.path.normcase(os.path.dirname(os.path.abspath(start))) + os.sep if start else None

    def from_us(x):
        x = os.path.normcase(os.path.normpath(x)) if os.path.isabs(x) else ""
        return bool(x) and (own is not None and x.startswith(own) or re.search(re.escape(x) + r"(?![\w.\\-])", script) is not None)
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower() != cfg.get("process", "llama-server.exe").lower():
                continue
            c = p.cmdline()
            said = next((b for a, b in zip(c, c[1:]) if a == "--port"), None) or next((a[7:] for a in c if a.startswith("--port=")), None)
            if port and re.search(cfg["stop_match"], " ".join(c), re.I) and (said == str(port) if said else p in places.listeners(port)):
                if any(from_us(x) for x in [p.exe()] + c[1:]):
                    out.append(p)
                elif log:
                    log("an engine like ours has our port, but it isn't from our folder, so it stays")
        except (psutil.Error, OSError, re.error):
            continue
    return out


def stop(eid, cfg=None, log=print):
    cfg = cfg or load().get(eid) or {}
    if cfg.get("stop"):  # engine ships its own stop script
        import runner
        runner.quiet(["powershell", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File", cfg["stop"]], timeout=120, creationflags=NOWIN)
        log("engine %s stopped (script)" % eid)
        time.sleep(3)
        return
    if not cfg.get("stop_match"):
        return
    import psutil
    gone = 0
    for p in ours(cfg, log):
        try:
            p.kill()             # psutil makes sure it is still the same program
            gone += 1
        except psutil.Error:
            pass
    if gone:
        log("engine %s stopped" % eid)
        time.sleep(3)  # let the card memory free up


def end_all(router=True, log=print):
    """Kill everything and Exit: ends every engine of KryoSuite with all it started, then looks whether it is really gone. -> (ended, still there), by name.
    router=False: the shared engine of the first install stays. An engine of somebody else, or of another KryoSuite, is never touched."""
    import psutil
    from urllib.parse import urlparse
    ended, left = [], []
    for eid, cfg in load().items():
        shared = cfg.get("kind") == "router"
        if shared and not router:
            continue
        name = "AI engine" if shared else cfg.get("name", eid)

        def mine():
            if not shared:
                return ours(cfg) if cfg.get("stop_match") else []
            out = []
            for p in places.listeners(urlparse(cfg.get("url") or "").port):
                try:
                    if places.our_engine(p):
                        out.append(p)
                except psutil.Error:
                    pass
            return out
        try:
            found = mine()
            if not found:
                continue
            tree = []
            for p in found:
                try:
                    tree += [p] + p.children(recursive=True)
                except psutil.Error:
                    pass
            for p in tree:
                try:
                    p.kill()
                except psutil.Error:
                    pass
            psutil.wait_procs(tree, timeout=8)
            (left if mine() else ended).append(name)
        except Exception as e:
            log("KILL: %s: %s" % (name, type(e).__name__)); left.append(name)
        _STATE_CACHE.pop(eid, None)
    return ended, left


def start(eid, cfg=None, notify=None, free_cards=None, gpu_used=None, log=print):
    """Start a single engine and wait until it answers. With a setting it doesn't start with, the last set that worked comes back by itself."""
    import ownengine
    try:
        _start(eid, cfg, notify, free_cards, gpu_used, log)
    except RuntimeError as e:
        if CLOSED() or isinstance(e, StillLoading) or not ownengine.back(eid):          # slow isn't wrong: a big file from a busy drive took 270 s
            raise
        log("engine %s: not with the changed settings, the ones from before are back" % eid)
        if notify:
            notify("It didn\u2019t start with the changed settings. Starting it with the ones from before...")
        _start(eid, None, notify, free_cards, gpu_used, log)
    else:
        ownengine.works(eid)


class _There:
    """A program that was running before we looked, asked the same way as one we started."""
    def __init__(self, p):
        self.p = p

    def poll(self):
        return None if self.p.is_running() else 0


class StillLoading(RuntimeError):
    """The time is over, but the program is there and goes on loading."""


def _start(eid, cfg=None, notify=None, free_cards=None, gpu_used=None, log=print):
    """free_cards(cards) unloads router models on those cards first."""
    if CLOSED():
        raise RuntimeError("Kill everything was pressed, so nothing starts by itself.")
    cfg = cfg or load().get(eid) or {}
    lock = _LOCKS.setdefault(eid, threading.Lock())
    with lock:
        if state(eid, cfg) == "loaded":
            return
        there = ours(cfg) if cfg.get("stop_match") else []          # it is loading already (the last one who asked ran out of time): wait for it, never a second one beside it
        if cfg.get("free_cards_on_start") and free_cards and not there:
            try:
                free_cards(cfg.get("cards") or [])
            except Exception:
                pass
        if notify:
            notify("Loading %s - about a minute the first time..." % cfg.get("name", eid))
        STARTING[eid] = time.time()
        try:
            if gpu_used and not there:
                for _ in range(15):  # wait for the card memory to actually free up
                    if all((gpu_used(c) or 0) < 4000 for c in cfg.get("cards") or []):
                        break
                    time.sleep(1)
            import ownengine
            s, p = None if there else ownengine.dress(eid, sheet(cfg)), None
            if there:
                p = _There(there[0])
            elif s:
                try:
                    p = direct(s)
                except OSError as e:
                    raise RuntimeError("%s did not start: Windows said no (%s)" % (cfg.get("name", eid), getattr(e, "winerror", None) or type(e).__name__))
            else:
                subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-WindowStyle", "Hidden", "-File", cfg["start"]], creationflags=NOWIN)
            log("engine %s %s" % (eid, "is loading already" if there else "starting"))
            for _ in range(int(cfg.get("start_timeout", 300)) // 2):
                time.sleep(2)
                if state(eid, cfg) == "loaded":
                    return
                if p and p.poll() is not None:      # it has ended already: say so now, not after five minutes
                    break
        finally:
            STARTING.pop(eid, None)
        if p and p.poll() is None:
            raise StillLoading("%s is still loading after %d minutes. It goes on by itself; ask again in a moment." % (cfg.get("name", eid), max(1, round(int(cfg.get("start_timeout", 300)) / 60))))
        raise RuntimeError("%s did not start - see %s" % (cfg.get("name", eid), cfg.get("log", "its log")))


# ---- one card, taking turns: the voice maker and an engine of its own (Nano) both want the same card.
# An answer being written is never cut off, and neither is a piece of speech. Whoever asks next waits for that, then has the card.
VOICE = places.url("voice")
_TURN = threading.Condition()
WRITING = {}   # card -> answers being written there right now
LENT = {}      # card -> a mark for the last time the voice maker got it


def voice_leaves(stop=None, tell=None, asked=True):
    """The voice maker finishes the piece it is on and gives the card back. False = Stop was pressed meanwhile."""
    import stuck
    wait = stuck.Waiting("a voice that is being made")
    while not (stop and stop()):
        if not places.tool("voice"):
            return True
        try:
            port_open(VOICE)
            req = urllib.request.Request(VOICE + "/api/free", data=json.dumps({"wait": 1, "asked": asked}).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                if json.loads(r.read()).get("free", True):
                    return True
        except Exception:   # not running, or from before this change (it then leaves by itself within 5 seconds)
            return True
        if tell:
            tell("One thing at a time: a voice is being made. Your answer starts by itself right after.")
            tell = None
        wait()
        time.sleep(0.2)
    return False


@contextlib.contextmanager
def writing(cards, stop=None, tell=None):
    """Around every answer. Gives False when Stop was pressed while waiting for the voice maker."""
    cards, go = set(cards or []), False
    while not go:
        with _TURN:
            lent = {c: LENT[c] for c in cards if c in LENT}
            if not lent:
                for c in cards:
                    WRITING[c] = WRITING.get(c, 0) + 1
                go = True
                break
        if not voice_leaves(stop, tell):
            break
        with _TURN:
            for c, n in lent.items():
                if LENT.get(c) is n:   # not lent again meanwhile
                    del LENT[c]
    try:
        yield go
    finally:
        if go:
            with _TURN:
                for c in cards:
                    WRITING[c] -= 1


def _answering(cfg):
    """Is this engine writing for anybody (Claude Code and OpenCode ask it directly)?"""
    try:
        with urllib.request.urlopen(cfg["url"].rstrip("/") + "/slots", timeout=5) as r:
            return any(s.get("is_processing") for s in json.loads(r.read()))
    except urllib.error.HTTPError as e:
        return e.code == 503   # still loading; any other code: this engine can't tell
    except Exception:
        return True


def take(card, wait=20, lend=True, log=print):
    """Somebody else needs this card. True once no answer is being written on it and an engine of its own there is switched off
    (it comes back by itself with the next question). False = not yet, ask again."""
    end = time.time() + wait
    while True:
        with _TURN:
            up = conflicts([card])
            if not (WRITING.get(card) and (lend or up)) and not any(STARTING.get(k) or _answering(v) for k, v in up):
                for k, v in up:
                    stop(k, v, log=log)
                    _STATE_CACHE.pop(k, None)
                if all(state(k, v) == "unloaded" for k, v in up):
                    if lend:
                        LENT[card] = object()
                    return True
        if time.time() >= end:
            return False
        time.sleep(0.3)


def conflicts(cards):
    """Single engines that are running and use any of these cards."""
    out = []
    for k, v in singles().items():
        if set(v.get("cards") or []) & set(cards or []) and state(k, v) != "unloaded":
            out.append((k, v))
    return out


def opencode_providers():
    """OpenCode provider config for every single engine, so OpenCode can use any of them."""
    prov = {}
    for k, v in singles().items():
        ms = {}
        for mid, mc in (v.get("models") or {}).items():
            mc = mc or {}
            ms[mid] = {"name": mc.get("label", mid), "capabilities": {"tools": True, "input": ["text", "image"] if mc.get("vision") else ["text"], "output": ["text"], "temperature": True},
                       "compatibility": {"reasoningField": "reasoning_content"}, "limit": {"context": int(mc.get("ctx", 32768)), "output": int(mc.get("output", 32768))}}
        prov[k] = {"name": v.get("name", k) + " (this PC)", "package": "@opencode/ai/providers/openai-compatible",
                   "settings": {"baseURL": v["url"].rstrip("/") + "/v1", "apiKey": "local", "timeout": False}, "models": ms}
    return {"providers": prov} if prov else {}
