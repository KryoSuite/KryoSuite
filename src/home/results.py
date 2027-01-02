# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""results.py (0.2.20): the next step for a finished result, with one click. The page names the step and the file, so no model has to guess which file is meant.
A step is an ordinary message with an ordinary answer: it stays in the chat, shows how far it is, and Stop ends it."""
import json, os, re, threading, time, urllib.error, urllib.request, uuid
import create_api, filing, places
K = None
PIC, SOUND, VIDEO = create_api.PIC, create_api.SOUND, create_api.VIDEO
# step: (the tool's name in the chat, kinds of files, pipe in Create or "", what is said while it works, what is said at the end)
STEPS = {"change": ("edit_image", PIC, "", "I'm changing your picture now.", "Here is the changed picture. The one before is still there."),
         "bigger": ("enlarge_image", PIC, "", "I'm making your picture bigger now.", "Here it is, bigger and sharper. The one before is still there."),
         "video": ("make_video", PIC, "", "I'm making a video of your picture now.", "Here is the video of your picture."),
         "model3d": ("make_3d", PIC, "3d_picture", "I'm turning your picture into a 3D model now.", "Here is your picture as a 3D model."),
         "addsound": ("make_sound", VIDEO, "foley", "I'm making the sound for your video now.", "Here is the video with its sound."),
         "split": ("split_song", SOUND, "split", "I'm splitting the song into its instruments now.", "Here is every instrument in a file of its own.")}
MOVE = "The picture comes to life with calm, natural movement. The camera stays almost still."
WAIT = "Still looking what is ready on this PC."


def start(k):
    global K
    K = k


def _engine():
    r = create_api.READY
    return next((e for e in ("trellis2", "hunyuan") if not r.get("3d:" + e)), "trellis2")


def ready():
    """{step: "" = ready, or the plain sentence why not}"""
    off, say = K.ui_off(), lambda t: places.WORDS.get(t, "This is not on this PC.")
    pic = lambda x: say("pictures") if "pictures" in off else "The picture maker on this PC can't do this yet." if x in off else ""
    out = {"change": pic("no-edit"), "bigger": pic("no-bigger"), "video": say("video") if "video" in off else ""}
    for k, t in (("model3d", "3d"), ("addsound", "sound"), ("split", "split")):
        pid = STEPS[k][2]
        out[k] = say(t) if t in off else WAIT if not create_api.READY else create_api.READY.get(pid) or (create_api.READY.get("3d:" + _engine()) if k == "model3d" else "") or ""
    return out


def named(b):
    """The step a message brings along, checked: {"id", "path"} or None."""
    s = b.get("step")
    if not isinstance(s, dict) or not isinstance(s.get("id"), str) or s["id"] not in STEPS or not isinstance(s.get("path"), str) or len(s["path"]) > 1000:
        return None
    return {"id": s["id"], "path": s["path"]}


def _file(p, kinds):
    p = filing.now(p)
    if not K.allowed_file(p):
        raise create_api.Plain("That file isn't in a folder I may use.")
    if os.path.splitext(p)[1].lower() not in kinds:
        raise create_api.Plain("That kind of file doesn't work here.")
    if not os.path.isfile(p):
        raise create_api.Plain("That file isn't there any more. It was moved or deleted.")
    return os.path.abspath(p)


def _maker(chat, sid, p, words, emit, key, row, jid):
    """Pictures and videos: the makers' own doors, the same ones the Gallery uses. -> (text, files)"""
    if create_api.game_running():
        return "Not done: " + create_api.GAME_FIRST, []
    if sid == "video":
        door, url, req = create_api.VIDEO_GATEWAY, "/api/studio/video", {"prompt": MOVE, "original_text": MOVE, "image_path": p}
        kind, plan = "video", lambda: create_api.video_plan(req)
    else:
        door, url, req = create_api.GATEWAY, "/api/studio/tool", {"tool": "precise_edit" if sid == "change" else "upscale_image", "image_path": p}
        if sid == "change":
            req["prompt"] = words        # exactly as they were typed
        kind, plan = "picture", lambda: create_api.tool_plan(req["tool"], req)[1]
    try:
        plan = plan()
    except Exception:       # only for saying how long it takes
        plan = {"engine": "other"}
    box = {}

    def work():
        try:
            create_api.wake("video" if sid == "video" else "pictures")
            with urllib.request.urlopen(urllib.request.Request(door + url, data=json.dumps(req).encode(), headers={"Content-Type": "application/json"}), timeout=7200) as r:
                box["path"] = json.loads(r.read()).get("path")
        except urllib.error.HTTPError as e:
            box["bad"] = K.gateway_error(e)[:300]
        except Exception as e:
            box["bad"] = "The maker didn't answer." if isinstance(e, OSError) else str(e)[:300]
    with create_api.Making(kind, plan, STEPS[sid][3], lambda t: emit("notice", t), row, jid) as mk:
        th = threading.Thread(target=work, daemon=True)
        th.start()
        while th.is_alive() and key not in K.state["stops"]:
            th.join(0.2)
        mk.good = bool(box.get("path"))
    if th.is_alive():
        try:
            import local_api
            local_api.cancel_job(jid)         # the maker lets go of it, too
        except Exception as e:
            K.log("RESULT STEP stop ERR %r" % e)
        return "Not done: the user pressed Stop.", []
    if box.get("path"):
        return "Made: " + box["path"], [box["path"]]
    return "Error: " + (box.get("bad") or "The maker gave nothing back."), []


def _create(chat, sid, p, emit, key, row):
    """3D, sound for a video, splitting a song: one job in Create's own line."""
    import magic_api
    pid = STEPS[sid][2]
    f = {"3d_picture": {"picture": p, "engine": _engine()}, "foley": {"video": p}, "split": {"song": p}}[pid]
    res = magic_api._make(chat, pid, f, chat.setdefault("_step_job", {}), pid + "|" + p, emit, key, row, STEPS[sid][3])
    if isinstance(res, str):
        return res, []
    chat.pop("_step_job", None)
    d, it = res
    files = [os.path.join(d, it["main"])] + [os.path.join(d, v) for v in it["files"].values() if v != it["main"]]
    return "Made: " + "\n".join(files) + ("\nNote: " + it["note"] if it.get("note") else ""), files


ADDED = """A person wants a picture changed and added another picture to show what they mean. Their words: "%s"
Say in one sentence of at most 40 words what of the added picture matters for this change: the thing, its colours, shape and material. Only what can be seen. Begin with the thing itself. Write nothing else."""


def added(chat, m, words):
    """0.2.24: "Change it", and a picture was added to the message. The picture maker takes only one, so what the added one shows is put into words. -> (the words for the maker, a sentence for the person or "")"""
    import showme
    pics = [x for x in m.get("content") or [] if isinstance(x, dict) and x.get("type") == "image_url"] if isinstance(m.get("content"), list) else []
    if not pics:
        return words, ""
    model, said = K.answer_model(chat), ""
    try:
        if showme.sees(model):
            said = re.sub(r"\s+", " ", K.quick(model, [{"type": "text", "text": ADDED % words[:900].replace('"', "'")}] + pics[:2], 200) or "").strip(" \"")
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("RESULT STEP added picture: %s" % type(e).__name__)
    if len(said) < 8:
        return words, "I couldn't use the picture you added, only your words. Say in words what it should look like."
    return "%s\n(As in the picture that was added: %s)" % (words.rstrip(), said[:400]), "From the picture you added I took this: %s" % said[:400]


def first(chat, emit, key):
    """Before the model is asked: the last message is one of these steps, so it is done right here. True = the answer is given."""
    m = next((m for m in reversed(chat.get("messages") or []) if m.get("role") == "user" and not m.get("auto")), None)
    s = named(m or {})
    ms = chat.get("messages") or []
    if not s or any(x.get("role") == "assistant" and x.get("complete") for x in ms[next(i for i, x in enumerate(ms) if x is m) + 1:]):     # done already: only our own notes came after it
        return False
    import showme
    tool, kinds, pid, _, said = STEPS[s["id"]]
    if any(x.get("role") == "tool" and str(x.get("content")).startswith("Made: ") for x in ms[next(i for i, x in enumerate(ms) if x is m) + 1:]):      # it was made, only the last sentence is missing: a restart came between
        return showme._say(chat, emit, said)
    c = m.get("content")
    words = c if isinstance(c, str) else next((x.get("text", "") for x in c if x.get("type") == "text"), "")
    cid, jid, args = "step-" + uuid.uuid4().hex[:8], "tool-%d" % int(time.time() * 1000), {"file": s["path"]}
    row = K.state["jobs"][jid] = {"tool": tool, "title": tool.replace("_", " "), "owner": "kryosuite", "kind": "video" if tool == "make_video" else "tool", "stage": "", "chat": chat["id"], "hidden": bool(chat.get("test")), "started": time.time(), "state": "running", "status": "running"}
    chat["messages"].append({"role": "assistant", "content": "", "tool_calls": [{"id": cid, "type": "function", "function": {"name": tool, "arguments": json.dumps(args, ensure_ascii=False)}}]})
    emit("tool_start", {"id": cid, "tool": tool, "args": args}); more = ""
    try:
        if s["id"] == "change":
            words, more = added(chat, m, words)
        p = _file(s["path"], kinds)
        why = ready().get(s["id"])
        if why:
            raise create_api.Plain(why)
        text, files = _create(chat, s["id"], p, emit, key, row) if pid else _maker(chat, s["id"], p, words, emit, key, row, jid)
    except create_api.Plain as e:
        text, files = "Error: %s" % e, []
    except Exception as e:
        K.log("RESULT STEP ERR %r" % e)
        text, files = "Error: That did not work.", []
    if row["state"] == "running":
        row["state"] = "done" if files else "error"
    row.update(status=row["state"], ended=time.time(), stage="ready" if files else "stopped")
    emit("tool_end", {"id": cid, "tool": tool, "text": text[:4000], "images": [], "paths": files[:1]})
    chat["messages"].append({"role": "tool", "tool_call_id": cid, "name": tool, "content": text})
    K.save_chat(chat)       # at once, so a restart never makes it a second time
    if not chat.get("test"):
        K.publish("job", dict(row, id=jid), chat["id"])
    if key in K.state["stops"]:
        K.save_chat(chat)
        raise K.StoppedByUser()
    if not files:
        said = re.sub(r"^(Error|Not done): ", "", text) + " Nothing was changed."
    note = re.search(r"\nNote: (.+)", text)
    return showme._say(chat, emit, said + (" " + note.group(1) if note else "") + (" " + more if more and files else ""))


# ---------------------------------------------------------------- an answer as a Word document
def _plain(t):
    """The answer without its marks (stars, hashes), line by line. What stands in a code block stays as it is."""
    out, code = [], False
    for x in str(t).replace("\r", "").split("\n"):
        if re.match(r"\s*(```|~~~)", x):
            code = not code
            continue
        if not code:
            if re.fullmatch(r"\s*\|?[\s:|-]*-{3,}[\s:|-]*\|?\s*", x):
                continue        # the line under a table's head, or a dividing line
            x = re.sub(r"^\s{0,3}#{1,6}\s+", "", x)
            x = re.sub(r"^(\s*)[*+-]\s+", lambda m: m.group(1) + "\u2022 ", x)
            x = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), x)
            x = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"\1", x)
            x = re.sub(r"`([^`]+)`", r"\1", x)
            x = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", x)
            if re.match(r"\s*\|.*\|\s*$", x):
                x = "\t".join(c.strip() for c in x.strip().strip("|").split("|"))
        out.append(x)
    return "\n".join(out).strip()


def document(b):
    """POST /api/result-document {chat, text} -> {"path", "name"}. A new file each time, nothing is ever overwritten."""
    import filetext, moveit
    text = _plain(b.get("text") or "")
    if not text:
        raise create_api.Plain("There is no text in this answer.")
    chat = K.load_chat(str(b.get("chat") or "")) if re.fullmatch(r"[\w-]{1,80}", str(b.get("chat") or "")) else None
    private = bool(b.get("private") or (chat or {}).get("private"))
    head = "Document" if private else next((x.strip("\u2022 \t") for x in text.split("\n") if x.strip()), "")
    name = " ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f.]', " ", head).split())[:50].strip() or "Document"
    if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", name):
        name = "Document"
    raw = filetext.docx(text)
    p = filing.place("Documents", "", ".docx", (chat or {}).get("project") or None, name)
    with open(p, "wb") as f:
        f.write(raw)
    moveit.aside.given(b.get("chat"), private, p)
    return {"path": p, "name": os.path.basename(p)}
