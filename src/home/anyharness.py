# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""a harness that is described, not programmed. Its entry in config\\harnesses.json says how it is started and how its answer is read; nothing here knows any of them by name.
"made-up": {
  "label": "Made up", "min_ctx": 32768,
  "start": ["C:\\\\...\\\\made-up.exe", "run", "--model", "{model}", "--api", "{url}/v1", "--rules", "{rules}", "{text}"],     one order, no screen of its own
  "again": [...]            the same for a chat it knows already, with {session}; left out = it gets what was said before with each order
  "text": "stdin"           the order goes in there; left out = it stands in "start" as {text}
  "env": {"NAME": "value"}  may hold the same {words}
  "answer": "text"          all it prints is the answer; or "lines" = one JSON object in each line, read with "read":
  "read": {"text": ["part.text", {"type": "text"}], "step": ["part.tool", {"type": "tool", "part.state.status": "running"}], "done": [...], "session": ["sessionID", {}], "error": ["error.message", {"type": "error"}]}
                            what: [where it stands, what must be so in this line]
  "tools": {"mcp": "{mcp}"}  (see tools) KryoSuite's and the person's own tools, as a file it can read
  "closed": true            it keeps to the blocked folders and stays offline in a private chat by itself; left out = it isn't started there
}"""
import json, os, subprocess, tempfile, threading

import helpers, loops, manage, nolimits, outside, workrules

K = None                # home_server
ROOM = 24000            # characters of a start line Windows takes safely
SAID = 24000            # characters of what was said before
BAD = "It didn't say anything. Its entry may not fit this version of the program."


def known(x):
    """Is this an entry one can start?"""
    return isinstance(x, dict) and isinstance(x.get("start"), list) and x["start"] and all(isinstance(p, str) for p in x["start"] + list(x.get("again") or []))


def here(x):
    return known(x) and os.path.isfile(os.path.normpath(x["start"][0]))


def put(p, words):
    """Each {word} once, and never inside of what was put in: a message with {url} in it stays as it is."""
    out, i = "", 0
    while i < len(p):
        w = next((w for w in words if p.startswith("{" + w + "}", i)), None)
        out += p[i] if w is None else str(words[w])
        i += 1 if w is None else len(w) + 2
    return out


def at(o, way):
    for k in way.split("."):
        o = o.get(k) if isinstance(o, dict) else None
    return o


def take(read, what, line):
    r = read.get(what)
    if not r or any(at(line, k) != v for k, v in (r[1] if len(r) > 1 else {}).items()):
        return None
    return at(line, r[0])


def before_it(chat):
    p = manage.on(chat)
    if p and not p.get("aside"):          # a step of a big job: the sheet has it all
        return ""
    old = [m for m in chat.get("messages", []) if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str) and m["content"].strip()]
    if old and old[-1]["role"] == "user":
        old = old[:-1]
    return "\n\n".join("%s: %s" % ("User" if m["role"] == "user" else "You", m["content"]) for m in old)[-SAID:]


def closed_out(x, chat):
    """Why it isn't started in this chat, or "". Only for what it can't keep to by itself."""
    if x.get("closed") or nolimits.on(chat):
        return ""
    if K.offline_only(chat):
        return "%s can't promise to stay offline, so it doesn't work in a private chat. Choose KryoSuite for this chat, or switch Browser on here if that is fine for you." % x["label"]
    if any(str(b).strip() for b in K.settings()["blocked_paths"]):
        return "%s can't be kept out of the folders you blocked, so it didn't start. Choose KryoSuite for this chat." % x["label"]
    return ""


def tools(folder, chat):
    """A file with the tools of this PC in the usual form ("mcpServers"): KryoSuite's own set and the person's own ones."""
    s = {}
    for n, v in {**helpers.servers(), **(K.jload(K.MCP_CFG, {}).get("servers") or {})}.items():
        if isinstance(v, dict) and v.get("command") and v.get("enabled", True):
            s[n] = {k: v[k] for k in ("command", "args", "env", "cwd") if v.get(k)}
    f = os.path.join(folder, "tools.json")
    with open(f, "w", encoding="utf-8") as h:
        json.dump({"mcpServers": s}, h)
    return f


def hand(p, b):
    try:
        p.stdin.write(b)
        p.stdin.close()
    except (OSError, ValueError):
        pass


def run(h, x, chat, text, emit, key):
    def end(said, fine, err=""):
        if err:
            emit("error", "%s: %s" % (x["label"], err))
        chat["messages"].append({"role": "assistant", "content": said, "harness": h, **({"complete": True} if fine else {})})
        K.save_chat(chat)

    root = (K.projects().get(chat.get("project") or "", {}) or {}).get("folder") or K.settings()["workspace"]
    if K.not_here(chat, emit, h, root):
        return
    no = closed_out(x, chat)
    if no:
        emit("delta", no)
        return end(no, True)
    if not here(x):
        return end("", False, "it isn't on this PC any more.")
    said, model = K.take_first_half(chat, emit, key), chat.get("model") or K.settings()["default_model"]
    guard = emit = loops.Outside(chat["messages"], emit)
    sessions = chat.setdefault("sessions", {})
    while True:
        url = K.engine_for(model, lambda t: emit("notice", t))
        again, rules = bool(x.get("again") and sessions.get(h)), "\n\n".join(r for r in (outside.RULE, workrules.text()) if r)
        line = x["again"] if again else x["start"]
        with tempfile.TemporaryDirectory(prefix="kryosuite-", ignore_cleanup_errors=True) as t:
            f = os.path.join(t, "rules.md")
            with open(f, "w", encoding="utf-8") as o:
                o.write(rules)
            order, asks = text, " ".join(line + [str(v) for v in (x.get("env") or {}).values()])
            if not again and before_it(chat):
                order = "[What was said in this chat before, only for you to know:\n%s\n]\n\n%s" % (before_it(chat), order)
            if "{rules}" not in asks and not again:
                order = "[Rules for your work:\n%s\n]\n\n%s" % (rules, order)
            words = {"model": model, "url": url, "folder": root, "rules": f, "session": sessions.get(h, ""), "mcp": tools(t, chat) if "{mcp}" in asks else "", "effort": chat.get("thinking") or "", "text": order}
            if x.get("text") != "stdin" and len(order) > ROOM:           # longer than a start line may be
                p = os.path.join(t, "order.md")
                with open(p, "w", encoding="utf-8") as o:
                    o.write(order)
                words["text"] = "Read the file %s. It holds your order; do what it says." % p
            env = {**os.environ, **{k: put(str(v), words) for k, v in (x.get("env") or {}).items()}}
            e = open(os.path.join(t, "err.txt"), "wb")
            p = subprocess.Popen([os.path.normpath(line[0])] + [put(a, words) for a in line[1:]], cwd=root, env=env, stdin=subprocess.PIPE if x.get("text") == "stdin" else subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=e, creationflags=0x08000000)
            e.close()
            K.state["procs"][key] = nolimits.mine(nolimits.family(p), chat["id"])
            guard.stop = p.kill
            if key in K.state["stops"]:
                p.kill()
            if p.stdin:
                threading.Thread(target=hand, args=(p, order.encode("utf-8")), daemon=True).start()       # it may talk before it has read all
            said, err = listen(h, x, p, said, chat, emit, key)
            p.wait()
            if not err and (p.returncode or not said.strip()) and key not in K.state["stops"]:
                with open(os.path.join(t, "err.txt"), "rb") as e:
                    err = e.read().decode("utf-8", "replace").strip()[-600:] or (p.returncode and "it ended with the number %s." % p.returncode) or ""
        if key in K.state["stops"] or K.state.get("quitting"):
            return end(said, False)
        if guard.why:
            text = K.outside_circle(chat, emit, guard, said, h)
            if not text:
                return
            said = K.take_first_half(chat, emit, key)
            continue
        if err or not said.strip():
            return end(said, False, err or BAD)
        more = K.take_injects(chat, emit)
        if not more:
            return end(said, True)
        chat["messages"].append({"role": "assistant", "content": said, "harness": h})
        text, said = "[Added while you were working]: " + "\n".join(more), ""


def listen(h, x, p, said, chat, emit, key):
    err, read, n = "", x.get("read") or {}, 0
    if x.get("answer") != "lines":
        while True:
            b = p.stdout.readline()
            if not b or key in K.state["stops"]:
                return said, err
            b = b.decode("utf-8", "replace").replace("\r\n", "\n")
            said += b
            emit("delta", b)
    for raw in p.stdout:
        if key in K.state["stops"]:
            p.kill()
            break
        try:
            line = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(line, dict):
            continue
        s = take(read, "session", line)
        if isinstance(s, str) and s and chat["sessions"].get(h) != s:
            chat["sessions"][h] = s
            K.save_chat(chat)
        t = take(read, "text", line)
        if isinstance(t, str) and t:
            if n and said and not said.endswith("\n"):          # a new part after a step
                said += "\n\n"
                emit("delta", "\n\n")
            n, said = 0, said + t
            emit("delta", t)
        w = take(read, "step", line)
        if w:
            n += 1
            emit("tool_start", {"id": "%s-%d" % (h, n), "tool": str(w), "args": {}})
        w = take(read, "done", line)
        if w:
            n = n or 1
            emit("tool_end", {"id": "%s-%d" % (h, n), "tool": str(w), "args": {}, "text": "", "failed": False})
        e = take(read, "error", line)
        if e:
            err = str(e)[:600]
    return said, err
