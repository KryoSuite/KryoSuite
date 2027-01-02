# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# music.py - KryoSuite Music tab: Song planner (Suno-ready text) + Music library.
# Everything here is local. Nothing is sent to Suno: the page copies the text and opens suno.com when they press the button.
import json, os, re, shutil, time
import nogo
import places
import safe_json

MUSIC = places.at("music")
PLANS = os.path.join(MUSIC, "plans")
STATE = os.path.join(MUSIC, "state.json")
AUDIO = (".mp3", ".wav", ".m4a", ".flac", ".ogg")
OTHER = (".mid", ".midi", ".zip")
SUNO_URL = "https://suno.com/create"
REFS = os.path.join(MUSIC, "References")  # songs they own, for reading only ("not safe to ship")
READER = [places.at("tools", "reflab", "Scripts", "python.exe"), "-I", places.at("tools", "reflab", "read_song.py")]


def _lab(own, what):
    """The program that measures songs or mixes them. Asked each time: it may have been added a moment ago."""
    p = os.path.join(places.tool("songreader") or "", "lab.py")
    if places.mine or not os.path.isfile(p):
        return own
    import create_api
    return [create_api._python(), "-X", "utf8", p, what]


_reading, _unread = set(), {}      # being measured now; could not be read: {song: its date}

SYSTEM = """You are a song arranger writing a plan for the Suno music app. Output JSON only, no prose.
Keep the user's own words: if they give lyrics, copy them EXACTLY into the sections (do not rewrite, soften or censor anything).
If they give no lyrics, write original lyrics that match their description; if they ask for instrumental, use no lyrics.
Never name a real artist or song and never copy existing lyrics or melodies; describe sounds instead (e.g. "sidechained saw-wave chords", "four-on-the-floor kick").
Honour every musical detail they give: tempo (BPM), key, mode (major, minor, dorian, phrygian, lydian, mixolydian, etc.), time signature, key or meter changes, section lengths in bars, instruments, vocal type, mood, production.
Schema:
{"title": str, "bpm": int, "key": str, "mode": str, "meter": str, "genre": str,
 "style": str  (comma-separated Suno style tags, max 900 characters, most important first: genre, mood, tempo, key/mode, meter, lead instruments, vocal type, production),
 "exclude": str (comma-separated things to avoid, may be empty),
 "sections": [{"name": "Intro|Verse 1|Pre-Chorus|Chorus|Drop|Bridge|Breakdown|Build|Outro|...", "bars": int, "key": str, "mode": str, "meter": str, "bpm": int,
               "instruments": str, "vocal": str, "notes": str, "lyrics": str}]}"""


def _load(p, d):
    got = safe_json.read(p, None)
    return d if got is None else got


def _save(p, o):
    safe_json.sure(p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(o, open(p + ".tmp", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def _json_of(txt):
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0))


def suno_text(plan):
    """Turn a plan into the two boxes Suno has: Lyrics (with [section] tags) and Styles."""
    out, prev = [], {}
    for s in plan.get("sections", []):
        bits = []
        changed = {k: s.get(k) for k in ("key", "mode", "meter", "bpm") if s.get(k) and str(s.get(k)) != str(prev.get(k) or plan.get(k))}
        if "key" in changed or "mode" in changed:
            bits.append(("key change to " if prev else "") + " ".join(str(x) for x in (s.get("key") or plan.get("key"), s.get("mode") or plan.get("mode")) if x))
        if "meter" in changed:
            bits.append("%s time" % changed["meter"])
        if "bpm" in changed:
            bits.append("%s BPM" % changed["bpm"])
        if s.get("bars"):
            bits.append("%s bars" % s["bars"])
        for k in ("instruments", "vocal", "notes"):
            if s.get(k):
                bits.append(str(s[k]))
        head = "[%s%s]" % (s.get("name", "Section"), (": " + ", ".join(bits)) if bits else "")
        lyr = (s.get("lyrics") or "").strip()
        out.append(head + ("\n" + lyr if lyr else "\n[Instrumental]" if s.get("name", "").lower() not in ("intro", "outro") else ""))
        prev = {k: s.get(k) or prev.get(k) for k in ("key", "mode", "meter", "bpm")}
    style = plan.get("style", "")
    must = ["%s BPM" % plan["bpm"] if plan.get("bpm") else "", " ".join(x for x in (plan.get("key"), plan.get("mode")) if x), plan.get("meter") or ""]
    for m in must:
        if m and m.lower() not in style.lower():
            style = (style + ", " + m).strip(", ")
    return {"lyrics": "\n\n".join(out).strip(), "style": style[:1000], "exclude": plan.get("exclude", ""), "title": plan.get("title", "")}


def plan(quick, model, body):
    """body: {describe, lyrics?, bpm?, key?, mode?, meter?, instrumental?}. quick(model, prompt, max_tokens, system) -> text."""
    ask = ["What I want: " + (body.get("describe") or "").strip()]
    for k, lab in (("bpm", "Tempo (BPM)"), ("key", "Key"), ("mode", "Mode"), ("meter", "Time signature")):
        if body.get(k):
            ask.append("%s: %s" % (lab, body[k]))
    if body.get("instrumental"):
        ask.append("Instrumental: no vocals, no lyrics.")
    if (body.get("lyrics") or "").strip():
        ask.append("My lyrics (use EXACTLY, split into sections where they fit):\n" + body["lyrics"].strip())
    if body.get("reference"):
        ask.append("Measured from a reference song I like (use these numbers as the baseline, do not copy its melody or lyrics): " + json.dumps(body["reference"]))
    txt = quick(model, "\n".join(ask), max_tokens=3000, system=SYSTEM)
    p = _json_of(txt)
    for k in ("bpm", "key", "mode", "meter"):  # their explicit numbers always win
        if body.get(k):
            p[k] = int(body[k]) if k == "bpm" and str(body[k]).isdigit() else body[k]
    if (body.get("lyrics") or "").strip():
        got = " ".join((s.get("lyrics") or "") for s in p.get("sections", []))
        if re.sub(r"\W+", "", got.lower()) != re.sub(r"\W+", "", body["lyrics"].lower()):  # model changed their words: put theirs back in one block
            secs = p.get("sections") or [{"name": "Verse 1"}]
            for s in secs:
                s["lyrics"] = ""
            first = next((s for s in secs if s.get("name", "").lower() not in ("intro",)), secs[0])
            first["lyrics"] = body["lyrics"].strip()
            p["note"] = "Your lyrics were kept exactly as written in one block; split them into sections yourself if you like."
    p["suno"] = suno_text(p)
    p["made"] = time.strftime("%Y-%m-%d %H:%M")
    p["ask"] = {k: body.get(k) for k in ("describe", "bpm", "key", "mode", "meter", "instrumental")}
    name = time.strftime("%Y%m%d-%H%M%S") + "_" + (re.sub(r"[^a-z0-9]+", "-", (p.get("title") or "song").lower()).strip("-")[:40] or "song") + ".json"
    _save(os.path.join(PLANS, name), p)
    p["file"] = os.path.join(PLANS, name)
    return p


def plans():
    os.makedirs(PLANS, exist_ok=True)
    out = []
    for f in sorted(os.listdir(PLANS), reverse=True)[:100]:
        if f.endswith(".json"):
            p = _load(os.path.join(PLANS, f), {})
            out.append({"file": os.path.join(PLANS, f), "title": p.get("title", f), "made": p.get("made", ""), "bpm": p.get("bpm"), "key": p.get("key"),
                        "mode": p.get("mode"), "meter": p.get("meter"), "suno": p.get("suno") or suno_text(p), "sections": p.get("sections", [])})
    return out


def opened_suno():
    st = _load(STATE, {})
    st["opened"] = time.time()
    _save(STATE, st)


def collect():
    """Move songs/stems/MIDI that arrived in Downloads since they opened Suno from KryoSuite into music\\suno."""
    st = _load(STATE, {})
    since = st.get("opened", 0) - 60 if places.tool("music") else 0
    dl = os.path.join(os.path.expanduser("~"), "Downloads")
    dest = os.path.join(MUSIC, "suno", time.strftime("%Y-%m-%d"))
    moved = []
    if since > 0 and os.path.isdir(dl):
        for f in os.listdir(dl):
            p = os.path.join(dl, f)
            if f.lower().endswith(AUDIO + OTHER) and os.path.isfile(p) and os.path.getmtime(p) >= since and not f.endswith((".part", ".crdownload")):
                os.makedirs(dest, exist_ok=True)
                t = os.path.join(dest, f)
                if os.path.exists(t):
                    t = os.path.join(dest, "%s_%d%s" % (os.path.splitext(f)[0], int(time.time()), os.path.splitext(f)[1]))
                shutil.move(p, t)
                moved.append(t)
    return moved


def add_reference(name, data_url):
    """Save a song they own into music\\reference (tagged 'not safe to ship': for reading only)."""
    import base64
    name = re.sub(r'[\\/:*?"<>|]+', "_", os.path.basename(name or "reference.mp3"))
    if not name.lower().endswith(AUDIO):
        raise ValueError("Pick an audio file (mp3, wav, m4a, flac, ogg).")
    d = REFS
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    with open(p, "wb") as f:
        f.write(base64.b64decode(data_url.split(",", 1)[-1]))
    return p


def library():
    out = []
    for root, _, files in os.walk(MUSIC):
        if os.path.abspath(root).startswith(os.path.abspath(PLANS)) or os.sep + WORK in root[len(MUSIC):]:
            continue
        for f in files:
            if f.lower().endswith(AUDIO + OTHER):
                p = os.path.join(root, f)
                out.append({"path": p, "name": f, "time": os.path.getmtime(p), "kind": "audio" if f.lower().endswith(AUDIO) else "file",
                            "mine": p in _mine(), "tag": "your own mashup" if p in _mine() else "not safe to ship" if is_ref(p) else ("personal use only" if os.sep + "mashups" + os.sep in p.lower() else ""), "read": _load(p + ".read.json", None) and {k: _load(p + ".read.json", {}).get(k) for k in ("bpm", "key_top3", "bars", "duration_s")}})
    measure_refs()
    return sorted(out, key=lambda x: -x["time"])[:300]


MINE = os.path.join(MUSIC, "library_tags.json")


def _mine():
    return set(_load(MINE, {}).get("mine", []))


def set_mine(path, on=True):
    """'This is my mashup': marks their own work so it is used as a template/guide, never as 'someone else's song'."""
    m = _mine()
    (m.add if on else m.discard)(path)
    _save(MINE, {"mine": sorted(m)})
    return sorted(m)


def is_ref(p):
    return os.path.abspath(p).lower().startswith(os.path.abspath(REFS).lower() + os.sep) or (os.sep + "reference" + os.sep) in p.lower()


def measure_refs():
    """Measure every reference song that has no .read.json yet (background, one at a time, CPU only)."""
    import threading
    todo = []
    for root, _, files in os.walk(REFS):
        for f in files:
            p = os.path.join(root, f)
            if f.lower().endswith(AUDIO) and not os.path.exists(p + ".read.json") and _unread.get(p) != os.path.getmtime(p):
                todo.append(p)
    if not todo or _reading or not os.path.exists(_lab(READER, "read")[0]):
        return
    _reading.update(todo)
    def run():
        halt = False
        for p in todo:
            try:
                if not halt:
                    _program("read", _lab(READER, "read") + [p, p + ".read.json"], 900)
            except Stopped:
                halt = True              # the others wait for the next start too
            except Exception:
                pass
            finally:
                _reading.discard(p)
                if os.path.exists(p) and not os.path.exists(p + ".read.json"):
                    _unread[p] = os.path.getmtime(p)
    threading.Thread(target=run, daemon=True).start()


def watch():
    """Called every minute by the server: import new Suno downloads and measure new reference songs."""
    try:
        collect()
        measure_refs()
    except Exception:
        pass

MASHUPS = os.path.join(MUSIC, "mashups")
MASH = [places.at("tools", "reflab", "Scripts", "python.exe"), "-I", places.at("tools", "reflab", "mashup.py")]
_mash = {"running": None, "last": None, "error": None, "stopped": False}
_now, _now_mx = {}, __import__("threading").Lock()      # what this app has started: {"mix" or "read": {"tree", "stop"}}. The tree holds the program itself and all it started, never a name or a number


class Stopped(Exception):
    pass


def _program(kind, cmd, seconds):
    """Runs a maker program until it ends. -> (code, output, errors). Everything it started ends with it, with stop_making() and with KryoSuite."""
    import subprocess
    import create_api
    me = {"tree": create_api.Tree(), "stop": False}
    with _now_mx:
        _now[kind] = me
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                             creationflags=0x08000000, env=dict(os.environ, PATH=places.at("tools", "ffmpeg", "bin") + ";" + os.environ.get("PATH", "")))
        try:
            me["tree"].add(p)
        except OSError:
            if p.poll() is None:         # not over already: then it couldn't be stopped later
                p.kill()
                raise
        if me["stop"]:
            me["tree"].kill()
        try:
            out, err = p.communicate(timeout=seconds)
        except subprocess.TimeoutExpired:
            me["tree"].kill()
            p.communicate()
            raise RuntimeError("It took too long.")
        if me["stop"] and p.returncode:
            raise Stopped()
        return p.returncode, out, err
    finally:
        with _now_mx:
            if _now.get(kind) is me:
                del _now[kind]
            me["tree"].close()


def stop_making(kinds=("mix", "read"), seconds=15):
    """Ends what this app is mixing or measuring right now, and comes back when it is gone. -> the kinds that were running"""
    end = time.time() + 3
    while "mix" in kinds and _mash["running"] and "mix" not in _now and time.time() < end:      # it is just starting, or just putting things away
        time.sleep(0.05)
    with _now_mx:
        had = {k: _now[k] for k in kinds if k in _now}
        for me in had.values():
            me["stop"] = True
            me["tree"].kill()
    end = time.time() + seconds
    while time.time() < end and (any(_now.get(k) is me for k, me in had.items()) or "mix" in had and _mash["running"]):
        time.sleep(0.05)
    return list(had)


WORK = ".making-"          # each mix works in a folder of its own with this beginning; only what is finished goes from there into the songs' folder


def _whole(folder):
    """The finished mixes in a folder: the page of details is written last of all."""
    try:
        names = set(os.listdir(folder))
    except OSError:
        return []
    return sorted(n[:-4] for n in names if n.endswith(".wav") and n[:-4] + ".json" in names)


def _half(folder):
    """Songs that are out already while their split songs or page of details couldn't follow: the page is still here, the song isn't."""
    try:
        names = set(os.listdir(folder))
    except OSError:
        return []
    return sorted(n[:-5] for n in names if n.startswith("mashup_") and n.endswith(".json") and n[:-5] + ".wav" not in names)


def _follow(work, n, file, tries=10):
    """The split songs and then the page of details go where their song is. The page goes last: as long as it is here, _clear leaves the folder alone and the next mix tries again."""
    for a, b in ((n + "_stems", file[:-4] + "_stems"), (n + ".json", file[:-4] + ".json")):
        a = os.path.join(work, a)
        for k in range(tries):
            if not os.path.exists(a):
                break
            try:
                os.rename(a, b)          # never over something that is there
            except OSError:              # somebody is listening to one of them
                if k == tries - 1:
                    return
                time.sleep(0.1)


def _bring(work, out, names):
    """Finished mixes go into the songs' folder under a free name; nothing there is written over. -> the last one's file"""
    file = None
    for n in names:
        os.makedirs(out, exist_ok=True)
        to, k = n, 1
        while any(os.path.exists(os.path.join(out, to + x)) for x in (".wav", ".json", "_stems")):
            k += 1
            to = "%s %d" % (n, k)
        file, p = os.path.join(out, to + ".wav"), os.path.join(work, n + ".json")
        try:
            with open(p, encoding="utf-8") as f:
                info = json.dumps(dict(json.load(f), file=file), indent=1, ensure_ascii=False)
            with open(p, "w", encoding="utf-8") as f:
                f.write(info)
        except (OSError, ValueError, TypeError):
            pass                         # the song is there, that is what counts
        os.rename(os.path.join(work, n + ".wav"), file)          # the song itself first
        _follow(work, n, file)
    return file


def _clear(work, done=(), tries=20):
    """What this mix has written in its own folder goes, then the folder when it is empty. A finished song that couldn't be moved out stays, and so does anything somebody else put there."""
    import shutil
    for _ in range(tries):
        if _whole(work) or _half(work) or any(os.path.exists(os.path.join(work, n + ".wav")) for n in done):
            return
        for f in os.listdir(work) if os.path.isdir(work) else ():
            p = os.path.join(work, f)
            if f.startswith(("mashup_", "stems_")) and os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            elif f.startswith("mashup_") or f == "songs.txt":
                try:
                    os.remove(p)
                except OSError:
                    pass
        try:
            os.rmdir(work)
        except OSError:
            pass
        if not os.path.exists(work):
            return
        time.sleep(0.1)                  # the ended program lets go of its files a moment later


def _rescue(work, out):
    try:
        return _bring(work, out, _whole(work))
    except OSError:
        return None                      # it stays where it is


def _leftovers():
    """After KryoSuite was ended the hard way: a mix that had finished comes out, the half ones go."""
    for d in os.listdir(MASHUPS) if os.path.isdir(MASHUPS) else ():
        w = os.path.join(MASHUPS, d)
        if d.startswith(WORK) and os.path.isfile(os.path.join(w, "songs.txt")):      # our own note is in it
            try:
                with open(os.path.join(w, "songs.txt"), encoding="utf-8") as f:
                    out = os.path.join(MASHUPS, os.path.basename(f.read().strip()) or "mashup")
                _bring(w, out, _whole(w))
                for n in _half(w):
                    with open(os.path.join(w, n + ".json"), encoding="utf-8") as f:
                        file = os.path.abspath(json.load(f)["file"])
                    if file.endswith(".wav") and os.path.isfile(file) and os.path.dirname(os.path.dirname(file)) == os.path.abspath(MASHUPS) and os.path.dirname(file) != os.path.abspath(w):
                        _follow(w, n, file, 1)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue
            _clear(w, tries=1)


def references():
    out = []
    for root, _, files in os.walk(REFS):
        for f in files:
            p = os.path.join(root, f)
            if f.lower().endswith(AUDIO):
                r = _load(p + ".read.json", {})
                k = (r.get("key_top3") or [{}])[0]
                out.append({"path": p, "name": os.path.splitext(f)[0], "bpm": r.get("bpm"), "key": ("%s %s" % (k.get("key", ""), k.get("mode", ""))).strip(), "tempo_says": r.get("tempo_says", ""), "key_says": r.get("key_says", "")})
    return sorted(out, key=lambda x: x["name"].lower())


def mashup(a, b, vocals="auto", shift=0):
    """Start a mashup in the background (stems on the helper card). Returns at once; poll mashup_status()."""
    import threading
    if _mash["running"]:
        raise RuntimeError("A mashup is already being made.")
    for p in (a, b):
        if nogo.far(p, [REFS]) or not (is_ref(p) and os.path.isfile(p)):
            raise ValueError("Pick two songs from %s." % REFS)
    name = "%s_x_%s" % (os.path.splitext(os.path.basename(a))[0][:20], os.path.splitext(os.path.basename(b))[0][:20])
    out = os.path.join(MASHUPS, re.sub(r"[^A-Za-z0-9_ -]+", "", name).strip())
    _mash.update(running=name, error=None, stopped=False)
    def run():
        work, done = None, []
        try:
            if places.mine:              # its own program keeps split songs in the songs' folder and uses them again: nothing is moved or removed there
                code, said, wrong = _program("mix", _lab(MASH, "mix") + [a, b, out, "--vocals", vocals, "--shift", str(int(shift))], 43200)
                if code:
                    _mash["error"] = (wrong or said)[-600:]
                else:
                    _mash["last"] = json.loads(said.strip().splitlines()[-1])
                return
            import tempfile
            _leftovers()
            os.makedirs(MASHUPS, exist_ok=True)
            work = tempfile.mkdtemp(prefix=WORK, dir=MASHUPS)
            with open(os.path.join(work, "songs.txt"), "w", encoding="utf-8") as f:
                f.write(os.path.basename(out))
            code, said, wrong = _program("mix", _lab(MASH, "mix") + [a, b, work, "--vocals", vocals, "--shift", str(int(shift))], 43200)      # without a card two songs can take hours
            done = _whole(work) or ([f[:-4] for f in sorted(os.listdir(work)) if f.endswith(".wav")] if not code else [])
            file = _bring(work, out, done)          # a finished song stays, whatever else goes wrong from here on
            if not file:
                _mash["error"] = (wrong or said)[-600:] or "The mix didn't arrive. Try again."
                return
            info = {}
            try:
                info = json.loads(said.strip().splitlines()[-1])
            except (ValueError, IndexError):
                pass
            _mash["last"] = {"stretch_pct": "?", "pitch_shift": "?", "keys_camelot": [], **(info if isinstance(info, dict) else {}), "file": file}
        except Stopped:
            _mash["stopped"] = True
            if work:
                _rescue(work, out)
        except Exception as e:
            _mash["error"] = str(e)
            if work:
                _rescue(work, out)
        finally:
            if work:
                _clear(work, done)
            _mash["running"] = None
    threading.Thread(target=run, daemon=True).start()
    return {"started": name}


def mashup_status():
    return dict(_mash)