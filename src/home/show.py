# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""is this result fit to be shown? Nobody gets a gray screen, a half-written page or a "ready" that isn't true.
Every finished page is opened once in the hidden browser before a person sees it (web\\show-guard.js sits in front of it and reports what is really there).
Small faults are repaired by plain code, the rest goes back to the chat model with the exact fault, at most twice. Fully local.
Other kinds of results plug in with CHECKS[".exe"] = function(path) -> True | "one plain sentence" | {"say": ..., "fix": ...} | None."""
import base64, hashlib, html.parser, json, os, re, shutil, struct, tempfile, threading, time
import filing, nogo

M = None                          # magic_api (set by start)
CHECKS = {}                       # file ending -> check of another maker
ONE = threading.RLock()           # one hidden browser at a time
SEEN, PICS, DOUBT, MENDED, MINE = {}, {}, {}, {}, set()               # key of the exact bytes -> report; the last pictures
GUARD, TAG = "show-guard.js", re.compile(r'<script src="show-guard\.js"(?: data-fix="([a-z ]*)")?></script>\n?')
ROUNDS, WITHIN = 2, 600           # so often the model may repair, and only within so many seconds
NOT_YET = "This one didn\u2019t work out yet. Nothing is broken."
DOUBTS = "I couldn\u2019t try this one out beforehand. Just tell me if something isn\u2019t right."
KEPT = "I couldn\u2019t get that change to work, so you still have the version that worked."
MOVES = re.compile(r"\b(game|spin\w*|rotat\w*|turn(s|ing)|mov(e|es|ing)|fly\w*|flies|anim\w*|danc\w*|swim\w*|driv\w*|jump\w*|bounc\w*|fall\w*|walk\w*|run(s|ning)|orbit\w*)\b", re.I)


def start(m):
    global M
    M = m


def _data(*p):
    return os.path.join(M.K.DATA, "shown", *p)


def _js():
    with open(os.path.join(M.K.WEB, GUARD), encoding="utf-8") as f:
        return f.read()


def front(url_path, fix, check):
    """What goes in front of a page: the guard, told what to repair and whether this is only the check."""
    c = {"fix": fix or "", "check": check, "still": url_path.split("?")[0] + "?still", "lines": 0}
    c["lines"] = _js().count("\n")
    return "<script>window.__kryo=%s;%s</script>" % (json.dumps(c).replace("</", "<\\/"), _js())


DONE = threading.Event()
SILENT, LONGEST = 14, 25       # seconds without any sign of life = stuck; and the most a whole check may take, repairs included: after that there is no verdict


def frame(h):
    """The check opens the page in a boxed-in frame like the real window does. A picture that never arrives keeps the browser waiting until the page has reported."""
    b = ('<!doctype html><style>html,body,iframe{margin:0;width:100%%;height:100%%;border:0;display:block;overflow:hidden}img{position:absolute;opacity:0}</style><img id="w" src="%s">'
         '<script>addEventListener("message",e=>{if(e.data&&e.data.kryo==="done")document.getElementById("w").src="data:image/gif;base64,R0lGODlhAQABAAAAACw="})</script>'
         '<iframe sandbox="allow-scripts allow-pointer-lock" src="%s"></iframe>' % (h.path.replace("?check", "?hold"), h.path)).encode()
    h.send_response(200)
    for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"),
                 ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-src 'self'; img-src 'self' data:")):
        h.send_header(k, v)
    h.end_headers()
    h.wfile.write(b)


def hold(h):
    DONE.wait(LONGEST)
    try:
        h.send(404, {})
    except OSError:
        pass


def decode(raw):
    """-> (the text of a page as a browser would read it, is it plain utf-8?). Old pages often aren't."""
    try:
        return raw.decode("utf-8"), True
    except UnicodeDecodeError:
        m = re.search(rb"""(?i)<meta[^>]*charset\s*=\s*["']?([\w-]+)""", raw[:4000])
        for c in ("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "", m.group(1).decode() if m and not m.group(1).lower().startswith(b"utf") else "", "cp1252"):
            try:
                return raw.decode(c), False
            except (LookupError, UnicodeDecodeError, ValueError):
                pass
        return raw.decode("latin-1"), False


def text_of(raw):
    """What is shown for these bytes: the page, with the repairs that were found for it. The file itself stays as it is."""
    text = decode(raw)[0]
    return MENDED.get(_mark(text), text)


def _mark(text):
    return hashlib.sha1(text.encode("utf-8", "surrogatepass")).hexdigest()


def serve(text, url):
    """A page on its way to a browser. -> its text without the repair line, and the guard to put in front."""
    t = TAG.search(text)
    return TAG.sub("", text), front(url, t.group(1) if t else "", "?check" in url)


def packed(text):
    """A copy to take along keeps its repairs."""
    return TAG.sub(lambda m: '<script data-fix="%s">%s</script>\n' % (m.group(1) or "", _js()), text)


def _write(p, text):
    """Only for a page made in this chat, and never without a copy of what was there."""
    old, n = p + ".bak-" + time.strftime("%Y%m%d-%H%M%S") + "-check", 1
    while os.path.exists(old + (str(n) if n > 1 else "")):
        n += 1
    shutil.copy2(p, old + (str(n) if n > 1 else ""))
    if filing.inside(p):          # My Creations stays tidy
        filing.hide(old + (str(n) if n > 1 else ""))
    with open(p + ".new", "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(p + ".new", p)
    M.page_saved(p)                  # the built-in library next to it
    if TAG.search(text):
        shutil.copy2(os.path.join(M.K.WEB, GUARD), os.path.join(os.path.dirname(p), GUARD))


def _key(p, raw=None):
    """These exact bytes, and the files next to it that the page names."""
    if raw is None:
        with open(p, "rb") as f:
            raw = f.read()
    h = hashlib.sha1(p.lower().encode() + b"|" + raw)
    if p.lower().endswith((".html", ".htm")):
        for n in sorted(set(re.findall(rb"""["'(]([\w ./-]+\.(?:js|css|glb|png|jpe?g|webp|svg|mp3|wav))["')]""", raw)))[:60]:
            if re.match(rb"[\\/]{2}", n):         # an address on the web, no file
                continue
            try:
                s = os.stat(os.path.join(os.path.dirname(p), n.decode()))
                h.update(b"%s %d %d" % (n, s.st_size, s.st_mtime_ns))
            except (OSError, ValueError):
                h.update(n + b" -")
    return h.hexdigest()


# ---------------------------------------------------------------- reading the report
def _line(text, err):
    """'x is not defined @12' -> with the line itself, so a small model finds the place."""
    m = re.match(r"(?s)(.*) @(\d+)$", err)
    if not m:
        return "Error while it runs: " + err
    n, l = int(m.group(2)), text.split("\n")
    return "Error while it runs: %s  (line %d: %s)" % (m.group(1), n, l[n - 1].strip()[:160] if 0 < n <= len(l) else "")


def cut(text):
    """Written only half?"""
    p = html.parser.HTMLParser()     # it knows that "<script>" inside a script is only text
    try:
        p.feed(text)
        p.close()
    except Exception:
        return ""                    # in doubt it is not called broken
    if p.cdata_elem in ("script", "style") or re.search(r"(?i)<(?:script|style)\b[^>]*\Z", text):
        return "The file stops in the middle, its end is missing. It ends with: %s\nWrite the whole file again from the first to the last line, and keep it shorter so that it fits." % text.strip()[-120:]
    return ""


def judge(r, text):
    """Report of the page -> [(code, the exact fault for the model)]. Only what really spoils it."""
    f, at = [], r.get("at") or []
    if not at:
        return [("forever", "The page never got ready: something in it runs forever (a loop without an end) or it is far too heavy.")]
    last, scenes = at[-1], [m["scene"] for m in at if m.get("scene")]
    f += [("error", _line(text, e)) for e in r["errs"][:4]]
    if r.get("part"):
        return f
    f += [("missing", "It waits for the file \"%s\", and there is no such file. Draw that thing in the page's own code instead of loading it." % x) for x in r["miss"][:4] if not re.search(r"\.(mp3|wav|ogg|ico|map)$", x, re.I)]
    net = [("net", "It wants something from the internet, which never loads here: %s. Write that part yourself, or leave it out." % x) for x in r["net"][:4]]
    c = [m.get("canvas") for m in at]
    plain = all(x and x["one"] >= 97 for x in c)          # (nearly) one colour at every moment
    blank = all(x and x["one"] >= 99.9 for x in c)
    if any(x and x["gl"] and (not x["on"] or x["part"] < 1) for x in c[-2:]):
        f.append(("size", "The 3D picture is 0 high or 0 wide, or was never put on the page (renderer.setSize(innerWidth, innerHeight) and document.body.appendChild(renderer.domElement))."))
    elif scenes:
        s = scenes[-1]
        if s["cam"] or s["nan"] and (not s["seen"] or s["nan"] * 2 >= s["things"]):
            f.append(("nan", "A position or size is not a number (NaN), so nothing can be drawn: %s. Look for a value that is undefined or a division by zero." % (s["name"] or "the camera")))
        elif not s["things"]:
            f.append(("empty", "The 3D scene is empty: no object was ever added to it (scene.add)."))
        elif s["seen"] and s["dark"] and s["dark"] == s["things"] and not s["lights"]:
            f.append(("light", "There is no light in the 3D scene, so everything is black."))
        elif plain and all(not x["seen"] or x["size"] < 0.02 for x in scenes[-2:]) or blank or s["inside"] and sum(x["one"] >= 97 for x in c if x) * 2 > len(c):
            f.append(("view", "The object can't be seen: the camera stands inside it, looks past it, or it is far too big or far too small for the camera."))
    elif last.get("canvas") and blank and (last["canvas"]["gl"] or r.get("raf", 0) > 5 or last["text"] < 2 and not last["ask"]):
        f.append(("empty", "The picture stays one single colour: nothing is ever drawn. Is there a call that draws, and does it run?"))
    if not last.get("canvas") and last["text"] < 2 and not last["pics"] and not last["ask"]:
        f.append(("empty", "The page is completely empty: no text, no picture, no button."))
    if net and (f or any("/" in x and re.search(r"\.m?js\b|three", x) for x in r["net"])):
        f = net + f
    return f


def still(r):
    """True when nothing at all moved while it was watched."""
    at = r.get("at") or []
    sig = {(m.get("canvas") or {}).get("hash") for m in at[1:]} | {("s", (m.get("scene") or {}).get("sum")) for m in at[1:]}
    return len(at) > 3 and bool(at[-1].get("canvas")) and len(sig) <= 2


# ---------------------------------------------------------------- repairs by plain code
_ANY3 = r"""["'](?:three(?:/[^"']*)?|https?://[^"']*\bthree(?:[@/.][^"']*)?)["']"""


def offline(text):
    """three.js asked for in a way magic_api.localize leaves alone (nothing from the internet ever loads here, so the built-in copy is always better)."""
    t = re.sub(r"import\s+(\w+)\s*,\s*(\{[^}]*\})\s*from\s*(%s)" % _ANY3, r"import \1 from \3;\nimport \2 from \3", text)
    t = re.sub(r"await\s+import\s*\(\s*%s\s*\)" % _ANY3, "window.THREE", t)
    t = re.sub(r"(?<![\w.])import\s*\(\s*%s\s*\)" % _ANY3, "Promise.resolve(window.THREE)", t)
    t = re.sub(r"""(from\s*)["']https?://[^"']*\bthree["']""", r'\1"three"', t)
    t = M.localize(t, True)
    if t != text and M.KIT not in t:
        t = re.sub(r"(?i)<script", '<script src="%s"></script>\n<script' % M.KIT, t, count=1)
    return t


def unwrap(text):
    """A page inside ``` marks, or with chat around it, is only the page."""
    m = re.search(r"(?is)(?:<!doctype html|<html).*</html\s*>", text)      # to the last </html>: one inside a script is only text
    if not m:
        return text
    before, after = text[:m.start()].rstrip().split("\n")[-1].strip(), text[m.end():].strip()
    return m.group(0) + "\n" if re.fullmatch(r"```\w*", before) and "<" not in text[:m.start()] or after == "```" or after.startswith("```\n") and "<" not in after else text


CURE = {"view": "camera", "light": "light", "size": "size"}


def _run(cmd, log, most):
    """The hidden browser. It counts what the page itself reports, not the clock: a slow or busy PC never makes a good page look broken. -> (what it said, did it get stuck?)"""
    read = lambda: open(log, encoding="utf-8", errors="replace").read()
    with ONE, open(log, "wb") as f:
        DONE.clear()
        p, n, t0 = M.subprocess.Popen(cmd, stdout=f, stderr=f, creationflags=0x08000000 | 0x4000), 0, time.time()
        last = t0
        try:
            while p.poll() is None:
                time.sleep(0.05)
                k = read().count("KRYO")
                if k != n:
                    n, last = k, time.time()
                if n and time.time() - last > SILENT or time.time() - t0 > most:
                    break
            stuck = p.poll() is None and n > 0 and time.time() - last > SILENT
        finally:
            DONE.set()
            if p.poll() is None:
                M.subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=0x08000000)
                p.wait(20)
    return read(), stuck


def _sweep(tmp):
    for _ in range(240):
        time.sleep(0.5)
        shutil.rmtree(tmp, ignore_errors=True)
        if not os.path.isdir(tmp):
            return


def _open(p, most):
    """The page in the hidden browser, once. -> (report or None, picture)"""
    url = "http://127.0.0.1:%d%s?check" % (M.K.PORT, M.page_url(p))
    exe = next((x for x in M.EDGE if os.path.isfile(x)), None)
    if not exe:
        return None, ""
    tmp = tempfile.mkdtemp(prefix="kryo-look-")
    try:
        shot = os.path.join(tmp, "shot.png")
        # on the processor on purpose: the graphics card may be full with the AI, and that must not look like a fault of the page
        cmd = [exe, "--headless=new", "--disable-gpu", "--enable-unsafe-swiftshader", "--hide-scrollbars", "--mute-audio", "--no-first-run", "--disable-extensions", "--disable-sync", "--disable-background-networking",
               "--disable-component-update", "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1", "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>;127.0.0.1:%d" % M.K.PORT,
               "--enable-logging=stderr", "--window-size=1200,800", "--user-data-dir=" + os.path.join(tmp, "p"), "--screenshot=" + shot, url]
        out, stuck = _run(cmd, os.path.join(tmp, "said.txt"), most)
        got = [json.loads(base64.b64decode(x)) for x in re.findall(r"KRYOCHECK ([\w+/=]+) KRYOEND", out)]
        if stuck and not got:
            return {"at": [], "errs": [], "miss": [], "net": []}, ""
        if not got or not got[-1].get("end"):
            if got and got[-1].get("errs"):
                return dict(got[-1], part=True), ""      # time was up, but an error it already reported is an error
            return None, ""           # in doubt it is not called broken
        pic = ""
        if os.path.isfile(shot):
            with open(shot, "rb") as f:
                pic = "data:image/png;base64," + base64.b64encode(f.read()).decode()
        return got[-1], pic
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if os.path.isdir(tmp):       # on a busy PC a part of the browser holds its last file a while longer
            threading.Thread(target=_sweep, args=(tmp,), daemon=True).start()


def _page(p):
    """Check of one page, with the repairs plain code can do. Looking never changes a file: a repair is only shown with it (MENDED).
    Just a page made in this chat (MINE) gets it written down, with a copy of the old one next to it."""
    with open(p, "rb") as f:
        raw = f.read()
    first, plain = decode(raw)
    mark, mine = _mark(first), plain and p.lower() in MINE
    def keep(t):
        MENDED.pop(mark, None)
        if t == first:
            return
        if mine:
            with open(p, "rb") as f:
                if f.read() != raw:          # somebody changed it in the meantime
                    return
            _write(p, t)
        else:
            MENDED[mark] = t
            while len(MENDED) > 300:
                MENDED.pop(next(iter(MENDED)))
    text = offline(unwrap(first))
    bad = cut(text)
    if bad:
        keep(text)
        return {"faults": [("cut", bad)], "still": False}, ""
    before, cured, end = text, [], time.time() + LONGEST
    if text != first:
        MENDED[mark] = text
    for n in range(3):
        r, pic = _open(p, max(6, end - time.time()))
        if r is None:                # no verdict in time. A repair for a fault that was really seen stays in
            keep(text)
            return None, ""
        f = judge(r, TAG.sub("", text))
        new = [CURE[c] for c, _ in f if c in CURE and CURE[c] not in cured]
        if not f or not new or n == 2 or any(c not in CURE for c, _ in f):
            break
        cured += new
        text = re.sub(r"(?i)<script|\Z", lambda m: '<script src="%s" data-fix="%s"></script>\n' % (GUARD, " ".join(cured)) + m.group(0), TAG.sub("", text), count=1)
        MENDED[mark] = text
    keep(before if f else text)
    return {"faults": f, "still": still(r), "start": bool(r.get("start")), "cured": cured if not f else []}, pic


def _glb(p):
    """A 3D model: whole file first, then the picture from six sides."""
    with open(p, "rb") as f:
        h = f.read(12)
    if len(h) < 12 or h[:4] != b"glTF" or struct.unpack("<I", h[8:12])[0] != os.path.getsize(p):
        return {"faults": [("cut", "The 3D model file is not complete.")]}, ""
    text, pics, _ = M.look(p)
    return ({"faults": [("error", text)] if text.startswith("Errors") else []}, pics[0]) if pics else (None, "")


def report(path):
    """{"faults": [(code, words)], ...} for exactly these bytes, None when it can't be checked. Remembered."""
    p = os.path.abspath(path)
    if nogo.far(p) and not M.K.allowed_file(p):
        return None
    ext = os.path.splitext(p)[1].lower()
    if ext not in CHECKS and ext not in (".html", ".htm", ".glb"):
        return None
    if not os.path.isfile(p):
        return {"faults": [("missing", "There is no such file: it was never written.")], "say": ""}
    try:
        with ONE:
            k = _key(p)
            if k in SEEN and not (p.lower() in MINE and ext != ".glb" and _shown_better(p)):
                return SEEN[k]
            if time.time() - DOUBT.get(k, 0) < 600:
                return None
            t0, pic = time.time(), ""
            if ext in CHECKS:
                a = CHECKS[ext](p)
                a = {"say": a} if isinstance(a, str) else a
                r = None if a is None else {"faults": []} if a is True or not a else {"faults": [("other", a.get("fix") or a.get("say") or "It does not work.")], "say": a.get("say") or ""}
            else:
                r, pic = _glb(p) if ext == ".glb" else _page(p)
            if r is None:
                DOUBT.clear()
                DOUBT[_key(p)] = time.time()
                return None
            k = _key(p)              # a repair changed the bytes
            r["secs"] = round(time.time() - t0, 1)
            SEEN[k] = r
            if pic:
                PICS[p.lower()] = pic
            for d, most in ((SEEN, 300), (PICS, 12)):       # the app runs for months
                while len(d) > most:
                    d.pop(next(iter(d)))
            return r
    except Exception as e:           # a check that breaks must never cost anybody their work
        M.K.log("show: %s" % type(e).__name__)
        return None


def _shown_better(p):
    """Seen before without the right to write its repair down?"""
    with open(p, "rb") as f:
        return _mark(decode(f.read())[0]) in MENDED


def fit_to_show(path):
    """(True, "") may be shown; (False, one plain sentence); (None, "") nobody can check this kind here."""
    r = report(path)
    return (None, "") if r is None else (True, "") if not r["faults"] else (False, r.get("say") or NOT_YET)


BLANK = {"cut", "empty", "view", "nan", "size", "forever", "missing", "other"}


def ready(path):
    """GET /api/ready: what the window asks before it offers something. blank = there is nothing to see at all."""
    if not M.K.allowed_file(path):
        return {"ok": False, "say": NOT_YET, "blank": True}
    ok, say = fit_to_show(path)
    r = report(path) if ok is False else None
    if ok is None and path.lower().endswith((".html", ".htm")):
        say = DOUBTS
    return {"ok": ok, "say": say, "blank": bool(r and {c for c, _ in r["faults"]} & BLANK)}


# ---------------------------------------------------------------- the last version that worked
def _good(p, chat):
    """Where the version that worked is kept: of this file, in this chat, for this one request. Nobody gets the page of another chat."""
    t = turn(chat)
    since = t[0].get("time") if t else ""
    return _data(hashlib.sha1(("%s|%s|%s" % (chat.get("id"), since or len(chat.get("messages", [])) - len(t), os.path.abspath(p).lower())).encode()).hexdigest() + ".html")


def _start(p, chat):
    """The copy that was made of it before the first change of this request, unless it is known not to work. -> path or \"\" """
    t, d, n = turn(chat), os.path.dirname(os.path.abspath(p)), os.path.basename(p)
    since, got = t[0].get("time") if t else None, []
    for x in os.listdir(d) if since else []:
        m = re.fullmatch(re.escape(n) + r"\.bak-(\d{8}-\d{6})", x, re.I)
        if m and time.mktime(time.strptime(m.group(1), "%Y%m%d-%H%M%S")) >= int(since):
            got.append((m.group(1), os.path.join(d, x)))
    if not got or os.path.getmtime(min(got)[1]) >= since - 1:      # a copy keeps the time of its file: this page was only begun in this request
        return ""
    with open(min(got)[1], "rb") as f:
        r = SEEN.get(_key(os.path.abspath(p), f.read()))
    return "" if r and r["faults"] else min(got)[1]


def _keep(p, chat):
    try:
        os.makedirs(_data(), exist_ok=True)
        shutil.copyfile(p, _good(p, chat))
        old = sorted((e for e in os.scandir(_data()) if re.fullmatch(r"[0-9a-f]{40}\.html", e.name)), key=lambda e: e.stat().st_mtime)[:-80]
        for e in old:
            os.unlink(e.path)
    except OSError:
        pass


def give_up(path, chat):
    """Two repairs did not help. The version that worked in this request comes back, or the one from before it. -> the one sentence for the person"""
    try:
        good = "" if not path.lower().endswith((".html", ".htm")) else _good(path, chat) if os.path.isfile(_good(path, chat)) else _start(path, chat)
        if not good:
            return (report(path) or {}).get("say") or NOT_YET
        if os.path.isfile(path):
            aside = path + ".bak-" + time.strftime("%Y%m%d-%H%M%S") + "-broken"; shutil.copy2(path, aside)      # like every other change of a file
            if filing.inside(path):
                filing.hide(aside)
        shutil.copyfile(good, path)
        return KEPT
    except (OSError, ValueError):
        return NOT_YET


# ---------------------------------------------------------------- the answer
def made(msgs):
    """[(place in the chat, file)] of everything written that can be checked. A script or style file counts for the page it stands next to."""
    out = []
    for i, m in enumerate(msgs):
        if m.get("role") != "tool":
            continue
        c, name = str(m.get("content")), str(m.get("name", "")).split("__")[-1]
        maker = nogo.MAKER.match(str(m.get("name", "")))
        hits = re.findall(r"(?im)^(?:written|edited|made): (.+?)\s*$", c) if name in ("write_file", "edit_file") or maker and re.search(r"(?m)^made: ", c) else re.findall(r"[A-Za-z]:\\+(?:[^\s\"'<>|*?:\\]+(?: [^\s\"'<>|*?:\\]+)*\\+)*[^\s\"'<>|*?:\\]+\.html?\b", c) if name == "split_work" else []
        for p in hits:
            if nogo.far(p) and not M.K.allowed_file(p):
                continue
            e = os.path.splitext(p)[1].lower()
            if e in (".js", ".css"):
                p = next((x for _, x in reversed(out) if x.lower().endswith((".html", ".htm")) and os.path.dirname(x).lower() == os.path.dirname(p).lower()), "")
            if p and (e in (".js", ".css", ".html", ".htm") or e in CHECKS):
                out.append((i, p))
    return out


def turn(chat):
    """Everything since the user's last message."""
    msgs = chat.get("messages", [])
    at = max((i for i, m in enumerate(msgs) if m.get("role") == "user" and not m.get("auto") and not m.get("mid")), default=0)
    return msgs[at:]


class Hold:
    """The end of an answer ("Your game is ready!") waits until the thing it talks about has been opened and works."""

    def __init__(self, chat, emit):
        self.chat, self.emit, self.text, self.n, self.wait = chat, emit, "", -1, False

    def __call__(self, ev, data):
        if ev == "delta":
            n = len(self.chat.get("messages", []))
            if n != self.n:
                self.n = n
                self.wait = bool(self.chat.get("plain")) and any(not known(p) for _, p in made(turn(self.chat))) or bool(M.tools(self.chat)) and M.apps.holds(self.chat, M.K.last_user_text(self.chat))
            if self.wait:
                self.text += data
                return None
        elif ev == "rewind" and self.text:
            k = min(int(data), len(self.text))
            self.text = self.text[:len(self.text) - k]
            if k == int(data):
                return None
            data = int(data) - k
        elif ev == "tool_start":
            self.text = ""           # "it is ready" in the middle of the work: nobody needs to read that
        return self.emit(ev, data)

    def drop(self):
        self.text = ""

    def go(self, instead=None):
        t, self.text, self.wait = self.text if instead is None else instead, "", False
        if t:
            self.emit("delta", t)


def known(p):
    """Has exactly this version been opened and found right?"""
    try:
        r = SEEN.get(_key(os.path.abspath(p)))
        return bool(r) and not r["faults"]
    except OSError:
        return False


def _mine(chat, p):
    """Was this page written by the model in this chat? Only then may a repair be written into it."""
    p = os.path.abspath(p).lower()
    return any(m.get("role") == "tool" and str(m.get("name", "")).endswith("write_file") and os.path.abspath(x).lower() == p
               for m in chat.get("messages", []) for x in re.findall(r"(?m)^written: (.+?)\s*$", str(m.get("content"))))


def after(chat, emit):
    """The model says it is finished. True = it goes on (a fault to repair, or its own look at the result)."""
    msgs, t = chat.get("messages", []), turn(chat)
    files, off = made(t), len(msgs) - len(t)
    say, drop = getattr(emit, "go", lambda instead=None: None), getattr(emit, "drop", lambda: None)
    if not chat.get("plain") or not files:
        say()
        return False
    newest = {}
    for i, p in files:
        newest[os.path.abspath(p).lower()] = (i + off, p)
    looked = max((i for i, m in enumerate(msgs) if i >= off and (m.get("look") or m.get("role") == "tool" and str(m.get("name", "")).endswith("look_at_page"))), default=-1)
    looks = sum(bool(m.get("look")) and not m.get("fault") for m in t)
    rounds = sum(bool(m.get("fault")) for m in t)
    todo = sorted(newest.values())
    todo = [x for x in todo if os.path.isfile(x[1])] or todo       # renamed or cleared away since
    if any(not known(p) for _, p in todo):
        emit("notice", "Taking a look at it before you do.")
    text, pics, path, r, doubt = "", [], todo[-1][1], None, False
    for i, p in reversed(todo):
        if i < looked and known(p):
            continue
        if p.lower().endswith((".html", ".htm")):
            low = os.path.abspath(p).lower()
            if _mine(chat, p):
                MINE.add(low)
            try:
                a, b, _ = M.look(p)
            finally:
                MINE.discard(low)
            x = SEEN.get(_key(os.path.abspath(p))) if os.path.isfile(p) else report(p)
        else:
            x = report(p)
            a, b = "It works." if x and not x["faults"] else "", []
        if x and not x["faults"] and p.lower().endswith((".html", ".htm")):
            _keep(p, chat)
        doubt = doubt or x is None and not b      # neither a verdict nor a picture
        if not text or x and x["faults"]:
            text, pics, path, r = a, b, p, x
        if x and x["faults"]:
            break
    if r and r["faults"]:
        first = next((m.get("t0") for m in t if m.get("fault")), None) or time.time()
        if rounds >= ROUNDS or time.time() - first > WITHIN:
            words = give_up(path, chat)
            msgs[-1].update(content=words, again=True)       # one plain sentence instead of "it is ready"
            say(words)
            M.K.run_log(chat, {"event": "show", "ok": False, "rounds": rounds, "why": [c for c, _ in r["faults"]]})
            M.K.save_chat(chat)
            return False
        msgs[-1]["draft"] = True                             # its "it is ready" was not true: kept for the model, not shown
        ask = ("(KryoSuite, not the user: %s was opened and does NOT work yet. This is wrong, it was measured, not guessed:\n- %s\nRepair exactly this now in the file, change nothing else, then finish. "
               "If you can't find the place, write the whole file again, simpler. Don't mention this message.)" % (path, "\n- ".join(dict.fromkeys(w for _, w in r["faults"]))))
        msgs.append({"role": "user", "auto": True, "look": True, "fault": True, "t0": first, "content": [{"type": "text", "text": ask}] + [{"type": "image_url", "image_url": {"url": u}} for u in pics]})
        drop()
        M.K.save_chat(chat)
        return True
    if doubt:                        # nobody could open it in time: it is shown, but never called ready
        msgs[-1]["content"] = (str(msgs[-1].get("content") or "").rstrip() + "\n\n" + DOUBTS).strip()
        say(getattr(emit, "text", "").rstrip() + "\n\n" + DOUBTS)      # added to the answer, never instead of it
        M.K.run_log(chat, {"event": "show", "ok": None, "rounds": rounds})
        M.K.save_chat(chat)
        return False
    if max(i for i, _ in todo) < looked or looks >= M.MAX_LOOKS or not pics and "forever" not in text:
        say()
        return False
    if r and r.get("still") and MOVES.search(M.K.last_user_text(chat)):
        text += " Nothing on it moved while it was watched%s: if it should move by itself, repair that." % (", also after pressing start" if r.get("start") else "")
    msgs[-1]["draft"] = True
    drop()
    msgs.append({"role": "user", "auto": True, "look": True, "content": [{"type": "text", "text": M.look_words(chat, path, text)}] + [{"type": "image_url", "image_url": {"url": u}} for u in pics]})
    M.K.save_chat(chat)
    return True


def look(path):
    """look_at_page for a page: (words, [picture], [])."""
    r = report(path)
    pic = PICS.get(os.path.abspath(path).lower())
    if r is None:
        return "It could not be looked at just now.", [], []
    if any(c == "forever" for c, _ in r["faults"]):
        return "The page never got ready to be seen: something in it runs forever, or it is far too heavy.", [], []
    return ("Errors on the page:\n- " + "\n- ".join(w for _, w in r["faults"]) if r["faults"] else "No errors on the page."), [pic] if pic else [], []
