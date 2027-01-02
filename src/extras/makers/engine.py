# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# engine.py - starts ComfyUI for one maker, gives it jobs and ends it. Shared by pictures, 3D, video, songs and sounds.
#   e = Engine({"diffusion_models": [folder], "vae": [folder]});  e.start(card);  files = e.run(workflow);  e.rest();  e.stop()
# card = one of common.pick(...), or None for the processor. files = [(bytes, name)]. Nothing of a job stays in the engine's folders, its memory or a log.
import json, os, re, socket, subprocess, sys, time, urllib.error, urllib.parse, uuid
import common
from common import WORK, http, log

HERE = os.path.dirname(os.path.abspath(__file__))


def away(p):
    """Takes one finished file out of the engine's own folder. The engine still holds it for a moment after sending it."""
    for _ in range(40):
        try:
            os.remove(p)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.05)


class Engine:
    def __init__(self, models, nodes=None, options=()):
        """models = {kind of model as ComfyUI names it: [folders]}; nodes = a folder with nodes of our own (custom_nodes); options = more ComfyUI options."""
        self.models, self.nodes, self.options, self.proc, self.port = models, nodes, list(options), None, None
        self.card, self.before, self.trouble, self.kept = None, 0, "", False        # trouble = the kind of the last error, for the problem report

    def ask(self, path, body=None, timeout=30):
        return http("GET" if body is None else "POST", "http://127.0.0.1:%d%s" % (self.port, path), body, timeout)

    def up(self):
        if not self.proc or self.proc.poll() is not None:
            return False
        try:
            self.ask("/system_stats", timeout=3)
            return True
        except Exception:
            return False

    def folder(self, name):
        p = os.path.join(WORK, name)
        os.makedirs(p, exist_ok=True)
        return p

    def start(self, card):
        if self.up():
            return
        self.stop()
        paths, n = os.path.join(WORK, "models.yaml"), 0
        rows = [(k, d) for k, ds in self.models.items() for d in ds] + ([("custom_nodes", self.nodes)] if self.nodes else [])
        with open(paths, "w", encoding="utf-8") as f:       # JSON strings are valid here too, so any folder name works
            for k, d in rows:
                n += 1
                f.write("place%d:\n  %s: %s\n" % (n, k, json.dumps(os.path.normpath(d).replace("\\", "/"), ensure_ascii=False)))
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        args = ["--listen", "127.0.0.1", "--port", str(self.port), "--disable-auto-launch", "--offline", "--disable-metadata", "--disable-assets", "--disable-product-tips", "--dont-print-server",
                "--front-end-root", os.path.join(HERE, "blank"), "--user-directory", self.folder("engine-user"), "--output-directory", self.folder("engine-out"), "--input-directory", self.folder("engine-in"),
                "--temp-directory", self.folder("engine-temp"), "--database-url", "sqlite:///:memory:", "--extra-model-paths-config", paths] + ([] if self.nodes else ["--disable-all-custom-nodes"]) + ([] if card else ["--cpu"]) + self.options
        env = dict(common.plain_env() if common.AMD else os.environ, **{"HIP_VISIBLE_DEVICES" if common.AMD else "CUDA_VISIBLE_DEVICES": card["id"] if card else "-1"})
        self.card = card
        self.before = next((c["free"] for c in common.cards() if c["id"] == card["id"]), card["free"]) if card and common.AMD else 0       # measured now: the chat model may have stepped aside since the card was picked
        with open(os.path.join(WORK, "engine.log"), "w", encoding="utf-8", errors="replace") as out:
            self.proc = subprocess.Popen([sys.executable, "-X", "utf8", "-X", "pycache_prefix=" + os.path.join(WORK, "pycache"), os.path.join(HERE, "start.py"), os.environ["KRYO_MAKER"], "comfy", "--with", str(os.getpid())] + args,
                                         env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=common.NOWIN)
        end = time.time() + 600              # the first start on a slow drive takes minutes
        while time.time() < end and self.proc.poll() is None:
            if common.left():
                self.stop()
                common.still()
            if self.up():
                return
            time.sleep(0.5)
        self.stop()
        self.trouble = "start: " + self.last()
        raise RuntimeError("The maker could not start. Try again; if it happens twice, remove it and add it again.")

    def stop(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            p.kill()
            p.wait(20)
        for d in ("engine-in", "engine-out", "engine-temp"):         # what a job that was cut off left there
            for at, _, fs in os.walk(os.path.join(WORK, d)):
                for f in fs:
                    away(os.path.join(at, f))

    def last(self):
        """The kind of the last error in the engine's own log, never its text."""
        try:
            with open(os.path.join(WORK, "engine.log"), encoding="utf-8", errors="replace") as f:
                return (re.findall(r"(?m)^(?:\w+\.)*(\w*(?:Error|Exception))\b", f.read()[-20000:]) or ["ended"])[-1]
        except OSError:
            return "ended"

    def rest(self):
        """Gives the card back at once; the engine stays ready. AMD's driver keeps some of it on certain cards until the program ends, so there it is measured."""
        if self.up():
            try:
                self.ask("/free", {"unload_models": True, "free_memory": False})
            except Exception:
                pass
            if common.AMD and self.card:
                now = lambda: next((c["free"] for c in common.cards() if c["id"] == self.card["id"]), 0)
                for _ in range(12):
                    if now() + 2000 >= self.before:
                        return
                    time.sleep(0.5)
                log("the card wasn't given back, the engine ends")
                self.kept = True
                self.stop()

    def bring(self, path):
        """Copies a file of the person where a job can read it -> its name for LoadImage and the like. Take it away with forget(name)."""
        name = uuid.uuid4().hex + os.path.splitext(path)[1].lower()
        with open(path, "rb") as a, open(os.path.join(self.folder("engine-in"), name), "wb") as b:
            while c := a.read(1 << 20):
                b.write(c)
        return name

    def forget(self, name):
        away(os.path.join(WORK, "engine-in", os.path.basename(name)))

    def run(self, wf, minutes=60, tell=lambda done: None):
        """One job -> [(bytes, name)] of everything its Save or Preview nodes made."""
        used = {v[0] for n in wf.values() for v in n["inputs"].values() if isinstance(v, list) and len(v) == 2}
        mark = uuid.uuid4().hex             # ComfyUI remembers a job it did before and would name the file we took away: the last step and every one that saves always run again, the rest is reused
        wf = {k: n if k in used and not re.match("Save|Preview", n["class_type"]) else dict(n, inputs=dict(n["inputs"], kryo_run=mark)) for k, n in wf.items()}
        over = False                        # True = the engine doesn't work on this job any more
        try:
            pid = json.loads(self.ask("/prompt", {"prompt": wf, "client_id": uuid.uuid4().hex}))["prompt_id"]
        except urllib.error.HTTPError as e:
            log("engine refused the job: %s" % ", ".join(sorted(set(re.findall(r'"type": "(\w+)"', e.read().decode("utf-8", "replace"))))[:6]))
            raise RuntimeError("The maker could not take this job.")
        except Exception:
            time.sleep(0.5)
            if self.proc and self.proc.poll() is not None:
                self.trouble = "stopped: " + self.last()
            self.stop()                     # no answer: it may have taken the job
            raise
        end = time.time() + minutes * 60
        try:
            while time.time() < end:
                time.sleep(0.4)
                common.still()              # Stop: the engine ends below, it has only this job
                if self.proc is None or self.proc.poll() is not None:
                    self.proc, self.trouble = None, "stopped: " + self.last()
                    raise RuntimeError("The maker stopped in the middle. Try again.")
                try:
                    h = json.loads(self.ask("/history/" + pid)).get(pid)
                except OSError:             # too busy to answer; the job goes on
                    continue
                if not h:
                    continue
                over = True
                st, files, gone = h.get("status", {}), [], []
                kinds = [m[1].get("exception_type", "") + " in " + str(m[1].get("node_type")) for m in st.get("messages", []) if m[0] == "execution_error"]
                if kinds:
                    log("engine error: %s" % ", ".join(kinds))
                    self.trouble = kinds[0]
                    raise RuntimeError("There wasn't enough memory for this. Close other programs and try again." if any("OutOfMemory" in k for k in kinds) else "The maker could not finish this one.")
                for o in h.get("outputs", {}).values():
                    for items in o.values():
                        for x in items if isinstance(items, list) else []:
                            if isinstance(x, dict) and x.get("filename"):
                                q = {"filename": x["filename"], "subfolder": x.get("subfolder", ""), "type": x.get("type", "output")}
                                files.append((self.ask("/view?" + urllib.parse.urlencode(q), timeout=300), x["filename"]))
                                gone.append(os.path.join(WORK, *({"temp": ("engine-temp", "temp"), "output": ("engine-out",)}.get(q["type"], ("nothing",))), q["subfolder"], q["filename"]))
                for p in gone:
                    away(p)
                return files
            raise RuntimeError("This took too long and was stopped.")
        finally:
            if not over:
                self.stop()                 # never works on beside the next job
            else:
                try:
                    self.ask("/history", {"clear": True})      # the words of the job
                except Exception:
                    pass
