# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# runner.py - runs another program and never waits longer than it should.
#   The trap: subprocess.run ends only the first program at its limit. A window or a server that one started keeps the output line open, and KryoSuite waited until somebody closed it.
#   Here two threads read the output, so nothing can hold us. When the first program ends by itself, whatever it left open stays open and we go on.
import collections, ctypes, ntpath, re, subprocess, threading, time

NOWIN, KEEP, REST = 0x08000000, 400_000, 2.0      # letters of output that are kept (the end counts); seconds for the last words after the end
WINDOW = 10                    # a window that is there so long, with nothing new in the output: the program is for the person, not for us
BOX, SOON = 3, 3               # a message box is told sooner; how long we look for a window after the command has ended
Done = collections.namedtuple("Done", "returncode stdout stderr why left wins loose")      # loose = programs that asked Windows to run on their own
Win = collections.namedtuple("Win", "title pid box text")          # box = only a message with buttons; text = what it says
OPEN, _omx = {}, threading.Lock()                                   # job -> what its commands have left open for the person
who = lambda: None                                                  # which job is at work here; home_server sets it       # why: "" it ended by itself, "limit", "stop", "open" = its window is open, nobody waits for it


IDLE = {"mspdbsrv.exe", "vctip.exe", "vbcscompiler.exe", "conhost.exe"}
IDLE_WORDS = re.compile(r"(?i)/nodemode:|vbcscompiler\.dll|gradledaemon")


def _waits(p):
    """a helper that only waits for the next build (MSBuild's nodes, the compiler's servers). The build itself is over; nobody has to wait for it."""
    n = p.name().lower()
    if n in IDLE:
        return True
    try:
        return n in ("msbuild.exe", "dotnet.exe", "java.exe") and bool(IDLE_WORDS.search(" ".join(p.cmdline())))
    except Exception:
        return False


class _Family:
    """Everything this one program starts, also when a program in between has ended already. Nothing else on this PC belongs to it."""
    def __init__(self, p):
        self.p, self.k, self.job, self.known, self.loose, self.t0 = p, None, None, {p.pid}, {}, time.time() - 1
        try:
            k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateJobObjectW.restype = ctypes.c_void_p
            k.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
            k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            k.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            k.CloseHandle.argtypes = [ctypes.c_void_p]
            k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
            self.job = k.CreateJobObjectW(None, None)
            x = (ctypes.c_uint32 * (36 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28))()      # the group's rules, all empty but one:
            x[4] = 0x800                                # a program that asks for it itself may run outside the group (some installers do, and fail otherwise)
            if self.job:
                k.SetInformationJobObject(self.job, 9, x, ctypes.sizeof(x))
            if self.job and not k.AssignProcessToJobObject(self.job, int(p._handle)):
                self.leave()
        except (AttributeError, OSError):
            self.job = None

    def ids(self):
        """The numbers of all its programs that still run."""
        if self.job:
            class List(ctypes.Structure):
                _fields_ = [("all", ctypes.c_uint32), ("n", ctypes.c_uint32), ("ids", ctypes.c_size_t * 1024)]
            x = List()
            if self.k.QueryInformationJobObject(ctypes.c_void_p(self.job), 3, ctypes.byref(x), ctypes.sizeof(x), None):
                self.known |= set(x.ids[:x.n])
                return set(x.ids[:x.n])
        try:
            import psutil
            p = psutil.Process(self.p.pid)
            return {x.pid for x in [p, *p.children(recursive=True)]}
        except Exception:
            return set()

    def look(self):
        """Finds the programs that run outside the group: started by one of ours, but not in it."""
        try:
            import psutil
            boss = getattr(psutil, "_ppid_map", None)
            pairs = boss().items() if boss else [(c.pid, i) for i in self.known if psutil.pid_exists(i) for c in psutil.Process(i).children()]
            ids = self.ids()                            # after the PC's list, never before it: a helper born between the two looks was called a stranger
            for n, up in pairs:
                if self.job and up in self.known and n not in ids and n not in self.known:
                    try:
                        x = psutil.Process(n)
                        if x.create_time() >= self.t0:
                            self.known.add(n)
                            if not _waits(x):
                                self.loose[n] = x.name()
                    except psutil.Error:
                        pass
        except Exception:
            pass

    def names(self):
        """What is still open, without Windows' own helper for text programs."""
        got = set()
        try:
            import psutil
            for i in self.ids() - {self.p.pid}:
                try:
                    p = psutil.Process(i)
                    if not _waits(p):
                        got.add(p.name())
                except psutil.Error:
                    pass
        except ImportError:
            pass
        return sorted(got)

    def windows(self):
        """{window: Win} of its programs, only those a person can see."""
        ids, got = self.ids() | set(self.loose), {}
        try:
            u, who = ctypes.WinDLL("user32"), ctypes.c_uint32()
            kind = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)

            def one(h, _):
                h = ctypes.c_void_p(h)
                if u.IsWindowVisible(h):
                    u.GetWindowThreadProcessId(h, ctypes.byref(who))
                    if who.value in ids:
                        b = ctypes.create_unicode_buffer(200)
                        u.InternalGetWindowText(h, b, 200)
                        got[h.value] = Win(b.value, who.value, *_box(u, kind, h, who.value))
                return 1
            u.EnumWindows(kind(one), None)
        except (AttributeError, OSError):
            pass
        return got

    def end(self):
        if self.job and self.k.TerminateJobObject(self.job, 1):
            return
        kids = []
        try:                                    # Windows didn't give us the group: by family tree then
            import psutil
            kids = psutil.Process(self.p.pid).children(recursive=True)
        except Exception:
            pass
        for x in [self.p, *kids]:
            try:
                x.kill()
            except Exception:
                pass

    def leave(self):
        """Lets go of the group. Its programs go on."""
        if self.job:
            self.k.CloseHandle(self.job)
        self.job = None


def _box(u, kind, h, pid):
    """Is this window only a message (text and one to three buttons), or Windows' own report of a crash? -> (yes or no, its text). A window that hangs is asked for half a second."""
    name, kids = ctypes.create_unicode_buffer(64), []
    u.GetClassNameW(h, name, 64)

    def one(c, _):
        c = ctypes.c_void_p(c)
        if u.IsWindowVisible(c):
            n, b, r = ctypes.create_unicode_buffer(64), ctypes.create_unicode_buffer(2000), ctypes.c_size_t()
            u.GetClassNameW(c, n, 64)
            u.SendMessageTimeoutW(c, 13, ctypes.c_size_t(2000), b, 2, 500, ctypes.byref(r))      # 13 = give me your text
            kids.append((n.value, b.value))
        return 1
    crash = False
    try:
        import psutil
        crash = psutil.Process(pid).name().lower() == "werfault.exe"
    except Exception:
        pass
    if not crash and name.value != "#32770":
        return False, ""
    u.EnumChildWindows(h, kind(one), None)
    if not crash and not (1 <= sum(n == "Button" for n, _ in kids) <= 3 and all(n in ("Button", "Static") for n, _ in kids)):
        return False, ""                # an installer's page has more in it than text and buttons
    return True, "\n".join(t for n, t in kids if n == "Static" and t.strip())[:1500]


class _Ear(threading.Thread):
    """Reads one output to its end. It goes on reading after we have left, or a program that stays open would stand still at a full line."""
    def __init__(self, pipe):
        super().__init__(daemon=True)
        self.pipe, self.got, self.size, self.mx, self.last = pipe, collections.deque(), 0, threading.Lock(), time.monotonic()
        self.start()

    def run(self):
        try:
            while True:
                b = self.pipe.read1(65536)
                if not b:
                    break
                with self.mx:
                    self.got.append(b)
                    self.size += len(b)
                    self.last = time.monotonic()
                    while self.size - len(self.got[0]) >= KEEP:
                        self.size -= len(self.got.popleft())
        except (OSError, ValueError):
            pass
        finally:
            try:
                self.pipe.close()
            except OSError:
                pass

    def text(self):
        with self.mx:
            return b"".join(self.got).decode("utf-8", "replace").replace("\r\n", "\n")


# a build or a download that is at work isn't ended at the limit, and looking at its log again isn't "the same step again"
BUILDERS = re.compile(r"(?i)^(?:cmake|ctest|msbuild|vbcscompiler|cl|link|lib|rc|ninja|make|mingw32-make|nmake|gcc|g\+\+|cc1|cc1plus|clang|clang\+\+|clang-cl|lld-link|ld|rustc|cargo|dotnet|csc|javac|gradle|mvn|meson|vcpkg|git|git-remote-https|curl|aria2c|wget|pip3?|uv|tar|7z)\.exe$")
TOOLS = re.compile(r"(?i)(?:npm-cli\.js|pnpm\.c?js|yarn\.js)\W+(?:install|ci|i|add)\b|\W-m\W+pip\W+(?:install|download)\b|gradle-(?:launcher|wrapper)")
QUIET, STARTED = 90.0, {}          # so long nothing may move before it counts as stuck; job -> {program number: when it began}, what its commands have left running


def _builders(ids):
    """The programs among these that build or fetch something."""
    got = []
    try:
        import psutil
        for i in ids:
            try:
                p = psutil.Process(i)
                if BUILDERS.match(p.name()) or p.name().lower() in ("node.exe", "python.exe", "java.exe") and TOOLS.search(" ".join(p.cmdline())):
                    got.append(p)
            except psutil.Error:
                pass
    except ImportError:
        pass
    return got


class _Work:
    """Does something still move? A new or ended program, computing time, or data read and written."""
    def __init__(self):
        self.was, self.last = None, time.monotonic()

    def look(self, ids):
        import psutil
        now = {}
        for i in ids:
            try:
                p = psutil.Process(i); c, d = p.cpu_times(), p.io_counters(); now[i] = (c.user + c.system, d.read_bytes + d.write_bytes + d.other_bytes)
            except psutil.Error:
                pass
        if self.was is None or set(now) != set(self.was) or any(now[i][0] - self.was[i][0] > 0.2 or now[i][1] - self.was[i][1] > 200000 for i in now):
            self.was, self.last = now, time.monotonic()
        return time.monotonic() - self.last < QUIET


def busy(job):
    """A build or a download this job's commands have started that still runs: (its name, the number of the program to wait for), or None."""
    try:
        import psutil
    except ImportError:
        return None
    with _omx:
        mine = dict(STARTED.get(job) or {})
    for n, born in sorted(mine.items(), key=lambda x: x[1]):          # the first one is there to the end, its helpers come and go
        try:
            p = psutil.Process(n)
            if abs(p.create_time() - born) > 1:
                continue
            b = _builders([n] + [x.pid for x in p.children(recursive=True)])
            b = [x for x in b if not _waits(x)]
            if b:
                return b[0].name(), n
        except psutil.Error:
            continue
    return None


began = lambda p, env: None       # nolimits.py writes down which chat this program works for


def run(cmd, timeout=None, stop=None, family=False, **more):
    """-> Done. family = at the limit and on Stop everything the program started ends with it, but at the limit a program with an open window stays open and we go on. stop() is asked four times a second."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=more.pop("creationflags", NOWIN), **more)
    began(p, more.get("env"))
    fam = _Family(p) if family else None
    ears, end, why = [_Ear(p.stdout), _Ear(p.stderr)], time.monotonic() + timeout if timeout else None, ""
    seen, look, left, there = {}, 0, [], {}
    work, soon = _Work(), 0
    try:
        while True:
            try:
                p.wait(0.25)
                break
            except subprocess.TimeoutExpired:
                why = "stop" if stop and stop() else "limit" if end and time.monotonic() >= end else ""
                now = time.monotonic()
                if fam and end and why != "stop" and (now >= soon or why) and now >= end - 2 * QUIET:
                    soon = now + 2; ids = fam.ids() | set(fam.loose); moves = work.look(ids) or min(now - e.last for e in ears) < QUIET
                    if why == "limit" and moves and _builders(ids):
                        end = now + 5          # it is building or fetching, so it goes on; asked again in some seconds
                if why == "limit" and now < end:
                    why = ""
                if fam and why != "stop" and (now >= look or why):
                    fam.look()
                    there, look = fam.windows(), now + 1
                    seen = {h: seen.get(h, now) for h in there}
                    long = BOX if there and all(w.box for w in there.values()) else WINDOW
                    if there and (why or min(seen.values()) <= now - long and all(e.last <= now - long for e in ears)):
                        why = "open"
                        break
                if why:
                    fam.end() if fam else p.kill()
                    try:
                        p.wait(5)
                    except subprocess.TimeoutExpired:
                        pass
                    break
        until = time.monotonic() + REST
        for e in ears:
            e.join(0.05 if why == "open" else max(0.05, until - time.monotonic()))
        if fam and why in ("", "open"):
            fam.look()
            left, until = fam.names(), time.monotonic() + SOON
            if why == "":
                there = fam.windows()           # only what is there now: a window that closed with the program isn't open
            while why == "" and (left or fam.loose) and not there and time.monotonic() < until and not (stop and stop()):        # it was started apart: does it open, or complain?
                time.sleep(0.25)
                there, left = fam.windows(), fam.names()
            _keep(cmd[-1] if isinstance(cmd, list) else str(cmd), fam, there)
            _remember(fam)
    except BaseException:
        fam.end() if fam else p.kill()
        raise
    finally:
        if fam:
            fam.leave()
    return Done(p.returncode, ears[0].text(), ears[1].text(), why, left, list(there.values()) if why in ("", "open") else [], sorted(set(fam.loose.values())) if fam else [])


def quiet(cmd, timeout=None, **more):
    """In place of subprocess.run(..., capture_output=True, text=True, timeout=...): the same results and the same error at the limit, without the trap. What the program started is left alone."""
    for k in ("capture_output", "text", "encoding", "errors", "stdin"):
        more.pop(k, None)
    d = run(cmd, timeout, **more)
    if d.why:
        raise subprocess.TimeoutExpired(cmd, timeout, d.stdout, d.stderr)
    return d


def seconds(v, usual=300):
    """The limit a model asked for. Some count in thousandths: from 100000 (28 hours) up nobody means seconds."""
    try:
        n = int(v or usual)
    except (TypeError, ValueError):
        n = usual
    return max(1, n // 1000 if n >= 100000 else n)


START = {"&", ".", "", "start-process", "start", "saps", "-filepath", "invoke-item", "ii", "cmd", "/c", "call"}
SCRIPT = re.compile(r"\.(pyw?|m?js|cjs|ts|ps1|bat|cmd|jar|rb|lua|ahk)$", re.I)


def _starts(text):
    """(is it started apart?, {(program, the script it is given, the words after it)}). Reading, checking or changing a file isn't starting it: _named looks whether that program really is the one that runs the script."""
    got, apart, seg = set(), False, []
    for x in re.findall(r'"[^"]*"|\'[^\']*\'|&&|\|\||[;|\n]|[^\s;|"\']+', text) + [";"]:
        if x not in (";", "|", "||", "&&", "\n"):
            seg.append(x.strip("\"' "))
            continue
        while seg and seg[0].lower() in START:
            apart |= seg.pop(0).lower() in ("start-process", "start", "saps")
        if seg:
            seg, script, rest = [y for i, y in enumerate(seg) if not i or y.lower() not in (",", "-argumentlist", "-args", "-passthru", "-wait") and not re.match(r"[\d*]?>", y) and not re.fullmatch(r"[\d*]?>+", seg[i - 1])], "", None
            for i, y in enumerate(seg[1:], 1):
                if y.lower() in ("-m", "-c", "-e", "--check", "-command"):
                    break
                if not y.startswith("-") and SCRIPT.search(y):
                    script, rest = y.lower(), seg[i + 1:]
                    break
            got.add((seg[0].lower(), script, tuple(y.lower() for y in (seg[1:] if rest is None else rest))))
        seg = []
    return apart, got


def _named(prog, exe, got, words=None):
    """Is this running program (its own file or its script, and the program that runs it) one of those the command starts? words = what it was started with: "manage.py test" isn't "manage.py runserver". In doubt no."""
    p, stem = prog.lower(), lambda x: ntpath.splitext(ntpath.basename(x))[0].lower()
    for first, script, rest in got:
        if words is not None and list(rest) != words:
            continue
        x = first
        if script and SCRIPT.search(p):
            if not (stem(exe).startswith(stem(first)) or stem(first).startswith(stem(exe))):        # "py app.py" is run by python.exe; "type app.py" by nobody
                continue
            x = script
        if ntpath.basename(x) in (ntpath.basename(p), ntpath.splitext(ntpath.basename(p))[0]) and not (ntpath.isabs(x) and ntpath.isabs(p) and ntpath.normpath(x) != ntpath.normpath(p)):
            return True
    return False


def _keep(text, fam, there):
    """Remembers what this command leaves open for the person: its windows, and programs without one that the command itself names. Other helpers a tool leaves behind are nobody's business."""
    job = who()
    if job is None:
        return
    text = text.split("UTF8; ", 1)[-1]
    apart, got = _starts(text)
    try:
        import psutil
    except ImportError:
        return
    for n in (fam.ids() | set(fam.loose)) - {fam.p.pid}:
        try:
            p = psutil.Process(n)
            line, win = p.cmdline(), [w for w in there.values() if w.pid == n]
            script = next((x for x in line[1:] if SCRIPT.search(x)), "")
            prog = script or (p.exe() if len(line) < 2 else "")      # "python -m something": only the same command again is the same program
            if win or prog and _named(prog, p.exe(), got) or apart and not prog and _named(p.exe(), p.exe(), got):
                rec = {"pid": n, "born": p.create_time(), "text": " ".join(text.split()).lower(), "prog": prog, "exe": p.exe(), "words": [x.lower() for x in line[line.index(script) + 1:]] if script else [], "box": bool(win) and all(w.box for w in win),
                       "name": next((w.title for w in win if w.title), "") or ntpath.basename(prog) or p.name(), "told": False}
                with _omx:
                    OPEN[job] = [r for r in OPEN.get(job, []) if r["pid"] != n] + [rec]
        except psutil.Error:
            pass


def _remember(fam):
    job = who()
    if job is None:
        return
    try:
        import psutil
        for n in (fam.ids() | set(fam.loose)) - {fam.p.pid}:
            try:
                p = psutil.Process(n)
                if p.name().lower() != "conhost.exe":
                    with _omx:
                        STARTED.setdefault(job, {})[n] = p.create_time()
            except psutil.Error:
                pass
    except ImportError:
        pass


def still(job):
    """What this job's commands have left open and nobody has closed."""
    try:
        import psutil
    except ImportError:
        return []

    def runs(r):
        try:
            return psutil.Process(r["pid"]).create_time() == r["born"]
        except psutil.Error:
            return False
    with _omx:
        rs = [r for r in OPEN.get(job, []) if runs(r)]
        if rs:
            OPEN[job] = rs
        else:
            OPEN.pop(job, None)
        return list(rs)


def bye(chat, emit, stopped=False):
    """The job is over: one plain line about what is still open, each program once."""
    m = (chat.get("messages") or [{}])[-1]
    if stopped or chat.get("_over") or m.get("role") != "assistant" or not m.get("complete") or not isinstance(m.get("content"), str):
        return False
    new = [r for r in still(chat.get("id")) if not r["told"]]
    if not new:
        return False
    for r in new:
        r["told"] = True
    line = "\n\nStill open: %s." % ", ".join(sorted({r["name"] for r in new}))
    m["content"] += line
    emit("delta", line)
    return True


def _again(text):
    """Is a program this command starts still open from an earlier step of this job?"""
    job = who()
    if job is None:
        return None
    same, got = " ".join(text.split()).lower(), _starts(text)[1]
    return next((r for r in still(job) if not r["box"] and (r["text"] == same or r["prog"] and _named(r["prog"], r["exe"], got, r["words"]))), None)


WAIT = "\nStill running: %s, a build or a download from this job. Its log isn't complete before it ends. To wait for its end: Wait-Process -Id %d -Timeout 280 -ErrorAction SilentlyContinue"


def chained(text):
    """"a && b" and "a || b" for Windows PowerShell 5.1, which refuses both. Only outside of quotes, brackets and comments; anything that isn't clear stays exactly as it was written."""
    if "&&" not in text and "||" not in text or "@'" in text or '@"' in text or "<#" in text:
        return text
    lines, part, i, q, deep, n = [[]], "", 0, "", 0, len(text)          # lines: statements, each a list of parts with the sign before it
    sign = ""
    while i < n:
        c = text[i]
        if q:
            part += c
            if c == "`" and q == '"' and i + 1 < n:
                i += 1; part += text[i]
            elif c == q:
                q = ""
        elif c == "`" and i + 1 < n:
            i += 1; part += c + text[i]
        elif c in "'\"":
            q = c; part += c
        elif c == "#" and (not part or part[-1].isspace()):
            return text
        elif c in "({[":
            deep += 1; part += c
        elif c in ")}]":
            deep -= 1; part += c
        elif text[i:i + 2] in ("&&", "||"):
            if deep:
                return text          # inside of brackets: left to PowerShell and its own message
            lines[-1].append((sign, part.strip())); sign, part = text[i:i + 2], ""; i += 1
        elif c in ";\n" and not deep and not (c == "\n" and sign and not part.strip()):
            lines[-1].append((sign, part.strip())); lines.append([]); sign, part = "", ""
        else:
            part += c
        i += 1
    lines[-1].append((sign, part.strip()))
    if q or deep or any(s and not p or not s and not p and len(x) > 1 for x in lines for s, p in x):
        return text
    lines = [x for x in lines if x != [("", "")]]
    look = "; $kryo_ok = $?; if ($null -ne $global:LASTEXITCODE) { $kryo_ok = $global:LASTEXITCODE -eq 0 }"
    out = []
    for k, x in enumerate(lines):
        if len(x) == 1:
            out.append(x[0][1]); continue
        s = "$global:LASTEXITCODE = $null; " + x[0][1] + look
        for sign, p in x[1:]:
            s += "; if (%s$kryo_ok) { $global:LASTEXITCODE = $null; %s%s }" % ("" if sign == "&&" else "-not ", p, look)
        if k == len(lines) - 1:
            s += "; if (-not $kryo_ok) { if ($global:LASTEXITCODE) { exit $global:LASTEXITCODE }; exit 1 }"
        out.append(s)
    return "\n".join(out)


def command(text, cwd, limit, stop=None, env=None):
    """One command step of the model, and what it gets to read about it."""
    limit = seconds(limit)
    r = _again(text)
    if r:
        return ("Not run: %s is still open from an earlier step of this job (program number %d), so no second one was opened and nothing of this command was carried out. "
                "If it must be started again to show a change, that one has to be closed first. Commands that don't start it work as usual." % (r["name"], r["pid"]))
    d = run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + chained(text)], limit, stop, family=True, cwd=cwd, env=env)
    out = ("%s\n%s" % (d.stdout[-20000:], d.stderr[-5000:])).strip()
    b = busy(who())
    more = "\nRuns on its own: %s. It asked Windows for that, so neither Stop nor the timeout ends it." % ", ".join(d.loose[:5]) if d.loose else ""
    if d.why == "stop":
        return ("Error: the user pressed Stop, so this command was ended. Part of its work may be done.\n" + out).strip() + more
    if d.wins and all(w.box for w in d.wins):
        return ("Error: the program only shows a message box, not a window of its own, so this doesn't count as started. Read what it says: a fault has to be repaired first; "
                "if it asks something, only the user can answer; if it says that something is done, go on. It stays there until the user closes it.\n%s\nOutput so far:\n%s"
                % ("\n".join("Title: %s\nText: %s" % (w.title or "(none)", w.text or "(can't be read)") for w in d.wins[:3]), out or "(none)")) + more
    if d.wins:
        titles = sorted({w.title for w in d.wins if w.title and not w.box})
        return ("%sStill open: the program was started and shows a window%s. It stays open for the user and this step is over. If this title is an error message, the step failed. "
                "Don't start it a second time. If it has work to do, such as an installation, check whether that is done before you build on it.%s\nOutput so far:\n%s"
                % ("exit %d\n" % d.returncode if d.why == "" else "", " with the title " + ", ".join('"%s"' % x for x in titles[:3]) if titles else " without a title",
                   "".join("\nIt also shows a message: %s: %s" % (w.title, w.text) for w in d.wins if w.box), out or "(none)")) + more
    if d.why:
        return ("Error: not finished after %d seconds, so the command and what it had started were ended. It did run until then: check what is already done before you try again. "
                "Perhaps it was waiting for a key or an answer that nobody could give: then use its option for running without questions. "
                "If it only needs more time, set a longer timeout (in seconds). If it was fetching or building something, what it was working on may be half: take that part away, or use a new build folder, before you build again. A server that should go on running: start it with Start-Process.\nOutput until then:\n%s" % (limit, out or "(none)")) + more
    if d.left:
        more = "\nStill open: %s. It was started and goes on by itself. Don't start it a second time; if you need its result, check whether it is done." % ", ".join(d.left[:5]) + more
    if b:
        more += WAIT % (b[0], b[1])
    if more and d.returncode:
        more = "\nThe command itself is over and did not succeed: code %d. Look at that first; waiting doesn't change it." % d.returncode + more
    return ("exit %d\n%s\n%s" % (d.returncode, d.stdout[-20000:], d.stderr[-5000:])).strip() + more
