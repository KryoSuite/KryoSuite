# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# pc_run.py - starts PC control (windows-mcp, MIT, unchanged) with the Python "Add features" brought:
#   python -I -B pc_run.py <its folder> <own folder> [arguments of windows-mcp]        python -I -B pc_run.py <its folder> <own folder> --try <file>
#   python -I -B pc_run.py --here [arguments of windows-mcp]        the first install: windows-mcp is already in this Python, only the last look is added
# Its reporter to the maker is not among the files that were fetched, and it is switched off here as well. Settings and notes lie in KryoSuite's data,
# not in the person's own .windows-mcp. Instead of the GPL library fuzzywuzzy it gets thefuzz (MIT), the same makers' newer one with the same words.
import json, os, subprocess, sys

HERE = sys.argv[1:2] == ["--here"]
PART, OWN = ("", "") if HERE else (os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
OFF = {"ANONYMIZED_TELEMETRY": "false", "POSTHOG_API_KEY": "", "POSTHOG_HOST": "http://127.0.0.1:9", "DO_NOT_TRACK": "1", "FASTMCP_CHECK_FOR_UPDATES": "off", "FASTMCP_SHOW_SERVER_BANNER": "false", "OTEL_SDK_DISABLED": "true"}


def ready():
    os.environ.update(OFF)
    for k in [k for k in os.environ if k.startswith("WINDOWS_MCP_")]:
        del os.environ[k]
    import site
    site.addsitedir(PART)                              # pywin32's folders
    gen = os.path.join(OWN, "comtypes")
    os.makedirs(gen, exist_ok=True)
    import comtypes, types
    m = types.ModuleType("comtypes.gen")               # it writes small helper files: into our own folder, never into its part
    m.__path__ = [gen]
    sys.modules["comtypes.gen"] = comtypes.gen = m
    import comtypes.client
    comtypes.client.gen_dir = gen
    import thefuzz, thefuzz.process
    sys.modules["fuzzywuzzy"], sys.modules["fuzzywuzzy.process"] = thefuzz, thefuzz.process
    sys.modules["posthog"] = None                      # an import of it fails, whoever asks
    home = os.environ.get("USERPROFILE")
    os.environ["USERPROFILE"] = OWN
    try:
        import windows_mcp.infrastructure.config       # it notes ~/.windows-mcp once, here
    finally:
        if home is None:
            del os.environ["USERPROFILE"]
        else:
            os.environ["USERPROFILE"] = home


def guard():
    """The last look, at the very moment of a click or a key: never in KryoSuite's own window, a window for commands, or one for passwords and permissions.
    What kind of chat it is comes along with each step (pc_rules.RULE): Full control goes through, and where nobody is watching the person's browser and Windows' settings stay shut, too."""
    import contextvars, functools, importlib.util
    spec = importlib.util.spec_from_file_location("pc_rules", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pc_rules.py"))       # only this one file: other names of KryoSuite must not hide those of the parts
    pc_rules = sys.modules["pc_rules"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pc_rules)
    now = contextvars.ContextVar("kryo_how", default="ask")
    import windows_mcp.tools as tools
    from fastmcp.server.middleware import Middleware

    class Rule(Middleware):
        async def on_call_tool(self, context, call_next):
            a = context.message.arguments
            r = a.pop(pc_rules.RULE, None) if isinstance(a, dict) else None
            mode = "ask"
            if isinstance(r, list) and len(r) == 3:
                mode, pc_rules.COMPANION, pc_rules.OWN = r
            t = now.set(mode)
            try:
                return await call_next(context)
            finally:
                now.reset(t)
    register = tools.register_all

    def register_all(mcp, *a, **k):
        mcp.add_middleware(Rule())
        return register(mcp, *a, **k)
    tools.register_all = register_all
    from windows_mcp.desktop import service
    Desktop, uia = service.Desktop, service.uia

    def spots(name, a):
        if name in ("click", "type", "move"):
            return [a["loc"]]
        if name in ("multi_select", "multi_edit"):
            return a.get("locs") or []
        if name == "drag":
            return [a["loc"], a.get("from_loc") or uia.GetCursorPos()]
        return [a["loc"]] if a.get("loc") else [(None, None)]          # scroll, shortcut: the window in front

    def secret(self, x, y):
        try:
            c = uia.GetFocusedControl() if x is None else uia.ControlFromPoint(int(x), int(y))
            return bool(c is not None and self._is_password(c))
        except Exception:
            return False

    def held(name, first):
        import inspect
        sign = inspect.signature(first)

        @functools.wraps(first)
        def go(self, *a, **k):
            full = sign.bind(self, *a, **k)
            full.apply_defaults()
            for s in spots(name, full.arguments) if now.get() != "free" else []:
                x, y = s[0], s[1]
                typing = name in ("type", "shortcut", "multi_edit")
                no = pc_rules.window(x, y, typing, now.get() == "hands") or (typing and secret(self, x, y) and "Not done: this is a field for a password, and only the person fills that in.")
                if no:
                    raise RuntimeError(no)
            return first(self, *a, **k)
        return go
    def keys(first):
        @functools.wraps(first)
        def go(*a, **k):          # a click may have brought another window to the front
            no = now.get() != "free" and pc_rules.window(typing=True, careful=now.get() == "hands")
            if no:
                raise RuntimeError(no)
            return first(*a, **k)
        return go
    uia.SendKeys, Desktop._paste_text = keys(uia.SendKeys), keys(Desktop._paste_text)
    for n in ("click", "type", "move", "drag", "scroll", "shortcut", "multi_select", "multi_edit"):
        setattr(Desktop, n, held(n, getattr(Desktop, n)))          # one of them gone in a newer version: an error here, and nothing starts


def try_it(out):
    """Starts it once like a chat does, asks what it can do and which screens there are. Clicks nothing, keeps no picture."""
    p = subprocess.Popen([sys.executable, "-I", "-B", os.path.abspath(__file__), PART, OWN, "serve", "--transport", "stdio"] + sys.argv[5:], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000)
    import threading
    said = []
    threading.Thread(target=lambda: said.extend(p.stderr.read().decode("utf-8", "replace").splitlines()[-12:]), daemon=True).start()

    def say(m):
        p.stdin.write((json.dumps({"jsonrpc": "2.0", **m}) + "\n").encode())
        p.stdin.flush()

    def ask(i, method, params):
        say({"id": i, "method": method, "params": params})
        for line in p.stdout:
            d = json.loads(line)
            if d.get("id") == i:
                if "error" in d:
                    raise RuntimeError(d["error"])
                return d["result"]
        raise RuntimeError("it ended: " + "\n".join(said))
    try:
        ask(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "KryoSuite", "version": "1"}})
        say({"method": "notifications/initialized"})
        names = sorted(t["name"] for t in ask(2, "tools/list", {})["tools"])
        r = ask(3, "tools/call", {"name": "DisplayInventory", "arguments": {}})
        if r.get("isError") or not {"Screenshot", "Click", "Type"} <= set(names):
            raise RuntimeError(str(r)[:600])
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"tools": names, "works": True}, f)
    finally:
        p.stdin.close()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()


if __name__ == "__main__":
    if sys.argv[3:4] == ["--try"]:
        try_it(sys.argv[4])
    else:
        if not HERE:
            ready()
        guard()
        from windows_mcp.__main__ import main
        sys.argv = ["windows-mcp"] + sys.argv[2 if HERE else 3:]
        main()
