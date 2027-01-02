# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# voice_gateway.py - the voice maker's door: http://127.0.0.1:<port>, this PC only.
#   GET /   the voice page   GET /health   GET /api/info   GET /open-folder
#   POST /api/speak {"mode": preset|design|clone, "text", ...} -> WAV   POST /api/free
#   long texts: they are made piece by piece. POST /api/stop   POST /api/speak {"go_on": id}   POST /api/forget {"id"}   POST /api/small {"path"} -> MP3
#   voice_gateway.py --once <file.wav> preset [design clone]  speaks one short sentence each and ends (the test after adding)
# The words go to the voice and into no log. Only for the voice numbers, dates and short forms are written out (voice_words.py; "as_written": true leaves them); nothing else is changed. One model at a time is in memory; it goes after 5 quiet minutes, the program after 15.
# It takes a graphics card with room; without one, or when the card gets too full, the processor does it: slower, the same voice.
import base64, datetime, gc, io, json, os, random, re, sys, threading, time, traceback, types, urllib.parse
import common, voice_long as long
import voice_fast, voice_words
import audiobox, trials              # audiobox: AMD and Intel cards, through a small program of its own
from common import CFG, log

REST, LEAVE = 300, 900                 # seconds without a job
MODELS = {k: os.path.normpath(v) for k, v in CFG["models"].items()}
EAR = os.path.normpath(CFG.get("ear") or ".")     # turns the model's codes into sound, one copy for all models
PACE = os.path.join(common.WORK, "pace.json")          # seconds of work for one second of speech, measured here
SAY = {"preset": "Speaking", "design": "Making up a voice", "clone": "Copying a voice"}
SPEAKERS = [("Ryan", "Dynamic male, strong rhythm (English)"), ("Aiden", "Sunny American male (English)"), ("Vivian", "Bright, slightly edgy young female"), ("Serena", "Warm, gentle young female"),
            ("Uncle_Fu", "Seasoned male, low and mellow"), ("Ono_Anna", "Playful female (Japanese)"), ("Sohee", "Warm, emotional female (Korean)"), ("Dylan", "Youthful male (Beijing)"), ("Eric", "Lively, husky male (Chengdu)")]
LANGS = ["Auto", "English", "Chinese", "Japanese", "Korean", "German", "French", "Russian", "Portuguese", "Spanish", "Italian"]
state = {"busy": False, "waiting": 0, "last": time.time(), "mode": None, "model": None, "card": None, "device": None, "reading": False, "full": False, "dead": set(), "seen": 0, "long": None}
turn, one_long = common.Turn(state), threading.Lock()
box = audiobox.Box(MODELS) if CFG.get("box") else None
shelf = long.Shelf(os.path.join(common.WORK, "unfinished"))
VOICES = os.environ.get("KRYO_OUT") or common.at("voices")


def need(mode):
    """MB on the card: the model, the part that makes the sound, and room to work."""
    if box:
        return os.path.getsize(MODELS[mode]) // 2 ** 20 + 1300
    return sum(os.path.getsize(os.path.join(d, "model.safetensors")) for d in (MODELS[mode], EAR)) // 2 ** 20 + 1300


def styles():
    """The small built-in voices have one way of speaking; their package would drop a style without a word."""
    if box:
        return True
    try:
        with open(os.path.join(MODELS["preset"], "config.json"), encoding="utf-8") as f:
            return json.load(f).get("tts_model_size") != "0b6"
    except (KeyError, OSError, ValueError):
        return True


def pace(mode=None, value=None):
    try:
        with open(PACE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if mode:
        d[mode] = round(value, 2)
        try:
            with open(PACE, "w", encoding="utf-8") as f:
                json.dump(d, f)
        except OSError:
            pass
    return d


def drop():
    if state["model"] is None:
        return
    if box:
        box.stop()
        state.update(model=None, mode=None)
        return
    import torch
    state.update(model=None, mode=None)
    gc.collect()
    if state["device"] != "cpu":
        torch.cuda.empty_cache()


def works(card):
    """Does this PyTorch really run on that card? Very old cards show up but can't."""
    if card["id"] in state["dead"]:
        return False
    if box:                                    # a card that gave up rests for an hour, not until the PC is switched off
        return time.time() - state.setdefault("rests", {}).get(card["id"], -1e9) > 3600
    import torch
    try:
        return (torch.ones(8, device="cuda:%d" % card["index"]) * 2).sum().item() == 16
    except Exception as e:
        log("card not used: %s" % type(e).__name__)
        state["dead"].add(card["id"])
        return False


def place(mode):
    """Which card, or None for the processor."""
    if CFG.get("device") == "cpu" or state["full"]:
        return None
    n = need(mode)
    c = common.pick(n)
    if not c or c["total"] < n:
        return None
    common.make_room(c, n, "voice")
    return c if works(c) else None


def package():
    """The voice package without two helpers only an older model needs: one starts a command window, the other reports to its maker."""
    import transformers.modeling_utils, transformers.masking_utils      # noqa: F401 - these look for the same names, so they come first
    no = [n for n in ("sox", "onnxruntime") if n not in sys.modules]
    sys.modules.update({n: types.ModuleType(n) for n in no})
    try:
        import qwen_tts.core.models.modeling_qwen3_tts as q
    finally:
        for n in no:
            sys.modules.pop(n, None)
    if not getattr(q, "kryo", None):
        q.kryo = q.cached_file
        q.cached_file = lambda where, name, **k: os.path.join(EAR, "config.json") if name == "speech_tokenizer/config.json" else q.kryo(where, name, **k)
    from qwen_tts import Qwen3TTSModel
    return Qwen3TTSModel


def processor():
    """How the processor counts best here, and one core stays free for the person."""
    import psutil, torch
    torch.set_num_threads(int(os.environ.get("KRYO_THREADS") or max(1, (psutil.cpu_count(logical=False) or 2) - 1)))
    try:
        if psutil.Process().nice() != psutil.IDLE_PRIORITY_CLASS:
            psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    except psutil.Error:
        pass
    fast = getattr(torch.cpu, "_is_avx512_bf16_supported", lambda: False)
    return torch.bfloat16 if CFG.get("cpu_type") == "bf16" or not CFG.get("cpu_type") and fast() else torch.float32


def load(mode):
    if state["mode"] == mode:
        return state["model"]
    drop()
    if box:
        state["card"] = place(mode)
        state.update(device=state["card"]["id"] if state["card"] else "cpu", mode=mode, model=box)
        return box
    t, Model = time.time(), package()
    import torch
    state["card"] = place(mode)
    state["device"] = "cuda:%d" % state["card"]["index"] if state["card"] else "cpu"
    m = Model.from_pretrained(MODELS[mode], device_map=state["device"], dtype=torch.bfloat16 if state["card"] else processor(), attn_implementation="sdpa")
    voice_fast.speed(m)
    state.update(model=m, mode=mode)
    log("%s ready in %.1f s on %s" % (mode, time.time() - t, "card" if state["card"] else "processor"))
    return m


def recording(ref):
    import soundfile as sf
    m = re.match(r"data:audio/[\w.+-]+;base64,(.*)", ref or "", re.S)
    if not m:
        raise ValueError("Add a voice recording first (5 to 15 seconds of clear speech).")
    try:
        data, rate = sf.read(io.BytesIO(base64.b64decode(m.group(1))), dtype="float32")
    except (RuntimeError, ValueError):
        raise ValueError("This recording can't be read. A WAV, FLAC, OGG or MP3 file works.")
    if not 1 <= len(data) / rate <= 60:
        raise ValueError("This recording is too %s. 5 to 15 seconds of clear speech work best." % ("short" if len(data) < rate else "long"))
    return (data.mean(axis=1) if data.ndim > 1 else data), rate


def full(e):
    return isinstance(e, (MemoryError, audiobox.CardFailed)) or "OutOfMemory" in type(e).__name__ or isinstance(e, RuntimeError) and "out of memory" in str(e).lower()


def longest(words):
    """A voice that doesn't find its end is stopped."""
    return min(8192, 150 + 8 * len(words))


def boxed(mode, words, lang, who, how, ref, said, seed):
    """The same as talk(), by audiobox. Silence from a card: once more the simpler way, which stays from then on."""
    import numpy as np
    load(mode)
    card, t = state["card"], time.time()
    for n in range(2):
        try:
            audio, rate = box.speak(mode, words, card, seed, longest(words), lang, who, how, ref, said)
        except audiobox.CardFailed as e:
            if card and not isinstance(e, (audiobox.CardFull, audiobox.CardOnce)):
                state.setdefault("rests", {})[card["id"]] = time.time()
            audiobox.seen["did"] = "processor" if card else audiobox.seen["did"]
            state["failed"] = str(e)
            raise
        if not card or len(audio) and float(np.abs(audio).max()) >= 0.003:
            return audio, rate, time.time() - t
        box.stop()
        if audiobox.plain(card):
            break
        audiobox.make_plain(card)
    state.setdefault("rests", {})[card["id"]] = time.time()
    audiobox.seen["did"], state["failed"] = "processor", "silent"
    raise audiobox.CardFailed("silent")


def talk(mode, words, lang, who, how, ref, said, seed):
    if box:
        return boxed(mode, words, lang, who, how, ref, said, seed)
    import torch
    m, t = load(mode), time.time()
    torch.manual_seed(seed % 2 ** 63)
    most = longest(words)
    if mode == "preset":
        wavs, rate = m.generate_custom_voice(text=words, language=lang, speaker=who, instruct=how, max_new_tokens=most)
    elif mode == "design":
        wavs, rate = m.generate_voice_design(text=words, language=lang, instruct=how, max_new_tokens=most)
    else:
        wavs, rate = m.generate_voice_clone(text=words, language=lang, ref_audio=ref, ref_text=said or None, x_vector_only_mode=not said, max_new_tokens=most)
    return wavs[0], rate, time.time() - t


class Unclear(ValueError):
    pass


def voiced(job, tongue=None):
    """One piece of speech that begins soon. The makers' sampler draws its sounds by chance; now and then the first ones are a murmur, and it goes on for seconds. Another seed is another draw. tongue: the language in which numbers are read as words, None = as written. -> sound, rate, seconds of work, seed"""
    words = voice_words.spoken(job[1], tongue)
    spent, how, seed = 0, job[4], job[7]
    for n in range(2):
        audio, rate, worked = made((job[0], words) + job[2:7] + (seed + n * 1000003,))
        spent += worked
        audio, lead, why = long.judge(audio, rate, words, how)
        if not why:
            return audio, rate, spent, seed + n * 1000003
        log("take %d is no good (%s, %.1f s before the words)" % (n + 1, why, lead))
    raise Unclear("The voice didn't come out clearly, two times. Please try again, or change the words a little.")


def made(job):
    """One take, on the card or, when that is too full, on the processor. Only inside of "with turn"."""
    try:
        return talk(*job)
    except Exception as e:
        if not full(e) or state["device"] in (None, "cpu"):
            raise
    drop()                                     # outside of "except": the failed try still held its memory there
    log("the card %s, the processor takes over" % ("failed" if box and state.get("failed") != "out of memory" else "is too full"))
    state["full"] = True
    try:
        return talk(*job)
    finally:
        state["full"] = False
        drop()                                 # only this once: the next piece looks at the card again


def place_for(folder, mode, words, seed):
    mine = None if folder else common.shelf("voices", "Voice", words, ".wav")
    if mine:
        os.remove(mine)          # the name was free a moment ago, and only one voice is made at a time
        return mine
    day = folder or os.path.join(VOICES, datetime.date.today().isoformat())
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", words)[:40].strip("-").lower() or "voice"
    return os.path.join(day, "%s_%s_%s_s%d.wav" % (time.strftime("%H%M%S"), mode, slug, seed))


def beside(path, words, seed, mode, lang):
    """The words beside the take, so that it can be kept as a voice. Without them the sound is still saved."""
    try:
        if common.filing and common.filing.inside(path):
            return common.filing.set_card(path, {"text": words, "seed": seed, "mode": mode, "language": lang})
        with open(path[:-4] + ".json", "w", encoding="utf-8") as f:
            json.dump({"text": words, "seed": seed, "mode": mode, "language": lang}, f, ensure_ascii=False)
    except OSError as e:
        log("words not saved beside the sound: %s" % type(e).__name__)


class Stopped(Exception):
    pass


def chapter(i):
    """A long text, piece by piece. Between two pieces a chat may have the card. -> like speak()"""
    import numpy as np
    j, ref = shelf.load(i)
    with one_long:
        if state["long"]:
            raise ValueError("Another long text is being made right now. Try again when it is finished.")
        state["long"] = me = {"id": i, "done": j["done"], "total": len(j["pieces"]), "stop": False}
    wav, t0, new = shelf.at(i, "sound.wav"), time.time(), not j["done"]
    try:
        if j.get("to") and j["done"] == len(j["pieces"]) and not os.path.isfile(j["to"]) and not os.path.isfile(wav):
            shelf.drop(i)                        # it was finished and put there, and the person has moved it since
            raise ValueError("This one was finished already. Its sound was put in your Voices folder.")
        if j["done"] and not (j.get("to") and os.path.isfile(j["to"])) and not (os.path.isfile(wav) and os.path.getsize(wav) >= j["size"]):
            j.update(done=0, size=0, first="", first_size=0)             # the sound so far is gone, the words are still there: from the beginning
            me["done"] = 0
        rec, said = recording(ref) if ref else None, j["said"]
        tongue = None if j.get("as_written") else voice_words.tongue(j["text"], j["lang"])
        while j["done"] < len(j["pieces"]):
            if me["stop"] or common.left():
                raise Stopped
            n, mode = j["done"], j["mode"]
            words = j["pieces"][n]
            if mode == "design" and "clone" in MODELS and j.get("first_size", 0) >= 3 * 2 * (j["rate"] or 24000):       # a described voice would come out a little different each time: its first 3 seconds or more are the recording for the rest
                if rec is None:
                    with long.patient(open, shelf.at(i, "first.wav"), "rb") as f:
                        rec, said = recording(long.as_recording(f.read())), j["first"]
                mode = "clone"
            with turn:
                try:
                    audio, rate, worked, used = voiced((mode, words.strip(), j["lang"], j["who"], None if mode == "clone" else j["how"], rec, said, j["seed"] + j.get("shift", 0)), tongue)
                except Unclear:
                    j["shift"] = j.get("shift", 0) + 1       # Go on draws anew, not the same two takes again
                    shelf.save(i, j)
                    raise Unclear("Part %d didn't come out clearly, two times. What is done is kept: click Go on to try this part again." % (n + 1))
                if not n:
                    j["used"] = used                         # the seed that is named beside the sound
            audio = np.asarray(audio, dtype="float32")
            pcm = lambda a: (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()
            if len(audio):
                pace(mode, worked * rate / len(audio))
            if not n:
                long.begin(wav, rate)
                j.update(rate=rate, size=44)
            if mode == "design":
                first, had = shelf.at(i, "first.wav"), j.get("first_size", 0)
                if not had:
                    long.begin(first, rate)
                j["first_size"] = long.append(first, pcm(audio[:rate * 50]), 44 + had) - 44
                j["first"] = (j.get("first", "") + " " + voice_words.spoken(words, tongue).strip()).strip()          # what the recording really says
            j["size"] = long.append(wav, pcm(audio) + b"\0\0" * int(rate * (long.pause(words) if n + 1 < len(j["pieces"]) else 0)), j["size"])
            j["done"] = me["done"] = n + 1
            j["work"] = j.get("work", 0) + worked
            shelf.save(i, j)                     # from here on this piece is safe
            time.sleep(0.3)                      # whoever waits for the card gets it now
        path = j.get("to") or ""
        try:
            if not (path and os.path.isfile(path)):                     # else it was moved already, only the tidying is left
                path = j["to"] = long.free_name(place_for(None, j["mode"], j["text"], j["seed"]))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                shelf.save(i, j)
                long.finish(wav, path)
            beside(path, j["text"], j.get("used", j["seed"]), j["mode"], j["lang"])
            shelf.drop(i)
        except OSError as e:                     # the sound is there and is handed over; it stays on the list, Go on tries the folder again
            log("not saved: %s" % type(e).__name__)
            path = path if path and os.path.isfile(path) else ""
        size = os.path.getsize(path or wav)
        if new and common.job_times:
            common.note("voice", common.job_times.voice("design" if j["mode"] == "design" else "preset", j["text"]), time.time() - t0)
        log("long text, %d pieces, %.0f s of speech in %.0f s" % (len(j["pieces"]), (size - 44) / 2 / j["rate"], time.time() - t0))
        with long.patient(open, path or wav, "rb") as f:
            return f.read(), path, time.time() - t0, (size - 44) / 2 / j["rate"], j.get("used", j["seed"])
    finally:
        state["long"] = None


def speak(b, folder=None):
    """-> (WAV, saved path or '', seconds it took, seconds of speech, seed)"""
    if b.get("go_on"):
        return chapter(b["go_on"])
    mode, words = b.get("mode") or "preset", b.get("text") or ""
    if mode not in SAY:
        raise ValueError("Unknown way to speak.")
    if mode not in MODELS:
        raise ValueError("%s isn't on this PC yet. Reading aloud works." % SAY[mode])
    if not words.strip():
        raise ValueError("Type what the voice should say first.")
    lang = b.get("language") if b.get("language") in LANGS else "Auto"
    how = (b.get("instruct") or "").strip() or None
    if mode == "design" and not how:
        raise ValueError("Describe the voice you want first.")
    if mode == "preset" and how and not styles():
        raise ValueError("On this PC the built-in voices have one way of speaking. For another one, make up a voice and describe how it should sound.")
    ref, said = recording(b.get("ref_audio")) if mode == "clone" else None, (b.get("ref_text") or "").strip()
    who = next((n for n, _ in SPEAKERS if n.lower() == str(b.get("speaker") or "").strip().lower().replace(" ", "_")), "Ryan")
    seed = int(b["seed"]) if str(b.get("seed") or "").isdigit() else random.randint(1, 2 ** 31 - 1)
    if len(words) > long.ONE and b.get("keep") is not False and not folder:
        if state["long"]:
            raise ValueError("Another long text is being made right now. Try again when it is finished.")
        return chapter(shelf.new({"text": words, "pieces": long.split(words), "mode": mode, "lang": lang, "how": how, "who": who, "said": said, "seed": seed, "done": 0, "size": 0, "rate": 0, "as_written": bool(b.get("as_written"))}, b.get("ref_audio") if mode == "clone" else None))
    with turn:
        t0, cold = time.time(), state["mode"] != mode
        audio, rate, worked, seed = voiced((mode, words, lang, who, how, ref, said, seed), None if b.get("as_written") else voice_words.tongue(words, lang))
        import numpy as np, soundfile as sf
        audio, buf, path = np.asarray(audio, dtype="float32"), io.BytesIO(), ""
        sf.write(buf, audio, rate, format="WAV")
        if len(audio):
            pace(mode, worked * rate / len(audio))
        if b.get("keep") is False:                 # reading aloud: no file. The last piece hands the card back, the chat model may want it
            state["reading"] = bool(b.get("more"))
            if not state["reading"] and state["device"] != "cpu":
                drop()
        else:
            state["reading"] = False
            try:
                path = place_for(folder, mode, words, seed)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                long.whole(path, buf.getvalue())
                beside(path, words, seed, mode, lang)
            except OSError as e:                   # the drive is full or gone: the person still gets the sound
                log("not saved: %s" % type(e).__name__)
                path = ""
        secs = time.time() - t0
        log("%s %.1f s of speech in %.1f s" % (mode, len(audio) / rate, secs))
        try:
            if cold or path:
                common.note("voice", common.job_times.voice("design" if mode == "design" else "preset", words), secs)
        except Exception:
            pass
        return buf.getvalue(), path, secs, len(audio) / rate, seed


TRY = {"preset": "speak", "design": "invent", "clone": "copy"}
trials.WRONG.update({"no proper speech": "no speech"})


class H(common.Door):
    def do_GET(self):
        if self.path == "/health?page":           # somebody has the voice page in front of them: stay
            state["seen"] = time.time()
        if self.path.split("?")[0] == "/health":
            return self.send(200, {"ok": True, "maker": "voice", "waiting": bool(state["waiting"]), "busy": state["busy"], "loaded": state["mode"], "progress": {k: state["long"][k] for k in ("id", "done", "total")} if state["long"] else None})
        if self.path == "/api/info":
            return self.send(200, {"speakers": SPEAKERS, "languages": LANGS, "game": False, "can": [k for k in SAY if k in MODELS], "pace": pace(), "styles": styles(), "unfinished": [x for x in shelf.list() if not state["long"] or state["long"]["id"] != x["id"]]})
        if self.path == "/":
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_voice.html"), "rb") as f:
                return self.send(200, f.read(), "text/html; charset=utf-8")
        if self.path == "/open-folder":
            day = os.path.join(VOICES, datetime.date.today().isoformat())
            mine = os.path.join(common.filing.ROOT, "Voice") if common.filing else ""
            if os.path.isdir(mine):
                os.startfile(mine)
                return self.send(200, {"ok": True})
            os.makedirs(VOICES, exist_ok=True)
            os.startfile(day if os.path.isdir(day) else VOICES)
            return self.send(200, {"ok": True})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        try:
            b = self.body()
            if self.path == "/api/free":           # a chat model needs the card: never in the middle of a sentence
                if state["device"] == "cpu":       # no card is used
                    return self.send(200, {"free": True})
                if not turn.lock.acquire(timeout=max(0.05, min(5, float(b.get("wait") or 0)))):
                    return self.send(200, {"free": False})
                try:
                    drop()
                finally:
                    turn.lock.release()
                return self.send(200, {"free": True})
            if self.path == "/api/stop":           # a long text ends after the piece it is on; what is done is kept
                if state["long"]:
                    state["long"]["stop"] = True
                return self.send(200, {"ok": True, "stopping": bool(state["long"])})
            if self.path == "/api/forget":
                if state["long"] and state["long"]["id"] == b.get("id"):
                    raise ValueError("This one is being made right now. Stop it first.")
                shelf.drop(b.get("id"))
                return self.send(200, {"ok": True})
            if self.path == "/api/small":
                p = os.path.realpath(str(b.get("path") or ""))
                if not p.lower().endswith(".wav") or not (p.startswith(os.path.realpath(VOICES) + os.sep) or common.filing and common.filing.inside(p)) or not os.path.isfile(p):
                    raise ValueError("This sound isn't there any more.")
                m = long.small(p)
                with open(m, "rb") as f:
                    return self.send(200, f.read(), "audio/mpeg", {"X-Saved-To": urllib.parse.quote(m)})
            if self.path != "/api/speak":
                return self.send(404, {"error": "not found"})
            wav, path, secs, lasts, seed = speak(b)
            self.send(200, wav, "audio/wav", {"X-Saved-To": urllib.parse.quote(path), "X-Seconds": "%.1f" % secs, "X-Audio-Seconds": "%.1f" % lasts, "X-Voice-Seed": str(seed)})
        except Stopped:
            self.send(409, {"error": "Stopped. What is done is kept: you can go on later.", "stopped": True})
        except ValueError as e:
            log("not possible at %s" % traceback.extract_tb(e.__traceback__)[-1].name)
            mine = traceback.extract_tb(e.__traceback__)[-1].filename in (__file__, long.__file__)
            self.send(400 if mine else 500, {"error": str(e) if mine else "The voice could not be made."})
        except Exception as e:
            log("ERROR %s at %s" % (type(e).__name__, traceback.extract_tb(e.__traceback__)[-1].name))
            if full(e):
                with turn.lock:
                    drop()
            self.send(500, {"error": "There wasn't enough memory for the voice. Close other programs and try again." if full(e) and not (isinstance(e, audiobox.CardFailed) and not isinstance(e, audiobox.CardFull)) else "The drive is full. Make some room, then try again." if getattr(e, "errno", 0) == 28 else "The voice could not be made."})


def idle():
    while True:
        time.sleep(5)
        quiet = time.time() - state["last"]
        if state["busy"] or state["waiting"] or state["long"]:
            continue
        if min(quiet, time.time() - state["seen"]) > LEAVE:
            if box:
                box.stop()
            os._exit(0)
        if state["model"] is not None and quiet > (60 if state["reading"] else REST) and turn.lock.acquire(blocking=False):
            try:
                drop()
            finally:
                turn.lock.release()


def once(out, modes):
    """Each way speaks one sentence; there has to be sound, not silence and not noise without end."""
    import numpy as np, soundfile as sf
    folder, said, first = os.path.dirname(out), "Hello, this is a short test.", None
    for mode in modes:
        b = {"mode": mode, "text": said, "seed": "11", "language": "English"}
        if mode == "design":
            b["instruct"] = "a calm, deep voice"
        if mode == "clone":
            b.update(ref_audio="data:audio/wav;base64," + base64.b64encode(first).decode(), ref_text=said)
        t, error, wrong = trials.Trial(TRY[mode]) if box else None, "stopped", ""      # nobody has measured these cards here before: card, times and what went wrong, for the problem report
        try:
            if t:
                t.card = common.pick(need(mode))
            wav, path, secs, lasts, _ = speak(b, folder)
            first = first or wav
            a, rate = sf.read(io.BytesIO(wav), dtype="float32")
            loud = float(np.sqrt(np.mean(a ** 2)))
            if t:
                t.part("first", secs)
                t.part("sound", lasts)
            error, wrong = None, "" if 0.8 < lasts < 15 and loud >= 0.005 else "no proper speech"
        except Exception as e:
            error = e
            raise
        finally:
            if t:
                t.done(error, types.SimpleNamespace(trouble=state.get("failed") or "", kept=False), wrong)
        print(json.dumps({"mode": mode, "seconds": round(secs, 1), "speech": round(lasts, 2), "loudness": round(loud, 4), "on": state["device"]}), flush=True)
        if not 0.8 < lasts < 15 or loud < 0.005:
            sys.exit("no proper speech")
    with open(out, "wb") as f:
        f.write(first)


if __name__ == "__main__":
    if "--once" in sys.argv:
        i = sys.argv.index("--once")
        once(sys.argv[i + 1], sys.argv[i + 2:])
        sys.stdout.flush()
        os._exit(0)
    srv = common.door("voice", H)                  # a second start ends here
    common.remember("voice")
    if box:
        audiobox.clean(common.WORK, recording=True)
    threading.Thread(target=idle, daemon=True).start()
    srv.serve_forever()
