# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# this_pc.py - what is different on some PCs: Windows doesn't run our scripts (a rule of a company), it falls asleep in the middle of an answer, other people are signed in too.
# Changes no setting of Windows. Used by home_server.
import sys, ctypes as C, os, socket, struct, subprocess, threading, time
try:
    import places
except ImportError:      # the live program has none; it uses only awake()
    places = None

K32 = C.WinDLL("kernel32", use_last_error=True)
K32.CreateMutexW.restype = C.c_void_p
K32.WaitForSingleObject.argtypes = [C.c_void_p, C.c_ulong]
K32.ReleaseMutex.argtypes = K32.CloseHandle.argtypes = [C.c_void_p]
PATIENCE = 30       # seconds for the script to get the engine going


def awake():
    """Tells Windows that somebody is working here, so it doesn't fall asleep by itself in the next minutes. Closing the lid still works."""
    K32.SetThreadExecutionState(C.c_uint(1))


AWAKE = 6 * 3600        # seconds one job or one answer may keep the PC awake, all its tries together
_seen = {}              # job: [looks in a row at work, seconds counted]


def stay(jobs, answer, step=30):
    """Every half minute. jobs = {number: "running" / "queued" ...}, answer = somebody's answer is being written.
    A waiting job doesn't count, and neither does one that only starts for a moment, finds the cards full and waits again: it has to be at work at two looks in a row."""
    rows, on = {**jobs, "answer": "running" if answer else None}, False
    for k in set(_seen) - set(jobs) - ({"answer"} if answer else set()):
        del _seen[k]
    for k, s in rows.items():
        if s == "running":
            n = _seen.setdefault(k, [0, 0])
            n[0] += 1
            n[1] += step
            on = on or n[1] <= AWAKE and (n[0] > 1 or k == "answer")
        elif k in _seen:
            _seen[k][0] = 0
    if on:
        awake()


def straight():
    """The variables for OpenCode only: what it asks on this PC doesn't go to a company's proxy. What was set there already stays."""
    old = [x.strip() for x in os.environ.get("NO_PROXY", "").split(",") if x.strip()]
    return {**os.environ, "NO_PROXY": ",".join(old + [x for x in ("127.0.0.1", "localhost", "::1") if x not in old])}


# ---------------- other people signed in on this PC
TAKEN = "Somebody else who is signed in on this PC is using this KryoSuite. Their chats are private, so it stays closed for you. To have your own, run the KryoSuite setup while you are signed in. To use this one, switch to the account it belongs to."


def session(pid):
    """The number of the sign-in a program belongs to, None = not known. Windows says it for everybody's programs."""
    n = C.c_ulong()
    return n.value if K32.ProcessIdToSessionId(C.c_ulong(pid), C.byref(n)) else None


def owner(port, to):
    """The program that has this end of a connection inside this PC, 0 = not found."""
    f, size = C.WinDLL("iphlpapi").GetExtendedTcpTable, C.c_ulong(0)
    f(None, C.byref(size), False, 2, 4, 0)
    for _ in range(3):
        size.value += 8192
        b = C.create_string_buffer(size.value)
        if not f(b, C.byref(size), False, 2, 4, 0):
            a, z = socket.htons(port), socket.htons(to)
            for _, _, p, _, q, pid in struct.iter_unpack("<6I", b.raw[4:4 + 24 * struct.unpack_from("<I", b)[0]]):
                if p & 0xFFFF == a and q & 0xFFFF == z:
                    return pid
            return 0
    return 0


def person(pid):
    """Whose program this is (the number Windows has for a user), None = Windows doesn't say it: that is so for programs of other people."""
    A, h, k, n = C.WinDLL("advapi32"), C.c_void_p(), None, C.c_ulong()
    K32.OpenProcess.restype, K32.OpenProcess.argtypes = C.c_void_p, [C.c_ulong, C.c_int, C.c_ulong]
    A.OpenProcessToken.argtypes, A.GetTokenInformation.argtypes = [C.c_void_p, C.c_ulong, C.c_void_p], [C.c_void_p, C.c_int, C.c_void_p, C.c_ulong, C.c_void_p]
    try:
        k = K32.OpenProcess(0x1000, 0, pid)
        if not k or not A.OpenProcessToken(k, 8, C.byref(h)):
            return None
        b = C.create_string_buffer(256)
        if not A.GetTokenInformation(h, 1, b, 256, C.byref(n)):
            return None
        at = struct.unpack_from("<Q", b)[0] - C.addressof(b)
        return b.raw[at:at + 8 + 4 * b.raw[at + 1]]
    finally:
        for x in (h.value, k):
            if x:
                K32.CloseHandle(x)


def stranger(port, to):
    """Does the program at the other end belong to another person who is signed in on this PC? One person may be signed in twice.
    A service of Windows (a virus scanner that looks into connections) or a program that is gone already = no."""
    pid = owner(port, to)
    who = session(pid) if pid else None
    if not who or who == session(os.getpid()):
        return False
    return person(pid) != person(os.getpid())


# ---------------- the engine, also where Windows doesn't run scripts
def engine_there(since=0):
    """Our engine's program, or None. since = only one that began after this time."""
    import psutil
    name = os.path.basename(places.get("engine_exe") or "").lower()
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == name and name:
            try:
                if p.create_time() >= since and places.our_engine(p):
                    return p
            except psutil.Error:
                pass
    return None


def script(H, path, *more):
    """Runs one of our engine scripts. When Windows refuses or cripples it, the same is done here. H = home_server."""
    again = os.path.basename(path).lower() == "restart-engine.ps1"
    t = time.time()
    way = ["powershell", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-WindowStyle", "Hidden", "-File", path, *more] if places.mine else [sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine_start.py")] + (["--restart"] if again else [])
    try:
        p = subprocess.Popen(way, creationflags=0x08000000, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:                 # not even that may start
        p = None
    if not places.mine:
        threading.Thread(target=_after, args=(H, p, again, t), daemon=True).start()


def _after(H, p, again, t):
    import psutil
    try:
        end = time.monotonic() + PATIENCE
        while p and p.poll() is None and time.monotonic() < end:
            time.sleep(0.5)
        end = p.poll() if p else None
        if end in (2, 3, 4, 5) or end == 0 and engine_there():       # it has written down why not, or it is done (a crippled script can also end with 0 and have done nothing)
            return
        if engine_there(t - 2 if again else 0):
            return
        if p and p.poll() is None:
            for x in psutil.Process(p.pid).children(recursive=True) + [p]:
                x.kill()
        H.log("ENGINE: its start ended with %s, started here instead" % (p and p.poll()))
        direct(H, again, t)
    except Exception as e:
        H.log("ENGINE without the script: %s %s" % (type(e).__name__, e))


def direct(H, again, t):
    """The same as Start-Engine.ps1."""
    import psutil
    m = K32.CreateMutexW(None, False, "Local\\KryoSuiteEngine%d" % places.port("engine"))
    if K32.WaitForSingleObject(m, 5000) not in (0, 0x80):       # a script is at it after all
        return K32.CloseHandle(m)
    try:
        with H._ENGINE_MX:
            if H.state.get("quitting") or not again and H.engine_is_off() or engine_there(t - 2 if again else 0):
                return
            if again:
                if os.path.exists(H.ENGINE_OFF):
                    os.remove(H.ENGINE_OFF)
                H.engine_end()
            if places.listeners(places.port("engine")):
                return H.log("ENGINE: its port is in use, not started")
            logs = places.get("logs")
            os.makedirs(logs, exist_ok=True)
            err = os.path.join(logs, "llama-server.log")
            if os.path.exists(err) and os.path.getsize(err):
                os.replace(err, os.path.join(logs, "llama-server.before.log"))
            with open(err, "wb") as e, open(os.path.join(logs, "llama-server.out.log"), "wb") as o:
                q = subprocess.Popen([places.get("engine_exe"), "--models-preset", __import__("lostcard").path(places.get("models_ini"), os.path.join(places.get("data"), "run")), "--models-max", "1", "--host", "127.0.0.1", "--cors-origins", "localhost", "--port", str(places.port("engine")), "--no-webui"],
                                     stdin=subprocess.DEVNULL, stdout=o, stderr=e, creationflags=0x08000000, env={**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID"})
            places.record("engine", psutil.Process(q.pid))
            H.state["engine_start"] = time.time()
    finally:
        K32.ReleaseMutex(m)
        K32.CloseHandle(m)
