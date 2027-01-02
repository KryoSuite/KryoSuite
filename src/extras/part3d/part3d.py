# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# part3d.py - "3D part": Dust 9B writes a Sand3D program from words and/or 1-4 pictures, the program is run locked in, out come exact parts.
# Standard library only; runs inside KryoSuite's Create child process (create_api.run_part), so Cancel ends the engine and the locked-in process too.
#   make(words, pictures, out, card, size_mm, say) -> {"glb", "stl" or None, "code", "look" or None, "note", "tries", ...}
# The engine is Dust's own llama-server on a free port, for this job only: the router (8080) can hold one model, so using it would throw out a chat
# model that may stay. Words go to Dust exactly as typed. The program Dust writes is never trusted: see safe_worker.py and execute\ (Sandflow, Apache-2.0).
import base64, json, os, re, shutil, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import execute as sandflow                      # Sandflow's executor, unchanged
from execute import policy, sandbox
import safe_worker

ENGINE, MODEL, EYES = [""], "", ""              # the small part maker with a model of its own isn't on this PC: the chat model writes the program (home\\exact.py)
PYTHON = os.environ.get("KRYO_PARTS_PYTHON", "")    # the Python "Add features" brought, with Blender's modelling library
NEED_MB = 11300                                 # free on ONE card: model 9.1 GB, eyes 0.9 GB, 16K memory and work space
CONTEXT, ANSWER, TRIES = 16384, 8192, 3
SECONDS, MEMORY_MB, FILE_MB = 120, 4096, 512    # for the locked-in program
SYSTEM = "You are a Sandflow 3D model."
NOWIN = 0x08000000

safe_worker.tighten(policy)
sandbox.WORKER = os.path.join(HERE, "safe_worker.py")
sandbox.WORKER_CPUS = 2
_env = sandbox.clean_env
sandbox.clean_env = lambda work: {**_env(work), "CUDA_VISIBLE_DEVICES": "-1", "NVIDIA_VISIBLE_DEVICES": "none", "KRYO_VC": os.environ.get("KRYO_VC", "")}   # no graphics card in there


def missing():
    return [f for f in (ENGINE[0], MODEL, EYES, PYTHON) if not os.path.isfile(f)]


# ---------------------------------------------------------------------- the locked-in process
def new_work(path):
    """Make the one folder the locked-in process may write to: marked 'low', and so is everything made in it."""
    import ctypes

    class Security(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("sd", ctypes.c_void_p), ("inherit", ctypes.c_int)]
    a, k = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    k.CreateDirectoryW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p]
    sd = ctypes.c_void_p()
    if not a.ConvertStringSecurityDescriptorToSecurityDescriptorW("S:(ML;OICI;NW;;;LW)", 1, ctypes.byref(sd), None) or \
            not k.CreateDirectoryW(path, ctypes.byref(Security(ctypes.sizeof(Security), sd, 0))):
        raise ctypes.WinError(ctypes.get_last_error())
    return path


def _helper(work, job, timeout=120):
    """One of our own small jobs (finish, pictures) under the same lock: its input came from outside too."""
    with open(os.path.join(work, "request.json"), "w", encoding="utf-8") as f:
        json.dump({"job": job, "limits": {"cpu_s": 2 * timeout + 10, "memory_mb": MEMORY_MB, "file_mb": FILE_MB, "cpus": sandbox.pick_cpus()}}, f)
    code, stopped, log, _ = sandbox.run(PYTHON, work, timeout=timeout)
    raw = sandbox.artifact(os.path.join(work, "result.json"), 1 << 20)
    r = json.loads(raw) if raw else {"error": stopped or "ended with code %s" % code}
    if r.get("error"):
        print("part3d %s: %s\n%s" % (job, r["error"], log[-1500:]), file=sys.stderr)
    return r


def run_program(text, work, soft=False):
    """-> {"ok", "why", "status", "glb", "stl", "closed", "size_mm", "pieces"}. work: a folder made with new_work."""
    tempfile.tempdir = work
    try:
        r = sandflow.execute(text, python=PYTHON, export="materials", soft=soft, timeout=SECONDS, memory_mb=MEMORY_MB, file_mb=FILE_MB)
    finally:
        tempfile.tempdir = None
    if r.status in ("ERR_SANDBOX", "ERR_ENV"):
        raise RuntimeError("the safe place to run it could not be set up: %s" % r.error)
    if not r.ok:
        return {"ok": False, "status": r.status, "why": (r.error or "it stopped without a message")[:1500]}
    d = tempfile.mkdtemp(prefix="finish-", dir=work)
    with open(os.path.join(d, "mesh.glb"), "wb") as f:
        f.write(r.glb)
    m = _helper(d, "finish")
    stl = sandbox.artifact(os.path.join(d, "part.stl"), 1 << 29) if m.get("closed") else None
    good = bool(stl)
    return {"ok": good, "status": "OK" if good else "OPEN", "glb": r.glb if m.get("faces") else None, "stl": stl, "closed": good, "size_mm": m.get("size_mm"), "pieces": m.get("pieces"),
            "why": None if good else "The program ran, but the result is not a closed solid. Build it from closed solids and join them."}


# ---------------------------------------------------------------------- asking Dust
def header(size_mm=None):
    h = {"task": "generate", "lang": "sand3d", "version": "1.x.x", "form": "parts", "joints": False}
    if size_mm:
        h["largest_dimension"] = int(size_mm) if float(size_mm).is_integer() else round(float(size_mm), 2)
    return json.dumps(h, separators=(",", ":"))


def first_message(words, views, size_mm=None):
    """The maker's own layout. With pictures and words: pictures first, then the words, untouched."""
    top = header(size_mm) + "\n\n"
    if not views:
        return top + words
    parts = [{"type": "text", "text": top}]
    for i, v in enumerate(views):
        parts += ([{"type": "text", "text": "\n"}] if i else []) + [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(v).decode()}}]
    return parts + ([{"type": "text", "text": "\n\n" + words}] if words.strip() else [])


def _card_number(name):
    """The card KryoSuite made room on. Two of the same kind: the emptier one."""
    import gpu_info
    c = [g for g in gpu_info.cards() or [] if g["name"] == name]
    if not c:
        raise RuntimeError("the graphics card did not answer")
    return max(c, key=lambda g: int(g["total"]) - int(g["used"]))["index"]


COUNT = None


class Dust:
    def __init__(self, card, log):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": str(_card_number(card)) if card else "-1"}   # it sees only this card, so the eyes go there too
        cmd = ENGINE + ["--model", MODEL, "--mmproj", EYES, "--host", "127.0.0.1", "--port", str(self.port), "--jinja", "--no-webui", "--offline", "--log-colors", "off", "-np", "1",
                        "--n-gpu-layers", "99", "--fit", "off", "--ctx-size", str(CONTEXT), "--cache-type-k", "q8_0", "--cache-type-v", "q8_0", "--flash-attn", "on",
                        "--threads", "4", "--ubatch-size", "512"]
        self.log = open(log, "w+b")
        self.p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=self.log, stderr=subprocess.STDOUT, env=env, creationflags=NOWIN)
        end = time.time() + 600
        while True:
            if self.p.poll() is not None:
                raise RuntimeError(self._why("the engine stopped while loading"))
            try:
                with urllib.request.urlopen(self._url("/health"), timeout=2) as r:
                    if r.status == 200:
                        return
            except OSError:
                pass
            if time.time() > end:
                self.close()
                raise RuntimeError("the engine took too long to load")
            time.sleep(0.3)

    def _url(self, p):
        return "http://127.0.0.1:%d%s" % (self.port, p)

    def _why(self, what):
        self.log.seek(0)
        t = self.log.read().decode("utf-8", "replace")
        memory = re.search(r"out of memory|failed to allocate|unable to allocate", t, re.I)
        print(t[-3000:], file=sys.stderr)
        return "OutOfMemory: " + what if memory else what

    def ask(self, messages, temperature):          # COUNT: KryoSuite counts the tokens of its makers
        body = {"messages": messages, "max_tokens": ANSWER, "temperature": temperature, "seed": 1, "cache_prompt": True, "top_p": 0.95, "top_k": 20, "min_p": 0.0}
        q = urllib.request.Request(self._url("/v1/chat/completions"), data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(q, timeout=1800) as r:
                got = json.loads(r.read())
            if COUNT:
                COUNT(got)
            c = got["choices"][0]
        except urllib.error.HTTPError as e:
            t = e.read().decode("utf-8", "replace")
            if "exceed" in t and "context" in t:
                raise TooLong()
            raise RuntimeError("the engine answered with an error (%d)" % e.code)
        except OSError as e:
            raise RuntimeError(self._why("the engine stopped in the middle") if self.p.poll() is not None else "the engine did not answer: %s" % type(e).__name__)
        return c["message"].get("content") or "", c.get("finish_reason")

    def close(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(30)
        self.log.close()


class TooLong(Exception):
    pass


def make(words, pictures, out, card=None, size_mm=None, say=print):
    t0 = time.time()
    work = os.path.join(out, "_work")
    new_work(work)
    dust = None
    try:
        views = []
        if pictures:
            say("Looking at your pictures" if len(pictures) > 1 else "Looking at your picture")
            d = tempfile.mkdtemp(prefix="pictures-", dir=work)
            for i, p in enumerate(pictures):
                shutil.copyfile(p, os.path.join(d, "in-%d%s" % (i + 1, os.path.splitext(p)[1].lower())))
            r = _helper(d, "pictures")
            views = [sandbox.artifact(os.path.join(d, "view-%d.png" % (i + 1)), 1 << 24) for i in range(len(pictures))]
            if r.get("error") or not all(views):
                raise RuntimeError("picture unreadable")
        say("Getting the part maker ready")
        dust = Dust(card, os.path.join(out, "_engine.log"))
        start = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": first_message(words, views, size_mm)}]
        messages, open_one, code, r, seen, heat = start, None, "", {}, set(), 0
        for n in range(1, TRIES + 1):
            say("Writing the part" if n == 1 else "That one had a mistake. Trying again, %d of %d" % (n, TRIES))
            try:
                text, end = dust.ask(messages, heat)
            except TooLong:
                if n == 1:
                    raise RuntimeError("words too long for the part maker")
                messages, heat = start, 0.3   # its own long program left no room to talk about it: ask afresh
                text, end = dust.ask(messages, heat)
            code = sandflow.clean_program(text)
            if end == "length":
                r = {"ok": False, "status": "CUT_OFF", "why": "the program was longer than fits"}
            elif code in seen:
                r = {"ok": False, "status": r.get("status"), "why": r.get("why")}   # word for word the same: no need to run it again
            else:
                say("Building and measuring it")
                r = run_program(text, work)
            print("part3d try %d: %s %s" % (n, r["status"], "" if r["ok"] else r["why"][:300]), file=sys.stderr)
            if r["ok"]:
                break
            if r.get("glb"):
                open_one = (r, code)
            if r["status"] == "CUT_OFF" or code in seen:
                messages, heat = start, 0.3 if n == 1 else 0.6   # the maker's advice when a program does not run: more variety, step by step
            else:
                messages = start + [{"role": "assistant", "content": code}, {"role": "user", "content": "This program did not work:\n%s\n\nWrite the whole corrected program." % r["why"]}]
            seen.add(code)
        dust.close()   # the graphics card is free again from here
        if not r["ok"]:
            if not open_one:
                raise RuntimeError("no part after %d tries (%s)" % (n, r["status"]))
            r, code = open_one
        put = lambda name, data: (open(os.path.join(out, name), "wb").write(data), os.path.join(out, name))[1]
        size = " x ".join("%g" % x for x in r["size_mm"]) + " mm"
        if r["ok"]:
            note = size + (", one closed solid" if r["pieces"] == 1 else ", %d separate closed solids" % r["pieces"]) + ", ready to print." + (" It took %d tries." % n if n > 1 else "")
        else:
            note = size + ". I tried %d times, but this part still has gaps in its surface, so there is no file for 3D printing. You can look at it and change its code." % n
        return {"glb": put("part.glb", r["glb"]), "stl": put("part.stl", r["stl"]) if r["ok"] else None, "code": put("part.py", code.encode("utf-8")),
                "look": put("picture.png", views[0]) if views else None, "note": note, "tries": n, "size_mm": r["size_mm"], "pieces": r["pieces"], "seconds": round(time.time() - t0, 1)}
    finally:
        if dust:
            dust.close()
        shutil.rmtree(work, ignore_errors=True)
        try:
            os.remove(os.path.join(out, "_engine.log"))
        except OSError:
            pass
