# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# board.py - KryoSuite "Status" board.
# One JSON file (AI\KryoSuite\data\board.json) holds every project item. Whoever does the work updates it:
#   - KryoSuite's own agent (tool "project_board" in home_server.py). Claude Code and OpenCode have no tool for it
#   - Claude sessions / scripts:  python -I board.py set <item> <status> ["note"]   |  add <section> <item> "title" <status> ["note"]
#   - any local tool: POST http://127.0.0.1:8200/api/board  {"ops":[{"op":"set","id":..,"status":..,"note":..}]}
# The page also shows LIVE facts nobody has to write down: recent setup-log entries, downloads in progress, loaded model.
# Every change writes a plain-English mirror: PROJECT-STATUS.md. Stdlib only (runs under any Python).
import sizes  # one way of counting GB
import json, os, sys, time, re, glob, threading, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # also when started on its own with -I
import places

AI = places.at()
BOARD = places.at("KryoSuite", "data", "board.json")
MIRROR = places.get("board_mirror") or places.at("KryoSuite", "data", "PROJECT-STATUS.md")
SETUP_LOG = places.at("setup-log.txt")
STATUSES = {  # id: (label, order) - order = how the page sorts inside a section
    "waiting": ("Waiting on you", 0), "active": ("In progress", 1), "next": ("Queued / test night", 2),
    "idea": ("Idea", 3), "paused": ("Paused", 4), "done": ("Done", 5), "dropped": ("Dropped", 6)}
ALIASES = {"doing": "active", "in_progress": "active", "progress": "active", "todo": "next", "queued": "next", "planned": "next",
           "blocked": "waiting", "ask": "waiting", "complete": "done", "completed": "done", "finished": "done", "cancelled": "dropped",
           "canceled": "dropped", "skip": "dropped", "hold": "paused"}
_LOCK = threading.Lock()


def _now():
    return time.time()


def norm_status(s):
    s = str(s or "").strip().lower().replace(" ", "_")
    s = ALIASES.get(s, s)
    if s not in STATUSES:
        raise ValueError("status must be one of: " + ", ".join(STATUSES))
    return s


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-")[:48] or "item"


def load():
    for n in range(10):
        try:
            with open(BOARD, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            break
        except PermissionError:         # another program holds it for a moment: never go on with an empty board
            if n == 9:
                raise
            time.sleep(0.05 * (n + 1))
        except ValueError:              # damaged: the old one stays next to it
            os.replace(BOARD, "%s.%s.damaged" % (BOARD, time.strftime("%Y%m%d-%H%M%S")))
            break
    return {"version": 1, "updated": 0, "sections": [], "history": []}


def save(b):
    b["updated"] = _now()
    b["history"] = b.get("history", [])[-400:]
    tmp = BOARD + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(b, f, ensure_ascii=False, indent=1)
    os.replace(tmp, BOARD)  # atomic: the page never reads half a file
    try:
        write_mirror(b)
    except Exception:
        pass


def find(b, item_id):
    for s in b["sections"]:
        for it in s["items"]:
            if it["id"] == item_id:
                return s, it
    return None, None


def section(b, sec, create=True):
    sid = slug(sec)
    for s in b["sections"]:
        if s["id"] == sid or s["name"].lower() == str(sec).lower():
            return s
    if not create:
        return None
    s = {"id": sid, "name": str(sec), "items": []}
    b["sections"].append(s)
    return s


def _why(o, it=None):
    """what waits on the person says in one line what they have to do, and what they answered isn't asked again."""
    if norm_status(o.get("status") or (it or {}).get("status") or "next") != "waiting" or it and it["status"] == "waiting" and not o.get("note"):
        return
    note = str(o.get("note") or "").strip()
    if not note:
        raise ValueError("an entry that waits on the person needs a note: one plain line with what they have to do or decide, and why it waits")
    said = (it or {}).get("answer") or {}
    if said.get("note") == note:
        raise ValueError("the person answered this already: %s. Don't ask the same again" % ANSWERS[said["what"]][1])


def _proof(o, it, by):
    """Done, and a word about how that is known: only then it counts as resolved and leaves the open list. It is never deleted."""
    if it["status"] != "done":
        it.pop("proof", None)
    elif o.get("status") and o.get("note") and not re.fullmatch(r"(?i)\W*(?:done|finished|ok(?:ay)?|ready|completed?)\W*", str(o["note"])):
        it["proof"] = str(o["note"])


ANSWERS = {"done": ("done", "Done"), "later": ("paused", "Not now"), "keep": ("next", "Still want it")}


def answer(iid, what):
    """The person's own click on an entry that waits for them. The note stays."""
    if what not in ANSWERS:
        raise ValueError("unknown answer")
    with _LOCK:
        b = load(); _, it = find(b, iid)
        if not it or it["status"] != "waiting":
            return {"ok": False, "error": "That entry doesn't wait for you any more."}
        st, word = ANSWERS[what]; it.update(status=st, updated=_now(), answer={"what": what, "note": str(it.get("note") or "").strip(), "time": _now()})
        if st == "done":
            it["proof"] = "You said it is done."
        b["history"].append({"time": _now(), "id": iid, "title": it["title"], "from": "waiting", "to": st, "by": "you", "note": "You answered: " + word}); save(b)
    return {"ok": True, "updated": iid, "status": st}


def apply(ops, by="kryosuite"):
    """ops: list of {op: add|set|note|move|remove, id, section?, title?, status?, note?}. Returns list of results."""
    out = []
    with _LOCK:
        b = load()
        for o in ops if isinstance(ops, list) else [ops]:
            op = (o.get("op") or ("add" if o.get("title") and not find(b, o.get("id") or slug(o.get("title")))[1] else "set")).lower()
            iid = o.get("id") or slug(o.get("title", ""))
            sec, it = find(b, iid)
            try:
                if op == "add":
                    if it:  # adding something that exists = update it (agents don't have to check first)
                        op = "set"
                    else:
                        st = norm_status(o.get("status") or "next"); _why(o)
                        s = section(b, o.get("section") or "Other")
                        it = {"id": iid, "title": o.get("title") or iid, "status": st, "note": o.get("note", ""),
                              "created": _now(), "updated": _now(), "by": by}
                        _proof(o, it, by)
                        s["items"].append(it)
                        b["history"].append({"time": _now(), "id": iid, "title": it["title"], "from": None, "to": st, "by": by, "note": it["note"]})
                        out.append({"ok": True, "added": iid})
                        continue
                if not it:
                    out.append({"ok": False, "error": "no item '%s' (use op add with a title)" % iid})
                    continue
                if op == "remove":
                    sec["items"].remove(it)
                    b["history"].append({"time": _now(), "id": iid, "title": it["title"], "from": it["status"], "to": "removed", "by": by, "note": o.get("note", "")})
                    out.append({"ok": True, "removed": iid})
                    continue
                old = it["status"]; _why(o, it)
                if o.get("status"):
                    it["status"] = norm_status(o["status"])
                if "note" in o and o["note"] is not None:
                    it["note"] = o["note"]
                if o.get("title"):
                    it["title"] = o["title"]
                if o.get("section") and slug(o["section"]) != sec["id"]:
                    sec["items"].remove(it)
                    section(b, o["section"])["items"].append(it)
                it["updated"] = _now()
                it["by"] = by; _proof(o, it, by)
                b["history"].append({"time": _now(), "id": iid, "title": it["title"], "from": old, "to": it["status"], "by": by, "note": o.get("note") or ""})
                out.append({"ok": True, "updated": iid, "status": it["status"]})
            except ValueError as e:
                out.append({"ok": False, "error": str(e)})
        if any(r.get("ok") for r in out):  # nothing changed (only bad requests) = don't touch the file
            save(b)
    return out


def foreign(chat, item_id):
    """Is this an entry that was not written in this chat?"""
    own = set(chat.get("_board") or []) | {x for m in chat.get("messages") or [] if str(m.get("name", "")).endswith("project_board") for x in re.findall(r'"added": "([^"]+)"', str(m.get("content")))}
    return item_id not in own and find(load(), item_id)[1] is not None


def settle(chat, stopped, said=""):
    """An answer is over: what the model itself put on the board for it is not "in progress" any more. Done, stopped, or waiting for the person. Entries from elsewhere, and entries the person asked for or changed, stay as they are. -> did anything change"""
    ms = chat.get("messages") or []; at = max((i for i, m in enumerate(ms) if m.get("role") == "user" and not m.get("auto") and not m.get("mid")), default=0)
    mine, tools = list(chat.get("_board") or []), [m for m in ms[at:] if m.get("role") == "tool"]
    if not re.search(r"(?i)\b(board|status|to-?do list|tafel|tablero|tableau)\b", said or ""):          # "put it on the board": then it is theirs
        for m in tools:
            if str(m.get("name", "")).endswith("project_board"):
                mine += [x for x in re.findall(r'"added": "([^"]+)"', str(m.get("content"))) if x not in mine]
                more = re.findall(r'"updated": "([^"]+)", "status": "active"', str(m.get("content")))
                if more:          # one the model wrote earlier and took up again; never one of the person's own
                    made = {}
                    for h in load().get("history", []):
                        made[h.get("id")] = h.get("by") if h.get("from") is None else made.get(h.get("id"))
                    mine += [x for x in more if x not in mine and made.get(x) == "kryosuite-agent"]
    if not mine:
        return False
    chat["_board"] = mine[-20:]; work = [m for m in tools if not str(m.get("name", "")).endswith("project_board")]; last = next((m for m in reversed(ms[at:]) if m.get("role") == "assistant"), {}); text = last.get("content") if isinstance(last.get("content"), str) else ""
    made = any(re.match(r"(Ready|Changed|Built)\b", str(m.get("content"))) for m in work); no = lambda m: bool(re.match(r"(?i)\W*(?:error|not done|not split|not allowed|not saved|blocked|refused|failed|denied|unknown tool|exit(?: code)?:? -?[1-9])", str(m.get("content"))))
    if stopped or chat.get("_app_left") or not text.strip():
        status, note = "paused", "Stopped before it was finished."
    elif any(str(m.get("content")).lstrip().startswith("Set aside for the owner") for m in work) or re.search(r"(?i)\bI need your OK before\b", text):
        status, note = "waiting", "A step is waiting for your OK in the chat."
    elif re.search(r"(?i)\bpress Continue\b.{0,20}\bgo on\b", text):
        status, note = "paused", "Stopped before it was finished. Press Continue in the chat to go on."
    elif made:          # it was made, whatever the answer asks at its end
        status, note = "done", "Finished."
    elif text.rstrip().endswith("?"):
        status, note = "waiting", "Waiting for your answer in the chat."
    elif work and no(work[-1]):          # every step failed, or the one it all came down to
        status, note = "paused", "Not done: it didn\u2019t work."
    elif work:
        status, note = "done", "Finished."
    else:
        return False          # only talked about: nothing ran, nothing ended
    more = re.match(r"(?i)\W*(?:please )?(?:continue|carry on|go on|keep going|try again|weiter)\b", said or "")
    b = load(); ops = []
    for i in chat["_board"]:
        _, it = find(b, i)
        if it and (it["status"] == "active" or status == "done" and it.get("by") == "answer-end" and (it["status"] == "waiting" or it["status"] == "paused" and (made or more))):          # what is done stays done, whatever is talked about later
            ops.append({"op": "set", "id": i, "status": status, "note": note})
    return bool(ops) and any(x.get("ok") for x in apply(ops, "answer-end"))


# ---------------- live facts (nobody writes these down) ----------------
def recent_log(n=40):
    """Last setup-log entries as {time, tag, text}. The setup log is written for every action, so the page sees all work."""
    try:
        with open(SETUP_LOG, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 60000))
            lines = f.read().decode("utf-8", "replace").splitlines()[1:]
    except Exception:
        return []
    out = []
    for ln in lines:
        m = re.match(r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?)\s+(?:\[([^\]]+)\]\s*)?(.*)$", ln.strip())
        if m:
            txt = re.split(r"\s+UNDO:", m.group(3))[0].strip()
            out.append({"time": m.group(1).replace("T", " "), "tag": m.group(2) or "", "text": txt[:300]})
    return out[-n:][::-1]


def live_facts():
    f = {"downloads": [], "models": [], "lock": None}
    for p in glob.glob(places.at("models", "*", "*.part")) + glob.glob(places.at("models", "*", "*", "*.part")):
        try:
            f["downloads"].append({"file": os.path.basename(p)[:-5], "gb": sizes.gb(os.path.getsize(p)), "folder": os.path.basename(os.path.dirname(p))})
        except Exception:
            pass
    try:
        with urllib.request.urlopen(places.url("engine") + "/models", timeout=2) as r:
            f["models"] = [m["id"] for m in json.load(r).get("data", []) if (m.get("status") or {}).get("value") in ("loaded", "loading", "sleeping")]
    except Exception:
        pass
    try:  # quick port check first - Windows takes ~1 s to refuse a closed local port, which made the Status board slow
        import socket
        with socket.create_connection(("127.0.0.1", places.port("nano")), timeout=0.2):
            pass
        with urllib.request.urlopen(places.url("nano") + "/health", timeout=1) as r:
            f["models"].append("smart-nano")
    except Exception:
        pass
    lk = places.at("stack", "engine.lock")
    if os.path.exists(lk):
        try:
            f["lock"] = open(lk, encoding="utf-8", errors="replace").read(80).split(" ")[0]
        except Exception:
            f["lock"] = "busy"
    return f


def snapshot():
    b = load()
    counts = {k: 0 for k in STATUSES}
    for s in b["sections"]:
        for it in s["items"]:
            counts[it["status"]] = counts.get(it["status"], 0) + 1
    return {"board": b, "statuses": {k: v[0] for k, v in STATUSES.items()}, "counts": counts,
            "log": recent_log(), "live": live_facts(), "mtime": os.path.getmtime(BOARD) if os.path.exists(BOARD) else 0}


def write_mirror(b):
    L = ["# Project status (auto-updated - do not edit)", "", "Live version: KryoSuite > right panel > **Status** tab. Updated %s." % time.strftime("%Y-%m-%d %H:%M"), ""]
    waiting = [(s, it) for s in b["sections"] for it in s["items"] if it["status"] == "waiting"]
    if waiting:
        L += ["## Waiting on you"] + ["- **%s** (%s)%s" % (it["title"], s["name"], " - " + it["note"] if it.get("note") else "") for s, it in waiting] + [""]
    for s in b["sections"]:
        L.append("## " + s["name"])
        for it in sorted(s["items"], key=lambda x: STATUSES.get(x["status"], ("", 9))[1]):
            L.append("- [%s] **%s**%s" % (STATUSES[it["status"]][0], it["title"], " - " + it["note"] if it.get("note") else ""))
        L.append("")
    os.makedirs(os.path.dirname(MIRROR), exist_ok=True)
    with open(MIRROR, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def _cli(a):
    by = os.environ.get("BOARD_BY", "claude")
    if not a or a[0] in ("show", "list"):
        b = load()
        for s in b["sections"]:
            print("== " + s["name"])
            for it in s["items"]:
                print("  %-28s %-8s %s" % (it["id"], it["status"], it["title"]))
        return
    if a[0] == "set":       # set <id> <status> [note]
        print(apply([{"op": "set", "id": a[1], "status": a[2], "note": a[3] if len(a) > 3 else None}], by))
    elif a[0] == "note":    # note <id> <note>
        print(apply([{"op": "set", "id": a[1], "note": a[2]}], by))
    elif a[0] == "add":     # add <section> <id> <title> <status> [note]
        print(apply([{"op": "add", "section": a[1], "id": a[2], "title": a[3], "status": a[4], "note": a[5] if len(a) > 5 else ""}], by))
    elif a[0] == "remove":
        print(apply([{"op": "remove", "id": a[1]}], by))
    elif a[0] == "json":    # json '<ops json>'
        print(apply(json.loads(a[1]), by))
    else:
        print(__doc__ or "usage: show | set <id> <status> [note] | note <id> <text> | add <section> <id> <title> <status> [note] | remove <id> | json <ops>")


if __name__ == "__main__":
    _cli(sys.argv[1:])
