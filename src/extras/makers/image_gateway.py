# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# image_gateway.py - the picture maker's door: http://127.0.0.1:<port>, this PC only. It makes, changes, enlarges and cuts out pictures: whatever was added.
#   GET /health  /v1/models  /api/studio/settings  /image/<day>/<name>.png
#   POST /api/generate, /api/studio/picture {"prompt", "shape", "seed", "image_path"}   /api/edit {"image_path", "instruction"}   /api/studio/tool {"tool": precise_edit|upscale_image|cutout, "image_path", "prompt"}
#   image_gateway.py --once <file.png> <make|edit|face|bigger|cutout>  one tiny try and an end (the test after adding)
# The words go to the model unchanged and into no log. The engine goes after 2 quiet minutes, the program after 15.
import datetime, io, json, math, os, random, re, sys, threading, time, traceback, urllib.parse
import common, studio, trials
from common import CFG, log
from engine import Engine

STOP_ENGINE, LEAVE = 120, 900          # seconds without a job
ONCE = "--once" in sys.argv
WORDS = {"make": "Making pictures", "edit": "Changing a picture", "face": "Changing a picture", "bigger": "Making a picture bigger", "cutout": "Cutting out a picture"}
TOOLS = {"precise_edit": "edit", "upscale_image": "bigger", "cutout": "cutout"}
ROOM = {"make": 2000, "edit": 3000, "face": 3000, "bigger": 4000, "cutout": 2500}       # MB on the card beside the model
state = {"busy": False, "waiting": 0, "last": time.time(), "card": None}
turn = common.Turn(state)
IMAGES = os.environ.get("KRYO_OUT") or common.at("images")


def abilities():
    """What was added: {"make": {"painter": file, ...}} and the styles {"pixel": {"file", "strength"}}. Every picture feature brings its own maker.json; this program serves them all."""
    here = lambda v: all(os.path.isfile(p) for p in v.values() if isinstance(p, str))
    out, looks = {k: dict(v) for k, v in CFG["makes"].items() if here(v)}, dict(CFG.get("styles") or {})
    for f in ((common.places.get("features") or {}).values() if common.places and not ONCE else ()):
        if isinstance(f, dict) and f.get("maker") == "pictures" and f.get("work"):
            try:
                with open(os.path.join(f["work"], "maker.json"), encoding="utf-8-sig") as x:
                    d = json.load(x)
                for k, v in (d.get("makes") or {}).items():
                    if k in WORDS and isinstance(v, dict) and here(v):
                        out.setdefault(k, dict(v))
                looks.update(d.get("styles") or {})
            except (OSError, ValueError, TypeError, AttributeError):       # half written or damaged: the others still work
                pass
    for v in out.values():
        v.update({k: os.path.normpath(p) for k, p in v.items() if isinstance(p, str)})
    looks = {k: dict(v, file=os.path.normpath(v["file"])) for k, v in looks.items() if isinstance(v, dict) and isinstance(v.get("file"), str) and os.path.isfile(v["file"])}
    return out, looks


def folders():
    out = {}
    for v in list(CAN.values()) + list(STYLES.values()):
        for p in v.values():
            if isinstance(p, str) and os.path.dirname(p) not in out.setdefault(os.path.basename(os.path.dirname(p)), []):      # .../<kind of model>/<file>
                out[os.path.basename(os.path.dirname(p))].append(os.path.dirname(p))
    return out


def fresh():
    """Something may have been added or removed since the start."""
    global CAN, STYLES
    CAN, STYLES = abilities()


CAN, STYLES = abilities()
engine = Engine(folders(), options=["--reserve-vram", os.environ["KRYO_LEAVE_GB"]] if os.environ.get("KRYO_LEAVE_GB") else ())      # only for tests: behaves like a smaller card


def alone(what):
    """Made without the graphics card? Some of it hasn't been tried on AMD's cards yet and says so in the list of features."""
    return bool(CAN[what].get("processor"))


def wants(what):
    """MB on the card: the biggest model of it and room to work."""
    return max(os.path.getsize(p) for p in CAN[what].values() if isinstance(p, str)) // 2 ** 20 + ROOM[what]


def files(what):
    fresh()
    if what not in CAN:
        raise ValueError("%s isn't on this PC yet. You can add it under \"Add features\"." % WORDS[what])
    return {k: os.path.basename(v) if isinstance(v, str) else v for k, v in CAN[what].items()}


def measure(path):
    """-> (width, height) as it is seen, or a plain sentence"""
    from PIL import Image
    if not path or not os.path.isfile(path):
        raise ValueError("This picture isn't there any more.")
    try:
        with Image.open(path) as im:
            w, h = im.size
            return (h, w) if im.getexif().get(0x0112, 1) in (5, 6, 7, 8) else (w, h)
    except (OSError, ValueError, SyntaxError):
        raise ValueError("This picture can't be read.")


def work(what, build, src=None):
    """One job on the engine -> the picture's bytes. Call it inside the turn."""
    now = folders()
    big = wants(what)
    name = None
    try:
        if engine.models != now:           # a new model folder: the engine reads the list only at its start
            engine.stop()
            engine.models = now
        if common.AMD and engine.up() and (state["card"] is None) != alone(what):          # the last job ran in the other place
            engine.stop()
        if engine.up() and state["card"] and state["card"]["total"] < big:      # began with a smaller job on a smaller card
            other = common.pick(big)
            if other and other["total"] > state["card"]["total"]:
                engine.stop()
        if not engine.up():
            state["card"] = None if alone(what) else common.pick(big)
            if common.AMD and not alone(what) and not state["card"]:
                raise RuntimeError("AMD's part doesn't find the graphics card. Install the newest graphics driver from AMD, restart the PC and try again.")
        common.make_room(state["card"], big, "pictures")
        engine.start(state["card"])
        name = engine.bring(src) if src else None
        got = engine.run(build(name))
        if not got:
            raise RuntimeError("No picture came back. Try again.")
        return got[0][0]
    finally:
        if name:
            engine.forget(name)
        engine.rest()             # the card goes back at once; what is in normal memory stays ready for the next one


def save(data, words, tag="", src=None):
    if common.filing and str(tag or "").startswith("for3d"):          # only on the way to a 3D model: not one of the person's pictures
        d = os.path.join(common.filing.MADE, "sources", datetime.date.today().isoformat())
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "%s-%s.png" % (common.filing.thing(words), os.urandom(4).hex()))
        with open(path, "xb") as f:
            f.write(data)
        return path
    was = common.filing.parts(src) if common.filing and src else None         # made from one of theirs: it stays with that thing
    path = common.shelf("images", "Pictures", was["name"].replace("-", " ") if was else words, ".png")
    if path:
        with open(path, "wb") as f:
            f.write(data)
        return path
    day = os.path.join(IMAGES, datetime.date.today().isoformat())
    os.makedirs(day, exist_ok=True)
    stem = "%s_%s%s" % (time.strftime("%H%M%S"), re.sub(r"[^\w-]", "", str(tag or "")), re.sub(r"[^a-zA-Z0-9]+", "-", words)[:50].strip("-").lower() or "picture")
    for i in range(1, 1000):
        path = os.path.join(day, "%s%s.png" % (stem, "" if i == 1 else "_%d" % i))
        try:
            with open(path, "xb") as f:
                f.write(data)
            return path
        except FileExistsError:
            pass
    raise RuntimeError("The picture could not be saved.")


def card(path, info):
    if common.filing and common.filing.inside(path):
        return common.filing.set_card(path, info)
    with open(os.path.splitext(path)[0] + ".prompt.json", "w", encoding="utf-8") as f:       # beside the picture, for "Again"
        json.dump(info, f, ensure_ascii=False, indent=1)


def number(b):
    return int(b["seed"]) if str(b.get("seed")).isdigit() else random.randint(1, 2 ** 48)


def look(b):
    """The style that was asked for -> its name or None. Its special words are never slipped into the prompt."""
    name = b.get("style") or next(iter(b.get("loras") or []), None)
    if name and name not in STYLES:
        raise ValueError("This style isn't on this PC yet. You can add it under \"Add features\".")
    return name


def make(words, w, h, seed, steps=8, style=None):
    f, s = files("make"), STYLES.get(style)
    return work("make", lambda _: studio.job(words, w, h, seed, f["painter"], f["reader"], f["vae"], steps, (os.path.basename(s["file"]), s["strength"]) if s else None))


def keep_face(words, src, seed, steps=40):
    f = files("face")
    measure(src)
    return work("face", lambda name: studio.face_job(words, name, seed, f["painter"], f["reader"], f["vae"], f.get("quick"), steps), src)


def change(words, src, seed, steps=25):
    f, (w, h) = files("edit"), measure(src)
    size = 0 if w * h <= f["most"] * 1e6 else int(math.sqrt(f["most"] * 1e6)) // 32 * 32          # a photo of 12 million points would fill any card
    return work("edit", lambda name: studio.edit_job(words, name, seed, f["painter"], f["reader"], f["vae"], size, steps), src)


def growth(src):
    """How many times bigger: at most four, and never past what this way was made for."""
    f, (w, h) = files("bigger"), measure(src)
    times = round(min(4.0, math.sqrt(f["most"] * 1e6 / (w * h))), 2)
    if times < 1.1:
        raise ValueError("This picture is already big: %d x %d points. Choose one below %g million points." % (w, h, math.floor(f["most"] / 1.21 * 10) / 10))
    return times


def bigger(src, seed):
    times, f = growth(src), files("bigger")
    return work("bigger", lambda name: studio.bigger_job(name, seed, f["sharpener"], f["vae"], times), src)


def cutout(src):
    f = files("cutout")
    measure(src)
    return work("cutout", lambda name: studio.cutout_job(name, f["finder"]), src)


def picture(b, face=False):
    fresh()
    words, src = b.get("prompt") or "", b.get("image_path")
    if not words.strip():
        raise ValueError("Say what to change first." if src else "Type what you want to see first.")
    how = ("face" if "face" in CAN and (face or "edit" not in CAN) else "edit") if src else "make"
    files(how)
    style = None if src else look(b)
    shape, seed = b.get("shape") if b.get("shape") in studio.SIZES else "square", number(b)
    if src:
        measure(src)
    with turn:
        t0 = time.time()
        data = {"face": keep_face, "edit": change}[how](words, src, seed) if src else make(words, *studio.SIZES[shape], seed, style=style)
        path = save(data, words, str(b.get("tag") or "") + ("edit_" if src else ""), src)
        secs, painter = round(time.time() - t0, 1), {"face": "edit2511", "edit": "qwen21", "make": "zimage"}[how]
        info = {"kind": "picture", "engine": {"face": "Qwen Image Edit 2511", "edit": "Qwen-Image 2.1", "make": studio.PAINTERS["zimage"]}[how], "painter": painter, "loras": [style] if style else [], "reader": "stock", "helper": "off", "speed": "best",
                "template": {"face": "edit2511", "edit": "qwen21_edit", "make": "zimage_turbo_t2i"}[how], "seed": seed, "seconds": secs, "prompt_sent": words, "original_text": b.get("original_text"), "helper_text": None, "shape": shape, "image_path": src}
        card(path, info)
        common.note("picture", common.job_times.picture(painter, "best", bool(src), "off") if common.job_times else {"engine": painter}, secs)
        log("%s %.1f s" % ("change" if src else "picture", secs))
        return dict(info, path=path)


def tool(b):
    name, src = b.get("tool"), b.get("image_path")
    if name not in TOOLS:
        raise ValueError("This isn't on this PC yet.")
    if name == "precise_edit":
        i = picture({"prompt": b.get("prompt"), "image_path": src or "-", "tag": b.get("tag"), "seed": b.get("seed")}, face=True)
        return dict(i, tool=name, source=src, seconds_taken=i["seconds"])
    files(TOOLS[name])
    growth(src) if name == "upscale_image" else measure(src)       # said at once, not after waiting for a turn
    with turn:
        t0 = time.time()
        data = bigger(src, number(b)) if name == "upscale_image" else cutout(src)
        path = save(data, os.path.splitext(os.path.basename(src))[0], str(b.get("tag") or "") + name + "_", src)
        info = {"kind": "picture", "tool": name, "source": src, "audio": None, "prompt_sent": "", "seconds_taken": round(time.time() - t0, 1), "lipsync_model": None}
        card(path, info)
        common.note("picture", common.job_times.tool(name) if common.job_times else {"tool": name}, info["seconds_taken"])
        log("%s %.1f s" % (name, info["seconds_taken"]))
        return dict(info, path=path)


class H(common.Door):
    def do_GET(self):
        p = urllib.parse.unquote(self.path.split("?")[0])
        if p == "/health":
            fresh()
            return self.send(200, {"ok": True, "maker": "pictures", "can": sorted(CAN), "styles": sorted(STYLES), "waiting": bool(state["waiting"]), "busy": state["busy"], "progress": None})
        if p.rstrip("/") == "/v1/models":
            return self.send(200, {"object": "list", "data": [{"id": "z-image-turbo", "object": "model", "owned_by": "local"}] if "make" in CAN else []})
        if p == "/api/studio/settings":
            return self.send(200, studio.settings())
        if p.startswith("/image/"):
            f = common.linked(p[7:], IMAGES)
            if f.lower().endswith(".png"):
                with open(f, "rb") as x:
                    return self.send(200, x.read(), "image/png")
        self.send(404, {"error": "not found"})

    def do_POST(self):
        try:
            b = self.body()
            if self.path == "/api/studio/settings":
                return self.send(200, studio.save_settings(b) if b else studio.settings())
            do = {"/api/studio/picture": picture, "/api/generate": picture, "/api/studio/tool": tool,
                  "/api/edit": lambda b: picture({"prompt": b.get("instruction"), "image_path": b.get("image_path") or "-", "seed": b.get("seed")})}.get(self.path)
            if not do:
                return self.send(404, {"error": "This isn't on this PC yet."})
            i = do(b)
            self.send(200, dict(i, url=common.link("/image/", i["path"], IMAGES), folder=os.path.dirname(i["path"])))
        except common.Left:
            log("stopped: Stop was pressed")
        except ValueError as e:
            mine = traceback.extract_tb(e.__traceback__)[-1].filename == __file__
            self.send(400 if mine else 500, {"error": str(e) if mine else "The picture could not be made."})
        except Exception as e:
            log("ERROR %s at %s" % (type(e).__name__, traceback.extract_tb(e.__traceback__)[-1].name))
            self.send(500, {"error": str(e) if isinstance(e, RuntimeError) else "The picture could not be made."})


def idle():
    while True:
        time.sleep(5)
        if state["busy"] or state["waiting"]:
            continue
        quiet = time.time() - state["last"]
        if engine.proc and quiet > STOP_ENGINE and turn.lock.acquire(blocking=False):
            try:
                engine.stop()
            finally:
                turn.lock.release()
        if quiet > LEAVE:
            os._exit(0)


def check(what, data, before):
    """'' or what is wrong with a try's picture: it must be a real picture, not one flat colour, and do what was asked for."""
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.load()
    low, high = zip(*im.convert("RGB").getextrema())
    if max(h - lo for h, lo in zip(high, low)) < 40:
        return "one flat colour"
    if noise(im):
        return "only colour noise"
    if what == "face" and abs(im.size[0] / im.size[1] - before.size[0] / before.size[1]) > .1:
        return "another shape"
    if what == "edit" and (abs(im.size[0] - before.size[0]) > 32 or abs(im.size[1] - before.size[1]) > 32):
        return "another size"
    if what == "bigger" and im.size[0] < before.size[0] * 1.9:
        return "not bigger"
    if what == "cutout":
        a = im.getchannel("A") if im.mode == "RGBA" else None
        if a is None or a.getpixel((4, 4)) > 60 or a.getpixel((im.size[0] // 2, im.size[1] // 2)) < 190:
            return "not cut out"
    return ""


def noise(im):
    """Is it only coloured dots or blots? In a real picture neighbours look alike. Looked at in full size and at an eighth, because some faults make fine dots and some make blots."""
    from PIL import ImageChops, ImageStat
    im = im.convert("RGB")
    for k in (1, 8):
        s = im if k == 1 else im.reduce(8)
        w, h = s.size
        flat = min(ImageStat.Stat(s).stddev)
        step = min(ImageStat.Stat(ImageChops.difference(s.crop((0, 0, w - 1, h)), s.crop((1, 0, w, h)))).mean)
        if flat > 8 and step > 0.75 * flat:
            return True
    return False


def once(out, what):
    from PIL import Image, ImageDraw
    t, src, before = time.time(), os.path.join(common.WORK, "try.png"), Image.new("RGB", (256, 256) if what == "bigger" else (512, 512), (225, 230, 235))
    s, pen = before.size[0], ImageDraw.Draw(before)
    pen.ellipse((s * .22, s * .22, s * .78, s * .78), fill=(200, 40, 30))
    pen.ellipse((s * .34, s * .32, s * .48, s * .44), fill=(240, 150, 140))
    before.save(src)
    t2, error, bad = trials.Trial(what), "stopped", ""
    try:
        with turn:
            if not alone(what):
                t2.card = common.pick(wants(what))
            data = {"make": lambda: make("a red apple on a wooden table", 256, 256, 7, 2), "edit": lambda: change("make the ball blue", src, 7, 4), "face": lambda: keep_face("make the ball blue", src, 7, 4),
                    "bigger": lambda: bigger(src, 7), "cutout": lambda: cutout(src)}[what]()
            t2.part("first", time.time() - t)
            if common.AMD and what == "make" and not check(what, data, before):           # nobody has measured these cards here before: one real picture, too, for the times and the usual size
                t3 = time.time()
                data = make("a red apple on a wooden table", 1024, 1024, 7)
                t2.part("full", time.time() - t3)
        with open(out, "wb") as f:
            f.write(data)
        bad, error = check(what, data, before), None
        print(json.dumps({"try": what, "seconds": round(time.time() - t, 1), "wrong": bad}), flush=True)
        return 1 if bad else 0
    except Exception as e:
        error = e
        raise
    finally:
        t2.done(error, engine, bad)
        engine.stop()
        os.remove(src)


if __name__ == "__main__":
    if ONCE:
        i = sys.argv.index("--once")
        sys.exit(once(sys.argv[i + 1], sys.argv[i + 2]))
    srv = common.door("pictures", H)
    common.remember("pictures")
    threading.Thread(target=idle, daemon=True).start()
    srv.serve_forever()
