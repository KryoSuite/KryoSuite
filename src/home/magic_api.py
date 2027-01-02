# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""what makes the simple (Magic) screen work without questions or jargon. Used by home_server.run_direct.
1. The real makers (3D model, exact part, song, sound) as chat tools. Before this only the Create tab could use them, so a chat wrote "3D" by hand as a web page.
2. look_at_page: the AI sees its own page or 3D model, and clear faults are fixed before the answer ends.
3. brief: everyday words -> a short technical plan for the chat model. The user's own words always stay in the chat and go to the makers unchanged.
Fully local: pages are looked at in a separate, empty Edge without internet."""
import filing, base64, hashlib, hmac, io, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request, uuid
import create_api, exact, grain, lookup, places, swarm

import show              # is it fit to be shown?

import apps               # real Windows programs
import realthing

K = None                 # home_server (set by start)
WAITING = {}             # chat id -> job id: this chat waits for its own job, so it does not count as "a chat is busy"
WANTS_3D = re.compile(r"\b(3[- ]?d|three[- ]dimensional)\b", re.I)
MAX_LOOKS, MAX_MAKES = 2, 2
MAKERS = {"make_3d": "3d_words", "make_part": "part3d", "make_song": "song", "make_sound": "sound"}
DOING = {"make_3d": "I'm making your 3D model now.", "make_part": "I'm making your 3D part now.", "make_song": "I'm making your song now.", "make_sound": "I'm making your sound now."}
AGAIN = re.compile(r"^\W*(please\s+)?(can you\s+)?(try|do|make|give)?\s*(it|that|this|one|me)?\s*(again|another( one)?|once more|redo( it)?|a new one|retry)\W*(please)?\W*$", re.I)
NEW_THING = re.compile(r"\b(make|create|build|design|print|give|want|need)\b(?!\s+(?:it|its|that|this|these|those|them|him|her|the|your|both)\b).{0,30}\b(a|an|another|new)\b(?!\s+(?:bit|little|lot|tad|touch|few|slightly)\b)|\b(3[- ]?d)\b", re.I)     # "make a red rocket", not "make the ears bigger", "make it a bit taller" or "give it a hat"
FITS = re.compile(r"\b(joints?|brackets?|mounts?|hinges?|clips?|adapters?|spacers?|enclosures?|dovetails?|threads?|screws?|bolts?|gears?|(holder|stand|dock|case|hook|rack) (for|that)|fits?|slides? (together|into|onto|over)|snaps? (together|into|onto)|\d+ ?(mm|cm|inch(es)?))\b", re.I)     # has to fit something: measured, not sculpted
def made_for(o, words):
    """What the test body stands for, but only sizes that were given or looked up. ("a door around 200 x 20 x 300 mm": only the 20 came from the user, the rest was the test block.)"""
    v, said = [float(x) for x in (o.get("cylinder") or o.get("box"))], []
    for m in re.finditer(r"\d+(?:\.\d+)?", words):        # "8 x 5 cm": both are cm
        u = re.match(r"(?:\s*(?:x|by|and|\*|\u00d7)\s*\d+(?:\.\d+)?)*\s*(cm|inch|in\b(?!\s+(?:a|an|the|my|one|total|\d))|\")", words[m.end():], re.I); said.append(float(m.group()) * ({"cm": 10}.get(u.group(1).lower(), 25.4) if u else 1))
    real = [x for x in v if any(abs(x - s) < 0.06 for s in said)]
    if o.get("cylinder"):
        return " x ".join("%g" % x for x in v) + " mm (thickness x length)" if len(real) == 2 else "%g mm thickness" % v[0] if v[0] in real else ""
    return " x ".join("%g" % x for x in real) + " mm" if real else ""


EASY = set("pair d hi hello hey thanks thank bar soap hold holds a an the my our one two please can could would you i we need want like to have make me us create design build print printed printable give do some simple plain nice good strong sturdy small big large 3d model of for in with and that is red blue green white black grey gray yellow orange pink purple brown wooden wood plastic books heavy desk shelf bathroom shower sink kitchen drain drainage slots holes feet mm cm wide tall high long deep x by".split())


def easy_part(words):
    """A plain bookend or soap dish has a proven design that is ready in seconds. ("a bookend" was sculpted for minutes.) One "shaped like an owl" is still sculpted."""
    import exact_recipes
    for r in exact_recipes.FREE.values():
        if re.search(r, words, re.I):
            return not set(re.findall(r"[a-z0-9]+", re.sub(r + r"|\d+(?!d\b)", " ", words.lower(), flags=re.I))) - EASY
    return False


OTHER_JOB = re.compile(r"\b(game|web ?site|web ?page|app|program|tool|story|video)\b", re.I)


def _t(name, text, props, need):
    return {"type": "function", "function": {"name": "make__" + name, "description": text, "parameters": {"type": "object", "properties": props, "required": need}}}


S = lambda d: {"type": "string", "description": d}
N = lambda d: {"type": "number", "description": d}
TOOLS = [
    _t("make_3d", "Make a real 3D model of a thing, creature or character from words (GLB to look at and turn around, STL for 3D printing). ALWAYS use this when the user wants a 3D model of "
       "something you could photograph. Never draw a 3D object by hand in HTML or code instead.", {"words": S("What to make"), "size_mm": N("Longest side in mm for printing, default 100")}, ["words"]),
    _t("make_part", "Make an exact technical part with real measurements for 3D printing (bracket, holder, stand for a device, joint, box, adapter, knob, clip): everything that has to fit together, slide, hold or fit something. Gives GLB, STL and editable code.",
       {"words": S("What the user asked for, with every size they gave. Add nothing: sizes and construction are worked out by the maker"), "object_size": S("Leave this out: the maker looks up the real size of a product by itself. Only fill it in when you have already read the size on a web page in this chat")}, ["words"]),
    _t("make_song", "Make a real song with music and singing.", {"words": S("Style and mood"), "lyrics": S("The words that are sung; leave empty for instrumental"), "seconds": N("Length, default 60")}, ["words"]),
    _t("make_sound", "Make a sound effect or background sound.", {"words": S("The sound"), "seconds": N("Length, default 8")}, ["words"]),
    _t("use_in_page", "Put a finished picture, sound, video or 3D model next to your page, so the page can load it by its file name.", {"path": S("Full path of the finished file"), "name": S("File name to use, for example owl.glb")}, ["path", "name"]),
    _t("look_at_page", "See how a page (.html) or 3D model (.glb) you made really looks, and read its errors. Use it before you say something works.", {"path": S("Full path")}, ["path"]),
    apps.TOOL,          # real Windows programs
]
NAMES = {t["function"]["name"] for t in TOOLS}


def start(k):
    global K
    K = k
    apps.start(k)
    realthing.start(k)
    show.start(sys.modules[__name__])


def tools(chat):
    return [t for t in TOOLS if has(t["function"]["name"])] if {"studio", "files"} & set(chat.get("_groups") or K.groups_of(chat)) else []


def has(tool):
    """Is what this tool needs on this PC?"""
    pid = MAKERS.get(tool.split("__")[-1])
    return not pid or bool(places.tool(create_api.NEEDS[pid]))


# ---------------------------------------------------------------- the user's own words
def _own(chat):
    """All messages the user typed in this chat, oldest first."""
    out = []
    for m in chat.get("messages", []):
        if m.get("role") == "user" and not m.get("auto") and m.get("source") != "companion":
            c = m.get("said") if m.get("mid") else m.get("content")
            c = " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else c
            if (c or "").strip():
                out.append(c.strip())
    return out


def words_for(chat, tool, theirs):
    """What the maker is told. Settings > exact words: the user's own message, unchanged. A follow-up ("bigger ears") keeps the first request in
    front of it, also in their own words. Only a part of a bigger job (a dragon FOR a game) uses the model's words. An exact part too: exact.py works out sizes and fits itself (the chat model had added rails nobody asked for)."""
    mine = K.last_user_text(chat)
    theirs = str(theirs or "").strip()
    if not mine or K.settings().get("picture_words", "exact") == "model" or OTHER_JOB.search(" ".join(_own(chat)[-3:])):
        return theirs or mine
    first = (chat.get("_made_words") or {}).get(tool)
    if first and AGAIN.match(mine):
        return first
    return first + "\n" + mine if first and mine not in first and len(mine.split()) < 25 and not NEW_THING.search(mine) else mine


# ---------------------------------------------------------------- the makers
def place_of(chat, words):
    """F5: a song, sound or 3D model from a chat lies beside the pictures and films of the same chat. -> (project, name)"""
    return (chat["project"], "private" if chat.get("private") else None) if chat.get("project") else filing.piece(chat, K.last_user_text(chat), str(words or ""))


def _make(chat, pid, f, made, sig, emit, stop_key, row, doing):
    """One job in the Create queue. -> (folder, item) or a plain text why not."""
    jid = made.get("job") if made.get("sig") == sig else None          # KryoSuite restarted meanwhile: the same job is still going, don't start a second one
    if jid and jid not in create_api.JOBS and not create_api._dir_of(jid):
        jid = None
    if not jid:
        try:
            j = create_api.add(pid, f)
        except create_api.Plain as e:
            return "Error: %s" % e
        jid = j["id"]
        made.update(job=jid, sig=sig)
        if jid in create_api.JOBS:
            create_api.JOBS[jid].update(zip(("project", "name"), place_of(chat, f.get("words"))))
        K.save_chat(chat)
        emit("notice", create_api.before(pid, j["settings"], doing))
    WAITING[chat["id"]] = jid
    try:
        while True:
            j = create_api.JOBS.get(jid)
            if not j or j["state"] in ("done", "failed", "cancelled"):
                break
            if stop_key in K.state["stops"]:
                create_api.cancel(jid)
                return "Not done: the user pressed Stop."
            if j.get("first_look") and made.get("shown") != jid:
                made["shown"] = jid
                emit("early", {"path": j["first_look"]})      # the picture it is built from: something to see within a minute
            if row is not None:
                left = create_api._left(j)
                row.update(stage=create_api._line(j) or j.get("stage") or "", eta_s=int(left) if left else None)
            time.sleep(0.4)
    finally:
        WAITING.pop(chat["id"], None)
    made.pop("sig", None)   # delivered: asking for the same again really makes a new one
    if j and j["state"] == "failed":
        return "Error: %s %s" % (j["error"]["what"], j["error"]["next"])
    if j and j["state"] == "cancelled":
        return "Not done: the user stopped it."
    d = create_api._dir_of(jid)
    it = create_api._item(d) if d else None
    return (d, it) if it else "Error: it was made, but the file can't be found any more."


PICK = """A 3D model gets built from ONE of these %d pictures. They are numbered. Asked for was: %s%s

Which picture gives the best 3D model? In this order: it shows what was asked for, in the way it was asked for (material, style, colours: a shiny painted toy has clean, bright, glossy paint from front to back, nothing dark, rusty or dirty unless asked); exactly one thing, whole, nothing cut off at the edge; built right, with the right number of legs, eyes, ears, wheels, and nothing melted, doubled or broken; seen from a little to the side so front and side can both be seen; its parts stand clear of each other (a trunk, tail or arm in front of the body is bad); a calm, plain background without frame, text or other things.
First one short line about each picture. Then the last line, all numbers from best to worst: ORDER: <numbers with commas>"""


COUNT = ("""An animal has one tail, one head and four legs (arms count as front legs; birds have two legs and two wings). Something may be wrong in this picture. List every paw or foot you can see with its place, raised ones too. List every tail. Count how many animals or things there are.
Last line only: FAULT: none   or   FAULT: <what is wrong in a few words>. More than four paws, more than one tail or several copies are faults; parts hidden behind the body are not.""", """Something may be wrong in this picture: too many legs, a second tail, several copies. Look before you answer.
1. Is the main thing an animal or person, or an object?
2. How many separate animals or things are in the picture? What it stands or sits on (a branch, shelf, base) and its shadow don't count.
3. Only for an animal or person: list every paw, foot and hand you can see with its place: first the ones on the ground from left to right, then every raised one. Then the total. An animal has four in all (arms count as front legs; birds have two feet and two wings).
4. Only for an animal: list every tail.
Last line only: FAULT: none   or   FAULT: <what there is too much of, in a few words>. Only too many legs, arms, tails, heads or several things are faults. A part you can't see is hidden and never a fault.""")


def _flaws(model, path):
    """How many of two looks say there is too much of something in this picture: five legs, two tails, nine foxes. A 3D model copies that faithfully.
    (two judges: "five legs". One look sees 5 of 7 such faults, each look other ones. A false alarm only costs a spare picture.)"""
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("RGB"); im.thumbnail((896, 896)); b = io.BytesIO(); im.save(b, "JPEG", quality=92)
    pic, n = {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}, 0
    for q in COUNT:
        m = re.findall(r"FAULT\W*(.*)", K.quick(model, [{"type": "text", "text": q}, pic], 1500) or "")
        s = m[-1].strip(" .*_`\"'") if m else ""
        n += bool(s) and not re.match(r"(?i)\W*(none|no\b|not any|n/?a\b|nothing)", s) and bool(re.search(r"(?i)\b(five|six|seven|eight|two tails|three tails|[5-9]|extra|too many)\b", s) or not re.search(r"(?i)missing|too few|only|hidden|not visible|less than|fewer|instead of (?:four|4)", s))
    return n


def _pictures(chat, words, n, model, emit, stop, row):
    """The pictures the 3D model can be built from, best first. If every one has a body fault, more are made, up to twice as many."""
    first = _some(chat, words, n, model, emit, stop, row)
    if len(first) < 2 or stop():
        return first
    try:
        if row is not None:
            row.update(stage="checking the pictures", eta_s=None)
        flaws = {p: 0 if stop() else _flaws(model, p) for p in first}
        whole = [p for p in first if not flaws[p]]
        if not whole and not stop():
            K.log("3D pictures: all %d have a fault, making more" % n)
            more = _some(chat, words, n, model, emit, stop, row)
            flaws.update({p: 0 if stop() else _flaws(model, p) for p in more}); first = more + first
            whole = [p for p in more if not flaws[p]]
        return whole + [p for p in first if flaws[p] == 1] if whole else sorted(first, key=flaws.get)      # one doubt of two looks: good enough for a second try, which else started from the same picture again (a car); two: never
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("checking the pictures: %s" % type(e).__name__)
        return first


def _some(chat, words, n, model, emit, stop, row):
    """Several pictures from the same words, unchanged, best one first. The first one alone decided too often how good the 3D model could get."""
    got = []
    try:
        create_api.wake()
    except (RuntimeError, OSError):
        return got
    for i in range(n):
        if stop():
            break
        if row is not None:
            row.update(stage="making pictures to choose from, %d of %d" % (i + 1, n), eta_s=None)
        try:
            d = create_api.door_picture({"prompt": words, "shape": "square", "helper": "off", "uncensored_chat": False, "tag": "for3d_"}, stop, 900)
            if str(d.get("prompt_sent")).strip() == words.strip() and not d.get("helper_text") and os.path.isfile(d.get("path") or ""):
                got.append(d["path"])
        except (OSError, ValueError):
            break
    if len(got) < 2 or stop():
        return got
    if row is not None:
        row.update(stage="picking the best picture", eta_s=None)
    try:
        from PIL import Image, ImageDraw
        sheet = Image.new("RGB", (640 * len(got), 700), "white"); pen = ImageDraw.Draw(sheet)
        for i, p in enumerate(got):
            with Image.open(p) as im:
                im = im.convert("RGB"); im.thumbnail((620, 620)); sheet.paste(im, (640 * i + 10, 70))
            pen.text((640 * i + 20, 10), "PICTURE %d" % (i + 1), fill="black", font_size=44)
        b = io.BytesIO(); sheet.save(b, "JPEG", quality=90)
        see = must_see(chat); q = PICK % (len(got), words, "\nIt should show: " + see if see else "")
        ans = K.quick(model, [{"type": "text", "text": q}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}], 500) or ""
        m = re.search(r"ORDER\W*([\d ,]+)", ans); order = [int(x) - 1 for x in re.findall(r"\d+", m.group(1))] if m else []
        order = [x for x in dict.fromkeys(order) if x < len(got)]
        got = [got[x] for x in order + [x for x in range(len(got)) if x not in order]]
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("picking a picture: %s" % type(e).__name__)
    return got


def _think(model, msgs, stop, deep, emit=None, stop_key=None):
    """One question to the chat model, with room to think. Stop ends it within half a second. An engine that is only away for a moment (loading, restarted) is waited for. -> text, "" when stopped or no answer"""
    b = K.nano_body({"model": model, "messages": msgs, "max_tokens": 9000 if deep else 6000, "stream": True, "chat_template_kwargs": K.thinking_for(model, "medium" if deep else "off")})
    end, helped = time.time() + 180, 0
    while not stop():
        out, whole, meter = [], False, K.usage.Meter(model, stop_key, own=True)
        with meter, create_api.chat_slot(emit, stop_key, K.on_main(model)) as go, K.card_turn(model, emit, stop_key) as mine, K.stuck.watch(model, stop_key, helped) as w:
            if not (go and mine):
                return ""
            with swarm._lines(urllib.request.Request(K.engine_for(model) + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})) as lines:
                for raw in lines:
                    if stop():
                        return ""
                    if lines.sock and not w.sock and not w.why:
                        w.line(lines.sock)
                    if raw and raw.startswith(b"data: [DONE]"):
                        whole = True
                    if raw and raw.startswith(b"data: {"):
                        try:
                            d = json.loads(raw[6:]); c = (d.get("choices") or [{}])[0]; w.heard(d); meter.see(d)
                            out.append((c.get("delta") or {}).get("content") or ""); whole = whole or bool(c.get("finish_reason"))
                            if d.get("error"):
                                lines.err = (503, "the engine stopped in the middle")
                        except ValueError:
                            pass
        if w.why and helped < K.stuck.HELPS:       # it said nothing any more: help, then ask again
            helped, end = helped + 1, time.time() + 180
            K.stuck.mend(model, stop_key, helped, w.t0)
            continue
        if whole and not lines.err or lines.err and not swarm.gone(lines.err) or time.time() > end:         # half an answer is no answer: ask again
            return "" if lines.err or not whole else re.sub(r"(?s)<think>.*?(</think>|$)", "", "".join(out)).strip()
        time.sleep(2)
    return ""


def _tidy(keep=10):
    """The tries behind the last few parts stay for looking into a problem, older ones go: the PC runs for months."""
    try:
        old = sorted((e for e in os.scandir(create_api.DATA) if e.is_dir() and re.fullmatch(r"create-[0-9a-f]{12}-tries", e.name)), key=lambda e: e.stat().st_mtime)[:-keep]
        for e in old:
            shutil.rmtree(e.path, ignore_errors=True)
    except OSError:
        pass


def _exact(chat, words, args, emit, stop_key, row):
    """An exact part, written by the chat model that is loaded anyway, measured by fit.py. -> (folder, item, result), or a plain text why not. Never hands over a part that measured wrong."""
    model, t0 = K.answer_model(chat), time.time()
    stop = lambda: stop_key in K.state["stops"] or bool(chat.get("_over"))
    iid = "create-" + uuid.uuid4().hex[:12]
    d = os.path.join(create_api.OUT, "3d", time.strftime("%Y-%m-%d"), iid); work = os.path.join(create_api.DATA, iid + "-tries"); shown = []

    def tell(stage, glb):
        if row is not None:
            row.update(stage=stage[:1].lower() + stage[1:], eta_s=None)
        if glb and not shown:
            shown.append(1)
            emit("early", {"path": glb})
    size, real = str(args.get("object_size") or "").strip()[:300], None
    last, before = chat.get("_part") or {}, None
    if last and words.startswith(last["words"]) and words != last["words"]:       # a wish about the part they have in front of them: start from that one, not from nothing
        try:
            with open(filing.now(last["program"]), encoding="utf-8") as f:      # renamed or sorted since: found all the same
                before = (f.read(), last["size"])
        except OSError:
            pass
    emit("notice", "I'm designing your part and testing whether it really fits. Often ready in half a minute, up to 6 minutes for an unusual one.")
    _tidy()
    try:
        if not re.search(r"\d\s*(mm|cm|inch|in\b)", words):        # the user gave no measurements: real ones come from the web, never from memory
            tell("Looking up the real size", None)
            real = None if K.offline_only(chat) else lookup.real_size(words, lambda q: _think(model, [{"role": "user", "content": q}], stop, False, emit, stop_key), stop)
        size = real["size"] if real and real["sure"].lower()[:2] != "no" else size
        if size and any(x.isdigit() for x in size):
            words += "\n\n(Real size of the thing it is for: %s)" % size
        r = exact.make(words, work, lambda m, deep: _think(model, m, stop, deep, emit, stop_key), lambda g: (look(g)[1] or [None])[0], tell, stop, before)
    except exact.NoAnswer:
        return "Not made: the AI engine on this PC did not answer. Nothing is wrong with the request. Say that plainly and that they can simply ask again in a minute."
    if stop():
        return "Not done: the user pressed Stop."
    if not r:
        return ("Not made: no version passed the measured fit test, so there is nothing to hand over. Tell the user plainly that this exact part did not work out, "
                "and offer to try a simpler version or to use their own measurements. Do not call make_3d or draw it another way.")
    os.makedirs(d, exist_ok=True)
    for a, b in (("view.glb", "part.glb"), ("print.stl", "part.stl"), ("part.py", "part.py")):
        shutil.copyfile(os.path.join(r["dir"], a), os.path.join(d, b))
    try:
        grain.put_on(os.path.join(d, "part.glb"), words)
    except Exception as e:      # a plain colour is still right
        K.log("wood grain: %s" % type(e).__name__)
    more = (r.get("print") or {}).get("files") or []
    for f in more:
        shutil.copyfile(os.path.join(r["dir"], f), os.path.join(d, f))
    held = [f["object"] for f in (r.get("need") or {}).get("fits") or [] if f.get("object")]
    note = "%s mm, %s." % (" x ".join("%g" % x for x in r["size_mm"]), "one solid piece" if r["pieces"] == 1 else "%d pieces, laid flat side by side in the printing file" % r["pieces"])
    if r["fits"]:
        note += " Measured with the real solids: it goes in without touching anything on the way, and it is held once it is in."
    note += exact.print_note(r.get("print"))
    if held:
        n = " and ".join(x for x in (made_for(o, words) for o in held) if x)
        note += " Made for something of %s." % n if n else ""
    if real and real["size"] and size == real["size"]:
        note += " Size of the %s from the web: %s." % (real["thing"], real["size"])
    elif real:
        note += " IMPORTANT, say this plainly: the real size of the %s could not be found, so this is an estimate. Ask them to measure how thick and long it is; with those two numbers you make it again." % real["thing"]
    r["real"] = real
    it = {"id": iid, "pipe": "part3d", "title": "3D part", "words": words, "lyrics": "", "time": time.time(), "secs": round(time.time() - t0, 1), "main": "part.glb",
          "files": {"3D model (GLB)": "part.glb", "For 3D printing (STL)": "part.stl", "Editable code (Python)": "part.py", **{"Printing, %s only (STL)" % f[6:-4].replace("_", " "): f for f in more}}, "look": None, "note": note, "settings": {}}
    d, it = create_api.shelve(d, it, *place_of(chat, words))
    return d, it, r


DESCRIBE = """The picture shows one 3D model from six sides. Describe exactly what is there: which separate pieces, their shapes, how they touch, and holes, slots, notches or openings. If a piece is a plain block, say so. Then say in one line what you would take it for. No guesses about what it is meant to be."""
CHECK = """Someone asked for this:
%s

The picture shows the finished 3D model from six sides (the side names can be turned). Judge only what you really see in the picture, never what was intended.
Name the things that were asked for or that such a thing must have to be recognised (at most 10). A word written on it does not count as the thing itself. A brand name means that kind of thing: judge its typical shape and look, never whether a name or logo is on it. One line each, exactly like this:
<thing>: visible
<thing>: missing
<thing>: wrong
Be strict: a plain block is not a joint, a mark or line is not a hole, and something is only visible when you can say where it is. A material, a paint or a style is only visible when every side shows it: a shiny painted thing that is dull, dirty or muddy at one end is wrong. When the description above does not mention it, look twice.
Last line: AS A WHOLE: visible   (when anybody would recognise it as what was asked for, and it could do its job), otherwise AS A WHOLE: wrong
Nothing else."""


HEADS = "GOAL|TERMS|OWN WORDS|MUST SEE|LOOK UP|SPEC|ASSUMED|DONE WHEN|ASK"      # only these end a list: "DIE CAST: heavy metal" is one of its lines


def _part(chat, name):
    """One heading of the plan with everything under it: models like to put a list on its own lines."""
    m = re.search(r"(?ms)^\W*%s\W*:[ \t]*(.*?)(?=^\W*(?:%s)\W*:|\Z)" % (name, HEADS), chat.get("brief") or "")
    return re.sub(r"\s*\n\s*(?:[-*\u2022]\s*)?", "; ", m.group(1).strip()).replace(";;", ";") if m else ""


SEEN = re.compile(r"^(.{2,160}?)(?::|\s[-\u2013\u2014=])\W*(not (?:clearly |really |fully )?(?:visible|there|present)|visible|missing|wrong)\b", re.M | re.I)


def own_words(chat):
    """{word: what it looks like}: the special words the user really wrote ("die cast"). They count more than anything a model thinks up."""
    flat = lambda s: " " + re.sub(r"[^\w]+", " ", s.lower()).strip() + " "
    wrote, out = flat(" ".join(_own(chat))), {}
    for x in _part(chat, "OWN WORDS").split(";"):
        w, how = (re.split(r"\s*(?:=|\u2192|->|:|\s[\u2013\u2014-]\s)\s*", x, maxsplit=1) + [""])[:2]
        w = w.strip(" -*\"'.:")
        if 2 < len(w) <= 40 and not re.fullmatch(r"(?i)(a |the )?(3-?d|model|3-?d model|make|me)", w) and flat(w) in wrote:
            out[w] = how.strip(" .")
    return dict(list(out.items())[:5])


def must_see(chat):
    more = _part(chat, "MUST SEE")
    return "; ".join(["%s (%s)" % (w, how) if how else w for w, how in own_words(chat).items()] + ([more] if more else []))


FAIR = """Someone asked for this: "%s"
The picture shows the finished 3D model from six sides. Look at it, then answer about "%s" only.
Would most people who asked for that be satisfied that this is it? A brand name used in everyday speech only means that kind of thing: no logo, name or exact model is needed, and one untypical detail doesn't matter. But a different kind of thing, another material, or a style, colour or number that isn't there is a no.
First one short sentence about what speaks for and against it. Then the last line: YES or NO"""


def _fair(chat, words, name, pic):
    """A second look at a word of the user that failed. The plan's own idea of it ("Hot Wheels = oversized rear tyres") must not turn down a good result."""
    said = K.quick(K.answer_model(chat), [{"type": "text", "text": FAIR % (words[:600], name)}, pic], 160) or ""
    m = re.findall(r"\b(YES|NO)\b", said)
    return bool(m) and m[-1] == "YES"


def check(chat, words, pic):
    """[(thing, visible/missing/wrong)] from the picture alone; [] when it can't be judged (a model without eyes)."""
    try:
        want = must_see(chat)
        pic = {"type": "image_url", "image_url": {"url": pic}}
        # first without knowing what it should be: told what to expect, it "saw" a joint where there were three loose planks
        plain = K.quick(K.answer_model(chat), [{"type": "text", "text": DESCRIBE}, pic], 200)
        chat["_plain"] = plain      # what is really there, for the answer
        ask = CHECK % (words[:1500] + ("\n\nFirst one line for each of these, the user\u2019s own words, named exactly like this: " + ", ".join(own_words(chat)) + ". The notes in brackets below are only examples of what such a word can mean: it is visible when most people would say yes, that is one, even if one of those traits is not there. It is wrong when the thing clearly is something else" if own_words(chat) else "") + ("\n\nJudge these: " + want if want else "") + "\n\nSomeone who did not know the request described the picture like this:\n" + plain[:1200])
        said = K.quick(K.answer_model(chat), [{"type": "text", "text": ask}, pic], 260)
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("check: %s" % type(e).__name__)
        return []
    if not SEEN.search(said):
        K.log("check: an answer without a judgement (%d letters)" % len(said))
    out = []
    for a, b in SEEN.findall(said):        # nothing is cut off at the end: the last line is the verdict on the whole thing
        a = re.sub(r"^\d+\s*[.):]\s*", "", a.strip(" -*<>#")).strip(" -*<>")
        out.append(("AS A WHOLE" if re.match(r"as a whole\b", a, re.I) else a, "missing" if b.lower().startswith("not") else b.lower()))
    own, right = {_bare(w) for w in own_words(chat)}, False
    try:
        for i, (a, b) in enumerate(out):
            if b != "visible" and _bare(a) in own and _fair(chat, words, re.sub(r"\s*\(.*", "", a), pic):
                out[i] = (a, "visible"); right = True
        if right and not any(b != "visible" and _bare(a) in own for a, b in out) and dict(out).get("AS A WHOLE") == "wrong" and _fair(chat, words, "the whole request", pic):
            out = [(a, "visible" if a == "AS A WHOLE" else b) for a, b in out]
    except K.StoppedByUser:
        raise
    except Exception as e:
        K.log("second look: %s" % type(e).__name__)
    return out[:30]


def _better(chat, words, old, new):
    """Two tries with equal marks: which would the user rather have? (a car with real flames lost to a plainer one, only because it came second.)"""
    pics = [{"type": "image_url", "image_url": {"url": p}} for p in (old, new)]
    try:
        said = K.quick(K.answer_model(chat), [{"type": "text", "text": "Someone asked for this:\n%s\n\nThe first picture shows model A from six sides, the second model B. Which one would that person be happier with? What they asked for has to be clearly there, then the shape and the paint have to look good from every side. Answer with one letter, A or B." % words[:1500]}] + pics, 20)
    except (K.StoppedByUser, Exception):      # Stop: the first one is kept
        return False
    return bool(re.search(r"\bB\b", said or "")) and not re.search(r"\bA\b", said or "")


def _bare(name):
    """'die cast (one metal body)' -> 'die cast'"""
    return re.sub(r"\W+", " ", re.sub(r"\(.*", "", name).lower()).strip()


def use_in_page(chat, path, name):
    ext = os.path.splitext(path)[1].lower()
    if ext not in ASSETS[4:] or not K.allowed_file(path) or not os.path.isfile(path):
        return "Error: that file can't be used in a page."
    d = K.projects().get(chat.get("project") or "", {}).get("folder") or K.settings()["workspace"]
    if chat.get("_page_at") and os.path.isdir(chat["_page_at"]):          # its page is in My Creations already
        d = chat["_page_at"]
    n = re.sub(r"[^\w-]", "-", os.path.splitext(os.path.basename(name))[0])[:60] or "file"
    to, i = os.path.join(d, n + ext), 2
    while os.path.exists(to):        # never over something that is already there
        to, i = os.path.join(d, "%s-%d%s" % (n, i, ext)), i + 1
    os.makedirs(d, exist_ok=True)
    shutil.copy2(path, to)
    return "Ready: load it in your page as '%s'" % os.path.basename(to)


def run(chat, name, args, emit, stop_key, row=None):
    """-> (text for the model, pictures, files). Never raises for a plain reason."""
    tool = name.split("__")[-1]
    if tool == "make_app":
        return apps.run(chat, args, emit, lambda: stop_key in K.state["stops"] or bool(chat.get("_over")), row, K.last_user_text(chat))
    if tool == "look_at_page":
        return look(str(args.get("path") or ""))
    if tool == "use_in_page":
        return use_in_page(chat, str(args.get("path") or ""), str(args.get("name") or "")), [], []
    if tool == "make_3d" and (FITS.search(K.last_user_text(chat)) or easy_part(K.last_user_text(chat))) and chat.get("_fits") != len(_own(chat)):
        chat["_fits"] = len(_own(chat))      # said once per request; if it is asked for again after this, it is made
        return ("Not made yet: this has to fit or slide, and make_3d only sculpts looks. Call make_part instead, with every size the user gave, "
                "and nothing they did not ask for. Only if it is purely for looks, call make_3d again."), [], []
    turn, t0 = len(_own(chat)), time.time()
    made = chat.setdefault("_makes", {})
    if made.get("turn") != turn:
        made.clear()
        made.update(turn=turn, n=0)
    stopped = lambda: stop_key in K.state["stops"] or bool(chat.get("_over"))
    pid, words, rt = MAKERS[tool], "", None
    if tool == "make_3d" and K.settings().get("picture_words", "exact") != "model" and K.last_user_text(chat) and not OTHER_JOB.search(" ".join(_own(chat)[-3:])):
        again_ = made.get("job") and made.get("sig") and made.get("wish")          # KryoSuite was started again meanwhile: go on with the same
        words = made["wish"] if again_ else realthing.wish(chat, K.last_user_text(chat), K.answer_model(chat))
        if not words:
            return "Not made yet: they haven't said what the 3D model should show. Ask one short question: what should it be a model of? Nothing else.", [], []
        made["wish"] = words
    words = words or words_for(chat, tool, args.get("words"))
    f = {"words": words}
    for k in ("size_mm", "seconds", "lyrics"):
        if args.get(k) not in (None, ""):
            f[k] = args[k]
    if tool == "make_song":
        f.setdefault("seconds", 60)
        f["instrumental"] = not str(f.get("lyrics") or "").strip()
    if tool == "make_part" and made.get("given") == words:       # the maker gets the user's own words, so a second round in the same answer builds the same thing again
        return "Already made, and the user has it in front of them. Making it again from the same words gives nothing better. Answer them now." + asked(chat, tool) + HONEST, [], []
    sig = json.dumps([tool, args], sort_keys=True, ensure_ascii=False)[:4000]
    if made.get("sig") != sig:
        if made["n"] >= MAX_MAKES:
            return "Not done: this was already made %d times for this message. Show the user what you have and ask what to change." % MAX_MAKES, [], []
        made["n"] += 1
        chat.setdefault("_made_words", {})[tool] = words
    best, pics3, fault = None, [], ""
    if tool == "make_3d" and not (made.get("job") and made.get("sig") == sig):
        if made.get("wish"):
            rt = realthing.begin(chat, K.last_user_text(chat), K.answer_model(chat), stopped, row, emit)
        if stopped():
            return "Not done: the user pressed Stop.", [], []
        pics3 = rt["pictures"] if rt and rt.get("pictures") else _pictures(chat, rt["paint"] if rt else words, 3, K.answer_model(chat), emit, stopped, row)
    real = rt if rt and rt.get("real") else None
    if rt:
        f.update(realthing.finishing(rt))
    for go in (1, 2):
        if go == 2 and real and fault:          # the second try: a new clean picture, the fault named
            p = realthing.again(real, fault, K.answer_model(chat), stopped, row); pics3 = [pics3[0], p] if p else pics3
        if len(pics3) >= go:
            f["picture"] = pics3[go - 1]          # the second try starts from the second best picture
            emit("early", {"path": f["picture"]})
        if tool == "make_part":
            res = _exact(chat, words, args, emit, stop_key, row)
            if not isinstance(res, str):
                d, it, r = res; made["given"] = words; chat["_part"] = {"words": words, "program": os.path.join(d, it["files"]["Editable code (Python)"]), "size": " x ".join("%g" % x for x in r["size_mm"])}
                g = os.path.join(d, it["main"])
                K.run_log(chat, {"event": "made_part", "tries": r["tries"], "fits": r["fits"], "ok": r["seen_ok"], "secs": it["secs"]})
                return "Made: " + "\n".join(os.path.join(d, v) for v in it["files"].values()) + "\nNote: " + it["note"] + ("\nIMPORTANT: it fits, but this is still not right, say so first and plainly:\n" + r["missing"] if r["missing"] else "") + ("\nChecked on the finished part, all of this is there: " + "; ".join(r["there"]) + ("\nMeasured: " + r["facts"] if r.get("facts") else "") + "\nOnly mention these things and never doubt them." if r.get("there") else "\nWhat it looks like (someone described the picture; where the measured facts say something else, the description is wrong): " + r["saw"][:900] + ("\nMeasured: " + r["facts"] if r.get("facts") else "") + ("" if r["missing"] else "\nNot every point could be checked by eye: say it was measured but ask them to have a look themselves.") + "\nOnly mention what is in that description. No other rails, grooves or features." if r["saw"] else "\nNobody could look at a picture of it: say it was measured, and ask them to have a look themselves.") + ("\nAbout the size this was also noted: " + r["size_wish"] + ". If the user asked for that themselves and the measured size differs, say so in one short sentence. If they did not ask for it, leave it out." if r.get("size_wish") else "") + ("\nSay which size it was made for and that they can tell you their own measurement if it differs." if "Made for" in it["note"] else "") + ("\nThe pieces are shown pulled a little apart, the way they go together." if r["pieces"] > 1 else "\nIt is one piece.") + "\nIt is finished, don't make it again. " + asked(chat, tool) + HONEST, look(g)[1], [os.path.join(d, v) for v in it["files"].values()]
        else:
            res = _make(chat, pid, f, made, sig, emit, stop_key, row, DOING[tool] if go == 1 else "It wasn't quite right yet, so I'm making it once more.")
        if isinstance(res, str):
            if best:
                break
            return res, [], []
        d, it = res
        main = os.path.join(d, it["main"])
        files = [main] + [os.path.join(d, v) for v in it["files"].values() if os.path.join(d, v) != main]
        if not main.lower().endswith(".glb"):
            return "Made: " + "\n".join(files) + ("\nNote: " + it["note"] if it.get("note") else "") + "\n" + asked(chat, tool) + HONEST, [], files
        if go == 1:
            emit("early", {"path": main})      # already something to look at while it is checked
        if row is not None:
            row.update(stage="checking it from all sides", eta_s=None)
        pics = look(main)[1]; chat["_plain"] = ""
        try:
            seen = check(chat, K.last_user_text(chat) if tool == "make_3d" else words, pics[0]) if pics else []
        except K.StoppedByUser:      # Stop while it is looked at: what is finished stays theirs
            if best:
                break
            seen = []
        now = realthing.true(real, K.answer_model(chat), pics[0]) if real and pics and not stopped() else ""
        part = bool(now) and now.startswith(realthing.ONLY)
        if now and not part:
            seen = [x for x in seen if x[0] != "AS A WHOLE"] + [("AS A WHOLE", "wrong")]
        elif real and now is not None:          # the photos say more than what a model thinks such a thing looks like
            seen = [x if x[0] != "AS A WHOLE" else (x[0], "visible") for x in seen]
        bad = [x for x in seen if x[1] != "visible"]
        own = {_bare(w) for w in own_words(chat)}
        lost = [x[0] for x in bad if _bare(x[0]) in own]          # the user's own words that did not come out
        score = (1 - len(bad) / len(seen) if seen else 0.5) - ("AS A WHOLE" in dict(bad)) - 0.5 * len(lost) - 0.3 * part          # the right thing with one part off is worth less than a right one
        K.run_log(chat, {"event": "made_check", "tool": tool, "try": go, "good": len(seen) - len(bad), "of": len(seen), "secs": round(time.time() - t0)})
        if best is None or seen and score > best[0] or score == best[0] and pics and best[2] and _better(chat, K.last_user_text(chat) if tool == "make_3d" else words, best[2][0], pics[0]):
            best = (score, files, pics, seen, it, lost, chat.pop("_plain", "")); left = now
        fault = now or ", ".join(x[0] for x in bad[:3])
        enough = bool(pics3) and not lost and "AS A WHOLE" not in dict(bad) and len(bad) * 3 <= len(seen)        # it started from the best of three pictures: one small point is no reason for three more minutes
        if (not bad or enough) and not part or go == 2 or time.time() - t0 > (600 if real else RETRY_WITHIN) or stop_key in K.state["stops"]:
            break
    _, files, pics, seen, it, lost, plain = best; chat.pop("_plain", None)
    text = "Made: " + "\n".join(files) + ("\nNote: " + it["note"] if it.get("note") else "") + (realthing.note(rt, left, go) if rt else "")
    if seen:
        if dict(seen).get("AS A WHOLE", "visible") != "visible":
            text += "\nIMPORTANT: as a whole this did NOT become what was asked for. Say that first, plainly, and offer one more try or a simpler version. Do not praise it."
        if lost:
            text += "\nThe user asked for this in their own words and it did not come out right: " + ", ".join(lost) + ". Say so plainly in one short sentence. Never claim it."
        text += "\nChecked from all sides, this is what can really be seen: " + "; ".join("%s: %s" % x for x in seen if x[1] == "visible" or x[0] in lost or x[0] == "AS A WHOLE") + ". Anything else you planned but don't see in this list was only your own idea: leave it out, don't call it missing and don't offer it."
        if plain:       # the answer said "standing", the plan's word, about a sitting fox
            text += "\nSomeone who did not know the request described the finished thing like this. Where your plan differs, such as its pose or colours, this is what is true: " + " ".join(plain.split())[:700]
    elif not pics:
        text += "\nIt could not be looked at, so don't describe details."
    return text + "\nIt is finished, don't make it again. " + asked(chat, tool) + HONEST, pics, files


def asked(chat, tool):
    """What counts as "asked for": only what the user typed. The model once apologised for missing details that were its own idea ("the 4 to 6 tails you asked for")."""
    w = (chat.get("_made_words") or {}).get(tool) or K.last_user_text(chat)
    return "\nThe user's request, word for word: \u201c%s\u201d. Every other number, count, material or detail in your plan or your call was your own idea: never say they asked for it, and don't mention that it is missing. And what you planned or announced is not what was made: only repeat it if it was seen or measured above.\n" % w[:1200]


RETRY_WITHIN = 300       # a second try only starts within 5 minutes, so nobody waits forever
HONEST = ("Tell the user in one or two plain sentences what they have. Say only what was really seen or measured, no list of features, no file names or folders (the app shows the file with its buttons). If something they asked for is missing or wrong, say so honestly. Never offer to add what just did not come out: you can only offer another try.")


# ---------------------------------------------------------------- looking at the result
EDGE = [os.path.join(os.environ.get(v, ""), b) for b in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe") for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
VIEW = """<html><body style="margin:0;background:#e9edf2;font:bold 20px sans-serif"><script>%s</script><script>
const W=1200,H=800,r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setSize(W,H);document.body.appendChild(r.domElement);
r.toneMapping=THREE.NeutralToneMapping||THREE.ACESFilmicToneMapping;r.setScissorTest(true);r.setClearColor(0xe9edf2);
const s=new THREE.Scene();s.environment=new THREE.PMREMGenerator(r).fromScene(new THREE.RoomEnvironment(),0.04).texture;
const sun=new THREE.DirectionalLight(0xffffff,1.5);s.add(sun);
let done=0,q=0;(function hold(){if(done)return;for(let i=0;i<2e7;i++)q=(q*31+i)|0;setTimeout(hold,5)})();   // the picture is taken when the page's clock runs out: keep that slow until a big model is unpacked
const raw=Uint8Array.from(atob("%s"),c=>c.charCodeAt(0));
new THREE.GLTFLoader().parse(raw.buffer,"",g=>{s.add(g.scene);const b=new THREE.Box3().setFromObject(g.scene),m=b.getCenter(new THREE.Vector3()),d=b.getSize(new THREE.Vector3()).length()/2||1;
[["one end",0,.12],["side",90,.12],["other end",180,.12],["top",0,1.55],["corner",40,.5],["other corner",220,.5]].forEach(([n,a,e],i)=>{a*=Math.PI/180;const c=new THREE.PerspectiveCamera(30,1,d/50,d*20);
c.position.set(m.x+Math.sin(a)*Math.cos(e)*d*4,m.y+Math.sin(e)*d*4,m.z+Math.cos(a)*Math.cos(e)*d*4);c.lookAt(m);sun.position.copy(c.position).add(new THREE.Vector3(d,d*2,0));
const x=(i%%3)*400,y=i<3?400:0;r.setViewport(x,y,400,400);r.setScissor(x,y,400,400);r.render(s,c);
const l=document.createElement("div");l.textContent=n;l.style="position:absolute;left:"+(x+8)+"px;top:"+(i<3?6:406)+"px";document.body.appendChild(l)});
let v=0;g.scene.traverse(o=>{if(o.isMesh)v++});if(!v)console.log("error: the model is empty");done=1},e=>{done=1;console.log("error: the model can't be opened")});
</script></body></html>"""


def _edge(cmd, seconds):
    """Runs it below normal speed class (never slows the PC). Too long: the whole browser goes, not only its first process."""
    with show.ONE:      # never two hidden browsers at once
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000 | 0x4000)
        try:
            return p.communicate(timeout=seconds)[1] or ""
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=0x08000000)
            try:
                p.communicate(timeout=5)
            except subprocess.TimeoutExpired:       # a part of it lives on and keeps the line open: not our problem
                pass
            raise


def look(path, wait_ms=2500):
    """Screenshot + errors of a page or 3D model, in an empty Edge with no internet and no access to KryoSuite."""
    if not K.allowed_file(path):        # before anything looks there
        return "Error: that is not a page or 3D model I can look at.", [], []
    if path.lower().endswith((".html", ".htm")) and os.path.isfile(path):
        return show.look(path)
    p, ext = os.path.realpath(path), os.path.splitext(path)[1].lower()
    if ext not in (".html", ".htm", ".glb") or not os.path.isfile(p) or not K.allowed_file(p):
        return "Error: that is not a page or 3D model I can look at.", [], []
    exe = next((x for x in EDGE if os.path.isfile(x)), None)
    if not exe:
        return "It could not be looked at on this PC (Edge is missing).", [], []
    tmp = tempfile.mkdtemp(prefix="kryo-look-")
    try:
        src = p
        if ext == ".glb":
            if os.path.getsize(p) > 80 * 2**20:
                return "This model is too big for a quick look.", [], []
            src = os.path.join(tmp, "view.html")
            with open(os.path.join(K.WEB, KIT), encoding="utf-8") as a, open(p, "rb") as b, open(src, "w", encoding="utf-8") as o:
                o.write(VIEW % (a.read().replace("</script", "<\\/script"), base64.b64encode(b.read()).decode()))
        shot = os.path.join(tmp, "shot.png")
        for draw, seconds in ((["--use-angle=d3d11"], 20), (["--disable-gpu", "--enable-unsafe-swiftshader"], 40)):   # like the user's own window; without a card: slowly on the processor
            try:
                r = _edge([exe, "--headless=new"] + draw + ["--hide-scrollbars", "--mute-audio", "--no-first-run", "--disable-extensions", "--disable-sync",
                           "--disable-background-networking", "--disable-component-update", "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1", "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>" + ("" if ext == ".glb" else ";127.0.0.1:%d" % K.PORT),
                           "--enable-logging=stderr", "--window-size=1200,800", "--virtual-time-budget=%d" % (wait_ms if ext != ".glb" else 6000), "--user-data-dir=" + os.path.join(tmp, "p" + str(seconds)),
                           "--screenshot=" + shot, "file:///" + urllib.parse.quote(src.replace("\\", "/"), safe="/:") if ext == ".glb" else "http://127.0.0.1:%d%s" % (K.PORT, page_url(p))], seconds)
            except subprocess.TimeoutExpired:
                if seconds == 40 or ext != ".glb":
                    raise
                continue
            if ext == ".glb" and os.path.isfile(shot) and os.path.getsize(shot) < 10000 and seconds == 20:
                continue      # an empty picture says nothing about the model: once more, the other way
            if os.path.isfile(shot) and "WebGL context could not be created" not in r:
                break
        errs = []
        for m in re.finditer(r'CONSOLE[^\]]*\]\s*"(.*?)", source: (\S*)', r, re.S):
            t = m.group(1).strip()[:300]
            if re.search(r"error|uncaught|failed|not defined|is not|cannot|refused|undefined", t, re.I) and not re.search(r"GPU stall|swiftshader|GroupMarker|favicon", t, re.I) and t not in errs:
                errs.append(t)
        if not os.path.isfile(shot):
            return "It could not be looked at just now.", [], []
        if ext == ".glb" and os.path.getsize(shot) < 10000:
            return "It could not be looked at just now.", [], []      # an empty picture must never count as an empty model
        with open(shot, "rb") as f:
            pic = "data:image/png;base64," + base64.b64encode(f.read()).decode()
        return ("Errors on the page:\n- " + "\n- ".join(errs[:8]) if errs else "No errors on the page." if ext != ".glb" else ""), [pic], []
    except subprocess.TimeoutExpired:
        return "The page never got ready to be seen: something in it runs forever, or it is far too heavy.", [], []
    except Exception as e:
        K.log("look: %s" % type(e).__name__)
        return "It could not be looked at just now.", [], []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- made pages: no internet, their own files only, easy to take along
KIT = "three-kit.js"     # three.js 0.188 (MIT) with orbit controls and the model loader, as one file in web\\
_THREE = r"""(?:three(?:/[^'"]*)?|https?://[^'"]*\bthree(?:@|/|\.)[^'"]*)"""
ASSETS = (".html", ".htm", ".js", ".css", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".mp3", ".wav", ".ogg", ".mp4", ".webm", ".glb", ".stl", ".woff2")
CSP = ("default-src 'self' data: blob:; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob: data:; style-src 'self' 'unsafe-inline'; connect-src 'self' data: blob:; form-action 'none'; "
       "sandbox allow-scripts allow-pointer-lock allow-modals allow-downloads")
MEMORY = ("<script>delete window.RTCPeerConnection;delete window.webkitRTCPeerConnection;"
          "addEventListener('click',e=>{const a=e.composedPath().find(x=>x.tagName&&/^(a|area)$/i.test(x.tagName)&&(x.getAttribute('href')||x.getAttribute('xlink:href')));if(!a)return;"      # a link to another address would only leave an empty page behind
          "let u;try{u=new URL(a.getAttribute('href')||a.getAttribute('xlink:href'),document.baseURI)}catch(x){return}"
          "if(u.host===location.host||u.protocol==='javascript:'||a.hasAttribute('download')&&/^(blob|data):$/.test(u.protocol))return;"
          "e.preventDefault();const d=document.createElement('div');d.setAttribute('role','status');d.textContent='This link leads out of the page, so it stays closed here: '+u.href.slice(0,200);"
          "d.style.cssText='position:fixed;left:16px;right:16px;bottom:16px;z-index:2147483647;padding:12px 16px;border-radius:12px;background:#222;color:#fff;font:15px/1.4 Segoe UI,sans-serif;overflow-wrap:anywhere;user-select:text';"
          "document.documentElement.append(d);setTimeout(()=>d.remove(),8000)},true)</script><script>try{localStorage}catch(e){const m={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>k in m?m[k]:null,setItem:(k,v)=>{m[k]=String(v)},"
          "removeItem:k=>{delete m[k]},clear:()=>{for(const k in m)delete m[k]}}})}</script>")   # a boxed-in page may not store things; its high score lives as long as it is open


def _kit():
    global _HAS
    if not _HAS:
        with open(os.path.join(K.WEB, "three-kit.json"), encoding="utf-8") as f:
            _HAS = set(json.load(f))
    return _HAS


_HAS = None
_IMPORT = r"""import\s+(?:(?P<one>\w+)|\*\s+as\s+(?P<all>\w+)|\{(?P<some>[^}]*)\})\s+from\s*["'](?P<src>%s)["'];?""" % _THREE


def _names(m):
    if m.group("all"):
        return "const %s = window.THREE%s;" % (m.group("all"), "" if re.search(r"^three$|three(@[^/]*)?(/build/.*)?$|three\.module", m.group("src")) else ".BufferGeometryUtils")
    if m.group("one"):
        return "const %s = window.THREE%s;" % (m.group("one"), "" if m.group("one") == "THREE" else "." + m.group("one"))
    return "const {%s} = window.THREE;" % re.sub(r"\s+as\s+", ": ", m.group("some").strip())


def _fits(html):
    """Is everything this page takes from three.js in our copy?"""
    for m in re.finditer(_IMPORT, html):
        want = [m.group("one")] if m.group("one") else [re.split(r"\s+as\s+", x.strip())[0] for x in (m.group("some") or "").split(",") if x.strip()]
        if any(w != "THREE" and w not in _kit() for w in want) or (m.group("all") and "/examples/" in m.group("src") + "/" and "BufferGeometryUtils" not in m.group("src")):
            return False
    rest = re.sub(_IMPORT, "", html)
    return not re.search(r"""(?:from|import)\s*\(?\s*["']%s["']""" % _THREE, rest)      # import(...) and the like: leave it alone


def _map(m):
    """The page's list of libraries: only the three.js lines go."""
    try:
        d = json.loads(m.group(2))
        d["imports"] = {k: v for k, v in d.get("imports", {}).items() if not re.match(r"three(/|$)", k)}
    except (ValueError, AttributeError):
        return ""
    return m.group(1) + json.dumps(d) + m.group(3) if d["imports"] else ""


def localize(html, force=False):
    """three.js from the internet -> the copy that came with KryoSuite, whatever way the page asked for it."""
    if not re.search(r"""(?:src\s*=\s*|from\s*|"three"\s*:\s*)["']%s["']""" % _THREE, html) or not (force or _fits(html)):
        return html
    html = re.sub(r"""(?is)(<script[^>]*type\s*=\s*["']importmap["'][^>]*>)(.*?)(</script>\s*)""", _map, html)
    html = re.sub(r"""(?i)<script[^>]*src\s*=\s*["']%s["'][^>]*>\s*</script>\s*""" % _THREE.replace("three(?:/", "three(?!-kit)(?:/"), "", html)
    html = re.sub(_IMPORT, _names, html)
    if KIT not in html:
        html = re.sub(r"(?i)<script", '<script src="%s"></script>\n<script' % KIT, html, count=1)
    return html


def page_saved(path):
    """After a page was written or changed: works offline from now on. -> a line for the model, or ''."""
    if not path.lower().endswith((".html", ".htm")):
        return ""
    try:
        with open(path, encoding="utf-8") as f:
            old = f.read()
    except UnicodeDecodeError:       # not written by us: never touched
        return ""
    new = localize(old)
    if new != old:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)
    if KIT in new:
        src, dst = os.path.join(K.WEB, KIT), os.path.join(os.path.dirname(path), KIT)
        if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src):
            try:
                shutil.copy2(src, dst)
            except OSError:     # another page is putting it there right now
                pass
    out = "\nNote: three.js now comes from %s next to the page (no internet needed); read the file before you edit it." % KIT if new != old else ""
    away = sorted(set(re.findall(r"""(?:src|href)\s*=\s*["'](https?://[^"']+)|url\(["']?(https?://[^"')]+)|from\s*["'](https?://[^"']+)""", new)))
    if away:
        out += "\nThese will NOT load (no internet in made pages), replace them with your own code or files: " + ", ".join("".join(x)[:120] for x in away[:5])
    return out


_SECRET = os.urandom(32)      # never leaves this program (PREVIEW_KEY does: pages carry it)


def _token(folder):
    return hmac.new(_SECRET, folder.lower().encode(), hashlib.sha256).hexdigest()[:32]


def page_url(p):
    """Address of a made page. It can reach the files in its own folder and nothing else."""
    d, n = os.path.split(os.path.abspath(p))
    return "/page/%s/%s/%s" % (_token(d), base64.urlsafe_b64encode(d.encode()).decode().rstrip("="), urllib.parse.quote(n))


def is_page(url):
    m = re.match(r"/page/([0-9a-f]{32})/([\w-]+)/([^/?#]+)", url)
    if not m:
        return None
    try:
        d = base64.urlsafe_b64decode(m.group(2) + "=" * (-len(m.group(2)) % 4)).decode()
    except ValueError:
        return None
    n = urllib.parse.unquote(m.group(3))
    return (d, n) if hmac.compare_digest(m.group(1), _token(d)) and n == os.path.basename(n) and ":" not in n else None


def serve_page(h):
    """GET /page/..."""
    at = is_page(h.path)
    if not at:
        return h.send(404, {"error": "not found"})
    d, n = at
    if h.path.endswith("?hold"):
        return show.hold(h)
    if h.path.endswith("?check") and h.headers.get("Sec-Fetch-Dest") == "document":
        return show.frame(h)
    if h.headers.get("Sec-Fetch-Dest") == "document":    # opened on its own: in a frame, so it can't send itself to another address
        return wrap(h, h.path)
    p, ext = os.path.join(d, n), os.path.splitext(n)[1].lower()
    if h.path.endswith("?still"):      # the photo from the check, for the moments a 3D picture is away
        pic = show.PICS.get(os.path.abspath(p).lower())
        return h.send(200, base64.b64decode(pic.split(",")[1]), "image/png") if pic else h.send(404, {"error": "not found"})
    if n == KIT:
        p = os.path.join(K.WEB, KIT)
    elif ext not in ASSETS or not K.allowed_file(p):
        return h.send(403, {"error": "not allowed"})
    if not os.path.isfile(p):
        return h.send(404, {"error": "not found"})
    with open(p, "rb") as f:
        raw = f.read()
    page = ext in (".html", ".htm")
    if page:
        text, front = show.serve(show.text_of(raw), h.path)
        raw = (MEMORY + front + localize(text)).encode().replace(b"/api/file?path=", b"/api/file?k=" + K.PREVIEW_KEY.encode() + b"&path=")
        if raw.find(b"<!doctype") > 0 or raw.find(b"<!DOCTYPE") > 0:
            raw = b"<!doctype html>" + raw          # the small script in front must not switch the page to old-browser rules
    h.send_response(200)
    h.send_header("Content-Type", "text/html; charset=utf-8" if page else K.MIME.get(ext, "application/octet-stream"))
    h.send_header("Content-Length", str(len(raw)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("Access-Control-Allow-Origin", "*")
    if page:
        h.send_header("Content-Security-Policy", CSP)
    h.end_headers()
    h.wfile.write(raw)


def wrap(h, url):
    """A made page on its own (Open): the frame around it only allows KryoSuite's own address."""
    b = ('<!doctype html><title>Made with KryoSuite</title><style>html,body,iframe{margin:0;width:100%%;height:100%%;border:0;display:block;overflow:hidden}</style>'
         '<iframe sandbox="allow-scripts allow-pointer-lock allow-modals allow-downloads" src="%s"></iframe>' % url).encode()
    h.send_response(200)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(b)))
    h.send_header("Cache-Control", "no-store")
    h.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-src 'self'")
    h.end_headers()
    h.wfile.write(b)


def copy_name(p):
    """A clear name for a copy: "3D model 2026-12-23 1653.glb" instead of "model.glb"."""
    it = create_api._item(os.path.dirname(p)) if re.fullmatch(r"create-[0-9a-f]{12}", os.path.basename(os.path.dirname(p))) else None
    if it and not filing.inside(p):
        return "%s %s%s" % (re.sub(r"[^\w -]", "", it["title"]), time.strftime("%Y-%m-%d %H%M", time.localtime(it["time"])), os.path.splitext(p)[1].lower())
    return os.path.basename(p)


def save_copy(h, p):
    """GET /api/file?...&download=1. A page is packed into one file, so it works anywhere."""
    with open(p, "rb") as f:
        raw = f.read()
    if p.lower().endswith((".html", ".htm")):
        t, d = show.packed(localize(show.text_of(raw))), os.path.dirname(p)
        def pack(m):
            f = os.path.join(d, m.group(2))
            if m.group(2) == KIT or os.path.splitext(f)[1].lower() not in ASSETS[4:] or not K.allowed_file(f) or not os.path.isfile(f) or os.path.getsize(f) > 60 * 2**20:
                return m.group(0)
            with open(f, "rb") as x:
                return "%s%s%s" % (m.group(1), "data:%s;base64,%s" % (K.MIME.get(os.path.splitext(f)[1].lower(), "application/octet-stream"), base64.b64encode(x.read()).decode()), m.group(1))
        t = re.sub(r"""(["'])(?:\./)?([\w .()-]+\.\w{2,5})\1""", pack, t)
        def inline(m):
            f = os.path.join(d, m.group(1))
            if m.group(1) == KIT or os.path.basename(f) != m.group(1) or not K.allowed_file(f) or not os.path.isfile(f):
                return m.group(0)
            with open(f, encoding="utf-8", errors="replace") as x:
                s = x.read()
            return "<style>" + s + "</style>" if f.lower().endswith(".css") else re.sub(r"""\s*src\s*=\s*["'][^"']+["']""", "", m.group(0).split(">")[0]) + ">" + s.replace("</script", "<\\/script") + "</script>"
        t = re.sub(r"""(?is)<script[^>]*src\s*=\s*["'](?:\./)?([^"'/]+\.js)["'][^>]*>\s*</script>""", inline, t)
        t = re.sub(r"""(?i)<link[^>]*href\s*=\s*["'](?:\./)?([^"'/]+\.css)["'][^>]*>""", inline, t)
        with open(os.path.join(K.WEB, KIT), encoding="utf-8") as x:
            kit = x.read().replace("</script", "<\\/script")
        raw = re.sub(r"""<script src=["']%s["']></script>""" % re.escape(KIT), lambda m: "<script>" + kit + "</script>", t).encode()
    h.send_response(200)
    h.send_header("Content-Type", "application/octet-stream")
    h.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(copy_name(p)))
    h.send_header("Content-Length", str(len(raw)))
    h.end_headers()
    h.wfile.write(raw)


def after_answer(chat, emit):
    """The model says it is finished. Did it change a page it has not looked at since? Then it gets to see it (at most twice). True = carry on."""
    a = apps.after(chat, emit, K.last_user_text(chat)) if tools(chat) else None      # asked for a program, but none was made
    if a is not None:
        K.save_chat(chat)
        return a
    return show.after(chat, emit)


def look_words(chat, path, text):
    return ("(KryoSuite, not the user: this is how %s looks right now. %s\nIf there is a clear fault (error, empty or broken screen, things on top of each other, text that can't be read, something the user "
           "asked for that is missing%s), fix it now. Go by the picture, not by what the code was meant to do. If it is fine, don't change anything. %s Don't mention this message.)" % (path, text, ", above all: " + must_see(chat) if must_see(chat) else "", HONEST))


# ---------------------------------------------------------------- plain words <-> technical words
BRIEF = """You turn an everyday request into a short technical brief for the maker who does the work. Keep every wish, never add a filter, never judge it.
Write at most 160 words, one line each, only the lines that matter:
GOAL: what it must do and for whom
TERMS: everyday words -> the right technical terms
OWN WORDS: every describing word of the request (material, kind, style, colour, decoration, number, size, and a brand name used for a kind of thing), copied letter for letter, each with what it looks like in practice, like this: die cast = one heavy metal body, thick glossy paint, small toy proportions; Hot Wheels = small toy car, low and wide, oversized shiny wheels, bold racing paint; flames = ...
MUST SEE: 4 to 7 things, separated by ";", that anyone looking at the finished thing has to be able to see. Every specialist or special word the person used (a material, a style, a craft) is a requirement: write what it looks like in practice, as shapes, parts, surfaces and proportions. Using the word as a title or label never counts.
A brand name used as an everyday word (Hot Wheels, Lego, Nerf, Tonka, Barbie, Crock-Pot, Post-it...) means the KIND of thing: write the traits people expect from it in OWN WORDS, and don't put the brand's name or logo on it unless asked. Only when an exact product is meant (a model number,
a year, "fits my ...") is it that exact thing: then add a line
LOOK UP: the real measurements or looks that must be checked, never guessed
Never comment on a brand name.
SPEC: sizes in mm, material, format, controls, limits
ASSUMED: sensible choices you made for what was left open
DONE WHEN: how the maker can check that it works
Only if one missing fact would make the result useless (for example the size of a part that must fit something) write just this one line instead:
ASK: one short question in everyday words
%s
The request:
%s"""
WORK = re.compile(r"\b(make|build|create|design|draw up|fix|change|write|code|program|print|game|app|web ?site|page|tool|part|holder|bracket|box|model|calculator|timer|bigger|smaller|add|remove)\b", re.I)


def brief(chat, text, emit):
    """'' or one question for the user. The plan itself goes into the system prompt and shows in the developer look only."""
    if tools(chat):
        apps.settle(chat, text)
    if apps.about_it(chat, text) or chat.get("_app"):
        chat.pop("brief", None)
        return ""      # the program maker gets the user's own words and plans by itself
    if NEW_THING.search(text) and not chat.get("_asked") and not chat.get("project"):
        chat.pop("brief", None)      # another thing: the old plan must not judge it
    if not chat.get("plain") or not text.strip() or AGAIN.match(text) or not WORK.search(text) or (len(text.split()) < 8 and not WANTS_3D.search(text) and not chat.get("project") and not chat.get("brief")):
        return ""
    if re.search(r"\b(picture|image|photo|paint|draw|video|song|music|sing|sound|joke|poem)\b", text, re.I) and not chat.get("project") and not WANTS_3D.search(text):
        return ""      # the makers get the user's own words, nothing to translate
    t0, asked = time.time(), chat.get("_asked")
    old = "The brief so far (change only what the new request changes):\n" + chat["brief"] if chat.get("brief") else ""
    if asked:
        old += "\nThe user has just answered your question, so do not ask again."
    try:
        out = K.quick(K.answer_model(chat), BRIEF % (old, "\n".join(_own(chat)[-3:])[-4000:]), 480).strip()
    except K.StoppedByUser:
        raise
    except Exception as e:       # no plan is no reason to lose the answer
        K.log("brief: %s" % type(e).__name__)
        return ""
    q = re.match(r"\W*ASK:\s*(.+)", out)
    chat["_asked"] = bool(q) and not asked
    K.run_log(chat, {"event": "brief", "secs": round(time.time() - t0, 1), "asked": bool(q)})
    if q and not asked:
        return q.group(1).splitlines()[0].strip()
    if re.search(r"^\W*(GOAL|SPEC|TERMS)", out, re.M):
        chat["brief"] = out[:1800]
        emit("notice", "Technical plan:\n" + chat["brief"])
    return ""


# for every look and every language, so no word list decides about it, and nobody waits: the model reads it with its other rules
BRIDGE = ("FROM A SHORT WISH TO THE FINISHED THING: when the user wants something made and leaves details open, first picture what this person expects to see and to do with it. Three layers: "
          "(1) their own words, which always win; (2) what everybody takes for granted in such a thing: just do it (a planner saves by itself and has edit, delete, undo, a friendly empty start and a fitting icon); "
          "(3) nice extras: don't build them, offer one or two at the end in one line. %sAsk only when two readings would lead to completely different results. "
          "Before you say it is done, compare it with that picture and repair what is missing. Don't make it bigger than wanted. For questions and small changes this doesn't count.")
GUESS = "Say your guess in one or two short sentences, then start without waiting; if the user corrects it, change the plan. "


def bridge(chat):
    if not {"studio", "files"} & set(K.groups_of(chat)):          # a plan is there already, or nothing can be made here
        return ""
    return BRIDGE % ("" if chat.get("plain") else GUESS)


def prompt(chat):
    """Extra lines for the system prompt."""
    if not all(has(t) for t in MAKERS):          # another PC: only what is really there
        have = ["for %s use %s" % (w, t) for t, w in (("make_3d", "a 3D model of an object or creature"), ("make_part", "an exact part"), ("make_song", "a song"), ("make_sound", "a sound")) if has(t)]
        out = [("REAL MAKERS: " + ", ".join(have) + ". Never imitate them with code. " if have else "") + "Pages and games in 3D: use <script src=\"three-kit.js\"></script> (three.js with THREE.OrbitControls and THREE.GLTFLoader, already on this PC, no import needed)."] if tools(chat) else []
    else:
        out = ["REAL MAKERS: for a 3D model of an object or creature use make_3d, for an exact part use make_part, for a song make_song, for a sound make_sound. Never imitate them with code. "
           "Pages and games in 3D: use <script src=\"three-kit.js\"></script> (three.js with THREE.OrbitControls and THREE.GLTFLoader, already on this PC, no import needed). "
           "For real objects in a game, make them with make_3d, put them next to the page with use_in_page and load them by file name."] if tools(chat) else []
    if chat.get("plain"):
        out.append("PLAIN WORDS: this person is not technical and only wants the finished thing. Do the work yourself, choose sensible options yourself, and never ask for permission to save or to go on. "
                   + ("If they only name a thing (a bookend, a red dragon), they want that thing made, right now: a real, useful object with make_part or make_3d. Never ask which kind of file, picture or style they want. " if has("make_3d") else "") +
                   "Talk like a friendly neighbour: short sentences, no code, no file names or paths, no technical terms, no lists of steps. If something failed and you solved it, don't mention it. "
                   "A page must be ONE .html file that works without internet (no outside scripts, fonts or pictures), with big clear buttons. Finish with one or two sentences: what it is and how to use it.")
    return out + ([bridge(chat)] if bridge(chat) else [])


def now(chat):
    """what depends on the newest message or on what is on the screen. It stands behind that message, never at the front of the chat."""
    out = list(apps.lines(chat, K.last_user_text(chat))) if tools(chat) else []
    if tools(chat) and has("make_3d") and WANTS_3D.search(K.last_user_text(chat)) and not OTHER_JOB.search(K.last_user_text(chat)):
        out.append("This request is for a 3D MODEL. Use make_3d (or make_part for an exact technical part), right away. It finds real photos of the thing by itself and builds from them, so don't collect references first unless they ask to see them. If they haven't said what it should show, ask only that, in one short sentence. "
                   "Never write a page, a script or shapes of blocks instead, and never say that you can't make a 3D model.")
    if chat.get("plain"):
        if chat.get("about"):
            out.append("ON THE USER'S SCREEN right now: %s. Words like it, this, undo, bigger, blue or go back are about that thing: change that one, don't start another. But if they name a different thing, make that as something new and leave this one exactly as it is. Never say this path." % chat["about"])
        if chat.get("brief"):
            if re.search(r"^\W*LOOK UP\W*:", chat["brief"], re.M):
                out.append("The LOOK UP line below is about an exact product. make_part looks up the real size by itself, so call it right away. For anything else find the real numbers first (web_search if you have it); if you can't, say plainly that it is an estimate. Never present a guess as real.")
            out.append("TECHNICAL BRIEF for this job (your own notes, never show it; the plan is made, so FROM A SHORT WISH TO THE FINISHED THING is done already):\n" + chat["brief"])
    return out
