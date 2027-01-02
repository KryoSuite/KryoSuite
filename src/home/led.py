# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""led.py ( step 4): the leader for every chat engine. The plan, the sheet and the check stay with KryoSuite (manage.py); OpenCode, Claude Code or one that is only described in harnesses.json does one step at a time, each with a fresh memory.
What was really done is seen from outside: which files of the project changed, and which commands the engine reported with how they ended. So it holds for engines that tell nothing about their steps, too."""
import json, os, re, time
import claims, manage

K = None
MOST = 6000          # files looked at
SHELL = ("shell", "bash", "powershell", "run_command")
END = re.compile(r"(?i)\bexit(?:ed)?(?:\s+with)?(?:\s+code)?\s*[:=]?\s*(-?\d+)\b")


def start(k):
    global K
    K = k


def _now(folder):
    """{file: (size, time)} of the project."""
    out = {}
    for d, ds, fs in os.walk(folder):
        ds[:] = [x for x in ds if not x.startswith(".") and x not in ("node_modules", "__pycache__", "venv", "build", "dist")]
        for f in fs:
            try:
                s = os.stat(os.path.join(d, f)); out[os.path.join(d, f)] = (s.st_size, s.st_mtime_ns)
            except OSError:
                pass
        if len(out) > MOST:
            break
    return out


def _ended(d):
    """How a command ended, or None when the engine doesn't say."""
    if isinstance(d.get("exit"), int):
        return d["exit"]
    m = END.search(str(d.get("text") or "")[:300]) or END.search(str(d.get("text") or "")[-300:])
    return int(m[1]) if m else 1 if d.get("failed") else None


class Ears:
    """Hears the steps the engine reports."""
    def __init__(self, emit):
        self.out, self.ran, self.args = emit, [], {}

    def __call__(self, ev, d=None):
        if isinstance(d, dict) and str(d.get("tool") or "").lower().split("__")[-1] in SHELL:
            if ev == "tool_start":
                self.args[d.get("id")] = d.get("args")
            elif ev == "tool_end":
                a = d.get("args") or self.args.get(d.get("id")) or {}; n = _ended(d)
                if isinstance(a, dict) and a.get("command"):
                    self.ran.append((time.time_ns(), str(a["command"]), n, str(d.get("text") or "")))
        return self.out(ev, d)

    def __getattr__(self, name):
        return getattr(self.out, name)


def did(before, after, ran):
    """The same rows our own tools leave in a chat, in the order things happened: manage.py and proof.py read them."""
    l = [(v[1], "file", f, None) for f, v in after.items() if before.get(f) != v] + [(t, "ran", c, (n, x)) for t, c, n, x in ran]; rows = []
    for i, (t, kind, what, how) in enumerate(sorted(l, key=lambda x: x[0])):
        if kind == "file":
            rows.append({"role": "tool", "name": "write_file", "content": "written: " + what})
        else:
            cid = "led%d-%d" % (t, i)
            rows += [{"role": "assistant", "tool_calls": [{"id": cid, "function": {"name": "run_command", "arguments": json.dumps({"command": what})}}]},
                     {"role": "tool", "tool_call_id": cid, "name": "run_command", "content": ("exit %d\n%s" % (how[0], how[1]) if how[0] is not None else "how it ended isn't known\n" + how[1])[:4000]}]
    return rows


def run(h, chat, text, emit, key):
    """Like run_harness, for a chat with a plan step after step."""
    while True:
        p = manage.on(chat)
        if not p or p.get("aside"):
            return claims.outside(h, chat, text, emit, key)
        order = next((m["content"] for m in reversed(chat["messages"]) if m.get("manage")), "")
        for k in ("claude_session", "opencode_session"):
            chat.pop(k, None)
        (chat.get("sessions") or {}).pop(h, None)
        ears, was, n = Ears(emit), _now(p["folder"]), len(chat["messages"])
        done = K.run_harness(h, chat, chat["summary"] + "\n\n" + order, ears, key)
        p["did"] = (p.get("did") or []) + did(was, _now(p["folder"]), ears.ran)
        last = chat["messages"][-1] if len(chat["messages"]) > n else {}
        K.save_chat(chat)
        if last.get("role") != "assistant" or not last.get("complete") or key in K.state["stops"] or K.state.get("quitting"):
            return done          # stopped, broken off or a question that waits: "continue" goes on at this step
        if not manage.after(chat, emit, key, last.get("content") or ""):
            return done
        last.pop("complete", None)
