# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# kryo_tools.py - the tool collection for chats, for every PC: web search, looking at pictures, pictures, video, voices, cutting videos.
# Speaks MCP over stdio (one JSON per line), runs with KryoSuite's own Python. A tool is offered only when what it needs is on this PC.
# Everything talks to 127.0.0.1 only; for a web search only the search words leave the PC. How makers plug in: "maker", "start", "can" in
# kryosuite.json under features (written by "Add features").
import base64, io, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filing, nogo, places

NOWIN = 0x08000000
PATIENCE = 180        # seconds a maker may take to answer
PROBE = {"pictures": "/v1/models", "video": "/v1/models", "voice": "/api/info"}
OUT = {"pictures": "images", "video": "videos", "voice": "voices"}


# ---------------- what this PC has ----------------
def maker(kind):
    """The switched-on feature that makes this kind of thing, or None."""
    for f in (places.get("features") or {}).values():
        if isinstance(f, dict) and f.get("maker") == kind and f.get("start") and places.tool(kind):
            return f
    return None


def can(kind, what):
    if not maker(kind):
        return False
    return any(isinstance(f, dict) and f.get("maker") == kind and what in re.split(r"[\s,]+", str(f.get("can") or "make")) for f in (places.get("features") or {}).values())      # several features can feed one maker


def ffmpeg(name="ffmpeg"):
    p = places.tool("ffmpeg")
    p = os.path.join(os.path.dirname(p), name + ".exe") if p else shutil.which(name)
    return p if p and os.path.exists(p) else None


def have():
    """Short words for what is switched on; the app starts this program again when they change."""
    out = ["%s-%s" % (k, w) for k, ws in (("pictures", ("make", "edit", "bigger", "cutout")), ("video", ("make",)), ("voice", ("speak", "design", "clone"))) for w in ws if can(k, w)]
    return out + [n for n, ok in (("search", places.tool("search")), ("ffmpeg", ffmpeg())) if ok]


# ---------------- talking to the makers ----------------
def base(kind):
    return places.url(kind)


def http(method, url, body=None, timeout=60):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), method=method, headers={"Content-Type": "application/json", "X-Kryo-End": "1"})       # this program ends at Stop, and the maker then ends this job
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as r:
            return r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        try:
            m = json.loads(e.read()).get("error")
            m = m.get("message") if isinstance(m, dict) else m
        except Exception:
            m = None
        raise RuntimeError(m or "The maker answered with an error (%s)." % e.code)


def slot(kind):
    return "video" if kind == "video" and "video" in places.PORTS else "pictures" if kind == "video" else kind


def ours(kind):
    """Is it KryoSuite's own maker that listens there? True, False = somebody else's program, None = nobody. A maker notes its own number when it starts (places.record)."""
    who = places.listeners(places.port(slot(kind)))
    return any(places.recorded(slot(kind), p) for p in who) if who else None


def free_port(kind):
    """The usual port, or another one, written down, when somebody else's program has it."""
    k = slot(kind)
    old = n = places.port(k)
    taken = {int(x) for x in {**places.PORTS, **(places._cfg().get("ports") or {})}.values()}
    while ours(kind) is False or places._blocked(n):
        n = next((x for x in range(n + 1, min(old + 500, 65000)) if x not in taken and places._free(x)), None)
        if not n:
            raise RuntimeError("Another program is in the way of this maker. Restart the PC and try again.")
        places.save({"ports": {k: n}})
    fresh()


def fresh():
    """Programs already running remember where the makers were: they are told the place of today."""
    for m, a, k in (("create_api", "GATEWAY", "pictures"), ("create_api", "VIDEO_GATEWAY", "video"), ("create_api", "VOICE", "voice"), ("engines", "VOICE", "voice"), ("small_api", "VOICE_GW", "voice")):
        if m in sys.modules and hasattr(sys.modules[m], a):
            setattr(sys.modules[m], a, places.url(k))


def there(kind):
    if not ours(kind):
        return False
    try:
        http("GET", base(kind) + PROBE[kind], timeout=3)
        return True
    except RuntimeError:
        return True       # it answered, if only with an error
    except OSError:
        return False


def ready(kind):
    f = maker(kind)
    if not f:
        raise RuntimeError(places.WORDS.get(kind, "This is not on this PC."))
    ended = lambda n=places._c.get("ended " + slot(kind)): places._c.get("ended " + slot(kind)) != n
    if there(kind):
        return fresh()
    for _ in range(4):       # a stranger? A maker that has only just begun may still be noting its number
        if ours(kind) is not False:
            break
        time.sleep(0.5)
    if ours(kind):           # it is starting already
        for _ in range(240):
            time.sleep(0.5)
            if there(kind):
                return fresh()
            if not ours(kind):
                break
    free_port(kind)
    if ended():       # "Kill everything" or Cancel came meanwhile: not up again right away
        raise RuntimeError("Stopped.")
    env = dict(os.environ, KRYO_PORT=str(places.port(kind)), KRYO_OUT=places.at(OUT[kind]),
               KRYO_WORK=os.path.join(places.get("data"), "makers", kind), KRYOSUITE_CONFIG=places.FILE or "", KRYO_APP=places.app_mark())
    os.makedirs(env["KRYO_OUT"], exist_ok=True)
    os.makedirs(env["KRYO_WORK"], exist_ok=True)
    for last in (False, True):       # what didn't come up is started once more by itself; only then the person hears of it, with the reason
        try:
            up = _once(kind, f, env, ended)
            if up:
                return fresh()
            if up is None:
                raise RuntimeError("The %s maker started but never answered. Restart the PC and try again. If that doesn't help: %s" % ({"pictures": "picture"}.get(kind, kind), AGAIN[0].lower() + AGAIN[1:]))
        except OSError:
            break                     # its program isn't there, or Windows doesn't start it: asking again changes nothing
        if not last:
            time.sleep(2)
            free_port(kind)
            env["KRYO_PORT"] = str(places.port(kind))
    raise RuntimeError("The %s maker did not start, also not at a second try. %s" % ({"pictures": "picture"}.get(kind, kind), _why(f, env)))


AGAIN = "Under Add features, remove it and add it again. What you made stays."
WHY = ((r"out of memory|OutOfMemory", "The memory of the graphics card is full. Close games and big programs, then try again."),
       (r"No space left|WinError 112|Errno 28", "The drive is full. Make some room, then try again."),
       (r"CUDA (driver|is not available)|no CUDA|Torch not compiled with CUDA|nvidia driver", "It can't use the graphics card. Update the card's driver, then try again."),
       (r"ModuleNotFoundError|ImportError|FileNotFoundError|No such file|DLL load failed|SyntaxError|BadZipFile|Error while deserializing", "Some of its files are missing or damaged. " + AGAIN))


def _why(f, env):
    """Starts it a last time for a few seconds only to read why it ends. Nothing of what it says is kept."""
    try:
        p = subprocess.Popen([str(x) for x in f["start"]], cwd=f.get("cwd") or None, env=env, creationflags=NOWIN, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError:
        return "Its program is missing, or Windows doesn't start it. " + AGAIN
    try:
        said = p.communicate(timeout=20)[0]
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=NOWIN)
        return "It doesn't answer. Restart the PC and try again. If that doesn't help: " + AGAIN[0].lower() + AGAIN[1:]
    said = said.decode("utf-8", "replace")[-4000:]
    return next((w for r, w in WHY if re.search(r, said, re.I)), "Restart the PC and try again. If that doesn't help: " + AGAIN[0].lower() + AGAIN[1:])


def _once(kind, f, env, ended):
    """One start. True = it answers, False = it ended, None = no answer for three minutes (a slow disk needs its time)."""
    p = subprocess.Popen([str(x) for x in f["start"]], cwd=f.get("cwd") or None, env=env, creationflags=NOWIN, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        import psutil
        places.record(slot(kind), psutil.Process(p.pid))
    except Exception:
        pass
    if ended():       # the same, in the moment of the start
        p.kill()
        raise RuntimeError("Stopped.")
    for _ in range(PATIENCE * 2):
        time.sleep(0.5)
        if there(kind):
            return True
        if p.poll() is not None:
            return False
        if ended():
            p.kill()
            raise RuntimeError("Stopped.")
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=NOWIN)       # it hangs: not two of them
    return None


def ask(kind, path, body, timeout=3600):
    ready(kind)
    return json.loads(http("POST", base(kind) + path, body, timeout)[0])


# ---------------- small helpers ----------------
def text(s):
    return {"type": "text", "text": s if isinstance(s, str) else json.dumps(s, indent=1, ensure_ascii=False)}


def preview(path, size=768):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((size, size))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return {"type": "image", "data": base64.b64encode(b.getvalue()).decode(), "mimeType": "image/jpeg"}


def blocked():
    """The folders blocked in Settings. A settings file that can't be read right now stops the tool: better no picture than a private one."""
    if nogo.opened():
        return []
    f = places.at("KryoSuite", "config", "settings.json")
    try:
        with open(f, encoding="utf-8-sig") as x:
            own = json.load(x).get("blocked_paths")
    except FileNotFoundError:
        own = None
    return own if own is not None else places.get("private") or []


def need(p, what="File"):
    if nogo.far(p or "") and not nogo.said():
        raise ValueError(nogo.NOT_YET)
    p = nogo.keep(filing.now(os.path.abspath(os.path.expandvars(os.path.expanduser(p or "")))), blocked())
    if not os.path.isfile(p):
        raise ValueError("%s not found: %s" % (what, p))
    return p


def new_file(folder, name):
    """A name that isn't taken: two results in the same second must not replace each other."""
    os.makedirs(folder, exist_ok=True)
    stem, ext = os.path.splitext(name)
    for n in range(1, 1000):
        p = os.path.join(folder, "%s_%s%s%s" % (time.strftime("%Y%m%d-%H%M%S"), stem, "" if n == 1 else "-%d" % n, ext))
        if not os.path.exists(p):
            return p


# ---------------- pictures and video ----------------
def measured(path, made=True):
    """the real size of a picture, so that nobody has to guess it. Which name it reaches (Full HD, 4K, 8K) is counted, too."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
    except Exception:
        return ""
    names = [n for n, a, b in (("Full HD", 1920, 1080), ("4K", 3840, 2160), ("8K", 7680, 4320)) if max(w, h) >= a and min(w, h) >= b]
    return ("\nMeasured: %d x %d pixels, %.1f megapixels, %s. (Full HD is 1920 x 1080, 4K 3840 x 2160, 8K 7680 x 4320.)" % (w, h, w * h / 1e6, "enough for " + names[-1] if names else "less than Full HD")
            + (" KryoSuite chose this size, it isn't the picture model's limit; enlarge_image makes it bigger. Don't name other numbers." if made else " Don't name other numbers."))


def wish(tool, words, start=None):
    """-> (what the maker gets, a sentence instead of the step). Only KryoSuite knows what was wished before; no answer from it = as it was said."""
    try:
        with open(places.at("KryoSuite", "data", "exec_token.txt"), encoding="utf-8") as f:
            r = urllib.request.Request(places.url("app") + "/api/wish-words", json.dumps({"tool": tool, "words": words, "start": start}).encode(), {"Content-Type": "application/json", "X-Kryo-Token": f.read().strip()})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=20) as x:
            w = json.loads(x.read())
        return str(w.get("words") or words or ""), str(w.get("no") or "")
    except (OSError, ValueError, AttributeError):
        return words, ""


def looked(tool, words, path, before=None):
    """D16: the app looks at what was made before the model calls it ready. It doesn't answer, or it is switched off = nothing is claimed."""
    try:
        with open(places.at("KryoSuite", "data", "exec_token.txt"), encoding="utf-8") as f:
            r = urllib.request.Request(places.url("app") + "/api/looked", json.dumps({"tool": tool, "words": words, "path": path, "before": before}).encode(), {"Content-Type": "application/json", "X-Kryo-Token": f.read().strip()})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=180) as x:
            return str(json.loads(x.read()).get("say") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def t_make_image(a):
    a = dict(a, prompt=wish("make_image", a.get("prompt"))[0])
    r = ask("pictures", "/api/generate", {"prompt": a.get("prompt"), "shape": a.get("shape", "square"), "style": a.get("style")})
    return [text("Saved: %s (%.1f s)" % (r["path"], r.get("seconds") or 0) + measured(r["path"]) + looked("make_image", a.get("prompt"), r["path"])), preview(r["path"])]


def t_edit_image(a):
    no = wish("edit_image", a.get("instruction"))[1]
    if no:
        return [text(no)]
    r = ask("pictures", "/api/edit", {"image_path": need(a.get("image_path"), "Picture"), "instruction": a.get("instruction"), "quality": a.get("quality", "best")})
    return [text("Edited picture saved: %s (%.1f s)" % (r["path"], r.get("seconds") or 0) + measured(r["path"], False) + looked("edit_image", a.get("instruction"), r["path"], a.get("image_path"))), preview(r["path"])]


def t_bigger(a):
    no = wish("enlarge_image", "")[1]
    if no:
        return [text(no)]
    r = ask("pictures", "/api/studio/tool", {"tool": "upscale_image", "image_path": need(a.get("image_path"), "Picture")})
    return [text("Bigger picture saved: %s (%.1f s)" % (r["path"], r.get("seconds_taken") or 0) + measured(r["path"], False)), preview(r["path"])]


def t_cutout(a):
    r = ask("pictures", "/api/studio/tool", {"tool": "cutout", "image_path": need(a.get("image_path"), "Picture")})
    return [text("Cut-out picture saved, its background is see-through: %s (%.1f s)" % (r["path"], r.get("seconds_taken") or 0)), preview(r["path"])]


def t_view_image(a):
    p = need(a.get("path"), "Picture")
    return [text(p + measured(p, False)), preview(p, max(64, min(int(a.get("size") or 768), 2048)))]


def measured_video(path):
    """the real size of a video, read from the file."""
    try:
        r = json.loads(probe(path))
        v = next(s for s in r["streams"] if s.get("codec_type") == "video")
        a, b = (v.get("avg_frame_rate") or "0/1").split("/")
        return "\nMeasured: %d x %d pixels, %.0f pictures a second, %s. Don't name other numbers." % (v["width"], v["height"], int(a) / max(1, int(b)), "with sound" if any(s.get("codec_type") == "audio" for s in r["streams"]) else "without sound")
    except Exception:
        return ""


def t_make_video(a):
    a = dict(a, prompt=wish("make_video", a.get("prompt"), a.get("start_image"))[0])
    body = {"prompt": a.get("prompt"), "seconds": a.get("seconds"), "shape": {"portrait": "tall", "square": "square"}.get(a.get("size"), "wide")}
    if a.get("start_image"):
        body["image_path"] = need(a["start_image"], "Start picture")
        if not a.get("size"):
            del body["shape"]        # the video gets the shape of the picture
    r = ask("video", "/api/studio/video", body, 7200)
    return [text("Video saved: %s (%s s of video, made in %s s)" % (r["path"], r.get("seconds"), r.get("seconds_taken")) + measured_video(r["path"]) + looked("make_video", a.get("prompt"), r["path"], a.get("start_image")))]


def ff(args, timeout=3600):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-nostdin", "-y"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError("That did not work: " + r.stderr[-1200:])


def probe(src):
    r = subprocess.run([ffmpeg("ffprobe") or "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", src], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
    return r.stdout


def streams(src):
    """(picture size or None, sound there?) of one file."""
    try:
        ss = json.loads(probe(src) or "{}").get("streams") or []
    except ValueError:
        ss = []
    v = next((s for s in ss if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")), None)
    return (int(v["width"]), int(v["height"])) if v and v.get("width") else None, any(s.get("codec_type") == "audio" for s in ss)


def h264():
    """The best way to write ordinary MP4 pictures that this ffmpeg has. All of them work without a graphics card."""
    r = subprocess.run([ffmpeg(), "-hide_banner", "-encoders"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NOWIN).stdout
    if " libx264 " in r:
        return ["-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p"]
    if " libopenh264 " in r:
        return ["-c:v", "libopenh264", "-rc_mode", "off", "-qmin", "16", "-qmax", "16", "-g", "250", "-pix_fmt", "yuv420p"]
    return ["-c:v", "h264_mf", "-rate_control", "quality", "-quality", "85", "-pix_fmt", "yuv420p"]


def joined(files, sizes, sounds, seconds=None):
    """One film out of files that may differ in size, speed and sound: each is fitted into the size of the first."""
    w, h = [max(2, n // 2 * 2) for n in (sizes[0] if not seconds else (1280, max(2, round(1280 * sizes[0][1] / sizes[0][0]))))]
    args, f = [], []
    for i, p in enumerate(files):
        args += (["-loop", "1", "-framerate", "25", "-t", "%g" % seconds] if seconds else []) + ["-i", p]
        f.append("[%d:v:0]scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p%s[v%d]" % (i, w, h, w, h, ",fps=25" if seconds else "", i))
    sound = not seconds and any(sounds)
    for i, p in enumerate(files):
        if sound:
            f.append(("[%d:a:0]" % i if sounds[i] else "anullsrc=r=48000:cl=stereo:d=%g," % float(json.loads(probe(p))["format"]["duration"])) + "aresample=48000,aformat=channel_layouts=stereo[a%d]" % i)
    f.append("".join("[v%d]%s" % (i, "[a%d]" % i if sound else "") for i in range(len(files))) + "concat=n=%d:v=1:a=%d[v]%s" % (len(files), 1 if sound else 0, "[a]" if sound else ""))
    return args + ["-filter_complex", ";".join(f), "-map", "[v]"] + (["-map", "[a]", "-c:a", "aac"] if sound else [])


def t_edit_video(a):
    op, files = a.get("operation"), [need(f, "Video or audio file") for f in (a.get("files") or [])]
    if not files:
        raise ValueError("Give at least one file in 'files'.")
    for f in files:       # a list of films would open what it names, also in a blocked folder
        with open(f, "rb") as h:
            top = h.read(400).lstrip(b"\xef\xbb\xbf \t\r\n").lower()
        if f.lower().endswith((".m3u", ".m3u8", ".mpd", ".ffconcat", ".concat", ".pls", ".sdp")) or top.startswith((b"#extm3u", b"ffconcat", b"[playlist]", b"v=0")) or b"<mpd" in top:
            raise ValueError("This is only a list of films, not a film itself. Choose the film: " + f)
    src, start, even = files[0], float(a.get("start") or 0), "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    stem = re.sub(r"[^\w-]+", "_", os.path.splitext(os.path.basename(src))[0])[:40]
    o = lambda tag, ext=".mp4": new_file(places.at("videos", "edits"), "%s_%s%s" % (stem, tag, ext))
    size, sound = streams(src)
    film = lambda vf=even: ["-vf", vf] + h264() if size else ["-vn"]
    if op in ("resize", "speed", "frame", "gif") and not size:
        raise ValueError("There are no pictures in this file: " + src)
    if op == "trim":
        if a.get("end") is not None and float(a["end"]) <= start:
            raise ValueError("'end' has to be later than 'start'.")
        out = o("trim", ".mp4" if size else ".m4a")
        ff(["-ss", str(start), "-i", src] + (["-t", str(float(a["end"]) - start)] if a.get("end") is not None else []) + film() + ["-c:a", "aac", out])
    elif op == "join":
        all_ = [streams(f) for f in files]
        if any(s for s, _ in all_) and not all(s for s, _ in all_):
            raise ValueError("Join only videos with videos, or sound with sound. To put sound under a video use add_audio.")
        out = o("joined", ".mp4" if size else ".m4a")
        if size:
            ff(joined(files, [s for s, _ in all_], [x for _, x in all_]) + h264() + [out])
        else:
            ff([x for f in files for x in ("-i", f)] + ["-filter_complex", "".join("[%d:a:0]" % i for i in range(len(files))) + "concat=n=%d:v=0:a=1[a]" % len(files), "-map", "[a]", "-c:a", "aac", out])
    elif op == "images_to_video":
        all_ = [streams(f) for f in files]
        if not all(s for s, _ in all_):
            raise ValueError("images_to_video needs pictures.")
        out = o("slideshow")
        ff(joined(files, [s for s, _ in all_], [], float(a.get("seconds_each") or 3)) + h264() + [out])
    elif op == "add_audio":
        if len(files) < 2:
            raise ValueError("files = [video, audio]")
        if not size or not streams(files[1])[1]:
            raise ValueError("files = [video, audio]: the first needs pictures, the second needs sound.")
        out = o("audio")
        ff(["-i", src, "-i", files[1]] + (["-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first[a]", "-map", "0:v", "-map", "[a]"] if a.get("mix") and sound else ["-map", "0:v", "-map", "1:a", "-shortest"]) + ["-c:v", "copy", "-c:a", "aac", out])
    elif op == "resize":
        out = o("resized")
        w, h = [int(a.get(k) or 0) // 2 * 2 or -2 for k in ("width", "height")]
        ff(["-i", src] + film("scale=%d:%d" % (w, h if h > 0 or w > 0 else 720)) + ["-c:a", "aac", out])
    elif op == "speed":
        out = o("speed")
        ff(["-i", src] + film("setpts=PTS/%g,%s" % (float(a.get("factor") or 2), even)) + ["-an", out])
    elif op == "frame":
        out = o("frame", ".png")
        ff(["-ss", str(start), "-i", src, "-frames:v", "1", "-update", "1", out])
        if not os.path.exists(out):
            raise ValueError("The video is shorter than that.")
        return [text("Frame saved: " + out), preview(out)]
    elif op == "gif":
        out = o("gif", ".gif")
        ff(["-i", src, "-vf", "fps=12,scale=%d:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" % int(a.get("width") or 480), out])
    elif op == "info":
        return [text(probe(src)[:4000])]
    else:
        raise ValueError("Unknown operation. Use trim, join, add_audio, resize, speed, frame, gif, images_to_video or info.")
    return [text("Saved: " + out)]


# ---------------- voices ----------------
def _voices():
    return places.at("voices", "profiles.json")


def saved():
    try:
        with open(_voices(), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def keep(name, voice):
    if not (name or "").strip():
        raise ValueError("Give the voice a name.")
    all_, p = dict(saved(), **{name.strip(): voice}), _voices()       # a damaged list raises here: it is never replaced by an empty one
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(all_, f, indent=1, ensure_ascii=False)
    os.replace(p + ".new", p)


def say(body):
    ready("voice")
    try:
        with open(places.at("KryoSuite", "config", "settings.json"), encoding="utf-8-sig") as x:
            body = dict(body, as_written=json.load(x).get("voice_words") is False)      # numbers and short forms as words, or as typed
    except (OSError, ValueError, AttributeError):
        pass
    _, h = http("POST", base("voice") + "/api/speak", body, 1800)
    h = {k.lower(): v for k, v in h.items()}
    return [text("Audio saved: %s (%s s of speech, seed %s). If the user loves how this take sounds, lock_voice keeps exactly this voice for a character." % (urllib.parse.unquote(h.get("x-saved-to", "")), h.get("x-audio-seconds"), h.get("x-voice-seed", "?")))]


def t_list_voices(a):
    ready("voice")
    i = json.loads(http("GET", base("voice") + "/api/info", timeout=30)[0])
    return [text({"built_in_speakers": i.get("speakers"), "languages": i.get("languages"), "saved_voices": sorted(saved())})]


def t_speak(a):
    v = saved().get(a.get("voice") or "")
    if v and v.get("type") == "design":
        return say({"mode": "design", "text": a.get("text"), "instruct": v["description"], "language": a.get("language")})
    if v:
        with open(need(v["sample"], "Voice sample"), "rb") as f:
            data = "data:audio/wav;base64," + base64.b64encode(f.read()).decode()
        return say({"mode": "clone", "text": a.get("text"), "ref_audio": data, "ref_text": v.get("transcript", ""), "language": a.get("language"), "seed": a.get("seed") or v.get("seed")})
    return say({"mode": "preset", "text": a.get("text"), "speaker": a.get("voice") or None, "instruct": a.get("style"), "language": a.get("language")})


def t_design_voice(a):
    out = say({"mode": "design", "text": a.get("text") or "Hello, this is how I sound.", "instruct": a.get("description"), "language": a.get("language")})
    if a.get("save_as"):
        keep(a["save_as"], {"type": "design", "description": a.get("description")})
        out.append(text("Saved as voice '%s'." % a["save_as"]))
    return out


def sample(src, name):
    out = new_file(places.at("voices", "kept"), re.sub(r"[^\w-]+", "_", name or "voice") + ".wav")
    if src.lower().endswith(".wav"):
        shutil.copy2(src, out)
    elif ffmpeg():
        ff(["-i", src, "-ac", "1", "-ar", "24000", out])
    else:
        raise ValueError("Please give a WAV file. For other kinds of sound files, add the sound and video helper first.")
    return out


def t_lock_voice(a):
    p, name, meta = need(a.get("take_path"), "The take to keep"), (a.get("name") or "").strip(), {}
    if filing.card(p):
        meta = filing.card(p)
    elif os.path.exists(os.path.splitext(p)[0] + ".json"):
        with open(os.path.splitext(p)[0] + ".json", encoding="utf-8") as f:
            meta = json.load(f)
    words = (a.get("transcript") or meta.get("text") or "").strip()
    keep(name, {"type": "clone", "sample": sample(p, name), "transcript": words, "seed": meta.get("seed")})
    out = [text("Kept voice '%s'. Always use voice='%s' when this character speaks.%s" % (name, name, "" if words else " Ask the user for the exact words said in that take (better quality)."))]
    return out + (t_speak({"voice": name, "text": a["test_text"]}) if a.get("test_text") else [])


def t_clone_voice(a):
    name = (a.get("name") or "").strip()
    keep(name, {"type": "clone", "sample": sample(need(a.get("sample_path"), "Recording"), name), "transcript": a.get("transcript", "")})
    return [text("Saved voice '%s'." % name)] + (t_speak({"voice": name, "text": a["test_text"]}) if a.get("test_text") else [])


# ---------------- web search, status ----------------
def _words(q):
    """Names of people the user knows stay on this PC, also when OpenCode or Claude Code asks. Only KryoSuite knows the chats, so it is asked. No answer from it = no search."""
    try:
        with open(places.at("KryoSuite", "data", "exec_token.txt"), encoding="utf-8") as f:
            r = urllib.request.Request(places.url("app") + "/api/search-words", json.dumps({"query": q}).encode(), {"Content-Type": "application/json", "X-Kryo-Token": f.read().strip()})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=20) as x:
            return json.loads(x.read())
    except (OSError, ValueError):
        raise RuntimeError("Not done: KryoSuite could not check the search words, so nothing was sent. Try once more. Never present a guess as something you looked up.")


def t_web_search(a):
    import lookup
    w = _words(str(a.get("query") or ""))
    if w.get("no"):
        return [text(w["no"])]
    a = dict(a, query=w["query"])
    try:
        n = max(1, min(int(a.get("count") or 8), 20))
        hits = lookup.search(a.get("query") or "", n) or lookup.search(a.get("query") or "", n)      # the very first one can be too slow for the search pages
    except Exception:
        raise RuntimeError("Web search did not answer. Is this PC online? Never present a guess as something you looked up.")
    if not hits:
        return [text("Nothing was found for these words. Try other words. Never present a guess as something you looked up.")]
    return [text([{"title": x.get("title"), "url": x.get("url"), "snippet": (x.get("content") or "")[:300]} for x in hits])]


def t_ai_status(a):
    out = {"switched_on": have()}
    try:
        d = json.loads(http("GET", places.url("engine") + "/models", timeout=5)[0])["data"]
        out["models_loaded"] = [m["id"] for m in d if m.get("status", {}).get("value") not in (None, "unloaded")]
    except Exception:
        out["models_loaded"] = "the AI engine doesn't answer"
    try:            # 0.2.25: what KryoSuite saw about the PC itself, for "why is it slow", "why does it crash"
        n = json.loads(http("POST", places.url("app") + "/api/pc-look", {}, timeout=5)[0])["notes"]
        out["about_this_pc"] = [x["text"] + " " + x["do"] for x in n] or "nothing holds this PC back, as far as KryoSuite can see"
    except Exception:
        pass
    return [text(out)]


S = lambda need_=(), **p: {"type": "object", "properties": p, "required": list(need_)}
STR, INT, NUM, YES = {"type": "string"}, {"type": "integer"}, {"type": "number"}, {"type": "boolean"}
one = lambda *w: {"type": "string", "enum": list(w)}
TOOLS = [      # name, what it needs, what the model reads, its fields, the work
    ("make_image", "pictures-make", "Create a new picture. Put the user's own words in prompt EXACTLY as they wrote them: never reword, soften or drop anything. Returns the saved path and a preview.", S(["prompt"], prompt=STR, shape=one("square", "portrait", "landscape")), t_make_image),
    ("edit_image", "pictures-edit", "Change an existing picture by instruction: add or remove things, restyle, change text, background, pose.", S(["image_path", "instruction"], image_path=STR, instruction=STR, quality=one("fast", "best")), t_edit_image),
    ("enlarge_image", "pictures-bigger", "Make an existing picture bigger and sharper, up to four times as wide and high.", S(["image_path"], image_path=STR), t_bigger),
    ("cut_out_image", "pictures-cutout", "Take the background away from an existing picture. Only the thing in front is left, on a see-through background (PNG).", S(["image_path"], image_path=STR), t_cutout),
    ("view_image", "", "Look at any picture file on the PC (returns a preview the model can see).", S(["path"], path=STR, size=INT), t_view_image),
    ("make_video", "video-make", "Create a short video from a description, optionally starting from a picture. Describe sounds and speech too. Takes several minutes. Put the user's own words in prompt EXACTLY as they wrote them.", S(["prompt"], prompt=STR, start_image=STR, size=one("landscape", "portrait", "square"), seconds=INT), t_make_video),
    ("edit_video", "ffmpeg", "Edit video or audio files. operation: trim (start, end seconds), join (files in order), add_audio (files=[video, audio], mix=true keeps the original sound), resize (width or height), speed (factor), frame (start -> PNG), gif (width), images_to_video (files=pictures, seconds_each), info.",
     S(["operation", "files"], operation=STR, files={"type": "array", "items": STR}, start=NUM, end=NUM, width=INT, height=INT, factor=NUM, mix=YES, seconds_each=NUM), t_edit_video),
    ("list_voices", "voice-speak", "List built-in speakers, languages and saved voices.", S(), t_list_voices),
    ("speak", "voice-speak", "Turn text into speech (WAV). voice = a saved voice name or a built-in speaker; style = how to say it (e.g. 'calm, warm, slow').", S(["text"], text=STR, voice=STR, style=STR, language=STR, seed=STR), t_speak),
    ("lock_voice", "voice-clone", "Keep the exact voice of one earlier take the user liked, for a character. take_path = the WAV from speak ('Audio saved: ...'); name = the character's name. Afterwards ALWAYS speak that character with voice=name.", S(["name", "take_path"], name=STR, take_path=STR, transcript=STR, test_text=STR), t_lock_voice),
    ("design_voice", "voice-design", "Invent a new voice from a description (e.g. 'deep, gravelly old man, British') and optionally save it by name.", S(["description"], description=STR, text=STR, save_as=STR, language=STR), t_design_voice),
    ("clone_voice", "voice-clone", "Save a voice copied from a 5 to 15 second recording. transcript = the words in the recording (improves quality).", S(["name", "sample_path"], name=STR, sample_path=STR, transcript=STR, test_text=STR), t_clone_voice),
    ("web_search", "search", "Search the web privately (no account, no tracking). Returns titles, addresses and short texts.", S(["query"], query=STR, count=INT), t_web_search),
    ("ai_status", "", "Show what is switched on, which chat models are loaded, and what may hold this PC back (slow memory, a card that doesn't sit right, crashes).", S(), t_ai_status),
]


def offered():
    h = have()
    out = {t[0]: t for t in TOOLS if not t[1] or t[1] in h}
    looks = {f["style"]: f.get("style_name") or f["style"] for f in (places.get("features") or {}).values() if isinstance(f, dict) and f.get("style")}
    if looks and "make_image" in out:       # styles that were added: only used when the person asks for that look
        n, need_, about, s, do = out["make_image"]
        s = dict(s, properties=dict(s["properties"], style={"type": "string", "enum": list(looks)}))
        out[n] = (n, need_, about + " style: only when the user asks for that look (%s)." % ", ".join("%s = %s" % x for x in looks.items()), s, do)
    return out


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    pipe, sys.stdout = sys.stdout, sys.stderr      # nothing else may write into the conversation
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if not isinstance(m, dict) or m.get("id") is None:
            continue
        how, p, r = m.get("method"), m.get("params") or {}, None
        if how == "initialize":
            r = {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "kryosuite", "version": "1.0"}}
        elif how == "tools/list":
            r = {"tools": [{"name": n, "description": d, "inputSchema": s} for n, _, d, s, _ in offered().values()]}
        elif how == "tools/call":
            try:
                t = offered().get(p.get("name"))
                if not t:
                    raise RuntimeError("This is not on this PC.")
                key, go = os.environ.get("KRYO_YES"), t[4]
                may, free = (key and (p.get("_meta") or {}).get(x) == key for x in ("kryoYes", "kryoOpen"))
                free = free or os.environ.get("KRYO_OPEN") == "1"          # Claude Code was started with Full control and started these tools for itself
                r = {"content": (nogo.all_open if free else nogo.yes)(go, p.get("arguments") or {}) if may or free else go(p.get("arguments") or {})}
            except Exception as e:
                r = {"content": [text("Error: %s" % e)], "isError": True}
        elif how == "ping":
            r = {}
        pipe.write(json.dumps({"jsonrpc": "2.0", "id": m["id"], **({"result": r} if r is not None else {"error": {"code": -32601, "message": "unknown method"}})}) + "\n")
        pipe.flush()


if __name__ == "__main__":
    main()
