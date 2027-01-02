# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# start.py - what the Start menu entry runs. Setup not finished yet = the wizard, else KryoSuite itself. start.py --setup = the wizard again.
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import conf


def readme(cfg):
    """"KryoSuite readme" in the Start menu. A page on this PC, in the browser the person normally uses; nothing of KryoSuite starts for it."""
    p = os.path.join(cfg["home"], "web", "readme.html")
    if os.path.isfile(p):
        os.startfile(p)
        return True
    return False


def open_app(cfg):
    """Starts KryoSuite's own window with the icon. False = the program files aren't there."""
    opener = os.path.join(cfg["home"], "opener.py")
    if not os.path.isfile(opener):
        return False
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    if env.get("KRYO_NO_WINDOW"):       # an update while closing: the setup only wants to see that the new version runs
        subprocess.Popen([sys.executable, "-I", opener, "--server"], creationflags=0x08000000, cwd=cfg["home"], env=env, stdin=subprocess.DEVNULL)
        return True
    own = os.path.join(cfg["home"], "window", "KryoSuite.exe")      # there at once, and it starts the rest itself. It says itself when a part of Windows is missing
    if os.path.isfile(own):
        try:
            subprocess.Popen([own], cwd=cfg["home"], env=env, stdin=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    subprocess.Popen([sys.executable, "-I", opener], creationflags=0x08000000, cwd=cfg["home"], env=env, stdin=subprocess.DEVNULL)      # the file is gone, or Windows refuses it: says so and asks
    return True


def speaker():
    """Two clicks while the file is held: only the first of the waiting programs says it (places.py and places.ps1 use the same name). None = another one is first."""
    import ctypes, hashlib
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    h = k.CreateMutexW(None, False, "Local\\KryoSuiteHeld-" + hashlib.sha256(os.path.abspath(conf.path()).lower().encode("utf-8")).hexdigest()[:16])
    if ctypes.get_last_error() == 183:
        k.CloseHandle(ctypes.c_void_p(h))
        return None
    return lambda: k.CloseHandle(ctypes.c_void_p(h))


def plain_problem(text):
    """What went wrong, without folders and names, like the first-run report."""
    try:
        import first_report
        return first_report.Report.clean(None, text)
    except Exception:
        return "KryoSuite couldn't start, and the details can't be shown without names.\n"


def main():
    end, first = time.time() + float(os.environ.get("KRYOSUITE_WAIT") or 60), 0
    while True:
        try:
            cfg = conf.load()
            if first:
                first()
            break
        except conf.Busy:       # another program holds kryosuite.json: wait up to a minute, then say so
            first = speaker() if first == 0 else first
            if time.time() >= end:
                if first:
                    raise
                sys.exit(75)    # an earlier click is waiting, too, and says it
    if "--readme" in sys.argv and readme(cfg):
        return
    if cfg["setup"]["done"] and "--setup" not in sys.argv and open_app(cfg):
        return
    import wizard
    wizard.main(open_app)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                  # no window of ours is open yet: say it in a small box
        import ctypes, traceback
        full = getattr(e, "winerror", 0) in (39, 112) or getattr(e, "errno", 0) == 28
        try:
            conf.write(os.path.join(conf.ROOT, "data", "start-problem.txt"), plain_problem(traceback.format_exc()))
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, str(e) if isinstance(e, conf.Busy) else "The drive is full, so KryoSuite can't start. Please make some room and try again." if full else "KryoSuite couldn't start. Double-click the setup file again and choose Repair. Your chats and settings stay.", "KryoSuite", 0x30)
