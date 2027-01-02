# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# box.py - what the song, sound, 3D and video makers share: their settings, the cards, and a private ComfyUI for one job. Standard library only. Talks to this PC only.
#   Used by songs, sounds, 3D and video. It takes no lock: the caller does (the app for the Create page, common.Turn for a maker with a door).
#   Settings: "Add features" writes a maker.json for each feature. KRYO_MAKER names one (the test after adding); otherwise all added features whose "make" is this kind.
import ctypes, json, os, re, shutil, socket, subprocess, sys, time, urllib.error, urllib.parse, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
START = os.path.join(os.path.dirname(HERE), "makers", "start.py")
BLANK = os.path.join(os.path.dirname(HERE), "makers", "blank")
NOWIN = 0x08000000
_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open      # never through a proxy: everything is on this PC


class OutOfMemory(RuntimeError):
    kind = "memory"


class Stopped(RuntimeError):
    def __init__(self, text, kind):
        super().__init__(text)
        self.kind = kind             # for the problem report


def _read(p):
    with open(p, encoding="utf-8-sig") as f:
        return dict(json.load(f), file=os.path.abspath(p))


def rows(kind):
    """The settings of every added feature of this kind."""
    if os.environ.get("KRYO_MAKER"):
        return [_read(os.environ["KRYO_MAKER"])]
    else:
        try:
            app = os.path.join(os.path.dirname(os.path.dirname(HERE)), "app", "home")      # started by the app as a program of its own: then the app's folder isn't on the path
            if app not in sys.path and os.path.isfile(os.path.join(app, "places.py")):
                sys.path.append(app)
            import places
            at = [f["maker"] for f in (places.get("features") or {}).values() if isinstance(f, dict) and f.get("make") == kind and f.get("maker")]
            return [_read(p) for p in at if os.path.isfile(p)]
        except ImportError:
            return []


def config(kind):
    """The settings of this kind of maker, {} when it isn't added. Several features of one kind (two song makers) share the first one's program and put their models together. One with a small program of its own (small.py) isn't mixed in."""
    found = [r for r in rows(kind) if not r.get("program")]
    if not found:
        return {}
    found.sort(key=lambda r: not r.get("maker"))          # one that uses this PC's AMD card goes before one that only knows the processor, whichever was added first
    out = dict(found[0], models={})
    for r in found:
        for k, dirs in (r.get("models") or {}).items():
            out["models"].setdefault(k, []).extend(os.path.normpath(d) for d in dirs if os.path.normpath(d) not in out["models"].get(k, []))
    return out


def model(cfg, name):
    """Where a model file is, or None. name may have folders in front (loras/x)."""
    return next((p for ds in (cfg.get("models") or {}).values() for d in ds for p in [os.path.join(d, os.path.basename(name))] if os.path.isfile(p)), None)


def python(cfg):
    return os.path.join(os.path.normpath(cfg["torch"]), "python", "python.exe")


def work(cfg, *more):
    p = os.path.join(os.path.normpath(cfg["work"]), *more)
    os.makedirs(p, exist_ok=True)
    return p


# ---------------- graphics cards
LEAVE = int(os.environ.get("KRYO_LEAVE_GB") or 0)


AMD = {"cards": [], "trouble": "not asked"}


def plain_env():
    """This program's settings without a choice of cards somebody made for other programs: with it, the numbers of the cards would mean others."""
    return {k: v for k, v in os.environ.items() if k.upper() not in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "GPU_DEVICE_ORDINAL")}


def amd_cards(cfg):
    """The same for AMD: its own part says which cards it can use, Windows how full they are. Only the kind of card the part was made for counts."""
    import small
    small.helpers(cfg)
    if not AMD["cards"]:
        try:
            env = {k: v for k, v in plain_env().items() if not k.upper().startswith("PYTHON")}
            r = subprocess.run([python(cfg), "-X", "utf8", START, cfg["file"], "look_amd.py"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, creationflags=NOWIN, env=env)
            d = json.loads(next(l for l in r.stdout.splitlines() if l.startswith("CARDS "))[6:])
            mine = [c for c in d["cards"] if c["family"] == cfg.get("family")]
            AMD.update(cards=mine, trouble=d["trouble"] or ("" if mine else "other card" if d["cards"] else "no card"))
        except StopIteration:
            AMD.update(trouble="ended")
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            AMD.update(trouble="no answer")
    now = small.seen("amd")
    out = []
    for c in AMD["cards"]:
        m = next((x for x in now if x["at"][0] == c["bus"]), now[0] if len(now) == 1 else None)
        out.append({"index": c["index"], "id": str(c["index"]), "name": c["name"], "total": c["total"], "free": max(0, c["total"] - m["used"]) if m else c["total"], "at": m and m["at"], "app": m and m["app"]})
    return out


def cards(cfg=None):
    """[{index, id, name, total, free}] in MB, asked from the driver. [] = no card this maker can use."""
    if (cfg or {}).get("maker") == "amd":
        return amd_cards(cfg)
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.total,memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20, creationflags=NOWIN)
        rows = [[x.strip() for x in l.split(",")] for l in r.stdout.splitlines() if l.count(",") == 4]
        only, leave = os.environ.get("KRYO_CARD"), LEAVE * 1024          # for measuring: this card and no other; this much of it stays unused
        return [{"index": int(a), "id": b, "name": n, "total": int(c) - leave, "free": max(0, int(d) - leave)} for a, b, n, c, d in rows if c.isdigit() and d.isdigit() and only in (None, "", b)]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def pick(cfg, need, prefer=None):
    """The cards to try, best first: the wanted one, the smallest with room, then the others by free memory. [None] = no card: on the processor."""
    if cfg.get("cpu"):
        return [None]
    every = cards(cfg) if cfg.get("maker") == "amd" else cards(); rows = [c for c in every if not cfg.get("card") or c["id"] == cfg["card"]] or every      # the wanted card has dropped out: another one does it
    rows.sort(key=lambda c: (c["free"] < need, not (prefer and prefer in c["name"]), c["total"] if c["free"] >= need else -c["free"]))
    return rows or [None]


def turn():
    """Only for the try after adding: waits for the other makers, with the one lock they all share. A job of the Create page must not take it: the app has looked already, and the video maker holds it while it asks for a sound."""
    sys.path.insert(0, os.path.dirname(START))
    try:
        import common
    finally:
        sys.path.remove(os.path.dirname(START))
    return common.Turn({"busy": False, "waiting": 0, "last": 0})


# ---------------- a ComfyUI of our own for one job
STILL = lambda: None          # a maker with a door puts its look for Stop here; it raises when nobody waits for the job any more


class Engine:
    """with Engine(cfg, card) as e: e.run(job) -> {step: [(name, bytes)]}. Closed afterwards, so the card is really free again. Keeps no words, pictures or sounds."""
    def __init__(self, cfg, card, nodes=None, what="maker"):
        self.cfg, self.card, self.nodes, self.what, self.proc, self.url = cfg, card, nodes, what, None, None
        self.tidy()
        self.dir = work(cfg, "job-%d-%s" % (os.getpid(), uuid.uuid4().hex[:8]))

    def tidy(self):
        """What a job left behind that was ended in the middle (its program is gone)."""
        k = ctypes.WinDLL("kernel32")
        k.OpenProcess.restype = ctypes.c_void_p
        for d in os.listdir(work(self.cfg)):
            m = re.fullmatch(r"job-(\d+)-[0-9a-f]{8}", d)
            if m:
                h, code = k.OpenProcess(0x1000, False, int(m[1])), ctypes.c_uint32(0)
                if h:
                    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
                    k.CloseHandle(ctypes.c_void_p(h))
                if code.value != 259:
                    shutil.rmtree(os.path.join(work(self.cfg), d), ignore_errors=True)

    def __enter__(self):
        try:
            self.start()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *a):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(20)
        shutil.rmtree(self.dir, ignore_errors=True)

    def http(self, path, body=None, timeout=60):
        data = json.dumps(body).encode() if body is not None else None
        with _open(urllib.request.Request(self.url + path, data=data, headers={"Content-Type": "application/json"} if data else {}), timeout=timeout) as r:
            return r.read()

    def up(self):
        try:
            self.http("/system_stats", timeout=3)
            return True
        except Exception:
            return False

    def paths(self):
        """JSON strings are valid in this file too, so any folder name works."""
        rows, n = [], 0
        for kind, dirs in self.cfg["models"].items():
            for d in dirs:
                n += 1
                rows.append("part%d:\n  %s: %s\n" % (n, kind, json.dumps(d.replace("\\", "/"), ensure_ascii=False)))
        if self.nodes:
            rows.append("own:\n  custom_nodes: %s\n" % json.dumps(self.nodes.replace("\\", "/"), ensure_ascii=False))
        p = os.path.join(self.dir, "models.yaml")
        with open(p, "w", encoding="utf-8") as f:
            f.write("".join(rows) or "{}")
        return p

    def start(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.url = "http://127.0.0.1:%d" % port
        args = ["--listen", "127.0.0.1", "--port", str(port), "--disable-auto-launch", "--offline", "--disable-metadata", "--disable-assets", "--disable-product-tips", "--dont-print-server", "--disable-all-custom-nodes",
                "--front-end-root", BLANK, "--database-url", "sqlite:///:memory:", "--extra-model-paths-config", self.paths()]
        for k in ("user", "output", "input", "temp"):
            os.makedirs(os.path.join(self.dir, k))
            args += ["--%s-directory" % k, os.path.join(self.dir, k)]
        if self.nodes:
            args += ["--whitelist-custom-nodes"] + sorted(f for f in os.listdir(self.nodes) if f.endswith(".py"))
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
        amd = self.cfg.get("maker") == "amd"
        if amd:
            env = {k: v for k, v in env.items() if k in plain_env()}
        if self.card:
            env["HIP_VISIBLE_DEVICES" if amd else "CUDA_VISIBLE_DEVICES"] = self.card["id"]
        else:
            args.append("--cpu")
        if self.card and LEAVE:
            args += ["--reserve-vram", str(LEAVE)]
        args += [str(x) for x in self.cfg.get("options") or []]
        cmd = [python(self.cfg), "-X", "utf8", "-X", "pycache_prefix=" + work(self.cfg, "pycache"), START, self.cfg["file"], "comfy", "--with", str(os.getpid())] + args
        self.log = os.path.join(work(self.cfg), "engine.log")
        with open(self.log, "w", encoding="utf-8", errors="replace") as out:
            self.proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=NOWIN | int(self.cfg.get("priority", 0)))
        for _ in range(600):                 # the first start on a slow drive takes minutes
            STILL()
            if self.up():
                return
            if self.proc.poll() is not None:
                break
            time.sleep(1)
        raise Stopped("The %s could not start. Try again; if it happens twice, remove it and add it again." % self.what, "start")

    def put(self, path):
        """A person's file for this job, under a name that says nothing."""
        name = uuid.uuid4().hex[:10] + os.path.splitext(path)[1].lower()
        shutil.copyfile(path, os.path.join(self.dir, "input", name))
        return name

    def run(self, wf, minutes=120, tick=None):
        try:
            r = json.loads(self.http("/prompt", {"prompt": wf, "client_id": uuid.uuid4().hex}))
        except urllib.error.HTTPError as e:
            d = e.read().decode("utf-8", "replace")
            kinds = re.findall(r'"class_type": "(\w+)"', d)[:4] + re.findall(r'"type": "(\w+)"', d)[:4]          # never the words that were typed
            raise RuntimeError("The %s could not take this one (%s)." % (self.what, ", ".join(kinds)))
        if r.get("node_errors"):
            raise RuntimeError("The %s could not take this one (%s)." % (self.what, ", ".join(sorted({n.get("class_type", "?") for n in r["node_errors"].values()}))))
        end = time.time() + minutes * 60
        while time.time() < end:
            time.sleep(0.5)
            STILL()
            if tick:
                tick()
            if self.proc.poll() is not None:
                raise Stopped("The %s stopped in the middle. Try again." % self.what, "stopped")
            try:
                h = json.loads(self.http("/history/" + r["prompt_id"], timeout=120)).get(r["prompt_id"])
            except OSError:
                continue                     # busy for a moment
            if not h:
                continue
            st = h.get("status", {})
            bad = next((m[1] for m in st.get("messages", []) if m[0] == "execution_error"), None)
            if bad:
                kind = str(bad.get("exception_type"))
                if "OutOfMemory" in kind or re.search(r"out of memory|allocation on device", str(bad.get("exception_message")), re.I):
                    raise OutOfMemory("out of memory (%s)" % bad.get("node_type"))
                raise RuntimeError("The %s had an error (%s in %s)." % (self.what, kind, bad.get("node_type")))
            out = {}
            for step, o in h.get("outputs", {}).items():
                for rows in o.values():
                    for f in rows if isinstance(rows, list) else []:
                        if isinstance(f, dict) and f.get("filename"):
                            q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
                            out.setdefault(step, []).append((f["filename"], self.http("/view?" + q, timeout=600)))
            if out or st.get("completed"):
                return out
        raise RuntimeError("It took too long and was stopped.")


def on_cards(cfg, need, job, say=None, prefer=None, nodes=None, what="maker", minutes=120, note=None):
    """Runs job(engine, card) on the best card; short of memory: once more on the next one. note = its name in the problem report. -> (result, card)"""
    left = pick(cfg, need, prefer)
    while left:
        card, n = left.pop(0), None
        if cfg.get("maker") == "amd":
            import small
            small.make_room(card, need, what)
            if note:
                n = small.Note(cfg, note, card)
                n.row["look"] = "" if card else AMD["trouble"]
        try:
            with Engine(cfg, card, nodes, what) as e:
                out = job(e)
            if n:
                n.done()
            return out, card
        except Exception as e:
            if n:
                n.done(e)
            if not isinstance(e, OutOfMemory) or not left:
                raise
            if say:
                say("Trying the other graphics card")
