# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# inicheck.py: the model list is tried before the engine restarts with it. One wrong word in models.ini stopped the whole engine, with every model in it.
# The engine itself is asked, so this never goes out of date: it reads the list on a port of its own and is ended at once. No model is loaded and no graphics memory is used.
import difflib, os, re, socket, subprocess, tempfile, threading, time, urllib.request

MOST, WAIT, LONG = 8, 12, 45          # wrong lines shown at once; seconds for one try, and for the second one on a slow or busy PC
YES_NO = {"true", "false", "on", "off", "1", "0", "yes", "no", "enabled", "disabled"}
FILES = {"model", "mmproj", "model-draft", "spec-draft-model", "chat-template-file"}
_known = {}


def rows(text):
    """Every line that says something: (line number, [section], name, value). name None = a line that is neither."""
    now, out = None, []
    for n, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        t = line.strip()
        if not t or t[0] in "#;":
            continue
        m = re.fullmatch(r"\[(.+)\]", t)
        if m:
            now = m.group(1); continue
        k, eq, v = t.partition("=")
        v = re.split(r"\s[;#]", v, maxsplit=1)[0]          # a remark behind the value
        out.append((n, now, k.strip() if eq and re.fullmatch(r"[A-Za-z][\w-]*", k.strip()) else None, v.strip() if eq else t))
    return out


def known(exe):
    """{name: what it wants}: "" = yes or no, else the engine's own word for the value. Read from the engine's help, once for each engine."""
    key = (exe, os.path.getmtime(exe))
    if key not in _known:
        t = subprocess.run([exe, "--help"], capture_output=True, timeout=WAIT, stdin=subprocess.DEVNULL, creationflags=0x08000000).stdout.decode("utf-8", "replace"); d = {}
        for line in t.split("\n"):
            if re.match(r"--?[A-Za-z]", line):
                head = re.split(r"\s{2,}", re.sub(r",\s+", ", ", line.strip()))[0]; names = re.findall(r"(?<![\w-])--?([A-Za-z][\w-]*)", head)
                want = re.sub(r"(?<![\w-])--?[A-Za-z][\w-]*,?", "", head).strip()
                d.update({n: want for n in names})
        _known.clear(); _known[key] = d
    return _known[key]


def _port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


def _run(exe, args, port=None):
    """What the engine says. With a port: as soon as it is up, nothing was wrong."""
    with tempfile.TemporaryFile() as f:
        p = subprocess.Popen([exe, *args], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, creationflags=0x08000000 | 0x4000); end = time.monotonic() + WAIT; up = False
        try:
            while p.poll() is None and not up and time.monotonic() < end:
                if port:
                    try:
                        urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://127.0.0.1:%d/health" % port, timeout=0.5).close(); up = True; break
                    except OSError:
                        pass
                time.sleep(0.05)
            code = p.poll()
        finally:
            if p.poll() is None:
                p.kill()
            p.wait(10)
        f.seek(0); return up, code, f.read().decode("utf-8", "replace")


def _names(exe, text):
    """Lines whose name the engine doesn't know, one after another until it starts. None = it couldn't be tried."""
    lines, bad = text.replace("\r\n", "\n").split("\n"), []
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "try.ini")
        while len(bad) < MOST:
            with open(p, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            port = _port(); up, code, said = _run(exe, ["--models-preset", p, "--models-max", "1", "--host", "127.0.0.1", "--port", str(port), "--no-webui", "-dev", "none"], port)
            if up:
                return bad
            m = re.search(r"option '([^']+)' not recognized in preset '([^']+)'", said)
            hit = m and next((r for r in rows("\n".join(lines)) if r[2] == m.group(1) and r[1] == m.group(2)), None)
            if not hit:
                return bad if bad else None if code is None or not re.search(r" E |rror", said) else [(0, None, None, (re.findall(r"(?m)^.*? E (.*)$", said) or said.strip().split("\n"))[-1].strip()[:200])]
            bad.append(hit); lines[hit[0] - 1] = ""
    return bad


def check(exe, text, before=""):
    """_check, and once more with more time when the engine was too slow to answer: a wrong line went through on a busy PC."""
    global WAIT
    r = _check(exe, text, before)
    if r is None and exe and os.path.isfile(exe):
        was, WAIT = WAIT, LONG
        try:
            r = _check(exe, text, before)
        finally:
            WAIT = was
    return r


def _check(exe, text, before=""):
    """-> [{"line", "name", "say"}], empty = good, None = it couldn't be tried (no engine here, or it doesn't answer)."""
    out, all_ = [], rows(text); add = lambda n, name, say: out.append({"line": n, "name": name or "", "say": ("Line %d: " % n if n else "") + say})
    for n, sec, k, v in all_:
        if k is None:
            add(n, None, "\u201c%s\u201d isn\u2019t a setting. A setting looks like this: name = value" % v[:60])
        elif sec is None:
            add(n, k, "\u201c%s\u201d stands above the first [name], so it belongs to no model." % k)
    if out:
        return out[:MOST]
    if not exe or not os.path.isfile(exe):
        return None
    try:
        d = known(exe); bad = _names(exe, text)
        if bad is None:
            return None
        for n, sec, k, v in bad:
            if k is None:
                add(0, None, "The engine can\u2019t read this list. It says: " + (v or "nothing")); continue
            near = difflib.get_close_matches(k.lower(), [x for x in d if len(x) > 2], 1, 0.7)
            add(n, k, "the engine doesn\u2019t know \u201c%s\u201d.%s" % (k, " Did you mean \u201c%s\u201d?" % near[0] if near and near[0] != k else ""))
        wrong, was = {b[0] for b in bad}, {r[1:] for r in rows(before)}
        new = [r for r in all_ if r[0] not in wrong and r[1:] not in was and r[2] in d]          # only what was changed
        for n, sec, k, v in new:
            if len(out) >= MOST:
                break
            if not d[k]:
                if v.lower() not in YES_NO:
                    add(n, k, "\u201c%s\u201d needs true or false, not \u201c%s\u201d." % (k, v[:60]))
            elif k in FILES:
                if not os.path.isfile(v):
                    add(n, k, "this file isn\u2019t there: %s" % v)
        out += _values(exe, [r for r in new if d[r[2]] and r[2] not in FILES], d, MOST - len(out))
    except (OSError, subprocess.SubprocessError):
        return None
    return sorted(out, key=lambda x: x["line"])[:MOST]


def _values(exe, left, d, most):
    """The engine reads all values of one try and stops at the first wrong one, before it looks for a model."""
    out, left = [], list(left)
    while left and len(out) < most:
        batch = {}
        for r in left:
            batch.setdefault(r[2], r)          # the same setting of two models: one after the other
        args = [x for k, r in batch.items() for x in ("--" + k if len(k) > 3 else "-" + k, r[3])]
        up, code, said = _run(exe, [*args, "-m", os.path.join(tempfile.gettempdir(), "no-model-here.gguf"), "--host", "127.0.0.1", "--port", str(_port()), "--offline"])
        m = re.search(r'error while handling argument "--?([\w-]+)": ?(.*)', said); r = m and batch.get(m.group(1))
        if not r:
            left = [x for x in left if x not in batch.values()]; continue
        left.remove(r); n, sec, k, v = r; why, want = m.group(2), d[k]
        need = "This PC has no such card for the engine." if "device" in k or "invalid device" in why else "It needs a whole number." if "stoi" in why or "stol" in why else "It needs a number." if "stof" in why or "stod" in why else "It can be: %s." % ", ".join(re.split(r"[|,]", want.strip("[]{}<>"))) if re.fullmatch(r"[\[{<][\w|,.-]+[\]}>]", want) else ""
        out.append({"line": n, "name": k, "say": ("Line %d: \u201c%s\u201d doesn\u2019t work for \u201c%s\u201d. %s" % (n, v[:60], k, need)).strip()})
    return out

# ---- a list that couldn't be checked (the PC was too busy to answer): it is watched until the engine has started with it once. If the engine doesn't, the list before comes back by itself.
GONE, BLIND = 20, 120          # seconds without the engine after it was asked to start: then the list is checked once more; if that still says nothing, this long
BUSY = "The engine didn\u2019t answer in time, so your changes couldn\u2019t be checked. That happens when the PC is very busy. Nothing is saved yet. You can try again in a moment, or save anyway: if the engine doesn\u2019t start with them, the last working list comes back by itself."
_on = threading.Lock()


def _mark(K):
    return os.path.join(K.CFG, "models.unchecked.json")


def unchecked(K, before, asked):
    """Called after a list was saved that nobody could check. before = the list it takes the place of."""
    try:
        was = K.jload(_mark(K), {}).get("before") or before          # two such lists one after another: the older one is the good one
        K.jsave(_mark(K), {"before": was})
    except OSError as e:
        K.log("model list: the note about it couldn't be kept: %s" % type(e).__name__)
    K.state.pop("ini_back", None)
    if asked:
        begin(K)


def checked(K):
    """The list of now was checked, or is the last working one."""
    K.state.pop("ini_back", None)
    try:
        os.remove(_mark(K))
    except OSError:
        pass


def begin(K, asked=True):
    """asked = the engine is being started right now. Also called when KryoSuite starts: the list may have been saved yesterday."""
    if not os.path.exists(_mark(K)):
        return
    if asked:
        K.state["ini_asked"] = time.time()
    if _on.acquire(blocking=False):
        threading.Thread(target=_watch, args=(K,), daemon=True).start()


def _watch(K):
    try:
        gone = time.time(); tried = 0
        while os.path.exists(_mark(K)) and not K.state.get("quitting"):
            asked = max(K.state.get("ini_asked") or 0, K.state.get("engine_start") or 0); now = time.time()
            if K.this_pc.engine_there(os.path.getmtime(K.INI)):
                gone = now
                try:
                    urllib.request.build_opener(urllib.request.ProxyHandler({})).open(K.ENGINE + "/health", timeout=2).close(); checked(K); return K.log("model list: the engine started with the unchecked list")
                except OSError:
                    pass
            elif not asked or K.engine_is_off() or K.this_pc.engine_there():          # nobody started it since, or the one that runs is still the one from before
                gone = now
            elif now - max(gone, asked) > GONE and now - tried > GONE:
                tried = now; exe = K.places.get("engine_exe"); text = open(K.INI, encoding="utf-8").read(); wrong = check(exe, text, K.jload(_mark(K), {}).get("before") or "")
                if wrong or wrong is None and now - max(gone, asked) > BLIND:
                    return _back(K, wrong)
            time.sleep(1 if asked and now - asked < 600 else 5)
    except OSError as e:
        K.log("model list: watching it ended: %s" % type(e).__name__)
    finally:
        _on.release()


def _back(K, wrong):
    before = K.jload(_mark(K), {}).get("before")
    if not before:
        return
    good = K.ini_good()
    if good and check(K.places.get("engine_exe"), before, good[0]):          # changed by hand since the engine last ran, and wrong itself: the older one that really worked
        before = good[0]
    K.keep_copy(K.INI, K.places.at("backups", "models.ini.pre-aihome-"))
    with open(K.INI, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(before.replace("\r\n", "\n"))
    checked(K); say = "The engine didn\u2019t start with your changed model list, so the last working list is back. %sYour changes are kept as a backup." % (wrong[0]["say"].rstrip(".") + ". " if wrong else "")
    K.state["ini_back"] = say; K.log("model list: the engine didn't start with the unchecked list, the one before is back"); K.publish("notice", {"text": say, "toast": True, "keep": True})
    K.this_pc.script(K, K.places.at("stack", "Restart-AI-Engine.ps1"))
