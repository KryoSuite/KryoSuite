# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""ocwatch.py: what OpenCode's own service has started for a chat. The service works for every OpenCode chat and stays, so ending its command line ends nothing it has begun: Stop left commands running, and a command that never came back held the chat for good.
Three things: Stop ends this chat's commands. A command that is over its time and in which nothing moves any more is ended; OpenCode then hears of it like of any other end. A command that has ended while its result never arrives is reported as "lost", and the answer is taken up again.
Which programs belong to a chat is read from the command itself: another chat's are never touched."""
import re, threading, time
import oc_home, places, runner

LIMIT, QUIET, LOST = 300, runner.QUIET, 60          # seconds: a command may take; nothing moves; ended and no result
SHELL = ("shell", "bash", "powershell")
NOTE = "(KryoSuite, not the user: your last command has ended, but its result was lost on the way. It may have done its work or a part of it. Look at what is there, then go on. Don't mention this message.)"


def service():
    """The number of OpenCode's service, or None."""
    try:
        if not places.mine:
            return oc_home._run["p"].pid if oc_home.alive() else None
        import psutil
        me = oc_home.exe().lower()
        for p in psutil.process_iter(["pid", "exe", "cmdline"]):
            if (p.info["exe"] or "").lower() == me and "serve" in (p.info["cmdline"] or []):
                return p.info["pid"]
    except Exception:
        pass
    return None


def ended(st):
    """How a command ended, from the state of a step (2.x puts it one level deeper), or None."""
    m = st.get("metadata") or {}
    for x in (m.get("metadata"), m):
        if isinstance(x, dict) and isinstance(x.get("exit"), int):
            return x["exit"]
    return None


def _flat(s):
    return re.sub(r"[\s\"'`\\]+", "", s or "").casefold()


class Watch:
    """One answer through OpenCode. tool() hears of every step; look() -> '' / 'ended' / 'lost'; stop() ends what still runs."""

    def __init__(self, chat, key, emit, main=service):
        self.chat, self.key, self.emit, self.main, self.open, self.names, self.mx = chat, key, emit, main, {}, {}, threading.Lock()
        self.over = False; self.why = ""

    def tool(self, cid, name, status, args):
        with self.mx:
            if status in ("completed", "error"):
                self.open.pop(cid, None)
            elif str(name or "").lower() in SHELL:
                c = self.open.setdefault(cid, {"t": time.time(), "cmd": "", "seen": 0, "none": 0, "work": runner._Work(), "ps": {}})
                c["cmd"] = str((args or {}).get("command") or c["cmd"])

    def event(self, kind, d):
        """From the service's live events: the name comes with the start, the words of the command with the call."""
        cid = d.get("callID") or d.get("toolCallID") or d.get("id")
        if kind == "input.started":
            self.names[cid] = d.get("name") or d.get("tool")
        elif kind == "called":
            self.tool(cid, d.get("name") or d.get("tool") or self.names.get(cid), "running", d.get("input"))
        elif kind in ("success", "failed"):
            self.names.pop(cid, None); self.tool(cid, None, "completed", None)

    def ids(self, c):
        """The programs of this one command: what the service started since then with these words, and all below it."""
        import psutil
        n, want = self.main(), _flat(c["cmd"])
        try:
            kids = psutil.Process(n).children() if n and want else []
        except psutil.Error:
            kids = []
        for p in kids:
            try:
                if p.create_time() >= c["t"] - 3 and want[:3000] in _flat(" ".join(p.cmdline())):
                    c["ps"][p.pid, p.create_time()] = p
            except psutil.Error:
                pass
        for p in list(c["ps"].values()):
            try:
                for x in p.children(recursive=True) if p.is_running() else ():
                    c["ps"][x.pid, x.create_time()] = x
            except psutil.Error:
                pass
        return [p.pid for p in c["ps"].values() if p.is_running()]

    def moves(self, c, ids):
        return c["work"].look(ids) or bool(runner._builders(ids))

    def end(self, c):
        import psutil
        self.ids(c)
        for p in reversed(list(c["ps"].values())):
            try:
                if p.is_running():
                    p.kill()
            except psutil.Error:
                pass

    def look(self):
        with self.mx:
            now = list(self.open.values())
        for c in now:
            t, ids = time.time(), self.ids(c)
            if ids:
                c["seen"], c["none"] = 1, 0
                if not self.moves(c, ids) and t - c["t"] > LIMIT:
                    self.end(c)
                    return "ended"
            elif t - c["t"] > 1:
                c["none"] = c["none"] or t
                if t - c["none"] > LOST and t - c["t"] > LOST:
                    return "lost"
        return ""

    def stop(self):
        """After Stop: the service was asked to end them; what is still there after a moment is ended here."""
        t = time.time()
        with self.mx:
            now = list(self.open.values())
        while now and time.time() - t < 3 and any(self.ids(c) for c in now):
            time.sleep(0.2)
        for c in now:
            self.end(c)

    def go(self, p):
        """Beside one run of the command line p: a lost result ends it, so that the answer can be taken up again."""
        self.why = ""

        def run():
            while p.poll() is None and not self.over:
                time.sleep(2)
                try:
                    w = self.look()
                except Exception:
                    w = ""
                if w == "lost":
                    self.why = "lost"; p.kill()
                    return
        threading.Thread(target=run, daemon=True).start()
