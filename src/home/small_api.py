# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# small_api.py: read aloud, plain words for learned skills, and the NVIDIA AI setting. Called from home_server.py.
# Everything talks to programs on this PC only. K = the running home_server module.
import json, os, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
import places

AI = places.at()
NOWIN = 0x08000000
VOICE_GW = places.url("voice")  # the same voice maker the chats use (stack\voice\voice_gateway.py)
VOICE_CMD = [places.at("tts", "venv", "Scripts", "pythonw.exe"), "-I", places.at("stack", "voice", "voice_gateway.py")]
VOICES = places.at("voices")
NV_SCRIPT = places.at("stack", "nvidia", "nv_ai_switch.py") if places.mine else os.path.join(os.path.dirname(os.path.abspath(__file__)), "nv_ai_switch.py")


def nvidia_here():
    """The setting is about NVIDIA's driver and our own engine program: both have to be here."""
    if places.mine:
        return True
    exe = places.get("engine_exe")
    return bool(exe and os.path.basename(exe).lower() == "llama-server.exe" and os.path.isfile(exe) and os.path.isfile(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvapi64.dll")))
_START = threading.Lock()


# ---------------- read aloud ----------------
def _voice_up(timeout=2):
    try:
        urllib.request.urlopen(VOICE_GW + "/health", timeout=timeout).read()
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def _ensure_voice():
    with _START:
        if _voice_up():
            return True
        if not places.mine:      # added with "Add features"
            import kryo_tools
            try:
                kryo_tools.ready("voice")
                return True
            except (RuntimeError, OSError):
                return False
        try:
            subprocess.Popen(VOICE_CMD, creationflags=NOWIN, close_fds=True)
        except Exception:
            return False
        for _ in range(60):
            time.sleep(0.5)
            if _voice_up():
                return True
    return False


_VOICE_WAKE = []


def voice_page(h, path, post=False, as_written=False):
    """The voice maker's own page and its few addresses, passed through under this app's address: so its buttons and the microphone work wherever KryoSuite does."""
    import shutil
    path = path.partition("/make-voice")[2]
    if not path.startswith("/"):
        h.send_response(302)
        h.send_header("Location", "/make-voice/")
        h.send_header("Content-Length", "0")
        return h.end_headers()
    data = h.rfile.read(int(h.headers.get("Content-Length") or 0)) if post else None
    if data and as_written and path == "/api/speak":            # Settings: numbers and short forms stay as they are typed
        try:
            data = json.dumps(dict(json.loads(data), as_written=True)).encode()
        except (ValueError, TypeError):
            pass                                   # the voice maker says what is wrong with it
    again, path = path == "/?again", path.replace("/?again", "/")
    if not re.fullmatch("/(health([?]page)?|open-folder|api/[a-z]+)?", path) or path != "/" and h.headers.get("Sec-Fetch-Mode") == "navigate":      # its buttons are for its page, not for a link from somewhere else
        return h.send(404, {"error": "not found"})
    small = lambda t, more="": h.send(200, ("<!DOCTYPE html><meta charset=utf-8>" + more + "<title>Make a voice</title><body style='font:18px Segoe UI,sans-serif;background:#14161a;color:#e8eaed;padding:40px'>" + t).encode("utf-8"), "text/html; charset=utf-8")
    if path == "/" and not _voice_up():            # it is started when it sleeps; the window shows something meanwhile
        if not again and not (_VOICE_WAKE and _VOICE_WAKE[0].is_alive()):
            _VOICE_WAKE[:] = [threading.Thread(target=_ensure_voice, daemon=True)]
            _VOICE_WAKE[0].start()
        if _VOICE_WAKE:
            _VOICE_WAKE[0].join(1.5)
            if _VOICE_WAKE[0].is_alive():
                return small("Getting the voice maker ready…", "<meta http-equiv=refresh content='1;url=/make-voice/?again'>")
    if path == "/" and not _voice_up() or path == "/api/speak" and not _ensure_voice():
        t = "The voice maker isn't ready. If you haven't added Voices yet, you find it under Add features. Otherwise close this page and try again in a minute."
        if post:
            return h.send(503, {"error": t})
        return small(t)
    try:
        r = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(VOICE_GW + path, data=data, method="POST" if post else "GET", headers={"Content-Type": "application/json"}), timeout=86400 if post else 60)
    except urllib.error.HTTPError as e:
        r = e                                      # its own plain sentence goes to the page
    except OSError:
        return h.send(503, {"error": "The voice maker has gone to sleep. Click Speak to wake it."})
    with r:
        if path == "/":
            return h.send(200, r.read().replace(b"fetch('/", b"fetch('"), "text/html; charset=utf-8")
        h.send_response(r.status)
        for k in ("Content-Type", "Content-Length", "X-Saved-To", "X-Seconds", "X-Audio-Seconds", "X-Voice-Seed"):
            if r.headers.get(k):
                h.send_header(k, r.headers[k])
        h.send_header("Cache-Control", "no-store")
        h.end_headers()
        shutil.copyfileobj(r, h.wfile)


def _forget(path):
    """Read-aloud clips are not things they made: take this one out of the Voices folder again (an answer may be private)."""
    path = os.path.abspath(path)
    if not path.lower().startswith(os.path.abspath(VOICES).lower() + os.sep) or not re.fullmatch(r"\d{6}_preset_.*_s\d+\.wav", os.path.basename(path)):
        return
    for p in (path, path[:-4] + ".json"):
        try:
            os.remove(p)
        except FileNotFoundError:
            pass


def say(K, b):
    """One short piece of an answer -> (code, WAV bytes or {"error"})."""
    text = str(b.get("text") or "").strip()[:1500]
    if not text:
        return 400, {"error": "There is nothing to read aloud here."}
    if K.generating():  # the voice maker borrows the big card, which would interrupt the answer being written
        return 409, {"error": "An answer is still being written. Press Read aloud again when it is finished."}
    if K.create_api.GATE.making:
        return 409, {"error": "One thing at a time: %s right now. Press Read aloud again when it is ready." % K.create_api.GATE.making}
    if K.engine_lock_owner():
        return 409, {"error": "A test is using the graphics cards right now. Try again when it is finished."}
    if not _ensure_voice():
        return 503, {"error": "The voice maker did not start. Try again in a minute, or use Settings > Health & Fix it."}
    req = {"mode": "preset", "text": text, "speaker": b.get("voice") or K.settings().get("read_aloud_voice") or "Ryan", "language": "Auto", "seed": b.get("seed"), "keep": False, "more": bool(b.get("more")), "as_written": not K.settings().get("voice_words", True)}
    try:
        with urllib.request.urlopen(urllib.request.Request(VOICE_GW + "/api/speak", data=json.dumps(req).encode(), method="POST",
                                                           headers={"Content-Type": "application/json"}), timeout=600) as r:
            wav, saved = r.read(), r.headers.get("X-Saved-To")
    except urllib.error.HTTPError as e:
        try:
            msg = str(json.loads(e.read()).get("error") or "")
        except Exception:
            msg = ""
        K.log("read aloud: voice maker said %s" % e.code)
        return e.code, {"error": msg if e.code in (400, 409) and msg else "The voice maker could not read this part. Try again in a minute."}
    except Exception as e:
        K.log("read aloud ERR %s" % type(e).__name__)
        return 503, {"error": "The voice maker stopped. Press Read aloud to try again."}
    if saved:  # a voice maker started before the "keep" option existed
        _forget(urllib.parse.unquote(saved))
    return 200, wav


# ---------------- learned skills in plain words ----------------
def _plain(s):
    return re.sub(r"[*_`#>]+", "", s).strip(" -\t\r")


def skill_title(md):
    """First real line, without markdown signs, code fences or a 'Title:' label."""
    for x in md.splitlines():
        c = re.sub(r"(?i)^title\s*:\s*", "", _plain(x)).strip()
        if c and not x.strip().startswith(("```", "---")):
            return c[:50]
    return ""


def skill_triggers(md):
    """Trigger phrases from 'Use when: a, b', '**Use when:** a, b', '- Use when a', or a '## Use when' heading with a list under it."""
    lines = md.splitlines()
    for i, x in enumerate(lines):
        m = re.match(r"(?i)(?:use when|triggers?(?: phrases)?\s*:)\s*[:\-\u2013\u2014]*\s*(.*)", _plain(x))
        if not m:
            continue
        found = [m.group(1)] if m.group(1) else []
        if not found:
            for y in lines[i + 1:]:
                if not y.strip():
                    if found:
                        break
                    continue
                if y.lstrip().startswith("#") or re.match(r"\s*\*\*[^*]+:?\*\*:?\s*$", y) or (found and not re.match(r"\s*([-*+]|\d+[.)])\s", y)):
                    break
                found.append(re.sub(r"^\d+[.)]\s*", "", _plain(y)))
        out = [t.strip(" .\"'\u201c\u201d").lower()[:80] for f in found for t in re.split(r"[,;]", f)]
        out = [t for t in out if t][:10]
        if out:
            return out
    return []


def skill_about(path, meta):
    try:
        text = open(path, encoding="utf-8").read()
    except Exception:
        text = ""
    clean = lambda s: re.sub(r"[*_`#>]+", "", s).strip(" -\t")
    lines = [clean(x) for x in text.splitlines()[1:]]
    use = ", ".join(skill_triggers(text) or meta.get("triggers") or [])
    about = next((x for x in lines if len(x) > 25 and not re.match(r"(\d+[.)]|use when|steps|tools|pitfalls|output|title)", x, re.I)), "")
    return {"use_when": use.strip(" .")[:240], "about": about[:240], "text": text[:4000]}


# ---------------- NVIDIA AI setting ----------------
def nvidia(b):
    act = (b or {}).get("action") or "status"
    if act not in ("status", "on", "undo", "open"):
        return 400, {"error": "Unknown choice."}
    if act in ("on", "undo") and not b.get("confirmed"):
        return 409, {"error": "This changes a graphics-card setting, so it needs your OK first."}
    r = subprocess.run([os.path.join(os.path.dirname(sys.executable), "python.exe"), "-I", NV_SCRIPT, act] + ([] if places.mine else [places.get("engine_exe"), places.at("backups")]), capture_output=True, text=True, timeout=90, creationflags=NOWIN)
    try:
        return 200, json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return 500, {"error": "The NVIDIA driver settings could not be read. Nothing was changed.", "detail": (r.stdout + r.stderr)[-400:]}
