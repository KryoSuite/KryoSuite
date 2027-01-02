# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# mcp_client.py - minimal MCP stdio client for KryoSuite. Starts each MCP server once, lists its tools,
# calls them. Servers are configured in AI\KryoSuite\config\mcp.json (enabled flag per server).
import json, os, subprocess, threading, time
import nogo
import pc_rules, safe_json

NOWIN = 0x08000000
END_BY_ITSELF = 2.0      # seconds a tool gets after Stop before its program is ended


class Stopped(Exception):
    """The person pressed Stop while this tool worked, or while it waited for its turn."""


class _Gone(Exception):
    pass


class McpServer:
    def __init__(self, name, cfg):
        self.name, self.cfg = name, cfg
        self.proc, self.tools, self.lock, self.next_id = None, [], threading.Lock(), 1
        self.starting = threading.Lock()
        self.error, self.line, self.plain = None, None, False

    def start(self):
        with self.starting:                 # two chats at once: the second waits for the tools instead of starting it twice or going without
            if self.proc and self.proc.poll() is None:
                return
            self.stop()
            try:
                self._start()
            except Exception:
                self.stop()                 # half started is worse than not started: the next try begins afresh
                if self.line == [self.cfg["command"]] + list(self.cfg.get("args", [])):
                    raise
                self.plain = True           # PC control of the first install didn't start with the last look inside: as before then, and pc_rules.ready looks
                try:
                    self._start()
                except Exception:
                    self.stop()
                    raise

    def _start(self):
        env = dict(os.environ)
        env.update(self.cfg.get("env", {}))
        env["KRYO_YES"] = nogo.YES
        env.pop("KRYO_OPEN", None)          # these tools work for every chat: Full control comes along with each step
        env["KRYO_JOB"] = "tools"           # what a tool opens (a browser, too) is never taken for the person: caller.py
        cmd = [self.cfg["command"]] + list(self.cfg.get("args", []))
        self.line = cmd = cmd if self.plain else pc_rules.start_line(cmd)
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     env=env, cwd=self.cfg.get("cwd") or None, creationflags=NOWIN, bufsize=0)
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "kryosuite", "version": "1.0"}}, timeout=self.cfg.get("startup_timeout", 120))
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.tools = self._rpc("tools/list", {}, timeout=60).get("tools", [])

    def _send(self, msg):
        self.proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def _rpc(self, method, params, timeout=600, stop=None):
        while not self.lock.acquire(timeout=0.2 if stop else -1):        # another chat uses it
            if stop():
                raise Stopped()
        try:
            if stop and stop():
                raise Stopped()
            if not self.proc:           # ended by another chat's Stop while this one waited: call() starts it again
                raise _Gone()
            mid = self.next_id
            self.next_id += 1
            self._send({"jsonrpc": "2.0", "id": mid, "method": method, "params": params})
            result, done, proc = {}, threading.Event(), self.proc

            def reader():
                try:
                    while True:
                        line = proc.stdout.readline()
                        if not line:
                            result["error"] = "server stopped"
                            break
                        try:
                            msg = json.loads(line)
                        except Exception:
                            continue
                        if msg.get("id") == mid:
                            if "error" in msg:
                                result["error"] = msg["error"].get("message", str(msg["error"]))
                            else:
                                result["result"] = msg.get("result", {})
                            break
                finally:
                    done.set()
            t = threading.Thread(target=reader, daemon=True)
            t.start()
            end, over = time.monotonic() + timeout, 0
            while not done.wait(0.1 if stop else timeout) and time.monotonic() < end:
                if over and time.monotonic() > over:        # it was told and goes on: its program ends, and starts again when it is needed
                    self.stop()
                    raise Stopped()
                if stop and not over and stop():
                    over = time.monotonic() + END_BY_ITSELF
                    try:
                        self._send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": mid, "reason": "stopped by the person"}})
                    except (OSError, ValueError):
                        pass
            if over and done.is_set():
                raise Stopped()
            if not done.is_set():
                self.stop()                 # its late answer would be taken for the answer to the next question
                raise TimeoutError("%s: %s timed out" % (self.name, method))
            if "error" in result:
                raise RuntimeError("%s: %s" % (self.name, result["error"]))
            return result["result"]
        finally:
            self.lock.release()

    def call(self, tool, args, timeout=3600, stop=None):
        meta = {**({"kryoYes": nogo.YES} if nogo.said() and nogo.far_in(args) else {}), **({"kryoOpen": nogo.YES} if nogo.opened() and self.name == "kryosuite" else {})}
        for _ in range(20):
            self.start()
            try:
                return self._rpc("tools/call", {"name": tool, "arguments": args, **({"_meta": meta} if meta else {})}, timeout=timeout, stop=stop)
            except _Gone:
                continue
        raise RuntimeError(self.name + ": server stopped")

    def stop(self):
        p, self.proc = self.proc, None
        if p:
            for end in (p.stdin.close, p.kill):   # closing its input also ends programs that it started itself
                try:
                    end()
                except Exception:
                    pass


class Registry:
    """All tools of all enabled MCP servers, named <server>__<tool> for the model."""

    def __init__(self, config_path, more=None):
        self.config_path, self.servers, self.more, self.last = config_path, {}, more or dict, None      # more() = servers nobody has to write into the list
        self.reload()

    def reload(self):
        cfg = safe_json.read(self.config_path, {"servers": {}}, lambda d: safe_json.rows(d["servers"]))
        self.last = self.more()
        cfg = dict(cfg, servers={**self.last, **cfg.get("servers", {})})      # the person's own list counts first
        for name in [n for n in self.servers if n not in cfg["servers"]]:
            self.servers.pop(name).stop()
        for name, c in cfg.get("servers", {}).items():
            if name in self.servers and self.servers[name].cfg != c:
                self.servers[name].stop()      # it starts again with the new settings when it is needed
            if name not in self.servers:
                self.servers[name] = McpServer(name, c)
            else:
                self.servers[name].cfg = c
        self.cfg = cfg

    def fresh(self):
        if self.more is not dict and self.more() != self.last:      # a feature was added or taken away
            self.reload()

    def group_of(self, server):
        return self.cfg["servers"].get(server, {}).get("group", server)

    def openai_tools(self, groups):
        self.fresh()
        out = []
        for name, s in list(self.servers.items()):
            c = s.cfg
            if not c.get("enabled", True) or self.group_of(name) not in groups:
                continue
            try:
                s.start()
                s.error = None
            except Exception as e:
                s.error = str(e)
                continue
            for t in s.tools:
                out.append({"type": "function", "function": {"name": "%s__%s" % (name, t["name"]),
                                                             "description": (t.get("description") or "")[:900],
                                                             "parameters": t.get("inputSchema") or {"type": "object", "properties": {}}}})
        return out

    def call(self, full_name, args, stop=None):
        server, _, tool = full_name.partition("__")
        if server not in self.servers:
            raise RuntimeError("unknown tool " + full_name)
        return self.servers[server].call(tool, args, stop=stop)

    def status(self):
        self.fresh()
        return {n: {"enabled": s.cfg.get("enabled", True), "group": self.group_of(n), "running": bool(s.proc and s.proc.poll() is None),
                    "tools": len(s.tools), "error": s.error} for n, s in self.servers.items()}

    def stop_all(self):
        for s in self.servers.values():
            s.stop()
