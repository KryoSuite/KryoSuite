# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# engine_start.py - starts, renews or ends this KryoSuite's chat engine (llama-server), only for this PC (127.0.0.1). The same rules as Start-Engine.ps1, without a hidden PowerShell.
#   (nothing) = start it when it isn't running      --restart = the list of models or the engine has changed      --stop = end it
# 0 done, 2 no engine here, 3 another program has its port, 4 switched off with Kill everything, 5 it ended by itself or didn't answer
import ctypes, json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import places
import lostcard


def note(text):
    try:
        os.makedirs(places.get("logs"), exist_ok=True)
        with open(os.path.join(places.get("logs"), "engine-start.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%S ") + text + "\n")
    except OSError:
        pass


def answers():
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://127.0.0.1:%d/health" % places.port("engine"), timeout=2) as r:
            return json.loads(r.read()).get("status") == "ok"
    except (OSError, ValueError, AttributeError):
        return False


def ours():
    """The one we started, or our port and our list of models, with what it has started. The program alone says nothing: it can be one the person uses themselves."""
    import psutil
    hit = []
    for p in psutil.process_iter(["name"]):
        try:
            if not (p.info["name"] or "").lower().startswith(("python", "powershell")) and (places.recorded("engine", p) or "llama" in (p.info["name"] or "").lower() or (p.info["name"] or "").lower() == os.path.basename(places.get("engine_exe") or "").lower()) and places.our_engine(p):
                hit += [p] + p.children(recursive=True)
        except psutil.Error:
            pass
    return hit


def stop():
    import psutil
    hit = ours()
    for p in hit:
        try:
            p.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(hit, timeout=10)
    return len(hit)


def end_starters():
    """Another start that is just under way goes first."""
    import psutil
    me = os.path.normcase(os.path.abspath(__file__))
    for p in psutil.process_iter(["name"]):
        try:
            if p.pid not in (os.getpid(), os.getppid()) and (p.info["name"] or "").lower().startswith("python") and any(os.path.normcase(x) == me for x in p.cmdline()):
                p.kill()
        except psutil.Error:
            pass


def start(again=False):
    import psutil
    exe, off, work = places.get("engine_exe"), places.at("work", "engine-off.txt"), os.path.dirname(places.at("work", "engine-off.txt"))
    if not exe or not os.path.isfile(exe):
        note("There is no engine on this PC yet: open the setup.")
        return 2
    lst = lostcard.path(places.get("models_ini"), os.path.join(places.get("data"), "run"))      # a card that has dropped out isn't in it
    k = ctypes.WinDLL("kernel32")
    k.CreateMutexW.restype = ctypes.c_void_p
    m = ctypes.c_void_p(k.CreateMutexW(None, False, "Local\\KryoSuiteEngine%d" % places.port("engine")))
    if k.WaitForSingleObject(m, 75000) not in (0, 0x80):
        k.CloseHandle(m)
        return 0                                 # somebody else is starting it
    try:
        if again:
            try:
                os.remove(off)
            except OSError:
                pass
            if not places.running():
                stop()
                note("KryoSuite is closed: its engine starts with it")
                return 0
            all_ = ours(); pids = {p.pid for p in all_}          # the engine itself, not the model it has loaded since: that one is always newer than the list
            new = [p for p in all_ if p.ppid() not in pids and os.path.normcase(p.exe()) == os.path.normcase(os.path.abspath(exe)) and p.create_time() > os.path.getmtime(lst) and lostcard.used(p) in ("", os.path.normcase(os.path.abspath(lst)))]
            if new and answers():
                note("the engine has the new list already")
                return 0
            stop()
        there = places.listeners(places.port("engine"))
        if there and not any(places.our_engine(p) for p in there):
            note("PROBLEM: another program (%s) is using port %d. The engine was not started." % (there[0].name(), places.port("engine")))
            return 3
        if there and answers():
            note("engine already running")
            return 0
        if os.path.exists(off):
            note("switched off with Kill everything: not started")
            return 4
        logs = places.get("logs"); os.makedirs(logs, exist_ok=True); os.makedirs(work, exist_ok=True)
        err = os.path.join(logs, "llama-server.log")
        if os.path.exists(err) and os.path.getsize(err):
            os.replace(err, os.path.join(logs, "llama-server.before.log"))
        with open(err, "wb") as e, open(os.path.join(logs, "llama-server.out.log"), "wb") as o:
            q = subprocess.Popen([exe, "--models-preset", lst, "--models-max", "1", "--host", "127.0.0.1", "--cors-origins", "localhost", "--port", str(places.port("engine")), "--no-webui"],
                                 stdin=subprocess.DEVNULL, stdout=o, stderr=e, creationflags=0x08000000, env={**os.environ, "CUDA_DEVICE_ORDER": "PCI_BUS_ID"})      # card numbers as the driver counts them, like in models.ini
        places.record("engine", psutil.Process(q.pid))
        end = time.time() + 60
        while time.time() < end and q.poll() is None and not answers():
            time.sleep(0.5)
        if q.poll() is None and answers():
            note("engine started (a model loads with the first question)")
            return 0
        note("PROBLEM: the engine %s, see llama-server.log" % ("ended by itself" if q.poll() is not None else "did not answer within 60 s"))
        return 5
    except (OSError, psutil.Error) as e:
        note("ERROR %s %s" % (type(e).__name__, e))
        return 1
    finally:
        k.ReleaseMutex(m)
        k.CloseHandle(m)


STARTER = "Local\\LocalAIEngineStarter"          # the first install's start script holds the same lock, so only one of them starts it


def keep_logs(logs, most=60):
    """The logs of the last runs stay in logs\\engine."""
    import shutil
    d = os.path.join(logs, "engine"); os.makedirs(d, exist_ok=True)
    for n in ("llama-server.log", "llama-server.out.log"):
        f = os.path.join(logs, n)
        if os.path.isfile(f) and os.path.getsize(f):
            shutil.copy2(f, os.path.join(d, n[:-4] + time.strftime("-until-%Y-%m-%d_%H%M%S.log", time.localtime(os.path.getmtime(f)))))
    for f in sorted((x.path for x in os.scandir(d) if x.name.endswith(".log")), key=os.path.getmtime, reverse=True)[most:]:
        try:
            os.remove(f)
        except OSError:
            pass


def start_mine():
    """The first install: the same steps as its Start-Local-AI-Engine.ps1, which stays for the sign-in and for starting by hand. 0 = it runs or somebody else is starting it."""
    exe, port, logs = places.get("engine_exe"), places.port("engine"), places.get("logs")

    def say(text):
        try:
            with open(os.path.join(logs, "launcher-engine.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%dT%H:%M:%S ") + text + "\n")
        except OSError:
            pass
    if not exe or not os.path.isfile(exe):
        say("PROBLEM the engine's program isn't there")
        return 2
    k = ctypes.WinDLL("kernel32"); k.CreateMutexW.restype = ctypes.c_void_p
    m = ctypes.c_void_p(k.CreateMutexW(None, False, STARTER))
    if k.WaitForSingleObject(m, 0) not in (0, 0x80):
        k.CloseHandle(m)
        return 0
    try:
        end = time.time() + 20
        while not answers() and places.listeners(port) and time.time() < end:      # it may be starting still
            time.sleep(1)
        if answers():
            say("engine already running")
            return 0
        there = places.listeners(port)
        if there:
            say("PROBLEM: another program (%s) is using port %d. The engine was not started." % (there[0].name(), port))
            return 3
        keep_logs(logs)
        with open(os.path.join(logs, "llama-server.log"), "wb") as e, open(os.path.join(logs, "llama-server.out.log"), "wb") as o:
            q = subprocess.Popen([exe, "--models-preset", lostcard.path(places.get("models_ini"), os.path.join(places.get("data"), "run")), "--models-max", "1", "--host", "127.0.0.1", "--cors-origins", "localhost", "--port", str(port), "--no-webui"],
                                 stdin=subprocess.DEVNULL, stdout=o, stderr=e, creationflags=0x08000000)
        end = time.time() + 60
        while time.time() < end and q.poll() is None and not answers():
            time.sleep(0.5)
        good = q.poll() is None and answers()
        say("engine started (model loads on first request)" if good else "PROBLEM the engine %s" % ("ended by itself" if q.poll() is not None else "did not answer within 60 s"))
        return 0 if good else 5
    except Exception as x:
        say("ERROR %s %s" % (type(x).__name__, x))
        return 1
    finally:
        k.ReleaseMutex(m)
        k.CloseHandle(m)


if __name__ == "__main__":
    if places.mine:                              # renewing and ending it is done by its own scripts there
        sys.exit(start_mine() if sys.argv[1:] == ["--mine"] else 0)
    if "--stop" in sys.argv:
        end_starters()
        stop()
        sys.exit(0)
    sys.exit(start("--restart" in sys.argv))
