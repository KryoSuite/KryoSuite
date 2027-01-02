# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# video_gateway.py - the video maker's door: http://127.0.0.1:<port>, this PC only. Same calls and answers as the first install's maker.
#   GET /health   GET /v1/models   GET /video/<day>/<name>
#   POST /api/studio/video {"prompt","seconds","shape": wide/tall/square,"image_path"?,"seed"?,"sound": false?}   POST /api/studio/tool {"tool": "smooth_video" | "upscale_video" | "quick_upscale", "video_path"}   {"tool": "sing" (its first seconds) | "sing_long" (all of it), "image_path", "audio_path", "prompt"?}
#   video_gateway.py --once <file.mp4> [words,picture,smooth,bigger,talk]  makes something tiny of each and ends (the first try after adding)
# Words go to the model unchanged and into no log. The engine (ComfyUI) runs only while something is made, then the card is free again.
import datetime, json, os, random, re, shutil, subprocess, sys, tempfile, threading, time, traceback, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import box, common, jobs  # noqa: E402
from pace import Pace  # noqa: E402
from common import log  # noqa: E402

LEAVE = 900                                # seconds without a job, then it ends by itself
ROOM = {"make": 11000, "smooth": 4000, "bigger": 9000, "quick": 3000, "talk": 10000}       # MB free on the card for the usual way; with less it still works, but slower
CFG = box.config("video")
ONCE = "--once" in sys.argv


def brought():
    """The settings files of everything added for videos. Several features can feed this one program: making videos, bigger and smoother ones, pictures that talk."""
    out = [os.environ["KRYO_MAKER"]] if os.environ.get("KRYO_MAKER") else []
    for f in ((common.places.get("features") or {}).values() if common.places and not ONCE else ()):
        p = os.path.join(str(f.get("work")), "maker.json") if isinstance(f, dict) and f.get("maker") == "video" and f.get("work") else None
        if p and os.path.isfile(p) and os.path.normcase(p) not in map(os.path.normcase, map(os.path.normpath, out)):
            out.append(p)
    return out


for _p in brought()[1:]:
    try:
        with open(_p, encoding="utf-8-sig") as _f:
            _d = json.load(_f)
        for _k, _dirs in (_d.get("models") or {}).items():
            _row = CFG["models"].setdefault(_k, [])
            _row.extend(x for x in map(os.path.normpath, _dirs) if x not in _row)
        CFG["files"] = {**(_d.get("files") or {}), **(CFG.get("files") or {})}
        CFG.setdefault("ffmpeg", _d.get("ffmpeg"))
    except (OSError, ValueError, TypeError, AttributeError):       # half written or damaged: the others still work
        pass
state = {"busy": False, "waiting": 0, "last": time.time(), "progress": None}
turn = common.Turn(state)
box.STILL = common.still
VIDEOS = os.environ.get("KRYO_OUT") or common.at("videos")
TOOLS = {"smooth_video": ("smooth", "film"), "upscale_video": ("bigger", "bigger"), "quick_upscale": ("quick", "quick")}
LONGEST = int(CFG.get("longest") or 20)      # seconds. Longer ones are made in the same way, but how well they hold together has to be seen on a card first
CARRY = int(CFG.get("carry") or 1)           # pictures a part takes over from the one before: 1, 5 or 9


class Say(ValueError):
    """Something the person can put right; the text is shown as it is."""


def name(what):
    """The file name of one of our models, or None when it isn't here."""
    f = (CFG.get("files") or {}).get(what)
    return f if f and box.model(CFG, f) else None


# ---------------- ffmpeg: only cuts, joins and adds sound; nothing gets worse by it
def ff(tool, args, timeout=3600):
    r = subprocess.run([os.path.join(os.path.normpath(CFG["ffmpeg"]), tool + ".exe"), "-v", "error"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=timeout, creationflags=common.NOWIN)
    if r.returncode:
        log("%s: code %d" % (tool, r.returncode))
        raise RuntimeError("This video could not be read." if tool == "ffprobe" else "The video could not be put together.")
    return r.stdout


def ratio(t):
    a, _, b = str(t or "0").partition("/")
    return float(a) / float(b or 1) if float(b or 1) else 0.0


def measure(path):
    """{"w","h","fps","frames","seconds","sound"} of a video."""
    d = json.loads(ff("ffprobe", ["-show_streams", "-show_format", "-of", "json", path]))
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")), None)
    if not v:
        raise Say("There are no moving pictures in this file.")
    fps = min(ratio(v.get("avg_frame_rate")) or ratio(v.get("r_frame_rate")) or 24.0, 120.0)
    secs = float(v.get("duration") or d.get("format", {}).get("duration") or 0)
    return {"w": int(v["width"]), "h": int(v["height"]), "fps": fps, "frames": max(1, int(v["nb_frames"]) if str(v.get("nb_frames", "")).isdigit() else round(secs * fps)), "seconds": secs,
            "sound": any(s.get("codec_type") == "audio" for s in d["streams"])}


def count(path, fps):
    """How many pictures really come out at this speed. What a file says about itself can be wrong: sound that goes on longer, slow motion."""
    n = re.findall(r"^frame=\s*(\d+)", ff("ffmpeg", ["-i", path, "-an", "-vf", "fps=%.6f" % fps, "-f", "null", "-progress", "pipe:1", "-"]), re.M)
    if not n or not int(n[-1]):
        raise Say("There are no moving pictures in this file.")
    return int(n[-1])


def together(files, out, sound=None, cut=False):
    """The parts one after the other, pictures untouched; sound = a file whose sound goes under it; cut = the sound ends with the pictures, silence fills what is missing. Only a finished video gets into the Gallery."""
    ready = os.path.join(os.path.dirname(files[0]), "ready.mp4")
    lst = os.path.join(os.path.dirname(files[0]), "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        f.writelines("file '%s'\n" % p.replace("\\", "/").replace("'", "'\\''") for p in files)
    args = ["-y", "-f", "concat", "-safe", "0", "-i", lst] + (["-i", sound, "-map", "0:v", "-map", "1:a:0", "-c:a", "aac", "-b:a", "256k"] if sound else ["-map", "0:v"]) + ["-c:v", "copy", "-movflags", "+faststart"]
    ff("ffmpeg", args + (["-af", "apad", "-shortest"] if sound and cut else []) + [ready])
    shutil.move(ready, out)


# ---------------- making
def pace(parts, bar, key, tool, seconds, tail=None):
    return Pace(parts, bar, os.path.join(box.work(CFG), "pace.json"), key, state, tool, seconds, tail=tail)


def with_cards(kind, work, p):
    """work(engine) on the best card. The chat model steps aside only when there is no room, and comes back with the next question."""
    first = box.pick(CFG, ROOM[kind])[0]
    if first:
        if first["free"] < ROOM[kind]:
            p.say("the chat model steps aside and comes back by itself")
        common.make_room(first, min(ROOM[kind], int(first["total"] * 0.88)), "video")
    p.say("getting the video maker ready")
    return box.on_cards(CFG, ROOM[kind], work, what="video maker")


def got(files, step, folder, k):
    data = (files.get(step) or [(None, None)])[0][1]
    if not data:
        raise RuntimeError("No video came back. Try again.")
    p = os.path.join(folder, "%s%03d.mp4" % (step, k))
    with open(p, "wb") as f:
        f.write(data)
    return p


def handed(files, folder, k):
    """The last pictures of a part, in order, for the next one."""
    out = []
    for i, (_, data) in enumerate(files.get("keep") or []):
        out.append(os.path.join(folder, "keep%03d-%d.png" % (k, i)))
        with open(out[-1], "wb") as f:
            f.write(data)
    if not out:
        raise RuntimeError("No video came back. Try again.")
    return out


def film(words, seconds, shape, seed, image, folder, tiny=None):
    """-> (files of the parts, what it was made with). tiny = (size, pictures, steps), only for the tests"""
    lengths, steps = [tiny[1]] if tiny else jobs.parts(seconds, CARRY), tiny[2] if tiny else 20
    p = pace(lengths, None, "", "make_video", seconds)

    def work(e):
        few = CFG.get("light") or not e.card or e.card["total"] < 12000          # the full size was measured with up to 12.0 GB in use
        for kind in ("small",) if few else ("full", "small"):
            size, out = tiny[0] if tiny else jobs.SIZES[kind][shape], []
            q = pace(lengths, r"\|[^|]*\| *(?=\d+/%d \[)" % steps, "make %dx%d %s %s" % (*size, "light" if few else "full", e.card["name"] if e.card else "cpu"), "make_video", seconds, 0.155)          # measured: 135 s for the finisher after 871 s of steps
            start = e.put(image) if image else None
            try:
                for k, length in enumerate(lengths):
                    q.part(k, e.log)
                    files = e.run(jobs.make(words, size, length, seed + k, name("model"), name("reader"), name("vae"), start, CARRY if k else 0, steps, few, CARRY), 600, q.look)
                    q.ended()
                    out.append(got(files, "out", folder, k))
                    if k + 1 < len(lengths):
                        start = [e.put(x) for x in handed(files, folder, k)]
                q.keep()
                return out, {"size": "%dx%d" % size, "light": bool(few)}
            except box.OutOfMemory:
                log("not enough memory for %dx%d" % size)
                if kind == "small":
                    raise
    return with_cards("make", work, p)[0]


def ending(cmd, env, timeout=1800):
    """The sound maker beside us: it ends with Stop, too, and its engine goes with it."""
    p, end = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=common.NOWIN), time.time() + timeout
    try:
        while p.poll() is None:
            common.still()
            if time.time() > end:
                raise subprocess.TimeoutExpired("sound", timeout)
            time.sleep(0.2)
        return p
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(20)


def sound(words, seconds, seed, folder):
    """Sound made from the same words, when the sound maker is on this PC, too. Without it, or when it fails: None, and the video stays silent."""
    try:
        rows = [f["maker"] for f in (common.places.get("features") or {}).values() if isinstance(f, dict) and f.get("make") == "sound" and f.get("maker") and os.path.isfile(f["maker"])] if common.places else []
        run = os.path.join(os.path.dirname(HERE), "sound", "run_moss.py")
        if not rows or not os.path.isfile(run):
            return None
        text, wav = os.path.join(folder, "words.txt"), os.path.join(folder, "sound.wav")
        with open(text, "wb") as f:
            f.write(words.encode("utf-8"))
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        r = ending([sys.executable, "-X", "utf8", "-X", "pycache_prefix=" + box.work(CFG, "pycache"), run, "--prompt-file", text, "--out", wav, "--seconds", str(max(1, min(30, seconds))), "--seed", str(seed % 2 ** 31)],
                           env=dict(env, KRYO_MAKER=rows[0]))
        if r.returncode == 0 and os.path.isfile(wav):
            return wav
        log("sound: code %s" % r.returncode)
    except (OSError, subprocess.SubprocessError, KeyError, TypeError) as e:
        log("sound: %s" % type(e).__name__)
    return None


def place(text, tag="", src=None):
    """A new name in today's folder; nothing is ever replaced."""
    was = common.filing.parts(src) if common.filing and src else None         # made from one of theirs: it stays with that thing
    mine = common.shelf("videos", "Videos", was["name"].replace("-", " ") if was else text, ".mp4")
    if mine:
        return mine
    day = os.path.join(VIDEOS, datetime.date.today().isoformat())
    os.makedirs(day, exist_ok=True)
    stem = "%s_%s%s" % (time.strftime("%H%M%S"), re.sub(r"[^\w-]", "", str(tag or "")), re.sub(r"[^a-zA-Z0-9]+", "-", text)[:50].strip("-").lower() or "video")
    k, p = 1, os.path.join(day, stem + ".mp4")
    while os.path.exists(p):
        k += 1
        p = os.path.join(day, "%s_%d.mp4" % (stem, k))
    return p


def card_beside(path, info):
    """A small file beside the video, for "Again" in the Gallery."""
    if common.filing and common.filing.inside(path):
        return common.filing.set_card(path, {k: v for k, v in info.items() if k != "path"})
    with open(os.path.splitext(path)[0] + ".prompt.json", "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in info.items() if k != "path"}, f, ensure_ascii=False, indent=1)


class Job:
    """One job at a time, with a folder of its own that is emptied afterwards."""
    def __enter__(self):
        turn.__enter__()
        try:
            self.t = time.time()
            self.d = tempfile.TemporaryDirectory(prefix="clip-", dir=box.work(CFG), ignore_cleanup_errors=True)
            return self
        except BaseException:
            turn.__exit__()
            raise

    def __exit__(self, *a):
        state["progress"] = None
        self.d.cleanup()
        turn.__exit__()

    def took(self):
        return round(time.time() - self.t, 1)


def shape_of(image):
    from PIL import Image
    try:
        with Image.open(image) as im:
            w, h = im.size
            if im.getexif().get(274, 1) >= 5:            # a photo that was taken with the phone upright
                w, h = h, w
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise Say("That picture could not be read. Use a PNG or JPG.")
    return "wide" if w > h * 1.2 else "tall" if h > w * 1.2 else "square"


def length(x):
    """Seconds, also from "7.5" or "5 s". 2 to the longest; 5 when there is no number in it."""
    n = re.search(r"\d+(?:\.\d+)?", str(x if x is not None else ""))
    return max(2, min(LONGEST, int(float(n[0])))) if n and float(n[0]) else 5


def video(b, path=None, tiny=None):
    words = b.get("prompt") or ""
    if not words.strip():
        raise Say("Say what should happen in the video first.")
    image = b.get("image_path") or None
    if image and not os.path.isfile(image):
        raise Say("Picture not found.")
    own = shape_of(image) if image else "wide"
    shape = b.get("shape") if b.get("shape") in jobs.SIZES["full"] else own
    seconds = length(b.get("seconds"))
    seed = int(b["seed"]) if re.fullmatch(r"[0-9]{1,19}", str(b.get("seed"))) else random.randint(1, 2 ** 48)
    with Job() as j:
        files, how = film(words, seconds, shape, seed, image, j.d.name, tiny)
        if state["progress"]:
            state["progress"] = dict(state["progress"], says="adding the sound and putting it together", left=None)
        wav = None if tiny or b.get("sound") is False else sound(words, seconds, seed, j.d.name)
        path = path or place(words, b.get("tag"))
        together(files, path, wav, True)
        info = {"kind": "video", "engine": "Wan 2.2", "video_model": "wan22", "template": "wan22_i2v" if image else "wan22_t2v", "reader": "stock", "helper": "off", "seconds": seconds, "longest": LONGEST, "seconds_taken": j.took(), "seed": seed, "shape": shape,
                "size": how["size"], "sound": bool(wav), "image_path": image, "prompt_sent": words, "original_text": b.get("original_text"), "path": path}
        if not ONCE:
            card_beside(path, info)
            if common.job_times:
                common.note("video", common.job_times.video(seconds, "wan22", bool(image)), info["seconds_taken"])
        log("video %.1f s, %d s long, %s, picture %s, sound %s" % (info["seconds_taken"], seconds, how["size"], bool(image), bool(wav)))
        return info


def pieces(kind, m, free=None):
    """[(first picture, how many)]: as much at once as this PC's free memory holds. Smoothing needs the last picture of a piece again in the next one."""
    if free is None:
        import psutil
        free = psutil.virtual_memory().available
    each = m["w"] * m["h"] * 12 * {"bigger": 16, "quick": 24}.get(kind, 6)           # a picture in memory, for "bigger" twice (for "quick" first four times) as wide and high, and the copies the steps make of it
    most = max(9, min(121, int(free * 0.6 / each) // 4 * 4 + 1))
    if kind != "smooth":
        return [(a, min(most, m["frames"] - a)) for a in range(0, m["frames"], most)]
    return [(a, min(most, m["frames"] - a)) for a in range(0, max(1, m["frames"] - 1), most - 1)]


def tool(b, path=None):
    which = b.get("tool")
    if which in ("sing", "sing_long"):
        return talk(b, path)
    if which not in TOOLS or not name(TOOLS[which][1]):
        raise Say("This isn't on this PC yet.")
    kind, src = TOOLS[which][0], b.get("video_path")
    if not (src and os.path.isfile(src)):
        raise Say("Pick a video first.")
    with Job() as j:
        m = measure(src)
        m["frames"] = count(src, m["fps"])
        if kind == "smooth" and m["frames"] < 2:
            raise Say("This video is too short.")
        rows = pieces(kind, m)

        def work(e):
            out, q = [], pace([many for _, many in rows], r"Frame interpolation:" if kind == "smooth" else None, "%s %dx%d %s" % (kind, m["w"], m["h"], e.card["name"] if e.card else "cpu"), which, round(m["seconds"], 1))
            for k, (a, many) in enumerate(rows):
                q.part(k, e.log)
                part = os.path.join(j.d.name, "in%03d.mkv" % k)              # exactly these pictures, without loss
                ff("ffmpeg", ["-y", "-i", src, "-an", "-vf", "fps=%.6f,trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (m["fps"], a, a + many), "-c:v", "ffv1", part])
                f = e.put(part)
                os.remove(part)
                wf = jobs.smooth(f, m["fps"], name("film"), many, k + 1 < len(rows)) if kind == "smooth" else jobs.quick(f, m["fps"], name("quick")) if kind == "quick" else jobs.bigger(f, m["fps"], name("bigger"), name("bigger_vae"), 7)
                out.append(got(e.run(wf, 600, q.look), "out", j.d.name, k))
                q.ended()
            q.keep()
            return out
        files = with_cards(kind, work, pace([1], None, "", which, round(m["seconds"], 1)))[0]
        path = path or place("%s %s" % (which.replace("_", " "), os.path.splitext(os.path.basename(src))[0]), b.get("tag"), src)
        together(files, path, src if m["sound"] else None)
        info = {"kind": "video", "tool": which, "source": src, "audio": None, "prompt_sent": "", "seconds_taken": j.took(), "lipsync_model": None, "path": path}
        if not ONCE:
            card_beside(path, info)
            if common.job_times:
                common.note("video", common.job_times.tool(which, src), info["seconds_taken"])
        log("%s %.1f s, %d pictures, %dx%d, %d pieces" % (which, info["seconds_taken"], m["frames"], m["w"], m["h"], len(rows)))
        return info


TALK = ("talk", "talk_model", "talk_quick", "talk_reader", "talk_vae", "talk_ear")


def talk(b, path=None, tiny=False):
    """A picture talks or sings to a sound: "sing" = the first seconds, "sing_long" = all of it, part after part."""
    names = {k: name(k) for k in TALK}
    if not all(names.values()):
        raise Say("This isn't on this PC yet. You can add it under \"Add features\".")
    image, heard = b.get("image_path"), b.get("audio_path")
    if not (image and os.path.isfile(image)):
        raise Say("Pick a picture first.")
    if not (heard and os.path.isfile(heard)):
        raise Say("Pick a song or a voice first.")
    shape_of(image)
    from PIL import Image, ImageOps
    words, which = (b.get("prompt") or "").strip() or "The person sings expressively to the camera, natural head movement.", b.get("tool") or "sing"
    with Job() as j:
        try:
            rows = json.loads(ff("ffprobe", ["-select_streams", "a", "-show_entries", "stream=index:format=duration", "-of", "json", heard]))
            long = float((rows.get("format") or {}).get("duration") or 0) if rows.get("streams") else 0
        except RuntimeError:
            long = 0
        if long < 0.2:
            raise Say("There is no sound in this file.")
        first = jobs.TALK_PART / jobs.TALK_FPS
        parts = [9] if tiny else jobs.talk_parts(long if which == "sing_long" else min(long, first))
        start = os.path.join(j.d.name, "picture.png")
        with Image.open(image) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            size = (256, 256) if tiny else jobs.talk_size(*im.size)
            im.save(start)
        seed = int(b["seed"]) if re.fullmatch(r"[0-9]{1,19}", str(b.get("seed"))) else random.randint(1, 2 ** 48)

        def work(e):
            out, before, at = [], [], 0
            q = pace(parts, r"\|[^|]*\| *(?=\d+/6 \[)", "talk %dx%d %s" % (*size, e.card["name"] if e.card else "cpu"), which, round(sum(parts) / jobs.TALK_FPS, 1), 0.2)
            pic = e.put(start)
            for k, new in enumerate(parts):
                q.part(k, e.log)
                wav = os.path.join(j.d.name, "sound%03d.wav" % k)              # the sound of this part, beginning with the pictures it goes on from; silence behind the end
                ff("ffmpeg", ["-y", "-ss", "%.3f" % (max(0, at - len(before)) / jobs.TALK_FPS), "-i", heard, "-vn", "-ac", "1", "-af", "apad", "-t", "%.3f" % (jobs.TALK_PART / jobs.TALK_FPS + 0.2), wav])
                files = e.run(jobs.talk(words, pic, e.put(wav), size, new, seed + k, names, before, k + 1 < len(parts)), 600, q.look)
                q.ended()
                out.append(got(files, "out", j.d.name, k))
                at += new
                if k + 1 < len(parts):
                    before = [e.put(x) for x in handed(files, j.d.name, k)]
            q.keep()
            return out
        files = with_cards("talk", work, pace([1], None, "", which, round(sum(parts) / jobs.TALK_FPS, 1)))[0]
        path = path or place("%s %s" % (which.replace("_", " "), os.path.splitext(os.path.basename(image))[0]), b.get("tag"), image)
        together(files, path, heard, True)
        info = {"kind": "video", "tool": which, "source": image, "audio": heard, "prompt_sent": b.get("prompt"), "seconds_taken": j.took(), "lipsync_model": "infinitetalk", "size": "%dx%d" % size, "path": path}
        if not ONCE:
            card_beside(path, info)
            if common.job_times:
                common.note("video", common.job_times.tool(which, None, heard, "infinitetalk"), info["seconds_taken"])
        log("%s %.1f s, %d pictures, %dx%d, %d parts" % (which, info["seconds_taken"], sum(parts), *size, len(parts)))
        return info


# ---------------- the door
class H(common.Door):
    def do_GET(self):
        p = urllib.parse.unquote(self.path.split("?")[0])
        if p == "/health":
            return self.send(200, {"ok": True, "maker": "video", "waiting": bool(state["waiting"]), "busy": state["busy"], "progress": state["progress"]})
        if p.rstrip("/") == "/v1/models":
            return self.send(200, {"object": "list", "data": [{"id": "wan2.2-ti2v-5b", "object": "model", "owned_by": "local"}]})
        if p.startswith("/video/"):
            f = common.linked(p[7:], VIDEOS)
            if f.lower().endswith(".mp4"):
                with open(f, "rb") as x:
                    return self.send(200, x.read(), "video/mp4")
        self.send(404, {"error": "not found"})

    def do_POST(self):
        try:
            try:
                b = self.body()
            except ValueError:
                b = None
            if not isinstance(b, dict):
                raise Say("This could not be read.")
            do = {"/api/studio/video": video, "/api/studio/tool": tool}.get(self.path)
            if not do:
                return self.send(404, {"error": "This isn't on this PC yet."})
            i = do(b)
            self.send(200, dict(i, url=common.link("/video/", i["path"], VIDEOS), folder=os.path.dirname(i["path"])))
        except common.Left:
            log("stopped: Stop was pressed")
        except box.OutOfMemory:
            self.send(500, {"error": "There wasn't enough memory for this video. Close other programs and try again."})
        except Say as e:
            self.send(400, {"error": str(e)})
        except Exception as e:
            log("ERROR %s at %s" % (type(e).__name__, traceback.extract_tb(e.__traceback__)[-1].name))
            self.send(500, {"error": str(e) if isinstance(e, RuntimeError) else "The video could not be made."})


def idle():
    when = lambda: [(f, os.path.getmtime(f) if os.path.isfile(f) else 0) for f in brought()]
    began = when()
    while True:                                 # also when it was added again in another way meanwhile: the next job starts it with the new settings
        time.sleep(5)
        if not state["busy"] and not state["waiting"] and (time.time() - state["last"] > LEAVE or when() != began):
            os._exit(0)


def once(out, what):
    """Tiny, but the whole way: read, make, put together."""
    with tempfile.TemporaryDirectory(dir=box.work(CFG)) as d:
        if what in ("words", "picture"):
            b = {"prompt": "a red ball rolls over green grass", "seed": 7}
            if what == "picture":
                from PIL import Image
                b["image_path"] = os.path.join(d, "start.png")
                Image.linear_gradient("L").convert("RGB").save(b["image_path"])
            return video(b, out, ((256, 256), 9, 2))
        if what == "talk":
            from PIL import Image
            pic, wav = os.path.join(d, "start.png"), os.path.join(d, "sound.wav")
            Image.linear_gradient("L").convert("RGB").save(pic)
            ff("ffmpeg", ["-y", "-f", "lavfi", "-i", "sine=440:d=0.5", wav])
            return talk({"image_path": pic, "audio_path": wav, "seed": 7}, out, True)
        src = os.path.join(d, "clip.mkv")
        ff("ffmpeg", ["-y", "-f", "lavfi", "-i", "testsrc=s=192x128:r=12:d=0.75", "-f", "lavfi", "-i", "sine=440:d=0.75", "-c:v", "ffv1", "-c:a", "pcm_s16le", src])
        return tool({"tool": {"smooth": "smooth_video", "bigger": "upscale_video", "quick": "quick_upscale"}[what], "video_path": src}, out)


if __name__ == "__main__":
    if ONCE:
        i = sys.argv.index("--once")
        out, last = sys.argv[i + 1], None
        for what in (sys.argv + ["words"])[i + 2].split(","):
            last = "%s-%s.mp4" % (os.path.splitext(out)[0], what)
            print(json.dumps({"tried": what, **{k: v for k, v in once(last, what).items() if k in ("seconds_taken", "size")}}), flush=True)
        shutil.move(last, out)
        sys.exit(0)
    port = int(os.environ.get("KRYO_PORT") or common.places.port("video"))
    try:
        srv = common.Server(("127.0.0.1", port), H)
    except OSError:
        sys.exit(0)          # already running
    common.remember("video")
    threading.Thread(target=idle, daemon=True).start()
    srv.serve_forever()
