# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# get.py - fetches one offer: only after the person's click, goes on where a broken download stopped, checks room and checksum. Also takes the same files from a folder (USB drive).
# Nothing about the person or the PC is sent; the publisher's server sees a normal download.
import collections, hashlib, json, os, re, socket, ssl, subprocess, threading, time, urllib.error, urllib.parse, urllib.request, zipfile, zlib
import pc
import os as _o, sys as _s; _s.path += [x for x in (_o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))), *p) for p in (("app", "home"), ("home",))) if _o.path.isfile(_o.path.join(x, "sizes.py")) and x not in _s.path]      # LAST: the setup's own files win
import sizes  # one way of counting GB

CHUNK = 1 << 20
SPARE = 2 << 30          # bytes that stay free on the drive
PART = ".kryosuite-part"      # an unfinished download of ours; a .part of another program is never touched
WAIT = (1, 3, 8, 20, 30)     # seconds before each new try
PAUSE = 300                  # a server that asks for a pause gets it, up to this long
SOON = 60                    # nothing has arrived at all: it tries by itself for about this long before a person has to click (10 was less than one short dropout). Without internet three quarters of it
MANY = 6                     # connections at once for one big file: a publisher often gives each one only a part of what the line can do. A small PC takes 3
SEG, FROM = 8 << 20, 48 << 20        # one connection fetches pieces of this size; with less than FROM to go one connection is enough
LAST = {}                    # publisher -> when the last piece from there arrived


class Stop(Exception):
    pass


class Fail(Exception):
    """str = a plain sentence for the person."""


class Offline(Fail):
    """No way to the publisher: the person can bring the files another way."""


SLOW = 10                # seconds without a single byte = the line is dead, try again
SLEPT = 60               # seconds missing between two looks at the clock = the PC was asleep


def room(files, dest, unpack=False):
    """(bytes still to fetch, bytes needed on the drive, bytes free there)"""
    left = 0
    for f in files:
        p = os.path.join(dest, f["file"])
        have = os.path.getsize(p) if os.path.exists(p) else os.path.getsize(p + PART) if os.path.exists(p + PART) else 0
        left += max(0, f["bytes"] - have)
    return left, left + (sum(f["bytes"] for f in files) * 3 if unpack else 0) + SPARE, pc.free_bytes(dest)      # an engine takes about three times its zip


def _sum(path, stop=lambda: False):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(4 * CHUNK):
            if stop():
                raise Stop
            h.update(b)
    return h


def _open(url, at, end=None):
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" and u.hostname != "127.0.0.1":
        raise Fail("This address isn't safe, so nothing was fetched.")
    r = urllib.request.Request(url, headers={"User-Agent": "KryoSuite-Setup", **({"Range": "bytes=%d-%s" % (at, end - 1 if end else "")} if at or end else {})})
    try:
        return urllib.request.urlopen(r, timeout=SLOW)
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLCertVerificationError):
            _roots(url)
            return urllib.request.urlopen(r, timeout=SLOW, context=ssl.create_default_context())
        raise


def _roots(url):
    """A fresh Windows fetches its list of trusted publishers only when one of its own programs asks. Its own curl asks here, checked as always; nothing is switched off."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")
    if os.path.exists(exe):
        subprocess.run([exe, "-sIL", "--max-time", "20", "-o", "NUL", url], creationflags=0x08000000, stdin=subprocess.DEVNULL)


class _One(Exception):
    """This server doesn't want several connections, or doesn't give the piece that was asked for."""


def _many():
    """A small PC has less memory for pieces that wait for their turn. No limit on the speed."""
    try:
        import psutil
        small = psutil.virtual_memory().total < 9 << 30
    except Exception:
        small = False
    return min(MANY, 3) if small or (os.cpu_count() or 1) <= 4 else MANY


class _Lines:
    """Reads like one download, but the pieces come over several connections. They are handed out in order, so the half file on the drive always is one right piece from the start
    and its checksum is taken on the way. Pieces that came too early wait in memory, a few at most: a slow drive slows the connections, not the PC."""
    status = 206

    def __init__(self, url, first, at, end, n, stop):
        self.url, self.now, self.end, self.stop = url, first.geturl(), end, stop
        self.c, self.next, self.head, self.rows, self.bad, self.over, self.best, self.ahead = threading.Condition(), at, at, {}, None, False, 0, (n + 2) * SEG
        self.open = {first}
        for i in range(n):
            threading.Thread(target=self._work, args=(first if not i else None,), name="kryo-line %d" % i, daemon=True).start()

    def _piece(self, a, b):
        """One answer that really is this piece. An address the publisher signed for a while is asked for again when it has run out."""
        for u in dict.fromkeys((self.now, self.url)):
            try:
                r = _open(u, a, b)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 404, 410) and u != self.url:
                    continue
                if e.code in (403, 429, 503):
                    raise _One from e
                raise
            if not _right(r, a, b):
                r.close()
                raise _One
            self.now = r.geturl()
            return r

    def _work(self, r):
        try:
            while True:
                with self.c:
                    while not self.over and self.next < self.end and self.next - self.head >= self.ahead:
                        self.c.wait(1)
                    if self.over or self.next >= self.end:
                        return
                    a = self.next
                    b = self.next = min(self.end, a + SEG)
                    row = self.rows[a] = [b, collections.deque()]
                tries, again = 0, False
                while a < b:
                    try:
                        r = r or self._piece(a, b)
                        with self.c:
                            self.open.add(r)
                            if self.over:
                                return
                        t, had = time.time(), a
                        while a < b:
                            x = r.read(min(CHUNK >> 2, b - a))
                            if not x:
                                raise OSError("the connection ended early")
                            a += len(x)
                            s = time.time() - t
                            with self.c:
                                if self.over:
                                    return
                                row[1].append(x)
                                self.c.notify_all()
                                if s > .3:
                                    self.best = max(self.best * .999, (a - had) / s)
                                lame = s > 3 and not again and (a - had) / s < self.best / 4
                            if lame and a < b:           # far behind the others: a new connection is often quick again
                                again = True
                                break
                    except OSError as e:
                        if isinstance(e, urllib.error.HTTPError) and e.code < 500 or isinstance(getattr(e, "reason", None), socket.gaierror) or tries == 2 or self.over:
                            raise
                        tries += 1
                        time.sleep(.3)
                    finally:
                        if r:
                            with self.c:
                                self.open.discard(r)
                            r.close()
                            r = None
        except Exception as e:                           # said by read(), in the thread that waits for it
            with self.c:
                self.bad = self.bad or e
                self.c.notify_all()

    def read(self, n):
        with self.c:
            while True:
                row = self.rows.get(self.head - getattr(self, "into", 0))
                if row and row[1]:
                    x = row[1].popleft()
                    if len(x) > n:
                        row[1].appendleft(x[n:])
                        x = x[:n]
                    self.head, self.into = self.head + len(x), getattr(self, "into", 0) + len(x)
                    if self.head == row[0]:
                        del self.rows[self.head - self.into]
                        self.into = 0
                    self.c.notify_all()
                    return x
                if self.bad:
                    raise self.bad
                if self.stop():
                    raise Stop
                self.c.wait(.2)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        with self.c:
            self.over = True
            left = list(self.open)
            self.rows.clear()
            self.c.notify_all()
        for r in left:                                   # a thread that waits for bytes wakes up at once
            try:
                r.fp.raw._sock.shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError):
                pass


def _right(r, a, b):
    return r.status == 206 and (r.headers.get("Content-Range") or "").startswith("bytes %d-%d/" % (a, b - 1))


def _line(url, at, end, stop, many):
    """The whole rest over one connection, or the first piece of several."""
    n = _many() if many and end - at >= FROM else 1
    if n < 2:
        return _open(url, at)
    try:
        r = _open(url, at, min(end, at + SEG))
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 503):
            raise _One from e
        raise
    if r.status == 200:                                  # it gives the whole file only: then this is it
        return r
    if not _right(r, at, min(end, at + SEG)):
        r.close()
        raise _One
    return _Lines(url, r, at, end, n, stop)


class Pace:
    """How fast it comes now: bytes a second over the last half minute. A time without the line or with the PC asleep doesn't count."""
    def __init__(self):
        self.rows, self.away = collections.deque(), 0

    def add(self, done, now=None):
        now = (time.time() if now is None else now) - self.away
        if self.rows and now - self.rows[-1][0] > SLOW:
            self.away += now - self.rows[-1][0] - 1
            now = self.rows[-1][0] + 1
        if self.rows and done < self.rows[-1][1]:
            self.rows.clear()
        if not self.rows or now - self.rows[-1][0] >= .5:
            self.rows.append((now, done))
        while len(self.rows) > 2 and now - self.rows[0][0] > 30:
            self.rows.popleft()

    def speed(self):
        a, b = (self.rows[0], self.rows[-1]) if self.rows else ((0, 0), (0, 0))
        return (b[1] - a[1]) / (b[0] - a[0]) if b[0] - a[0] > 4 else 0


def pace(s):
    return sizes.pace(s)


def fetch(f, dest, tell=lambda done: None, stop=lambda: False, source=None, word=lambda text: None, waits=WAIT):
    """One file {"file", "bytes", "sha256", "url"} into dest. source = folder that has it already (USB drive). word = says what is going on when nothing arrives."""
    if os.path.basename(f["file"]) != f["file"]:
        raise Fail("The list of downloads has a wrong file name.")
    os.makedirs(dest, exist_ok=True)
    p, part = os.path.join(dest, f["file"]), os.path.join(dest, f["file"] + PART)
    if os.path.exists(p):
        if os.path.getsize(p) == f["bytes"] and _sum(p, stop).hexdigest() == f["sha256"]:
            tell(f["bytes"])
            return p
        raise Fail("There is already a different file named %s in that folder. It wasn't touched. Choose another folder." % f["file"])
    tries, moved, h, known, clock, many, shut = 0, False, None, -1, time.time(), True, 0
    start, host = time.time(), urllib.parse.urlparse(f.get("url") or "").netloc
    good = time.time() - LAST.get(host, 0) < 600        # the file before this one came from there: as patient as ever
    while True:
        at = os.path.getsize(part) if os.path.exists(part) else 0
        if at > f["bytes"]:
            os.remove(part)
            at = 0
        if h is None or known != at:                   # what lies there from an earlier time is read once, not after every broken line
            if at > 200 * CHUNK:
                word("Checking what has already arrived")
            h = _sum(part, stop) if at else hashlib.sha256()
        begun, offline, silent, pause = at, False, True, None
        clock = time.time()
        try:
            if at < f["bytes"]:
                if source:
                    r = open(os.path.join(source, f["file"]), "rb")
                    r.seek(at)
                else:
                    r = _line(f["url"], at, f["bytes"], stop, many)
                    if at and r.status != 206:                  # this server can't go on in the middle: from the start
                        at, h = 0, hashlib.sha256()
                with r, open(part, "r+b" if at else "wb") as out:
                    out.seek(at)
                    while at < f["bytes"]:
                        if stop():
                            raise Stop
                        b = r.read(min(CHUNK, f["bytes"] - at))
                        if not b:
                            raise OSError("the connection ended early")
                        out.write(b)
                        h.update(b)
                        at += len(b)
                        known, clock = at, time.time()
                        LAST[host] = clock
                        tell(at)
            if h.hexdigest() != f["sha256"]:
                os.remove(part)
                raise Fail("The download was damaged and has been removed. Please try again.")
            if os.path.lexists(p):
                raise Fail("Meanwhile somebody else put a file named %s in that folder. It wasn't touched. Move it away and try again." % f["file"])
            os.rename(part, p)              # never over a file that is there
            return p
        except _One:
            many = False                                 # the rest over one connection, at once
            continue
        except urllib.error.HTTPError as e:
            if e.code == 416:
                os.remove(part)
            elif e.code in (401, 403) and at and shut < 2:          # the address it was sent to ran out on the way: the file itself is asked for again
                shut += 1
            elif e.code in (401, 403):          # refused isn't gone
                raise Fail("The publisher's server didn't let KryoSuite have this file. Most of the time that means it is only for people who sign in there or accept its terms. KryoSuite uses no accounts: download it with your browser, then choose \"A file on this PC\". Or choose another one.") from e
            elif e.code in (404, 410):
                raise Fail("The publisher doesn't offer this file any more. Choose another one.") from e
            why, silent = "the publisher's server has a problem", False
            if e.code == 429:
                why = "the publisher's server gets too many downloads from this connection right now"
                s = str(e.headers.get("Retry-After") or "").strip()
                pause = min(int(s), PAUSE) if s.isdigit() else 0
        except OSError as e:
            if getattr(e, "winerror", 0) in (39, 112) or e.errno == 28:
                raise Fail("The drive is full. Make room and click again: it goes on where it stopped.") from e
            if source:
                raise Fail("The file couldn't be read from that folder. Is the USB drive still plugged in?") from e
            why = "the connection broke"
            r = getattr(e, "reason", e)
            if isinstance(r, socket.gaierror) or getattr(r, "winerror", 0) in (10050, 10051, 10065):       # no way out of this PC: waiting a minute helps nobody
                offline = True
                why = "this PC isn't online, or the publisher can't be reached"
        if at > begun:
            tries, moved = 0, True                       # it moved on: count from the start again
        if time.time() - clock > SLEPT:
            tries, start = 0, time.time()                # the PC was asleep; the line needs a moment to come back
        most = len(waits) + 10 if moved else len(waits)       # a download that was running is worth more patience
        wait = waits[min(tries, len(waits) - 1)]
        if tries >= most or tries and silent and not (moved or good) and time.time() - start + wait > (SOON * .75 if offline else SOON):
            raise Offline("It stopped because %s. What has arrived is kept: click again later and it goes on from there." % why)
        tries += 1
        wait = max(wait, pause or 0)
        word("%s Trying again by itself, %d of %d" % ("This PC isn't online." if offline else "The publisher's server asked for a pause." if pause is not None else "The connection dropped.", tries, most))
        clock = time.time()
        for _ in range(int(wait * 10)):
            if stop():
                raise Stop
            time.sleep(0.1)
            if time.time() - clock > SLEPT:
                tries, start = 0, time.time()
            clock = time.time()


def move(a, b, tries=10):
    """A whole folder or nothing, never over something. Tried for two seconds: a virus scanner may still be reading new files."""
    for k in range(tries):
        try:
            return os.rename(a, b)
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(0.2)


CODE = (".exe", ".dll")
LIST = "kryosuite-engine-files.json"          # what came out of the publisher's zips: {place in the folder: [size, CRC-32]}
HALF = "unfinished or changed engine files"   # the folder in set-aside for files with an engine file's name but not its content
BUSY = ".changing"                            # llama.changing is there only while KryoSuite changes the engine. Without it llama.new, .old and .done are somebody's own copies
WORD = "KryoSuite is changing the engine. This file goes away by itself.\n"
NOTES = []                                    # sentences for the person, taken by the wizard


def _x(p):
    """The long way to write a path: then Windows also finds names that end in a dot or a space, and very long ones."""
    p = p if p.startswith("\\\\?\\") else os.path.abspath(p)
    return p if p.startswith("\\\\?\\") else "\\\\?\\UNC" + p[1:] if p.startswith("\\\\") else "\\\\?\\" + p


def _link(p):
    return os.path.islink(p) or os.path.isjunction(p)


def _mark(p):
    """[size, CRC-32] of a file"""
    n = 0
    with open(p, "rb") as f:
        while b := f.read(4 * CHUNK):
            n = zlib.crc32(b, n)
        return [f.tell(), n]


def _known(p):
    """Our list, or None when this isn't one."""
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return {os.path.normcase(k): [int(v[0]), int(v[1])] for k, v in d.items()}
    except (OSError, ValueError, AttributeError, TypeError, IndexError, KeyError):
        return None


def _sort(folder):
    """({files that came out of the zips: [size, CRC-32]}, [everything else], {those of it that only have an engine file's name}) as places inside the folder.
    Only what is on our list with the same size and content is ours. A link counts as one thing and is never followed."""
    folder = _x(folder)
    known = _known(os.path.join(folder, LIST))
    ours, theirs, half = {}, [], set()

    def bad(e):                    # a folder that can't be read: better stop than overlook something in it
        raise e
    for d, sub, fs in os.walk(folder, onerror=bad):
        links = [s for s in sub if _link(os.path.join(d, s))]
        sub[:] = [s for s in sub if s not in links]
        for n in fs + links:
            p = os.path.join(d, n)
            r = p[len(folder) + 1:]
            k = (known or {}).get(os.path.normcase(r))
            if r == LIST and known is not None:
                continue
            if k and n in fs and not _link(p) and os.path.getsize(p) == k[0] and _mark(p) == k:
                ours[r] = k
            else:
                theirs.append(r)
                if k or r.endswith(PART) and os.path.normcase(r[:-len(PART)]) in (known or {}):
                    half.add(r)
    return ours, theirs, half


def _empty(folder):
    """Takes away folders with nothing in them."""
    for d, _, _ in os.walk(_x(folder), topdown=False):
        try:
            if not _link(d):
                os.rmdir(d)
        except OSError:
            pass


def _drop(folder, ours, aside):
    """Deletes files of ours. Each one first goes to set-aside and is compared there once more: if it was exchanged meanwhile, it stays there."""
    folder, aside, left = _x(folder), _x(aside), False
    for r, k in ours.items():
        p, to = os.path.join(folder, r), os.path.join(aside, r)
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            move(p, to, 2)
        except OSError:
            left = True
            continue
        try:
            if _link(to) or not os.path.isfile(to) or _mark(to) != k:
                continue
            os.chmod(to, 0o600)
            os.remove(to)
        except OSError:                              # still running: back to its place, for the next time
            left = True
            try:
                move(to, p)
            except OSError:
                pass
    p = os.path.join(folder, LIST)
    if not left and _known(p) is not None:           # as long as one of ours is still there, the list has to say so
        try:
            os.remove(p)
        except OSError:
            pass
    _empty(folder)
    _empty(aside)


def _aside(dest):
    """A new place for the person's files, in the folder the setup program uses for that too."""
    p = os.path.join(os.path.dirname(dest), "set-aside", time.strftime("%Y%m%d-%H%M%S") + "-engine")
    k = 1
    while os.path.lexists(p if k == 1 else "%s-%d" % (p, k)):
        k += 1
    return p if k == 1 else "%s-%d" % (p, k)


def _rescue(folder, dest):
    """Empties a folder that is done with. What didn't come from the zips is the person's: it goes back to the same place in dest, so a model there is still found.
    Only if that place is taken, or it is a program or library beside the engine's own (the engine would load it), it goes to set-aside. -> that place or None
    If one thing can't be moved, all go back where they were, nothing is deleted, and the error is raised."""
    ours, theirs, half = _sort(folder)
    aside, moved = _aside(dest), []
    box = os.path.dirname(aside)
    own_box = not os.path.lexists(box)
    x, xd, xa = _x(folder), _x(dest), _x(aside)
    code = {os.path.normcase(d) for d, _, fs in os.walk(xd) if any(f.lower().endswith(CODE) for f in fs)}         # where the new engine's own programs are
    try:
        for r in theirs:
            a, to = os.path.join(x, r), os.path.join(xd, r)
            twin = None
            if os.path.isfile(a) and not _link(a):
                for p in (to, os.path.join(_x(os.path.dirname(dest)), "runtime", "python", os.path.basename(r))):
                    if os.path.isfile(p) and os.path.getsize(a) == os.path.getsize(p):
                        k = _mark(p)
                        twin = twin or (k if _mark(a) == k else None)
            if twin:                                # the very same file is in the new folder already, or it is a copy of ours (Microsoft's files, see vc.py)
                ours[r] = twin
                continue
            up = os.path.dirname(to)
            beside = r.lower().endswith(CODE) and os.path.normcase(up) in code
            while not os.path.lexists(up):
                up = os.path.dirname(up)
            if r in half:
                to = os.path.join(xa, HALF, r)
            elif beside or not os.path.isdir(xd) or os.path.lexists(to) or not os.path.isdir(up) or _link(up):
                to = os.path.join(xa, r)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            move(a, to)
            moved.append((a, to))
    except OSError:
        for a, to in reversed(moved):
            move(to, a)
        _empty(aside)
        raise
    _drop(folder, ours, aside)
    if own_box:
        try:
            os.rmdir(box)                           # only when nothing is in it
        except OSError:
            pass
    return aside if os.path.isdir(aside) else None


def _tidy(folder, dest):
    """As _rescue, for a folder we were filling: if something can't be moved now, it stays until the next start."""
    try:
        aside = _rescue(folder, dest) if os.path.isdir(folder) else None
    except OSError:
        return
    if aside:
        NOTES.append("Files that aren't the engine's own, or aren't complete, were in its folder. They are now in %s." % aside)


def _busy(dest):
    """Is a change of the engine by KryoSuite under way, or was one cut off?"""
    try:
        with open(dest + BUSY, encoding="utf-8") as f:
            return f.read(200) == WORD
    except (OSError, ValueError):
        return False


def _own(p, dest):
    """Does this folder belong to the change under way? Ours were there before it, or were made right at its start. A copy somebody makes after a power cut is younger."""
    try:
        return os.path.isdir(p) and os.stat(p).st_birthtime <= os.stat(dest + BUSY).st_mtime + 60
    except OSError:
        return False


def _over(dest, left=(".new", ".old", ".done")):
    """The change is over, when nothing of it is left."""
    if _busy(dest) and not any(os.path.lexists(dest + e) for e in left):
        try:
            os.remove(dest + BUSY)
        except OSError:
            pass


def recover(dest):
    """A change of the engine was cut off (the PC went off): finish it or take it back. No change under way = nothing is touched, whatever the folders are called."""
    new, old, done = dest + ".new", dest + ".old", dest + ".done"
    if not _busy(dest) or any(_link(p) for p in (dest, new, old, done)):
        return
    mine, both, put_back = _own(new, dest), _own(done, dest), _own(old, dest) or os.path.isdir(old) and not os.path.isdir(dest)
    if put_back:                                       # the new engine wasn't tried to the end: the one from before comes back
        if os.path.isdir(dest):
            if mine:
                _tidy(new, dest)
            _strangers(dest, (".new",))
            move(dest, new)
            mine = True
        move(old, dest)
        NOTES.append("The change of the engine was cut off, so the engine from before is in use again, in %s." % dest)
    if both:                                           # the new one was good; the person's files were being put back
        _tidy(done, dest)
    if mine:
        _tidy(new, dest)
    _over(dest, ())                                    # always: what can't be moved now counts as somebody's from here on, and no later copy is taken for ours


def _strangers(dest, names=(".new", ".old", ".done", BUSY)):
    """Somebody's own copies that have the names we need: whole into set-aside."""
    there = [p for p in (dest + e for e in names) if os.path.lexists(p)]
    if there:
        aside = _aside(dest)
        os.makedirs(aside)
        try:
            for p in there:
                move(p, os.path.join(aside, os.path.basename(p)))
        finally:
            try:
                os.rmdir(aside)                        # only if not even one could be moved
            except OSError:
                NOTES.append("%s was in the way of the new engine and is now in %s." % (" and ".join(os.path.basename(p) for p in there if not os.path.lexists(p)), aside))


def _fill(zips, new):
    """Unpacks into our new folder. A file gets its name only when it is complete."""
    names, wrote, part = {}, set(), None
    for z in zips:
        with zipfile.ZipFile(z) as f:
            for i in f.infolist():
                if re.search(r'(^|[\\/])\.\.([\\/]|$)|^[\\/]|[:*?"<>|\x00-\x1f]|[. ]([\\/]|$)', i.filename):
                    raise Fail("The engine file has a strange inside. It wasn't used.")
                if not i.is_dir():
                    names[os.path.normpath(i.filename)] = [i.file_size, i.CRC]
    with open(os.path.join(new, LIST), "x", encoding="utf-8") as f:          # first the list: also a half unpacked folder is known as ours
        json.dump(names, f)
    try:
        for z in zips:
            with zipfile.ZipFile(z) as f:
                for i in f.infolist():
                    if i.is_dir():
                        continue
                    p = os.path.join(new, os.path.normpath(i.filename))
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with f.open(i) as r, open(p + PART, "xb") as o:
                        part = p + PART
                        while b := r.read(CHUNK):
                            o.write(b)
                    (os.replace if os.path.normcase(p) in wrote else os.rename)(part, p)          # two zips may bring the same file
                    part = None
                    wrote.add(os.path.normcase(p))
    except BaseException:
        if part:
            try:
                os.remove(part)                        # the one we were just writing
            except OSError:
                pass
        raise


def unpack(zips, dest):
    """Engine zips into a new folder; dest changes only when everything is there. -> path of llama-server.exe
    What was in dest before stays next to it as dest.old until settle() is called."""
    new, old, done = dest + ".new", dest + ".old", dest + ".done"
    if any(_link(p) for p in (dest, new, old, done)):
        raise Fail("KryoSuite's engine folder is a link to another place, so it wasn't touched. Remove the link and try again.")
    try:
        recover(dest)
        if _busy(dest):
            raise Fail("The engine from before is still in use. Close KryoSuite, or restart the PC, and try again.")
        _strangers(dest)
    except OSError as e:
        raise _cant(e) from e
    try:
        with open(dest + BUSY, "x", encoding="utf-8", newline="\n") as f:
            f.write(WORD)
            f.flush()
            os.fsync(f.fileno())
        os.makedirs(new)
        _fill(zips, new)
        hit = [os.path.join(d, "llama-server.exe") for d, _, fs in os.walk(new) if "llama-server.exe" in fs]
        if not hit:
            raise Fail("The engine isn't in the file that arrived. Try again.")
    except (zipfile.BadZipFile, OSError, Fail) as e:
        _tidy(new, dest)
        _over(dest)
        if isinstance(e, zipfile.BadZipFile):
            raise Fail("The engine file is damaged. Try again.") from e
        raise
    had = os.path.isdir(dest)
    try:
        for d, _, fs in os.walk(_x(dest)):      # Windows lets a folder be renamed while a program in it runs, but not a file of it be opened for writing
            for f in fs:
                p = os.path.join(d, f)
                if f.lower().endswith(CODE) and os.access(p, os.W_OK):
                    open(p, "r+b").close()
        if had:
            move(dest, old)                 # refused by Windows while a file in it is open; then nothing has changed
    except OSError as e:
        _tidy(new, dest)
        _over(dest)
        raise Fail("The engine is in use right now. Close KryoSuite, then click Set up.") from e
    try:
        move(new, dest)
    except OSError as e:
        if had:
            move(old, dest)
        _tidy(new, dest)
        _over(dest)
        raise Fail("The new engine couldn't be put in its place%s. Try again." % (", the one from before is still there" if had else "")) from e
    return dest + hit[0][len(new):]


def _cant(e):
    full = getattr(e, "winerror", 0) in (39, 112) or e.errno == 28
    return Fail("Your own files in the engine folder couldn't be moved to safety%s, so everything stays as it was. %s and try again." % ((" because the drive is full", "Make some room") if full else ("", "Close programs that use them")))


def settle(dest, good):
    """After the new engine was tried: good = it stays and the person's own files from the old folder come along, else the old folder comes back whole.
    -> (True if the old one came back, set-aside folder or None). If the person's files can't be moved, the old folder comes back and Fail is raised."""
    new, old, done = dest + ".new", dest + ".old", dest + ".done"
    if not _busy(dest) or not os.path.isdir(old):
        _over(dest)
        return False, None
    why, away = None, False
    if good:
        try:
            if os.path.lexists(done):
                why = Fail("Meanwhile a folder named %s appeared, and that name is needed for a moment. So everything stays as it was. Please try again." % os.path.basename(done))
                raise FileExistsError(done)
            move(old, done)                 # from here on it is clear which of the two stays, also if the PC goes off now
            away = True
            aside = _rescue(done, dest)
            _over(dest)
            return False, aside
        except OSError as e:
            why = why or _cant(e)
    try:
        if away:
            move(done, old)
        _strangers(dest, (".new",))
        move(dest, new)
        move(old, dest)
    except OSError as e:
        raise Fail("The engine from before couldn't be put back yet. Close KryoSuite and open the setup again, then it goes on by itself.") from e
    _tidy(new, dest)
    _over(dest, (".new", ".old"))           # a llama.done that is there now isn't ours
    if why:
        raise why
    return True, None


def here(offer, folder):
    """Does this folder (or one below it) have all files of the offer, by name and size? The checksum is looked at when they are copied."""
    for d, sub, fs in os.walk(folder):
        if d[len(folder):].count(os.sep) >= 3:
            sub[:] = []
        if all(f["file"] in fs and os.path.getsize(os.path.join(d, f["file"])) == f["bytes"] for f in offer["files"]):
            return d
    return None
