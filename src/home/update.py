# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""update.py (P40) - KryoSuite looks for a newer KryoSuite. Asked is only one question: which is the newest version on KryoSuite's own page at GitHub (Microsoft). Nothing about the person, the PC or this version goes along.
The file is loaded quietly while nothing else runs, compared with its size and both checksums, and put in by a click or when KryoSuite is closed. The new setup does the changing and goes back by itself if the new version doesn't start.
update.json names the page; empty = nothing is ever asked. On the first install (places.mine) it only tells."""
import hashlib, json, os, re, subprocess, threading, time, urllib.error, urllib.parse, urllib.request

import about, places

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK, NOW = threading.RLock(), {"doing": "", "part": 0, "stop": False, "by_hand": False, "going": False, "step": "", "check": 0, "fault": ""}
PUT = threading.RLock()                # one update is put in at a time, however often somebody clicks
MODES = ("auto", "tell", "off")
WHYS = ("didn't answer", "answered as another version", "couldn't be put in", "a virus scanner stopped it", "an error", "by hand")      # Setup.cs says one of these
DAY, HOUR, FIRST, BIGGEST = 86400, 3600, 60, 4 << 30
EVERY, AGAIN = 4 * HOUR, 600          # while it is open; and the least time between two questions, however often it is opened (GitHub allows 60 an hour without a sign-in)
OPENED = threading.Event()
num = lambda v: tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:3])
K = None


class Not(Exception):
    """A plain sentence for the person."""


def start(k):
    global K
    K = k


def _set():
    try:
        with open(os.path.join(HERE, "update.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def page():
    """(where to ask, where files may come from) or None. A test may name a stand-in on this PC, nothing else."""
    r = str(_set().get("project") or "")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}", r):
        return None
    if os.environ.get("KRYO_NO_UPDATE") and not os.environ.get("KRYO_UPDATE_TEST"):
        return None                     # a test of something else asks nobody
    test = os.environ.get("KRYO_UPDATE_TEST") or ""
    if re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", test):
        return test + "/repos/%s/releases/latest" % r, test + "/%s/releases/download/" % r
    return "https://api.github.com/repos/%s/releases/latest" % r, "https://github.com/%s/releases/download/" % r


def _file():
    return os.path.join(folder(), "state.json")


def _load():
    try:
        with open(_file(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep(**new):
    with LOCK:
        d = _load(); d.update(new)
        os.makedirs(os.path.dirname(_file()), exist_ok=True)
        with open(_file() + ".new", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(_file() + ".new", _file())
        return d


def folder():
    return os.path.join(places.get("data"), "update")


DEFAULT = "auto"


def mode():
    m = _load().get("mode")
    return m if m in MODES else DEFAULT


def by_itself():
    """Can this KryoSuite be changed by the setup? The first install is not made by one."""
    return not places.mine and bool(about.number()) and "trial" not in about.number()


# ---------------------------------------------------------------- asking
def _get(url, most):
    q = urllib.request.Request(url, headers={"User-Agent": "KryoSuite", "Accept": "application/vnd.github+json" if "/repos/" in url else "*/*"})
    with urllib.request.urlopen(q, timeout=20) as r:
        b = r.read(most + 1)
    if len(b) > most:
        raise Not("The answer was longer than it should be.")
    return b


def newest():
    """What stands on the page: {"n", "file", "bytes", "sha256", "url", "sums", "news"}, or None when there is nothing newer. Raises OSError without internet, Not when something isn't as it should be."""
    at = page()
    if not at:
        return None
    try:
        d = json.loads(_get(at[0], 2 << 20))
    except urllib.error.HTTPError as e:
        if e.code == 404:               # the page is private, or has no release yet
            return None
        raise
    except ValueError:
        raise Not("The answer couldn't be read.") from None
    m = re.fullmatch(r"v?(\d+\.\d+\.\d+)", str(d.get("tag_name") or "")) if isinstance(d, dict) else None
    if not m or d.get("draft") or d.get("prerelease") or num(m[1]) <= num(about.number()):
        return None                     # "latest" there goes by date, so the numbers are compared here
    n = m[1]; want = "KryoSuite-Setup-%s-x64.exe" % n; a = {x.get("name"): x for x in d.get("assets") or [] if isinstance(x, dict)}; f = a.get(want)
    if not f or "SHA256SUMS.txt" not in a:
        return None                     # still being put up
    size, dig, base = f.get("size"), re.fullmatch(r"sha256:([0-9a-f]{64})", str(f.get("digest") or "")), at[1] + d["tag_name"] + "/"
    if type(size) is not int or not 0 < size < BIGGEST or not dig or f.get("browser_download_url") != base + want:
        raise Not("Something about the file on the page isn't right, so it wasn't loaded.")
    lines = [re.sub(r"^[-*] ", "", x.strip()) for x in str(d.get("body") or "").splitlines() if re.match(r"^[-*] ", x.strip())]
    return {"n": n, "file": want, "bytes": size, "sha256": dig[1], "url": base + want, "sums": base + "SHA256SUMS.txt", "news": [re.sub(r"\*\*|`|\[([^\]]*)\]\([^)]*\)", lambda m: m[1] or "", x)[:240] for x in lines[:12]]}


def busy():
    """Why nothing may be loaded or changed right now, or ''."""
    import gamemode, leave
    if gamemode.on() or gamemode.busy():
        return "The PC is freed up for a game" if gamemode.on() else "The AI is working"
    return leave.busy() or ("A call is on" if in_a_call() else "")


def only_call():
    """Nothing but a call, or a microphone a program never lets go of: that holds back what KryoSuite does by itself, never the person's own click."""
    return busy() == "A call is on"


def in_a_call():
    """Windows itself notes when a program uses the microphone. Only yes or no is read, never which one."""
    import winreg
    def used(k):
        try:
            return winreg.QueryValueEx(k, "LastUsedTimeStop")[0] == 0 and winreg.QueryValueEx(k, "LastUsedTimeStart")[0] != 0
        except OSError:
            return False
    top = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
    for t in (top, top + r"\NonPackaged"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, t) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as s:
                        if used(s):
                            return True
        except OSError:
            pass
    return False


# ---------------------------------------------------------------- loading
def _sum(p, tell=None):
    h, at, size = hashlib.sha256(), 0, max(1, os.path.getsize(p))
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b); at += len(b)
            if tell:
                tell(at / size)
    return h.hexdigest()


def whole(v, tell=None):
    """Is the file there, and is it exactly the right one? Looked at after loading and once more right before it starts."""
    p = os.path.join(folder(), v["file"])
    try:
        return p if os.path.getsize(p) == v["bytes"] and _sum(p, tell) == v["sha256"] else ""
    except OSError:
        return ""


def _tidy(but=""):
    """Only our own setup files, in our own folder."""
    try:
        for n in os.listdir(folder()):
            if re.fullmatch(r"KryoSuite-Setup-\d+\.\d+\.\d+-x64\.exe(\.part)?", n) and not (but and n.startswith(but)):
                os.remove(os.path.join(folder(), n))
    except OSError:
        pass


def fetch(v):
    """Loads the setup. A broken line or a job in between: the next try goes on from the same place. -> True = there and right"""
    import shutil
    if whole(v):
        return True
    os.makedirs(folder(), exist_ok=True); _tidy(v["file"])
    sums = _get(v["sums"], 65536).decode("utf-8", "replace")
    if not re.search(r"(?m)^%s [ *]%s\s*$" % (v["sha256"], re.escape(v["file"])), sums):
        raise Not("The two checksums of the new version don't match, so it wasn't loaded.")
    p, part = os.path.join(folder(), v["file"]), os.path.join(folder(), v["file"] + ".part")
    if os.path.exists(p):
        os.remove(p)
    at = os.path.getsize(part) if os.path.exists(part) else 0
    if at > v["bytes"]:
        os.remove(part); at = 0
    if shutil.disk_usage(folder()).free < v["bytes"] - at + (3 << 30):
        raise Not("There isn't enough room for the new version: about %d GB have to be free." % -(-(v["bytes"] + (3 << 30)) // (1 << 30)))
    if at < v["bytes"]:
        q = urllib.request.Request(v["url"], headers={"User-Agent": "KryoSuite", **({"Range": "bytes=%d-" % at} if at else {})})
        with urllib.request.urlopen(q, timeout=30) as r:
            if urllib.parse.urlsplit(r.geturl()).scheme != "https" and not os.environ.get("KRYO_UPDATE_TEST"):
                raise Not("The download didn't come over a safe connection, so it was stopped.")
            if at and r.status != 206:
                at = 0
            with open(part, "r+b" if at else "wb") as f:
                f.seek(at); look = 0
                while at < v["bytes"]:
                    if NOW["stop"] or time.time() - look > 3 and (busy() and not (NOW.get("hand") and only_call()) or mode() == "off"):
                        return False
                    if time.time() - look > 3:
                        look = time.time()
                    b = r.read(min(1 << 20, v["bytes"] - at))
                    if not b:
                        raise OSError("the connection ended early")
                    f.write(b); at += len(b); NOW["part"] = at / v["bytes"]
    if os.path.getsize(part) != v["bytes"] or _sum(part) != v["sha256"]:
        os.remove(part)
        raise Not("The download was damaged and has been thrown away.")
    os.replace(part, p)
    return True


def look(by_hand=False):
    """One round: ask, and load if that is wanted. -> what the page shows"""
    with LOCK:
        if NOW["doing"]:
            return show()
        NOW.update(doing="asking", part=0, stop=False, hand=by_hand)
    try:
        try:
            v = newest(); _keep(asked=round(time.time()), found=v, said="", again=0, missed=0)
            if v and by_itself() and v["n"] not in (_load().get("failed") or []) and (mode() == "auto" and v["n"] != _load().get("skip") or by_hand) and (not busy() or by_hand and only_call()):
                NOW["doing"] = "loading"
                if fetch(v):
                    _keep(ready=v["n"])
        except Not as e:
            _keep(asked=round(time.time()), said=str(e), again=round(time.time()) + DAY, missed=0)
        except OSError as e:
            _keep(said="KryoSuite couldn't reach its page. It tries again by itself." if by_hand else "", again=round(time.time()) + HOUR, missed=round(time.time()))
            K.log("update: not reached (%s)" % type(e).__name__)
    finally:
        NOW.update(doing="", part=0)
    return show()


def row():
    """The new version while it is loading, in the words of the other downloads, or None."""
    if NOW["doing"] != "loading":
        return None
    v = _load().get("found")
    if not isinstance(v, dict):
        return None
    return {"id": "kryosuite", "own": True, "name": "KryoSuite %s" % v["n"], "state": "running", "done": int(NOW["part"] * v["bytes"]), "total": v["bytes"], "pace": 0, "left": None, "text": "The new version of KryoSuite", "chat": False, "gives": []}


def show():
    """For the page: numbers and plain sentences only."""
    d = _load(); v = d.get("found") if isinstance(d.get("found"), dict) else None; here = about.number()
    if v and num(v.get("n")) <= num(here):
        v = None
    fell = v and v["n"] in (d.get("failed") or []); skip = v and v["n"] == d.get("skip")
    ready = bool(v and d.get("ready") == v["n"] and by_itself() and not fell and os.path.isfile(os.path.join(folder(), v["file"])))
    return {"on": bool(page()), "here": here, "mode": mode(), "mode0": DEFAULT, "self": by_itself(), "new": v["n"] if v else "", "news": v["news"] if v else [], "ready": ready, "skip": bool(skip), "fell": bool(fell),
            "closing": bool(ready and d.get("closing") == v["n"]), "doing": NOW["doing"], "part": round(NOW["part"], 2), "asked": time.strftime("%d %b, %H:%M", time.localtime(d["asked"])) if d.get("asked") else "", "said": d.get("said") or "", "step": NOW["step"], "check": round(NOW["check"], 2), "fault": NOW["fault"],
            "call": bool(v and not ready and not skip and not fell and not NOW["doing"] and by_itself() and mode() == "auto" and only_call()),
            "line": bool(v and not skip and not fell and mode() != "off" and (ready or not by_itself() or mode() == "tell"))}


# ---------------------------------------------------------------- putting it in
def _run(v, closed=False):
    """The new version's own setup does it, in a window of its own that says what goes on. It closes this KryoSuite first, so it must not belong to it."""
    p = whole(v, lambda x: NOW.update(check=x))
    NOW["step"] = NOW["step"] and "start"
    if not p:
        _keep(ready="", closing=""); _tidy()
        raise Not("The new version isn't as it was when it was loaded, so it wasn't used. KryoSuite loads it again.")
    cmd = [p, "/update", "/close", "/dir=" + places.ROOT] + (["/closed"] if closed else [])          # closed by the person: it stays closed afterwards
    if os.environ.get("KRYO_UPDATE_TEST"):
        with open(os.environ["KRYO_UPDATE_TEST_RUN"], "w", encoding="utf-8") as f:
            json.dump(cmd, f)
        return None
    env = {k: x for k, x in os.environ.items() if not k.upper().startswith("KRYO")}
    try:
        return subprocess.Popen(cmd, cwd=os.path.dirname(places.ROOT), env=env, close_fds=True, creationflags=0x00000008 | 0x01000000)
    except OSError:                     # Windows doesn't let it leave the group: then inside of it
        return subprocess.Popen(cmd, cwd=os.path.dirname(places.ROOT), env=env, close_fds=True, creationflags=0x00000008)


def press(b):
    """The person's own click; nothing else gets here (nolimits.refuse, ourtab.box)."""
    do = b.get("do"); d = _load(); v = d.get("found") or {}
    if do == "mode" and b.get("mode") in MODES:
        _keep(mode=b["mode"])
        if b["mode"] == "off":
            NOW["stop"] = True
        return show()
    if do == "skip" and v.get("n"):
        NOW["stop"] = True
        _keep(skip="" if d.get("skip") == v["n"] else v["n"], closing=""); return show()
    if do == "look":
        if not NOW["doing"]:
            _keep(failed=[]); threading.Thread(target=look, args=(True,), daemon=True).start(); time.sleep(.2)
        return show()
    if do == "closing" and show()["ready"]:
        _keep(closing="" if d.get("closing") == v["n"] else v["n"]); return show()
    if do == "now" and (NOW["step"] or NOW["going"]):          # clicked again: the first click is being done
        return dict(show(), going=True)
    if do == "now" and show()["ready"]:
        why = busy()
        if why and b.get("now") is not True:
            return dict(show(), busy=why + ". Update anyway?")
        with PUT:
            if NOW["step"] or NOW["going"]:
                return dict(show(), going=True)
            NOW.update(step="check", check=0, fault="")
        t = threading.Thread(target=_put, args=(v,), daemon=True); t.start(); t.join(.3)          # the file is read once more in full, on a slow drive that takes a while: the answer doesn't wait for it
        return dict(show(), said=NOW["fault"]) if NOW["fault"] else dict(show(), going=True)
    return {"error": "not found"}


def _put(v):
    """The person clicked Update: check the file, start the setup, and say so when that fails."""
    try:
        p = _begin(v)
    except Not as e:
        NOW.update(step="", fault=str(e)); return
    except Exception as e:
        K.log("update: the setup didn't start (%s)" % type(e).__name__)
        NOW.update(step="", fault="The setup didn't start. Nothing was changed."); return
    NOW["step"] = ""
    if p is not None:                   # it closes this KryoSuite. Still here when it has ended: then it changed nothing
        p.wait(); K.log("update: the setup ended with %s and KryoSuite is still open" % p.returncode)
        NOW.update(step="", going=False, fault="The setup ended before it was done. Nothing was changed. You can try again.")


def _begin(v, closed=False):
    with PUT:
        if NOW["going"]:
            return None
        p = _run(v, closed); NOW["going"] = True
    _keep(closing="", tried=v["n"], since=about.number()); K.log("update: the setup of %s was started by the person" % v["n"])
    return p


def at_exit():
    """KryoSuite is being closed: the last step, and only when the person asked for it or lets it do so by itself."""
    try:
        s = show(); v = _load().get("found") or {}
        if not NOW["going"] and s["ready"] and not s["skip"] and (s["closing"] or s["mode"] == "auto") and not NOW["doing"]:
            _begin(v, True)
    except Exception as e:
        K.log("update at closing: " + type(e).__name__)


def back():
    """What the setup left behind when it put the old version back: said once, and that version isn't offered again."""
    p = os.path.join(folder(), "went-back.json")
    if places.mine or not os.path.isfile(p):
        return ""
    try:
        with open(p, encoding="utf-8-sig") as f:
            j = json.load(f); n = str(j.get("version") or ""); why = str(j.get("why") or "")
        os.remove(p)
    except (OSError, ValueError, AttributeError):
        return ""
    d = _load(); _keep(failed=sorted(set((d.get("failed") or []) + [n])), ready="", closing="", fell=n, why=why if why in WHYS else "not known"); _tidy()
    import problems; problems.note("update failed", "update", "install", said="%s was taken out again: %s" % (".".join(map(str, num(n))), why if why in WHYS else "not known"))
    if K: K.log("UPDATE went back: %s was taken out again, the reason: %s. This is %s." % (".".join(map(str, num(n))), why if why in WHYS else "not known", about.number() or "an own build"))
    return n


def last():
    """For the problem report: the update that was taken back, in the setup's own words. Only numbers and words from WHYS."""
    d = _load(); n = ".".join(map(str, num(d.get("fell")))) if isinstance(d.get("fell"), str) else ""
    return "Update to %s went back: %s" % (n, d["why"] if d.get("why") in WHYS else "reason not known") if n else ""


def opened():
    """The person opened KryoSuite, also when it was still running behind the closed window: the loop asks now and not at its next turn."""
    OPENED.set()


def due(d, t, fresh):
    """Is it time to ask? At every opening and every four hours while it is open. Without internet it waits an hour, but an opening tries at once. What wasn't right about a file on the page is left alone for a day."""
    last, missed = d.get("asked") or 0, d.get("missed") or 0
    if last > t or missed > t:          # the clock of the PC was set back
        return True
    if t < (d.get("again") or 0) and not (fresh and missed):
        return False
    return t - last > EVERY or fresh and t - max(last, missed) > AGAIN


def loop():
    """A minute after the start, at every opening, then every four hours. Nothing is asked while it is off or without a page."""
    time.sleep(float(os.environ.get("KRYO_UPDATE_TEST_WAIT") or FIRST)) if os.environ.get("KRYO_UPDATE_TEST") else time.sleep(FIRST)
    back(); n = about.number(); d = _load()
    if d.get("ready") and num(d["ready"]) <= num(n):
        _tidy(); _keep(ready="", closing="", found=None)
    OPENED.set()
    while not K.state.get("leaving"):
        try:
            fresh = OPENED.is_set(); OPENED.clear(); d, t = _load(), time.time(); v = d.get("found")
            waits = v and by_itself() and mode() == "auto" and d.get("ready") != v["n"] and v["n"] not in (d.get("skip"), *(d.get("failed") or [])) and num(v["n"]) > num(about.number())
            if page() and mode() != "off" and (due(d, t, fresh) or t >= (d.get("again") or 0) and waits and not busy()):
                look()
        except Exception as e:          # never a reason for anything else to stop
            K.log("update: " + type(e).__name__)
        OPENED.wait(1 if os.environ.get("KRYO_UPDATE_TEST") else 60)          # counted in waking time; after sleep the clock above says at once what is due
