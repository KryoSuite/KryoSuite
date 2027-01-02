# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""claims.py: an answer is compared with the records of its own job.
A model said "I ran the test once and waited" and quoted a log 5.5 hours old; the job had run nothing. KryoSuite knows that. When the records leave room for such a claim, the model is asked quietly
whether its answer fits them (no word lists, so it holds in every language); if not, it gets the facts once and does the work or corrects itself. If it still doesn't fit, the person gets a plain note.
The question is put behind the chat as the engine read it last: nothing is read again."""
import json, os, re, time
import norun, onepass

K = None
NOT_A_RUN = {"read_file", "list_dir", "search_files", "write_file", "edit_file", "view_image", "screenshot", "process", "wait", "filesystem", "recall_chats", "ai_status", "web_search", "read_page", "find_photos", "project_board",
             "read", "write", "edit", "multiedit", "glob", "grep", "ls", "list", "webfetch", "websearch", "todowrite", "todoread", "patch", "fetch", "think"}
SHELL = {"run_command", "bash", "shell", "powershell"}
LOOK = re.compile(r"(?i)^\s*(?:\$[\w:]+\s*=\s*)?[(@{\s]*(?:get-\w+|gc|gci|gi|gps|cat|type|dir|ls|head|tail|select-\w+|select|sls|where-object|where|\?|%|foreach-object|foreach|sort-object|sort|measure-object|format-\w+|ft|fl|out-string|out-null|write-output|write-host|echo|"
                  r"test-path|resolve-path|start-sleep|sleep|wait-process|findstr|find|grep|wc|pwd|cd|set-location|push-location|pop-location|if|else|tasklist|where\.exe|convertto-\w+|convertfrom-\w+|\$[\w.\[\]:]+|\"[^\"]*\"|'[^']*'|\d+|[)}\s]*$)(?=$|[\s(){};.,|])")
RESULT = re.compile(r"(?i)\.(?:log|out|trx|tap|err)$")
PATH = re.compile(r"""["']([^"'|;<>]+?\.\w{1,5})["']|((?:[A-Za-z]:)?[^\s"'|;<>(),]+\.\w{1,5})(?=$|[\s"'|;),])""")
SCRIPT = re.compile(r"(?i)(?<![\w.-])([\w-]+\.(?:bat|cmd|ps1|sh|exe|py|js|mjs))(?![\w-])")
ASK = ("KryoSuite asks this, not the user. Its own records of this job say: %s\nCompare your last answer with them. Does the answer say, or let the user believe, that something was run, built, tested or measured in this job "
       "although the records don't show it, or that an older result shows how things are now? An older result is fine when the answer says openly that it is older. What the user ran and told you about counts as run. "
       "A plan or an offer to run something is fine. Use no tools. Reply with one word only: MISMATCH or FINE.")
TELL = "KryoSuite's own records of this job, not the user's words: %s\nYour last answer doesn't fit that. %s"
DO = "Do now what you said you did, with your tools, and report what it shows. If it can't be done, answer again and say plainly what was not run and how old the result is."
SAY = "The user starts programs here, you don't. Answer again and say plainly what was not run and how old the result is."


def ago(s):
    m = max(0, int(s)) // 60
    return "less than a minute" if m < 1 else "%d min" % m if m < 60 else "%d h %d min" % (m // 60, m % 60) if m < 2880 else "%d days" % (m // 1440)


def looks(cmd):
    """A command that only looks: every part of it reads, lists, waits or prints. Anything unknown counts as a run."""
    cmd = re.sub(r"[12*]>&?\s*(?:\$null|\d)|[12*]?>\s*\$null", "", cmd)
    if re.search(r"(?<!\d)>|\bout-file\b|\btee\b", cmd, re.I):
        return False
    return all(LOOK.match(p) for p in re.split(r"\|\||&&|[|;\n{}]", cmd) if p.strip())


def _begin(chat):
    ms = chat["messages"]; at = max((i for i, m in enumerate(ms) if m.get("role") == "user" and not m.get("auto") and not m.get("mid") and not m.get("manage")), default=0)
    return at, (ms[at].get("time") if ms else 0) or 0


NOTHING = re.compile(r"The user (?:declined|cancelled)|Not done|Not run|Blocked:")          # the step never happened


def calls(ms):
    out = []; no = {m.get("tool_call_id") for m in ms if m.get("role") == "tool" and NOTHING.match(str(m.get("content") or ""))}
    for m in ms:
        for c in m.get("tool_calls") or []:
            if c.get("id") and c["id"] in no:
                continue
            f = c.get("function") or {}
            try:
                a = json.loads(f.get("arguments") or "{}")
            except ValueError:
                a = {}
            out.append((str(f.get("name") or "").lower().split("__")[-1], a if isinstance(a, dict) else {}))
    return out


def _cmd(a):
    return str(a.get("command") or a.get("cmd") or "")


def _files(name, a, root):
    """The files a looking step names."""
    raw = [str(a[k]) for k in ("path", "file_path", "filePath", "file") if a.get(k)] if name not in SHELL else [x or y for x, y in PATH.findall(_cmd(a))] if looks(_cmd(a)) else []
    return [os.path.normpath(p if os.path.isabs(p) else os.path.join(root, p)) for p in raw]


def _is_result(p, before):
    """A file that tells how a run went: by its kind, or because an earlier command of this chat wrote it."""
    n = os.path.basename(p).lower()
    return bool(RESULT.search(n)) or any(name in SHELL and re.search(r"(?i)(?:>|out-file|tee-object|tee|redirectstandard\w+)[^|;>]{0,200}%s" % re.escape(n), _cmd(a)) for name, a in before)


CD = re.compile(r"""(?i)^\s*(?:cd|set-location|push-location|pushd)\s+(?:/d\s+|-\w+\s+)?(?:"([^"]+)"|'([^']+)'|([^\s;&|]+))\s*(?:;|&&|\n)\s*""")
TESTS = re.compile(r"(?i)\b(?:unittest|pytest|nose2|tox|jest|vitest|mocha|ctest|rspec|phpunit)\b|\b(?:npm|pnpm|yarn|bun|dotnet|cargo|go|deno|mvn|gradle\w*|make|node)\b[^;|&]*?\W(?:run\s+)?-{0,2}test\b")


def short(cmd):
    """A command as a person reads it: without the way into its folder."""
    cmd = cmd.strip()
    while CD.match(cmd):
        cmd = cmd[CD.match(cmd).end():]
    cmd = re.sub(r"\s+", " ", cmd)
    return cmd if len(cmd) <= 90 else cmd[:89].rstrip() + "\u2026"


def _used(names, cmds, root):
    """Which of these files ran as part of something else: a test or a program that was started uses them by name."""
    out, left = set(), 400
    for c in cmds:
        m = CD.match(c.strip()); at = next((x for x in m.groups() if x), root) if m else root; at = at if os.path.isabs(at) else os.path.join(root, at)
        see = [os.path.join(at, x) for x in SCRIPT.findall(c)]
        if TESTS.search(c):
            for d, ds, fs in os.walk(at):
                ds[:] = [x for x in ds if x not in ("node_modules", "__pycache__", "bin", "obj", "dist", "build") and not x.startswith(".")]
                see += [os.path.join(d, f) for f in fs if re.search(r"(?i)test|spec", f) or re.search(r"(?i)[\\/](?:tests?|specs?|__tests__)(?:[\\/]|$)", os.path.relpath(d, at).join(("\\", "")))]
                if len(see) > left:
                    break
        for p in see[:left]:
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    t = f.read(200000)
            except OSError:
                continue
            out.update(n for n in names if os.path.basename(p).lower() != n.lower() and re.search(r"(?<!\w)%s(?!\w)" % re.escape(n.rsplit(".", 1)[0]), t))
    return out


def _root(chat):
    try:
        return K._roots(chat)[0]
    except Exception:
        return chat.get("cwd") or "."


def aged(chat, name, args, out):
    """A result file that is older than this job: its age goes along with what is in it."""
    try:
        at, t0 = _begin(chat); name = name.lower().split("__")[-1]
        if not isinstance(args, dict) or not isinstance(out, str) or not t0:
            return out
        for p in _files(name, args, _root(chat))[:4]:
            if os.path.isfile(p) and _is_result(p, calls(chat["messages"][:at])) and os.path.getmtime(p) < t0 - 2:
                out += "\n[KryoSuite: %s was last changed %s ago, before this job began. It shows an earlier run, not the present state.]" % (os.path.basename(p), ago(time.time() - os.path.getmtime(p)))
    except Exception as e:
        K.log("age of a result file: %s" % type(e).__name__)
    return out


def facts(chat, content, steps=None):
    """What the records say, when they leave room for a wrong claim; "" = nothing to ask. steps: what another chat engine reported."""
    at, t0 = _begin(chat); ms = chat["messages"]; before = calls(ms[:at]); now = calls(ms[at + 1:]) if steps is None else steps
    ran = [(n, a) for n, a in now if n in SHELL and not looks(_cmd(a)) or n not in SHELL and n not in NOT_A_RUN]
    if any(n in SHELL and not _cmd(a).strip() for n, a in now):          # a command step whose words another engine doesn't tell: nobody knows what it ran
        return ""
    root = _root(chat); old = {}
    for n, a in now:
        for p in _files(n, a, root):
            if os.path.isfile(p) and t0 and os.path.getmtime(p) < t0 - 2 and _is_result(p, before):
                old[os.path.basename(p)] = os.path.getmtime(p)
    text = content or ""; wish = str(ms[at].get("content") or "") if ms else ""; did = " ".join(_cmd(a) for n, a in ran).lower()
    known = {x.lower() for x in SCRIPT.findall(wish + " " + " ".join(_cmd(a) for n, a in before if n in SHELL and not looks(_cmd(a))))}
    named = sorted({x for x in SCRIPT.findall(text) if x.lower() in known and x.lower() not in did})
    if ran and named:
        part = _used(named, [_cmd(a) for n, a in ran if _cmd(a)], root); named = [x for x in named if x not in part]
    if ran and not named:
        return ""
    if not (old or named or now and any(n in SHELL and not looks(_cmd(a)) for n, a in before)):
        return ""
    said = ["nothing was run, built or tested in this job; its steps only looked at things or changed files."] if now and not ran else ["nothing was run, built or tested in this job; it had no steps at all."] if not ran else ["run in this job: %s." % "; ".join(list(dict.fromkeys(short(_cmd(a)) or n for n, a in ran))[-4:]), "Not run in this job: %s." % ", ".join(named[:4])]
    said += ["%s was last changed %s ago (%s), before this job began." % (n, ago(time.time() - t), time.strftime("%H:%M" if time.time() - t < 72000 else "%d %b %H:%M", time.localtime(t))) for n, t in list(old.items())[:3]]
    return " ".join(said)


def _asks(chat, model, content, f, inside):
    """True = the model itself sees that its answer doesn't fit the records."""
    ask = {"role": "user", "content": ASK % f}; s = onepass.SEEN.get(chat.get("id")) if inside else None
    if s and s["model"] == model:
        msgs, more = s["msgs"] + [{"role": "assistant", "content": content}, ask], {"tools": s["tools"]} if s["tools"] else {}
    else:
        at, _ = _begin(chat); msgs, more = [{"role": "user", "content": str(chat["messages"][at].get("content") or "")[:4000]}, {"role": "assistant", "content": content[:12000]}, ask], {}
    said = K.quick(model, None, 20, limit=60, msgs=msgs, more=more)
    return bool(re.search(r"\bMISMATCH\b", said or "")) and not re.match(r"\W*FINE\b", said or "")


def after(chat, emit, key, content, model, steps=None):
    """At the end of an answer. True = the model goes on with the facts."""
    try:
        if not (content or "").strip() or key in K.state["stops"] or K.state["inject"].get(chat["id"]):
            return False
        f = facts(chat, content, steps); at, _ = _begin(chat); g = chat.get("_claim") or {}
        if not f:
            return False
        again = g.get("at") == at
        if again and g.get("over") or not _asks(chat, model, content, f, steps is None):
            return False
        if again:
            chat["_claim"] = {"at": at, "over": True}; note = "Not checked: this answer doesn't fit KryoSuite's records. " + f[:1].upper() + f[1:]
            emit("notice", note); chat["messages"].append({"role": "notice", "content": note}); K.log("CLAIM: still doesn't fit the records, the person was told"); K.save_chat(chat)
            return False
        chat["_claim"] = {"at": at}; chat["messages"][-1].pop("complete", None); emit("delta", "\n\n")
        chat["messages"].append({"role": "user", "auto": True, "content": TELL % (f, SAY if norun.on(chat) else DO)}); K.log("CLAIM: the answer doesn't fit the records, the model gets the facts"); K.save_chat(chat)
        return True
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("CLAIM not compared: %s: %s" % (type(e).__name__, str(e)[:120]))
        return False


class Ears:
    """Hears every step another chat engine reports."""
    def __init__(self, emit):
        self.out, self.steps, self.ids = emit, [], set()

    def __call__(self, ev, d=None):
        if ev in ("tool_start", "tool_end") and isinstance(d, dict) and d.get("tool"):
            a = d.get("args") if isinstance(d.get("args"), dict) else {}
            if d.get("id") not in self.ids or not d.get("id"):
                self.ids.add(d.get("id")); self.steps.append([str(d["tool"]).lower().split("__")[-1], a, d.get("id")])
            elif a:
                next(s for s in self.steps if s[2] == d.get("id"))[1] = a
        return self.out(ev, d)

    def __getattr__(self, name):
        return getattr(self.out, name)


def outside(h, chat, text, emit, key):
    """Another chat engine does the job; its steps are what it reports. One that reports none is not judged."""
    steps = []
    while True:
        ears = Ears(emit); n = len(chat["messages"]); done = K.run_harness(h, chat, text, ears, key); steps += [(s[0], s[1]) for s in ears.steps]
        last = chat["messages"][-1] if len(chat["messages"]) > n else {}
        if not steps or last.get("role") != "assistant" or not last.get("complete") or key in K.state["stops"] or K.state.get("quitting") or not after(chat, emit, key, last.get("content") or "", K.answer_model(chat), steps):
            return done
        text = chat["messages"][-1]["content"]
