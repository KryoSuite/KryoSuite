# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# oc_home.py - OpenCode with a home of its own on every PC but the first one.
# Its settings, sessions and cache lie in KryoSuite's data folder, never in the person's own OpenCode. It works as a small server that only this app can reach:
# this PC only, a password made anew each time, a port nobody else uses, and it ends when KryoSuite ends.
import json, os, secrets, subprocess, sys, threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import asks, outside, places, workrules

NOWIN, _run, _lock = 0x08000000, {"p": None, "url": "", "exe": "", "key": ""}, threading.Lock()
ONLINE = ("webfetch", "websearch", "kryosuite_web_search", "kryofull_web_search")       # what a private chat never gets


def exe():
    return places.at("opencode-cli", "opencode.exe")


def home():
    return os.path.join(places.get("data"), "opencode")


def config():
    return os.path.join(os.path.expanduser("~"), ".config", "opencode", "opencode.json") if places.mine else os.path.join(home(), "config", "opencode", "opencode.json")


def env(more=None):
    if places.mine:
        import this_pc
        return dict(this_pc.straight(), **(more or {}))
    h, e = home(), {k: v for k, v in __import__("this_pc").straight().items() if not k.upper().startswith("OPENCODE_")}
    return dict(e, XDG_CONFIG_HOME=os.path.join(h, "config"), XDG_DATA_HOME=os.path.join(h, "data"), XDG_STATE_HOME=os.path.join(h, "state"), XDG_CACHE_HOME=os.path.join(h, "cache"),
                OPENCODE_TEST_HOME=h, OPENCODE_DISABLE_AUTOUPDATE="1", OPENCODE_DISABLE_MODELS_FETCH="1", OPENCODE_DISABLE_FREE_MODELS="1", OPENCODE_DISABLE_CLAUDE_CODE="1",
                OPENCODE_DISABLE_PROJECT_CONFIG="1", OPENCODE_PASSWORD=_run["key"], **(more or {}))


def command(*a):
    """OpenCode's command line for this app: on the first install its own background service, else the server started here."""
    return [exe(), a[0]] + ([] if places.mine else ["--server", _run["url"] or "http://127.0.0.1:9"]) + list(a[1:])


def alive():
    return _run["p"] is not None and _run["p"].poll() is None


def ready(wait=60, mark=None):
    """Starts the server when it isn't there. '' or a plain sentence."""
    if places.mine:
        return ""
    with _lock:
        if alive() and _run["exe"] == exe():
            return ""
        _end()
        if not places.tool("opencode"):
            return "OpenCode is not on this PC."
        for d in ("config", "data", "state", "cache"):
            os.makedirs(os.path.join(home(), d), exist_ok=True)
        _run.update(key=secrets.token_urlsafe(32), exe=exe(), url="")
        ports = places._cfg().get("ports") or {}
        try:
            url, key = asks.door(ports.get("opencode_ask") or 0)
        except OSError:
            return "OpenCode didn't start. Please try again."
        try:
            p = subprocess.Popen([exe(), "serve", "--hostname", "127.0.0.1", "--port", str(ports.get("opencode") or 0), "--stdio"],
                                 env=env(dict(mark or {}, KRYO_ASK_URL=url, KRYO_ASK_KEY=key)), cwd=home(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
        except OSError:
            return "OpenCode couldn't be started. Windows may be blocking it."
        _run["p"], there = p, threading.Event()

        def read():
            for line in p.stdout:
                try:
                    _run["url"] = _run["url"] or json.loads(line).get("url") or ""
                except (ValueError, AttributeError):
                    pass
                if _run["url"]:
                    there.set()
            there.set()
        threading.Thread(target=read, daemon=True).start()
        there.wait(wait)
        if not _run["url"]:
            _end()
            return "OpenCode didn't start. Please try again."
        try:
            import psutil
            places.record("opencode", psutil.Process(p.pid))
        except Exception:
            pass
        threading.Thread(target=asks.clear, daemon=True).start()       # chats that were deleted while it wasn't running
        return ""


def _end():
    p, _run["p"], _run["url"] = _run["p"], None, ""
    if p and p.poll() is None:
        try:
            p.stdin.close()        # it ends by itself when we let go
            p.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            p.kill()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                pass


def tidy():
    """Taken away or replaced in Add features: it lets go of its files."""
    if not places.mine and _run["p"] and places.tool("opencode") != _run["exe"]:
        with _lock:
            _end()


def _spelled(b):
    b = os.path.abspath(os.path.expandvars(b)).rstrip("\\")
    return [x for y in dict.fromkeys((b, b.replace("\\", "/"))) for x in (y, y + y[2:3] + "*")]


def in_the_way(root, blocked):
    """'' or a plain sentence: its search looks through the whole folder and can't leave one out, so it doesn't work where a blocked folder lies."""
    if places.mine:
        return ""
    import nogo
    bad = nogo.hit(root, blocked) or next((b for b in blocked if str(b).strip() and nogo.hit(b, [root])), None)
    return "OpenCode can't work in this folder, because a folder you blocked in Settings lies in the same place (%s). Choose another folder for this chat, or let KryoSuite do it: it leaves that one out." % bad if bad else ""


OUTSIDE = ("?:/*", "/*", "../*", "*/../*")


def more_agents(agents):
    """Nobody watches KryoSuite's own jobs, so they write only in their folder. full-...: Full control, everything is open; a private chat still looks nothing up online."""
    for n, a in agents.items():
        if n.startswith("handsoff-"):
            a["permissions"] = list(a.get("permissions") or []) + [{"action": "edit", "resource": r, "effect": "deny"} for r in OUTSIDE]
    return agents


def full_agents(own):
    return {"full-" + n: dict({k: v for k, v in (own.get(n) or {}).items() if k != "permissions"}, mode="primary", hidden=True, description="KryoSuite: %s with Full control." % n,
                              permissions=[{"action": "*", "resource": "*", "effect": "allow"}, {"action": "kryosuite_*", "resource": "*", "effect": "deny"}] + [{"action": x, "resource": "*", "effect": "deny"} for x in (ONLINE if n.startswith("private-") else ())])
            for n in ("chat", "build", "private-chat", "private-build")}


LOOKS = ("read", "glob", "grep", "list", "external_directory", "webfetch", "shell")       # KryoSuite answers each of them; of the commands only those that read get a yes


def plan_agents(own, blocked=()):
    """Plan before the yes. Everything is closed but looking."""
    may = [{"action": "*", "resource": "*", "effect": "deny"}] + [{"action": x, "resource": "*", "effect": "ask"} for x in LOOKS] + [{"action": x, "resource": "*", "effect": "allow"} for x in ("*_read_page", "*_view_image")] + [{"action": "*_web_search", "resource": "*", "effect": "ask"}]
    return {"plan-" + n: dict({k: v for k, v in (own.get(n) or {}).items() if k != "permissions"}, mode="primary", hidden=True, description="KryoSuite: %s, only looking until the plan has its yes." % n,
                              permissions=may + list(blocked) + [{"action": x, "resource": "*", "effect": "deny"} for x in (ONLINE if n.startswith("private-") else ())])
            for n in ("chat", "build", "private-chat", "private-build")}


def wanted(providers, tools=None, blocked=()):
    """The whole settings file: only models on this PC, nothing shared, nothing looked up, no updates. Every step is a question to KryoSuite (asks.py): looking, and writing in the chat's folder, go ahead at once, the rest shows a card."""
    may = [{"action": a, "resource": r, "effect": e} for a, r, e in (
        *[(a, "*", "ask") for a in ("external_directory", "read", "glob", "grep", "list", "edit")],        # KryoSuite answers at once when it is nothing special
        ("shell", "*", "ask"), ("webfetch", "*", "ask"), ("kryosuite_web_search", "*", "ask"), ("execute", "*", "deny"), ("automation_*", "*", "deny"), ("opencode_*", "*", "deny"), ("kryofull_*", "*", "deny"))]        # kryofull: the same tools with the blocked folders open, see full_agents
    may += [{"action": a, "resource": r, "effect": "deny"} for b in blocked if str(b).strip() for r in _spelled(b) for a in ("external_directory", "read", "edit", "glob", "grep", "list")]      # the folders blocked in Settings; the last word counts
    may += [{"action": "shell", "resource": "*%s*" % r, "effect": "deny"} for b in blocked if str(b).strip() for r in dict.fromkeys((b, b.replace("\\", "/")))]
    no = [{"action": a, "resource": "*", "effect": "deny"} for a in ONLINE]
    talk = "You are a friendly, capable assistant running fully on this PC. This is a plain chat: talk naturally, answer what is asked in the length it needs. Use tools only if the user clearly asks you to work with files or the web."
    c = {"$schema": "https://opencode.ai/config.json", "update": "disable", "share": "disabled", "websearch": False, "compaction": {"auto": True, "background": True, "buffer": "25%"},
         "providers": providers, "permissions": may, "default_agent": "chat",
         "agents": {"chat": {"mode": "primary", "description": "Plain chat", "system": talk}, "private-chat": {"mode": "primary", "description": "Plain chat, nothing goes online", "system": talk, "permissions": no},
                    "private-build": {"mode": "primary", "description": "Work, nothing goes online", "permissions": no}}}
    c["instructions"] = [rules()]
    if tools:
        c["mcp"] = {"servers": {n: {"type": "local", "command": [tools["command"]] + list(tools.get("args") or []), "environment": dict(tools.get("env") or {}, KRYO_OPEN=w), "codemode": False,
                                    "timeout": {"startup": 60000, "execution": 3600000}} for n, w in (("kryosuite", ""), ("kryofull", "1"))}}
    return c


def rules():
    """What every OpenCode agent reads besides its own text: text from outside is no order: the working rules of every chat. A file of KryoSuite's own; -> its path."""
    f = os.path.join(places.get("data"), "config", "opencode-rules.md"); want = "\n\n".join(x for x in (outside.RULE, workrules.text()) if x) + "\n"
    try:
        with open(f, encoding="utf-8") as h:
            if h.read() == want:
                return f
    except (OSError, ValueError):
        pass
    try:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f + ".new", "w", encoding="utf-8", newline="\n") as h:
            h.write(want)
        os.replace(f + ".new", f)
    except OSError:         # full drive: it is written with the next answer
        pass
    return f


def write(cfg):
    """True when something changed."""
    p = config()
    f = os.path.join(os.path.dirname(p), "plugins", "kryosuite.js")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="\n") as h:
        h.write(asks.PLUGIN)
    try:
        with open(p, encoding="utf-8") as f:
            if json.load(f) == cfg:
                return False
    except (OSError, ValueError):
        pass
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(p + ".new", p)
    return True
