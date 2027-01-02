# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# common.py - what the picture maker and the voice maker share. Standard library only. Talks to this PC only.
import json, msvcrt, os, re, select, socket, subprocess, sys, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NOWIN = 0x08000000
with open(os.environ["KRYO_MAKER"], encoding="utf-8-sig") as _f:
    CFG = json.load(_f)
WORK = os.path.normpath(CFG["work"])
os.makedirs(WORK, exist_ok=True)
AMD = CFG.get("maker") == "amd"         # which kind of card this maker was put together for
places = job_times = this_pc = anycard = filing = None
for _d in (os.path.join(CFG.get("app") or "", "home"), CFG.get("app") or ""):
    if os.path.isfile(os.path.join(_d, "places.py")):
        sys.path.insert(0, _d)
        try:
            import places
            import job_times
        except Exception:
            pass
        try:
            import this_pc
        except Exception:
            pass
        try:
            import filing
        except Exception:
            pass
        try:
            import anycard
        except Exception:
            pass
        sys.path.remove(_d)
        break
PORTS = {"app": 8200, "engine": 8080, "pictures": 8190, "comfy": 8188, "voice": 8191}


def port(name):
    if name in ("pictures", "voice", "video") and os.environ.get("KRYO_PORT"):
        return int(os.environ["KRYO_PORT"])
    return places.port(name) if places else PORTS[name]


def at(first, *more):
    """The folder for finished things and small files, as the app lays them out."""
    return places.at(first, *more) if places else os.path.join(WORK, first, *more)


def shelf(first, kind, words, ext, project=None):
    """A place in My Creations. None = a folder of its own was asked for, or this app is older: the maker does it its own way."""
    if not filing or os.path.normcase(os.path.abspath(os.environ.get("KRYO_OUT") or at(first))) != os.path.normcase(os.path.abspath(at(first))):
        return None
    try:
        return filing.place(kind, words, ext, project)
    except OSError:
        return None


def link(way, path, top):
    """The maker's own address of a file it made, and back."""
    mine = filing and filing.inside(path)
    return way + ("made/" if mine else "") + os.path.relpath(path, filing.ROOT if mine else top).replace("\\", "/")


def linked(rest, top):
    r = os.path.realpath(filing.ROOT if filing and rest.startswith("made/") else top); f = os.path.realpath(os.path.join(r, rest[5:] if filing and rest.startswith("made/") else rest))
    return f if f.startswith(r + os.sep) and os.path.isfile(f) else ""


def url(name):
    return "http://127.0.0.1:%d" % port(name)


def log(msg):
    """Times and kinds only, never anybody's words."""
    try:
        p = os.path.join(WORK, "maker.log")
        if os.path.exists(p) and os.path.getsize(p) > 2 << 20:
            os.replace(p, p + ".old")
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def note(kind, settings, secs):
    try:
        job_times.note(kind, settings, secs)
    except Exception:
        pass


_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open      # never through a proxy: everything is on this PC


def http(method, address, body=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    with _open(urllib.request.Request(address, data=data, method=method, headers={"Content-Type": "application/json"} if data else {}), timeout=timeout) as r:
        return r.read()


def listening(name):
    try:
        socket.create_connection(("127.0.0.1", port(name)), timeout=0.3).close()
        return True
    except OSError:
        return False


# ---------------- graphics cards ----------------
_amd = {"cards": [], "trouble": "not asked"}


def plain_env():
    """This program's settings without a choice of cards somebody made for other programs: with it, the numbers of the cards would mean others."""
    return {k: v for k, v in os.environ.items() if k.upper() not in ("HIP_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "GPU_DEVICE_ORDINAL")}


def _look_amd():
    """AMD's own part says which cards it can use, once for each start of a maker. Only the kind of card this maker's files were made for counts, so built-in graphics stay out."""
    if not _amd["cards"]:
        try:
            r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(os.path.dirname(os.path.abspath(__file__)), "start.py"), os.environ["KRYO_MAKER"], "look_amd.py"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300, creationflags=NOWIN, env=plain_env())
            d = json.loads(next(l for l in r.stdout.splitlines() if l.startswith("CARDS "))[6:])
            mine = [c for c in d["cards"] if c["family"] == CFG.get("family")]
            _amd.update(cards=mine, trouble=d["trouble"] or ("" if mine else "other card" if d["cards"] else "no card"))
        except StopIteration:
            _amd.update(trouble="ended")            # it went away without a word: the driver or a file it needs
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            _amd.update(trouble="no answer")
    return _amd["cards"]


def amd_trouble():
    """'' or why AMD's part found no card: not asked, no card, other card, ended, no answer, or the kind of error."""
    return "" if _amd["cards"] else _amd["trouble"]


def _amd_cards():
    try:
        now = {c["at"][0]: c for c in anycard.measured() if c["maker"] == "amd"}
    except Exception:
        now = {}
    try:
        called = {at[0]: d for d, at in anycard.pairs().items()}
    except Exception:
        called = {}
    out = []
    for c in _look_amd():
        m = now.get(c["bus"]) or (next(iter(now.values())) if len(now) == 1 else None)
        out.append({"index": c["index"], "id": str(c["index"]), "total": c["total"], "free": max(0, c["total"] - m["used"]) if m else c["total"], "maker": "amd", "name": c["name"], "app": called.get(m["at"][0] if m else c["bus"])})
    return out


def cards():
    """[{index, id, total, free}] in MB, asked from the driver. [] = no card this maker can use."""
    if AMD:
        return _amd_cards()
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,memory.total,memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20, creationflags=NOWIN)
        rows = [[x.strip() for x in l.split(",")] for l in r.stdout.splitlines() if l.count(",") == 3]
        return [{"index": int(a), "id": b, "total": int(c), "free": int(d)} for a, b, c, d in rows if c.isdigit() and d.isdigit()]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def pick(need):
    """The card for a job of this size: the smallest one that has room as things are, so a chat model elsewhere stays; else the biggest."""
    every = cards(); c = [x for x in every if x["id"] == (os.environ.get("KRYO_CARD") or CFG.get("card") or x["id"])] or ([] if os.environ.get("KRYO_CARD") else every)      # the wanted card has dropped out: another one does it
    ok = sorted((x for x in c if x["free"] >= need), key=lambda x: x["total"])
    return ok[0] if ok else max(c, key=lambda x: (x["total"], x["free"]), default=None)


def make_room(card, need, who):
    """Asks the app for the card, then lets the chat model step aside, only when there is no room as things are. It comes back by itself with the next question."""
    if not card:
        return
    if listening("app"):
        try:
            end = time.time() + 600
            while time.time() < end and json.loads(http("POST", url("app") + "/api/card", {"card": card.get("app") if AMD else "CUDA%d" % card["index"], "who": who}, timeout=90)).get("ok") is False:
                time.sleep(0.2)
        except Exception:
            pass
    free = lambda: next((x["free"] for x in cards() if x["id"] == card["id"]), 0)
    if free() >= need or not listening("engine"):
        return
    done = False
    try:
        for m in json.loads(http("GET", url("engine") + "/models", timeout=5)).get("data", []):
            if (m.get("status") or {}).get("value") in ("loaded", "loading"):
                http("POST", url("engine") + "/models/unload", {"model": m["id"]}, timeout=60)
                done = True
    except Exception as e:
        log("making room: %s" % type(e).__name__)
    for _ in range(40 if done else 0):         # the driver takes a moment
        if free() >= need:
            break
        time.sleep(0.25)


# ---------------- Stop ----------------
_asker = threading.local()


class Left(RuntimeError):
    """Whoever asked for this job has gone: Stop was pressed. Only for callers that said so with X-Kryo-End; a page that is closed doesn't end its job."""


def left():
    c = getattr(_asker, "line", None)
    if c is None:
        return False
    try:
        return bool(select.select([c], [], [], 0)[0]) and not c.recv(1, socket.MSG_PEEK)
    except (OSError, ValueError):
        return True


def still():
    if left():
        raise Left("Stopped.")


# ---------------- one thing at a time ----------------
class Turn:
    """One job at a time over all makers (they share maker.lock, which Windows opens again by itself when a program ends), and never next to a job of the app's Create page, which writes "create:" in its lock file and touches it every 5 seconds."""
    def __init__(self, state):
        self.lock, self.state, self.file = threading.Lock(), state, None

    def _other(self):
        p = at("stack", "engine.lock")
        try:
            with open(p, encoding="utf-8-sig", errors="replace") as f:
                return f.read(7) == "create:" and time.time() - os.path.getmtime(p) < 180
        except FileNotFoundError:
            return False
        except OSError:
            return True

    def _take(self):
        """Is it our turn among the makers?"""
        if self.file is None:
            p = at("stack", "maker.lock")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            self.file = open(p, "a+b")
        try:
            self.file.seek(0)
            msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def _give(self):
        f, self.file = self.file, None
        if f:
            f.close()                    # lets go of the lock too

    def __enter__(self):
        self.state["waiting"] += 1
        try:
            while not self.lock.acquire(timeout=0.5):
                still()
            try:
                while True:
                    still()
                    if not self._other() and self._take():
                        if not self._other():
                            break
                        self._give()     # the Create page began in between
                    time.sleep(0.3)
                self.state["busy"] = True
            except BaseException:
                self._give()
                self.lock.release()
                raise
        finally:
            self.state["waiting"] -= 1

    def __exit__(self, *a):
        self.state.update(busy=False, last=time.time())
        self._give()
        self.lock.release()


def remember(name):
    """The app can end us when this maker is removed, so that its files can go."""
    try:
        places.record(name)
    except Exception:
        pass


# ---------------- the door ----------------
class Server(ThreadingHTTPServer):
    """Server(("127.0.0.1", port), Handler): OSError when a program is there already. Python's own one lets two programs share a port on Windows."""
    allow_reuse_address = False

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def door(name, handler):
    """The maker's server, or a quiet end of this program when the same maker (or anything else) has the port already. Call it before anything is started or tidied up."""
    try:
        return Server(("127.0.0.1", port(name)), handler)
    except OSError:
        log("%s: port %d is taken, this second start ends" % (name, port(name)))
        print("already running", flush=True)
        sys.exit(0)


class Door(BaseHTTPRequestHandler):
    _other = None

    def elsewhere(self):
        """Another person signed in on this PC at the same time can reach this address, too. Asked once for each connection."""
        if self._other is None:
            try:
                self._other = this_pc.stranger(self.client_address[1], self.connection.getsockname()[1])
            except Exception:
                self._other = False
        return self._other

    def parse_request(self):       # only this PC's own pages and programs, never a web page from somewhere else
        if not super().parse_request():
            return False
        if self.elsewhere():
            self.close_connection = True
            self.send(403, {"error": this_pc.TAKEN})
            return False
        ok = r"(127\.0\.0\.1|localhost|\[::1\])(:\d+)?"
        host, origin = self.headers.get("Host") or "", self.headers.get("Origin")
        if re.fullmatch(ok, host) and (not origin or origin.lower() == "http://" + host.lower()) and self.headers.get("Sec-Fetch-Site") not in ("cross-site", "same-site"):          # P31: nor a page another program shows on this PC
            return True
        self.close_connection = True
        self.send_error(403, "Only this PC can use this")
        return False

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        for k, v in {"Content-Type": ctype, "Content-Length": str(len(body)), "Cache-Control": "no-store", **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        _asker.line = self.connection if self.headers.get("X-Kryo-End") else None
        return json.loads(b or b"{}")
