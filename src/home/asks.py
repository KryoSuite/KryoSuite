# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# asks.py - Claude Code and OpenCode ask in the chat, with the same card as KryoSuite's own steps.
#   step()    (may it, why not) for one step of theirs. Full control: always yes. Looking: not asked, except into KryoSuite's own chats and keys. A blocked folder: no.
#             Anything else: the person says yes or no. Nobody is watching (KryoSuite's own jobs): the rules for that decide, and only a clear yes counts.
#   forget()  a deleted chat's copies in Claude Code and OpenCode go, too
#   claude()  answers Claude Code's question on its own line
#   door()    OpenCode's questions come in here: only from the small file KryoSuite puts beside its settings, with a key made anew at each start
import glob, http.server, json, os, re, secrets, threading, time, urllib.parse

K = None                    # home_server
OPEN = {}                   # OpenCode's number for a chat -> what to call with (number, action, about, more)
_door = {}
_bases = {}                 # OpenCode's number for a chat -> the folder it counts from


# Who is signed in around KryoSuite, and with which key, is nobody's business in a chat. Only these: what marks or limits a Claude session around it stays as it is.
PERSONAL = ("CLAUDE_CODE_USER_EMAIL", "CLAUDE_CODE_ACCOUNT_UUID", "CLAUDE_CODE_ORGANIZATION_UUID", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_OAUTH_REFRESH_TOKEN", "CLAUDE_CODE_MESSAGING_TOKEN",
            "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_CUSTOM_HEADERS")
OWN = "KryoSuite's own chats and keys lie in there, so it needs your OK."


def secret():
    return [os.path.dirname(K.EXEC_TOKEN_FILE)] + K._key_files()


def above(folder, root=None):
    """The reason to ask when this folder has KryoSuite's chats or keys somewhere below it, else ''."""
    return OWN if any(K.nogo.hit(o, [K.nogo.real(folder, root)]) for o in secret()) else ""


def start_of(pattern):
    """The folder a pattern such as D:/x/**/*.txt begins in."""
    top = re.split(r"[*?\[{]", str(pattern))[0]
    return top if top.endswith(("/", "\\")) else os.path.dirname(top)


def step(chat, emit, key, rid, tool, args, ours="", look=None, more=""):
    """ours = the tool of KryoSuite that does the same, so that the same rules count; look = its arguments. more = a reason to ask although it only looks."""
    if K.nolimits.on(chat):
        return True, ""
    name, seen = ours or tool, args if look is None else look
    if name.endswith("run_command") and re.search(r"(?i)(?<![\w.-])git(\.exe)?(?![\w-])", str(seen.get("command") or "")):
        more = more or "git can start programs that the folder's own settings name, so it needs your OK."
    if chat.get("handsoff"):
        verdict, why = K.handsoff_verdict(chat, name, seen, chat.get("model") or K.settings()["default_model"], emit)
        return (True, "") if str(verdict).startswith("allow") and not more else (False, (why if not str(verdict).startswith("allow") else more) + " Nobody is there to say yes, so go on without it.")
    verdict, why = K.needs_approval(name, seen, chat)
    if verdict == "allow" and more:
        verdict, why = "ask", more
    if verdict == "allow":
        return True, ""
    if verdict != "ask":
        return False, why
    over = threading.Event()

    def stop():                     # Stop also takes the card away
        while not over.wait(.3):
            if key in K.state["stops"]:
                K.state["stops"].add(rid)
                return
    threading.Thread(target=stop, daemon=True).start()
    try:
        ok = K.rounds.waited(key, rid, K.wait_approval, emit, rid, tool, args, why, None, chat)
        if ok and not K.nolimits.on(chat) and K.nogo.far_in(seen, K._roots(chat)) and K.nogo.yes(K.nogo.blocked, seen, K.settings()["blocked_paths"], K._roots(chat)):
            return False, "This path is blocked in Settings."
    finally:
        over.set()
    if ok:
        return True, ""
    return False, "The user said no to this step. Don't try it another way; go on without it or ask what they would like instead."


def claude_asks():
    """The rules under which Claude Code asks first, also in its own folder. KryoSuite then decides, and what only looks shows no card."""
    way = lambda p: "//%s" % (p[0].lower() + p[2:]).replace("\\", "/").rstrip("/")
    both = lambda ps: [x for x in dict.fromkeys(y for p in ps if p for y in (os.path.abspath(p), K.nogo.real(p))) if re.match(r"[a-zA-Z]:", x)]
    mine = secret() + [os.path.dirname(K.MCP_CFG), os.path.join(K.HOME, "skills"), os.path.dirname(os.path.abspath(K.__file__)), K.places.at("kryosuite.json"), os.environ.get("KRYOSUITE_CONFIG") or ""]
    return ["Bash", "PowerShell", "Glob", "Grep"] + ["%s(%s%s)" % (t, way(p), e) for t, ps in (("Read", secret()), ("Edit", mine)) for p in both(ps) for e in ("", "/**")]


def _claude_step(chat, tool, args):
    """(ours, look, more) for one of Claude Code's tools."""
    root, place = K._roots(chat)[0], args.get("file_path") or args.get("notebook_path") or args.get("path") or ""
    if tool == "Read":
        return "files__read_file", {"path": place}, ""
    if tool in ("Glob", "Grep", "LS"):
        top = os.path.join(root, place or ".", start_of(args.get("pattern") or "") if tool == "Glob" else "")
        return "files__search_files", {"path": top}, above(top)
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return "files__write_file", {"path": place}, ""
    return "files__run_command" if args.get("command") else "", None, ""


GO = re.compile(r"(?i)\W*(?:(?:ok(?:ay)?|yes|yeah|yep|sure|please|now|great|perfect|looks good|sounds good|go|go ahead|go on|go for it|do it|do that|start|begin|carry on|continue|proceed)\b\W*)+")
MAY = ("The user was shown a plan for a job and then wrote the words below. Is that a clear yes to carry out the plan as it is? A question, a doubt or a wish to change something is NO. Answer with ONE word: YES or NO.\n\n%s")


def _wrote(chat):
    """What the person wrote here, one text for each message."""
    out = []
    for m in chat.get("messages") or []:
        if m.get("role") == "user" and not m.get("auto"):
            t = m.get("said") if m.get("mid") else m.get("content")
            out.append(" ".join(x.get("text") or "" for x in t if isinstance(x, dict)) if isinstance(t, list) else str(t or ""))
    return out


def _go(chat):
    """In a Plan chat: has the person seen a plan and said go since?"""
    words = _wrote(chat)
    if not chat.get("plan_at") or len(words) <= chat["plan_at"]:
        return False
    if "?" not in words[-1] and GO.fullmatch(words[-1]):          # "ok?" is no yes
        return True
    try:
        return re.match(r"\W*YES\b", K.quick(chat.get("model") or K.settings()["default_model"], MAY % words[-1][-3000:], 8) or "", re.I) is not None
    except K.StoppedByUser:
        raise
    except Exception:
        return False                        # not understood: the plan is shown once more


def _no_permission(chat, tool, args):
    """(yes, why not, arguments) with Full control. Everything may be done; only these two questions ask for something else than a permission."""
    if tool == "ExitPlanMode" and K.planlock.shut(chat):          # Plan is what the person chose: they see it first, as with KryoSuite's own model
        if _go(chat):
            chat.pop("plan_at", None)
            return True, "", args
        chat["plan_at"] = len(_wrote(chat))
        return False, "Show the user the whole plan as a short numbered list now and end your answer there. Change nothing yet. The user says go.", args
    if tool == "AskUserQuestion" and isinstance(args.get("questions"), list):
        return True, "", dict(args, answers={str(q["question"]): "Choose yourself what fits best." for q in args["questions"] if isinstance(q, dict) and q.get("question")})
    return True, "", args


def claude(chat, emit, key, ev, said_no):
    """The line to write back, or None when this wasn't a question for a yes."""
    q = ev.get("request") or {}
    if q.get("subtype") != "can_use_tool":
        return {"type": "control_response", "response": {"subtype": "error", "request_id": ev.get("request_id"), "error": "not supported"}}
    tool, args = str(q.get("tool_name") or "?"), q.get("input") if isinstance(q.get("input"), dict) else {}
    if K.switched.web(tool) and K.offline_only(chat):          #
        said_no.add(tool)
        return {"type": "control_response", "response": {"subtype": "success", "request_id": ev.get("request_id"), "response": {"behavior": "deny", "message": K.switched.OFFLINE}}}
    if K.nolimits.on(chat):
        K.nolimits.look(chat, emit)         # it may have been switched on in the middle of this answer
        ok, why, args = _no_permission(chat, tool, args)
        if not ok:
            said_no.add(tool)
        return {"type": "control_response", "response": {"subtype": "success", "request_id": ev.get("request_id"), "response": {"behavior": "allow", "updatedInput": args} if ok else {"behavior": "deny", "message": why}}}
    if tool != "ExitPlanMode" and K.planlock.shut(chat):          # the yes to the plan is asked with a card, every other change waits for it
        t, a, _ = _claude_step(chat, tool, args)
        no = "" if tool in ("AskUserQuestion", "TodoWrite", "WebFetch", "WebSearch") else K.planlock.stop(chat, t or tool, args if a is None else a)
        if no:
            said_no.add(tool)
            return {"type": "control_response", "response": {"subtype": "success", "request_id": ev.get("request_id"), "response": {"behavior": "deny", "message": no}}}
    real = chat
    chat = dict(chat)                       # what the rules note about a step stays out of the chat
    ours, look, more = _claude_step(chat, tool, args)
    own = os.path.join(places_of("claude"), "*", str(chat.get("claude_session") or "-"))
    if tool == "Read" and any(K.nogo.hit(look["path"], [d]) for d in glob.glob(own)):
        ok, why = True, ""                  # a long result of this very chat that it laid aside
    else:
        ok, why = step(chat, emit, key, str(q.get("tool_use_id") or ev.get("request_id")), tool, args, ours, look, more)
    if ok and tool == "ExitPlanMode" and real.get("kind") == "plan":
        real["plan_open"] = True
    if not ok:
        said_no.add(tool)
    return {"type": "control_response", "response": {"subtype": "success", "request_id": ev.get("request_id"),
                                                     "response": {"behavior": "allow", "updatedInput": args} if ok else {"behavior": "deny", "message": why}}}


def opencode(chat, emit, key):
    """What answers OpenCode for this chat."""
    def go(rid, action, about, more):
        if K.switched.web(action):          # asked each time, so a chat made private in the middle counts at once
            if K.offline_only(chat):
                return "deny", K.switched.OFFLINE
            if action.endswith("web_search"):
                return "allow", ""
        if K.planlock.shut(chat) and action not in ("read", "glob", "grep", "list", "external_directory", "webfetch"):          #
            no = K.planlock.stop(chat, "files__run_command" if action == "shell" else "change", {"command": more.get("command") or "; ".join(about)})
            if no:
                return "deny", no
        if K.nolimits.on(chat):
            try:
                K.nolimits.look(chat, emit)         # it may have been switched on in the middle of this answer
            except K.StoppedByUser:
                return "deny", ""                   # run_opencode ends the answer
            return "allow", ""
        root = K._roots(chat)[0]
        base = str(more.get("_base") or "")             # the folder OpenCode counts from; only door() says it
        lost = "" if base or action not in ("read", "edit", "external_directory", "glob", "grep", "list") else "It isn't clear which folder this is in, so it needs your OK."
        paths = [os.path.join(base, re.sub(r"[\\/]\*+$", "", x)) for x in about]
        look, ours, why = {"path%s" % (i or ""): p for i, p in enumerate(paths)}, "", ""
        args = {"path": ", ".join(about)}
        if action == "shell":
            args, look, ours = {"command": more.get("command") or "; ".join(about)}, None, "files__run_command"
        elif action == "external_directory":        # looking elsewhere: writing there and commands are asked for by themselves
            ours, why = "files__read_file", lost or next(filter(None, (above(p, root) for p in paths)), "")
        elif action == "read":
            ours, why = "files__read_file", lost
        elif action in ("glob", "grep", "list"):
            top = os.path.join(base or root, str(more.get("path") or "."), start_of(about[0]) if action == "glob" and about else "")
            look, ours, why = {"path": top}, "files__search_files", lost or above(top)
        elif action == "edit":
            ours = "files__write_file"
            if not lost and not chat.get("handsoff") and paths and all(K.nogo.hit(p, [root], root) for p in paths) and not K._own_files("write_file", look, [root]) and not K.nogo.blocked(look, K.settings()["blocked_paths"], [root]):
                return "allow", ""                  # the chat's own folder
        else:
            args, look = {"about": ", ".join(about)}, None
        ok, no = step(chat, emit, key, rid, action, args, ours, look, why)
        return ("allow", "") if ok else ("deny", no)
    return go


def hook_own(chat):
    """For nogo_hook.py: KryoSuite's own chats and keys, a card before anybody looks in there. free = what this chat laid aside itself."""
    return {"own": secret(), "free": glob.glob(os.path.join(places_of("claude"), "*", str((chat or {}).get("claude_session") or "-")))}


def places_of(who):
    return K.places.at("experiments", "claude-local", "config", "projects")


# ---------------- a deleted chat
_gone = threading.Lock()


def note(chat, who, sid):
    """Every copy of this chat that Claude Code or OpenCode keeps, so that it can go with the chat."""
    if [who, sid] not in chat.setdefault("copies", []):
        chat["copies"].append([who, sid])


def copies(path, *late):
    """What is noted for this chat, also in the answer that is just being written."""
    try:
        with open(path, encoding="utf-8") as f:
            all_ = [json.load(f)]
    except (OSError, ValueError):
        all_ = []
    out = []
    for c in all_ + [x for x in late if isinstance(x, dict)]:
        out += [tuple(x) for x in list(c.get("copies") or []) if isinstance(x, list) and len(x) == 2] + [("claude", c.get("claude_session")), ("opencode", c.get("opencode_session"))]
    return [(w, str(s)) for w, s in dict.fromkeys(out) if s and re.fullmatch(r"[\w-]{8,80}", str(s))]


def forget(cid, them):
    """The copies of a deleted chat. They stand in a list first, so what doesn't work now is done later, also after KryoSuite was closed."""
    more = [(w, cid, s) for w, s in them if w == "claude" or w == "opencode" and s.startswith("ses")]
    if more:
        with _gone:
            K.jsave(_list(), [list(x) for x in dict.fromkeys(_waiting() + more)])
        for _ in range(6):          # it may be ending just now
            clear()
            if not any(x in _waiting() and x[0] == "claude" for x in more):
                break
            time.sleep(1)


def _list():
    return os.path.join(K.DATA, "copies-to-go.json")


def _waiting():
    try:
        with open(_list(), encoding="utf-8") as f:
            return [tuple(map(str, x)) for x in json.load(f) if isinstance(x, list) and len(x) == 3 and re.fullmatch(r"[\w-]{8,80}", str(x[2]))]
    except (OSError, ValueError):
        return []


def _claude_gone(cid, sid):
    """Claude Code's copy goes into the trash beside the chat."""
    for p in glob.glob(os.path.join(places_of("claude"), "*", sid + ".jsonl")) + glob.glob(os.path.join(places_of("claude"), "*", sid)):
        to = os.path.join(K.DATA, "trash", "claude-%s-%s" % (cid, os.path.basename(p)))
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            os.replace(p, to if not os.path.exists(to) else to + "-%d" % time.time())
        except OSError:
            return False
    return True


def _all_messages(at):
    """Every page, or None when one couldn't be read."""
    out, more = [], ""
    for _ in range(2000):
        r = K.oc_api("GET", at + "/message" + more)
        if not isinstance(r, dict) or not isinstance(r.get("data"), list):
            return None
        out += r["data"]
        nxt = (r.get("cursor") or {}).get("next")
        if not nxt or not r["data"]:
            return out
        more = "?cursor=" + urllib.parse.quote(str(nxt), safe="")
    return None


def _opencode_gone(cid, sid):
    """OpenCode's copy is written into the trash, all of it, and only then deleted by OpenCode itself."""
    at, there = "/api/session/" + sid, lambda: K.oc_api("GET", "/api/session/active") is not None
    if not there():
        return False
    has = (K.oc_api("GET", at) or {}).get("data")
    if not has:
        return there()              # it answers, and doesn't know this one any more
    said = _all_messages(at)
    if said is None:
        return False
    try:
        os.makedirs(os.path.join(K.DATA, "trash"), exist_ok=True)
        K.jsave(os.path.join(K.DATA, "trash", "opencode-%s-%s.json" % (cid, sid)), {"session": has, "messages": said})
    except OSError:
        return False
    K.oc_api("DELETE", at)
    return not (K.oc_api("GET", at) or {}).get("data") and there()


def clear():
    import oc_home
    with _gone:
        todo = _waiting()
        if not todo:
            return
        oc = K.places.tool("opencode") and (K.places.mine or oc_home.alive())
        left = [x for x in todo if not (_claude_gone(*x[1:]) if x[0] == "claude" else oc and _opencode_gone(*x[1:]))]
        if left != todo:
            K.jsave(_list(), [list(x) for x in left])


def _base(sid):
    """The folder this conversation of OpenCode counts from, as OpenCode itself says it. '' = it doesn't."""
    if not _bases.get(sid):
        d = (K.oc_api("GET", "/api/session/%s" % sid, 5) or {}).get("data") or {}
        _bases[sid] = str((d.get("location") or {}).get("directory") or "")
    return _bases[sid] if os.path.isabs(_bases[sid]) else ""


def _chat_of(sid):
    """A helper that OpenCode started has a number of its own: its parent's chat is asked. A new chat's number is known a moment later."""
    end = time.time() + 10
    while True:
        s = sid
        for _ in range(4):
            if s in OPEN:
                return OPEN[s]
            d = (K.oc_api("GET", "/api/session/%s" % s, 5) or {}).get("data") or {}
            s = str(d.get("parentID") or "")
            if not s.startswith("ses"):
                break
        if time.time() > end:
            return None
        time.sleep(.2)


def door(port=0):
    """(address, key). Everything that goes wrong here leaves the question open, and OpenCode refuses the step."""
    if _door:
        return _door["url"], _door["key"]
    key = secrets.token_urlsafe(32)

    class D(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            out = {"effect": "", "message": ""}
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not secrets.compare_digest(self.headers.get("X-Kryo-Key") or "", key) or n > 2_000_000:
                    self.send_error(403)
                    return
                q = json.loads(self.rfile.read(n))
                sid = str(q.get("sessionID") or "")
                ask = _chat_of(sid)
                if ask:
                    out["effect"], out["message"] = ask("oc_" + secrets.token_hex(4), str(q.get("action") or "?"), [str(x) for x in q.get("resources") or []], dict(q.get("metadata") if isinstance(q.get("metadata"), dict) else {}, _base=_base(sid)))
            except Exception as e:
                K.log("opencode question ERR %r" % e)
            b = json.dumps(out).encode("utf-8")
            try:
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            except OSError:
                pass                # it went away while the question was open
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), D)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    _door.update(url="http://127.0.0.1:%d/" % s.server_address[1], key=key, srv=s)
    return _door["url"], key


# lies beside OpenCode's settings in KryoSuite's data. The address and the key are taken out of the surroundings at once, so nothing OpenCode starts sees them.
PLUGIN = '''const { url, key } = (globalThis.__kryoAsk ??= { url: process.env.KRYO_ASK_URL, key: process.env.KRYO_ASK_KEY })      // OpenCode loads this file once for each folder
delete process.env.KRYO_ASK_URL
delete process.env.KRYO_ASK_KEY
export default {
  id: "kryosuite-asks",
  setup: async (ctx) => {
    await ctx.permission.hook("evaluate", async (e) => {
      if (e.effect !== "ask" || !url) return
      try {
        const r = await fetch(url, { method: "POST", headers: { "X-Kryo-Key": key }, timeout: false, body: JSON.stringify({ sessionID: e.sessionID, action: e.action, resources: e.resources, metadata: e.metadata }) })
        const a = await r.json()
        if (a.effect === "allow" || a.effect === "deny") { e.effect = a.effect; if (a.message) e.message = a.message }
      } catch {}
    })
  },
}
'''
