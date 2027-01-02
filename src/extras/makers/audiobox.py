# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# audiobox.py - voices and sounds on AMD and Intel cards: a small ready program (audio.cpp, Apache 2.0) works through Vulkan, which every card's driver brings along. Used by voice_gateway.py and sound\moss_box.py.
#   maker.json: "box": folder of the program, "brand": "amd" | "intel" ("" = any card), "models": {"preset": file.gguf, ...}
#   The program runs as our child, hidden, on 127.0.0.1 only, and ends with us. It gets the words in a request, never on its command line, and writes no log.
#   A card that gives silence is asked once more the simpler way (some older Radeons need that); a card that fails is left alone and the processor does it.
import base64, collections, ctypes, io, json, os, re, socket, subprocess, threading, time, urllib.error, wave
import common
from common import CFG, log

HOME = os.path.normpath(CFG["box"]) if CFG.get("box") else ""
TASKS = {"preset": "tts", "design": "vdes", "clone": "clon"}
BRANDS = {"amd": r"\b(amd|ati|radeon)\b", "intel": r"\b(intel|arc)\b"}
MEMORY = r"out of (device |host |video )?memory|outof(device|host)memory|failed to allocate|unable to allocate|allocation failed|not enough (free )?memory|bad.?alloc"
PLAIN = os.path.join(common.WORK, "card-plain.txt")        # names of cards that need the simpler way
SWITCH = "GGML_VK_DISABLE_INTEGER_DOT_PRODUCT"
seen = {"cards": None, "trouble": "not asked", "did": ""}


class CardFailed(RuntimeError):
    """The card, its driver or the program on it gave up. Not the person's fault: the processor can do it."""


class CardFull(CardFailed):
    pass


class CardOnce(CardFailed):
    """This one job didn't work on the card; the next one may."""


def program(name):
    return [os.path.join(HOME, name + ".exe")]


# ---------------- which cards
def _env(plain=False):
    e = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "GGML_", "VK_"))}
    return dict(e, **{SWITCH: "1"}) if plain else e


def _ask():
    """The program's own list of cards. Runs by itself, so a driver problem never takes a maker down."""
    try:
        r = subprocess.run(program("audiocpp_cli") + ["--list-devices", "--json"], cwd=HOME, env=_env(), stdin=subprocess.DEVNULL, capture_output=True, timeout=120, creationflags=common.NOWIN)
        d = json.loads(r.stdout.decode("utf-8", "replace"))["devices"]
    except subprocess.TimeoutExpired:
        seen["trouble"] = "no answer"
        return []
    except (OSError, ValueError, KeyError, TypeError):
        seen["trouble"] = "ended"
        return []
    out, made = [], {}
    try:
        made = {tuple(c["at"]): c["maker"] for c in common.anycard.cards()}          # a driver may call its card anything
    except Exception:
        pass
    for x in d:
        m, at = x.get("memory") or {}, re.match(r"[0-9a-fA-F]+:([0-9a-fA-F]+):([0-9a-fA-F]+)\.(\d+)", str(x.get("pci_bus_id") or ""))
        at = (int(at[1], 16), int(at[2], 16), int(at[3])) if at else None
        mine = made[at] == CFG["brand"] if CFG.get("brand") and at in made and made[at] else re.search(BRANDS.get(CFG.get("brand"), ""), str(x.get("description")), re.I)
        if x.get("backend") == "vulkan" and not re.search("cpu|igpu|integrated|accel", str(x.get("type")), re.I) and int(m.get("total_bytes") or 0) >> 20 >= 2048 and mine:
            out.append({"index": int(x["index"]), "id": str(x.get("pci_bus_id") or "Vulkan%s" % x["index"]), "name": str(x.get("description") or x.get("name") or "graphics card"), "total": int(m["total_bytes"]) >> 20, "left": int(m.get("free_bytes") or m["total_bytes"]) >> 20, "at": at})
    seen["trouble"] = "" if out else "no card"
    return out


def cards():
    """Like common.cards(). What is in use comes from Windows' own counters, the same as in the app."""
    if not seen["cards"]:
        seen["cards"] = _ask()
    now, called = {}, {}
    try:
        now = {tuple(c["at"]): c for c in common.anycard.measured()}
        same = [c for c in now.values() if c["maker"] == CFG.get("brand")]
        if len(same) == len(seen["cards"]) == 1 and seen["cards"][0]["at"] is None:         # the program didn't say where its card sits, but there is only one
            seen["cards"][0]["at"] = tuple(same[0]["at"])
        called = {tuple(at): d for d, at in common.anycard.pairs().items()}
    except Exception:
        pass
    out = []
    for c in seen["cards"]:
        m = now.get(c["at"])
        out.append({"index": c["index"], "id": c["id"], "name": c["name"], "total": c["total"], "free": max(0, c["total"] - m["used"]) if m else c["left"], "app": called.get(c["at"])})
    return out


def trouble():
    """For the problem report: one of the words report.py knows."""
    return seen["did"] or seen["trouble"]


if HOME:                       # pick(), make_room() and the tries in common.py and trials.py use these from now on
    common.AMD, common.cards, common.amd_trouble = True, cards, trouble


def plain(card):
    try:
        with open(PLAIN, encoding="utf-8") as f:
            return any(n == card["name"] and time.time() - float(t or 0) < 30 * 86400 for n, _, t in (x.partition("\t") for x in f.read().splitlines()))      # looked at anew once a month: a new driver may do it right
    except (OSError, TypeError, ValueError):
        return False


def make_plain(card):
    log("the card gave silence: from now on the simpler way")
    seen["did"] = "plain"
    try:
        with open(PLAIN, "a", encoding="utf-8") as f:
            f.write("%s\t%d\n" % (card["name"], time.time()))
    except OSError:
        pass


# ---------------- a child that ends with us
_k = ctypes.WinDLL("kernel32", use_last_error=True)
_k.CreateJobObjectW.restype = _k.OpenProcess.restype = ctypes.c_void_p


class _Limits(ctypes.Structure):
    _fields_ = [("a", ctypes.c_longlong * 2), ("flags", ctypes.c_uint32), ("b", ctypes.c_size_t * 2), ("n", ctypes.c_uint32), ("c", ctypes.c_size_t), ("d", ctypes.c_uint32 * 2), ("io", ctypes.c_ulonglong * 6), ("e", ctypes.c_size_t * 4)]


def _with_us(p):
    """Windows ends the program when we are gone, however that happens."""
    global _job
    if not globals().get("_job"):
        _job = _k.CreateJobObjectW(None, None)
        x = _Limits()
        x.flags = 0x2000                                    # KILL_ON_JOB_CLOSE
        _k.SetInformationJobObject(ctypes.c_void_p(_job), 9, ctypes.byref(x), ctypes.sizeof(x))
    if not _k.AssignProcessToJobObject(ctypes.c_void_p(_job), ctypes.c_void_p(int(p._handle))) and p.poll() is None:
        p.kill()                                            # it could outlive us
        p.wait(20)
        raise CardFailed("start: OSError")


def _start(args, card):
    p = subprocess.Popen(args, cwd=HOME, env=_env(plain(card)), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=common.NOWIN | (0x40 if os.environ.get("KRYO_IDLE") else 0x4000))
    _with_us(p)
    p.said = collections.deque(maxlen=60)                   # only looked through for "no memory", never kept or shown

    def read():
        for line in p.stderr:
            p.said.append(line[:400])
    p.reader = threading.Thread(target=read, daemon=True)
    p.reader.start()
    return p


def clean(folder, recording=False):
    """What a hard end in the middle left behind: the words of a sound, and for the voice maker, which runs only once, a person's recording."""
    try:
        names = os.listdir(folder)
    except OSError:
        return
    old = [os.path.join(folder, "recording.tmp.wav")] if recording else []
    for n in names:
        m = re.fullmatch(r"job-sound-(\d+)", n)
        if m and (int(m[1]) == os.getpid() or not _alive(int(m[1]))):
            old += [os.path.join(folder, n, x) for x in ("ask.json", "sound.wav")] + [os.path.join(folder, n)]
    for p in old:
        try:
            (os.rmdir if os.path.isdir(p) else os.remove)(p)        # a folder only when it is empty
        except OSError:
            pass


def _alive(pid):
    h, code = _k.OpenProcess(0x1000, False, pid), ctypes.c_uint32(0)
    if not h:
        return False
    _k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    _k.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259


def _no_memory(p, text=""):
    p.reader.join(1 if p.poll() is not None else 0)
    return bool(re.search(MEMORY, text + " " + b" ".join(list(p.said)).decode("utf-8", "replace"), re.I))


def threads():
    if os.environ.get("KRYO_THREADS"):
        return int(os.environ["KRYO_THREADS"])
    return max(1, (os.cpu_count() or 4) // 2 - 1)           # one core stays free for the person


# ---------------- the program with voices, kept while a text is being read
class Box:
    def __init__(self, models):
        self.models, self.p, self.port, self.card = models, None, 0, None

    def stop(self):
        """Ends the program: the card is really free then."""
        p, self.p = self.p, None
        if p and p.poll() is None:
            p.kill()
            p.wait(20)

    def start(self, card):
        """card = one of cards(), or None for the processor"""
        if self.p and self.p.poll() is None and (self.card or {}).get("id") == (card or {}).get("id"):
            return
        self.stop()
        self.card = card
        with socket.socket() as s:
            s.bind(("127.0.0.1", int(os.environ.get("KRYO_BOX_PORT") or 0)))
            self.port = s.getsockname()[1]
        c = {"host": "127.0.0.1", "port": self.port, "backend": "vulkan" if card else "cpu", "threads": threads(), "lazy_load": True, "max_loaded_models": 1, "log_request_body": False, "busy_timeout_ms": 0,
             "models": [{"id": k, "family": "qwen3_tts", "path": v.replace("\\", "/"), "task": TASKS[k], "mode": "offline"} for k, v in self.models.items() if k in TASKS]}
        if card:
            c["device"] = card["index"]
        f = os.path.join(common.WORK, "box.json")
        with open(f, "w", encoding="utf-8") as o:
            json.dump(c, o, ensure_ascii=False)
        self.p = _start(program("audiocpp_server") + ["--config", f, "--no-ui"], card)
        end = time.time() + 180
        while time.time() < end and self.p.poll() is None:
            try:
                common.http("GET", "http://127.0.0.1:%d/health" % self.port, timeout=3)
                return
            except OSError:
                time.sleep(0.1)
        self.stop()
        raise CardFailed("start: no answer")

    def speak(self, mode, words, card, seed, most, language=None, who=None, how=None, ref=None, said=None):
        """-> (sound, rate). ref = (samples, rate) of a recording."""
        self.start(card)
        o = {"max_tokens": most}
        if mode == "preset":
            o["voice_id"] = who.lower()
        if how:
            o["instruct"] = how
        b, tmp = {"model": mode, "input": words, "seed": seed % 2 ** 32, "options": o}, None
        if language and language != "Auto":
            b["language"] = language
        try:
            if mode == "clone":
                wav = pcm16(*ref)
                if len(wav) < 5 << 20:
                    b["voice_ref"] = {"type": "base64", "data": base64.b64encode(wav).decode()}
                else:                                       # too long for a request: a file for this moment
                    tmp = os.path.join(common.WORK, "recording.tmp.wav")
                    with open(tmp, "wb") as f:
                        f.write(wav)
                    b["voice_ref"] = {"type": "path", "path": tmp.replace("\\", "/")}
                if said:
                    b["reference_text"] = said
                else:
                    o.update(x_vector_only_mode=True, text_conditioning_mode="incremental")        # as the makers' own package does it
            return read_wav(self._post("/v1/audio/speech", b, patience(card, 120, most * 0.5)))
        finally:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)

    def _post(self, path, b, wait):
        p = self.p
        try:
            return common.http("POST", "http://127.0.0.1:%d%s" % (self.port, path), b, timeout=wait)
        except urllib.error.HTTPError as e:
            t = e.read().decode("utf-8", "replace")
            if _no_memory(p, t):
                self.stop()
                raise CardFull("out of memory") from None
            log("the program said %d" % e.code)
            if self.card:
                self.stop()
                raise (CardFailed if e.code >= 500 else CardOnce)("stopped: RuntimeError") from None
            raise RuntimeError("the program said %d" % e.code) from None
        except OSError as e:                                # it went away in the middle, or never answered
            full = _no_memory(p)
            self.stop()
            log("the program ended in the middle (%s)" % type(e).__name__)
            raise (CardFull("out of memory") if full else CardFailed("stopped: OSError")) from None


def patience(card, start, work):
    """Seconds until a program that says nothing counts as hung. Far more than any PC needs: it only has to end some day."""
    if os.environ.get("KRYO_PATIENCE"):
        return float(os.environ["KRYO_PATIENCE"])
    return start + work if card else 5 * start + 12 * work


def pcm16(a, rate):
    import numpy as np
    o = io.BytesIO()
    with wave.open(o, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate))
        w.writeframes((np.clip(np.asarray(a, dtype="float32"), -1, 1) * 32767).astype("<i2").tobytes())
    return o.getvalue()


def read_wav(b):
    """WAV with whole numbers or decimals -> (one channel of samples from -1 to 1, rate)"""
    import numpy as np
    import soundfile as sf
    try:
        a, rate = sf.read(io.BytesIO(b), dtype="float32")
    except RuntimeError:
        raise CardOnce("stopped: ValueError") from None      # an answer, but no sound
    a = a.mean(axis=1) if a.ndim > 1 else a
    if not np.isfinite(a).all():
        raise CardFailed("stopped: ValueError")             # numbers that are none: the card miscounted
    return a, rate


# ---------------- one sound, one start of the program
def sound(model, words, seconds, seed, steps, cfg, card, folder):
    """-> (sound, rate), decimals and all: quiet sounds are made louder afterwards. The words lie in a file only for the job."""
    ask, out = os.path.join(folder, "ask.json"), os.path.join(folder, "sound.wav")
    try:
        with open(ask, "w", encoding="utf-8") as f:
            json.dump({"requests": [{"id": "sound", "text": words, "options": {"duration_sec": round(float(seconds), 1), "num_steps": int(steps), "guidance_scale": float(cfg), "seed": int(seed) % 2 ** 32}}]}, f, ensure_ascii=False)
        a = program("audiocpp_cli") + ["--task", "gen", "--family", "moss_soundeffect", "--model", model, "--backend", "vulkan" if card else "cpu", "--threads", str(threads()), "--request-sequence", ask, "--out-dir", folder, "--out-format", "float32"]
        p = _start(a + (["--device", str(card["index"])] if card else []), card)
        try:
            code = p.wait(patience(card, 300, steps * 20))
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(20)
            log("the sound program hung")
            raise CardFailed("stopped: OSError") from None
        made = [f for f in os.listdir(folder) if f.endswith(".wav")]
        if not os.path.isfile(out) and len(made) == 1:      # called something else
            os.replace(os.path.join(folder, made[0]), out)
        if code or not os.path.isfile(out):
            if _no_memory(p):
                raise CardFull("out of memory")
            if re.search(r"(token|text|prompt)[^\n]{0,60}(512|too (many|long)|exceed)", b" ".join(list(p.said)).decode("utf-8", "replace"), re.I):
                raise ValueError("Your words are too long for the sound maker: it reads about 380 words. Nothing was cut or made.")
            log("the sound program ended with %s" % code)
            raise CardFailed("stopped: RuntimeError")
        with open(out, "rb") as f:
            return read_wav(f.read())
    finally:
        for f in (ask, out):
            if os.path.exists(f):
                os.remove(f)
