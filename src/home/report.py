# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""report.py - "Copy problem report": a short text a person can read through and send when a job stops too early.
Only numbers, dates, the version, the graphics cards and model names from this PC's own list. Every value is checked on its own; whatever doesn't look exactly
as expected is left out. No chat, title, id, file, folder, person or PC name, command or error text gets in. Nothing is sent: the page only copies it."""
import sizes  # one way of counting GB
import datetime, json, os, re, sys
import about, gpu_info, hardware, places, update

K = None                    # home_server, set by start()
ROWS, TAIL = 30, 1 << 20    # rows shown; bytes read from the end of the notes
MOST = 64 << 20             # bytes read from the end of an engine log
ENDS = {"done": "finished", "full": "context full", "empty": "empty answer", "next": "goes on in the next step", "steps": "step limit", "stop": "stopped by hand", "error": "error", "cut": "cut off", "game": "PC freed up"}
CUT = re.compile(rb"truncated = 1\b")
CLOCK = re.compile(rb"^(?:\[\d+\] ?)?(?:(\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d)|(\d{1,6})\.(\d\d)\.\d{3}\.\d{3}\b)")


def start(home):
    global K
    K = home


def _end(path, most):
    """The last part of a file as whole lines; [] when there is none."""
    try:
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - most))
            b = f.read(most)
    except OSError:
        return []
    rows = b.splitlines()
    return rows[1:] if size > most else rows


def _model(name):
    """Only the pieces KryoSuite knows from its own lists: family, size, file type. A word it doesn't know can be a person's name, so it stays on this PC."""
    if not isinstance(name, str) or not 0 < len(name) <= 200: return "a model of your own"
    try:
        import labels; known = [p for p in labels.apart(name) if p["known"] and p["group"] in ("family", "size", "codes", "free", "trained") and not re.fullmatch(r"[\d.]+", p["piece"])]
    except Exception: known = []
    return " ".join(p["piece"] for p in known) if any(p["group"] == "family" for p in known) else "a model of your own"


def _models():
    try:
        return K.models()
    except Exception:
        return []


def _num(d, k, most=10 ** 9):
    v = d.get(k)
    return round(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= most else None


def _row(line, labels):
    """One ended answer as a line of text, None when the row is damaged."""
    try:
        d = json.loads(line.decode("utf-8"))
        t = d["t"] if isinstance(d, dict) else ""
        datetime.datetime.strptime(t, "%Y-%m-%d %H:%M:%S")
    except (ValueError, KeyError, TypeError, RecursionError):
        return None
    v, m, used, ctx = d.get("v"), d.get("model"), _num(d, "used"), _num(d, "ctx")
    out = [t]
    if isinstance(v, str) and re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,3}( trial \d{1,3})?", v):
        out.append(v)
    if m is not None:
        out.append(_model(m) if isinstance(m, str) and m in labels else "another model")
    e = d.get("end")
    if isinstance(e, str) and e in ENDS:
        out.append("end: %s (%s)" % (e, ENDS[e]))
    if used is not None or ctx is not None:
        out.append("memory %s of %s" % ("?" if used is None else used, "?" if ctx is None else ctx))
    out += ["%s %d" % (word, _num(d, k)) for k, word in (("wrote", "wrote"), ("steps", "steps"), ("secs", "seconds"), ("again", "tried again")) if _num(d, k) is not None]
    if d.get("gave_up") is True:
        out.append("gave up")
    return ", ".join(out)


def ended():
    ms = _models()
    labels = {x for m in ms for x in (m.get("label"), m.get("name"), m.get("id")) if isinstance(x, str) and x}
    rows = [r for r in (_row(x, labels) for x in _end(os.path.join(places.get("logs"), "ends.jsonl"), TAIL)) if r]
    return rows[-ROWS:]


def cuts():
    """How often the engine itself ran out of chat memory, and when. Numbers only: no line of its log is passed on."""
    n, when = 0, []
    for name in ("llama-server.out.log", "llama-server.log"):
        for line in _end(os.path.join(places.get("logs"), name), MOST):
            if CUT.search(line):
                n += 1
                m = CLOCK.match(line)
                if m:
                    when.append(m[1].decode().replace("T", " ") if m[1] else "%d min %d s after its start" % (int(m[2]), int(m[3])))
    return n, when[-ROWS:]


def _cards():
    cs = hardware.source() or gpu_info.cards()
    if not cs:
        return "no graphics card that AI models can use" if gpu_info._nv["bad"] else "no NVIDIA graphics card"
    return " + ".join("%s %s" % (re.sub(r"[^\w .()-]", "", str(c["name"]))[:60], sizes.whole(int(c["total"]))) for c in cs)


KINDS = {"make": "making a picture", "edit": "changing a picture", "face": "changing a picture, same face", "bigger": "making a picture bigger", "cutout": "cutting out a picture", "speak": "speaking", "invent": "making up a voice", "copy": "copying a voice", "sound": "making a sound", "song": "making a song"}
TROUBLE = ("memory", "card lost", "no card", "shader", "model file", "start", "stopped", "no answer", "no sound", "too slow", "other")          # extras\\create\\small.py says these
LOOKS = {"not asked": "not asked", "no card": "AMD's part found no card", "other card": "AMD's part found another kind of card", "ended": "AMD's part ended without a word", "no answer": "AMD's part gave no answer", "plain": "only the simpler way gave sound", "processor": "the card gave up, the processor did it"}
BOXED = {"no card": "the driver offers no card through Vulkan", "ended": "the list of cards ended without a word", "no answer": "the list of cards gave no answer"}      # cards used through Vulkan


ERRORS = ("OutOfMemoryError", "RuntimeError", "AcceleratorError", "NotImplementedError", "OSError", "FileNotFoundError", "ImportError", "ModuleNotFoundError", "ValueError", "TypeError", "KeyError", "AttributeError", "AssertionError", "MemoryError", "SafetensorError", "other")
STEPS = ("UNETLoader", "CLIPLoader", "VAELoader", "CLIPTextEncode", "KSampler", "VAEDecode", "VAEEncode", "LoraLoaderModelOnly", "TextEncodeQwenImage21", "TextEncodeQwenImageEditPlus", "LoadBackgroundRemovalModel", "SeedVR2Preprocess")
WRONG = ("flat", "noise", "shape", "size", "not bigger", "not cut out", "silent", "no speech", "other")


def _try(line):
    """What the try after adding a maker found out, one line of text; None when the row is damaged. Words come only from the lists here and in extras\\makers\\trials.py."""
    try:
        d = json.loads(line.decode("utf-8"))
        datetime.datetime.strptime(d["t"], "%Y-%m-%d %H:%M:%S")
        what = KINDS[d["what"]]
    except (ValueError, KeyError, TypeError, RecursionError):
        return None
    word = lambda k, form=r"[A-Za-z0-9 ]{1,40}": d[k] if isinstance(d.get(k), str) and re.fullmatch(form, d[k]) else ""
    secs, out = d.get("secs") if isinstance(d.get("secs"), dict) else {}, [d["t"], what, "worked" if d.get("ok") is True else "did not work"]
    card = word("card", r"(AMD|NVIDIA|Intel)?(\((R|TM)\))? ?(Radeon|GeForce|RTX|GTX|Quadro|Arc|Iris)[\w .()-]{0,50}")
    out += [card] if card else []
    out += ["chip " + word("family", r"gfx[0-9a-f]{3,5}")] if word("family", r"gfx[0-9a-f]{3,5}") else []
    out += ["%s %d s" % (say, _num(secs, k)) for k, say in (("first", "first small one"), ("full", "full size"), ("sound", "length of the sound")) if _num(secs, k) is not None]
    out += ["graphics memory %d of %d MB left at the lowest" % (_num(d, "card_low"), _num(d, "card_mb"))] if _num(d, "card_low") is not None and _num(d, "card_mb") is not None else []
    out += ["memory %d of %d MB left at the lowest" % (_num(d, "ram_low"), _num(d, "ram"))] if _num(d, "ram_low") is not None and _num(d, "ram") is not None else []
    out += ["on the " + d["on"]] if d.get("on") in ("card", "processor") else []
    out += ["kind: " + d["kind"]] if d.get("kind") in TROUBLE or re.fullmatch(r"refused \d{3}", str(d.get("kind"))) else []
    look = d.get("look")
    if isinstance(look, str) and look:
        m = re.fullmatch(r"([A-Za-z]{1,30}(?:Error|Exception)) ?(\d{0,6})", look)
        out.append((BOXED.get(look) if d.get("maker") == "vulkan" else None) or LOOKS.get(look) or ("AMD's part stopped: " + " ".join(x for x in m.groups() if x) if m else "AMD's part stopped"))
    out += ["the card was not given back, so the engine started again"] if d.get("kept") is True else []
    out += [say + d[k] for k, say, known in (("wrong", "sound: " if d["what"] in ("speak", "invent", "copy", "sound") else "picture: ", WRONG), ("where", "when: ", ("start", "stopped")), ("error", "error: ", ERRORS), ("step", "step: ", STEPS)) if isinstance(d.get(k), str) and d[k] in known]
    return ", ".join(out)


def tries():
    return [r for r in map(_try, _end(os.path.join(places.get("data"), "makers", "tries.jsonl"), TAIL)) if r][-10:]


def fault():
    """The kind of the last error in KryoSuite's own notes, a word from ERRORS and its time. Never its text: that can hold names and folders."""
    for line in reversed(_end(getattr(K, "LOG", "") or "", 1 << 18)):
        m = re.match(rb"(\d{4}-\d\d-\d\dT\d\d:\d\d)", line)
        for k in ERRORS[:-1] if m else ():
            if re.search(rb"\b%s\b" % k.encode(), line):
                return "Last error in KryoSuite's notes: %s, %s" % (k, m[1].decode().replace("T", " "))
    return ""


def text():
    w, ms = sys.getwindowsversion(), _models()
    try:
        first = K.jload(K.SETTINGS, {}).get("default_model")
    except Exception:
        first = None
    m = next((m for m in ms if m.get("status") == "loaded"), None) or next((m for m in ms if m["id"] == first), None) or (ms[0] if len(ms) == 1 else None)
    n, when = cuts()
    rows = ended()
    out = ["KryoSuite problem report", "Made: " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "KryoSuite: " + (about.number() or "own build"),
           "Windows: %s, build %d" % ("11" if w.build >= 22000 else "10", w.build), "Graphics: " + _cards(), "Memory: %s" % ("%d GB" % hardware.ram_gb() if hardware.ram_gb() else "not known"),
           "Model: " + (_model(m.get("label") or m["id"]) if m else "none"), "Context size: %s" % (int(m["ctx"]) if m and m.get("ctx") else "not known"), "",
           "Context was full in the engine: %d times" % n if n != 1 else "Context was full in the engine: once"]
    out += ["- " + x for x in when]
    out += [x for x in [fault(), update.last()] if x]
    out += ["", "How the last answers ended:"] + (["- " + r for r in rows] or ["Nothing recorded yet."])
    made = tries()
    out += ["", "Tries of added makers:"] + ["- " + r for r in made] if made else []
    return "\r\n".join(out) + "\r\n"
