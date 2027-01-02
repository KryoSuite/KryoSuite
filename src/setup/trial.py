# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# trial.py - the test every model has to pass before it goes into the list: the engine starts, the model loads, one short answer comes back.
# The engine runs exactly as KryoSuite runs it later (router + preset file), on a port of its own, and is always switched off again.
import ctypes as C, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf, firstjob, rules

K = C.WinDLL("kernel32", use_last_error=True)
K.CreateJobObjectW.restype = C.c_void_p
K.SetInformationJobObject.argtypes = [C.c_void_p, C.c_int, C.c_void_p, C.c_ulong]
K.AssignProcessToJobObject.argtypes = [C.c_void_p, C.c_void_p]
K.QueryInformationJobObject.argtypes = [C.c_void_p, C.c_int, C.c_void_p, C.c_ulong, C.c_void_p]
K.CloseHandle.argtypes = [C.c_void_p]
ANSWER = 120            # seconds for one short answer
STILL = 90              # seconds without any progress = it's stuck. As long as it reads or calculates it may take its time
LONGEST = 1800          # seconds for one try, however busy it is: it may calculate forever
START = 240             # the same before the engine is there: while a virus scanner reads its files, the engine itself can't do anything and seems to stand still
LONG = 20               # seconds until we say that it takes longer
SLOWLY = "The first start takes a little longer on this PC"


class _Limits(C.Structure):
    _fields_ = [("t1", C.c_int64), ("t2", C.c_int64), ("flags", C.c_uint32), ("min", C.c_size_t), ("max", C.c_size_t), ("n", C.c_uint32), ("aff", C.c_size_t), ("prio", C.c_uint32), ("sched", C.c_uint32), ("io", C.c_uint64 * 6), ("m", C.c_size_t * 4)]


class _Used(C.Structure):
    _fields_ = [("user", C.c_int64), ("kernel", C.c_int64), ("t", C.c_int64 * 2), ("faults", C.c_uint32), ("n", C.c_uint32 * 3), ("ops", C.c_uint64 * 3), ("read", C.c_uint64), ("io", C.c_uint64 * 2)]


class Watch:
    """Does the engine get on, however slowly? Windows counts for the whole job (the engine and what it starts): processor time, bytes read, memory pages that came in."""
    def __init__(self, job):
        self.job, self.last, self.since, self.seen, self.all = job, None, time.time(), time.time(), 0

    def over(self, limit):
        """"still" after this many seconds without progress, "slow" when it was busy for LONGEST, else None. Answering our own questions is far below what counts."""
        u, now = _Used(), time.time()
        if now - self.seen > 10:                       # the PC was asleep, or we were: that time doesn't count
            self.since = now
        else:
            self.all += now - self.seen
        self.seen = now
        if K.QueryInformationJobObject(self.job, 8, C.byref(u), C.sizeof(u), None):
            v = ((u.user + u.kernel) / 1e7, u.read / 2 ** 20, u.faults / 256)          # seconds, MB, MB
            if self.last is None or v[0] - self.last[0] >= 0.5 or v[1] - self.last[1] >= 4 or v[2] - self.last[2] >= 4:
                self.last, self.since = v, now
        return "still" if now - self.since > limit else "slow" if self.all > LONGEST else None


def blocked():
    """Why Windows may not start a file. Only reads the state of Smart App Control (0 off, 1 on, 2 trying out), never changes it."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\CI\Policy") as k:
            if winreg.QueryValueEx(k, "VerifiedAndReputablePolicyState")[0] == 1:
                return " Windows' Smart App Control is on and blocks programs that aren't signed. The start note explains it."
    except OSError:
        pass
    return " It may be blocked by a security setting of this PC."


def _job():
    """Everything the engine starts ends together with it, also when this program is closed."""
    j = K.CreateJobObjectW(None, None)
    x = _Limits(); x.flags = 0x2000
    K.SetInformationJobObject(j, 9, C.byref(x), C.sizeof(x))
    return j


def command(exe):
    return [sys.executable, exe] if exe.lower().endswith(".py") else [exe]


def build(text):
    """The build number from "version: 13649 (abc)", "version: b13649" or "version: 1.2.0-dev (build 13683, commit abc)"; None when it isn't said."""
    m = re.search(r"\bbuild:?\s*b?(\d+)", text) or re.search(r"version:\s*b?(\d+)(?![\d.])", text)
    return int(m[1]) if m else None


def about(exe, tell=lambda text: None, stop=lambda: False):
    """{"ok", "build", "switches", "cards" (their names in this engine), "devices" (rules.listed), "why"} - what this engine is. It only prints its help and its list of cards; no model, no card memory."""
    out = {"ok": False, "build": None, "switches": set(), "cards": [], "devices": [], "why": None}
    end = []

    def run(*a):
        p, t = subprocess.Popen(command(exe) + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=0x08000000, stdin=subprocess.DEVNULL, env={**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID"}), time.time()
        job = _job()
        K.AssignProcessToJobObject(job, C.c_void_p(int(p._handle)))
        w = Watch(job)
        try:
            while True:
                try:
                    return p.communicate(timeout=0.5)[0].decode("utf-8", "replace"), p.returncode
                except subprocess.TimeoutExpired:
                    end[:] = [w.over(START)]
                    if stop() or end[0]:
                        p.kill()
                        p.communicate()
                        raise
                    if time.time() - t > LONG:
                        tell(SLOWLY)
        finally:
            K.CloseHandle(job)
    try:
        text, code = run("--help")
        if code & 0xFFFFFFFF in (0xC0000135, 0xC000007B):
            return {**out, "why": _dll()}
        out["switches"] = set(re.findall(r"--([a-z][a-z0-9-]+)", text))
        if "ctx-size" not in out["switches"]:
            return {**out, "why": "This file doesn't behave like an engine KryoSuite can use."}
        if "models-preset" not in out["switches"]:
            return {**out, "why": "This engine is too old for KryoSuite. A newer one solves that."}
        out["build"] = build(run("--version")[0])
        out["devices"] = rules.listed(run("--list-devices")[0])
        out["cards"] = [d["device"] for d in out["devices"]]
        out["ok"] = True
    except subprocess.TimeoutExpired:
        out["why"] = "Stopped." if stop() else "The engine %s. Restart the PC and try once more, or take another engine." % ("was busy for %d minutes and didn't answer" % round(LONGEST / 60) if end == ["slow"] else "stood still for %d minutes" % round(START / 60))
    except OSError as e:
        out["why"] = "Windows doesn't start this file." + (blocked() if getattr(e, "winerror", 0) in (5, 225, 1260, 4551) else "")
    return out


def _dll():
    return "The engine can't start because a file it needs is missing. If you unpacked it yourself, unpack the whole zip into one folder. Else this PC lacks Microsoft's 'Visual C++ Redistributable' (x64), a free part from microsoft.com."


REASONS = ((r"unknown model architecture|unknown architecture|unsupported (model|arch)", "arch", "This engine doesn't know this kind of model yet. A newer engine may, or choose another model."),
           (r"out of memory|failed to allocate|alloc.*failed|insufficient memory|bad_alloc|cudaMalloc", "memory", "There wasn't enough free memory for this model right now. Close games and big programs and try again, or choose a smaller model."),
           (r"not within the file bounds|corrupted|invalid magic|failed to read|tensor .* (missing|not found)|wrong number of tensors", "file", "The model file is damaged or incomplete. Get it again, or choose another one."),
           (r"invalid device", "device", "The engine doesn't find the graphics card it listed before. Let KryoSuite look at this PC again, then try the engine and the model once more."),
           (r"invalid argument|unknown (argument|option)|error while handling argument|error parsing|invalid (preset|value)", "switch", "This engine didn't accept one of the settings, so the model wasn't started. The model itself may be fine. Take the engine offered here or point to another one, then try the model again. The report names the setting."),
           (r"no usable GPU|no CUDA|CUDA driver version is insufficient", "card", "The engine can't use the graphics card. Update the card's driver from nvidia.com, or choose an engine made for this card."))


# the first try of a feature: what was in the way -> what the person reads. The exact words stay in logs\\features.txt
NOT = {"memory": "There wasn't enough free memory for the first try, so it stays off. Close big programs and try again.",
       "slow": "It is here, but it stopped moving during the first try, so it stays off. Restart this PC and try again.",
       "blocked": "It is here, but Windows didn't let a part of it start, so it stays off. A security setting of this PC may be the reason. Look in Windows Security, under Protection history.",
       "held": "It is here, but another program held one of its files the whole time, so it stays off. Restart this PC and try again.",
       "full": "The drive is full, so the first try couldn't finish and it stays off. Make some room and try again.",
       "file": "It is here, but one of its files is missing or damaged, so it stays off. Press Try again: it is fetched anew then.",
       "start": "It is here, but Windows doesn't start it, so it stays off. Restart this PC and try again.",
       "other": "It is here, but the first try ended with a fault of its own, twice, so it stays off. Everything else works as before."}
WHY = ((r"No space left|WinError 112\b|disk is full|not enough space", "full"), (r"WinError (?:4551|1260|225)\b|Application Control|blocked this file|policy has blocked|virus or potentially", "blocked"),
       (r"database is locked|WinError (?:32|33)\b|being used by another process", "held"),
       (r"No module named|cannot import name|bad marshal|null bytes|file is not a database|malformed|BadZipFile|WinError (?:126|127|193)\b|DLL load failed|No such file|EOFError|Bad magic|invalid load key", "file"))


def why_not(log):
    if reason(log)[0] == "memory":
        return "memory"
    return next((k for pat, k in WHY if re.search(pat, log, re.I)), "other")


def worked(job):
    """Seconds of processor the try and its helpers have used so far."""
    import ctypes
    class T(ctypes.Structure):
        _fields_ = [("user", ctypes.c_int64), ("kernel", ctypes.c_int64), ("rest", ctypes.c_int64 * 2), ("n", ctypes.c_uint32 * 4)]
    x = T()
    return (x.user + x.kernel) / 1e7 if K.QueryInformationJobObject(ctypes.c_void_p(job), 1, ctypes.byref(x), ctypes.sizeof(x), None) else 0.0


def reason(log):
    for pat, kind, say in REASONS:
        if re.search(pat, log, re.I):
            return kind, say
    return "other", "The engine stopped without a reason we can put into plain words. The report has its last lines."


COUNT = None          # KryoSuite puts its counter here


def _http(url, body=None, wait=5):
    r = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=wait) as x:
        return json.loads(x.read() or b"{}")


def _once(exe, lines, still, tell, stop, first_port, folder):
    """still = seconds without progress that count as stuck, or None: STILL, before the engine is there START"""
    name, t0 = "trial", time.time()
    out = {"ok": False, "stage": "start", "kind": None, "why": None, "start_s": None, "load_s": None, "answer_s": None, "speed": None, "code": None, "tail": ""}
    log, ini = os.path.join(folder, "engine.log"), os.path.join(folder, "trial.ini")
    conf.write(ini, conf.section(name, lines))
    port = conf.free_port(first_port)
    url, job, p = "http://127.0.0.1:%d" % port, _job(), None

    def text():
        try:
            with open(log, encoding="utf-8", errors="replace") as f:
                return re.sub(r"\x1b\[[0-9;]*m", "", f.read())
        except OSError:
            return ""

    def fail(kind=None, why=None):
        k, w = reason(text())
        out.update(kind=kind or k, why=why or w, code=p.poll() if p else None, tail=text()[-1500:])
        return out
    try:
        with open(log, "wb") as f:
            try:
                p = subprocess.Popen(command(exe) + ["--models-preset", ini, "--models-max", "1", "--host", "127.0.0.1", "--port", str(port), "--no-webui"], stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     creationflags=0x08000000, env={**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID"})
            except OSError:
                return fail("start", "Windows doesn't start the engine file. It may be blocked by a security setting of this PC.")
            K.AssignProcessToJobObject(job, C.c_void_p(int(p._handle)))
        tell("Starting the engine", None)
        watch = Watch(job)

        def stuck(n):
            k = watch.over(still or n)
            return k and fail(k, "The engine stood still for %d seconds and was stopped. Restart the PC and try again, or choose a smaller model." % (still or n) if k == "still" else
                              "The engine was busy for %d minutes and wasn't ready even then, so it was stopped. Choose a smaller model." % round(LONGEST / 60))
        while True:
            if stop():
                return fail("stopped", "Stopped.")
            if p.poll() is not None:
                return fail("start", _dll()) if p.returncode & 0xFFFFFFFF == 0xC0000135 else fail()
            try:
                _http(url + "/health", wait=2)
                break
            except (OSError, ValueError):
                pass
            if stuck(START):
                return out
            if time.time() - t0 > LONG:
                tell(SLOWLY, None)
            time.sleep(0.15)
        out["start_s"], out["stage"], t = round(time.time() - t0, 1), "load", time.time()
        tell("Loading the model", None)
        try:
            _http(url + "/models/load", {"model": name}, 30)
        except (OSError, ValueError):
            pass                                   # the list below tells what really happened
        started = False
        while True:
            if stop():
                return fail("stopped", "Stopped.")
            if p.poll() is not None:
                return fail()
            try:
                st = next((m.get("status") or {} for m in _http(url + "/models").get("data", []) if m.get("id") == name), {})
            except (OSError, ValueError):
                st = {}
            v = st.get("value")
            started = started or v == "loading"
            if v == "loaded":
                break
            if st.get("failed") or v == "failed" or v == "unloaded" and started:
                return fail()
            if stuck(STILL):
                return out
            if started or time.time() - t < LONG:
                tell("Loading the model", time.time() - t if started else None)
            else:
                tell(SLOWLY, None)
            time.sleep(0.25)
        out["load_s"], out["stage"], t = round(time.time() - t, 1), "answer", time.time()
        tell("Asking it a first question", None)
        try:
            a = _http(url + "/v1/chat/completions", {"model": name, "messages": [{"role": "user", "content": "Say hello in one short sentence."}], "max_tokens": 48, "chat_template_kwargs": {"enable_thinking": False}}, ANSWER)
        except urllib.error.HTTPError as e:
            return fail(*((None, None) if e.code == 500 else ("answer", "The model loaded, but it couldn't answer. Choose another one.")))
        except (OSError, ValueError):
            return fail("slow", "The model loaded, but no answer came within two minutes. It's too slow on this PC. Choose a smaller one.") if time.time() - t > ANSWER - 5 else fail()
        if COUNT:
            COUNT(a)
        m = ((a.get("choices") or [{}])[0].get("message") or {})
        said = str(m.get("content") or m.get("reasoning_content") or "").strip()
        if not said:
            return fail("answer", "The model loaded, but its answer was empty. Choose another one.")
        n = (a.get("timings") or {}).get("predicted_per_second")
        out.update(ok=True, stage="done", answer_s=round(time.time() - t, 1), speed=round(n, 1) if n else None, said=said[:200])
        out["can"] = firstjob.do(_http, url, name, lines, a.get("timings"), tell, stop)          # more than hello
        if stop():
            out["ok"] = False
            return fail("stopped", "Stopped.")
        return out
    finally:
        K.CloseHandle(job)                          # ends the engine and everything it started
        if p:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()


def run(exe, lines, tell=lambda text, s: None, stop=lambda: False, port=8341, switches=(), still=None):
    """-> {"ok", "why", "kind", "stage", "lines" (the ones that worked), "second": True = with safer settings, "failed": [a sentence for each try before], times}.
    Not enough memory or a refused setting: at once a try with safer settings. Stopped without a known reason, or stuck: first once more with the same ones."""
    lines, again, second, failed = rules.known(lines, switches), False, False, []
    while True:
        with tempfile.TemporaryDirectory(prefix="kryosuite-", ignore_cleanup_errors=True) as d:
            r = _once(exe, lines, still, tell, stop, port, d)
        r.update(lines=lines, second=second, failed=failed)
        if r["ok"] or second or r["kind"] not in ("memory", "switch", "other", "still"):
            return r
        failed.append("Try %d%s, stage %s%s: %s" % (len(failed) + 1, " with the same settings" if again else "", r["stage"], ", exit code %d" % r["code"] if r["code"] is not None else "", r["why"].replace(" The report has its last lines.", "")))
        if r["kind"] in ("other", "still") and not again:
            again = True
            tell("That didn't work. Trying once more", None)
            continue
        second, lines = True, rules.careful(lines)
        tell("That didn't work. Trying once more with safer settings", None)


if __name__ == "__main__":          # python trial.py <llama-server.exe> <model.gguf> - the real try, for this PC
    import find, gguf, pc
    m = gguf.read(sys.argv[2])
    d = os.path.dirname(os.path.abspath(sys.argv[2]))
    rd = find.reader_for(m, [x for x in (gguf.read(os.path.join(d, f)) for f in os.listdir(d) if f.lower().endswith(".gguf") and "mmproj" in f.lower())])
    disk, e = pc.disk_speed(m["files"][-1]), about(sys.argv[1])
    print("disk: %s MB/s" % disk, "engine:", e["ok"], e["build"], e["cards"], e["why"] or "")
    x = rules.plan(pc.look(), rules.shape(m), rd["bytes"] if rd else 0, disk, m["path"], rd and rd["path"])
    print(x["fit"], x["why"], "\n" + conf.section("model", x["lines"]))
    if x["lines"] and e["ok"]:
        print(json.dumps(run(sys.argv[1], x["lines"], lambda t, s: s is None and print(t, flush=True), switches=e["switches"]), indent=1))
