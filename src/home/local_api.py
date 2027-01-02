# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# local_api.py - KryoSuite's door for other programs on this PC: 127.0.0.1 only, and only with the key from
# data\api-token.txt. Runs inside the KryoSuite server
# process (shares its chats, jobs, live event bus). Never moves model or window focus on its own.
import sys, json, os, re, secrets, subprocess, threading, time, urllib.parse, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import places

VERSION = "1.2.0"
PORT = places.port("local")
K = None  # the KryoSuite server module
TOKEN_FILE = places.at("KryoSuite", "data", "api-token.txt")
STAGES = ("queued", "plan", "switch", "code", "test", "review", "ready")
SWITCH_MODE = places.at("stack", "modes", "Switch-Mode.ps1")
DESK_MODE = places.at("stack", "desk-mode", "Desk-Mode.ps1")
MODE_LOCK = threading.Lock()
NAME = {"work": "AI", "desk": "Shared", "game": "Sidekick"}      # what people see; the calls keep the old words

# Measured (greedy, Discord + Brave open). write = tokens/s, read = prompt tokens/s at ~6K tokens.
MODEL_INFO = {
    "work-fast": ("Fast", "work", False, 60.4, 992), "work-long": ("Long documents", "work", False, 37.8, 1290),
    "work-be": ("Fast uncensored (BE)", "work", True, 47.4, 347), "work-max": ("Max quality", "work", False, 29.9, 382),
    "work-max-free": ("Max quality uncensored", "work", True, 24.0, 332), "work-deep": ("Deep thinker", "work", False, 10.7, 544),
    "work-deep-free": ("Deep thinker uncensored", "work", True, 7.2, 609),
    "desk-small": ("Desk: quick 9B (second card only)", "desk", True, 42.6, 1599), "desk-qwen4-be": ("Desk: 35B uncensored (second card + RAM)", "desk", True, 14.9, 260),
    "desk-qwen4": ("Desk: 35B official (second card + RAM)", "desk", False, None, None),
}
MODEL_INFO.update({k: tuple(v) for k, v in places.get("local_models", {}).items()})


def token():
    os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
    if not os.path.exists(TOKEN_FILE):
        open(TOKEN_FILE, "w", encoding="utf-8").write(secrets.token_urlsafe(32))
    return open(TOKEN_FILE, encoding="utf-8-sig").read().strip()


def game_running():
    import create_api
    return create_api.game_running()


def lock_blocks(owner):
    lk = K.engine_lock_owner()
    if not lk or lk["age_s"] > 4 * 3600:
        return None
    if lk["owner"].lower().startswith(owner.lower()):
        return None
    return lk


def do_mode(mode, model, source):
    """Returns (status, reason). status: started | queued | refused."""
    if not places.mine:
        import modes
        return modes.switch(mode, source)
    if mode not in ("work", "game", "desk"):
        return "refused", "unknown mode (work, game or desk)"
    if game_running() and mode != "game":
        return "refused", K.create_api.GAME + " is running"
    if K.reply_streaming():
        return "refused", "a reply is in progress - try again when it finishes"
    lk = lock_blocks(source)
    if lk:
        return "refused", "engine is busy (%s)" % lk["text"][:80]
    import create_api
    if create_api.GATE.making:
        return "refused", create_api.GATE.making + " - try again when it is ready"
    if not MODE_LOCK.acquire(blocking=False):
        return "refused", "KryoSuite is already switching"
    if mode == "desk":
        args = ["-File", DESK_MODE] + (["-Model", model] if model else [])
    else:
        args = ["-File", SWITCH_MODE, "-Mode", mode] + (["-Model", model] if model and mode == "work" else [])
    jid = new_job("mode", "Switching to %s%s" % (NAME[mode], (" (%s)" % model) if model else ""), source, stage="switch")

    def run():
        try:
            with create_api.Making("mode", create_api.mode_plan(mode, model if mode != "game" else None), "Switching to %s now." % NAME[mode], None, K.state["jobs"][jid], jid, True) as mk:
                import runner
                for eid, cfg in K.engines.singles().items():      # an engine of its own isn't in the shared engine's list, so the script would leave it on the card
                    if model not in (cfg.get("models") or {}):
                        K.engines.stop(eid, cfg, log=K.log)
                r = runner.quiet(["powershell", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-WindowStyle", "Hidden"] + args,
                                   capture_output=True, text=True, timeout=900, creationflags=K.NOWIN)
                mk.good = r.returncode == 0
            last = (r.stdout.strip().splitlines() or [""])[-1]
            update_job(jid, {"status": "done" if r.returncode == 0 else "failed", "stage": "ready" if r.returncode == 0 else "switch",
                             "progress": 1.0, "detail": last[:300]})
        except Exception as e:
            update_job(jid, {"status": "failed", "detail": str(e)})
        finally:
            MODE_LOCK.release()
    threading.Thread(target=run, daemon=True).start()
    return "started", jid


# ---------- jobs (shared with the KryoSuite jobs drawer) ----------
def new_job(kind, title, owner, stage="queued", abort_url=None):
    jid = "j" + uuid.uuid4().hex[:10]
    K.state["jobs"][jid] = {"tool": title, "title": title, "kind": kind, "owner": owner, "stage": stage, "progress": 0.0,
                            "state": "running", "status": "running", "started": time.time(), "abort_url": abort_url}
    K.publish("job", dict(K.state["jobs"][jid], id=jid))
    return jid


LISTENERS = 0  # open /events streams on 3200 (= somebody listens)


def cancel_job(jid):
    """Shared by /jobs/{id}/cancel and the KryoSuite window's Cancel button."""
    j = K.state["jobs"].get(jid)
    if not j:
        return 404, {"error": "job not found"}
    if jid.startswith("create-"):
        import create_api
        return create_api.cancel(jid)
    local_abort = j.get("abort_url") and str(j["abort_url"]).startswith(("http://127.0.0.1", "http://localhost"))
    if j.get("owner", "kryosuite") not in ("kryosuite",) and not j.get("chat") and not local_abort:
        return 409, {"error": "this job belongs to %s and has no way to stop it from here yet" % j.get("owner")}
    if jid.startswith("mashup-"):
        import music
        if j.get("state") != "running" or not music.stop_making(("mix",)):
            return 409, {"error": "That one is already finished."}
        if music.mashup_status()["running"]:
            return 409, {"error": "It is still stopping. Try again in a moment."}
        if not music.mashup_status()["stopped"]:
            return 409, {"error": "That one is already finished."}
        update_job(jid, {"status": "cancelled", "stage": "Stopped by you"})
        return 200, {"ok": True}
    if j.get("kind") == "mode":
        return 409, {"error": "This one can't be stopped part-way. It finishes by itself."}
    k = None
    if not places.mine:
        import create_api
        k = create_api.maker_of(j.get("tool")) if j.get("state") == "running" else None
        if k and create_api.shared(k, jid, j.get("chat")):        # before anything is stopped
            return 409, {"error": "The same maker is working on something else too, so this one can't be stopped alone yet. \"Kill everything\" stops both."}
    if j.get("chat"):
        K.state["stops"].add(j["chat"])
    if k:         # an added maker: ended with its engine, it starts again by itself
        update_job(jid, {"status": "cancelled", "stage": "Stopped by you"})
        places.end([k])
        return 200, {"ok": True}
    if jid.startswith("tool-") and places.mine:  # Gallery tools run in the picture maker
        try:
            K.http("POST", places.url("comfy") + "/interrupt", {}, timeout=10)
        except Exception:
            pass
    if local_abort:
        try:
            K.http("POST", j["abort_url"], {}, timeout=10)
        except Exception:
            pass
    update_job(jid, {"status": "cancelled"})
    return 200, {"ok": True}





def update_job(jid, patch):
    j = K.state["jobs"].get(jid)
    if not j:
        return None
    for k in ("progress", "stage", "detail", "eta_s", "title"):
        if k in patch:
            j[k] = patch[k]
    if patch.get("status") in ("done", "failed", "cancelled"):
        j["status"] = j["state"] = patch["status"] if patch["status"] != "cancelled" else "cancelled"
        j["ended"] = time.time()
    K.publish("job", dict(j, id=jid))
    return j


# ---------- background tasks (text from another program -> a KryoSuite chat run in the background) ----------
def run_task(chat, text, source, jid):
    wrong = []

    def emit(ev, data):
        if ev == "error":  # run_turn reports errors as events, it does not raise
            wrong.append(str(data)[:300])
        if ev == "tool_start":
            update_job(jid, {"stage": "code", "detail": "using " + str(data.get("tool", "")).split("__")[-1]})
    # never swap the model under a reply in progress: wait for other replies on a different model
    t0 = time.time()
    while any(a.get("busy") and a.get("model") != chat.get("model") for a in K.ACTIVE.values()) and time.time() - t0 < 1800:
        time.sleep(2)
    while lock_blocks(source) and time.time() - t0 < 3600:
        update_job(jid, {"stage": "queued", "detail": "waiting for the engine (%s)" % K.engine_lock_owner()["text"][:60]})
        time.sleep(5)
    update_job(jid, {"stage": "plan", "detail": "working"})
    cid = chat["id"]; held = K.claim(cid)
    while not held:                      # somebody else is being answered in this chat: this one is next
        if K.state.get("quitting"):
            return
        time.sleep(.5); held = K.claim(chat["id"])
    try:
        chat = K.wait_chat(chat["id"], lambda: chat["id"] in K.state.get("deleted", ()))          # as it is now: somebody may have written in it meanwhile
        if not chat:
            raise RuntimeError("This chat is not there any more.")
    except Exception as e:
        K.release(cid, held); update_job(jid, {"status": "failed", "detail": str(e)}); return
    try:
        K.run_turn(chat, {"text": text, "source": source}, emit)
        update_job(jid, {"status": "failed", "detail": wrong[-1]} if wrong else {"status": "done", "stage": "ready", "progress": 1.0})
    except Exception as e:
        update_job(jid, {"status": "failed", "detail": str(e)})


def msg_view(i, m):
    c = m.get("content")
    text = c if isinstance(c, str) else " ".join(p.get("text", "") for p in (c or []) if isinstance(p, dict) and p.get("type") == "text")
    kind = "tool" if m["role"] == "tool" else "text"
    return {"index": i, "role": m["role"], "text": text, "kind": kind, "time": m.get("time"), "source": m.get("source"),
            "tool": m.get("name"), "tool_calls": [tc["function"]["name"] for tc in m.get("tool_calls", [])] or None}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def authed(self):
        h = self.headers.get("Authorization", "")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("token", [""])[0]
        if secrets.compare_digest(h.replace("Bearer ", "").strip() or q, token()):
            return True
        self.send(401, {"error": "missing or wrong token (see %s)" % TOKEN_FILE})
        return False

    def body(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(u.query)
        if u.path == "/health":
            return self.send(200, {"name": "KryoSuite", "version": VERSION, "status": "ok", "time": time.time()})
        if not self.authed():
            return
        try:
            if u.path == "/state":
                s = K.snapshot()
                since = int((qs.get("since") or ["0"])[0] or 0)
                if since:
                    s["events"] = [e for e in K.BUS["ring"] if e["seq"] > since]
                    s["events_complete"] = not K.BUS["ring"] or K.BUS["ring"][0]["seq"] <= since + 1
                s["engine_busy"] = bool(s["reply_streaming"] or K.engine_lock_owner() or MODE_LOCK.locked())
                s["queue"] = [j for j in s["jobs"] if j.get("stage") == "queued" and j.get("state") == "running"]
                return self.send(200, s)
            if u.path == "/events":
                since = int((qs.get("since") or [self.headers.get("Last-Event-ID") or "0"])[0] or 0)
                global LISTENERS
                LISTENERS += 1
                try:
                    return K.sse_loop(self, since)
                finally:
                    LISTENERS -= 1
            if u.path == "/chats":
                return self.send(200, K.list_chats()[:200])
            m = re.match(r"^/chats/([\w-]+)/messages$", u.path)
            if m:
                c = K.load_chat(m.group(1))
                if not c:
                    return self.send(404, {"error": "chat not found"})
                since = int((qs.get("since") or ["0"])[0] or 0)
                return self.send(200, {"chat": c["id"], "title": c.get("title"), "count": len(c["messages"]),
                                       "messages": [msg_view(i, x) for i, x in enumerate(c["messages"]) if i >= since and not x.get("auto")]})
            if u.path == "/jobs":
                return self.send(200, K.all_jobs())
            if u.path == "/models":
                out = []
                for mm in K.models():  # layer-agnostic: one model table (KryoSuite models.json via K.models)
                    info = MODEL_INFO.get(mm["id"])  # old measured read speeds only
                    grp = (mm.get("group") or "").lower()
                    mode = mm.get("mode") or ("desk" if grp.startswith("desk") else "game" if grp.startswith("game") else "work")
                    out.append({"id": mm["id"], "label": mm.get("label") or mm["id"], "mode": mode, "uncensored": bool(mm.get("uncensored")),
                                "write_tps": mm.get("speed"), "speed_measured": bool(mm.get("speed_measured")), "label_plain": mm.get("label") or mm["id"],
                                "read_tps": info[4] if info else None, "engine": mm.get("engine") or "router",
                                "ctx": mm["ctx"], "vision": mm["vision"], "status": mm["status"]})
                return self.send(200, out)
            if u.path == "/features":
                import features
                return self.send(200, features.build(K))
            if u.path == "/features/version":
                import features
                return self.send(200, {"version": features.version()})
            if u.path == "/mcp":
                cfg = json.load(open(K.MCP_CFG, encoding="utf-8-sig"))["servers"].get("kryosuite", {})
                return self.send(200, {"name": "kryosuite", "transport": "stdio", "command": cfg.get("command"), "args": cfg.get("args"),
                                       "claude_code_config": K.STUDIO_MCP_JSON})
            self.send(404, {"error": "not found"})
        except Exception as e:
            self.send(500, {"error": str(e)})

    def do_PATCH(self):
        if not self.authed():
            return
        m = re.match(r"^/jobs/([\w-]+)$", urllib.parse.urlparse(self.path).path)
        if not m:
            return self.send(404, {"error": "not found"})
        b = self.body()
        if "stage" in b and b["stage"] not in STAGES:
            return self.send(400, {"error": "stage must be one of " + ", ".join(STAGES)})
        j = update_job(m.group(1), b)
        return self.send(200 if j else 404, j or {"error": "job not found"})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if not self.authed():
            return
        try:
            b = self.body()
            if u.path == "/chats":
                c = {"id": uuid.uuid4().hex[:12], "title": b.get("title", ""), "messages": [], "created": time.time(), "source": b.get("source", "companion"),
                     "model": b.get("model") or K.loaded_or_default(), "harness": "direct", "kind": b.get("kind", "chat"),
                     "groups": K.groups_of(b), "thinking": K.settings()["thinking"], "skills": []}
                K.save_chat(c)
                K.publish("chat_created", {"id": c["id"], "title": c["title"], "source": c["source"]}, c["id"])
                return self.send(200, {"id": c["id"]})
            m = re.match(r"^/chats/([\w-]+)/messages$", u.path)
            if m:
                c = K.load_chat(m.group(1))
                if not c:
                    return self.send(404, {"error": "chat not found"})
                no = K.nolimits.refuse(self, "/api/send", {"chat_id": c["id"]})
                if no:
                    return self.send(403, {"error": no})
                role = b.get("role", "user")
                if role not in ("user", "assistant", "tool"):
                    return self.send(400, {"error": "role must be user, assistant or tool"})
                msg = {"role": role if role != "tool" else "assistant", "content": b.get("text", ""), "time": time.time(), "source": b.get("source", "companion")}
                if b.get("model"):
                    msg["model"] = b["model"]
                if b.get("kind") == "tool" or role == "tool":
                    msg["content"] = "[tool] " + msg["content"]
                    msg["tool_note"] = True
                c["messages"].append(msg)
                K.save_chat(c)
                K.publish("message", {"index": len(c["messages"]) - 1, "role": role, "text": msg["content"][:4000], "source": msg["source"]}, c["id"])
                return self.send(200, {"index": len(c["messages"]) - 1})
            if u.path == "/jobs":
                jid = new_job(b.get("kind", "task"), b.get("title", "job"), b.get("owner", "companion"), b.get("stage", "queued"), b.get("abort_url"))
                return self.send(200, {"id": jid})
            m = re.match(r"^/jobs/([\w-]+)/cancel$", u.path)
            if m:
                code, res = cancel_job(m.group(1))
                return self.send(code, res)
            if u.path == "/open":
                view = b.get("view")
                if view not in ("chat", "project", "job"):
                    return self.send(400, {"error": "view must be chat, project or job"})
                K.publish("open_view", {"view": view, "id": b.get("id"), "from": b.get("from", "companion")})
                return self.send(200, {"ok": True, "note": "shown in the KryoSuite window if it is open; focus is not taken"})
            if u.path == "/locate":
                import features
                f = features.find(K, b.get("id", ""))
                if not f:
                    return self.send(404, {"error": "unknown feature id; see GET /features"})
                focus = bool(b.get("focus"))  # only when they pressed "Show me"
                K.publish("locate", {"id": f["id"], "name": f["name"], "ui": f.get("ui") or {}, "path": f.get("path"), "from": b.get("from", "companion"), "focus": focus})
                if focus:
                    subprocess.Popen([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "opener.py")], stdin=subprocess.DEVNULL, creationflags=0x08000000)
                return self.send(200, {"ok": True, "id": f["id"], "path": f.get("path"), "focused": focus, "note": "highlighted in the KryoSuite window if it is open"})
            if u.path == "/tasks":
                text = (b.get("text") or "").strip()
                if not text:
                    return self.send(400, {"error": "text required"})
                src = b.get("from", "companion")
                c = {"id": uuid.uuid4().hex[:12], "title": b.get("title") or text.splitlines()[0][:60], "messages": [], "created": time.time(),
                     "source": src, "model": b.get("model") or K.loaded_or_default(), "harness": b.get("harness", "direct"),
                     "kind": b.get("kind", "workflow"), "groups": K.groups_of(b),
                     "thinking": K.settings()["thinking"], "skills": [], "project": b.get("project")}
                K.save_chat(c)
                jid = new_job("task", c["title"], src, "queued")
                K.state["jobs"][jid]["chat"] = c["id"]
                threading.Thread(target=run_task, args=(c, text, src, jid), daemon=True).start()
                return self.send(200, {"chat": c["id"], "job": jid})
            if u.path == "/mode":
                st, info = do_mode(b.get("mode", ""), b.get("model"), b.get("from", "companion"))
                return self.send(200, {"status": st, "job": info} if st != "refused" else {"status": st, "reason": info})
            self.send(404, {"error": "not found"})
        except Exception as e:
            self.send(500, {"error": str(e)})


class Server(ThreadingHTTPServer):
    daemon_threads = True


def start(kmod):
    global K
    K = kmod
    token()
    def watch_features():  # tell listeners when the feature map changes (KryoSuite updated)
        import features, features_guide
        last = features.version()
        try:
            features_guide.write(K)  # AI\HOW-TO-CHANGE-ANYTHING.md/.html
        except Exception:
            pass
        while True:
            time.sleep(10)
            try:
                v = features.version()
                if v != last:
                    last = v
                    K.publish("features", {"version": v})
                    try:
                        features_guide.write(K)
                    except Exception:
                        pass
            except Exception:
                pass
    threading.Thread(target=watch_features, daemon=True).start()
    srv = Server(("127.0.0.1", PORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    K.log("Local API listening on 127.0.0.1:%d" % PORT)
