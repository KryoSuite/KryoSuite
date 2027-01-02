# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# create_api.py - KryoSuite "Create": songs, 3D models, exact 3D parts, sounds, materials and song splitting. Standard library only.
# Every pipeline runs in its own process inside a Windows job object: a crash cannot take the app down, Cancel ends the whole
# process tree, and nothing is left on a graphics card if KryoSuite itself goes away.
#   app side     start(K), handle(K, h, method, url, query), chat_slot(...), cancel(jid), cancel_all(), estimate(...), note_time(...)
#   child side   python create_api.py --child spec.json   |   python create_api.py --probe <pipelines folder>
# ADDING A PIPELINE: one Pipe(...) entry below + one run_<name>(spec, say) function. The words travel as JSON (or a UTF-8 file)
# and are never trimmed, rewritten or logged. One graphics-card job at a time: GATE (chats in this app), AI\stack\engine.lock
# (routines, benchmarks, picture maker) and the picture maker's own "busy" flag.
import collections, contextlib, ctypes, datetime, http.client, importlib, json, math, mimetypes, os, re, shutil, socket, subprocess, sys, threading, time, traceback, urllib.parse, urllib.request, uuid

_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _here)      # the child process runs without this folder on its path
import filing, hardware, job_times, places
import safe_json
import spans
import nogo
sys.path.remove(_here)

AI = places.at()
ROOT = places.at("stack", "create")            # the pipelines
OUT = places.at("creations")                   # finished things: OUT\<shelf>\<day>\<job>\ + kryo.json
LOCK = places.at("stack", "engine.lock")
OWNER_FLAG = places.at("work", "owner-busy.flag")      # only for what KryoSuite does by itself (ahead.py): a job the person starts never waits for it
GATEWAY = places.url("pictures")                    # picture and video maker
VIDEO_GATEWAY = GATEWAY if places.mine or "video" not in places.PORTS else places.url("video")
COMFY = places.url("comfy")
VOICE = places.url("voice")                      # voice maker
FFPROBE = places.at("tools", "ffmpeg", "bin", "ffprobe.exe")
DATA = UPLOADS = None                                 # set by start()
NOWIN = 0x08000000
MAX_HOURS = 3
STEMS = ("drums", "bass", "vocals", "piano", "ac_guitar", "e_guitar", "wind", "pitched_perc", "keys", "sitar", "sfx", "strings")
PIC, SOUND, VIDEO = (".png", ".jpg", ".jpeg", ".webp"), (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac"), (".mp4", ".mov", ".mkv", ".webm")


class Plain(ValueError):
    """An error whose text is already in plain words for the person."""


# ====================================================================== pipelines
Step = collections.namedtuple("Step", "name lock need_mb card")   # lock: hold engine.lock; card: only this card (part of its name)


class Pipe:
    def __init__(self, id, title, shelf, doing, maker, clean, run, steps, group):
        self.id, self.title, self.shelf, self.doing, self.maker, self.clean, self.run, self.steps, self.group = id, title, shelf, doing, maker, clean, run, steps, group


def _num(b, k, d, lo, hi, what, kind=float):
    v = b.get(k)
    if v in (None, ""):
        return d
    try:
        v = kind(v)
    except (TypeError, ValueError):
        raise Plain("%s needs to be a number." % what)
    if not (lo <= v <= hi):   # also catches NaN
        raise Plain("%s goes from %g to %g." % (what, lo, hi))
    return v


def _seed(b):
    return _num(b, "seed", None, 0, 2 ** 48, "The seed", int)


def _pick(b, k, allowed, d):
    v = b.get(k) or d
    if v not in allowed:
        raise Plain("That choice isn't available.")
    return v


def _words(b, k="words", need=None):
    v = b.get(k)
    v = "" if v is None else v
    if not isinstance(v, str):
        raise Plain("The words have to be text.")
    if need and not v.strip():
        raise Plain(need)
    return v   # exactly as typed


def _length(path):
    try:
        r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, timeout=20, creationflags=NOWIN)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return None


# clean(fields) -> (settings for the runner, settings that decide how long it takes)
def clean_song(b):
    style, lyrics = _words(b), _words(b, "lyrics")
    inst = bool(b.get("instrumental"))
    if inst:
        lyrics = ""
    if not (style.strip() or lyrics.strip()):
        raise Plain("Type what the song should sound like first.")
    eng = _pick(b, "engine", ("yue2", "ace"), "yue2")
    lo, hi = (1, 900) if eng == "yue2" else (10, 600)
    secs = _num(b, "seconds", 120.0, lo, hi, "The length in seconds")
    p = {"words": style, "lyrics": lyrics, "instrumental": inst, "engine": eng, "seconds": secs, "seed": _seed(b)}
    k = {"engine": eng, "len": int(math.ceil(secs / 30.0) * 30)}
    if eng == "yue2":
        p["plan"] = k["plan"] = _pick(b, "plan", ("full", "melody", "off"), "full")
    p["steps"] = k["steps"] = _num(b, "steps", None, 1, 200, "Steps", int)
    return p, k


def clean_cover(b):
    song = safe_input(b.get("song"), SOUND, "Pick a song first.")
    p, k = clean_song({"words": _words(b, need="Type how the song should sound now."), "lyrics": b.get("lyrics"), "engine": "yue2", "steps": b.get("steps"), "seed": b.get("seed"),
                       "seconds": b.get("seconds") or min(900.0, max(5.0, _length(song) or 120.0))})
    return dict(p, song=song), {x: k[x] for x in ("engine", "len", "steps")}


def _3d(b):
    eng = _pick(b, "engine", ("trellis2", "hunyuan"), "trellis2")
    return {"engine": eng, "size_mm": _num(b, "size_mm", 100.0, 5, 1000, "The size in mm"), "add_base": b.get("add_base") is True, "alone": b.get("alone") is True, "metal": b.get("metal") is True, "seed": _seed(b)}, {"engine": eng}


def clean_3d_words(b):
    p, k = _3d(b)
    p["words"] = _words(b, need="Type what you want to see in 3D first.")
    return dict(p, picture=safe_input(b["picture"], PIC, "Pick a picture first.")) if b.get("picture") else p, k


def clean_3d_picture(b):
    p, k = _3d(b)
    return dict(p, picture=safe_input(b.get("picture"), PIC, "Pick a picture first.")), k


def clean_part(b):
    pics = b.get("pictures") or []
    if not isinstance(pics, list) or len(pics) > 4:
        raise Plain("Use up to 4 pictures of the same part.")
    pics = [safe_input(p, PIC, "Pick a picture first.") for p in pics]
    words = _words(b, need=None if pics else "Type what the part should be, or add a picture of it.")
    return {"words": words, "pictures": pics, "size_mm": _num(b, "size_mm", None, 1, 2000, "The size in mm")}, {"from": "pictures" if pics else "words"}


def clean_material(b):
    seam = _pick(b, "seamless", ("auto", "yes", "no"), "auto")
    p = {"seed": _seed(b)}
    if b.get("picture"):
        p.update(picture=safe_input(b["picture"], PIC, "Pick a picture first."), seamless=seam)
        return p, {"from": "picture"}
    p.update(words=_words(b, need="Type what the material is, or pick a picture of it."), painter=_pick(b, "painter", ("zimage", "qwen21"), "zimage"))
    return p, {"from": "words", "painter": p["painter"]}


def _splitter():
    d = _at(ROOT, "split")
    return "split_song" if os.path.isfile(os.path.join(d, "split_song.py")) else "deformer_run"


def _stems():
    if _splitter() == "deformer_run":
        return STEMS
    try:
        return _load(_at(ROOT, "split"), "split_song").STEMS
    except Exception:
        return STEMS


def clean_split(b):
    song = safe_input(b.get("song"), SOUND + VIDEO, "Pick a song first.")
    want = b.get("stems") or list(_stems())
    if not isinstance(want, list) or any(s not in _stems() for s in want):
        raise Plain("That instrument isn't on the list.")
    n = _length(song)
    return {"song": song, "stems": want, "overlap": _num(b, "overlap", 0.5, 0, 0.95, "Overlap")}, {"min": int(math.ceil(n / 60.0)) if n else 0, "tracks": len(want)}


def clean_sound(b):
    steps = _num(b, "steps", 100, 1, 500, "Steps", int)
    return {"words": _words(b, need="Type the sound you want to hear first."), "seconds": _num(b, "seconds", 10.0, 0.5, 30, "The length in seconds"), "steps": steps,
            "guidance": _num(b, "guidance", 4.0, 0, 20, "How closely it follows your words"), "seed": _seed(b)}, {"steps": steps}


def clean_foley(b):
    v = safe_input(b.get("video"), VIDEO, "Pick a video first.")
    n = _length(v)
    if n is not None and not 1.0 <= n <= 15.05:
        raise Plain("That video is %d seconds long. This works with videos from 1 to 15 seconds." % round(n))
    steps = _num(b, "steps", 50, 1, 500, "Steps", int)
    return {"words": _words(b), "video": v, "steps": steps, "guidance": _num(b, "guidance", 4.5, 0, 20, "How closely it follows your words"), "seed": _seed(b)}, \
        {"steps": steps, "len": int(math.ceil((n or 0) / 5.0) * 5)}


FOLDERS = {"materials": "tatami-deformer", "split": "tatami-deformer"}


def _at(root, tool):
    """The folder of this maker: below the pipelines folder on the first install, elsewhere wherever the settings say (each one has a folder of its own)."""
    own = os.path.join(root, FOLDERS.get(tool, tool))
    return own if places.mine else places.tool(tool) or own


# ---------------------------------------------------------------------- the child process: one function per pipeline
def _load(folder, name):
    sys.path.insert(0, folder)
    return importlib.import_module(name)


def _hook(mod, name, before):
    """Say a stage each time the pipeline reaches one of its own functions (in this process only; its files are not touched)."""
    real = getattr(mod, name, None)
    if real:
        def f(*a, **k):
            before(*a)
            return real(*a, **k)
        setattr(mod, name, f)


def _cli(cmd, say, first):
    """Run a pipeline that has its own venv. Its last output line is one JSON object."""
    say(first)
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=sys.stderr, cwd=os.path.dirname(cmd[1]), creationflags=NOWIN)
    last = ""
    for raw in p.stdout:
        line = raw.decode("utf-8", "replace").strip()
        if re.fullmatch(r"PROGRESS \d+/\d+", line):
            say("%s, part %s of %s" % ((first,) + tuple(line[9:].split("/"))))
            continue
        last = line or last
    code = p.wait()
    try:
        r = json.loads(last)
    except ValueError:
        r = {}
    if not isinstance(r, dict):
        r = {}
    if code or r.get("error"):
        raise RuntimeError(("OutOfMemory: " if code == 3 else "BadInput: " if code == 2 else "") + str(r.get("error") or "stopped with code %s" % code))
    return r


def _added(folder):
    """A maker that came with "Add features" (extras\\create): it starts its own program, and works on small cards or none, only slower."""
    return os.path.isfile(os.path.join(os.path.dirname(folder), "box.py"))


def _py(folder):
    p = os.path.join(folder, "venv", "Scripts", "python.exe")
    return p if os.path.exists(p) or not _added(folder) else _python()


def _lacks(m, names):
    """Which of these files a maker doesn't have. Added ones know it themselves: each of their parts has a folder of its own."""
    return m.missing(names) if hasattr(m, "missing") else [n for n in names if not os.path.isfile(os.path.join(m.MODELS, n))]


def _slower(pid):
    """Can this one also be made without a big card?"""
    f, tool = globals().get("_at"), globals().get("NEEDS", {}).get(pid)
    return bool(f and tool) and _added(f(ROOT, tool))


def _own_card(pid, settings=None):
    """The AMD or Intel card an added maker works on: {"name", "free", "need"}, or None."""
    for f in (places.get("features") or {}).values() if _slower(pid) else ():
        if isinstance(f, dict) and f.get("make") == NEEDS[pid] and f.get("maker"):
            try:
                with open(f["maker"], encoding="utf-8-sig") as x:
                    d = json.load(x)
                if d.get("maker") in ("amd", "intel") and not d.get("cpu") and d.get("engine_choice", (settings or {}).get("engine")) == (settings or {}).get("engine"):
                    import anycard
                    c = max((c for c in anycard.measured() if c["maker"] == d.get("maker")), key=lambda c: c["total"], default=None)
                    if c:
                        return {"name": anycard.plain(c["name"]), "free": c["total"] - c["used"], "need": int(d.get("need_mb") or (10800 if (settings or {}).get("engine") == "ace" else 8000))}
            except Exception:
                pass
    return None


def _need(pid, need, settings=None):
    """MB on the card this one wants. An added maker says it itself, because it knows which size was put on this PC."""
    if _slower(pid):
        for f in (places.get("features") or {}).values():
            if isinstance(f, dict) and f.get("make") == NEEDS[pid] and f.get("maker"):
                try:
                    with open(f["maker"], encoding="utf-8-sig") as x:
                        d = json.load(x)
                    if d.get("engine_choice", (settings or {}).get("engine")) == (settings or {}).get("engine") and d.get("need_mb"):
                        return int(d["need_mb"])
                except (OSError, ValueError):
                    pass
    return 10800 if (settings or {}).get("engine") == "ace" else need


def _card_name(c):
    return str(c.get("name") if isinstance(c, dict) else c[1] if isinstance(c, (list, tuple)) else c)


def run_song(s, say):
    m, p = _load(_at(s["root"], "music"), "music_maker"), s["params"]
    _hook(m, "start_comfy", lambda c, *a: say("Getting the song maker ready"))
    _hook(m, "run_job", lambda *a: say("Making the song"))
    _hook(m, "save_out", lambda *a: say("Saving the song"))
    kw = {k: p[k] for k in ("plan", "steps") if p.get(k)}
    if p.get("song"):            # a cover: YuE2 listens to the melody of this song
        kw.update(cover_of=p["song"], plan="melody")
    f = m.make_music(p["words"], p["lyrics"], seconds=p["seconds"], model=p["engine"], seed=p.get("seed"), out_dir=s["out"], **kw)
    return {"main": f, "files": {"song": f}}


def run_3d(s, say):
    os.environ["KRYO_3D_OUT"] = s["out"]
    m, p = _load(_at(s["root"], "3d"), "make3d"), s["params"]
    m.PREFER = _card_name(s["card"]) if s.get("card") else None
    if s["step"] == "picture" and p.get("picture"):
        return {"carry": {"picture": p["picture"]}}
    if s["step"] == "picture":   # words to 3D, part 1: the normal picture maker (it has its own queue), helper off
        say("Making the picture first")
        pic = m.picture_from_words(p["words"], p.get("seed"))
        return {"carry": {"picture": pic["path"], "picture_seconds": pic.get("seconds")}}
    src = s["carry"].get("picture") or p["picture"]
    extra = {"prompt_sent": p["words"], "picture_seconds": s["carry"].get("picture_seconds")} if "words" in p else None
    r = m.image_to_3d(src, engine=p["engine"], seed=p.get("seed"), size_mm=p["size_mm"], progress=say, name=p.get("words"), extra=extra, add_base=bool(p.get("add_base")), alone=bool(p.get("alone")), metal=bool(p.get("metal")))
    files = {"3D model (GLB)": r["glb"]}
    if r.get("stl"):
        files["For 3D printing (STL)"] = r["stl"]
    look = os.path.join(s["out"], "picture" + os.path.splitext(src)[1].lower())
    shutil.copyfile(src, look)
    note = "" if r.get("stl") else "The 3D model is fine, but the 3D-printing file could not be made."
    if (r.get("resolution") or m.DETAIL) < m.DETAIL:
        note = (note + " Made with less detail than usual, because the graphics cards were short of memory.").strip()
    note = (note + " " + ((r.get("stand") or {}).get("say") or "")).strip()
    return {"main": r["glb"], "files": files, "look": look, "note": note}


def run_part(s, say):
    """Exact parts: Dust writes a small CAD program, which runs locked in on the processor (stack\\part3d)."""
    sys.path.append(_here)   # for gpu_info
    m, p = _load(os.path.join(os.path.dirname(s["root"]), "part3d"), "part3d"), s["params"]
    m.COUNT = lambda d: K.usage.answer("3D part maker", d)          #
    r = m.make(p["words"], p["pictures"], s["out"], s.get("card"), p.get("size_mm"), say)
    files = {"3D model (GLB)": r["glb"]}
    if r["stl"]:
        files["For 3D printing (STL)"] = r["stl"]
    files["Editable code (Python)"] = r["code"]
    return {"main": r["glb"], "files": files, "look": r["look"], "note": r["note"]}


def run_material(s, say):
    m, p = _load(_at(s["root"], "materials"), "tatami"), s["params"]
    say("Painting the material and its maps" if "words" in p else "Making the material maps")
    kw = {"prompt": p["words"], "painter": p["painter"]} if "words" in p else {"image": p["picture"], "seamless": {"auto": None, "yes": True, "no": False}[p["seamless"]]}
    r = m.run(seed=p.get("seed"), out=s["out"], **kw)
    names = {"basecolor": "Colour", "normal": "Bumps (normal)", "height": "Height", "roughness": "Roughness", "ao": "Shadows (AO)", "texture": "Texture"}
    return {"main": r["path"], "files": {names.get(k, k): v for k, v in r["files"].items()}}


def run_split(s, say):
    d, p = _at(s["root"], "split"), s["params"]
    r = _cli([s.get("python") or _py(d), os.path.join(d, _splitter() + ".py"), p["song"], "--stems", ",".join(p["stems"]), "--overlap", str(p["overlap"]), "--out", s["out"]],
             say, "Splitting the song into instruments")
    names = {"ac_guitar": "Acoustic guitar", "e_guitar": "Electric guitar", "pitched_perc": "Pitched percussion", "sfx": "Effects"}
    return {"main": next(iter(r["files"].values())), "files": {names.get(k, k.capitalize()): v for k, v in r["files"].items()}}


def K_CARDS():
    """Short names of the main card and the helper card on this PC (one card: the same twice). Read here, because this runs in its own process."""
    a = hardware.short_names().get(hardware.main()) or ""
    return re.sub(r"\D.*$", "", a) or a, hardware.short_names().get(hardware.side()) or re.sub(r"\D.*$", "", a) or a


def _sound(s, say, script, first, args, out):
    d, p = _at(s["root"], "sound"), s["params"]
    words = os.path.join(s["out"], "words.tmp")
    with open(words, "wb") as f:
        f.write(p["words"].encode("utf-8"))   # read back as bytes by the runner: nothing added, nothing trimmed
    seed = p.get("seed")
    if seed is None:   # the runner's own default is always 0, which would give the same sound every time
        seed = int.from_bytes(os.urandom(4), "big") >> 1
    main, side = K_CARDS()       # the runner's own two words for "the main card" and "the helper card"
    card = main if main in (s.get("card") or "") else side
    cmd = lambda c: [s.get("python") or _py(d), os.path.join(d, script), "--prompt-file", words, "--out", out, "--seed", str(seed), "--steps", str(p["steps"]), "--card", c] + args
    try:
        try:
            r = _cli(cmd(card), say, first)
        except RuntimeError as e:
            if not str(e).startswith("OutOfMemory") or card == main:
                raise
            s["room"]()   # the bigger card may still hold the chat model
            r = _cli(cmd(main), say, first + ", now on the bigger card")
    finally:
        os.remove(words)
    r["seed"] = seed
    return r


def run_sound(s, say):
    p, out = s["params"], os.path.join(s["out"], "sound.wav")
    r = _sound(s, say, "run_moss.py", "Making the sound", ["--seconds", str(p["seconds"]), "--cfg", str(p["guidance"])], out)
    return {"main": r["wav"], "files": {"Sound": r["wav"]}, "seed": r["seed"]}


def run_foley(s, say):
    p, out = s["params"], os.path.join(s["out"], "video-with-sound.mp4")
    r = _sound(s, say, "run_foley.py", "Listening in on your video and making its sound", ["--video", p["video"], "--guidance", str(p["guidance"])], out)
    return {"main": r["video"], "files": {"Video with sound": r["video"], "Only the sound": r["wav"]}, "seed": r["seed"]}


ONE = lambda need, card=None: [Step("make", True, need, card)]
PIPES = {p.id: p for p in (
    Pipe("song", "Song", "songs", "a song is being made", "song maker", clean_song, run_song, ONE(8000), "song"),
    Pipe("cover", "Cover", "songs", "a cover is being made", "song maker", clean_cover, run_song, ONE(8000), "cover"),
    Pipe("3d_words", "3D model", "3d", "a 3D model is being made", "3D maker", clean_3d_words, run_3d, [Step("picture", False, 0, None), Step("make", True, 9500, "fast")], "3d"),
    Pipe("3d_picture", "3D model", "3d", "a 3D model is being made", "3D maker", clean_3d_picture, run_3d, ONE(9500, "fast"), "3d"),
    Pipe("part3d", "3D part", "3d", "a 3D part is being made", "part maker", clean_part, run_part, ONE(11300), "part"),
    Pipe("sound", "Sound", "sounds", "a sound is being made", "sound maker", clean_sound, run_sound, ONE(10000), "sound"),
    Pipe("foley", "Sound for a video", "sounds", "sound for a video is being made", "video sound maker", clean_foley, run_foley, ONE(10000), "sound"),
    Pipe("material", "Material", "materials", "a material is being made", "material maker", clean_material, run_material, ONE(10000, "main"), "material"),
    Pipe("split", "Split song", "songs", "a song is being split", "song splitter", clean_split, run_split, ONE(7200), "split"),
)}
SHELVES = ("songs", "3d", "sounds", "materials")
NEEDS = {"song": "music", "cover": "music", "3d_words": "3d", "3d_picture": "3d", "part3d": "parts", "sound": "sound", "foley": "sound", "material": "materials", "split": "split"}      # pipeline -> tool of this PC (places.py)


def probe(root):
    """{pipeline: "" when ready, else a plain reason}. Runs in a child: loads no model and touches no card."""
    out, sys.dont_write_bytecode = {}, True
    here = lambda tool, *p: os.path.exists(os.path.join(_at(root, tool), *p))

    def check(pid, f):
        try:
            out[pid] = f() or ""
        except Exception as e:
            print("probe %s: %r" % (pid, e), file=sys.stderr)
            out[pid] = "This one can't be checked right now."
    gone = "Not ready yet: %s"

    def song():
        if not here("music", "music_maker.py"):
            return gone % "the song maker isn't here."
        m = _load(_at(root, "music"), "music_maker")
        for k, spec in m.SPECS.items():
            miss = _lacks(m, spec["needs"])
            out["song:" + k] = gone % ("%d of its files %s missing." % (len(miss), "is" if len(miss) == 1 else "are")) if miss else ""
        out["cover"] = out["song:yue2"] or (gone % "the part that listens to a song isn't here." if _lacks(m, ["sheetsage2_bf16.safetensors"]) else "")
        return out["song:yue2"] and out.get("song:ace")

    def three():
        if not here("3d", "make3d.py"):
            return gone % "the 3D maker isn't here."
        m = _load(_at(root, "3d"), "make3d")
        for k, names in m.FILES.items():
            miss = _lacks(m, names)
            out["3d:" + k] = gone % ("%d of its files %s missing." % (len(miss), "is" if len(miss) == 1 else "are")) if miss else ""
        out["3d:busy_pictures"] = "" if os.path.isfile(m.BIREFNET) else "For now, use a picture with a plain or see-through background."
        out.setdefault("3d:hunyuan", gone % "it isn't here.")
        return out["3d:trellis2"] and out["3d:hunyuan"]

    def part():
        if not places.mine:       # there the chat model builds it (exact.py), this button has a maker of its own
            return "Ask for it in a chat: exact parts are made there."
        d = os.path.join(os.path.dirname(root), "part3d")
        if not os.path.isfile(os.path.join(d, "part3d.py")):
            return gone % "the part maker isn't here."
        miss = _load(d, "part3d").missing()
        return gone % ("%d of its files %s missing." % (len(miss), "is" if len(miss) == 1 else "are")) if miss else ""

    def snd(script, files):
        if not here("sound", script):
            return gone % "the sound maker isn't here."
        if not here("sound", "venv", "Scripts", "python.exe") and not here("sound", "moss_worker.py"):
            return gone % "the sound maker isn't set up."
        m = _load(_at(root, "sound"), script[:-3])
        miss = files(m)
        return gone % ("%d of its files %s missing." % (len(miss), "is" if len(miss) == 1 else "are")) if miss else ""
    td = lambda t, f, py: "" if here(t, f) and (not py or here(t, "venv", "Scripts", "python.exe")) else gone % "it isn't here."

    def split():
        new = here("split", "split_song.py")
        r = "" if new else td("split", "deformer_run.py", True)
        if r:
            return r
        m = _load(_at(root, "split"), "split_song" if new else "deformer_run")
        return "" if os.path.isfile(m.CKPT) else gone % "1 of its files is missing."
    out["cover"] = gone % "the song maker isn't here."
    check("song", song)
    check("3d_words", three)
    out["3d_picture"] = out["3d_words"]
    if not out["3d_words"] and not places.tool("pictures"):
        out["3d_words"] = "From words also needs the picture maker. Add \"Make pictures\", or start from a picture."
    check("part3d", part)
    check("sound", lambda: snd("run_moss.py", lambda m: [] if m.MODEL.is_dir() else [m.MODEL]))
    check("foley", lambda: snd("run_foley.py", lambda m: m.missing_files()))
    check("material", lambda: td("materials", "tatami.py", False))
    check("split", split)
    return out


def child(spec_file):
    sys.stdin.readline()   # the app says "go" once this process is safely inside its job object
    with open(spec_file, encoding="utf-8") as f:
        s = json.load(f)
    pipe_out = os.fdopen(os.dup(1), "w", encoding="ascii")
    os.dup2(2, 1)          # anything a pipeline prints goes to the log, never into the protocol
    tell = lambda o: (pipe_out.write("@@" + json.dumps(o) + "\n"), pipe_out.flush())
    say = lambda t: tell({"stage": str(t)})
    s["room"] = lambda: (tell({"room": True}), sys.stdin.readline())
    os.makedirs(s["out"], exist_ok=True)
    sys.dont_write_bytecode = True
    try:
        tell({"result": PIPES[s["pipe"]].run(s, say)})
        return 0
    except BaseException as e:
        traceback.print_exc()
        tell({"error": "%s: %s" % (type(e).__name__, e)})
        return 1


# ====================================================================== Windows job object: the whole process tree is one thing
class _Basic(ctypes.Structure):
    _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", ctypes.c_uint32), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                ("e", ctypes.c_uint32), ("f", ctypes.c_size_t), ("g", ctypes.c_uint32), ("h", ctypes.c_uint32)]


class _Limits(ctypes.Structure):
    _fields_ = [("Basic", _Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]


class Tree:
    def __init__(self):
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = ctypes.c_void_p
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        self.h = k.CreateJobObjectW(None, None)
        lim = _Limits()
        lim.Basic.LimitFlags = 0x2000   # KILL_ON_JOB_CLOSE
        if not self.h or not k.SetInformationJobObject(self.h, 9, ctypes.byref(lim), ctypes.sizeof(lim)):
            raise OSError("job object: %d" % ctypes.get_last_error())

    def add(self, p):
        if not self.k.AssignProcessToJobObject(self.h, int(p._handle)):
            raise OSError("job object: %d" % ctypes.get_last_error())

    def kill(self):
        if self.h:
            self.k.TerminateJobObject(self.h, 1)

    def close(self):
        h, self.h = self.h, None
        if h:
            self.k.CloseHandle(h)


# ====================================================================== one graphics-card job at a time
class Gate:
    """Chats of this app on one side, Create jobs on the other; never both. Chats may overlap each other as before."""
    def __init__(self):
        self.c, self.chats, self.making = threading.Condition(), 0, None

    def begin(self, what):
        import tune
        tune.give_way("a job")
        with self.c:
            if self.chats or self.making:
                return False
            self.making = what
            return True

    def end(self):
        with self.c:
            self.making = None
            self.c.notify_all()


GATE = Gate()
K = None
JOBS = collections.OrderedDict()      # id -> job (queued, running, failed; finished ones for this session)
READY, _ready_at = {}, 0
_mx, _wake, _started = threading.RLock(), threading.Event(), False
_run = {"jid": None, "tree": None}


@contextlib.contextmanager
def chat_slot(emit=None, stop_key=None, pictures=True):
    """Wrap every request to a chat model. Waits (in plain words) while a Create job or a picture or video has the graphics cards.
    pictures=False: this model lives on a card the picture maker leaves alone. Gives False when Stop was pressed while waiting: then don't ask the model at all."""
    told = go = False
    import stuck, tune
    tune.give_way()          # 0.2.26: a test engine leaves the cards first
    wait = stuck.Waiting("a picture or video that is being made")
    while not go:
        if K is not None and stop_key is not None and stop_key in K.state["stops"]:
            break
        if pictures and GATE.making is None and pictures_busy():   # a chat asked during a picture squeezed in beside it and both crawled
            if emit and not told:
                told = True
                emit("notice", "One thing at a time: a picture or video is being made right now. Your answer starts by itself right after.")
            wait()
            time.sleep(0.4)
            continue
        with GATE.c:
            if GATE.making is None:
                GATE.chats += 1
                go = True
                break
            what = GATE.making
            if told:
                GATE.c.wait(0.5)
        wait.what = "another job (%s)" % what
        wait()
        if not told:
            told = True
            j = JOBS.get(_run["jid"]) or {}
            left = _left(j)
            if emit:
                emit("notice", "One thing at a time: %s right now. Your answer starts by itself%s." % (what, " in " + human(left) if left else " right after"))
    try:
        yield go
    finally:
        if go:
            with GATE.c:
                GATE.chats -= 1
            _wake.set()


def _lock_text():
    try:
        with open(LOCK, encoding="utf-8-sig", errors="replace") as f:
            return f.read().strip(), time.time() - os.path.getmtime(LOCK)
    except OSError:
        return None, 0


MINE = "create:"


def _lock_pid(t):
    m = re.search(r"pid (\d+)", t or "")
    return int(m.group(1)) if m and t.startswith(MINE) else None


def _alive(pid):
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    code = ctypes.c_uint32()
    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259


def _lock_foreign():
    """Someone else's engine.lock (older than 4 h = forgotten, the rule the benchmarks use). A lock of ours whose app is gone is removed."""
    t, age = _lock_text()
    if t is None:
        return False
    pid = _lock_pid(t)
    if pid == os.getpid():
        return False
    if (pid and (age > 180 or not _alive(pid))) or age > 4 * 3600:   # a living KryoSuite touches its lock every 5 s
        try:
            os.remove(LOCK)
        except OSError:
            pass
        return os.path.exists(LOCK)
    return True


def _lock_take(what):
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return _lock_pid(_lock_text()[0]) == os.getpid()
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("%s %s in KryoSuite (pid %d)" % (MINE, what, os.getpid()))
    return True


def _lock_keep(what):
    """Still here: the picture maker ignores a "create:" lock nobody has touched for 3 minutes (KryoSuite gone)."""
    t = _lock_text()[0]
    if t is None:   # "Pause background tests" removes engine.lock, but this job still has the card
        _lock_take(what)
    elif _lock_pid(t) == os.getpid():
        try:
            os.utime(LOCK)
        except OSError:
            pass


def _lock_drop():
    if _lock_pid(_lock_text()[0]) == os.getpid():
        for _ in range(20):
            try:
                return os.remove(LOCK)
            except FileNotFoundError:
                return
            except OSError:
                time.sleep(0.05)


_game = places.get("game", {})        # the game this PC makes room for, if there is one
GAME, GAME_TIP = _game.get("name") or "Your game", "Only a small, light model is loaded. It stays in the background, whatever you're doing, and is there when you ask it something. For big jobs, take AI or Shared"


def game_running():
    if not _game.get("exe"):
        return False
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + _game["exe"], "/NH"], capture_output=True, text=True, creationflags=NOWIN)
    return _game["exe"] in r.stdout


GAME_FIRST = GAME + " is running. Close it first, then ask again."


def needs_card(name):
    """A chat's tool that may not run next to the game."""
    return bool(re.search(r"(?:^|_)(make_image|edit_image|enlarge_image|cut_out_image|make_video|speak|design_voice)$", str(name or "")))


def _maker_busy(url):
    """Working, or waiting for us to finish."""
    try:
        socket.create_connection(("127.0.0.1", int(url.rsplit(":", 1)[1])), timeout=0.3).close()   # Windows needs 2 s to say a closed port is closed
        with urllib.request.urlopen(url + "/health", timeout=3) as r:
            h = json.loads(r.read())
            return bool(h.get("busy") or h.get("waiting"))
    except Exception:
        return False


def pictures_busy():
    return _maker_busy(GATEWAY) or VIDEO_GATEWAY != GATEWAY and _maker_busy(VIDEO_GATEWAY)


def _maker_at_work():
    """Is a picture, voice or video maker in the middle of a job?"""
    import msvcrt
    try:
        with open(places.at("stack", "maker.lock"), "r+b") as f:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def blocker(chats=True):
    """Why nothing heavy may start now, in plain words, or None. chats=False: this job already holds the gate, so a waiting chat is waiting for US."""
    if game_running():
        return "Waiting until %s is closed. It starts by itself." % GAME
    if chats and (GATE.chats or _chatting()):
        return "Waiting for the chat answer to finish. It starts by itself."
    if _lock_foreign():
        return "Waiting: another program is using the graphics cards. It starts by itself."
    if pictures_busy() or any(j.get("state") == "running" and str(i).startswith("tool-") for i, j in list(K.state["jobs"].items())):
        return "Waiting for a picture or video to finish. It starts by itself."
    if not places.mine and _maker_at_work():
        return "Waiting for a picture, voice or video to finish. It starts by itself."
    if _maker_busy(VOICE):
        return "Waiting for a voice to finish. It starts by itself."
    if any(j.get("state") == "running" and str(i).startswith("mashup-") for i, j in list(K.state["jobs"].items())):
        return "Waiting for your mashup to finish. It starts by itself."
    if any(j.get("state") == "running" and j.get("kind") == "mode" for j in list(K.state["jobs"].values())):
        return "Waiting for the switch between AI, Shared and Sidekick to finish. It starts by itself."
    try:
        if any(m.get("status") == "loading" for m in K.models()):
            return "Waiting for the chat model to finish getting ready. It starts by itself."
    except Exception:
        pass
    return None


def _chatting():
    """Is a chat being answered? A chat that waits for its own job here (magic_api.WAITING) does not count, or both would wait for each other."""
    mine = sys.modules.get("magic_api")
    mine = set(mine.WAITING) if mine else set()
    if not mine:
        return K.generating()
    wa = set(K.waiting_approval_chats())
    return any(a.get("busy") and c not in wa and c not in mine for c, a in list(K.ACTIVE.items()))


def _cards():
    return [{"name": g["name"], "free": int(g["total"]) - int(g["used"]), "total": int(g["total"])} for g in K.gpus() if not hardware.foreign(g["name"])]       # what makes pictures, songs and videos runs on NVIDIA cards only


def _fit(need, only=None):
    """The smallest card that has room."""
    ok = [c for c in _cards() if c["free"] >= need and (not only or only in c["name"])]
    return sorted(ok, key=lambda c: c["total"])[0]["name"] if ok else None


class NoRoom(Exception):
    pass


def _only(card):
    """Step card "main" -> the main card's name on this PC (home\\hardware.py). "fast" = the main card when it can be freed, else any."""
    return K.hardware.main_name() if card in ("main", "fast") else card


def _stays(m):
    """Models that don't use the main card stay loaded (models.ini decides, not their names)."""
    return K.hardware.off_main(m, K.model_cards(m["id"]))


def _best_there_is():
    """No card here holds the whole job: as much room as the biggest one can give, the rest goes into normal memory. None = no card."""
    c = max(_cards(), key=lambda c: c["total"], default=None)
    if c:
        try:
            make_room(int(c["total"] * 0.85), c["name"], 10)
        except NoRoom:
            pass
    return c and c["name"]


def make_room(need, only=None, wait=20):
    """Name of a card with room. The chat model steps aside only when nothing fits as things are; helpers on the second card stay."""
    if not need or not _cards():
        return None
    hit = _fit(need, only)
    if hit:
        return hit
    for m in K.models():
        if m.get("status") in ("loaded", "loading") and not _stays(m):
            try:
                if not K.engine_stop_for(m["id"]):
                    K.http("POST", K.ENGINE + "/models/unload", {"model": m["id"]}, timeout=120)
            except Exception:
                pass
    end = time.time() + wait
    while time.time() < end:
        hit = _fit(need, only)
        if hit:
            return hit
        time.sleep(1)
    raise NoRoom()


# ====================================================================== how long will it take
def _times_file():
    return os.path.join(DATA, "create-times.jsonl")


time_key = job_times.key   # short names and numbers only


def note_time(kind, settings, secs):
    with _mx:
        job_times.FILE = _times_file()
        job_times.note(kind, settings, secs)


def _runs(kind, settings=None):
    job_times.FILE = _times_file()
    return job_times.runs(kind, settings)


def usual_seconds(kind, settings=None):
    """75th percentile of the last 8 real runs with these settings (same rule as model loading), or None."""
    runs = _runs(kind, settings)
    return int(runs[int(0.75 * (len(runs) - 1) + 0.5)] + 1) if runs else None


def how_long(kind, settings=None):
    """The sentence about the time: the real runs on this PC, before the first one a range from what its card can do."""
    runs, guess = _runs(kind, settings), None
    if not runs:
        try:
            pipe = PIPES.get(kind)
            card = _fit(_need(kind, pipe.steps[-1].need_mb, settings), _only(pipe.steps[-1].card)) if pipe else None
            guess = job_times.first(kind, settings or {}, K.hardware.pace(card))
        except Exception:
            pass
    return job_times.usually(runs, guess)


def tidy(now):
    """Finished and cancelled jobs leave the memory after an hour. What was made stays in the Gallery."""
    with _mx:
        for i, j in list(JOBS.items()):
            if j["state"] in ("done", "cancelled") and now - K.state["jobs"].get(i, {}).get("ended", 0) > 3600:
                JOBS.pop(i)


def human(s):
    if s < 55:
        return "about %d seconds" % max(5, int(math.ceil(s / 5.0) * 5))
    return spans.about(math.ceil(s / 60.0) * 60 if s < 3600 else s)


def estimate(kind, settings=None, need_mb=8000, only=None):
    """For a Create job: how long, which card, what waits and whether the chat model steps aside.
    {"seconds": n or None, "text": one short plain line: how long, which parts are busy, what pauses}"""
    secs = usual_seconds(kind, settings)
    t = how_long(kind, settings)
    own = _own_card(kind, settings)
    try:
        if not secs and not own and _slower(kind) and K.hardware.too_small(need_mb):
            t = "This PC makes it a slower way, because %s. How long that takes shows after the first one." % ("the job is bigger than its graphics card" if _cards() else "it has no NVIDIA graphics card")
    except Exception:
        pass
    try:
        cards = _cards()
        hit = _fit(need_mb, only)
        moves = not hit and bool(cards)
        name = hit or next((c["name"] for c in sorted(cards, key=lambda c: -c["total"]) if not only or only in c["name"]), "")
    except Exception:
        name, moves = "", False
    if own:
        name, moves = own["name"], own["free"] < own["need"]
    name = re.sub(r"NVIDIA |GeForce ", "", name)
    try:
        other = [n for r, n in ((r, hardware.short_names().get(r["index"])) for r in hardware.rows()) if hardware.foreign(r["name"])] if not name else []
    except Exception:
        other = []
    t += " It doesn't use the %s: only chats can so far." % " or the ".join(other) if other else "" if hardware.no_nvidia() else " Keeps the %s busy." % ((name + " graphics card") if name else "graphics card")
    t += " Chats, pictures and videos wait until it's done."
    if _loaded():
        t += " " + (ASIDE if moves else STAYS)
    return {"seconds": secs, "text": t}


ASIDE, STAYS = "The chat model steps aside for it and comes back by itself.", "The chat model can stay."


def _loaded():
    try:
        return [m for m in K.models() if m.get("status") in ("loaded", "loading")]
    except Exception:
        return []


def _aside(kind):
    """Does the chat model have to leave its card for this? (Create jobs: see estimate.)"""
    on = _loaded()
    if not on or kind == "mashup":   # mashups use the second card and unload nothing
        return ""
    if kind == "mode":
        return "The chat model is changed for it, so chats wait until it's done."
    if kind == "voice":
        gone = [m for m in on if "CUDA0" in K.model_cards(m["id"])]
    else:
        gone = [m for m in on if not _stays(m)]
    return ASIDE if gone else STAYS


def before(kind, settings, doing=""):
    """What is going to happen, how long it takes on this PC, and whether the chat model has to step aside."""
    wait = "It starts by itself after this: %s right now." % GATE.making if GATE.making else ""
    return " ".join(x for x in (doing, how_long(kind, settings), _aside(kind), wait) if x)


def _measured(kind):
    """What an added video maker says about its job right now: {"says", "done": 0 to 1 or None, "left": seconds or None}. None = nothing, then the earlier runs count."""
    if kind != "video" or VIDEO_GATEWAY == GATEWAY or GATE.making:      # GATE.making: this one is still waiting
        return None
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(VIDEO_GATEWAY + "/health", timeout=3) as r:
            p = json.loads(r.read()).get("progress")
        return p if isinstance(p, dict) and p.get("says") else None
    except Exception:
        return None


class Making:
    """One heavy job outside the Create queue: says first what happens and how long, then keeps its line in the jobs list moving."""
    def __init__(self, kind=None, settings=None, doing="", tell=None, row=None, jid=None, note=False):
        self.kind, self.settings, self.row, self.jid, self.note, self.good = kind, settings, row, jid, note, True
        self.tell, self.over, self.t, self.t0 = tell or toast, threading.Event(), None, time.time()
        self.text = before(kind, settings, doing) if kind else ""

    def __enter__(self):
        if self.kind:
            self.tell(self.text)
            if self.row is not None:
                self.t = threading.Thread(target=self._tick, daemon=True)
                self.t.start()
        return self

    def _tick(self):
        j, n = {"state": "running", "usual": usual_seconds(self.kind, self.settings), "began": time.time()}, 0
        while not self.over.is_set() and self.row.get("state") == "running":
            if GATE.making and self.kind != "mode":
                j["began"], line = time.time(), "waiting: " + GATE.making
            else:
                line = _tail(j)
            left = _left(j)
            self.row.update(stage=line, eta_s=int(left) if left else None)
            if j["usual"]:
                self.row["progress"] = round(min(0.95, (time.time() - j["began"]) / j["usual"]), 2)
            real = _measured(self.kind)
            if real:
                self.row.update(stage=real["says"], eta_s=real.get("left") or None)
                if real.get("done") is not None:
                    self.row["progress"] = round(real["done"] if j["usual"] else max(self.row.get("progress") or 0, real["done"]), 2)
            if n % 5 == 0 and self.jid and not self.row.get("hidden"):
                K.publish("job", dict(self.row, id=self.jid), self.row.get("chat"))
            n += 1
            self.over.wait(1)

    def __exit__(self, kind, e, tb):
        self.over.set()
        if self.t:
            self.t.join(3)
        if self.row is not None:
            self.row["eta_s"] = None
            if self.kind and kind is None and self.good:
                self.row["progress"] = 1.0
        if self.kind and self.note and kind is None and self.good:
            note_time(self.kind, self.settings, time.time() - self.t0)


def toast(text):
    K.publish("notice", {"text": text, "toast": True})


DOING = {"make_image": "I'm making your picture now.", "enlarge_image": "I'm making your picture bigger now.", "cut_out_image": "I'm cutting your picture out now.", "edit_image": "I'm changing your picture now.", "make_video": "I'm making your video now.",
         "speak": "I'm making the voice now.", "design_voice": "I'm making the voice now.", "switch_mode": "I'm switching the priority now."}


def wake(kind="pictures"):
    """Starts an added maker when it isn't running. The first install starts its own ones elsewhere."""
    if not places.mine:
        import kryo_tools
        kryo_tools.ready(kind)


def one_painter():
    """Only one picture maker is here: then there is nothing to choose in the settings."""
    try:
        return not places.mine and len(_studio().PAINTERS) < 2
    except Exception:
        return False


def _studio():
    d = places.at("stack", "image")
    if d not in sys.path:
        sys.path.append(d)
    import studio
    return studio


def picture_plan(b, edit=False):
    """What the picture maker will use for this request (same choices as studio_picture in image_gateway.py)."""
    st = _studio()
    s = st.settings()
    painter = "qwen21" if edit else b.get("painter") or st.choose_painter(b.get("original_text") or b.get("prompt") or "")
    helper = b.get("helper") or s["picture_helper"]
    return job_times.picture(painter, b.get("speed") or s["picture_speed"], edit, "heretic" if b.get("uncensored_chat") and helper == "official" else helper)


def video_plan(b):
    if not places.mine:
        n = re.search(r"\d+(?:\.\d+)?", str(b.get("seconds") or ""))       # a chat may write "7.5" or "5 s"; the maker reads it the same way
        return job_times.video(max(2, min(20, int(float(n[0])))) if n and float(n[0]) else 5, "wan22", bool(b.get("image_path") or b.get("start_image")))
    s = _studio().settings()
    return job_times.video(max(2, min(20, int(b.get("seconds") or s["video_seconds"]))), b.get("video_model") or s.get("video_model", "official"), bool(b.get("image_path") or b.get("start_image")))


def tool_plan(tool, b):
    return ("video" if re.search(r"video|sing|quick_upscale", tool) else "picture"), job_times.tool(tool, b.get("video_path"), b.get("audio_path"), _studio().settings().get("lipsync_model", "infinitetalk") if places.mine else None)


def mode_plan(mode, model=None):
    if not places.mine:
        return {"mode": mode}
    return {"mode": mode, "model": model or {"work": K.shelf.pick(None), "desk": "desk-qwen4-be"}.get(mode)}


def chat_plan(name, a):
    """(tool, kind, settings, note the time here?) when a chat's tool is a heavy job, else None."""
    m = re.search(r"(?:^|_)(make_image|edit_image|enlarge_image|cut_out_image|make_video|speak|design_voice|switch_mode)$", str(name or ""))
    if not m:
        return None
    tool, a = m.group(1), a if isinstance(a, dict) else {}
    if tool == "make_video" and not places.mine:
        return tool, "video", video_plan(a), False
    try:
        if tool in ("enlarge_image", "cut_out_image"):
            return tool, "picture", job_times.tool("cutout" if tool == "cut_out_image" else "upscale_image"), False
        if tool == "edit_image" and not places.mine:
            return tool, "picture", picture_plan({"speed": "best"}, True), False
        s = _studio().settings()
        if tool == "switch_mode":
            return tool, "mode", mode_plan(a.get("mode")), False
        if tool in ("speak", "design_voice"):
            return tool, "voice", job_times.voice("design" if tool == "design_voice" else "preset", a.get("text")), False
        if tool == "make_video":
            return (tool, "video", video_plan(a), False) if s.get("video_engine", "ltx25") == "ltx25" else (tool, "video", {"engine": "wan22", "len": a.get("seconds", 5)}, True)
        if s.get("picture_engine") != "qwen21":
            return tool, "picture", {"engine": "zimage", "way": "quick"} if tool == "make_image" else {"engine": "edit", "speed": "best" if a.get("quality") == "best" else "fast"}, False
        if tool == "edit_image":
            return tool, "picture", picture_plan(dict(a, speed={"fast": "turbo", "best": "best"}.get(a.get("quality"))), True), False
        return tool, "picture", picture_plan(a), False
    except Exception:
        return tool, "video" if tool == "make_video" else "picture", {"engine": "other"}, False


def _too_long(tool, a):
    """The added video maker makes up to 20 seconds at once: said before it begins, not found out afterwards."""
    n = re.search(r"\d+(?:\.\d+)?", str(a.get("seconds") or "")) if tool == "make_video" and not places.mine and isinstance(a, dict) else None
    return " This maker does up to 20 seconds, so I'll make 20." if n and float(n[0]) > 20 else ""


def chat_job(name, a, emit, row, jid):
    """with chat_job(...): around a chat's tool call. Does nothing for tools that are not heavy."""
    c = chat_plan(name, a)
    return Making(c[1], c[2], DOING[c[0]] + _too_long(c[0], a), lambda t: emit("notice", t), row, jid, c[3]) if c else Making()


class Steps:
    """The same for Claude Code and OpenCode, which run their tools themselves: watches their steps go by."""
    def __init__(self, chat, emit):
        self.chat, self.emit, self.on, self.seen = chat, emit, {}, set()

    def see(self, ev, d):
        i = d.get("id") if isinstance(d, dict) else None
        if ev == "tool_start" and i not in self.seen and d.get("args") and chat_plan(d.get("tool"), d["args"]):
            self.seen.add(i)
            if game_running():
                return   # the maker refuses and says why
            jid = uuid.uuid4().hex[:8]
            row = K.state["jobs"][jid] = {"tool": d["tool"], "title": chat_plan(d["tool"], d["args"])[0].replace("_", " "), "owner": "kryosuite", "kind": "tool", "stage": "", "chat": self.chat["id"],
                                          "hidden": bool(self.chat.get("test")), "started": time.time(), "state": "running", "status": "running"}
            self.on[i] = (chat_job(d["tool"], d["args"], self.emit, row, jid).__enter__(), row, jid)
        elif ev == "tool_end" and i in self.on or ev in ("done", "error"):
            for k in [i] if ev == "tool_end" else list(self.on):
                m, row, jid = self.on.pop(k)
                m.good = ev == "tool_end" and not str(d.get("text", "")).startswith("Error")
                m.__exit__(None, None, None)
                row.update(state="done" if m.good else "error", status="done" if m.good else "error", stage="ready" if m.good else "stopped", ended=time.time())
                if not row["hidden"]:
                    K.publish("job", dict(row, id=jid), self.chat["id"])


# ====================================================================== plain words for what went wrong
def explain(raw, pipe, again):
    """(what happened, what happens next, kind). kind: retry = worth one more try by itself, room = wait for memory, stop = needs the person."""
    t, m = str(raw), pipe.maker
    calm = "Nothing else was affected, and your words are kept here."
    big = re.search(r"no card that big: (\d+)", t)
    big = next((g for g in (8, 10, 12, 16, 24, 32) if big and g * 942 >= int(big[1])), 48 if big else 0)      # a card as sold, with a little of it taken by Windows
    rules = (
        *([(r"no card that big", "This needs an NVIDIA graphics card.", "Your %s works for chats, but not for this yet. Nothing was started, and your words are kept here." % " and ".join(hardware.short_names().values()), "stop")]
          if hardware.rows() and all(hardware.foreign(r["name"]) for r in hardware.rows()) else []),
        (r"no part after", "I tried three times, but no working part came out of it.", "Say it more simply, with the sizes in mm, or show a clear picture. For figures, animals and other soft shapes, use 3D model instead. Your words are kept here.", "stop"),
        (r"words too long for the part maker", "Your text is longer than the part maker can read in one go. Nothing was cut or changed.", "Make the text a bit shorter, then press Make it.", "stop"),
        (r"picture unreadable", "One of the pictures could not be opened.", "Pick it again, or save it as PNG or JPG first. " + calm, "stop"),
        (r"no card that big", "There is no smaller version of this one yet.", ("It works with a graphics card that has %d GB of memory or more. " % big if big else "") + "Nothing was started, and your words are kept here.", "stop"),
        (r"out ?of ?memory|both graphics cards are busy|not enough (free )?graphics memory|allocation on device", "The graphics cards didn't have enough free memory for this.", None, "room"),
        (r"busy background|background remover", "The picture has a busy background, and the part that cuts things out isn't installed yet.", "Pick a picture with a plain or see-through background and it will work.", "stop"),
        (r"tokens; this model reads", "Your text is longer than the %s can read in one go. Nothing was cut or changed." % m, "Make the text a bit shorter, then press Make it.", "stop"),
        (r"takes 1 to 15 s", "That video is too long or too short.", "Use a video from 1 to 15 seconds.", "stop"),
        (r"missing model files|is missing:|not found|BadInput|no such file", "Something the %s needs isn't there." % m, "Check that the file you picked still exists. " + calm, "stop"),
        (r"changed the words", "The picture maker changed your words, so I stopped before making the wrong thing.", calm, "stop"),
        (r"ConnectionRefused|refused it|URLError|timed out", "The picture maker didn't answer.", None, "retry"),
        (r"already (in use|running)|picture maker is busy", "The %s was still finishing something else." % m, None, "retry"),
        (r"in \d+ minutes|too long", "It took far longer than it should, so I stopped it.", None, "retry"),
        (r"damaged|came back|came out broken|is empty|made no song|NaN|not finite|maps missing", "What came out was broken, so I threw it away.", None, "retry"),
    )
    what, nxt, kind = "The %s stopped in the middle." % m, None, "retry"
    for pat, w, n, k in rules:
        if re.search(pat, t, re.I):
            what, nxt, kind = w, n, k
            break
    if not nxt:
        nxt = "I'm trying once more by myself." if again else calm + " Press Try again when you like."
    return what, nxt, kind


# ====================================================================== the queue
_busy = [False]         # the list could not be read at the start: a copy of it must be safe before it is written over


def _save():
    with _mx:
        if _busy[0]:
            if not safe_json.keep(os.path.join(DATA, "create-queue.json")):
                return
            _busy[0] = False
        keep = {k: {x: v for x, v in j.items() if not x.startswith("_")} for k, j in JOBS.items() if j["state"] in ("queued", "running", "failed")}
        tmp = os.path.join(DATA, "create-queue.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(keep, f)
                f.flush()
                os.fsync(f.fileno())
        except OSError as e:         # disk full: the jobs go on, only the list of them is not on the disk
            K.log("create: the list of jobs could not be saved (%s)" % type(e).__name__)
            return
        for n in range(10):
            try:
                return os.replace(tmp, os.path.join(DATA, "create-queue.json"))
            except PermissionError:
                time.sleep(0.05 * (n + 1))


def _left(j):
    if j.get("state") != "running" or not j.get("usual") or not j.get("began"):
        return None
    return max(0, j["usual"] - (time.time() - j["began"])) or None


def _line(j):
    if j["state"] != "running":
        return j.get("stage") or ""
    return "%s - %s" % (j["stage"], _tail(j))


def _tail(j):
    gone, left = time.time() - j["began"], _left(j)
    return human(left) + " left" if left else "taking a bit longer than usual" if j.get("usual") else "%s so far" % spans.said(gone) if gone >= 60 else "just started"


def _show(j):
    """Mirror into the app's own jobs list (Jobs tab, status line)."""
    s = j["state"]
    row = K.state["jobs"].setdefault(j["id"], {"tool": "create", "title": PIPES[j["pipe"]].title, "owner": "kryosuite", "kind": "create", "chat": None})
    row.update(state={"failed": "error"}.get(s, s), status={"failed": "failed"}.get(s, s), started=j.get("began") or j["asked"], stage=(j["error"]["what"] + " " + j["error"]["next"]) if s == "failed" else _line(j))
    left = _left(j)
    row["progress"] = 1.0 if s == "done" else round(min(0.95, (time.time() - j["began"]) / j["usual"]), 2) if s == "running" and j.get("usual") else 0.0
    row["eta_s"] = int(left) if left else None
    if s in ("done", "failed", "cancelled"):
        row.setdefault("ended", time.time())
    else:
        row.pop("ended", None)
    if K.state["jobs"].get(j["id"]) is row:
        K.publish("job", dict(row, id=j["id"]))


def _set(j, state=None, stage=None):
    with _mx:
        if j["state"] == "cancelled" and state != "cancelled":
            return
        changed = (state and state != j["state"]) or (stage is not None and stage != j.get("stage"))
        if state:
            j["state"] = state
        if stage is not None:
            j["stage"] = stage
        if changed:
            _save()
            _show(j)


def add(pid, fields):
    pipe = PIPES.get(pid)
    if not pipe:
        raise Plain("I don't know how to make that.")
    why = READY.get(pid) or READY.get({"song": "song:", "3d_words": "3d:", "3d_picture": "3d:"}.get(pid, "?") + str(fields.get("engine") or {"song": "yue2"}.get(pid, "trellis2")))
    if why:
        raise Plain(why)
    params, settings = pipe.clean(fields)
    j = {"id": "create-" + uuid.uuid4().hex[:12], "pipe": pid, "params": params, "settings": settings, "state": "queued", "stage": "Next in line", "asked": time.time(),
         "tries": 0, "boots": 0, "after": 0, "usual": usual_seconds(pid, settings)}
    with _mx:
        JOBS[j["id"]] = j
        _save()
    _show(j)
    _wake.set()
    return j


def maker_of(tool):
    """The added maker that does this step: "pictures", "video", "voice" or None."""
    t = re.sub(r"^.*__", "", str(tool or ""))
    if t in ("make_image", "edit_image", "enlarge_image", "cut_out_image", "precise_edit", "upscale_image", "cutout"):
        return "pictures"
    if t == "make_video" or t in getattr(K, "VIDEO_TOOLS", ()):
        return "video" if "video" in places.PORTS else "pictures"
    return "voice" if t in ("speak", "design_voice", "clone_voice") else None


def shared(kind, but=None, chat=None):
    """Is this maker busy with another job as well? Ending it would take that one along. The same chat's lines are one job."""
    with _mx:
        r = JOBS.get(_run["jid"]) if _run["jid"] and _run["jid"] != but else None
        if kind == "pictures" and r and r.get("_step") == "picture":
            return True
    return any(i != but and not (chat and x.get("chat") == chat) and x.get("state") == "running" and maker_of(x.get("tool")) == kind for i, x in list(K.state["jobs"].items()))


def cancel(jid):
    """(http code, answer). Comes back only when the job and everything it started are really gone."""
    j = JOBS.get(jid)
    if not j:
        return 404, {"error": "That job isn't there any more."}
    if j["state"] not in ("queued", "running"):
        return 409, {"error": "That one is already finished."}
    with _mx:
        j["_stop"] = True
        tree = _run["tree"] if _run["jid"] == jid else None
        _set(j, "cancelled", "Stopped by you")
        if tree:
            tree.kill()
    if tree and j.get("_step") == "picture" and not places.mine:
        if not shared("pictures", jid):
            places.end(["pictures"])
    elif tree and j.get("_step") == "picture":   # the picture itself is painted by the normal picture maker
        try:
            urllib.request.urlopen(urllib.request.Request(COMFY + "/interrupt", data=b"{}", headers={"Content-Type": "application/json"}), timeout=5).close()
        except Exception:
            pass
    _wake.set()
    end = time.time() + 15
    while _run["jid"] == jid and time.time() < end:
        time.sleep(0.05)
    return 200, {"ok": True}


class Halted(OSError):
    """Stop was pressed while a picture was being made for something else."""


def door_picture(body, stop, timeout):
    """One picture from the picture door, for a 3D model for example. Stop closes the line, and the maker ends this one picture, never another chat's. -> the door's answer"""
    u = urllib.parse.urlparse(GATEWAY); line, box = http.client.HTTPConnection(u.hostname, u.port, timeout=timeout), {}

    def ask():
        try:
            line.request("POST", "/api/studio/picture", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Kryo-End": "1"})
            r = line.getresponse(); d = json.loads(r.read())
            if r.status != 200:
                raise OSError("the picture maker said no (%s)" % r.status)
            box["d"] = d
        except Exception as e:
            box["e"] = e
    if stop():
        raise Halted("stopped")
    t = threading.Thread(target=ask, daemon=True); t.start()
    while t.is_alive():
        t.join(0.2)
        if stop() and t.is_alive():
            try:
                line.sock.shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError):
                pass
            line.close()
            raise Halted("stopped")
    if "e" in box:
        raise box["e"]
    return box["d"]


def cancel_all():
    ids = [k for k, j in list(JOBS.items()) if j["state"] in ("queued", "running")]
    for i in ids[::-1]:
        cancel(i)
    return ids


class Stopped(Exception):
    pass


def _folder(j):
    return os.path.join(OUT, PIPES[j["pipe"]].shelf, time.strftime("%Y-%m-%d", time.localtime(j["asked"])), j["id"])


def _python():
    p = os.path.join(os.path.dirname(sys.executable), "python.exe")
    return p if os.path.exists(p) else sys.executable


def _spawn(j, step, carry, card):
    spec = os.path.join(DATA, j["id"] + ".spec.json")
    with open(spec, "w", encoding="utf-8") as f:
        json.dump({"pipe": j["pipe"], "step": step.name, "params": j["params"], "carry": carry, "out": _folder(j), "root": ROOT, "card": card, "python": CHILD_PYTHON}, f)
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", PYTHONIOENCODING="utf-8")
    if not CHILD_PYTHON:
        env.pop("CUDA_VISIBLE_DEVICES", None)
    tail, got, last = collections.deque(maxlen=80), {}, time.time()
    tree = Tree()
    p = None
    try:
        p = subprocess.Popen([_python(), "-I", "-X", "utf8", os.path.abspath(__file__), "--child", spec], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             env=env, cwd=DATA, creationflags=NOWIN)
        tree.add(p)
        with _mx:
            if j.get("_stop"):
                raise Stopped()
            _run["tree"], j["_step"] = tree, step.name

        def answer():
            try:
                p.stdin.write(b"go\n"); p.stdin.flush()
            except OSError:
                pass

        def read():
            for raw in p.stdout:
                try:
                    o = json.loads(raw[2:]) if raw.startswith(b"@@") else {}
                except ValueError:
                    o = {}
                if "stage" in o:
                    _set(j, stage=o["stage"])
                elif "room" in o:
                    try:
                        make_room(K.hardware.cap(14000), _only("main"), 20)
                    except NoRoom:
                        pass
                    answer()
                else:
                    got.update(o)
        rs = [threading.Thread(target=read, daemon=True), threading.Thread(target=lambda: tail.extend(p.stderr), daemon=True)]
        [r.start() for r in rs]
        answer()
        t0 = time.time()
        while p.poll() is None:
            time.sleep(0.1)
            if j.get("_stop"):
                tree.kill()
            if time.time() - t0 > MAX_HOURS * 3600:
                got["error"] = "took too long"
                tree.kill()
            if time.time() - last > 5:
                last = time.time()
                _show(j)
                if step.lock:
                    _lock_keep(PIPES[j["pipe"]].doing)
        tree.kill()   # anything the pipeline left behind goes too
        [r.join(10) for r in rs]
        if j.get("_stop"):
            raise Stopped()
        if "result" not in got or got.get("error"):
            try:   # technical detail for repairs; overwritten each time, stays on this PC
                with open(os.path.join(DATA, "create-last-error.txt"), "wb") as f:
                    f.write(("%s %s\n" % (j["pipe"], got.get("error") or "ended with code %s" % p.returncode)).encode("utf-8", "replace") + b"".join(tail))
            except OSError:
                pass
            raise RuntimeError(got.get("error") or "stopped with code %s" % p.returncode)
        return got["result"]
    finally:
        with _mx:
            _run["tree"] = None
        if p and p.poll() is None:
            tree.kill()
            p.wait(10)
        tree.close()
        for x in (p.stdin, p.stdout, p.stderr) if p else ():
            try:
                x.close()
            except OSError:
                pass
        try:
            os.remove(spec)
        except OSError:
            pass


def _finish(j, res):
    d = _folder(j)
    rel = lambda f: os.path.relpath(os.path.realpath(f), os.path.realpath(d))
    files = {k: rel(v) for k, v in res["files"].items()}
    for r in list(files.values()) + [rel(res["main"])]:
        if r.startswith("..") or os.path.isabs(r) or not os.path.isfile(os.path.join(d, r)):
            raise RuntimeError("the file came out broken")
    for root, dirs, _ in os.walk(d):   # the pipeline's own scratch folder, inside this job's folder
        for x in [x for x in dirs if x == "_comfy"]:
            shutil.rmtree(os.path.join(root, x), ignore_errors=True)
    p = j["params"]
    item = {"id": j["id"], "pipe": j["pipe"], "title": PIPES[j["pipe"]].title, "words": p.get("words", ""), "lyrics": p.get("lyrics", ""), "time": time.time(), "secs": round(time.time() - j["began"], 1),
            "main": rel(res["main"]), "files": files, "look": rel(res["look"]) if res.get("look") else None, "note": res.get("note") or "",
            "settings": dict({k: v for k, v in p.items() if k not in ("words", "lyrics")}, **({"seed": res["seed"]} if res.get("seed") is not None else {}))}
    shelve(d, item, j.get("project"), j.get("name"))


class Dir(str):
    """The folder of a finished job. Several of the same day can share one, so it knows which job is meant."""
    iid = None


RECORDS = os.path.join(filing.MADE, "jobs")
_KINDS = {"songs": "Music", "3d": "3D models", "sounds": "Sounds", "materials": "Pictures"}


def shelve(d, it, project=None, name=None, step=None):
    """What a job made goes to My Creations, under the name of the thing; what isn't for the person (logs, notes, the maker's own files) goes out of sight. -> (folder, item)"""
    shelf = os.path.basename(os.path.dirname(os.path.dirname(d))); kind = "Videos" if it["main"].lower().endswith(VIDEO) else _KINDS.get(shelf, "Pictures")
    main = os.path.splitext(it["main"])[1]; to = filing.place(kind, it.get("words") or it.get("lyrics") or it["title"], main, project, name or it.get("name"), it.get("time"))
    folder, stem = os.path.split(os.path.splitext(to)[0]); taken, moved = set(), {}
    for k, r in [("", it["main"])] + list(it["files"].items()) + ([("picture", it["look"])] if it.get("look") else []):
        if r in moved:
            continue
        ext = os.path.splitext(r)[1].lower(); n = stem + ext
        if n in taken:
            n = "%s-%s%s" % (stem, filing.slug(k, 30) or "more", ext)
        i = 2
        while n in taken:
            n = "%s-%d%s" % (os.path.splitext(n)[0], i, ext); i += 1
        taken.add(n); moved[r] = n
    pairs = [(os.path.join(d, a), os.path.join(folder, b)) for a, b in moved.items()]
    rec = dict(it, main=moved[it["main"]], files={k: moved[v] for k, v in it["files"].items()}, look=moved.get(it.get("look")), dir=folder, shelf=shelf)
    filing._write(os.path.join(RECORDS, it["id"] + ".json"), rec)      # first the note, then the files: found again after a power cut, too
    step = step or filing.move
    for a, b in pairs:
        step(a, b)
    rest = os.path.join(filing.MADE, "work", it["id"])
    for x in os.listdir(d):
        try:
            step(os.path.join(d, x), os.path.join(rest, x))
        except OSError:
            pass
    for x in (d, os.path.dirname(d)):
        try:
            os.rmdir(x)
        except OSError:
            break
    out = Dir(folder); out.iid = it["id"]
    return out, rec


def _record(iid):
    """A job in My Creations. Its files may have been renamed or sorted since."""
    p = os.path.join(RECORDS, iid + ".json"); it = filing._read(p, None)
    if not isinstance(it, dict) or not isinstance(it.get("dir"), str) or it.get("id") != iid:
        return None
    was = os.path.join(it["dir"], it["main"]); now = filing.now(was)
    if now != was and os.path.isfile(now):
        new = lambda r: os.path.basename(filing.now(os.path.join(it["dir"], r))) if r else r
        it = dict(it, main=os.path.basename(now), files={k: new(v) for k, v in it["files"].items()}, look=new(it.get("look")), dir=os.path.dirname(now)); filing._write(p, it)
    return it if os.path.isfile(now) else None


def _do(j):
    pipe, carry, locked, let = PIPES[j["pipe"]], {}, False, False
    if not GATE.begin(pipe.doing):
        return
    with _mx:
        if j["state"] != "queued":
            GATE.end()
            return
        _run["jid"] = j["id"]
    try:
        for n, step in enumerate(pipe.steps):
            while step.lock and not locked:   # take the lock first, then look again: whoever was already busy goes first
                if j.get("_stop"):
                    raise Stopped()
                locked = _lock_take(pipe.doing)
                why = blocker(n == 0 or let) if locked else "Waiting: another program is using the graphics cards. It starts by itself."
                if why:
                    if locked:
                        _lock_drop()
                        locked = False
                    if n == 0:
                        return _set(j, "queued", why)
                    _set(j, stage=why.split(".")[0])
                    if let or _lock_foreign():   # whoever holds the lock may need a chat answer to get finished: let chats through meanwhile
                        let = True
                        GATE.end()
                        time.sleep(1)
                        while not GATE.begin(pipe.doing):
                            if j.get("_stop"):
                                raise Stopped()
                            time.sleep(0.2)
                    else:
                        time.sleep(1)
            card = None
            if step.need_mb:
                need = _need(j["pipe"], step.need_mb, j["params"])
                own = _own_card(j["pipe"], j["params"])          # its maker makes room on its own card: nothing here has to step aside on another one
                small = own or K.hardware.too_small(need, step.card == "main")
                if small and not _slower(j["pipe"]):
                    raise RuntimeError("this PC has no card that big: %d" % need)   # waiting would never end
                if small:
                    card = None if own else _best_there_is()
                for t in range(0 if small else 120):
                    try:
                        try:
                            card = make_room(need, _only(step.card))
                        except NoRoom:
                            if step.card != "fast":
                                raise
                            card = make_room(need)   # slower card, but it goes on
                        break
                    except NoRoom:
                        if n == 0:
                            raise   # nothing made yet: back in line
                        if j.get("_stop"):
                            raise Stopped()
                        _set(j, stage="Waiting for room on the graphics cards")
                        _lock_keep(pipe.doing)
                        time.sleep(5)
                else:
                    if not small:
                        raise RuntimeError("out of memory")
            if n == 0:
                j["began"], j["usual"] = time.time(), usual_seconds(j["pipe"], j["settings"])
                _set(j, "running", "Starting")
            if step.name == "picture" and not j["params"].get("picture") and "wake" in globals():
                wake()                       # started by the app: in the job's own process tree it would end with the job
            carry = _spawn(j, step, carry, card).copy()
            res = carry
            carry = res.get("carry", {})
            if carry.get("picture"):
                j["first_look"] = carry["picture"]   # something to look at while the 3D model is being built
        with _mx:
            if j.get("_stop"):
                raise Stopped()
            _finish(j, res)
            _set(j, "done", "Ready in the Gallery")
        note_time(j["pipe"], j["settings"], time.time() - j["began"])
        K.publish("notice", {"text": "%s ready - it's in the Gallery" % pipe.title})
    except Stopped:
        shutil.rmtree(_folder(j), ignore_errors=True)
    except NoRoom:
        j["after"] = time.time() + 15
        _set(j, "queued", "Waiting: the graphics cards are full right now. It starts by itself when there's room.")
    except Exception as e:
        shutil.rmtree(_folder(j), ignore_errors=True)
        j["tries"] += 1
        kind = explain(e, pipe, False)[2]
        again = kind != "stop" and j["tries"] < 2
        what, nxt, _ = explain(e, pipe, again)
        K.log("create: %s did not work (try %d, %s)" % (j["pipe"], j["tries"], kind))   # never the words, never the raw text
        if again:
            j["after"] = time.time() + (RETRY_ROOM if kind == "room" else RETRY)
            _set(j, "queued", what + " " + nxt)
        else:
            j["error"] = {"what": what, "next": nxt}
            _set(j, "failed", what)
    finally:
        with _mx:
            _run["jid"] = None
        if locked:
            _lock_drop()
        GATE.end()


RETRY, RETRY_ROOM, IDLE = 5, 45, 2
CHILD_PYTHON = None   # tests only: python for pipelines that normally have their own venv


JUST = 300


def later(j):
    """F4 row 24: what somebody has just asked for begins at once, also beside a game: they want it now. What still waits in line after five minutes, or was left from before a restart, doesn't start in the middle of a game."""
    import plays
    return "Waiting until your game is over. It starts by itself." if time.time() - j["asked"] > JUST and plays.game() else None


def _worker():
    while True:
        try:
            _wake.clear()
            q = [j for j in list(JOBS.values()) if j["state"] == "queued"]
            now = [j for j in q if j["after"] <= time.time()]
            if now:
                why = blocker() or later(now[0])
                if why:
                    _set(now[0], stage=why)
                else:
                    for x in now[1:]:
                        _set(x, stage="Next in line")
                    _do(now[0])
                    if now[0]["state"] != "queued":
                        continue
            _wake.wait(IDLE if q else 5)
        except Exception:
            K.log("create worker: " + traceback.format_exc()[-600:])
            time.sleep(2)


def refresh_ready(force=False):
    global _ready_at
    if not force and time.time() - _ready_at < 60:
        return
    _ready_at = time.time()
    off = {p: places.why(t) for p, t in NEEDS.items() if not places.tool(t)}
    if len(off) == len(NEEDS):          # none of the makers is on this PC: nothing to look for
        READY.clear()
        READY.update(off)
        return
    r = subprocess.run([_python(), "-I", "-X", "utf8", os.path.abspath(__file__), "--probe", ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=NOWIN)
    try:
        new = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        new = {p: "This one can't be checked right now." for p in PIPES}
    READY.clear()
    READY.update(new, **off)


def start(k):
    """Call once when the app starts, before its job sweeper. Jobs that were waiting or running carry on by themselves."""
    global K, DATA, UPLOADS, _started
    with _mx:
        if _started:
            return
        _started, K = True, k
        DATA, UPLOADS = k.DATA, os.path.join(k.HOME, "uploads")
        os.makedirs(DATA, exist_ok=True)
        old = safe_json.read(os.path.join(DATA, "create-queue.json"), {}, safe_json.rows)
        _busy[:] = [safe_json.held(os.path.join(DATA, "create-queue.json"))]
        for i, j in old.items():
            if j.get("pipe") not in PIPES or not isinstance(j.get("params"), dict) or not isinstance(j.get("asked"), (int, float)) or j.get("id") != i:
                continue
            j = dict({"state": "queued", "stage": "Next in line", "settings": {}, "tries": 0, "boots": 0, "after": 0}, **j)
            if j["state"] == "failed":
                j.setdefault("error", {"what": "This one did not work.", "next": "Press Try again when you like."})
            JOBS[i] = j
            if j["state"] == "running":
                shutil.rmtree(_folder(j), ignore_errors=True)
                j["boots"] += 1
                j["state"], j["stage"], j["after"] = "queued", "Starting again from the beginning by itself", 0
                if j["boots"] > 2:
                    j["state"], j["error"] = "failed", {"what": "This one was interrupted three times.", "next": "Your words are kept here. Press Try again when you like."}
            _show(j)
    _lock_foreign()   # tidies a lock left by an earlier run
    _save()
    job_times.FILE = _times_file()
    threading.Thread(target=job_times.learn_logs, daemon=True).start()   # once: the real times the makers already wrote down on this PC
    threading.Thread(target=lambda: refresh_ready(True), daemon=True).start()
    threading.Thread(target=_worker, daemon=True, name="create").start()


# ====================================================================== files (never a path from the page, except uploads and Gallery files)
def _inside(p, root):
    p, root = os.path.normcase(os.path.realpath(p)), os.path.normcase(os.path.realpath(root))
    return p != root and p.startswith(root.rstrip(os.sep) + os.sep)


def safe_input(p, kinds, need):
    if not p or not isinstance(p, str):
        raise Plain(need)
    p = filing.now(p)
    roots = [UPLOADS, OUT, filing.ROOT, filing.OLD, filing.MADE] + list(K.OUT_DIRS.values()) + [places.at("music")]
    if nogo.far(p, roots) or not any(_inside(p, r) for r in roots):
        raise Plain("That file isn't in a folder I may use. Pick it with the button instead.")
    if os.path.splitext(p)[1].lower() not in kinds:
        raise Plain("That kind of file doesn't work here. Use one of these: %s." % ", ".join(k[1:] for k in kinds))
    if not os.path.isfile(p):
        raise Plain("That file isn't there any more. Pick it again.")
    return os.path.realpath(p)


def _dir_of(iid):
    if not re.fullmatch(r"create-[0-9a-f]{12}", str(iid or "")):
        return None
    r = _record(iid)
    if r:
        d = Dir(r["dir"]); d.iid = iid
        return d
    for shelf in SHELVES:
        base = os.path.join(OUT, shelf)
        for day in os.listdir(base) if os.path.isdir(base) else ():
            d = os.path.join(base, day, iid)
            if os.path.isfile(os.path.join(d, "kryo.json")) and _inside(d, OUT):
                return d
    return None


def _item(d):
    if getattr(d, "iid", None):
        return _record(d.iid)
    try:
        with open(os.path.join(d, "kryo.json"), encoding="utf-8") as f:
            it = json.load(f)
        return it if re.fullmatch(r"create-[0-9a-f]{12}", it.get("id", "")) and it["id"] == os.path.basename(d) else None
    except (OSError, ValueError, AttributeError):
        return None


def library(shelf=None, limit=120):
    out = []
    for s in SHELVES if shelf is None else (shelf,) if shelf in SHELVES else ():
        base = os.path.join(OUT, s)
        for day in sorted(os.listdir(base), reverse=True) if os.path.isdir(base) else ():
            for x in os.listdir(os.path.join(base, day)) if os.path.isdir(os.path.join(base, day)) else ():
                it = _item(os.path.join(base, day, x))
                if it:
                    out.append(it)
            if len(out) >= limit * 2:
                break
    try:
        ids = sorted((e for e in os.scandir(RECORDS) if e.name.endswith(".json")), key=lambda e: -e.stat().st_mtime)[:limit * 4]
    except OSError:
        ids = []
    out += [r for r in (_record(e.name[:-5]) for e in ids) if r and (shelf is None or r.get("shelf") == shelf)]
    return sorted(out, key=lambda i: -i["time"])[:limit]


def trash(iid):
    d = _dir_of(iid)
    if not d:
        raise Plain("That one isn't there any more.")
    t = os.path.join(DATA, "trash")
    os.makedirs(t, exist_ok=True)
    dst = os.path.join(t, iid)
    if os.path.exists(dst):
        dst += time.strftime("-%H%M%S")
    try:
        if getattr(d, "iid", None):          # only this one's files: others of that day share the folder
            it = _item(d); os.makedirs(dst)
            for r in dict.fromkeys([it["main"], *it["files"].values()] + ([it["look"]] if it.get("look") else [])):
                if os.path.isfile(os.path.join(d, r)):
                    shutil.move(os.path.join(d, r), os.path.join(dst, r))
            shutil.move(os.path.join(RECORDS, iid + ".json"), os.path.join(dst, "kryo.json")); filing.tidy_up(str(d))
        else:
            shutil.move(d, dst)
    except PermissionError:
        raise Plain("That one is still open somewhere. Stop playing it, then delete it.")
    JOBS.pop(iid, None)


def _public(j):
    p = j["params"]
    return {"id": j["id"], "pipe": j["pipe"], "group": PIPES[j["pipe"]].group, "title": PIPES[j["pipe"]].title, "words": (p.get("words") or p.get("lyrics") or "")[:200], "state": j["state"], "line": _line(j), "stage": j.get("stage"),
            "progress": round(min(0.97, (time.time() - j["began"]) / j["usual"]), 3) if j["state"] == "running" and j.get("usual") else None, "error": j.get("error") if j["state"] == "failed" else None,
            "asked": j["asked"]}


TYPES = {".glb": "model/gltf-binary", ".stl": "model/stl", ".flac": "audio/flac", ".wav": "audio/wav", ".mp4": "video/mp4", ".webp": "image/webp"}


def send_file(h, f):
    """With ranges, so songs and videos can be skipped through, and without reading it all into memory."""
    size = os.path.getsize(f)
    a, b, code = 0, size - 1, 200
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", h.headers.get("Range") or "")
    if m and (m.group(1) or m.group(2)):
        a, b = (int(m.group(1)), min(size - 1, int(m.group(2) or size - 1))) if m.group(1) else (max(0, size - int(m.group(2))), size - 1)
        code = 206
        if a > b:
            h.send_response(416); h.send_header("Content-Range", "bytes */%d" % size); h.send_header("Content-Length", "0"); h.end_headers()
            return
    h.send_response(code)
    ext = os.path.splitext(f)[1].lower()
    h.send_header("Content-Type", TYPES.get(ext) or mimetypes.guess_type(f)[0] or "application/octet-stream")
    h.send_header("Accept-Ranges", "bytes")
    h.send_header("Content-Length", str(b - a + 1))
    h.send_header("Cache-Control", "private, max-age=3600")
    if code == 206:
        h.send_header("Content-Range", "bytes %d-%d/%d" % (a, b, size))
    h.end_headers()
    with open(f, "rb") as fh:
        fh.seek(a)
        left = b - a + 1
        while left > 0:
            buf = fh.read(min(1 << 20, left))
            if not buf:
                break
            h.wfile.write(buf)
            left -= len(buf)


def upload(h, qs):
    n = int(h.headers.get("Content-Length") or 0)
    name = os.path.basename((qs.get("name") or ["file"])[0].replace("\\", "/"))
    ext = os.path.splitext(name)[1].lower()
    if ext not in PIC + SOUND + VIDEO or not 0 < n <= 4 << 30:
        h.close_connection = True
        raise Plain("That kind of file doesn't work here. Use a picture, a song or a video.")
    d = os.path.join(UPLOADS, datetime.date.today().isoformat())
    os.makedirs(d, exist_ok=True)
    stem = re.sub(r"[^\w\- ]", "_", os.path.splitext(name)[0])[:60].strip() or "file"
    f = os.path.join(d, "%s_%s_%s%s" % (time.strftime("%H%M%S"), uuid.uuid4().hex[:6], stem, ext))
    try:
        with open(f + ".part", "wb") as o:
            while n > 0:
                buf = h.rfile.read(min(1 << 20, n))
                if not buf:
                    break
                o.write(buf)
                n -= len(buf)
    finally:
        if n:
            os.remove(f + ".part")
    if n:
        raise Plain("The file didn't arrive completely. Pick it again.")
    os.replace(f + ".part", f)
    return f


def _facts(pid, fields):
    """The estimate line for a half-filled form: anything still missing is simply left out."""
    pipe = PIPES[pid]
    f = dict(fields)
    if pid != "material" and not f.get("words"):
        f["words"] = "."
    try:
        s = pipe.clean(f)[1]
    except Plain:
        return None
    step = pipe.steps[-1]
    return estimate(pid, s, _need(pid, step.need_mb, s), _only(step.card))


def handle(k, h, method, u, qs):
    start(k)
    act = u.path.rsplit("/", 1)[-1]
    one = lambda n: (qs.get(n) or [""])[0]
    try:
        if method == "GET":
            if act == "state":
                if time.time() - _ready_at > 60:
                    threading.Thread(target=refresh_ready, daemon=True).start()
                web = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
                return h.send(200, {"pipes": {p.id: {"title": p.title, "group": p.group} for p in PIPES.values()}, "ready": dict(READY), "checked": bool(READY), "own": places.mine,
                                    "jobs": [_public(j) for j in list(JOBS.values()) if j["state"] in ("queued", "running", "failed")], "stems": _stems(), "viewer": os.path.isfile(os.path.join(web, "model-viewer.min.js"))})
            if act == "list":
                return h.send(200, library(one("shelf") or None, min(100000, int(one("most"))) if str(one("most") or "").isdigit() else 120))
            if act == "file":
                d = _dir_of(one("id"))
                it = d and _item(d)
                want = it and {"main": it["main"], "look": it.get("look")}.get(one("f"), it["files"].get(one("f")))
                f = os.path.join(d, want) if want else None
                if not f or not _inside(f, d) or not os.path.isfile(f):
                    return h.send(404, {"error": "That file isn't there any more."})
                return send_file(h, f)
            return h.send(404, {"error": "not found"})
        if act == "upload":
            return h.send(200, {"path": upload(h, qs)})
        b = h.body()
        if act == "start":
            return h.send(200, {"job": _public(add(b.get("pipe"), b.get("fields") or {}))})
        if act == "estimate":
            pid = b.get("pipe")
            if pid in PIPES:
                return h.send(200, _facts(pid, b.get("fields") or {}) or {"seconds": None, "text": ""})
            f = b.get("fields") or {}
            if pid in ("picture", "video"):   # Gallery tools; src = the file it is used on (only its length counts)
                src = f.get("src") if K.allowed_file(f.get("src") or "") else None
                pid, s = tool_plan(str(f.get("tool")), {"video_path": src})
                return h.send(200, {"seconds": usual_seconds(pid, s), "text": before(pid, s)})
            if pid in ("voice", "mode"):
                s = job_times.voice("preset", "x" * min(5000, int(f.get("chars") or 0))) if pid == "voice" else mode_plan(f.get("mode"), f.get("model"))
                return h.send(200, {"seconds": usual_seconds(pid, s), "text": before(pid, s)})
            raise Plain("I don't know how to make that.")
        if act == "cancel":
            return h.send(*cancel(b.get("id")))
        if act == "again":
            j = JOBS.get(b.get("id"))
            if not j or j["state"] != "failed":
                raise Plain("That one isn't there any more.")
            j.update(tries=0, boots=0, after=0, asked=time.time())
            j.pop("error", None); j.pop("began", None); j.pop("_stop", None)
            _set(j, "queued", "Next in line")
            _wake.set()
            return h.send(200, {"job": _public(j)})
        if act == "dismiss":
            j = JOBS.get(b.get("id"))
            if j and j["state"] in ("failed", "cancelled", "done"):
                JOBS.pop(j["id"], None)
                _save()
            return h.send(200, {"ok": True})
        if act == "open":
            d = _dir_of(b.get("id"))
            if not d:
                raise Plain("That one isn't there any more.")
            if not b.get("dry"):
                subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(os.path.join(d, _item(d)["main"]))])
            return h.send(200, {"ok": True})
        if act == "delete":
            trash(b.get("id"))
            return h.send(200, {"ok": True})
        return h.send(404, {"error": "not found"})
    except Plain as e:
        return h.send(400, {"error": str(e)})


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        sys.exit(child(sys.argv[2]))
    if sys.argv[1:2] == ["--probe"]:
        print(json.dumps(probe(sys.argv[2])))
