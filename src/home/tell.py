# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""tell.py - "Tell us": a bug, a suggestion or something else, in the person's own words, with the numbers of report.py under it.
This is the only place where KryoSuite sends something to its makers. It happens after a click on Send and never by itself, and what goes out is exactly the text that was
shown before. No chat, prompt, file, key or error text gets in: only what the person typed and what report.py lets through. Names of the Windows user and the PC are blanked."""
import base64, binascii, datetime, html, json, os, re, secrets, threading, urllib.error, urllib.request
import about, places, report
# PyNaCl (libsodium) locks a report. Without it nothing is sent, only saved.

HERE, LOCK, SHOWN = os.path.dirname(os.path.abspath(__file__)), threading.Lock(), {}
KINDS = {"bug": "Bug", "suggestion": "Suggestion", "other": "Other"}
MOST, CONTACT, PICTURE = 6000, 120, 8 << 20
NO_KEY = "It couldn't be sent: the mailbox is closed until KryoSuite's maker opens it again. What you wrote is saved here. Please tell the person you got KryoSuite from."
FULL = "The mailbox is full for now. What you wrote is saved here. Please try again tomorrow."
NOT_SENT = "It couldn't be sent. Is this PC on the internet? What you wrote is saved here, and you can send it again later. It never goes out by itself."
NOT_TAKEN = "The mailbox didn't take it. What you wrote is saved here. Under \"More\" you can save it as a file and pass it on yourself."


def _set():
    try:
        with open(os.path.join(HERE, "tell.json"), encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def address():
    """Only an encrypted address from KryoSuite's own file. A test may name a stand-in on this PC, nothing else."""
    test = os.environ.get("KRYO_TELL_TEST") or ""
    if re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}/report", test):
        return test
    a = str(_set().get("address") or "")
    return a if re.fullmatch(r"https://[a-z0-9.-]+\.[a-z]{2,}/report", a) else ""


def _lock():
    """The person's public key. Only the private key on the person's PC opens what it locks. None = this mailbox takes readable reports."""
    k = os.environ.get("KRYO_TELL_KEY") if os.environ.get("KRYO_TELL_TEST") else _set().get("key")
    if not k:
        if _set().get("storage") == "locked" and not os.environ.get("KRYO_TELL_TEST"):
            raise ValueError("key")     # should be locked, and can't be: then nothing goes out
        return None
    raw = base64.b64decode(str(k), validate=True)
    if len(raw) != 32:
        raise ValueError("key")
    return raw


def readers():
    """Who can read it, in one sentence for the preview."""
    if not address():
        return ""
    try:
        locked = _lock() is not None
    except ValueError:
        return ""
    if locked:
        return ("Only they can read it: it is locked before it leaves your PC.")
    return "They can read it, and so can the company that stores it for them."


def _packed(r):
    """What goes out. With a key: one locked block. Kind and version lie inside, and the length is rounded up, so the block says nothing about the report."""
    key = _lock()
    if key is None:
        return {"v": 1, "id": r["id"], "kind": r["kind"], "version": r["version"], "text": r["text"]}
    from nacl.public import PublicKey, SealedBox
    b = json.dumps({"id": r["id"], "kind": r["kind"], "version": r["version"], "text": r["text"], "made": r.get("made") or ""}, ensure_ascii=False).encode("utf-8")
    return {"v": 2, "id": r["id"], "box": base64.b64encode(SealedBox(PublicKey(key)).encrypt(b + b" " * (-len(b) % 4096))).decode("ascii")}


def _dir():
    return os.path.join(places.get("data"), "reports")


def _blank(t):
    """Folders of the person and the names of user and PC, also inside their own words."""
    t = re.sub(r"(?i)\b([a-z]:[\\/]+users[\\/]+)[^\\/\r\n\"'<>|]+", r"\1(name)", t)
    for w in {os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME"), os.path.basename(os.path.expanduser("~"))}:
        if w and len(w) > 2:
            t = re.sub(r"(?i)(?<![^\W_])%s(?![^\W_])" % re.escape(w), "(name)", t)
    return t


# the yellow button beside a problem. What KryoSuite said stands in the box, already without names and folders; the person sees it and can change it before Send.
PLACES = {"chat": "an answer in a chat", "add": "Add features", "update": "an update of KryoSuite", "setup": "the first setup"}
OWN = re.compile(r"(?:The AI stumbled over this one|There isn't enough room for a copy of KryoSuite's own files|The copy of KryoSuite's own files|KryoSuite couldn't copy its own files|There was not enough memory for this answer|Windows did not let KryoSuite write that file|KryoSuite is not answering right now|The answer ended before it was finished|No answer came back|(?:OpenCode|Claude Code) (?:didn't start|stopped))", re.I)


def bare(said, where):
    """KryoSuite's own sentence without anything that could be a name, a folder, an address or somebody's words."""
    t = " ".join(_clean(said, 2000).replace("\u2019", "'").split())
    if where == "chat":                 # an error in a chat can hold anything: only our own sentences go on
        m = OWN.match(t); t = (m[0] if re.match("(?:Open|Claude )Code", m[0], re.I) else t) if m else "An error without words of KryoSuite's own."
    for a, b in ((r"\"[^\"]*\"|\u201c[^\u201d]*\u201d", "(name)"), (r"\bhttps?://\S+|\bwww\.\S+", "(address)"), (r"\S+@\S+", "(address)"), (r"\\\\[^\s\\/]+(?:[\\/][^\\/:*?<>|\s,;]+)*", "(folder)"), (r"(?:\b[A-Za-z]:)[\\/](?:[^\\/:*?<>|\r\n]+[\\/])*[^\s\\/:*?<>|,;]*", "(folder)"),
                 (r"\b[\w()+-][\w .()+-]{0,80}?\.(?:gguf|safetensors|bin|zip|exe|json|py|png|jpe?g|webp|mp4|wav|mp3|txt|pdf|docx?|xlsx?)\b", "(file)"), (r"\b[\w-]{32,}\b", "(number)")):
        t = re.sub(a, b, t)
    return _blank(t)[:400]


def problem(b):
    """The words that stand in the box after a click on "Report this"."""
    where = b.get("where") if b.get("where") in PLACES else "chat"; said = bare(b.get("said"), where)
    return {"text": "KryoSuite said: %s\nWhere: %s\n\nWhat I did just before: " % (said, PLACES[where])}


def _clean(t, most):
    t = "".join(c for c in str(t or "").replace("\r\n", "\n") if c in "\n\t" or c.isprintable())
    return t.strip()[:most]


def show(b):
    """Makes the report and gives back the whole text. What is sent or saved later is this text and nothing else."""
    kind, said = b.get("kind"), _clean(b.get("text"), MOST + 1)
    if kind not in KINDS:
        return {"error": "Please choose one of the three buttons."}
    if not said:
        return {"error": "Please write a few words first."}
    if len(said) > MOST:
        return {"error": "That is too long. Please keep it under %d letters." % MOST}
    who = _clean(b.get("contact"), CONTACT).replace("\n", " ")
    facts = report.text().replace("\r\n", "\n").split("\n", 2)[2].strip()
    text = "%s, KryoSuite %s\n\n%s\n\nContact: %s\n\nAbout this PC\n%s\n" % (KINDS[kind], about.number() or "own build", _blank(said), who or "none, so nobody can answer", facts)
    i = secrets.token_hex(16)
    with LOCK:
        SHOWN[i] = {"id": i, "kind": kind, "version": about.number() or "own", "text": text, "made": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}
        while len(SHOWN) > 20:
            SHOWN.pop(next(iter(SHOWN)))
    return {"id": i, "text": text, "can": bool(address()), "who": readers()}


def _keep(r):
    os.makedirs(_dir(), exist_ok=True)
    p = os.path.join(_dir(), r["id"] + ".json")
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False)
    os.replace(p + ".new", p)


def _get(i):
    if not re.fullmatch(r"[0-9a-f]{32}", str(i or "")):
        return None
    with LOCK:
        if i in SHOWN:
            return SHOWN[i]
    try:
        with open(os.path.join(_dir(), i + ".json"), encoding="utf-8") as f:
            r = json.load(f)
        return r if r.get("id") == i and r.get("kind") in KINDS and isinstance(r.get("text"), str) else None
    except (OSError, ValueError, AttributeError):
        return None


def waiting():
    """Reports that couldn't be sent. The page shows them; only a click sends one."""
    out = []
    try:
        names = sorted(os.listdir(_dir()))
    except OSError:
        return out
    for n in names:
        r = _get(n[:-5]) if n.endswith(".json") else None
        if r:
            out.append({"id": r["id"], "kind": KINDS[r["kind"]], "made": str(r.get("made") or "")[:16], "text": r["text"]})
    return out


class _Straight(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None                     # never on to another address


def send(i):
    r, to = _get(i), address()
    if not r:
        return {"error": "This report isn't there any more. Please write it again."}
    _keep(r)                            # first safe on this PC, then sent
    if not to:
        return {"sent": False, "say": "Sending isn't set up in this version. Your report is saved. Use \"Save as file\" and pass it on yourself."}
    try:
        out = json.dumps(_packed(r)).encode("utf-8")
    except Exception:                   # never readable instead of locked
        return {"sent": False, "say": "It couldn't be locked, so it wasn't sent. What you wrote is saved here. Under \"More\" you can save it as a file and pass it on yourself."}
    q = urllib.request.Request(to, out,
                               {"Content-Type": "application/json", "X-KryoSuite": "report", "User-Agent": "KryoSuite"})
    try:
        with urllib.request.build_opener(_Straight).open(q, timeout=20) as a:
            ok = json.loads(a.read(2000)).get("ok") is True
        say = "" if ok else NOT_TAKEN
    except urllib.error.HTTPError as e:
        try:
            why = json.loads(e.read(2000)).get("error")
        except (ValueError, OSError, AttributeError):
            why = ""
        ok, say = False, NO_KEY if why == "key" else FULL if e.code == 429 else NOT_TAKEN
    except (OSError, ValueError, AttributeError):
        ok, say = False, NOT_SENT
    if ok:
        drop(i)
        return {"sent": True, "say": "Sent. Thank you!"}
    return {"sent": False, "say": say}


def drop(i):
    """The person takes a waiting report back, or it has arrived."""
    if re.fullmatch(r"[0-9a-f]{32}", str(i or "")):
        with LOCK:
            SHOWN.pop(i, None)
        try:
            os.remove(os.path.join(_dir(), i + ".json"))
        except OSError:
            pass
    return {"ok": True}


def save(i, picture=""):
    """One file the person can pass on. With a picture it is a page that holds both."""
    r = _get(i)
    if not r:
        return {"error": "This report isn't there any more. Please write it again."}
    os.makedirs(os.path.join(_dir(), "files"), exist_ok=True)
    base = os.path.join(_dir(), "files", "KryoSuite %s %s" % (KINDS[r["kind"]].lower(), datetime.datetime.now().strftime("%Y-%m-%d %H%M%S")))
    if not picture:
        p = base + ".txt"
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            f.write(r["text"].replace("\n", "\r\n"))
        return {"ok": True, "file": p}
    m = re.fullmatch(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)", str(picture))
    try:
        raw = base64.b64decode(m[2], validate=True) if m and len(m[2]) < PICTURE * 4 // 3 + 8 else b""
    except (binascii.Error, ValueError):
        raw = b""
    if not (raw.startswith((b"\x89PNG", b"\xff\xd8\xff")) or raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
        return {"error": "This picture can't be used. Please take a PNG, JPG or WebP under 8 MB."}
    p = base + ".html"
    with open(p, "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset=utf-8><title>KryoSuite report</title><pre style=\"white-space:pre-wrap;font:15px/1.5 Segoe UI,sans-serif\">%s</pre><img style=\"max-width:100%%\" src=\"data:image/%s;base64,%s\">" % (html.escape(r["text"]), m[1], m[2]))
    return {"ok": True, "file": p}
