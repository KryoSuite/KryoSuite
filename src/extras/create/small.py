# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# small.py - for makers that are one small program of their own (a .exe with a door on this PC only) and use an AMD or Intel card through Vulkan. Standard library only.
#   with small.Program(cfg, exe, args, card, "song maker") as p:  p.ask("/x", {...})        the program ends with the block, and also when whoever started it is ended
#   What the program writes can hold the person's words. It is read, looked through for the kind of an error and thrown away: never kept, never in a file.
import collections, ctypes, json, os, re, socket, subprocess, sys, threading, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import box  # noqa: E402

KINDS = (("memory", r"OutOf(Device|Host|Pool)Memory|out of memory|failed to allocate|alloc\w* .*fail|unable to allocate|bad_?alloc"),
         ("card lost", r"DeviceLost|device lost"),
         ("no card", r"no (usable |vulkan )?devices? found|--device \S+ not found|no backend available"),
         ("shader", r"createComputePipeline|shader|pipeline creation"),
         ("model file", r"cannot open|failed to (open|read|load)|no GGUF|not found in registry|load failed"))


class Trouble(RuntimeError):
    """kind = one of the words above, "start" or "stopped". Nothing the program wrote is in it."""
    def __init__(self, kind, what):
        super().__init__({"memory": "out of memory", "too slow": "It took too long and was stopped.", "start": "The %s could not start." % what, "stopped": "The %s stopped in the middle." % what}.get(kind, "The %s had an error (%s)." % (what, kind)))
        self.kind = kind


# ---------------- which card
def helpers(cfg):
    """The app's own helpers, when this runs beside it: which cards there are, and the ports."""
    try:
        import places
        return
    except ImportError:
        pass
    for d in (os.path.join(cfg.get("app") or "", "home"), cfg.get("app") or ""):
        if os.path.isfile(os.path.join(d, "places.py")):
            sys.path.append(d)
            return


def card(cfg):
    """{"name", "total", "free" in MB, "device": the program's name for it or None = the only card there is, "app": the app's name for it}, or None = on the processor.
    A card is only taken when it is certain which one it is: the program's own choice could be another one."""
    if cfg.get("cpu"):
        return None
    helpers(cfg)
    try:
        import anycard
        every = anycard.measured()
        c = max((c for c in every if c["maker"] == cfg.get("maker") and (cfg.get("card") or "") in c["name"]), key=lambda c: (c["total"], c["total"] - c["used"]))
        name = {at: d for d, at in anycard.pairs().items()}.get(c["at"])
    except Exception:
        return None
    device = cfg.get("device") or (name if re.fullmatch(r"Vulkan\d+", name or "") else None)
    if not device and len(every) > 1:
        return None
    return {"name": anycard.plain(c["name"]), "at": c["at"], "total": c["total"], "free": c["total"] - c["used"], "app": name, "device": device}


def seen(maker):
    """[{at, used, app}] - the cards of this maker as Windows sees them, [] = not known"""
    try:
        import anycard
        called = {at: d for d, at in anycard.pairs().items()}
        return [{"at": c["at"], "used": c["used"], "app": called.get(c["at"])} for c in anycard.measured() if c["maker"] == maker]
    except Exception:
        return []


def free(c):
    """MB free on this card right now, None = not known"""
    try:
        import anycard
        return next(x["total"] - x["used"] for x in anycard.measured() if x["at"] == c["at"])
    except Exception:
        return None


def _http(method, url, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    with box._open(urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"} if data else {}), timeout=timeout) as r:
        return r.read()


WAIT = 600


def make_room(c, need, who):
    """Asks the app for the card. The chat model steps aside only when there is no room as things are; it comes back with the next question."""
    if not c or not c["at"]:
        return
    try:
        import places
        app, engine = ("http://127.0.0.1:%d" % places.port(n) for n in ("app", "engine"))
    except Exception:
        return
    try:
        end = time.time() + WAIT
        while c["app"] and json.loads(_http("POST", app + "/api/card", {"card": c["app"], "who": who}, 90)).get("ok") is False:
            if time.time() > end:
                return                       # still busy: nobody's answer is cut off. The maker tries with the room there is
            time.sleep(0.5)
    except Exception:
        pass
    if (free(c) or need) >= need:
        return
    done = False
    try:
        for m in json.loads(_http("GET", engine + "/models", timeout=5)).get("data", []):
            if (m.get("status") or {}).get("value") in ("loaded", "loading"):
                _http("POST", engine + "/models/unload", {"model": m["id"]})
                done = True
    except Exception:
        pass
    for _ in range(40 if done else 0):           # the driver takes a moment
        if (free(c) or need) >= need:
            break
        time.sleep(0.25)


# ---------------- the program
class _Limits(ctypes.Structure):
    _fields_ = [("t", ctypes.c_longlong * 2), ("flags", ctypes.c_uint32), ("sizes", ctypes.c_size_t * 2), ("n", ctypes.c_uint32), ("affinity", ctypes.c_size_t), ("prio", ctypes.c_uint32), ("sched", ctypes.c_uint32),
                ("io", ctypes.c_ulonglong * 6), ("mem", ctypes.c_size_t * 4)]


def _tied(proc):
    """Windows ends this program when we end, however that happens. -> what holds it"""
    k = ctypes.WinDLL("kernel32")
    k.CreateJobObjectW.restype = ctypes.c_void_p
    job, lim = k.CreateJobObjectW(None, None), _Limits(flags=0x2000)
    k.SetInformationJobObject(ctypes.c_void_p(job), 9, ctypes.byref(lim), ctypes.sizeof(lim))
    if not job or not k.AssignProcessToJobObject(ctypes.c_void_p(job), ctypes.c_void_p(int(proc._handle))):
        if job:
            k.CloseHandle(ctypes.c_void_p(job))
        return None
    return job


class Program:
    def __init__(self, cfg, cmd, ready="/health", what="maker", port=0):
        self.cfg, self.cmd, self.ready, self.what, self.port = cfg, cmd, ready, what, port
        self.proc = self.job = None
        self.lines = collections.deque(maxlen=400)

    def _read(self):
        for b in iter(self.proc.stdout.readline, b""):
            self.lines.append(b[:2000].decode("utf-8", "replace"))

    def __enter__(self):
        try:
            if not self.port:
                with socket.socket() as s:
                    s.bind(("127.0.0.1", 0))
                    self.port = s.getsockname()[1]
            self.url = "http://127.0.0.1:%d" % self.port
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "GGML_", "VK_", "ACE_"))}
            own = [os.path.dirname(self.cmd[0])] + [d for d in (self.cfg.get("vc"), os.path.join(self.cfg.get("torch") or "", "python")) if d]          # Microsoft's runtime files that came with KryoSuite
            env["PATH"] = os.pathsep.join([os.path.normpath(d) for d in own] + [env.get("PATH", "")])
            self.proc = subprocess.Popen(self.cmd + ["--host", "127.0.0.1", "--port", str(self.port)], env=env, cwd=box.work(self.cfg), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         creationflags=box.NOWIN | int(self.cfg.get("priority", 0)))
            self.job = _tied(self.proc)
            self.reader = threading.Thread(target=self._read, daemon=True)
            self.reader.start()
            if not self.job:
                self.alive("start")
                raise Trouble("start", self.what)            # it could stay behind: rather not at all
            end = time.time() + 300
            while time.time() < end:
                try:
                    _http("GET", self.url + self.ready, timeout=3)
                    return self
                except OSError:
                    self.alive("start")
                    time.sleep(0.2)
            raise Trouble("start", self.what)
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *a):
        if self.proc:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(20)
            self.reader.join(5) if hasattr(self, "reader") else None
            self.proc.stdout.close()
        if self.job:
            ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(self.job))
            self.job = None
        self.lines.clear()

    def kind(self, otherwise):
        text = "\n".join(list(self.lines)[-60:])
        return next((k for k, r in KINDS if re.search(r, text, re.I)), otherwise)

    def alive(self, where="stopped"):
        if self.proc.poll() is not None:
            self.reader.join(5)
            raise Trouble(self.kind(where), self.what)

    def ask(self, method, path, body=None, timeout=120):
        try:
            return _http(method, self.url + path, body, timeout)
        except urllib.error.HTTPError as e:
            e.close()
            raise Trouble("refused %d" % e.code, self.what)          # its answer could repeat the words
        except OSError:
            time.sleep(0.5)
            self.alive()
            raise Trouble("no answer", self.what)


# ---------------- what the first try found out, for "Copy problem report" (the app's report.py checks every value once more before it shows it)
class _Ram(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "ptotal", "pfree", "vtotal", "vfree", "ext")]


def ram():
    r = _Ram()
    r.size = ctypes.sizeof(r)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(r))
    return r.total >> 20, r.free >> 20


class Note:
    """One try: numbers, the card's name and the kind of an error only, never words, files, folders or an error's text. Same file and form as makers\\trials.py."""
    def __init__(self, cfg, what, c):
        self.cfg, self.c, self.t0, self.end, self.low, self.least = cfg, c if c and c["total"] else None, time.time(), threading.Event(), ram()[1], None
        self.row = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "what": what, "maker": cfg.get("maker") or "", "family": cfg.get("family") or "", "look": "", "on": "card" if c else "processor"}
        self.watcher = threading.Thread(target=self._watch, daemon=True)
        self.watcher.start()

    def _watch(self):
        while True:
            self.low = min(self.low, ram()[1])
            n = free(self.c) if self.c else None
            self.least = n if self.least is None else min(self.least, n if n is not None else self.least)
            if self.end.wait(1):
                return

    def done(self, error=None):
        self.end.set()
        self.watcher.join(5)
        self.row.update(ok=error is None, secs={"first": round(time.time() - self.t0, 1)}, kind=getattr(error, "kind", "other") if error else "", ram=ram()[0], ram_low=self.low)
        if self.c:
            self.row.update(card=self.c["name"], card_mb=self.c["total"], card_low=self.c["free"] if self.least is None else self.least)
        try:
            try:
                import places
                p = os.path.join(places.get("data"), "makers", "tries.jsonl")
            except Exception:
                p = os.path.join(box.work(self.cfg), "tries.jsonl")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            had = []
            if os.path.exists(p):
                with open(p, encoding="utf-8", errors="replace") as f:
                    had = f.read().splitlines()[-19:]
            with open(p + ".new", "w", encoding="utf-8") as f:
                f.write("\n".join(had + [json.dumps(self.row)]) + "\n")
            os.replace(p + ".new", p)
        except OSError:
            pass
